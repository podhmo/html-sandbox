# 01. まずパイプラインを掴む――tiny-vocaを最小の見取り図にする

## 音声合成は「文字を音に変える」一段階の処理ではない

TTSの説明ではよく「テキストを入れると音声が出る」とだけ言われる。[00章](#00-full-ttsmd)で見たフルTTSでは、大きな条件encoderとneural codecがこの中間のかなりを吸収していた。しかし小型TTSを読むには、むしろ中間を分けて見る必要がある。小さくする工夫の多くは、どこか一段階を削るか、別の場所へ移すか、確定的な規則へ置き換えるからだ。

このbundleでは、処理を次の5つに分ける。

1. 文字列解析: 漢字かな混じり文を読み、アクセントや音素列へ変える
2. 時間の決定: 各音素を何フレーム読むか、durationを決める
3. 韻律と音響の予測: F0、有声/無声、エネルギー、フィルタ係数を出す
4. 波形生成: 声帯源と雑音をフィルタに通してwaveformにする
5. 実行系: モデル形式、SIMD、WebAssembly、メモリ、ストリーミングを支える

ここでいうF0は基本周波数、つまり声の高さの時間変化だ。フレームは音声を短い窓に切った単位で、この系譜ではだいたい10ms前後、あるいは24kHzでhop 256または128 samplesとして扱われる。hopは窓を何サンプルずつ進めるかである。

## tiny-vocaは全部入りの小さな模型

[tiny-voca](https://github.com/n4ze3m/tiny-voca)は日本語専用ではないが、後続の日本語TTSを読む座標軸として便利だ。固定commitの[docs/model.md](https://github.com/n4ze3m/tiny-voca/blob/f55334983d4fbce523bb51b0bc01e190f3453b40/docs/model.md)には、推論時の流れがほぼ一本道で書かれている。

```text
Text
→ phonemes + stress
→ text encoder
→ duration predictor
→ repeat by duration
→ frame transformer A
→ pitch / voicing / energy
→ frame transformer B
→ filter parameters
→ pulse train + noise
→ source-filter synthesis
→ waveform
```

文字列から直接waveformを生成するのではなく、まず音素列へ落とし、durationで時間へ広げ、その後に音の高さやフィルタを予測している。これが重要だ。ネットワークは「この音素がどんな波形か」を全部記憶するのではなく、「どのくらい伸ばすか」「どの高さで読むか」「声帯っぽい周期成分とノイズをどう混ぜるか」「声道に相当するフィルタをどう動かすか」を予測する。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="10 -5.5 974 256.6" width="974" height="257" role="img" aria-label="文字列が音素列になり、durationで長さの違う時間ブロックへ展開され、F0曲線と有声性やフィルタ係数を経て、パルスとノイズのsource-filter合成で波形になる図">
<text x="24" y="22" font-size="13.5" fill="currentColor">文字列が時間軸へ広がり、制御信号を経て波形になる</text>
<rect x="24" y="48" width="118" height="48" rx="8" fill="none" stroke="currentColor" stroke-width="1.8"/>
<text x="83" y="64.525" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">文字列</text>
<text x="83" y="79.475" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">今日は…</text>
<path d="M153 72 L185 72" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M176 76.05 L185 72 L176 67.95 Z" fill="currentColor" stroke="currentColor" stroke-width="1.6"/>
<circle cx="196" cy="72" r="12" fill="currentColor" fill-opacity="0.05" stroke="#3B82C4" stroke-width="1.6"/>
<text x="196" y="72" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">k</text>
<circle cx="226" cy="72" r="12" fill="currentColor" fill-opacity="0.05" stroke="#3B82C4" stroke-width="1.6"/>
<text x="226" y="72" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">y</text>
<circle cx="256" cy="72" r="12" fill="currentColor" fill-opacity="0.05" stroke="#3B82C4" stroke-width="1.6"/>
<text x="256" y="72" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">o</text>
<circle cx="286" cy="72" r="12" fill="currentColor" fill-opacity="0.05" stroke="#3B82C4" stroke-width="1.6"/>
<text x="286" y="72" font-size="10.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">o</text>
<text x="246" y="108" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">音素列</text>
<path d="M311 72 L343 72" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M334 76.05 L343 72 L334 67.95 Z" fill="currentColor" stroke="currentColor" stroke-width="1.6"/>
<rect x="354" y="50" width="38" height="44" rx="3" fill="currentColor" fill-opacity="0.06" stroke="#3B82C4" stroke-width="1.5"/>
<text x="373" y="72" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">k</text>
<rect x="392" y="50" width="28" height="44" rx="3" fill="currentColor" fill-opacity="0.08499999999999999" stroke="#3B82C4" stroke-width="1.5"/>
<text x="406" y="72" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">y</text>
<rect x="420" y="50" width="74" height="44" rx="3" fill="currentColor" fill-opacity="0.11" stroke="#3B82C4" stroke-width="1.5"/>
<text x="457" y="72" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">o</text>
<rect x="494" y="50" width="92" height="44" rx="3" fill="currentColor" fill-opacity="0.135" stroke="#3B82C4" stroke-width="1.5"/>
<text x="540" y="72" font-size="11" text-anchor="middle" dominant-baseline="central" fill="currentColor">o</text>
<text x="470" y="108" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">durationで時間軸へ展開</text>
<text x="354" y="139" font-size="10.5" fill="currentColor" opacity="0.8">F0</text>
<polyline points="380,145 405,137 430,130 455,136 485,150 525,158 580,153" fill="none" stroke="#E69F00" stroke-width="2.2"/>
<text x="588" y="151" font-size="10" fill="currentColor" opacity="0.72">高さの変化</text>
<path d="M358 185 L358 169" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M374 185 L374 175" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M390 185 L390 175" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M406 185 L406 172" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M422 185 L422 175" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M438 185 L438 169" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M454 185 L454 172" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M470 185 L470 175" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M486 185 L486 175" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M502 185 L502 172" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M518 185 L518 169" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M534 185 L534 175" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M550 185 L550 172" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<path d="M566 185 L566 175" fill="none" stroke="#00A876" stroke-width="4" opacity="0.65"/>
<text x="470" y="205" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">有声性・エネルギー・フィルタ係数</text>
<path d="M613 72 L647 72" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M638 76.05 L647 72 L638 67.95 Z" fill="currentColor" stroke="currentColor" stroke-width="1.6"/>
<rect x="660" y="34" width="146" height="78" rx="8" fill="none" stroke="#CC79A7" stroke-width="1.8"/>
<text x="733" y="65.525" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">source-filter</text>
<text x="733" y="80.475" font-size="11.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">パルス + ノイズ</text>
<path d="M666 128 L690 128" fill="none" stroke="#E69F00" stroke-width="1.8"/>
<path d="M696 137 L696 119" fill="none" stroke="#E69F00" stroke-width="1.7"/>
<path d="M709 137 L709 119" fill="none" stroke="#E69F00" stroke-width="1.7"/>
<path d="M722 137 L722 119" fill="none" stroke="#E69F00" stroke-width="1.7"/>
<path d="M735 137 L735 119" fill="none" stroke="#E69F00" stroke-width="1.7"/>
<path d="M748 137 L748 119" fill="none" stroke="#E69F00" stroke-width="1.7"/>
<text x="714" y="153" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.7">声帯源</text>
<polyline points="666,174 676,168 686,181 696,165 706,184 716,170 726,180 736,166 746,178" fill="none" stroke="#00A876" stroke-width="1.5"/>
<text x="714" y="198" font-size="9.5" text-anchor="middle" fill="currentColor" opacity="0.7">雑音源</text>
<path d="M815 72 L843 72" fill="none" stroke="currentColor" stroke-width="1.6"/><path d="M834 76.05 L843 72 L834 67.95 Z" fill="currentColor" stroke="currentColor" stroke-width="1.6"/>
<polyline points="856,72 864,54 872,88 881,48 891,96 902,57 912,83 923,63 934,79 946,69 958,75 970,72" fill="none" stroke="#CC79A7" stroke-width="2.1"/>
<text x="914" y="108" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">24kHz waveform</text>
<text x="500" y="235" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.7">ネットワークは音を直接全部覚えるのではなく、時間・高さ・有声/ノイズ・フィルタを予測する</text>
</svg>
```

図の中央で`o`の箱が`k`や`y`より長いのは、durationが時間軸を不均等に伸ばすことを示している。韻律の自然さはここで大きく決まる。F0曲線は音楽の旋律に似ているが、それだけでは音声にならない。下にある有声性・エネルギー・フィルタ係数が、パルスとノイズをどのように加工するかを決める。

## source-filter合成とは何か

source-filter合成では、音声を「源」と「フィルタ」に分ける。

- 源: 有声では周期パルス列、無声ではノイズ、実際には両方の混合
- フィルタ: 声道や口の開き方に相当する周波数特性

母音`a`や`o`の違いは、源だけにあるのではない。ほぼ同じ周期的な源でも、通すフィルタの形が変われば音色が変わる。逆に`sh`や`s`のような摩擦音ではノイズ成分が重要になる。人間の発声を完全に物理シミュレーションしているわけではないが、「音響モデルが波形サンプルを1点ずつ予測する」のではなく、「制御しやすい音の部品を予測する」構造になっている。

この構造が小型化と相性がよい理由は2つある。

1. 出力が24kHzの生波形より低次元な制御信号で済む
2. 音の物理的な性質を計算式へ埋め込めるので、重みに覚えさせる量を減らせる

後で出る[chibi-tts](https://github.com/simulacra-inc/chibi-tts)、[mame-tts](https://github.com/shunmoridev/mame-tts)、[kome-tts](https://github.com/satoru-net/kome-tts)、[awa-tts](https://github.com/sizumita/awa-tts)は、いずれもこの思想の近くにいる。特に135次元の音響パラメータや、パルス列生成を浮動小数点以外でも回せるようにする工夫は、このパイプラインを前提にすると読みやすい。

## tiny-vocaの規模と学習データ

[tiny-vocaのdocs/model.md](https://github.com/n4ze3m/tiny-voca/blob/f55334983d4fbce523bb51b0bc01e190f3453b40/docs/model.md)では、推論用パラメータは4,537,291個、waveform headは25,862個とされる。hopは256 samplesで、24kHzなら約10.7msに相当する。学習音声は合成音声で、Qwen3-TTS VoiceDesignとQwen3-TTS 1.7B Baseから作られ、約17.6時間のtrain splitを使う。品質フィルタにはWhisper small.enによるWER 15%閾値、durationにはwav2vec2 forced alignmentを使う。

ここで注目したいのは、小さいモデルが最初から小さい教師だけで学習しているわけではないことだ。むしろ大きい音声合成系や認識系を使ってデータを作り、整形し、検査している。小型TTSは「大きいものを不要にする」というより、「大きいものが作った知識や音声を、小さい実行形へ移す」技術として現れる。

この構造は日本語版でも繰り返し出てくる。[chibi-tts](https://github.com/simulacra-inc/chibi-tts)はIrodori-TTS v4.1-Smallの合成音声を使い、[Koyori-TTS-Nano](https://github.com/yossy79/Koyori-TTS-Nano)はIrodori-TTSによって設計された合成話者を使う。つまり、教師のサイズと学生のサイズを混同してはいけない。

## durationだけでは話し方は決まらない

durationは各音素の長さを決めるが、自然な音声には音素境界の滑らかさ、息の継ぎ方、アクセント核、疑問文らしい上昇、英単語の読み、数詞の変化などが重なる。日本語では特に「読み」と「アクセント」が最初の関門だ。

たとえば「今日は晴れです」は文字のままでは音素にできない。`きょう`を`きょ`+`う`とするか、長音をどう扱うか、`は`を助詞として`wa`相当に読むか、といった処理が要る。さらに、アクセント型によってF0が変わる。

そのため、後続の日本語TTSは2つに分かれる。

- [chibi-yomi](https://github.com/simulacra-inc/chibi-yomi)のように、読みとアクセントをニューラルに推定する
- [kome-tts](https://github.com/satoru-net/kome-tts)のように、読みをOSの辞書機能へ外注する
- [mame-tts](https://github.com/shunmoridev/mame-tts)のように、小さいCNNと例外表へ圧縮する
- [Koyori-TTS-Pico](https://github.com/yossy79/Koyori-TTS-Pico)のように、入力を発音カナ列へ制限して自然文の読みを問題から外す

ここが「TTSの容量」という見出しを読むとき最大の罠になる。音響モデルが小さくても、自然文を扱うための言語知識が別に必要なら、実用サイズはその和になる。逆に発音列だけを入力にすれば音響モデルは極端に小さくできるが、自然文TTSとは問題設定が違う。

## ここまでの見取り図

この章で押さえたいのは次の4点だ。

1. TTSは文字解析、時間決定、韻律・音響予測、波形生成、実行系に分かれる
2. source-filter合成はネットワークに波形全部を覚えさせず、制御可能な部品を予測させる
3. 小型学生モデルは、大きい教師や大きい認識器が作ったデータで育つことが多い
4. 「小さい」は音響モデル、言語知識、実行系のどれを指しているかで意味が変わる

次は[chibi-tts](https://github.com/simulacra-inc/chibi-tts)を中心に、この骨格が日本語でどう実装されたかを見る。
