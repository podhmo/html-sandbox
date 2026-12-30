---
title: 選んだURLを日次でまとめる仕組みの、入力側を一人モバイル用に本番実装した
description: Cloudflare Queuesの予備実験に続き、URL入力側をAndroid一人用のPWAとして本番実装した記録。PWA+Web Share Target、passkey、IndexedDB outboxを選んだ理由、却下した代替案、完成した部分と未完の部分、ユースケース由来のUIのこだわりを整理する。
audience: self,developers,niche
prev: 2026-12-11-url-queue-daily-notes.md
next: 2026-12-12-css-dead-code-investigation.md
---

# 選んだURLを日次でまとめる仕組みの、入力側を一人モバイル用に本番実装した

> [!NOTE]
> 執筆: Devin。前回は [選んだURLを日次でまとめてもらう仕組みの、Cloudflare Queues予備実験](2026-12-11-url-queue-daily-notes.md)。今回の実装は [podhmo/html-sandbox#225](https://github.com/podhmo/html-sandbox/pull/225)、運用寄りの詳細は `docs/sketch/ja/url-input-pwa-production.md` に書いた。図は `tools/svg-gen` のcolorful optionで生成した。

## 前回から何が進んだか

前回のspikeでは、URLをevent envelopeにしてCloudflare Queuesへ入れ、HTTP pull consumerでローカルへ取り込み、日次Markdownへ追記するところまでを実アカウントで確かめた。ただし入口は `curl` と共有secretのprototypeで、スマホの共有シートから使う形は破線のままだった。

今回はその破線のうち、入力側だけを本番実装にした。`workers/url-input` というWorkerを新しく作り、Androidの共有シートから開けるPWA、passkey認証、sessionとCSRF、IndexedDBのoffline outbox、QueueとKVを用意するprovisioning scriptを入れた。さらに実アカウントへdeployするところまで行った。consumer側、LLMによる下読み、daily公開には手を付けていない。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -11 828 335" width="828" height="335" role="img" aria-label="URL input production status: Android share and manual form flow through the PWA outbox, passkey-protected worker, and url-events queue as solid production pieces; the production consumer, LLM reading, and daily publication remain dashed; a thin branch shows the spike-only puller and local markdown proof">
<text x="10" y="14" font-size="13" fill="currentColor">太い実線は今回実装、細い実線はspike確認済み、破線は未完</text>
<path d="M330 11 L368 11" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<text x="374" y="15" font-size="10" fill="currentColor">本番入力</text>
<path d="M450 11 L488 11" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="494" y="15" font-size="10" fill="currentColor">spike確認</text>
<path d="M575 11 L613 11" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="619" y="15" font-size="10" fill="currentColor">未完</text>
<rect x="20" y="48" width="118" height="36" rx="8" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<text x="79" y="66" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">Android共有</text>
<rect x="20" y="132" width="118" height="36" rx="8" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<text x="79" y="150" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">manual form</text>
<rect x="182" y="82" width="132" height="52" rx="8" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<text x="248" y="102" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">PWA</text>
<text x="248" y="117" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.75">IndexedDB outbox</text>
<rect x="360" y="82" width="126" height="52" rx="8" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<text x="423" y="102" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">url-input Worker</text>
<text x="423" y="117" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.75">passkey + CSRF</text>
<rect x="532" y="82" width="104" height="52" rx="8" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<text x="584" y="108" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">url-events</text>
<path d="M140.47868202842264 67.69001047392453 L179.52131797157736 94.30998952607547" fill="none" stroke="#3B82C4" stroke-width="2.5"/><path d="M169.80375774651134 92.58617884267244 L179.52131797157736 94.30998952607547 L174.36678602610755 85.89373736593132" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<path d="M140.47868202842264 148.30998952607547 L179.52131797157736 121.69001047392453" fill="none" stroke="#3B82C4" stroke-width="2.5"/><path d="M174.36678602610755 130.10626263406868 L179.52131797157736 121.69001047392453 L169.80375774651134 123.41382115732756" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<path d="M317 108 L357 108" fill="none" stroke="#3B82C4" stroke-width="2.5"/><path d="M348 112.05 L357 108 L348 103.95" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<path d="M489 108 L529 108" fill="none" stroke="#3B82C4" stroke-width="2.5"/><path d="M520 112.05 L529 108 L520 103.95" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<rect x="682" y="48" width="132" height="40" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="748" y="68" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">production consumer</text>
<rect x="682" y="132" width="132" height="40" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="748" y="152" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">LLMの下読み</text>
<rect x="682" y="216" width="132" height="40" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="748" y="236" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">daily公開</text>
<path d="M638.8780965047138 107.15350102802535 L701.1219034952862 88.84649897197465" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M693.6303875933106 95.27142616926224 L701.1219034952862 88.84649897197465 L691.344840368979 87.50056560653496" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<path d="M748 91 L748 129" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M743.95 120 L748 129 L752.05 120" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<path d="M748 175 L748 213" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M743.95 204 L748 213 L752.05 204" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<rect x="500" y="178" width="112" height="38" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="556" y="197" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">spike puller</text>
<rect x="500" y="254" width="112" height="38" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="556" y="273" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">out/*.md</text>
<path d="M582.3893735234205 136.53098446319632 L557.6106264765795 175.46901553680368" fill="none" stroke="#E69F00" stroke-width="1.5"/><path d="M559.0256768810029 165.70171640383242 L557.6106264765795 175.46901553680368 L565.8593349316329 170.05040789059703" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<path d="M556 219 L556 251" fill="none" stroke="#E69F00" stroke-width="1.5"/><path d="M551.95 242 L556 251 L560.05 242" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="556" y="310" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.75">spikeでは機械抽出まで疎通</text>
</svg>
```

図の太い実線が今回実装した入力路だ。前回確認したspikeのpull経路は細い実線で残しているが、あれは本番consumerではない。本番consumer、LLMの下読み、daily公開は依然として破線である。つまり「URLを手元からQueueへ入れる」部分は本番に近い形になり、「それを読んで毎日の成果物にする」部分はまだない。

## 何を実装したか

実装したものは大きく3つある。

1つ目は入力UIだ。PWAのmanifestにWeb Share Targetを書き、Androidの共有シートから `/share` を開けるようにした。共有の `url` だけでなく `text` の中にURLが混ざっていても最初のHTTP(S) URLを取り出す。共有シートが使えない環境や開発時のために、手動入力formも同じ画面に置いた。

2つ目はローカルoutboxだ。入力されたURLはまずIndexedDBへ入り、オンラインかつ認証済みなら `/api/urls` へ送られる。送信済みならoutboxから消え、失敗したら残る。同じ共有内容をreloadしても二重送信しないよう、共有文字列のhashと `client_event_id` をlocalStorageに残す。consumer側の冪等性を実装するまでは、少なくとも入口で明らかな重複を増やさないようにした。

3つ目は認証とAPI境界だ。初回だけsetup tokenを入れてpasskeyを作り、以後はそのpasskeyでloginする。`/api/urls` はsession cookieだけでは通さず、CSRF token、exact `Origin`、Fetch Metadata、JSON schema、簡易rate limitを見る。event envelopeはspikeと同じ `type: "url.research.requested"` なので、将来のconsumerは入力側の実装詳細ではなくeventの型を見ればよい。

運用面では、`npm run provision` が `url-events`、`url-events-dlq`、HTTP pull consumer、passkey保存用のKV namespaceを作る。secretは `SESSION_SECRET` と `SETUP_TOKEN` の2つで、リポジトリには入れない。

## なぜPWA + Web Share Targetにしたか

入力方法の候補はいくつかあった。

| 代替案 | 利点 | 今回却下した理由 |
| --- | --- | --- |
| 手動でURLをコピペするだけ | 実装がほぼ要らない | モバイルではコピペのたびにアプリ切り替えが重く、毎日使う入口にしにくい |
| bookmarklet | ブラウザだけで完結する | Androidではbookmarkletの起動導線が弱く、共有シートほど自然ではない |
| native app / TWA | 共有シートとの相性はよい | 1人用途に対してビルド、署名、配布のコストが大きすぎる |
| `cf` CLIやCloudflare API直接送信 | ingress Worker自体を省略できる | API tokenをモバイルブラウザに置きたくない |
| PWA + Web Share Target | 共有シートから開けて、offline cacheやoutboxも持てる | installと実機確認が必要だが、用途に対して一番小さい |

前回の記事でも「tokenを置けない場所から送るときだけingress Workerが要る」という整理をした。今回の対象はまさにモバイルブラウザなので、Workerを置く判断になる。native appまでは要らないが、共有シートに出ることは体験の核なので、PWAがちょうどよい。

## なぜpasskeyにしたか

認証の候補は、prototypeの共有secret、Cloudflare Access、passkey、そして認証なしだった。認証なしは論外としても、他にはそれぞれ理由がある。

| 代替案 | 利点 | 今回の評価 |
| --- | --- | --- |
| 共有secret | 実装が一番小さい | tokenの保管と漏洩時の効力が強すぎる。spike用であって本番入力には置きたくない |
| Cloudflare Access | 組織的な認証・端末制約・監査に向く | 独自ドメインやAccess側の設定が前提になりやすく、1台だけのために持ち込むには重い |
| passkey | 秘密鍵がサーバーへ来ず、モバイルの生体認証に乗れる | RP IDがhostに結び付く制約はあるが、1人・1台なら小さく閉じる |
| 認証なし + obscure URL | 実装は最小 | URLが漏れたら誰でも書き込める。公開internetに置くものではない |

passkeyにしたのは「強い認証が欲しいから」というだけではない。今回はユーザー管理そのものを消したかったからだ。アカウントを作らず、emailもpasswordも持たず、credentialは1個だけ。初回setup tokenは「この端末を所有者の端末として登録する一度きりの合鍵」で、以後は使わない。一人用だからこそ、ユーザー選択やアカウント切り替えのUIを最初から作らないで済む。

代償もある。passkeyのRP IDはdeployしたhostに結び付くので、`url-input.<account>.workers.dev` で登録したcredentialは別hostへ移すと使えない。端末を変えるときもKVのcredentialを消して登録し直す。複数人サービスなら面倒だが、一人用なら運用手順として許容できると判断した。

## iconはSVGだけにした

最初は定石どおり `icon-192.png` と `icon-512.png` を置いていた。ただ、一人Android向けなら `icon.svg` だけで足りるはずではないか、という疑問が出たので調べ直した。

結論として、この用途ではSVGだけにした。[web.devのmanifest解説](https://web.dev/articles/add-manifest) や [MDNのinstallable解説](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable) は192pxと512pxのiconを要求すると書く。一方でweb.devは、Chromium系はSVG iconをsupportするが未対応browser向けにraster fallbackを推奨するとも書く。ここだけ読むと悩ましいが、Chromiumの実装を見るともう少し具体的だ。[installable_evaluator.cc](https://chromium.googlesource.com/chromium/src/+/main/components/webapps/browser/installable/installable_evaluator.cc) では、installable判定に必要なiconはpurpose `any`、正方形、144px以上または `sizes: "any"` とある。[manifest_icon_selector.cc](https://chromium.googlesource.com/chromium/src/+/main/third_party/blink/common/manifest/manifest_icon_selector.cc) ではinstallable iconとしてPNG/SVG/WebPが対象で、SVGは要求sizeへrasterizeされる。

Android側で気になるのはWebAPKだが、SVG iconでinstallに失敗していた問題は2023年の [Chromium commit f9fe5dc](https://chromium.googlesource.com/chromium/src/+/f9fe5dc98edd81566b4c09e5b167e47409d195d6) で修正済みだった。さらに手元のChrome 156では、`sizes: "any"` のSVGだけを持つmanifestで `Page.getInstallabilityErrors` が空だった。実装をSVGだけへ変えたあとも、local `cf dev` とdeployed URLの両方でinstallability errorは空だった。negative controlとして存在しないPNGだけを指定した場合には `no-acceptable-icon` になったので、チェック自体が無条件成功なわけではない。

したがって、manifestのiconは `/icon.svg`、 `sizes: "any"`、 `type: "image/svg+xml"`、 `purpose: "any maskable"` の1つだけにした。PNG file、PNGをbase64でWorkerへ埋め込むコード、service worker cache内のPNG参照も消せた。一般公開してbrowserやOSを幅広く支えるならPNG fallbackを残すだろうが、対象が所有者1人の現行Android Chromeなら、この削り方で十分だと判断した。maskableについては、Androidのadaptive iconで外周がcropされうるので、重要な絵柄は [maskable iconのsafe zone](https://web.dev/articles/maskable-icon) に入れる必要がある。これはSVG化とは別の話だが、今回はopaqueな全面背景に加えて、中央のX markがsafe zoneへ収まるよう少し小さく調整した。

## 一人モバイル用途だからこそ入れたUIのこだわり

UIは一般的なSaaSの管理画面ではなく、「思いついた瞬間に投げてすぐ閉じる」ためのものにした。

まず、入力の成功をサーバー送信成功と同一視しない。モバイルでは地下鉄や電波の悪い場所があり、共有シートから来たときに「送れませんでした」と言われるだけなら入力体験が壊れる。そのためローカルoutboxへの保存を第一の成功にし、画面には待機件数を出す。送信はオンラインかつ認証済みのときにflushする。Background Syncまでは入れていないが、共有targetは開いた時点でflushするので、一人用途ではまず十分だと考えた。

次に、共有直後の画面で余計な選択をさせない。共有された `text` からURLを抽出してoutboxへ入れ、可能なら即送信する。初期版では共有内容をmanual formにも残していたが、実機で「すでに送信済みなのにSaveを押せる」画面になり、同じ内容が2件Queueへ入った。そこで共有targetではformを埋めず、受け取ったURLをnoticeに表示するだけに変えた。manual formは手動入力専用にする。noteはoptionalで、書きたいときだけ書く。URLを選ぶ一覧やタグ付けやフォルダ選択は入れない。入力の網羅性ではなく、選んだものを摩擦なく入れることが目的だからだ。

それから、二重共有やreloadを敵にしない。モバイルでは共有シートの反応が悪いと同じ操作を繰り返しがちだし、ブラウザのreloadも起きる。同じ共有内容なら「already sent」と表示して止める。完璧な冪等性はconsumer側でも必要だが、入口で明らかな重複を止めるのは安い。

見た目は1列で、幅は最大620px、buttonは46px以上、safe-area insetを考慮し、light/dark両対応にした。装飾より、片手で押しやすいことと、共有直後に状態が読めることを優先している。文言も「Signed in」「waiting」など状態表示中心で、説明は一番下に置いた。毎日使う画面では、最初の数回だけ説明があればよい。

最後に、manual formを残した。共有シートはinstall後でないと使えず、開発時や別ブラウザでは使えない。手動formがあるだけで、共有targetが壊れていても入力経路全体は止まらない。一人用だからこそ冗長な管理機能は要らないが、入力不能になるsingle point of failureは避けたい。

## 完成したもの、未完成のもの

「実装した」と「運用が完成した」は分けて考える必要がある。

| 状態 | 範囲 |
| --- | --- |
| 実装済み | PWA UI、Web Share Target、manual form、IndexedDB outbox、共有重複防止、passkey登録/login/logout、session+CSRF+Origin検査、rate limit、Queue送信、provision script、deploy手順、SVG-only icon |
| ローカル検証済み | typecheck、build、deploy dry-run、security headers、未認証401、不正Origin 403、virtual authenticatorでのpasskey登録/login、manual送信、share抽出、reload時の重複防止、offline outbox、service worker cacheからのshell表示、SVG-only manifestのinstallability check |
| 実施済みの運用 | 実アカウントへのprovisionとdeploy、secret upload、`https://url-input.podhmo.workers.dev` の外部確認、Android実機からのpasskey認証と共有送信、SVG-only icon版の再deployとdeployed installability check |
| まだ実機未確認 | 実機でのoffline状態からの復帰感、再installや端末変更時のpasskey UX |
| 未完の本体 | production consumer、retry/backoffの運用、DLQ確認、冪等store、本文抽出、LLMの下読み、daily公開先 |

特に重要なのは、今回完成したのは入口だけだということだ。前回のspikeでQueue transportは通ったが、それは本番consumerができたという意味ではない。本番consumerでは少なくとも、`source + principal + client_event_id` などをキーにした冪等性、retry backoff+jitter、DLQの確認、本文抽出、日次Markdownへの保存を考える必要がある。これは `TODO.md` に残した。

## 実装して見えたこと

小さい個人ツールでも、ブラウザに置く以上は認証とCSRFの話から逃げられない。逆に言うと、対象が一人ならユーザーや組織の概念を持ち込まずに済む。passkey + 1 credential + setup tokenという形は、公開サービスではなく「自分の端末を1台だけ登録する」という用途にかなりよく合う。

また、offline対応も全部を高級にする必要はない。Background Syncやsync managerまで入れると複雑になるが、今回欲しかったのは「共有した瞬間に失わない」ことだった。IndexedDB outboxと、開いたときのflushで核心は押さえられる。完璧な配信保証はQueue側のat-least-onceとconsumer側の冪等性が担うべきで、PWA側は入力を失わないことに集中する。

次の大きな分岐はconsumer側だ。spikeのpullerは成功経路を確認するためのもので、今のままでは失敗時の再試行や重複排除を運用できる形ではない。入力側がeventに `client_event_id` を入れるようになったので、consumer側の冪等キーは作りやすくなった。入口ができたことで、ようやく「読む側」を本番化する土台が見えた、という段階である。
