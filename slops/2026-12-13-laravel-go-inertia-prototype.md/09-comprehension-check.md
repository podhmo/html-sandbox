# 理解度チェック

この文書の内容を確認するための選択式クイズ。各問は a/b/c/d から1つ選ぶ。解答は折りたたみの中にあり、先に自分で答えてから開くとよい。

### Q1. Inertia prototypeで最も大きく再利用できたものはどれか

- a. Go template view modelとfragment endpoint
- b. route path/name、POST action、validation、session、CSRF、models/actions
- c. homemade storybookとsmall ES modules
- d. single binary deployとembedded static assets

<details>
<summary>解答と説明</summary>

正解は b。

Inertia化でもURLとPOST endpointはserverに残った。validation errorはredirect-back経由でprops `errors` になり、session authやCSRFも再利用された。Go template view modelやfragment endpoint、storybook、small static modulesはReact/Inertia runtimeの正ではなくなった。

</details>

### Q2. `X-Partial` fragment GETとInertia partial reloadの違いとして正しいものはどれか

- a. どちらもserver-rendered HTML fragmentを返し、clientがDOMへ挿入する
- b. `X-Partial` はHTML fragmentを返し、Inertia partial reloadは指定propsだけを含むpage JSONを返す
- c. Inertia partial reloadはSSE payloadにHTMLを載せるため、追加GETが不要になる
- d. `X-Partial` はReact component名を返し、Inertia partial reloadは全画面HTMLを返す

<details>
<summary>解答と説明</summary>

正解は b。

classicではSSE hintを受けたclientがfragment endpointをGETし、server-rendered HTMLをDOMへ反映する。InertiaではSSE endpointは残るが、clientは `router.reload({ only: [...] })` で必要なpropsだけを再取得し、Reactがrenderingする。SSE自体はどちらでも中身を持たないinvalidation hintである。

</details>

### Q3. Inertia modeでPOST endpointsをそのまま再利用できたにもかかわらず、mutation handlerにadapterが必要だった主な理由はどれか

- a. InertiaではPOST bodyを受け取れないため、全てGETへ変換する必要があった
- b. version conflictやvalidation errorを、React clientが扱いやすいredirect-back + inline error propsへ寄せる必要があった
- c. session authが使えないため、API tokenへ置き換える必要があった
- d. CSRFが不要になるため、hidden inputを全て削除する必要があった

<details>
<summary>解答と説明</summary>

正解は b。

POST body、session auth、CSRFは再利用された。ただしclassicの409 error pageのままでは、Inertia clientでは編集中formへ戻りにくい。そこでInertia visitではredirect-backして `version` や `body` errorをinline表示するadapterを入れた。非Inertia callerでは従来どおり409を返す。

</details>

### Q4. `cause` tokenの役割として正しいものはどれか

- a. mutationを行ったuserを認証するためのserver-side credential
- b. audit logとしてactor identityを永続化する信頼できる識別子
- c. 同じtabが発行したmutationによるSSE echo announcementだけをdedupするopaque correlation metadata
- d. React component間でform stateを共有するためのglobal cache key

<details>
<summary>解答と説明</summary>

正解は c。

`cause` はbrowser formが生成するopaque tokenで、`changes` tableへnullableに保存されSSE hintへ返る。自分が登録したtokenと一致すればecho announcementを抑制する。認証やactor identityではなく、別windowやzatu/API callerはexternal mutationとして扱われる。

</details>

### Q5. inline comment editで `editVersion` をReact local stateにpinする必要があったのはなぜか

- a. Reactではhidden inputをserverへ送信できないから
- b. SSE partial reloadでhidden versionだけ最新化されると、編集中でもoptimistic concurrency conflictが起きなくなるから
- c. Inertia `<Form>` はversion fieldを暗黙に削除するから
- d. serverがcomment versionをpropsへ返せないから

<details>
<summary>解答と説明</summary>

正解は b。

