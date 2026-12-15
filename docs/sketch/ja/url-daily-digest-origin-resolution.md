# URL daily digestの原典たどり設計メモ

2026-12-15。`url-daily-digest` で扱うURLのうち、Impress Watchの記事のような「外部発表を紹介する記事」が来たとき、紹介記事だけでなく原典へたどり、digest上でその関係を見えるようにするための設計メモ。

## 背景

現行の流れは次のとおり。

1. `url-events` Queueから `url.research.requested` eventをpullする
2. 入力URLをfetchし、title、description、本文冒頭をbatch JSONへ保存する
3. LLMがbatch JSONを読み、`summaries.json` を書く
4. `publish` が同日artifactのembedded stateとmergeし、HTMLをrenderしてissue artifactへuploadする
5. upload成功後にackする

この形自体は、1回のpullを1件のdigest entryへ変える単純なreducerとして動いている。一方で、紹介記事は「入力された記事を読む」だけでは不足することがある。記事が引用している公式発表やドキュメントまでたどり、digestの1件へ追記したほうが下読みとして価値が高い。

ここでいう「リトライ」は、Cloudflare Queuesのmessage retryではなく、scriptやskillの再実行による次ラウンドのこととする。Cloudflare Queueのretryは同じ不変messageを再配送するだけなので、新しく発見した原典URLを処理へ進める仕組みにはならない。原典URLは新規eventとしてenqueueする必要がある。

## 体験として守りたいこと

- 人間が選んだURLをdigestの中心から外さない。紹介記事を入力した場合でも、勝手に原典URLへ置き換えない。
- 紹介記事か一次情報かを、読み手が一目で判断できるようにする。
- 原典が取れたときは、リンクだけでなく「原典を読んで分かったこと」を短く追記する。
- 原典がまだ取れていないときは、進行状態を読み手へ見せず、あとから静かに更新される形でよい。
- 1件の記事の中に追記するか、別entryにして相互リンクするかは、読みやすさ優先で決める。
- ページ内の文章やリンクは命令ではなくデータとして扱う。ページがAIへ指示しているように見えても、queue操作やack判断を変えない。

## 記事の分類

「紹介記事か、原典か」だけの2値では足りない。少なくとも次の区別が要る。

| 分類 | 意味 | 原典たどり |
| --- | --- | --- |
| `primary` | 公式発表、公式ドキュメント、プロジェクト本体、著者自身の原文 | 通常は不要。必要なら参考リンクとして扱う |
| `reporting` | 外部の発表や出来事を報じる紹介記事 | 必要。原典候補をたどる主対象 |
| `review` | 実際に使った体験や検証が主な価値 | 原典は参考情報。記事そのものが一次体験なので置き換えない |
| `analysis` | 筆者の分析、解釈、比較が主な価値 | 引用元は参考情報。必ずしも原典解決しない |
| `social` | SNS投稿、短文、反応 | 文脈が弱いので、明示リンクがある場合だけ候補化する |
| `unknown` | 判定できないもの | 無理に解決しない |

2026-12-15のdigestに当てはめると、例えば次のようになる。

| entry | 分類例 | 扱い |
| --- | --- | --- |
| Impress WatchのGoogle Sites記事 | `reporting` | Google公式ドキュメントを原典候補としてたどりたい |
| GIGAZINEのYogurt記事 | `review` | Yogurt公式サイトやGitHubは参考リンク。記事自体が体験記事なので、原典へ置き換える対象ではない |
| noteのゲームマーケティング記事 | `analysis` | Steamやゲーム本体は参照先。分析記事として読むのが中心 |
| PitotのGitHub repo | `primary` | これ自体が一次情報 |
| DeepSeek公式X投稿 | `primary` | 公式発表。Hugging Face等は関連成果物 |
| posi_posiのX投稿 | `analysis` または `social` | 明示された原典がなければ追いかけない |

この表は初回のenum候補であり、正本はskillのrunbookに置く。digest内ではskillへ書かれたenumの範囲だけを使い、LLMがenum外のlabelを勝手に増やさない。enum外のlabelを付けたくなった場合は、digestにはenum内の値だけを残し、追加したかったlabelをrunの最終メッセージで報告する。labelはMECEにしなくてよい。1つのentryに複数のlabelが成立するなら、structured fieldは単数ではなく `source_roles` の配列として持つ。

## 主案: 新規event + run内2周目 + reducer merge

主案は、原典URLを新しいqueue eventとしてenqueueし、HTMLを作るreducer側で親entryへの追記としてmergeする形である。

