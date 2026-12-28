# 02. chibi系――読み、音響、実行を分けて小さくする

## chibi-ttsは一人で全部を抱えない

日本語の小型TTSを読むうえで、[chibi-tts](https://github.com/simulacra-inc/chibi-tts)は中心的な存在だ。ただし、chibi-tts単体は「漢字かな混じり文を入れたら全部やる巨大な箱」ではない。公開資料を並べると、役割は次のように分かれている。

| 部品 | 役割 | 公開サイズの例 |
|---|---|---|
| [Haqumei](https://github.com/o24s/haqumei) | 高精度な日本語G2P、学習用ラベル供給 | Rustライブラリと辞書群 |
| [chibi-yomi](https://github.com/simulacra-inc/chibi-yomi) | 実行時の読み・アクセント推定 | 10.3M params / 6.8MB int4 |
| [chibi-tts](https://github.com/simulacra-inc/chibi-tts) | 音素列からduration、韻律、音声を合成 | 4.5M params / 3.1MB int4 |
| [chibi-runtime](https://github.com/simulacra-inc/chibi-runtime) | WebAssembly等で実行するための包装 | TTS/YOMIそれぞれ別module |

G2Pはgrapheme-to-phoneme、つまり表記から発音列への変換だ。ここで重要なのは、学習時に正解を作る系と、実行時にユーザー入力を処理する系が同じとは限らないことだ。chibi系では、学習用の高精度ラベルにはHaqumeiや音声認識系が使われ、実行時の軽量な言語モデルとしてchibi-yomiが作られている。

## HaqumeiはTTSではなく高精度な読み供給装置

[Haqumei](https://github.com/o24s/haqumei)はRust製の日本語G2Pライブラリである。TTSの音響モデルではなく、単語の読み、音素写像、prosody、異音、IPA、複数候補などを扱う。pyopenjtalk-plus系の辞書を改変して使い、未知の英単語にはkanalizer、漢字にはfallbackがある。

固定commitの[README.ja.md](https://github.com/o24s/haqumei/blob/8ace4614dbe0a4497f23456029d80fabad6f9eaa/README.ja.md)を読むと、精度評価ではjsut-labelでPER 0.81%、ROHANでKER 0.71%という値が示されている。比較対象のpyopenjtalk-plusは0.71%と0.66%、pyopenjtalkは1.31%と5.02%だが、記法差があるため単純な勝敗表として読むのは危険だとREADME側でも注意されている。

ライセンスも単純ではない。Haqumei coreはApache-2.0だが、jpreprocess、jlabel、MeCab、Open JTalk、辞書、kanalizerなど依存部品ごとにBSD、MIT、Unicode系など条件が分かれる。小型TTSで「辞書を外に出す」とは、性能上の選択であると同時に、配布条件の塊をどこへ置くかという選択でもある。

## chibi-yomiはHaqumeiの知識をニューラルな軽量形へ移す

[chibi-yomi](https://github.com/simulacra-inc/chibi-yomi)は、文字列から読みとアクセントを推定する小型モデルだ。固定commitの[README](https://github.com/simulacra-inc/chibi-yomi/blob/14a55e047fb4457ca527c20e04637280786b8268/README.md)によると、10.3M parameters、int4で6.8MB。Transformer encoderが文字を読み、reading headは各文字を6 slotへ展開してカナまたはblankをCTC的に出す。accent headはmora列を対象にしたTransformer decoderで、pitch fall、boundary、長音などを予測する。出力はlayer 1 phonemesとpitch 0..3だ。

学習には3,100万文の日本語WikipediaへHaqumeiでラベルを付けたデータを使い、その後LLMが書いた合成文でfine-tuningしている。後者は公開されていないため、外部から完全には再現できない。

精度の比較は面白い。

| 評価対象 | chibi-yomi | Haqumei | 読み方 |
|---|---:|---:|---|
| JSUT reading | 83.5 | 85.3 | 一般文ではHaqumeiが上 |
| JSUT accent | 85.6 | 85.7 | ほぼ同じ |
| JKYB | 97.4 | 99.3 | Haqumeiが上 |
| 数字 | 85.4 | 57.0 | chibi-yomiが大きく上 |
| 英単語 | 83.5 | 57.3 | chibi-yomiが大きく上 |

数字と英単語でchibi-yomiが強いのは、LLMが書いた合成データの分布に寄っている可能性がある。つまりこの表は「絶対的に賢い」というより「狙った入力分布に合わせて蒸留した」と読むべきだ。

## chibi-ttsのモデルは小さいが部品の名前は素直

固定commitの[model.py](https://github.com/simulacra-inc/chibi-tts/blob/3434ee5d6ce0ce844a524ae7e73387c321b34867/src/chibi_tts/model.py)を読むと、小さいながらも処理が明示的に分かれている。

- `Attention`: rotary self-attention
- `Block`: attention、depthwise convolution、feed-forwardを組合せたblock
- `Predictor`: durationやpropertyを出す畳込みpredictor
- `pulse_train`: band-limited pulse trainを作る
- `filtered`: STFT領域でフィルタを掛けてinverse STFTする
- `cepstrum_response`: cepstrum係数から周波数応答を作る
- `SourceFilter`: harmonic branchとnoise branchを持つ
- `ChibiTTS`: `encode`、`predict_durations`、`expand`、`predict_prosody`、`decode`などを持つ本体

`pulse_train`ではlog-F0を補間し、フレームをまたぐ位相を整数で管理してfloat64へ逃がさず計算する。こういう細部は、ブラウザやWASMで軽く動かすことを意識した実装に見える。

声の生成は概ね次の順だ。

1. 音素列をencodeする
2. durationを予測する
3. 音素ごとの表現を時間軸へexpandする
4. F0、有声性、エネルギー、filter parameterを予測する
5. harmonic/noise sourceを作り、frameごとのfilterで波形にする

つまり[01章](#01-pipelinemd)のtiny-voca的な見取り図を、日本語向けにそのまま辿っている。

## 学習も大規模教師ありき

固定commitの[chibi-tts README](https://github.com/simulacra-inc/chibi-tts/blob/3434ee5d6ce0ce844a524ae7e73387c321b34867/README.md)によると、学習音声はIrodori-TTS v4.1-Smallの教師音声で、16,144 clips、2 voices。学習文のreadingとaccentはHaqumei 0.12.4由来で、音素認識器でclipをチェックし、torchfcpeでpitch trackingし、Qwen3-ASRでも二重確認している。学習はL40Sで約100k steps、3.8時間とされる。

ここでもtiny-vocaと同じ構図が見える。小さいTTSは、大きいTTS、音素認識器、pitch tracker、ASRで作られた高品質な擬似正解を吸収する。モデルが小さいからといって学習パイプラインまで小さいわけではない。

## chibi-runtimeでは速度とメモリは別物

[chibi-runtime](https://github.com/simulacra-inc/chibi-runtime)のREADMEでは、Apple M5 Chrome 1 threadでの例として、chibi-yomiを使った速度がrelaxed SIMDで約103x、SIMDで約47xと報告されている。WASM memoryはTTS 10.3MB、YOMI 11.1MBという値も示されている。

ここで注意したいのは、配布ファイルサイズ、WASM moduleサイズ、実行時メモリ、実時間倍率は全部別の数値だということだ。たとえばchibi-ttsの重みが3.1MBでも、実行にはmodule、作業メモリ、音素列変換、音声bufferが要る。逆に実時間より100倍速くても、初期化や読み込みコストが大きければ用途は変わる。

## chibi系の意義

chibi系の面白さは、「小さいモデルを作った」ことだけではない。読みの知識、音響、実行系を別部品として切り出し、それぞれを独立に圧縮できる形にしたことだ。

- Haqumeiは正解を作るが重い
- chibi-yomiはその知識を6.8MBへ移す
- chibi-ttsは音響を3.1MBへ収める
- chibi-runtimeはブラウザで動く形へ包装する

この分業があるからこそ、後の[mame-tts](https://github.com/shunmoridev/mame-tts)や[kome-tts](https://github.com/satoru-net/kome-tts)は「chibi-yomiをさらに削る」「OS辞書へ置き換える」「音響側をループで削る」という個別の戦略を取れる。次章ではその2つを比較する。
