# URL入力PWAの本番実装メモ

2026-12-11。`ts/url-queue-spike` で確かめたURL ingestのうち、入力側を本番用に実装したもの。対象は公開サービスではなく、所有者1人のAndroidモバイルである。実装は `workers/url-input/` にある。

## 決めたこと

- 入力UIはCloudflare Workersで配るPWAにする。Androidの共有シートから送るため、manifestのWeb Share Targetを使う。
- 認証はCloudflare Accessではなくpasskey（WebAuthn）にする。Accessを自前のWorkerの前に置くには独自ドメイン側の設定が必要になりやすい。今回の対象は1台のモバイルなので、platform authenticatorのpasskeyのほうが小さく閉じる。
- 初回登録だけsetup tokenを要求する。登録済みcredentialがあるあいだは、正しいsetup tokenを送っても再登録しない。1人・1台専用に絞るためである。
- sessionはHttpOnly cookie、API書き込みはsessionとは別のCSRF tokenを要求する。`Origin` と `Sec-Fetch-Site` も検査する。信頼境界はUIではなく `/api/urls` にある。
- オフライン入力はIndexedDBのoutboxに入れる。共有直後や手動保存時にlocal queueへ入れ、オンラインかつ認証済みならその場で送信する。Background Syncまでは入れていない。共有targetを開いた時点でflushされるので、1人用途ではまず十分なはずだ。
- Queueへ入れるevent envelopeはspikeと同じく `type: "url.research.requested"` にする。consumer側はsourceやingestionを見ずにtypeとdataを見れば、そのまま互換にできる。

## 形

```mermaid
flowchart LR
  A[Android share sheet] --> P[URL Input PWA]
  P -->|offline first| O[(IndexedDB outbox)]
  O -->|POST /api/urls + session + CSRF| W[url-input Worker]
  M[manual form] --> O
  W -->|event envelope| Q[(url-events Queue)]
  Q -.retry上限.-> D[(url-events-dlq)]
```

PWA、認証API、入力APIは同じWorkerに同居させる。小さい個人ツールなので、static asset配信と認証境界を分けるより運用を簡単にした。

## 実装したもの

- `GET /` と `GET /share`: モバイル向けの入力UI
- `GET /manifest.webmanifest`: Web Share Target定義。`url`、`text`、`title` をquery parameterとして受け取る
- `GET /sw.js`: app shellのoffline cache
- `POST /api/auth/register/options` / `verify`: setup token付きの初回passkey登録
- `POST /api/auth/login/options` / `verify`: passkey login
- `POST /api/auth/logout`: session破棄
- `GET /api/auth/state`: 認証状態とCSRF tokenの取得
- `POST /api/urls`: URLをevent envelopeにして `url-events` Queueへ入れる
- `GET /health`: 外形監視用

クライアント側は、共有された `url` か `text` から最初のHTTP(S) URLを取り出す。`text` にURL以外の文章が入っていてもよい。同じ共有内容をreloadしても増えないよう、共有内容のhashとclient-sideの `client_event_id` をlocalStorageに残す。共有targetではmanual formを埋めず、受け取ったURLをnoticeへ表示するだけにする。初期版はformへ残していたため、実機で共有後にSaveを押すと同じ内容が2件入った。manual formは手動入力専用に分ける。

## セキュリティ上の境界

- 登録済みpasskeyはWorkers KVに保存する。保存するのはcredential ID、public key、counter、transports、device metadataで、秘密鍵はサーバーに来ない。
- sessionはHMAC-SHA256で署名したrandom CSRF token付きcookie。`HttpOnly`、`Secure`（https時）、`SameSite=Lax`、30日間。
- `/api/urls` はsession cookieだけでは通さず、JSON body、exact `Origin`、same-originのFetch Metadata、`x-csrf-token` を要求する。
- passkey認証とURL入力にはKVを使った固定window rate limitを入れる。KVなので競合に対して厳密なatomic counterではない。公開サービスではなく、乱用を止める最低限のものとして入れている。
- setup tokenとsession secretはCloudflare Worker secretに置く。リポジトリには入れない。
- HTMLにはCSPを付ける。外部scriptやinline scriptは使わない。

## 作るものと権限

2026-12-11の最初の確認時点では、spike用の `dev-url-events` / `dev-url-events-dlq` はあるが、production用の `url-events` / `url-events-dlq` とKV namespaceはなかった。確認はread-only中心だが、KV作成権限だけは実resourceを作らない不正bodyのprobeで確かめた。その後、同じ日にこのメモの手順でproduction resourceを作成し、`https://url-input.podhmo.workers.dev` へdeployした。workers.dev subdomain自体はすでにあるので、独自ドメインやDNSの準備は要らなかった。

作るものは次のとおり。

