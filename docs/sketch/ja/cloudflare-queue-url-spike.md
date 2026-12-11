# 実験メモ: Cloudflare QueuesでURLを投げて日次の調査メモにする

2026-12-11。前提となるアイデアは「[AIに情報を探させる代わりに、選んだURLを日次でまとめてもらう](https://gist.github.com/podhmo/7eaa8d4a90d010a9da06b33fcca8fea4)」で、土台のアーキテクチャは「[汎用イベントQueueとDiscord botのアーキテクチャ spike](https://gist.github.com/podhmo/b9219987381aefb4c51ade75b1812c79)」にある。今回はその予備実験として、PWAを作る前に、URLを1件送ってCloudflare Queue経由でローカルconsumerが受け取り、その日付のMarkdownへ追記するところまでを確かめた。

## 結論

- **Cloudflare Queuesを使った一連の疎通は成功した。** `POST /api/urls` が202を返し、Workerからproducer binding経由でQueueへ入ったeventを、ローカルのNode scriptがHTTP pullで取得し、対象URLをfetchして日次Markdownへ追記し、ackまで完了した。ack後に再度pullすると0件だった。
- **`cf` だけでQueue、DLQ、HTTP pull consumer、Worker deployを用意できた。** wranglerは使っていない。pullerだけは常駐化を見据えて、設計メモどおりCloudflare REST APIを直接呼んでいる。
- **PWAがなくても、将来のPWA ingressに近い境界を試せた。** 今回はshared secret付きの `POST /api/urls` だが、Queueへ入るevent envelopeとconsumer側の処理は、PWAからの入力に差し替えても同じ形にできる。
- **記事調査部分はまだ器だけ。** titleとmeta descriptionと本文冒頭を機械抽出してMarkdownに追記するところまでは通ったが、Cloudflare Docsのページではナビゲーション文字列も混入した。「読む」部分は、Readability相当の本文抽出やLLM要約へ置き換える必要がある。

## 実験の形

PWAは省略し、入口はcurlや小さなscriptから呼べるHTTP endpointにした。ただし、将来のPWA ingressと同じ境界にするため、Queueへ直接書くのではなく、Cloudflare Workersのingressを通した。

```mermaid
flowchart LR
  C[curl / send-url.mjs] -->|POST /api/urls| W[dev-url-queue-ingress Worker]
  W -->|url.research.requested event| Q[(dev-url-events Queue)]
  L[local pull-once.mjs] -->|HTTPS pull| Q
  L -->|ack lease_id| Q
  L -->|fetch URL| A[article origin]
  L -->|append| M[out/YYYY-MM-DD-url-research.md]
  Q -.retry上限.-> DLQ[(dev-url-events-dlq)]
```

実装は `ts/url-queue-spike/` に置いた。`ts/` は定期的に消すscratch領域なので、これは運用実装ではなくspikeの置き場として使う。

| 部品 | 役割 |
| --- | --- |
| `src/worker.ts` | `POST /api/urls` を受け、Bearer tokenとJSON schemaを簡易検査し、event envelopeをQueue producer bindingへ送る。Queue writeに成功したときだけ202を返す |
| `cloudflare.config.ts` | `cf` 用のWorker設定。`EVENTS_QUEUE` を `dev-url-events` へのproducer binding、`INGRESS_TOKEN` をsecret bindingとして宣言する |
| `scripts/provision.mjs` | `cf queues` でQueue、DLQ、HTTP pull consumerを作る。すでにあれば再利用する |
| `scripts/send-url.mjs` | PWAの代わり。URLをingress WorkerへPOSTする |
| `scripts/pull-once.mjs` | Cloudflare Queues REST APIでpullし、本文をfetchして日次Markdownへ追記し、成功したmessageだけackする |

## 事前に分かっている省略

このspikeでは、設計メモにあった本番向けの条件をいくつか落としている。

- 認証はCloudflare Accessではなく共有secret。publicな `workers.dev` endpointを無防備に開けないための最低限の措置で、PWA化するときはAccess + application session + CSRFに置き換える。
- 記事の「調査」はLLMではなく、title、meta description、本文冒頭の機械抽出。Queueとファイル出力の疎通を見るのが目的なので、要約品質は対象外。
- consumerは常駐サービスではなく `pull-once` の1回実行。short pollingのbackoff/jitter、複数instance、永続的な冪等storeは入れていない。
- 失敗したmessageはretryに戻すだけで、DLQの中身を読む運用は確かめていない。

## ローカルで先に確かめたこと

実アカウントを使う前に、ローカルでは次を確かめた。

| 確認 | 結果 |
| --- | --- |
| `npm run deploy:dry-run` | 成功。Vite buildが走り、`env.EVENTS_QUEUE (dev-url-events)` のQueue bindingを認識した |
| `npm run dev` の `GET /health` | 200 `{"ok":true}` |
| Authorizationなしで `POST /api/urls` | 401 `{"error":"unauthorized"}` |
| 正しいBearer tokenで `POST /api/urls` | 202 `{"status":"accepted"}`。local devのQueue bindingへのsendも成功した |
| fake Cloudflare API + fake記事で `pull-once` | pullした1件を処理し、titleとdescriptionを抽出して `YYYY-MM-DD-url-research.md` に追記し、`acks: [{lease_id}]` を送った |

fake APIでの出力は次の形だった。

```json
{"pulled":1,"acked":1,"retried":0,"processed":[{"id":"msg-local-test","event_id":"evt-local-test","status":200}]}
```

生成されるMarkdownは、URL、event id、受信時刻、取得時刻、HTTP status、description、本文冒頭の抽出を持つ。ファイル名はJSTの日付で `out/YYYY-MM-DD-url-research.md` になる。

## 実アカウントでの手順

必要なものは次の2つ。

- `CLOUDFLARE_ACCOUNT_ID`
- `CLOUDFLARE_API_TOKEN`。少なくとも対象accountのQueuesとWorkers Scriptsを操作できるtoken

準備とデプロイは `cf` を使う。

```sh
cd ts/url-queue-spike
npm ci

export CLOUDFLARE_ACCOUNT_ID=...
export CLOUDFLARE_API_TOKEN=...

npm run provision
```

`provision` は `dev-url-events` と `dev-url-events-dlq` を作り、`dev-url-events` に `http_pull` consumerを付ける。出力された `QUEUE_ID` はpuller側で使う。

ingress用のtokenは公開リポジトリに入れず、その場で生成して `.env` に置く。

```sh
printf 'INGRESS_TOKEN=%s\n' "$(openssl rand -hex 32)" > .env
chmod 600 .env
npm run deploy -- --secrets-file .env
```

URLを送る。

```sh
set -a; . ./.env; set +a
export WORKER_URL=https://dev-url-queue-ingress.<subdomain>.workers.dev
node scripts/send-url.mjs https://example.com 'queue spike'
```

consumer側で受け取る。

```sh
export QUEUE_ID=<provisionの出力>
node scripts/pull-once.mjs
```

## 実アカウントでの結果

2026-12-11 15:19〜15:24 JSTに、実アカウントで次を確認した。Queue IDやconsumer IDは公開リポジトリに残す必要がないので、ここでは名前だけを書く。

| 確認 | 結果 |
| --- | --- |
| `npm run provision` | `dev-url-events` と `dev-url-events-dlq` を作成し、`dev-url-events` に `type: "http_pull"` のconsumerを作成した。設定は `batch_size: 10`、`max_retries: 3`、`visibility_timeout_ms: 60000`、`retry_delay: 0` |
| `npm run deploy -- --secrets-file .env` | `dev-url-queue-ingress` を `https://dev-url-queue-ingress.podhmo.workers.dev` へdeployした。出力には `Producer for dev-url-events` と表示された |
| `GET /health` | 200 `{"ok":true}` |
| Authorizationなしで `POST /api/urls` | 401 `{"error":"unauthorized"}` |
| 正しいBearer tokenで `POST /api/urls` | 202。最初のdeploy後と最終コードのdeploy後の2回とも成功した。最後のevent idは `450adf58-93e8-4013-94bd-9e02e04a8f24` |
| `node scripts/pull-once.mjs` | 2回とも `pulled: 1`、`acked: 1`、`retried: 0`。対象URLのfetch statusは200 |
| もう一度 `node scripts/pull-once.mjs` | `pulled: 0`、`acked: 0`、`retried: 0`。ack済みのmessageは残っていない |

送ったURLは `https://developers.cloudflare.com/queues/configuration/pull-consumers/`。pullerが生成した `out/2026-12-11-url-research.md` の冒頭は次のようになった。

```md
## Pull consumers

- URL: https://developers.cloudflare.com/queues/configuration/pull-consumers/
- 最終URL: https://developers.cloudflare.com/queues/configuration/pull-consumers/
- event id: 450adf58-93e8-4013-94bd-9e02e04a8f24
- 受信時刻: 2026-12-11T06:23:16.112Z
- 取得時刻: 2026-12-11T06:23:29.321Z
- HTTP status: 200
- content-type: text/html
- note: final worker smoke

### 概要候補

Pull messages from a Cloudflare Queue over HTTP from any environment or language.
```

`out/` はgitに入れないローカルcacheなので、このファイル自体はcommitしていない。eventの受信時刻とfetch時刻は約13秒差だが、今回は手動でpullerを起動しているため、これはQueue自体の遅延測定ではない。少なくとも、puller起動時にmessageが残っていて、取得・処理・ackできることは確認できた。

## 分かったこと・詰まったこと

- **API tokenは `Account / Workers Scripts / Edit` と `Account / Queues / Edit` で足りた。** 今回の範囲（`cf whoami`、Queue/DLQ/consumer作成、Worker deploy、Queue pull/ack）では追加権限を要求されなかった。
- **`cf queues ...` の成功出力はJSONなのでscriptから再利用しやすい。** `result_info` はstderr側に出る。`provision.mjs` ではstdoutだけをJSONとして読み、既存Queueがあればcreateをskipしている。
- **`bindings.secret()` は `--secrets-file` を付けるとdeploy出力に現れる。** 何も付けないdry-runではQueue bindingだけが見えたが、`--secrets-file .env` を付けると `env.INGRESS_TOKEN ("(hidden)")` もSecret bindingとして表示された。secretの中身は出力されない。
- **Worker deploy後の出力にproducer bindingも表示される。** `Producer for dev-url-events` という行が出たので、WorkerとQueueの接続はdeploy結果からも確認できた。2回目のdeployではbinding表示が `env.EVENTS_QUEUE (inherited)` になったが、同じく `Producer for dev-url-events` と出て、実際のsend/pullも成功した。
- **cf@1.1.0のengine要件とVMのNodeは少しずれている。** 2026-12-11時点のpackageは `^22.23.0 || ^24.22.0 || ^26.12.0` を要求するが、このVMのNodeはv24.20.0で、npm installでは `EBADENGINE` の警告が出た。実際には `cf dev`、`cf deploy --dry-run`、実deploy、queues操作は動いた。再現性を上げるならNode 24.22以降に揃えたい。
- **npmはworkerdのpostinstallを止めるが、今回は動いた。** install時にallowScriptsの警告が出たものの、Vite/cf dev/workerdはoptional dependency側で動いた。別環境で同じようには動かない可能性はある。
- **HTMLの機械抽出は雑。** Cloudflare Docsの本文冒頭には、記事本文より先にdocs全体のナビゲーションや「Copy as Markdown」などの文字列が入った。URLを集めて日次ページを作る用途では、ここがいちばん粗い。次は本文抽出を別途確かめるべき。
- **成功経路だけを確認した。** fetch失敗時のretry、visibility timeout後の再配送、DLQ入り、重複配送時の冪等性はまだ実アカウントでは試していない。コードは失敗時に `retries` へ入れる形だが、実証は次回。
- **実験に使った `INGRESS_TOKEN` は使い捨て。** repoにもこのメモにも書かず、確認後はローカルの `.env` も消した。deployしたWorkerとQueueは残しているが、endpointを再利用するときは新しいtokenを `cf deploy --secrets-file` または `cf workers secrets update` で入れ直す。

## 次の課題

- PWA化するときは、共有secretではなくCloudflare Access、application session、CSRF、Origin/Fetch Metadataの検査を入れる。設計メモにあるとおり、信頼境界はUIではなく `/api/events` 相当のAPIに置く。
- consumerを常駐化し、空応答時はbackoff+jitterにする。処理結果の冪等性は `source + principal + client_event_id` で持つ。
- 記事の調査部分をLLMへ置き換える。このとき、元URL取得、本文抽出、LLMへの入力、生成Markdownの保存場所を分けておくと、Queueの疎通とは独立に改善できる。
- 日次ページをhtml-sandboxの記事として公開するか、別の保存先にするか決める。少なくともspikeの `out/` は公開記事ではなくローカルcacheである。
- DLQに入ったmessageの確認と再投入手順を決める。
