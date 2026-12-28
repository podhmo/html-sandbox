# 08. 原典ノート――何を読み、何を断定しなかったか

## この章の使い方

この章は解説ではなく読書記録だ。[issue #99 artifact 17](https://github.com/podhmo/html-sandbox/issues/99/artifacts/17)の第8章で挙げられていた資料を中心に、本文で利用した事実の出どころ、確認した範囲、未解決の疑問を並べる。リンクはできるだけcommit固定にした。ファイルがその後更新されると内容は変わるので、正確な読み合わせには固定リンク側を見てほしい。

数値は特に断りがない限り各公開資料の記載値で、筆者が手元で音声を合成して測り直したものではない。今回の目的は資料の合成であり、ベンチマークの再測定ではない。

## tiny-voca

- 資料: [tiny-voca docs/model.md](https://github.com/n4ze3m/tiny-voca/blob/f55334983d4fbce523bb51b0bc01e190f3453b40/docs/model.md)
- 確認したこと: 推論pipeline、4,537,291 inference parameters、waveform head 25,862、hop 256、Qwen3-TTS由来の合成音声、Whisperとwav2vec2による学習データ整形
- 本文での使い方: [01章](#01-pipelinemd)の見取り図
- 注意: 日本語専用ではない。日本語TTSの直系祖先というより、chibi系が参照した明示制御TTSの型として扱った

## Haqumei

- 資料: [Haqumei README.ja.md](https://github.com/o24s/haqumei/blob/8ace4614dbe0a4497f23456029d80fabad6f9eaa/README.ja.md)
- 確認したこと: Rust製G2P、辞書とkanalizerを使う構成、jsut-label PER 0.81%、ROHAN KER 0.71%、依存コンポーネントごとのライセンス差
- 本文での使い方: [02章](#02-chibimd)の読み正解供給、[07章](#07-comparisonmd)の権利・辞書の注意
- 注意: pyopenjtalkとの精度比較は表記差の影響がある。単純な優劣表として転用しない

## chibi-yomi

- 資料: [chibi-yomi README](https://github.com/simulacra-inc/chibi-yomi/blob/14a55e047fb4457ca527c20e04637280786b8268/README.md)
- 確認したこと: 10.3M params / 6.8MB int4、文字encoder、6 slot reading head、mora単位のaccent head、Wikipedia 31M文へHaqumeiラベル、LLM合成文でのfine-tuning
- 本文での使い方: [02章](#02-chibimd)の言語知識の蒸留
- 注意: LLM合成文の内容は公開されていない。数字や英単語に強い評価結果は分布設計の影響を受ける可能性がある

## chibi-tts

- 資料: [chibi-tts README](https://github.com/simulacra-inc/chibi-tts/blob/3434ee5d6ce0ce844a524ae7e73387c321b34867/README.md)
- 資料: [chibi-tts model.py](https://github.com/simulacra-inc/chibi-tts/blob/3434ee5d6ce0ce844a524ae7e73387c321b34867/src/chibi_tts/model.py)
- 確認したこと: 4.5M params / 3.1MB int4、24kHz、Irodori-TTS v4.1-Smallの教師音声、16,144 clips、Whisper系やASRによるフィルタ、`Attention`、`Block`、`Predictor`、`pulse_train`、`SourceFilter`の構成
- 本文での使い方: [02章](#02-chibimd)の中心実装、[03章](#03-mame-komemd)の蒸留元
- 注意: 今回は音声品質そのものを聴き比べていない。速度や精度は公開資料の値

## chibi-runtime

- 資料: [chibi-runtime README](https://github.com/simulacra-inc/chibi-runtime/blob/5108208f8384fe90f5bcc4cec58a6d9a9b08fb5d/README.md)
- 確認したこと: WASM実行、Apple M5 Chrome 1 threadでの速度例、TTS/YOMIのWASM memory
- 本文での使い方: [02章](#02-chibimd)の「配布サイズと実行メモリは別」の説明
- 注意: ベンチマークはruntimeとブラウザ条件に強く依存する。他環境への一般化はしない

## mame-tts

- 資料: [mame-tts README](https://github.com/shunmoridev/mame-tts/blob/f44c29d238e4d8ee122990a276c34e3d9fbbbfb8/README.md)
- 資料: [mame-tts student.py](https://github.com/shunmoridev/mame-tts/blob/f44c29d238e4d8ee122990a276c34e3d9fbbbfb8/training/chibi-tts-looped-cnn/student.py)
- 資料: [mame-tts DATA](https://github.com/shunmoridev/mame-tts/blob/f44c29d238e4d8ee122990a276c34e3d9fbbbfb8/docs/DATA.md)
- 確認したこと: 合計約634KBの内訳、135次元音響出力、looped CNN、4bit量子化、streaming lookahead、TTFA/RTFの記載、mame-yomiの学習データと例外表
- 本文での使い方: [03章](#03-mame-komemd)
- 注意: 読み精度はchibi-yomiより下がる。総合性能ではなく、サイズとのトレードオフとして扱った

## kome-tts

- 資料: [kome-tts README](https://github.com/satoru-net/kome-tts/blob/244108d8cb5993b39b908f722d8a200032b3c92a/README.md)
- 資料: [kome-tts standalone README](https://github.com/satoru-net/kome-tts/blob/244108d8cb5993b39b908f722d8a200032b3c92a/standalone/README.md)
- 確認したこと: 音響15.8/30.4/58.9KB、OS読みAPI、補正辞書、weight sharing、3bit/4bit QAT、xz、データ合計とstandalone時のwasmサイズ
- 本文での使い方: [03章](#03-mame-komemd)、[07章](#07-comparisonmd)のサイズ会計
- 注意: 15.8KBは自然文TTSシステム全体ではない。ブラウザではOS読みAPIを使えず、web版は別の言語モデルが必要になる

## Koyori-TTS-Nano

- 資料: [Koyori Nano README](https://github.com/yossy79/Koyori-TTS-Nano/blob/5c923f01cc77edd9ccd8f4e3f8e8b6beb5d91c88/README.md)
- 資料: [Koyori Nano MODEL_CARD](https://github.com/yossy79/Koyori-TTS-Nano/blob/5c923f01cc77edd9ccd8f4e3f8e8b6beb5d91c88/speakers/koyori/MODEL_CARD.md)
- 資料: [Koyori Nano TECHNICAL](https://github.com/yossy79/Koyori-TTS-Nano/blob/5c923f01cc77edd9ccd8f4e3f8e8b6beb5d91c88/TECHNICAL.md)
- 確認したこと: 話者koyoriがIrodori-TTS合成話者、A34 122,599 params、ROHAN/Tatoeba、durationや内部表現の蒸留、ESP32-S3/C3での実測値、最大64 phonemes
- 本文での使い方: [04章](#04-koyorimd)
- 注意: 倍速表記は環境と定義に依存する。ブラウザとマイコンを同じ条件として読まない

## Koyori-TTS-Pico

- 資料: [Koyori Pico README](https://github.com/yossy79/Koyori-TTS-Pico/blob/d5342f7b6f7b8b6270d78ea66b54a871624495bd/README.md)
- 資料: [Koyori Pico MODEL_CARD](https://github.com/yossy79/Koyori-TTS-Pico/blob/d5342f7b6f7b8b6270d78ea66b54a871624495bd/speakers/koyori/MODEL_CARD.md)
- 資料: [Koyori Pico engine.mjs](https://github.com/yossy79/Koyori-TTS-Pico/blob/d5342f7b6f7b8b6270d78ea66b54a871624495bd/docs/engine.mjs)
- 確認したこと: 入力が発音カナとaccent marks、768文、hidden 16、同じresidual layer 4回、KYR4 996 bytesの内訳、SHA-256、URL fragment/QR transport、engineのRATE/HOP/FFT
- 本文での使い方: [04章](#04-koyorimd)
- 注意: 996 bytesは自然文TTS全体ではない。発音列から音響へ変換する部品として読む

## awa-tts

- 資料: [awa-tts README](https://github.com/sizumita/awa-tts/blob/46c23e53d40ecf5a3873763b7b1b85edf5c353be/README.md)
- 資料: [awa-tts train/common.py](https://github.com/sizumita/awa-tts/blob/46c23e53d40ecf5a3873763b7b1b85edf5c353be/train/common.py)
- 資料: [awa-tts train/build_g2p.py](https://github.com/sizumita/awa-tts/blob/46c23e53d40ecf5a3873763b7b1b85edf5c353be/train/build_g2p.py)
- 確認したこと: K2FN 2,016 bytes、A5V2 754 bytes、G2P 5,619 bytes、engine 54.3KB raw、articulatory matrix、analytic spectral prior、Spike-and-Laplace arithmetic coding、zero-FFT vocoder tier、G2P圧縮
- 本文での使い方: [05章](#05-awamd)
- 注意1: READMEのchibi credit linkは`https://github.com/shunmori/chibi-tts`になっているが、今回確認したupstreamは[simulacra-inc/chibi-tts](https://github.com/simulacra-inc/chibi-tts)。リンク先だけから依存関係を断定しなかった
- 注意2: pretrained voice dataの出処、話者条件、教師モデルの版は公開資料だけでは十分に確認できなかった。本文でも声の来歴を断定していない
- 注意3: READMEはK2FNをspike-and-slab、A5V2をSpike-and-Laplaceと書き分ける一方、共通コードにはSpike-and-Laplace CDFがある。分布名の厳密な対応は断定せず、zero-heavy priorでentropyを削る構造だけを本文に残した

## Irodori-TTS

- 資料: [Irodori-TTS architecture](https://github.com/Aratako/Irodori-TTS/blob/f3c7855777276a46fc8114034226fb2288b53424/docs/architecture.md)
- 資料: [Irodori-TTS v5 Technical Report](https://arxiv.org/html/2612.20156)
- 資料: [Irodori-TTS-v5-Small model card](https://huggingface.co/Aratako/Irodori-TTS-v5-Small)
- 資料: [Irodori-TTS-v4.1-Small model card](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small)
- 資料: [Irodori-TTS issue #58](https://github.com/Aratako/Irodori-TTS/issues/58)
- 確認したこと: v5のcodec latent、32 dims/frame at 25fps、rectified flow、5条件、joint attention、Small config、duration predictor、guidance、MeanFlow、SilentCipher watermark、v4.1からの初期化。あわせて、本体学習データが日本語約96,000時間・英語約27,000時間のinternal collection、clip化・音楽/歌声除去・背景音除去・diarization、Qwen3-Omni系annotator、caption再言い換え、後半の高品質subset、codec用約20,000時間、評価セットの除外を確認した
- 本文での使い方: [00章](#00-full-ttsmd)のフルTTS構造例、[06章](#06-irodorimd)の教師・資産工場と学習データprovenance
- 注意1: chibiが使った教師はv4.1-Smallと明記される。KoyoriのMODEL_CARDはIrodori-TTS由来と教師Large Cを示すが、version名は明記しない。本文では両者を同じ教師版として扱わない
- 注意2: 本体学習データの具体的なソース名、収集元、話者同意、原音声license、transcript作成方法は公開されていない。issue #58はv4.1-Smallについて同種の疑問を尋ねるもので、2026-12-28時点でopenであり、作者による出所回答は見つからなかった。したがってEmiliaやLibriHeavy由来とは書かない。それらは同じ作者が関わるT5Gemma-TTSで明記されるデータソースであり、Irodori v5のものではない
- 注意3: codec用約20,000時間と本体用123,000時間の重なりは公開情報だけでは分からない

## 再調査して書き直した点

初回の読みで曖昧だった点は、資料を読み返して次のように修正した。

1. `15.8KB`や`754B`を総合サイズのように書かない。音響voice model、言語知識、実行engineへ分解した
2. Koyori Picoをchibi直系の圧縮モデルとして扱わない。Nanoの内部制御値を使う独立した組込み系として書いた
3. awaの小ささを量子化だけで説明しない。0バイトprior、loop共有、sparse性、arithmetic coding、G2P圧縮まで分けた
4. Irodoriを単に「大きいTTS」と呼ばず、合成音声・話者・内部制御値を供給する資産工場として位置付けた
5. Haqumeiの評価値を単純な勝敗ではなく、表記差とデータ分布の注意付きで引用した
6. Koyoriの教師versionをv5と断定しない。MODEL_CARDに明記がないため、Irodori由来とLarge Cという確認済みの表現へ戻した
7. awaの符号化prior名をREADMEとcommon.pyの表現差まで確認し、断定しすぎない書き方へ直した
8. フルTTSを一般名称として定義せず、Irodori v5を具体例にしたbundle内の仮の呼び方として限定した
9. Irodori v5のdecoder sample rateを24kHzと読み違えず、技術レポートとmodel cardの48kHz表記へ揃えた。fast decoder側の24kHz出力とは分けて扱う
10. Irodoriの学習データを公開corpus名へ推測で結ばず、internal collectionとprovenance未公開という確認済みの範囲へ留めた。あわせて、v5の123,000時間をchibiが使ったv4.1-Smallの学習量へ転用しないことを明記した

## 残っている不確実さ

- 各プロジェクトの最新mainは今後変わる。この記事は固定commitの読解であり、最新の性能やlicenseを保証しない
- 音声品質、自然さ、話者類似度は耳で評価していない
- ベンチマーク環境が違うため、速度の大小関係を厳密には比較していない
- awaのpretrained voice来歴は未確認
- Irodori v5の内部collectionについて、ソース名、収集方法、話者同意、原音声license、transcript作成方法は未公開
- Irodoriのcodec用学習データと本体用学習データの重なりは未確認
- Haqumeiや辞書の利用条件は、実際に配布・商用利用するときに最新のLICENSEを確認する必要がある

この章の未確定事項は、欠陥というより次に調べる場所でもある。特に「モデルファイルが小さいとき、本当に必要な知識はどこへ移ったのか」は、今後の小型TTSを読む共通の問いになるだろう。
