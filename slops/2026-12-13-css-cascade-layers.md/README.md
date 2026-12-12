---
title: CSSのlayerは「詳細度を読む人」を減らす — backend engineer向けのcascade layerと今回の移行
description: 前回決めたCSS改善ロードマップの構造変更として、go-classic-mpa-sample の app.css を cascade layers に分けた記録に、native nesting で状態/fallbackをcomponent近くへ寄せた続編を添えたbundle。backend engineer向けに cascade、specificity、layer order、unlayeredの罠、nested selectorの境界、modern-web-guidanceとの付き合い方を整理する。
prev: ../2026-12-12-css-dead-code-investigation.md
---

# CSSのlayerは「詳細度を読む人」を減らす — backend engineer向けのcascade layerと今回の移行

> [!NOTE]
> 執筆: Devin。前回は [CSSのdead code調査では、「消すこと」より「消せる根拠」を先に作った](../2026-12-12-css-dead-code-investigation.md)。今回の対象は [podhmo/go-classic-mpa-sample#177](https://github.com/podhmo/go-classic-mpa-sample/pull/177) で、merge済み。前回の調査で決めたロードマップのうち、`@layer` を導入する段階を実装した。図は `tools/svg-gen` で生成した。このbundleには続きとして [native nestingの記事](#01-css-native-nestingmd) がある。

## 先に結論

今回の変更は、CSSを消したり、見た目を新しくしたりする変更ではない。`internal/web/static/app.css` にあった全 rule を、`reset` / `base` / `layout` / `components` / `utilities` / `overrides` という6つの cascade layer に分けた。selector と declaration は変えず、rule の住所と優先度の意味を明示した。

何ができるようになったかというと、今後 CSS を削除したり移動したりするときに、「この rule はどのくらい強くなければいけないのか」をファイル全体の source order から逆算しなくてよくなる。base の見た目を component が上書きするのは自然で、overrides は viewport や文脈による例外である、という契約がファイルの構造に入った。さらに `TestStaticCSS` が layer 順と unlayered rule の残留を見るので、一部だけ layer に入れて意味が変わる状態を機械的に防げる。

一方で、今回の変更だけでは component 内の rule 群はまだ長い。native nesting への再編、dead code 削除、logical property の整理は別 PR のままである。layer は CSS の module system でも namespace でもない。selector は依然として global にマッチする。

## backend engineer向けの最小モデル: CSSは順次実行ではなく rule engine

backend のコードに慣れていると、CSSファイルは上から順に実行される手続きのように見える。実際には違う。ブラウザは各 element について、マッチした rule を集め、同じ property に複数の宣言があれば cascade と呼ばれる規則で勝者を決める。後から要素へ「適用する」のではなく、最初から競争の結果だけが見える。

author stylesheet の通常 style に限って雑に言うと、まずマッチしない rule は候補から外れ、残った rule の勝敗はこの順で決まる。

1. layer の優先順位
2. selector の specificity
3. source order

厳密には inline style、`!important`、user stylesheet、browser default、animation、scoping proximity などが先や途中に入る。ただし今回の話の中心は、application が書く通常の CSS なので、まずはこの4段でよい。詳細な順序は [MDN の cascade の説明](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_cascade/Cascade)に書かれている。

backend engineer向けに言い換えると、layer は config source の precedence に似ている。framework default、application default、environment config、local override のように、同じ key でも source ごとに優先度が決まっているものだ。CSSでは、その source の束を自分で宣言できる。ただし layer の中では CSS 固有の specificity と source order が残る。全部がフラットな key-value merge になるわけではない。

## layerとは何か

`@layer` は、rule を役割ごとの優先度ゾーンへ入れる仕組みだ。最初に順序を宣言する。

```css
@layer reset, base, layout, components, utilities, overrides;
```

通常 style では、後に宣言された layer ほど強い。今回の順なら `overrides` が最も強く、`reset` が最も弱い。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="4.975 10 379.92500000000007 276.2" width="380" height="276" role="img" aria-label="cascade layer の宣言順と優先度。reset から overrides へ進むほど通常styleでは強い。layer が違えば specificity より先に layer 順で決まる">
<rect x="46" y="220" width="150" height="34" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="121" y="237" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">reset</text>
<rect x="46" y="180" width="150" height="34" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="121" y="197" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">base</text>
<rect x="46" y="140" width="150" height="34" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="121" y="157" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">layout</text>
<rect x="46" y="100" width="150" height="34" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="121" y="117" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">components</text>
<rect x="46" y="60" width="150" height="34" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="121" y="77" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">utilities</text>
<rect x="46" y="20" width="150" height="34" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="121" y="37" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">overrides</text>
<text x="18" y="237" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">1</text>
<text x="18" y="197" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">2</text>
<text x="18" y="157" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">3</text>
<text x="18" y="117" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">4</text>
<text x="18" y="77" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">5</text>
<text x="18" y="37" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">6</text>
<path d="M230 234 L230 40" fill="none" stroke="#56B4E9" stroke-width="2"/><path d="M234.05 49 L230 40 L225.95 49" fill="none" stroke="#56B4E9" stroke-width="2"/>
<text x="246" y="96" font-size="11" fill="currentColor">通常styleでは</text>
<text x="246" y="112" font-size="11" fill="currentColor">上ほど強い</text>
<text x="246" y="140" font-size="10" fill="currentColor" opacity="0.7">数字は宣言順</text>
<text x="46" y="274" font-size="11" fill="currentColor">layer が違えば、specificity より先にこの上下で勝敗が決まる</text>
</svg>
```

重要なのは、layer 間では specificity より先に layer 順が効くことだ。たとえば次の例では、`.card .button` のほうが `.button` より具体的だ。それでも `components` は `base` より後に宣言されているので、`.button` のほうが勝つ。

```css
@layer base, components;

@layer base {
  .card .button {
    color: black;
  }
}

@layer components {
  .button {
    color: white;
  }
}
```

layer を使わない場合は、`.card .button` のほうが specificity が高いので black になる。layer を入れた途端に勝敗が変わる。ここが便利さでもあり、移行時の事故元でもある。

また、layer block の出現順そのものではなく、先の `@layer reset, base, ...` の宣言が layer 順を決める。block がファイルのどこにあっても、layer が違えば宣言順に従う。layer 内で初めて specificity と source order が効く。

## unlayered rule が一番危ない

移行時に一番大事な規則は、通常 style では unlayered rule が layered rule より強いことだ。次の例では、後に出てくる `:root p` のほうが specificity も高い。しかし `p` は layer の外にあるので red が勝つ。

```css
p {
  color: red;
}

@layer theme {
  :root p {
    color: blue;
  }
}
```

この性質があるため、「とりあえず半分だけ layer に入れる」は危険である。layer に入っていない rule は、layer に入れた rule より強くなる。移行前は単なる source order や specificity で負けていた rule が、layer 化した rule へ勝つようになる。

`!important` ではさらに逆向きの規則が入る。重要な部分だけ書くと、important declaration では layer 内の宣言が unlayered より強く、先に宣言された layer が後の layer より強くなる。今回の `app.css` には `.visually-hidden` や reduced-motion に `!important` が残っているが、同じ property を competing important declaration 同士で戦わせる設計にはしていない。移行時に relevant な競合は出なかった。それでも、layer を入れたCSSで `!important` を増やすのは避けたい。

## 今回は何をどう分けたか

今回の layer の意味はおおよそ次のとおりである。

| layer | 入れたもの |
| --- | --- |
| reset | universal selector による box-sizing の初期化 |
| base | design token、element default、focus ring、search highlight、view transition の土台 |
| layout | container、page-head、main content、site chrome の骨格 |
| components | button、badge、card、form、comment、markdown typography、navigation などの再利用 UI |
| utilities | `.muted`、`.visually-hidden`、`.skip-link` などの用途が狭い helper |
| overrides | narrow viewport、coarse pointer、特定 context での例外的な上書き |

変更後の [internal/web/static/app.css](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797088515-css-cascade-layers/internal/web/static/app.css) の先頭は、この順序を明示している。

```css
@layer reset, base, layout, components, utilities, overrides;
```

ここで気をつけたいのは、これはフォルダ分けではないことだ。「見た目上の部品だから components」というだけでは不十分で、実際の cascade の勝敗を保つ必要がある。layer 分類は taxonomy ではなく、priority contract である。

## 具体例: nav menu で一度見た目が変わった

今回一番分かりやすかったのが header navigation だった。対象となる要素は、Markup 上で `.btn` と `.nav-menu-summary` の両方を持つ。

```html
<summary class="nav-menu-summary btn">Menu</summary>
```

元の CSS では、概ね次の関係だった。

```css
.btn {
  display: inline-block;
}

.nav-menu-summary {
  display: none;
}
```

同じ要素に両方がマッチする。`.nav-menu-summary` と `.btn` はどちらも class 1つ分の specificity だが、`.nav-menu-summary` が後に書かれているので、desktop では `display: none` が勝ち、Menu button は隠れる。narrow viewport では別の media query が `.nav-menu-summary` を `inline-block` に戻す。

最初の layer 分けでは、`.btn` は `components`、nav menu は header の骨格なので `layout` に入れた。見た目は taxonomy として自然に見える。しかし layer 順では `layout` より `components` が強い。すると次の形になる。

```css
@layer layout {
  .nav-menu-summary {
    display: none;
  }
}

@layer components {
  .btn {
    display: inline-block;
  }
}
```

この場合、`.btn` と `.nav-menu-summary` の specificity は同じでも、`.btn` が強い layer にあるので `.btn` が勝つ。desktop の header に Menu が見えてしまった。実際、最初の visual-diff では多くの screenshot が変わり、ImageMagick `compare -metric AE` の差分 pixel count が 528 になるものが並んだ。pixel 数そのものが原因を示すわけではないが、「小さな構造変更のはずが広い範囲で動いた」ことは明確だった。

修正は、`.btn` を弱くするのではなく、nav menu の rule を `components` へ移すことだった。`.nav-menu-summary` は `.btn` と同じ要素で競争する部品なので、同じ layer の中で元の specificity/source order に従わせる。narrow viewport 用の media query は、例外的な上書きとして `overrides` に残した。

最終形を簡略化すると次のようになる。

```css
@layer components {
  .btn {
    display: inline-block;
  }

  .nav-menu-summary {
    display: none;
  }
}

@layer overrides {
  @media (max-width: 40em) {
    .nav-menu-summary {
      display: inline-block;
    }
  }
}
```

ここで重要なのは、「nav は layout だから layout layer」という抽象分類を優先しなかったことだ。CSS layer の分類は、名前の美しさよりも、実際に競争する rule が元と同じ勝敗になることを優先する。この判断は [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797088515-css-cascade-layers/docs/ja/decisions.md) にも記録した。

## 何が変わり、何が変わっていないか

diff は大きい。rule が layer block へ移動したので、見た目上は大規模な入れ替えに見える。しかし意味上の変更点は少ない。

変わったもの:

- 全 rule が6つの layer のどれかに入った
- layer 順がファイル先頭で宣言された
- unlayered style rule が残ると `TestStaticCSS` が失敗する
- narrow/coarse-pointer/context 依存の上書きは `overrides` に集まった
- nav menu は `.btn` と競争する実態に合わせて `components` に入った

変わっていないもの:

- selector は変えていない
- declaration は変えていない
- rule を削除していない
- ファイルは分割していない
- `@scope` は使っていない
- visual design は変えていない

つまりこれは「CSSを新しい書き方へ移行した」というより、「今ある CSS の優先度を、後で安全に触れる形で固定した」変更である。

## 機械確認は何を見たか

今回の確認は4段階だった。

1つ目は rule の保存確認である。一時 script で、layer 化前後の CSS を parse し、comment と layer wrapper を除いた rule context、selector、body の multiset を比較した。missing と extra が 0 だった。比較用の script は監査用の一時物なので repository には入れていない。

2つ目は invariant test である。[internal/web/web_test.go](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797088515-css-cascade-layers/internal/web/web_test.go) の `TestStaticCSS` に、top-level rule を走査する小さな scanner を足した。最初の statement が正確に `@layer reset, base, layout, components, utilities, overrides;` で、その後の top-level block が宣言済み layer だけであり、layer 順を逆行しないことを確認する。

3つ目は既存の test 群である。`go test ./...`、`make test-storybook`、`go vet ./...`、gofmt 確認を通した。

4つ目は visual 確認である。変更前に baseline を作り、変更後に `tools/visual-diff.sh check all` を実行した。light/dark それぞれ76 shots で baseline との差が threshold 内だった。さらに storybook を実ブラウザで開き、desktop issue list/detail、markdown editor、PR files、削除 dialog、toast、360px nav の open/close、full 幅への復帰を確認した。

ここで visual-diff と実ブラウザ確認を両方やったのは、見た目不変の対象が違うからだ。visual-diff は広い story matrix を機械的に比較する。実ブラウザ確認は、nav menu の開閉や dialog/toast のような操作して初めて見える状態を見る。layer 化で起きた desktop Menu 表示も、最初は visual-diff の広い差分として見つかった。

## layerを入れても解決しないこと

layer は便利だが、CSS の問題を全部解決するものではない。

まず、layer は namespace ではない。`.btn` は依然として global にマッチする。component 同士の衝突を防ぐには、layer だけではなく selector の設計、native nesting、将来的な `@scope` のような別の仕組みが必要である。

次に、layer は rule の近さを保証しない。今回は rule を layer へ移しただけなので、`.label-badge` の base、hover、focus、`@supports` fallback が近くに来たわけではない。それは native nesting への再編で扱う。

最後に、layer は dead code を消さない。今回の変更後も rule 数は同じである。削除には、coverage だけではなく rendered HTML inventory、dynamic class family、runtime state、visual-diff を組み合わせた前回の手順が必要である。

## 次に進むときの読み方

次の native nesting 移行では、layer の内側で component の base/state/fallback を近くへ集める。たとえば `.label-badge` なら、base style、focus-visible、hover、reduced-motion、`@supports` を一か所で読めるようにする。このときも layer をまたぐ移動ではないので、layer 間の優先度は変わらない。ただし nesting は selector specificity を変えやすいので、また別の visual-diff が必要になる。

この順番には意味がある。先に layer で大きな priority zone を固定し、次に zone の内側で局所的な構造を整える。一度に両方やると、見た目が変わったときに layer 順のせいか nesting のせいか分からない。

## 結論

cascade layer は、CSS に優先度の住所を作る仕組みだった。backend engineer向けに言えば、巨大な設定ファイルを1つの flat map として扱うのではなく、precedence の決まった config source へ分けるようなものだ。ただし CSS では layer の中にも specificity と source order が残るし、unlayered rule は通常 style では layered rule より強い。ここを外すと、構造を整理しただけなのに見た目が変わる。

今回の変更では、全 rule を6つの layer に入れ、layer 順を宣言し、unlayered 残留を test で防ぐところまで行った。nav menu の分類では、抽象的な「nav は layout」より、`.btn` と競争する実際の cascade を優先した。これにより、見た目は変えずに、次の nesting・dead code 削除・token 整理を進める基盤ができた。

## 確認したもの

- 実装 PR: [podhmo/go-classic-mpa-sample#177](https://github.com/podhmo/go-classic-mpa-sample/pull/177)。merge済み
- 前回の調査記事: [CSSのdead code調査では、「消すこと」より「消せる根拠」を先に作った](../2026-12-12-css-dead-code-investigation.md)
- 続き: [native nestingで「このcomponentの状態はどこ？」を減らす](#01-css-native-nestingmd)
- 変更後の CSS: [internal/web/static/app.css](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797088515-css-cascade-layers/internal/web/static/app.css)
- invariant test: [internal/web/web_test.go](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797088515-css-cascade-layers/internal/web/web_test.go)
- 分類の判断: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1797088515-css-cascade-layers/docs/ja/decisions.md)
- cascade の一次情報: [MDN — CSS cascade](https://developer.mozilla.org/en-US/docs/Web/CSS/CSS_cascade/Cascade)
- 図: `tools/svg-gen/examples/fig-css-layer-order.mbtx` から生成し、`check.mbtx` で 0 failure / 0 warning
