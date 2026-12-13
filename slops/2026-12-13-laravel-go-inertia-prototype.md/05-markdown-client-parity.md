# Markdown renderingはserverからbrowserへ移った

Markdownは今回の差分で特に面白い。Inertia化の主題は画面遷移だが、zatudanでは issue/comment body がMarkdownなので、rendering ownerも動く。classic productionではgoldmarkがserver側でHTMLへ変換し、hard wrapや `#N` issue linkを作る。Inertia CSR-onlyでは markdown sourceをpropsで送り、browserのReact rendererがHTML相当のtreeを作る。

## なぜserver HTMLを残さなかったのか

移行期間なら、serverでgoldmark renderingした `bodyHtml` をpropsへ入れる選択肢はある。初期調査でも strangler path として検討された。しかし最終方針はclient-side rendererを正にすることだった。

理由は2つある。

1. editor previewと表示本体でrendererが違うと、投稿前と投稿後で見え方が変わる
2. server rendererとclient rendererの二重実装を長く残すと、Markdown拡張を2箇所で追う必要がある

CSR-onlyを許容するなら、client rendererを正にしてpreviewとdetailで共有するほうが単純である。ここでも Inertia化は単独の変更ではなく、Markdownのownerをbrowserへ移す判断を誘発した。

## 移った先は @tanstack/markdown + custom extensions

