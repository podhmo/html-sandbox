# 失ったものは種類ごとに復旧costが違う

「失ったもの」を感情ではなく回復可能性で分けたい。Inertia化で消えたものには、設計上は復活できないもの、実装コストを払えば戻せるもの、既に別形で部分的に戻っているものがある。

## 1. no-JS mutationとinitial readability

最も大きいのは no-JS mutation である。Inertia modeでは JavaScript が必須。root HTMLはshellで、client runtimeが起動しないと一覧も詳細も表示されない。form submitも `<Form>` 経由でこそ意味を持つ。

これはコストを払えば復活できるか。部分的にはできる。選択肢は大きく2つある。

1. Inertia SSR serverを入れて initial HTMLをserver-side renderingする
2. no-JS browser向けにclassic fallbackへ切り替える

ただし1はCSR-only prototypeの外であり、Node/Bun/Deno的なSSR runtime、serverとclient componentのSSR compatibility、asset/server lifecycleを必要とする。2は `ZATUDAN_FRONTEND` 切替をbrowser capabilityに応じて行う設計になり、cookie negotiationやSEO/no-JS経路のacceptanceを増やす。どちらも高コストである。

さらにSSRしてもmutationは難しい。初回HTMLは見えても、React `<Form>` がno-JS browserで既存POST endpointと完全互換に動くよう、全formをprogressive enhancement可能な構造へ戻す必要がある。現状のprototypeはそこを目標にしていない。つまり「お金をかければ何とかなる」が、「Inertiaの良さを残したまま同じ完成度で戻す」はかなり重い。

## 2. single binary deploy

classic zatudanはstatic assetsをembedし、SQLite fileと合わせて小さくdeployできる形だった。Inertia modeでは `public/build` が必要になり、deploy unitがbinary + directoryへ変わった。

これは比較的復活しやすい部類である。実装コストを払えば、Vite outputをembed FSへ読み替えるadapterを作れる。gzip、ETag、immutable cache、manifest resolutionもrepo内に寄せられる。

ただしprototypeの判断では、このadapterをrepoで自前実装しないことにした。upstream laravel/goがFS-backed Vite build/asset servingを提供するならそちらを使いたい。自前adapterは単にembedするだけでは済まず、manifest version、dev/prod切替、asset immutable semantics、cache consistency、frameworkのInertia helperとの整合を抱える。技術的には可能だが、所有したくない層である。

したがって復旧costは中程度だが、upstream待ちという性格が強い。repo独自でやれば戻るが、負債になる。

## 3. homemade storybook

classicでは Go template、CSS、small ES modulesをapp DBなしで確認するhomemade storybookが強かった。デザイン担当者がHTML/CSS/JSを触り、server implementationより先に見た目を試せる。回帰testもGoで書ける。

Inertia React化でこれは失われた。代替としてfixture galleryやvitest browser/component testsが入った。しかし同じではない。

- storybook対象: server-rendered HTML + static assets
- fixture gallery対象: React component + Inertia harness
- storybookの作者: Go/template/CSS/JSを触る人
- React fixtureの作者: TypeScript/React componentを触る人

コストをかければStorybook.jsや類似環境を入れて復活できる。または現在のfixture galleryを育て、design token、component states、accessibility checksを増やせる。しかし「Go templateのstorybook」そのものはproduction UIがReactへ移った以上、正ではなくなる。復活できるのはcomponent development loopであって、元の所有構造ではない。

この意味で失われたのはツール1つではなく、「UIをserver HTMLとして触る文化」である。

## 4. server-rendered HTML authority

classicではserver HTMLが正だった。SEOというより、読めるHTML、form POST、fragment、CSP、accessibility構造をserver側で一度に検査できた。

Inertiaではserverが正なのはdata contractまでである。DOMはReactが作る。したがってaccessibilityもserver HTML testだけでは不十分になり、React component/browser testが必要になる。同じラベル、aria属性、focus移動、dialog挙動をclient側で再確認する。

これは復活というより検査の置き換えである。SSRを入れればinitial HTMLのauthorityは一部戻るが、client hydration後のDOMはやはりReactの責任である。Inertiaの利点を活かす限り、server-only検証へ完全には戻らない。

## 5. small ES modulesと依存の少なさ

classic static JSは小さく、dependency surfaceも小さかった。Inertia modeではReact ecosystemが入る。npm lockfile、Vite plugin、TypeScript config、Vitest、Playwright的な検証、package更新が増える。

これは仕様上戻らない。Reactを使う以上、Reactとbuild toolchainは必要である。軽量なpreactやvanilla web componentsへ寄せる選択はあるが、それはInertia React prototypeではなく別実験である。

ただし依存管理のコストは減らせる。dependencyを必要最小限に保ち、ui component libraryやstate management libraryを入れない。server-generated URL、server validation、`<Form>`、`<Link>` を使い、client data fetching libraryを増やさない。prototypeもその方向で、TanStack Queryのようなclient cache layerは入っていない。これは重要な境界である。

## 6. View TransitionsとSpeculation Rulesなどbrowser native enhancement

classic zatudanはbrowser nativeの enhancementを試す場でもあった。View Transitions、Speculation Rules、`X-Partial`、small ES modulesはserver HTMLを活かす方向だった。

