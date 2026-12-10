# 理解度チェック

この文書の内容を確認するための選択式クイズ。各問は a/b/c/d から1つ選ぶ。解答は折りたたみの中にあり、先に自分で答えてから開くとよい。

### Q1. [podhmo/go-classic-mpa-sample#158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) と [podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) の違いとして、最も適切なものはどれか

- a. #158 が persistence/auth の再所有化で、#166 が Laravel Go の初回導入だった
- b. #158 が Laravel Go 導入の strangler migrationで、#166 が laravel-go らしい production 構成へのリアーキテクチャだった
- c. #158 が React/Inertia への移行で、#166 が classic SSR MPA への rollback だった
- d. #158 と #166 はどちらもファイル配置だけを変える mechanical な移動だった

<details>
<summary>解答と説明</summary>

正解は b。

#158 は `laravel.New` を既存の `http.Server` へ埋め込み、移行済み route を Laravel 側へ、残りを legacy 側へ流した。導入といっても browser surface の大部分を実際に移した strangler migration だった。#166 はその動く移植を upstream skeleton に近い `bootstrap/routes/handlers/actions/models/resources/database/tests` 構成へ作り替え、persistence/auth の owner まで移した。

</details>

### Q2. #158 の時点で `internal/store` を system of record として残した主な理由はどれか

- a. Laravel Go に SQLite driver がなく、database を開けなかったから
- b. timestamp encoding だけでなく、mutation と `changes` invalidation hint を同じ transaction に入れる必要があったから
- c. Laravel model は read-only で、write transaction を表現できなかったから
- d. store を残さないと `html/template` を render できなかったから

<details>
<summary>解答と説明</summary>

正解は b。

timestamp が integer unix seconds だったことは確かに障害だったが、それだけではない。issue/pull/discussion の mutation と SSE のための `changes` hint を atomically commitする必要があり、Laravel DB connectionと legacy store poolが分かれた partial migrationでは invariantを保てなかった。optimistic concurrency、merge reservation、auth/session も絡んでいたため、#158 では persistence を動かさない判断が合理的だった。

</details>

### Q3. upstream [writing-laravel-go-apps skill](https://github.com/laravel/go/blob/0.x/.agents/skills/writing-laravel-go-apps/SKILL.md) の resource-oriented な考え方に最も近いものはどれか

- a. `Publish` や `Archive` のような custom verb を parent resource の大きな handler struct に集約する
- b. custom operation を sub-resource package として分け、`Store` や `Destroy` のような CRUD 動詞に読み替える
- c. 全ての persistence call を `services` に入れ、handler から直接 model へ触れないようにする
- d. resource ごとに repository interface と manager wrapper を必ず作る

<details>
<summary>解答と説明</summary>

正解は b。

upstream guidance は `Index/Create/Store/Show/Edit/Update/Destroy` を基本にし、収まらない操作は flat sub-resource packageへ分ける。#166 でも `issuecomments`、`issuestatus`、`pullmerges`、`pullstatus` のような packageへ分かれた。一方で repository interfaceや manager wrapperを乱造しないことも upstream の方向で、c/d は正反対である。

</details>

### Q4. #166 後も変わらなかった browser-facing contract はどれか

- a. SSE が server-rendered HTML を payload として流し、client が DOM へ直接挿入する
- b. no-JS の form POST は redirect/PRG で完結し、`X-Partial` では server-rendered fragment が返る
- c. form validation は常に同じ POST 内で 422 HTML を返し、redirect-back は使わない
- d. browser からの write は全て JSON API へ変わり、HTML form は残っていない

<details>
<summary>解答と説明</summary>

正解は b。

このリアーキテクチャは Inertia/React 化ではない。classic SSR MPA、no-JS PRG、`X-Partial` fragment は固定軸だった。SSE も HTML payload ではなく invalidation hint を流し、client が fragment endpointを再取得する。内部の route/handler/model ownershipは大きく変わったが、browser contractは保たれている。

</details>

### Q5. #166 における `actions/` の役割として最も適切なものはどれか

- a. handler の全行を機械的に移し、1行の model callでも必ず包む薄い facade
- b. validation errorの HTML renderだけを担当する view helper
- c. multi-step domain operation と transaction orchestration を handler から分ける場所
- d. framework の service containerへ登録する singleton repository

<details>
<summary>解答と説明</summary>

正解は c。

