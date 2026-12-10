# 1つのリクエストで追う before/after

ここまでの構造論だけだと、「結局コードはどう変わったのか」が見えにくい。そこで issue create と login を例に、元のコードから #166 後のコードまでを追う。引用は読みやすさのため途中を省いた excerpt で、正確な全体像はリンク先のファイルを見てほしい。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="6 -4 682.5 334" width="683" height="334" role="img" aria-label="issue create の mutation path が、net/http mux と internal/web handler から internal/store へ直接行く形から、Laravel routes・handlers/issues.Store・actions.CreateIssue・response contract という分かれた所有関係へ変わった対比図">
<text x="16" y="18" font-size="12" fill="currentColor" opacity="0.7">POST /w/{workspace}/issues — before</text>
<rect x="20" y="42" width="86.45" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="63.225" y="63" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">HTML form</text>
<rect x="176" y="42" width="104.6" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="228.3" y="63" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">net/http mux</text>
<rect x="340" y="42" width="142" height="42" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="411" y="56.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/web handler</text>
<text x="411" y="69.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">parse + validate</text>
<rect x="542" y="42" width="136.5" height="42" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="610.25" y="56.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">internal/store</text>
<text x="610.25" y="69.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">write + change hint</text>
<path d="M109.45 63 L173 63" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M164 67.05 L173 63 L164 58.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M283.6 63 L337 63" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M328 67.05 L337 63 L328 58.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M485 63 L539 63" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M530 67.05 L539 63 L530 58.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="462" y="34" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">one transaction</text>
<text x="340" y="102" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.65">303 or 422 HTML</text>
<text x="16" y="150" font-size="12" fill="currentColor" opacity="0.7">POST /w/{workspace}/issues — after PR166</text>
<rect x="20" y="174" width="92.5" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="66.25" y="188.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">HTML form</text>
<text x="66.25" y="201.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">+ csrfField</text>
<rect x="176" y="174" width="103.5" height="42" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="227.75" y="188.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">routes/web.go</text>
<text x="227.75" y="201.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">issues.store</text>
<rect x="340" y="174" width="147.5" height="42" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="413.75" y="188.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">handlers/issues.Store</text>
<text x="413.75" y="201.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">ValidateInto</text>
<rect x="510" y="154" width="153" height="42" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="586.5" y="168.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">actions.CreateIssue</text>
<text x="586.5" y="181.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">model + labels + hints</text>
<rect x="340" y="246" width="114.5" height="42" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="397.25" y="260.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">303 PRG</text>
<text x="397.25" y="273.5" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">or fragment/422</text>
<path d="M115.5 195 L173 195" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M164 199.05 L173 195 L164 190.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M282.5 195 L337 195" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M328 199.05 L337 195 L328 190.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<path d="M489.74222795605095 193.00690848351024 L507.75777204394905 176.99309151648976" fill="none" stroke="#00A876" stroke-width="1.6"/><path d="M503.7217617230573 185.99937380662786 L507.75777204394905 176.99309151648976 L498.340414628535 179.9453583252902" fill="none" stroke="#00A876" stroke-width="1.6"/>
<path d="M412.30424375068355 218.62864772602995 L398.69575624931645 243.37135227397005" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/><path d="M399.48435056712543 233.533638159303 L398.69575624931645 243.37135227397005 L406.58169942740625 237.4371800324575" fill="none" stroke="currentColor" stroke-width="1.4" stroke-dasharray="4 3"/>
<text x="466" y="166" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">domain transaction</text>
<text x="456" y="232" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.65">HTTP contract</text>
<text x="20" y="318" font-size="10" fill="currentColor" opacity="0.6">solid arrows are the mutation path; the dashed arrow is response selection</text>
</svg>
```

## issue create: 元のコード

元の [`internal/web/issues.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/main/internal/web/issues.go) では、handler が form parsing、validation、view model組み立て、store call、redirect まで持っていた。

```go
func (h *handler) createIssue(w http.ResponseWriter, r *http.Request, ws *store.Workspace) {
    if !h.parseForm(w, r) {
        return
    }
    in, errs := validateIssueInput(r)
    if errs.any() {
        labels, err := h.store.ListLabels(r.Context(), ws.ID, store.KindLabelIssue)
        if err != nil {
            h.internalError(w, r, err)
            return
        }
        h.r.renderIssueForm(w, http.StatusUnprocessableEntity,
            newIssueFormPage(r, ws, msgFor(r).NewIssue,
                "/w/"+ws.Slug+"/issues", msgFor(r).CreateIssue,
                in, labels, errs), localeFromContext(r.Context()))
        return
    }
    id, err := h.store.CreateIssue(r.Context(), ws.ID, in, authorIDFromContext(r.Context()))
    if err != nil {
        h.internalError(w, r, err)
        return
    }
    redirectSeeOther(w, r, issueURL(ws, id))
}
```

