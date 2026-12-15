# 追記: namespace はファイル名ではなく論理単位だった

2026-12-15 に declscope の記事と v0.26.0 同梱 skill を読み直し、zatudan 側の判断を見直した。対応する実装は [PR #213](https://github.com/podhmo/go-classic-mpa-sample/pull/213)。執筆時点では open であり、この文章はその時点の解釈と diff をもとにしている。

結論から書くと、前回までの boundary/shrink 中心の運用は正しかった。一方で `qualify` を却下した理由は、作者の意図を一部取り違えていた。そして、その取り違えは file name と namespace の関係にも出ていた。

## 何を取り違えていたか

前回は `qualify` を「`Store` や handler method に機械的な prefix を要求するルール」と見なしていた。これは正確ではない。

作者の説明では、型と同じ namespace にあるメソッドは対象外である。型と別 namespace に書かれた外部メソッドだけが対象になる。また `qualify` の診断は rename 命令ではない。宣言名、file 名、namespace が同じ関心範囲を指しているかを問う。答えは rename とは限らず、file move、file rename、`//declscope:namespace`、`//declscope:core`、vocabulary のどれでもよい。

この違いは大きい。`qualify` は機械的な命名警察ではなく、配置の一貫性を測る lint だった。

## 複数形 file name と単数形 domain word

zatudan の file は `issues.go`、`discussions.go`、`pulls.go` のように複数形が多い。既定では namespace も `issues`、`discussions`、`pulls` になる。ところが識別子は `Issue`、`Discussion`、`PullRequest` のように単数形を使う。

このとき `issue` は `issues` を運んでいない。単数形と複数形は人間には同じ概念でも、declscope の語彙としては別である。前回の構成は「file 名とシンボル名の対応」を意識していたつもりだったが、declscope が見る namespace の単位ではずれていた。

[PR #213](https://github.com/podhmo/go-classic-mpa-sample/pull/213) では、file を大量 rename する代わりに、production file と対応する `*_test.go` の両方へ `//declscope:namespace issue` / `pull` / `discussion` のような論理名を書いた。`events.go` は `event`、`changes.go` は `change` とした。

これは file 名否定ではない。`issues.go` は issue 群を扱う file として読みやすい。一方、namespace は識別子が名乗る論理単位なので `issue` にする、という分離である。

## core は逃げ道ではなく中心 contract の名前だった

もう1つのずれは `core` だった。`api.go` / `web.go` / `cli.go` / `client.go` / `store.go` は package の中心 contract を持つ。これらの名前が file 名の namespace を運ぶ必要は本来ない。`store.Store` に `storeStore` のような語を要求しても意味がない。

そのため中心 file は `//declscope:core` にした。特に分かりやすかったのは `internal/gitrepo` である。`gitrepo.go` の `Repo`、その操作を持つ `ops.go`、sentinel error を持つ `errors.go` は、1つの package 主題を3ファイルに分けたものだった。3つとも core にすると、次の変化が起きた。

- `Repo.pairCache` の `//declscope:shared` は不要になった。cache file ではなく同じ core の `ops.go` から触るためである
- pin race test のための `//declscope:ignore boundary` も不要になった。core subject の test file は core に join する
- `errors.go` の file-level shared は広すぎると分かった。実際に `validate` / `merge` から使われる 3 変数だけを個別 shared に narrow した

ここがいちばん declscope らしい。core にすると boundary が緩むだけではない。逆に、本当に必要な shared と、namespace を間違えていたせいで必要に見えた shared が分かれる。

## format.go は format ではなかった

小さい例だが、`internal/export/format.go` も分かりやすい。ここにあるのは汎用 format helper ではなく、markdown export の表現 helper だった。`markdown.go` から分割しただけなので、namespace も `markdown` に束ねた。

これは `qualify` の重要な使い方である。`markdownAuthor` が `format` namespace を運んでいないから rename するのではない。file が名乗る概念と実際の概念が違うなら、file か namespace を直す。

## qualify を測ると何が見えたか

throwaway config で `rules.naming.qualify: ondemand` と `rules.naming.exported: true` を測定した。変更前は 998 件、namespace/core の修正後は 539 件だった。

この 539 件は、すぐに消すべき bug 数ではない。残っている設計論点の数に近い。主なものは次である。

- `pull` namespace に対する `PR` 略称。`pull: [pr]` のような vocabulary が自然かどうか
- `moderation` namespace に対する `HideReason*`。`hide` を vocabulary にするか、file split するか
- `transport` / `output` / `runtime` のような大きな shared infrastructure file。package-wide utility として core にするほど中心なのか、もっと小さい概念 file に分けるべきか
- `account` に user/session/API token が混在している点
- `comment` に thread/reply が混在している点

この一覧は重要である。`qualify` は「全部 rename しろ」と言っていない。命名の背後にある file の大きさ、subconcept の扱い、domain abbreviation の扱いを決めろと言っている。

## 定期 maintenance はどこまで自動化できるか

`boundary`、`shrink`、`surplus`、`unused` は定期自動化できる。zatudan では `make check-declscope` が通常/story 両 configuration でこれらを見る。ここは CI や定期実行に向く。

一方、`qualify` と namespace/core の判断は自動化できない。正確には、測定は自動化できるが、修正を自動化してはいけない。`survey` と `inspect` は数と場所を教えるが、答えは vocabulary、core、file split、rename、namespace のどれかを人間または agent が選ぶ必要がある。

そのため zatudan 側には `go-structure-maintenance` skill を足した。場所は [.agents/skills/go-structure-maintenance](https://github.com/podhmo/go-classic-mpa-sample/tree/main/.agents/skills/go-structure-maintenance) で、導入中は [PR #213](https://github.com/podhmo/go-classic-mpa-sample/pull/213) に含まれている。内容は declscope の使い方というより、定期 maintenance の手順である。

- `make check-declscope` をまず通す
- `qualify` は throwaway config で測定し、`.declscope.yaml` を勝手に足さない
- namespace、core、file split、shared narrowing、vocabulary、rename の順で判断する
- raw output は残さず、判断だけを decisions や PR に残す

つまり「定期的に declscope の directive を自動付与する」ことはできない。できるのは、定期測定と、同じ基準での再判断である。directive は判断結果の記録なので、判断を伴わない自動付与は目的と逆になる。

## 前回の結論をどう修正するか

前回の結論「declscope は正解の構造ではなく所有権の写像」は変わらない。ただし、file 名から決まる namespace は所有権の写像そのものではなく、初期値だった。実際の所有権は file 名、識別子、型の配置、test の対象、core contract の関係から推測して、必要なら `//declscope:namespace` や `//declscope:core` で明示する。

`//declscope:shared` だけが判断記録ではなかった。namespace と core も判断記録である。そして `qualify` は、その判断記録が足りない場所を教える。今回の修正は、declscope を boundary linter としてだけ使う段階から、命名と論理単位まで含めた structure maintenance へ進む入口だった。
