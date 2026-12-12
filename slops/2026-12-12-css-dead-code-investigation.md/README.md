---
title: CSSのdead code調査では、「消すこと」より「消せる根拠」を先に作った
description: go-classic-mpa-sample の app.css を対象に、dead codeの認識方法、scopeを意識した構造改善、関連する改善候補を調査した記録。coverageだけで消せない理由、浮かんだ候補、インタビューで決めた方針、未来のエージェントが実装するときの注意点、変更後の検証手順を整理する。
prev: ../2026-12-11-url-input-pwa-production.md
next: ../2026-12-13-css-cascade-layers.md
---

# CSSのdead code調査では、「消すこと」より「消せる根拠」を先に作った

> [!NOTE]
> 執筆: Devin。対象は [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample)、結果は [PR #172](https://github.com/podhmo/go-classic-mpa-sample/pull/172) として merge 済み。今回やったのは CSS の調査と方針決定であって、`internal/web/static/app.css` 本体の refactor や削除はまだ行っていない。図は `tools/svg-gen` で生成した。

## テーマの始まり

元の依頼はかなり広かった。

> 現状のcssから、dead codeの認識と削除、スコープを意識した形状へのリファクタリング、など改善をする方法を調べてdocs/sketch/jaにまとめてほしい。その他改善に関わることについても調べてほしい

ここで重要だったのは、「CSSを改善してほしい」ではなく「改善する方法を調べてまとめてほしい」だったことだ。最初の成果物は refactor ではなく調査メモになる。つまり、今回の仕事は大きく分けて2つだった。

1. 今の CSS に本当に消せるものがあるのかを調べる
2. 将来の実装者が安全に削除・再編できる手順を決める

これを混ぜると、調査の途中で早まって CSS を消したくなる。しかしこの repository には既に visual-diff の仕組みがあり、以前の調査でも「coverage は dead code の証明ではない」という結論が出ていた。だから今回も、削除そのものより先に、削除判定の手続きを作ることを主題にした。

結果は [docs/sketch/ja/css-improvement.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/sketch/ja/css-improvement.md) に置いた。あわせて、実行可能なものは [TODO.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/TODO.md)、判断が必要なものは [docs/ja/open-questions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/open-questions.md)、決まったことは [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/decisions.md) に分けた。

## 調査はどのような形で始めたか

最初にやったのは CSS の全文読みではない。先に既存ドキュメントを読んだ。この repository では UI 規約、過去の設計判断、visual-diff の運用が既に文章化されている。特に重要だったのは次の3点だ。

- CSS 描画性能は既に大きな問題ではなかった。LCP や style/layout の計測では、CSS サイズより静的ファイルの cache 方針が問題だった
- 以前にも custom property の dead code 削除は行われていて、`--danger-hover` 系は除去済みだった
- `tools/visual-diff.sh update` / `check` による visual regression が既にあった

この前提があると、今回の調査は「遅い CSS を速くする」ではなく「育ちすぎた単一 CSS を安全に保守する」になる。実際の `app.css` は約 55KB、2,342行、309 style rules、349 selectors、1,046 declarations だった。gzip 後は約 14.2KB で、versioned URL + immutable cache もあった。つまりファイルサイズだけを理由に bundler や minify を入れる動機は弱い。

そのうえで、調査はおおよそ次の順で進めた。

1. `app.css` を css-tree / Project Wallace / stylelint で定量的に見る
2. Go template と rendered HTML から class の在庫を作る
3. template 内の動的 class family と JS runtime 生成 class を拾う
4. custom property の定義と参照を別系統で調べる
5. storybook の rendered HTML と CDP rule usage tracking を照合する
6. modern-web-guidance と MDN で `@layer`、native nesting、`@scope` の時勢を確認する
7. 既存の visual-diff / storybook / verify-ui の分担に合わせて検証手順を決める

ここで大事なのは、1つのツールに答えを出させる形にしなかったことだ。静的解析、ブラウザ coverage、visual regression、人間の分類はそれぞれ違うものを見る。dead code 判定は、この重なりを使う必要がある。

## coverage は削除の証明ではない

実際に CDP の `CSS.startRuleUsageTracking` で storybook を見ると、309 style rules のうち 61 rules は限定的な light desktop の matrix では未到達だった。しかし、これは 61 rules を消せるという意味ではない。未到達の多くは、hover/focus/user-invalid のような未操作 pseudo-state、dark mode、reduced motion、narrow viewport、`@supports not` fallback、view transition、JS failure state、closed `<details>` の中だけに効く rule だった。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 570.0000000000003 134" width="570" height="134" role="img" aria-label="CSS coverage と dead code の関係。309 rules 中 61 rules は限定 matrix で未到達だったが、説明不能な dead class は 0 件">
<rect x="226" y="74" width="8" height="28" rx="8" fill="currentColor" fill-opacity="0.08" stroke="none"/>
<text x="222" y="20" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">app.css の style rules</text>
<rect x="230" y="10" width="300" height="20" fill="#3B82C4" fill-opacity="0.45" stroke="#3B82C4" stroke-width="1"/>
<text x="536" y="20" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">309</text>
<text x="222" y="54" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">限定matrixで未到達だったrules</text>
<rect x="230" y="44" width="59.22330097087379" height="20" fill="#D55E00" fill-opacity="0.45" stroke="#D55E00" stroke-width="1"/>
<text x="295.22330097087377" y="54" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">61</text>
<text x="222" y="88" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">説明不能な dead class</text>
<rect x="230" y="78" width="0" height="20" fill="#3B82C4" fill-opacity="0.45" stroke="#3B82C4" stroke-width="1"/>
<text x="236" y="88" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">0</text>
<text x="10" y="106" font-size="11" fill="currentColor">61 は未到達だが削除候補数ではない。pseudo-state・media・fallback・JS state を説明すると 0 になる</text>
<text x="10" y="122" font-size="10" fill="currentColor">0 件なので3本目には棒が出ない。未到達数と削除可能数が違うことが見たい対象</text>
</svg>
```

この図の見方は単純だ。coverage の未到達数は 0 ではない。しかし、説明不能な dead class は 0 だった。ここが今回の中心である。

調査の結果、現時点で「明らかに dead」と断定できる class selector は見つからなかった。静的 render に出ない 9 class も、次のように説明できた。

- `btn-disabled` は pagination の端ページで server-render される
- `comment-new` は partial-submit / SSE が付ける runtime state である
- `markdown-preview*`、`markdown-tab*` は markdown editor JS が生成する
- `toast*` は `toast.js` が生成し、visual-diff 側は直接 `toast()` を起動して状態を撮っている

つまり dead code があるというより、fixture gap と runtime state の coverage が薄い場所がある、という方が正確だった。

## 調査で見つかった落とし穴

今回の調査では、解析方法そのものにも罠があった。

1つ目は Go template の class 属性だ。この repository の template には、属性値の中で quoted string を持つ template action が入る。

```gotemplate
<a class="tab {{if eq .Filter.Status "open"}}tab-active{{end}}" ...>
```

単純な regex で `class="..."` を取ると、`"open"` の quote を属性の終端と勘違いする。`eq` のような偽の class が出る。だから raw template だけを機械的に parse した結果は信用できない。dead code 判定には、storybook や実 app が render した HTML を優先する必要がある。raw template は動的 class family を人間が見つけるための入力に留める。

2つ目は coverage の単位だ。CDP の rule usage は selector 単位ではなく rule 単位である。たとえば `.btn-disabled, .btn[disabled] { ... }` のような grouped selector では、片側の selector だけが使われても rule 全体が used になる。grouped selector の片側だけが dead でも分からない。

3つ目は Playwright の CSS coverage だった。navigation ごとに同じ stylesheet URL の entry が複数返り、最後の entry だけが usage を持つように見える不安定さがあった。この repository では、byte coverage より raw CDP の rule usage tracking を使い、stylesheet text / offset で union する方が扱いやすい。

4つ目は custom property だ。selector coverage では custom property の生死は分からない。`--x: ...` の定義、`var(--x)` の参照、template/JS からの外部注入を別々に見る必要がある。`--label-color` と `--toast-lift` は CSS 内では未定義だが、外部から注入される入力変数なので未 defined reference ではない。

## どのような候補が浮かんだか

調査で浮かんだ候補は、大きく分けて4系統あった。

1つ目は dead code 検出ツールである。

| 候補 | 見えた利益 | 今回の評価 |
| --- | --- | --- |
| rendered HTML の静的 class 棚卸し | 速く、動的 class family を人間が分類できる | 第一歩として必須 |
| PurgeCSS | 実績があり、safelist もある | runtime 生成 class を消しやすい。raw Go template extractor も必要。継続導入はしない |
| UnCSS | jsdom 上で多少 JS を実行できる | 最終リリースが古く、interaction state は扱えない。この repository には向かない |
| Playwright CSS coverage | 実ブラウザで byte coverage が取れる | navigation / stylesheet instance の扱いが不安定。補助に留める |
| CDP rule usage tracking | rule offset と delta を union できる | 本命。ただし Chromium だけで、pseudo-state や環境 matrix は自分で駆動する |
| Project Wallace | coverage整形や selector/specificity の定量化ができる | 監査時の `npx` / 一時利用は有用 |
| stylelint | duplicate/specificity/logical property を機械化できる | 監査時だけ使う。repo には導入しない |
| visual-diff | 削除や並べ替えで見た目を壊したかを見られる | dead code 検出器ではないが、変更時の必須安全網 |

2つ目は構造改善である。中心は `@layer` と native nesting だった。`app.css` は component、状態、media query、fallback が末尾追記型で混ざり始めている。`@layer` で cascade の層を作り、native nesting で component の近くに hover/focus/reduced-motion/`@supports` を集めれば、削除より先に保守性を上げられる。

3つ目は個別の品質改善だった。logical/flow-relative property への移行、shadow/scrim/badge pill の semantic token 化、`prefers-color-scheme` fallback の整理、無スタイル class の扱い、`TestStaticCSS` の invariant 拡充などである。

4つ目は先送りした候補だった。ファイル分割、bundler、minify である。gzip 後 14.2KB、immutable cache 済みという条件では、これらの性能上の利益は小さい。複数 `<link>` の出し分けや `@import` waterfall の方が害になりやすい。今は単一ファイル内で構造を作る方がよい。

## 何を決めたか。他の選択肢は何だったか

ここでは、調査で浮かんだ選択肢をそのまま TODO にせず、ユーザーの価値判断が必要なものをインタビューで決めた。最終的な決定は [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/decisions.md) に記録した。

| 論点 | 決定 | 残っていた他の選択肢 |
| --- | --- | --- |
| browser support policy | Baseline newly available の機能は採用しない | newly available も enhancement-only なら使う。機能ごとに判断する |
| `@scope` | 今は使わない。他の CSS 改善完了後に採用可否を再調査する | enhancement-only で小さく spike する。本導入まで待たずに実験だけする |
| CSS audit tooling | script/CI は常設しない。監査時の一時 script / `npx` を使う | read-only script を `tools/` に置く。CI や定期チェックに載せる |
| stylelint | repo には導入せず、監査時だけ `npx` で使う | 少数ルールの config を repo に置く。`TestStaticCSS` だけに寄せる |
| CSS を持たない class | behavior hook は `data-*`、semantic state は class に残す | 無スタイル class を全部残す。使われていない class を先に sweep する |
| ファイル分割・bundler・minify | 今は入れない | tokens/components/markdown/pulls-diff などへ分割する。page-specific asset を作る |

browser support policy では、インタビューの途中で一度「Baseline newly available も enhancement-only なら採用する」が選ばれた。しかし直後に撤回され、「newly は使うのをやめる」となった。最終的には、widely available 済みの `@layer`、native nesting、`light-dark()` は使ってよいが、newly available の `@scope` は spike も含めて今は使わない、になった。

この決定は重要だ。`@scope` は donut scope や scope proximity を持ち、nested theme や `.markdown-body` の typography では魅力的だ。しかし 2026-12 時点では Baseline newly available であり、widely available ではない。しかも component の core style を `@scope` だけに書くと、未対応 browser では装飾ではなく layout が落ちる。今回はそのリスクを取らないことにした。

audit tooling も常設しないことにした。理由は、手法を repo に残したい一方で、coverage を dead code 判定へ誤用する圧力を避けたいからだ。raw JSON や生成物はコミットしない。手順は `css-improvement.md` を正とし、見通しを良くする必要が出たら「頻繁には呼ばない」修飾付きの skill/docs に切り出す、という形にした。

class の役割も決めた。CSS がない class は、全部消せばよいものではない。`diff-ctx` のような semantic state は CSS がなくても意味がある。一方、JS/test/partial target が使う behavior hook は class ではなく `data-*` に寄せる。どちらでもない命名残りだけ markup から消す。

## 書き方とロードマップの具体例

「CSS の書き方がどう変わるのか」と「どの順で進めるのか」は長くなるので、bundle の後続 member に分けた。

- [書き方の一例: `.label-badge` はどう変わるか](01-css-writing-example.md) では、現行の `.label-badge` 周辺を抜粋し、`@layer` + native nesting へ寄せたときの形を示す。ここで重要なのは logical property を機械変換することではなく、component の base/state/fallback を近くに集めることだ。
- [採用したロードマップ](02-roadmap.md) では、fixture gap の解消から `@scope` 再調査までの順序を示す。`@layer` 導入と nesting 移行は別 PR、dead code 削除と logical property 変換も別 PR にする。

## 未来のエージェントへ: 実装するときに注意してほしいこと

この章が一番大事だ。調査結果を使って実装する未来のエージェントは、次を守ってほしい。

### coverage を根拠に消さない

coverage は「発火しなかった」ことしか示さない。`@supports not` fallback は現行 Chrome では発火しないが、それは削除の理由ではない。hover/focus/user-invalid、dark mode、narrow viewport、reduced motion、JS failure state、closed `<details>` を駆動していない coverage は、fixture gap を示すだけである。

削除前には、rendered HTML の静的在庫、動的 class family の safelist、CDP rule usage の union、visual-diff をそろえる。どれか1つで判断しない。

### raw template を naive regex で parse しない

Go template の class 属性には nested quote を含む action が入る。raw template の regex抽出は偽の class を出す。class の静的入力は storybook / 実 app が render した HTML を優先する。raw template は `badge-file-{{.StatusLetter}}` や `diff-{{.Kind}}` のような動的 family を人間が見つけるために使う。

### dynamic class family を safelist なしで消さない

少なくとも次の family がある。

- `badge-{{status}}` は `badge-open` / `badge-closed` / `badge-merged`
- `badge-file-{{.StatusLetter}}` は `badge-file-M/A/D/R`
- `diff-{{.Kind}}` は `diff-meta/hunk/ctx/add/del`
- `markdown-alert-*` は goldmark-alert が生成する
- `comment-new`、`markdown-preview*`、`toast*` は JS runtime state である
- `[data-copied]`、`[data-failed]`、`[aria-selected]`、`[hidden]` は class grep では見えない attribute state である

これらを safelist に入れない削除ツールは危険だ。

### 構造変更・削除・logical property変換を混ぜない

`@layer` 導入、native nesting への再編、dead code 削除、logical property 変換は別 PR にする。どれも visual-diff で確認する必要があるが、混ぜると差分の原因が分からなくなる。

特に `@layer` では、unlayered style は layered style より優先される。一部だけ layer 化すると cascade が読みにくい。見た目を変えない移行でも、全 rule を layer に入れるか、層ごとに完全に移行する必要がある。

### 今回の決定を勝手に緩めない

- Baseline newly available の機能は使わない
- `@scope` は他の CSS 改善が終わるまで使わない
- CSS audit script、CI、stylelint config は常設しない
- raw JSON や生成物だけのファイルはコミットしない
- behavior hook と semantic state を同じ class として扱わない

これらは調査中の暫定案ではなく、決定として [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/decisions.md) に入った。変更するなら、決定を変える議論として扱う必要がある。

### 無スタイル class の整理は CSS 削除と別にする

CSS に selector がない class を見つけても、それは CSS dead code ではない。`diff-ctx` のような semantic state、JS/test/partial target の behavior hook、外部生成物の class、単なる命名残りは別物である。behavior hook を `data-*` に寄せる作業は markup/JS を触るので、CSS dead code 削除とは別 PR にする。

### fixture gap を先に埋める

現状の storybook には workspace 管理画面と auth form の story がない。pagination の端ページや markdown editor の JS生成状態も coverage 上の盲点になりやすい。ここを埋めないと、実在する状態を dead code と誤認する。最初の実装タスクは fixture gap の解消でよい。

## 変更後の動作確認はどう行うべきか

CSS 本体を変えたときの確認は、1つのテストに寄せない。役割ごとに分ける。

### 1. 変更前に baseline を作る

`tools/visual-diff.sh update` で baseline を撮る。これは変更後に差分を取るための基準であり、変更後に撮ってはいけない。storybook の fixture が増えた場合は、先に fixture を入れて baseline を育てる。

### 2. 静的な確認を行う

`go test ./...` を通す。CSSだけの変更でも `TestStaticCSS` が px font-size、root font-size、`content-visibility` の placeholder などの invariant を見る。コミット前には `go vet ./...` と gofmt 確認もこの repository の既定である。

### 3. visual-diff で見た目を確認する

`tools/visual-diff.sh check` を使う。storybook の全 story を撮り、baseline と pixel 差分を比較する。light/dark 両方を見る。`@layer` や nesting のように見た目不変を目的とする変更では、ここが主たる証拠になる。

ただし visual-diff も万能ではない。fixture にない状態は写らない。だから fixture gap を先に埋める必要がある。

### 4. JS runtime state は実アプリ側で確認する

storybook は静的な見た目の確認が中心だ。toast、markdown editor、partial-submit、SSE で付く `comment-new`、copy feedback、dialog の開閉など、JS が絡むものは実アプリで確認する。この repository では `verify-ui` の考え方に従い、使い捨て dev-server + playwright-cli を使う。

### 5. coverage は監査として使う

削除候補を調べるときは CDP rule usage tracking を使う。少なくとも次の matrix を意識する。

- light / dark
- desktop / narrow viewport
- reduced motion / no-preference
- hover/focus/user-invalid
- details open/closed
- copy success/failure、toast、dialog open
- pagination の端ページ
- markdown editor の JS 生成状態

coverage が 0 にならないこと自体は失敗ではない。fallback や未対応環境向けの rule は、到達しないことが正しい場合がある。重要なのは「到達しなかった理由を説明できるか」である。

### 6. PR では差分の種類を小さく保つ

レビューと検証を簡単にするため、1 PR では1種類の変更にする。`@layer` 導入なら selector/declaration をほぼ変えない。nesting なら状態を近くへ移すだけにする。dead code 削除なら確実なものだけ消す。logical property は component 単位に絞る。混ぜると、visual-diff の差分が出たときに原因を追えない。

## 結論

今回の調査で、大量に消せる CSS が見つかったわけではなかった。むしろ、明らかに dead と言える class selector は見つからなかった。それでも調査には意味があった。消せない理由が分かり、fixture gap が見え、将来の削除を安全にする手順が決まったからだ。

最終的な方針はかなり保守的になった。まず fixture gap を埋め、ad-hoc に dead code audit を行い、`@layer` と native nesting で component 境界を作る。logical property と token はその後で整理する。`@scope` は使わず、全部終わった後に再調査する。audit script や stylelint は repo に常設しない。

これは「新しい道具を入れない」判断でもある。しかし消极的な意味ではない。coverage を削除の証明にしない、生成物をコミットしない、決定を docs に残す、visual-diff を安全網にする、という運用の方を強くした。CSS の改善は、削除量ではなく、次に触る人が迷わない形で測るべきだと思う。

## 確認したもの

- 対象 repository: [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample)
- 調査 PR: [PR #172](https://github.com/podhmo/go-classic-mpa-sample/pull/172)。2026-12-12 に merge 済み
- 調査メモ: [docs/sketch/ja/css-improvement.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/sketch/ja/css-improvement.md)
- TODO: [TODO.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/TODO.md)
- open questions: [docs/ja/open-questions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/open-questions.md)
- 決定: [docs/ja/decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/decisions.md)
- 図: `tools/svg-gen/examples/fig-css-coverage-not-dead.mbtx` から生成し、`check.mbtx` で 0 failure / 0 warning
- この記事自体は CSS 実装の完了報告ではなく、調査と意思決定の記録である
