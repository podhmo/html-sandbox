# 07. 圧縮手法とサイズ会計――「小さい」を同じ物差しで見る

## バイト数はまず分解する

小型TTSの数字を比較するときは、少なくとも3層に分ける。

1. 音響モデル: 発音列や内部表現から音声制御を作る重み
2. 言語知識: 漢字の読み、アクセント、例外辞書、英単語、数詞規則
3. 実行系: WASM、native runtime、vocoder、メモリ、UI、初期化コード

この分け方で見ると、有名な見出しはかなり違って見える。

| プロジェクト | よく出る数字 | 実際の意味 | 足りないもの |
|---|---:|---|---|
| [chibi-tts](https://github.com/simulacra-inc/chibi-tts) | 3.1MB | int4音響モデル | 読みには[chibi-yomi](https://github.com/simulacra-inc/chibi-yomi) 6.8MB、実行moduleやmemory |
| [mame-tts](https://github.com/shunmoridev/mame-tts) | 約634KB | 日本語/英語G2P、音響、runtime込み | UIやアプリ側、環境差 |
| [kome-tts](https://github.com/satoru-net/kome-tts) | 音響15.8KB | 最小音響モデル | アクセント、補正辞書、OS読みAPI、実行プログラム |
| [kome standalone](https://github.com/satoru-net/kome-tts) | データ228.9KB | mame-yomi + voice | `kome.wasm`約468KBなど |
| [Koyori Pico](https://github.com/yossy79/Koyori-TTS-Pico) | 996 bytes | KYR4音響voice model | 発音カナ生成、engine、UI、QR transport |
| [awa-tts](https://github.com/sizumita/awa-tts) | 754 bytes | A5V2 voice model | 自然文G2P 5,619 bytes、WASM engines raw 54.3KB |

この表だけで分かる通り、「996バイト vs 754バイト」をそのまま競わせても意味が薄い。Picoは入力を発音カナへ限定し、awaはG2Pを別に持ち、どちらも実行engineを別に数える。比較するなら、同じ入力と同じ実行環境で、配布物とメモリと初期化時間まで揃える必要がある。

## 圧縮手法を横断する

### 1. 蒸留: 大きい教師の振る舞いを写す

蒸留はこの系譜の中心技術だ。[mame-tts](https://github.com/shunmoridev/mame-tts)はchibi-ttsのdurationと135次元音響特徴を学び、[kome-tts](https://github.com/satoru-net/kome-tts)もアクセントと音響をchibi系から蒸留する。[Koyori-TTS-Nano](https://github.com/yossy79/Koyori-TTS-Nano)はphoneme duration、中間表現、acoustic control valuesを教師から学ぶ。

蒸留で重要なのは、波形だけを真似るより内部制御を真似る方が小さい学生に向くことがある点だ。最終音声は情報量が多く、学生が表現できないノイズまで含む。duration、F0、spectral envelopeなどの制御値なら、小さいモデルの出力形式に直接合わせられる。

### 2. weight sharing / looping: 同じ重みを何度も使う

mameのlooped CNN、komeの1 block反復、awaのencoder/decoder loopは、どれも「深い計算」と「多い重み」を切り離す。反復回数は表現力に効くが、保存容量は1組分で済む。

代償は、層ごとに全く違う役割を覚えにくいことだ。そこでdilation cycleや低rank modulationを使い、同じ重みでも入力位置や段階によって振る舞いを変える。

### 3. quantization: 1重みあたりのbitを減らす

int8、int4、3bit、5bitなど、量子化は最も分かりやすい圧縮だ。ただしbit数だけで容量は決まらない。

- komeはアクセント4bit、音響3bitのQAT
- mameは4bit量子化を学習中から意識する
- Koyori Picoは4bit値と行列ごとのscale
- awaは5bit相当の量子化後、さらにarithmetic codingする

QATはquantization-aware trainingで、学習時から量子化後の誤差を織り込む。学習後に丸めるより精度を保ちやすいが、実装と学習が複雑になる。

### 4. deterministic zero-byte feature: 保存せず計算する

awaが極端だが、思想は広い。音素の調音特徴やformant priorをコードへ書けば、モデルに保存しなくてよい。ただしこれは圧縮というより、情報の所有場所をモデルから実装者の知識へ移す操作だ。

この方法は、対象言語の音素体系が安定していて、人手で特徴を設計できる場合に強い。多言語・多話者へ広げるほど、prior設計のコストが増える。

### 5. 辞書や規則の外部化: モデルに言語知識を持たせない

komeのOS辞書外注、mame-yomiの例外表と規則、awaの圧縮G2Pは、言語知識をニューラル重みへ全部入れない方向だ。

日本語ではこの層が大きい。漢字読み、熟字訓、人名、数字、助数詞、助詞`は`や`へ`の読み違い、英単語のカナ化まで考えると、音響モデルより言語側が大きくなるのは自然だ。chibi-yomiが6.8MBでchibi-ttsが3.1MBという関係は、その例である。

### 6. 問題設定の削減: そもそもやらない

最も強い圧縮は、問題を狭めることだ。Koyori Picoは発音カナ列を受け取るので漢字読みをやらない。awaのvoice model単体も自然文解析をしない。OS辞書が使えるkomeは、語彙知識を自前で配布しない。

これは不正ではない。むしろ組込みや固定用途では正しい設計だ。ただし記事の見出しを読むときは、何をやらないことにしたかを必ず見る必要がある。

### 7. entropy coding: bit列の冗長性を削る

量子化しても、重みの分布には偏りが残る。zeroが多い、小さい値が多い、特定の符号が多いなら、entropy codingでさらに削れる。komeはxzを使い、awaはarithmetic codingで重み分布に合わせたpriorまで設計する。

この層では「パラメータ数×bit数」と「ファイルサイズ」が乖離する。awaで5,812 paramsが1,703 bytesになるのは、ゼロ率と分布を利用しているからだ。

## 依存関係の種類を分ける

小型TTS同士の「派生」や「依存」も、一種類ではない。

| 依存の種類 | 例 |
|---|---|
| 実装参照 | tiny-voca → chibi-tts |
| 合成音声データ | Irodori v4.1 → chibi-tts |
| 読み正解ラベル | Haqumei → chibi-yomi、mame-yomi |
| 内部制御蒸留 | chibi-tts → mame/kome、Nano → Pico |
| 実行時入力 | chibi-yomi → chibi-tts |
| 問題外注 | OS dictionaries → kome |
| 仕様・着想参照 | chibi系 → awa |

この区別がないと、「AはBの派生だからAの声はBと同じ権利関係だ」「AはBを参考にしたから性能も同じだ」といった誤解が生まれる。実装、声、言語知識、ライセンスは別々に追う必要がある。

## 音声の権利と来歴は別問題

このbundleの主題は技術だが、合成音声では権利と来歴が切り離せない。

- 教師音声が合成音声なら、それを生成したモデルや話者設定の条件を見る
- 録音人声を使うなら、話者の同意、利用範囲、再配布条件を見る
- 辞書はモデルと別のライセンスを持つことが多い
- 量子化や蒸留をしても、元資産の条件が自動的に消えるわけではない

[Haqumei](https://github.com/o24s/haqumei)はcoreと依存辞書群で条件が分かれる。[Koyori-TTS-Nano](https://github.com/yossy79/Koyori-TTS-Nano)は話者`koyori`がIrodori-TTS由来の合成話者だと明示し、自作コード、モデル、生成音声の条件を分ける。READMEでは生成音声を動画やゲームなど完成作品へ使える一方、再利用用の音声素材の配布や、生成音声を介した声質の再提供を禁じる条項が示されている。[Irodori-TTS](https://github.com/Aratako/Irodori-TTS)はSilentCipher watermarkを推論finishへ入れるが、v5の学習音声自体はinternal collectionで、具体的な出所や話者同意は公開されていない（[06章](#06-irodorimd)）。[mame-tts](https://github.com/shunmoridev/mame-tts)はchibi-ttsの非公式派生で、作者らと無関係であることをREADME冒頭で明示する。[awa-tts](https://github.com/sizumita/awa-tts)については、今回読んだ公開資料ではpretrained voiceの来歴が十分に分からなかった。

したがって、利用時は各リポジトリの最新LICENSEとMODEL_CARDを確認する。特にKoyori系はApache-2.0なのは自作コードで、重みや生成音声にはKoyori Model License 2.0とKoyori Voice Terms 1.0が適用される。この記事は2026-12-28時点の公開資料の読解であって、法的助言ではない。

## 小ささのトレードオフを整理する

| 方向 | 得るもの | 失うもの・新たな依存 |
|---|---|---|
| 蒸留 | 小さい学生、高速化 | 教師への依存、教師の癖 |
| 量子化 | 配布容量削減 | 精度低下、実装複雑化 |
| loop共有 | 重み削減 | 層ごとの自由度低下 |
| OS辞書外注 | 言語データ削減 | OS差、プラットフォーム制約 |
| deterministic prior | 保存容量ゼロ、再現性 | 人手設計の限界 |
| 入力制限 | 極端な小型化 | 自然文TTSではなくなる |
| entropy coding | 最終bitまで削れる | decode実装、互換性、metadata管理 |

## どれを選ぶかは用途で決まる

ブラウザで日本語と英語を手軽に読ませたいなら、mameの全部入りに近い会計は扱いやすい。macOS/iOSやWindowsへ密に統合し、日本語だけを小さく読ませたいなら、komeのOS辞書外注は強い。マイコンやQR配布のような制約が面白いならKoyori Picoが際立つ。モデルの情報量そのものを研究したいならawaが最も先鋭的だ。多様な声や高品質な教師データが欲しいなら、Irodoriのような大規模系が必要になる。

つまり「どれが一番小さいか」ではなく、「どの問題をどこへ移したか」で選ぶ。小型TTSの進化は、モデルが単に痩せた歴史ではなく、声、言語知識、実行コストを先生、OS、規則、符号化、ユーザー入力へ配分し直した歴史として読むと一貫している。

次章は、このbundleが参照した一次資料ごとの確認範囲と、断定しなかった点をまとめる。
