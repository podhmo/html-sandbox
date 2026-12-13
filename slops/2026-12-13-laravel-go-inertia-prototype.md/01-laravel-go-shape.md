# laravel-goらしさはInertia以前の問題だった

Inertiaの話へ入る前に、比較の土台を固定しておく必要がある。「Laravel Goを使っている」ことと「Inertiaを使っている」ことは同義ではない。upstream [laravel/go](https://github.com/laravel/go) の application skeleton は default frontend として Inertia + React + TypeScript + Tailwind を持つが、server側の構成思想はそれだけではない。

## upstream skillが示す住み分け

`.agents/skills/writing-laravel-go-apps` が要求するのは、大きく次の形である。

- `bootstrap/` に application options、middleware、database driver、migration、service wiringを集める
- `routes/` に route definitionを置く
- `handlers/` を resource packageごとに分ける
- handlerは `Index`、`Show`、`Create`、`Store`、`Edit`、`Update`、`Destroy` の CRUD 動詞を基本にする
- custom verbを大きな handler packageへ足すのではなく、`publishedposts` や `projectarchives` のような sub-resource として分ける
- model操作や複数手順の domain operation は `actions/` の plain functionへ寄せる
- `models/`、`services/`、`database/`、`resources/`、`tests/feature/` に所有物を分ける
- repository interfaceやmanager wrapperを先に作らず、concrete typeと見える control flowを優先する

この思想は React を使うかどうかとは独立している。同じ skill の exampleでも、handler は `r.Validate`、model query、必要なら action call を行い、`inertia.Render` や `web.Redirect` を返す短い HTTP summary になっている。重要なのは「viewを返す」ことではなく、「HTTP exchangeを薄く読める形にして、domain operationを別の所有者へ置く」ことである。

前回 bundleで見た [podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) は、この方向へ zatudan を作り替えた PR だった。`internal/laravelapp` に寄せていた動く移植を、`bootstrap/`、`routes/`、`handlers/<resource>/`、`actions/`、`models/`、`database/`、`resources/`、`tests/feature/` へ解体した。persistence/auth も `internal/store` の production owner性をやめ、Laravel model/action/query-builder/session/migration側へ移した。`internal/web` と `internal/store` は消えずに残ったが、production ownerではなく frozen classic comparison corpus になった。

## Inertiaはupstream skeletonのdefault frontendにすぎない

upstream skeletonの [AGENTS.md](https://github.com/laravel/go/blob/0.x/AGENTS.md) も `.agents/skills/inertia-frontend` も、`resources/js/pages/`、`resources/js/layouts/`、`resources/js/components/`、`resources/views/app.html`、shared props、`<Form>`、`<Link>`、Vite buildを当然のものとして扱う。つまり greenfield skeleton なら、Inertiaは最初から frontend contractである。

ところが zatudan は違った。[podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) 時点の production frontend は `resources/views` の Go template、`X-Partial` fragment、SSE invalidation、small ES modules による progressive enhancement だった。Laravel Goらしくなったのは backend application の住み分けであって、frontendが upstream defaultへ寄ったわけではない。ここが今回の実験の出発点である。

そのため、今回の差分を「Laravel化の続きだから当然React化する」と読むのは正確ではない。実際には、Laravel Goらしい backend を保ったまま、frontendだけを upstream defaultへ近づけると何が起きるかを測る実験だった。server側の routes/actions/models は残るのか。validationやauthは再利用できるのか。逆に `html/template`、fragment endpoint、homemade storybookはどうなるのか。これが問いだった。

## PR166後の古典的SSRは既に整理済みだった

Inertia prototypeが再利用できたのは、偶然ではない。[podhmo/go-classic-mpa-sample#166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) 後の handler は既に resource-oriented で、GET page assemblyとPOST mutationが分かれていた。

例えば issue なら、[`handlers/issues/issues.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/handlers/issues/issues.go) には classic の `Index`、`Create`、`Show`、`Edit` に加えて、POSTの `Store`、`Update`、`Destroy` がある。GET handlersは `listPage` や `detailPage` のような page assembly helperを呼び、template用の view modelを作る。POST handlersは typed inputを validateし、`actions.CreateIssue` や `actions.UpdateIssue` を呼び、成功時は redirectする。

この形が重要である。もし元の `internal/web` のように handlerが大きな store interfaceと template renderingを抱えたままなら、Inertia化はもっと汚くなった。PR166で action/model が分かれていたから、GETだけを `inertia.Render` へ差し替え、POSTはほぼ同じまま再利用するという選択肢が生まれた。

## ただしtemplate view modelはpropsではない

ここには1つ罠がある。Go template向けの view modelは、そのまま JSON propsにはできない。templateには `layout.Base`、URL生成済み文字列、`template.HTML`、helper前提の field、locale解決済み message が入る。JSONへ出すと、必要以上の内部構造を公開し、field名もGoのexported名になり、React componentの契約が読みにくい。

そのため Inertia用には別の props DTO が必要になる。これは「server側をそのまま再利用できる」という話の反対面ではない。むしろ再利用できる境界を示している。domain data、URL、validation、sessionは再利用できるが、template rendering用の表現は再利用できない。HTMLへ出すための view modelと、Reactへ渡すための props DTOは別物である。

この違いが、次章以降のコード差分の中心になる。

## 前回から今回への橋渡し

前回の結論は「#158はLaravelを入口に入れる話、#166はコードの住み方をLaravelらしくする話」だった。今回はその先で、「Laravelらしくなったbackendは、Inertiaという frontend contractをどこまで飲み込めるか」を試した話である。

先に要点だけを書くと、答えはかなり両義的だった。

- routes、URL、POST action、validation、session、CSRF、SSE invalidation hintはかなり飲み込めた
- html/template、fragment endpoint、`X-Partial`、small ES modules、homemade storybookは飲み込めず、別系統へ置き換わった
- deploymentは単一Go binaryから binary + `public/build` の artifact bundle へ変わった
- Inertia特有の client state semantics が新しい設計問題を追加した

「serverのままReactになる」という感覚は正しい。ただしそれはserverが楽になるという意味ではない。serverは引き続き routes/actions/models を持ち、さらにprops DTOとmessage catalogの供給者にもなる。browser側にはReact componentとstate管理が増える。全体としては、server側の構造を残したまま、UI側の所有物が増える。
