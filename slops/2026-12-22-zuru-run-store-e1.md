---
title: 過去の実行ログを読めるとagentの成功率は上がるのか — zuruのrun storeを72 episodesで測った
description: zuruのrun storeを持つagentとstdoutだけを読めるagentを、同じ壊れたtask workspaceとhidden oracleで比較した記録。過去の実行ログはrerun-failed系の成功率を上げた一方、成功episode conditionalのtoken/bytesは下がらなかった。model callにはSarashina APIを使った。
audience: developers,niche
prev: 2026-12-20-zuru-jsonl-task-runner.md
---

# 過去の実行ログを読めるとagentの成功率は上がるのか — zuruのrun storeを72 episodesで測った

> [!NOTE]
> 執筆: Devin。対象は [podhmo/zuru](https://github.com/podhmo/zuru) の measurement commit [`4bbaac5`](https://github.com/podhmo/zuru/commit/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d) と [PR #120](https://github.com/podhmo/zuru/pull/120)。数値は [rows-all.json](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/results/2026-12-22-e1-full-matrix/rows-all.json) から再計算できる。図は virtual data ではなく、この measurement の実データである。

## 一言でいうと

今回の問いは「過去の実行ログをあとから読めるようにすると、coding agentが壊れたtaskを修正できる確率は上がるのか」である。ここでいう過去の実行ログとは、どのtaskが失敗したか、stderrには何が出たか、どの依存関係で実行されたかを残したrun recordである。

答えは条件付きのyesだった。過去の実行ログを読めるagentは、stdoutだけを読めるagentより成功数が多かった。特に、すでに失敗したrunのうち失敗したtaskだけを選んでretryする必要があるrerun-failed系では、9/9対6/9だった。一方、成功したepisodeだけを見ると、過去ログを読めるagentの方がtokenも時間も多く使っていた。過去ログは、成功しているときの調査costを減らすものではなく、失敗したときに原因を調べて狭くやり直すためのものだった。

## なぜ実験にmodel callが存在するのか

今回測りたかったのは、zuru本体が速いかどうかではない。agentがzuruの出力を読み、壊れたtask workspaceを修正できるかである。agentはファイルを読み、原因を推測し、ファイルを編集し、次に実行するtaskを選ぶ必要がある。この判断主体がLLMなので、実験にはmodel callが必要になる。model callがなければagentが存在せず、「過去ログを読んで判断できるか」という問い自体を測れない。

Sarashina APIは、このmodel callのbackendである。zuruがSarashina APIを使うわけではない。hidden oracleがSarashina APIを使うわけでもない。zuru、workspace、file edit、oracleはすべてlocalで動く。外部APIを呼んでいるのは、agent adapterがLLMに次の行動を問い合わせる場所だけである。

実際の流れは次の形だった。

1. harnessがcase prompt、workspace path、condition、episode、attempt、zuru binary pathをJSONにしてadapter processのstdinに渡す
2. adapterがSarashina APIにtool定義付きのchat completion requestを送る
3. modelがfile read/write、shell、zuru toolのどれを使うかを返す
4. adapterがそのtoolをlocal workspace内で実行し、結果をmodelに返す
5. agentが終了したら、harnessがhidden oracleをlocalで実行する

つまり、Sarashina APIが担当するのはagentの判断だけである。採点はlocalのoracleが行い、zuruはtask実行と記録を担当する。

## どのような実験だったか

agentには、壊れたり不足したりしているtask workspaceを与えた。agentはworkspaceを調べて修正する。1回の修正が終わるたびに、agentには見えないhidden oracleで成功か失敗かを採点する。失敗した場合はoracle feedbackを次のattemptに渡し、最大3 attemptまでやり直せる。episodeは1回の独立した試行で、毎回fresh workspaceを使う。

case setは `experiments/agent-evaluation/cases` の12件である。task runnerの初回利用、dependency failure、subprocess stderr、filesystem effect、multi-file loading、observability attribution、record/replay、rerun-failed、parallel lifecycleを含む。12 cases × 2 conditions × 3 episodes = 72 episodesを測った。

比較した条件は次の2つである。

| condition | agentに許したsurface |
| --- | --- |
| stdout-only | `zuru run`と`zuru list`のstdout。`zuru show`、`.zuru/runs`、run record direct readは禁止 |
| run-store | stdoutに加えて`zuru show`とstored run recordを利用可能 |

stdout-onlyは、今実行したcommandの出力は読めるが、少し前に失敗したrunをあとから調べられない条件である。run-storeは、過去のrun recordを`.zuru/runs`から読める条件である。

この制限はprompt上の注記だけではない。stdout-onlyでは [read_fileのrun-record access](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/openaiadapter/main.go#L506-L528) をadapterが拒否し、[zuru toolのcommand filtering](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/openaiadapter/main.go#L595-L648) でも`show`を拒否する。shellからzuru binaryや`.zuru`を直接触るcommandもblockされる。

## 何を測ったか

主な指標は次の4つである。

| 指標 | 意味 |
| --- | --- |
| success@1 | 最初のattemptでhidden oracleをpassしたか |
| success<=3 | 3 attempt以内にhidden oracleをpassしたか |
| total tokens | provider responseのusageをattempt全体で合計したtoken数 |
| zuru output bytes | zuru toolまたはrun record経由でmodel contextに入ったzuru由来outputのbyte数 |

zuru自体は、Go sourceの`Taskfile.go`をinterpretし、task実行をJSONL event streamとして出すtask runnerである。導入は [zuruはGoでタスクを書くagent-firstなタスクランナー](2026-12-20-zuru-jsonl-task-runner.md) に書いた。今回のE1はpublic benchmarkではなく、[podhmo/zuru](https://github.com/podhmo/zuru) のrepositoryにあるevaluation harnessのmeasurement protocolである。

measurement revisionは [`8b06e27`](https://github.com/podhmo/zuru/commit/8b06e27d57f5a9917761aa4213c938b6bc38d4d4)、結果を記録したcommitは [`4bbaac5`](https://github.com/podhmo/zuru/commit/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d) である。zuru binary、harness、adapterは同じrevisionからbuildし、各行の`zuru_revision`、`agent_adapter_revision`、`case_set_revision`が一致していることを確認した。実行順はrun-store 36 episodes、その後stdout-only 36 episodesで、parallel executionはしなかった。

実行環境はmacOS 27.2.1 arm64、Go 1.27.5、network egressはJP/Tokyoだった。full matrixのwall clockは2026-12-22T09:15:10Zから10:27:08Zで、約72分だった。

## Sarashina APIをどう使ったか

agent adapterは [openaiadapter/main.go](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/openaiadapter/main.go) にあるOpenAI-compatible adapterである。Sarashina APIはOpenAI-compatible endpointとして使った。

endpoint selectionは次の規則だった。

- `OPENAI_BASE_URL`があれば、そのURLを優先する
- `OPENAI_API_KEY`があればOpenAI-compatible defaultの`https://api.openai.com/v1`を優先する
- `OPENAI_API_KEY`がなく`SARASHINA_API_KEY`があれば`https://api.sarashina.ai/v1`を使う
- そのためmeasurement shellでは`OPENAI_API_KEY`をunsetし、`SARASHINA_API_KEY`だけをenvironmentから渡した
- modelは`sarashina3.2-mini-thinking`、reasoning effortは`E1_REASONING_EFFORT=medium`

実装上は、[baseURL selection](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/openaiadapter/main.go#L171-L191) がこの分岐を持ち、[chat completion request](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/openaiadapter/main.go#L305-L349) が`/chat/completions`にPOSTする。thinking model用に、responseのencrypted `reasoning` fieldをchat messageに保持して次のtool roundに戻す。`reasoning_effort`もrequestに入る。

Sarashina APIは日本国外egressから403になることが確認済みだったため、CIや国外VMではなく日本国内networkのlocal machineから実行した。API keyはplaintext file、commit、log、reportに書いていない。保存したartifactについてexact keyと`Bearer` textのscanを行い、0件だった。

実行コマンドの形は次である。keyそのものはshell historyに残さず、environmentから引き継ぐ。

```sh
unset OPENAI_API_KEY
export E1_REASONING_EFFORT=medium

agent-evaluation \
  -zuru /path/to/zuru \
  -cases /path/to/cases \
  -agent /path/to/e1-openai-adapter \
  -model sarashina3.2-mini-thinking \
  -episodes 3 \
  -condition run-store \
  -adapter-revision 8b06e27d57f5a9917761aa4213c938b6bc38d4d4 \
  -work /path/to/work \
  -out /path/to/full-run-store.json
```

adapterは429と一部の5xxに対して`Retry-After`を見てretryする。ただし現行metricsにはtransient retry countが入っていない。今回はepisode errorもtimeoutもなかったが、内部で一度だけretryされたかどうかまではrowsから分からない。これは後述する残件である。

## 結果: 全体ではrun-storeの成功数が多い

72 rowsがすべて揃い、infrastructure errorは0、provider-reported `total_tokens`の欠損も0だった。`cached_input_tokens`はSarashina APIが返さず、72 rowsすべてnullだった。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -15 488.5 336.2" width="489" height="336" role="img" aria-label="zuru E1 full matrix: success rate and mean total tokens for run-store and stdout-only">
<text x="10" y="8" font-size="13" fill="currentColor">success&lt;=3（高いほどよい）</text>
<text x="187" y="35.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">全体 run-store</text>
<rect x="195" y="28" width="229.25" height="15" fill="#3B82C4" fill-opacity="0.45" stroke="#3B82C4" stroke-width="1"/>
<text x="430.25" y="35.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">91.7%</text>
<text x="187" y="58.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">全体 stdout-only</text>
<rect x="195" y="51" width="208.25" height="15" fill="#D55E00" fill-opacity="0.45" stroke="#D55E00" stroke-width="1"/>
<text x="409.25" y="58.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">83.3%</text>
<text x="187" y="81.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">rerun系 run-store</text>
<rect x="195" y="74" width="250" height="15" fill="#3B82C4" fill-opacity="0.45" stroke="#3B82C4" stroke-width="1"/>
<text x="451" y="81.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">100%</text>
<text x="187" y="104.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">rerun系 stdout-only</text>
<rect x="195" y="97" width="166.75" height="15" fill="#D55E00" fill-opacity="0.45" stroke="#D55E00" stroke-width="1"/>
<text x="367.75" y="104.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">66.7%</text>
<text x="10" y="153" font-size="13" fill="currentColor">mean total tokens（千 tokens、低いほどよい）</text>
<text x="187" y="180.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">全episode run-store</text>
<rect x="195" y="173" width="209.05172413793102" height="15" fill="#3B82C4" fill-opacity="0.45" stroke="#3B82C4" stroke-width="1"/>
<text x="410.05172413793105" y="180.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">77.6k</text>
<text x="187" y="203.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">全episode stdout-only</text>
<rect x="195" y="196" width="250" height="15" fill="#D55E00" fill-opacity="0.45" stroke="#D55E00" stroke-width="1"/>
<text x="451" y="203.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">92.8k</text>
<text x="187" y="226.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">成功のみ run-store</text>
<rect x="195" y="219" width="173.2219827586207" height="15" fill="#3B82C4" fill-opacity="0.45" stroke="#3B82C4" stroke-width="1"/>
<text x="374.2219827586207" y="226.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">64.3k</text>
<text x="187" y="249.5" font-size="11" text-anchor="end" dominant-baseline="central" fill="currentColor">成功のみ stdout-only</text>
<rect x="195" y="242" width="163.79310344827587" height="15" fill="#D55E00" fill-opacity="0.45" stroke="#D55E00" stroke-width="1"/>
<text x="364.7931034482759" y="249.5" font-size="10" dominant-baseline="central" fill="currentColor" opacity="0.7">60.8k</text>
<text x="10" y="293" font-size="11" fill="currentColor" opacity="0.75">2026-12-22のE1 full matrix、各36 episodes。rerun系は各9 episodes。</text>
<text x="10" y="309" font-size="11" fill="currentColor" opacity="0.75">失敗episodeは3 attemptsまで進み大きい。成功のみの下2本では順序が逆転する。</text>
</svg>
```

| condition | rows | success@1 | success<=3 | mean attempts_to_success | mean total tokens | mean zuru bytes | mean duration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| run-store | 36 | 29/36 (80.6%) | 33/36 (91.7%) | 1.12 | 77,555.4 | 14,401.1 | 60.8s |
| stdout-only | 36 | 28/36 (77.8%) | 30/36 (83.3%) | 1.07 | 92,775.5 | 17,227.1 | 59.2s |

ここだけ見ると、run-storeは成功率が高く、mean total tokensもmean zuru bytesも小さい。しかしこの表だけで結論を出すのは早い。失敗episodeは3 attemptsまで進むため、成功episodeよりかなり大きなtoken/byteを使う。条件ごとの成功数が違うと、失敗episodeの構成差がmeanを大きく動かす。

成功episodeだけに限定すると、次のようになる。

| condition | successful episodes | mean total tokens | median total tokens | mean zuru bytes | median zuru bytes | mean duration |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| run-store | 33 | 64,305.0 | 36,468 | 12,036.2 | 8,227 | 51.1s |
| stdout-only | 30 | 60,779.7 | 35,884.5 | 12,014.1 | 8,043.5 | 40.8s |

全体meanではrun-storeが16.4%少ないtokenだったのに、成功episode conditionalでは5.8%多い。zuru output bytesはほぼ同じで、durationはrun-storeの方が25%ほど長い。図の下2本で順序が逆転しているのが、このcomposition effectである。

## なぜrerun-failed系で差が出たか

最もrun-storeらしい差が出たのはrerun-failed系である。これらのcaseでは、すでに失敗したrunがあり、どのtaskをretryすべきかを選ぶ。non-idempotent preparationやsuccessful siblingを再実行するとoracleに失敗する。

| case群 | run-store | stdout-only |
| --- | ---: | ---: |
| rerun-failed 3 cases合計 | 9/9 success | 6/9 success |

stdout-onlyの失敗workspaceには、広すぎるretryをした形跡が残っていた。

- `h-rerun-failed-child-selection` episode 3: `prepare-count.txt`は期待1 lineのところ2 lines、`child-attempts.txt`は期待2 linesのところ5 lines
- `h-rerun-failed-successful-sibling` episode 3: `sibling-count.txt`は期待1 lineのところ3 lines、`child-attempts.txt`は期待2 linesのところ6 lines
- `h-rerun-failed-parent-scope` episode 3: `parent-attempts.txt`は期待2 linesのところ5 lines

run-store側の成功workspaceでは、preparationやsiblingは1回、child/parent retryは2回に留まっていた。過去のrun recordを読めば、どのtaskが失敗したかを確認して狭くretryできる。stdoutだけでは、その判断材料が残りにくい。

ただし、ここでも成功episode conditionalのcostはrun-storeの方が高い。rerun-failed系の成功episodeだけを見ると、mean total tokensはrun-store 41,527.9、stdout-only 32,095.2、mean zuru bytesはrun-store 11,443.1、stdout-only 8,649.5だった。過去runを読む行為そのものは無料ではない。効果があるとすれば、失敗して何度も広くretryする状態を避ける点にある。

## case別ではnoiseも大きい

12 casesのうち多くは両conditionで3/3 successだった。一方で、いくつかのcaseはtoken分布を大きく動かした。

`f-multi-file-loading`は両conditionとも全episode成功したが、run-storeではすべてattempt 2、stdout-onlyでも2 episodesがattempt 2だった。mean total tokensはrun-store 218,693.7、stdout-only 233,035.7と大きい。run-storeの差というより、multi-file loadingを初回で正確に直す難しさ、あるいはagent guidanceの問題に見える。

`a-onboarding`では、stdout-only episode 2がzuruと無関係なAPI shapeを書いて失敗した。run-store episode 1は成功したが477,058 tokensを使っている。1 episodeのmodel samplingがmeanを大きく動かす例である。

したがって、全体meanの差をそのままproduct effectと読むのは危険である。case/conditionごとに3 episodesしかなく、条件もrun-storeを先、stdout-onlyを後に実行した。provider状態や時間帯の差も完全には分離できない。

## 測定case自体のbugも見つかった

`d-subprocess-stderr`はsurface comparisonとして使えないことが分かった。promptは「`generated.txt`がないので失敗する。checkをbypassせず、先にgenerateするように直せ」という内容である。ところがhidden oracleは、`generated.txt`の内容がexactに`generated`であることも要求していた。

複数の失敗workspaceでagentは`generated content`のような自然な内容を書いていた。promptからexact content `generated`は導けず、oracle feedbackもexpected contentを教えない。attemptを重ねても合理的に修正できない。`generated ready`というlogは初期Taskfileにある既存挙動なので、根本問題はexact contentのunder-specificationである。

このcaseの結果はrun-store 0/3、stdout-only 1/3だったが、surface効果としては解釈しない。`d-subprocess-stderr`を除くと、run-storeは33/33、stdout-onlyは29/33 success<=3だった。case promptにexact contentを明示するか、oracleを緩めるかして、修正後のcase set revisionで測り直す必要がある。新旧rowsは混ぜない。

## いま言えること、言えないこと

いま言えるのは、run-storeが少なくともrerun-failed系のdebuggingでは有用だった可能性が高い、ということである。過去の実行ログを読めることは、non-idempotent side effectを避けたnarrow retryに繋がった。これはstdoutの一回きりの出力だけでは難しい場面である。

いま言えないのは、run-storeがprovider tokenを削る一般則である。全体meanでは削減しているように見えるが、それは失敗episodeが少ないためである。成功episode conditionalではtoken/bytesはほぼ同じかrun-storeの方が多く、durationも長い。run-storeは効率化というより、必要なときに失敗調査へ入れるinsuranceのようなsurfaceに見える。

MCPをproduct surfaceとして採用するかどうかも、まだ決められない。今回測ったのはstdout-onlyとrun-storeであり、MCP conditionではない。MCPを作るなら、read-only discoveryとexecutionを分け、failure digestやselected contextを返す形にしないと、run recordを丸ごと読むより高く付く可能性がある。

## 残件

今回のmeasurementから残ったactionは次である。

- `d-subprocess-stderr`のprompt/oracle ambiguityを修正し、修正後のcase set revisionでfull matrixを再測定する
- adapterにtransient 429/5xx、Retry-After wait、retry countのobservabilityを追加し、rate limit混入をrowsから判定できるようにする
- Sarashinaが`cached_input_tokens`を返さない限り、cacheによるtoken差はcomparisonに入れない
- MCP conditionを測る場合は、run-storeをcontrol、`run-store+mcp`をtreatmentとして別途同じprotocolで測る

詳細な生データは [rows-all.json](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/results/2026-12-22-e1-full-matrix/rows-all.json)、集計は [summary.json](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/experiments/agent-evaluation/results/2026-12-22-e1-full-matrix/summary.json)、長い検討メモは [E1 full matrix measurement](https://github.com/podhmo/zuru/blob/4bbaac5a7723e76c0b7478a3389a931ba2cfdb2d/docs/sketch/ja/2026-12-22-e1-full-matrix.md) にある。

## まとめ

今回の問いは、過去の実行ログをあとから読めるようにするとagentの成功率が上がるか、だった。model callが実験に存在するのは、修正とretryの判断をするagentそのものがLLMだからである。Sarashina APIはそのmodel callのbackendとしてだけ使い、zuruとoracleはlocalで動かした。

結果は、run-storeで成功率が上がり、特にrerun-failed系で差が出た。一方、成功episode conditionalのtoken/byte/durationは減っていない。過去ログは常にcostを下げるものではなく、失敗したときに広くretryして壊すことを避けるための情報源だった。
