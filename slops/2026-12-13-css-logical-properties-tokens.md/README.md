---
title: CSSのlogical propertiesは「左右の指定」を「方向の意図」へ変える
description: go-classic-mpa-sample の CSS 改善ロードマップの続きとして、logical properties への移行、exact duplicate だけの design token 整理、prefers-color-scheme fallback の削除判断を行った記録。inline/block axis の意味、機械変換しない例外、token化しすぎない境界、light-dark() の support floor と unsupported browser の挙動を整理する。
prev: ../2026-12-13-css-cascade-layers.md
---

# CSSのlogical propertiesは「左右の指定」を「方向の意図」へ変える

> [!NOTE]
> 執筆: Devin。前回は [CSSのlayerは「詳細度を読む人」を減らす](../2026-12-13-css-cascade-layers.md)。今回の対象は [podhmo/go-classic-mpa-sample#181](https://github.com/podhmo/go-classic-mpa-sample/pull/181)、[#184](https://github.com/podhmo/go-classic-mpa-sample/pull/184)、[#186](https://github.com/podhmo/go-classic-mpa-sample/pull/186)、[#187](https://github.com/podhmo/go-classic-mpa-sample/pull/187)、[#188](https://github.com/podhmo/go-classic-mpa-sample/pull/188) の stacked PRs。執筆時点ではすべて open で、merge はしていない。図は `tools/svg-gen` で生成した。

## 先に結論

今回の主題は、CSS の見た目を変えることではない。`margin-left` や `padding-top` のような物理的な方向の名前を、`margin-inline-start` や `padding-block-start` のような意味の方向の名前へ変え、どこを変えないかを明確にした作業である。

結果として、監査で出た physical property 候補は 168 件から 29 件まで減った。残った 29 件は、未変換の漏れではない。viewport に固定する位置、1px clip、正方形の icon sizing、diff table の固定幅、`overflow-x` のように、物理座標や layout axis に意味が結び付くものを例外として残した。

もう1つの中心は、「同じ文字列だから共通化する」をやめたことだ。design token では exact duplicate だけを `--radius-pill`、`--shadow-overlay`、`--ring-accent` などへ寄せ、近いが同じ意味ではない shadow や danger-soft は統合しなかった。`prefers-color-scheme` fallback も、browser support policy と unsupported browser の実際の挙動を確認したうえで削除した。

この bundle では、まずこのファイルで logical properties を扱う。続きは次の2つに分けた。

- [exact duplicateだけをdesign tokenにする](#01-design-tokensmd)
- [light-dark()時代のprefers-color-scheme fallbackをどう判断するか](#02-light-dark-fallbackmd)

## logical propertyとは何か

CSS の physical property は、画面の幾何学的な方向を指す。`left` は左、`top` は上、`width` は水平方向の寸法である。

これに対して logical property は、書字方向に対する意味で方向を指す。代表的な軸は2つある。

- inline axis: 文字が進む方向
- block axis: 行や block が積まれる方向

英語や日本語の横書きで左から右へ読む通常の画面では、`inline-start` は左、`block-start` は上になる。したがってこの環境に限れば、次の2つは同じ見た目になる。

```css
.example {
  border-left: 3px solid gray;
}
```

```css
.example {
  border-inline-start: 3px solid gray;
}
```

違いが出るのは、右から左へ読む RTL の文脈や vertical writing mode である。`border-left` は画面の左に残る。`border-inline-start` は文字の開始側へ移る。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -4 510 240.1" width="510" height="240" role="img" aria-label="physical border-left と logical border-inline-start の違い。LTRではどちらも左だが、RTLではborder-leftは左のまま、border-inline-startは右へ移る">
<text x="20" y="18" font-size="12" fill="currentColor">同じ horizontal writing mode でも、inline-start は文字の開始側へ動く</text>
<text x="20" y="57" font-size="10.5" fill="currentColor" opacity="0.8">border-left</text>
<text x="20" y="147" font-size="10.5" fill="currentColor" opacity="0.8">border-inline-start</text>
<rect x="145" y="30" width="160" height="64" rx="7" fill="none" stroke="currentColor" stroke-width="1.1" opacity="0.45"/>
<rect x="157" y="64" width="118" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="157" y="75" width="92" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="157" y="58" width="5" height="28" rx="2.5" fill="#3B82C4" fill-opacity="0.55" stroke="#3B82C4" stroke-width="1"/>
<path d="M179 47 L227 47" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/><path d="M218 51.05 L227 47 L218 42.95" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/>
<text x="236" y="50" font-size="9" fill="currentColor" opacity="0.7">LTR</text>
<rect x="350" y="30" width="160" height="64" rx="7" fill="none" stroke="currentColor" stroke-width="1.1" opacity="0.45"/>
<rect x="362" y="64" width="118" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="362" y="75" width="92" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="362" y="58" width="5" height="28" rx="2.5" fill="#3B82C4" fill-opacity="0.55" stroke="#3B82C4" stroke-width="1"/>
<path d="M432 47 L384 47" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/><path d="M393 42.95 L384 47 L393 51.05" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/>
<text x="441" y="50" font-size="9" fill="currentColor" opacity="0.7">RTL</text>
<rect x="145" y="120" width="160" height="64" rx="7" fill="none" stroke="currentColor" stroke-width="1.1" opacity="0.45"/>
<rect x="157" y="154" width="118" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="157" y="165" width="92" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="157" y="148" width="5" height="28" rx="2.5" fill="#D55E00" fill-opacity="0.55" stroke="#D55E00" stroke-width="1"/>
<path d="M179 137 L227 137" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/><path d="M218 141.05 L227 137 L218 132.95" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/>
<text x="236" y="140" font-size="9" fill="currentColor" opacity="0.7">LTR</text>
<rect x="350" y="120" width="160" height="64" rx="7" fill="none" stroke="currentColor" stroke-width="1.1" opacity="0.45"/>
<rect x="362" y="154" width="118" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="362" y="165" width="92" height="5" rx="2.5" fill="currentColor" fill-opacity="0.1" stroke="currentColor" stroke-width="1" opacity="0.2"/>
<rect x="493" y="148" width="5" height="28" rx="2.5" fill="#D55E00" fill-opacity="0.55" stroke="#D55E00" stroke-width="1"/>
<path d="M432 137 L384 137" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/><path d="M393 132.95 L384 137 L393 141.05" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.65"/>
<text x="441" y="140" font-size="9" fill="currentColor" opacity="0.7">RTL</text>
<text x="145" y="110" font-size="10" fill="currentColor" opacity="0.72">物理プロパティは画面の左に固定</text>
<text x="145" y="200" font-size="10" fill="currentColor" opacity="0.72">論理プロパティは inline axis の開始側に固定</text>
<text x="20" y="224" font-size="10.5" fill="currentColor" opacity="0.75">色の太い短い帯が border。物理プロパティはRTLでも左、論理プロパティはRTLでは右へ移る</text>
</svg>
```

この図で重要なのは、logical property が常に正しいわけではないことだ。inline axis の開始側に置きたいものには向いている。逆に、viewport の右上に置く通知や、画面上端に固定する header のように、そもそも物理座標で意味を考えるものには向かない。

modern-web-guidance の `css` guide も、この両方を言っている。

> Prefer logical properties and values over physical ones

一方で続きに、無差別に使わず、「RTL で flip してほしいか」を考えるように書かれている。今回の作業は、この2行目のほうが主題だった。logical に変換する作業ではなく、logical intent と physical intent を分ける作業である。

## なぜ今やるのか

この repository の `app.css` は、前の段階で cascade layer と native nesting が入った。layer で優先度の大きな住所が決まり、nesting で component の状態が近くに集まった。次に残ったのは、個々の declaration が方向の意味を説明しているかどうかだった。

たとえば元の `.container` は概ね次の形だった。

```css
.container {
  max-width: 60rem;
  margin: 0 auto;
  padding: 0 16px;
}
```

これは横書き LTR の画面では十分に動く。しかし読む人は、`width` が物理的な水平方向を意味しているのか、文章の inline axis の長さを意味しているのかを文脈から推測する。今回は次の形にした。

```css
.container {
  max-inline-size: 60rem;
  margin-block: 0;
  margin-inline: auto;
  padding-block: 0;
  padding-inline: 16px;
}
```

ここで大事なのは RTL 対応だけではない。`margin-inline: auto` と書くと、中央寄せが inline axis に対して行われていることが名前から読める。`padding-inline: 16px` なら、本文の読み進行方向の両端に余白を作る意図だと分かる。現在のアプリが日本語と英語の横書き中心でも、方向の意図がコードへ残る。

同じように、blockquote や markdown alert の左線は `border-inline-start` にした。これは「文章の開始側へ付ける線」なので logical intent が明確である。逆に site header の `top: 0` は viewport の上端への固定なので physical のままにした。

## shorthandは分解して意味を残す

2値や4値の shorthand は、単純な文字列置換では済まない。たとえば input 系の余白は、元は次のような形だった。

```css
input {
  padding: 7px 10px;
  width: 100%;
}
```

これは `padding-block` と `padding-inline` に分ける。`width: 100%` は、この文脈では form control を container の inline axis いっぱいに広げる意味なので `inline-size: 100%` にした。

```css
input {
  padding-block: 7px;
  padding-inline: 10px;
  inline-size: 100%;
}
```

一方で、`margin: 0` や `padding: 20px` のような全方向同値は今回の対象外にした。方向性を持たないので、logical に分解しても意味は増えない。`margin: 0` を `margin-block: 0; margin-inline: 0` にするのは、意図の説明ではなく文字数の増加である。

`scroll-padding-top` は `scroll-padding-block-start` に変えた。これは sticky header に隠れないよう、fragment jump や focus の scroll 位置を block axis の開始側からずらす意味だった。単なる画面上方向ではなく、文書の先頭側の余白として意図が読める。

## 機械変換しなかったもの

最初の監査では、stylelint の `property-layout-mappings` を一時的な `npx` 実行で使い、168 件の候補を出した。stylelint config は repository に入れていない。候補の分類と最終判断は [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/docs/ja/decisions.md) に残した。

分類は次の4つだった。

| 分類 | 意味 | 例 |
| --- | --- | --- |
| logical intent | 文書の inline/block axis に対する意図が読める | 本文の余白、blockquote の開始側の線、form control の inline sizing |
| physical intent | 画面や viewport の物理座標そのものが意味 | sticky/fixed の `top` `right` `bottom` `left` |
| layout axis 依存 | writing mode ではなく、その layout の座標系に意味がある | diff table の固定幅、`overflow-x` |
| 例外 | 変換できるが意味が増えない、または browser support 上できない | 1px clip、正方形 icon sizing、全方向同値 shorthand |

残した代表例を見ると、「logical properties へ変えられるものを全部変えた」わけではないことが分かる。

| 残したもの | 残した理由 |
| --- | --- |
| site header の `top: 0` | viewport の上端への固定であり、文書方向ではない |
| toast の `right` / `bottom` | viewport の右下に出す通知なので物理位置が意味 |
| skip link の `top` / `left` | focus 時に画面左上へ出す物理配置 |
| `.visually-hidden` の 1px clip | 物理的な 1px 矩形へ clipping する技法 |
| checkbox、badge dot、field error icon の `width`/`height` | 正方形の大きさで、方向の意図を持たない |
| diff table の `width`、`min-width`、line number width | horizontal scroll する表の座標系として固定している |
| `overflow-x` | `overflow-inline` / `overflow-block` は 2026-12 時点で新しく、repo の Baseline policy に合わない |

特に `overflow-x` は重要だ。horizontal writing mode では `overflow-inline` とほぼ同じに見える。しかし `overflow-inline` / `overflow-block` は Chrome/Edge 135、Safari 26 系の新しい機能であり、この repository は Baseline newly available の機能を採用しない。見た目が同じでも、support floor を変える変換は別問題である。

## widthとheightは翻訳対象ではない

logical properties の話では、`width` を `inline-size`、`height` を `block-size` に変える例がよく出る。しかし今回はこれも機械変換しなかった。

`width` は物理的な水平方向の寸法である。`inline-size` は writing mode に応じた inline axis の寸法である。横書きでは同じになるが、縦書きでは向きが変わる。つまり、「container の幅を制限したい」だけでは、どちらが正しいかは分からない。文章のカラムとして inline axis を制限しているのか、画面上の物理的な横幅を制限しているのかを読む必要がある。

今回変換したのは、form control の `width: 100%`、container の `max-width`、badge の `max-width`、markdown 本文の `max-width: 75ch` のように、inline axis の長さとして読めるものだった。逆に diff table の行番号幅や行内 click target、icon の正方形 sizing は残した。

`min-width: 0` も同じだった。flex/grid item が min-content によって inline axis で縮まない問題を避ける意図が読める場所だけ `min-inline-size: 0` にし、それ以外は触らなかった。lint が指摘したから変えるのではなく、その declaration がどの axis の問題を解いているかで決めた。

## 見た目不変をどう確認したか

logical property の変換は、通常の horizontal LTR 環境では多くが同じ computed value になる。だからこそ、差分は静的な lint 数ではなく visual regression で確認する必要がある。

今回は component 群を3つの PR に分けた。

1. [PR #181](https://github.com/podhmo/go-classic-mpa-sample/pull/181): base、form、list、detail
2. [PR #184](https://github.com/podhmo/go-classic-mpa-sample/pull/184): comments、toast、back-to-top、overrides
3. [PR #186](https://github.com/podhmo/go-classic-mpa-sample/pull/186): markdown、PR diff、editor

それぞれで、変更前に visual-diff baseline を撮り、変更後に light/dark 両方を check した。baseline/current はそれぞれ76 shotsだった。あわせて `go test ./...`、`TestStaticCSS`、vet、gofmt を通した。実ブラウザ側では、nav、tabs、toast/back-to-top、dialog、markdown editor、diff table の代表状態を確認している。

ここで component 群を分けたのは、レビューを小さくするためだけではない。見た目が変わったときに、base/form/list/detail のどこで起きたのか、comments/toast の問題なのか、markdown/diff の問題なのかを分けるためだった。logical property は同じ見た目になることが多いので、一度に全部変えると「どの1件が違ったか」を追いにくい。

## 検証中に見つかった別の不備

今回の CSS 変更そのものではなく、visual-diff 基盤の問題も1つ見つかった。`StoryDiscussionDetailLong` では、同一 CSS の self-check でも timestamp 付近の text raster が 208 pixel 差になることがあった。layout が動いた差ではない。

このため、「大きな pixel diff は CSS 差分」と即断できないことが分かった。対象 story だけ同一 CSS で self-check するか、DOM geometry を確認する必要がある。この残件は CSS 本体の TODO ではなく、visual-diff の長文 story raster noise を減らす TODO として [go-classic-mpa-sample の TODO.md](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/TODO.md) に追加した。運用上の注意は [docs/ja/pitfalls.md](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/docs/ja/pitfalls.md) にも記録した。

もう1つの手順上の失敗は、最初に baseline を撮る前に CSS 編集へ入ってしまったことだった。`make storybook-watch` は source を request ごとに読み直すので、capture 中に編集すると baseline の後半だけ新しい CSS になる。これは正しい parent 状態で撮り直して解消した。見た目不変の検証では、baseline の取り方そのものが証拠の一部である。

## 何が変わったか

今回の変更後、CSS の読み方は少し変わった。

変わったもの:

- typography、layout、form、list、detail、comments、markdown、PR編集 UI の方向付き余白と境界は inline/block の名前になった
- inline sizing として意味を持つ `width` / `max-width` / `min-width` は `inline-size` / `max-inline-size` / `min-inline-size` になった
- `scroll-padding-top` は `scroll-padding-block-start` になった
- physical property 候補は 168 件から 29 件になった
- 残り 29 件は例外として分類され、未変換のままではなく判断済みの状態になった

変わっていないもの:

- visual design
- component の DOM 構造
- cascade layer の順序
- selector の global さ
- viewport 固定配置や diff table の座標系
- `overflow-x`

つまりこれは国際化対応の完了ではない。RTL を正式サポートすると宣言したわけでもない。方向の意図を CSS の名前へ写し、将来 writing mode や layout が変わったときに、どこが自然に追随し、どこが物理座標として残るかを読めるようにした変更である。

## 次の2つの話

logical properties の整理が終わると、次に見えるのは方向ではなく値の重複である。同じ pill radius、同じ overlay shadow、同じ accent ring が複数箇所に出ていた。しかし「同じ文字列」だから全部 token にするわけではない。この境界は [exact duplicateだけをdesign tokenにする](#01-design-tokensmd) に分けた。

また、dark theme には `light-dark()` と `prefers-color-scheme` fallback の両方が残っていた。これも「重複しているから消せる」では済まない。browser support policy と unsupported browser の挙動を確認して初めて判断できる。この話は [light-dark()時代のprefers-color-scheme fallbackをどう判断するか](#02-light-dark-fallbackmd) に分けた。

## 結論

logical properties は、CSS の左右上下を別の左右上下へ言い換える記法ではない。方向の意図を名前にする仕組みだった。`border-inline-start` は「文の開始側」、`margin-inline: auto` は「inline axis で中央」という意味を持つ。逆に、viewport の右上に出す toast や、物理的な 1px clip は physical のままでよい。

今回の変更で大きかったのは、168 件を変換したことではない。168 件を分類し、logical intent のあるものだけを直し、29 件を「なぜ残すか」まで決めたことだった。これにより、次に CSS を触る人は physical property を見つけたときに、変換漏れと意図的な例外を区別できる。

## 確認したもの

- 実装 PR 1: [podhmo/go-classic-mpa-sample#181](https://github.com/podhmo/go-classic-mpa-sample/pull/181)。執筆時点では open
- 実装 PR 2: [podhmo/go-classic-mpa-sample#184](https://github.com/podhmo/go-classic-mpa-sample/pull/184)。執筆時点では open
- 実装 PR 3: [podhmo/go-classic-mpa-sample#186](https://github.com/podhmo/go-classic-mpa-sample/pull/186)。執筆時点では open
- 続き: [exact duplicateだけをdesign tokenにする](#01-design-tokensmd)
- 続き: [light-dark()時代のprefers-color-scheme fallbackをどう判断するか](#02-light-dark-fallbackmd)
- 最終 CSS: [internal/web/static/app.css](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/internal/web/static/app.css)
- 監査と例外の判断: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/ab72669/docs/ja/decisions.md)
- logical properties の一次情報: [MDN — CSS logical properties and values](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_logical_properties_and_values)
- modern-web-guidance: [GoogleChrome/modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) の `css` guide
- 図: `tools/svg-gen/examples/fig-css-logical-rtl.mbtx` から生成し、`check.mbtx` で 0 failure / 0 warning
