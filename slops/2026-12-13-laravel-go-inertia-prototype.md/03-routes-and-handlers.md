# GETだけがReactへ行き、POSTはserverへ残った

[podhmo/go-classic-mpa-sample#171](https://github.com/podhmo/go-classic-mpa-sample/pull/171) の diff で最初に見るべきなのは [`routes/web.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/routes/web.go) である。ここに「全面書き換えではない」ことがよく表れている。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="6 -4 685.5 406" width="686" height="406" role="img" aria-label="classic Laravel SSRではGET/POSTに対してcomplete HTMLとfragment endpointsが返り、SSE hintはfragment GETを起こす。Inertia CSR prototypeでは初回GETがroot shellとdata-page、以後のvisitがpage JSONやpartial propsになり、SSE hintはpartial reloadを起こす対比図">
<text x="16" y="18" font-size="12" fill="currentColor" opacity="0.7">classic Laravel SSR</text>
<rect x="22" y="46" width="74.35000000000001" height="44" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="59.175000000000004" y="68" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">browser</text>
<rect x="260" y="46" width="76" height="44" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="298" y="61.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">handler</text>
<text x="298" y="74.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">web.View</text>
<rect x="512" y="46" width="142" height="44" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="583" y="61.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">complete HTML</text>
<text x="583" y="74.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">+ fragment endpoints</text>
<path d="M99.35000000000001 68 L257 68" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M248 72.05 L257 68 L248 63.95" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M108.35000000000001 63.95 L99.35000000000001 68 L108.35000000000001 72.05" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M339 68 L509 68" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M500 72.05 L509 68 L500 63.95" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M348 63.95 L339 68 L348 72.05" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="190" y="38" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">GET / POST</text>
<text x="432" y="38" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">HTML</text>
<rect x="260" y="120" width="158.5" height="38" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="339.25" y="139" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">SSE hint → fragment GET</text>
<path d="M257.0855001088299 138.28888089297976 L62.08949989117014 90.71111910702022" fill="none" stroke="currentColor" stroke-width="1.2" stroke-dasharray="4 3"/><path d="M71.79301035915786 88.9099015750012 L62.08949989117014 90.71111910702022 L69.87298877020326 96.77905128116059" fill="none" stroke="currentColor" stroke-width="1.2" stroke-dasharray="4 3"/>
<text x="16" y="204" font-size="12" fill="currentColor" opacity="0.7">Inertia CSR prototype</text>
<rect x="22" y="232" width="103.5" height="52" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="73.75" y="251.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">browser</text>
<text x="73.75" y="264.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">React runtime</text>
<rect x="260" y="232" width="109" height="52" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="314.5" y="251.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">handler</text>
<text x="314.5" y="264.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">inertia.Render</text>
<rect x="512" y="212" width="153" height="42" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="588.5" y="226.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">first GET</text>
<text x="588.5" y="239.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">root shell + data-page</text>
<rect x="512" y="276" width="169.5" height="42" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="596.75" y="290.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">later visit</text>
<text x="596.75" y="303.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">page JSON / partial props</text>
<path d="M128.5 258 L257 258" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M248 262.05 L257 258 L248 253.95" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M137.5 253.95 L128.5 258 L137.5 262.05" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M371.9551790843075 257.48336029994624 L509.0448209156925 233.51663970005376" fill="none" stroke="#CC79A7" stroke-width="1.5"/><path d="M500.8767472578427 239.05605056403013 L509.0448209156925 233.51663970005376 L499.4818200676975 231.07706703639994" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<path d="M371.8942914637132 258.78935221737635 L509.1057085362868 296.21064778262365" fill="none" stroke="#56B4E9" stroke-width="1.5"/><path d="M499.3572086516892 297.74988460650746 L509.1057085362868 296.21064778262365 L501.4884596386052 289.9352976544819" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="190" y="224" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">same URL / POST</text>
<text x="430" y="204" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">initial</text>
<text x="430" y="268" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">visits</text>
<rect x="260" y="326" width="169.5" height="38" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="344.75" y="345" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">SSE hint → partial reload</text>
<path d="M257.14901436404955 344.06625436889675 L76.60098563595042 284.93374563110325" fill="none" stroke="currentColor" stroke-width="1.2" stroke-dasharray="4 3"/><path d="M86.41449914579104 283.88615191587985 L76.60098563595042 284.93374563110325 L83.89338594181234 291.58381313294603" fill="none" stroke="currentColor" stroke-width="1.2" stroke-dasharray="4 3"/>
<text x="22" y="390" font-size="10" fill="currentColor" opacity="0.6">schematic — response ownership, not measured latency</text>
</svg>
```

## route pathとnameは変わらない

Inertia modeでもURLは変わらない。`/w/{workspace}/issues`、`/w/{workspace}/issues/new`、`/w/{workspace}/issues/{id}`、login/register/workspacesのpathとroute nameは維持される。変わるのはGET handlerの実装である。

例えば issues は、起動時に `inertiaexp.Enabled()` がtrueなら、

```go
issueScoped = issueScoped.Middleware(inertiaexp.Middleware())
issueIndex = issues.IndexInertia
issueCreate = issues.CreateInertia
issueShow = issues.ShowInertia
issueEdit = issues.EditInertia
```

という形で差し替わる。POSTは同じ `issues.Store`、`issues.Update`、`issues.Destroy` を使う。status toggle、comment create/edit/hide/unhide/deleteも同じPOST endpointへ行く。

ここには2つの意味がある。

1. routeは引き続きserverの所有物である。React側にclient-side routerを新設しない。
2. POST/PRGはInertiaのためにJSON API化しない。browser専用APIを増やさず、既存のform POST contractを再利用する。

SPA forkの `go-spa-sample` との違いはここが大きい。SPAではbrowser frontendがAPI clientになり、loading/error/auth/API型をclient側で持つ。Inertiaではserver routeとform validationが残るので、Reactはページの見た目とstateを持つが、URLとmutationの正はserverに残る。

## middlewareはroute scopedに絞られた

初版の設計で危険だったのは、`inertia.Middleware` をglobal web middlewareへ入れることだった。このmiddlewareは `ErrorPage` を持ち、Inertia visitかどうかに関係なくerror responseを変換しうる。また `X-Inertia` 付きGETにはasset version checkが効く。classic fragmentやSSE endpointまで同じscopeに入れると、本来Inertia pageではない応答まで変わる。

実装では、Reactが使うGET pageとPOST mutationへ限定し、fragment/SSE/raw markdown/classic confirmation GETはmiddlewareなしのclassic route groupへ分けられた。`routes/web.go` では、Inertia modeでも `issueClassicRoutes` に fragments/list、events、markdown、comments edit/delete confirmation が残る。

これは過度に細かい配線に見えるが、混在期間の核心である。Inertia clientは fragment endpointを使わない。しかし classic mode と比較するため、fragment endpointは残る。SSE endpointもReact hookから使うが、それ自体はInertia page responseではない。middlewareを付けるべき対象と、ただHTTPとして残すべき対象を分けないと、error pageやversion checkが変な場所へ漏れる。

## GET handlerは2段になる

Inertia用GET handlerは、classic page assemblyを再利用しつつ、最後だけprops DTOへ変換する。例えば [`handlers/issues/inertia.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/handlers/issues/inertia.go) の `IndexInertia` は最初に `listPage(r)` を呼ぶ。これはclassic `Index` と同じく、workspace、filter、pagination、issues、labelsを集める helperである。

