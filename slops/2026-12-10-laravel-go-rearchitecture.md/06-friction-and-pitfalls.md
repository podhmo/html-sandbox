# 摩擦と落とし穴

Laravel Go 化で面白いのは、framework が便利な点よりも、どこで既存 contract と衝突したかである。#158/#166 の docs にはかなり具体的な落とし穴が残っている。ここでは性質ごとに整理する。

## framework の便利機能が legacy contract を壊す系

### body parse と fallback

`route.Fallback` や通常の Laravel handler では、handler前に input parsingが走る。legacy API は malformed JSON に自分の JSON error contractを返すため、Laravel HTML 400へ変わると困る。fallback は `route.Handle("/{fallback...}", legacy)` にし、bodyを読まない standard handler経路にする必要があった。

これは単なる routing の話ではない。strangler migrationでは、未移行側の wire contract を framework の default behaviorから守る必要がある。

### middleware が static/cookie/CSRF に干渉する

fallback に Laravel web middleware をそのまま適用すると、静的ファイルへ session cookieが付き、tokenを知らない legacy POSTが CSRF で落ちる。`HandleCORS` の zero valueが `/api/*` を全 originに開き、`SpoofMethods` が `_method` で routing を変える問題もあった。

そのため strangler期間は fallback/compatibility/stateless endpointで `EncryptCookies` / `StartSession` / `ValidateCSRFToken` を明示的に外した。framework middlewareは「付けると安全」ではなく、何を所有するか決めて付け外しする必要がある。

### trailing slash と host checking

Laravel kernelは trailing slashを routing前に削るが、legacy muxは `/w/default/issues/` を 404 にする。互換を取る間は outer wrapperで trailing slash requestを legacyへ直送した。

production modeでは `APP_URL` と異なる hostを 400 にする。zatudanは operatorが `-addr` を決める self-hosted local appで、`httptest` は random portになるため、local mode + debug falseが適合した。framework の deployment前提とアプリの deployment前提が違う例である。

## form/input の摩擦

### `_old_input` が public API ではない

validation error + `X-Partial` では、form fragment を 422 で即時再描画する。このとき framework の redirect-back flashを使うと、次の full-page GETに rejected inputが一度残る。それを避けるため、必要 fieldだけを current-request-onlyに `Session.Now("_old_input", ...)` へ入れる workaroundになった。

これは便利だが internal key依存で、upstreamに公開 API が出たら置き換えたい摩擦として記録されている。framework の標準 contractと、app固有の partial rendering contractの隙間に落ちている。

### TrimStrings は git path を壊す

Laravelの `TrimStrings` middlewareは form inputを trimする。普通の title/body には便利だが、git のファイル名は byte-exact なので、末尾空白を含む `space.txt ` への行コメントが `space.txt` として扱われると実害になる。

対応は `TrimStrings{Except: []string{"path"}}` で field単位に除外することだった。framework docsに API があったため raw bodyを読み直す必要はなかったが、「文字列はtrimするもの」という一般化が効きすぎる典型例だった。

### repeated checkbox の wire format

legacy は `label_id` の repeated keyを読んでいた。Laravel input treeでは `label_id[]` が配列になる。HTMLフォームのwire formatが変わるため、template、validation、old input、checked helper、正整数以外を無視する conversion を同時に変える必要があった。

これは breaking change のように見えるが、browser内部の form wire formatであり、URLや JSON API の contractではない。browser HTML自体が server-renderedなので、サーバとformを同時に変えられる範囲の変更だった。

## view/template の摩擦

### view closure と named block

Laravel view closureは別 viewの `{{define}}` を借用しない。issues用に書いた comment actions blockを pullsから直接参照すると missing templateになる。共有するなら `resources/views/shared/comment_actions.html` のような独立 view fileにし、両側から参照する。

server-rendered viewsは `html/template` ベースとはいえ、テンプレート解決の closure semantics は framework依存である。Goの `html/template` の感覚だけで読むと外れる。

### nullable value と template truthiness

pull modelでは `Path` / `Line` / `HiddenReason` / `DiffSnippet` が nullable pointerになった。Go templateで pointerを `{{if}}` に使うと empty stringでも truthyなので、legacy template互換の semanticsを保つには `DiffSnippetValue` などの accessorが必要だった。

