# 残った境界と、この変化の意味

ここまで見ると、#166 はかなり upstream skeleton に近い。ただし完全に greenfield Laravel Go app と同じではない。zatudan 固有の境界が残っているし、残すべきものとして設計されている。

## 変わらなかった fixed axes

まず UI/runtime の固定軸は変わっていない。

- classic SSR MPA
- no-JS で form POST + PRG が完結する
- JavaScript は progressive enhancement で `X-Partial` fragment を返す
- SSE は HTML ではなく invalidation hint を流し、client は fragment endpoint を再取得する
- View Transitions、Speculation Rules、small ES modules、strict CSP は維持する
- `/api/v1` と `zatu` の machine compatibility は残る
- Inertia/React 化は目標ではない

この固定軸があるから、「laravel-go らしい」は React/Inertia app に似ることではない。upstream skeleton の Go side に似ること、特に route/handler/action/model/service/test の ownership が似ることを意味する。

## upstream と違うままの部分

### モジュール名と補助 package

upstream skeletonは `app` moduleとして読める形だが、この repoは `github.com/podhmo/go-classic-mpa-sample` のままである。zatudan固有の `export`、`gitrepo`、`liveupdates`、`support/*` がある。これらは frameworkの范畴に無理やり入れず、明示 package として残った。

### public ディレクトリではない static 配信

static assets は root `resources/static` に置かれるが、route経由で exact asset pathを配信する。大きな public treeを前提にせず、content hash query、CSP、styled fallback 404を app側で制御する。ここは classic local appの contractに合わせている。

### legacy schema baseline

greenfieldなら migrationは最初から framework forward-only migrationでよい。ここには legacy `user_version` chainがあるため、frozen baselineを Laravel migrationとして記録し、以後の変更を forward-only migrationに足す二層構造が残る。legacy compatibilityを捨てると既存 DBが開けないため、これは app固有の事情である。

### authorization はない

login/register/logoutはあるが、authorization policyはない。signed outでも全操作ができ、loginは author attributionのためである。upstream skillには policies/permissions の文脈があるが、ここへ Laravel の authorizationを足したわけではない。framework化で勝手に機能要件を変えない、という境界である。

### frozen classic comparison corpus

`internal/web` と `internal/store` は消えずに残る。greenfieldなら不要なコードだが、この repoの目的が classic MPA sampleである以上、比較対象として価値がある。production ownerでなくなったことが重要で、存在自体は意図的である。

## 変化を ownership ごとにまとめる

元のコードから #166 後への変化は、次のように整理できる。

| 領域 | 元の owner | #158 末 | #166 末 |
| --- | --- | --- | --- |
| HTTP route table | `internal/web` の stdlib mux | `internal/laravelapp/app.go` | root `routes/web.go` |
| application wiring | `cmd/zatudan` + `web.New` | `laravelapp.New` | root `bootstrap/app.go` |
| browser handler | `handler` struct method | Laravel化した resource struct | package-level resource action |
| custom verb | resource file内の method | resource structの custom method | flat sub-resource package |
| view | `internal/web/templates` | `internal/laravelapp/resources/views` | root `resources/views` |
| static assets | `internal/web/static` | legacy exact/fallback配信 | root `resources/static` + exact routes |
| persistence schema | `internal/store` migration | `internal/store` | `database/legacyschema` baseline + `database/migrations` |
| persistence write | `internal/store` methods | `internal/store` methods | transactional `actions` + model/query-builder |
| persistence read | `internal/store` methods | `internal/store` methods | model/query-builder + support loaders |
| seed/master/demo | `internal/store` | `internal/store` | `database/seeders` + production demo seeder |
| login session | custom opaque token | custom opaque token | Laravel database session + remember-me |
| password hash | Argon2id PHC | Argon2id PHC | bcrypt + login-time legacy migration |
| `/api/v1` DTO | legacy store shape | legacy/frozen adapter | production-backed adapter + frozen wire conversion |
| tests | `internal/web` と `internal/laravelapp`中心 | `internal/laravelapp` feature tests | root `tests/feature` + architecture tests |

この表を見ると、#166 が「ファイルを移した」以上であることが分かる。ほぼ全ての owner が動いている。

## コード量は減ったのか

単純には減っていない。`support` packageが増え、sub-resource handlerも増え、actions/models/database/testsが増えた。内部 monolithを upstream skeletonへ写した結果、ファイル数と名前はむしろ多い。

それでも意味があるのは、責務を辿る単位が変わったからである。`internal/web/pulls.go` の巨大ファイルを見れば全部ある、という形から、route table、sub-resource、action、model、view、testを別々に開く形になった。これは小さくなったというより、分割線が framework applicationの語彙に合った。

一方で、過剰分割のコストもある。issue comment createでさえ detail fragment renderのため issue+commentsを loadする必要があり、「薄い handler」は行数だけで測れない。`liveupdates`、markdown rendering、moderation、git lane ordering、wire conversion のような app固有 subsystemは framework pattern に押し込めない。laravel-go らしさを追いすぎると、今度は support/action の命名が形だけになる危険がある。

#166 はその中庸を探っている。upstream guidanceを使うが、repository interfaceや manager wrapperを乱造せず、単純 mutationまで actionにせず、shared closureで読みにくい viewだけ独立ファイルにし、greenfieldに存在しない legacy session bridgeは最後に消す。ここには「Laravelに寄せる」だけでなく「zatudanのcontractを残す」という編集判断がある。

## この一連の変更から何が分かるか

個人的には、この2PRは framework migration の2段階をよく分けて見せてくれる。

第一段階では frameworkを runtimeに入れる。route、handler signature、view、validation、middleware、error renderingを framework契約に合わせる。ここで大事なのは legacy fallbackを丁寧に守ることで、strangler migrationの大半は routing/middleware/body parsing/cookie/header の境界仕事になる。

第二段階では application ownershipを framework applicationへ寄せる。route table、resource handler、sub-resource、actions、models、database migration、seed/factory、services、feature tests、architecture testsへ分ける。この段階では persistence/authを移さないと、見た目だけ Laravelになった legacy appに留まる。

ただし第二段階をやっても、アプリ固有の contract は消えない。zatudanでいえば SSE invalidation、PRG/no-JS、fragment rendering、merge lease、machine compatibility、classic comparison corpusである。だから「laravel-go らしいコード」とは frameworkの語彙で全部を書くことではなく、frameworkの所有物とappの所有物を明確に分けたコードだ、と読むのが一番自然に思う。

## おわりに

[podhmo/go-classic-mpa-sample#158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) は Laravel Go を入れるための難しい接合部を切り開いた。[podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) はその接合部を残しながら、production applicationそのものを upstream skeletonに近い所有関係へ作り替えた。元のコードは、frameworkなし制約の coherent な monolithだった。新しいコードは、frameworkの語彙で分割された application になったが、UI contractと classic MPAの固定軸は残っている。

だからこの変化を「Laravel化したから近代的になった」とだけ言うのは不正確だ。正確には、「frameworkなしで集中していた ownership を、Laravel Go の application skeletonが期待する ownership へ移した」である。その過程で一番大きく変わったのは routeやhandlerではなく、persistence/auth/test/static/compatibility adapterまで含めた system of record の所在だった。

少なくともこの case では、laravel-go らしさはファイル名ではなく、誰が何を所有するかの明確さだった。

確認用: [理解度チェック](#08-comprehension-checkmd)