その後、template用 model をそのまま返すのではなく、JSON用の型へ写す。

```go
type inertiaIssueSummaryProps struct {
    ID         int64               `json:"id"`
    Title      string              `json:"title"`
    Status     string              `json:"status"`
    CreatedAt  time.Time           `json:"createdAt"`
    AuthorName string              `json:"authorName"`
    Labels     []inertiaLabelProps `json:"labels"`
    URL        string              `json:"url"`
}
```

`ShowInertia` では issue bodyをHTMLへ変換せずmarkdown sourceのまま `body` へ入れる。commentも `body` と `version`、hidden state、author名、操作URLを持つ。`hideReasons` はserver側でlocalized label付きにする。`issueUrlTemplate` は `/w/default/issues/__ID__` のような形で渡し、client-side markdownが `#12` をlink化する時に使う。

つまり GET handlerの仕事は、「HTMLをrenderする」から「React pageが必要とする最小の型付きpropsを組み立てる」へ変わった。domain queryやfilter/paginationの計算は再利用できるが、view modelは別物になる。ここが PR166後のresource-oriented structureと、Inertia frontendの接続点である。

## propsにはURLとmessageも入る

InertiaではReactがserverの `routepath` を呼べない。そのため URLをpropsへ入れる。issue detailなら `index`、`edit`、`status`、`destroy`、`markdown`、`comments`、`events`、`issueUrlTemplate` が入る。commentごとにも update/destroy/hide/unhide URLが入る。

