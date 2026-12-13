# static JSの仕事はReact stateとの戦いへ変わった

classic zatudan のfrontendは小さい ES modules による progressive enhancement だった。markdown preview、quick label filter、client validation、partial form submit、SSE hintによるfragment refetchなどが、server-rendered HTMLの上に乗る。DOMの正はserver HTMLで、JSはそれを少し便利にする。

Inertia + Reactではこの上下関係が逆転する。ReactがDOMを持ち、serverはpropsを送る。したがって、同じ UX を再現するだけでも「DOMを捕まえて書き換える」話ではなく、「どのstateをReactが持ち、どのタイミングでserver truthへ同期するか」の問題になる。

## app.tsxは小さいが意味は大きい

[`resources/js/app.tsx`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/js/app.tsx) はほぼ upstream skeletonの形である。

```tsx
import { createInertiaApp } from '@inertiajs/react';
import { ensurePoliteRegion } from './lib/announce';

ensurePoliteRegion();

void createInertiaApp({
    serverHead: true,
    progress: { color: '#2563eb' },
});
```

短いが、ここで browser runtimeの所有権が移る。`createInertiaApp` が `resources/js/pages/**/*.tsx` から component名を解決し、initial `data-page` からReact treeを起動する。以後の `<Link>` や `<Form>` による遷移もInertiaが管理する。

`ensurePoliteRegion` は frontend polish として追加された polite live regionで、SSE announcementをvisual toastがない時でも screen readerへ渡す。classicでもsmall scriptsにaccessibility配慮はあったが、React化後はDOM位置やcomponent lifecycleに合わせて再設計する必要がある。

## AppLayoutはtemplate layoutの置き換えだが同じではない

[`resources/js/layouts/AppLayout.tsx`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/js/layouts/AppLayout.tsx) は classic layout相当である。header、auth user、workspace link、login/register/logout、locale切替、notice toast、main regionを描く。

Inertia coverage内の navigationには `<Link>` を使う。逆に coverage外や POST logoutのような箇所は plain `<a>` や手動formになる。これは単なる未実装ではなく、どこまでをInertia pageとして扱うかの境界を表している。discussionsやlabelsは vertical slice外でclassic routeへ落ちるため、Inertia partial visitへ入れない方が安全である。

notice toastにもReact特有の論点がある。serverは `notice` と `noticeId` をflashする。ReactはIDが変わった時だけtoastを出し、同じIDへのpartial reloadで何度も出さない。Go templateの worldではresponseごとにDOMが作られるので、この種のdedupは不要だった。React treeが生き続ける世界では「表示する文字列」と「この通知を一度表示したか」を分ける必要がある。

## FormとLinkが小さいES moduleの代わりになる

Issue一覧の [`resources/js/pages/Issues/Index.tsx`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/js/pages/Issues/Index.tsx) では、filter formが `<Form method="get">`、status tabsやpagination、label chipが `<Link>` になる。URLにはqueryが残るので、filter状態はshareableなままである。

ここで重要なのは、Inertia化によって URL driven でなくなるわけではないことである。server routeが存在し、GETは同じpath/queryを持ち、linkはhrefを生成済みpropsから得る。違うのは、click後にfull document reloadではなくInertia visitになる点だけである。

`<Form>` はPOST時にCSRF hidden inputを含められる。validation errorはserver redirect-back後のprops `errors` として返り、component内で表示する。browser native validationとは別に、`:user-invalid` 相当のUIをReact側で組み立てる必要がある。classic scriptsのclient validationをそのまま貼り付けるのではなく、controlled/uncontrolled input、error bag、pending状態に合わせて再構成する。

## editor previewはlocal stateへ移った

[`resources/js/pages/Issues/Form.tsx`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/js/pages/Issues/Form.tsx) では、issue title/bodyとlabel選択を `<Form method="post">` で送る。hidden inputには `version` と `draft_key` が入る。edit時は `draft_key` に expected versionを含め、別版のdraftを混ぜない。

Markdown previewはserver `/preview` への debounce POSTではなく、`MarkdownEditor` 内で `@tanstack/markdown` 系の rendererを使う。これにより入力中のpreviewはnetworkなしで更新される。ただし、表示本体と同じcomponentを使えるかは重要で、初版では preview専用 rendererと detail rendererで差が出やすかった。最終的には `IssueMarkdown` を共通利用する方向へ寄せられた。

ここでも「server APIを増やさない」が効いている。preview APIを新設せず、renderingそのものをclientへ移した。一方で server Markdown rendererとのparity問題が生まれる。それは次章の主題である。

## draft restoreはDOMイベントではなくReact lifecycleになった

classic zatudanにはlocalStorage draftがあり、validation error後や通信失敗後に入力を復元する仕組みがあった。Inertia版でも `draft_key` は残るが、実装はform DOMへ後付けするscriptではなく、React componentと `<Form>` lifecycleに埋め込まれる。

成功時にはserverがdraft cleanup cookieを返し、React effectが `clearPostedDraft()` を実行する。version conflictやvalidation errorではold inputがserver propsとして返るが、local draftとの優先順位も考える必要がある。特にeditでは `version` をdraft keyに含めないと、古いversion向けdraftが新版へ誤用される。

これは小さい機能に見えて、state ownershipが変わったことをよく示している。classicでは「form DOMに値を戻す」。Inertiaでは「server props、React state、localStorage、cookie cleanupのどれが優先か」を決める必要がある。

## inline editはSSE partial reloadと衝突する

