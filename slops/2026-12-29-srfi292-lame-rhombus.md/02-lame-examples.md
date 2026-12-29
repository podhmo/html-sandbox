# Lameの具体例――line、block、`!`まで読む

この章のLameコード例は、公開済みdraft #1そのものではなく、[mailing list](https://srfi-email.schemers.org/srfi-292/)で作者が予告し、作者の[WIP実装](https://codeberg.org/aartaka/lame)が追随し始めた次版予告形に統一する。具体的には、leading periodのない行は原則として適用として読み、bare atomの値だけを返す行は`. 値`と書き、block colonは空白を前置した` :`にする。Scheme相当形はdraft #1のSpecification、公開議論、WIP実装から筆者が手で展開したもので、実装済みtranspilerを実行した出力ではない。

## 1. lineは原則「空白区切りの適用」、値はleading period

Lameの最小単位は1行である。次版予告形では、`newline`のような単独symbolの行も手続き呼出しとして読む。

```
display "Hello!"
newline
```

これは概ね次の2式だ。

```
(display "Hello!")
(newline)
```

逆に、値そのものを返したい行にはleading periodを付ける。

```
. 1
. acc
```

これは概ね次だ。

```
1
acc
```

ここで`.`はReader上の印で、生成されるScheme側には残らない。`newline`を`(newline)`と明示する必要がなくなった代わりに、bare atomのリテラルや変数参照には`.`が必要になる。WIPの`lame.ed`は、文字列、quoted form、既に括弧で包まれたformはwrapしない例外にしている。だから後の例では`#f`や`1`には`.`を付けるが、`'real?`には付けない。次版が未公開なので、この例外境界はまだ仮の読みである。

この規則はdraft公開直後の議論で変わった。draft #1では、単独atomまたは単独S式の行はそのものを表していた。Per Bothnerは`newline`をそのまま呼べる方が自然ではないかと問い、作者は一度はcontext-free性を理由に拒否した。その後の[Colon at the end of the lineスレッド](https://srfi-email.schemers.org/srfi-292/msg/45951884/)では、「次のdraftでは、行頭にWisp式のperiodがない限り、すべての行を適用として解釈する」と答えている。実際、WIP実装の2026-12-22コミット[`a6b56df`](https://codeberg.org/aartaka/lame/src/commit/a6b56dfdf3417ef72c58b761ffebabdd6a9e1912)では`#f`や`acc`の単独行へ`.`を足している。

行は原則として1行で完結する。途中で次の行へ継続する一般的なcontinuation lineはない。この制約が、後述の明示的なブロックと組み合わさる。

## 2. inline colonは「行末までを1組の括弧に入れる」

inline colon`:`は、そこから行末までを1つのリストに包む。入れ子の関数適用で右側に括弧が増えるのを減らす記法だ。

```
string-copy str : + 1 idx
```

は次を意味する。

```
(string-copy str (+ 1 idx))
```

同じように、

```
cons form : slurp p
```

は次だ。

```
(cons form (slurp p))
```

