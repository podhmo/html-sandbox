# zatudanでは何が変わったか

## 数字の流れ

最初の scan は production 385 件、test 込み 438 件だった。第一回の小さい package を終えた時点で残りは production 335 件で、内訳は `api=84`、`web=195`、`cli=56` だった。

第二回で大きかったのは registration の移動である。API では route table を feature file に移しただけで boundary が 84 から 31 まで減った。Web でも route registration を移しただけで 195 から 107 まで減った。残りは helper の個別移動や shared seam の明示で 0 になった。

第三回の story build では 15 件の boundary が見つかった。通常 build では 0 件でも、`//go:build story` の configuration では story fixture が production feature の内部へ踏み込んでいた。

## 第一回: 小さい package で共有基盤の形を学んだ

第一回は `export/store/gitrepo/client` だった。ここでは大きな設計変更より、file 名と symbol 名の修正が効いた。

- `export` では markdown 表現 helper を `format.go` に集め、`writeMarkdownBody` / `markdownOneLine` / `markdownAuthor` / `markdownRFC3339` / `markdownModerationSuffix` に揃えた
- `store` では SQL row scan、unique violation、affected row check を `sql.go` に、transaction commit を `tx.go` に分けた
- `gitrepo` では git 実行を `run.go`、ref/path validation を `validate.go`、merge-tree parsing を `merge_tree.go` に分けた
- `client` では wire DTO 変換を `dto.go` に分けた

ここで得たパターンは「shared infrastructure file を作る」ことだった。file 全体が共有基盤なら file-level `//declscope:shared` が読みやすい。逆に feature file に同じ注釈を付けると、private に残したい handler まで shared に広がる。

## 第二回: registration の集中が主犯だった

API の `api.go` は、当初は Store contract、handler state、auth、JSON response、routing、DTO、error mapping が混ざっていた。Web の `web.go` も、static assets、Store contract、routing、security header、rendering、request helper が混ざっていた。CLI の `cli.go` も command dispatch、backend selection、output、input parsing が近かった。

ここで効いたのは、helper を1つずつ移す前に registration の方向を変えたことである。

| layer | before | after |
| --- | --- | --- |
| API | `api.go` が全 handler method を path に直接結び付ける | feature file が `routeTable` を返し、`api.go` は assemble する |
| Web | `web.go` が全 handler method を直接参照する | feature file が `registerXxxRoutes(mux)` を持つ |
| CLI | `cli.go` 周辺が command 実装と runtime を強く共有する | feature file は command entrypoint だけを shared にし、runtime/output/help を分ける |

同じ「registration を feature 側へ寄せる」でも、形は1つではなかった。API は methodless path の table が合った。Web は Go 1.22 の method-scoped pattern や conditional pull route があるので `registerXxxRoutes(mux)` が合った。CLI には HTTP route がないので command entrypoint だった。

この違いは重要である。declscope は route table にしろと言っていない。feature が自分の registration を所有しろ、という方向だけを示した。表現形式は layer ごとに選ぶ必要があった。

## 第二回でできた所有者

`api` では `transport.go` が bearer auth、actor、method dispatch、JSON/error response、path/query helper を持つ。`dto.go` が wire DTO、`moderation.go` が moderation wire shape を持つ。`api.go` は Store contract と `New` に近い composition root になった。

`cli` では `runtime.go` が backend flags、local/remote backend selection、leaf parsing、positional input、label resolution を持つ。`output.go` が JSON field selection、template rendering、view conversion、terminal color を持つ。`help.go` が leaf help prose を持つ。

`web` では `transport.go` が security headers、form parsing、PRG redirect、error response、ID parsing を持つ。`render.go` が embedded templates、template funcs、typed renderer、fragment rendering を持つ。`scope.go` が workspace scoping、`pager.go` が pagination を持つ。

一方で page model は central file に集めなかった。`issueFormPage` や `pullFilesPage` は renderer が消費する型だが、その field は画面を持つ feature の言葉である。中央へ寄せると画面構造の変更が feature から離れすぎる。そこで type だけを feature file 内で shared にした。

## 第三回: exported に隠れていた surface を狭めた

`declscope shrink ./...` の最初の出力は 28 件だった。ここで automatic fix は使えなかった。nested module `example.com/test` の build list が読めず、すべての report が no fix 付きだったためである。最終的な rename は手動で行い、test と boundary で確認した。

実際に unexport したものは次の通り。

- CLI の `Backend` / `TokenStore` を `backend` / `tokenStore` にした
- `Options` の stdout/stderr/stdin/env/browser/store factory seam と exit code を unexport した。外部から必要な入力は `Args` だけだった
- Web の `Renderer` / constructor / `WithClock` を unexport した
- gitrepo の `ErrBadPath` / `ErrNotMergeable` / `ErrUnsupported` / `ErrUnrelated` を unexport し、sentinel error を `errors.go` に集めた
- store の body/label length limit を unexport した

`shrink` は1回で終わらなかった。最初は `Options` の field や `Renderer` などが見え、それらを狭めると今度は `Backend` / `TokenStore` が見えた。exported field の型として表面に出ていた contract が、field を狭めたあとに初めて overexported として判定されたのである。

残したものもある。

- `prViewBundle` の exported field は `encoding/json` と `text/template` が reflection で読む
- `storetest.IssueFixture.FiltersIgnored` は story contract test が宣言する fake capability である
- `Story*` 関数群は `cmd/storybook` が minigo interpreter 経由で動的発掘する

これらは unexport すると動作が壊れる。したがって、理由つきの `//declscope:ignore overexported` にした。ここでの ignore は boundary の見逃しではなく、静的解析では見えない実行経路の注記である。

## story build で変わったこと

declscope v0.26.0 の `-tags` は deprecated で no effect だった。しかし `GOFLAGS=-tags=story` では story configuration を解析できた。これが今回の小さい発見だった。

story build の 15 件は、次のように整理した。

- form error type と pull diff view の nested type を page model の一部として shared にした
- `annotateDiffLines` を story fixture からも使う presentation helper として shared にした
- `markdown_linkify_story.go` の no-op implementation に通常 implementation と同じ shared を付けた
- `renderError` の private override を外した
- `withClock` を storybook app mount から使う shared option にした
- `contract_story_test.go` を `story_pages_test.go` に rename した

最後の rename がいちばん declscope らしい。`storyNow` や `newStoryStore` に shared を付ける代わりに、story fixture を test する file を story fixture の namespace へ移した。注釈を増やすより file の位置を直した方が自然だった。

## 最終状態

`make check-declscope` は次の4本を実行する。

```sh
go run github.com/mpyw/declscope/cmd/declscope@v0.26.0 shrink ./...
GOFLAGS=-tags=story go run github.com/mpyw/declscope/cmd/declscope@v0.26.0 shrink ./...
go run github.com/mpyw/declscope/cmd/declscope@v0.26.0 ./...
GOFLAGS=-tags=story go run github.com/mpyw/declscope/cmd/declscope@v0.26.0 ./...
```

あわせて `go test ./...`、`go vet ./...`、`go vet -tags story ./...`、`make test-storybook`、gofmt を確認した。詳細な経緯は [PR #192](https://github.com/podhmo/go-classic-mpa-sample/pull/192) の `docs/sketch/ja/declscope-rearchitecture.md`、実装差分は [PR #193](https://github.com/podhmo/go-classic-mpa-sample/pull/193) にある。