client rendererは [`resources/js/components/Markdown.tsx`](https://github.com/podhmo/go-classic-mpa-sample/blob/devin/inertia-csr-prototype/resources/js/components/Markdown.tsx) にある。`@tanstack/markdown` を使い、CommonMark/GFMの基本に加えて zatudan固有の拡張を載せる。

例えば `#123` のissue referenceは custom inline parserである。

```ts
const issueReferences = (issueURLTemplate: string): MarkdownExtension => ({
    name: 'issue-references',
    inlineParser: {
        markers: '#',
        parse({ source, index, inLink }) {
            if (inLink) return undefined
            const before = index === 0 ? '' : source[index - 1]
            if (before && /[\w#]/.test(before)) return undefined
            const match = /^#([0-9]+)/.exec(source.slice(index))
            if (!match) return undefined
            return {
                length: match[0].length,
                node: {
                    type: 'link',
                    href: issueURLTemplate.replace('__ID__', match[1]),
                    children: [{ type: 'text', value: match[0] }],
                },
            }
        },
    },
})
```

goldmark側の挙動に合わせ、word内部やlink内部ではlink化しない。URLはserverが `issueUrlTemplate` として渡し、`__ID__` をclientが置き換える。これにより routing knowledgeをReactへ複製せずに済む。

hard wrapも server parityに合わせた inline transformとして実装された。single newlineを visual breakとして扱うため、inline ASTを走査し、条件付きでbreak nodeへ変換する。ただし既存inline codeやlink textの中まで無条件に変えると壊れるので、対象nodeを絞る必要がある。Markdown rendererの差は、tableやstrikethroughのような大きな機能だけでなく、改行1つの解釈にも出る。

## previewとdetailを同じcomponentへ寄せた

Inertia化で嬉しいのは、入力中previewがserver roundtripなしで更新されることである。しかし preview rendererとdetail rendererが別だと意味が薄い。初版では `MarkdownEditor` 内previewと `IssueMarkdown` の詳細表示で、extension適用やURL templateの扱いがずれる余地があった。

最終的には issue/comment rendering用の `IssueMarkdown` を共有し、editor previewも同じpipelineを通す方向になった。これにより、少なくともclient worldでは「書いた時に見えるもの」と「保存後に見えるもの」が同じ rendererになる。server `/preview` endpointはInertia clientから不要になり、classic比較用として残る。

## raw HTMLは表示しない方向へ寄った

classicのgoldmark rendererでは raw HTMLを通さない sanitizing方針だった。client rendererでも同じように見える必要がある。`@tanstack/markdown` はASTをReactへ変換するため、unsafe HTMLを素通しでDOMへ入れるわけではないが、HTML block/inline HTMLがどうAST化されるかで差が出る。

client側では raw HTML omission transformを加え、HTML nodeを消すまたは無害化する。これはXSS対策の正として必要である。加えて、scriptable URL filteringも必要で、`javascript:` やdata URLの扱いを確認した。React rendererがHTML escapingを担っても、link destinationやimage sourceは別の攻撃面になる。

## entity decodingはbrowserの力を借りる

goldmarkはHTML5 named entityをかなり広く解釈する。JS側で全named entity tableを持つのは重い。そこで client rendererはbrowserのtextareaを使い、厳格なsemicolon付きcandidateだけをdecodeする。legacy partial decodingを避けるため、`&copycat` のような不完全なentityを勝手に `©cat` にしない guardも入る。

この実装は面白い一方、「browser APIを利用した金太郎飴的なHTML parser」でもある。link destination、image alt/title、HTML attribute内では contextが違うため、同じdecodeでよいとは限らない。prototypeでも、entity decodingがlink destinationやimage title内でgoldmarkと完全には一致しない残差が記録された。

## parityが取れた部分

prototype終盤では、日常のzatudan bodyについてはかなり揃った。具体的には次の領域である。

- headings、paragraph、strong/emphasis、code、blockquote、list
- fenced code blockとcode language class相当
- GFM table、strikethrough、task list
- hard wrapによるsingle newline反映
- `#N` issue reference link
- raw HTMLの非表示方針
- commonmark spec fixturesやGFM fixtureの多くに対する smoke/parity check

重要なのは「fixtureがだいぶ通った」ことと「goldmark byte equalityを達成した」ことを混同しないことである。client rendererはReact treeへ変換するため、HTML serializationはgoldmarkと同じではない。whitespace、void tag、class付与方法、HTML entityの再escape、DOM normalizationで差が出る。parityとは byte equalityではなく、zatudanが意味を持つMarkdown構造と安全方針が同等に見えることである。

## 残った差

実装記録にも残っているように、完全parityではない。主な残差は次である。

- indentationやunterminated HTML blockのedge case
- entity decodingがlink destination、image alt/title、HTML attribute内でgoldmarkと完全に一致しない
- emphasis parserの順序差。特にunderscore emphasis周辺
- autolinkやURL text化の細部
- HTML serializationのbyte-level差

これらは「十分にコストをかければ詰められる」種類の差である。しかし、詰める対象はmarkdown specの抽象論ではなく、goldmarkと `@tanstack/markdown` のparser/transformer/React rendererの差である。どこまで必要かは製品要件次第である。

zatudanではissue/comment bodyが人間の長文入力なので、この差は無視できない。一方で、CSR-only実験の目的はMarkdown完全互換を作ることではない。client rendererが製品レベルでどこまで必要かを見積もる材料としては十分だった。

## server renderingを失った意味

Markdownのclient化で失うものはrendering byteだけではない。serverがHTMLへ変換していた時代は、表示結果をGo testで直接assertできた。`AssertSee` でHTMLを見ればよい。client化後は、Go feature testはpropsにmarkdown sourceが入ること、URL templateが入ること、raw HTMLがserver側で混入しないことなどを見る。実際の見た目はvitest/component testやbrowser testへ移る。

また、JS disabledではMarkdownが表示されない。CSR-onlyを許容した以上これは予定どおりだが、classic fallbackとの意味差は大きい。古典的SSRならJSなしでもbodyは読める。Inertia shellでは `data-page` にはmarkdown sourceがあるが、人間が読めるHTMLにはならない。

## ここで分かるInertia化の波及範囲

Markdownの話は、Inertia化がfrontend frameworkの差し替え以上のものであることを示している。server rendererを残す選択肢もあったのに、preview整合と二重実装回避のためにclient rendererへ寄せた。すると、goldmark parity、sanitizing、entity decoding、issue reference、fixture test、Go testとReact testの分担まで変わる。

つまり Inertia導入は「UIをReactにする」という1文で片付かない。serverが持っていた表示権威をclientへ移すと、その表示に付随していた小さな仕様も全部移籍する。Markdownはその最たる例である。
