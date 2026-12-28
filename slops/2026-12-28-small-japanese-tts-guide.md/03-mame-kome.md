# 03. mame-ttsとkome-tts――蒸留と外注の分岐

## 同じchibi系でも、削っている場所が違う

[mame-tts](https://github.com/shunmoridev/mame-tts)と[kome-tts](https://github.com/satoru-net/kome-tts)は、どちらも[chibi-tts](https://github.com/simulacra-inc/chibi-tts)の後に現れる小型TTSだ。ただし、小ささへのアプローチはかなり違う。

- mame-tts: chibi-ttsを蒸留し、looped CNNと4bit量子化で音響モデルを削り、日本語・英語G2Pと実行系まで含めた実用パッケージを小さくする
- kome-tts: 日本語読みをOSの辞書APIへ外注し、残ったアクセントと音響をweight sharing、量子化、xzで削る

つまりmameは「依存を持ち込んで全部入りを小さくする」方向、komeは「プラットフォームにある辞書を使って問題を減らす」方向だ。

## mame-ttsの634KBには何が入っているか

固定commitの[mame-tts README](https://github.com/shunmoridev/mame-tts/blob/f44c29d238e4d8ee122990a276c34e3d9fbbbfb8/README.md)では、日本語・英語の軽量TTSとして、G2P、音響モデル、vocoder/runtimeを含めて約634KBとされる。内訳は次の通りだ。

| 部品 | サイズ |
|---|---:|
| mame-yomi | 252,762 bytes |
| chibi-tts-looped-cnn | 201,735 bytes |
| english | 107,459 bytes |
| runtime | 約72KB |

「音響モデルが小さい」だけでなく、G2Pと実行系まで足した数字である点が重要だ。比較対象として[chibi-tts](https://github.com/simulacra-inc/chibi-tts)の3.1MBと[chibi-yomi](https://github.com/simulacra-inc/chibi-yomi)の6.8MBを足すと、言語・音響モデルだけで約9.9MBになる。mameはそれを1桁以上削り、さらにブラウザやNodeで依存なく動かすことを狙っている。

## 音響側は135次元とlooped CNN

mameの音響モデルはchibi-ttsの非公式派生で、durationと135次元の音響パラメータを蒸留する。固定commitの[student.py](https://github.com/shunmoridev/mame-tts/blob/f44c29d238e4d8ee122990a276c34e3d9fbbbfb8/training/chibi-tts-looped-cnn/student.py)には次の定数がある。

```text
NH,NN=98,36
OUT=1+NH+NN
# logF0, 有声側フィルタ(80+16)+音量2, 雑音側フィルタ32+音量4
```

つまり出力は、logF0 1次元、有声側フィルタと音量、雑音側フィルタと音量を合わせた135次元だ。波形そのものではなく、[01章](#01-pipelinemd)で見たsource-filter制御信号を予測している。

`Stack`ではdepthwise convolution、linear、ReLUを繰り返し使い、dilationは`dl=2**(l%3)`で周期的に変わる。量子化は`Q`というstraight-throughな関数で学習中から意識する。`Student`はembedding、encoder側の`Stack`、decoder側の`Stack`、duration head、output projectionからなる。

looped CNNの要点は「層数分だけ別々の重みを持たない」ことだ。同じ畳込みblockを反復して深い計算に見せかけ、重みの数を抑える。ここでの深さは表現力のための計算深さであり、保存される重みの種類は少ない。

## streamingもmameの本題

mame-ttsは単に小さいだけでなくstreamingを意識している。READMEではlookaheadとして音響側48 frames、約0.5秒、duration側18 phonemes、日本語G2Pは文単位と説明される。報告値ではTTFAが約80ms、長い日本語テキストで90〜100ms、leading silence trimを160msから60msにした場合の違い、無効時の約170ms、RTF約0.022〜0.025などが並ぶ。

TTFAはtime to first audio、最初の音声が出るまでの時間だ。RTFはreal-time factorで、音声1秒を合成するのに実時間何秒かかるかを表す。RTF 0.025なら理論上は約40倍速い。

ここで「小さい」「速い」「streamingできる」は別々の性質だが、mameは3つを同時に狙っている。重みを減らすためにループを使いつつ、未来の音素をどれだけ見るかを制限し、最初の音声を早く出す設計になっている。

## mame-yomiはchibi-yomiの単なる縮小版ではない

固定commitの[docs/DATA.md](https://github.com/shunmoridev/mame-tts/blob/f44c29d238e4d8ee122990a276c34e3d9fbbbfb8/docs/DATA.md)によると、mame-yomiはHaqumeiラベルを使い、青空文庫の1,614,720文と、出典を慎重に除外した約341,651文などで学習されている。音声用の録音データは使わず、chibi-tts-smallとKokoro-82Mによる英語音声14,000文、約11.7時間を使う。

mame-yomi本体は小さいCNNと11,459件のhash例外、日付・時刻などの規則で構成される。精度はREADMEの比較でreading 79.6、accent 81.2。chibi-yomi公開版のreading 83.5、accent 85.6より下がる。つまりmameは精度をそのまま保って圧縮したのではなく、小ささと精度のバランスを選んでいる。

## kome-ttsは読みをOSへ外注する

固定commitの[kome-tts README](https://github.com/satoru-net/kome-tts/blob/244108d8cb5993b39b908f722d8a200032b3c92a/README.md)で特徴的なのは、漢字の読みをニューラルモデルへ入れず、OSの日本語辞書機能に外注する方針だ。macOS/iOSではCFStringTokenizer、WindowsではJapanesePhoneticAnalyzerを使う。足りない部分は補正辞書と数字・助数詞ルールで修正する。

パイプラインの順序は明確だ。

1. OSから読みを取得する
2. 補正辞書で読みを修正する
3. アクセントを推定する
4. 音響モデルがdurationと135次元の音響特徴を出す
5. chibi系のsource-filter vocoderで波形にする

この設計が強いのは、漢字語彙や地名・人名に近い知識を、すでにOSが持っている辞書へ任せられる点だ。逆に弱いのは、プラットフォーム差がそのままTTSの振る舞いになる点だ。iPhoneとWindowsで読み精度が違うのは偶然ではなく、入力の供給元が違うからだ。

READMEの同一評価では、readingがiPhone 81.7、Windows 83.4、chibi-tts 83.1、mame 79.6。accentがiPhone 83.9、chibi 85.3、mame 80.8とされる。komeは万能ではないが、OS辞書と小さい補正の組合せで実用水準に近づこうとしている。

## komeの15.8KBはどこまで小さいのか

komeでは音響モデルが15.8KB、30.4KB、58.9KBの3系統ある。アクセントと補正辞書を含めた圧縮データ合計は140.5KB、155.1KB、183.7KBだが、プログラムは含まない。

小さくする手段は明確だ。

- weight sharing: アクセントは1 blockを6回、音響はencoder 4回、decoder 8回
- distillation: アクセントはchibi-yomi、音響はchibi-ttsから学ぶ
- quantization: アクセントは4bit、音響は3bitのQAT
- xz: LZMA2で保存形式を圧縮する

ここでの重要な区別は、「量子化後の生サイズ」と「xzでさらに圧縮したサイズ」だ。量子化は1重みあたりのbit数を減らし、xzはそのbit列に残った冗長性を辞書的に圧縮する。後の[awa-tts](https://github.com/sizumita/awa-tts)がarithmetic codingへ進むのは、この方向をさらに厳密化したものだ。

## standalone版は別の会計になる

komeにはstandaloneもある。固定の[standalone README](https://github.com/satoru-net/kome-tts/blob/244108d8cb5993b39b908f722d8a200032b3c92a/standalone/README.md)では、mame-yomi 213.1KBとvoice 15.8KBでデータ228.9KB。ただし`kome.wasm`が約468KB、reading codeが18.5KB、optionalな英単語が54.4KB追加になる。

つまり「OS辞書を使うkome」と「OSを使わず持ち運ぶkome」では、小ささの内訳が変わる。ブラウザではOSの読みAPIを使えないため、web版ではchibi-yomi 6.8MBが必要という注意もある。音響15.8KBだけを見て「ブラウザ全体が15.8KBで動く」と読むのは誤りだ。

## 速度の数値は環境と一緒に読む

kome READMEのM3 Max native medianでは、startup 9〜11ms、短文16〜19ms、長文71〜83msとされる。ただし比較対象はruntimeが異なる。komeはbatch sentence synthesisであり、mameのstreamingとは設計が違う。最初の音声が早いstreamingと、文全体をまとめて作るbatchでは、ユーザー体験の良し悪しも変わる。

## この分岐から見えること

mameとkomeは、「chibiより小さくする」という同じ目的を、真逆に近い方法で解いている。

| 観点 | mame-tts | kome-tts |
|---|---|---|
| 読み | mame-yomiを内蔵 | OS辞書へ外注し、補正 |
| 音響 | looped CNN、4bit | weight sharing、3bit、xz |
| 出力 | streaming重視 | batch sentence |
| 言語 | 日本語と英語 | 日本語中心 |
| 見出しサイズ | 全体約634KB | 音響15.8KB、データ合計140.5KBから |
| 主な罠 | 精度低下をどこまで許すか | OS差と実行系除外 |

どちらが小さいかは、何を数えるかで変わる。OS辞書をタダで使えるならkomeは非常に小さい。自己完結したパッケージとして見るならmameの634KBは驚くほど小さい。次章のKoyoriは、さらに「自然文TTS」という問題自体を狭めていく。
