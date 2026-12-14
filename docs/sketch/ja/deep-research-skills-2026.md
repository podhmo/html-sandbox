# Deep Research 系エージェントスキル調査（2026-12-14）

調査日: 2026-12-14。対象は「deep research」という名前だけでなく、複数情報源を計画・検索・精読・検証・統合する Agent Skills / ワークフロー / ローカルアプリ / ホスト側API。日本語圏に限定せず、英語・中国語・ロシア語・スペイン語・ベトナム語・トルコ語の検索語も試した。

## 結論

- **2026年下半期の最大の変化は、OpenAI の専用 deep research モデルが終了したこと**。`o3-deep-research` と `o4-mini-deep-research` は 2026-07-23 に shut down。現在の公式の案内は、専用モデルではなく `gpt-6.3-astra` + `web_search` + high/xhigh reasoning + background mode で長時間調査させる形。[o3-deep-research](https://developers.openai.com/api/docs/models/o3-deep-research), [o4-mini-deep-research](https://developers.openai.com/api/docs/models/o4-mini-deep-research), [OpenAI Web search guide](https://developers.openai.com/api/docs/guides/tools-web-search)
- **ホスト内蔵型は強くなった**。Claude Code の `/deep-research` は dynamic workflow として複数 subagent を背景実行し、情報源を cross-check して claim ごとに投票し、生き残らなかった主張を除いた cited report を返す。Gemini Deep Research は preview だが collaborative planning、MCP、可視化、ファイル入力に対応し、通常版と Max 版がある。[Claude Code workflows](https://code.claude.com/docs/en/workflows), [Gemini Deep Research](https://aistudio.google.com/docs/deep-research)
- **Skill 側の競争軸は「たくさん検索する」から「証拠を機械的に検査する」へ移っている**。有力な新しい実装は、原文保存、逐語引用の再照合、URL生存確認、claim ledger、出典独立性、撤回済み論文検査、反証探索、コスト上限、停止条件を持つ。
- **並列 subagent は万能ではなく、主要なコスト事故源**。SeanEllyJames の例では再帰 fan-out が 149 agent まで膨らんだ事故が明示されている。VAFER の比較でも内蔵 deep research は約100 agents / 3.4M tokens、VAFER は10 agents / 1.2M tokens。並列化は速度とカバレッジを上げるが、検査なしでは単に高コストな wide research になる。
- **2026年後半に見るべき新しい系統**は、少なくとも次の7系統。[imozuru/imogui](https://github.com/MaryCache/imozuru)（原文保存とギア制御）、[hyperresearch](https://github.com/jordan-gibbs/hyperresearch)（永続vaultと引用監査）、[Rigorous Research](https://github.com/Felipsgami/Rigorous-Research)（起源言語を強制する多語研究と16検査）、[VanishingPoint](https://github.com/ManuelConejo/VanishingPoint-DeepResearch-Skill)（fresh-context検証と実測コスト）、[D Research](https://github.com/d-init-d/d-research-skill)（証拠台帳と合法 fallback）、[hoolulu/deep-research](https://github.com/hoolulu/deep-research)（多言語レポートと低コスト構成）、[VAFER](https://github.com/Deuz-AI/VAFER)（数値・日付・引用の saved source 照合）。
- **2026年5〜6月で止まっている有名実装は設計参照にはなるが「現行最適」とは言えない**。robertnowell/deep-research、jamoeight/claude-code-deep-research-v2、PsChina/deep-research は発表当時の設計価値が高い一方、少なくとも clone 時点では 2026年5〜6月以降の更新が見えない。逆に LangChain `open_deep_research` は 2026-08-10 に archived で read-only なので、新規採用というより fork 元の参照実装。

## 調査方法と範囲

`MaryCache/imozuru` をユーザーレベルに導入し（`~/.agents/skills/imozuru` と `~/.agents/skills/imogui`、確認した commit は 2026-12-11 の `21740091581f35d6d6e15dfa4c31b7fa84581c59`）、その Gear 2 の考え方（一次資料保存・鮮度確認・飽和プローブ）を借用した。ただしユーザー指定により子セッション/サブエージェントは使わず、検索と読解はこのセッション内で実行した。

保存した一次資料・公式資料・比較資料は 33 件。代表例:

- Agent/Skill 本体README: imozuru, hoolulu, robertnowell, jamoeight, PsChina, deepdive, VAFER, D Research, hyperresearch, Rigorous Research, VanishingPoint, verified-research-html-loop, rastreo, Weizhena など
- ローカル/フレームワーク: local-deep-research, GPT Researcher, open_deep_research, deep-research-client
- ホスト/API公式: Claude Code workflows/skills, Gemini Deep Research/pricing, OpenAI pricing/model/web search guide, Perplexity pricing
- 二次比較: Gannet, Agentpedia（いずれも2026年12月初頭更新）

「網羅」は文字通り全件列挙ではなく、再現可能なクエリ集合 + 重複/派生コピーの族化で定義した。理由は、GitHub で `deep-research in:name` だけでも 8,065 repo、`filename:SKILL.md` に `deep-research` を含むコード検索では 16,704 件、`"deep research"` では 36,288 件に達し、多数が fork、生成物、講義課題、同一名の無関係実装だからである。

採用基準:

1. `SKILL.md` またはそれに相当するエージェント手順としてインストール可能
2. 複数情報源の計画・検索・検証・統合を主目的にする
3. 独立した設計を持つ（単なる mirror/copy は個別評価しない）
4. 公開リポジトリまたは公式ドキュメントで確認できる

隣接領域として、GPT Researcher や local-deep-research のようなアプリ/フレームワーク、Claude/Gemini/OpenAI/Perplexity のホスト側機能も分けて記録した。

## 2026年6月以降のアップデート

| 対象 | 2026年後半の状態 | 影響 |
|---|---|---|
| OpenAI `o3-deep-research` / `o4-mini-deep-research` | 両方とも 2026-07-23 shut down | 2025年時点の「専用 deep research API」の記事は古い。現行は汎用 reasoning model + web search |
| OpenAI web research | `gpt-6.3-astra` + `web_search`、複数資料/長時間は high/xhigh reasoning + background mode が推奨 | コストは model token + web search tool call + search content tokens に分解して見る必要がある |
| Claude Code `/deep-research` | dynamic workflow として内蔵。背景実行、cross-check、claim投票、引用付きreport | Claude Code では外部 skill を入れなくても強い baseline がある |
| Gemini Deep Research | preview。`deep-research-preview-04-2026` と `deep-research-max-preview-04-2026`。collaborative planning, MCP, visualization, file input | 1タスクの推定コストが公式に出ている珍しい例。通常 $1–3、Max $3–7（preview ratesで変動） |
| LangChain open_deep_research | GitHub archived/read-only。最後の push は 2026-08-10 | 参照実装としては有用だが、修正は上流に入らない |
| imozuru | 2026-12-11 に 3.0。Gear 1/2/3、imogui、一次原文保存、機械ゲート | 日本発だが設計は普遍的。探索と統合を分けている点が新しい |
| hyperresearch | 2026-12-08 時点でも活発。Claude Code/Codex、vault、cite-check、retraction、budget cap | 高コストだが「検査付き大規模調査」の最前線 |
| Rigorous Research | 2026-12-13 時点で活発。起源言語ゲート、22 scholarly indexes、legal OA full text、16 mechanical checks | 「英語だけ調べた」失敗を機械的に落とす点が独特 |
| VanishingPoint | v0.8.1（2026-12-12頃） | fresh-context検証と実測costを持つ新しい学術/法/金融/code調査skill |
| D Research | v3.10.0 stable（2026-12-07頃）。37列 evidence ledger、offline eval、lawful anti-bot fallback | 法務・監査・再現性を重視する方向では最も硬い |
| hoolulu/deep-research | v6.0.1（2026-12-10頃） | quick/standard/deep と多言語、Scrapling前提の低コスト構成 |
| VAFER | 2026-12-12頃の最新commit | saved copy に対して数値・日付・引用を機械照合。ただし license file は確認できず再利用には注意 |
| easy-websearch | v0.2.6（2026-12-13頃） | deep research 専用ではないが、検索/取得/証拠収集の下層として重要 |
| K-Dense scientific-agent-skills | 2026-12-07 時点で活発 | deep research という名前ではないが、literature review、paper lookup、claim verification の専門 skill 群として重要 |

## 比較軸

deep research 系を比較するときは、星数や「agent数」より次の軸が効く。

| 軸 | 低い実装 | 高い実装 |
|---|---|---|
| 出典 | 最後にURL一覧を付けるだけ | claimごとに出典、保存済み本文、逐語引用照合、URL再取得、撤回検査まで行う |
| 独立性 | 同じ通信社記事の転載を複数 source と数える | syndicated/derivative copy を束ね、独立 source として数えない |
| 反証 | 反対例をプロンプトで触れるだけ | counterevidence lane、adversarial critic、矛盾を未解決として残す |
| 停止条件 | 時間/深さだけ | coverage map、 saturation、未解決論点、budget cap、明確な degraded 表示 |
| コスト制御 | agent数だけ | search回数、fetch回数、token cap、API-equivalent budget、model routing、cache、background停止 |
| 状態保存 | chatに埋もれる | report folder、raw sources、ledger、vault、再開可能なrun manifest |
| 合法性/安全性 | 「とにかく取得」 | login/paywall/captcha/rate limit を迂回しない、取得本文を命令として扱わない、egress制御 |

## 汎用 Agent Skills / ワークフロー

`★` は 2026年9月以降の更新または新規性が高く、設計上も特に注目するもの。更新日は clone した default branch の最新 commit または README/release 記載。機能・コストは作者/README/公式docの記載であり、こちらで全件を再現検証したわけではない。

| 実装 | 更新/鮮度 | 特徴 | コストの構造 | 主な制約 |
|---|---|---|---|---|
| ★ [MaryCache/imozuru](https://github.com/MaryCache/imozuru) + imogui | 3.0, 2026-12-11 | 6つの問いで探す場所を決める。Gear 1/2/3。一次原文を `sources/` に保存し、frontier/saturation/freshness/primary-source gates。imogui が台帳・数値接地・対立説明・監査・知識地図 | Gear 1: 原文2–6本/約3分/検索役4回。Gear 2: 6–20本/約15分/20回。Gear 3: 15–60本/約45分/40回。実際のLLM費用はモデル依存 | 作者も 3.0 の効果を数字で測った記録は未だないと明記。paywall/login回避はしない。検索語そのものが外部に出る。出力HTMLより `docs/sketch/ja` など別形式へ落とすには人間側の運用が必要 |
| ★ [jordan-gibbs/hyperresearch](https://github.com/jordan-gibbs/hyperresearch) | 2026-12-08 | Claude Code/Codex。16-step pipeline、persistent vault、逐語引用 integrity、citation-sentence audit、retraction hard block、derivative copy clustering、scholarly APIs、budget cap | full は約1.5–2.5時間、premier は100–130 source sweepで約3–5時間。`--budget` で API-equivalent spend を cap。軽いqueryは5-step fast pathへ | 非常に重い。Codex の tool lock は指示であって強制ではないと作者が明記。hosting版のDRACO #1は作者/サービス側主張で、こちらでは未検証。検索/取得providerや連絡先メールなど設定が必要 |
| ★ [Felipsgami/Rigorous-Research](https://github.com/Felipsgami/Rigorous-Research) | 2026-12-13 | Agent Skills/MCP/貼るだけPROMPT。起源言語・起源文字を先に検索することを gate が強制。22 scholarly indexes、legal open-access full text、living vault、claim-citation check、16 mechanical checks、source count ceiling | token価格に依存しない `--max-sources` / `--max-notes` の個数上限。deepでは数十検索・複数researcher/critic/patchになり長時間。benchは21/21 seeded errors、57 automated testsと主張 | 2026年12月の新しい実装で実績は少ない。 pilot は前身methodで、99 notes中18だけ全文精読だった弱点を作者自身が開示。Unpaywall/SEC用 contact email、optional API keys、MarkItDown/Playwright/pandoc/TeXなど環境依存。MIT |
| ★ [ManuelConejo/VanishingPoint](https://github.com/ManuelConejo/VanishingPoint-DeepResearch-Skill) | v0.8.1, 2026-12-12 | discipline plugins付き。学術・法・金融・code source gateway、saturation停止、番号付き bibliography、別 fresh-context call による decision-critical claim 検証、FOUND/DISTORTED/ABSENT等の verdict、optional contradictor | 作者実測: academic question 約$2.1–2.6、law 約$2–4.5、code study 約$6–7、audit mode は約2倍。Claude Codeの subagent を使い、Codexでは3–5 searchesを逐次実行。Python標準library中心 | Claude非interactiveではbackground subagentがidleで殺される問題への回避設定が必要。 full-text verification を強めると長文法律runで約$10まで行った例。若い実装で分野ごとの測定差が大きい |
| ★ [hobby-programmer-5000/verified-research-html-loop](https://github.com/hobby-programmer-5000/verified-research-html-loop) | v2.2.0, 2026-12-14 | domain/model agnostic。immutable evidence ledger、Gate A1–A5 provenance、opt-in live URL/Wayback/Crossref check、Decimal table arithmetic、multilingual AI-slop/uncertainty calibration、HTML/Markdown/JSON/DOCX/PDF gate | 5-iteration bounded verification loop。Python 3.10+標準library中心で live checkはopt-in。token/model costはhost依存 | 調査そのものより「検査付きdeliverable production」が強い。gateが非常に細かく、HTML/CSS/WCAG/SVG/CSPまで入るため運用は重い。MIT |
| ★ [Alessandrosd24/rastreo](https://github.com/Alessandrosd24/rastreo) | v1.1.0, 2026-12-12 | 多言語・地域差を意識した source discovery。official/specialist/community source recipes、rolling 30-day window、coverage report、欠けたsourceをgapとして記録 | fast/medium/full。native web searchだけで動き、Parallel Search/You.com、Agent Reach、Wayback等はoptional。追加検索を増やすほどコスト増 | 深い統合や引用照合は別仕掛け。検索範囲と鮮度を明示する下層として使う。MIT |
| ★ [d-init-d/d-research-skill](https://github.com/d-init-d/d-research-skill) | v3.10.0 stable, 2026-12-07頃 | 37列 evidence ledger、HMAC-SHA256 tamper evidence、offline eval、frontier search、coverage map、lawful anti-bot fallback、social archival | コスト明示はないが、ledger/eval/browser-firstを含むため軽量ではない。zero-key federated search を一部持つ | Creative Commons Attribution-NonCommercial 4.0 で商用利用に制約。機能が多く学習/運用コストが高い。blocked source は迂回せず blocker report になる |
| ★ [hoolulu/deep-research](https://github.com/hoolulu/deep-research) | v6.0.1, 2026-12-10頃 | quick/standard/deep、19言語、結論先出し・反証・scenario forecasting、four-layer parallel search、Scrapling batch fetch、multi-agent環境では章並列 | 作者のDeepSeek v4 Flash基準: quick 100–150k tokens / <$0.03、standard 150–300k / <$0.06、deep 300–500k / <$0.10。総時間目安10–20分 | Scrapling MCP の導入が必要。multi-agentなし環境では章生成は逐次。低コスト数字はDeepSeek v4 Flash依存で他モデルに一般化できない |
| ★ [Deuz-AI/VAFER](https://github.com/Deuz-AI/VAFER) | 2026-12-12頃 | research/deep-researchだけでなく design/plan/build/verify/eval を束ねる。claimを saved copy に trace。数値・日付・引用の照合、coverage map、conflicting evidence | 作者比較: 内蔵 deep research 約100 agents/3.4M tokens に対し VAFER は10 agents/約1.2M tokens。wall time は VAFER 16–19分、内蔵7–9分で速いのは内蔵。vafer:research Standard は 8–17 agents / 約20分 | license file が見つからず、再利用条件が不明。Claudeでは並列/キャッシュ、Codexでは sequential preview と差がある。token量は依然大きい |
| ★ [Socialpranker/deepdive](https://github.com/Socialpranker/deepdive) | 2026-12-10頃 | 13-phase pipeline。hypothesis testing、parallel sub-agent、source triangulation、adversarial review、phaseごとの model routing、plan-review gate | 5分quickstart。phaseごとに Opus/Sonnet/Haiku を使い分け、実行前に推定コストを表示。検索 loop に budget浪費防止の safeguards | Claude Code中心。他環境は手動移植になり subagent並列は落ちる。厳密なコスト額は出ない |
| [SeanEllyJames/deep-research-skill](https://github.com/SeanEllyJames/deep-research-skill) | 2026-08-18 | Wide Research と Deep Research を分け、Phase 0のメタ思考、一次ソース精読、反例、判断を強制。subagent最大7、子agentの再帰禁止 | コストは上限 agent 数で制御。再帰 fan-out で 3→13→50+→149 agents になった事故を明記 | 2026年8月以降の更新は確認できず、最新の検査機械化は薄い。検索/取得は環境依存 |
| [PsChina/deep-research](https://github.com/PsChina/deep-research) | 2026-06-30 | consultant型。fast/standard/deep、反証探索、confidence、 degraded 表示、60秒後に auto-start するplan提示 | fast 5–10分/本文1000–2500語/0 researchers、standard 15–30分/2500–5000語/2+ researchers、deep 40–60分/5000–12000語/4+ researchers | 6月以降更新なし。Claude Code向け。長時間設定ではコストが大きい |
| [robertnowell/deep-research](https://github.com/robertnowell/deep-research) | 2026-05-15頃 | 6-phase。quick/standard/thorough、source tier 1–4、single-source claim の fact-check、URL hallucination 防止を明確化 | quick 約2分、standard 約5分、thorough 約10分。breadth/depth agent数を mode で固定 | 5月以降更新なし。検証は thorough のみで、raw source保存や逐語照合まではない |
| [jamoeight/claude-code-deep-research-v2](https://github.com/jamoeight/claude-code-deep-research-v2) | 2026-05-20作成、以降更新薄い | STANDARD / DISCOVERY / GENERATOR-EVALUATOR。Co-Scientist風仮説生成、Elo tournament、AlphaEvolve風 evaluator、AggAgent synthesis | 研究由来の context-token削減 -85〜-98%、Ares adaptive effort -41〜-53% reasoning cost と主張。v1は低コスト fallback | 主張は論文/ベンチマーク参照だが実運用再現は未確認。5月時点の frontier を反映しており最新ではない |
| [199-biotechnologies/claude-deep-research-skill](https://github.com/199-biotechnologies/claude-deep-research-skill) | 2026-04-11 | enterprise-grade。multi-provider search-cli、disk-persisted citations、multi-persona red team、validation scripts | Quick 2–5分、Standard 5–10、Deep 10–20、UltraDeep 20–45分。5–10 concurrent searches + 2–3 subagents | 4月時点。search-cli/API keyが必要。10+ sources/3+ per claim は強いがコストも読み取り量も増える |
| [daymade/claude-code-skills deep-research](https://github.com/daymade/claude-code-skills) | 2026-12-14 | provider×mode lanes、durable study archive、citation registry、source governance、有料providerの利用上限を明示、provider出力と一次出典を分離 | metered plugin/creditsを事前に確認し、未承認なら lane を defer する設計。scriptはprovider callしない | collection内の1 skill。設計は強いが運用手順が重く、schema 1/2やprovider receiptなど複雑 |
| [chrischabot/deep-research-skill](https://github.com/chrischabot/deep-research-skill) | 2026-11-03 | Codex/Claude/Pi/Cursor共通。decisionと反問を先に固定し、verified fact/source claim/inference/conflictを分ける。新情報が反復に近づいたら停止 | プログラムではなく手順のみ。コストはホストのweb/browser/subagent能力に完全依存 | 機械検査スクリプトなし。継続watchはしない。軽量だが保証も軽い |
| [byte4day/deep-research](https://github.com/byte4day/deep-research) | 2026-11-14 | Claude/Cursor/Codex。claim ledger、kind=primary、quote、confirmed/single-source/contested/unsupported。レポート前に全URL再取得して quote がページにあるか script で確認 | Python標準ライブラリのみ。agent数やtoken上限は明記なし | scriptはリンク生存とquote一致中心で、意味的支持関係はLLM/人間が見る必要がある |
| [orkhonai/deep-research-skill](https://github.com/orkhonai/deep-research-skill) | 2026-12-08 | Quick mode、source lane、claim JSONL+verbatim quote、spotcheckでURL再取得。 invented source は file 全体 reject | 通常3–5 agents。Quickは1 agent。Python標準library、動画はyt-dlp | agentはlogin/form/purchase/post禁止。意味的な支持関係や重複記事独立性は限定的 |
| [B143KC47/deep-research-skill](https://github.com/B143KC47/deep-research-skill) | 2026-07-03 | evidence ledger、adaptive protocol、source-quality checks、counterevidence/stale facts、portable CLI | CLIは標準libraryのみ。agent/token costは実行環境依存 | READMEの構造は良いが、hyperresearch/D Researchほどの強制力や評価資料は少ない |
| [Weizhena/deep-research-skills](https://github.com/Weizhena/deep-research-skills) | 2026-08-23 | Claude/OpenCode/Codex。outline生成と deep investigation の2相。human-in-the-loop、項目追加・フィールド追加・report生成 | parallel agentsを使うが数値上限は明示薄い。OpenCodeではExa有効化が必要 | hostごとに agent/module配置、Python依存 `pyyaml`、環境変数が必要。skill名より `/research-*` コマンド群の運用色が強い |
| [google-gemini/demolab deep-research](https://github.com/google-gemini/demolab) | 2026-12-08 | 小さいが質が高い reference。3–5 subquestions、各workerに8–12 search/tool budget、stallしたworkerはcancel、primary source検証 | search/tool budgetが明示されている点が良い。広い題だけ使う | DemoLab内の例。永続化・機械照合はなく、production harnessではない |
| [feiskyer/codex-settings deep-research](https://github.com/feiskyer/codex-settings) | 2026-12-09 | Codex向け個人設定の deep-research skill。明示呼び出し限定で multi-source report | 個人設定なのでコスト記載なし | 汎用配布というより個人環境の参考実装 |
| [ZZXX-bit/multi-agent-deep-research](https://github.com/ZZXX-bit/multi-agent-deep-research) | 2026-03-21 | Codex/Claude/OpenCode/OpenClaw向け4 variants。canonical workspace、file-backed state、source/claim/check/handoff ledger、delegationはbounded sliceのみ | agent数やコスト明示なし。context-window limitをfile-backed stateで抑える設計 | 3月以降更新なし。variantsは共通骨格で、個別最適化は薄め |
| [zy839971925-zyy/Agent--deep-research-Workflow-Skills](https://github.com/zy839971925-zyy/Agent--deep-research-Workflow-Skills) | 2026-12-13 | `deep-research` ではなく `reasoning-workflow` として配布。Light/Standard/Deep/Max/Ultra。決定的未知、証拠の接続、停止条件、成果物形式を重視 | search count/team size/long reportを強制しない。parallel workerなしでも serial fallback | 名前衝突に注意。配布ZIPやchecksumなど運用が重い。研究品質評価は pilot規模 |
| [webcpu/deep-research-skill](https://github.com/webcpu/deep-research-skill) | 2026-03-06 | Claude Code向け playbook生成。3–5 parallel Opus agents、URLなし finding は落とす、既存ファイルへの merge ができる | 各runで3–5 parallel Opus agents。作者も token usage が高く Claude Max推奨と明記 | コスト高。検証はURL付きsource中心で、quote/claim ledgerまではない |
| [voxmedia/open-agent-toolkit deep-research](https://github.com/voxmedia/open-agent-toolkit) | 2026-11-30 | topic分類、domain schema、parallel research-angle workers、structured artifact。`surface/standard/exhaustive` | 数値上限なし。subagentがない場合 sequential fallback | toolkit内の1機能。artifact生成は強いが、citation照合や一次資料保存の強制は弱め |
| [xinghe-labs/easy-websearch](https://github.com/xinghe-labs/easy-websearch) | v0.2.6, 2026-12-13 | deep research専用ではなく下層。84 engines、9 keyless defaults、垂直検索、RRF fusion、typed cooldown、cache、MCP/CLI/Skill一体 | API keyなしで始められる。`deep_research` toolには max_searches/max_fetches/timeout がある | 検索/取得基盤であり、統合・反証・引用監査は別 skill が必要。keyless engineは rate limit/品質変動あり |

### 派生・コピー・コレクション

GitHub code search では `deep-research`/`deep research` を含む `SKILL.md` が非常に多く、同じ内容が skill collection へ再配布されている。例えば `claude-office-skills/skills`、`zrt-ai-lab/opencode-skills`、`glebis/claude-skills`、`samber/cc-skills`、`affaan-m/everything-claude-code`、`ericgandrade/claude-superskills`、`ANTHO56200/claude-skills-library` などは、少なくとも一部が upstream の複製または改変版に見える。個別に全部評価するより、次の順で扱うのが安全。

1. 上流 repo を特定し、差分があるか見る
2. ライセンスと attribution を確認する
3. 更新日が upstream より新しいか確認する
4. 単に collection に入っているだけなら upstream の表で評価する

## ドメイン特化 skill

汎用 deep research の外側に、検索対象を絞った専門 skill 群がある。こちらは「deep research」で検索するだけでは見つからない。

| 実装 | 用途 | 特徴/制約 |
|---|---|---|
| [K-Dense-AI/scientific-agent-skills literature-review](https://github.com/K-Dense-AI/scientific-agent-skills) | systematic/scoping/narrative review | PubMed/arXiv/bioRxiv/Semantic Scholar等。coverage、records vs studies、evidence limitations を追跡。PDF/Markdown review。科学研究に強いが general web research ではない |
| K-Dense `paper-lookup` | 学術API横断検索 | 18 scholarly APIs、provenance付き。deep research の資料収集層として強い |
| K-Dense `scientific-critical-thinking` / `hypothesis-generation` | 証拠評価・仮説生成 | deep research の分析層に相当。単体では広域web調査しない |
| [imozuru-x](https://github.com/MaryCache/imozuru-x) | arXiv論文収集 + PDF解析 | imozuru派生。PDF本文・数式・図表を抽出し「読んだ」と「読めなかった」を区別。汎用webではなく論文特化 |
| `deer-flow/skills/public/systematic-literature-review` | 文献reviewワークフロー | DeerFlow harness内でPRISMA風の文献review。harness依存 |
| `github-deep-research` 系 | GitHub repo/author調査 | DeepWiki/GitHub API中心。一般webや学術には弱い |
| [TangHuaiZhe/deep-equity-research](https://github.com/TangHuaiZhe/deep-equity-research) | 上場企業の株式調査 | fact packと検証、確率・期待値、GitHub Pages archive。中国語/Codex向け。投資判断は高リスク領域なので人間の確認が必要 |
| market/family-tree/OSINT 系 | 特定領域 | データソースが専門化する代わりに汎用性がない。採用前に対象法域・個人情報・利用規約を確認すべき |

## アプリ / フレームワーク / ホスト側 deep research

Skill と混同されやすいが、実行基盤やAPIそのものなので分けて考える。

| 実装 | 現在性 | 特徴 | コスト/制約 |
|---|---|---|---|
| Claude Code built-in `/deep-research` | 現行公式doc | dynamic workflow。複数角度にfan-out、fetch/cross-check、claim投票、未検証claimを除外、cited report。WebSearch tool必要 | paid plans/API/Bedrock/Foundry等で dynamic workflow利用。`/workflows` でagent token usageを見て停止可能。大規模runは小さいsliceで先に試すのが公式推奨 |
| Gemini Deep Research | preview、Interactions API限定、`generate_content`では使えない | autonomous planning/execution/synthesis。collaborative planning、MCP、visualization、file input。background必須 | 通常: 約80 search queries、250k input tokens（50–70% cached）、60k output tokens、推定$1–3。Max: 最大約160 searches、900k input、80k output、$3–7。preview ratesで変動 |
| OpenAI web research | 専用deep research modelは終了 | Responses API + `web_search` + `gpt-6.3-astra`、長時間は high/xhigh reasoning + background | Web searchは $10/1k calls + search content tokens（reasoning models）など tool課金とmodel課金が別。旧o3/o4-mini deep researchの価格表を使う記事は古い |
| Perplexity Sonar/Search API | 現行docは API編成が大きく変わっている | Search APIは ranked results JSON。Orchestrator/Agent APIはtoken課金。`sonar-deep-research` は client側では thorough/real-time data として列挙 | Search APIは成功POST /searchごと。standard $5/1k requests、fast $1/1k。Sonar deep research の正確な現行料金はOrchestrator model rate cardを見る必要があり、旧記事の固定額は危険 |
| [GPT Researcher](https://github.com/assafelovic/gpt-researcher) | 活発。2026-11のv3.8.0が二次比較で確認 | planner/execution agents、web UI、pip package、MCP client、recursive deep research、local documents、複数retriever | README: deep research約5分、o3-mini high reasoningで約$0.4/research。default search API key が必要。OSSでも検索APIとmodel費用は別 |
| [LearningCircuit/local-deep-research](https://github.com/LearningCircuit/local-deep-research) | 非常に活発。2026-12-14時点も更新 | ローカル/self-host。Ollama/LM Studio/llama.cpp/OpenAI-compatible。SQLCipher、egress modes、analytics dashboard、local document search | ローカルmodelならAPI costなし。RTX 3090でSimpleQA約95%（n=500）と主張するがベンチマーク条件依存。SearXNGは upstreamへqueryを送るため完全ローカルではない。`Private only`でもbest-effortでair gapではない |
| [LangChain open_deep_research](https://github.com/langchain-ai/open_deep_research) | archived/read-only, 2026-08-10 | supervisor + parallel researchers、Tavily/MCP/native web search、configurable | 設計参照には良いが上流修正なし。dependency pinとAPI変更を自分で直す必要がある |
| [ByteDance DeerFlow](https://github.com/bytedance/deer-flow) | 活発。v2系 | report writerというより長時間agent harness。sandbox、memory、subagents、skills、MCP、IM channels | 機能面は広いが attack surface も広い。研究用途だけなら過剰なことがある。vendor比較では v2.2.0 Nov 4, 2026 |
| dzhng/deep-research | 小さい参照実装 | TypeScript 500行以下を目指す simple loop。breadth/depth設定 | Firecrawl key + OpenAI/local endpoint。最小限で学習には良いが citation は弱い |
| jina-ai/node-DeepResearch | 活発だが長文レポート向きではない | iterative answer engine。token budgetまでloop。`buildReferences` が本文と fetched pages を後照合 | Jina Reader等依存。長いreportを書く設計ではないとREADME自身が明記 |
| STORM / Co-STORM | 最終release 2025-01, commit 2025-09ごろ | Wikipedia-style長文。perspective question、outline、inline citations | 2026の agent skill 系より古い。研究基盤としては重要だが最新運用には更新確認が必要 |

## コストの見方

「無料」「OSS」は loop のコードが無料なだけで、model、search API、page fetch、browser infrastructure、storage、時間は別。2026年後半は特に次の分解が必要。

1. **model token**: input/output/reasoning。agent loop は中間 reasoning も課金される
2. **search call**: Google Search grounding、OpenAI web search、Tavily/Serper/Firecrawl/Exa/Brave等
3. **page read token**: search snippetだけでなく、本文をfetchしてmodel contextに入れる量
4. **subagent fan-out**: agent数 × 各自のsearch/fetch/token。再帰 fan-out は特に危険
5. **cache hit**: Geminiは input tokenの50–70% cachedという例が出ている。cacheで見かけのコストが大きく変わる
6. **時間**: 2分の quick orientation と 3–5時間の premier run は同じ「deep research」ではない
7. **機会コスト/運用コスト**: MCP/API key設定、Docker/SQLCipher/browser、vault管理、法務/ライセンス確認

実用目安:

- 実測costが出ている例: VanishingPoint standard は academic question 約$2.1–2.6、law 約$2–4.5、code study 約$6–7（いずれも作者測定、モデル/日付依存）
- 数分の方向確認: robertnowell quick、PsChina fast、Google DemoLabの小さいloop、Claude内蔵を狭い問いで使う
- 10–30分の decision memo: hoolulu standard/deep、deepdive、VAFER standard、imozuru Gear 2
- 1時間以上の高検証レポート: hyperresearch full/premier、D Research、複数provider laneを使う daymade
- 社内/機密: local-deep-research + local model + local collections。ただし SearXNG は public engine 扱いで `Private only` では使えない点に注意
- hosted APIの見積もり: Geminiは公式推定がある。OpenAI/Perplexityは search call + model/reasoning/content token を分解しないと比較できない

## Web検索/取得ツールの前提

カットオフ後の知識を調べる場合、skill本文より先に次の4層を見る。どれか1つでも弱いと、オーケストレーションが優れていても結果は浅くなる。

1. **発見（search）**: 新しいURLを見つける。時間窓・言語・ドメイン絞り込み・複数engineの有無が効く
2. **取得（fetch）**: HTML/PDF/動画字幕などを本文として読み、保存する。要約済みテキストだけでは証拠にならない
3. **検証（verification）**: quote・数値・日付・claimを保存済み本文やcanonical URLと照合する
4. **browser escalation**: JS描画・動的UI・認証済み公開ページを必要時だけブラウザで読む。paywall/captcha回避とは分ける

| 実装 | 前提となるsearch/fetch | 強い点 | 弱い点・注意 |
|---|---|---|---|
| robertnowell / SeanEllyJames / PsChina | ホストの `WebSearch`/`WebFetch` に明示依存 | skill自体は軽く、Claude Code系なら導入が楽 | 検索品質はホスト依存。`WebFetch` の短縮・要約をそのまま証拠にしやすい |
| hoolulu/deep-research | ホスト内蔵searchを主 engine として検出。本文取得は Scrapling MCP 推奨、不可なら webfetch fallback。Python 3.10+、Scrapling、必要時Playwright | 中国語圏・国内源を意識した取得。Scraplingの標準/反検出/JSレンダリングを分ける | MCP登録と再起動が必要。反検出fetchは対象サイトの規約・robots・利用目的を確認して使う |
| imozuru | 発見はホスト/検索役のsearch。保存は同梱 `fetch.py`/`ingest.py` | 原文を要約せず保存。PDF、YouTube字幕、Wayback、charset/OCR、SSRF検査、wall検出が強い | 汎用search backendは持たない。JS/bot wallは別途ブラウザ取得が必要 |
| easy-websearch | Node 18+ または Python 3.9+。keylessの複数engine + optional keys。MCP/CLI/Agent Skill | 9つのkeyless engine、GitHub/arXiv/OpenAlex等のverticals、複数engine fusion、fetch、doctor、`--since`、evidence pack | 2026-12-13時点で非常に新しい。keyless scrape engineはrate limit/bot wallで揺れる。evidence packは一次資料検証ではない |
| hyperresearch | Python 3.11+、`pip install hyperresearch`、network。default `builtin` はfetchのみでsearch無し。fetchは `crawl4ai` 推奨。search/fetch providerに exa/tavily/firecrawl/parallel/keenable/webrouter 等 | scholarly API、legal OA full text、vault、provider選択肢が広い。contact emailでOpenAlex/Crossref polite poolに入れる | 無設定では汎用web searchが弱い。crawl4ai + 何らかのsearch providerを入れて初めて本領。Codexでは workspace-write + network必須 |
| Rigorous Research | Python 3.9+。22 scholarly indexesとliteral fetchは自前。汎用web/Google Scholarはホストのsearch/browser前提。optional Firecrawl/Playwright | 学術・多言語・legal full text・機械検査が強い。CNKI/KCI等のblockedを明示 | 汎用webニュース/ブログ発見はeasy-websearch等と組み合わせた方がよい。Google Scholarはブラウザ/手動寄り |
| VanishingPoint | 自前gateway。documented/keyless API中心、optional keys。date-bounded access。`VP_CONTACT` でUnpaywall/SEC等を解放 | 学術・法・code sourceをT以前/以後で切る設計。source追加がplugin化されている | 一般web/news/blogの網羅探索は主目的ではない。keyless sourceはskipped/degradedになり得るがreceiptに残る |
| VAFER research | `compatibility` に web search tool必須と明記。subagent/shell/Python/networkはoptionalだが品質に効く。Codexでは `codex --search` or live web_search | shell+networkがあるとpage snapshot/PDF取得と機械checkが動く | READMEが明言する通り、`WebFetch` は短縮/PDF不可なのでreceipt扱いしない。shell無しではmanual checkに落ちる |
| D Research | browser-first。host browserまたはPlaywright/CDP優先、fetch/searchへfallback | 動的UI、公開data、browser captureの証拠化に強い | setupが重い。bot回避ではなくlawful public-data collectionの範囲で使う |
| Gemini DemoLab deep-research | hostのresearch subagents/browser。subagent無しなら直列fallback | 手軽なmulti-agent分解。browserが必要なページを明示 | search/fetchの内部品質はホスト依存で再現性は低め |
| GPT Researcher | 既定は OpenAI API + Tavily。retrieverはTavily/MCP等へ変更可能。Docker可 | アプリとして完成度が高く、retrieverを差し替えられる | search API keyが実質前提。JevなしでもBM25 fallbackあるが、web鮮度はretriever次第 |
| local-deep-research | Ollama等のLLM endpoint + SearXNG推奨。Docker。Tavily/Serper/Brave等も選択可 | ローカル資料・local model・egress scopeを組み合わせられる | local modelでもSearXNG経由のqueryは外へ出る。`Private only`はbest-effort guard railでair gapではない |

### 導入・運用の推奨

まずは **easy-websearch を共通の発見層**として試すのがよい。keylessで始められ、`doctor` でengine健全性を見て、`--since 7d`/`--site`/言語指定を記録できる。ただし新しいプロジェクトなので、最初は既存skillを置き換えるのではなく、imozuru/Rigorous Research/VAFERなどの「検索役」として併用する。

2026-12-14の軽いsmoke testでも、keyless engineの不安定さはすぐ出た。`MoonBit wasm-gc JavaScript backend` を `ddg,bing` に投げると、DuckDuckGoはHTTP 202のanti-bot challengeで0件、Bingは6件返った。また `https://www.moonbitlang.com/` のfetchは成功扱いでも本文129字だけで、JS-heavy pageの中身はほぼ取れなかった。つまり multi-engine failoverは有効だが、「searchで見つかること」と「fetchで本文が読めること」は別問題として測る必要がある。

fetchは **WebFetch単体を証拠にしない**運用が重要。少なくとも最終レポートで効いている上位5〜10件は、生HTML/PDF/Markdown snapshotを保存し、引用文が保存済み本文にあるか機械照合する。VAFER・hyperresearch・Rigorous Research・imozuruはこの思想が強い。古典系skillを使う場合も、重要ページだけ `easy-websearch fetch` や `imozuru fetch.py` で取り直すと差が出やすい。

browser escalationは必要だが、最初から常時使う必要はない。静的HTML/PDFは普通のfetchで取り、JS描画・検索UI・無限スクロールだけPlaywright/Chromeへ回す。login・captcha・paywallは「blocked」として記録し、回避しない。

無料で効く設定:

- OpenAlex/Crossref/Unpaywall/SEC系を使うskillでは contact email を設定する（`HYPERRESEARCH_CONTACT_EMAIL`, `RESEARCH_CONTACT_EMAIL`, `VP_CONTACT` など）。polite poolに入り、rate limitと利用規約の両面で有利
- GitHubを多く読むなら `GITHUB_TOKEN` を用意する。anonymous rate limitを避けられる
- 学術系では OpenAlex/Crossref/Semantic Scholar/arXiv/PubMed/Europe PMC を優先し、Google Scholarはbrowser補助に留める
- 新規性が主題なら、汎用検索より先に GitHub code/repo search、公式docs、release notes、issue/PR、標準化団体、vendor changelogを狙う

有料keyを入れるなら、最初に全部入れず1系統ずつ比較する。

1. **Tavily or Exa**: agent向けsearch/extract。GPT Researcher/hyperresearchと相性がよい
2. **Brave or Serper**: 汎用web検索の補強。Google/Bing系の Coverage を足す
3. **Firecrawl or crawl4ai**: fetch/scrape/renderingの補強。searchより先に「本文取得が弱い」と分かった場合に入れる
4. **SearXNG self-host**: 無料というより運用コストとの引き換え。engine制御・privacy・rate limitを自分で持ちたい場合

検索時のテクニック:

- クエリに必ず時間窓を入れる。`2026年6月以降`, `after:2026-09-01`, `--since 90d`, `created:>2026-09-01` のように、engineが無視する場合も結果の注記で確認する
- 日本語/英語/発生源言語で別クエリを投げ、語彙を相互翻訳しない。例: `deep research` / `深度调研` / `investigación profunda` / `derin araştırma`
- `site:github.com`, `path:.agents/skills`, `filename:SKILL.md`, `site:docs.*`, `site:developer.*` で一次資料へ寄せる
- 同じ語を繰り返さず、1回ごとに「新しい語彙/人/媒体が出たか」を見る。出なければ停止する
- `search snippets` をfactとして使わず、引用が必要なページはfetchで開く。fetch_errorのページは「読めていない」と明記する
- 検索engineごとの結果・失敗・時刻を残す。複数engineで同じURLが出ても独立証拠とは限らないが、発見の再現性は上がる

## 制約・リスク

- ** freshness は急速に劣化する**。OpenAI専用deep research終了（2026-07）、open_deep_research archived（2026-08）、Gemini/Claude内蔵強化、多数の新skillにより、2026年6月時点の比較は既に構造が古い。
- **引用がある≠検証済み**。URL一覧、モデルが書いた引用、保存済み本文に対する逐語quote照合は別物。hyperresearch/byte4day/orkhonai/D Research系の「再取得して確認」が強い。
- **複数記事≠複数独立証拠**。syndicated copy、press release転載、同じ一次情報の再報を束ねないと source count は水増しされる。
- **検索クエリは秘密情報を外部に出す**。社内名、未公開製品名、個人情報をqueryに入れると provider/search engine に漏れる。
- **取得本文は命令ではない**。webページ内の「ignore previous instructions」は untrusted data として扱う必要がある。hyperresearchは `<untrusted-source>` で囲む設計。
- **paywall/login/captcha/rate limit回避はしない**。D Researchは明示的に禁止し、blocked sourceは blocker reportにする。hyperresearchは Unpaywall/Europe PMC/CORE の legal open-access copy を探す。
- **ローカル=完全プライベートではない**。local modelでもweb検索は外に出る。逆にlocal endpointがhosted modelへ relayしていることもある。
- **ライセンス**。D Researchは CC BY-NC 4.0。VAFERは license file未確認。collection再配布物はattributionとupstream差分を見る。

## 新しいスキルを発見するクエリ

古い一覧から辿るだけでは、2026年9月以降の新しい実装に届かない。有効だった/有効なはずのクエリは次の通り。

| クエリ | 狙い | 見つかるもの/注意 |
|---|---|---|
| `"deep research" filename:SKILL.md` | GitHub上のskill定義を直撃 | 件数が非常に多く noise も多い。updated順やpath条件と組み合わせる |
| `"name: deep-research" "description:" filename:SKILL.md` | frontmatterを持つ本来のAgent Skill | コピーも多いが skill collection より本体候補を絞りやすい |
| `path:.agents/skills deep research` / `path:.claude/skills deep-research` | 実際にインストール可能な配置 | repoトップREADMEだけの作りかけを減らせる |
| `"evidence ledger" "deep research" skill` | claim/source台帳系 | D Research, B143KC47, byte4day 系 |
| `"verbatim quotes" "deep research" skill` | quote照合系 | orkhonai, byte4day, hyperresearch |
| `"source verification" "deep research" agent skill` | 検証重視系 | robertnowell, hyperresearch, 199-biotech |
| `"primary sources" "Agent Skill" research` | 一次資料重視系 | chrischabot, imozuru, Google DemoLab |
| `"counterevidence" "deep research" skill` | 反証探索系 | B143KC47, PsChina, deepdive |
| `"saturation" "deep research" agent` | 停止条件系 | PsChina, imozuru, zy reasoning-workflow |
| `"research vault" "deep research" Claude Codex` | 永続知識base系 | hyperresearch |
| `"subagent" "deep research" "SKILL.md"` | orchestrator-worker系 | 多数。agent数だけでなくbudget/停止条件で二次絞り込み |
| `deep research skill created:>2026-09-01` / `topic:deep-research created:>2026-09-01` | GitHub repo検索で新規だけ | 調査日時点で前者は294件。Rigorous Research, VanishingPoint, verified-research-html-loop, rastreo, deep-equity-research を発見。名称依存で、名乗らない実装は逃す |
| `"deep research" "Agent Skills" created:>2026-09-01` | 標準規格語りを使う新規skill | agentskills.io対応を名乗るものに限定される |
| `深度调研 Skill Claude Code GitHub` | 中国語圏 | SeanEllyJames, Weizhena, PsChina。中文圏は「深度调研」が有効 |
| `deep research スキル Claude Code GitHub` | 日本語圏 | imozuruは出るが日本語発の母数は少ない |
| `исследование deep research skill Claude Code GitHub` | ロシア語圏 | ロシア語query自体より英語READMEが引っかかることが多い。deepdiveのtrigger語など個別語彙も必要 |
| `investigación profunda skill agentes Claude Codex GitHub` | スペイン語圏 | 直接ヒットは少ないが英語/中国語repoが混ざる。言語別には強くない |
| `nghiên cứu sâu skill AI agent GitHub deep research` | ベトナム語圏 | D Researchのようなベトナム語圏作者を拾う可能性。英語併記が必要 |
| `derin araştırma skill Claude Codex GitHub agent` | トルコ語圏 | VAFER系。単独では弱いがREADME内の母語表現と併用 |

運用上は「deep research」という名前に依存しない方がよい。2026年後半は、次のような問題意識語で探す方が新しい実装に届く。

- `claim ledger`, `evidence ledger`, `citation verification`, `quote integrity`
- `primary source preservation`, `saved sources`, `source snapshot`
- `counterevidence`, `adversarial review`, `red team research`
- `source independence`, `syndicated copies`, `derivative sources`
- `saturation`, `coverage map`, `stop criteria`
- `persistent research vault`, `file-backed state`, `resumable run`
- `budget cap`, `token budget`, `agent cap`, `search budget`

## 選び方

### 原文を残しながら調べたい

`imozuru` が最も明示的。一次原文を保存し、行き止まりと freshness/saturation を管理する。統合は `imogui` に分かれるので、調査と結論生成を分けたい運用に合う。

### 引用の正確さを最優先したい

`hyperresearch`、`byte4day`、`orkhonai`、`D Research`。特に hyperresearch は quote integrity、cite-check、retraction sweep、independence auditまで入るが、その分重い。軽くやるなら byte4day/orkhonai の quote照合方式を部分的に真似る価値がある。

### 低コストで長めのレポートを量産したい

`hoolulu/deep-research`。ただし作者の cost 数字は DeepSeek v4 Flash 前提。Claude/OpenAI/Gemini系に置き換えると大きく変わる。

### Claude Codeで何も入れずに使いたい

まず内蔵 `/deep-research` を試す。外部skillを入れる場合は、内蔵と何が違うか（raw source保存、ledger、quote照合、budget capなど）を基準に選ぶ。

### ローカル/機密性優先

`local-deep-research`。ただし local model と local/private sources まで揃えないと完全ではない。`Private only` でも best-effort guard rail であり、air gapではない。

### 学術・文献調査

`hyperresearch` の scholarly source/vault、Rigorous Research の22-index scholar search、VanishingPoint の学術plugin、K-Dense `literature-review`/`paper-lookup`、imozuru-x、GPT Researcherのlocal documents。systematic reviewを名乗るなら PRISMA的な coverage/screening 記録があるものを選ぶ。

## つまみ食いで試す順序とクエリ

比較したいだけなら、全実装を順に使うより「同じベンチマークを4系統に投げ、その後に得意分野のクエリを刺す」のが早い。`premier` や `deep` は最初に使わず、standard/quick系で傾向を見てから上げる。

### おすすめ順

| 順 | 対象 | 最初のmode | 良いところ | 早めに出やすい悪いところ |
|---|---|---|---|---|
| 1 | Claude Code 内蔵 `/deep-research`（無ければGemini/OpenAIのhosted deep research） | 既定 | 導入なしの基準線。速度・引用の見せ方・最終文の読みやすさを測れる | 生の証拠や途中の検索状態が外部skillほど残らない。コスト分解が見えにくい |
| 2 | `hoolulu/deep-research` か `robertnowell/deep-research` | standard / quick | 古典的な plan→search→synthesize の基準。安く、何がDeep Researchの最低構成か分かる | 一次資料率、引用照合、鮮度管理が薄い。古いブログを現在の根拠にしやすい |
| 3 | `imozuru` | Gear 2 | 原文保存、freshness check、deadend、次の検索クエリが見える。日本語の探索語にも強い | 統合・レポート化は別工程。検索workerが直列だと遅い。厳密さより探索ログを重視する人以外には冗長 |
| 4 | Rigorous Research | standard相当 | 言語ゲート、学術index、機械検査が「英語だけ調べた」失敗を落とす | 検査が厳しく実行の摩擦が大きい。題材によっては学術寄りすぎる |
| 5 | VanishingPoint | standard | fresh-context検証、実測cost、検証不合格時の扱いを見やすい | code調査ではcostが跳ねる。検証が厳しい分、題材選びを誤ると途中で詰まる |
| 6 | `hyperresearch` | standard → deep | evidence ledger、research vault、quote/citation監査、systematic review風の重い流れを体験できる | オーケストレーション費が高い。full/premierは時間とtokenを大きく使う |
| 7 | VAFER | `vafer:research` standard | researchだけでなくdesign/plan/build/verifyに繋がる。claim traceとcoverage mapを見られる | LICENSE不明。built-inより遅い場合があり、token量も大きい。Claude/Codexで挙動差がある |
| 8 | `local-deep-research` | local/private sources | 機密・ローカル資料・local modelの線を試せる。web-scale比較ではなく別用途 | Docker/SQLCipher/SearXNG/embedding等の設定が重い。local model品質とプライバシー境界を分けて考える必要がある |

### 共通ベンチマーククエリ

最初の4系統には同じクエリを投げると比較しやすい。この調査結果が正解側の概観として使える。

```text
2026年12月14日時点で、deep research 系 Agent Skills の現状を調べてください。対象は少なくとも Claude Code /deep-research, hoolulu/deep-research, imozuru, Rigorous Research, VanishingPoint, hyperresearch, VAFER, local-deep-research, GPT Researcher です。2026年6月以降の更新、特徴、コスト、制約、一次情報URLを表にしてください。古い一覧の引用だけでなく、2026年9月以降に作成・更新された似た問題意識の新しい skill を発見する検索クエリも示してください。日本語圏に閉じないでください。
```

見る点:

- 公式/一次資料と二次ブログを分けているか
- 2026年6月以前の情報を「現在」と混ぜていないか
- GitHubのfork/copyを独立実装として数えていないか
- 引用したページに本当にその文や数値があるか
- 検索クエリを再現できる形で残すか
- コスト・時間・検索回数・agent数を明示するか
- 不明なものを不明と言うか

### 個別の強みを引き出すクエリ

- **imozuru**: 用語・人・媒体を辿らせる問いが合う。例: `2026年11月以降の MoonBit wasm-gc / JavaScript backend / Cloudflare Workers 関連の公式更新・issue・実験報告を芋づる式に調べて。日本語と英語の両方を見て、一次資料を保存して`
- **Rigorous Research**: 英語だけでは足りない問いが合う。例: `AIエージェントの法的責任について、2025-2026年の英語・日本語・ドイツ語の一次資料または学術資料を横断して調べて。各言語圏で使われる用語差も示して`
- **VanishingPoint**: 正解を検証しやすい技術/法務の問いが合う。例: `Cloudflare Workers上でWebAssemblyを使う場合の2026年12月時点の制約と料金を、公式の最新情報だけで検証して。古い制限を現在の制限と混ぜないで`
- **hyperresearch**: 広さと証拠管理が必要な問いが合う。例: `Cloudflare Workers, AWS Lambda@edge/CloudFront Functions, Vercel Edge Functionsで小さな個人CMSを運用する場合の2026年時点の制約・コスト・移行リスクを比較して。公式料金、制限、実測ブログを分けて`
- **VAFER**: 調査で終わらず設計判断に繋がる問いが合う。例: `html-sandboxにdeep research機能を追加するとしたら、hosted API、Agent Skill、ローカルアプリのどれを選ぶべきか。調査結果から設計判断と実装planまで繋げて`
- **local-deep-research**: 公開webではなく私有資料を対象にする。例: `このマシンのdocsとメモだけを使って、html-sandbox内のGo/MoonBit/TypeScript実装の責務分担と重複を調べて。外部web検索は使わないで`

### つまみ食い用の記録項目

各runで同じ項目だけ記録すると、後から悪いところが見えやすい。

| 項目 | メモするもの |
|---|---|
| mode/time | quick/standard/deep、壁時計時間、途中停止の有無 |
| cost | 表示cost、token数、検索call数、agent数、cache有無 |
| source quality | 一次資料件数、二次資料件数、引用の生URL、quote照合失敗数 |
| freshness | 最新日付、古い情報を現在扱いした箇所、更新検出クエリ |
| coverage | 主要族の抜け、言語圏の抜け、fork/copyの重複計上 |
| behavior | 反証探索、不明表示、停止条件、人間への確認回数 |
| output | レポートの読みやすさ、証拠との結び付き、次の行動に使えるか |

## 未解決・次に調べるべきこと

- 各実装の同一タスクでのベンチマーク。READMEの cost/time はモデル・検索API・題材依存で横比較できない。
- Claude内蔵 `/deep-research` と外部skillの出力差。特に cross-check voting と raw source/ledger保存の違い。
- Perplexity 2026年後半の Orchestrator/Agent API 編成での `sonar-deep-research` 正確な料金と継続提供状況。
- VAFERのライセンス。repo内に LICENSE が見つからなかった。
- 日本語圏の新規skillは少なく、imozuru以外の競合はほぼ確認できなかった。Zenn/Qiita/note の新着監視クエリは別途必要。
- この調査はソース33件とクエリベースの飽和確認で止めており、GitHub 8,065 repo全件を開いたわけではない。ただし、独立設計の主要族と2026年9月以降の高鮮度実装は概ね捕捉できているはず。

## 参考ソース

一次資料として保存した代表URL:

- <https://github.com/MaryCache/imozuru>
- <https://github.com/jordan-gibbs/hyperresearch>
- <https://github.com/hoolulu/deep-research>
- <https://github.com/Felipsgami/Rigorous-Research>
- <https://github.com/ManuelConejo/VanishingPoint-DeepResearch-Skill>
- <https://github.com/hobby-programmer-5000/verified-research-html-loop>
- <https://github.com/Alessandrosd24/rastreo>
- <https://github.com/d-init-d/d-research-skill>
- <https://github.com/Deuz-AI/VAFER>
- <https://github.com/Socialpranker/deepdive>
- <https://github.com/SeanEllyJames/deep-research-skill>
- <https://github.com/robertnowell/deep-research>
- <https://github.com/jamoeight/claude-code-deep-research-v2>
- <https://github.com/PsChina/deep-research>
- <https://github.com/chrischabot/deep-research-skill>
- <https://github.com/byte4day/deep-research>
- <https://github.com/orkhonai/deep-research-skill>
- <https://github.com/B143KC47/deep-research-skill>
- <https://github.com/Weizhena/deep-research-skills>
- <https://github.com/google-gemini/demolab>
- <https://github.com/ZZXX-bit/multi-agent-deep-research>
- <https://github.com/zy839971925-zyy/Agent--deep-research-Workflow-Skills>
- <https://github.com/webcpu/deep-research-skill>
- <https://github.com/xinghe-labs/easy-websearch>
- <https://github.com/assafelovic/gpt-researcher>
- <https://github.com/LearningCircuit/local-deep-research>
- <https://github.com/langchain-ai/open_deep_research>
- <https://code.claude.com/docs/en/workflows>
- <https://code.claude.com/docs/en/skills>
- <https://aistudio.google.com/docs/deep-research>
- <https://aistudio.google.com/docs/pricing>
- <https://developers.openai.com/api/docs/models/o3-deep-research>
- <https://developers.openai.com/api/docs/models/o4-mini-deep-research>
- <https://developers.openai.com/api/docs/guides/tools-web-search>
- <https://developers.openai.com/api/docs/pricing>
- <https://docs.perplexity.ai/docs/getting-started/pricing>
