# 05. awa-tts――754バイトをentropyの問題として作る

## awaは「小さいモデル」を別の方向へ押し込む

[awa-tts](https://github.com/sizumita/awa-tts)は、voice modelとして2,016 bytesのK2FNと754 bytesのA5V2を示す。さらにstandaloneな漢字G2Pは5,619 bytesで、AI models合計は6,373〜7,635 bytesとされる。WASM enginesはrawで54.3KB、gzipで23.2KB。ブラウザでのG2Pは0.1〜0.2ms、TTSは15〜18ms、RTF 0.005〜0.006x、約175〜210倍速という報告だ。

ここで見出しの754バイトだけを見ると魔法に見える。しかし固定commitの[README](https://github.com/sizumita/awa-tts/blob/46c23e53d40ecf5a3873763b7b1b85edf5c353be/README.md)と[train/common.py](https://github.com/sizumita/awa-tts/blob/46c23e53d40ecf5a3873763b7b1b85edf5c353be/train/common.py)を読むと、やっていることはむしろ執拗に工学的だ。

- 計算で決まる特徴は保存しない
- 音素や声道の物理的な知識はコード側のpriorにする
- 同じshapeの層をloopして重みを共有する
- 量子化する
- 残った重みをarithmetic codingでbit単位まで絞る
- G2Pも辞書圧縮として設計する

つまりawaは「ニューラルネットの重みを単にint4へ落とす」のではなく、どの情報を保存する価値があるかを最初から設計している。

## 0バイト特徴量とは何か

通常、音素特徴量はembedding tableや学習済み行列として保存される。awaでは、音素の発音学的な性質を手で決めた行列にする。`build_articulatory_matrix`は母音の高さ・後舌性・円唇、子音の有声性・調音方法・調音位置・口蓋化などを符号化する。これは学習済みではなく、設計者が音素体系から作る。

同様に`build_analytic_spectral_prior`は、母音のF1/F2/F3、鼻音、流音、摩擦音、破裂音の帯域をMel/DCT空間へ配置する。F1などはformantと呼ばれる声道共鳴の山で、母音の音色を大きく左右する。

これらが「0バイト」と呼ばれるのは、実行時にコードから計算できるのでモデルファイルへ保存する必要がないからだ。ただし本当に情報がないわけではない。情報の置き場が、学習済み重みから人間が書いた物理・音素priorへ移っている。

## K2FNの2,016バイト

READMEによるとK2FNは次の構成だ。

- articulatory matrix 56×24は0バイト
- prosody v2は16次元
- Mel-DCT basesを使う
- encoderは4 loops、decoderは8 loops、D=22のConvNeXt-like構造
- low-rank FiLMを共有する
- 5,812 paramsを5bit化
- nonzeroは1,996個で65.7%がzero
- channelwise log scalesは158 bytes
- zero-heavyなpriorでarithmetic-coded weightsが1,703 bytes
- 固定ヘッダ・8-bit小ヘッドと確率モデルヘッダを含めて合計2,016 bytes

FiLMはfeature-wise linear modulationで、特徴量へチャネルごとの倍率やoffsetを掛ける仕組みだ。low-rankにすると、全部の組合せを保存せず少ない係数で表せる。

ここでパラメータ数とファイルサイズがずれるのが面白い。5,812 paramsを5bitで生保存すれば約3.6KBになるはずだが、zeroが多く、分布が偏っているのでarithmetic codingでは1,703 bytesになる。つまり「量子化bit数」だけではファイルサイズは決まらない。

## A5V2の754バイト

A5V2ではmetadataを70 bytesまで削り、arithmetic codingを2 groupに分ける。

| group | params | zero率 | coded size |
|---|---:|---:|---:|
| dense small heads | 580 | 38.3% | 275 bytes |
| sparse matrices | 1,920 | 78.7% | 409 bytes |

合計は2,500 params、nonzero 767個、zero率69.3%。音声モデルとしての重みはわずかだが、0バイトのphysical formant/fricative priorが音色の土台を引き受ける。

ここでsparseというのは多くの重みが0であること、denseは比較的0が少ないことを意味する。2つを分けるのは、zeroの確率や非零値の分布が違えば、entropy codingに最適なpriorも違うからだ。

## arithmetic codingをざっくり理解する

arithmetic codingは、記号列全体を0以上1未満の区間へ写像する圧縮方法だ。頻度の高い記号には広い区間、低い記号には狭い区間を割り当て、実際に現れた記号へ区間を狭めていく。最後にその区間内の数をbit列として保存する。

[train/common.py](https://github.com/sizumita/awa-tts/blob/46c23e53d40ecf5a3873763b7b1b85edf5c353be/train/common.py)では、次の定数が見える。

```python
SR = 24000.0
HOP = 256
N_FFT_H = 512
N_BINS_H = N_FFT_H // 2 + 1  # 257
N_FFT_N = 256
N_BINS_N = N_FFT_N // 2 + 1  # 129
QMAX = 15              # -15..+15 の31段
N_SYM = 2 * QMAX + 1   # 31
CDF_TOT = 1 << 14      # 16384
LOG_STEP_B = 0.038
```

さらに`build_spike_laplace_cdf`、`fit_best_2byte_prior`、`range_encode`、`range_decode`が並ぶ。Spike-and-Laplaceとは、0付近に強い山、残りがLaplace分布の裾、という重み分布のpriorだ。zeroが多い重み行列に向いている。

`fit_best_2byte_prior`が示す通り、各テンソルの分布を表すパラメータさえ2 bytesへ丸める。なおREADMEはK2FN側をspike-and-slab、A5V2側をSpike-and-Laplaceと書き分けている。共通コードにはSpike-and-LaplaceのCDF構築があるため、ここでは分布名の厳密な同一性より「zeroに強い山を持つpriorでentropyを削る」点を重視して読む。モデルの重みだけでなく、圧縮のための統計情報までバイト単位で削っている。

## deterministic featureは再現性でもある

`train/common.py`には`build_phoneme_factor_matrix`、`compute_prosody_features_np`、`compute_prosody_v2_np`などもある。ここでdeterministicというのは、ランダムや学習済み重みを使わず、入力と規則だけから同じ値を計算できるという意味だ。

この方向の利点は2つある。

1. モデルに保存しなくてよい
2. 実装ごとの差を減らせる

欠点は、人間がpriorを正しく設計できる範囲に強く依存することだ。日本語の音素やフォルマントの知識が足りなければ、モデルがその不足を学習で埋める余裕は少ない。

## vocoder tierはモデルを変えずに実装を変える

awaのREADMEではvocoderが3 tierに分かれる。

| tier | 実装の方向 |
|---|---|
| Tier3 | Real-FFT STFT-OLA |
| Tier2 | zero-FFT wavetable + biquad LFSR |
| Tier1 | zero-FFT APU WaveRAM + LFSR |

重要なのは、同じmodel bytesを複数の実行品質・実装コストで使えることだ。STFT-OLAは短時間フーリエ変換とoverlap-addによる比較的素直な音声再構成だ。zero-FFT側はFFTを避け、wavetableやbiquad filter、LFSRノイズで軽くする。APU WaveRAMという言葉からは、ゲーム機的音源チップ的な制約まで意識している雰囲気が見える。

ここでも「モデルサイズ」と「実行エンジンサイズ」を分ける必要がある。WASM enginesはrawで54.3KBある。voice modelが754バイトでも、実行にはこのエンジンが要る。逆に、実行エンジンが共有できるなら複数voiceを極小サイズで追加できる。

## G2Pも情報圧縮になっている

[train/build_g2p.py](https://github.com/sizumita/awa-tts/blob/46c23e53d40ecf5a3873763b7b1b85edf5c353be/train/build_g2p.py)では、G2P辞書も圧縮対象として扱われる。

- reading poolはfront-coded
- 漢字やcontext keyはsortしてGolomb-Rice符号化
- 2候補しかない漢字はFlip-Defaultとして0bitに近い表現
- 熟字訓、数値、助詞、丁寧語の規則はzero-byte rules
- 文字列やidはarithmetic-coded

front codingは共通接頭辞を再利用する辞書圧縮、Golomb-Rice codingは小さい整数が多い並びに向く符号化だ。Flip-Defaultは、ほとんどdefaultになる値だけ反転ビットを持つイメージで、規則的な読みを大量に保存せずに済ませる。

つまりawaでは音響モデルだけでなく、言語知識も「いかにbitを出さないか」の対象になる。5,619 bytesのstandalone G2Pは、ニューラルな読みモデルというより、圧縮辞書と規則の塊として読むのが近い。

## 注意点は2つある

第1に、awaのREADMEにあるchibi-tts credit linkは`https://github.com/shunmori/chibi-tts`になっているが、2026-12-28時点では正しいupstreamは[simulacra-inc/chibi-tts](https://github.com/simulacra-inc/chibi-tts)に見える。名前の近い別orgや移転履歴の可能性はあるが、リンクだけを根拠に系譜を断定しない方がよい。

第2に、pretrained voice dataの出処や話者条件は、今回読んだ公開資料だけでは十分に分からなかった。合成音声なのか録音なのか、どの教師のどの版なのかを断定しない。少なくとも「754バイトの声」が独立した声優録音から直接作られたとは言えないし、逆にIrodori系から派生したとも確認できない。ここは[原典ノート](08-source-notes.md)にも残す。

## awaの本質

awaの754バイトは、単に量子化が強いからではない。保存しない情報を増やしている。

- 音素特徴はarticulatory rulesから計算する
- 音色の粗い骨格はformant/fricative priorから計算する
- 重みはsparse化とloop共有で減らす
- 残りは量子化し、分布に合わせてarithmetic codingする
- G2Pも辞書符号化と規則へ分解する

これは「賢いニューラルネットを小さくした」というより、「ニューラルネットに覚えさせる範囲を極限まで狭めた」設計だ。そのぶん、モデルファイル外のコードやpriorが重要になる。次章では、これら小型TTSの外側で声や合成データを供給している[Irodori-TTS](https://github.com/Aratako/Irodori-TTS)を見る。
