# 元のコードはどういう形だったか

Laravel Go が入る前のコードを「悪い monolith」として説明すると話を間違える。元のコードは元の制約にはよく適合していた。制約とは、classic SSR MPA、framework なし、ORM なし、build step なし、SQLite 1ファイル、外部サービスなし、というものだ。README や `docs/ja/prompts.md` にあった no web frameworks / no ORM は単なる implementation detail ではなく、古典的構成を経験するための実験条件だった。

## 入口は cmd/zatudan、中心は internal/web

元の [`cmd/zatudan/main.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/main/cmd/zatudan/main.go) は、flag/env を読み、SQLite store を開き、master/demo data を入れ、git repo を解決し、SSE hub を作り、`http.Server` に `web.New(...)` を渡す構成だった。つまり composition root は `cmd/zatudan` で、HTTP surface の大半は [`internal/web`](https://github.com/podhmo/go-classic-mpa-sample/tree/main/internal/web) が持っていた。

[`internal/web/web.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/main/internal/web/web.go) の `New` は `http.NewServeMux` を作り、route を `mux.HandleFunc` でずらっと登録する。例えば issue なら、

```go
mux.HandleFunc("GET /w/{ws}/issues", h.scoped(h.listIssues))
mux.HandleFunc("GET /w/{ws}/issues/new", h.scoped(h.newIssue))
mux.HandleFunc("POST /w/{ws}/issues", h.scoped(h.createIssue))
mux.HandleFunc("GET /w/{ws}/issues/{id}", h.scoped(h.showIssue))
mux.HandleFunc("GET /w/{ws}/issues/{id}/edit", h.scoped(h.editIssue))
mux.HandleFunc("POST /w/{ws}/issues/{id}/edit", h.scoped(h.updateIssue))
```

という形だった。route、middleware、handler、renderer、static asset、fragment endpoint、SSE endpoint が同じ package に近い距離で見える。framework がない分、全部が見える場所に書いてある。

この見通しの良さには代償もある。`web.go` の `Store` interface は browser/API が必要とする method を大量に集めていた。`internal/web` は `internal/store` の具体型を直接は知らなくても、事実上 store の全 surface を要求する巨大な consumer interface を抱えていた。pull request 実装が入ると [`internal/web/pulls.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/main/internal/web/pulls.go) は git metadata、diff HTML、comment anchor、merge reservation、pin repair、SSE、partial response を一手に引き受ける大きなファイルになった。

## persistence は internal/store が正だった

元の system of record は明確で、[`internal/store`](https://github.com/podhmo/go-classic-mpa-sample/tree/main/internal/store) だった。schema migration、master/demo data、users/sessions/api_tokens、issues/comments/discussions/pulls、optimistic concurrency、moderation state、change events、cross-process watcher がここに集約されていた。

重要なのは、単なる CRUD wrapper ではないことだ。例えば issue update は version predicate 付きの conditional update で、mutation と SSE invalidation hint を同じ transaction に入れる。pull merge は reservation lease、git subprocess、pin ref、merged metadata の順序を持つ。`internal/store` は datastore というより、SQLite を使った domain transaction layer だった。

だから「ORM を入れれば薄くなる」という話ではない。Laravel model に移しても、optimistic concurrency、label link の quiet filtering、moderation、merge lease、change hint atomic write は誰かが設計しなければいけない。これが後で #158 が ORM 移行を一度見送り、#166 が正面から再設計することになる理由になる。

## view は html/template、JS は progressive enhancement

元の template は `html/template` で、[`internal/web/templates`](https://github.com/podhmo/go-classic-mpa-sample/tree/main/internal/web/templates) にあった。layout、message catalog、static asset versioning、markdown renderer、pager、pulls の有無などを renderer が束ねていた。

例えば issue form は server 側で `issueFormPage` を組み立て、field error を `.Errors.Title` / `.Errors.Body` として template へ渡す。validation error は POST の中で 422 HTML を即時 render する系と、fragment 更新の系があった。`label_id` は repeated checkbox で、非 bracket の repeated key を受け取っていた。

JavaScript は SPA ではなく、`/static/` の小さな ES modules による progressive enhancement だった。`X-Partial` 付き form POST、fragment replace/append、SSE invalidation hint 後の fragment refetch、View Transitions、leave guard、markdown editor、copy button、keyboard shortcut などを担う。ここは Laravel migration 後も固定軸として残る。

## auth は identification only

元の auth も独自実装だった。users、opaque token sessions、cookie、password hash を自分で持ち、login/register/logout は `internal/web/auth.go` にあった。ただし authorization はない。login すると author attribution が付くが、signed out でも全操作ができる。これはローカルデモの明示的な contract であって、Laravel 化で突然 policy や authorization を足す話ではない。

password は当初 Argon2id PHC hash、session は DB row + plaintext cookie token だった。CSRF は Laravel session token ではなく、stdlib の cross-origin protection 寄りの発想だった。このあたりが framework の session/CSRF/auth と正面衝突する領域になる。

## 元の構成の性格

まとめると、元のコードは次の意味で monolithic だった。

- route table が `internal/web` にある
- form parsing/validation/HTTP error/rendering が resource file にある
- templates/static/fragments が `internal/web` にある
- persistence transaction と schema が `internal/store` にある
- composition は `cmd/zatudan` が握る

しかし、これは無秩序な密結合ではなく、「framework を使わない」という制約を最大化した結果の集中だった。後のリアーキテクチャを理解するには、この集中をまず前提として見る必要がある。#158/#166 は単にファイルを分けたのではなく、この集中していた ownership を別の単位へ分配している。

次: [PR158: Laravel Go 導入は何を変えたか](#02-pr158-stranglermd)
