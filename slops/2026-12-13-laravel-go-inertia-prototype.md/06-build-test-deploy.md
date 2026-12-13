# build/test/deployは別の生き物になった

Inertia化のdiffで最も質量が大きいのはGoでもReact component本体でもなく、frontend buildと検証配線である。[podhmo/go-classic-mpa-sample#171](https://github.com/podhmo/go-classic-mpa-sample/pull/171) では79 files、11,691 insertionsの差分があり、その中には `package.json`、`package-lock.json`、Vite設定、React pages/components、component test、Go feature test補助、asset配信が含まれる。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="6 -4 690 390" width="690" height="390" role="img" aria-label="classic deployではGo templatesとembedded staticがsingle binaryになりgo testとhomemade storybookで検証される。Inertia prototypeではGo handlersとReact/TypeScriptが別々にbuildされ、zatudan binaryとpublic/buildを合わせたartifact bundleになり、Go feature testsに加えてvitestとfixture galleryが必要になる対比図">
<text x="16" y="18" font-size="12" fill="currentColor" opacity="0.7">classic deploy / verify</text>
<rect x="24" y="48" width="125.5" height="44" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="86.75" y="63.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">Go + templates</text>
<text x="86.75" y="76.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">+ embedded static</text>
<rect x="292" y="48" width="110.64999999999999" height="44" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="347.325" y="70" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">single binary</text>
<rect x="522" y="48" width="131" height="44" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="587.5" y="63.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">go test</text>
<text x="587.5" y="76.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">homemade storybook</text>
<path d="M152.5 70 L289 70" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M280 74.05 L289 70 L280 65.95" fill="none" stroke="currentColor" stroke-width="1.6"/>
<path d="M405.65 70 L519 70" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/><path d="M510 74.05 L519 70 L510 65.95" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/>
<text x="16" y="142" font-size="12" fill="currentColor" opacity="0.7">Inertia prototype deploy / verify</text>
<rect x="24" y="172" width="92.5" height="44" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="70.25" y="187.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">Go handlers</text>
<text x="70.25" y="200.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">props DTO</text>
<rect x="24" y="250" width="125.5" height="44" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="86.75" y="265.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">React / TS</text>
<text x="86.75" y="278.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">TanStack Markdown</text>
<rect x="292" y="172" width="116.69999999999999" height="44" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="350.35" y="194" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">zatudan binary</text>
<rect x="292" y="250" width="125.5" height="44" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="354.75" y="265.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">public/build</text>
<text x="354.75" y="278.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">manifest + chunks</text>
<rect x="522" y="204" width="147.5" height="56" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="595.75" y="225.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">artifact bundle</text>
<text x="595.75" y="238.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">binary + public/build</text>
<rect x="522" y="304" width="164" height="44" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="604" y="319.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">Go feature tests</text>
<text x="604" y="332.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">vitest / fixture gallery</text>
<path d="M119.5 194 L289 194" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M280 198.05 L289 194 L280 189.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M152.5 272 L289 272" fill="none" stroke="#D55E00" stroke-width="1.5"/><path d="M280 276.05 L289 272 L280 267.95" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<path d="M411.54428772872495 194.95395351890156 L519.1557122712751 231.04604648109841" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M509.33501183458316 232.02397435817238 L519.1557122712751 231.04604648109841 L511.91068633561736 224.34439749061505" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M420.3017607359625 270.9275556991531 L519.1982392640375 233.07244430084688" fill="none" stroke="#CC79A7" stroke-width="1.5"/><path d="M512.2407568622933 240.07215419693688 L519.1982392640375 233.07244430084688 L509.34515725000676 232.50740020983818" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<path d="M596.3028656051506 262.948616560803 L603.4471343948494 301.051383439197" fill="none" stroke="currentColor" stroke-width="1.3" stroke-dasharray="4 3"/><path d="M597.8079052223137 292.95190232374136 L603.4471343948494 301.051383439197 L605.7691699364817 291.45916518983483" fill="none" stroke="currentColor" stroke-width="1.3" stroke-dasharray="4 3"/>
<text x="24" y="374" font-size="10" fill="currentColor" opacity="0.6">the extra box is small in the diagram but large in operations</text>
</svg>
```

## npm/Viteが入った

[`package.json`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/package.json) には少なくとも次が入った。

```json
"scripts": {
  "dev:vite": "vp dev",
  "build": "vp build",
  "types:check": "tsc --noEmit",
  "test:components": "vitest run",
  "check": "vp check"
},
"dependencies": {
  "@inertiajs/react": "^3.8.0",
  "@inertiajs/vite": "^3.8.0",
  "@tanstack/markdown": "^1.2.1",
  "react": "^19.3.0",
  "react-dom": "^19.3.0",
  "typescript": "^5.9.3"
}
```

classic zatudanでは、frontend dependencyはrepo内のsmall static filesで済み、Go binaryへembedできた。Inertia modeでは、React、Inertia、Vite、TanStack Markdown、TypeScript、Vitest、browser test補助を含む dependency surfaceが入る。`package-lock.json` だけで大きな差分になる。

これは「frontendが多少増えた」ではなく、supply chain、cache、CI、更新方針、review負荷が増える。npm auditやlockfile reviewをどうするか、Renovate的な更新をどう扱うか、Node versionをどこで固定するか。classic repoにはなかった運用問題である。

## 初回HTMLはshellになった

Inertia modeのHTML rootは [`resources/views/app.html`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/views/app.html) である。

```html
<!DOCTYPE html>
<html lang="{{index .Props "locale"}}">
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <link rel="stylesheet" href="{{staticURL "app.css"}}">
        {{viteReactRefresh}}
        {{vite "resources/js/app.tsx" (print "resources/js/pages/" .Component ".tsx")}}
        {{.Head}}
    </head>
    <body>
        {{.Body}}
    </body>
</html>
```

ここで `{{.Body}}` は完成した画面HTMLではない。Inertiaのroot divと `data-page` JSONを含むshellである。初期HTML自体は小さくなる場合がある。実際の比較では、Laravel SSR issue list initial HTMLが8,687 bytes、issue detailが13,654 bytesだったのに対し、Inertia shellはそれぞれ4,610 bytes、5,842 bytesだった。

しかし見せかけの軽さである。初回表示にはJS assetsが必要で、issue listで367,102 bytes、issue detailで394,430 bytesのJS assetsが記録された。gzipやcacheで転送量は減らせても、parse/execute costとdependency sizeは残る。classic initial HTMLは少し大きいが、それ自体が読める画面である。

## public/buildはembedされていない

classic static assetsは [`resources/static.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/static.go) でembedされている。

