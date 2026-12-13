---
title: InertiaにするとserverのままReactになるが、失うものも大きかった — Laravel GoアプリのCSR prototype
description: podhmo/go-classic-mpa-sample PR #170/#171 を差分ベースで読む長文記録。Laravel Goらしい routes/handlers/actions/models 構成を保ったまま GET rendering だけ Inertia + React へ移すと、URL/POST/validation/session/CSRF/SSE は再利用できる一方、html/template、no-JS mutation、single binary、homemade storybook、server-rendered Markdown をどう失うかを整理する。
prev: ../2026-12-13-css-cascade-layers.md
next: ../2026-12-13-declscope-flat-package.md
---

# InertiaにするとserverのままReactになるが、失うものも大きかった — Laravel GoアプリのCSR prototype

> [!NOTE]
> 執筆: Devin。前回の [Laravel Goを入れたら構成ごと変わった](../2026-12-10-laravel-go-rearchitecture.md) の続編。対象は [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample) の open PR [podhmo/go-classic-mpa-sample#170](https://github.com/podhmo/go-classic-mpa-sample/pull/170) と [podhmo/go-classic-mpa-sample#171](https://github.com/podhmo/go-classic-mpa-sample/pull/171)。2026-12-13 時点では両方とも open で、#170 は調査レポート、#171 はその上に積まれた CSR-only prototype。コード参照は merge 前なので `devin/inertia-csr-prototype` branchへのリンクにしている。図は `tools/svg-gen` の colorful オプションで生成した。

この文書は、Inertia + React 化を「SPA化」とひとくくりにせず、Laravel Go 側のコードが実際にどう変わったかを追う記録である。主題は2つある。1つは server-driven な画面遷移として何が再利用できたか。もう1つは、その再利用と引き換えに何を失ったかである。

## 最初に結論

[podhmo/go-classic-mpa-sample#171](https://github.com/podhmo/go-classic-mpa-sample/pull/171) の prototype は技術的には成立した。`ZATUDAN_FRONTEND=inertia` で起動すると、issues、auth、workspaces の vertical slice が Inertia + React として動く。URL、POST endpoint、actions、models、validation、session、CSRF、SSE endpoint はかなり残った。browser 専用の JSON API を新しく作らずに済んだのは、Inertia の利点をそのまま使えた部分である。

ただし、成立したことと採用できることは違う。この repository が固定軸にしている no-JS mutation、single binary deploy、Go template中心の homemade storybook、古典的 SSR とは衝突が大きい。2026-12-13 時点の結論も「production migration先としては採用しない」である。Inertia は失敗したのではなく、試したことで境界がはっきりした。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="6 -2 656 374" width="656" height="374" role="img" aria-label="Inertia化でもroute names、POST actions、models、validation、session、CSRF、SSE hintsはserver spineに残る一方、GET rendering、page transport、fragment更新、small ES modules、markdown renderingがReact側へ移り、npm/Vite/public/build/component testsという新しい機械が必要になる図">
<text x="16" y="20" font-size="12" fill="currentColor" opacity="0.7">what moves and what stays</text>
<rect x="34" y="52" width="270" height="212" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="54" y="78" font-size="12" fill="#3B82C4">server spine stays</text>
<text x="54" y="108" font-size="11" fill="currentColor">route names + URLs</text>
<text x="54" y="138" font-size="11" fill="currentColor">POST actions / PRG</text>
<text x="54" y="168" font-size="11" fill="currentColor">models / actions / validation</text>
<text x="54" y="198" font-size="11" fill="currentColor">session / CSRF / auth</text>
<text x="54" y="228" font-size="11" fill="currentColor">SSE invalidation hints</text>
<rect x="382" y="52" width="270" height="212" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="402" y="78" font-size="12" fill="#E69F00">edge moves to React</text>
<text x="402" y="108" font-size="11" fill="currentColor">GET html/template → props DTO</text>
<text x="402" y="138" font-size="11" fill="currentColor">full HTML → page JSON</text>
<text x="402" y="168" font-size="11" fill="currentColor">fragment GET → partial reload</text>
<text x="402" y="198" font-size="11" fill="currentColor">small ES modules → components</text>
<text x="402" y="228" font-size="11" fill="currentColor">server markdown → client markdown</text>
<rect x="226" y="304" width="292.1500000000002" height="58" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="372.0750000000001" y="325.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">new required machinery</text>
<text x="372.0750000000001" y="340.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">npm / Vite / public/build / component tests</text>
<path d="M307 158 L379 158" fill="none" stroke="#E69F00" stroke-width="1.6"/>
<path d="M517.049993057002 266.9995834201188 L518.1000069429982 330.0004165798812" fill="none" stroke="#00A876" stroke-width="1.5" stroke-dasharray="5 4"/><path d="M513.9005901548319 321.06915694647745 L518.1000069429982 330.0004165798812 L521.9994653891526 320.93417569257207" fill="none" stroke="#00A876" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="335" y="84" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">same URLs</text>
<text x="520" y="292" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">the moved edge pulls in tooling</text>
</svg>
```

## このbundleの読み方

順番には意味がある。

1. [laravel-goらしさはInertia以前の問題だった](#01-laravel-go-shapemd): upstream [laravel/go](https://github.com/laravel/go) の application skeleton と `writing-laravel-go-apps` skill が示す routes/handlers/actions/models/services/resources/database/tests 構成を確認し、前回 bundle の PR166 後の状態を短く固定する。
2. [Inertia protocolはfragment置換ではなかった](#02-inertia-protocolmd): PR170 が調べた Inertia の実際、CSR-only 決定、server-generated URL、client-side markdown の方針を追う。
3. [GETだけがReactへ行き、POSTはserverへ残った](#03-routes-and-handlersmd): `routes/web.go`、Inertia用GET handler、props DTO、shared props、mutation handlerの小さなadapterを差分から読む。
4. [static JSの仕事はReact stateとの戦いへ変わった](#04-react-state-and-ssemd): progressive enhancement の scripts が `<Form>`、`<Link>`、React hooks/components へ置き換わり、SSE、draft、version conflict、toast、confirm dialogがどう再実装されたかを見る。
5. [Markdown renderingはserverからbrowserへ移った](#05-markdown-client-paritymd): goldmark から `@tanstack/markdown` + custom extensions への移行、parityが取れた部分と残った差を整理する。
6. [build/test/deployは別の生き物になった](#06-build-test-deploymd): Vite、`public/build`、CSP、gzip/ETag、asset version、component test、fixture gallery、single binary喪失を扱う。
7. [失ったものは種類ごとに復旧costが違う](#07-what-was-lostmd): no-JS、single binary、storybook、server HTML authority、dependency surface、browser native enhancementを分けて、コストをかければ戻せるものと設計上戻らないものを分ける。
8. [比較するとInertiaは中間案だがzatudanの正ではなかった](#08-comparison-and-decisionmd): simple classic SSR、Laravel SSR、Inertia CSR、SPAを並べ、最終判断と再評価条件を読む。
9. [理解度チェック](#09-comprehension-checkmd): 選択式クイズで全体を復習する。

## ここで言う「元のコード」

この bundle で「元のコード」と言う時は、文脈に応じて2段階ある。

1. Laravel Go導入前の `net/http` + `internal/web` + `internal/store` + `html/template` の classic MPA。
2. 前回 bundle の [podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) 後の、Laravel Goらしい `routes`/`handlers`/`actions`/`models`/`resources/views` 構成。

今回の主な比較対象は後者である。つまり、「Goのserver applicationとしてはLaravelっぽいままなのに、画面の出し方だけが大きく変わる」という状態を見る。ただし失ったものを考える時は、前者の single binary や progressive enhancement の原点にも戻る。

## 一次情報として見たもの

この記事は PR description の写しではなく、次を読んだ結果をまとめている。

- [podhmo/go-classic-mpa-sample#170](https://github.com/podhmo/go-classic-mpa-sample/pull/170) の review comments と [`docs/sketch/ja/inertia-rewrite.md`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/docs/sketch/ja/inertia-rewrite.md)
- [podhmo/go-classic-mpa-sample#171](https://github.com/podhmo/go-classic-mpa-sample/pull/171) の diff、[`docs/sketch/ja/inertia-prototype-notes.md`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/docs/sketch/ja/inertia-prototype-notes.md)、[`docs/ja/decisions.md`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/docs/ja/decisions.md)
- upstream [laravel/go](https://github.com/laravel/go) の `.agents/skills/writing-laravel-go-apps` と `.agents/skills/inertia-frontend`
- `laravel/go-framework` v0.3.0 の Inertia/Vite/docs に関する調査結果。個々の細かい upstream 調査は PR170/171内の sketch docs に記録されている
- `devin/inertia-csr-prototype` branchの [`routes/web.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/routes/web.go)、[`handlers/issues/inertia.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/handlers/issues/inertia.go)、[`support/inertiaexp/inertiaexp.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/support/inertiaexp/inertiaexp.go)、[`resources/js`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/inertia-csr-prototype/resources/js)、[`tests/feature/inertia_test.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/tests/feature/inertia_test.go)

この文書では「Inertiaが悪い」「Reactが重い」という一般論は書かない。zatudanという具体例で、server側に残ったもの、client側へ移ったもの、失われたものを分ける。
