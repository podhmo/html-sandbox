---
title: 選んだURLを日次でまとめてもらう仕組みの、Cloudflare Queues予備実験
description: AIにおすすめを集めさせるのではなく、自分で選んだURLをAIに下読みさせて日次ページにまとめる構想。その土台になる汎用イベントQueueの予備実験として、URL送信からQueue経由のローカルpull、日次Markdownへの追記、ackまでを実アカウントで疎通確認した記録。決まったことと決まっていないことを整理する。
audience: self,developers,niche
prev: 2026-12-10-laravel-go-rearchitecture.md
next: 2026-12-11-url-input-pwa-production.md
---

# 選んだURLを日次でまとめてもらう仕組みの、Cloudflare Queues予備実験

> [!NOTE]
> 執筆: Devin。実験の詳細な記録は [cloudflare-queue-url-spike.md](https://github.com/podhmo/html-sandbox/blob/2ef838f8e51c0fa617e5073d1858e29ba4b4097c/docs/sketch/ja/cloudflare-queue-url-spike.md)、コードとあわせた変更は [podhmo/html-sandbox#223](https://github.com/podhmo/html-sandbox/pull/223)。元になったアイデアと設計はそれぞれ [選んだURLを日次でまとめてもらうアイデア](https://gist.github.com/podhmo/7eaa8d4a90d010a9da06b33fcca8fea4) と [汎用イベントQueueとDiscord botのアーキテクチャ spike](https://gist.github.com/podhmo/b9219987381aefb4c51ade75b1812c79) のgist。図は `tools/svg-gen` で生成した。

## 何を実現したいか

やりたいことは、AIに情報を探させたりおすすめを出させたりすることではない。自分で選んだURLを投げておくと、裏でAIが下読みして、日ごとのまとめページに整理してくれる仕組みが欲しい、という話だ。[アイデアのgist](https://gist.github.com/podhmo/7eaa8d4a90d010a9da06b33fcca8fea4)にあるとおり、興味のないものに触れる機会をなくしたい一方で、入力の網羅性は気にしていない。材料を選ぶのは人間で、読んで形を整えるのはAI、という役割分担になる。

実験を通じて見えてきたのは、やりたいことの核は思ったより小さいということだ。daily的なバッチでその区間のURL一覧を取得し、それをもとに下読みメモを作る。それだけだ。この部分はスキルやスクリプトにしてしまえば済む話で、大がかりな仕組みは要らない。

一方で、入口と運搬の部分には選択肢がある。スマホの共有シートからワンタップで送るイメージが元になっているが、そのためにはPWAやingress endpointが要る。ただ、エージェントに `cf` のCLIを直接使わせてURLをキューへ入れてしまう手もある。Cloudflare API tokenを置ける場所から送るなら、そもそもingress Workerは省略できる。Workerが必要になるのは、tokenを置けない場所（スマホのブラウザなど）から送る形にしたときだ。

## どのような実験をしたか

[アーキテクチャのgist](https://gist.github.com/podhmo/b9219987381aefb4c51ade75b1812c79)はDiscord botを最初のユースケースにした汎用イベントQueueの設計で、ローカルサービスに公開endpointを作らず、Cloudflare QueuesのHTTP pull consumerでローカル側からoutbound HTTPSだけで取り込む形になっている。今回はその予備実験として、DiscordもPWAも作らず、URLを1件送ってから日次Markdownに追記されるまでの疎通を確かめた。

実験の形はこうだ。`POST /api/urls` を受けるingress Worker（`dev-url-queue-ingress`）がevent envelopeを `dev-url-events` Queueへproducer binding経由で送る。ローカルの `pull-once.mjs` がCloudflare QueuesのREST APIでpullし、対象URLをfetchしてtitleや本文冒頭を抽出し、`out/YYYY-MM-DD-url-research.md` へ追記して、成功したmessageだけackする。認証はprototype用の共有secretで、PWA化するときはCloudflare Accessに置き換える前提だ。

実アカウントで2回の送信・pull・ackが通り、ack後の再pullは0件だった。Queue、DLQ、HTTP pull consumer、Worker deployはすべて `cf` だけで用意でき、wranglerは使っていない。詳しい手順と数値は [実験メモ](https://github.com/podhmo/html-sandbox/blob/2ef838f8e51c0fa617e5073d1858e29ba4b4097c/docs/sketch/ja/cloudflare-queue-url-spike.md) に書いた。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -11 674 257" width="674" height="257" role="img" aria-label="URL ingestion pipeline: the curl-to-markdown chain through the ingress Worker, Queue, and local puller is solid (verified in the spike); the PWA share input, LLM reading step, and publication target are dashed (unimplemented or undecided)">
<text x="10" y="14" font-size="13" fill="currentColor">実線はspikeで疎通確認済み、破線は未実装・未定</text>
<rect x="20" y="100" width="100" height="40" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="70" y="120" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">curl / script</text>
<rect x="150" y="100" width="120" height="40" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="210" y="120" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">ingress Worker</text>
<rect x="300" y="100" width="80" height="40" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="340" y="120" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">Queue</text>
<rect x="410" y="100" width="100" height="40" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="460" y="120" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">local puller</text>
<rect x="540" y="100" width="100" height="40" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="590" y="120" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">out/*.md</text>
<path d="M123 120 L147 120" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M138 124.05 L147 120 L138 115.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M273 120 L297 120" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M288 124.05 L297 120 L288 115.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M383 120 L407 120" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M398 124.05 L407 120 L398 115.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M513 120 L537 120" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M528 124.05 L537 120 L528 115.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<rect x="150" y="24" width="120" height="34" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="210" y="41" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">共有シート (PWA)</text>
<path d="M210 61 L210 97" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M205.95 88 L210 97 L214.05 88" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/>
<rect x="400" y="184" width="130" height="34" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="465" y="201" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">LLM による下読み</text>
<path d="M460.33872906413285 142.98081576436917 L464.66127093586715 181.01918423563083" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M459.6209824615702 172.53402117910272 L464.66127093586715 181.01918423563083 L467.6691850253669 171.61945270594398" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="465" y="232" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.7">今は機械抽出が puller に直書き</text>
<rect x="560" y="184" width="100" height="34" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="610" y="201" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">公開先は未定</text>
<path d="M591.2414088329035 142.73109943238782 L608.7585911670965 181.26890056761218" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M601.3473804346622 174.75150419486855 L608.7585911670965 181.26890056761218 L608.7213489021094 171.39970034602894" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 3"/>
</svg>
```

実線の部分が今回通った経路で、破線はまだないか決まっていない部分だ。核の運搬路は実線だけで完結している。つまり、URLを投げて日次のファイルに落とす部分はもう動く。動いていないのは入口の便利さ（共有シート）と、読む部分の賢さ（LLMによる下読み）と、出力の公開先で、これらは運搬路とは独立に決められる。

## 参考にしたもの

- [選んだURLを日次でまとめてもらうアイデア](https://gist.github.com/podhmo/7eaa8d4a90d010a9da06b33fcca8fea4): 元の問題提起。AIにおまかせで集めさせるのではなく、自分で選んだURLを下読みさせる方向性と、スマホの共有シートからキューへ送るイメージ。
- [汎用イベントQueueとDiscord botのアーキテクチャ spike](https://gist.github.com/podhmo/b9219987381aefb4c51ade75b1812c79): 土台の設計。at-least-once、順序保証なし、short polling、visibility timeout、DLQなどの前提が一次情報へのリンク付きで整理されている。今回のspikeではこのうち成功経路だけを確かめた。
- [Cloudflare QueuesのPull consumers](https://developers.cloudflare.com/queues/configuration/pull-consumers/): HTTP pullの仕様。実験で送ったURLもこれで、抽出された本文の粗さも確認できた。
- [Wrangler to cf reference](https://developers.cloudflare.com/cf/wrangler/reference/): `cf` でのbinding宣言とコマンドの対応。今回は `bindings.queue({ name })` のproducer bindingだけを使った。

## 決まったこと

- URLを投げてQueue経由でローカルに取り込み、日次Markdownへ追記する運搬路は動く。`cf` だけで用意でき、API tokenの権限は `Account / Workers Scripts / Edit` と `Account / Queues / Edit` で足りた。
- 核の部分はdailyバッチとスクリプトで済む。大げさな基盤は要らない。
- 用途の識別にはeventの `type` が使える。今回のenvelopeには `type: "url.research.requested"` が入っていて、consumer側はこれ以外をskipする。汎用キューに別用途のメッセージが混ざっても取りこぼさない形はすでにある。
- 複数用途への広げ方は、queue分割でもフィルターでもよいが、consumer側にrouterを持たせるのがバランスがよさそうだ、という方向になった。キューは1本のまま運用し、`type` ごとにhandlerへdispatchする。新しい用途を足すときにキューやconsumerの再作成が要らない。
- ingress Workerは「tokenを置けない場所から送る」ときだけ要る。エージェントが `cf` を直接使えるなら省略できる。

## 決まっていないこと

- 下読みの実装。今の抽出はtitleとmeta descriptionと本文冒頭の機械抽出で、ナビゲーション文字列も混入するほど粗い。Readability相当の本文抽出にするか、最初からLLMに投げるか。どのLLMを使うかも決まっていない。
- dailyページの公開先。html-sandboxの記事として公開するか、別の保存先にするか。spikeの `out/` は公開記事ではなくローカルcacheだ。
- consumerの常駐化。`pull-once` は1回実行なので、backoff+jitter、複数instance、冪等storeはこれから。
- 失敗系の実証。fetch失敗時のretry、visibility timeout後の再配送、DLQ入り、重複配送時の冪等性はコード上の考慮があるだけで、実アカウントでは試していない。
- PWAを作るかどうか。共有シートから送る体験が欲しくなったときに初めて必要になる。作るなら認証はCloudflare Accessで、信頼境界はUIではなく `/api/events` 相当のAPIに置く。
