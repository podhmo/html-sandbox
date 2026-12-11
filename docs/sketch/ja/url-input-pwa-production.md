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

クライアント側は、共有された `url` か `text` から最初のHTTP(S) URLを取り出す。`text` にURL以外の文章が入っていてもよい。同じ共有内容をreloadしても増えないよう、共有内容のhashとclient-sideの `client_event_id` をlocalStorageに残す。

## セキュリティ上の境界

- 登録済みpasskeyはWorkers KVに保存する。保存するのはcredential ID、public key、counter、transports、device metadataで、秘密鍵はサーバーに来ない。
- sessionはHMAC-SHA256で署名したrandom CSRF token付きcookie。`HttpOnly`、`Secure`（https時）、`SameSite=Lax`、30日間。
- `/api/urls` はsession cookieだけでは通さず、JSON body、exact `Origin`、same-originのFetch Metadata、`x-csrf-token` を要求する。
- passkey認証とURL入力にはKVを使った固定window rate limitを入れる。KVなので競合に対して厳密なatomic counterではない。公開サービスではなく、乱用を止める最低限のものとして入れている。
- setup tokenとsession secretはCloudflare Worker secretに置く。リポジトリには入れない。
- HTMLにはCSPを付ける。外部scriptやinline scriptは使わない。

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

Android実機の共有シートとinstall prompt自体は、deploy後に実機で確かめる必要がある。
