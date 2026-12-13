# CSS invariant testは「正しさ」を証明せず構造の崩れを止める

> [!NOTE]
> 執筆: Devin。これは [light-dark()時代のprefers-color-scheme fallbackをどう判断するか](#04-light-dark-fallbackmd) の続きである。対象は [podhmo/go-classic-mpa-sample#189](https://github.com/podhmo/go-classic-mpa-sample/pull/189)。執筆後に merge 済みになった。

## 先に結論

layer、native nesting、logical properties、design token、fallback 整理と進めたあとに残ったのは、「せっかく決めた構造をどう守るか」だった。今回追加したのは static invariant test である。browser で描画する前に、CSS と template の静的な text だけを見て、構造が壊れていないかを確認する。

ただし dead code detector ではない。CSS 全体の生死を機械判定するのではなく、誤検知が少なく、壊れたときに何を直せばよいか分かる条件だけを test にした。

追加した主な invariant は3つである。

1. custom property の参照先が CSS 内で定義されているか
2. template が動的に作る class family が明示した safelist に収まるか
3. cascade layer の宣言順と layer block の構造が保たれているか

あわせて、`@view-transition` に関する既存 test が CSS comment の中身を見て pass していた問題を修正し、実際に opt-in がある `layout.html` を見るようにした。

## invariantとは何か

invariant は「常に成り立っていてほしい条件」である。ここでは CSS の見た目が正しいことではなく、CSS を安全に編集するために必要な構造条件を指す。

visual-diff は rendering result を比較する。色、余白、font size、layout の違いを見つけられる。一方で、今回の invariant は source text の構造を見る。たとえば「`var(--x)` と書いたのに `--x` がどこにも定義されていない」「template だけが生成する class の family 名が増えた」「layer の宣言順が変わった」といった崩れを拾う。

この2つは競合しない。visual-diff は結果の regression、invariant は構造の regression を見る。invariant が通ったから正しい CSS になるわけではないし、visual-diff が通ったから構造が読みやすいわけでもない。

## custom propertyの未定義参照を止める

CSS custom property は `--name: value` で定義し、`var(--name)` で参照する仕組みである。Sass の変数と違い、browser が解釈し、cascade と継承に乗る。

```css
:root {
  --bg: #f6f8fa;
}

body {
  background: var(--bg);
}
```

ここで `--bg` の定義を消し、`var(--bg)` だけを残すとどうなるか。多くの場合、明示的な compile error は出ない。`var()` に fallback がなければ、その property は computed-value time に invalid になり、結果として initial value や inherited value へ落ちる。CSS が「読めるが意図しない色になる」状態になりやすい。

今回の test は CSS comment を取り除いたあと、定義側と参照側を抽出する。

```text
定義側: --bg:
参照側: var(--bg)
```

両者を突き合わせ、参照だけがある名前を失敗にする。ただし例外が2つある。

| 名前 | 定義が CSS にない理由 |
| --- | --- |
| `--label-color` | label template が DB 上の色を inline style へ注入する |
| `--toast-lift` | toast.js が測った重なり分の offset を注入する |

この2つは CSS の外から値を受け取る input variable である。だから個別に用途を書いた allowlist に入れた。「外部注入っぽい名前を広く無視する」ではなく、この2つだけを例外にしている点が重要である。例外を増やしたくなったら、CSS の外で値を作っている場所を確認して test へ理由を書く。

## dynamic class familyはdead codeではない

server-rendered template では、class 名を状態から作ることがある。たとえば issue や pull request の状態なら、概念としては次のような形である。

```text
badge-{{ .State }}
```

これが `badge-open`、`badge-closed`、`badge-merged` になる。template の静的 text だけを見ると `badge-open` という complete な class は出てこない。CSS 側には `.badge-open` があるのに、HTML 側には literal として見えない。単純な dead class detector はこれを未使用と誤検知する。

今回は dead code detector を作らず、既知の family だけを table へ書いた。

| family | expansion | 扱い |
| --- | --- | --- |
| `badge` | `badge-open` / `badge-closed` / `badge-merged` | CSS selector が必要 |
| `badge-file` | `badge-file-M` / `badge-file-A` / `badge-file-D` / `badge-file-R` | CSS selector が必要 |
| `diff` | `diff-meta` / `diff-hunk` / `diff-ctx` / `diff-add` / `diff-del` | `diff-ctx` 以外は CSS selector が必要 |

`diff-ctx` が例外なのは、見た目を持たない semantic marker だからである。diff の context line を表す意味はあるが、専用の visual rule はない。つまり「CSS がない class は間違い」でも「CSS がない class は全部よい」でもない。意味を表す class と、見た目を担当する class を分ける。

この safelist は網羅的な utilization report ではない。template の class attribute に新しい動的 family が増えたときだけ test が失敗し、人間が family を追加するか命名を直すか判断する。誤検知を減らすため、template 全体ではなく `class="..."` の中身だけを見る。

## layer orderはなぜtestするのか

cascade layer では、通常 style の強さを layer 単位で決められる。この repository の順序は次である。

```css
@layer reset, base, layout, components, utilities, overrides;
```

`reset` より `base`、`base` より `layout`、という順に、後へ行くほど強い。layer が違えば selector specificity の前に layer 順で勝敗が決まる。だから layer 順は CSS 全体の precedence map である。

ここには2つの壊れ方がある。

1. 宣言順そのものを間違える
2. 同じ layer block を複数箇所へ散らかす

1つ目は明確である。`components` と `overrides` が逆になれば、例外用の調整が効かなくなる。2つ目は少し分かりにくい。同じ layer は複数回開けても文法上は問題ないが、この repository では「どこへ書けばよいか」を決めるために layer block を1回ずつにした。散らかると layer 化する前の追記型構造へ戻りやすい。

また、通常 style では unlayered rule が layered rule より強い。意図せず layer の外へ rule を書くと、layer 順を決めた意味が薄れる。そのため unlayered style rule の残留も test する。layer order の test は CSS の意味を証明しない。ただし、precedence map が壊れたことだけは早く教えてくれる。

## CSSではなくtemplateを見るinvariantもある

`@view-transition` の navigation opt-in は `app.css` ではなく `layout.html` の inline `<style>` にある。しかも `prefers-reduced-motion: no-preference` のときだけ有効にする。

```css
@media (prefers-reduced-motion: no-preference) {
  @view-transition {
    navigation: auto;
  }
}
```

従来の test は `app.css` の中にこの文字列があることを期待していた。しかし実際には CSS comment 内の例示へマッチしていた。comment を無視する処理を入れると test が落ち、正しい対象が `layout.html` だと分かった。

これは invariant の境界を示している。静的 text test は CSS file だけを対象にすると決めすぎないほうがよい。重要なのは file 種別ではなく、条件が静的に固定されているかである。今回の opt-in は template の決まった場所にあり、意味も固定されている。だから test できる。逆に runtime state や browser interaction に依存する条件まで text test へ寄せると脆くなる。

## 採用しなかった候補

今回は追加した invariant だけでなく、却下した候補も記録した。

| 候補 | 採用しなかった理由 |
| --- | --- |
| rendered HTML と CSS selector を突き合わせる網羅的 dead class 検出 | fixture gap、runtime state、semantic class を false positive として拾う |
| 未参照 custom property 定義の CI 化 | 将来使う token や外部連携の input を「未参照」と誤認しやすい |
| stylelint 相当の specificity/property 監査 | CSS parser なしの簡易 regex では脆く、意図的な override まで失敗になる |
| すべての `transition` と `prefers-reduced-motion` の対応付け | opacity だけの transition や、そもそも動きでない状態変化まで巻き込む |

ここで大事なのは、「検出できるもの」を全部 CI にしないことだ。test は多ければよいものではない。失敗したときに、構造の意図を壊したのか、test の前提が間違ったのか分からないものは、保守コストを増やす。

## 何が変わったか

変わったもの:

- custom property の未定義参照を commit 前に検出できるようになった
- dynamic class family の範囲が暗黙知ではなく table になった
- layer 順・layer block・unlayered 残留という構造条件が test になった
- `@view-transition` の test が実際の inline opt-in を見るようになった
- 失敗 message から、CSS を直すのか safelist を更新するのかを判断しやすくなった

変わっていないもの:

- production CSS の見た目
- dead code audit の方針
- stylelint を導入しない方針
- coverage だけで CSS を消さない方針

今回の変更は機能追加ではない。前回までの構造変更を、編集中の事故から守る guard rail を足した。invariant は正しさの証明ではなく、意図した構造を壊したときにだけ鳴る alarm である。

## 確認したもの

- 実装 PR: [podhmo/go-classic-mpa-sample#189](https://github.com/podhmo/go-classic-mpa-sample/pull/189)
- 変更後の test: [internal/web/web_test.go](https://github.com/podhmo/go-classic-mpa-sample/blob/main/internal/web/web_test.go)
- 採用・却下候補の記録: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/decisions.md)
- custom property の一次情報: [MDN — Using CSS custom properties](https://developer.mozilla.org/en-US/docs/Web/CSS/Guides/Cascading_variables/Using_custom_properties)
- custom property の仕様: [CSS Custom Properties for Cascading Variables Module Level 1](https://www.w3.org/TR/css-variables-1/)
- cascade layer の一次情報: [MDN — @layer](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@layer)
- cascade layer の仕様: [CSS Cascading and Inheritance Level 5](https://www.w3.org/TR/css-cascade-5/#layering)
- `@view-transition` の一次情報: [MDN — @view-transition](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@view-transition)
- view transition の仕様: [CSS View Transitions Module Level 2](https://www.w3.org/TR/css-view-transitions-2/)
- `prefers-reduced-motion` の一次情報: [MDN — prefers-reduced-motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion)
- `prefers-reduced-motion` の仕様: [Media Queries Level 5](https://www.w3.org/TR/mediaqueries-5/#prefers-reduced-motion)