```go
//go:embed static
var staticFS embed.FS
```

ここには gzip済みasset、ETag、version query、module import rewritingなどがある。single binary deployの重要な部品だった。

Inertia/Vite assetsは違う。同じファイルで `BuildHandler` は `public/build` をdiskからserveする。

```go
func BuildHandler() http.Handler {
    return buildHandler("public/build")
}
```

repo-local handlerはかなり真面目で、`os.OpenRoot` を使い、immutable `/build/assets/` へ長いcache headerを付け、gzipが小さい時だけprecompressed variantを返し、encoding-specific ETag、`Vary: Accept-Encoding`、HEAD/range対応を `http.ServeContent` へ任せる。これで転送効率はかなり改善した。

ただしdeployment単位は改善しない。deploy artifactはGo binaryではなく、Go binary + `public/build` になる。`public/build/manifest.json`、chunk、CSS、sourcemap類を揃えて配置する必要がある。upstream laravel/goがFS-backed Vite buildやasset servingを提供すればembed化できるかもしれないが、少なくともprototype時点ではrepo独自adapterを作るべきではないという判断だった。

## /build routingは明示が必要だった

Inertia modeでも classic fallbackがunknown pathを握っているため、`/build` は自動ではserveされない。実際に初版で `/build/assets/app-*.js` が404やclassic fallbackへ落ち、Reactが起動しない問題になった。そのため Inertia enabled時だけ `/build/{path...}` routeを明示している。

assetが取れない時の症状は分かりにくい。HTTP statusとしてはshellが200で返り、HTML上は `data-page` もある。しかしJSが404ならReactは起動せず、ユーザには空白または未適用のshellに見える。network logを見ないと「server pageが返っているのに画面が出ない」状態になる。これはclassic MPAにはない故障形である。

## asset version mismatchはprotocolの自己修復

Inertiaではasset versionをserverとclientが照合する。manifestやentryのversionが変わると、古いbrowser tabからのInertia visitは `409` + `X-Inertia-Location` へ変換され、full reloadで新assetへ誘導される。

これは便利だがdeployのatomicityを代替しない。immutable filenameの旧assetをすぐ消すと、旧HTMLを持つclientがJSを取れない。逆にmanifestだけ新しくしてprocessがcacheしていると、serverは旧versionを返し続ける。restartやblue/green、asset保持期間、CDN invalidationを考える必要がある。single binary時代は「binaryを置き換える」に多くを集約できたが、Inertia modeではfileセットの整合性がdeploy問題になる。

## CSPはproductionでは緩めなかった

zatudanの固定軸の1つはstrict CSPだった。Inertia prototypeでもproduction CSPを緩めず、dev時だけ条件付きで変える設計になった。

[`support/securityheaders`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/support/securityheaders/securityheaders.go) では、Vite dev serverの `public/hot` がある時だけnonceを生成し、`ApplyViteDev` がscript/connect/styleのloopback originやwebsocketを許可する。productionではnonce依存を増やさず、strict CSPを維持する。