partial reloadで `comments` propsが更新されると、formを開いた後でも最新versionがhidden inputへ入りうる。それでは他人の更新をreviewせず最新versionでPUTしてしまい、conflict検知が意味を失う。編集formの対象versionはform lifetime中固定する必要がある。

</details>

### Q6. Markdownをclient-side rendererへ寄せた主な理由はどれか

- a. goldmarkがCommonMarkを解釈できなかったから
- b. server renderingではMarkdownをsanitizeできなかったから
- c. editor previewと表示本体のrendererを揃え、server/client二重実装を長く抱えないようにするため
- d. Inertiaでは文字列propsを送れないため、ASTをclientへ送る必要があったから

<details>
<summary>解答と説明</summary>

正解は c。

CSR-onlyを許容するなら、表示本体もpreviewも同じclient rendererを使うほうが一貫する。server HTMLをstranglerとして残す選択肢はあったが、previewとの差や二重実装が残る。`@tanstack/markdown` へ移した結果、goldmarkとの細かいparity差は別途詰める必要が出た。

</details>

### Q7. Inertia prototypeのdeploy形として正しいものはどれか

- a. Go binaryだけで完結し、`public/build` は不要
- b. Vite manifestとassetsを含む `public/build` をGo binaryと一緒に配置する必要がある
- c. browserがnpm registryからReactを直接installする
- d. classic static assetsだけをembedすればInertia runtimeも自動で埋め込まれる

<details>
<summary>解答と説明</summary>

正解は b。

classic static assetsはembedされているが、Inertia/Vite outputはdisk-backed `public/build` だった。repo-local handlerはgzip/ETag/immutable cacheを頑張ったが、deploy unitがbinary + directoryであることは変わらない。FS-backed Vite build/asset servingはupstreamに期待する論点として残った。

</details>

### Q8. homemade storybookが失われたと言う時、最も正確な意味はどれか

- a. CSSを一切確認できなくなった
- b. Go template + production CSS/JSをapp DBなしで眺めるserver HTML中心の開発loopが、React component用にはそのまま使えなくなった
- c. Go testが全部消え、browser testだけになった
- d. React componentをfixtureで表示する方法が存在しない

<details>
<summary>解答と説明</summary>

正解は b。

fixture galleryやvitest component testsは代替として追加されたが、対象はReact componentとInertia harnessである。classic storybookのようにserver-rendered HTMLとstatic assetsを触るloopではない。失われたのはUIをserver HTMLとして触る文化に近い。

</details>

### Q9. 今回Inertia + React化をproduction migration先として採用しなかった理由として最も適切なものはどれか

- a. Inertia protocol自体がLaravel Goでは動かなかった
- b. Reactでissue画面を1つもrenderできなかった
- c. 技術的には動いたが、JS必須化、build/test/deploy複雑化、storybook/single binary喪失が現時点のUI利益を上回った
- d. server routeとPOST validationを全く再利用できなかった

<details>
<summary>解答と説明</summary>

正解は c。

prototypeは動いた。route/POST/validation/session/CSRF/SSEもかなり再利用できた。それでもzatudanの固定軸であるclassic SSR、no-JS mutation、single binary、strict CSP、small assets、storybookとの衝突が大きく、現時点のUI利益では割に合わなかった。

</details>

### Q10. この実験が示した「Inertiaの位置づけ」として最も近いものはどれか

- a. classic SSRを完全に置き換えるno-JS対応フレームワーク
- b. serverをJSON API化せず、server URL/POST/validationを保ったままReact DOMを持つ中間案
- c. frontendを完全にbrowserへ移し、server routingを不要にするSPA router
- d. Go templateをReactへ自動変換するcodemod

<details>
<summary>解答と説明</summary>

正解は b。

Inertiaはbrowser専用JSON APIを作らずにReact UIを持てる。server route、POST action、validation、redirectは残る。ただしDOMとclient stateはReactが持ち、SPAに近い設計責任も発生する。classic SSRの上位互換ではなく、古典的SSRとSPAの中間にあるserver-driven Reactアプローチである。

</details>
