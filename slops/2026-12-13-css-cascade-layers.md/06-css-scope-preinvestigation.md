# @scopeを採らない判断にも調査が必要だった

> [!NOTE]
> 執筆: Devin。これは [CSS invariant testは「正しさ」を証明せず構造の崩れを止める](#05-static-css-invariantsmd) の続きである。対象は [podhmo/go-classic-mpa-sample#190](https://github.com/podhmo/go-classic-mpa-sample/pull/190)。実装 PR ではなく、採用可否の事前調査である。執筆後に merge 済みになった。図は `tools/svg-gen` で生成した。

## 先に結論

`@scope` は面白い。けれど今回の結論は採用しない、だった。spike もしない。理由は機能の魅力がないからではなく、browser support policy に合わないからである。

調査時点の `@scope` は Baseline 2026 newly available だった。この repository は Baseline newly available の機能を採用しない方針なので、技術的に便利でも production CSS には入れない。spike を作っても policy 上の結論は変わらない。したがって最小 spike plan も作らなかった。

ただし「使わない」と決めるだけでは不十分だった。`@scope` が何を解決する仕組みか、現行 CSS のどこに効くか、将来採用するときに何を確認すべきかを残さないと、次に再調査するときにまた同じところから始めることになる。今回の変更は、CSS ではなく判断材料を増やした。

## CSSのscope問題とは何か

CSS selector は global にマッチする。native nesting は関連 rule を近くへ書く記法であって、selector の適用範囲を DOM の一部分へ閉じ込める仕組みではない。cascade layer も同じである。layer は priority を整理するが、selector がどこへ当たるかは変えない。

たとえば markdown 内の inline code に背景と border を付けたいとする。

```css
.markdown-body code {
  background: lightgray;
  border: 1px solid gray;
  padding: 0.1em 0.2em;
}
```

これは便利だが、fenced code block の中の `code` にも当たる。

```html
<div class="markdown-body">
  <p><code>inline</code></p>
  <pre><code>fenced code</code></pre>
</div>
```

すると `pre code` では装飾を消す必要がある。

```css
.markdown-body pre code {
  background: transparent;
  border: 0;
  padding: 0;
}
```

これは現在よくある CSS の形である。広めに当てて、例外的な subtree では reset する。小さな例なら読める。しかし reset が増えると、「本当に効かせたい範囲はどこか」が CSS から読みにくくなる。

## @scopeは何をするものか

`@scope` は、rule を適用する範囲を scope root と scope limit で書く仕組みである。代表的な形は次である。

```css
@scope (.markdown-body) to (pre) {
  code {
    background: lightgray;
    border: 1px solid gray;
    padding: 0.1em 0.2em;
  }
}
```

ここで `.markdown-body` が scope root、`pre` が scope limit である。root は inclusive、limit は exclusive である。つまり `.markdown-body` の内側だが、`pre` の subtree には入らない部分だけを選ぶ。この形は donut scope と呼ばれる。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -6 320 254.2" width="320" height="254" role="img" aria-label="@scope (.markdown-body) to (pre) の donut scope。inline code は markdown-body の内側で pre の外側にあるため rule が効き、pre の内側の code は除外される">
<text x="20" y="16" font-size="12" fill="currentColor">@scope (.markdown-body) to (pre)</text>
<rect x="20" y="28" width="300" height="190" rx="8" fill="#3B82C4" fill-opacity="0.08" stroke="#3B82C4" stroke-width="1.4"/>
<text x="36" y="50" font-size="10.5" fill="currentColor">.markdown-body  (scope root、inclusive)</text>
<rect x="46" y="76" width="94" height="42" rx="5" fill="#00A876" fill-opacity="0.2" stroke="#00A876" stroke-width="1.5"/>
<text x="93" y="90.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">inline</text>
<text x="93" y="103.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">code</text>
<text x="46" y="137" font-size="10" fill="currentColor">rule が効く</text>
<rect x="166" y="68" width="128" height="124" rx="6" fill="#D55E00" fill-opacity="0.1" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="180" y="88" font-size="10" fill="currentColor">pre  (scope limit)</text>
<rect x="188" y="112" width="76" height="42" rx="5" fill="#D55E00" fill-opacity="0.18" stroke="#D55E00" stroke-width="1.3"/>
<text x="226" y="133" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">code</text>
<text x="188" y="172" font-size="10" fill="currentColor">limit の内側は除外</text>
<text x="20" y="236" font-size="11" fill="currentColor">donut scope: root の内側だが limit の外側だけを選ぶ</text>
</svg>
```

重要なのは、これが「広く当てて reset する」という順序を、最初から「当てる範囲を絞る」という宣言へ変えることだ。`pre code` の reset を消せる可能性がある。ただし markdown code の例でも、font-family や font-size は `pre` 内でも必要な場合がある。全 declaration を無条件に scoped rule へ移せるわけではない。

## @scopeは隔離装置ではない

`@scope` は便利だが、component を完全に隔離する仕組みではない。

まず inheritance は漏れる。scoped rule の中で色や font を設定すれば、その値は inherited property であれば limit の内側の子孫にも伝わり得る。`@scope` が絞るのは selector の適用範囲であって、CSS property の継承そのものではない。

次に specificity の扱いがある。仕様では、scoped rule 内の selector は `@scope` prelude の親 selector の specificity を引き継がない。たとえば `@scope (#hero) { img { ... } }` の `img` は、`#hero` の強さを持つ selector にはならない。一方、明示した `:scope` は pseudo-class なので specificity に影響する。さらに `&` の意味には実装時期による差があった。将来使うなら、少なくとも `&` を使う rule は主要 browser engine で computed style を確認する必要がある。

最後に scope proximity がある。複数の scoped rule が同じ対象へ競合するとき、対象と scope root の間の generational/sibling hops が少ない rule が勝つ。ただしこれは cascade の上位基準を全部置き換えるものではない。importance、layer、specificity などの順序が先に効く。layer 構造を `@scope` で置き換えられるわけではない。

## 現行CSSではどこに効いたか

今回は現行 selector を棚卸しし、「`@scope` で解決できる」「`@scope` でも解決しない」「現行構造で十分」に分けた。実際に `@scope` の候補になったのは2系統だけだった。

| 分類 | selector | 判断 |
| --- | --- | --- |
| `@scope` で解決できる | `.markdown-body code` / `.markdown-body pre code` | inline code の装飾が `pre code` に漏れ、reset している。donut scope の典型的な形 |
| `@scope` で解決できる | `.field > label` / `.label-picker > .label-option` | generic label style が specialized label option に当たり、override している。ただし浅い override なので得は小さい |
| `@scope` でも解決しない | `.comment-list:has(...)` の content-visibility | 複雑さは subtree 境界ではなく、件数・順序・accessibility の条件にある |
| `@scope` でも解決しない | hover/focus で現れる `.copy-btn` | parent state から child を出す結線であり、scope root/limit の問題ではない |
| `@scope` でも解決しない | `.copy-btn[data-copied] + .copy-tip` | adjacent sibling と state attribute の問題 |
| `@scope` でも解決しない | narrow viewport の `.nav-menu` / `.issue-actions` | responsive 条件と layout override の問題 |
| 現行構造で十分 | `.btn`、`.card`、`.badge-*`、`.diff-*`、utility | global reuse や explicit state が意図であり、scope で隠す対象ではない |

ここで分かったのは、layer/native nesting/class 命名で実害が小さくなっていることだった。複雑に見える selector の多くは、scope がないせいではない。hover、sibling、media query、state attribute、semantic class の結線だった。`@scope` を入れても、その種の複雑さは消えない。

## それでも採用しなかった理由

技術的には2系統に効く可能性があった。それでも採用しなかった理由は browser support policy である。

調査時点の情報では、`@scope` は 2026-03-24 に Baseline newly available になった。widely available の見込みは 2028-09-24 だった。2026-12-13 時点の stable browser は Chrome/Edge 159、Firefox 162、Safari 27.2 で、いずれも必要版を超えている。それでも、この repository の採用基準は「最新 browser で動くか」ではなく Baseline status である。

さらに version の読み方にも注意があった。生の at-rule だけなら Chrome/Edge 118、Safari 17.4、Firefox 146 から使える。一方、web-features の `scope` には `CSSScopeRule` と `@scope` 内 nesting selector (`&`) の semantics も含まれる。そのため Baseline 判定上の floor は Chrome/Edge 143、Firefox 146、Safari 26.4 になる。Safari 26.0〜26.3 は input/textarea への適用不足で partial implementation 扱いだった。

つまり「動く browser が増えた」ことと「repo の policy を満たす」ことは別である。今回は後者を満たさないので、実装も spike もしない。

## なぜspikeも作らないのか

spike の目的は、判断材料が足りないときに小さく試すことである。今回は判断材料が足りていた。

- 技術的に効く候補は2系統だけ
- 効果は reset/override の削減であって、現在の大きな痛みではない
- support policy を満たさない
- policy を変えない限り、spike の結果が良くても採用できない

この状態で spike を作ると、実験のための実験になりやすい。将来再調査する trigger は明確にした。

1. `@scope` が Baseline widely available になる
2. repository の browser support policy が変わる
3. nested theme/component 状態の衝突が実害として出る

このどれかが起きたときだけ再調査する。

## 将来採用するなら何を確認するか

将来 `@scope` を採用する場合でも、visual-diff だけでは不十分である。scope root/limit は selector の意味を変えるので、静的な guard も必要になる。

visual-diff 側では少なくとも次を見る。

- `StoryIssueDetailMarkdownRich` で inline code と fenced code の両方を表示し、background、border、padding、font-size が変わらないことを light/dark で確認する
- `StoryDiscussionFormNew` / `StoryDiscussionFormErrors` で `.label-option` が flex のまま並び、長い label が truncate することを確認する
- component layer に広げる場合は narrow viewport 代表 story も確認し、scope proximity が layer override の見え方を変えていないか見る

`TestStaticCSS` 側では少なくとも次を固定する。

- `@scope` block は declared layer の内側だけに置く
- scope root/limit の組を table-driven allowlist にする
- 最初の候補は `@scope (.markdown-body) to (pre)` と `@scope (.field) to (.label-option)` に限定する
- inline `<style>` の `@scope` を template へ導入しない
- 明示の `:scope` と `&` の使用箇所を allowlist し、specificity/proximity への影響を review 可能にする

この guard があると、将来の採用は「新しい構文を試す」ではなく、「限られた donut scope へだけ使う」という形にできる。

## 何が変わったか

変わったもの:

- `@scope` を今は採用しないことが調査付きで明確になった
- 技術的に効く候補が2系統だけだと分かった
- `@scope` が解決しない複雑さと、現行構造で十分な selector が分類された
- 再調査 trigger と将来必要な guard が決まった

変わっていないもの:

- production CSS
- cascade layer と native nesting の構造
- browser support policy
- 既存の selector 設計

今回の成果はコードの変更ではなく、変えない根拠を作ったことである。新しい CSS 機能を採用するかどうかは、機能の便利さだけでは決まらない。実際の痛み、browser support policy、採用後の test 可能性を一緒に見る必要がある。

## 確認したもの

- 調査 PR: [podhmo/go-classic-mpa-sample#190](https://github.com/podhmo/go-classic-mpa-sample/pull/190)
- 詳細な調査本文: [docs/sketch/ja/css-scope-adoption.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/sketch/ja/css-scope-adoption.md)
- 結論側の記録: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/decisions.md)
- `@scope` の一次情報: [MDN — @scope](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@scope)
- `@scope` の仕様: [CSS Cascading and Inheritance Level 6](https://www.w3.org/TR/css-cascade-6/#scoped-styles)
- scope proximity と specificity を含む cascade の仕様: [CSS Cascading and Inheritance Level 6 — Cascading](https://www.w3.org/TR/css-cascade-6/#cascading)
- CSS nesting の一次情報: [MDN — CSS nesting](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Nesting)
- CSS nesting の仕様: [CSS Nesting Module Level 1](https://www.w3.org/TR/css-nesting-1/)
- Baseline 判定の確認: [web-features explorer — scope](https://web-platform-dx.github.io/web-features-explorer/features/scope/)
- browser 実装状況の確認: [caniuse — css-cascade-scope](https://caniuse.com/css-cascade-scope)
- 図: `tools/svg-gen/examples/fig-css-scope-donut.mbtx` から生成し、`check.mbtx` で 0 failure / 0 warning