ここでの主役は `*http.Request` と `http.ResponseWriter` で、validation error は handler が同じ form を 422 render する。old input は `in` を view modelへ戻すことで実現している。form field名や repeated checkbox の解釈、workspace scope、store call、redirect が同じ関数に近い。

この形は framework なしアプリとしては自然だが、責務の境界はコード上の習慣でしかない。どこまでが HTTP input で、どこからが domain write かは、読む人が関数名と文脈から判断する。

## issue create: #166 後の handler

#166 後の [`handlers/issues/issues.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/handlers/issues/issues.go) では、handler は HTTP exchange の要約に近づく。

```go
func Store(r *lweb.Request) *lweb.Response {
    base, err := workspacePage(r)
    if err != nil {
        return workspace.Error(err)
    }
    form := issueInput{lang: i18n.StateFrom(r.Context()).Lang}
    if err := r.ValidateInto(&form); err != nil {
        if res := createFormInvalid(r, partial.ValidationInputError(err), form); res != nil {
            return res
        }
        return lweb.Fail(err)
    }

    var authorID int64
    if base.User != nil {
        authorID = base.User.ID
    }
    input := form.actionInput()
    issue, err := actions.CreateIssue(r, base.Workspace.ID, input, authorID)
    if err != nil {
        return workspace.Error(err)
    }

    detailURL, err := issueDetailPath(r, base.Workspace.Slug, issue.ID)
    if err != nil {
        return lweb.Fail(err)
    }
    var res *lweb.Response
    if partial.Wants(r) {
        res = lweb.View("issues.form", issueFormPage{
            Base: base, Input: input, DetailURL: detailURL,
        }).Fragment("issue-created")
    } else {
        res = lweb.Redirect(detailURL).WithStatus(http.StatusSeeOther)
    }
    return draft.WithCookie(res, form.DraftKey)
}
```

変わったのは framework 名だけではない。それぞれの役割が別の名前を持つ。

- route model/workspace layout は `workspacePage` と support loader
- input decode/validation は `r.ValidateInto(&form)`
- domain write は `actions.CreateIssue`
- route URL は `routepath.Path`
- no-JS と partial の response 分岐は `partial.Wants`
- draft cleanup cookie は `draft.WithCookie`

handler はまだ小さくない。しかし読む順番が HTTP の話になっている。validation、domain transaction、response contract が別 owner になった。

## issue create: #166 後の action

