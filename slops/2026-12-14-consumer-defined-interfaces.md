---
title: interfaceは利用側に置くだけでは足りなかった — Go MPAの巨大contractを分割するまで
description: podhmo/go-classic-mpa-sample の api.Store/web.Store/cli.backend を consumer-defined interface の観点で調査し、composition root、workspace scoped backend、resource/role 分割として PR #200-#206 に実装した記録。Go 1.27 generic method による scoped helper の簡略化も含め、良い設計の唯一形ではなく、壊れたトレードオフをどう見つけるかを整理する。
prev: 2026-12-13-declscope-flat-package.md
next: 2026-12-20-zuru-jsonl-task-runner.md
---

# interfaceは利用側に置くだけでは足りなかった — Go MPAの巨大contractを分割するまで

> [!NOTE]
> 執筆: Devin。対象は [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample)。調査メモは [docs/sketch/ja/interface-consumer-review.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/sketch/ja/interface-consumer-review.md)（[PR #198](https://github.com/podhmo/go-classic-mpa-sample/pull/198)）、対象分類は [PR #199](https://github.com/podhmo/go-classic-mpa-sample/pull/199)、実装は [PR #200](https://github.com/podhmo/go-classic-mpa-sample/pull/200) から [PR #206](https://github.com/podhmo/go-classic-mpa-sample/pull/206) までの stacked PRs。2026-12-14 13時時点では6件とも open で、CI と Devin Review は通過している。レビュー対応として加えた Go 1.27 generic method による scoped helper の簡略化も含む。図は `tools/svg-gen` で生成した模式図であり、capability family の coverage を示すもので、正確なメソッド数の集計ではない。

## 問い

今回の出発点は次の問いだった。

> goのインターフェイスはjavaなどのそれとは異なり提供する側ではなく利用する側が定義するものというスタンスだと思います。もちろんioパッケージなどのように二者関係ではなく三者関係のばあいなども存在すると思いますが。その観点に経って現在のコードベースのインターフェイスの使い方を確認し見直ししてみてくれませんか。調査結果をdocs/sketch/jaに記録してください。ちなみに修正のコストは度外視して構いません。

途中で、設計判断の軸として次ももらった。

> 良い設計は一つではないが、だめな設計はあるかもしれない。一見だめな設計にもトレードオフはあるかもしれない。しかしそのトレードオフが壊れた状況になっていることもありうる。

この記事では、この2つをつなげて考える。結論を先に書くと、今回見つかった問題は「interface が consumer package に置かれていない」ことではなかった。置き場所は consumer 側なのに、中身が provider の公開メソッド一覧になっていたことだった。そして、その状態は単なる愚行ではなく、最初は配線を簡単にするトレードオフだった。要件が workspace、optimistic concurrency、pull request、remote API へ広がるにつれて、そのトレードオフの支払いだけが残った。

## 最初に結論

調査時点の main では、`api.Store` が63メソッド、`web.Store` が70メソッド、`cli.backend` が46メソッドだった。3つとも `internal/store` 側ではなく consumer 側の package に置かれていた。その意味では Go の consumer-defined interface らしく見えた。

ただし中身は違った。

- `api.Store` は API が呼ばない non-versioned update や `MarkMerged` まで含んでいた
- `web.Store` は `api.Store` のほぼ上位セットだった。HTML の必要からではなく、`web.New` が内部で `api.New` を組み立てていたためだった
- `cli.backend` は全コマンドの union だった。local backend の手続きを remote client が形だけ合わせ、`authorID` や pin callback、SHA 引数を無視する method があった
- workspace scoped な URL `/w/{slug}` に対し、API/web の handler は unscoped store を受け取り、手書き `requireScope` で整合を取っていた
- fake/storybook は interface に合わせて全メソッドを実装し、storybook 側は一部を interface embedding で実行時に逃がしていた

つまり、interface の物理的な置き場所は利用側、意味的な形は提供側だった。ここが今回の中心である。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -4 751.1 343.9" width="751" height="344" role="img" aria-label="beforeではapi.Store/web.Store/cli.backendが全capabilityを抱え、afterではglobal/scoped/CLI/remote PRのroleごとに必要なcapabilityだけを持つ模式図">
<text x="20" y="18" font-size="12" fill="currentColor" opacity="0.7">contract coverage before / after</text>
<text x="140" y="80" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">auth</text>
<text x="140" y="104" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">workspace admin</text>
<text x="140" y="128" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">issues</text>
<text x="140" y="152" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">issue comments</text>
<text x="140" y="176" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">labels</text>
<text x="140" y="200" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">discussions</text>
<text x="140" y="224" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">threads</text>
<text x="140" y="248" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">pull requests</text>
<text x="140" y="272" font-size="9.5" text-anchor="end" dominant-baseline="central" fill="currentColor" opacity="0.78">remote PR verbs</text>
<text x="238.35000000000002" y="36" font-size="10.5" text-anchor="middle" fill="currentColor">before: provider-shaped unions</text>
<path d="M151.72499999999997 40.1 L324.975 40.1" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="179.45" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">api.Store</text>
<rect x="150" y="70" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="94" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="118" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="142" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="166" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="190" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="214" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="238" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="150" y="262" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<text x="238.35" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">web.Store</text>
<rect x="208.9" y="70" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="94" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="118" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="142" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="166" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="190" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="214" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="238" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="208.9" y="262" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<text x="297.25" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">cli.backend</text>
<rect x="267.8" y="70" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="94" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="118" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="142" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="166" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="190" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="214" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="238" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="267.8" y="262" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<text x="160" y="304" font-size="9.5" fill="currentColor" opacity="0.65">every consumer type carries every row</text>
<text x="577.4000000000001" y="36" font-size="10.5" text-anchor="middle" fill="currentColor">after: consumer roles</text>
<path d="M516.7625 40.1 L638.0375000000001 40.1" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="430.15000000000003" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">API</text>
<text x="430.15000000000003" y="58.5" font-size="8.4" text-anchor="middle" fill="currentColor">global</text>
<rect x="400.70000000000005" y="70" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="400.70000000000005" y="94" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="400.70000000000005" y="118" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.035" stroke="#3B82C4" stroke-width="0.8" opacity="0.2"/>
<rect x="400.70000000000005" y="142" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.035" stroke="#3B82C4" stroke-width="0.8" opacity="0.2"/>
<rect x="400.70000000000005" y="166" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.035" stroke="#3B82C4" stroke-width="0.8" opacity="0.2"/>
<rect x="400.70000000000005" y="190" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.035" stroke="#3B82C4" stroke-width="0.8" opacity="0.2"/>
<rect x="400.70000000000005" y="214" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.035" stroke="#3B82C4" stroke-width="0.8" opacity="0.2"/>
<rect x="400.70000000000005" y="238" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.32" stroke="#3B82C4" stroke-width="1.2" opacity="0.95"/>
<rect x="400.70000000000005" y="262" width="55.9" height="20" rx="4" fill="#3B82C4" fill-opacity="0.035" stroke="#3B82C4" stroke-width="0.8" opacity="0.2"/>
<text x="489.05" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">API</text>
<text x="489.05" y="58.5" font-size="8.4" text-anchor="middle" fill="currentColor">scoped</text>
<rect x="459.6" y="70" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.035" stroke="#E69F00" stroke-width="0.8" opacity="0.2"/>
<rect x="459.6" y="94" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.035" stroke="#E69F00" stroke-width="0.8" opacity="0.2"/>
<rect x="459.6" y="118" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="459.6" y="142" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="459.6" y="166" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="459.6" y="190" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="459.6" y="214" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.32" stroke="#E69F00" stroke-width="1.2" opacity="0.95"/>
<rect x="459.6" y="238" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.035" stroke="#E69F00" stroke-width="0.8" opacity="0.2"/>
<rect x="459.6" y="262" width="55.9" height="20" rx="4" fill="#E69F00" fill-opacity="0.035" stroke="#E69F00" stroke-width="0.8" opacity="0.2"/>
<text x="547.95" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">HTML</text>
<text x="547.95" y="58.5" font-size="8.4" text-anchor="middle" fill="currentColor">global</text>
<rect x="518.5" y="70" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="518.5" y="94" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="518.5" y="118" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.035" stroke="#00A876" stroke-width="0.8" opacity="0.2"/>
<rect x="518.5" y="142" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.035" stroke="#00A876" stroke-width="0.8" opacity="0.2"/>
<rect x="518.5" y="166" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.035" stroke="#00A876" stroke-width="0.8" opacity="0.2"/>
<rect x="518.5" y="190" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.035" stroke="#00A876" stroke-width="0.8" opacity="0.2"/>
<rect x="518.5" y="214" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.035" stroke="#00A876" stroke-width="0.8" opacity="0.2"/>
<rect x="518.5" y="238" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.32" stroke="#00A876" stroke-width="1.2" opacity="0.95"/>
<rect x="518.5" y="262" width="55.9" height="20" rx="4" fill="#00A876" fill-opacity="0.035" stroke="#00A876" stroke-width="0.8" opacity="0.2"/>
<text x="606.8500000000001" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">HTML</text>
<text x="606.8500000000001" y="58.5" font-size="8.4" text-anchor="middle" fill="currentColor">scoped</text>
<rect x="577.4000000000001" y="70" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.035" stroke="#D55E00" stroke-width="0.8" opacity="0.2"/>
<rect x="577.4000000000001" y="94" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.035" stroke="#D55E00" stroke-width="0.8" opacity="0.2"/>
<rect x="577.4000000000001" y="118" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.32" stroke="#D55E00" stroke-width="1.2" opacity="0.95"/>
<rect x="577.4000000000001" y="142" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.32" stroke="#D55E00" stroke-width="1.2" opacity="0.95"/>
<rect x="577.4000000000001" y="166" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.32" stroke="#D55E00" stroke-width="1.2" opacity="0.95"/>
<rect x="577.4000000000001" y="190" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.32" stroke="#D55E00" stroke-width="1.2" opacity="0.95"/>
<rect x="577.4000000000001" y="214" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.32" stroke="#D55E00" stroke-width="1.2" opacity="0.95"/>
<rect x="577.4000000000001" y="238" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.035" stroke="#D55E00" stroke-width="0.8" opacity="0.2"/>
<rect x="577.4000000000001" y="262" width="55.9" height="20" rx="4" fill="#D55E00" fill-opacity="0.035" stroke="#D55E00" stroke-width="0.8" opacity="0.2"/>
<text x="665.7500000000001" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">CLI</text>
<text x="665.7500000000001" y="58.5" font-size="8.4" text-anchor="middle" fill="currentColor">roles</text>
<rect x="636.3000000000001" y="70" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.035" stroke="#CC79A7" stroke-width="0.8" opacity="0.2"/>
<rect x="636.3000000000001" y="94" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.32" stroke="#CC79A7" stroke-width="1.2" opacity="0.95"/>
<rect x="636.3000000000001" y="118" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.32" stroke="#CC79A7" stroke-width="1.2" opacity="0.95"/>
<rect x="636.3000000000001" y="142" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.32" stroke="#CC79A7" stroke-width="1.2" opacity="0.95"/>
<rect x="636.3000000000001" y="166" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.32" stroke="#CC79A7" stroke-width="1.2" opacity="0.95"/>
<rect x="636.3000000000001" y="190" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.32" stroke="#CC79A7" stroke-width="1.2" opacity="0.95"/>
<rect x="636.3000000000001" y="214" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.32" stroke="#CC79A7" stroke-width="1.2" opacity="0.95"/>
<rect x="636.3000000000001" y="238" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.32" stroke="#CC79A7" stroke-width="1.2" opacity="0.95"/>
<rect x="636.3000000000001" y="262" width="55.9" height="20" rx="4" fill="#CC79A7" fill-opacity="0.035" stroke="#CC79A7" stroke-width="0.8" opacity="0.2"/>
<text x="724.6500000000001" y="49" font-size="8.4" text-anchor="middle" fill="currentColor">remote</text>
<text x="724.6500000000001" y="58.5" font-size="8.4" text-anchor="middle" fill="currentColor">PR</text>
<rect x="695.2" y="70" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="94" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="118" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="142" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="166" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="190" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="214" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="238" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.035" stroke="#56B4E9" stroke-width="0.8" opacity="0.2"/>
<rect x="695.2" y="262" width="55.9" height="20" rx="4" fill="#56B4E9" fill-opacity="0.32" stroke="#56B4E9" stroke-width="1.2" opacity="0.95"/>
<text x="404.70000000000005" y="304" font-size="9.5" fill="currentColor" opacity="0.65">small contracts; the composition root may reuse one implementation</text>
<text x="20" y="328" font-size="9.5" fill="currentColor" opacity="0.6">schematic — shaded cells mean capability families included in the contract, not exact method counts</text>
</svg>
```

図の左側は、3つの巨大 interface が capability matrix を全部抱えていた状態である。実際には `api.Store` と `web.Store` の内容は完全一致ではないが、「consumer ごとの必要量ではなく provider の公開面積に近い contract」という意味では同じ形だった。右側は今回の変更後である。同じ concrete implementation を composition root が使い回してもよいが、consumer は必要な role だけを見る。

## 巨大 interface は最初から悪だったのか

ここで単純化しない方がよい。巨大 interface にも利益はあった。

`cli.backend` は local SQLite backend と remote HTTP backend を同じ語彙で扱うために作られた。これは三者関係に近い正当な抽象である。`io.Reader` ほど小さく普遍的ではないにしても、CLI から見ると「local か remote かを意識せず issue を操作する」という要求は実在した。

`api.Store` や `web.Store` も、初期には配線を楽にした。同じ `*store.Store` を1つ渡せば API も HTML も動く。テスト用 fake も1つ作れば全 endpoint を通せる。小さい interface をたくさん作る設計は、そのぶん結線と命名のコストを払う。アプリが小さい間は、大きめの contract の方が全体を速く進められた可能性がある。

つまり「大きい interface = だめな設計」ではない。問題は、得られていた利益が薄れ、コストだけが大きくなったことだった。

## 壊れていたトレードオフ

今回の調査で見えたのは、トレードオフが壊れる時に似た兆候が出ることだった。

| 当初の利益 | 後から出たコスト | 壊れを示す信号 |
| --- | --- | --- |
| 1つの contract で local/remote を交換できる | remote が意味を持たない引数を受け取る | `authorID`、pin callback、SHA を無視する adapter |
| concrete store をそのまま渡すと配線が速い | consumer が使わない能力まで型に入る | API から呼ばれない `MarkMerged`、non-versioned update |
| web が API handler も組み立てると main が簡単 | `web.Store` が `api.Store` の上位セットになる | interface 分割以前に composition root の所有権が間違っている |
| unscoped store はどの workspace でも扱えて柔軟 | 各 handler が scope check を忘れられない | `/w/{slug}` なのに `requireScope` を手で連ねる |
| fake 1個で全部を通せる | storybook が関係ない capability まで実装する | interface embedding で未実装を実行時に逃がす |

ここで重要なのは、どれも「間違った抽象を選んだ」というより、以前は成立していた引き換えが環境の変化で崩れたことだ。workspace が導入され、pull request が増え、remote API が育ち、optimistic concurrency が入るほど、provider の手続きをそのまま共有する contract は苦しくなった。

良い設計が一つではないのはここである。同じ interface でも、小さいアプリでは速さを生み、大きくなると負債になる。だめな設計はあるとしても、それは形から一意に決まるのではなく、トレードオフの収支が崩れた状態として現れる。

## 調査で見えた健全な counterexample

巨大 interface だけではなく、健全なものも見つかった。この比較が重要だった。

- `cli.tokenStore` は `auth token` コマンドに必要な6メソッドだけを持っていた
- `storetest.IssueStore` / `storetest.DiscussionStore` は、共有 contract test が検証したい行動だけを持っていた
- `rowScanner` は `Scan` だけの1メソッド interface だった
- `renderPathProvider` は optional capability を1メソッドで表していた
- merge reservation の anonymous interface は、base backend に予約能力を要求せず、必要な局所だけ capability detection していた

`storetest` は特に興味深い。production consumer の最小 interface ではないが、実装 `store`、web fake、storybook fixture を同じ行動契約で確かめる test consumer である。これは `io` の三者関係に近い。つまり「共有 interface」そのものが悪いのではない。複数の consumer/provider の間で意味が安定し、小さく、検証したい行動がはっきりしているなら共有 contract は正当だった。

反対に `cli.backend` は三者関係に見えて、実際には local store の手続きを remote client が真似ていた。共有であることではなく、共有している語彙の意味が両実装でずれていたことが問題だった。

## 何を直したか

実装は6件の stacked PRs になった。依存順に積んである。

| PR | 変更 | この順番である理由 |
| --- | --- | --- |
| [PR #200](https://github.com/podhmo/go-classic-mpa-sample/pull/200) | API handler の生成を `cmd/zatudan` の composition root へ移す | 先に `web.Store` が API contract を内包する原因を外す必要があった |
| [PR #201](https://github.com/podhmo/go-classic-mpa-sample/pull/201) | API の workspace 資源を scoped store 化する | handler ごとの手書き scope check を型の外へ出す土台 |
| [PR #203](https://github.com/podhmo/go-classic-mpa-sample/pull/203) | HTML の workspace 資源を scoped store 化する | HTML には canonical redirect という API と違う transport 事情がある |
| [PR #204](https://github.com/podhmo/go-classic-mpa-sample/pull/204) | API persistence contract を role 単位へ分割 | scoped backend ができた後で、利用文脈ごとの contract に分けた |
| [PR #205](https://github.com/podhmo/go-classic-mpa-sample/pull/205) | HTML persistence contract を role 単位へ分割 | fake/storybook の `Store` embedding と provider-shaped method を外した |
| [PR #206](https://github.com/podhmo/go-classic-mpa-sample/pull/206) | CLI backend を role 単位へ分割 | `cli.backend` を `backendSet` に変え、TODO の対象を完了させた |

この順序が今回の設計で一番重要な部分かもしれない。interface をいきなり細かく切るのではなく、まず依存を作る場所と scope の ownership を直した。それから consumer 側の語彙を分けた。

## 1. composition root を厚くした

最初の修正は interface ではなく結線だった。

ここでいう composition root は、アプリケーションの依存を実際に生成し、どの実装をどの consumer へ渡すかを決める場所である。今回なら `cmd/zatudan`、つまり server 起動前に DB-backed store、git repository、API handler、HTML handler を組み立てる main 側の層である。DI container や特別な framework のことではない。個々の handler や package が必要なものを勝手に new するのではなく、入口近くで依存関係を一度に見える形へ集める場所、くらいの意味である。

この語が今回重要なのは、interface の必要量が「組み立てる側」の都合にも左右されるからである。例えば web package が API handler まで内部で組み立てるなら、web は API 用の credential や API 用 persistence contract も知っていなければならない。逆に composition root が API handler を組み立てて完成品だけ渡すなら、web は API の内部を知らなくてよい。

概念だけだと小さな違いに見えるが、依存の形はかなり違う。細部を省略した擬似コードでは次の差である。

```go
// before: web が api の construction まで知っている
handler := web.New(st,
	web.WithAPIToken(apiToken),
	web.WithAPIEnabled(apiEnabled),
	web.WithHub(hub),
	web.WithRepo(repo),
)
// web.New の内部で api.New(st, cfg.apiToken, cfg.repo) する

// after: main 側が api を組み立て、web には完成品を渡す
var apiHandler http.Handler
if apiEnabled {
	apiHandler = api.New(apiDeps, envToken, repo, apiWorkspaceStore)
}
handler := web.New(webDeps, webWorkspaceStore, web.WithAPIHandler(apiHandler))
```

従来は `web.New` の内部で `api.New` が作られていた。そのため `web.Store` は HTML handler の必要に加えて、API handler の必要まで静的に満たす必要があった。`web.Store` が `api.Store` の上位セットになったのは偶然ではなく、所有権の置き方が生んだ必然だった。

[PR #200](https://github.com/podhmo/go-classic-mpa-sample/pull/200) では `cmd/zatudan` が API handler を構築し、`web.WithAPIHandler` で完成済み `http.Handler` を渡す形にした。credential の判定も web package ではなく composition root が持つ。

ここで得られたのは単なる dependency injection ではない。「誰が何を組み立てるのか」の ownership である。web は HTML application を組み立てる。API は JSON API を組み立てる。両者を同じ process に同居させるのは composition root である。この区別がないと、interface をいくら分割しても、どこかで再び巨大な合成型が必要になる。

## 2. workspace scope を dependency construction に移した

2段目は scoped backend だった。`/w/{slug}` の下で動く handler が、workspace に束縛されていない store を受け取り、そのたびに `requireScope` を呼ぶ形は、制約が型に表れていない状態だった。

[PR #201](https://github.com/podhmo/go-classic-mpa-sample/pull/201) と [PR #203](https://github.com/podhmo/go-classic-mpa-sample/pull/203) では、workspace 解決後に `WorkspaceStoreFactory` で scoped backend を作り、handler に渡す形へ変えた。production では `store.ScopedStore` を使う。

HTML 側には API にない問題があった。cross-workspace の issue detail を GET した時、HTML は canonical URL へ redirect したい。しかし API/CLI では単なる404でよい。そこで scoped store は cross-workspace resource を `WorkspaceMismatchError` で返す。`errors.Is(err, store.ErrNotFound)` は true のままなので API/CLI は404として扱え、HTML だけが mismatch から real workspace を引いて redirect できる。

これは良い例だと思う。同じ persistence 上の miss でも、transport ごとの意味付けは違う。error は scoped backend が返し、redirect するかどうかは HTML transport が決める。workspace 判定を handler に散らばらせず、かといって HTTP redirect を store に持ち込まない。境界は「どこで情報を作るか」と「どこで表現へ写像するか」に分かれた。

## 3. role 単位に分けたが、1メソッド interface にはしなかった

[PR #204](https://github.com/podhmo/go-classic-mpa-sample/pull/204) では API 側の巨大な `api.Store` を廃止し、global dependency を `Auth` / `Workspaces` / `Categories` / `PullRequest` に分けた。scoped backend も issue、issue comment、label、discussion、discussion thread に分け、route には role composite を渡す。

[PR #205](https://github.com/podhmo/go-classic-mpa-sample/pull/205) でも HTML 側を同じ方向へ分けた。さらに fake/storybook から `Store` embedding を外し、contract から外れた provider-shaped method を削除または実装 detail へ下げた。

ここで意図的にやらなかったことがある。handler/usecase ごとに1メソッド interface を量産することである。例えば issue detail は issue read だけでなく comment list も必要になる。そこまで細かく割ると、consumer-defined としては厳密でも、結線と命名が急増する。今回は resource/role 単位に留めた。

これも「最小であればよい」という話ではない。interface の粒度にもトレードオフがある。粗すぎれば不要な capability を抱え、細かすぎれば dependency graph が読みにくい。今回採ったのは、fake/storybook の実装負担と handler の自然な利用単位の中間である。

## 4. Go 1.27 generic method で scoped helper の boilerplate を消した

role 分割の初版には、小さいが同形の adapter が残った。`scoped` は complete product の `WorkspaceStore` を作って handler へ渡す helper だった。一方 handler は `issueWorkspaceStore` など narrow contract を受け取る。Go の function type は引数の interface が狭くなっても別型なので、`func(..., WorkspaceStore)` を受け取る helper に `func(..., issueWorkspaceStore)` の handler は直接渡せない。

そのため最初は `scopedIssues` / `scopedIssueComments` / `scopedLabels` / `scopedDiscussions` のような wrapper が並んでいた。中身はほぼ同じで、complete product を受け取る closure の中で narrow contract を要求する `fn` を呼ぶだけだった。method set 的には `WorkspaceStore` が各 role の上位集合なのでその呼び出しは通る。ただし function type を合わせる adapter は resource ごとに必要だった。

レビューで Go 1.27 の generic method を確認したところ、go1.27.3 では method に type parameter を書けた。そこで [PR #205](https://github.com/podhmo/go-classic-mpa-sample/pull/205) では [`scoped[S any]`](https://github.com/podhmo/go-classic-mpa-sample/blob/7f377ecaf3675e4f4af995f0a7ea7730b7e6a374/internal/web/scope.go#L16-L41) に変え、callsite では type argument を書かず `h.scoped(h.listIssues)` とする形にした。handler の最終引数から `S = issueWorkspaceStore` のように推論される。同型だった API 側も [PR #204](https://github.com/podhmo/go-classic-mpa-sample/pull/204) で [`scoped[S any]`](https://github.com/podhmo/go-classic-mpa-sample/blob/73f3432000787bce093ff5392927610478bdfbbf/internal/api/scope.go#L113-L123) に変え、wrapper は削除した。

ただし、これは完全な静的型安全の勝利ではない。`WorkspaceStore` から `S` への narrowing は `h.workspaceStore(ws).(S)` という type assertion である。Go の type constraint には「この interface の method subset である」という関係を書けず、union constraint に method を持つ interface も置けない。そのため `S` は `any` になる。

代わりに、現在の role interface が `WorkspaceStore` の subset であることを、例えば次の形で compile-time に固定した。

```go
var _ issueWorkspaceStore = WorkspaceStore(nil)
```

これは drift をかなり防ぐ。ただし `scoped` そのものが任意の `S` を拒否するわけではない。subset ではない新しい role を渡せば compile は通り、type assertion が runtime panic になりうる。つまりここでも、boilerplate 削減と引き換えに型の保証を少し弱めている。

それでも採用したのは、web では7種類、API では5種類あった同形 wrapper を維持するより、1箇所の assertion と role ごとの compile-time subset assertion の方が読みやすいためである。ただし無料ではない。narrow role を scoped helper の近くに置き、subset assertion をセットで更新し続ける前提が崩れたら、便利さだけ残して安全性を失う壊れたトレードオフになる。

## 5. CLI は resource/role 分割に留め、application service 化は残した

[PR #206](https://github.com/podhmo/go-classic-mpa-sample/pull/206) では `cli.backend` を廃止し、factory が `backendSet` を返す形にした。`backendSet` は issue、issue comment、label、discussion、discussion thread、category、pull request、workspace を別々の role として保持し、leaf command は必要な role だけを取り出す。

ただし、調査メモで挙がっていた application service 化までは行っていない。例えば CLI の語彙をさらに厳密にするなら、`CreateIssue(ctx, input)` のように `authorID` を外し、`ClosePullRequest(ctx, id)` のように SHA 解決を内部へ隠し、local implementation と remote implementation の差を service の内側に閉じ込められる。これは [docs/ja/open-questions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/main/docs/ja/open-questions.md) の選択肢 B である。

今回やらなかったのは忘れたからではない。確定タスクとして合意した範囲は resource/role 分割までで、B/C は「やらない選択肢もありうる」判断事項だったからである。特に entity/input/filter を `internal/model` へ分ける選択肢 C は、interface の利用側定義とは独立した大きな語彙整理である。単一 monolith の間は見送る判断も十分ありうる。

一方で CLI の non-versioned update は意図的に残した。API/HTML からは consumer が呼ばないので外したが、CLI は interactive な service contract として `UpdateComment` / `UpdatePRComment` を使い、remote client が API の versioned endpoint へ precondition なしで写像している。同じ名前の method でも、consumer が違えば contract の正しさは違う。ここも interface を画一的に扱わない例である。

## 三者関係と二者関係

今回の調査で、`io.Reader` の例をそのままアプリケーション interface に使うのは危険だと改めて思った。

`io.Reader` は小さい。意味が安定している。多数の consumer/provider が同じ語彙を必要とする。だから独立した共有 contract として強い。

一方 `cli.backend` は共有 contract に見えても、method set が大きく、local store の都合を remote client が真似ていた。`CreateIssue` の `authorID`、PR の pin callback、SHA 引数は、remote ではサーバー側が解決するか不要になる。signature は同じでも、意味の所有者が違う。

つまり二者関係か三者関係かは、interface が2実装を持つかどうかだけでは決まらない。共有している語彙の意味が、両側で同じ責務を持つかどうかが重要である。意味がずれるなら、共有 interface は共通語ではなく片方の都合の輸出になる。

## 良い設計とは何だったか

今回の変更から一般化しすぎない形で言うと、良い設計は「小さい interface」「疎結合」「composition root」という単語そのものではなかった。

良い設計とは、少なくとも次の状態である。

1. consumer が必要とする capability と、dependency が提供する型の面積が近い
2. scope や所有権の制約が、手順の暗黙知ではなく dependency construction に現れる
3. 実装を交換する必要がある場所にだけ交換可能性を支払う
4. shared contract は、意味が安定している語彙だけを共有する
5. fake/stub の実装負担が、テストしたい行動の重要さと釣り合う
6. composition root が application 間の偶然の内包を生まない

ただし、これらは絶対の正解ではない。小さいアプリでは広い contract の方が速いことがある。concrete type を直接渡す方が読みやすいこともある。1メソッド interface が有効な場面もあるが、常に有効ではない。

では「だめな設計」はあるのか。あると思う。ただし形ではなく、トレードオフが壊れた状態としてある。

- 利益を説明できないのに複雑さだけ残っている
- 実装差し替えの必要がないのに adapter だらけになる
- 共有しているはずの method で、片方の実装が引数を無視する
- 型に出すべき制約を、レビューと注意深さだけで守っている
- 使わない capability のために test fixture が大きくなり続ける

今回の `web.Store` はまさにこの状態だった。consumer package にあるから正しい、ではなかった。`cli.backend` も local/remote を統一するから正しい、ではなかった。それぞれ当初の利益はあったが、要件が増えた後も同じ形を維持したため、支払いが利益を上回った。

## Laravel-Go PR #158/#166 との関係

Laravel-Go との関連を見るなら、Inertia prototype の内容ではなく、[PR #158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) と [PR #166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) が作ったファイル分割とディレクトリ構造を見る必要がある。実際に読み直すと、「Laravel-Goっぽい」は React や Inertia ではなく、所有関係を分解する方向だった。

[PR #158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) の終端では、[`internal/laravelapp`](https://github.com/podhmo/go-classic-mpa-sample/tree/08a780263d5cb57cb72a74c832d683e0370b101d/internal/laravelapp) は strangler migration の transitional monolith だった。その配下には53ファイル（うちGoファイルは27ファイル）あった。ただし、その中でも `workspaceStore` / `issueStore` / `discussionStore` / `pullStore` のような vertical slice ごとの narrow interface は既にあった。一方で `appStore` はそれらを合成した union で、`New` が同じ `st` を各 handler struct へ渡していた。つまり transitional な形でも、「consumer 側の細かい interface + composition root 側の union」という今回に近い構造は既に現れていた。

[PR #166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) はこれをさらに分解した。`internal/laravelapp` は0ファイルになり、production は root directory へ移った。2026-12-14に読んだ branch では、testを除くGoファイル数だけでも [`handlers`](https://github.com/podhmo/go-classic-mpa-sample/tree/e5ef64af170c6b35e82a55638c9d8e3afb04563a/handlers) が28ファイル / 25 packages、`actions` が15、`models` が14、`support` が35、`bootstrap` が4、`routes` が2、`services` が1だった。[`issuestatus`](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/handlers/issuestatus/issuestatus.go) のような custom verb は54行の flat sub-resource package になっている。単なる file split ではなく、route、sub-resource、action、model、read model、view、test の owner を分ける分割だった。

さらに重要なのは、interface を増やす方向ではなかったことである。`handlers` / `actions` / `models` / `routes` / `services` / `bootstrap` / `support` を見ると、interface type はほぼない。見つかるのは [`support/pullgit.Repo`](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/support/pullgit/pullgit.go) のような1メソッド capability だけだった。production browser handler は narrow interface を通す代わりに、[`support/issueload`](https://github.com/podhmo/go-classic-mpa-sample/tree/e5ef64af170c6b35e82a55638c9d8e3afb04563a/support/issueload) の read model と `actions` の write operation を直接使う。[`services.Services`](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/services/services.go) には `Pulls` と `Hub` だけがある。Laravel-Goっぽさは interface の細分化ではなく、package/file/action/model へ責務を分解することだった。

ただし全部が小さくなったわけではない。[`internal/api`](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/internal/api/api.go) では production handler が `workspaceBackend` / `issueBackend` / `labelBackend` / `discussionBackend` / `pullBackend` / `tokenBackend` を持ち、[`internal/laravelapi`](https://github.com/podhmo/go-classic-mpa-sample/tree/e5ef64af170c6b35e82a55638c9d8e3afb04563a/internal/laravelapi) が production actions/models を frozen `/api/v1` shape へ adapt していた。production adapter 側は、少なくとも full classic store のような1つの巨大 interface ではなく、resource/backend ごとの interface に分かれている。

一方で残っている広いものの用途は、確認するとかなりはっきりしていた。少なくとも `internal/store` と `internal/web` は comparison corpus である。[PR #166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) の description でもそう書かれているし、branch の [README](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/README.md#L216-L239) でも `internal/store/` を frozen classic comparison implementation and schema corpus、`internal/web/` を frozen classic HTML implementation retained for comparison と明記している。[decisions.md](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/docs/ja/decisions.md#L48-L49) にも、classic renderer/template/story は unified storybook の classic lane と legacy contract test が参照する comparison corpus として残すとある。

なお `database/legacyschema` は comparison corpus そのものではなく、production migration も通る [frozen legacy schema baseline](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/database/legacyschema/legacyschema.go#L1-L6) である。ただし legacy sessions table の repair だけは [classic comparison implementation 用](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/database/legacyschema/legacyschema.go#L26-L40) と明記されている。ここも「残っている」だけでは用途を判定できない。

`api.NewClassic` も同じ側である。コメントには [belongs to the comparison corpus and direct mounts, not to production composition](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/internal/api/api.go#L125-L134) とある。したがって `ClassicStore` や `internal/web.Store` が広いのは、production が広い interface を良しとしたからではなく、full classic implementation を比較用に凍結しているためだった。

ただし `internal/cli.Backend` は少し違う。あれは comparison corpus というより、local production backend と remote HTTP client を同じコマンド文法の下に置く frozen service contract である。[cli.go のコメント](https://github.com/podhmo/go-classic-mpa-sample/blob/e5ef64af170c6b35e82a55638c9d8e3afb04563a/internal/cli/cli.go#L56-L60) でも、commands never learn which one they are talking to と書かれている。`internal/api` も comparison corpus ではなく frozen `/api/v1` machine compatibility handler である。

つまり残っている広い interface は一律ではない。`internal/store` / `internal/web` / `api.NewClassic` の広さは comparison corpus のため、`cli.Backend` / `internal/api` の広さは machine compatibility contract のため、という分け方になる。Laravel-Go 側でも union interface を全否定したわけではないが、少なくとも前者は production design の正解として残っているのではなかった。この区別は、広い interface を見ただけでだめな設計と決められないことの良い例である。

今回の interface 再設計は Laravel-Go migration ではない。ただし方向は同型である。[PR #158](https://github.com/podhmo/go-classic-mpa-sample/pull/158) に近い部分では、consumer role と composition root を分けた。[PR #166](https://github.com/podhmo/go-classic-mpa-sample/pull/166) に近い部分では、scope や ownership を型の外の手順ではなく construction/resource boundary に移した。違いは、今回は classic net/http app を保ったまま interface を分解したのに対し、Laravel-Go は framework の action/model/package 構造へ分解したことである。

この比較は残している課題にもつながる。CLI application service 化や domain type 分離へ進むなら、それは interface をさらに細かくするというより、Laravel-Go 側がやったような「操作と語彙の ownership を分ける」方向に近づく。逆に classic side に留めるなら、今回の resource/role interface は十分な分解点になりうる。

## 残しているもの

今回の6件で TODO.md の確定タスクは完了したが、全部をやり切ったわけではない。

- CLI backend を application service 化し、`authorID` や SHA 解決を contract から外すか
- entity/input/filter を `internal/model` 的な package へ分離するか
- interface を handler/usecase 単位までさらに下げるか
- CLI に optimistic concurrency をどう導入するか
- scoped factory の complete product を、API/web でも CLI の `backendSet` のような role bundle にするか

最後の点は今回の実装にも残る緊張である。API/web の `WorkspaceStore` は factory が返す complete product として残っている。個別 handler は narrow contract を受け取るが、factory 自体は scoped backend 一式を運び、generic helper がそこから type assertion で narrow contract を取り出す。CLI の `backendSet` は role bundle にした。complete product + narrowing と role bundle のどちらが読みやすいかは、完璧さではなく、テストの作りやすさと結線の読みやすさを見て決めるべきだと思う。

## おわりに

今回一番収穫だったのは、「interface は利用側に置く」を形だけで確認しても不十分だと分かったことだった。consumer-defined interface の要点は、ファイルの置き場所ではなく、consumer の利用文脈に必要な capability を contract の形にすることである。

同時に、小さければよいという話でもなかった。`storetest` の共有 contract は妥当だし、CLI の role composite も1メソッドまで割らなかった。`io` のような三者関係は存在する。設計は分類ではなく、責務と費用の配分である。

だから良い設計は一つではない。ただし、だめな設計はある。それは、トレードオフの利益が消えた後も、過去の利益を引きずってコストを払い続けている設計である。今回の作業は、その壊れた収支を interface の形ではなく composition root、scope ownership、consumer role から直した記録だった。
