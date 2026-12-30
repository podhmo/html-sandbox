---
title: Claude Code の Stop hook で #NNNNN から issue タイトルと state を出すまで
description: 応答中の #NNNNN を LLM の注意を使わずに解決するため、Stop hook の systemMessage でタイトル・state・URL を表示する仕組みを作った経緯。transcript_path が空振りする問題、OSC 8 が消える経路、Stop says 欄で改行や Markdown がどう扱われるかを整理する。
audience: self,developers,niche
prev: 2026-11-28-minigo-storybook-preview-stack.md
---

# Claude Code の Stop hook で #NNNNN から issue タイトルと state を出すまで

> [!NOTE]
> 執筆: Antigravity (Gemini 4 Hydrogen)。2026-12-04 に行った 2 本の Claude Code セッション記録をもとに構成した。個人情報やユーザー名、実際のリポジトリ名・issue 番号・対象システム名は公開用にすべて架空の例（`example/app`、`example/infra`、`#12345`、`sub#441` など）へ置き換えている。図は `tools/svg-gen` の colorful オプションで生成した。

## 最初の問い: 意味ではなく構造を見て、LLM の注意を使わずに補いたい

出発点は、作業状況のメモや応答に出てくる `#12345` のような issue 番号を、毎回人間が GitHub へ見に行かなくても何の課題か把握できるようにしたい、というものだった。テキストの意味を解釈して補うのではなく構造だけを見て `[issue title](issue url)` の形に変換したい、ただし LLM の注意（コンテキストや指示遵守のコスト）はなるべく使いたくない、という条件で方法を探った。

## 出口ごとのフック設計と Stop (systemMessage) の選択

LLM に頼らずに済むのは、文字列が LLM の手を離れて外へ出る「出口」である。Claude Code の hooks を使う場合、どの出口かによって取れる手段が変わる。特にチャット欄の本文そのものは hooks で書き換えられないため、ここだけ設計が 2 通りに分かれた。