この判断は小さくない。React/Vite開発ではdev serverのHMR websocket、React refresh、style注入が必要になる。productionとdevでCSPが違うと、devだけ通ってproductionで壊れる可能性がある。逆にproductionを緩めると元のsecurity postureを失う。ここではdev-only relaxationに限定することで、production invariantを守った。

## testの中心が増えた

classicでは Go testsと homemade storybook が強かった。template rendering、form flow、fragment、CSP、DOM構造をserver側中心に確認できた。

Inertia modeではそれだけでは足りない。prototypeで追加・拡張された verification loopは大きく3系統ある。

### Go feature tests

[`tests/feature/inertia_test.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/tests/feature/inertia_test.go) はserver contractを確認する。例えば issue listなら、

```go
client.Get("/w/default/issues").AssertOK().
    AssertInertia("Issues/Index").
    AssertProp("workspace.slug", "default").
    AssertProp("appUrls.home", "/")
```

のように、返るcomponent名とpropsをassertする。filter/pagination URL、version conflict redirect、CSRF mismatch、draft cleanup cookie、flash notice ID、gzip `/build` route、partial reloadのprops subset、middleware non-coverageもここで見る。

これは強い。server側の世界ではtemplate HTMLを見る代わりにprops contractを見ればよい。ただし、実際にReactがそれを正しく描くかは分からない。

### component tests

`vitest` + browser mode的な検証が増えた。Markdown renderer、editor preview、AppLayout toast、issue detailのinline edit、SSE hook、error bag、confirm dialogなどを対象にする。`npm run types:check`、`npm run check`、`npm run test:components` が確認コマンドに入る。

ここで重要なのは、UI verificationの正がGo server testからReact testへ一部移ることである。Go型はprops生成までは守るが、TSX内の条件分岐やDOM accessibilityはTypeScript/React側で見る必要がある。

### fixture gallery / browser harness

homemade storybookはGo templateを直接見る前提だったため、React componentには使えない。代わりに [`vite.config.ts`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/vite.config.ts) にdev-only `inertiaFixtureServer` を入れ、`fixtures.html` から複数fixtureへ行けるようにした。delayed POST 303、one-time result token、synthetic delete endpoint、network error、HTTP exceptionなどを再現する。

これは失われたhomemade storybookの代替として有用だが、完全な復活ではない。fixtureはcomponent単位やInertia client harnessを見るにはよい。しかしclassic storybookのように Go template と production CSS/JS の組み合わせをserverなしで高速に眺める回路とは違う。design iterationの触感も変わる。

## payloadだけを見ると判断を誤る

実測値だけを並べると次のようになる。

| response | bytes |
| --- | ---: |
| Laravel SSR issue list initial HTML | 8,687 |
| Laravel SSR issue detail initial HTML | 13,654 |
| Laravel SSR issue list fragment | 3,204 |
| Inertia issue list initial shell（data-page込み、JS assetを除く） | 4,610 |
| Inertia issue detail initial shell（同上） | 5,842 |
| Inertia issue list X-Inertia visit JSON | 3,968 |
| Inertia issue detail X-Inertia visit JSON | 5,094 |
| Inertia issue list `issues` only partial reload | 1,444 |
| Inertia issue list初回に必要なJS assets合計 | 367,102 |
| Inertia issue detail初回に必要なJS assets合計 | 394,430 |

2回目以降のpage JSONやpartial reloadは小さい。これはInertiaの利点である。しかし初回asset costがあり、さらにassetはcacheできる一方でparse/executeする必要がある。classicもfragment GETはあるが、初回HTMLだけで意味のある画面が成立する。

単純なbytes勝負ではなく、「どの瞬間に何を転送し、どこでrenderするか」を見る必要がある。

## verification loopの失われ方

prototype終盤でも、React側の検証はGo側より遅く壊れやすい。Vite build、typecheck、lint、component test、browser harness、server feature testの組み合わせになる。fixtureが増えるほどcoverageは上がるが、homemade storybook時代の単純さではない。

これはInertiaやReactの欠点というより、CSR-onlyへ移ることの必然的な代償である。HTMLをserver testだけで見られる世界から、server props contractとclient renderingの2層をverifyする世界へ移った。

## deploy/test/buildの結論

この章の結論は明快である。Inertia prototypeは動くが、build/test/deployの形は古典的SSRと別物になった。

- build artifactはbinary + `public/build`
- asset servingはdisk-backedで、single binary deployは失われる
- asset version mismatchはInertia protocolが一部自己修復するがdeploy設計は必要
- production CSPは維持できたが、dev-only例外が増えた
- Go feature testはprops contractを強く見られる
- React rendering、state、accessibilityはcomponent/browser testが必要
- homemade storybook相当のdesign verification loopは縮退した

つまり「serverを残す」ことはできても、「repoの運用形を保つ」ことはできなかった。ここが採否判断へ効いてくる。