domain write は [`actions/issues.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/actions/issues.go) にある。

```go
func CreateIssue(ctx context.Context, wsID int64, input IssueInput, authorID int64) (*models.Issue, error) {
    return db.TransactionValueWithAttempts(ctx, 3, func(ctx context.Context) (*models.Issue, error) {
        issue := &models.Issue{
            Title: input.Title,
            Body: input.Body,
            Status: models.IssueStatusOpen,
            AuthorID: nullableID(authorID),
        }
        workspace := &models.Workspace{ID: wsID}
        if err := model.CreateRelated(ctx, workspace, "issues", issue); err != nil {
            return nil, err
        }
        if err := replaceIssueLabelLinks(ctx, issue.ID, wsID, input.LabelIDs); err != nil {
            return nil, err
        }
        if err := RecordChange(ctx, liveupdates.Change{
            Topic: liveupdates.IssuesTopic, Kind: liveupdates.KindNew, Target: issue.ID,
        }); err != nil {
            return nil, err
        }
        if err := RecordChange(ctx, liveupdates.Change{
            Topic: liveupdates.WorkspacesTopic, Kind: liveupdates.KindEdit, Target: wsID,
        }); err != nil {
            return nil, err
        }
        return issue, nil
    })
}
```

元々この atomicity は `internal/store.CreateIssue` の中にあった。見え方としては、store method が action function に変わっただけに見えるかもしれない。しかし owner が違う。`internal/store` は schema/CRUD/session/seed の巨大な implementation だったが、こちらは issue write の domain operationだけを持つ。model/query-builder/transaction は framework で、change hint は app固有 contractである。

## form template: error/old input/CSRF が framework contract へ移った

元の issue form は `.Errors.Title` を handler 側 view modelから受け取っていた。#166 後の [`resources/views/issues/form.html`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/resources/views/issues/form.html) では、Laravel session flash と view helperが絡む。

```html
<form method="post" action="{{.Action}}" class="card issue-form" novalidate data-partial data-partial-mode="replace" data-partial-target="#issue-form-content" data-partial-draft-key>
  {{csrfField}}
  {{if .Input.ExpectedVersion}}<input type="hidden" name="version" value="{{old "version" .Input.ExpectedVersion}}">{{end}}

  <input type="text" id="f-title" name="title" value="{{old "title" .Input.Title}}" ...>
  <textarea id="f-body" name="body" ...>{{old "body" .Input.Body}}</textarea>

  <input type="checkbox" name="label_id[]" value="{{.ID}}"{{if checked "label_id" .ID $.Input.LabelIDs}} checked{{end}}>
</form>
```

ここには3つの変化が重なっている。

1. CSRF token が form に入った
2. validation error後の値は server-side view modelの二重返しではなく、frameworkの old input経路に乗った
3. repeated checkboxは `label_id[]` になった

見た目の HTML はほぼ同じでも、form state の所有者が変わっている。

## login: 元のコード

元の login は `internal/web/auth.go` で、handler が入力検証、credential check、session row作成、cookie発行、redirectを行っていた。sessionは legacy users/sessions schemaに乗り、passwordは Argon2idだった。

概念としては次の形である。

```go
user, err := h.store.AuthenticateUser(r.Context(), name, password)
if errors.Is(err, store.ErrInvalidCredentials) {
    time.Sleep(failedLoginDelay)
    // vague error
}
token, err := h.store.CreateSession(r.Context(), user.ID, sessionTTL)
setSessionCookie(w, token)
http.Redirect(w, r, next, http.StatusSeeOther)
```

これはこれで単純だが、framework の session/auth/CSRF と併存すると ownership が曖昧になる。#158 はこの状態を意図的に保った。

## login: #166 後のコード

#166 後の [`handlers/auth/auth.go`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/1796783595-laravel-go-rearchitecture/handlers/auth/auth.go) では、validation、credential verification、login session発行が分かれる。

```go
func Login(r *lweb.Request) *lweb.Response {
    form := loginInput{lang: i18n.StateFrom(r.Context()).Lang}
    if err := r.ValidateInto(&form); err != nil {
        return lweb.Fail(err)
    }
    next := authflow.SafeNext(form.Next)

    user, err := actions.AuthenticateUser(r, form.Name, form.Password)
    if errors.Is(err, actions.ErrInvalidCredentials) {
        time.Sleep(authflow.FailedLoginDelay)
        return lweb.Invalid("name", uimessages.MessageText(form.lang, "AuthLoginFailed"))
    }
    if err != nil {
        return lweb.Fail(err)
    }

    if err := laravelauth.Login(r, user, form.Remember); err != nil {
        return lweb.Fail(err)
    }
    return lweb.Redirect(next).WithStatus(http.StatusSeeOther)
}
```

`actions.AuthenticateUser` は framework `auth.Validate` を先に試し、bcrypt userならそれで返す。legacy Argon2id hashだけの userなら独自 verifierで確認し、成功時にbcryptへ移行する。`laravelauth.Login` へは `password` columnを含む実際の modelを渡す。ここには重要な pitfall があって、store.Userから手組みした modelを渡すと password fingerprintが空になり、次 requestで session invalidateされることがあった。

つまり、見た目は `login` が短くなったのではなく、次のように owner が分かれた。

- form validation: Laravel validation
- credential check/hash migration: `actions.AuthenticateUser`
- browser session issuance: Laravel auth
- remember token rotation: framework guard
- safe redirect: app support

## 変わらなかった response contract

ここまで変えても、browser から見た基本 contract は変わっていない。form POSTは no-JSなら redirect/PRGで完結し、`X-Partial` では server-rendered fragmentが返る。SSEは invalidation hintだけを流し、HTMLは fragment endpointから再取得する。markdown editor、draft cleanup、leave guard、copy markdown、speculation rules、CSPの方針は残っている。

この「内側の owner を大きく変えたが browser contractは保つ」という非対称こそ、リアーキテクチャの価値である。ユーザー画面を作り替えずに、コードの住み方だけ framework applicationへ近づけている。

次: [摩擦と落とし穴](#06-friction-and-pitfallsmd)