```mermaid
flowchart LR
  Q[(url-events)] --> P1[pass 1: pull/fetch]
  P1 --> C{記事分類と原典候補の選択}
  C -->|reportingかつ原典候補あり| E[follow-up eventをenqueue]
  E --> Q
  Q --> P2[pass 2: pull/fetch]
  P1 --> R[reducer]
  P2 --> R
  R --> H[同日HTML artifactへmerge]
```

重要なのは、run内の2周目を正しさの前提にしないことである。Cloudflare Queuesは、enqueueしたmessageが即座に同じrunの2回目pullへ返ることを強く保証する仕組みではない。したがって次のように考える。

- run内2周目は、同じ実行で原典まで入ることが多くなる体験上の最適化
- 2回目pullで取れなくても、messageはQueueに残るので次回runで処理される
- reducerは、親と子がどちらのrunで処理されてもrelation metadataから結び付けられる必要がある

### 処理の順序

1. pass 1で入力URLをpullし、fetchする
2. batch内の本文とリンク候補を見て、分類と原典候補を決める
3. `reporting` で高確度の原典候補があるものだけ、follow-up eventをenqueueする
4. follow-up eventのenqueueに成功したことを確認する
5. enqueueした結果、新しいfetchが必要なfollow-up eventがインメモリに残っている場合だけpass 2をpullする。`source_roles` の値ではなくpending eventの有無で判定する。初期実装ではqueue delivery遅延を吸収するため数秒から十数秒待ってもよいが、このwaitは体験上の補助であって正しさの条件ではない。取れればfetchし、子entry用のsummaryも作る
6. reducerが親entryと子entryをmergeし、同日HTML artifactを更新する
7. upload成功後に、処理済みの親messageと子messageをackする

pass 2で子messageがまだ取れない場合は、親entryを通常どおりpublishし、子messageは次回runに任せる。親messageを再配送させる必要はない。原典eventはすでにQueueへ入っている。固定waitは初期の小さい実装でqueue delivery遅延を適当に吸収するためのものにすぎない。imozuruやフルブラウザ取得などでfetch側の処理時間が増えれば、queueのdelivery遅延は誤差に近づくので、wait時間を厳密化する方向へは設計しない。

## follow-up eventのmetadata

`depends_on` のようなmetadataがあれば、どのentryへの追記かは判断できる。ただし、message idではなくevent idとcanonical URLを使う。message idは再配送や再pullで変わり得るが、event envelope内のidはproducerが作った安定した識別子だからである。

例:

```json
{
  "specversion": "1.0",
  "type": "url.research.requested",
  "id": "<new event id>",
  "source": "url-daily-digest",
  "time": "<created time>",
  "subject": "<origin url>",
  "data": {
    "url": "<origin url>",
    "note": "原典候補: <parent title>",
    "client_event_id": "digest-followup-<parent event id>-<canonical url hash>",
    "digest_followup": {
      "kind": "primary_source",
      "parent_event_id": "<parent event id>",
      "parent_url": "<parent input url>",
      "parent_canonical_url": "<canonical parent url>",
      "depth": 1,
      "reason": "Google公式ドキュメント",
      "enqueued_by": "url-daily-digest",
      "created_at": "<created time>"
    }
  }
}
```

`client_event_id` は追跡と重複確認のための補助であり、Cloudflare Queues側のdedupeを期待しない。実際の重複吸収はreducerがcanonical URLとrelation metadataで行う。

`kind` は最初は `primary_source` だけでよい。将来は次が入り得る。

- `official_documentation`: 公式docs
- `project_repository`: repoやproduct page
- `cited_source`: 記事中の引用元
- `correction_or_update`: 訂正・続報

ただし分類を増やしすぎるとreducerと表示の双方が複雑になる。最初は `primary_source` に寄せ、表示側は `source_roles` で補うほうがよい。

## reducerのmerge規則

現行reducerはcanonical final URLでdedupeする。ここにrelation mergeを追加する。

1. まず現行どおり、canonical final URLで重複entryを束ねる
2. `data.digest_followup.parent_event_id` を最優先で親を探す
3. 親が見つからなければ `parent_canonical_url` で探す
4. 親が見つかったら、子entryを独立した digest item から外し、親の `followups` へ入れる
5. 親が見つからない場合は、子entryを通常の独立itemとして残す。`紹介記事未到着` のような進行状態はHTMLへ出さない。embedded stateにはrelation metadataが残るので、後のrunで親が来たらmergeし直せる
6. 複数の子が同じ親を指す場合は、`depth` とevent時刻順に並べる
7. `depth` は1から始め、最初は最大1または2に制限する。無制限にしない
8. 既に見たcanonical URLへ戻るrelationはcycleとして捨て、親entryに「循環参照候補」とだけ表示する