message catalogも同じである。`support/uimessages` のGo struct catalogを single source に保ちながら、pageごとに必要なkeyだけを `pageMessages` として送る。shared propsには layoutやMarkdownEditorが使う `messages` を入れる。

この方式はgo-spa型のTS catalog二重化を避ける一方、新しい漏れを生んだ。`Issues/Index.tsx` だけが使う `IssuesFilterAria` が初版では抜け、aria-labelにraw keyが出た。その後、`TestInertiaMessageCatalogCoversReactReferences` が追加され、page TSXの `text(messages, ...)` から literal/ternary keyを抽出し、local import/exportを辿る近似で child componentのkeyも監査するようになった。dynamic importや任意のdynamic keyまでは追えないが、手動列挙だけよりは強い。

この問題は「i18nをclient側へ移す」話ではない。locale解決とmessage本文はserverに残っている。clientへ送るのはresolved stringだけである。Inertia化で失われるのはtemplate functionによる暗黙のmessage供給であり、その代わりにprops contractとして明示する必要が出た。

## shared propsの形

[`support/inertiaexp/inertiaexp.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/support/inertiaexp/inertiaexp.go) の `Share` は、全page共通の props を返す。中身は `locale`、`auth.user`、`appUrls`、`csrfToken`、`status`、`notice`、`noticeId`、shared `messages` である。

ここにもGo/Inertia境界の罠があった。匿名userをtyped nil mapへ入れると `{}` としてserializeされ、React側でtruthyに見える。`nil interface` として返し、JSONの `null` にする必要があった。小さいが、GoのnilとJSONのnull/undefined/objectの違いを意識しないと踏む。

`noticeId` は visual toast用である。連続したredirectで同じlocalized notice stringが返ると、React側ではprops値が変わらず再表示されないことがある。そこでserverが一意なIDをflashへ添え、ReactはIDの変化でtoastを出す。classicではHTMLが毎回描画されるので気にしなくてよかった「同じ文字列の再表示」も、React props diffの世界では設計対象になる。

## POSTはほぼ同じだが、完全に同じではない

mutation endpointsは再利用された。issue create/edit/delete、status toggle、comment create/edit/hide/unhide/deleteのPOST bodyは、Inertia `<Form>` からでも既存binderへ届く。`label_id[]` の配列形式もそのままである。

ただし「既存POSTをそのまま使った」だけでは UX が成立しない箇所があった。主なadapterは3種類ある。

### version conflictをinline errorへ返す

classicでは optimistic concurrency conflictは409 error pageだった。Inertia visitで同じ409を返すと、React clientにとってはmodalのようなerror pageとして見え、編集中フォームへ戻りにくい。そのため Inertia visitでは、issue editなら edit URLへ fragmentなしredirect-backし、`version` fieldへlocalized errorを乗せる。comment editなら detail URLへ戻り、form bagの `body` errorへ入れる。非Inertia callerでは従来どおり409を返す。

fragmentなしを選んだ理由も重要である。fragment付きredirectはInertia protocol上full reload相当になり、開いているform stateを失う。version conflictの意味は「最新をreviewせず上書きさせない」ことなので、inputとstale versionを残してinline errorを見せるほうが自然である。

### mutation成功時にflash noticeを返す

comment create、status toggle、comment hide/unhideでは、classicのSSE announcementに近い feedback をReactでも必要とした。Inertiaではredirect後のpage propsへ `notice` をflashする。`FlashNotice` はmessageだけでなく一意IDも返し、AppLayoutがvisual toastを出す。

ただし全mutationに同じ仕組みを使ったわけではない。comment edit/deleteとissue editはflash noticeを返さず、SSE generic announcementが唯一のconfirmed feedbackだったため、echo suppression対象から外す判断になった。通知の重複を消すことと、通知そのものを消すことは別である。

### SSE echo相関の cause tokenをwrite transactionへ通す

status toggleやcomment moderationでは、browser formが生成したopaque `cause` tokenをhidden inputで受け取る。actionはそれを `changes.cause` として nullable columnへ保存し、cross-process watcherがSSE JSONへ返す。Reactは自分が登録したtokenと一致するeventだけannouncementを抑制する。

ここで重要なのは、tokenがactor identityでもauthenticationでもないことだ。同じtab内のechoをdedupするだけのcorrelation metadataである。別windowはtokenを持たないのでexternal mutationとしてannounceされる。causeなしのzatu/API callerもexternalである。

この変更は小さく見えて、実はpersistenceへ手が入っている。`database/migrations` に `cause` column追加があり、`actions.CreateCommentWithCause` や `actions.SetIssueStatusWithCause` のような variantが増えた。InertiaのためにJSON APIを作らなくて済んだ一方で、UI feedbackのためにdomain change hint schemaへUI由来の相関情報が入った。これは再利用の無料さを修正する事実である。

## auth/workspacesはcoverage拡大だった

issues sliceがprotocol上の難所をほぼ含んでいたため、auth/workspacesは後からcoverageを広げる形で収まった。login/registerも既存POST/session auth/safe `next` を再利用する。GET側は old inputをpropsへ入れるが、passwordは再populateしない。workspace index/new/deleteも既存POSTを使う。

それでも個別差はあった。workspace indexのSSEはfragment fetchではなく `workspaces` propsのpartial reloadになる。last workspace削除はclassicが422 confirmation pageを返す特殊経路なので、Inertia visitではredirect-back + `errors.workspace` へ寄せた。optional fieldのold inputがnilで返るとReactへ `<nil>` が出るため空文字へ正規化する。delete confirmationのtrusted HTMLはserver側でargs escapingしてからReactへ渡す。

「protocolが通ればあとは同じ」ではなく、resourceごとの小さなerror semanticsを移す必要がある。ただし大きな設計変更はissues sliceで既に出ていた。

## ここまでの変化を所有者でまとめる

| 領域 | Laravel SSR | Inertia CSR prototype |
| --- | --- | --- |
| route path/name | server | server。変わらない |
| GET page assembly | template view model | props DTO。page assemblyは再利用 |
| rendering | `resources/views` のGo template | `resources/js/pages` のReact component |
| POST mutation | form POST + PRG | 同じendpointへInertia `<Form>`。成功時redirect |
| validation error | redirect-back + template error | redirect-back + props `errors` |
| fragment GET | `X-Partial` clientが利用 | Inertia clientは利用しない。classic比較用に残る |
| SSE | hint + fragment GET | hint + partial reload |
| markdown | goldmark + server HTML | markdown source + client renderer |
| URL | helper/templateがrender時に解決 | serverがpropsへ入れる |
| messages | template funcsがcatalog参照 | resolved stringをpropsへ入れる |

この表を見ると、「server側を再利用できた」は正しいが、「server側が変わらなかった」は正しくない。POST/action/modelは残ったが、GET handler、props DTO、message供給、error adapter、SSE causation、asset配信は増えている。Inertiaはbrowser専用JSON APIを不要にするが、serverを無変更にするわけではない。
