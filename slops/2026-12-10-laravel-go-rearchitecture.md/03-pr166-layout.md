# PR166: どこが「laravel-go らしい」構成になったか

[podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) は、#158 を「導入済みの第一段階」とみなし、upstream skeleton に近い形へ production application を再配置する PR だった。計画の冒頭で固定軸が明示されている。classic SSR MPA、no-JS PRG、`X-Partial` fragment、SSE invalidation、modern browser features は変えない。Inertia/React 化は目的ではない。

つまり「Laravel らしさ」とはここでは frontend framework の選択ではなく、Go application code の ownership と配置のことである。

## upstream skeleton が示す形

upstream [laravel/go](https://github.com/laravel/go) は framework 本体ではなく application skeleton である。主な配置は次の形。

```text
bootstrap/app.go       application options と wiring
routes/web.go          route table
handlers/<resource>/   resource ごとの薄い handler
models/                database model
services/services.go   shared application services
database/migrations/   forward-only migration
database/seeders/      reference data
database/factories/    test/future fixture
resources/views/       server-rendered views
tests/feature/         HTTP feature tests
```

[writing-laravel-go-apps skill](https://github.com/laravel/go/blob/0.x/.agents/skills/writing-laravel-go-apps/SKILL.md) はさらに細かい。handler は `Index/Create/Store/Show/Edit/Update/Destroy` を基本にする。`Publish` や `Archive` のような custom verb を parent resource に足さず、`publishedposts` や `projectarchives` のような flat sub-resource package に分ける。handler は薄く、multi-step domain operation は `actions/` の plain function に出す。共有依存は `services.From(ctx)` から引く。repository interface や manager wrapper を乱造しない。

#158 末の `internal/laravelapp` は、このほぼ全部に反していた。内部 monolith、constructor injection、struct method、custom verb、route table と application wiring の同居、views の internal 配置、巨大な `httptest` 中心テスト。動くが skeleton らしくない状態だった。

## internal/laravelapp の解体

#166 では production application code が root へ出た。最終的な inventory は PR166 の [README](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/README.md) にも反映されている。

```text
bootstrap/         Laravel application composition
routes/            canonical web and /api/v1 route registration
handlers/          production browser handlers grouped by resource
actions/           production writes and cross-step orchestration
models/            production database records and relationships
services/          thin application service wiring
support/           query loaders, validation, rendering, auth/password and UI helpers
database/          migrations, seeders, factories, demo corpus, legacy schema baseline
resources/views/   production html/template pages and fragments
resources/static/  app.css + one-purpose ES modules
export/            markdown export
gitrepo/           git operations for pull requests
liveupdates/       SSE invalidation hint contract + hub
internal/store/    frozen classic comparison implementation
internal/web/      frozen classic HTML implementation
internal/api/      frozen /api/v1 machine compatibility handler
internal/laravelapi/ production-backed adapters behind that machine API
tests/feature/     browser feature tests
```

重要なのは `internal/` が消えたわけではないことだ。`internal/store` と `internal/web` は frozen classic comparison corpus として残る。ただし production の正ではなくなった。upstream に合わせる対象は production application code であって、比較用 legacy を物理削除することではない。

## routes/web.go が route table だけを持つ

#158 では `internal/laravelapp/app.go` が route table、依存注入、middleware、error rendering をまとめて持っていた。#166 では [`routes/web.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/routes/web.go) が route registration を持ち、[`bootstrap/app.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/bootstrap/app.go) が application options/database/session/service wiring を持つ。

route table 自体も Laravel らしく整理された。最初は `/w/{workspace}` の repetition が多数あったが、最終的には nested prefix と name prefix に寄せられている。

```go
scoped := route.Prefix("/w/{workspace}").Where("id", routing.Number)
issueRoutes := scoped.Prefix("/issues").Name("issues.")
i18n.Localized(issueRoutes.Get("/", issues.Index)).Name("index")
i18n.Localized(issueRoutes.Get("/new", issues.Create)).Name("create")
i18n.Localized(issueRoutes.Post("/", issues.Store)).Name("store")
i18n.Localized(issueRoutes.Get("/{id}", issues.Show)).Name("show")
```

pulls も `route.Prefix("/pulls").Name("pulls.")` に集約され、workspace-scoped resources も `issueRoutes` / `discussionRoutes` / `labelRoutes` に分かれた。これは可読性だけでなく、route model binding や numeric constraint を resource 単位で考えやすくする。

## handler は resource package になり、custom verb は sub-resource へ逃げた

最も分かりやすい変化が [`handlers`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796783595-laravel-go-rearchitecture/handlers) の形である。#158 の `Issues` struct には status/comment/hide の custom method があった。#166 では package が分かれる。

```text
handlers/issues/             core CRUD/detail/fragments/events
handlers/issuestatus/        status mutation
handlers/issuecomments/      comment create/edit/update/delete
handlers/issuecommenthides/  hide/unhide
handlers/discussions/        core CRUD/detail
handlers/discussionposts/    thread/reply creation
handlers/discussionthreads/  thread edit/delete
handlers/discussionreplies/  reply edit/delete
handlers/discussionanswers/  answer mark
handlers/pulls/              core CRUD/detail/fragments/events
handlers/pullfiles/          files page
handlers/pullcomments/       comment lifecycle
handlers/pullmerges/         merge confirmation/execution
handlers/pullstatus/         close/reopen
handlers/pullpinrepairs/     pin repair
```

hide/unhide は HTTP method が同じ POST でも resource としては visibility の `Store` / `Destroy` と見なす。merge confirmation は merge resource の `Create`、実行は `Store`。この読み替えが upstream の sub-resource 方針である。

ここで注目したいのは、分割が mechanical な file split ではないことだ。例えば issue comment create は validation error の partial response が detail page の `issue_comment_form` fragment を必要とする。そのため sub-resource handler は issue + comments を load する。これは domain logic が複雑だからではなく、SSR fragment を同じ template partial として再利用するための HTTP rendering composition である。upstream の「handler を薄く」は行数ではなく責務の話なので、必要な read model まで盲目に削る話ではない。

## constructor injection から services.From へ

#158 では `Workspaces{store: st, hub: hub}` や `Issues{store: st, hub: hub}` のように、handler struct へ依存を constructor injection していた。#166 の途中でも transitional な `Handlers` struct は残ったが、最終的には route から見える形は package-level function になった。

`services` も薄い。最終的な [`services/services.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/services/services.go) は pull git repository と live update hub だけを持つ。legacy store union interface は削除された。persistence は service ではなく、request context の DB connection、models、actions が担う。

これは upstream skeleton にかなり近い。サービスは framework に登録する共有 subsystem であって、全 persistence を仲介する repository facade ではない。

## actions は「薄くならない部分」を引き受ける

handler を薄くしても、domain operation そのものは消えない。issue update の version conditional update、label link replacement、change hint insert、discussion answer move、pull merge reservation、pin repair、markdown export などは残る。#166 はこれらを [`actions`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796783595-laravel-go-rearchitecture/actions) へ移した。

例えば `actions.CreateIssue` は model insert、label link replacement、`issues` topic hint、`workspaces` count hint を同じ transaction に入れる。`actions.UpdateIssue` は version predicate 付き update を行い、0件なら missing と version conflict を分ける。pull merge は git subprocess自体を DB transaction に入れず、reservation acquire → git merge → pin update → status write の順序を保つ。

ここで upstream の guidance が効いている。handler から単に1行の model call を包む action は作らない。comment edit/delete/hide のような single persistence mutation は無理に action へ増やさない一方、pull comment anchor validation/snippet snapshot のような noisy multi-step operation は action へ出す。抽象化の有無は「層を作りたいから」ではなく、handler を noisy にする実務があるかで決まっている。

## resources/database/tests も root ownership へ移った

views は `internal/laravelapp/resources/views` から root [`resources/views`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796783595-laravel-go-rearchitecture/resources/views) へ移った。static assets も `internal/web/static` から root `resources/static` へ移り、exact asset path は Laravel route として登録される。unknown static path は styled fallback 404 に落ちる。

schema/master/demo data の owner も root [`database`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796783595-laravel-go-rearchitecture/database) へ移った。legacy `user_version` chain は frozen baseline として `database/legacyschema` に置き、今後の変更は `database/migrations` の forward-only migration に足す。master data は `database/seeders`、opt-in demo corpus は production model/query-builder 実装に移り、test/future fixture は `database/factories` が持つ。

browser contract test も `internal/laravelapp` から `tests/feature` へ移り、巨大な `app_test.go` は resource ごとの file に分かれた。最終的には `laraveltest` / `webtest` ベースの feature test へかなり移行しているが、SSE incremental streaming や git repo fixture のような領域では custom real-network harness が残っている。

## architecture test で境界を固定した

リアーキテクチャはファイルを移しただけでは終わらない。production root packages が再び `internal/` compatibility packages へ依存すると元に戻る。そこで [`tests/architecture_test.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/tests/architecture_test.go) は `go list -deps` を使い、production packages が `internal/` に到達しないこと、bootstrap が `internal/store` / `internal/web` に到達しないこと、support が handlers に依存しないことを固定した。

この test はこのリアーキテクチャの性格をよく表している。Laravel らしさは雰囲気ではなく dependency direction として検証されている。

## ここまでが構造の話

#166 は確かに upstream skeleton へ近い。しかし構造移動だけなら、まだ「Laravel 風に並べ直した legacy app」に留まったはずだ。#166 を大きな PR にしているのは、この構造の上で persistence/auth の owner まで入れ替えた点にある。次章が本質である。

次: [persistence/auth はどう変わったか](#04-persistence-authmd)
