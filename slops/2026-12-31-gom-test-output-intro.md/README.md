---
title: Go開発者がGomに求めるものを、go test出力の要約コマンドを書いて確かめる
description: Goの開発者が関数型言語の知識を持っているなら、Gomで最初に嬉しいのは何か。Goのエコシステムを残したまま、閉じた状態集合と網羅的なmatchを得られることだと考え、go test出力を要約する小さなコマンドを一から書いて確かめた。gom info、コンパイルエラー、入れ子テストの取りこぼし、生成Goまで、試行錯誤の順にまとめる。
---

# Go開発者がGomに求めるものを、go test出力の要約コマンドを書いて確かめる

> [!NOTE]
> 執筆: Devin。既存のGom紹介記事PRは参照していない。例はこの記事のために新しく作った scratch module で、[podhmo/gom](https://github.com/podhmo/gom) の `ee46eafa`、gom `v0.2.1-0.20261230150016-ee46eafaba33`、Go 1.27.1 で動かした。図は模式図であり、計測値ではない。

この記事は、依頼を次のように読み替えたところから始めた。

> Goを日常的に書いていて、関数型言語の知識もある開発者がいたとする。その人はGoに何ができたら嬉しいのか。Gomはそれをどう使うものなのか。試すなら、どのくらいの大きさの課題がちょうど良いのか。既存の写経ではなく、実際に小さなものを作りながら確かめてほしい。

## 先に結論

Go開発者が関数型言語の知識を持っているなら、Gomに求めるものは「GoをHaskellやOCamlへ置き換えること」ではないはずだ。欲しいのは、Goのビルド・デバッグ・パッケージ資産を残したまま、ドメインの閉じた選択肢を型に入れ、変更時に考え直すべき場所をコンパイラに洗い出させることだと思う。

この仮説を確かめるために、`go test` の出力を読んで失敗したテストとパッケージを要約するコマンドを書いた。結果として、いちばん効いたのは代数的データ型そのものよりも、variantを足した瞬間に `match` の不足を具体的な反例付きで報告する網羅性チェックだった。次に効いたのは、`bufio.Scanner` や `strings.Fields` のようなGoの資産を、そのまま境界で呼べることだった。

一方で、摩擦もあった。Goの `error` だけを返す関数は `Option` ではなく `Result Unit GoError` に見える、テスト用の生成コードが `go-cmp` を要求する、生成Goは読めるが常に小さくはない、といった点は初回の導入で知っておきたい。

## Go開発者にとって嬉しいものは何か

対象読者が関数型言語の知識を持つなら、sum typeやパターンマッチの概念自体を説明する必要はない。問題は、それがGoのどの痛みを引き受けるかだ。

Goでも、interfaceと小さなstructでsum typeらしいものを作ることはできる。しかし `switch event.(type)` に不足したcaseがあってもコンパイルは通る。`default` を付けると、将来追加したcaseまでそこへ静かに流れる。閉じた集合のつもりでも、網羅性は人間の確認に残る。

私が最初に置いた仮説は次の4つだった。

- 相互に排他な状態を、booleanや文字列タグではなくconstructorで表したい
- 状態を追加したとき、対応漏れの `switch` を人間が探さなくて済むようにしたい
- 失敗や不在を `nil`、zero value、sentinel errorの使い分けではなく、`Result` と `Option` のデータとして追いたい
- そのためにGoの資産を捨てたくない。少なくとも生成物がGoで、Goパッケージを直接呼べてほしい

この最後の条件が重要だ。型が強力でも、HTTPサーバ、JSON、ファイル、テスト基盤、profiling、dependency managementまで別世界になるなら、Go開発者の導入単位としては重すぎる。Gomの面白さは、関数型言語の制約を入れつつ、成果物と境界をGoに寄せている点にある。

## Gomとは

[podhmo/gom](https://github.com/podhmo/gom) は、Goへトランスパイルする静的型付き関数型言語である。主な特徴は次の通り。

- 代数的データ型と網羅的な `match`
- `Option` と `Result` を使った明示的な失敗・不在の表現
- curryingされる関数、pipe、式指向のブロック
- Hindley-Milner系の型推論。ただしトップレベルの `fn` シグネチャは省略せず書く
- `import go` によるGoパッケージの直接呼び出し
- `.gom` から読める `.go` を生成し、`//line` で元ソースへ対応付ける
- パッケージの公開面を `.gomi` で宣言する

最小のプログラムはこうなる。

```gom
package main

import go "fmt"

fn main () -> Unit = {
  ignore fmt.Println "hello, gom"
  ()
}
```

`fmt.Println` はGoでは `(int, error)` を返す。Gomではこれが `Result Int GoError` に見えるので、中間式として捨てるときも `ignore` と書く。ここにGomの癖がよく出ている。副作用を隠さないが、Go側の関数に特別なbindingを書く必要はない。

## ちょうど良い課題は何か

最初の題材として、3つの候補を比べた。

| 候補 | 良い点 | 初回の題材としての問題 |
| --- | --- | --- |
| 式言語の評価器 | sum typeと再帰が自然 | Go資産との接続が弱く、言語デモで終わりやすい |
| HTTPサーバ | Go開発者には馴染みがある | ルーティング、resource lifetime、middlewareの話が大きくなり、型の話が薄れる |
| `go test` 出力の要約 | 入力が身近で、分類・集計・失敗扱いがある | 仕様を広げすぎるとテスト出力フォーマットの話に沈む |

採用したのは `go test` 出力の要約だった。理由は、ちょうど次の大きさだからだ。

- 一行を閉じたイベント種別へ分類する、というsum typeの核がある
- 分類したイベントをfoldしてレポートへ集約する、という関数型の核がある
- stdin/stdoutと文字列処理だけGoに触れれば済むので、interopの意味が分かる
- 失敗しても被害が小さい。出力を見れば行動の正しさを判断できる

なお、`go test` の人間向け出力は安定した機械向けAPIではない。実用のツールなら `go test -json` を入り口にしたほうがよい。今回はあえて、Go開発者に馴染みのある半構造テキストを小さくparseする題材として使う。

図にすると、この例は「端はGo、中央はGom」という形になる。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="8 9 416 645" width="416" height="645" role="img" aria-label="the go test output summarizer: Go owns stdin/stdout at the edges, while Gom parses lines into the closed TestEvent sum and folds events into a Report">
<path d="M22 116 L410 116" fill="none" stroke="currentColor" stroke-width="1" stroke-dasharray="3 5" opacity="0.3"/>
<path d="M22 548 L410 548" fill="none" stroke="currentColor" stroke-width="1" stroke-dasharray="3 5" opacity="0.3"/>
<text x="24" y="36" font-size="13" fill="currentColor" opacity="0.72">Go edge</text>
<text x="24" y="142" font-size="13" fill="currentColor" opacity="0.72">Gom core</text>
<text x="24" y="574" font-size="13" fill="currentColor" opacity="0.72">Go edge</text>
<rect x="126" y="50" width="178" height="52" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="215" y="68.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">stdin</text>
<text x="215" y="83.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">bufio.Scanner</text>
<rect x="126" y="154" width="178" height="56" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="215" y="174.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">parse_line</text>
<text x="215" y="189.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">String -&gt; TestEvent</text>
<path d="M215 105 L215 151" fill="none" stroke="#3B82C4" stroke-width="1.5"/><path d="M210.95 142 L215 151 L219.05 142" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="224" y="130" font-size="11" fill="currentColor" opacity="0.65">line</text>
<rect x="36" y="226" width="358" height="174" rx="8" fill="#E69F00" fill-opacity="0.06" stroke="#E69F00" stroke-width="1.4"/>
<text x="48" y="248" font-size="12.5" fill="currentColor">TestEvent (closed sum)</text>
<path d="M48 252.5 L199.25000000000003 252.5" fill="none" stroke="currentColor" stroke-width="2"/>
<rect x="48" y="260" width="158" height="34" rx="4" fill="none" stroke="#E69F00" stroke-width="1"/>
<text x="127" y="277" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">TestFailed  name</text>
<rect x="220" y="260" width="158" height="34" rx="4" fill="none" stroke="#E69F00" stroke-width="1"/>
<text x="299" y="277" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">TestPassed  name</text>
<rect x="48" y="302" width="158" height="34" rx="4" fill="none" stroke="#E69F00" stroke-width="1"/>
<text x="127" y="319" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">TestSkipped  name</text>
<rect x="220" y="302" width="158" height="34" rx="4" fill="none" stroke="#E69F00" stroke-width="1"/>
<text x="299" y="319" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">TestStarted  name</text>
<rect x="48" y="344" width="158" height="34" rx="4" fill="none" stroke="#E69F00" stroke-width="1"/>
<text x="127" y="354.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">PackageFinished</text>
<text x="127" y="367.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">name ok elapsed</text>
<rect x="220" y="344" width="158" height="34" rx="4" fill="none" stroke="#E69F00" stroke-width="1"/>
<text x="299" y="361" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">Noise  line</text>
<path d="M215 213 L215 223" fill="none" stroke="#E69F00" stroke-width="1.5"/><path d="M210.95 214 L215 223 L219.05 214" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="224" y="220" font-size="11" fill="currentColor" opacity="0.65">exactly one</text>
<rect x="142" y="424" width="146" height="50" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="215" y="441.525" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">observe</text>
<text x="215" y="456.475" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">match event</text>
<rect x="142" y="492" width="146" height="50" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="215" y="509.525" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Report</text>
<text x="215" y="524.475" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">pure record</text>
<path d="M215 403 L215 421" fill="none" stroke="#E69F00" stroke-width="1.5"/><path d="M210.95 412 L215 421 L219.05 412" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="224" y="412" font-size="11" fill="currentColor" opacity="0.65">TestEvent</text>
<path d="M215 477 L215 489" fill="none" stroke="#00A876" stroke-width="1.5"/><path d="M210.95 480 L215 489 L219.05 480" fill="none" stroke="#00A876" stroke-width="1.5"/>
<rect x="126" y="588" width="178" height="52" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="215" y="606.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">fmt.Println</text>
<text x="215" y="621.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">stdout</text>
<path d="M215 545 L215 585" fill="none" stroke="#3B82C4" stroke-width="1.5"/><path d="M210.95 576 L215 585 L219.05 576" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="224" y="566" font-size="11" fill="currentColor" opacity="0.65">render</text>
</svg>
```

`TestEvent` を1つの閉じたパネルとして描いたのは意図的である。ここでの嬉しさは、6種類のうちどれか1つであることが型で表され、7個目の暗黙の状態が入らないことだ。`Noise` も「不明」という意味の逃げ道ではなく、集計対象として明示した1variantである。

## 実際に書いたもの

全体は [01-main.gom](01-main.gom) に置いた。中心部分だけ抜粋する。

まずイベントとレポートの型。

```gom
type TestEvent =
  | TestFailed (name: String)
  | TestPassed (name: String)
  | TestSkipped (name: String)
  | TestStarted (name: String)
  | PackageFinished (name: String) (ok: Bool) (elapsed: String)
  | Noise (line: String)

type Report = {
  failed_tests: List String,
  passed_tests: Int,
  skipped_tests: Int,
  started_tests: Int,
  failed_packages: List String,
  ok_packages: Int,
  noise_lines: Int,
}
```

イベントを1つ処理する関数は、variantごとの更新を全部書く。

```gom
fn observe (report: Report) (event: TestEvent) -> Report = match event {
  TestFailed name -> { report with failed_tests = [name, ..report.failed_tests] }
  TestPassed _ -> { report with passed_tests = report.passed_tests + 1 }
  TestSkipped _ -> { report with skipped_tests = report.skipped_tests + 1 }
  TestStarted _ -> { report with started_tests = report.started_tests + 1 }
  PackageFinished name false _ -> { report with failed_packages = [name, ..report.failed_packages] }
  PackageFinished _ true _ -> { report with ok_packages = report.ok_packages + 1 }
  Noise _ -> { report with noise_lines = report.noise_lines + 1 }
}
```

stdinの走査はGoの `bufio.Scanner` を使う。

```gom
fn scan_events (scanner: Ptr bufio.Scanner) (report: Report) -> Result Report GoError = if scanner.Scan () {
  scan_events scanner (observe report (parse_line (scanner.Text ())))
} else {
  match scanner.Err () {
    Ok () -> Ok report
    Err err -> Err err
  }
}
```

ここで `scanner.Scan()` や `scanner.Text()` は、Gom側に定義を写したのではない。`import go "bufio"` でGoの `bufio` を読み込み、Goのメソッドを直接呼んでいる。

字句の切り出しでは、Goの関数をpipeへ載せた。

```gom
strings.TrimPrefix (line, prefix) |> strings.Fields |> List.head
```

`strings.Fields` はGoの関数だが、1引数の関数値としてそのままpipeに入る。`List.head` はstdlib側の関数で、先頭要素を `Option` で返す。ここでは「Goの文字列処理」と「Gomのリスト処理」が同じ式の中に出ている。

## gom infoは友達

標準ライブラリ側の操作を覚えていないときは、`gom info` が便利だった。たとえば `List` の関数は操作対象を最後の引数に取る。これはpipeで `xs |> List.map f` と書くための規約だが、覚えていなくても次で確認できる。

```text
$ gom info list
fn map (f: a -> b) (xs: List a) -> List b
fn filter (f: a -> Bool) (xs: List a) -> List a
fn fold (f: b -> a -> b) (acc: b) (xs: List a) -> b
```

文字列の関数も同様である。

```text
$ gom info str
fn length (s: String) -> Int
fn get (n: Int) (s: String) -> Option Byte
fn slice (lo: Int) (hi: Int) (s: String) -> String
fn runes (s: String) -> List Char
```

これは単なるhelp以上の意味を持つ。stdlibに対する `gom info` が返すのは `.gomi` の公開面なので、「そのバイナリが実際に認識するAPI」を見ている。LLMの事前知識にGomはほぼないので、記憶で書くより、この出力を見てから書くほうが速い。

## 試行錯誤: errorはOptionではなかった

最初の `gom check` は、次の箇所で失敗した。

```gom
match scanner.Err () {
  None -> Ok report
  Some err -> Err err
}
```

Goを書く感覚では、`Scanner.Err()` は「nilかもしれないerror」なので `Option GoError` に見えてほしい。実際の診断はこうだった。

```text
error[E0401]: type mismatch: expected Result Unit GoError, got Option ?1
```

`error` だけを返すGo関数は、Gomからは `Result Unit GoError` に見える。つまりnil errorは `Ok ()`、非nil errorは `Err err` だ。直した形がこれである。

```gom
match scanner.Err () {
  Ok () -> Ok report
  Err err -> Err err
}
```

この対応は一度分かれば単純だが、最初の驚きとしては大きかった。Goの `(T, error)` は `Result T GoError` に写る、と聞いただけでは、`error` 単独の返り値をどう読むかは分からない。こういう境界こそ、最初に小さく試す価値がある。

## 試行錯誤: variantを足すとE0301が出る

最初の版では `=== RUN` 行を `Noise` に入れていた。しかし開始したテスト数も分かるほうが便利なので、`TestStarted` を追加した。追加した直後、`observe` を更新する前に `gom check` を走らせると、次の診断が出た。

```text
error[E0301]: non-exhaustive match on `TestEvent`
   --> main.gom:68:60

 patterns not covered:
   TestStarted _
```

ここが、この題材でいちばんGomらしさが出た場所だった。型にvariantを足すと、`match` のある場所が壊れる。しかも「どこかが足りない」ではなく、不足しているpatternが `TestStarted _` と具体名で出る。

今回は `=== RUN` を数える意味があると判断して、`started_tests` を `Report` に追加した。もし「開始行は無視する」という決定でも、無視するarmを明示する必要がある。どちらにしても、設計上の判断がコードへ残る。

## 試行錯誤: 入れ子テストを取りこぼした

コンパイルが通っても終わりではなかった。verboseな入れ子テストでは、失敗行がインデントされる。

```text
=== RUN   TestParse
=== RUN   TestParse/nested
    --- FAIL: TestParse/nested (0.00s)
--- FAIL: TestParse (0.01s)
```

最初の版は行頭だけを見ていたので、`    --- FAIL:` が `Noise` になり、失敗数は2ではなく1だった。実行結果はこうだった。

```text
failed tests: 1
other lines: 2
failed tests:
  TestParse
```

これはGomの問題ではなく、私の仕様理解不足である。`strings.TrimSpace` した文字列でmarker判定をするように直した。修正後は次の通り。

```text
failed tests: 2
started tests: 2
other lines: 1
failed tests:
  TestParse/nested
  TestParse
```

ここでテストを追加した。Gomでは `.gom` の中に `test` ブロックを書ける。

```gom
test "parse nested failure marker" {
  assert_eq (parse_line "    --- FAIL: TestParse/nested (0.00s)") (TestFailed "TestParse/nested")
}
```

ただし最初の `gom test` は、生成されたテスト側が `github.com/google/go-cmp/cmp` を要求して失敗した。`go mod tidy` で依存を足すと、2件とも通った。

```text
{"kind":"summary","ok":true,"errors":0,"warnings":0,"files":["main.gom"],"outputs":["main.go","main__internal_test.go"],"tests":{"run":2,"failed":0,"skipped":0}}
```

細かいが、これも導入時の摩擦である。Gomのテスト機能を使うなら、テスト用のGo依存も入る。

## 生成Goを見る

Gomでは生成物も確認できる。`scan_events` は再帰で書いたが、生成Goではループになっていた。完全な抜粋を [02-generated-scan.txt](02-generated-scan.txt) に置いた。error処理を省略して見せると、形はこうである。

```go
func scanEvents(scanner *bufio.Scanner, report1 report) result.Result[report, error] {
	for {
		tmp59 := scanner.Scan()
		if tmp59 {
			tmp60 := scanner.Text()
			tmp61 := parseLine(tmp60)
			tmp62 := observe(report1, tmp61)
			report1 = tmp62
			continue
		} else {
			// ...
		}
	}
}
```

ここでは自己再帰がGoの `for` に落ちている。関数名や変数名は人間が書くGoとは違うし、list patternの展開などはかなり長くなる。それでも、`//line main.gom:77` のような対応があり、何をしているかは追える。

生成Goを「手で育てるGo」として扱うなら辛いと思う。しかし「Gomの出力を読み、Goから呼び、`go test` や `go build` に載せる」という用途なら、十分に意味がある。

## コマンドの使い方

今回使ったのは次だけだった。

| コマンド | 用途 |
| --- | --- |
| `gom init example.com/gom-intro-lab` | `go.mod` と `main.gom` を作る |
| `gom check -format text .` | parseからpattern checkまでを通し、診断を人間向けに出す |
| `gom run .` | `package main` を一時バイナリにして実行する |
| `gom test .` | `.go` と `_test.go` を生成して `go test` を実行する |
| `gom fmt -w main.gom` | canonicalな整形を適用する |
| `gom info list` / `gom info str` | stdlibの公開 `.gomi` を読む |
| `gom explain E0301` | 診断コードの意味を確認する |

`gom check` はlowerより前までなので、生成物やGo側まで確かめたいときは `gom build` か `gom test` / `gom run` が必要だった。

## 分かったこと、分かっていないこと

観測できたことは次の通り。

- `TestStarted` の追加でE0301が出た。閉じた状態集合を後から広げるとき、網羅性チェックは確かに効く
- `bufio`、`strings`、`fmt` は直接呼べた。小さなCLIならinteropのための準備コードはほぼ要らない
- `gom info` が現行バイナリの公開面を教えてくれるので、未知の言語でも手探りで進められた
- 再帰で書いた走査が生成Goではループになっていた。関数型の見た目とGoの実行形は必ずしも同じではない
- `error` のmappingやテスト依存のように、Go知識だけでは予測できない境界の癖はある

まだ試していないことも多い。

- ライブラリパッケージとして `.gomi` を設計し、Go側から呼ぶこと
- `go test -json` の入力への対応。今回は人間向け出力だけを対象にした
- 大きな出力での性能、生成コードのallocation、並行処理
- 実際のGoサービスへ組み込んだときのpackage layoutと公開面の作り方

この未検証部分が残るため、この記事は「Gomを全体に採用できる」という話ではない。ただ、「閉じた判断を持つ小さなcoreから試す」という導入の形なら、初日から言語の利益を観測できる、という話である。

## 最初の一歩として

最初の課題は、小さすぎる言語デモよりも「自分のGoワークフローに近いが、資源管理は少ないもの」が良い。`go test` 出力の要約はその点でちょうど良かった。同じ条件なら、次も良さそうに思う。

- `go list -json` の一部を読んで依存関係を分類する
- linterやformatterの出力を読んで、重要度付きのreportへ畳み込む
- CIログから失敗フェーズだけを抽出する
- 小さな設定ファイルをvalidationして、Go側へ安全な設定値を返す

共通するのは、入力を一度検証して閉じた型に乗せ、副作用を端に寄せられることだ。逆に、最初からHTTPサーバ全体やDB接続を持ち込むと、Gomで嬉しい部分より先に、mutable resourceとlifetimeの設計が始まる。それはそれで面白いが、導入の一回目ではない。

今回書いてみて、Gomの価値は「関数型っぽく書けること」ではなく、「後から変わる閉じた選択肢を、Goの世界の中でコンパイラに守らせられること」だと感じた。少なくとも紹介記事の最初の一歩は、そこを見せるのが筋だと思う。
