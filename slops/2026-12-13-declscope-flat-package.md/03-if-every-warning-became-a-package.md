# すべての warning を信じて package 構成まで変えたらどうなるか

## 前提を分ける

まず重要な前提がある。declscope 自身は package split を推奨していない。boundary は flat package の中で所有権を見せるルールである。したがって「全 warning を package split に変換する」には、もう1つ強い前提を足す必要がある。

その前提とは、declscope の namespace はすべて本来 package であるべきだ、という仮定である。これは declscope の主張ではない。ここから先は反実仮想である。

## 素朴な feature package split は成立しない

最初に思いつくのは、issue、discussion、label、workspace、pull ごとに package を作る形である。

```text
internal/issue
internal/discussion
internal/label
internal/workspace
internal/pull
```

しかし zatudan の現実には、この形がすぐ壊れる。同じ feature が Web、API、CLI の3層にまたがっているからである。`internal/issue` に web handler、API handler、CLI command を全部入れると、その package は `html/template`、HTTP transport、CLI output、gitrepo、store の全てへ依存する。feature ではなく layer をまたいだ巨大 package に戻る。

反対に layer ごとに分けると、次のようになる。

```text
internal/webcore
internal/webfeature/issue
internal/webfeature/discussion
internal/webfeature/label
internal/webfeature/workspace
internal/webfeature/pull

internal/apicore
internal/apifeature/issue
internal/apifeature/discussion
internal/apifeature/label
internal/apifeature/workspace
internal/apifeature/pull

internal/clicore
internal/clifeature/issue
internal/clifeature/discussion
internal/clifeature/label
internal/clifeature/workspace
internal/clifeature/pull
```

issue comment を独立させるかは悩ましい。zatudan では issue comment は issue lifecycle と強く結び付き、discussion comment は thread/reply model を持つ。素直には `issue` と `discussion` の中に入る。label は cross-cutting だが、管理画面と picker があるので独立しやすい。workspace は resource である一方、scoping middleware として全 feature に効く。ここは package 名だけでは解けない。

## composition root は framework 化する

package split後の最大問題は cycle である。feature package は render/transport/scope を使いたい。core package は feature を route に登録したい。そのままだと相互 import になる。

これを避けるには、core が feature を知らない形にする必要がある。たとえば `cmd/zatudan` か別の composition package が全部を import して配線する。

```text
cmd/zatudan
  imports internal/webcore
  imports internal/webfeature/issue
  imports internal/webfeature/discussion
  imports internal/webfeature/pull
```

このとき feature package は registration 関数を export する。

```go
func Register(mux *http.ServeMux, deps webcore.Deps)
```

または route table を返す。

```go
func Routes(deps webcore.Deps) webcore.RouteTable
```

`webcore` は `Deps`、middleware、renderer、error handling を提供する。API と CLI でも同じ形になる。つまり composition root は「全部を知っている大きなファイル」ではなく、「feature registry を受け取る小さな framework」になる。

これは整理に見えるが、無料ではない。今は同じ package 内で済む handler state、renderer method、scope helper、URL helper を、cross-package contract として export する必要がある。flat package の shared 注釈が、そのまま public-in-repo API へ変わる。

## renderer がいちばん難しい

Web でいちばん難しいのは renderer である。現在は `render.go` が typed method を持ち、`renderIssueForm` のような method が `issueFormPage` を compile-time に結び付けている。page model は feature file に残っている。

package splitすると、この関係は簡単には保てない。

| 選択肢 | 結果 |
| --- | --- |
| renderer core が feature page model を import する | core → feature dependency になり、core が全 feature を知る。registration 抽出前に逆戻りする |
| feature が renderer core の generic execute を呼ぶ | type-safe な typed render method を失い、template 名と data の対応が文字列になる |
| page model を render core に集める | 画面構造の所有権が feature から離れる。今回採らなかった central model 案になる |
| feature が自分の renderer を登録する | plugin/registry 機構が必要になる。柔軟だが framework 化が進む |

つまり package split を徹底すると、現在の typed renderer は保ちにくい。framework 的な registry、generic rendering、code generation、あるいは型安全性を犠牲にした template dispatch のどれかを選ぶことになる。

## test helper は専用 package に溢れる

flat package では、test fixture は unexported/shared のまま同じ package の test から使える。package split後は別 package の test からは使えない。再利用したければ test-only helper を production package から export するか、専用 test helper package に置く必要がある。

```text
internal/webtest
internal/apitest
internal/clitest
internal/storetest
```

