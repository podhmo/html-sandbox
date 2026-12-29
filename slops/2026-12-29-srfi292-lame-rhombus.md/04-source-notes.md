# 原典ノート――何を読み、何を未確定としたか

## 読んだ資料

| 資料 | 確認した範囲 | この記事での使い方 |
| --- | --- | --- |
| [SRFI 292](https://srfi.schemers.org/srfi-292/srfi-292.html) | draft #1のRationale、Specification、Implementation note | Lameのline/block/operator/escaping。Scheme相当形の手動展開 |
| [作者のWIP実装](https://codeberg.org/aartaka/lame) | 2026-12-22コミット[`a6b56df`](https://codeberg.org/aartaka/lame/src/commit/a6b56dfdf3417ef72c58b761ffebabdd6a9e1912)時点の`lame`、`lame.ed`、`lame.lame`、`example.lame` | `if-but`の`cond`化、leading periodへの移行、実装がまだWIPであることの確認 |
| [SRFI 292 mailing list](https://srfi-email.schemers.org/srfi-292/) | 2026-12の9件 | 単独行規則、block colon、named let、`let-values`に関する公開議論と次版予告 |
| [SRFI 1](https://srfi.schemers.org/srfi-1/srfi-1.html) | Abstract、General discussion、利用箇所に関係する`fold-right`・`drop-right`・`last`のSpecification | WIP実装のリスト処理依存 |
| [SRFI 13](https://srfi.schemers.org/srfi-13/srfi-13.html) | Abstract、Rationale、`string-trim`系とprefix/suffix/searchのSpecification | WIP実装の文字列処理依存 |
| [SRFI 26](https://srfi.schemers.org/srfi-26/srfi-26.html) | Abstract、Specification、Design Rationale | `cut`/`cute`による部分適用。WIP実装の`cut`使用 |
| [SRFI 253](https://srfi.schemers.org/srfi-253/srfi-253.html) | Abstract、Rationale、`define-checked`などのSpecification | WIP実装と例のtype/data checking依存 |
| [SRFI 49](https://srfi.schemers.org/srfi-49/srfi-49.html) | Abstract、Rationale、Specification、Examples | I-expressionsの字下げ・`group`・S式との対応 |
| [SRFI 105](https://srfi.schemers.org/srfi-105/srfi-105.html) | Abstract、Rationale、Specification、reader marker、design rationaleの関連部 | curly-infix、neoteric-expression、`$nfx$`、precedenceを持たない方針 |
| [SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html) | Tutorial、Specification、Examples、SRFI 49/105/Honu/wispとの比較部 | sweet-expressionsの字下げ、`$`、`\`、`<* *>`、`#!sweet`、Honu批判 |
| [SRFI 119](https://srfi.schemers.org/srfi-119/srfi-119.html) | Overview、詳細規則、clarifications、syntax justification | wispのinline colon、leading period、underscore、最小主義 |
| [Shrubbery Notation](https://docs.racket-lang.org/shrubbery/index.html) | [Quick Overview](https://docs.racket-lang.org/shrubbery/example.html)と[Groups and Blocks](https://docs.racket-lang.org/shrubbery/group-and-block.html) | group、block、alternative、operator continuation、precedenceを持たない層 |
| [Rhombus Guide](https://docs.racket-lang.org/rhombus-guide/index.html) | [Notation](https://docs.racket-lang.org/rhombus-guide/Notation.html)と[Conditionals](https://docs.racket-lang.org/rhombus-guide/conditional.html) | `:`、縦棒、`if`、`cond`、`match`、多肢`fun` |
| [Rhombus Language Model](https://docs.racket-lang.org/rhombus-model/syntax-model.html) | Syntax Model冒頭とsyntax objectの説明 | read、parse、expansion、enforestationの2段構え |
| [Quick Introduction to Rhombus](https://docs.racket-lang.org/rhombus-quick/index.html) | Definitions、Local Binding、Functions are Values、Lists | `fun`、`def`、ローカル`let`、関数呼出しの例 |
| [Honu](https://docs.racket-lang.org/honu/index.html) | トップページ、Reader、Examples | SRFI 110の比較対象としての位置づけだけ確認。Rhombusとの詳細比較には使わない |
| [The Racket Reader](https://docs.racket-lang.org/reference/reader.html) | delimiters、pairs/lists、infix-dot周辺 | `#lang racket`本体とRhombusを混同しないための背景確認 |

SRFI 105とSRFI 110はreference implementationやBNFを含む長い文書である。この記事では、構文の意味を決めるSpecification、Examples、Design Rationale、他方式との比較を重点的に読み、実装コードの各行を検証対象にはしていない。したがって「実装が正しいか」ではなく「提案している文法は何か」を扱う。

### WIP実装のライブラリ依存は文法の依存ではない

「依存するSRFI」をimplementationのimportまで広げるなら、`lame.lame`はさらに[SRFI 1](https://srfi.schemers.org/srfi-1/srfi-1.html)、[SRFI 13](https://srfi.schemers.org/srfi-13/srfi-13.html)、[SRFI 26](https://srfi.schemers.org/srfi-26/srfi-26.html)、[SRFI 253](https://srfi.schemers.org/srfi-253/srfi-253.html)をimportしている。ただしこれらはLame文法が要求するものではなく、作者のWIP実装が使うSchemeライブラリだ。

- SRFI 1はlist library。実装では`fold-right`、`drop-right`、`last`などが出る
- SRFI 13はstring library。実装では`string-trim`、`string-trim-right`、`string-prefix?`、`string-suffix?`などが出る。Chibiでは`(chibi string)`へ振り替わる
- SRFI 26は`cut`/`cute`による部分適用記法。実装では行末colonやperiodを削る述語を短く書くのに使う
- SRFI 253はdata/type checking。`define-checked`や`values-checked`を提供する。Lameと同じ作者のfinal statusのSRFIで、実装と`example.lame`の型注釈風の見た目を支えている

つまり、これらを読んでも`end`や`!`の意味は変わらない。文法理解に必要なのは49/105/110/119で、1/13/26/253は現時点の実装を読むための前提である。

## 「依存」に含めなかった周辺参照

SRFI 49/105/110/119を読むと、さらに多くのSRFIへの参照が出てくる。ただし、その全部をLameの設計依存と呼ぶと範囲が際限なく広がる。ここではreader interactionに直接効く3件だけを確認した。

### SRFI 22: Running Scheme Scripts on Unix

[SRFI 22](https://srfi.schemers.org/srfi-22/srfi-22.html)は、Unix scriptとしてSchemeを実行するための`#!` prelude、script interpreterの呼び方、`main`への引数受け渡しを定める。

直接の関心は`#!`行だ。[SRFI 105](https://srfi.schemers.org/srfi-105/srfi-105.html)はreader modeを`#!curly-infix`で有効化するが、portable applicationはこれをファイルの最初の文字列にしない方がよいとしている。スクリプトのshebangと衝突しうるからだ。[SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html)の`#!sweet`も同じ領域にある。

Lameには2026-12-29時点でこの種の起動directiveは見えない。実装が出るときに、reader modeの切替をどうするかは気になる点である。

### SRFI 30: Nested Multi-line Comments

[SRFI 30](https://srfi.schemers.org/srfi-30/srfi-30.html)は、`#|`から`|#`までの入れ子可能な複数行コメントを定める。

字下げ構文では、コメントが行や空白へ与える影響が単なる cosmetic ではなくなる。[SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html)はblock commentのインデントをどう扱うかをかなり細かく議論している。Lameはインデントを意味に使わないので、この問題は小さい。改行と行頭/行末記号にコメントが絡む部分だけ注意すればよい。

### SRFI 62: S-expression comments

[SRFI 62](https://srfi.schemers.org/srfi-62/srfi-62.html)は`#;`で次のS式をreaderから外すdatum commentを定める。

```
(+ 1 #;(* 2 3) 4)
```

は`(+ 1 4)`として読まれる。これは行コメントやブロックコメントと違い、テキスト範囲ではなくS式を単位に外せる。

[SRFI 105](https://srfi.schemers.org/srfi-105/srfi-105.html)はneoteric-expressionの中でdatum commentが何を外すかを定め、[SRFI 110](https://srfi.schemers.org/srfi-110/srfi-110.html)はこれを組み込む。字下げ構文では、外された式も行構造に関係するかが問題になる。Lameでは明確な言及を見なかった。実装時には、`#;`が1行全体、inline colonの右側、blockの中の式へどう効くかを決める必要がありそうだ。

## 未確定な点

### 1. sample implementationはあるがWIPで、SRFI本文と完全には一致しない

SRFI 292本文には「A sample implementation will be forthcoming」とある。ただし2026-12-29時点では、作者の[実装リポジトリ](https://codeberg.org/aartaka/lame)が既に公開されている。リポジトリ名もずばり`lame`で、説明もWIPと明記されている。今回は2026-12-22のコミット[`a6b56df`](https://codeberg.org/aartaka/lame/src/commit/a6b56dfdf3417ef72c58b761ffebabdd6a9e1912)をcloneして読んだが、実行結果を正準なものとして検証はしていない。

リポジトリには2系統ある。`lame.ed`はbootstrapping用のed scriptで、`lame.lame`はLameで書かれたScheme実装だ。`lame.ed`冒頭には、意外にも「このscriptはindentation-sensitiveで、深さ10スペースまでしか扱えない」とある。これはLame本体の仕様と矛盾するというより、本実装を起動するための限定的な前処理器の制約だ。ただし、「編集しやすさのためにindentationを捨てた言語のbootstrapがindentationを使う」という点は皮肉が効いている。

実装から読める重要な方向は2つある。1つは`if-but`チェーンを`cond`へ組み立てること。`lame.lame`の`read-lame-if`は`cond`をconsし、`lame.ed`も「wrap all if-s into cond-s」と書いて`but`を`else`へ変換する。もう1つは最新コミット`Wrap all lines unconditionally`で、`#f`や`acc`のような値だけの行を`. #f`や`. acc`に変えていること。これはmailing listの次版予告と一致する。

一方で、`lame.lame`には行末`...`が残り、`until`行にもdraftの`finally`ではなく`then`が使われている。`do`の完全な処理や`!`の実装も、少なくとも`lame.lame`の現状だけからは確認できなかった。したがってこのリポジトリは「正準なsample implementation」ではなく、「作者が設計を試している途中経過」として扱う。

### 2. draft #1の単独行とcolon規則は次版で変わる予告がある

mailing listでは、少なくとも2つの修正予告が出ている。

- 単独atomを値として返す現行規則をやめ、leading periodがない限り行を適用として読む方向
- blockを開く行末colonに空白を要求し、`foo:`のようなsymbolとの衝突を避ける方向

[作者の返信](https://srfi-email.schemers.org/srfi-292/msg/45951884/)では、named letの扱いとdottedな複数値bindingも未解決とされている。したがってこの記事のコード例は、確定済みの正式文法ではなく、draft #1へ公開議論の修正方向を重ねた予告形である。

### 3. `let`行の正確な畳み込み

`let`行はenclosing blockの末尾まで効き、連続すると`let*`または`let-values*`になると書かれている。しかし、次のような場合の正確な優先順位は実装待ちだ。

- `let`行の後に別のブロックが続く場合
- `let`と`letrec`が混ざる場合
- 単一値bindingと複数値bindingが混ざる場合
- `let`行自体を入れ子ブロックの中に書く場合

この記事では、仕様が明示する単純な連続`let`だけをScheme相当形にした。

### 4. `!`の運用上の読みやすさ

`!`は全部閉じる。ネストが深いと便利だが、「ここで何段閉じたか」が見えにくい。大きな関数で`end`を使うか`!`を使うか、style guideが必要になるだろう。これは文法の欠陥というより、運用未確定の領域である。

### 5. Rhombus例は実行していない

Rhombus側の`if`、`cond`、多肢`fun`、`let`の形は公式ガイドの例と説明に基づく。ただしこの記事のためにRacket/Rhombus処理系をinstallして実行はしていない。factorialの`if`例はガイドの構文から組み立てた派生例なので、細かい構文エラー可能性は残る。`cond`と多肢`fun`のFibonacci例はガイド記載形に近い。

### 6. 「Racketのそれ」の範囲

依頼者の補足に従い、比較対象はRhombusに限定した。従来の`#lang racket`、Typed Racket、Honu、Racket readerのinfix-dot記法は中心にしていない。特にHonuはSRFI 110が詳しく批判しているため歴史的には重要だが、今回の問いである「LameとRhombusの文法比較」に入れると話が散ると判断した。

## 読後の短い評価

SRFI 292は、過去のScheme代替構文をなぞるのではなく、その主要前提を反転させている。SRFI 49/110/119が「インデントを信用する」方向なら、Lameは「インデントを信用しない」方向だ。その代わりに`end`という冗長さと、`.`や`!`という位置依存の記号を受け入れる。

Rhombusと比べると、Lameは言語というよりSchemeの表記層に見える。だからこそ実装は小さく済みそうで、macroとの衝突も少ない。逆に、infixやパターンマッチのような言語的な快適さは外にある。どちらが読みやすいかではなく、どの環境で誰が編集するかを先に決める提案だと読んだ。

ただし、draft公開から1週間で実装とmailing listの議論が動いている。今のLameは「完成した提案」を評価する段階ではなく、「どこまでcontext-freeでいられるか」を公開しながら試している段階に見える。その意味でも、実装済み言語であるRhombusと同じ土俵で比べるのではなく、設計の圧力の違いを比べるのが妥当だ。