最も分かりやすい衝突が comment inline editだった。issue detailの [`resources/js/pages/Issues/Show.tsx`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/js/pages/Issues/Show.tsx) では、編集開始時に `editVersion` をReact stateへ固定する。

```tsx
const [editVersion, setEditVersion] = useState<number | null>(null)
```

なぜ必要か。hidden `version` を server propsから毎回読むと、SSE partial reloadで `comments` propsが更新された瞬間に、開いている編集formのhidden versionも最新へ変わる。すると、他人が先に更新したcommentを見ていないのに、最新versionを持ったままPUTしてしまい、optimistic concurrency conflictが発生しない。

つまり「serverから最新propsが来る」ことは常に正しいわけではない。編集中formが捕捉した対象versionは、そのformの意味の一部である。Inertia partial reloadが新鮮なpropsを届けても、編集formだけは開始時点のversionを保持しなければならない。classic fragment refetchではform DOMが置き換わると入力が消える問題はあったが、少なくともhidden versionだけ勝手に更新されて衝突検知を無効化することはなかった。

## SSEは残ったが消费方法が変わった

SSE endpointはInertia modeでも残った。serverが送るのは内容ではなく `issues`、`comments`、`workspaces` などの invalidation hint である。変わったのはclient側で、fragment endpointをGETしてDOMを差し替える代わりに、`router.reload({ only: [...] })` で必要なpropsだけを再取得する。

[`resources/js/lib/page.ts`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/js/lib/page.ts) の `useEventSourceInvalidation` は、tabがvisibleな時だけ `EventSource` を開き、hiddenでは閉じる。error後はlost stateを持ち、reconnect後にreloadして欠損を回復する。短時間に複数hintが来てもcoalesceし、`only` keyで必要なpropsだけを取る。

`only` は単純な配列だが意味が大きい。issue listなら `issues`、`pagination`、`filter`、`labels` だけを取り、`status` やshared propsを毎回送り直さない。issue detailなら `issue`、`comments`、`hideReasons`、URL群などを対象にする。payload比較では issue listの `issues` only partial reloadが1,444 bytesで、X-Inertia full page JSONの3,968 bytesより小さい。classic fragmentの3,204 bytesとも比較できる数字である。

ただし、ここで言う「小さい」は初回全体costを消さない。Inertia modeでは初回にJS assets合計が数百KB必要で、classic embedded staticとは桁が違う。partial reloadの効率はprotocolの長所だが、全体的な軽さではない。

## announcementはprops diffではなくsemantic eventになる

SSE hintを受けてreloadするだけでは、「何が起きたか」をユーザへ伝えられない。`useEventSourceInvalidation` は reload前後のsnapshotを比較し、issue edit、status change、comment追加などを推定してannounceする。

自分のmutationはannounceしない方がよい。そこで `<Form>` には hidden `cause` を入れ、Reactは自分が生成したtokenを `ownMutationCausesRef` に登録する。serverがそのtokenをchange recordへ保存し、SSE eventへ返した場合だけ、自分のecho announcementをsuppressする。

ここで注意したいのは、SSEのannouncementがvisual notificationの唯一系ではないことである。redirect後のflash `notice` はserver起因のconfirmed feedbackで、SSE announcementは他人や非Inertia callerの変更も拾うlive feedbackである。重複を消すために全SSEを消すと、結局「何も言わないUI」になる。実装中も、hide/unhide/comment edit/deleteで通知が消えすぎる問題があった。最終的には、echoを消す対象とgeneric announcementを残す対象を分けた。

## error bagはformごとのidentityになる

issue detailには複数formがある。comment create、inline edit、delete、hide/unhide、status toggle、issue editリンクである。validation errorを単純な `errors` へ入れると、どのformのエラーか分からない。Inertiaではerror bagを使い分けられるため、inline editでは `_form` hidden inputと `<Form errorBag={editBag}>` を使う。

この辺りは server-side templateではあまり意識しなくて済んだ。HTML responseが一度に決定的に描画されるため、エラー位置はtemplate分岐で表現できた。Reactでは複数formが同時に生き、partial reloadでpropsだけが更新される。form identityを明示しないと、errorが別のtextareaへ見える。

## confirm dialogはbrowser nativeの方へ寄った

classicでは destructive action に対してserver-generated confirmation pageやsmall scriptsがあった。Inertia版では共有 `ConfirmDialog` と native `<dialog>` を使う。これは悪い方向ではない。むしろ modern web guidanceに沿っている。

ただし、ここでもserver HTML authorityは失われる。confirm文やaction URLはserver propsとして渡し、Reactがdialog stateを管理する。back/forward、focus restore、Escape closeなどのaccessibility確認はReact component testやbrowser testで見る必要がある。Go templateの静的HTMLとして確認するだけでは済まない。

## React化で増えた設計問い

この章の話を1行で言うと、Inertia prototypeでは「server-driven navigation」を保ちながら「client-owned DOM」を得た。その結果、次の問いが新しく現れた。

- server propsとReact local stateのどちらが正か
- partial reloadで上書きしてよいstateと、form lifetime中は固定すべきstateは何か
- flash notice、SSE announcement、visual toast、polite live regionの役割分担は何か
- localStorage draft、server old input、validation error、version conflictの優先順は何か
- error bagやhidden `_form` でform identityをどう表すか
- SSE hintをどのprops reloadへ変換するか
- 自分のmutation echoをどう識別するか

これらはReactだから難しいのではない。古典的SSRではdocument reloadとHTML fragmentが曖昧に解決していた問題が、stateが生き続けるclient runtimeでは明示的な設計になる。Inertiaがserver側を残してくれるのは大きいが、browser側はSPAに近い設計責任を負う。