`storetest` は既にあるが、これが全 layer に増える。特に Web の `fakeStore` のような大きな test implementation は、package split後に各 feature test で必要になる。`webtest` が太り、そこへ依存しない feature testは細かい fake を持つか、結局 `webtest` が第二の shared infrastructure になる。

これは悪いだけではない。test contract が明確になる。ただし「今は test file に置けるもの」を cross-package API にする cost は大きい。

## storybook はさらに難しい

現在の storybook は同じ package の内部へ踏み込めることを利用している。`story_pages.go` は renderer method、page model、fixture helper を直接呼び、`cmd/storybook` は exported `Story*` を interpreter で発掘する。

package split後はどちらかになる。

1. storybook が各 feature package の中に分散する
2. renderer/page model/fixture を storybook 用に export する
3. storybook専用の composition package が全 feature を import する

1は発掘と navigation が複雑になる。2は production API が storybook のために膨らむ。3は composition package が全 feature の内部契約を知り、今回解消した集中を別 layer で復活させる。

ここでも、flat package は偶然の省略ではなく、storybookの内部再現性を安く保つ仕組みだったことが分かる。

## domain/store はどうなるか

`store` もさらに分けようとすると、domain model と SQLite implementation を分けたくなる。

```text
internal/domain
internal/store
internal/storetest
```

`domain` に `Issue` / `Discussion` / `Comment` / `Label` / `Workspace` / `PullRequest` と validation を置き、`store` は SQLite persistence implementation にする。API/Web/CLI は domain type に依存し、SQLite detail には依存しない。

これは classical な layered architecture としては読みやすい。ただし zatudan は小さい app なので、現状の `store` は domain type と SQLite implementation の両方を持つことで indirection を減らしている。分けると interface か repository abstraction が必要になり、query の形まで抽象化しないと実質的に `store` へ素通しする。

declscope の warning だけからは、ここまで分けるべきかは決まらない。これは persistence abstraction をどこまで育てるかという別の設計判断である。

## 最終的に似てくる構造

かなり強く進めると、形はおそらくこうなる。

```text
cmd/zatudan/                  web+api composition root
cmd/zatu/                     cli composition root

internal/domain/              domain types and validation
internal/store/               SQLite implementation
internal/storetest/           store behavior contracts
internal/gitrepo/             git operations

internal/webcore/             mux, middleware, transport, render spine
internal/apicore/             bearer auth, JSON, error, DTO spine
internal/clicore/             flags, runtime, output spine

internal/webfeature/issue/
internal/webfeature/discussion/
internal/webfeature/pull/
internal/apifeature/issue/
internal/apifeature/discussion/
internal/apifeature/pull/
internal/clifeature/issue/
internal/clifeature/discussion/
internal/clifeature/pull/

internal/webtest/
internal/apitest/
internal/clitest/
```

さらに registration cycle を避けるために、次のどれかが必要になる。

- composition root が feature registry を受け取る
- feature が自分で mux へ登録する exported entrypoint を持つ
- code generation で route table を作る
- template/render dispatch を文字列か generic interface にする

つまり、単に package が増えるのではなく、小さな application framework が生まれる。Laravel-ish skeleton の `routes/handlers/actions` に近づく部分もあるが、Go の type-safe renderer と test fixture を保つには、かなり explicit な配線が必要になる。

## それでも今回 package split をしなかった理由

package split は依存をコンパイラが強制する点で強い。しかし今回の warning の多くは、package boundary が必要だったことを示していなかった。同じ package でよいが、feature implementation と shared infrastructure の住所が曖昧だったことを示していた。

実際、flat package のままでも次は達成できた。

- composition root は feature registration だけを知る
- feature handler は private に残る
- shared infrastructure は file 単位で明示される
- test fixture は同じ package で共有できる
- storybook は renderer internals を使って高精細な fixture を作れる
- API/Web/CLI の型付き内部 contract を export しすぎない

逆に package split は、これらを得る代わりに framework 化、exported API 増加、test helper package、storybook 配線を要求する。コスト度外視でも「できる」が、構造が良いとは限らない。

## 反実仮想から分かること

全 warning を package split まで進めると、declscope が見せた namespace は package ではなく plugin/module boundary になる。ただし、その境界を支えるには registration、rendering、testing、storybook のための仕組みが必要である。

つまり warning を全部信じるなら、正しい帰結は「package を増やせ」ではない。「所有権 boundary を支える runtime/compile-time の仕組みを用意しろ」である。flat package のまま file と symbol を調整した今回の形は、その仕組みを最小限にした答えだった。
