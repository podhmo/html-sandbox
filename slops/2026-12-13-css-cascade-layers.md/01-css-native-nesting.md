# native nestingで「このcomponentの状態はどこ？」を減らす — backend engineer向けのnested CSSと今回の移行

> [!NOTE]
> 執筆: Devin。これは [CSSのlayerは「詳細度を読む人」を減らす](#cssのlayerは詳細度を読む人を減らす--backend-engineer向けのcascade-layerと今回の移行) の続きである。対象は [podhmo/go-classic-mpa-sample#178](https://github.com/podhmo/go-classic-mpa-sample/pull/178) と [podhmo/go-classic-mpa-sample#179](https://github.com/podhmo/go-classic-mpa-sample/pull/179)。執筆時点では2つとも open で、stack として [#178](https://github.com/podhmo/go-classic-mpa-sample/pull/178) → [#179](https://github.com/podhmo/go-classic-mpa-sample/pull/179) の順に並んでいる。図は `tools/svg-gen` で生成した。

## 先に結論

元の記事の依頼は「layerを使った変更で何が変わったのか、そもそもlayerとは何か。出自がバックエンドエンジニアの人にもわかるように具体例を示す」というものだった。この続編でも同じ読者と切り口を使う。ただし主題は layer ではなく、その内側を整える native nesting である。

前回の cascade layer は、CSS 全体に優先度の住所を作る変更だった。今回の native nesting は、その住所の中で「同じ component の base、hover、focus、reduced-motion、`@supports` fallback を近くに置く」変更だった。layer をまたぐ移動はしていない。selector が global にマッチする性質も変わっていない。

backend engineer向けに短く言うと、layer は config source の precedence を宣言する仕組み、native nesting は関連する rule を同じ paragraph にまとめる記法だ。後者を入れても CSS が component scoped になるわけではない。ただし、読む人がファイルを行ったり来たりする量はかなり減る。

今回は2段階だった。

1. [PR #178](https://github.com/podhmo/go-classic-mpa-sample/pull/178): `.label-badge`、`.category-badge`、`.toast`、`.copy-btn`、`.back-to-top`、`.nav-menu`、`.tabs` 系を移す
2. [PR #179](https://github.com/podhmo/go-classic-mpa-sample/pull/179): 残っていた `.site-title`、`.site-nav`、`.issue-row`、`.issue-title`、`.comment-action`、`.comment-hidden-body`、`.reply-details`、`.diff .line-no` を移す

どちらも見た目を変えるための PR ではない。変更後も visual-diff は light/dark とも通り、実ブラウザでは hover、focus、details、toast、copy feedback、scroll連動、360px navigation、tab underline を確認した。

## native nestingとは何か

CSS nesting は、親 selector の内側に子孫や状態の rule を書ける browser native の記法である。Sass に似た見た目だが、今回は preprocessor を入れていない。ブラウザがそのまま解釈する。

最小例は次の形だ。

```css
.card {
  color: black;

  &:hover {
    color: blue;
  }
}
```

`&` は親 selector を参照する。これは概ね次と同じ意味である。

```css
.card {
  color: black;
}

.card:hover {
  color: blue;
}
```

重要なのは、これは実行時の入れ子ではないことだ。ブラウザは `.card` の中身を手続き的に実行しているわけではない。stylesheet の作者が関連 rule を近くに書けるようにしつつ、最終的には従来どおり selector matching と cascade を行う。

backend のコードに例えるなら、同じ interface の method を1つの file や module にまとめるようなものだ。呼び出し規約が変わるわけではないが、関係する実装を探しやすくなる。ただし CSS の場合、selector の結合子や specificity の解釈があるので、単なる文字列の移動ではない。

## media queryやsupportsも内側に書ける

今回特に大きかったのは、nested style rule だけでなく、conditional group rule も component の内側へ置けたことだ。たとえば `.label-badge` は簡略化すると次のような状態を持っていた。

```css
.label-badge {
  max-inline-size: 8rem;
}

@media (prefers-reduced-motion: no-preference) {
  .label-badge {
    transition: max-inline-size 0.3s;
  }
}

@media (hover: hover) {
  .label-badge:hover {
    max-inline-size: 100%;
  }
}
```

これを native nesting では次のように書ける。

```css
.label-badge {
  max-inline-size: 8rem;

  @media (prefers-reduced-motion: no-preference) {
    transition: max-inline-size 0.3s;
  }

  @media (hover: hover) {
    &:hover {
      max-inline-size: 100%;
    }
  }
}
```

ここで media query の意味は変わらない。`hover: hover` の判定も `prefers-reduced-motion` の判定も、今までどおり browser が行う。変わったのは、`.label-badge` の transition と hover style を読む場所である。

また、`prefers-reduced-motion: no-preference` と `reduce` は今回も統合していない。これは意味が違う。`no-preference` はアニメーションを有効にしてよい側、`reduce` は動きを弱める側である。両方を1つにまとめると、どちらのユーザーを対象にした rule か分からなくなる。

## 図で見ると、減ったのはrule数ではなく移動距離

今回の変更は行数を減らすことが目的ではない。変わったのは、1つの component に関係する rule が stylesheet の中でどれだけ離れているかである。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -6 560 280.1" width="560" height="280" role="img" aria-label="native nesting 前後の stylesheet 内の配置。before では base, hover, reduced-motion, supports fallback が離れ、after では component 付近に連続して並ぶ">
<text x="20" y="16" font-size="12" fill="currentColor">before: component の状態が散らばる</text>
<text x="330" y="16" font-size="12" fill="currentColor">after: component の近くへ集まる</text>
<rect x="20" y="28" width="230" height="218" rx="8" fill="none" stroke="currentColor" stroke-width="1.2" opacity="0.45"/>
<rect x="330" y="28" width="230" height="218" rx="8" fill="none" stroke="currentColor" opacity="0.45" stroke-width="1.2"/>
<rect x="34" y="42" width="202" height="24" rx="4" fill="#3B82C4" fill-opacity="0.18" stroke="#3B82C4" stroke-width="1.2"/>
<text x="135" y="54" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">.label-badge base</text>
<rect x="34" y="74" width="202" height="15" rx="3" fill="currentColor" fill-opacity="0.04" stroke="currentColor" stroke-width="1" opacity="0.22"/>
<rect x="34" y="101" width="202" height="24" rx="4" fill="#E69F00" fill-opacity="0.18" stroke="#E69F00" stroke-width="1.2"/>
<text x="135" y="113" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">hover</text>
<rect x="34" y="133" width="202" height="15" rx="3" fill="currentColor" fill-opacity="0.04" stroke="currentColor" stroke-width="1" opacity="0.22"/>
<rect x="34" y="160" width="202" height="24" rx="4" fill="#00A876" fill-opacity="0.18" stroke="#00A876" stroke-width="1.2"/>
<text x="135" y="172" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">reduced-motion</text>
<rect x="34" y="192" width="202" height="15" rx="3" fill="currentColor" fill-opacity="0.04" stroke="currentColor" stroke-width="1" opacity="0.22"/>
<rect x="34" y="216" width="202" height="24" rx="4" fill="#CC79A7" fill-opacity="0.18" stroke="#CC79A7" stroke-width="1.2"/>
<text x="135" y="228" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">@supports fallback</text>
<rect x="344" y="42" width="202" height="24" rx="4" fill="#3B82C4" fill-opacity="0.18" stroke="#3B82C4" stroke-width="1.2"/>
<text x="445" y="54" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">.label-badge base</text>
<rect x="344" y="70" width="202" height="24" rx="4" fill="#E69F00" fill-opacity="0.18" stroke="#E69F00" stroke-width="1.2"/>
<text x="445" y="82" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">hover</text>
<rect x="344" y="98" width="202" height="24" rx="4" fill="#00A876" fill-opacity="0.18" stroke="#00A876" stroke-width="1.2"/>
<text x="445" y="110" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">reduced-motion</text>
<rect x="344" y="126" width="202" height="24" rx="4" fill="#CC79A7" fill-opacity="0.18" stroke="#CC79A7" stroke-width="1.2"/>
<text x="445" y="138" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">@supports fallback</text>
<rect x="344" y="162" width="202" height="15" rx="3" fill="currentColor" fill-opacity="0.04" stroke="currentColor" stroke-width="1" opacity="0.22"/>
<rect x="344" y="190" width="202" height="15" rx="3" fill="currentColor" fill-opacity="0.04" stroke="currentColor" stroke-width="1" opacity="0.22"/>
<rect x="344" y="218" width="202" height="15" rx="3" fill="currentColor" fill-opacity="0.04" stroke="currentColor" stroke-width="1" opacity="0.22"/>
<text x="20" y="262" font-size="10.5" fill="currentColor" opacity="0.75">rule 数ではなく「読むときの移動距離」が変わる図。色は状態の種類を示すだけで、見た目の色ではない</text>
</svg>
```

この図は mode や branch の関係ではなく、stylesheet 内の位置関係を示している。before では base、hover、reduced-motion、`@supports` fallback が離れている。after では同じ component の近くに連続して置く。rule を消したわけではないので、保守しやすさの問題であって性能最適化ではない。

## 何を寄せたか

[PR #178](https://github.com/podhmo/go-classic-mpa-sample/pull/178) では、状態や fallback が特に読みにくかった component を先に移した。

| 対象 | 寄せたもの |
| --- | --- |
| `.label-badge` / `.category-badge` | hover、focus-visible、reduced-motion、文字色の `@supports` fallback |
| `.toast` | entry/exit、`@starting-style`、`:popover-open`、reduced-motion |
| `.copy-btn` / `.copy-tip` | hover/focus-within での表示、`data-copied`、`data-failed`、sibling selector |
| `.back-to-top` | scroll-state query の表示状態と fallback |
| `.nav-menu` / `.nav-menu-summary` | marker pseudo-element、`[open]` state、narrow nav の既存 override |
| `.tabs` / `.tab-active` | active tab の border fallback と anchor positioning による underline |

[PR #179](https://github.com/podhmo/go-classic-mpa-sample/pull/179) では、最初の限定対象から外れていた残りを移した。

| 対象 | 寄せたもの |
| --- | --- |
| `.site-title` / `.site-nav` | header link の hover、current page の rule |
| `.issue-row` / `.issue-title` | row hover、title hover |
| `.comment-action` / `.comment-action-danger` | moderation action の hover、danger color |
| `.comment-hidden-body` | hidden comment summary の hover |
| `.reply-details` | summary の marker、hover、`[open]` で summary を隠す rule |
| `.diff .line-no` | line anchor の hover と focus-visible |

一方で、`.btn` 全般、`.comment-permalink`、form error、`.markdown-tabs` などは意図的に残した。これらは「状態 rule だから全部寄せる」ではなく、別途 scope を決めて扱う対象である。今回の PR に混ぜると、見た目不変の構造変更か、component 設計の変更かが分かりにくくなる。

## fallbackは消さないで近づける

今回の難しさは、単に indent を増やせばよいわけではなかったことだ。特に `@supports` は、対応 browser だけの enhancement と、未対応 browser に残す fallback の関係を持っている。

tab underline が分かりやすい。簡略化すると、active tab はまず border を持っている。

```css
.tab-active {
  border-bottom-color: var(--accent);
}
```

anchor positioning に対応している browser では、active tab 自身の border を消し、`.tabs::before` の moving underline を使う。

```css
.tab-active {
  border-bottom-color: var(--accent);

  @supports (position-anchor: --x) {
    anchor-name: --active-tab;
    border-bottom-color: transparent;
  }
}

.tabs {
  @supports (position-anchor: --x) {
    &::before {
      content: '';
      position-anchor: --active-tab;
      border-block-end: 2px solid var(--accent);
    }
  }
}
```

実際の CSS は位置計算や transition をもう少し持っている。ここで大事なのは、`@supports` の条件を満たさない browser では `.tab-active` の border が残ることだ。anchor positioning 非対応 browser でも active tab が分かる。つまり fallback を削除せず、component の近くで base/fallback/enhanced の順に読めるようにした。

同じ方針を back-to-top にも使った。scroll-state query に対応している browser では、scroll down したときだけ表示する。非対応 browser ではボタンを常時表示する側に倒す。機能が消えるより、多少目立つが操作できる方がよい、という既存の fallback を維持した。

## sibling selectorは深追いしない

もう1つの落とし穴は、`&` をどこに置くかである。copy feedback では、button の状態によって隣接する tip を表示する。

```css
.copy-btn[data-copied] + .copy-tip {
  opacity: 1;
}
```

これを `.copy-btn` の内側に入れると、自然な書き方では descendant selector になりやすい。つまり「`.copy-btn` の隣にある `.copy-tip`」ではなく、「`.copy-btn` の中にある `.copy-tip`」へ意味が変わる。これは別の selector である。

そこで今回は `.copy-tip` 側に寄せた。

```css
.copy-tip {
  .copy-btn[data-copied] + &,
  .copy-btn[data-failed] + & {
    opacity: 1;
  }
}
```

ここで `&` は `.copy-tip` を指す。selector としては元の adjacent sibling の意味を保てる。nesting の深さを増やすことより、selector の意味を保つことを優先した。

同じ種類の判断は `.comment-action-danger` にもあった。実際の markup では `comment-action comment-action-danger` の両方を持つ。しかし CSS の selector として `.comment-action-danger:hover` を `.comment-action` の中に入れると、`.comment-action.comment-action-danger:hover` のような形になり、specificity や理論上の対象が変わる。そのため [PR #179](https://github.com/podhmo/go-classic-mpa-sample/pull/179) では、`.comment-action-danger` 側の小さな rule として hover だけ nested にした。

この種の判断は機械的な formatting ではない。「近くに置く」のは手段であって、selector の意味を変えてまで深く入れ子にしない、という境界である。境界は [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797114565-css-native-nesting-remaining/docs/ja/decisions.md) にも記録した。

## modern-web-guidanceは使ったが、自動適用はしなかった

対象の [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample) では、HTML/CSS を触る前に `modern-web-guidance` を参照する運用になっている。今回も [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) の catalog から `css` guide を中心に確認した。`css` guide には次の一文がある。

> Use native CSS nesting to group related styles to the extent it improves maintainability and readability.

今回の方針はこの方向に沿っている。ただし重要なのは、guide を lint の autofix のように適用しなかったことだ。同じ `css` guide は、proximity が問題なら `@scope` を検討する方向も示している。しかしこの project では、前回決めた browser support policy により Baseline newly available の機能は採用しない。2026-12 時点の `@scope` は newly available なので、今回は使わなかった。

tab underline の guide では、anchor positioning 非対応時には pseudo-element を隠し、active tab に static border を残す fallback が示されている。scroll-position-aware-elements の guide でも、scroll-state query 非対応 browser では floating element を常時表示する fallback が示されている。今回はこれらの機能を新規導入したわけではないが、既存実装が持っていた fallback の意図を壊さない判断材料になった。

`atrule-support-conditionals` guide には、conditional rule が CSS nesting と併用できるという説明もある。ただし今回は `@supports at-rule(...)` 自体を新しく導入したわけではない。既存の `@supports (position-anchor: --x)` や `@supports (container-type: scroll-state)` の位置を component の内側へ移しただけである。modern-web-guidance は答えの自動生成器ではなく、現在の web platform の選択肢と fallback を確認する入力である。最終的な採用可否は project の browser support policy と user の scope 指示が決める。

## layerとnestingの違い

前回の記事と混同しやすいので、ここで分けておく。

| 仕組み | 何を決めるか | 今回の役割 |
| --- | --- | --- |
| cascade layer | layer が違う rule 同士の優先度 | `reset` / `base` / `layout` / `components` / `utilities` / `overrides` の住所を固定済み。今回は変えない |
| native nesting | 親 selector に関連する rule をどこへ書くか | component の近くに状態や fallback を集める |
| `@scope` | selector が効く範囲や proximity | browser support policy により今回は使わない |
| CSS file分割 | 配布単位や負荷 | 今回は対象外。単一 `app.css` のまま |

layer を導入した後だからこそ、今回の nesting は安全に進めやすかった。もし layer 化と nesting を同時にやると、見た目が変わったときに layer 間の優先度を変えたのか、nested selector の specificity を変えたのか分からない。前回 layer を先に固定し、今回は同じ layer の中だけで移動した。

特に narrow viewport や coarse pointer の override は、前回決めたとおり `overrides` layer に残した。navigation の `.nav-menu` 内では nesting したが、layer 間移動はしていない。これが今回の境界である。

## どうやって見た目不変を確認したか

CSS の構造変更は、見た目が同じでも selector の意味が変わりやすい。そこで今回は、visual regression だけではなく、selector と declaration の保存確認も行った。

[PR #178](https://github.com/podhmo/go-classic-mpa-sample/pull/178) では、一時 script で変更前後の CSS を `postcss-nesting` で展開し、selector、declaration、at-rule context の multiset を比較した。対象外は 304/304、対象は 63/63 で missing/extra なしだった。[PR #179](https://github.com/podhmo/go-classic-mpa-sample/pull/179) でも同じ方法で、対象外 320/320、対象 32/32 の missing/extra なしだった。[PR #179](https://github.com/podhmo/go-classic-mpa-sample/pull/179) では、`postcss-nesting` 展開時に complex selector を保持するために現れる単一引数 `:is()` を normalize して比較した。これは target matching と specificity の意味が変わらない表現なので、意味変更とはみなさない判断にした。

静的な invariant としては、`TestStaticCSS` が layer 宣言順と unlayered style rule 残留を確認する。`go test ./...`、`make test-storybook`、`go vet ./...`、gofmt 確認も通した。

視覚側では、変更前に `tools/visual-diff.sh update all` で baseline を作り、変更後に `tools/visual-diff.sh check all` を実行した。light/dark とも pass した。[PR #178](https://github.com/podhmo/go-classic-mpa-sample/pull/178) の dark では長尺 story の capture flake で一度だけ失敗したが、同一 baseline への再実行で pass した。これは CSS 差分ではなく capture 側の不安定さとして扱った。

実ブラウザでは、次を確認した。

- toast の entry/exit
- copy success/failure の色と inline feedback
- back-to-top の scroll 連動
- 360px navigation の close/open/full幅復帰
- tab underline と fallback
- issue row/title、site nav、comment action、hidden comment、reply details、diff line number の hover
- diff line number の keyboard focus-visible
- browser console に unexpected error がないこと

静的比較、visual-diff、実ブラウザの3つを使ったのは、それぞれ違う故障を見るためだ。静的比較は selector/declaration の保存を見る。visual-diff は広い story matrix の見た目を見る。実ブラウザは hover、focus、details、popover、scroll のように操作して初めて現れる状態を見る。

## nestingでも解決しないこと

native nesting は便利だが、CSS の scoped module system ではない。

まず、selector は global のままである。`.label-badge` は引き続きどこにでもマッチする。nesting は rule の記述位置をまとめるが、class namespace を作らない。component の境界を強制したいなら、別途 selector 設計や `@scope` の再調査が必要である。

次に、nesting は dead code を消さない。今回の変更後も rule は残っている。削除するには、rendered HTML inventory、runtime state、dynamic class family、coverage、visual-diff を組み合わせた前回の audit が必要である。

最後に、nesting は physical/logical property を整理しない。`margin-left` を `margin-inline-start` にするか、viewport 固定配置を physical のまま残すかは別の判断である。shadow/scrim/badge pill の重複を design token へ寄せる作業も残っている。今回はあえてそこへ行かなかった。

## 結論

native nesting は、CSS の意味を変える仕組みというより、関係する rule の住所を component 単位で近づける仕組みだった。backend engineer向けに言えば、巨大な設定ファイルの中で、同じ component に関係する conditional override を同じ section にまとめるようなものだ。ただし CSS では `&` の解釈、descendant と sibling の違い、specificity、`@supports` fallback を壊さないようにする必要がある。

今回の2つの PR では、layer をまたがずに状態と fallback を component の近くへ集めた。modern-web-guidance は native nesting を進める根拠と fallback の確認に使ったが、`@scope` のような project policy に合わないものは採用しなかった。結果として、見た目は変えずに、次の logical property、design token、dead code、CSS invariant の作業へ進みやすい形ができた。

## 確認したもの

- 実装 PR 1: [podhmo/go-classic-mpa-sample#178](https://github.com/podhmo/go-classic-mpa-sample/pull/178)。執筆時点では open
- 実装 PR 2: [podhmo/go-classic-mpa-sample#179](https://github.com/podhmo/go-classic-mpa-sample/pull/179)。執筆時点では open
- 前の記事: [CSSのlayerは「詳細度を読む人」を減らす](#cssのlayerは詳細度を読む人を減らす--backend-engineer向けのcascade-layerと今回の移行)
- 前回の調査記事: [CSSのdead code調査では、「消すこと」より「消せる根拠」を先に作った](../2026-12-12-css-dead-code-investigation.md)
- 分類と境界の判断: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797114565-css-native-nesting-remaining/docs/ja/decisions.md)
- modern-web-guidance: [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance)
- CSS nesting の一次情報: [MDN — CSS nesting selector](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Selectors/Nesting_selector)
- 図: `tools/svg-gen/examples/fig-css-nesting-locality.mbtx` から生成し、`check.mbtx` で確認
