# 06. Irodori-TTS――小型TTSの外側にある資産工場

## 小型TTSの話になぜ10億パラメータ級が出るのか

ここまでの登場人物は数MBから1KB未満まで小さい。ところがその学習材料を辿ると、[Irodori-TTS](https://github.com/Aratako/Irodori-TTS)という大規模な音声合成系に行き着く。

これは矛盾ではない。小型TTSが得意なのは、決められた話者・決められた音素体系・限られた実行環境で速く安定して動くことだ。一方で、多様な声や表現を作り、合成データや教師信号を供給するには大きいモデルが便利だ。大きいモデルは実行係ではなく、資産を作る工場に近い。

固定commitの[Irodori architecture](https://github.com/Aratako/Irodori-TTS/blob/f3c7855777276a46fc8114034226fb2288b53424/docs/architecture.md)を読むと、v5はかなり明確に条件付き生成モデルとして設計されている。

## v5はwaveformではなくcodec latentを生成する

Irodori-TTS v5は、音声波形を直接生成するのではなく、DACVAE audio codecのcontinuous latentを生成する。latentは32 dimensions/frame、25 fps。最後に別のcodec decoderが音声へ戻す。

ここでlatentというのは、音声を低レートな連続ベクトル列へ圧縮した表現だ。v5の通常decoderは48kHz waveformへ戻すが、生成器が直接扱うのは1秒25フレームのlatent列だ。生成器は細かい位相や波形を全部自分で作らず、codec側が音声へ戻す役割を持つ。

この分割は、小型TTSのsource-filterとは違う。source-filterは音声の物理に近い制御信号を使い、Irodori v5はcodec latentという学習済み表現を使う。どちらも「生波形を直接全部生成しない」点では似ているが、抽象化の置き場が違う。

## rectified flowでnoiseから音声latentへ流す

v5のdiffusion transformerはrectified flowで学習される。rectified flowは、noiseとデータの間を直線的に補間し、その流れの速度をネットワークに学ばせる方法だ。資料中の式は次の形だ。

```text
x_t = (1 - t) * x0 + t * z
target velocity = z - x0
```

`x0`が音声latent、`z`がGaussian noise、`t`が時間だ。`t=1`ではnoise、`t=0`では音声に近い。推論ではnoiseからEuler法で流れを逆に辿り、既定では40 stepsでlatent列を作る。

細部を覚えなくても、要点は「大きいネットワークが、テキストや話者条件に沿ってnoiseを音声らしいlatentへ変形する」ことだ。

## 条件は5種類ある

v5の入力条件は次の5つだ。

1. text: 読む内容
2. speaker reference / inversion: 話者を指定する音声や埋込み
3. voice caption: 声の属性を自然言語で書いたもの
4. style caption: 話し方や感情などの指定
5. prefix: 直前の音声

joint attentionでは、target queryがtarget自身と5条件を連結した列へattendする。条件ごとにprojectionを分け、半分のheadではtarget/prefix時間軸にrotary positionを使う。

これは小型TTSと対照的だ。小型TTSは入力を音素列や発音カナへ狭め、制御量も少なくする。Irodoriは逆に、声、文体、前文脈、自然言語キャプションを同時に扱う。多様性や柔軟性は大きい側にあり、固定化と圧縮は小さい側にある。

## Smallでも10億パラメータ級

architecture文書に出るSmall configは、duration predictorを含めて1,186,935,331 parametersとされる。内訳の例は次の通りだ。

| 部品 | 概算 |
|---|---:|
| text backbone | 314.6M |
| caption backbone | 314.6M |
| speaker encoder | 60.5M |
| prefix encoder | 60.5M |
| diffusion blocks | 397.8M |
| duration predictor | 26.5M |

ここでいうSmallは、模型として小さいという意味ではない。Irodori内部のサイズ階層でSmallというだけだ。chibiやKoyoriの数MB以下とは4桁近く違う。

## 学習データはinternal collectionで、出所は公開されていない

大きさはパラメータ数だけではない。[Irodori-TTS v5 Technical Report](https://arxiv.org/html/2612.20156)によれば、本体のrectified flow transformerの学習データは、処理とフィルタ後の計測で日本語音声約96,000時間、英語音声約27,000時間のinternal collectionだ。1 clipは最大60秒だ。

公開されているのは加工パイプラインの形だ。

- 音声をclipへ分割する
- FireRedVAD系のaudio event detectionで、音楽や歌声が重なっている区間を除く
- 一部のデータではMel-Band RoFormerで背景音を除く
- diarizationで話者ラベルを付け、同じ話者の別clipをvoice cloningの参照に使う

この記述からは、長い生音声らしき材料を分割し、雑音や重なりを処理し、話者単位へ整理したことが分かる。ただし、それが公開動画、ライセンス許諾済みのcorpus、依頼録音、自作収録のどれなのかは書かれていない。したがって「YouTube由来」「Emilia由来」などとは断定できない。

注釈も自動化されている。fine-tuned Qwen3-Omniがclipとtranscriptを受け取り、Voice caption、Style caption、tag入りtranscriptを書き、音声とtranscriptの不一致、背景音、複数話者などの問題も報告する。その報告を使ってcollection全体をfilterした。captionはさらにQwen3.6-35B-A3Bとgemma-4-26B-A4B-itで日本語・英語の複数variantへ言い換えられた、と[model card](https://huggingface.co/Aratako/Irodori-TTS-v5-Small)にはある。一方、元のtranscriptを誰がどう作ったかは公開情報だけでは分からない。

学習の使い分けもある。rectified flowのstable phaseではcollection全体を見るが、decay phase以降は日本語約50,000時間、英語約1,000時間の高品質subsetを使う。Duration PredictorとMeanFlow蒸留もこのsubset側だ。さらにcodec側のDACVAE fine-tuningは別段階で、日本語音声約19,000時間、他言語音声約1,000時間、ごく少量の音楽・環境音を使う。このcodec用データと本体用123,000時間がどの程度重なるかも明示されていない。

ここで重要なのは、データセット名、話者同意、収集元、原音声のlicenseが公開されていないことだ。[issue #58](https://github.com/Aratako/Irodori-TTS/issues/58)では第三者がv4.1-Smallについてデータ構成、話者同意、生成音声のCC BY-SA利用可否を質問しているが、2026-12-28時点ではopenで、作者による出所の回答は見つからなかった。

同じ作者が関わる[T5Gemma-TTS](https://arxiv.org/html/2604.01760)はEmiliaとLibriHeavyを中心に学習したと明記されている。しかしIrodori v5の技術レポートはそう書いていない。混同してはいけない。公開情報上、Irodori v5は「provenanceが詳細に開示されていない内部音声コレクション」で学習されたモデルとして扱うのが正確だ。

なお、評価に使うJoyo Kanji Yomi Benchmark、JSUT、JVSは学習データに含めていないとmodel cardと技術レポートに明示されている。つまり公開情報で分かるのは「何が入っていないか」と「加工・注釈の方法」であって、「何から集めたか」ではない。

ここで注意したいのは、chibiが使ったのはv5ではなくv4.1-Smallだという点だ。v5の123,000時間という数字を、そのままv4.1の学習データ量とみなしてはいけない。[v4.1-Small model card](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small)も学習データの具体的なソース名を示さず、v4.1ではduration predictorだけが差し替えられている。したがってchibiへ入った教師音声についても、公開情報だけでは原音声データの出所まで辿れない。

これは小型TTSにも効いてくる。chibiやKoyoriがIrodori由来の合成音声や内部制御値を使う場合、直接の教師は合成音声でも、そのさらに上游にはこの内部collectionがある。MITという重みのlicense表示と、学習に使われた音声の同意や権利処理は別の問題なので、小型化しても来歴の不明さは消えない。

## duration predictorは別にある

v5にはduration predictorがある。tokenごとのframe数を予測し、合計が音声長になる。scoped tagsは自分自身は時間を持たず、囲んだtokenのdurationをscaleする。free-form bracket tagsは1イベントとして時間を持つ。

この設計は、tiny-vocaやchibiのdurationと似た役割を持つが、入力がよりリッチだ。タグやキャプションで話し方を制御できる。ただし最終的には「どの単位をどのくらい伸ばすか」という問題は残る。TTSの大小にかかわらず、時間設計は核心である。

## guidanceとMeanFlow

classifier-free guidanceでは、text、speaker、voice、style、tagsごとに独立したscaleとtime intervalを設定できる。guidanceは条件なし生成と条件あり生成の差を強め、条件への従順さを上げる手法だ。

MeanFlowは、区間の平均速度を学ばせる蒸留で、既定4 stepsでの生成を狙う。guidanceをtargetへ焼き込む。つまり通常は40 steps必要な流れを、少ないstepで近似する。

これも「大きい系から小さい系へ移す」一例だが、ここで小さくしているのはモデル重みではなく推論step数だ。小型TTSとの対比で見ると、圧縮対象には重み、bit、言語知識だけでなく計算回数もある。

## 推論パイプラインとwatermark

architecture文書では推論がplan、prepare、generate、finishに分かれる。finishではcodec decode、末尾trim、SilentCipher watermark埋込みを行う。

watermarkの存在は、合成音声が資産として出回ることを前提にしている。Irodoriが小型TTSの教師になる場合、声や学習データの来歴だけでなく、合成音声であることの追跡可能性も話題になる。小型化しても、音声の権利や来歴の問題は消えない。

## v4.1からv5への移行

v5はv4.1の重みから初期化できる。prefix encoderはspeaker encoderからcopyされ、caption pathはcopyやsplitで作られ、duration predictorは新規学習される。

ここで重要なのは、chibiとKoyoriが参照した版が違うことだ。

- [chibi-tts](https://github.com/simulacra-inc/chibi-tts): Irodori-TTS v4.1-Smallの合成音声を使用
- [Koyori-TTS-Nano](https://github.com/yossy79/Koyori-TTS-Nano): MODEL_CARDはIrodori-TTS由来の合成話者と教師Large Cを明示するが、v5とは明記しない

どちらも「Irodoriを使った」とだけ言うと、声の質や制御値の意味を混同する。少なくともchibi側はv4.1-Smallと明記されている。一方、Koyori側の公開MODEL_CARDは今回確認した範囲ではversion名を明記しないため、chibiと同じ教師版とも、v5系とも断定しない。

## Irodoriの役割を一言で言うと

Irodori-TTSは、このbundleの主役である小型TTSそのものではない。しかし、声を作り、合成データを作り、教師信号を作り、話者資産を作る外側の工場だ。

小型TTSの系譜を「小さくする競争」としてだけ読むと、なぜ最初から小さい声やデータが手に入るのかが見えなくなる。実際には、まず大きい系が柔らかく多様な声空間を作り、そこから目的に応じた一点を取り出し、durationや音色の制御を蒸留し、量子化と符号化で固めている。

次章では、この「外側の大きさ」と「内側の小ささ」を含めて、各プロジェクトのサイズ会計を揃えて比較する。
