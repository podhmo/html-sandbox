# Rhombusとの比較――似ている行構文、違う責務

## Rhombusは「括弧を減らしたRacket」ではない

RhombusはRacket上に作られた言語だが、単に`#lang racket`の括弧を減らしたものではない。従来のRacketはS式readerがソースをdatumへ読む。Rhombusは、まず[shrubbery notation](https://docs.racket-lang.org/shrubbery/index.html)が文字列をgroup、block、alternativeへ組み立て、その後にRhombusがparseする。

[Rhombus Language Model](https://docs.racket-lang.org/rhombus-model/syntax-model.html)はこの後段を、macro expansionとenforestationをinterleaveさせる処理として説明する。enforestationはinfix operatorのprecedenceを解決する。つまりshrubbery notation自体には演算子優先順位がなく、Rhombusという言語の側が意味づけをする。

この2段構えがLameとの大きな違いだ。LameはScheme S式への薄い変換に近い。Rhombusは、表層のgroupingと言語のparseを分けた本格的な言語構文である。

## shrubbery notationの基本

[Shrubbery NotationのQuick Overview](https://docs.racket-lang.org/shrubbery/example.html)と[Groups and Blocks](https://docs.racket-lang.org/shrubbery/group-and-block.html)を読むと、中心規則は次のようにまとめられる。

- 同じ字下げで並んだ行は別々のgroupになる
- `:`はblockを始める
- 縦棒はalternativeを始める
- block内では`;`で改行の代わりにgroupを区切れる
- `(...)`、`[...]`、`{...}`はgroupを内側に持つtermで、内側では`,`が区切りになる
- 字下げした行がoperatorで始まるとき、前行の続きになりうる
- shrubbery notation自体はoperator precedenceを定義しない

Rhombusの関数定義はこう書く。

```
fun cell(n):
  rectangle(~width: n, ~height: n, ~fill: ColorMode.inherit)
```

`:`以下の字下げされた部分がbodyだ。`~width`のような`~`始まりはkeywordで、通常のidentifierとは別の構文カテゴリになっている。これもLameにはない層である。

## factorialで並べて読む

Lameの例はこうだった。

```
define (factorial n) :
  if zero? n :
   . 1
  but :
   let n-1 - n 1
   * n : factorial n-1 !
```

同じ計算をRhombus風に書くと、たとえばこうなる。

```
fun factorial(n):
  if n == 0
  | 1
  | n * factorial(n - 1)
```

このLame例も、前章に合わせて次版予告形で書いている。だからリテラルは`. 1`で、block colonは空白つきの`n) :`だ。公開済みdraft #1の表記ではなく、今後変わりうる点なので、比較の主眼はあくまで構造の違いに置く。

このRhombus例は、[Rhombus Guideのconditionals](https://docs.racket-lang.org/rhombus-guide/conditional.html)にある`if`構文から組み立てたものだ。ガイドでは`if`がtest expressionの後に2つのalternativeを取り、最初がthen、次がelseと説明されている。

対応を見る。

| 部分 | Lame | Rhombus |
| --- | --- | --- |
| 関数定義 | `define (factorial n) :` | `fun factorial(n):` |
| 条件 | `zero? n`がprefix適用 | `n == 0`がinfix |
| then/else | `but`でelse側を開始 | 縦棒の2つのalternative |
| 再帰の掛け算 | `* n : factorial n-1` | `n * factorial(n - 1)` |
| 関数呼出し | `factorial n-1`のように空白区切り | `factorial(n - 1)` |
| ブロック終了 | `end`や`!` | 字下げが戻る |

見た目の行数は近いが、読み方は逆だ。Lameは`but`や`!`を見て構造を確定する。Rhombusは字下げと縦棒の位置を見て構造を確定する。

## condとmatchならRhombusはさらに宣言的になる

Rhombusのガイドでは、複数条件には`cond`、値の分解には`match`が推されている。例えばFibonacciならこうだ。

```
fun fib(n):
  cond
  | n == 0: 1
  | n == 1: 1
  | ~else: fib(n-1) + fib(n-2)
```

さらに、関数定義とパターンマッチを融合できる。

```
fun
| fib(0): 1
| fib(1): 1
| fib(n): fib(n-1) + fib(n-2)
```

Lameの`if-but`チェーンは、少なくともWIP実装の方向ではScheme `cond`を組み立てる表層構文だ。Rhombusの`cond`や多肢`fun`は、言語側が用意した分岐・パターンマッチ構文である。だから`cond`への対応だけ見ればLameとRhombusは近い。ただしRhombus側は、そこから先に`match`や多肢`fun`のような言語設計がある。

## 局所束縛は意外に似ている

Lameの`let`行は、ブロック末尾まで効く名前付けだった。

```
define (use-key key) :
  let trimmed string-trim key char-whitespace?
  let len string-length trimmed
  display len
end
```

Rhombusでも、ローカルblockの中で`let`を行単位に並べられる。[Quick Introduction to Rhombus](https://docs.racket-lang.org/rhombus-quick/index.html)では、同じ名前を後で再束縛すると以前の変数を変更するのではなく、後のbindingが見えると説明されている。

```
fun use-key(key):
  let trimmed = string_trim(key, char_whitespace)
  let len = trimmed.length()
  println(len)
```

これは仮想的な対応例で、関数名はRhombus標準の確認ではなくLame側の名前をなぞったものだ。構文だけを見ると、どちらも「小さな名前を順に付けて、深いネストを避ける」スタイルを正面から扱っている。

ただし仕組みは違う。Lameの`let`行は、Schemeの`let*`系列へ落とすための特例だ。Rhombusの`let`は、Rhombusのローカルbinding formで、字下げされたblockの中に普通の構文要素として現れる。似ているのは書き味で、実装されている層は違う。

## infixの有無が読み味を分ける

Lameにはinfixを導入する仕組みがない。inline colonは括弧を減らすが、演算子の位置はprefixのままだ。

```
* n : factorial n-1
```

これは`(* n (factorial n-1))`なので、Schemeを読める人には構造が明確だ。一方、数式としては演算子が先頭へ移る。

Rhombusは逆だ。

```
n * factorial(n - 1)
```

shrubbery notationはここで優先順位を決めず、Rhombusのparseが`*`と`+`や関数適用の関係を解決する。[Rhombus Guideのconditionals](https://docs.racket-lang.org/rhombus-guide/conditional.html)には、comparison operatorsや`&&`、`||`とarithmetic operatorsのprecedenceの説明がある。

この差はSRFI 105への態度でもある。SRFI 105はinfixをScheme readerへ持ち込んだが、Lameはその路線を採用しなかった。Rhombusはinfixを言語の中心に置いた。

## 編集哲学はほぼ逆

LameのRationaleは、インデント構文の編集しにくさを問題にする。ブロックを別の深さへ貼ると全行を再indentしなければならない。等幅でない環境では深さが分かりにくい。`ed(1)`やNotepad的な環境でも編集できる構文が欲しい。この問題意識から、`end`と`.`と`!`が出てくる。

Rhombusは逆に、字下げを構文の一部として使う。そのため視覚構造と実際の構造がずれにくい。一方で、ブロックを別の深さへ移すときに字下げは意味を持つ。これは欠点というより、別の優先順位である。

| 編集場面 | Lame | Rhombus |
| --- | --- | --- |
| ブロックを浅い場所へ貼る | 行の字下げは調整不要。ただし`end`や`!`の対応は要確認 | 字下げそのものが意味なので調整が必要 |
| 閉じ忘れの見え方 | `end`不足として明示的に残るが、`!`で隠れることもある | 字下げが意図と違うと、構文エラーか意図外groupになりうる |
| 非等幅・貧弱なeditor | 字下げ量を読めなくても構造記号がある | 字下げ量が読めないと構造把握が難しい |
| IDE支援 | なくても編集しやすいことを重視 | DrRacketなどの支援と相性がよい |
| 複雑な式 | S式へ逃がせる | operator continuationや括弧で自然に続けられる |

ここで注意したいのは、Lameでも編集が無条件に楽ではないことだ。`!`は全部閉じるため、移動先で開いているブロック数が違えば閉じすぎる。`end`を丁寧に書くなら確認対象が増える。字下げを気にしない代わりに、閉じ記号を気にする。

## macroとの関係

Lameはmacroを特別扱いしないことを重視する。任意のScheme formを`name args:`と`end`で包めばよい。これは「syntaxはS式のfacade」という割り切りに合っている。

Rhombusは、macro expansionがparseの中心にある。shrubbery notationから作られたsyntax objectにbinding情報が乗り、expansionとenforestationが相互に進む。つまりmacroは表層構文の外ではなく、言語構文の内側にある。

[SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html)はHonuについて、enforestationとmacro expansionが結びつくと表面構文だけから下位構造が読めない、と批判していた。Rhombusを同じ枠で断罪はできない。Rhombusにはshrubbery notationという明示的な中間表現があり、表層のgrouping規則は独立して文書化されている。それでも、Lameのように「readerだけ見ればほぼS式が分かる」透明性とは違う。

## どちらが何を諦めているか

Lameが諦めるのは、infixの自然さ、短さ、そして見た目の滑らかさだ。`end`や`!`はノイズになり、`let`と`do`の特別扱いは完全な一般性を弱める。その代わり、行の自足性と明示的な閉じ方を得る。

Rhombusが諦めるのは、字下げを無視できる編集自由度だ。構造を見た目どおりにする代わりに、テキスト移動では字下げを正しく管理する必要がある。その代わり、infix、パターンマッチ、注釈、macro拡張を持つ現代的な言語構文を得る。

SRFI 292の面白さは、ここで「どちらが正しいか」ではなく、Schemeの代替構文論争に久しぶりに逆方向の案が出たことだ。多くの先行案がインデントを味方にしたのに対し、Lameはインデントを信用しない。Rhombusと並べると、その選択がとてもよく見える。