例えば `actions.CreateIssue` は issue insert、label link replacement、`issues` topic hint、`workspaces` count hintを同じ transactionに入れる。`actions.UpdateIssue` は version predicate付き update と conflict/missingの区別を持つ。ただし、単純な single mutationまで無理に action化はしない。「handlerを薄くする」は行数ではなく、noisyな domain orchestrationの所在を分ける話である。

</details>

### Q6. #166 後の `internal/store` と `internal/web` の位置づけはどれか

- a. production browser/API/CLI の system of record
- b. 完全に削除された dead code
- c. frozen classic comparison corpusで、production ownerではない
- d. Laravel migrations が生成する temporary build artifact

<details>
<summary>解答と説明</summary>

正解は c。

`internal/store` と `internal/web` は消えていない。classic implementationとの比較、legacy schema corpus、frozen error semantics、classic storybook laneのために残る。ただし production browser/API/CLIの正ではなくなり、architecture testが production root packagesから `internal/` への依存を防いでいる。削除ではなく ownerの反転である。

</details>

### Q7. password/session の移行として正しいものはどれか

- a. 既存 password を bulk conversionで一律 bcryptに書き換え、legacy hashは起動時に全件削除した
- b. 新規 user は bcrypt、legacy Argon2id user は login成功時に条件付きで bcryptへ移行し、browser sessionは Laravel database sessionに乗る
- c. login state は引き続き plaintext opaque tokenだけを使い、Laravel sessionは一切使わない
- d. remember-me は独自の永久 cookieとして実装し、framework guardは使わない

<details>
<summary>解答と説明</summary>

正解は b。

#166 では `password` と legacy `password_hash` を分け、bcrypt検証を先に試す。legacy hashしかない userは Argon2id検証に成功した場合、bcryptの72バイト上限に収まるときだけ login-time migrationされる。新規 login stateは `zatudan_laravel_session` cookieと `laravel_sessions` tableに乗り、remember-me も framework guardの仕組みを使う。

</details>

### Q8. この文書が言う「laravel-go らしいコード」に最も近い意味はどれか

- a. React/Inertia と Tailwindを使い、frontendを upstream skeletonと同じにすること
- b. ファイル数を増やし、全ての処理を細かい packageに分けること
- c. frameworkの所有物と app固有 contractの所有物を明示し、route/handler/action/model/service/testの dependency directionを upstream skeletonに寄せること
- d. Laravel frameworkの internal APIへ依存し、app固有の wire contractを framework defaultへ統一すること

<details>
<summary>解答と説明</summary>

正解は c。

この記事では frontendを React/Inertiaへ変えていない。classic SSR MPAを保ったまま、Go sideの ownershipを upstream skeletonに寄せた。同時に SSE invalidation、machine compatibility、merge lease、classic comparison corpus のような app固有 contractは残った。だから laravel-goらしさは「全部 frameworkに任せる」ではなく、frameworkが持つものと appが持つものを明示することだった。

</details>

### Q9. migration で特に摩擦になった framework default と app contractの衝突として、適切でないものはどれか

- a. input trimmingが byte-exactな git pathを壊す可能性
- b. Laravel kernelの trailing slash正規化と legacy muxの strict path semanticsの差
- c. custom error rendererが validation redirect-back flowや error headerに影響する点
- d. Laravel Goが `html/template` を一切 renderできず、全 viewを JSXへ変換する必要があった点

<details>
<summary>解答と説明</summary>

正解は d。

server-rendered viewsは公式にサポートされ、この appは引き続き Go `html/template` ベースの viewを使った。実際に摩擦になったのは `TrimStrings`、trailing slash、body parsing、middleware、custom error rendering、`_old_input`、view closure、timestamp/session migrationなどである。frameworkを使うことと frontend rendering modelを捨てることは同じではない。

</details>

### Q10. pull merge reservation で `merging_at` を単純な datetime conversionに巻き込まなかった理由はどれか

- a. SQLite が datetime型を持たないため、どんな timestampも integerでなければ保存できないから
- b. `merging_at` が wall-clock timestampではなく Unix nano lease tokenを兼ねており、意味が違ったから
- c. Laravel migration が column renameをサポートしないから
- d. git merge が timestampを使わないため、DBへ時間情報を入れる必要がなかったから

<details>
<summary>解答と説明</summary>

正解は b。

`merging_at` は lease ownership tokenを兼ねていた。wall-clock datetimeへ変換すると意味を壊すため、`merge_token` と `merge_expires_at` に分離された。これは frameworkへ合わせる際に単純変換せず、domain semanticsを分解した例である。

</details>
