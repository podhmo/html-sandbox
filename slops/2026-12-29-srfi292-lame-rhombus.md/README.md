---
title: endで閉じるScheme――SRFI 292 LameとRhombusの文法比較
description: SRFI 292 Lameのdraftを読み、Rationaleが比較対象に挙げるSRFI 49/105/110/119、周辺reader SRFI、WIP実装がimportするSRFI 1/13/26/253を確認しながら、行指向・明示的end・let行・if-but・doブロックの具体例をScheme相当形つきで解説する。Racket側はRhombusに絞り、shrubbery notationとenforestationの2段構え、インデント、infix、条件分岐、局所束縛の違いを比較するAI-written bundle。
audience: developers,niche
---

# endで閉じるScheme――SRFI 292 LameとRhombusの文法比較

> 執筆: Devin。対象は[SRFI 292: Lame, a Line and Block Syntax for Scheme](https://srfi.schemers.org/srfi-292/srfi-292.html) draft #1（2026-12-20公開、2026-12-29確認）。Rationaleが挙げる[SRFI 49](https://srfi.schemers.org/srfi-49/srfi-49.html)、[SRFI 105](https://srfi.schemers.org/srfi-105/srfi-105.html)、[SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html)、[SRFI 119](https://srfi.schemers.org/srfi-119/srfi-119.html)を対象に仕様・例・設計比較を読み、readerに関係する[SRFI 22](https://srfi.schemers.org/srfi-22/srfi-22.html)、[SRFI 30](https://srfi.schemers.org/srfi-30/srfi-30.html)、[SRFI 62](https://srfi.schemers.org/srfi-62/srfi-62.html)、WIP実装がimportする[SRFI 1](https://srfi.schemers.org/srfi-1/srfi-1.html)、[SRFI 13](https://srfi.schemers.org/srfi-13/srfi-13.html)、[SRFI 26](https://srfi.schemers.org/srfi-26/srfi-26.html)、[SRFI 253](https://srfi.schemers.org/srfi-253/srfi-253.html)も確認した。Racket側は依頼者の補足に従って[Rhombus](https://docs.racket-lang.org/rhombus/index.html)に絞る。図は`tools/svg-gen`のcolorful optionで生成した。

[SRFI 292](https://srfi.schemers.org/srfi-292/srfi-292.html)は、Schemeの代替構文Lameを提案するdraftである。名前の通り「line and block syntax」なのだが、Python風でもWisp風でもなく、インデントではなく改行だけを意味のある空白にする。ブロックは末尾の`:`か`then`で開き、`end`、行末の`.`、全部閉じる`!`で閉じる。コピーした行を貼り直したときに字下げ量が意味を変えない、という一点がこの提案の中心だ。

一方、比較対象のRhombusも行とブロックの言語だが、こちらは[shrubbery notation](https://docs.racket-lang.org/shrubbery/index.html)が行・インデント・`:`・縦棒を構造として読む。そのうえでRhombus本体がmacro expansionとenforestationを進める。つまり、見た目が少し似ている部分があっても、構文の責務の置き方はかなり違う。

SRFI 292本文はsample implementationを「forthcoming」としているが、2026-12-29時点では作者の[WIP実装リポジトリ](https://codeberg.org/aartaka/lame)と[mailing list](https://srfi-email.schemers.org/srfi-292/)が既に公開されている。以下では制度上の土台をdraft #1に置きつつ、Lameのコード例はmailing listとWIP実装が示す次版予告形に揃え、draft #1との差をその都度明示する。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -3 578 301" width="578" height="301" role="img" aria-label="SRFI 292のLameは行と明示的endをScheme S式へ写す薄い表層で、Rhombusはshrubbery notationを読んでからexpansionとenforestationで構文解析する比較図">
<text x="20" y="20" font-size="13" fill="currentColor">Lame (SRFI 292)</text>
<path d="M20 24.6 L127.25000000000003 24.6" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="20" y="156" font-size="13" fill="currentColor">Rhombus</text>
<path d="M20 160.6 L70.05 160.6" fill="none" stroke="currentColor" stroke-width="2"/>
<rect x="20" y="40" width="94" height="54" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.8"/>
<text x="67" y="60.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">surface</text>
<text x="67" y="73.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">text</text>
<rect x="150" y="40" width="122" height="54" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.8"/>
<text x="211" y="60.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">lines +</text>
<text x="211" y="73.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">explicit end</text>
<rect x="308" y="40" width="122" height="54" rx="8" fill="none" stroke="#00A876" stroke-width="1.8"/>
<text x="369" y="60.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Scheme</text>
<text x="369" y="73.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">S-expressions</text>
<rect x="466" y="40" width="112" height="54" rx="8" fill="none" stroke="#00A876" stroke-width="1.8"/>
<text x="522" y="60.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Scheme</text>
<text x="522" y="73.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">macro/eval</text>
<path d="M117 67 L147 67" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M138 71.05 L147 67 L138 62.95 Z" fill="#3B82C4" stroke="#3B82C4" stroke-width="2"/>
<text x="132" y="89" font-size="12" text-anchor="middle" fill="currentColor">read</text>
<path d="M275 67 L305 67" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M296 71.05 L305 67 L296 62.95 Z" fill="#3B82C4" stroke="#3B82C4" stroke-width="2"/>
<text x="290" y="89" font-size="12" text-anchor="middle" fill="currentColor">façade</text>
<path d="M433 67 L463 67" fill="none" stroke="#00A876" stroke-width="2"/><path d="M454 71.05 L463 67 L454 62.95 Z" fill="#00A876" stroke="#00A876" stroke-width="2"/>
<text x="20" y="116" font-size="10.5" fill="currentColor">newline は意味を持つが、indentation は意味を持たない</text>
<rect x="20" y="176" width="94" height="54" rx="8" fill="none" stroke="#E69F00" stroke-width="1.8"/>
<text x="67" y="196.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">surface</text>
<text x="67" y="209.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">text</text>
<rect x="150" y="176" width="122" height="54" rx="8" fill="none" stroke="#E69F00" stroke-width="1.8"/>
<text x="211" y="196.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">shrubbery</text>
<text x="211" y="209.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">groups</text>
<rect x="308" y="176" width="122" height="54" rx="8" fill="none" stroke="#E69F00" stroke-width="1.8"/>
<text x="369" y="196.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">expansion +</text>
<text x="369" y="209.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">enforestation</text>
<rect x="466" y="176" width="112" height="54" rx="8" fill="none" stroke="#E69F00" stroke-width="1.8"/>
<text x="522" y="196.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">parsed</text>
<text x="522" y="209.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Rhombus</text>
<path d="M117 203 L147 203" fill="none" stroke="#E69F00" stroke-width="2"/><path d="M138 207.05 L147 203 L138 198.95 Z" fill="#E69F00" stroke="#E69F00" stroke-width="2"/>
<text x="132" y="225" font-size="12" text-anchor="middle" fill="currentColor">read</text>
<path d="M275 203 L305 203" fill="none" stroke="#E69F00" stroke-width="2"/><path d="M296 207.05 L305 203 L296 198.95 Z" fill="#E69F00" stroke="#E69F00" stroke-width="2"/>
<text x="290" y="225" font-size="12" text-anchor="middle" fill="currentColor">parse</text>
<path d="M433 203 L463 203" fill="none" stroke="#E69F00" stroke-width="2"/><path d="M454 207.05 L463 203 L454 198.95 Z" fill="#E69F00" stroke="#E69F00" stroke-width="2"/>
<text x="20" y="252" font-size="10.5" fill="currentColor">line・indentation・:・| が grouping を作り、operator precedence は後段</text>
<text x="20" y="286" font-size="10" fill="currentColor" opacity="0.75">太い実線が read/parse の流れ。色は言語の区別だけで、意味の強弱ではない</text>
</svg>
```

この図では青い実線のレーンがLame、オレンジの実線のレーンがRhombus、緑は両者の外にあるScheme側の共有部を示す。色は言語の区別だけで、上下のレーンだけでも同じ対応が読めるようにしてある。

## 先に結論

- Lameは「インデント構文」ではない。改行は意味を持つが、字下げ量は意味を持たない。
- LameはScheme S式への薄いfaçadeで、任意のマクロを特殊構文なしに包むことを優先する。
- Rhombusはshrubbery notationを中間表現に持つ言語で、infixの解決やmacro expansionは後段のparseに住む。
- 両者はどちらも行指向だが、Lameは制約付きeditorでの編集しやすさ、Rhombusは視覚的構造と言語拡張の統合を優先する。
- 2026-12-29時点でSRFI 292はdraftで、本文には「sample implementation will be forthcoming」とある。ただし作者のWIP実装とmailing listでの修正予告は既にあり、変換例は完成実装の出力ではなく、次版予告形をdraft #1と公開議論から手でSchemeへ読み替えたものとして扱う。

## 30秒の対照表

| 観点 | Lame | Rhombus |
| --- | --- | --- |
| 行の意味 | 1行が1つの式かブロック境界 | 同じ字下げの行がgroupになる |
| インデント | 意味を持たない | 意味を持つ |
| ブロック開始 | 行末の`:`または`then`。記事の例は次版予告の空白つき` :` | `:`、または縦棒のalternative |
| ブロック終了 | `end`、行末`.`、全部閉じる`!` | 字下げが戻る。一行化には`;`やguillemetもある |
| 手続き呼出し | `display "Hello!"`のように空白区切り | `display("Hello!")`のような通常の関数呼出し形 |
| infix | 提案しない。prefixとinline colonを使う | 言語側がinfix operatorとprecedenceを持つ |
| 条件分岐 | `if`/`but if`/`but`の専用チェーン | `if`、`cond`、`match`、多肢`fun` |
| 反復 | 標準Schemeの`do`を書き直す専用ブロック | 言語側の反復・集合操作。ここでは詳細を扱わない |
| マクロとの距離 | S式の見え方を変えるreader的な facade | expansionとenforestationがparseに組み込まれる |

## 読み順

1. [4つの代替構文SRFI](#01-srfi-landscapemd) — SRFI 49/105/110/119が何を解決しようとしたか、Lameが何を引き継ぎ何を拒否したか
2. [Lameの具体例](#02-lame-examplesmd) — line、inline colon、`let`行、`if-but`、`do`、`.`と`!`をScheme相当形つきで読む
3. [Rhombusとの比較](#03-rhombus-comparisonmd) — shrubbery notation、enforestation、factorialと局所束縛の対応、編集哲学の違い
4. [原典ノート](#04-source-notesmd) — どの資料をどこまで読んだか、周辺SRFI 22/30/62、未確定な点

最初に文法だけ知りたいなら[Lameの具体例](#02-lame-examplesmd)へ進んでよい。設計判断の方が大事なら、先に[4つの代替構文SRFI](#01-srfi-landscapemd)を読むと、なぜSRFI 292がわざわざ`end`を選んだのかが分かりやすい。