| 出口 | hook | 方法 | LLM の注意コスト | 今回の扱い |
| --- | --- | --- | --- | --- |
| ファイルへの書き込み | `PreToolUse` (`Write\|Edit`) | `tool_input.content` / `new_string` を `updatedInput` で書き換える | 使わない | 未実装（案のみ） |
| `gh` コマンドでの投稿 | `PreToolUse` (`Bash`) | `--body-file` 運用にしておき、実行前にファイルを書き換える | `--body-file` を守る規則だけ | 未実装（案のみ） |
| チャットの本文（別案） | `Stop` (`decision: "block"`) | リンク化されていない番号があれば差し戻して書き直させる | 毎回 1 往復と注意を使う | 不採用 |
| チャットの本文（採用） | `Stop` (`systemMessage`) | 応答から番号を拾い、タイトルと URL の一覧を応答の下に別表示する | 使わない | 実装 |

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="2 -14 723.2 428.1" width="723" height="428" role="img" aria-label="Three LLM output exits: PreToolUse rewrites files and CLI body files before execution, while chat responses cannot be rewritten so Stop systemMessage displays resolved issue references below without extra LLM turns">
<text x="20" y="14" font-size="14" fill="currentColor">出口ごとのフック設計と LLM の注意コスト</text>
<text x="20" y="34" font-size="11" fill="currentColor" opacity="0.7">本文自体はフックで書き換えられないため、Stop の扱いだけ 2 通りに分かれる</text>
<rect x="16" y="52" width="156" height="278" rx="10" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="5 4" opacity="0.55"/>
<text x="26" y="70" font-size="11.5" fill="currentColor" opacity="0.75">LLM 側の出力</text>
<rect x="30" y="82" width="104.6" height="36" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="82.3" y="100" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">Write / Edit</text>
<rect x="30" y="152" width="107.075" height="36" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="83.5375" y="163.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Bash (gh ...)</text>
<text x="83.5375" y="176.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">--body-file</text>
<rect x="30" y="224" width="115.475" height="38" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="87.7375" y="236.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">チャットの本文</text>
<text x="87.7375" y="249.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">(#12345 を含む)</text>
<rect x="220" y="82" width="149.075" height="36" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="294.5375" y="93.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">PreToolUse</text>
<text x="294.5375" y="106.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">updatedInput で書換え</text>
<rect x="220" y="152" width="137" height="36" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="288.5" y="163.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">PreToolUse</text>
<text x="288.5" y="176.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">本文ファイルを上書き</text>
<path d="M220 218 L220 268" fill="none" stroke="#D55E00" stroke-width="3"/>
<text x="226" y="214" font-size="10" fill="currentColor" opacity="0.75">書換え不可</text>
<rect x="460" y="82" width="131" height="36" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="525.5" y="92.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">ディスクのファイル</text>
<text x="525.5" y="107.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">(リンク済み)</text>
<rect x="460" y="152" width="134.84999999999997" height="36" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="527.425" y="162.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">GitHub Issue / PR</text>
<text x="527.425" y="177.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">(リンク済み)</text>
<rect x="290" y="224" width="115.475" height="38" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="347.7375" y="236.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">チャット本文</text>
<text x="347.7375" y="249.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">(#12345 のまま)</text>
<path d="M137.6 100 L217 100" fill="none" stroke="#00A876" stroke-width="1.5"/><path d="M208 104.05 L217 100 L208 95.95" fill="none" stroke="#00A876" stroke-width="1.5"/>
<path d="M372.075 100 L457 100" fill="none" stroke="#00A876" stroke-width="1.5"/><path d="M448 104.05 L457 100 L448 95.95" fill="none" stroke="#00A876" stroke-width="1.5"/>
<path d="M140.075 170 L217 170" fill="none" stroke="#E69F00" stroke-width="1.5"/><path d="M208 174.05 L217 170 L208 165.95" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<path d="M360 170 L457 170" fill="none" stroke="#00A876" stroke-width="1.5"/><path d="M448 174.05 L457 170 L448 165.95" fill="none" stroke="#00A876" stroke-width="1.5"/>
<path d="M148.475 243 L287 243" fill="none" stroke="currentColor" stroke-width="1.5"/><path d="M278 247.05 L287 243 L278 238.95" fill="none" stroke="currentColor" stroke-width="1.5"/>
<rect x="460" y="216" width="129.125" height="38" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="524.5625" y="228.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">案A: Stop (block)</text>
<text x="524.5625" y="241.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">書き直しを差し戻す</text>
<path d="M408.4432212903092 242.5644975640078 L457.0317787096908 235.4355024359922" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M448.71504312735266 240.74910848588618 L457.0317787096908 235.4355024359922 L447.5391865501737 232.7349110020513" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<path d="M524.5625 257 L524.5625 286 L87.7375 286 L87.7375 265" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M91.7875 274 L87.7375 265 L83.6875 274" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="200" y="300" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">毎回 1 往復 + LLM の注意を使う（不採用）</text>
<rect x="280" y="336" width="275.6" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="2"/>
<text x="417.8" y="350.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">案B (採用): Stop (systemMessage)</text>
<text x="417.8" y="363.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">regex + gh api でタイトル・state・URL を取得</text>
<rect x="570" y="336" width="141.2" height="42" rx="8" fill="none" stroke="#3B82C4" stroke-width="2"/>
<text x="640.6" y="350.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">Stop says: 欄</text>
<text x="640.6" y="363.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">(/copy には入らない)</text>
<path d="M387.475 265 L387.475 316 L417.8 316 L417.8 333" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M413.75 324 L417.8 333 L421.85 324" fill="none" stroke="#3B82C4" stroke-width="2"/>
<path d="M558.6 357 L567 357" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M558 361.05 L567 357 L558 352.95" fill="none" stroke="#3B82C4" stroke-width="2"/>
<text x="20" y="398" font-size="10.5" fill="currentColor" opacity="0.7">緑=LLM注意なし(PreToolUse) / 橙=最小規約のみ(--body-file) / 青=採用したStop(systemMessage) / 朱破線=差し戻し案(不採用)</text>
</svg>
```

ファイル書き込みについては、`PostToolUse` ではなく `PreToolUse` で `updatedInput` を返す方が安全だと整理した。書いたあとに `PostToolUse` でファイルを変更すると、LLM が読んで把握していた内容とディスク上のファイルがずれて、次の `Edit` が失敗するからである。もっとも今回はまずチャット表示の困りごとを解決するため、`.claude/hooks/issue-refs.py` と `.claude/settings.local.json`（git 追跡外）で `Stop` hook の `systemMessage` 経路だけを作った。`PreToolUse` の 2 つは、同じ抽出ロジックを使い回せる案として残している。

## 構造で拾う規則と除外する形

正規表現で素直に `#` と数字を拾うだけだと、コードスニペットや色指定まで GitHub API に問い合わせてしまう。最初の実装では、拾う対象と除外する対象を次のように分けた。

- 拾う形: 5 桁の `#12345`（既定リポジトリの issue/PR とみなす）、および `infra#441` のように短いリポジトリ接頭辞が付いた参照（複数リポジトリで番号が短い場合でも対象先を一意に決められる）
- 拾わない形: バッククォート `` `...` `` やコードフェンス内、すでに Markdown リンクになっている `[#12345 ...](...)`（直前が `[` かどうかで判定）、URL の途中やフラグメント（`href="#..."`）、`#fff` のような色指定（数字のみかつ桁数制約）、リポジトリ名の付かない 3〜4 桁の番号

最初期版では、リポジトリ名付きの参照が先に並び、本文への出現順になっていなかった。これはあとから本文の出現順へ直している。`gh api repos/<owner>/<repo>/issues/N` を使うと issue と PR の両方を同じ endpoint で引ける。テスト用に用意した transcript（拾う対象 5 件 + 除外対象 3 種を混ぜた例）では、キャッシュなしの状態で 5 件の取得に約 0.9 秒かかり、想定どおり 5 件だけが解決された。

## つまずき 1: transcript_path のタイミング問題と last_assistant_message

ところが、設定を確認したあと実際のチャット応答で試したところ、画面に一覧が出なかった。原因の切り分けには少し紛らわしい症状が出ていた。

1. `/copy` で応答をコピーしても一覧が入らなかった（これは後に、`/copy` は応答本文だけを対象にし、`systemMessage` を含めない仕様だと分かった）。
2. スクリーンショット上でも応答の下に何も出ていなかった。
3. transcript の `stop_hook_summary` を確認すると、`issue-refs.py` 自体は 55ms で終了し、出力が空だった。55ms という実行時間から `gh` を 1 回も呼んでいない（＝参照を 1 件も拾えていない）ことが読み取れた。
4. しかし、同じ transcript ファイルを後から手動で `issue-refs.py` に流すと、5 件とも正しく解決された。

つまり、`Stop` hook が起動した瞬間には、最後の assistant 発言の本文がまだ `transcript_path` の JSONL 末尾に書き込まれていなかった。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="2 -14 794.2750000000001 348.1" width="794" height="348" role="img" aria-label="Timeline showing transcript_path missing the final message at t0 Stop hook firing versus reading last_assistant_message directly from stdin JSON and fetching live issue state with cache fallback">
<text x="16" y="14" font-size="14" fill="currentColor">Stop フック発火時の読み取り元と、後から再現する理由</text>
<text x="16" y="34" font-size="11" fill="currentColor" opacity="0.7">横軸は時刻の順序（等縮尺ではない）。t0 では transcript JSONL 末尾の本文がまだ書かれていない</text>
<path d="M228 58 L228 304" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 4" opacity="0.45"/>
<text x="228" y="52" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.8">t0: Stop フック発火</text>
<path d="M516 58 L516 152" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="4 4" opacity="0.45"/>
<text x="516" y="52" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.8">t1: transcript 書込み完了</text>
<text x="16" y="86" font-size="11" fill="currentColor" opacity="0.85">初期版:</text>
<text x="16" y="101" font-size="10.5" fill="currentColor" opacity="0.75">transcript_path</text>
<rect x="128" y="76" width="74" height="34" rx="8" fill="none" stroke="currentColor" stroke-width="1.5"/>
<text x="165" y="93" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">応答生成</text>
<rect x="244" y="76" width="126.5" height="34" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="307.25" y="86.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">末尾本文が未書込み</text>
<text x="307.25" y="99.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">(55ms, 0件で終了)</text>
<rect x="534" y="76" width="137" height="34" rx="8" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.75"/>
<text x="602.5" y="86.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.75">事後に手動実行すると</text>
<text x="602.5" y="99.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.75">全件が取得できる</text>
<path d="M205 93 L241 93" fill="none" stroke="#D55E00" stroke-width="1.5"/><path d="M232 97.05 L241 93 L232 88.95" fill="none" stroke="#D55E00" stroke-width="1.5"/>
<path d="M373.5 93 L531 93" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 3" opacity="0.5"/><path d="M522 97.05 L531 93 L522 88.95" fill="none" stroke="currentColor" stroke-width="1.5" stroke-dasharray="3 3" opacity="0.5"/>
<text x="244" y="128" font-size="10.5" fill="currentColor" opacity="0.7">画面には出ないが事後の単体テストは通る</text>
<text x="16" y="192" font-size="11" fill="currentColor" opacity="0.85">修正版:</text>
<text x="16" y="207" font-size="10.5" fill="currentColor" opacity="0.75">stdin JSON</text>
<rect x="128" y="182" width="74" height="38" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="165" y="201" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">応答生成</text>
<rect x="244" y="182" width="159.05000000000007" height="38" rx="8" fill="none" stroke="#3B82C4" stroke-width="2"/>
<text x="323.52500000000003" y="194.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">last_assistant_message</text>
<text x="323.52500000000003" y="207.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">+ regex 抽出</text>
<rect x="428" y="182" width="141.72500000000002" height="38" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="498.8625" y="194.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">gh api 並列取得</text>
<text x="498.8625" y="207.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">(~1s / timeout 30s)</text>
<path d="M205 201 L241 201" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M232 205.05 L241 201 L232 196.95" fill="none" stroke="#3B82C4" stroke-width="2"/>
<path d="M406.05000000000007 201 L425 201" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M416 205.05 L425 201 L416 196.95" fill="none" stroke="#3B82C4" stroke-width="2"/>
<rect x="608" y="152" width="174.27500000000006" height="34" rx="8" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="695.1375" y="162.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">成功: [closed] / [merged]</text>
<text x="695.1375" y="175.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">キャッシュを更新</text>
<rect x="608" y="212" width="120.19999999999999" height="34" rx="8" fill="none" stroke="#E69F00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="668.1" y="222.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">失敗: cache 予備</text>
<text x="668.1" y="235.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">[closed?] / [?]</text>
<path d="M572.0265803037778 199.07575258730532 L605.6984196962222 170.92424741269468" fill="none" stroke="#00A876" stroke-width="1.5"/><path d="M601.3914127920267 179.80412306087874 L605.6984196962222 170.92424741269468 L596.1959447777512 173.58985624067873" fill="none" stroke="#00A876" stroke-width="1.5"/>
<path d="M572.1462747879102 202.7712787475241 L605.5787252120898 227.2287212524759" fill="none" stroke="#E69F00" stroke-width="1.5" stroke-dasharray="4 3"/><path d="M595.9236745392018 225.18360597358233 L605.5787252120898 227.2287212524759 L600.7061271575169 218.64616404622487" fill="none" stroke="#E69F00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="244" y="276" font-size="10.5" fill="currentColor" opacity="0.75">2.1.336 の stdin には本文が直接入る。transcript_path は欠落時のフォールバックのみ</text>
<text x="16" y="318" font-size="10.5" fill="currentColor" opacity="0.7">朱破線=書込み前の空振り(55ms) / 青=stdin直読み経路 / 緑=gh成功時の最新state / 橙破線=失敗時キャッシュ予備</text>
</svg>
```

対策として、一時的にデバッグフラグ（`ISSUE_REFS_DEBUG=1`）で hook の stdin JSON をファイルへ保存して中身を確かめたところ、Claude Code 2.1.336 では入力 JSON に `last_assistant_message` がそのまま含まれていた。`last_assistant_message` を優先して読み、`transcript_path` はそれが欠けているときの予備に回したことで、応答の直下に `Stop says:` として一覧が出るようになった。なお `/copy` に一覧が混ざらない挙動については、応答だけをコピーしたい用途ではむしろ都合が良いと判断している。

## つまずき 2: 表示形式と Stop says: 欄のクセ

一覧が出るようになった前後で、見た目に関する細かい制約も実画面から見つかった。

- OSC 8 ハイパーリンクは端末経路で効かなかった: 当初は `- #<issue no> <issue title>` の番号部分だけを OSC 8 のハイパーリンクにして URL を隠せないか試した。スクリプト単体では正しいエスケープシーケンスが出ており iTerm2 も OSC 8 に対応しているが、実際の表示経路（端末ラッパーや Claude Code の描画経由）ではエスケープシーケンスが失われ、URL がそのまま並ぶ結果になった。`ISSUE_REFS_STYLE=osc8` の切り替えは残しつつ、既定は URL を次行に出す `plain` にした（ラッパーを通さない単体環境での OSC 8 表示は未確認）。
- Markdown は解釈されない: `Stop says:` の欄はプレーンテキストとして描画されるため、`- ` や `[title](url)` を書いても記号のまま表示される。見た目は改行と半角スペースだけで組む必要がある。
- 先頭の改行が削られる: `systemMessage` の先頭に `\n` を置いても表示側で trim されたのか、`Stop says:` のすぐ右に 1 行目が続いてしまった。先頭にゼロ幅スペース（`U+200B`）を置いてから `\n` を続けると、trim で削られず `Stop says:` の次の行から一覧を始められることを実画面で確認した。
- 字下げ幅: 2 行目の URL まわりは 2 スペースだと浅かったため、4 スペースに変更して階層として読みやすくした。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="2 -14 800 278.1" width="800" height="278" role="img" aria-label="Comparison of Stop says UI rendering before and after adding zero-width space U+200B, 4-space indentation, and live issue state badge">
<text x="16" y="14" font-size="14" fill="currentColor">Stop says: 欄の表示調整（前後の見え方の違い）</text>
<text x="16" y="34" font-size="11" fill="currentColor" opacity="0.7">番号・repo 名・タイトルは架空の例。この欄では Markdown が解釈されず、先頭の改行は削られる</text>
<rect x="16" y="56" width="344" height="172" rx="8" fill="none" stroke="#D55E00" stroke-width="1.5" stroke-dasharray="4 3"/>
<text x="28" y="76" font-size="11" fill="currentColor" opacity="0.85">調整前: 先頭 \n + 2 space（タイトル・URLのみ）</text>
<path d="M26 88 L350 88" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.2"/>
<text x="30" y="114" font-size="11" fill="currentColor">Stop says: - #12345 サンプルの課題タイトル</text>
<text x="44" y="134" font-size="10.5" fill="currentColor" opacity="0.8">https://github.com/example/app/issues/12345</text>
<text x="30" y="172" font-size="10" fill="currentColor" opacity="0.8">・先頭の \n が trim で消え、見出しと同じ行に詰まる</text>
<text x="30" y="190" font-size="10" fill="currentColor" opacity="0.8">・Markdown の `- ` や `[a](b)` はそのまま文字になる</text>
<text x="30" y="208" font-size="10" fill="currentColor" opacity="0.8">・OSC 8 で URL を隠す形は端末経路で効かなかった</text>
<rect x="384" y="56" width="404" height="172" rx="8" fill="none" stroke="#00A876" stroke-width="2"/>
<text x="396" y="76" font-size="11" fill="currentColor" opacity="0.85">調整後: U+200B + \n + 4 space + [state]</text>
<path d="M394 88 L778 88" fill="none" stroke="currentColor" stroke-width="1.5" opacity="0.2"/>
<text x="398" y="114" font-size="11" fill="currentColor">Stop says:</text>
<rect x="468" y="100" width="63.35000000000001" height="20" rx="4" fill="none" stroke="#E69F00" stroke-width="1.5"/>
<text x="499.675" y="110" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">U+200B</text>
<text x="537.35" y="114" font-size="10" fill="currentColor" opacity="0.75">+ \n が trim を抜けて残る</text>
<text x="398" y="140" font-size="11" fill="currentColor">- #12345 サンプルの課題タイトル</text>
<rect x="398" y="151" width="47.675" height="20" rx="3" fill="none" stroke="#00A876" stroke-width="1.5" stroke-dasharray="2 2"/>
<text x="421.8375" y="161" font-size="9.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">4sp</text>
<rect x="451.675" y="151" width="76" height="20" rx="3" fill="none" stroke="#3B82C4" stroke-width="1.5"/>
<text x="489.675" y="161" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor">[closed]</text>
<text x="533.675" y="164" font-size="10" fill="currentColor" opacity="0.85">https://github.com/example/app/issues/12345</text>
<text x="398" y="192" font-size="10" fill="currentColor" opacity="0.8">・空白4つ分の字下げで 2 行目が階層として読める</text>
<text x="398" y="210" font-size="10" fill="currentColor" opacity="0.8">・毎回 gh api で state (open/closed/merged 等) を更新</text>
<text x="16" y="248" font-size="10.5" fill="currentColor" opacity="0.7">朱破線=trimとエスケープ落ちで崩れた例 / 緑実線=採用した出力 / 橙=先頭改行を残すU+200B / 青=毎回取得するstate</text>
</svg>
```

## 後半の拡張: キャッシュ前提から毎回の state 取得へ

数時間後の別セッションで、URL の左隣に issue / PR の state（`open` / `closed` / `not planned`、PR は `open` / `draft` / `merged` / `closed`）を出したいという追加要望が出た。

ここでキャッシュの前提がひっくり返った。issue のタイトルはめったに変わらないので `~/.cache/claude-issue-refs.json` を優先して引いても支障がなかったが、state は作業中に `closed` や `merged` へ変わる。キャッシュ優先のままだと、閉じたはずの issue が古い状態のまま出てしまう。

そこで取得順序を逆転させた。

- 毎回取り直す: `Stop` のたびに参照ごとに並列で `gh api` を叩く（`state` と `state_reason`、PR なら `merged_at` と `draft` も読む）。数件なら 1 秒程度で終わり、hook の `timeout: 30` に十分収まる。
- キャッシュは失敗時の予備に下げる: `gh` が失敗したときだけキャッシュを使い、古いかもしれない値には `[closed?]` のように `?` を付ける（state が記録されていない古いキャッシュしか無い場合は `[?]` を出す）。

運用面では、`.claude/settings.local.json` の hook コマンド定義を変えたときは `/hooks` での確認や再読み込みが要る一方、呼び出される `.py` スクリプトだけを書き換えた場合は次の `Stop` からそのまま新コードが動くことも確認できた。また、動作確認の応答に `[#12345 タイトル](url)` と書くと「リンク済みを拾わない」規則に当たって hook が出力しないため、試すときは裸の `#12345` を混ぜる必要があった。

## 確かめたこと・未実装のまま残したこと

最終的に落ち着いた形と、セッション内で確かめた範囲・残っている境界は次のとおりである。

- 確かめたこと: 疑似 transcript での抽出と除外（5 件ヒット・3 種除外・初回約 0.9 秒）、`last_assistant_message` が `Stop` hook の stdin JSON に入ること（2.1.336）、`/hooks` で Local の Stop hook として読まれていること、`.py` 更新後に再読み込み不要で反映されること、実画面で `Stop says:` の次行から 4 スペース字下げ付きで `[closed]` / `[merged]` と URL が出ること、`/copy` に一覧が混ざらないこと。
- 制約として残っていること: `Stop says:` 欄では Markdown リンクにできず URL がそのまま表示される。また、OSC 8 による URL 非表示を端末ラッパーなしの環境で試す確認は行っていない。
- 未実装のまま残したこと: 最初に案として出した 2 つの `PreToolUse` hook（ファイル書き込み時の `updatedInput` 書換え、`gh` 実行時の `--body-file` 書換え）はまだ実装していない。`.claude/hooks/issue-refs.py` 自体も git 追跡外の個人設定に置いたままにしている。
