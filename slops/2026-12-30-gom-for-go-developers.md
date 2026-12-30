---
title: Go 開発者のための Gom 紹介 — 型で縛りたい部分だけを ML にする
description: Go へトランスパイルする関数型言語 Gom を、関数型言語の知識がある Go 開発者向けに紹介する。Go で嬉しいこと、使い方、そして最初の課題としてちょうど良いサイズの問題の選び方。
audience: developers,niche
---

# Go 開発者のための Gom 紹介 — 型で縛りたい部分だけを ML にする

[podhmo/gom](https://github.com/podhmo/gom) は、Go にトランスパイルする静的型付きの関数型言語。代数的データ型・網羅的なパターンマッチ・カリー化された関数・Hindley–Milner 型推論という ML 系の道具を持ちながら、Go のパッケージを直接呼び出せる。対象読者は Go で開発していて、OCaml や Haskell、F# などの関数型言語の知識がある人を想定している。

なお Gom は開発中で、構文や生成コードは予告なく変わりうる。これは紹介記事であって安定版の約束ではない。

## Go で何ができたらうれしいのか

関数型言語の経験者が Go を書くとき、不足を感じるのはだいたい同じ場所だろう。[docs/why.md](https://github.com/podhmo/gom/blob/main/docs/why.md) はそれを次のように整理している。

| 典型的な Go | Gom |
| - | - |
| 相互排他的な状態を bool やタグやセンチネル値で表す | 直和型のコンストラクタで表す |
| 状態を足したら全部の `switch` を思い出す必要がある | 網羅的な `match` が抜けている分岐箇所を報告する |
| nil が「値がない」「ゼロ値」「実装漏れ」のどれか分からない | `Option` がドメインの意味を持ち、nil は Go 境界に隔離される |
| バリデーションを通った証拠がないので何度も検査する | 構築を制御すれば、狭い型が証拠を運べる |
| 位置引数や構造体フィールドの省略は規約頼み | 必須のラベル付き引数と全フィールド必須のレコード構築が、意図をチェック済みのインターフェースにする |
| 予期される失敗がセンチネル値や panic に隠れる | 予期される失敗は `Result` の明示的なデータフロー |

嬉しさの核心は構文ではなく設計上の制約だ。Go では位置引数は呼び出し側で役割を説明できず、構造体リテラルは設計上必須のフィールドを黙って省略できる。Gom の `~name` 引数は重要な役割をすべての呼び出しで可視かつ必須にし、レコード構築は宣言されたフィールドをすべて要求する。後で API を変えたとき、意味を考え直すべき呼び出し側でコンパイルが落ちる。これが狙い。

## 全体を書き換えない

Gom は Go の全面置き換えを想定していない。採用単位は「ドメインの判断を明示する価値があるコンポーネント」で、フレームワークのライフサイクルや DB ハンドルやネットワークサーバは Go のまま残し、判断の中核だけを狭い境界の内側に置く形が想定されている。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 420 200" width="420" height="200" aria-label="Go の外殻の中に Gom の判断コアが収まる構成図">
  <title>Go のサービス境界の内側に、Gom で書かれた判断コアが狭い境界越しに収まっている</title>
  <rect x="20" y="20" width="380" height="160" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
  <text x="36" y="44" font-size="13" fill="currentColor">Go — framework, DB, network, lifecycle</text>
  <rect x="60" y="70" width="120" height="46" rx="6" fill="none" stroke="currentColor" stroke-dasharray="4 3"/>
  <text x="72" y="97" font-size="12" fill="currentColor">HTTP handler</text>
  <rect x="240" y="70" width="120" height="46" rx="6" fill="currentColor" fill-opacity="0.12" stroke="currentColor" stroke-width="2"/>
  <text x="258" y="97" font-size="12" fill="currentColor">Gom — decision core</text>
  <line x1="180" y1="93" x2="240" y2="93" stroke="currentColor" stroke-width="1.5"/>
  <text x="188" y="86" font-size="11" fill="currentColor">narrow boundary</text>
  <text x="60" y="150" font-size="11" fill="currentColor">validate input once at the boundary,</text>
  <text x="60" y="166" font-size="11" fill="currentColor">then decide with sum types + exhaustive match inside</text>
</svg>
```

合うのは、閉じた状態集合や結果に対して判断を持つコンポーネント——ドメインのバリデーションや状態遷移、網羅性を保ちたいプロトコルやワークフローのロジック、パースと検証とエラーの場合分けが本質の複雑さになっている CLI やバッチの中核。逆に、Go API の薄い可変ラッパーにすぎない場合や、計測済みのホットループで表現を手制御したい場合、成果物を Gom を使わない人が素の Go として保守する必要がある場合は向いていない、とされている。

## どうやって使うのか

インストールは Go 1.27 以上で、ツールチェーンは `go install` で入る。

```sh
go install github.com/podhmo/gom/cmd/gom@v0.2.0
```

ゼロ設定の入り口は `gom run`。`.gom` をコンパイルし、生成された `.go` を横に書き、一時バイナリをリンクして実行する。

```gom
package main

import go "fmt"

fn main () -> Unit = {
  ignore (fmt.Println "hello")
  ()
}
```

プロジェクトとして始めるなら `gom init -dir hello example.com/hello` が v0.2.0 の雛形。`foo.gom` は隣に `foo.go` を生成し、これは読めてデバッグできる成果物だが手で保守するものではない。`//line` ディレクティブで `.gom` の行に戻れる。公開ライブラリや CLI では生成 `.go` をコミットして、Go だけの利用者がコンパイラなしで `go install` できるようにする運用も用意されている。

実際の雰囲気は、[チュートリアル](https://podhmo.github.io/gom/tutorial/)の終盤にある小さなポート番号パーサが一番分かりやすい。Go の `strconv.Atoi` の `(int, error)` は Gom 側で `Result Int GoError` として見え、ドメインのエラー型に変換し、`|?>` でバリデーションを繋ぎ、最後に `match` で場合を処理する。

```gom
fn parse_port (s: String) -> Result Int String =
  to_s (strconv.Atoi s) |?> fn p -> if p > 0 && p < 65536 { Ok p } else { Err "out of range" }
```

Go の関数は直接呼べるが、境界では nil や error が Gom 側の `Option` / `Result` の意味に翻訳される。コマンドはほかに `gom check`（型とパターンの検査のみ）、`gom test`、`gom fmt`、`gom explain`（エラーコードの説明）、`gom inspect`（位置を指定した型の参照）などがある。診断はデフォルトで JSON Lines、`-format text` で人間向け表示になる。

## 実際に作ってみた: portcheck

題材として、コマンドライン引数をポート番号として分類する小さな CLI `portcheck` をこの記事のために実際に書いて動かした。「パース・検証・エラーの場合分けが本体」の最小構成で、失敗の形はセンチネル値ではなく閉じた直和型になっている。

```gom
// portcheck: classify each command-line argument as a port number.
package main

import go "fmt"
import go "os"
import go "strconv"

type Verdict =
  | Valid Int
  | NotNumber String
  | OutOfRange Int

fn classify (s: String) -> Verdict = match strconv.Atoi s {
  Ok n -> if n > 0 && n < 65536 { Valid n } else { OutOfRange n }
  Err _ -> NotNumber s
}

type Counts = { valid: Int, not_number: Int, out_of_range: Int }

fn tally (c: Counts) (v: Verdict) -> Counts = match v {
  Valid _ -> { c with valid = c.valid + 1 }
  NotNumber _ -> { c with not_number = c.not_number + 1 }
  OutOfRange _ -> { c with out_of_range = c.out_of_range + 1 }
}

fn describe (s: String) (v: Verdict) -> String = match v {
  Valid n -> "${s}: ok, port ${n}"
  NotNumber _ -> "${s}: not a number"
  OutOfRange n -> "${s}: ${n} is out of range"
}

fn report (args: List String) (c: Counts) -> Counts = match args {
  [] -> c
  [s, ..rest] -> {
    let v = classify s
    ignore fmt.Println (describe s v)
    report rest (tally c v)
  }
}

// Element 0 of `os.Args` is the executable name.
fn program_args () -> List String = match Go.Slice.to_list os.Args {
  [] -> []
  [_, ..args] -> args
}

fn main () -> Unit = {
  let counts = report (program_args ()) { valid = 0, not_number = 0, out_of_range = 0 }
  ignore fmt.Println "valid ${counts.valid}, not-a-number ${counts.not_number}, out-of-range ${counts.out_of_range}"
  ()
}
```

見どころは3つ。`strconv.Atoi` の `(int, error)` が `match` では `Ok` / `Err` のパターンとして現れること。`Verdict` が「有効・数値でない・範囲外」の閉じた集合で、`-1` や `0` といったセンチネルが紛れ込む余地がないこと。レコードの更新 `{ c with valid = c.valid + 1 }` は変更ではなく新しい値を作るので、集計ロジックに可変状態が出てこないこと。

`gom run main.gom -- 8080 abc 70000 443` の実際の出力:

```
8080: ok, port 8080
abc: not a number
70000: 70000 is out of range
443: ok, port 443
valid 2, not-a-number 1, out-of-range 1
```

### 網羅チェックの効果を試す

ここで `Verdict` に `| Empty` という変種を足して、`classify` で空文字列を `Empty` に分類するように変えてみる。`tally` と `describe` は直さないまま `gom check` を通すと、実際にこういう診断が出た:

```
error[E0301]: non-exhaustive match on `Verdict`
   --> main.gom:23:47
    |
23  | fn tally (c: Counts) (v: Verdict) -> Counts = match v {
    |                                               ^^^^^^^^^
...
    |  patterns not covered:
```

Go で tag つき構造体や列挙もどきに状態を足したとき「全部の `switch` を思い出す」のは人間の仕事だった。ここではコンパイラが、判断を更新すべき場所を指名してくる。これが why.md の「網羅的な `match` が抜けている分岐箇所を報告する」の具体的な姿で、状態遷移を扱うコンポーネントで効いてくる性質。

## ちょうど良いサイズの課題は何か

最初の題材としてちょうど良いのは、why.md の採用パスが示すような「判断が密で、閉じた状態集合を持ち、入出力が小さい」コンポーネント。具体的な目安は:

- 文字列や設定値のパースとバリデーション — 上のポート番号の例のサイズ。半日で終わり、Result と match と Go 境界の全部が試せる
- CLI ツールのコア — [examples/gist-cli](https://github.com/podhmo/gom/tree/main/examples/gist-cli) のような、引数解釈・検証・エラーの場合分けが本体のもの
- 既存サービスの中の1つの状態遷移 — 注文の状態、ジョブのライフサイクルなど、状態を足したときに網羅チェックの効果がすぐ実感できるもの
- 状態機械的なプロトコル処理 — [examples/linkcheck](https://github.com/podhmo/gom/tree/main/examples/linkcheck)（並行リンクチェッカ）や [examples/rgrep](https://github.com/podhmo/gom/tree/main/examples/rgrep)（再帰 grep とキャンセル）はもう少し大きい参考例

逆に最初の題材に向かないのは、状態を持たない薄い変換層や、外部 API への直列な呼び出しがほとんどのコード。型に乗せるべき判断がないと、Gom の制約がただの書き方の煩雑さに見えてしまう。

低リスクな採用パスとして公式が挙げているのは: 判断の密なコンポーネントを1つ選び、ライフサイクルは Go に残し、外部入力は境界で一度だけ検証して狭いドメイン型を作り、内部表現を全部公開せず小さな Go 向け境界を出し、手で最適化する前に生成コードの性能を計測する、という順番。

## どこを読めばいいか

- [README](https://github.com/podhmo/gom) — インストールとコマンド一覧
- [チュートリアル](https://podhmo.github.io/gom/tutorial/) — 24 ステップの実行可能な言語ツアー
- [docs/why.md](https://github.com/podhmo/gom/blob/main/docs/why.md) — 採用の適性と向かない境界。この記事の元になった文書
- [docs/ja/go-to-gom-migration.md](https://github.com/podhmo/gom/blob/main/docs/ja/go-to-gom-migration.md) — Go からの移行ガイド（日本語）
- [gom-agent-guide](https://github.com/podhmo/gom/blob/main/skills/gom-agent-guide/SKILL.md) — 構文ツアーとありがちな間違い集。エージェント向けだが人間にも有用

## この記事の出処と注意

この記事は AI が書いた。内容は [podhmo/gom](https://github.com/podhmo/gom) の README・docs/why.md・チュートリアルのコードを読んでまとめたもので、筆者自身が Gom で実用開発をした経験に基づく記述ではない。portcheck のコードと実行出力、E0301 の診断は、この記事のために main ブランチ（v0.2.0 以降の開発版）からビルドしたツールチェーンで実際に書いて動かした結果の転記。それ以外のコード例はリポジトリ内のチュートリアル由来で、そのままの形か縮約した形で引用している。v0.2.0 時点の情報で、開発中の言語なので最新の仕様はリポジトリ側を確認してほしい。