ここは[SRFI 119 wisp](https://srfi.schemers.org/srfi-119/srfi-119.html)からの影響がいちばん見える部分である。ただしwispと違い、Lameでは行末の`:`がブロック開始にもなる。inline colonとblock colonは位置で区別する。

なおdraft #1では`define (factorial n):`のように、空白なしで終わる`:`がblock開始になる。wisp作者のArne Babenhauserheideは、これではコロンを末尾に持つsymbolが書けないと指摘した。作者は[次のdraftでは空白を前置したcolonにするつもり](https://srfi-email.schemers.org/srfi-292/msg/45951884/)と答えている。つまり`name:`ではなく`name :`の方向であり、この章のコード例はそちらに合わせている。

## 3. blockは開き括弧を行で書き、閉じ括弧を`end`で書く

`:`または`then`で終わる行はブロックを開く。次版予告形ではcolonの前に空白を置く。`something x :`は概ね`(something x`を書いたのと同じで、`end`が`)`に相当する。

```
begin :
  display "hello"
  newline
end
```

これは次のS式を表すと読める。

```
(begin
  (display "hello")
  (newline))
```

ブロックは任意のScheme formを包める。仕様には、複数引数を縦に並べる次の例もある。

```
+ 1 :
  . 2
  . 3
end
```

これは次だ。

```
(+ 1 2 3)
```

見た目はインデント構文に似ているが、字下げは意味を持たない。次のように平らに書いても構造は同じはずである。

```
begin :
display "hello"
newline
end
```

読みやすさのために字下げはするが、パースの根拠にはしない。ここがSRFI 49、110、119との決定的な違いである。

## 4. `let`行はブロック末尾まで効く

Lameには`let`と`letrec`だけ特別な行がある。`let`行は、その行だけで閉じず、enclosing blockの末尾まで効く。連続する`let`行は、単一値なら`let*`、複数値なら`let-values*`的に畳み込まれると仕様にはある。連続する`letrec`行は1つの`letrec*`へまとめるとも書かれている。`let`と`letrec`が混ざる場合の細部は、draft #1だけでは読み切りにくい。

たとえば仕様の部品を使って次のような形を考える。

```
define (use-key key) :
  let trimmed string-trim key char-whitespace?
  let len string-length trimmed
  display len
end
```

これは概ね次へ展開されると読める。

```
(define (use-key key)
  (let* ((trimmed (string-trim key char-whitespace?))
         (len (string-length trimmed)))
    (display len)))
```

`let`の右側は、普通のlineと同じく空白区切りの適用だ。

```
let final-key string-trim key char-whitespace?
```

なら、`final-key`に`(string-trim key char-whitespace?)`を束縛する。複数値は束縛側をリストにする。

```
let (quot rem) truncate/ 1 2
```

これは`(truncate/ 1 2)`の複数値を`quot`と`rem`へ束縛する意図である。

この特別扱いは、Lameが「Schemeの行の多くはletによる段階的な名前付け」という観察を採用した結果だ。逆にいえば、Lameは完全に汎用な構文ではなく、頻出パターンだけ表面的な構文糖を持つ。

## 5. factorialを全部展開する

SRFI 292の冒頭にある代表例はこれだ。

```
define (factorial n) :
  if zero? n :
   . 1
  but :
   let n-1 - n 1
   * n : factorial n-1 !
```

これを段階的に読む。

まず`if zero? n :`は、条件部分を1行として`(zero? n)`に包み、`if`ブロックを開く。then側は`. 1`なので、生成されるSchemeでは`1`になる。`but :`はelse側を開く。else側では`n-1`に`(- n 1)`を束縛し、最後にinline colonを使って`(* n (factorial n-1))`を評価する。

全体は、WIP実装の`read-lame-if`と`lame.ed`が示す方向では、概ね次だ。

```
(define (factorial n)
  (cond ((zero? n)
         1)
        (else
         (let* ((n-1 (- n 1)))
           (* n (factorial n-1))))))
```

draft本文を読むだけでは`if`のネストとも取れるが、実装側は`if-but`チェーンを`cond`へ落としている。意味はほぼ同じでも、生成されるSchemeの形は違う。

最後の`!`が重要である。行末の`.`は内側の1ブロックだけを閉じるが、`!`は開いているブロックを全部閉じる。この例では`if`と`define`をまとめて閉じる。だから`end`を2回書かずに済む。

字下げが意味を持たないので、パース上は次のように潰れても同じ構造だ。

```
define (factorial n) :
if zero? n :
. 1
but :
let n-1 - n 1
* n : factorial n-1 !
```

実際の人間向けコードとしてこれを推す意味ではない。意味を持つのは`:`、`but`、`!`であって空白列ではない、ということを極端化した例である。

## 6. `if-but`チェーンは`cond`を横に並べる

Lameの`if`は、Schemeの`if`をそのままブロック化するのではなく、`but if`と`but`を持つ専用チェーンになる。

```
if string-contains type "?" :
 . #f
but if suffix? "double" type :
 'real?
but if suffix? "string" type :
 'string?
but :
 . #f
end
```

これはWIP実装の方向では概ね次だ。

```
(cond ((string-contains type "?")
       #f)
      ((suffix? "double" type)
       'real?)
      ((suffix? "string" type)
       'string?)
      (else
       #f))
```

条件部分はinlineに書くが、複数formなら1行と同じ規則で括弧へ包まれる。たとえば`but if suffix? "double" type :`の条件は`(suffix? "double" type)`だ。

`else`ではなく`but`という語を選んだ理由として、仕様は`cond`や`case`の`else`との混同を避けることと、"but what if"の語感を挙げている。ただしWIP実装の`read-lame-if`は`cond`を組み立て、`lame.ed`も`but`を`else`へ変換する。つまり表層では`else`を避けつつ、展開後は`cond`の`else`節を使う設計だ。

## 7. `do`ブロックはnamed letを避けるための専用構文

Lameのもう1つの特殊ブロックは`do`だ。標準Schemeの`do`やnamed letをそのまま書くと二重括弧が多いので、1行に束縛を並べ、次の行に`until ... finally ...`を書く。

```
do [form (read p) (read p)] [acc '() (cons form acc)] :
   until eof-object? form finally reverse! acc !
```

これは概ね次だ。

```
(do ((form (read p) (read p))
     (acc '() (cons form acc)))
    ((eof-object? form) (reverse! acc)))
```

`[form (read p) (read p)]`は変数`form`、初期値`(read p)`、更新値`(read p)`を意味する。`acc`は初期値`'()`、更新値`(cons form acc)`だ。`until`の後ろは終了条件、`finally`の後ろは返り値を表す式になる。`reverse! acc`は複数formなので、そのまま`(reverse! acc)`と読める。

本体命令を持つ例はこうだ。

```
do [methods (cdr (assoc 'methods json))] [idx 0 (+ 1 idx)] then
   until >= idx (vector-length methods) finally . #f
  write (generate-method (vector-ref methods idx)) p
  newline p
end
```

これは概ね次を表す。

```
(do ((methods (cdr (assoc 'methods json)))
     (idx 0 (+ 1 idx)))
    ((>= idx (vector-length methods)) #f)
  (write (generate-method (vector-ref methods idx)) p)
  (newline p))
```

ここでも条件`>= idx (vector-length methods)`は1行の規則で`(>= idx (vector-length methods))`に包まれる。`finally . #f`の`.`は、次版予告形で`#f`を適用ではなく値として返すための印である。ただし`until/finally`の行内でleading period相当をどこまで正式に許すかは、公開済みdraft #1には書かれておらず、WIP実装の前処理から逆引きした読みである。`do`は汎用blockとは別物で、反復の形だけを特別に読みやすくする構文である。

## 8. S式はそのまま混ぜられ、括弧の中では行規則を止められる

LameはS式を混ぜられる。括弧で囲まれたS式は複数行にまたがってよく、その内部ではLameのline規則ではなく普通のScheme readerの規則で読む。

```
display (if (zero? num)
            'zero
            'non-zero) : current-output-port
```

仕様には対応関係が明示されている。

```
(display (if (zero? num) 'zero 'non-zero) (current-output-port))
```

これは逃げ道として大きい。複雑な式は無理にLame化せず、S式のまま書ける。Lameは「S式を置き換える完全な新言語」ではなく、「行指向の薄い表層」に留まる。

## 9. 特殊文字のエスケープ

`end`、`:`、`!`は構文上の意味を持つ。リテラルとして使いたいときはbackslashを前置する。仕様例はこうだ。

```
define (print-end-colon-cons) :
 display : quote : \end . \:
end
```

また行頭の`.`は、残りをliteralに読み、括弧で包まない。行末の`.`は逆にブロックを1つ閉じる。同じ記号でも位置で意味が変わる。

ここはLameの簡潔さと引き換えの危うさでもある。記号の数は少ないが、位置依存の意味を覚える必要がある。

## 10. ここまでの評価

Lameの文法は、Schemeの式木を「一行ずつ書く」ためのものだ。複雑な式はinline colonで右へ畳み、大きな式はblockにし、頻出する`let`と`if`と`do`だけ専用構文にする。それ以外のmacroは原則として同じblock規則で包む。

その代償は、`end`、`.`、`!`の管理と、`let`だけが特別に後続へ効く非対称性だ。特に`!`は「全部閉じる」ため、ネストの深い場所で楽だが、どの構造が閉じたかを目視しにくい。仕様自身も、複雑なコードにはsyntactic insufficiencyがあると認めている。

次章では、この設計をRhombusと比較する。どちらも行とブロックを使うが、Lameが「構造を記号で明示する」方向なのに対し、Rhombusは「見えているインデントを構造にする」方向である。
