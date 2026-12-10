---
title: Laravel Go を入れたら構成ごと変わった — strangler migration から laravel-go らしいリアーキテクチャへ
description: podhmo/go-classic-mpa-sample の2つの open PR を差分ベースで読む長文記録。PR158 は Laravel Go 導入の strangler migration、PR166 は upstream skeleton に近い production 構成へのリアーキテクチャ。元の net/http + html/template + internal/store 中心のコードが、routing/handler/view/form/SSE だけでなく persistence/auth/test/storybook/API 境界までどう変わったかを整理する。
prev: ../2026-12-04-claude-code-stop-hook-issue-refs.md
---

# Laravel Go を入れたら構成ごと変わった — strangler migration から laravel-go らしいリアーキテクチャへ

> [!NOTE]
> 執筆: Devin。対象は [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample) の2つの open PR、[podhmo/go-classic-mpa-sample#158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) と [podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166)。2026-12-10 時点では両方とも open で、後者は前者の上に積まれた stacked PR。PR description の語をそのまま借りるのではなく、差分とブランチ内の docs/sketch を読み、#158 を「Laravel Go 導入」、#166 を「laravel-go らしいコードへのリアーキテクチャ」として扱う。図は `tools/svg-gen` の colorful オプションで生成した。

<details>
<summary>前提知識: laravel-go とは？</summary>

この文書で laravel-go と呼ぶものは、Laravel の conventions を idiomatic Go へ移した full-stack framework と、その application skeleton の組み合わせである。厳密には、framework module が [`go.laravel.com`](https://pkg.go.dev/go.laravel.com) で、GitHub の [laravel/go](https://github.com/laravel/go) は framework 本体ではなく application skeleton である。

特徴は次のあたり。

- 標準 `net/http` と goroutine の上に構築され、application 自体が `http.Handler` になる
- routing、middleware、session、authentication、model、migration、queue、mail、Inertia などを同梱する
- handler は `func(r *web.Request) *web.Response` で、`*web.Request` は標準 `*http.Request` を embed する
- skeleton は `bootstrap/`、`routes/`、`handlers/<resource>/`、`models/`、`services/`、`database/`、`resources/`、`tests/feature/` という配置を示す
- default frontend は Inertia + React だが、Go `html/template` ベースの server-rendered views も第一級にサポートされる
- 2026-12 時点では v0.x で、breaking change がありうる beta 相当の基盤である

この文書にとって重要なのは2点ある。1つは `laravel.New(options)` が `http.Handler` を返すので、既存の `http.Server` lifecycle を保ったまま front controller として埋め込めること。もう1つは upstream skeleton が「laravel-go らしい構成」の基準になることである。つまり Inertia/React を使うことだけが Laravel Go ではなく、Go application の route、handler、model、service、database、test をどう配置するかがここでの主題である。

</details>

## 最初に結論

この2本は同じ「Laravel Go 化」に見えて、やっていることの種類が違う。

[podhmo/go-classic-mpa-sample#158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) は、既存アプリを壊さずに Laravel Go を front controller として入れる PR だった。`laravel.New` を既存の `http.Server` に載せ、移行済み route だけ Laravel handler/view へ渡し、残りを legacy `net/http` 側へ fallback する strangler fig 方式。とはいえ導入だけで終わらず、workspaces、labels、auth、issues、discussions、pulls、markdown preview、shell、error page まで browser surface の大部分を実際に移した。一方で users/sessions/password hash、issue/discussion/pull metadata、change events の system of record は `internal/store` に残り、JSON API、CLI、static assets も legacy ownership のままだった。

[podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) は、その「動く移植」を upstream [laravel/go](https://github.com/laravel/go) skeleton らしい production 構成へ作り替える PR だった。`internal/laravelapp` の monolith を解体し、`bootstrap/`、`routes/`、`handlers/<resource>/`、`resources/`、`services/`、`actions/`、`models/`、`database/`、`tests/feature/` へ分けた。さらに構造移動に留まらず、persistence/auth の owner を Laravel model/action/query-builder/session/migration へ移し、`internal/store` と `internal/web` を production owner ではなく frozen classic comparison corpus に退かせた。

つまり、#158 が「Laravel を入口に入れる」話で、#166 は「入口だけでなくコードの住み方を Laravel らしくする」話である。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="6 -2 689.0999999999999 350" width="689" height="350" role="img" aria-label="PR158 が Laravel front controller を導入する strangler migration で、PR166 が production application を root bootstrap/routes/handlers/actions/models/database 構成へ作り替え、internal/web と internal/store を comparison corpus 側へ残す段階図">
<text x="16" y="20" font-size="12" fill="currentColor" opacity="0.7">two migrations, not one</text>
<rect x="20" y="48" width="152.99999999999997" height="72" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="96.49999999999999" y="69.7" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">before</text>
<text x="96.49999999999999" y="84" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">net/http mux</text>
<text x="96.49999999999999" y="98.3" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/web + store</text>
<rect x="250" y="48" width="213.50000000000006" height="72" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="356.75" y="69.7" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">PR158</text>
<text x="356.75" y="84" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">Laravel front controller</text>
<text x="356.75" y="98.3" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/laravelapp + fallback</text>
<rect x="520" y="48" width="165.09999999999997" height="72" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="602.55" y="69.7" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">PR166</text>
<text x="602.55" y="84" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">Laravel-ish production</text>
<text x="602.55" y="98.3" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">root packages</text>
<path d="M175.99999999999997 84 L247 84" fill="none" stroke="#E69F00" stroke-width="2"/><path d="M238 88.05 L247 84 L238 79.95" fill="none" stroke="#E69F00" stroke-width="2"/>
<path d="M466.50000000000006 84 L517 84" fill="none" stroke="#00A876" stroke-width="2"/><path d="M508 88.05 L517 84 L508 79.95" fill="none" stroke="#00A876" stroke-width="2"/>
<text x="178" y="136" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.7">introduce</text>
<text x="438" y="136" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.7">re-architect</text>
<rect x="54" y="166" width="104.6" height="48" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="106.3" y="190" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">browser HTML</text>
<rect x="54" y="250" width="134.84999999999997" height="48" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="121.42499999999998" y="266.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/web</text>
<text x="121.42499999999998" y="281.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">comparison corpus</text>
<rect x="270" y="250" width="116.69999999999999" height="48" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="328.35" y="266.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/store</text>
<text x="328.35" y="281.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">frozen classic</text>
<rect x="500" y="166" width="171.14999999999998" height="48" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="585.575" y="182.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">routes → handlers</text>
<text x="585.575" y="197.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">actions/models/database</text>
<rect x="270" y="166" width="159.04999999999995" height="48" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="349.525" y="182.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">/api/v1 + zatu</text>
<text x="349.525" y="197.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">machine compatibility</text>
<path d="M161.6 190 L267 190" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/>
<path d="M432.04999999999995 190 L497 190" fill="none" stroke="#CC79A7" stroke-width="1.6"/><path d="M488 194.05 L497 190 L488 185.95" fill="none" stroke="#CC79A7" stroke-width="1.6"/>
<path d="M191.84999999999997 274 L267 274" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/><path d="M258 278.05 L267 274 L258 269.95" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/>
<text x="20" y="336" font-size="10" fill="currentColor" opacity="0.6">schematic — color groups ownership, not traffic volume</text>
</svg>
```

## この記事の骨格

1. [元のコードはどういう形だったか](#01-original-shapemd) — Laravel 以前の coherent な monolith を確認する
2. [PR158: Laravel Go 導入は何を変えたか](#02-pr158-stranglermd) — strangler migration と framework contract への適合
3. [PR166: どこが「laravel-go らしい」構成になったか](#03-pr166-layoutmd) — upstream skeleton への構造寄せ
4. [persistence/auth はどう変わったか](#04-persistence-authmd) — #166 の本質である system of record の反転
5. [1つのリクエストで追う before/after](#05-request-lifecyclemd) — issue create と login を例にコードの変わり方を見る
6. [摩擦と落とし穴](#06-friction-and-pitfallsmd) — framework 移行で見えた具体的な問題
7. [残った境界と、この変化の意味](#07-boundaries-and-meaningmd) — 何が Laravel 化し、何が app 固有のまま残ったか
8. [理解度チェック](#08-comprehension-checkmd) — 選択式クイズと `<details>` 解答

## 差分の規模

`main` から #158、#158 から #166 への diff stat は次のとおり。数そのものより、#166 のほうが大きいことが重要である。#166 は「移動」だけでなく persistence/auth の作り替えを含む。

| diff | files | insertions | deletions | 主な意味 |
| --- | ---: | ---: | ---: | --- |
| main → #158 | 107 | 17,302 | 2,184 | Laravel app、views、feature tests、browser pulls implementation の追加 |
| #158 → #166 | 342 | 27,660 | 14,661 | root skeleton 化、model/action/migration/auth、tests、compatibility adapter の再編 |

#158 は legacy browser pulls implementation の削除も含むが、基本的には「Laravel 側に新しい実装面を足す」差分だった。#166 は追加と削除が両方大きく、production implementation の所在が総入れ替えになっている。

## 一次情報

この記事は次を読んで書いた。

- [podhmo/go-classic-mpa-sample#158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) の diff と、[ブランチ内の laravel-go 調査メモ](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796391234-laravel-go-experiment/docs/sketch/ja/laravel-go.md)
- [podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) の diff と、[ブランチ内の rearchitecture 計画/実装ログ](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/docs/sketch/ja/laravel-go-rearchitecture.md)
- upstream [laravel/go](https://github.com/laravel/go) の `AGENTS.md` と [writing-laravel-go-apps skill](https://github.com/laravel/go/blob/0.x/.agents/skills/writing-laravel-go-apps/SKILL.md)
- upstream skeleton の [bootstrap/app.go](https://github.com/laravel/go/blob/0.x/bootstrap/app.go)、[routes/web.go](https://github.com/laravel/go/blob/0.x/routes/web.go)

upstream skill が要求する形はかなり具体的で、root `handlers/<resource>`、package-level CRUD actions、custom verb ではなく sub-resource package、multi-step operation は `actions/`、shared dependency は `services.From(ctx)`、version-matched docs を読む、というものだった。#166 はこの方向へ寄せている。

## 余談: mainline へマージするつもりは今のところない

ここまで詳しく読む対象として [podhmo/go-classic-mpa-sample#158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) と [podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) を扱うが、go-classic-mpa-sample 側のこの2本を mainline へマージするつもりは、少なくとも今のところない。

理由は、元の repo が求めていたものが「依存を減らした安定したコードセット」だったからである。日々変更を加えるコードなら、framework や依存 module の更新を受け入れるコストは比較的気にならない。一方で、完成したらしばらく放置したいコードでは、基盤部分が安定していて触らずに済むことが重要になる。Laravel Go は v0.x の時期であり、framework 本体の変更へ追従する必要が出れば、その「放置できる基盤」という条件とは向きが違う。

ただし、この実験自体が無意味という話ではない。[podhmo/go-spa-sample](https://github.com/podhmo/go-spa-sample) のようにリポジトリを分けて、ある時点のスナップショットとして置いておく形ならあり得る。Laravel Go の default に近い Inertia 版、server-rendered views のまま upstream skeleton へ寄せた版、classic MPA のままの版を別々に比較したくなる余地はある。この文書は mainline 採用の提案書というより、その分岐を考える材料としての実験記録である。

続き: [元のコードはどういう形だったか](#01-original-shapemd)
