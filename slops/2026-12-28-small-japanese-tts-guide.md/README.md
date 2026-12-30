---
title: 754バイトまで小さくなる声――小型日本語TTSの仕組みと系譜
description: フルTTSの構造を前提に、小型日本語TTSについてtiny-voca、chibi-tts、mame-tts、kome-tts、Koyori、awa-tts、Irodori-TTSの公開資料を読み合わせ、パイプライン、蒸留、量子化、辞書外注、entropy圧縮、サイズ計算の罠を自己完結的に解説するAI-written bundle。
audience: developers,niche
---

# 754バイトまで小さくなる声――小型日本語TTSの仕組みと系譜

> 執筆: Devin。出発点は[podhmo/html-sandbox issue #99 artifact 17](https://github.com/podhmo/html-sandbox/issues/99/artifacts/17)の「入門者におすすめの読み順」。そこで挙げられていた一次資料を2026-12-28時点で読み、ピン留めしたcommitへのリンクを添えて再構成した。図は`tools/svg-gen`で生成した。

「日本語TTSを小さくする」と一言で言っても、実際に小さくしているものはプロジェクトごとに違う。音響モデルの重みだけを削っているもの、読みやアクセントの知識を辞書やOSへ逃がしているもの、そもそも入力を自然文ではなく発音列に限定しているもの、さらには重みのbit列そのものをentropy符号で削っているものがある。

このbundleは、その違いを一つの地図に置く。入口の[00章](#00-full-ttsmd)では[Irodori-TTS](https://github.com/Aratako/Irodori-TTS) v5を例に、フルTTSがどんな条件encoder、duration predictor、diffusion transformer、codec decoderを持つのかを見る。そのうえで中心になるのは[tiny-voca](https://github.com/n4ze3m/tiny-voca)から[chibi-tts](https://github.com/simulacra-inc/chibi-tts)へ続く明示制御TTSの系譜だ。そこから[mame-tts](https://github.com/shunmoridev/mame-tts)と[kome-tts](https://github.com/satoru-net/kome-tts)が「小さい実用TTS」を別の方向へ押し進め、[Koyori-TTS-Nano](https://github.com/yossy79/Koyori-TTS-Nano)と[Koyori-TTS-Pico](https://github.com/yossy79/Koyori-TTS-Pico)は組込み向けに独立して極端に小さくし、[awa-tts](https://github.com/sizumita/awa-tts)はモデルサイズを情報量の問題として扱う。背景には、合成音声や話者を供給する大規模教師としてのIrodori-TTSがある。

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="12 -6 734 469.35" width="734" height="469" role="img" aria-label="tiny-vocaの実装、Irodori-TTSの合成音声、Haqumeiの読み正解がchibi-ttsに集まり、mame-tts、kome-tts、Koyori、awa-ttsへ分かれる依存関係図">
<text x="28" y="24" font-size="14" fill="currentColor">小型日本語TTSへ入る3つの流れ</text>
<rect x="28" y="70" width="150" height="58" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="103" y="91.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">tiny-voca</text>
<text x="103" y="106.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">明示制御TTS</text>
<rect x="28" y="190" width="150" height="66" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="103" y="215.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">Irodori-TTS</text>
<text x="103" y="230.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">大規模教師</text>
<rect x="28" y="320" width="150" height="66" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="103" y="345.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">Haqumei</text>
<text x="103" y="360.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">辞書・規則</text>
<rect x="290" y="130" width="170" height="72" rx="8" fill="none" stroke="currentColor" stroke-width="2.2"/>
<text x="375" y="157.875" font-size="12.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">chibi-tts</text>
<text x="375" y="174.125" font-size="12.5" text-anchor="middle" dominant-baseline="central" fill="currentColor">4.5M / 3.1MB</text>
<rect x="290" y="292" width="170" height="64" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="375" y="316.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">chibi-yomi</text>
<text x="375" y="331.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">読み・アクセント</text>
<rect x="560" y="42" width="170" height="58" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="645" y="63.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">mame-tts</text>
<text x="645" y="78.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">streaming CNN</text>
<rect x="560" y="136" width="170" height="58" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="645" y="157.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">kome-tts</text>
<text x="645" y="172.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">OS辞書へ外注</text>
<rect x="560" y="232" width="170" height="70" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="645" y="259.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">Koyori Nano</text>
<text x="645" y="274.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">→ Pico 996B</text>
<rect x="560" y="344" width="170" height="58" rx="8" fill="none" stroke="currentColor" stroke-width="2"/>
<text x="645" y="365.2" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">awa-tts</text>
<text x="645" y="380.8" font-size="12" text-anchor="middle" dominant-baseline="central" fill="currentColor">entropy圧縮</text>
<path d="M181 99 L290 99 L290 163" fill="none" stroke="#3B82C4" stroke-width="2"/><path d="M285.95 154 L290 163 L294.05 154 Z" fill="#3B82C4" stroke="#3B82C4" stroke-width="2"/>
<text x="267.5" y="121" font-size="12" text-anchor="middle" fill="currentColor">実装</text>
<path d="M181 223 L290 223 L290 169" fill="none" stroke="#E69F00" stroke-width="2"/><path d="M294.05 178 L290 169 L285.95 178 Z" fill="#E69F00" stroke="#E69F00" stroke-width="2"/>
<text x="262.5" y="245" font-size="12" text-anchor="middle" fill="currentColor">合成音声 v4.1</text>
<path d="M181 353 L290 353 L290 327" fill="none" stroke="#00A876" stroke-width="2"/><path d="M294.05 336 L290 327 L285.95 336 Z" fill="#00A876" stroke="#00A876" stroke-width="2"/>
<text x="248.5" y="375" font-size="12" text-anchor="middle" fill="currentColor">読み正解</text>
<path d="M375 289 L375 205" fill="none" stroke="#00A876" stroke-width="2"/><path d="M379.05 214 L375 205 L370.95 214 Z" fill="#00A876" stroke="#00A876" stroke-width="2"/>
<text x="427" y="251.8" font-size="12" text-anchor="middle" fill="currentColor">実行時の音素列</text>
<path d="M463 158 L510 158 L510 71 L553 71" fill="none" stroke="#E69F00" stroke-width="1.8"/><path d="M544 75.05 L553 71 L544 66.95 Z" fill="#E69F00" stroke="#E69F00" stroke-width="1.8"/>
<text x="505" y="112" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.78">蒸留</text>
<path d="M463 166 L553 166" fill="none" stroke="#E69F00" stroke-width="1.8"/><path d="M544 170.05 L553 166 L544 161.95 Z" fill="#E69F00" stroke="#E69F00" stroke-width="1.8"/>
<text x="508" y="150" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.78">蒸留</text>
<path d="M645 103 L645 133" fill="none" stroke="#3B82C4" stroke-width="1.8"/><path d="M640.95 124 L645 133 L649.05 124 Z" fill="#3B82C4" stroke="#3B82C4" stroke-width="1.8"/>
<text x="623" y="122.8" font-size="12" text-anchor="middle" fill="currentColor">構造</text>
<path d="M181 246 L235 246 L235 410 L520 410 L520 270 L553 270" fill="none" stroke="#E69F00" stroke-width="1.8" opacity="0.85"/><path d="M544 274.05 L553 270 L544 265.95 Z" fill="#E69F00" stroke="#E69F00" stroke-width="1.8" opacity="0.85"/>
<text x="374" y="423" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.78">Irodori由来の合成話者・学習信号</text>
<path d="M463 184 L525 184 L525 373 L553 373" fill="none" stroke="#CC79A7" stroke-width="1.5" stroke-dasharray="5 4" opacity="0.75"/><path d="M544 377.05 L553 373 L544 368.95 Z" fill="#CC79A7" stroke="#CC79A7" stroke-width="1.5" stroke-dasharray="5 4" opacity="0.75"/>
<text x="516" y="292" font-size="10.5" text-anchor="middle" fill="currentColor" opacity="0.75">音素仕様・着想</text>
<path d="M34 440 L64 440" fill="none" stroke="#3B82C4" stroke-width="2"/>
<text x="72" y="440" font-size="10.5" dominant-baseline="central" fill="currentColor">実装・構造</text>
<path d="M154 440 L184 440" fill="none" stroke="#E69F00" stroke-width="2"/>
<text x="192" y="440" font-size="10.5" dominant-baseline="central" fill="currentColor">声・学習信号</text>
<path d="M294 440 L324 440" fill="none" stroke="#00A876" stroke-width="2"/>
<text x="332" y="440" font-size="10.5" dominant-baseline="central" fill="currentColor">言語ラベル</text>
<path d="M424 440 L454 440" fill="none" stroke="#CC79A7" stroke-width="1.5" stroke-dasharray="5 4"/>
<text x="462" y="440" font-size="10.5" dominant-baseline="central" fill="currentColor">仕様参照</text>
</svg>
```

この図で大事なのは、矢印が全部同じ意味ではないことだ。青い実線は実装や構造の参照、オレンジは声・学習信号の流れ、緑は言語ラベルの流れ、紫の破線は仕様や着想の参照を表す。つまり「chibi-ttsから派生した」と言っても、コードを継承したのか、教師音声を使ったのか、読み正解を使ったのか、音素仕様だけを参考にしたのかは分けて読む必要がある。

## 読み順

1. [フルTTSの構造](#00-full-ttsmd) — Irodori v5を例に、大きいTTSが持つ条件encoder、duration、diffusion、codec decoderを見る
2. [パイプラインの基礎](#01-pipelinemd) — 文字列が音素列になり、時間へ広がり、波形になるまでをtiny-vocaで掴む
3. [chibi系の中心](#02-chibimd) — Haqumei、chibi-yomi、chibi-tts、chibi-runtimeが分業する形を見る
4. [mameとkome](#03-mame-komemd) — 蒸留、looped CNN、OS辞書への外注で634KBや15.8KBが何を意味するかを見る
5. [Koyori NanoとPico](#04-koyorimd) — マイコン向けTTSと996バイトKYR4が何を削ったのかを追う
6. [awa-tts](#05-awamd) — 754バイトを「重みの情報量を絞る問題」として読む
7. [Irodori-TTS](#06-irodorimd) — 小型TTSの外側にある大規模な教師・資産工場を理解する
8. [比較とサイズ会計](#07-comparisonmd) — バイト数の中身を音響モデル、言語知識、実行系に分けて比較する
9. [原典ノート](#08-source-notesmd) — 各一次資料を何まで確認したか、未確定な点を残す

最初に全体だけ知りたいなら[比較とサイズ会計](#07-comparisonmd)へ進んでもよい。ただし「何を削ったのか」を追うなら、まず[フルTTSの構造](#00-full-ttsmd)で大きい側を見て、[パイプラインの基礎](#01-pipelinemd)へ進む順が分かりやすい。

## 先に結論

小ささは一つの技術ではなく、少なくとも6つの手段の組合せだった。

| 手段 | 代表的な例 | 何を小さくするか |
|---|---|---|
| 問題設定を狭める | Koyori Pico、awa-tts | 入力を発音カナや制限された音素列にする |
| 大きい教師から蒸留する | mame-tts、kome-tts、Koyori | 学生モデルのパラメータ数 |
| 重みを共有・反復する | mame-tts、kome-tts、awa-tts | 同じ畳込みやTransformer blockの重複 |
| 量子化する | ほぼ全部 | 1重みあたりのbit数 |
| 辞書や規則を外へ出す | kome-tts、awa-tts、mame-tts | モデルに持たせる言語知識 |
| entropy符号化する | awa-tts、kome-tts | 量子化後のbit列そのもの |

もう一つの結論は、バイト数の見出しだけでは比較できないことだ。たとえば[kome-tts](https://github.com/satoru-net/kome-tts)の15.8KBは音響モデルで、読みはOSの日本語解析APIに依存する。[Koyori-TTS-Pico](https://github.com/yossy79/Koyori-TTS-Pico)の996バイトは発音カナ列から音声を作る音響モデルで、漢字かな混じり文の読みは別問題になる。[awa-tts](https://github.com/sizumita/awa-tts)の754バイトはvoice modelで、自然文の読みには別途G2Pと実行エンジンが必要だ。

したがってこのbundleでは「合計いくらか」ではなく、「音響モデル、言語知識、実行系のどこにバイトが住んでいるか」を繰り返し見る。これが分かると、小さいTTSの記事が魔法ではなく、責任の移動と情報量の削減として読めるようになる。

出典は各章に直接リンクし、[原典ノート](#08-source-notesmd)ではcommit単位の固定リンクと評価上の注意をまとめる。