Inertia client navigationではdocument navigationが減るため、browser native MPA enhancementの効き方が変わる。View Transitionはclient runtimeがDOM updateを制御する世界では別のhookが必要になる。Speculation RulesもInertia visitを普通のlink prefetchと同じようには扱えない。少なくとも単純には効かない。

これも完全には復活しない。Inertiaのclient navigationを使う以上、document navigationの最適化は減る。代わりにInertia progress、polling/prefetch、React transitionなどclient側の機能を使う。失うというより、最適化レイヤがbrowser standardからframework runtimeへ移る。

## 7. template中心のserver-side i18n簡単さ

classic templateでは `t` やmessage helperがその場でlocalized stringへアクセスできた。Inertiaでもlocale/message catalog自体はserverに残ったが、必要なkeyをpropsへ列挙する必要が出た。漏れるとraw keyがUIに出る。

これは復旧可能である。実際にmessage catalog coverage testを入れてかなり改善した。さらにコストをかければ、TSX参照を静的解析して自動生成する、keyをtypedにする、serverがpage component名から必要catalogを決める、といった仕組みを作れる。

ただしtemplate時代の暗黙性は戻らない。propsとしてserializeされる以上、送る範囲を明示する必要がある。復活できるのは漏れ検知であって、zero-cost abstractionではない。

## 8. Markdown byte parity

goldmark renderingを正にしていた時代のbyte-level parityは失われた。client rendererは十分に近いが、entity、HTML edge、emphasis順序、serialization差が残る。

これはコストをかければかなり詰められる。goldmark fixtureをclient parity harnessへ継続的に食わせ、差分ごとにparser extensionやtransformerを書けばよい。あるいはserver goldmark HTMLを送るstranglerへ戻すこともできる。

しかし後者はclient rendererを正にする利点を捨てる。前者はMarkdown実装の専門作業になる。zatudanの利用頻度やMarkdown機能の重要性に対して、どこまでやるかは費用対効果である。

## 9. fragment endpointとX-Partialの中心的役割

`X-Partial` とfragment GETはInertia clientでは使わない。endpoint自体はclassic比較用に残ったが、React UIの正ではない。SSEもfragment refetchではなくpartial reloadへ変わった。

ここは部分的に前進でもある。partial reloadは必要propsだけを取り、fragment HTMLより小さい場合がある。しかしfragment endpointはserver HTMLとして独立にtest可能で、no-JS/JS両方の progressive enhancementに乗っていた。Inertia partial reloadはInertia client専用である。

復活させたければ、Inertia modeでもfragment endpointsを保持し続ければよい。実際prototypeは削除していない。ただしそれはReact UIから必要とされない保守対象になる。残すか削るかは、classic fallbackをproduction parallel productとするかで決まる。現状は比較baselineなので残っている。

## 10. シンプルなmental model

最後に、見えにくいが大きいものとして mental model がある。classic zatudanは server HTML + form POST + PRG + fragment enhancementで説明できた。Inertia prototypeでは、server route/actionは残るが、それに加えてprops DTO、shared props、page props merge、partial reload、asset version、React state、error bag、flash notice、cause token、client markdown、fixture harnessを理解する必要がある。

このcostは特定fileの復活では消えない。SSRやembed adapterやstorybookを戻しても、Inertia + Reactのmental modelは残る。新規contributorや未来の自分が触る時の理解costである。

## 復旧costの分類

| 失ったもの | 復旧可能性 | 主なcost | 備考 |
| --- | --- | --- | --- |
| no-JS mutation / readability | 低〜中 | SSR runtime、fallback negotiation、form redesign | CSR-only実験の外 |
| single binary deploy | 中〜高 | embed Vite adapter、manifest/cache整合 | upstream提供が望ましい |
| homemade storybook | 中 | React component design loop整備 | 元の形ではなく代替になる |
| server HTML authority | 低 | SSR + hydration test、browser verification | client DOM責任は残る |
| small ES modules依存の少なさ | 低 | framework/build依存は不可避 | 依存追加を最小化はできる |
| browser native MPA enhancement | 低〜中 | client runtime用の再実装 | 単純には効かない |
| i18n props列挙の簡単さ | 高 | typed keys、coverage test、generator | 既に一部改善済み |
| Markdown byte parity | 中 | parser/transformer差分詰め | 実用parityはかなり確保 |
| fragment/X-Partial中心性 | 高だが意味が薄い | endpoints保持と二重保守 | Inertia clientは使わない |
| シンプルなmental model | 低 | 構造そのもの | 追加概念が残る |

## 「コストをかければ復活できる」の正確な意味

ここまで見ると、多くのものは理論上復活できる。ただし復活には2種類ある。

1. 同じ機能価値を新しい形で取り戻す。例: storybook的なcomponent loop、single binary deploy、Markdown parity
2. 元の設計前提そのものを取り戻す。例: no-JS mutation、server HTML authority、small dependency browser enhancement

Inertia + Reactを採用したままでは、1はかなり可能だが2は難しい。だから「失ったものはコストをかければ復活できる」は半分だけ正しい。個別機能は復活する。しかし、失ったものの中にはInertia化の定義そのものに由来する前提変更が含まれている。それを完全に戻すなら、Inertiaを採用しないという判断に近づく。
