# persistence/auth はどう変わったか

#166 の本質はファイル配置ではなく、system of record の反転である。#158 では Laravel handler/view が入っても `internal/store` が正だった。#166 では production browser/API/CLI/master/demo seeding/auth/session/write transaction の正が Laravel model/action/query-builder/migration/session へ移り、`internal/store` は classic comparison corpus に退いた。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="6 -4 706.5 398" width="707" height="398" role="img" aria-label="persistence ownership が internal/store の schema/CRUD/session/seed 一元管理から、production の database migrations・models・actions・query builder へ移り、internal/store と internal/web は frozen comparison corpus として残る対比図">
<text x="16" y="18" font-size="12" fill="currentColor" opacity="0.7">before — internal/store is the system of record</text>
<rect x="20" y="44" width="74.35000000000001" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="57.175000000000004" y="65" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">browser</text>
<rect x="20" y="112" width="86.45" height="42" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="63.225" y="133" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">API / CLI</text>
<rect x="230" y="78" width="131" height="62" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="295.5" y="96" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/store</text>
<text x="295.5" y="109" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">schema + CRUD + tx</text>
<text x="295.5" y="122" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">sessions + seed</text>
<rect x="470" y="88" width="92.5" height="42" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="516.25" y="109" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">zatudan.db</text>
<path d="M97.20363508539522 65.92561698309908 L227.1463649146048 108.07438301690092" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M217.33587673123537 109.14993943288724 L227.1463649146048 108.07438301690092 L219.83504258560288 101.44512470232016" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M109.39495156506875 132.42793332608943 L227.05504843493125 109.57206667391057" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M218.99248374950423 115.26395130848508 L227.05504843493125 109.57206667391057 L217.44790372994572 107.31258208279945" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M364 109 L467 109" fill="none" stroke="#00A876" stroke-width="1.8"/><path d="M458 113.05 L467 109 L458 104.95" fill="none" stroke="#00A876" stroke-width="1.8"/>
<text x="16" y="190" font-size="12" fill="currentColor" opacity="0.7">after — production owns models/actions, classic stays frozen</text>
<rect x="20" y="216" width="74.35000000000001" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="57.175000000000004" y="237" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">browser</text>
<rect x="20" y="284" width="86.45" height="42" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="63.225" y="305" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">API / CLI</text>
<rect x="220" y="216" width="131" height="42" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="285.5" y="230.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">actions</text>
<text x="285.5" y="243.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">write transactions</text>
<rect x="220" y="284" width="153" height="42" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="296.5" y="298.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">models + query builder</text>
<text x="296.5" y="311.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">read projections</text>
<rect x="420" y="180" width="136.5" height="42" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="488.25" y="194.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">database/migrations</text>
<text x="488.25" y="207.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">forward-only</text>
<rect x="610" y="238" width="92.5" height="42" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="656.25" y="259" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">zatudan.db</text>
<rect x="420" y="318" width="142" height="42" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="491" y="332.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/store + web</text>
<text x="491" y="345.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">frozen comparison</text>
<path d="M97.35000000000001 237 L217 237" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M208 241.05 L217 237 L208 232.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M109.45 305 L217 305" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M208 309.05 L217 305 L208 300.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M353.9892354791974 237.25391189398587 L607.0107645208026 258.7460881060141" fill="none" stroke="#00A876" stroke-width="1.8"/><path d="M597.7002770263296 262.01982032097294 L607.0107645208026 258.7460881060141 L598.3858391400913 253.94888452713997" fill="none" stroke="#00A876" stroke-width="1.8"/>
<path d="M375.9450400169988 304.42838885746016 L607.0549599830013 259.57161114253984" fill="none" stroke="#CC79A7" stroke-width="1.6"/><path d="M598.9915149744337 265.26224859310776 L607.0549599830013 259.57161114253984 L597.4481648895761 257.31064054721105" fill="none" stroke="#CC79A7" stroke-width="1.6"/>
<path d="M559.3127357304375 202.0433205215658 L653.4372642695625 236.9566794784342" fill="none" stroke="#56B4E9" stroke-width="1.4"/><path d="M643.5905743741363 237.62391114982748 L653.4372642695625 236.9566794784342 L646.4075397823639 230.02952467764626" fill="none" stroke="#56B4E9" stroke-width="1.4"/>
<path d="M564.5428574674139 337.4081847153589 L653.7071425325861 281.5918152846411" fill="none" stroke="currentColor" stroke-width="1.2" stroke-dasharray="4 3"/>
<text x="20" y="382" font-size="10" fill="currentColor" opacity="0.6">solid arrows are production ownership; dashed shapes are compatibility or comparison code</text>
</svg>
```

## なぜ #158 では移さなかったのか

#158 の調査では、既存 schema の timestamp が Unix seconds INTEGER で、Laravel model の `time.Time` は SQLite datetime text を期待することが確認されていた。probe では、integer timestamp を `model.Query` で読むと scan error になり、Laravel が insert するのは `2026-12-09 02:01:15.350986` のような text datetime だった。

ただし timestamp だけが問題ではなかった。store の核心は simple CRUD ではなく、次のような transaction semantics だった。

- optimistic concurrency の conditional update
- moderation state machine
- pull merge reservation lease
- label join/aggregation と quiet filtering
- mutation と `changes` invalidation hint の atomic write
- CLI など別 process からの write を拾う cross-process watch
- users/sessions/password hash/API token

partial migration で Laravel DB connection と legacy store pool が分かれると、mutation と `changes` hint を同じ transaction に入れられない。これは致命的だった。#158 ではこのリスクを取らず、store を system of record として残した。

#166 はこの判断を再検討した。再検討の理由は「ORM を使いたい」ではなく、laravel-go らしい構成を目指すなら persistence/auth を framework ownership に近づける必要があったからである。

## 最初に shared pool と schema baseline を作った

移行の土台として、legacy store が開く SQLite pool と Laravel DB connection を分けない構成に変わった。`bootstrap.OpenDatabase` が Laravel sqlite driver の `*db.DB` を開き、必要な場合に同じ pool を compatibility adapter 側からも使う。model write と `changes` insert を同じ transaction に入れるための前提である。

schema ownership は段階的に移った。既存の `user_version` migration chain は [`database/legacyschema`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796783595-laravel-go-rearchitecture/database/legacyschema) へ frozen baseline として移動し、production bootstrap はそれを Laravel migration として記録する。今後の変更は legacy chain へ足さず、[`database/migrations`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/database/migrations/migrations.go) の forward-only migrationに足す。

ここには Laravel 固有の落とし穴もあった。`session.CreateTable` は migration context の application config を見て table 名を決める。app construction 前に全 migration を実行すると `laravel_sessions` ではなく default `sessions` を作り、legacy table と衝突する。そのため domain baseline と config-dependent migration を分け、Laravel-owned tables は app construction後の startup migrationに回した。

## timestamp は integer unix seconds から datetime text へ正規化された

legacy schema v9 で、sessions 以外の business timestamp は integer unix seconds から UTC SQLite datetime text へ変換された。対象は workspaces、users、api_tokens、issues、comments、discussions、threads/replies、changes、pull_requests、pr_comments である。既存 DB では `datetime(col, 'unixepoch')` で data migrationし、NULL は保つ。fresh schema は `DATETIME` declaration になる。

厄介なのは driver/scanning の揺れだった。modernc.org/sqlite は `DATETIME` declaration 列を `time.Time` で返すことがあり、migration済みの INTEGER declaration 列は textを返す。`nullSQLiteTime` は time.Time/string/[]byte を正規化し、Laravel upstream と同じ layout setを読む。transition確認用に integer legacy値も読めるが、write pathは textだけに統一された。

merge reservation の `merging_at` は wall-clock timestamp ではなく Unix nano lease token を兼ねていた。これを datetime conversion に巻き込むと壊れるため、`merge_token` と `merge_expires_at DATETIME` に分離された。active lease判定は start time の nanosecond比較ではなく expiry基準になり、ownership equality は random tokenで見る。

## model は plain struct、でも read/write の形は一様ではない

#166 の [`models/issue.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/models/issue.go) は plain Go struct である。

