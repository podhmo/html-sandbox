---
title: declscopeは「正解の構造」ではなく所有権の写像だった — zatudanに適用して見えたこと
description: mpyw/declscope v0.26.0 を go-classic-mpa-sample (zatudan) に適用した記録。flat package の file/namespace 所有権 lint として何を検出し、route registration・shared infrastructure・exportedness・story build がどう変わったかに加え、追記として qualify・namespace/core・定期 maintenance の再解釈を整理する。
prev: ../2026-12-13-laravel-go-inertia-prototype.md
next: ../2026-12-14-consumer-defined-interfaces.md
---

# declscopeは「正解の構造」ではなく所有権の写像だった

> [!NOTE]
> 執筆: Devin。対象は [podhmo/go-classic-mpa-sample](https://github.com/podhmo/go-classic-mpa-sample)（アプリ名 zatudan）の [issue #183](https://github.com/podhmo/go-classic-mpa-sample/issues/183)、[PR #192](https://github.com/podhmo/go-classic-mpa-sample/pull/192)、[PR #193](https://github.com/podhmo/go-classic-mpa-sample/pull/193)。2026-12-13 時点では両 PR とも open。調査対象の lint は [mpyw/declscope](https://github.com/mpyw/declscope) v0.26.0。図は `tools/svg-gen` で生成した模式図で、計測値ではない。
>
> 2026-12-15 追記: 作者記事と同梱 skill の再読をもとに、qualify、複数形 file name、core、定期 maintenance の解釈を [04-namespace-and-maintenance.md](04-namespace-and-maintenance.md) へ追加した。対応する zatudan 側の変更は [PR #213](https://github.com/podhmo/go-classic-mpa-sample/pull/213)。

## 問い

今回の問いは5つあった。

1. declscope は何を見る lint なのか。
2. 実際に zatudan へ適用すると何が見つかるのか。
3. zatudan の構造は何が変わったのか。
4. 必ず役に立つ部分と、信じてはいけない部分はどこか。
5. すべての fix と warning を信じ、コストを度外視して package 構成まで変えたら、どんな構造になるのか。

先に答えを書くと、declscope は「正しい package 構成」を教える lint ではなかった。flat package の中に既に存在しているはずの所有権を、file 名と宣言名から写像として可視化する lint だった。zatudan では package split なしで boundary/shrink を 0 件まで整理できた。むしろ全警告を package split に変換すると、小さな framework か plugin 機構が必要な構造へ向かう。これは改善とは限らない。

## declscope とは何か

[mpyw/declscope](https://github.com/mpyw/declscope) の中心ルールは `boundary` である。Go の exported/unexported の下に、同じ package の中へ file 由来の namespace を導入する。たとえば `user_repository.go` は `userRepository` namespace を持ち、その file の unexported declaration は原則その namespace だけのものになる。同じ package の別 file から使うなら、その declaration は shared な内部基盤だと明示する。

重要なのは、これが package を分けるための lint ではないことだ。むしろ逆で、flat package を保ったまま「この helper は本当にこの file のものか」「この関数は feature implementation か shared infrastructure か」を見るための lint である。`//declscope:shared` は共有意図の宣言であり、boundary を消す免罪符ではない。

`declscope shrink` は少し違う。`internal/` 以下の exported declaration を module-wide に見て、外から使われていないものを unexport 候補にする。exported declaration は boundary では既定で shared なので、shrink はその自動的に開かれた surface を減らす役割を持つ。

ほかにも、名前が namespace を運ぶかを見る `qualify`、shared にしたが他 namespace からの利用が見えない `surplus`、効いていない directive を見る `unused` がある。zatudan では `qualify` は default の off のままにし、boundary と shrink、directive の整合を中心に使った。ただし 2026-12-15 の再読で、この扱いは作者の意図を一部取り違えていたと分かった。詳しくは [04-namespace-and-maintenance.md](04-namespace-and-maintenance.md) を参照。

## zatudan で起きたことの全体像

最初の scan では production code で 385 件、test 込みで 438 件の boundary があった。件数自体はバグ数ではない。API・Web・CLI の flat package で、feature implementation、composition root、shared infrastructure、test fixture が同じ名前空間に混ざっていたことを示す catalog だった。

実際の変化は、package を増やすことではなく、参照の通り道を変えることだった。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -4 750 346" width="750" height="346" role="img" aria-label="declscope適用前はcomposition rootがfeatureの内部実装へ多数参照し、適用後はfeatureごとのregistration portと共有基盤spineへ整理される模式図">
<text x="20" y="18" font-size="12" fill="currentColor" opacity="0.7">same flat package, different ownership</text>
<rect x="20" y="42" width="300" height="270" rx="8" fill="none" stroke="currentColor" stroke-width="1.2" opacity="0.45"/>
<text x="36" y="64" font-size="11" fill="currentColor" opacity="0.7">before</text>
<rect x="44" y="145" width="100" height="58" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="94" y="167.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">composition root</text>
<text x="94" y="180.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">New / Run</text>
<rect x="210" y="70" width="78.19999999999999" height="48" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="249.1" y="87.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">issue</text>
<text x="249.1" y="100.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">handlers</text>
<rect x="210" y="145" width="89.75" height="48" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="254.875" y="162.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">discussion</text>
<text x="254.875" y="175.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">handlers</text>
<rect x="210" y="220" width="78.19999999999999" height="48" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="249.1" y="237.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">pull</text>
<text x="249.1" y="250.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">handlers</text>
<path d="M145.77922926416477 171.58456148380057 L208.22077073583523 86.81543851619944" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/><path d="M206.14392494021018 96.46371357142017 L208.22077073583523 86.81543851619944 L199.62224094647172 91.6597945581753" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/>
<path d="M146.051823386644 171.81138838757974 L207.948176613356 105.78861161242025" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/><path d="M204.74733213019135 115.12440802165041 L207.948176613356 105.78861161242025 L198.83808077665668 109.58448487771163" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/>
<path d="M146.92918638719817 173.35202846586222 L207.07081361280183 160.0479715341378" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/><path d="M199.15801602229328 165.94628775926867 L207.07081361280183 160.0479715341378 L197.4084928801213 158.0374845138336" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/>
<path d="M146.99273993816658 174.2085849047813 L207.00726006183342 178.3914150952187" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/><path d="M197.74745062587888 181.80585929739968 L207.00726006183342 178.3914150952187 L198.31062986878842 173.72546146434988" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/>
<path d="M146.21313195820008 176.02535106477703 L207.78686804179992 232.37464893522298" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/><path d="M198.41324822975068 229.28632388446198 L207.78686804179992 232.37464893522298 L203.88169610464868 223.31086759732176" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/>
<path d="M145.91483988829438 176.30941295618535 L208.08516011170562 251.29058704381464" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/><path d="M199.22293295597225 246.94738202445603 L208.08516011170562 251.29058704381464 L205.4583479376727 241.77731432606117" fill="none" stroke="#3B82C4" stroke-width="1" stroke-dasharray="4 3"/>
<text x="42" y="292" font-size="10" fill="currentColor" opacity="0.65">six direct references</text>
<rect x="380" y="42" width="370" height="270" rx="8" fill="none" stroke="currentColor" stroke-width="1.2" opacity="0.45"/>
<text x="396" y="64" font-size="11" fill="currentColor" opacity="0.7">after</text>
<rect x="400" y="145" width="100" height="58" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="450" y="167.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">composition root</text>
<text x="450" y="180.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">assemble</text>
<rect x="580" y="70" width="107.075" height="48" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="633.5375" y="94" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">issue feature</text>
<rect x="580" y="145" width="135.95000000000005" height="48" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="647.975" y="169" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">discussion feature</text>
<rect x="580" y="220" width="101.3" height="48" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="630.65" y="244" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">pull feature</text>
<rect x="545" y="82" width="24" height="22" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="557" y="93" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor"></text>
<rect x="545" y="157" width="24" height="22" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<text x="557" y="168" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor"></text>
<rect x="545" y="232" width="24" height="22" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.5"/>
<text x="557" y="243" font-size="14" text-anchor="middle" dominant-baseline="central" fill="currentColor"></text>
<path d="M501.4569287935359 171.3775281716354 L543.5430712064641 95.62247182836461" fill="none" stroke="#00A876" stroke-width="2"/><path d="M542.7126217941486 105.45674118473191 L543.5430712064641 95.62247182836461 L535.6319478575642 101.523033442185" fill="none" stroke="#00A876" stroke-width="2"/>
<path d="M502.9736837020479 173.60350883972694 L542.0263162979521 168.39649116027306" fill="none" stroke="#D55E00" stroke-width="2"/><path d="M533.640528258177 173.60043763885687 L542.0263162979521 168.39649116027306 L532.5700021254397 165.57149164332753" fill="none" stroke="#D55E00" stroke-width="2"/>
<path d="M501.63880334164077 176.51283179051583 L543.3611966583592 240.48716820948417" fill="none" stroke="#CC79A7" stroke-width="2"/><path d="M535.0524637162406 235.16105734915166 L543.3611966583592 240.48716820948417 L541.8371095506333 230.73628832672162" fill="none" stroke="#CC79A7" stroke-width="2"/>
<path d="M571.9876796194031 93.27160723812756 L577.0123203805969 93.72839276187244" fill="none" stroke="#00A876" stroke-width="1.2"/>
<path d="M571.9876796194031 168.27160723812756 L577.0123203805969 168.72839276187244" fill="none" stroke="#D55E00" stroke-width="1.2"/>
<path d="M571.9876796194031 243.27160723812756 L577.0123203805969 243.72839276187244" fill="none" stroke="#CC79A7" stroke-width="1.2"/>
<rect x="545" y="274" width="170.60000000000002" height="30" rx="8" fill="none" stroke="#56B4E9" stroke-width="1.5"/>
<text x="630.3" y="283.15" font-size="9" text-anchor="middle" dominant-baseline="central" fill="currentColor">shared spine</text>
<text x="630.3" y="294.85" font-size="9" text-anchor="middle" dominant-baseline="central" fill="currentColor">transport / render / runtime</text>
<text x="576" y="34" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.65">ports are registration entrypoints</text>
<text x="20" y="330" font-size="10" fill="currentColor" opacity="0.6">schematic — arrow count represents ownership crossings, not runtime traffic</text>
</svg>
```

左側の before は模式図である。実際には3 feature だけではなく、workspace/auth/label/events/preview もあった。重要なのは、composition root が feature の内部実装を direct に名指ししていたことだ。右側の after では、feature が registration entrypoint という小さい port を持ち、root はそれを assemble する。transport/render/runtime の shared infrastructure は feature の中に散らかった helper ではなく、独立した所有者になった。

zatudan では3段階で進んだ。

| 段階 | 範囲 | 主な結果 |
| --- | --- | --- |
| 第一回 | `export/store/gitrepo/client` | SQL、git 実行、DTO 変換、test fixture の所有者を file として分けた |
| 第二回 | `api/cli/web` | route/command registration を feature file へ移し、transport/render/runtime/output を shared infrastructure にした |
| 第三回 | lint 導入と `shrink` | exportedness を狭め、story build も検査し、`make check-declscope` に固定した |

最終的に `make check-declscope` は boundary/shrink を通常 build と story build の両方で 0 件にした。baseline は残っていない。

## この記事の読み方

この bundle は5つに分かれている。

- この face: declscope の意味と結論
- [01-zatudan-changes.md](01-zatudan-changes.md): zatudan で具体的に何が変わったか
- [02-useful-and-not-useful.md](02-useful-and-not-useful.md): 役に立つ部分と盲信できない部分
- [03-if-every-warning-became-a-package.md](03-if-every-warning-became-a-package.md): 全 warning を package split まで進めた反実仮想
- [04-namespace-and-maintenance.md](04-namespace-and-maintenance.md): 2026-12-15 の追記。qualify、file name/namespace/core の再解釈と定期 maintenance

先に1つだけ強調しておく。declscope はかなり役に立ったが、それは「warning を直す」からではない。warning が教えてくれる所有権の歪みを、file move、registration 抽出、symbol rename、shared 注釈、namespace/core 指定のどれで直すかを人間が選んだからである。