| 作るもの | 名前または値 | 作り方 | 必要な権限・確認 |
| --- | --- | --- | --- |
| event Queue | `url-events` | `npm run provision` | `Queues Write`。spikeではdev-queueの作成を確認済み |
| dead-letter Queue | `url-events-dlq` | `npm run provision` | 同上。DLQはconsumer設定で参照する。consumer側で存在しない名前を指定した場合は自動作成もされるが、このscriptでは明示的に作る |
| HTTP pull consumer | `url-events` に付く `http_pull` consumer | `npm run provision` | 同上。`max_retries: 5`、`visibility_timeout_ms: 60000`、DLQは `url-events-dlq` |
| KV namespace | `url-input-auth-kv` | `npm run provision` | `Workers KV Storage Write`。2026-12-11のprobeでは、不正bodyが403ではなくvalidation errorになったので、以前のtokenに作成権限もありそう |
| Worker script | `url-input` | `npm run deploy -- --secrets-file .env` | `Workers Scripts Write`。spikeではdeployとsecret uploadを確認済み |
| Worker secret | `SESSION_SECRET` | `openssl rand -hex 32` で生成し、`.env` 経由でupload | session cookie署名用。rotateすると既存sessionは無効になる |
| Worker secret | `SETUP_TOKEN` | `openssl rand -hex 32` で生成し、`.env` 経由でupload | 初回passkey登録用。credential削除後の再登録にも必要 |
| passkey credential | Cloudflare側ではなくAndroid端末側に作られる | deploy後にWorker URLを開き、setup tokenを入れて登録 | KVに `user:owner` と `credential:<id>` が書かれる。事前に手で作るものではない |

つまり、Cloudflare dashboardで手作業するものはない。Cloudflare側のresourceは `cf` だけで作れて、人手で用意するのはローカルの乱数secretと、deploy後の端末操作だけだ。

KV namespaceを先に作って `URL_INPUT_KV_ID` を明示するのは意図的だ。`cf deploy` はid未指定のbindingをauto-provisionできるが、provisioned identifierを `cloudflare.config.ts` へ書き戻さない。認証credentialを入れるKVを暗黙に作らせると、どのnamespaceを使っているか追いにくく、別環境からdeployしたときに別namespaceへ切り替わる事故を招く。Queueはbindingが安定した名前ベースなので同じ問題は小さいが、DLQとHTTP pull consumerの設定はdeployのauto-provisionでは作らないので、どちらにしても `npm run provision` が要る。

API tokenの確認では、`/user/tokens/verify` はactiveを返したが `/user/tokens/{id}` は403だった。これはtoken自分自身の詳細read権限がないだけで、対象resourceへの権限不足とは限らない。実際、spikeではQueue/DLQ/consumer作成、Worker deploy、secret uploadが通り、今回のKV probeでもnamespace creation endpointが認可を通ってvalidationまで進んだ。したがって、以前の `CLOUDFLARE_ACCOUNT_ID` / `CLOUDFLARE_API_TOKEN` で入力側のdeployには足りる見込みだ。ただし最終確証は実際の `npm run provision` になる。

将来production consumerを作るときは、deploy用の強いtokenをconsumer常駐環境へ置くより、`Queues Read` と `Queues Write` だけを持つconsumer専用tokenを作るほうがよい。HTTP pull consumerはpullだけでなくack/retryのためにwriteも必要だ。これは入力側deployには不要で、consumer本番化時の話である。

参考:

- [Pull consumers](https://developers.cloudflare.com/queues/configuration/pull-consumers/)
- [Dead Letter Queues](https://developers.cloudflare.com/queues/configuration/dead-letter-queues/)
- [Create a namespace](https://developers.cloudflare.com/api/resources/kv/subresources/namespaces/methods/create/)
- [Add a secret to a Worker script](https://developers.cloudflare.com/api/resources/workers/subresources/scripts/subresources/secrets/methods/update/)
- [cf projects: deploy](https://developers.cloudflare.com/cf/projects/)
- [API token permissions](https://developers.cloudflare.com/fundamentals/api/reference/permissions/)

## iconの調査

2026-12-12にSVGだけへ寄せられるかを調べた。結論として、このWorkerの対象が所有者1人の現行Android Chromeなら `icon.svg` だけでよいと判断した。一般公開や他browserまで対象にするなら、PNG fallbackを残すほうが安全である。

根拠は次のとおり。

- [web.devのmanifest解説](https://web.dev/articles/add-manifest) と [MDNのinstallable解説](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable) は、Chromium系で192pxと512pxのiconを要求すると書く。ただしweb.dev側はChromium系がSVG iconをsupportする一方、未対応browser向けにraster fallbackを推奨とも書く。
- Chromiumの [installable_evaluator.cc](https://chromium.googlesource.com/chromium/src/+/main/components/webapps/browser/installable/installable_evaluator.cc) では、installable判定に必要なのはpurpose `any`、正方形、144px以上または `sizes: "any"` のiconである。[manifest_icon_selector.cc](https://chromium.googlesource.com/chromium/src/+/main/third_party/blink/common/manifest/manifest_icon_selector.cc) はinstallable iconの対象としてPNG/SVG/WebPを受け付け、SVGは要求sizeへrasterizeする。
- Android WebAPKでSVG iconのinstallに失敗していた問題は、2023年の [Chromium commit f9fe5dc](https://chromium.googlesource.com/chromium/src/+/f9fe5dc98edd81566b4c09e5b167e47409d195d6) で修正済みである。
- 手元のChrome 156では、`sizes: "any"` のSVGだけを持つtest manifestで `Page.getInstallabilityErrors` が空だった。`type` を省略しても `.svg` 拡張子から推論されて空だった。negative controlとして存在しないPNGだけを指定したmanifestでは `no-acceptable-icon` / minimum 144pxになった。
- 実装を `icon.svg` onlyへ変えたあと、local `cf dev` とdeployed `https://url-input.podhmo.workers.dev` のどちらでも `Page.getInstallabilityErrors` が空だった。deployed URLでは `/manifest.webmanifest` と `/icon.svg` が200、`/icon-192.png` が404になることを確認した。

maskableについては、Androidのadaptive iconで外周がcropされうる。現在のSVGはopaqueな全面背景を持ち、中央のX markも [maskable iconのsafe zone](https://web.dev/articles/maskable-icon) に収まるサイズへ調整した。`purpose` は1つのSVG entryで `any maskable` にしている。

## 準備とdeploy

依存はNode 24系。`cf@1.1.0` はNode `24.22.0` 以降を要求するが、spikeと同じく `24.20.0` でもEBADENGINE警告つきでbuildまでは動いた。

```sh
cd workers/url-input
npm ci

export CLOUDFLARE_ACCOUNT_ID=...
export CLOUDFLARE_API_TOKEN=...  # Workers Scripts、Queues、Workers KV Storageを操作できるもの

npm run provision
```

`provision` は次を作る。すでにあれば再利用する。

- `url-events`
- `url-events-dlq`
- `url-events` のHTTP pull consumer
- `url-input-auth-kv` KV namespace

出力の `URL_INPUT_KV_ID` をdeploy時の環境変数に入れる。secret fileはgitに入れない。

```sh
printf 'SESSION_SECRET=%s\nSETUP_TOKEN=%s\n' \
  "$(openssl rand -hex 32)" \
  "$(openssl rand -hex 32)" > .env
chmod 600 .env

export URL_INPUT_KV_ID=<provisionの出力>
npm run deploy -- --secrets-file .env
```

初回だけブラウザでWorker URLを開き、setup tokenを入力してpasskeyを作る。あとはAndroidのブラウザメニューからinstallし、共有シートでURL Inputを選ぶ。

## 運用上の注意

- passkeyのRP IDはdeployしたhostに結び付く。`url-input.<account>.workers.dev` で登録したpasskeyは、別のworkers.dev hostや独自ドメインへ移したあとは使えない。移した場合は再登録が必要。
- credentialは1個だけに制限している。端末を変えるときはKVの `user:owner` と `credential:<id>` を消してから、setup tokenで登録し直す。
- `SETUP_TOKEN` は初回登録後もsecretとして残す。登録済み状態では使えないが、credentialを消したあとの再登録に必要になる。
- `SESSION_SECRET` をrotateすると既存sessionは全部無効になる。
- consumer、DLQ監視、LLMによる下読みはこの実装には入っていない。これは入力側だけの本番化である。

## 確認済み

- `npm run typecheck`
- `npm run build`
- `npm run deploy:dry-run`
- `cf dev` で `GET /health`、HTMLのsecurity headers、未認証 `POST /api/urls` の401、不正 `Origin` の403、setup tokenによるregistration options発行
- Chrome DevTools Protocolのvirtual authenticatorで、passkey登録、logout後のlogin、フォームからのURL送信を確認
- `/share?title=...&text=...` で共有text中のURL抽出、IndexedDB outbox経由の送信、同じ共有内容reload時の二重送信防止を確認
- 実アカウントで `npm run provision` を実行し、`url-events`、`url-events-dlq`、HTTP pull consumer、`url-input-auth-kv` を作成
- 実アカウントで `npm run deploy -- --secrets-file .env` を実行し、`https://url-input.podhmo.workers.dev` へdeploy。bindingに `AUTH_KV`、`EVENTS_QUEUE`、`SESSION_SECRET`、`SETUP_TOKEN` が出た
- deployed URLで `GET /health`、HTMLのsecurity headers、manifestのWeb Share Target、`GET /api/auth/state` の `registration_required: true`、未認証 `POST /api/urls` の401、不正 `Origin` の403を確認
- Android実機からpasskey認証と共有送信を行い、`url.research.requested` eventがproduction Queueへ入ることを確認。このとき初期UIのform残りで同じ内容が2件入ったため、共有targetではformを埋めないUIへ修正して再deployした
- 修正版について、share targetでは `#url-input` / `#note-input` が空のままであること、同じshare reopenで重複送信されないこと、manual formが従来どおり送信後にclearされることをローカルPWAで確認

Android実機のoffline状態からの復帰感と、端末変更時のpasskey再登録はまだ未確認である。
