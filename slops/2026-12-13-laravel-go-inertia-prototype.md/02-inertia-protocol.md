# Inertia protocolはfragment置換ではなかった

[podhmo/go-classic-mpa-sample#170](https://github.com/podhmo/go-classic-mpa-sample/pull/170) は実装PRではない。`docs/sketch/ja/inertia-rewrite.md` を追加し、Laravel Go v0.3.0、application skeleton、Inertia React/Vite package、TanStack Markdown、SPA fork `go-spa-sample` を調べた検討レポートである。このPRの段階で重要だったのは、Inertiaを何だと思うかを修正したことである。

## X-Partialの代替品ではない

zatudanの classic SSR では、browserは最初から使えるHTMLを受け取る。JavaScriptがある時は form POST に `X-Partial` を付け、serverがHTML fragmentを返す。SSEも内容を持たない invalidation hint で、clientは fragment endpointを再取得してDOMを差し替える。serverは常にHTMLを組み立てる側である。

Inertiaではこのモデルが変わる。初回GETでは root HTMLが返るが、その中身は完成した画面HTMLではなく、Reactを起動するshellと `data-page` に埋め込まれた page JSONである。2回目以降のInertia visitでは、serverはHTMLではなく page JSONを返す。serverはURL、handler、validation、redirectを持ち続けるが、画面のDOMはReactが作る。

したがって `X-Partial` を `inertia` へ置き換えるという説明は狭すぎる。実際には次が同時に変わる。

- HTML renderingの所有者: Go templateからReact componentへ
- navigation: document reloadからInertia visitへ
- form submit: browser form + PRGからInertia `<Form>` + redirect followingへ
- live update: fragment refetchからpartial reloadへ
- frontend build: なし、または小さいES modulesからVite + npm dependency treeへ
- test: Go template/storybook中心からGo feature test + React component test + browser検証へ
- deployment: embedded static assetsを持つsingle binaryから `public/build` を持つartifact bundleへ

この認識が PR170 の結論の土台だった。

## CSR-onlyは最初から自明ではなかった

初期レポートでは、CSR-onlyで速く試すか、no-JS mutationやSSRを要件に残すかを未決事項にしていた。これが review comment で明確に決まった。podhmoのコメントは、目的が次の3系統を試した上での「SPAとの中間」を評価することにあると明示した。

1. simpleな古典的SSR
2. laravel-goを利用した古典的SSR
3. simpleなSPAである [podhmo/go-spa-sample](https://github.com/podhmo/go-spa-sample)

つまり Inertia実験は、no-JSの製品要件を守るための移行ではない。server-driven なReact画面遷移が、古典的SSRとSPAの間でどこに位置するかを測る実験である。ここで CSR-only が決まった。

この決定は実装をかなり単純にした。Inertia SSR server、Node process、`bootstrap/ssr`、no-JS mutation fallbackを成功条件から外せる。一方で失うものも明確になった。Inertia modeではJSが必須であり、assetが欠けるとHTTP 200なのにReactが起動しないinert shellになりうる。classic系はfallback productというより、比較baselineとして残ることになった。

## このrepoで進める判断もコメントで固定された

実験場所も最初は分岐があった。[podhmo/go-spa-sample](https://github.com/podhmo/go-spa-sample) のように別repoへ分ける案はある。しかし、目的が3系統の中間比較なら、同じ action/model/route/validation を共有できるこのrepo内でやるほうが差分を測りやすい。review commentでも「現状はこのリポジトリでやるつもりだった。go-spa-sampleのように分ける案もある」とされ、現状はこのrepoで進める方針になった。

その結果、`ZATUDAN_FRONTEND=inertia` という startup-scoped な切替が生まれた。これは製品機能としての runtime mode ではなく、同じbackendを保ったまま classic line と Inertia line を比較するための実験装置である。実際の実装でも [`support/inertiaexp.Enabled`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/support/inertiaexp/inertiaexp.go) は環境変数だけを見る。

## Markdownはclient-sideへ寄せる判断になった

もう1つの大きな方向転換が Markdown だった。初期案では、移行期間はserver-rendered HTMLをpropsへ入れる選択肢もあった。しかし review comment で「markdownは全部クライアントサイドの方が二重実装が起きにくいのでは？」と指摘され、`@tanstack/markdown` を使う方向が検討された。

調査の結果、`@tanstack/markdown` 1.2.1 は table、task list、strikethrough、callout、React renderer、URL filtering、inline extension を持つことが確認された。zatudan固有の `#N` issue linkification も custom inline parserで作れる。hard wrapも inline AST transformで再現できる。こうして、CSR-onlyなら Markdown rendering も client-side rendererを正にする方針になった。

この判断は prototype の成果と残課題の両方を生む。成果として、表示本体と editor preview が同じ `IssueMarkdown` componentを使える。server `/preview` endpointに頼らずlocal previewできる。一方で goldmark との完全な byte parity は失われ、raw HTML、autolink、entity decoding、indent edge、unterminated HTML blockといった小さい差を個別に追う必要が出た。詳細は [Markdown renderingはserverからbrowserへ移った](#05-markdown-client-paritymd) で扱う。

## URL生成はserverへ残した

Reactへ移ると、serverの named route をclientから直接呼べない問題が出る。Laravel PHPではZiggyが有名だが、review commentでは「今はziggyよりWayfinderみたい？調べて」と指摘された。調査結果は、Laravel PHP + InertiaではたしかにWayfinder寄りで、build時にtyped TypeScript functionsを生成し、`{url, method}` を `<Link>` や `<Form>` へ渡せる。しかしWayfinder本体はComposer/PHP artisan/Laravel PHP router introspection依存で、Laravel for Goからそのまま使えるものではなかった。

そこで初期実験は server-generated URL props を採用した。handlerが `routepath` で作った URLを `urls` としてReactへ渡す。layout共通URLは `appUrls`、page resource URLは `urls` という名前空間に分けた。後で実際に起きた問題が、page propsとshared propsが同じ `urls` keyを持つとpage側がshared側を置き換えることだった。初版ではlayoutのlogin/register/localeリンクが `undefined?next=...` になった。Inertiaの props merge semanticsを知らないと見つけにくい、小さいが典型的な罠である。

root URLにも差があった。frameworkのhome routeはtrailing slashなしabsolute rootとして生成され、browser-relative conversionでは空pathになる。空のまま `href=""` へ入れるとcurrent documentを指すため、`/` へ正規化する必要があった。URL生成をserverへ残す判断は正しかったが、表現の端は個別に処理が必要だった。

## protocol上の409は異常とは限らない

Inertiaでは通常の303 redirectをvisitへ変換するだけでなく、fragment付きredirectやasset version mismatchで409が現れる。prototypeでは、コメント投稿後の `#comment-N` 付きredirectがInertia visit中に `409` + `X-Inertia-Redirect` へ変換され、clientが最終的にfragment付きURLへ着地した。asset version mismatchでは `409` + `X-Inertia-Location` になりfull reloadへ戻る。

network logだけ見るとエラーに見えるが、これはprotocolの一部である。特に asset version mismatch は、buildとserver restartがずれたdeployで古いbrowser pageを新しいversionへ引き戻す自己修復である。ただし「自己修復できる」ことと「deployのatomicityが要らない」ことは別である。immutable filenameの旧assetを消すと旧HTMLが壊れるし、manifest cacheを持つprocessはrestartされるまで旧manifestを見る。deploymentの話は [build/test/deployは別の生き物になった](#06-build-test-deploymd) に譲る。

## 調査PRが決めたこと

PR170時点の重要な合意は、後の実装をほぼそのまま規定した。

- 実験はCSR-only。JS必須を許容する
- 現状はこのrepoで進める。別repo化は比較選択肢として残す
- action/model/POST/PRGは最初は再利用する
- GET page renderingだけを `web.View` から `inertia.Render` へ置き換える
- vertical sliceはauth/workspacesだけでなくissues coreまで含める
- SSE endpointは残し、fragment GETだけをpartial reloadへ置き換える
- Markdownはclient-side rendererを正にする
- server-generated URLを初期の正にする
- SSR server、no-JS mutation維持は今回の成功条件にしない

ここまで決まると、実装自体は「Laravel Go backendの上にReact frontendを被せる」というより、「同じbackend contractを保ったまま、GET renderingとbrowser runtimeの所有者を入れ替える」作業になる。次章ではその実際のコード差分を見る。