```go
type Issue struct {
    ID          int64     `json:"id"`
    WorkspaceID int64     `json:"workspace_id"`
    Title       string    `json:"title"`
    Body        string    `json:"body"`
    Status      string    `json:"status"`
    Version     int64     `json:"version" db:",default"`
    CreatedAt   time.Time `json:"created_at"`
    UpdatedAt   time.Time `json:"updated_at"`
    AuthorID    *int64    `json:"author_id"`

    Workspace *Workspace `json:"workspace,omitzero" model:"belongs_to"`
    Author    *User      `json:"author,omitzero" model:"belongs_to,foreign_key=author_id"`
    Labels    []Label    `json:"labels,omitzero" model:"belongs_to_many,table=issue_labels"`
    Comments  []Comment  `json:"comments,omitzero" model:"has_many"`
}
```

`db:",default"` が付いているのは、`model.Create` が zero value を明示 INSERTして schema の `DEFAULT 1` を潰す問題があったからである。framework を使っても schema default の意味は自動では守られない。こういう細部が migration では効く。

read 側は eager load と relationship を使う。issue list/detail は author/labels/comments を model graph として読み、discussion は threads/replies/author まで nested eager load する。pull request table は `pr_comments` のような legacy table名があり、Go initialism `PRID` は自動 snake-case だと `prid` になるため `db:"pr_id"` を明示した。

write 側は単純な `model.Save` だけでは済まない。optimistic concurrency は query builder の conditional update で、

```go
model.Query[models.Issue]().WhereEq("id", id).
    When(input.ExpectedVersion > 0, func(q *model.Builder[models.Issue]) *model.Builder[models.Issue] {
        return q.WhereEq("version", input.ExpectedVersion)
    })
```