ORM modelを直接 templateへ出すと、JSON/wire用 DTO時代には見えなかった nullabilityが view semanticsに漏れる。model側に `Open()`、`Anchored()`、`Hidden()`、`Edited()`、`*Value()` accessorを足して対応した。

### model zero value と schema default

`model.Create` は zero valueを明示 INSERTするため、`version` の schema default `1` を zeroで潰すことがあった。`db:",default"` を付けて対応した。

plain struct model は code generationがなく分かりやすいが、schema defaultと zero valueの関係は自動では解決しない。framework導入後も schema invariantはアプリ側が理解している必要がある。

## error rendering の摩擦

### custom error rendererと validation redirect

migrated routeの 404/409/422/500 を legacy styled/localized error pageに寄せるため `web.Errors.Render` を使った。最初に全 errorを styled viewにしたところ、form validationの `InputError` まで styled 422になり、redirect-back + old input contractが壊れた。

解決は、`InputError` だけ custom rendererから nilを返して framework側へ戻すことだった。error page parityと validation flowは同じ status code 422でも別物である。

### custom render と error headers

custom Renderが responseを返すと、default error rendererによる `web.Error.Header` copyが走らない。CSRF mismatchの `X-CSRF-Error` headerが落ち得ることが分かり、custom responseへ headerを引き継いだ。

docsの custom Render例だけでは気づきにくい種類の落とし穴で、status/bodyだけでなく headerも error contractだった。

## persistence/auth の摩擦

### timestamp encoding

Laravel sqlite driverは `time.Time` を datetime textとして扱い、integer unix secondsを読まない。既存 DB conversionは可能でも、sessions以外の business timestamp、lease token、nullable timestamp、driver返却型の揺れを分類する必要があった。

特に pull merge reservationの `merging_at` は wall-clockではなく Unix nano lease tokenだった。これを datetimeへ変換すると意味が壊れる。tokenとexpiryへ分離したのは、frameworkに合わせるというより domain semanticsを正しく分解した例である。

### session table migration ordering

`session.CreateTable` は migration contextの application configを見て table名を決める。app construction前に全部の migrationを実行すると、default `sessions` を作って legacy tableと衝突する。domain baselineと framework/config依存 migrationを分ける必要があった。

migration frameworkを入れても、「いつ configが bindされるか」は migration semanticsの一部である。

### auth.Login に渡す model

login/register後に `auth.Login` へ渡す userは、`password` columnを含む実体でなければならない。store.Userから手組みした modelを渡すと password fingerprintが空になり、次requestで session invalidationされた。`model.Find` か actionが返す hash込み modelを渡す必要がある。

これは framework の session invalidationが正しく働いた結果で、表面だけ見ると「ログインできない」に見えるが、実際には model identityの渡し方の問題だった。

## git/file anchor の摩擦

### HTML id encoding

pull files pageの file anchorは、非英数字を全部 `-` へ潰していたため、`docs-api.md` と `docs/api.md` が同じ HTML idになった。非英数字 byteを `-xx` hex escapeし、`-` 自身も escapeする injective encodingに変えた。readableさは落ちるが、リンク一意性を優先した。

framework移行とは少し離れるが、Laravel route/view へ移したことで files pageを feature testし直し、reviewで実害として浮かんだ類の問題である。

## 落とし穴の傾向

これらを並べると、ほとんどは「Laravel Go が悪い」ではなく、frameworkの default と app固有 contractの境界だった。

- frameworkが inputを normalizeするか、アプリが byte-exactに扱うか
- frameworkが session/CSRFを所有するか、legacy/stateless endpointが所有するか
- frameworkの error rendererを使うか、appの localized styled pageを使うか
- model/schemaの zero/default/nullable semanticsを誰が守るか
- atomically commitすべき副作用と外部副作用をどう分けるか

#166の実装ログが長いのは、この判断を resourceごとに何度も行ったからである。laravel-go らしい構成とは、frameworkに全てを任せることではなく、frameworkの所有物とappの所有物を明示することだった。

次: [残った境界と、この変化の意味](#07-boundaries-and-meaningmd)
