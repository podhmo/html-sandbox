# 比較するとInertiaは中間案だがzatudanの正ではなかった

Inertia prototypeの結論は「作れなかった」ではない。作れた。だからこそ、比較と採否判断が意味を持つ。ここでは simple classic SSR、Laravel Go classic SSR、Inertia CSR、simple SPA を並べる。

## 4系統の違い

| 系統 | serverの役割 | browserの役割 | 強み | 弱み |
| --- | --- | --- | --- | --- |
| simple classic SSR | routing、domain、HTML、validation、static | form POSTと少しのenhancement | 単純、no-JS、single binary、browser native | 大きくなると構成が崩れやすい |
| Laravel Go classic SSR | framework route/model/action/session + HTML | form POST、fragment、SSE、small ES modules | Laravelらしい住み分け + classic性 | rich client stateには向かない |
| Inertia CSR | routing、domain、props、validation、redirect | React rendering、state、navigation execution | server URL/POSTを残したままReact UI | JS必須、build/test/deploy複雑化 |
| simple SPA | JSON API、auth token/CORS等 | routing、rendering、data fetch、state | client表現力が高い、APIをproduct化できる | API境界とclient状態管理が増える |

Inertiaはたしかに中間である。SPAほどserverをAPI化しない。classic SSRほどbrowserを薄くしない。server routeを残したままReactを使いたい時に、かなり自然な位置を占める。

## Inertiaが強かった点

prototypeを通して見えた長所は具体的である。

### browser専用JSON APIを作らずに済む

POST endpoints、validation、auth、CSRF、redirect-after-postを再利用できた。Reactが `fetch` でJSON APIを叩き、client側でerror shapeを解釈し、routingとdata invalidationを管理する構造にはならなかった。serverがsession authとform validationを持ち続ける。

### URL-drivenなままReactへ行ける

filter、pagination、detail URL、workspace URLはserver生成である。`<Link>` や `<Form method="get">` を使ってもURL queryが残るので、画面状態をshareable URLとして扱える。SPAでrouter stateへ寄せすぎると失われがちな性質を保てた。

### partial reloadは軽い

SSE hintに対して `router.reload({ only: [...] })` すると、必要propsだけを取得できる。issue listの `issues` only partial reloadは1,444 bytesで、full page JSONより小さい。fragment HTMLより小さい場合もある。長時間開く画面では意味がある。

### Laravel Goらしいresource handlerが活きる

`IndexInertia`、`ShowInertia`、`CreateInertia` は新しいrendering adapterだが、POSTやaction/modelは resource-oriented structureをそのまま使う。PR166で作った構成はInertiaでも腐らなかった。これは前回リアーキテクチャの成果でもある。

## Inertiaが弱かった点

長所はあるが、zatudanの固定軸と衝突した。

### JS必須になる

CSR-only prototypeではJSなしで画面が成立しない。Inertia SSRを入れればinitial renderは改善するが、mutationやruntime costは別問題である。zatudanのclassic axesでは、これは大きい。

### build/test/deployが重い

npm/Vite/React/TypeScript/Vitestが入り、deploy unitはbinary + `public/build` になった。Goだけのsingle binaryと比べると、CI、依存更新、artifact整合、asset cache、dev/prod差異の管理が増える。

### client state semanticsが増える

inline edit version pin、draft、flash notice dedup、SSE echo suppression、error bag、partial reload raceなど、classicではdocument lifecycleが吸収していた問題をReact stateとして設計する必要がある。server-driven navigationでも、client runtime設計はSPAに近い。

### server HTML verificationが縮退する

Go feature testはpropsを見られるが、見た目やaccessibilityはReact/browser testへ移る。homemade storybookの代替はfixture galleryになりつつあるが、成熟度和開発文化はまだ違う。

## なぜ採用しなかったのか

[`docs/ja/decisions.md`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/docs/ja/decisions.md) の結論は、production migration先としてInertia + Reactを採用しない、だった。production browser UIは引き続き Laravel SSR + `X-Partial` + SSE invalidationを正にする。

理由は単純な好き嫌いではない。zatudanで固定していた価値と、Inertia化で得られる価値の重さが違った。

zatudanで重かったものは次である。