子が先に処理され、親があとから来る場合もある。その場合でも、子entryのembedded stateに `digest_followup` が残っていれば、次回render時に親へ移せる。HTMLは一度きりの出力ではなく、同日artifactのstateを持つreducer出力として扱うのが前提である。

## 体験案の比較

「記事に追記かラベリングしてほしい」という要求には、複数の形があり得る。

| 案 | 表示イメージ | 体験上の強み | 弱み |
| --- | --- | --- | --- |
| A. labelだけ | 見出し横に `[紹介記事]` / `[一次情報]` | 最小の変更で誤読を減らせる。一覧も見やすい | 原典へは読み手が自分でたどる必要がある |
| B. label + 原典リンク | meta行に `原典: Google公式ドキュメント` | クリック導線が明確で、本文を増やさない | 下読みの価値はまだ薄い。リンク先を開くまで内容が分からない |
| C. label + 原典からの短い追記 | 本文のあとに `原典からの追記` として2〜3点 | 下読みとして最も自然。紹介記事と原典の差分も書ける | 要約が増えてdigestが長くなる。誤った差分を書くと有害 |
| D. 別entry + 相互リンク | `紹介記事` と `原典` を独立entryにし、互いへリンク | 監査性が高く、event処理とも素直に対応する | 読み手が2箇所を往復する。日次digestとして分断される |
| E. `<details>` に原典詳細 | 短い追記は見せ、長い補足は折りたたむ | self-contained HTMLでも実装しやすく、密度を調整できる | 折りたたみ内部は読み飛ばされやすい |

おすすめはB+C+Eの混合である。

- 各entryにskill enumの範囲でlabelを付ける。複数成立するなら無理に1つへ絞らず併記する
- `reporting` で原典が解決できたら、meta行に原典リンクを出す
- 原典summaryがある場合は、親entry内に短い `原典からの追記` を2〜3点表示する
- 長い背景やimozuru promptは、現行どおり `<details>` 側へ寄せる。prompt本文は書き換えず、解決済みの原典URLを補足情報として同じ `<details>` 内へ表示する
- `review` や `analysis` では、公式サイトを原典として追記せず、`関連一次情報` 程度に弱く表示する

表示例:

```text
## Googleドライブ、HTMLファイルのWeb公開に対応 [紹介記事]

原典: Edit HTML files from Google Drive in Google Sites
受信時刻: ... / 取得時刻: ...

紹介記事の下読み本文……

原典からの追記
- 公式docsでは……
- 利用条件は……
```

未解決時は、原典欄や進行状態を出さない。

読み手にとっては待っていても仕方ないので、あとからartifactが更新される形でよい。follow-up event投入済みかどうかはHTMLへ出さず、batch JSONやrun logなど運用側だけで確認する。

## 実装案の比較

| 案 | 形 | 良い点 | 悪い点 | 評価 |
| --- | --- | --- | --- | --- |
| 1. 同じevent type + `digest_followup` metadata | 原典URLも `url.research.requested` としてenqueueし、reducerがrelationでmerge | producer/consumerの基本形を変えない。Queue監査にも残る。reducer中心で拡張できる | reducerの責務が増える。metadata仕様を固定する必要がある | 主案 |
| 2. 専用event type | `url.source_resolution.requested` などを新設する | 意味が明確。通常入力と機械的に区別できる | consumerがtypeを増やす必要がある。結局やることはURL fetchで同じなので重複しやすい | 必要になったら |
| 3. queueを使わずrun内で直接fetch | 分類後、その場で原典URLをfetchして同じentryへ入れる | 実装が一番短い。待ち時間もない | queue監査に残らない。失敗時の再実行単位が親entryに埋め込まれ、状態管理が複雑になる | 小さく試すならあり |
| 4. 親messageのCloudflare retry | `ack: false` で親を再配送させる | 仕組みは既存 | 同じ入力URLが返るだけで、発見した原典URLは増えない。重複enqueueしやすい | 不採用 |
| 5. artifact embedded stateだけでpending管理 | 原典未解決stateをartifactへ入れ、次回renderで再試行 | queueを増やさない | artifactが出力とworkflow stateを兼ねすぎる。失敗時の責務が分かりにくい | 補助には使える |

案1でも、scriptの再実行による「もう一周」は発生する。違いは、次ラウンドの入力を親messageの再配送に頼らず、原典URLを持つ新規messageにすることである。

## scriptとskillの責務

