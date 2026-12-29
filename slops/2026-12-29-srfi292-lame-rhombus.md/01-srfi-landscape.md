# 4つの代替構文SRFI――Lameの前に何があったか

## 「依存するSRFI」の意味を先に決める

[SRFI 292](https://srfi.schemers.org/srfi-292/srfi-292.html)には、ライブラリとしてimportする意味での依存SRFIは書かれていない。Rationaleが「alternative syntax SRFIs」として挙げているのは次の4件で、Lameはこれらへの反応として設計されている。

- [SRFI 49: Indentation-sensitive syntax](https://srfi.schemers.org/srfi-49/srfi-49.html)
- [SRFI 105: Curly-infix-expressions](https://srfi.schemers.org/srfi-105/srfi-105.html)
- [SRFI 110: Sweet-expressions (t-expressions)](https://srfi.schemers.org/srfi-110/srfi-110.html)
- [SRFI 119: wisp: simpler indentation-sensitive scheme](https://srfi.schemers.org/srfi-119/srfi-119.html)

したがってこの章の「依存」は、規格上のnormative dependencyではなく、設計上の依存・比較対象を意味する。ただし4件を読むと、reader interactionとして[SRFI 22](https://srfi.schemers.org/srfi-22/srfi-22.html)、[SRFI 30](https://srfi.schemers.org/srfi-30/srfi-30.html)、[SRFI 62](https://srfi.schemers.org/srfi-62/srfi-62.html)も出てくる。さらに作者のWIP実装は[SRFI 1](https://srfi.schemers.org/srfi-1/srfi-1.html)、[SRFI 13](https://srfi.schemers.org/srfi-13/srfi-13.html)、[SRFI 26](https://srfi.schemers.org/srfi-26/srfi-26.html)、[SRFI 253](https://srfi.schemers.org/srfi-253/srfi-253.html)をimportするが、これは文法ではなく現時点の実装都合だ。これらは[原典ノート](#04-source-notesmd)にまとめる。

## SRFI 49: I-expressions――字下げだけでS式を組み立てる

[SRFI 49](https://srfi.schemers.org/srfi-49/srfi-49.html)のI-expressionsは、インデントだけでS式と同じ表現力を持たせる構文だ。言語の個別構文、たとえば`if`や`let`の意味には特別扱いを入れない。プログラムにもデータにも使えることを目標にしている。

例はこうだ。

```
define
 fac x
 if
  = x 0
  1
  * x
    fac
     - x 1
```

これは概ね次のS式を表す。

```
(define (fac x)
  (if (= x 0)
      1
      (* x (fac (- x 1)))))
```

字下げが増えると子リストになり、戻ると閉じる。単純で強い原則だが、`let`のbinding listのように「リストの先頭自体がリスト」になる形は、空行のインデントを拾えない問題と絡んで`group`という字を使う。

```
let
 group
  foo (+ 1 2)
  bar (+ 3 4)
 + foo bar
```

ここで大事なのは、`group`がアルファベットの普通のシンボルに見えることだ。後の[SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html)は、この点を「構文上特別なものは punctuation にするべきだった」と批判し、`\`へ置き換える。

Lameから見ると、SRFI 49は「一般性とhomoiconicityは保てるが、編集単位としての行は弱い」側の極にある。ブロックを別の場所へ貼ると字下げを全部直す必要があり、等幅フォントでない環境では深さが読みにくい。これはまさにSRFI 292のRationaleが最初に否定する性質である。

## SRFI 105: curly-infix――インデントではなくinfixを足す

[SRFI 105](https://srfi.schemers.org/srfi-105/srfi-105.html)は別の方向を取る。インデントではなく、`{...}`の中でinfixを書けるようにするreader abbreviationだ。

```
{n <= 5}              ⇒ (<= n 5)
{a + b + c}           ⇒ (+ a b c)
{a * {b + c}}         ⇒ (* a (+ b c))
{n * factorial{n - 1}} ⇒ (* n (factorial (- n 1)))
```

重要なのは「優先順位を入れない」ことだ。`{x + {y * z}}`は明示した括弧どおりに読めるが、`{4 + 5 * 6}`のように演算子が混ざると、勝手に乗算を先にしない。単純な同じ演算子の並びならprefixへ変換し、混ざったものは`$nfx$`を先頭に足した生のリストへ落とす。

```
{4 + 5 * 6} ⇒ ($nfx$ 4 + 5 * 6)
```

同時にneoteric-expressionとして、`f(x)`を`(f x)`、`exit()`を`(exit)`へ写す。つまりLisp外の人が期待する「関数呼出しらしい見た目」もreader段階で吸収する。

Lameはこのinfix路線を採用しない。Lameの中では乗算は今も`*`が先頭のprefixで、括弧を減らす道具は`{...}`ではなくinline colonになる。SRFI 105が式の中の読みやすさを改善するのに対し、SRFI 292は行とブロックの編集しやすさを改善しようとする。

## SRFI 110: sweet-expressions――字下げとinfixと便利記法の全部入り

[SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html)のsweet-expressionsは、SRFI 49の字下げ構造を改良しつつ、SRFI 105のcurly-infixとneoteric-expressionを組み込む。目標はgeneralでhomoiconicなまま、人間が読むための構文を厚くすることだ。

```
define factorial(n)
  if {n <= 1}
     1
     {n * factorial{n - 1}}
```

これは次と同じ構造を表す。

```
(define (factorial n)
  (if (<= n 1)
      1
      (* n (factorial (- n 1)))))
```

ここでは3つの仕掛けが同時に効いている。

1. `define factorial(n)`の`f(...)`がSRFI 105由来
2. `{n <= 1}`のinfixがSRFI 105由来
3. 字下げで`if`のthen/elseが子要素になるのがsweet-expression本体

さらにSRFI 110は、行の意味を調整する記号を持つ。

- `\`は行頭ではGROUP、途中ではSPLIT
- `$`はSUBLIST。右側全体を左側の最後の要素にする
- `<* ... *>`はcollecting list。長いリストで字下げを浅くする
- `#!sweet`でreader modeを明示する

たとえば`let`のbinding listはこう書ける。

```
let
  \\
  c $ cos a
  s $ sin a
  body...
```

この柔軟さは強力だが、学ぶ記号が増える。[SRFI 119](https://srfi.schemers.org/srfi-119/srfi-119.html)はこれを「新人が読む構文としては複雑すぎる」と批判する。SRFI 292も同じ方向ではない。Lameは`\`や`$`や`<* *>`を持ち込まず、もっと少ない演算子で済ませようとする。

## SRFI 119: wisp――最小記号のインデント構文

[SRFI 119](https://srfi.schemers.org/srfi-119/srfi-119.html)のwispは、generalかつhomoiconicなインデント構文を、必要最小限の記号だけで作る。中心は次の4つだ。

- 行の構造をインデントで決める
- 空白で囲まれたinline colon`:`は、行末までを括弧で包む
- 行頭の`. `は新しい括弧を開かず、前の引数列を継続する
- 行頭の`_`は、HTMLなど空白が潰れる環境でも字下げを残すための任意記号

代表例はこうだ。

```
define : factorial n
__  if : zero? n
____   . 1
____   * n : factorial (- n 1)

display : factorial 5 
newline
```

S式ではこうなる。

```
(define (factorial n)
    (if (zero? n)
       1
       (* n (factorial (- n 1)))))

(display (factorial 5))
(newline)
```

Lameとの関係でいちばん重要なのはinline colonだ。wispの`factorial (- n 1)`を包む`n : ...`という形は、Lameでもほぼ同じ役割で使われる。Lameの仕様も「inline colonはWispと同じ目的」と明記している。

もう1つ、wispではインデントのない行はprocedure callとして読まれる。だから上の例では`newline`が`(newline)`になる。Lame draft #1は逆に単独atomを値として扱うが、公開後の議論ではwispへ近づく修正が予告された。この点は次章で扱う。

ただしwispは依然としてインデント構文である。閉じる深さは字下げ量で決まる。Lameはこの点だけを思い切って捨て、`end`や`.`や`!`で明示的に閉じる。つまりLameはwispのinline colonを借りつつ、wispの根本である「字下げが構造」を否定している。

## Lameが引き継ぐもの、拒否するもの

| 先行SRFI | Lameが引き継ぐもの | Lameが拒否するもの |
| --- | --- | --- |
| SRFI 49 I-expressions | S式と同じ表現力、意味論を特別扱いしない方針 | インデントそのものを構造にすること |
| SRFI 105 curly-infix | なし。ただし比較対象としてinfix需要を確認できる | `{...}`infix、`f(x)`、precedence処理 |
| SRFI 110 sweet-expressions | S式と混ぜられること、macroを阻害しない方針 | `\`、`$`、`<* *>`などの多い記号。インデント依存 |
| SRFI 119 wisp | inline colon。行頭`.`でliteral扱いする発想 | インデントで閉じること、underscoreによる空白保護 |

ここでいう「拒否」は品質評価ではなく、問題設定の違いだ。先行SRFIの多くは「人間がいつも読むインデントをそのまま構造にすれば、括弧とのずれがなくなる」ことを目指した。Lameは逆に「インデントを正しく保てない環境でも、テキストの構造が壊れないようにする」ことを目指す。

この対立が、次章の`end`と`!`の具体的な意味を見るとよく分かる。
