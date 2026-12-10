# PR158: Laravel Go 導入は何を変えたか

[podhmo/go-classic-mpa-sample#158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) は Laravel Go 導入 PR だが、数行の spike ではない。`go.laravel.com` を front controller として入れ、browser surface を実際に移しながら、既存の classic app を fallback として生かす strangler migration だった。成果物は [`internal/laravelapp`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796391234-laravel-go-experiment/internal/laravelapp) に集まっていた。

## laravel.New を既存サーバへ埋め込む

Laravel Go の upstream skeleton では `main.go` が `laravel.Run(bootstrap.Options())` を呼ぶ。ただし framework 自体は `laravel.New(options)` で `http.Handler` を返せる。ここが既存アプリにとって重要で、`cmd/zatudan` の flag parsing、SQLite open、git repo resolve、SSE watcher、`http.Server` lifecycle を捨てずに済んだ。

#158 の [`internal/laravelapp/app.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796391234-laravel-go-experiment/internal/laravelapp/app.go) は Laravel app を作り、route table を持ち、移行済み route を Laravel handler へ、残りを legacy handler へ流した。fallback は最初 `route.Fallback(web.WrapHandler(legacy))` 的な形では成立しなかった。Laravel handler 前の input parsing が legacy API の malformed JSON error contract を変えてしまうため、最終的には standard handler として扱われる `route.Handle("/{fallback...}", legacy)` が必要になった。

さらに strangler 期間は middleware をそのまま共有できない。fallback に Laravel session/CSRF を通すと、静的ファイルへ session cookie が付いたり、token を知らない legacy POST が Laravel CSRF で拒否されたりする。そこで fallback route では `EncryptCookies` / `StartSession` / `ValidateCSRFToken` を外し、workspace-less compatibility redirect でも body を読まない standard handler 経路を使った。Laravel kernel が trailing slash を正規化する一方、legacy mux は trailing slash を別 path として 404 にするため、外側に `PreserveLegacyTrailingSlash` を挟んだ。

ここだけ読むと面倒な adapter だが、これは framework を入れたときの現実的な接合部である。Laravel 側の route semantics だけを見て移行すると、既存の status code、body parsing、cookie、static file、trailing slash の細部がすぐ崩れる。

## 何が Laravel route になったか

#158 の route coverage は広い。workspaces、labels、login/register/logout、issues、discussions、markdown preview、pulls、workspace-less compatibility redirect、root `/` と `/locale` が Laravel route になった。pulls は特に大きく、metadata shell、detail/live/moderation、files/comment creation、git mutation、legacy cleanup まで slice を分けて移行している。

移行中は renderer が混在する。例えば issue list だけ先に Laravel へ移ると、issue create/edit/detail は legacy fallback に残る。create 成功後は Laravel route から legacy detail へ戻る。これは halfway な状態だが、strangler migration では halfway を明示的に保つのが目的である。全ページが同じ実装世代になる必要はなく、URL contract と browser behavior が保てればよい。

最終的には legacy browser pulls implementation が削除され、browser `/pulls` ownership は Laravel 側だけになった。ただし JSON API、CLI、static assets、`internal/store` はまだ legacy ownership のままだった。#158 は browser surface の移植であって、application 全体の再所有化ではなかった。

## handler の形は変わったが、まだ Laravel らしくはない

#158 の issue handler は [`internal/laravelapp/issues.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796391234-laravel-go-experiment/internal/laravelapp/issues.go) のような形だった。`Issues` struct が store と hub を持ち、`Index`、`Create`、`Store` だけでなく `UpdateStatus`、`StoreComment`、`HideComment`、`DetailEvents` のような custom method まで持つ。

Laravel handler signature にはなった。

```go
func (h *Issues) StoreComment(r *lweb.Request) *lweb.Response
```

input も typed validation になった。

```go
form := issueCommentInput{lang: localeStateFrom(r.Context()).Lang}
if err := r.ValidateInto(&form); err != nil {
    // validation error path
}
```

response も `lweb.View(...)`、`lweb.Redirect(...)`、`lweb.Abort(...)`、`lweb.StreamEvents(...)` に変わった。ここは確かに Laravel Go 導入である。

一方で upstream [writing-laravel-go-apps skill](https://github.com/laravel/go/blob/0.x/.agents/skills/writing-laravel-go-apps/SKILL.md) が言う「resource package に薄い package-level CRUD function、custom verb は sub-resource、multi-step operation は actions、shared dependency は services.From」という形ではない。#158 の形はあくまで strangler migration に都合のよい monolith で、`internal/laravelapp` に routing、handler structs、validation、rendering、SSE、git orchestration、compatibility adapter が同居していた。

これが #166 の必要性になる。#158 は Laravel Go を使っているが、laravel-go らしいアプリケーション構成ではない。

## form validation の contract が変わった

元の手書き validation は、失敗時に handler が同じ form を 422 で再描画する場面が多かった。Laravel では typed input + `validation.For` + redirect-back + flashed errors/old input が標準である。#158 は両方を共存させた。

no-JS では Laravel 標準に寄せる。validation error は redirect-back、error と old input は session flash 経由で復元される。成功時は従来どおり 303 PRG。

`X-Partial` では fragment contract を維持する。validation error は 422 の form fragment、成功時は updated fragment か `data-partial-redirect` を持つ小さな fragmentを返す。ここで framework の flash だけを使うと、partial fragment のあと次の full-page GET に rejected input が一度残る問題があった。そのため partial render では必要 field だけを `Session.Now("_old_input", ...)` に入れる current-request-only workaround を使った。public API として露出していない内部 key への依存で、framework friction として記録されている。

repeated checkbox の wire format も変わった。legacy は `label_id` の repeated key を読んでいたが、Laravel input tree では `label_id[]` が配列へ入る。template の `checked` helper は base field 名を見る。正整数以外を黙って無視する legacy semantics は残しつつ、wire format は Laravel流に変わった。

CSRF も変わる。Laravel route の mutation form は `{{csrfField}}` を持ち、v0.3.0 では mismatch が 403 + `X-CSRF-Error: token-mismatch` になる。一方、logout や preview のような stateless/cross-origin-only endpoint は Laravel session CSRF から外し、stdlib の cross-origin check を使う。全 endpoint を一律に Laravel session CSRF へ入れなかったのは、legacy layout との共存と markdown preview の stateless contract を保つためだった。

## view は html/template を残しつつ Laravel view へ移った

Laravel Go の default は Inertia + React だが、server-rendered views は公式にサポートされている。#158 は Inertia へ行かず、[`internal/laravelapp/resources/views`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796391234-laravel-go-experiment/internal/laravelapp/resources/views) に Go `html/template` ベースの view を作った。

ここで重要なのは、テンプレート資産を捨てなかったことだ。layout、message catalog、markdown renderer、static asset versioning、pager、partial fragment、CSP 上 inline script を増やさない方針は残っている。変わったのは view の組み立て方で、`{{block "content" .}}`、`{{csrfField}}`、`{{old "title" .Input.Title}}`、`{{error "title"}}`、`View(...).Fragment("...")` という Laravel view 側の contract が入った。

fragment も重要だった。Laravel の named block fragment は、既存の `X-Partial` / fragment endpoint と相性がよい。full page と fragment が同じ template block を共有できるため、fragment 用 template の二重管理を減らせる。ただし view closure が別 view の `{{define}}` を借用しないという落とし穴もあり、pull/issue で共有する comment actions は独立 view file へ分ける必要があった。

## SSE は invalidation hint のまま

live update は SSE payload に HTML を入れない方針を維持した。stream が送るのは `kind/target` 程度の invalidation hint で、client は fragment endpoint を再取得し、server-rendered HTML で DOM を更新する。

つまり Laravel 化で「サーバが data を返し client が描画する」方向へは行っていない。`web.StreamEvents` や `web.EventStream` に実装を移しただけで、情報の流れは変わっていない。ここが classic MPA を保つという固定軸である。

## persistence/auth はまだ legacy だった

#158 の終了時点では、Laravel ORM/model を使わない判断が明示されていた。理由は単に timestamp conversion が面倒だからではない。

- 既存 schema は Unix seconds INTEGER を使い、Laravel model の `time.Time` は SQLite datetime text を期待する
- mutation と `changes` hint の atomic transaction があり、別 pool の partial migration では成立しない
- optimistic concurrency、moderation、merge reservation、label join、search query は simple CRUD ではない
- users/sessions/password hash も legacy ownership なので、一部 table だけ model 化しても ownership が増えるだけだった

そのため #158 では `internal/store` が system of record に残り、login session も legacy store/cookie が正だった。Laravel session は CSRF/flash 用で、memory driver を使い、login state とは分かれていた。

この判断は当時は合理的だった。browser surface を移す実験の中で、persistence 全体まで同時に揺らすと検証不能になる。ただし「Laravel Go を導入した」状態と「Laravel Go らしいアプリケーションになった」状態の差は、主にここに残った。

次: [PR166: どこが「laravel-go らしい」構成になったか](#03-pr166-layoutmd)
