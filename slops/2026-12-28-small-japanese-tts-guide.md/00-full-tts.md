# 00. 先にフルTTSを見る――大きい音声合成は何を持っているか

## 「フルTTS」という言い方を決めておく

この章ではフルTTSを厳密な学術用語としてではなく、このbundle内での仮の呼び方として使う。意味は「自然文を受け取り、話者や文体などの条件も扱い、大規模なニューラルネットと音声codecを使って高品質な音声を生成する側のTTS」だ。具体例は[Irodori-TTS v5](https://github.com/Aratako/Irodori-TTS/blob/f3c7855777276a46fc8114034226fb2288b53424/docs/architecture.md)である。

後続の章に出る[tiny-voca](https://github.com/n4ze3m/tiny-voca)や[chibi-tts](https://github.com/simulacra-inc/chibi-tts)系は、これとはかなり違う。音素列やdurationを明示し、source-filter合成で波形を作る。つまりこのbundle全体は「フルTTSが持っている機能を、小さいTTSがどう削り、分解し、外へ移したか」の物語として読める。まず大きい側の構造を押さえると、小型化の意味が分かりやすい。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="14 -3.5 962 435.6" width="962" height="436" role="img" aria-label="text、speaker、voice caption、style caption、prefixの5条件がdiffusion transformerへ入り、noiseがrectified flowでcodec latent列になり、codec decoderで波形になる構造図">
<text x="28" y="24" font-size="13.5" fill="currentColor">フルTTSでは、読む内容以外の条件も生成器へ入る</text>
<rect x="28" y="52" width="150" height="46" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.6"/>
<text x="103" y="68.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">text</text>
<text x="103" y="81.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">読む内容 + tags</text>
<path d="M186.69542160205833 76.31708101009669 L269.30457839794167 116.68291898990331" fill="none" stroke="#3B82C4" stroke-width="1.3" opacity="0.78"/><path d="M259.44025422813615 116.370495122392 L269.30457839794167 116.68291898990331 L262.9963729553972 109.09285679683451 Z" fill="#3B82C4" stroke="#3B82C4" stroke-width="1.3" opacity="0.78"/>
<rect x="28" y="112" width="150" height="46" rx="8" fill="none" stroke="#E69F00" stroke-width="1.6"/>
<text x="103" y="128.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">speaker</text>
<text x="103" y="141.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">参照音声</text>
<path d="M186.98081576436917 135.33872906413285 L269.01918423563086 144.66127093586715" fill="none" stroke="#E69F00" stroke-width="1.3" opacity="0.78"/><path d="M259.619452705944 147.66918502536694 L269.01918423563086 144.66127093586715 L260.53402117910275 139.6209824615702 Z" fill="#E69F00" stroke="#E69F00" stroke-width="1.3" opacity="0.78"/>
<rect x="28" y="172" width="150" height="46" rx="8" fill="none" stroke="#00A876" stroke-width="1.6"/>
<text x="103" y="188.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">voice caption</text>
<text x="103" y="201.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">声の説明</text>
<path d="M186.90250124506048 194.241391720041 L269.0974987549395 172.758608279959" fill="none" stroke="#00A876" stroke-width="1.3" opacity="0.78"/><path d="M261.41411619770275 178.9528098006676 L269.0974987549395 172.758608279959 L259.3658738418134 171.11605643900432 Z" fill="#00A876" stroke="#00A876" stroke-width="1.3" opacity="0.78"/>
<rect x="28" y="232" width="150" height="46" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.6"/>
<text x="103" y="248.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">style caption</text>
<text x="103" y="261.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">話し方</text>
<path d="M186.53098446319632 253.38937352342052 L269.4690155368037 200.61062647657948" fill="none" stroke="#CC79A7" stroke-width="1.3" opacity="0.78"/><path d="M264.050407890597 208.85933493163293 L269.4690155368037 200.61062647657948 L259.70171640383245 202.02567688100288 Z" fill="#CC79A7" stroke="#CC79A7" stroke-width="1.3" opacity="0.78"/>
<rect x="28" y="292" width="150" height="46" rx="8" fill="none" stroke="#3B82C4" stroke-width="1.6"/>
<text x="103" y="308.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">prefix</text>
<text x="103" y="321.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">先行音声</text>
<path d="M186.109301819403 312.86672884174016 L269.89069818059704 228.13327115825984" fill="none" stroke="#3B82C4" stroke-width="1.3" opacity="0.78"/><path d="M266.4427087860389 237.3806420892334 L269.89069818059704 228.13327115825984 L260.6828766587373 231.6855271768453 Z" fill="#3B82C4" stroke="#3B82C4" stroke-width="1.3" opacity="0.78"/>
<text x="326" y="55" font-size="10.5" fill="currentColor" opacity="0.75">Gaussian noise z</text>
<path d="M390 65 L390 83" fill="none" stroke="#CC79A7" stroke-width="1.7"/><path d="M385.95 74 L390 83 L394.05 74 Z" fill="#CC79A7" stroke="#CC79A7" stroke-width="1.7"/>
<rect x="282" y="92" width="260" height="180" rx="8" fill="none" stroke="currentColor" stroke-width="2.2"/>
<text x="412" y="125" font-size="12" text-anchor="middle" fill="currentColor">diffusion transformer</text>
<text x="412" y="145" font-size="11" text-anchor="middle" fill="currentColor" opacity="0.78">rectified flow</text>
<rect x="306" y="190" width="30" height="52" rx="4" fill="currentColor" fill-opacity="0.04" stroke="#CC79A7" stroke-width="1.2"/>
<text x="321" y="216" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.7">A</text>
<rect x="348" y="190" width="30" height="52" rx="4" fill="currentColor" fill-opacity="0.057999999999999996" stroke="#CC79A7" stroke-width="1.2"/>
<text x="363" y="216" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.7">A</text>
<rect x="390" y="190" width="30" height="52" rx="4" fill="currentColor" fill-opacity="0.076" stroke="#CC79A7" stroke-width="1.2"/>
<text x="405" y="216" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.7">A</text>
<rect x="432" y="190" width="30" height="52" rx="4" fill="currentColor" fill-opacity="0.094" stroke="#CC79A7" stroke-width="1.2"/>
<text x="447" y="216" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.7">A</text>
<rect x="474" y="190" width="30" height="52" rx="4" fill="currentColor" fill-opacity="0.11199999999999999" stroke="#CC79A7" stroke-width="1.2"/>
<text x="489" y="216" font-size="10" text-anchor="middle" dominant-baseline="central" fill="currentColor" opacity="0.7">A</text>
<text x="412" y="255" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.72">joint attention: target frames が5条件を見る</text>
<path d="M549 178 L587 178" fill="none" stroke="#CC79A7" stroke-width="2"/><path d="M578 182.05 L587 178 L578 173.95 Z" fill="#CC79A7" stroke="#CC79A7" stroke-width="2"/>
<text x="568" y="158" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.75">40 steps</text>
<text x="568" y="199" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.75">t=1 → t=0</text>
<text x="690" y="92" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">codec latent 25fps × 32dim</text>
<rect x="606" y="132" width="13" height="72" rx="2" fill="currentColor" fill-opacity="0.07" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="623" y="142" width="13" height="62" rx="2" fill="currentColor" fill-opacity="0.16" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="640" y="150" width="13" height="54" rx="2" fill="currentColor" fill-opacity="0.11" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="657" y="132" width="13" height="72" rx="2" fill="currentColor" fill-opacity="0.22" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="674" y="142" width="13" height="62" rx="2" fill="currentColor" fill-opacity="0.13" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="691" y="150" width="13" height="54" rx="2" fill="currentColor" fill-opacity="0.19" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="708" y="132" width="13" height="72" rx="2" fill="currentColor" fill-opacity="0.09" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="725" y="142" width="13" height="62" rx="2" fill="currentColor" fill-opacity="0.17" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="742" y="150" width="13" height="54" rx="2" fill="currentColor" fill-opacity="0.12" stroke="#3B82C4" stroke-width="1.1"/>
<rect x="759" y="132" width="13" height="72" rx="2" fill="currentColor" fill-opacity="0.06" stroke="#3B82C4" stroke-width="1.1"/>
<path d="M606 223 L776 223" fill="none" stroke="#3B82C4" stroke-width="1.4"/>
<text x="690" y="240" font-size="10" text-anchor="middle" fill="currentColor" opacity="0.72">時間フレーム列</text>
<rect x="314" y="322" width="212" height="56" rx="8" fill="none" stroke="#E69F00" stroke-width="1.7"/>
<text x="420" y="343.175" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">duration predictor</text>
<text x="420" y="356.825" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">文の長さを決める</text>
<path d="M422.96363137621347 321.5342864980236 L560 300 L560 230 L637 230" fill="none" stroke="#E69F00" stroke-width="1.6"/><path d="M628 234.05 L637 230 L628 225.95 Z" fill="#E69F00" stroke="#E69F00" stroke-width="1.6"/>
<text x="520" y="291" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.75">target frames</text>
<path d="M787 178 L819 178" fill="none" stroke="#3B82C4" stroke-width="1.8"/><path d="M810 182.05 L819 178 L810 173.95 Z" fill="#3B82C4" stroke="#3B82C4" stroke-width="1.8"/>
<rect x="830" y="124" width="132" height="108" rx="8" fill="none" stroke="currentColor" stroke-width="1.8"/>
<text x="896" y="170.85" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">codec decoder</text>
<text x="896" y="185.15" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">latent → PCM</text>
<polyline points="844,272 852,255 860,289 869,250 878,298 888,261 898,286 908,266 918,280 930,270 942,276 954,272" fill="none" stroke="#E69F00" stroke-width="2"/>
<text x="900" y="315" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">waveform</text>
<path d="M896 241 L896 249" fill="none" stroke="#E69F00" stroke-width="1.6"/><path d="M891.95 240 L896 249 L900.05 240 Z" fill="#E69F00" stroke="#E69F00" stroke-width="1.6"/>
<text x="500" y="416" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.72">小型TTSは、この条件系や波形生成器を削り、distillし、信号処理・辞書・実行系へ配分し直す</text>
</svg>
```

## 大きいTTSもブラックボックス1個ではない

フルTTSは「巨大なネットワークに文字を入れると音声が出る」というより、複数の部品が接続されたシステムだ。Irodori v5を例にすると、少なくとも次の層がある。

1. 入力正規化とtoken化: 読む文、tag、captionを扱う
2. 条件encoder: text、speaker、voice caption、style caption、prefixをそれぞれベクトル列へ変える
3. duration predictor: 出力が何frameになるか決める
4. diffusion transformer: noiseを音声latent列へ変形する
5. codec decoder: latent列をPCM waveformへ戻す
6. 推論runtime: batching、長文分割、guidance、trim、watermarkを処理する

ここで重要なのは、大きい側では「読み」や「アクセント」を明示的な音素列へ一度落とさないことがある点だ。Irodori v5のtext入力はModernBERT系tokenizerのtoken列であり、chibi系のようなlayer 1 phonemesではない。読み方や韻律のかなりの部分を、大きなtext backboneとdiffusion transformerが暗黙に学習する。

## 5つの条件が生成器へ入る

Irodori v5の条件は次の5つだ。

| 条件 | 役割 |
|---|---|
| text | 読む内容。free-form tagとscoped tagを含められる |
| speaker | 参照音声またはspeaker inversion embeddingによる話者指定 |
| voice caption | 声の属性を自然言語で説明する |
| style caption | 感情、ペース、話し方を自然言語で指定する |
| prefix | continuationの先行音声 |

text backboneとcaption backboneは別々の重みを持つ。speaker reference encoderは参照音声のcodec latentをpatchへ分けてencodeし、prefix encoderは先行音声を時間位置を保ったままencodeする。つまり「何を読むか」だけでなく「誰が」「どんな声で」「どんな話し方で」「どこから続けるか」が全部、生成器への入力になる。

この構造は小型TTSとの大きな違いだ。小型系では多くの場合、話者は1〜数人に固定され、style captionもprefix continuationもない。その代わり、決められた音素列を安定して速く読む。

## 大きさの内訳を見る

固定commitの[Irodori architecture](https://github.com/Aratako/Irodori-TTS/blob/f3c7855777276a46fc8114034226fb2288b53424/docs/architecture.md)にあるSmall configでは、Duration Predictor込みで1,186,935,331 parametersだ。

| 部品 | 概算パラメータ数 |
|---|---:|
| text backbone | 314.6M |
| caption backbone | 314.6M |
| text, Voice, Style projectors | 5.1M |
| speaker reference encoder | 60.5M |
| prefix encoder | 60.5M |
| diffusion blocks | 397.8M |
| timestep embeddingと入出力projectionなど | 7.3M |
| duration predictor | 26.5M |

Smallという名前でも10億パラメータ級だ。しかも音声codec自体は別モデルである。つまりフルTTSの柔らかさは、複数の大きなencoderと生成器を同時に持つことで支えられている。

v5はこれを毎回ゼロから作るわけでもない。公開されたv4.1の重みはv5のtensor名へ対応付けられ、text backbone、caption backbone、speaker/prefix encoder、diffusion transformerの多くを初期化できる。一方、Duration Predictorは新たに学習する。ここでも「重みを継承する」「出力を蒸留する」「音声データだけを借りる」は別の関係だ。この区別は小型TTSの系譜を読むときにも効いてくる。

## codec latentは波形と意味の中間にある

Irodori v5はPCM waveformそのものを直接生成しない。DACVAE audio codecのcontinuous latentを生成し、最後にcodec decoderがwaveformへ戻す。latentは1 frameあたり32 dimensions、25 frames per secondだ。

v5の通常decoderは48kHz waveformへ戻す。1秒の生波形が48,000 samplesだとすると、25 framesはかなり粗い。もちろん1 frameは1 sampleではなく32次元のベクトルなので情報は残っているが、波形そのものよりはるかに低レートで、音声らしさが圧縮された表現になっている。生成器は細かい位相や波形の凹凸を全部自分で作らず、codecが音声化を引き受ける。

これは小型系のsource-filterと対比すると分かりやすい。

- codec latent: 学習済みcodecが決めた汎用の音声表現。柔らかく高品質だが、codec decoderが必要
- source-filter制御: F0、有声/無声、エネルギー、フィルタ係数など人間が意味を読める制御信号。小さく速いが、設計が音質を左右する

どちらも「生波形を直接全部生成しない」点では同じだが、中間表現の置き方が違う。

## rectified flowはnoiseを音声latentへ運ぶ

v5のdiffusion transformerはrectified flowで学習される。clean latentを`x0`、Gaussian noiseを`z`、flow timeを`t`とすると、資料中の式は次の形だ。

```text
x_t = (1 - t) * x0 + t * z
target velocity = z - x0
```

`t=1`はnoise側、`t=0`は音声側だ。学習時はnoiseと正解latentの間を直線補間し、その方向へ進む速度をネットワークへ教える。推論時はnoiseから始め、Euler法で40 steps程度かけて`t=0`側へ進む。

ここでdiffusionと聞くと画像生成を連想しやすいが、生成しているのは画像ではなく時間方向に並んだ音声latent列だ。target frameが自分自身と5条件を見るjoint attentionを通じて、読む内容、話者、文体、先行音声に沿った列へ変形される。

## joint attentionはtargetから条件を見る

Irodori v5では、target frameだけがqueryになり、keysとvaluesはtarget自身と5条件を連結した列から作られる。条件ごとにprojectionが分かれている。半分のheadではtargetとprefixにrotary positionが付き、時間位置が分かる。

この設計の意味は2つある。

1. 各frameが「今どのtextを読んでいるか」を条件列から引ける
2. speakerやstyleをframe全体へ一貫して効かせられる

小型TTSでは、ここをはるかに素直に処理する。duration predictorが音素を時間へ展開し、frameごとのprosodyやfilterを出す。大きい側は注意力で対応を学ぶが、小さい側は対応関係を構造へ埋め込む。

## duration predictorは大きい側にもある

時間長の問題はフルTTSでも消えない。Irodori v5には別途Duration Predictorがあり、text tokenごとのframe数を予測して合計する。学習はflow modelの後に行い、推論時は予測frame数に`duration_scale`を掛け、許可範囲へclampする。

面白いのはtagの扱いだ。

- scoped tags: タグ自身は時間を持たず、内側のtokenのdurationを倍率で変える
- free-form bracket tags: 複数tokenの説明を1イベントとしてまとめ、1つのframe数を予測する

つまり`<slow>...</slow>`のような範囲指定は「読む内容」であると同時に「時間の伸ばし方」への制御でもある。フルTTSでもdurationは単なる副産物ではなく、専用の予測器と記法を持っている。

## guidanceとMeanFlowは品質と速度の調整弁

classifier-free guidanceでは、text、speaker、voice caption、style caption、tagsごとに独立したscaleと適用時間帯を持つ。条件ありの予測と条件なしの予測を比べ、条件へ従う方向へ強める仕組みだ。たとえばspeakerを強めると参照音声らしさが増し、textを強めると台詞への忠実さが増す方向へ調整できる。

MeanFlowはflow timeの区間の平均速度を学ばせ、通常何十回も必要なstepを少ない回数へ圧縮する。既定では4 stepsだ。蒸留ではteacher RF modelがclassifier-free guidance付きで区間を積分し、studentはその変位を真似る。guidanceは教師の作る目標へ含まれるので、できたMeanFlow checkpointはguidanceなしでsampleする。

ここでも「大きい側の工夫を小さく使う」という構図が見える。ただし小型TTSの章で言う小型化と違い、MeanFlowが削るのは主に推論step数であり、重みのサイズではない。

## 推論runtimeもTTSの一部

Irodori v5の推論はplan、prepare、generate、finishに分かれる。

1. plan: requestとcheckpointの既定値を確定する
2. prepare: textとcaptionを正規化・token化し、参照音声やprefixをencodeし、target lengthを決める
3. generate: samplerをbatchで回す
4. finish: codec decodeし、末尾をtrimし、SilentCipher watermarkを埋め込む

長文はtoken limitやframe limitを超えると分割され、300msのpauseで接続される。continuationでは先行音声の最後1秒も一緒にdecodeして継ぎ目を滑らかにし、返却時にはその1秒を削る。

つまりフルTTSの実用性は、中心の生成モデルだけでなく、長文分割、音声接続、watermark、条件dropout、guidance cacheなどのruntime設計で成り立っている。小型TTSを比較するときも、モデルファイルだけでなく実行系を見る必要があるのはこのためだ。

## 学習データ側にも大きな構造がある

フルTTSの構造は推論時の部品だけではない。学習データの加工と注釈も性能の一部だ。[Irodori-TTS v5 Technical Report](https://arxiv.org/html/2612.20156)では、本体の学習データは処理・フィルタ後で日本語音声約96,000時間、英語音声約27,000時間のinternal collectionとされる。clip化、音楽や歌声が重なる区間の除去、背景音除去、話者分離、caption/tagの自動注釈を経て使われる。

ただし出所は公開されていない。データセット名、収集元、話者同意、原音声のlicenseは2026-12-28時点の公開情報では確認できない。この点は小型TTSにも波及する。Irodoriの合成音声を教師に使う側は、直接見ているのが合成音声でも、その上游に出所不明の内部collectionを持つ。詳細は[06章](#06-irodorimd)で扱う。

## フルTTSと小型明示制御TTSの対比

| 観点 | Irodori v5のようなフルTTS | tiny-voca/chibi系の小型TTS |
|---|---|---|
| 入力 | 自然文、tag、caption、参照音声、prefix | 音素列や発音カナが中心 |
| 読み・アクセント | 大きなtext encoderが暗黙に処理することが多い | chibi-yomiや辞書が明示的に音素へ変換 |
| 時間長 | duration predictorが全体frame数を決める | 音素ごとのdurationを時間軸へ展開 |
| 中間表現 | DACVAE latent | F0、有声性、エネルギー、filter係数 |
| 波形化 | neural codec decoder | source-filterやDDSP的な信号処理 |
| 条件制御 | speaker、voice、style、prefix、tags | 固定話者や少数制御が中心 |
| 生成計算 | iterative samplingが必要なことが多い | 1パスまたは軽量な局所計算が中心 |
| サイズ | 10億params級 + codec | 数MBから1KB未満まで |

この表は優劣ではない。フルTTSは表現力と条件制御を持ち、小型TTSは決まった仕事を小さく速く回す。用途が違う。

## 小型化は何を削るのか

後続の章で出てくる小型化は、このフルTTSの構造を縮小コピーすることではない。むしろ役割を選び直す。

- 話者やstyle captionを捨て、固定話者へ絞る
- 大きなtext encoderを捨て、読みとアクセントを別モデルや辞書へ分ける
- codec latent diffusionを捨て、source-filter制御へ蒸留する
- durationや内部制御値を教師から直接学ぶ
- 量子化、重み共有、entropy codingで配布bitを削る
- 実行系をWASMや整数演算へ合わせる

たとえば[chibi-tts](https://github.com/simulacra-inc/chibi-tts)はIrodori-TTS v4.1-Smallの合成音声を教師に使うが、Irodoriの5条件生成器をそのまま小さくしたわけではない。日本語の読みを[chibi-yomi](https://github.com/simulacra-inc/chibi-yomi)へ分け、音声は明示制御のsource-filter系へ作り直している。[Koyori-TTS-Nano](https://github.com/yossy79/Koyori-TTS-Nano)はマイコンへ載る形を優先し、[awa-tts](https://github.com/sizumita/awa-tts)は保存bitそのものを削る。

## この章の結論

フルTTSの構造を一言で言うと、「複数条件をencodeし、時間長を決め、条件付き生成器で音声に近い中間表現を作り、decoderで波形へ戻すシステム」だ。Irodori v5では、中間表現がcodec latent、生成器がrectified flow diffusion transformer、decoderがneural codecになる。

小型TTSは、このどれかを固定し、どれかを教師から蒸留し、どれかを信号処理や辞書へ置き換える。次の[01章](#01-pipelinemd)では、その小型側の最小の見取り図としてtiny-vocaを読む。
