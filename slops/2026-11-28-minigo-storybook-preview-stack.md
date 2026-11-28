---
title: minigo の storybook stack で、プレビュー作成と全件確認は何が楽になったか
description: podhmo/minigo の storybook 関連 stacked PRs を、利用者にとっての「どういう状況が楽になるか」中心に紹介する。interpreter の穴埋め、embedding option、source function replacement、type-driven fixture の 4 枚がそれぞれ何の準備を減らすのかを整理し、追記として all-story render-check API も扱う。
prev: 2026-11-28-minigo-test-efficiency.md
---

# minigo の storybook stack で、プレビュー作成と全件確認は何が楽になったか

> [!NOTE]
> 執筆: Devin。対象は [podhmo/minigo](https://github.com/podhmo/minigo) の [PR #1451](https://github.com/podhmo/minigo/pull/1451), [PR #1452](https://github.com/podhmo/minigo/pull/1452), [PR #1454](https://github.com/podhmo/minigo/pull/1454), [PR #1455](https://github.com/podhmo/minigo/pull/1455)。2026-11-28 時点ではいずれも merge 済み。本文は実装と PR 説明から書いている。速度の計測はしていないので、「楽になる」は作業手順と準備物の話であって benchmark の話ではない。図は `tools/svg-gen` の colorful オプションで生成した。2026-11-29 追記として、consumer 側で必要になった `Book.Check`、つまり [PR #1458](https://github.com/podhmo/minigo/pull/1458) と [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample) の [PR #156](https://github.com/podhmo/go-classic-mpa-sample/pull/156) も扱う。

## 一言でいうと

今回の stack は、storybook のプレビューを作るときに必要だった準備を、アプリケーション本体の外側へ移すものだった。

これまでは「1 画面だけ見たい」場合でも、アプリ全体を動かすか、表示用データを手で書くか、依存を差し替えられるように本体設計を変えるか、host 側に小さな adapter を足すか、といった準備が必要だった。今回の 4 枚で、それぞれ別の準備が減る。

| 状況 | これまで必要だったもの | stack 後に近づく形 | 関係する PR |
| --- | --- | --- | --- |
| storybook runner 自体を minigo 上で試したい | interpreter が読めない構文や境界を避ける | `minigo test ./examples/storybook/cmd/storybook` が通る土台 | [PR #1451](https://github.com/podhmo/minigo/pull/1451) |
| script 側の writer や policy を engine option に渡したい | host 側に Go の adapter を書く | script 値を interface / func として marshaling する | [PR #1452](https://github.com/podhmo/minigo/pull/1452) |
| 1 関数だけ fake に差し替えたい | 本体に DI 用の口を広げる、パッケージ全体を mock する | 初期化前に `ReplaceSourceFunc` で差し替える | [PR #1454](https://github.com/podhmo/minigo/pull/1454) |
| empty / minimal / maximal / long text の画面を見たい | 状態ごとに fixture struct を手で書く | 型から `fixture.Empty/Minimal/Maximal/LongText` を生成する | [PR #1455](https://github.com/podhmo/minigo/pull/1455) |

この表は機能の一覧ではなく、「誰のどの準備が減るか」の対応表だ。個々の実装はかなり interpreter 寄りだが、利用者側の見え方はずっと地味で、要するにプレビューのための特別工事を減らす話である。

## minigo の storybook は何をするものだったか

[podhmo/minigo](https://github.com/podhmo/minigo) の `x/storybook` は、Go アプリケーションの中に build tag 付きで置いた story 関数を見つけて描画する。story には 2 種類ある。

```go
func StoryUser()                                  // stdout に HTML を書く
func StoryHttpUser(w http.ResponseWriter, r *http.Request) // handler 型
```

`Book.Render` は base engine から `NewSession` で session を fork して story を実行する。これは重要で、描画のたびに package cache は新しくなる一方、host binding などの設定は引き継がれる。つまり source、template、`go:embed` の対象ファイルを編集したら、次の render で新しい内容を読める。サーバを再起動して状態を作り直す、という形とは少し違う。

今回の stack は、この render loop の手前と内側にあった詰まりを順にほぐした。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -11 661 357.1" width="661" height="357" role="img" aria-label="before the stack, preview preparation detours through application build and manual data; after it, script options, replacement functions and fixtures feed the next render directly">
<text x="24" y="16" font-size="13" fill="currentColor" opacity="0.75">before: preview がアプリ準備に引きずられる</text>
<rect x="24" y="36" width="128.79999999999998" height="42" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="88.39999999999999" y="49.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">story / template</text>
<text x="88.39999999999999" y="64.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">を編集</text>
<rect x="190" y="36" width="98.55" height="42" rx="8" fill="none" stroke="#D55E00" stroke-width="2.5"/>
<text x="239.275" y="49.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">アプリ全体を</text>
<text x="239.275" y="64.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">build / run</text>
<rect x="380" y="36" width="109" height="42" rx="8" fill="none" stroke="#D55E00" stroke-width="2.5"/>
<text x="434.5" y="49.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">表示用データを</text>
<text x="434.5" y="64.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">手で用意</text>
<rect x="570" y="36" width="87" height="42" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="613.5" y="49.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">ブラウザで</text>
<text x="613.5" y="64.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">確認</text>
<path d="M155.79999999999998 57 L187 57" fill="none" stroke="#D55E00" stroke-width="1.5"/><path d="M178 61.05 L187 57 L178 52.95" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<path d="M291.55 57 L377 57" fill="none" stroke="#D55E00" stroke-width="1.5"/><path d="M368 61.05 L377 57 L368 52.95" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<path d="M492 57 L567 57" fill="none" stroke="#D55E00" stroke-width="1.5"/><path d="M558 61.05 L567 57 L558 52.95" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="24" y="128" font-size="13" fill="currentColor" opacity="0.75">after: preview loop</text>
<rect x="24" y="150" width="128.79999999999998" height="42" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="88.39999999999999" y="163.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">story / template</text>
<text x="88.39999999999999" y="178.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">を編集</text>
<rect x="300" y="150" width="116.69999999999999" height="48" rx="8" fill="none" stroke="#3B82C4" stroke-width="2.5"/>
<text x="358.35" y="166.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">forked session</text>
<text x="358.35" y="181.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">で render</text>
<rect x="570" y="150" width="74.35000000000001" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="607.175" y="163.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">browser</text>
<text x="607.175" y="178.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">reload</text>
<path d="M155.79937715084134 171.06112861041117 L297.0006228491586 173.93887138958883" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M287.9199677725795 177.80464471199116 L297.0006228491586 173.93887138958883 L288.08501502068964 169.7063264047195" fill="none" stroke="#3B82C4" stroke-width="2"/>
<path d="M419.6994257186122 173.9413028235105 L567.0005742813878 171.0586971764895" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M558.0815383138121 175.28401342608436 L567.0005742813878 171.0586971764895 L557.9230559372905 167.1855639858315" fill="none" stroke="#3B82C4" stroke-width="2"/>
<path d="M607.9806852911445 194.88978739903703 L619.1943147088555 235.11021260096297" fill="none" stroke="#3B82C4" stroke-width="1.5" stroke-dasharray="4 3"/>
<path d="M617 238 L75 238" fill="none" stroke="#3B82C4" stroke-width="1.5" stroke-dasharray="4 3"/>
<path d="M73.00745243988159 235.1742187661858 L87.3925475601184 194.8257812338142" fill="none" stroke="#3B82C4" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M88.18499490612284 204.66318572909702 L87.3925475601184 194.8257812338142 L80.55538557482443 201.94306414141673" fill="none" stroke="#3B82C4" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="180" y="258" font-size="11" text-anchor="middle" fill="currentColor" opacity="0.7">edit → render → reload の loop</text>
<rect x="170" y="88" width="159.05000000000007" height="34" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="249.52500000000003" y="105" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">script writer / policy</text>
<rect x="340" y="88" width="118.62500000000001" height="34" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="399.3125" y="98.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">source function</text>
<text x="399.3125" y="111.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">replacement</text>
<rect x="510" y="88" width="95.52499999999999" height="34" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="557.7625" y="98.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">type-driven</text>
<text x="557.7625" y="111.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">fixtures</text>
<path d="M252.43037297969292 122.74753451349783 L355.4446270203071 149.25246548650216" fill="none" stroke="#56B4E9" stroke-width="1.5" stroke-dasharray="3 3"/><path d="M345.7193364880064 150.93211546859408 L355.4446270203071 149.25246548650216 L347.7376796744505 143.08760842342326" fill="none" stroke="#56B4E9" stroke-width="1.5" stroke-dasharray="3 3"/>
<path d="M396.83581841035436 123.69294072652006 L360.82668158964566 148.30705927347992" fill="none" stroke="#56B4E9" stroke-width="1.5" stroke-dasharray="3 3"/><path d="M365.97125637778055 139.88471694789808 L360.82668158964566 148.30705927347992 L370.5421963393847 146.57175723994135" fill="none" stroke="#56B4E9" stroke-width="1.5" stroke-dasharray="3 3"/>
<path d="M554.7916432562934 122.41714530846255 L361.3208567437067 149.58285469153745" fill="none" stroke="#56B4E9" stroke-width="1.5" stroke-dasharray="3 3"/><path d="M369.6702808084024 144.3207621621457 L361.3208567437067 149.58285469153745 L370.79657314125126 152.34207537015388" fill="none" stroke="#56B4E9" stroke-width="1.5" stroke-dasharray="3 3"/>
<rect x="180" y="276" width="225.60000000000008" height="36" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="292.80000000000007" y="286.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">interpreter gaps closed</text>
<text x="292.80000000000007" y="301.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">minigo test / embedding boundary</text>
<path d="M295.2412004136203 274.2562854188427 L343.5587995863798 239.7437145811573" fill="none" stroke="#E69F00" stroke-width="1.5" stroke-dasharray="5 3"/><path d="M338.5892130300815 248.27047888301644 L343.5587995863798 239.7437145811573 L333.8811836609568 241.6792377662419" fill="none" stroke="#E69F00" stroke-width="1.5" stroke-dasharray="5 3"/>
<text x="24" y="330" font-size="10.5" fill="currentColor" opacity="0.65">schematic: 時間短縮量ではなく、preview loop に入る準備の位置を示す</text>
</svg>
```

図は時間短縮量ではなく、準備がどこに置かれるかを示したものだ。after 側でも build や fixture が完全に消えるわけではない。消えるのは「プレビューだけのために本体側へ広げる準備」で、story と preview session の近くに移る。

## 1 枚目: storybook 自体が動く土台を作った

[PR #1451](https://github.com/podhmo/minigo/pull/1451) は、新しい利用者向け機能というより、storybook を minigo で動かすときに出る interpreter gap を潰した PR だった。`minigo test ./examples/storybook/cmd/storybook` が通ることが直接の確認だった。

中身は 4 つある。

1. script 側に `flag.NewFlagSet` の facade を足し、scalar registration、`Parse`、positional args、`Lookup`、`Set`、`NArg`、`NFlag` を扱えるようにした
2. 相対的な `exec.Cmd.Dir` を engine の仮想 cwd に寄せた
3. `*minigo.Engine` を含む embedding input を opaque な pass-through 値として扱い、nested engine の story 実行前に response recorder を data projection へ潰さないようにした
4. `template.HTML` のような bound named string を host string kind 経由で spread できるようにした

これは利用者から見ると地味だが、効果は大きい。storybook の例は HTTP handler、flag、テンプレート、nested engine という実際のアプリらしい部品を使う。ここで落ちると、storybook の設計以前に「そもそも interpreter で試せない」になる。プレビュー基盤を作る前に、プレビュー基盤自身が動く必要があった。

## 2 枚目: script 値を engine option に渡せるようにした

[PR #1452](https://github.com/podhmo/minigo/pull/1452) は embedding boundary の PR だった。minigo には host 側の挙動を決める option があり、例えば `WithOutput(w)` は print 系の出力先を決める。`WithHostPolicy` は script に見せる host symbol を制御する。

問題は、script で定義した値がそのまま interface や func として渡らないことだった。host 側の writer を用意するなら Go で adapter を書く必要がある。プレビューのためだけに、本筋ではない Go コードが増える。

今回は `stdlib.WrapFuncWith` の簡易 conversion で表せない引数を、VM の host marshaler に fallback させた。これで script writer を output sink に渡せる。

```go
type writer struct{ n *int }
func (w writer) Write(p []byte) (int, error) { *w.n += len(p); return len(p), nil }

e := minigo.NewEngine(".")
minigo.WithOutput(writer{n: &n})(e)
```

この例は PR 説明にあるものだ。script 関数を `WithHostPolicy` に渡す方向も同じ marshaling path に入った。

ここで楽になるのは「プレビュー用の制御を script 側で書く」状況だ。出力を buffer に逃がす、host 機能を絞る、preview 専用の小さい振る舞いを試す、といったことを host 側の恒久的な API として用意せずに済む。

ただし lifetime の話は単純ではない。review で指摘されたように、生成された adapter が呼び出し時の VM caller に紐付くと、nested engine を使い回したときに意図しない寿命になる可能性がある。ここは設計判断が必要な領域で、今回の PR は marshaling path を通したが、adapter の保持戦略そのものはまだ慎重に見るべき部分だ。

## 3 枚目: 1 関数だけ source のまま差し替えられるようにした

[PR #1454](https://github.com/podhmo/minigo/pull/1454) が `Engine.ReplaceSourceFunc` を足した。これは今回の stack の中で一番「プレビューっぽい」機能だ。

たとえば、画面描画の途中で `LoadUser` や `Now` のような package-level source function を呼んでいるとする。preview では DB や時計ではなく固定値を返したい。従来なら、interface を挟む、factory を渡す、package 変数に差し替え口を作る、といった設計を本体側に入れる必要があった。

`ReplaceSourceFunc` は package を初期化する前に、対象関数だけを置き換える。script replacement は source declaration と意味的に同じ signature が必要だ。Go func や targeted builtin も渡せるが、こちらは predeclared basic と `error` だけ Go type が一致し、それ以外の source type は `any` として表される source-compatible host type と一致する必要がある。API の境界は明示されている。

- 対象は package-level の non-generic source function
- method、generic function、host-bound package は対象外
- compiled host code がすでに捕捉した呼び出しは書き換えない
- 初期化後の差し替えは reject する

ここで楽になるのは、「1 箇所だけ挙動を変えたい preview」だ。本体の dependency injection を否定するものではない。本番設計として必要な abstraction は依然必要だが、画面確認のためだけに広い口を用意しなくても、preview layer が点で差し込める。

一方で、これは強い機能なので境界も重要だ。review では session 間で replacement closure が package state を共有する可能性、`any` 越境で script struct が失われる可能性、signature edit 後の refresh、初期化保証などが残課題として整理された。つまり、便利な差し替え口はできたが、「何でも安全に hot patch できる」意味ではない。

## 従来の `time.Now` patch と何が違うのか

ここで「前から `time.Now` も差し替えられたのでは？」という疑問が出る。実際、host binding 層では前から似たことができた。`time` のような標準ライブラリは intrinsic な host package として登録されているので、preview runner が `Engine.Bind` で package を登録し直せば、interpreted code から見える `time.Now` を固定時刻にできる。実装上は `Engine.BoundOf(...).Globals.Set(...)` で 1 symbol だけ書き換えられる場合もあるが、それは host binding の表を触る操作であって、source 関数全般の部分差し替えを保証する API ではない。host binding patch は時計、乱数、外部 I/O のような環境依存を抑える方法として今も有効だ。

ただし、それは source function の部分差し替えではない。レイヤーが違う。

| 観点 | 従来の host binding patch | 今回の `ReplaceSourceFunc` |
| --- | --- | --- |
| 対象 | `time.Now` のような host-bound symbol | `app.LoadUser` のような source package の関数 |
| 残るもの | binding 経由で見える symbol 表。登録し直す場合は他 symbol の維持が必要 | 元の package の型、他の関数、package state |
| 呼び出しへの効き方 | host binding 経由で解決される interpreted call | source 内の直接呼び出し、package-qualified call、関数値 |
| 検査 | host symbol の置き換えなので、source declaration との署名検査はない | script function は signature 一致、Go func / targeted builtin は source-compatible host type で検査する |
| 効かない方向 | `ModeSource` で source 実行される package、compiled host implementation の内部 | host-bound package、method、compiled host implementation の内部 |

つまり `time.Now` の patch は「標準ライブラリや環境の入口を preview 用に制御する」仕組みで、`ReplaceSourceFunc` は「アプリケーション側の source コードに開いた穴を、preview 層から点で塞ぐ」仕組みだ。時計を固定したいなら前者、DB アクセスやアプリ固有の分岐だけを fake にしたいなら後者、という分担になる。両方とも compiled host code の内部までは書き換えない点は共通している。

storybook でいえば、固定時刻で描画したい画面には従来の binding patch を使い、`loadUser` だけ固定値にして本物の handler/template を走らせたい画面には `ReplaceSourceFunc` を使う。今回の PR は前者を置き換えたのではなく、足りなかった後者を足した形だ。

## 4 枚目: 型から表示用 fixture を作れるようにした

[PR #1455](https://github.com/podhmo/minigo/pull/1455) は `x/storybook/fixture` を足した。こちらは利用者から一番見えやすい。

従来の story では、表示状態ごとに fixture を手で作る。例えば `StoryUser`, `StoryUserEscaped`, `StoryUserLongName`, `StoryUserListEmpty` のように、代表値、攻撃的文字列、長い名前、空リストを個別に用意する。これは良い方法だが、最初の 1 件を見るまでの準備としては重い。型が増えるたびに fixture メンテナンスも増える。

今回足したのは 4 mode だ。

| helper | 生成する状態 | 向いている確認 |
| --- | --- | --- |
| `fixture.Empty[T]()` | zero value | empty state、nil pointer、空文字列 |
| `fixture.Minimal[T]()` | 小さい非空値 | typical な 1 件表示、余白、alignment |
| `fixture.Maximal[T]()` | 大きい値、複数要素 | 密度、overflow、数値幅 |
| `fixture.LongText[T]()` | 長い mixed-script 文字列 | wrapping、truncate、font fallback |

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -5 708 243.1" width="708" height="243" role="img" aria-label="Empty, Minimal, Maximal and LongText fixture modes shown as four spatially different cards">
<rect x="10" y="28" width="150" height="150" rx="8" fill="none" stroke="#3B82C4" stroke-width="2"/>
<text x="85" y="19" font-size="12" text-anchor="middle" fill="currentColor">Empty[T]</text>
<rect x="34" y="70" width="102" height="54" rx="0" fill="none" stroke="#3B82C4" stroke-width="1.5" stroke-dasharray="4 4" opacity="0.55"/>
<text x="85" y="98" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.55">zero value</text>
<rect x="188" y="28" width="150" height="150" rx="8" fill="none" stroke="#E69F00" stroke-width="2"/>
<text x="263" y="19" font-size="12" text-anchor="middle" fill="currentColor">Minimal[T]</text>
<rect x="204" y="52" width="118" height="16" rx="4" fill="#E69F00" fill-opacity="0.22" stroke="#E69F00" stroke-width="1.5"/>
<rect x="204" y="80" width="96" height="14" rx="4" fill="#E69F00" fill-opacity="0.14" stroke="#E69F00" stroke-width="1"/>
<rect x="204" y="104" width="72" height="14" rx="4" fill="#E69F00" fill-opacity="0.1" stroke="#E69F00" stroke-width="1"/>
<rect x="366" y="28" width="150" height="150" rx="8" fill="none" stroke="#D55E00" stroke-width="2"/>
<text x="441" y="19" font-size="12" text-anchor="middle" fill="currentColor">Maximal[T]</text>
<rect x="378" y="48" width="126" height="18" rx="4" fill="#D55E00" fill-opacity="0.16" stroke="#D55E00" stroke-width="1.2"/>
<rect x="384" y="53" width="102" height="7" rx="3" fill="#D55E00" fill-opacity="0.4" stroke="#D55E00" stroke-width="0.8"/>
<rect x="378" y="75" width="126" height="18" rx="4" fill="#D55E00" fill-opacity="0.16" stroke="#D55E00" stroke-width="1.2"/>
<rect x="384" y="80" width="91" height="7" rx="3" fill="#D55E00" fill-opacity="0.4" stroke="#D55E00" stroke-width="0.8"/>
<rect x="378" y="102" width="126" height="18" rx="4" fill="#D55E00" fill-opacity="0.16" stroke="#D55E00" stroke-width="1.2"/>
<rect x="384" y="107" width="80" height="7" rx="3" fill="#D55E00" fill-opacity="0.4" stroke="#D55E00" stroke-width="0.8"/>
<rect x="378" y="129" width="126" height="18" rx="4" fill="#D55E00" fill-opacity="0.16" stroke="#D55E00" stroke-width="1.2"/>
<rect x="384" y="134" width="69" height="7" rx="3" fill="#D55E00" fill-opacity="0.4" stroke="#D55E00" stroke-width="0.8"/>
<rect x="544" y="28" width="150" height="150" rx="8" fill="none" stroke="#56B4E9" stroke-width="2"/>
<text x="619" y="19" font-size="12" text-anchor="middle" fill="currentColor">LongText[T]</text>
<rect x="560" y="50" width="112" height="12" rx="4" fill="#56B4E9" fill-opacity="0.16" stroke="#56B4E9" stroke-width="1"/>
<rect x="560" y="72" width="118" height="12" rx="4" fill="#56B4E9" fill-opacity="0.16" stroke="#56B4E9" stroke-width="1"/>
<rect x="560" y="94" width="96" height="12" rx="4" fill="#56B4E9" fill-opacity="0.16" stroke="#56B4E9" stroke-width="1"/>
<rect x="560" y="116" width="122" height="12" rx="4" fill="#56B4E9" fill-opacity="0.16" stroke="#56B4E9" stroke-width="1"/>
<rect x="560" y="138" width="74" height="12" rx="4" fill="#56B4E9" fill-opacity="0.16" stroke="#56B4E9" stroke-width="1"/>
<text x="10" y="206" font-size="11.5" fill="currentColor" opacity="0.75">同じ型から、empty / typical / crowded / wrapping の確認開始点を作る</text>
<text x="10" y="224" font-size="10.5" fill="currentColor" opacity="0.65">schematic: 実際の生成値ではなく、4 mode が開く画面状態の違い</text>
</svg>
```

たとえば story 側では次のように書ける。

```go
func StoryGenerated() {
	v := fixture.Minimal[UserListView]()
	var b strings.Builder
	if err := RenderUserList(&b, v); err != nil {
		panic(err)
	}
	fmt.Print(b.String())
}
```

実際には error handling や writer の形はアプリ側に合わせる。重要なのは、`UserListView` の struct field、pointer、slice、map、named scalar をたどって開始点を作れることだ。再帰型は無限に展開せず zero value に落とす。interface、function、channel も zero のままだ。

これで楽になるのは「とりあえず画面を出したい」状況だ。empty、typical、crowded、wrapping を最初から 4 方向に開ける。fixture はあくまで生成された開始点なので、ドメイン的に意味のある組合せは人が調整する。Alice が admin なのか、hostile input をどこに入れるのか、境界値が business rule に適合するのかは型からは分からない。

## 見えない所で一番難しかったこと

利用者向けには fixture generation が一番分かりやすいが、実装で一番重かったのは interpreter の型と定数まわりだった。

配列 fixture の長さを決めるには `len(sizes.A)` のような式を正しく扱う必要がある。Go では array や array pointer の `len` は operand の型から決まる定数になりうる。ここで安易に `sizes.A` の値を読むと、package の full initialization が走る。init の中で goroutine を起動する package だと、fixture 用の一時 VM がその lifecycle を始めてしまい、終了時に goroutine を止める。story 側がその応答を待つと preview が壊れる。

そのため最終的には、const-only の member 読み出しでは variable 参照で full initialization へ落ちないようにし、array length は宣言された型から静的に読む方向へ直した。`var A = makeArray()` のような初期化子も、関数を実行せず indexed function signature から result type を読む。shift count、complex constant、dot import、cross-file import scope など、review で出た反例もこの線で潰した。

ここは「fixture を作る」と聞くと見えない部分だが、storybook の用途では重要だ。fixture 生成のためにアプリの init を走らせてしまうと、preview は軽い確認ではなくなる。データベースに接続する、goroutine を起動する、global state を変える。それでは preview のたびに副作用を持ち込む。型から読めるものは型から読む、という方向は地味だが本筋だった。

## どういう開発体験になるか

この stack が効くのは、例えばこういう状況だ。

1. 一覧画面の empty state を確認したい。`fixture.Empty[UserListView]()` で zero state を出し、slice が nil のときの文言を見る。
2. 1 件だけある typical case を確認したい。`fixture.Minimal[UserListView]()` で非空の struct、pointer、map、slice の開始点を作る。
3. 長い名前や混在 script で wrap を確認したい。`fixture.LongText[User]()` を使い、固定の長文 fixture を毎回書かない。
4. API 呼び出しを DB に行かせたくない。`ReplaceSourceFunc` で `LoadUser` だけ固定応答にする。
5. print 出力や host policy を preview 用に調整したい。script 側の writer / policy を embedding option へ渡す。
6. storybook runner 自体の regression を確認したい。`minigo test` で examples/storybook のテストを走らせる。
7. consumer アプリの story 群を CI で回帰確認したい。後述の `Book.Check` を使う。

before/after を強引に言えば、before は「画面確認のためにアプリを用意する」、after は「画面確認に必要な最小限だけ preview session に用意する」だ。

## 追記: preview の次には all-story render-check が必要だった

この stack は preview 作りを楽にしたが、consumer アプリへ入れるともう 1 つ不足していた。story が増えると、人が browser で個別に確認する前に、CI が全 story を一度ずつ描画して壊れを検出したい。プレビューを作る仕組みと、できた story 群を regression test へ回す仕組みは近いが、同じではない。

この問題は [issue #1457](https://github.com/podhmo/minigo/issues/1457) で整理された。[podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample) では 58 件の story があり、fixture construction、markdown rendering、template execution、handler-shaped story を CI で確認したい。consumer 側では `Book.Stories()` を回して `Book.Render` を呼ぶ Go test が既にあった。動くが、これは consumer ごとにコピーされる ad hoc な harness だった。

`minigo test --tagged story` では足りない。これは tagged file にある `TestXxx` を実行する機能であって、`StoryXxx` を `x/storybook.Book` 経由で描画する機能ではない。しかも generic な CLI には、アプリ固有の `bindApp` を package load 前に差し込む場所がない。`bindApp` は `modernc.org/sqlite` を empty package として bind して sqlite driver init を interpreter で実行しないようにし、goldmark 系 package を host bind する。これがないと、storybook 経路では描ける対象でも、generic CLI は package initialization の時点で modernc sqlite の依存チェーンを解釈して失敗する。

ここでいう regression test は、開発体験の例に挙げた「storybook runner 自体の regression」とも違う。runner 自体の test は minigo repository の `examples/storybook` を検査する。consumer の all-story check は、アプリ側の story、fixture、template、handler が interpreter 経由で描けるかを検査する。前者があっても後者は足りない。

そこで [PR #1458](https://github.com/podhmo/minigo/pull/1458) は `x/storybook` に `Book.Check` を足した。利用側は小さい。

```go
book := &storybook.Book{Dir: "./app", Tag: "story", Setup: bindApp}
if err := book.Check(t.Context()); err != nil {
	t.Fatal(err)
}
```

重要なのは、新しい描画経路を作らなかったことだ。`Book.Check` は discovery 後に各 story を `Book.Render` へ渡す。したがって preview 用に consumer が設定した `Book.Setup` がそのまま効く。generic CLI に application-specific な設定機構を足すのではなく、すでに application-specific な設定を持っている `Book` の側に all-story check を置いた。ここが今回の境界判断だった。

失敗判定は regression test 用に絞られている。render error は失敗、HTTP status が 1xx から 4xx の範囲外なら失敗、複数 story が壊れていれば `errors.Join` でまとめて報告する。一方で 4xx は失敗にしない。not-found page や validation-error page をわざと描く story があるからだ。具体的に 404 でなければいけない、422 でなければいけない、という検査は引き続き個別の handler test に残る。

consumer 側は [PR #156](https://github.com/podhmo/go-classic-mpa-sample/pull/156) でこの API に乗せた。consumer test が持っていた `Book.Stories()` を回して `Book.Render` を呼ぶ loop は消し、upstream の `Book.Check` に任せた。ただし app-specific な規則は残っている。print story が明示的な `//storybook:group` を持つか、という grouping hygiene は upstream の render-check ではなく consumer 側の test に残した。加えて `make test-storybook` は `setup-minigo` を通るようにした。local clone した unpublished な minigo を使う構成なので、古い clone のまま test だけ走って `Book.Check` が見つからない状態を避けるためだ。

この追加は 4 枚の stack と同じ方向を向いている。preview 用の特別な準備を production アプリから外へ出すだけでは不十分で、consumer が自分で render loop をコピーしない形まで公開面を整える必要があった。`Book.Check` は高速化の機能ではないが、設定の所有者は consumer に残したまま、反復と失敗集約だけを upstream へ移す。storybook が便利になるほど、この小さい公開 API の有無が効いてくる。

## これで解決しないこと

いくつか明確に残っている。

- 生成 fixture はドメイン意味を知らない。`User.Name` に `x` が入っても、それが妥当な表示名かは判断しない
- interface / function / channel は生成されず zero に留まる
- recursive type は無限展開を避けて zero に落ちる
- `ReplaceSourceFunc` は package-level non-generic source function に限られる
- replacement closure や adapter の lifetime は、session をまたぐ preview で依然として設計が要る
- preview が描けても production の routing、DB、認証、性能が正しいことにはならない
- `Book.Check` は全件描画と異常 status の検出をするが、個別 story の正確な status や内容までは assertion しない

また、fixture generation は helper-level の binding だ。`minigo run` 全体に自動で同じ package が見えるわけではなく、storybook previewer が import path を bind する形になっている。ここを一般の埋め込み利用へ広げるかどうかは別の判断になる。

## 感想としてのまとめ

4 枚の PR は個別に見るとかなり種類が違う。flag facade、host marshaler、source replacement、fixture generator、constant evaluator。しかし利用者側から見ると一貫している。プレビューのための準備を、production アプリの構造から preview layer へ移している。追記の `Book.Check` も同じ方向で、consumer ごとにコピーされていた render loop を upstream の公開 API へ移した。

特に良いのは、fixture generation と source replacement が組み合わさることだ。型から表示状態を作り、依存の一部だけを固定し、forked session が次の render で編集済み source を読む。ここまで揃うと、storybook は「事前に完璧な fixture を書く場所」ではなく「画面状態を探索する場所」に近づく。

逆に言うと、今回の stack は便利な分だけ責任境界を曖昧にしやすい。generated fixture を正解データと混同しない、source replacement を production patch 機構と混同しない、embedding adapter の lifetime を意識する、この 3 点は使う側でも押さえておきたい。