- classic SSRとno-JS form POST
- progressive enhancement
- strict CSP
- small embedded static assets
- single binary deploy
- homemade storybookによる高速なUI検証
- server HTMLとして直接testできること

Inertiaで得たものは次である。

- React componentによるUI表現力
- client navigationの滑らかさ
- partial reloadの小ささ
- editor previewの即時性
- server URL/POST/validationを残したままReact化できること

後者は価値がある。しかし現時点のzatudanは、複雑なclient stateや即時UI responseを必要とするほどのproduct requirementがない。issue trackerとしてはclassic SSRでも十分速く、SSE + fragmentでlive updateも成立している。そこへReact runtimeとdeploy/test複雑化を入れる理由が弱い。

## SPAと比べるとどうか

[podhmo/go-spa-sample](https://github.com/podhmo/go-spa-sample) は別の比較軸である。SPA化するとAPI境界が明確になり、frontendはfree-standing appになる。それはそれで学びが多い。しかしserver form validationやPRGは使えず、client router、API data fetching、loading/error state、auth tokenやCORSなどの設計が必要になる。

Inertiaはその点でかなり楽である。server URLとPOST actionを残せる。逆にSPAほどclient appとして独立しない。これは欠点ではなく位置づけである。browser-first productやoffline state、rich client interactionsを重視するならSPAが向く。server monolithのままReact componentを使いたいならInertiaが向く。zatudanのclassic axesを重視するなら、どちらでもなくLaravel SSRが向く。

## 再評価条件

完全に否定ではなく、再評価条件は記録されている。主なものは3つある。

1. advanced client stateがproduct requirementになる。例えば複雑な同時編集、offline queue、drag and drop中心の操作、大きなinteractive editorなど
2. upstream laravel/go frameworkがFS-backed Vite build/asset servingを提供し、single binaryまたはそれに近いdeployへ戻せる
3. React verification loopが追いつく。component test、fixture gallery、accessibility test、CI時間がclassic storybookと同じくらい回しやすくなる

これらが揃うなら、Inertiaはかなり合理的である。少なくともzatudanでは、server側をAPI化せずにReactへ行く方法としては筋がよいことをprototypeが示した。

## この実験が残したもの

採用しない結論でも、PR171には残る価値がある。

### protocol理解が具体化した

「Inertia」という語を曖昧に使わず、initial shell、page JSON、partial reload、asset version、redirect semantics、error propsを具体例で見られた。仕様を読むだけでなく、zatudanのauth/validation/SSE/markdownに当てたことが大きい。

### server reuse boundaryが分かった

再利用できるのはroute path/name、POST actions、validation、session、CSRF、models/actions、SSE hints。再利用できない、または別実装が必要なのはHTML rendering、template view model、fragment-first UX、storybook、static JS、server markdown rendering。この境界は今後他のfrontend実験でも使える。

### Laravel Goらしさがfrontend非依存だと確認できた

PR166のresource-oriented structureはInertiaでも有効だった。むしろ、`IndexInertia` のようなadapterが薄く済んだのは、GET page assemblyとPOST mutation、actions/modelsが分かれていたからである。Laravel GoらしさはReactありきではなく、server application構成の話として成立している。

### 失ったものの勘定科目が見えた

single binary、no-JS、storybook、Markdown parity、small dependency、mental model。これらは「なんとなく重い」ではなく、どのコストで戻せるかを分けられる。将来React系を採用する時も、同じ勘定科目で判断できる。

## まとめ

Inertia prototypeは成功した失敗案である。成功したのは、Laravel Goらしいserver structureを保ったままReact UIを動かし、POST/validation/session/CSRF/SSEをかなり再利用できた点である。失敗案なのは、zatudanが守りたいclassic axesに対して、得られるUI利益がまだ小さかった点である。

ここで重要なのは「失敗」を悪い意味で使っていないことだ。作ってみなければ、Inertiaがどこまでserver-drivenで、どこからSPA的client設計になるかは分からなかった。作った結果、中間案の座標がはっきりした。server URL/POSTは残るが、DOM/state/build/deployはclient寄りになる。この事実だけでも、274 commitsと11k行超の差分には意味があった。
