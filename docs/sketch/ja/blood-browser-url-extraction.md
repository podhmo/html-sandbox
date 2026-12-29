# Blood BrowserによるURL本文抽出の実験メモ

2026-12-29。[issue #99 artifact 18](https://github.com/podhmo/html-sandbox/issues/99/artifacts/18) の軽量ブラウザ調査を受け、Blood Browser の `markdown` 出力を `url-daily-digest` の本文抽出に使えるかを試した。対象URLは [issue #234](https://github.com/podhmo/html-sandbox/issues/234) にある2026-12-13から2026-12-28までの15件のdigest artifactsから抽出した。Queueのpull、ack、enqueueには触れていない。

## 結論

Blood Browserは、今回の実際のURL集合ではかなりよく動いた。特に匿名公開状態のX投稿では、55件中55件に `Post`、`Article`、または `Grok Conversation` の構造が出たのは収穫である。一方で、抽出結果は記事本文だけではなくlogin UI、関連記事、コメントツリー、GitHub PR画面まで広く拾う。`r.jina.ai` の代替として入れるなら、抽出器そのものというより「JS実行済みDOMを作る層」として扱い、後段に本文切り出しとhost別の後処理を置くのがよい。

導入判断としては、いきなり `r.jina.ai` を置き換えるのではなく、次のハイブリッドがよい。

1. 通常のWeb記事は直接fetch + trafilaturaで抽出する
2. 抽出が薄いもの、XなどJS必須のものだけBlood Browserへ送る
3. YouTubeとGitHubはhost別adapterを優先する
4. 失敗時だけ `r.jina.ai` または高互換なheadless Chromeへfallbackする

JS実行の失敗は今回は多くなかった。したがって「Blood BrowserのJS互換性が理由で代替へ退く」段階ではない。むしろ課題は、過剰抽出、出力のノイズ、新しいプロジェクトへの依存、ピークメモリである。

## 実験方法

対象抽出:

- digest artifacts: 15件
- digest entries: 116件
- unique URL: 115件
- 重複: 2026-12-13のICS MEDIA記事だけ2回投入されていた

カテゴリ内訳:

| カテゴリ | URL数 |
| --- | ---: |
| 通常Web | 43 |
| X | 55 |
| GitHub | 12 |
| YouTube | 3 |
| t.co短縮URL | 2 |
| 合計 | 115 |

実行したBlood Browser:

- package: `@context-dot-dev/blood-browser`
- version: 0.1.12
- mode: `markdown --main-only`
- timeout: 15秒/page
- concurrency: 8

実行イメージ:

```sh
npx -y @context-dot-dev/blood-browser markdown \
  --main-only \
  --timeout-ms 15000 \
  --concurrency 8 \
  -o 'out-{n}.md' \
  <115件のURL>
```

比較対象として、通常Web + t.coの45件には直接fetch + trafilatura 2.4.0も試した。こちらは `output_format='markdown'`、`include_links=True`、`include_images=False`、`favor_recall=False`、concurrency 6である。Blood Browserとの完全な同一条件ではないが、軽量な静的抽出の目安にはなる。

## 全体結果

| 指標 | 結果 |
| --- | ---: |
| 出力ファイルが作られたURL | 115/115 |
| 明示的なload/timeout error | 0件 |
| 1,000文字以上の出力 | 109/115 (94.8%) |
| 115件のwall time | 53.04秒 |
| throughput | 約2.17 URL/秒 |
| `/usr/bin/time` のmax RSS（npx経由） | 約704 MiB |
| `returned with N requests pending` 警告 | 22行 |

出力文字数の分布:

| 文字数 | URL数 |
| --- | ---: |
| 0-499 | 6 |
| 500-999 | 0 |
| 1,000-4,999 | 43 |
| 5,000-15,999 | 40 |
| 16,000-49,999 | 22 |
| 50,000以上 | 4 |

max RSSは宣伝されている軽量さより大きい。ただし今回はconcurrency 8で、X、GitHub PR、Hacker Newsなど重いページを同時に処理した。プロセスを分けずに高並列で回すなら、メモリ上限と同時実行数は別途決める必要がある。

## カテゴリ別の結果

| カテゴリ | URL数 | 1,000文字以上 | 文字数中央値 | 観察 |
| --- | ---: | ---: | ---: | --- |
| 通常Web | 43 | 41 | 10,748 | 多くは本文を取れる。関連記事まで混入することがある |
| GitHub | 12 | 11 | 14,738 | repo READMEは良好。1件はarchive noticeだけになった |
| X | 55 | 55 | 4,504 | 55件すべて `Post`、`Article`、または `Grok Conversation` の構造が出た |
| YouTube | 3 | 0 | 263 | 説明文の断片だけ。transcriptは取れない |
| t.co | 2 | 2 | 110,170 | redirectは解決される。行き先次第で画面全体が巨大化する |

### X

Xは今回いちばん良かった部分である。55件すべてに `## Post`、`## Article`、`## Grok Conversation` のいずれかが出た。内容を確認したものでは、その配下に投稿本文またはX Article本文が入っていた。例外的にタイムアウトやlogin wallだけになったものはなかった。

ただし出力には次も混ざる。

- `Log in or sign up for X`
- `Relevant people`
- `What's happening`
- replyの一部
- view数やlike数
- Google sign-in buttonのURL

つまり、Xでは「取得成功率」は高いが、そのままLLMへ渡すには余計な部分が多い。`## Log in or sign up for X` 以降を落とす、先頭の `## Post` / `## Article` 部分だけを取る、といったhost別後処理が要る。

再現性の確認では、代表9 URLを2回連続で実行し、8/9がbyte列として完全一致した。差が出たXの1件も、Google sign-in iframe内の乱数パラメータだけだった。少なくとも短時間の再実行では安定している。

### YouTube

YouTubeは3件とも200-315文字程度で、視聴回数や説明文の断片だけだった。これはJS実行の失敗というより、そもそも `markdown` 抽出が動画のtranscriptを取りに行かないためである。digest対象としては別adapterが必要で、`yt-dlp` かYouTube transcript取得系を使うほうがよい。

### GitHub

GitHub repoのREADME抽出は概ね良好だった。`github.com/owner/repo` ならREADMEの見出しと本文がそのままMarkdownへ出る。

例外は `sahenjp/rustxng` で、archive noticeの200文字だけになった。repoにはREADMEがあるので、これは抽出漏れである。また、t.co経由でGitHub PRへredirectした1件は210,542文字になり、PR画面の大量のUIや変更行まで入った。GitHubはブラウザ抽出よりも、repo、issue、PRをGitHub APIで取るadapterのほうが安定する。

### 通常Web

通常Web記事の多くは読めるMarkdownになった。ICS MEDIA、Zenn、note、Cloudflare blog、Shopify Engineering、MoonBit blogなどでは、少なくとも記事本文が抽出されていた。

薄かったもの、失敗したものは次のとおり。

| URL | 出力 | 判断 |
| --- | ---: | --- |
| `https://cginterest.com/2026/12/15/moko-1-0/` | 52文字 | Cloudflare系のverificationページだけ。失敗 |
| `https://github.com/sahenjp/rustxng` | 200文字 | archive noticeだけ。README未取得 |
| `https://exbridge.jp/shocho/` | 292文字 | service landingの説明文。薄いがページ内容としては一部正しい |
| YouTube 3件 | 215-315文字 | transcriptなし。別adapterが必要 |

`cginterest.com` では、直接の出力がverificationページだけだった。`r.jina.ai` 経由の確認でも、今回はr.jina.ai側のCloudflare challenge HTMLが返り、fallbackとして使えなかった。この種のanti-botは、単純なreader fallbackでは解決しない。どうしても必要なら高互換なChrome系、cookie/sessionを持つfetch、または対象サイト別の扱いが要る。

## 過剰抽出の問題

失敗より目立ったのは過剰抽出である。

| 対象 | 文字数 | 何が入ったか |
| --- | ---: | --- |
| Hacker News item | 1,052,030 | コメントツリー全体 |
| t.co → GitHub PR | 210,542 | PR画面のUI、commit/file情報、大量の変更行 |
| Third Intelligence記事 | 81,112 | 長文記事本体と思われるが、そのままではLLM入力として大きい |
| Claude best practices記事 | 73,400 | 長文記事本体と思われるが、同様に大きい |

現行の `url-daily-digest` は本文を16,000文字へ切っている。この方針なら巨大出力そのものは致命的ではないが、先頭16,000文字にナビゲーションやUIが入ると本来の本文を欠く。Blood Browserの出力をそのままtruncateするのではなく、先にmain content境界を推定するか、host別に必要部分を切るほうがよい。

## 直接fetch + trafilaturaとの比較

通常Web + t.coの45件だけ見ると、直接fetch + trafilaturaはかなり速く、多くの記事で十分だった。

| 指標 | direct + trafilatura | Blood Browser |
| --- | ---: | ---: |
| 対象 | 45件 | 同じ45件 |
| 非空出力 | 43/45 | 45/45 |
| 1,000文字以上 | 39/45 | 43/45 |
| wall time | 5.81秒 | 今回は115件まとめて53.04秒 |

Blood Browserだけが1,000文字以上になったもの:

- `jcm266p6bn-commits.github.io/pfr3d/` — trafilaturaは抽出なし、Blood Browserは17,505文字
- `third-intelligence.com/ja/posts/edama-petit-0-1-31b-a3b-release` — trafilaturaは抽出なし、Blood Browserは81,112文字
- `www.watch.impress.co.jp/docs/news/2164497.html` — trafilaturaは短いが本文あり、Blood Browserのほうがやや完全
- `kawarimidoll.com/posts/202612191/` — trafilaturaも本文あり、Blood Browserは関連リンクまで広く拾う

一方で、trafilaturaのほうが関連記事やナビゲーションを落として簡潔になる場面が多かった。例えばMogura VR記事では、Blood Browserは本文後の関連記事まで入るが、trafilaturaは本文側に寄っていた。通常記事なら、まずtrafilaturaを使い、空または短すぎる場合だけBlood Browserへ進めるのがコストと品質のバランスがよい。

## 代替案

今回はJS失敗が多くなかったので、Blood Browserを捨てる理由はない。ただしfallbackと役割分担は必要である。

| 代替・補助 | 向いているもの | 今回の示唆 |
| --- | --- | --- |
| direct fetch + trafilatura | 静的な記事、blog、公式発表 | 最初に試す主経路にできる。軽く、多くの記事で十分 |
| Blood Browser `markdown` | X、JS後に本文が出るページ、trafilaturaが空になるページ | 第2段として有力。後処理必須 |
| Lightpanda + Readability/Defuddle | Blood BrowserのJS/Web API互換で落ちるページ | 今回は未検証。第2ブラウザ候補 |
| headless Chrome + Readability | どうしてもブラウザ互換性が必要な少数ページ | 重いので最終fallback。常設にはしにくい |
| `r.jina.ai` | 自前pipelineのfallback、運用開始直後の保険 | anti-botには効かない場合があるが、既存経路として残す価値はある |
| `yt-dlp` / transcript API | YouTube | Blood Browserでは不足。必須の別adapter |
| GitHub API | repo、issue、PR | READMEやPR差分を画面 scrape するより安定 |
| X専用の後処理またはAPI | X投稿、X Article | Blood Browserで本文は取れる。UI除去と reply 扱いを決める必要がある |

## url-daily-digestへの入れ方

現在のscriptは、直接fetchで薄い場合に `r.jina.ai` へfallbackしている。この構造を大きく変えず、間にBlood Browserを挟むのが自然である。

```text
URL
 ├─ host別adapterを先に見る
 │   ├─ YouTube → yt-dlp/transcript
 │   └─ GitHub → GitHub API
 ├─ 通常URL → direct fetch + trafilatura
 ├─ 空/薄い/JS必要 → Blood Browser markdown --main-only
 ├─ host別後処理 → Xのlogin UI除去など
 └─ それでも失敗 → r.jina.ai または headless Chrome
```

Blood BrowserのHTTP service modeを使えば、将来的にworker poolへ載せやすい。ただし今回の実験ではservice modeは試していない。Queue連携も試していない。次に検証するなら、digest skill内で直接fetch、trafilatura、Blood Browserを切り替えられるようにし、実際のbatch JSONに入る文字数とsummary品質を比べるのがよい。

## 残っている疑問

- `--main-only` の抽出境界はどの程度安定するか。今回の9件repeatではほぼ安定していたが、広告やA/Bテストで変わるサイトはあるはず。
- concurrencyを落とした場合のwall timeとmax RSSの関係。704 MiBは重いページ×8並列の結果なので、2-4並列ならかなり変わる可能性がある。
- Xのreplyをどこまでdigest本文に含めるべきか。現状はreplyが1件入ることがあり、元投稿との境界を明示する必要がある。
- Blood Browser自体が公開されたばかりのプロジェクトなので、更新頻度、バイナリ配布、supply chain、ライセンス運用を継続確認する必要がある。
- Cloudflare challengeのようなanti-botは、単純なreader fallbackやBlood Browserでは解決しない。この種の失敗を「本文なし」として静かに記録するか、Chrome系fallbackへ送るかは運用判断になる。