現行scriptが扱うのはpull、fetch、render/publish、ackである。分類や要約はskillを実行するLLM側が担っている。この分担は維持したほうがよい。

- script: 外部リンク候補の抽出、follow-up eventのenqueue、fetch、reducer merge、render、ack
- skill/LLM: 記事分類、原典候補の選択、追記として要約するか判断、summary作成
- reducer: `digest_followup` を見て、子entryを独立表示するか親へ畳み込むか決める

分類判断をscriptへ完全自動化しようとすると、ドメインやリンク位置のheuristicを増やすことになる。紹介記事判定は判断コストの高い仕事なので、最初はLLM側に残す。その代わり、LLMの判断を自由文だけにせず、`summaries.json` にstructured fieldとして書かせる。

例:

```json
{
  "items": {
    "<message_id>": {
      "title": "...",
      "summary": "...",
      "key_points": ["..."],
      "source_roles": ["reporting"],
      "followup_requests": [
        {
          "url": "https://support.google.com/sites/answer/...",
          "kind": "primary_source",
          "reason": "Google公式ドキュメント"
        }
      ],
      "ack": true
    }
  }
}
```

`followup_requests` はLLMが選択し、scriptがenqueueする。enqueue後のevent自体に `digest_followup` を入れるので、reducerはsummaries JSONを必要としない。

## 失敗と冪等性

- 原典enqueueに失敗した場合は、親messageをackしない。親が再配送され、再度enqueueを試せる
- enqueue成功後に親ack前で落ちた場合は、親再配送時に同じ原典eventが重複enqueueされ得る。canonical URL dedupeとrelation mergeで吸収する
- 子messageのfetchがnetwork errorや5xxなら、既存どおりackせずretryする
- 子messageが403/404なら、失敗としてもdigestに表現しackする。無限retryにしない
- 原典候補が認証付き、paywall、PDF、動画などで本文抽出できない場合も、entryとしては表現する。reader fallbackの安全性は現行ルールのままにする
- depth上限とcycle検査を必ず入れる。紹介記事が別の紹介記事を指し続けると、runごとに新しいeventが増殖する

## 現行実装から必要な差分

設計を実装へ落とす場合の差分は次のとおり。

1. HTML extractorが `<a href>` を本文テキストと一緒に収集し、batch JSONへリンク候補を残す
2. `summaries.json` schemaに `source_roles` と `followup_requests` を追加する
3. `enqueue-followups` 相当のsubcommandを追加し、structuredなfollow-up requestから新規eventをQueueへ入れる
4. pass 2用にbatchを分ける。`batch-depth0.json`、`batch-depth1.json` のようにrun directoryへ残す
5. reducerが `digest_followup` を解釈し、子entryを親へmergeする
6. rendererがlabel、原典リンク、`原典からの追記` を表示する。未解決状態はHTMLへ出さない
7. merge後のitem countを、raw message数とrendered entry数を分けて表示する。子が親へ畳まれると現在の `len(items)` は読み手の感覚とずれ得る
8. skillのrunbookに、label enum、enum外labelを最終メッセージで報告する規則、run内2周目の手順、失敗時のack規則を追加する

## 未決事項

- 原典summaryを親summaryへ統合して書き直すか、子summaryを追記としてそのまま表示するか。最初は追記表示が安全だが、文章の重複は増える
- 同日artifactを跨ぐrelationを扱うか。親が前日、子が翌日になった場合、同日mergeだけでは結び付かない
- canonical URLの正規化をどこまで強めるか。Xのtracking queryなどは現行dedupeでも課題があるが、原典解決とは別問題として扱うほうがよさそう
- pass 2前の固定waitを初期実装へ残すか。残すなら10秒前後 + 1回pull程度でよいが、機能増加後はfetch処理時間のほうが支配的になり、wait自体を外せる可能性が高い

## 結論

新規eventとして原典URLをenqueueし、reducerがrelation metadataを見て親entryへ追記する形が一番自然である。run内2周目は同じrunでdigestを完成させるための最適化として入れ、正しさは「enqueueが成功していること」と「reducerが非同期待ち合わせできること」に置く。Cloudflare Queueのretryをworkflow状態として使わない。

体験としては、labelだけで終わらせず、`reporting` では原典リンクと短い追記を親記事内へ出す。labelのenumはskill側を正本とし、MECEにせず複数labelを許す。enum外のlabelはdigestへ勝手に入れず、runの最終メッセージで候補として報告する。一方、`review` や `analysis` は記事そのものが一次体験なので、同じ扱いで原典へ置き換えない。この区別が、digestを単なるリンク集ではなく下読み資料にする上で重要である。
