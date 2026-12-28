# 調査レポート: 小型日本語TTSの系譜とブラウザAPI風アダプター

2026-12-28 時点の公開情報を調べた。主な対象は [chibi-tts](https://github.com/simulacra-inc/chibi-tts)、[mame-tts](https://github.com/shunmoridev/mame-tts)、[kome-tts](https://github.com/satoru-net/kome-tts) で、参照元・教師モデル・類似派生として [tiny-voca](https://github.com/n4ze3m/tiny-voca)、[Irodori-TTS](https://github.com/Aratako/Irodori-TTS)、[Koyori-TTS Pico](https://github.com/yossy79/Koyori-TTS-Pico)、[awa-tts](https://github.com/sizumita/awa-tts) も含めた。数値は各プロジェクトの README・NOTICE に書かれた値で、ここでは再計測していない。実際に手元で確かめたのは、kome-tts の辞書内蔵版が Node.js で音声を生成できること、このリポジトリに作ったアダプターの動作、Koyori-TTS Pico のモデルファイルが996バイトで公開SHA-256と一致すること、awa-tts がネイティブビルドで漢字混じり文から24kHz WAVを生成できること。

## 結論

- **kome-tts は chibi-tts の非公式派生で、音響モデルの構造は mame-tts 由来。** 声の教師は chibi-tts、アクセント推定の教師は chibi-yomi、辞書内蔵版の読み推定は mame-tts の mame-yomi をそのまま使う。
- **mame-tts も chibi-tts の非公式派生。** 音響モデルは chibi-tts を教師に知識蒸留した独自モデルで、chibi-tts の重みそのものは含まない。日本語 G2P の mame-yomi は chibi-yomi の圧縮モデルではなく、Haqumei を正解側に使って学習されている。
- **chibi-tts の直接の土台は tiny-voca、Irodori-TTS、Haqumei。** tiny-voca からコードとソースフィルタ方式の波形生成の系譜、Irodori-TTS v4.1-Small から教師音声、Haqumei から学習文の読みとアクセントを受けている。
- **Koyori-TTS Pico は chibi 系の派生ではない。** Koyori-TTS Nano v2.0.3 を教師にした別系統の超小型モデルで、声の源流には Irodori-TTS v5-Small がある。chibi-tts 系が Irodori-TTS v4.1-Small を使うのに対し、Koyori 系は v5-Small を使う。つまり両系統は Irodori-TTS という大規模教師を共有するが、実装・読み・モデル構造は別物。
- **tiny-voca は実装系譜の根、Irodori-TTS は音声教師の根と考えると整理しやすい。** tiny-voca は Qwen3-TTS が作った英語の合成音声で学習された英語TTSで、chibi-tts はそのコードと波形生成方式を日本語へ移植した側。Irodori-TTS は大規模な日本語TTSで、chibi-tts と Koyori-TTS Nano の双方に合成音声または音声設計を供給している。
- **awa-tts は chibi/kome にインスパイアされた独立実装で、現時点の公開情報だけでは重みの直接派生とは言えない。** ただし chibi-tts の `ja-l1-1` 音素レイアウトと `devoice-v2` 互換の入力表現を使い、G2P 構築器は `mame-yomi.bin` を入力辞書として読める。音声モデル 2,016B/754B、漢字G2Pモデル 5,619B は、kome-tts や Koyori-TTS Pico と別の方向に極限圧縮を進めた参照例。
- **kome-tts 本体は OS の読み取得機能を使う設計で、ブラウザ単体向けではない。** ただし `standalone/` の辞書内蔵版は mame-yomi を内蔵し、JavaScript + WebAssembly だけでブラウザと Node.js で動く。ブラウザで使いたい場合はこちらが足場になる。
- **今回 `ts/experiments/kome-speech/` に Web Speech API 風のアダプターを作った。** `speechSynthesis.speak(new SpeechSynthesisUtterance(text))` に近い形で、`speak` / `cancel` / `pause` / `resume` / `getVoices` と utterance の `start` / `end` イベントを使える。

## 系譜

矢印は「参照・利用・学習の向き」で、左が元、右が派生または利用側。

```text
Qwen3-TTS ──合成音声・話者設計──> tiny-voca
tiny-voca ──コードの出発点・波形生成方式──> chibi-tts
Irodori-TTS v4.1-Small ──教師音声──> chibi-tts
Haqumei ──読みとアクセントの正解──> chibi-yomi
Haqumei ──学習文の読みとアクセント──> chibi-tts
chibi-yomi ──読みとアクセント──> chibi-tts
chibi-tts ──知識蒸留の教師──> mame-tts の音響モデル
chibi-tts ──音響パラメータ構成・ボコーダー──> mame-tts
mame-tts ──音響モデル構造・学習コードの一部──> kome-tts
chibi-tts ──知識蒸留の教師・ボコーダー──> kome-tts
chibi-yomi ──アクセント推定の教師──> kome-tts
mame-tts mame-yomi ──辞書内蔵版の読みとアクセント──> kome-tts standalone
kome-tts ──非公式C++移植──> kome-tts-esp32

Irodori-TTS v5-Small ──Koyoriの音声設計・学習用音声──> Koyori-TTS Nano
ROHAN4600 / Tatoeba ──台本──> Koyori-TTS Nano
Open JTalk / pyopenjtalk-plus ──読みとアクセントの教師──> Koyori-TTS Nano の読み推定器
Koyori-TTS Nano ──内部制御値による蒸留──> Koyori-TTS Pico
Koyori-TTS Nano ──音色調整用の生成音声──> Koyori-TTS Pico F_Color

chibi-tts ──音素レイアウト ja-l1-1 / devoice-v2──> awa-tts
mame-tts mame-yomi.bin ──読み候補辞書形式を利用可能（使用実績は未確認）──> awa-tts
kome-tts / chibi-tts ──設計上のインスピレーション──> awa-tts
```

## 各プロジェクトの位置づけ

| プロジェクト | 役割 | kome-tts から見た関係 | ライセンス |
| --- | --- | --- | --- |
| [tiny-voca](https://github.com/n4ze3m/tiny-voca) | 4.5M パラメータの英語 TTS。CPU/ブラウザで動く | chibi-tts のコードの出発点。波形生成方式が chibi-tts 経由で伝わる | Apache-2.0（データセットはCC BY 4.0） |
| [Irodori-TTS v4.1-Small](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small) / [v5-Small](https://huggingface.co/Aratako/Irodori-TTS-v5-Small) | 大規模な日本語 TTS。声質指定・音声クローニングなど | v4.1 は chibi-tts の教師音声の元、v5 は Koyori-TTS Nano の音声設計と学習用音声の元 | MIT |
| [Haqumei](https://github.com/o24s/haqumei) | 日本語 G2P。読み・アクセント・境界など | chibi-yomi と chibi-tts 学習データの正解側。mame-yomi も正解付けに利用 | Apache-2.0（辞書は別条件あり） |
| [chibi-yomi](https://github.com/simulacra-inc/chibi-yomi) | 日本語テキストの読みとアクセント推定 | kome-tts のアクセント推定モデルの教師。ブラウザ版 kome-tts では G2P としても使われる | Apache-2.0 |
| [chibi-tts](https://github.com/simulacra-inc/chibi-tts) | 4.5M パラメータの日本語 TTS。24kHz、yamato/mio | kome-tts の直接の教師。音を作る方式の元 | Apache-2.0 |
| [chibi-runtime](https://github.com/simulacra-inc/chibi-runtime) | chibi 系モデルをブラウザで動かす Rust/WASM ランタイム | kome-tts がテキスト処理や chibi-yomi 推論を参照 | Apache-2.0 |
| [mame-tts](https://github.com/shunmoridev/mame-tts) | 日本語・英語対応、全体で約634KBのブラウザ/Node.js TTS | kome-tts の音響モデル構造の元。standalone では mame-yomi と実行コードを利用 | Apache-2.0 |
| [kome-tts](https://github.com/satoru-net/kome-tts) | 日本語専用。音響モデル 15.8KB から。OS 辞書利用 | 今回の中心。chibi-tts ベースの非公式派生 | Apache-2.0 |
| [kome-tts-esp32](https://github.com/kyoro/kome-tts-esp32) | kome-tts の ESP32-S3/P4 向け非公式 C++ 移植 | kome-tts の派生。最小構成はフラッシュ52KB/RAM59KBとされる | Apache-2.0 |
| [Koyori-TTS Nano](https://github.com/yossy79/Koyori-TTS-Nano/tree/v2.0.3) | ESP32/PC/ブラウザ向け日本語TTS。A34 は122,599パラメータ | chibi系ではない独立系統。Irodori-TTS v5-Small 由来の合成話者を使う | コードApache-2.0、モデル/音声はKoyori独自条件 |
| [Koyori-TTS Pico](https://github.com/yossy79/Koyori-TTS-Pico) | 996バイトの音響モデルをQR/URLフラグメントで運ぶブラウザデモ | chibi系ではない独立系統。Nano v2.0.3 を教師にした派生 | コードApache-2.0、モデル/音声はKoyori独自条件 |
| [awa-tts](https://github.com/sizumita/awa-tts) | 754B/2KB音声モデルと5.5KB漢字G2P。Freestanding C++20 WASM/ネイティブ | chibi/komeにインスパイアされた独立実装。chibiの音素レイアウト互換だが、重み蒸留の公開根拠はない | Apache-2.0（学習音声の出典は未記載） |

mame-tts の README には、Kizuna Intelligence の「MameTTS」とは別プロジェクトだと明記されている。名前だけで同一系統と判断しない方がよい。

## 参照関係の詳細

### tiny-voca

tiny-voca は 4,537,291 パラメータ、2声、24kHz の英語TTS。PyTorch、ONNX Runtime、ONNX Runtime Web、依存の少ない JavaScript 実装があり、CPU/ブラウザで動く。日本語モデルではないが、chibi-tts の実装系譜の根にあたる。

構成は、音素と強勢を 4 ブロックの text encoder に入れ、duration predictor が音素長を予測し、2段の frame transformer がピッチ・有声/無声・エネルギーとフィルタ係数を予測する。最後はニューラルボコーダーではなく、帯域制限パルス列とノイズを時間変化フィルタに通すソースフィルタ合成で波形を作る。この「明示的な duration/prosody + source-filter synthesis」が chibi-tts へ受け継がれた。

学習音声は実在話者の録音ではなく、Qwen3-TTS VoiceDesign で設計した2声を Qwen3-TTS 1.7B Base で量産した合成音声。学習 split は 16,018 clips / 17.6 時間で、Whisper small.en による 15% WER 以上の除外が行われた。設計上は FastSpeech 2、DDSP/neural homomorphic vocoder、HiFi-GAN/UnivNet を参照しているが、それらのコードや重みは使っていないと説明されている。

tiny-voca の公開値では、RTX 4090 1台で最終学習は 7.7 時間、データ作成と失敗を含めたGPU費用は 9.56 ドル。Apache-2.0 のコード/重み、CC BY 4.0 のデータセット。README の community list には chibi-tts が明示的に載っており、こちらの upstream 側でも chibi-tts が派生として認識されている。

### Irodori-TTS

Irodori-TTS は tiny-voca 系ではなく、大規模な日本語TTSの系統。chibi-tts と Koyori-TTS Nano の双方にとって「教師側の音声を供給する根」に近い位置にある。ただし使われた版が違う点に注意が必要で、chibi-tts は v4.1-Small、Koyori-TTS Nano は v5-Small を参照している。

v5-Small は約1.19Bパラメータの Rectified Flow Diffusion Transformer。48kHz音声を 25 frames/s、32次元の連続 DACVAE latent として扱い、DiT が latent を生成して audio VAE decoder が波形に戻す。テキストに加えて、参照音声、Voice caption、Style caption、継続元音声の条件を取れる。v5 では ModernBERT-Ja 系の text backbone と caption backbone が別々にあり、tag による局所制御、60秒までの生成、continuation、音声クローニング、音声設計、スタイル指定が一つのモデルに統合された。

v4.1-Small は v4-Small の duration predictor だけを差し替えた minor update で、voice cloning、voice design、絵文字によるスタイル制御を持つ。公開モデルファイルは safetensors 3,064,295,596 バイトで、ほぼFP32とすると約7.66億個の値に相当する。kome-tts 側の比較表にある「教師は約770M」という表現と整合するが、厳密なパラメータ数はここでは独立に再集計していない。v5-Small のモデルファイルは 4,747,968,826 バイトで、v5 の技術資料・実装側の値では 1.19B パラメータ。

v5 の学習データは内部収集の約96,000時間の日本語音声と約27,000時間の英語音声（処理・フィルタ後、合計約123,000時間）。音声の caption/tag は fine-tuned Qwen3-Omni が付け、caption は Qwen3.6 と Gemma で言い換えられている。v5 の学習は v4.1-Small の重みを初期値に使い、新規の caption backbone や prefix encoder などは既存部品から写せる範囲で初期化する。つまり v4.1 → v5 の間にも重みレベルの直接の継承がある。

読み精度の公開比較では、Joyo Kanji Yomi Benchmark: Parakeet Edition で v5-Small が reading accuracy 95.09%、v4.1-Small が 93.42%。JSUT BASIC5000 でも sentence Kana-CER は v5-Small 3.18%、v4.1-Small 3.43%。いずれも学習データに含めていないと明記されているが、大規模人間評価ではないこと、人名や専門語の誤読が残ることも制限として書かれている。

ライセンスは v4.1/v5 とも MIT。ただしモデルカードには、明示的同意のない人物の声の複製・なりすまし、欺瞞目的の deepfake や誤情報生成を禁止する倫理条項が併記されている。GitHub の現在のコードは v5 のみをサポートし、v4.1 は推論用には読めず、v5 学習の初期重みとしてだけ扱われる。

### chibi-tts

chibi-tts は、テキストを文に分割し、chibi-yomi が音素とピッチを決め、4.5M パラメータの音声モデルが継続長・ピッチ・有声/無声・エネルギー・音響特徴を予測し、ソースフィルタ型ボコーダーで 24kHz の波形を作る。

参照関係は 3 系統ある。

- **実装の系譜**: tiny-voca が出発点。ソースフィルタ方式の波形生成や音響パラメータ構成が受け継がれる。
- **声の系譜**: Irodori-TTS v4.1-Small が合成した音声を教師に学習している。
- **読みの系譜**: Haqumei が学習文の読みとアクセントを与える。実行時の読みは chibi-yomi が担当する。

### mame-tts

mame-tts は chibi-tts を小型化する方向の非公式派生。音響パラメータ構成とボコーダーは chibi-tts を踏襲しつつ、音響モデルを重み共有型 CNN に変え、chibi-tts の出力を直接回帰する知識蒸留で学習している。重みは 4bit 量子化される。

日本語 G2P の mame-yomi は chibi-yomi の圧縮版ではない。Haqumei を正解側に使って学習された独自の小型モデルで、例外辞書とルール補正を持つ。英語側は CMUdict、chibi-yomi の英単語表、Kokoro-82M の合成音声を参照している。

### kome-tts

kome-tts は日本語専用に絞り、読みの取得を OS 標準機能に任せることでさらに小さくする方向の非公式派生。macOS/iOS では `CFStringTokenizer`、Windows では `JapanesePhoneticAnalyzer` を使い、誤読を OS 別の補正辞書とルールで直す。アクセントだけを独自の軽量モデルで推定する。

モデル系譜は次の通り。

- 音響モデル: chibi-tts の声 `mio` を教師に知識蒸留。構造は mame-tts の音響モデル
- アクセント推定: chibi-yomi を教師にした軽量モデル
- ボコーダー: chibi-tts と同じ方式
- 補正辞書: chibi-yomi と OS の読みの差分を見て作られる
- standalone 版: mame-yomi と mame-tts の JavaScript 実行コードを変更なしで使う

kome-tts には 3 サイズある。README の値では、音響モデルは `kome-min.tts` が 15.8KB、`kome-30k.tts` が 30.4KB、`kome.tts` が 58.9KB。データ合計はそれぞれ約 140.5KB、155.1KB、183.7KB。アクセント推定モデルと補正辞書を含むが、プログラム本体は含まない。

### Koyori-TTS Nano / Pico

Koyori-TTS は chibi/mame/kome とは別の独立系統だが、似た問題設定を持つ。マイコンやブラウザで動く小さい日本語TTSを作り、大きい教師モデルの内部出力や生成音声を使って小型モデルへ蒸留する。

Koyori-TTS Nano v2.0.3 の話者モデル Koyori は A34、122,599 パラメータ。主要行列を行単位 INT8 で保持し、24kHz/16bit/mono を出す。ESP32 系とPC/ブラウザを対象にし、Arduino 版はかな入力を前提とし、ブラウザ版には漢字の読み推定器が付く。音響モデルは開発時の Large C を教師に、音素長・中間表現・音響制御量を取得して蒸留された。ROHAN4600 の3,930文と Tatoeba 日本語文14,000件を使い、学習用音声は Irodori-TTS v5-Small で生成された。話者 Koyori 自体も Irodori-TTS で設計された合成話者と明記されている。読み推定器は別系統で、Open JTalk / pyopenjtalk-plus の出力を教師に学習されている。

Koyori-TTS Pico は、この Nano v2.0.3 を教師にしたさらに小さい派生。モデル形式は KYR4 で、996バイトの内訳は識別子4バイト、量子化スケール20バイト、1,944個の重み/バイアスを4bitで格納した972バイト。隠れ層は16次元で、同じ残差層を4回使う。基準モデルは Nano の内部制御値を使って768文で学習され、F_Color は音素長と音高を固定して音色だけを調整した版。音色調整でも Nano が生成した24kHz音声を使い、推論時に教師モデルや録音は使わない。

Pico の特異な点はモデルの運び方。全バイト列を URL fragment の `#P1.` 以下に入れ、5バイトを8文字の大文字 base36 に変換し、最後の1バイトを2文字に変換する。全体は1,594文字になり、QRコード1枚でブラウザへ渡せる。整合性は SHA-256 で確認される。手元でも `speakers/koyori/model/pico.bin` が 996バイトで、公開値 `b7c6545191264cb9dbb7c52cd2c662cd1d7acb95df672f7422971034411e37a0` と一致することを確認した。

Pico のブラウザデモは、かな入力とアクセント記号を受け、発音どおりに読む。漢字変換や数値読みの展開はしない。入力は160文字まで、1回の音声はおよそ36秒まで、出力は24kHz/16bit/mono WAV。つまり「漢字混じりの自然文を読むTTS」ではなく、「発音列を指定する超小型音声合成器」に近い。kome-tts standalone が mame-yomi を内蔵して自然文の読みを解決するのとは対称的な設計。

ライセンスも chibi/mame/kome と違う。Koyori Nano/Pico の自作コードは Apache-2.0 だが、モデル重みとQR/リンクに格納された重みには Koyori Model License 2.0、生成音声には Koyori Voice Terms 1.0 が適用される。生成音声を素材集や学習データとして第三者に配布することや、生成音声経由で Koyori の声質を第三者へ再提供することは禁止されている。kome-tts 側のように Apache-2.0 のモデル重みを vendoring する感覚では扱えない。

### awa-tts

awa-tts は 2026-12-28（JST）に初期コミットされた非常に新しい日本語TTS。名称どおり `kome-tts`（米）より小さい「粟」を目指し、音声モデルは upstream が高音質版と呼ぶ `awa-voice-2kb.k2fn` が 2,016B、極小版 `awa-voice-754b.a5v2` が 754B。漢字G2Pモデル `awa-g2p-5kb.ag2u` は 5,619B。したがってAIモデルだけの合計は、754B音声 + 5.5KB G2P で 6,373B、2KB音声 + 5.5KB G2P で 7,635B。手元でも各ファイルのバイト数が公開値どおりであることを確認した。

chibi/mame/kome との関係は、重みの系譜というより入力仕様と設計思想の系譜。

- chibi-tts と同じ `ja-l1-1` の56音素レイアウトを使う
- chibi-tts の `devoice-v2` と同じ方針の母音無声化を実装している
- G2P 構築器 `train/build_g2p.py` は漢字読み候補辞書として `mame-yomi.bin` を読める
- README は kome-tts と chibi-tts へのインスピレーションを明示する
- 一方で、chibi/mame/kome の重みを直接蒸留した、またはその音声で学習したという公開根拠は見つからなかった

つまり現時点では「chibi 系のインターフェース互換の独立実装」と呼ぶのが正確で、「chibi 系の重み派生」とは言えない。README の chibi-tts リンクは `simulacra-inc/chibi-tts` ではなく存在しない `shunmori/chibi-tts` を指している点にも注意が必要。

音声側は、phoneme ID と pitch accent を入力に、0バイトの調音素性行列・韻律特徴・Mel-DCT基底を数式生成し、小型 ConvNeXt 風 Encoder/Decoder が継続長、F0、有声スペクトル、息/ノイズスペクトルを予測する。2KB版は分離 Encoder/Decoder、5,812パラメータを反飽和5bitの算術符号化で格納する。754B版は物理ホルマント/摩擦音の事前分布を0バイトで作り、低ランク韻律入力と2グループの算術符号化でさらに削る。ボコーダーはビルド時に Tier 3 の 24kHz Real-FFT STFT-OLA、Tier 2 のゼロFFTウェーブテーブル、Tier 1 のレトロAPU風4bit Wave RAM を選べる。

学習スクリプトは PyTorch + NumPy の自己完結型だが、事前学習済みモデルの音声データ出典は公開されていない。`train_voice.py` に出てくる `teacher_fp32` は外部の大規模TTSではなく、学習途中の自分自身の FP32 モデルを量子化後の蒸留教師に使う仕組み。入力キャッシュには音素ID、継続長、F0、有声/ノイズMelスペクトルを要求するが、そのキャッシュをどの音声から作ったかは記載されていない。したがって音源の権利関係は chibi/mame/kome より不透明で、生成音声やモデルを再配布する前に upstream へ確認したい項目。

G2P側も chibi-yomi/mame-yomi のようなニューラルモデルではなく、前方圧縮した読みプール、音訓・熟字訓・助詞/丁寧語のルール、文脈ハッシュ付きの読み分け表、アクセント表を極限圧縮した辞書/規則システムに近い。README は 1,050字版を「未知文 90.65%」、1,200字版を「未知文 92.00%」とし、構築スクリプトの評価出力では held-out 漢字読み一致率と呼ばれる。また standalone 以外に macOS/iOS `CFStringTokenizer`、Windows `IFELanguage`、外部コマンド、hybrid backend を選べる。この「0バイトならOS/外部辞書、standaloneなら小型モデル」という発想は kome-tts と近い。

ブラウザ統合では、npmライブラリではなく freestanding C++20 WASM 2個（`awa_tts.wasm` 38,683B、`awa_g2p.wasm` 16,907B）とモデルファイル、デモページ内の低レベルな linear-memory glue を使う。WASM生合計は54.3KiB、gzipでは23.2KiBとされる。kome-tts standalone のような高水準 `load()/speak()` API はなく、Web Speech API風アダプターに載せるにはデモの glue をライブラリ化する必要がある。

### ブラウザ利用上の分岐

kome-tts の README は「ブラウザでの利用には chibi-tts や mame-tts が適している」と明示している。これは本体が OS の読み取得 API に依存するため。ただし `standalone/` は別で、読みとアクセントに mame-yomi を使い、JavaScript + WebAssembly SIMD があれば動く。確認済み環境として macOS の Node.js と Chrome が挙げられている。

この standalone 版の公開 API は小さい。

- `load()` でエンジンを作る
- `engine.sentences(text)` で文分割
- `engine.reading(sentence)` で読み取得
- `engine.say(sentence, { speed, reading })` で 1 文を合成し `{ pcm, reading }` を返す
- `engine.speak(text, { speed })` で複数文をまとめて合成し `Float32Array` を返す
- `wav(pcm)` で WAV バイト列を作る

今回のアダプターは、この API を Web Speech API 風の queue + playback model に写したもの。

## 作ったアダプター

場所: `ts/experiments/kome-speech/`

### 構成

- `vendor/kome-tts/` — satoru-net/kome-tts `244108d`（2026-12-27）の standalone 版をコピー。`LICENSE`、`NOTICE`、`LICENSE-ipadic.txt` も同梱
- `src/synthesis.js` — queue、`speak` / `cancel` / `pause` / `resume`、状態プロパティ、utterance イベント
- `src/utterance.js` — `KomeSpeechSynthesisUtterance`
- `src/browser-player.js` — `AudioContext` で PCM を再生するブラウザ向けプレイヤー
- `src/silent-player.js` — 音を出さずに時間だけ再現する Node.js 向けプレイヤー
- `examples/node-wav.js` — WAV 出力例
- `test/speech-synthesis.test.js` — queue/event/cancel/pause/resume と vendored kome-tts の統合テスト

### API の対応

| Web Speech API 風のもの | kome-speech での意味 |
| --- | --- |
| `new KomeSpeechSynthesisUtterance(text)` | 読み上げ対象。`lang` は `ja-JP`、`volume` / `rate` / `pitch` は 1 が既定 |
| `synthesis.speak(utterance)` | キューに追加し、1 件ずつ合成して再生 |
| `synthesis.cancel()` | 待機中の utterance を捨て、再生中のものを停止 |
| `synthesis.pause()` / `resume()` | 再生中の音声を一時停止・再開 |
| `synthesis.pending` / `speaking` / `paused` | 待機・再生・一時停止の状態 |
| `synthesis.getVoices()` | `kome-tts:mio` 1 件を返す |
| `utterance.onstart` / `onend` / `onerror` | 再生開始・正常終了・失敗のイベント |
| `utterance.rate` | kome-tts の `speed` に渡す。エンジンの対応範囲 0.25〜4 に丸める |
| `utterance.volume` | ブラウザ再生時の gain に渡す |
| `utterance.pitch` | API 互換のため受け取るが、kome-tts standalone に pitch 指定がないので未使用 |
| `utterance.reading` | Web Speech API にはない拡張。kome-tts の読み指定に渡す |

ブラウザでは `AudioContext` を使うので、自動再生ポリシーにより、再生はユーザー操作の中で開始する必要がある。Node.js では `AudioContext` がないため既定では `SilentPlayer` になり、音声は出ない。WAV が必要なら `loadKomeTTS()` と `encodeWav()` を直接使う。

## 手元での確認

Node.js v24.20.0 で確認した。

```console
$ cd ts/experiments/kome-speech
$ npm test
✔ tests 12
✔ pass 12
✔ fail 0
```

統合テストでは vendored kome-tts を読み込み、`こんにちは。` から 24kHz の `Float32Array` を生成し、WAV ヘッダを確認した。

WAV 出力例も実行した。

```console
$ node examples/node-wav.js 'こんにちは。米の読み上げです。' /tmp/kome-speech-example.wav
/tmp/kome-speech-example.wav: 3.10 s
```

ブラウザでも確認した。リポジトリを `python3 -m http.server` で配信し、Chrome から `/ts/experiments/kome-speech/index.js` を dynamic import して `こんにちは。` を再生した。`start` と `end` が順に発火し、終了後は `speaking=false`、`pending=false`、`paused=false`、`AudioContext.state=running`、`getVoices()` は `kome-tts:mio` だった。

awa-tts も upstream `46c23e5` で確認した。Linux ネイティブビルドで `おはようございます。今日もいい天気ですね。` を処理し、G2P出力 `オハヨウゴザイマ'ス_キョーモイイテンキデスネ`、2KB音声モデルで 24kHz/16bit/mono 3.15秒のWAV、754B版で 3.00秒のWAVを得た。ファイルサイズも `awa-voice-2kb.k2fn` 2,016B、`awa-voice-754b.a5v2` 754B、`awa-g2p-5kb.ag2u` 5,619Bで公開値と一致した。自動書き起こしによる簡易確認では、2KB版は入力文どおりに転写され、754B版は聞き取り可能だが `今日もいい天気` 部分が別語に聞き取られた。これは正式な音質評価ではないが、754B版では明瞭性の低下を期待すべきというシグナルではある。

## 判断メモ

- chibi-tts は精度とブラウザ実績があるが、モデルと読みを合わせると MB 級。mame-tts は約 634KB で単体動作し、ストリーミングもある。kome-tts standalone は音響モデルだけなら 15.8KB と非常に小さいが、WASM ランタイム約460KBと mame-yomi 約213KBを含めると配布物全体では mame-tts より小さいとは限らない。合成はストリーミングではなく文単位/全体合成になる。
- kome-tts 本体の「OS 辞書を使う」設計は小ささと精度の両立を狙ったもので、ブラウザ向けの standalone 版はその代替として mame-yomi を持つ。したがって「kome-tts はブラウザで動かない」と「kome-tts standalone はブラウザで動く」は矛盾しない。
- Koyori-TTS Pico の996バイトは kome-tts の15.8KBよりさらに小さいが、読み推定を持たず、利用者が発音どおりのかなとアクセントを与える前提。awa-tts の754Bは音声モデルだけなら Pico より小さいが、漢字混じり自然文には別途5,619BのG2Pが必要。つまり「音声モデル単体の最小」は awa、「QR1枚に収まる自己完結な発音列合成器」は Pico、「漢字混じり自然文を小さく読む」方向では awa と kome/mame という整理になる。
- awa-tts は技術的には最も攻めた圧縮だが、公開から間もなく、事前学習済み音声モデルの学習データ出典や話者条件が未記載。実験・構造参照としては非常に有用だが、そのまま製品へ vendoring する場合はライセンス表記だけでなく音源 provenance を upstream に確認した方がよい。
- tiny-voca → chibi-tts → mame-tts/kome-tts の系譜は「小さい合成器の実装を改良する流れ」、Irodori-TTS → chibi-tts / Koyori-TTS Nano の系譜は「大きな高品質モデルから合成音声を供給する流れ」に分けられる。Koyori Pico は後者をさらに極端に圧縮した別枝で、chibi 系の直接の競合というより、同じ思想を別実装で突き詰めた参照例と見るのがよい。
- アダプターは kome-tts の合成 API を置き換えるものではなく、再生制御だけを Web Speech API 風に揃える薄い層にした。読み修正は標準 API にないので `reading` 拡張として残した。

## 参照したコミット

調査時に手元で読んだコミットは次の通り。

| リポジトリ | コミット | 日時 |
| --- | --- | --- |
| satoru-net/kome-tts | `244108d` | 2026-12-27T20:17:48+09:00 |
| shunmoridev/mame-tts | `f44c29d` | 2026-12-27T08:24:56+09:00 |
| simulacra-inc/chibi-tts | `3434ee5` | 2026-12-23T03:04:27+09:00 |
| simulacra-inc/chibi-yomi | `14a55e0` | 2026-12-24T19:11:54+09:00 |
| n4ze3m/tiny-voca | `f553349` | 2026-12-20T13:51:02+05:30 |
| Aratako/Irodori-TTS | `f3c7855` | 2026-12-25T19:24:13+09:00 |
| yossy79/Koyori-TTS-Nano | `5c923f0` | 2026-12-26T18:08:37+09:00 |
| yossy79/Koyori-TTS-Pico | `d5342f7` | 2026-12-28T00:37:03+09:00 |
| sizumita/awa-tts | `46c23e5` | 2026-12-28T10:04:25+09:00 |