のように version predicate を WHERE に残し、`db.Raw("version + 1")` で increment する。0件なら row existenceを読み直して missing と version conflictを分ける。これは ORM に任せたら消える種類のコードではない。framework の型付き builder に乗せつつ、domain semanticsは actions が持つ。

## mutation と change hint が同じ transaction に戻った

`internal/store` 時代の重要な invariant は、mutation commit と `changes` invalidation hint insert が同じ transaction に入ることだった。#166 の actions はこれを Laravel transaction 上で再実装した。

例えば [`actions.CreateIssue`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/actions/issues.go) は次を `db.TransactionValueWithAttempts` の中で行う。

- workspace に紐づく issue を `model.CreateRelated` で作る
- valid label links を quiet filteringつきで置き換える
- `issues` topic へ new hint を記録する
- `workspaces` topic へ count hint を記録する

SSE のための `changes` は domain event dispatch ではなく write-through log なので、framework event へ分けず `actions.RecordChange` を同じ transaction に入れている。これは Laravel らしさと app 固有 contract の境界として面白い。framework の event system があるからといって、因果と atomicity が違うものをそこへ移さない。

最終的には browser/API/CLI の主要 read/write が同じ model/action境界に揃った。production API は frozen wire contract を保つ adapterだが、database bindingがある限り legacy store method へ fall backしないことが test で固定されている。CLI local mode も同じ production actionsを呼ぶ。

## auth/session/password も owner が変わった

#158 では login state は legacy opaque token session、Laravel session は CSRF/flash 専用だった。#166 では browser auth が Laravel session/auth へ移った。

`users` table は `password_hash`（legacy Argon2id PHC、nullable）と `password`（Laravel compatible bcrypt、nullable）を分ける形へ rebuild された。新規 user は bcrypt。login はまず framework の `auth.Validate` で bcrypt検証し、なければ legacy Argon2id hashを検証する。legacy検証に成功したら、passwordが bcryptの72バイト上限に収まる場合に限り bcryptへ書き換え、legacy hashを消す。つまり bulk conversion ではなく login-time migration である。

session も変わった。新規 login state は `zatudan_laravel_session` cookieと `laravel_sessions` tableに乗る。`APP_KEY` は env を最優先とし、未設定なら `<db>.key` を0600で作って再起動後も encrypted session cookie を復号できる。remember-me checkboxも入り、checked browser は framework標準の encrypted remember cookieを受け取る。

途中には legacy session upgrade bridge もあった。既存 browser を再 login なしで移行するため、legacy cookieを一度 Laravel sessionへ昇格する middleware だ。しかし最終的には撤去された。zatudan は未リリースの local appで、greenfieldで Laravel Go を使っていたら存在しない互換層だから、という判断である。legacy cookieは認証に使われないことを test が固定する。

この撤去はリアーキテクチャの方向をよく示している。#166 は backward compatibility を最大化する PR ではなく、自然な Laravel application へ寄せる PR だった。wire/API/user-visible contract は守るが、内部の transitional compatibility は残さない。

## seeder/factory/demo data の owner も変わった

master data は legacy `Store.SeedMasterData` から [`database/seeders`](https://github.com/podhmo/go-classic-mpa-sample/tree/devin/1796783595-laravel-go-rearchitecture/database/seeders) へ移った。default workspace、discussion categories、shared master labels を idempotentに補う。upstream seeder registryの形を持ちつつ、zatudanの「起動時に自動で使える DB にする」運用 contract に合わせて production startup/init からも呼ばれる。

opt-in demo data も production側は model/query-builder実装になった。fixed nested fixtureと相対timestampの読みやすさを優先し、factoryへは分解しない。factoriesは testや将来の柔軟な fixture生成の既定として `database/factories` にあり、deterministic demo corpusの置き換えではない。

この区別は upstream skeleton をそのまま写すのではなく、appの data の性格に合わせている。upstreamっぽい名前があるから全てそこへ入れるのではなく、reference data、demo corpus、test fixtureを分けている。

## internal/store は消えずに frozen になった

最後に重要なのは、`internal/store` が消えていないことだ。classic comparison implementation、legacy schema corpus、frozen error semantics、classic storybook lane のために残っている。`/api/v1` と `zatu` の外部 contract も legacy shapeの DTOを使うため、境界には `internal/legacyconv` のような明示変換がある。

ただし production browser/API/CLI の正ではなくなった。ここが「削除」ではなく「ownerの反転」である。legacy typeに structural に依存するのではなく、外部 contractが必要とする場所だけで明示的に legacy DTOへ変換する。architecture testは production root packagesが internal compatibilityへ到達しないことを固定している。

#166 の persistence/auth はこうして、「Laravel model を使い始めた」以上に大きく変わった。schema migration、timestamp encoding、session table、password hash、master/demo data、API token、change watcher、test fixtureまで ownerが移っている。だから diff が巨大だったのである。

次: [1つのリクエストで追う before/after](#05-request-lifecyclemd)
