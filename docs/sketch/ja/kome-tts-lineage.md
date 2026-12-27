# 調査レポート: chibi-tts / mame-tts / kome-tts の系譜とブラウザAPI風アダプター

2026-12-27 時点の公開情報を調べた。主な対象は [chibi-tts](https://github.com/simulacra-inc/chibi-tts)、[mame-tts](https://github.com/shunmoridev/mame-tts)、[kome-tts](https://github.com/satoru-net/kome-tts) で、参照元・教師モデル・類似派生も含めた。数値は各プロジェクトの README・NOTICE に書かれた値で、ここでは再計測していない。実際に手元で確かめたのは、kome-tts の辞書内蔵版が Node.js で音声を生成できることと、このリポジトリに作ったアダプターの動作だけ。

## 結論

- **kome-tts は chibi-tts の非公式派生で、音響モデルの構造は mame-tts 由来。** 声の教師は chibi-tts、アクセント推定の教師は chibi-yomi、辞書内蔵版の読み推定は mame-tts の mame-yomi をそのまま使う。
- **mame-tts も chibi-tts の非公式派生。** 音響モデルは chibi-tts を教師に知識蒸留した独自モデルで、chibi-tts の重みそのものは含まない。日本語 G2P の mame-yomi は chibi-yomi の圧縮モデルではなく、Haqumei を正解側に使って学習されている。
- **chibi-tts の直接の土台は tiny-voca、Irodori-TTS、Haqumei。** tiny-voca からコードとソースフィルタ方式の波形生成の系譜、Irodori-TTS v4.1-Small から教師音声、Haqumei から学習文の読みとアクセントを受けている。
- **kome-tts 本体は OS の読み取得機能を使う設計で、ブラウザ単体向けではない。** ただし `standalone/` の辞書内蔵版は mame-yomi を内蔵し、JavaScript + WebAssembly だけでブラウザと Node.js で動く。ブラウザで使いたい場合はこちらが足場になる。
- **今回 `tools/kome-speech/` に Web Speech API 風のアダプターを作った。** `speechSynthesis.speak(new SpeechSynthesisUtterance(text))` に近い形で、`speak` / `cancel` / `pause` / `resume` / `getVoices` と utterance の `start` / `end` イベントを使える。

## 系譜

矢印は「参照・利用・学習の向き」で、左が元、右が派生または利用側。

```text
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
```

## 各プロジェクトの位置づけ

| プロジェクト | 役割 | kome-tts から見た関係 | ライセンス |
| --- | --- | --- | --- |
| [tiny-voca](https://github.com/n4ze3m/tiny-voca) | 4.5M パラメータの英語 TTS。CPU/ブラウザで動く | chibi-tts のコードの出発点。波形生成方式が chibi-tts 経由で伝わる | Apache-2.0 |
| [Irodori-TTS v4.1-Small](https://huggingface.co/Aratako/Irodori-TTS-v4.1-Small) | 大規模な日本語 TTS。声質指定・音声クローニングなど | chibi-tts の教師音声の元。kome-tts の間接的な音声の祖 | MIT |
| [Haqumei](https://github.com/o24s/haqumei) | 日本語 G2P。読み・アクセント・境界など | chibi-yomi と chibi-tts 学習データの正解側。mame-yomi も正解付けに利用 | Apache-2.0（辞書は別条件あり） |
| [chibi-yomi](https://github.com/simulacra-inc/chibi-yomi) | 日本語テキストの読みとアクセント推定 | kome-tts のアクセント推定モデルの教師。ブラウザ版 kome-tts では G2P としても使われる | Apache-2.0 |
| [chibi-tts](https://github.com/simulacra-inc/chibi-tts) | 4.5M パラメータの日本語 TTS。24kHz、yamato/mio | kome-tts の直接の教師。音を作る方式の元 | Apache-2.0 |
| [chibi-runtime](https://github.com/simulacra-inc/chibi-runtime) | chibi 系モデルをブラウザで動かす Rust/WASM ランタイム | kome-tts がテキスト処理や chibi-yomi 推論を参照 | Apache-2.0 |
| [mame-tts](https://github.com/shunmoridev/mame-tts) | 日本語・英語対応、全体で約634KBのブラウザ/Node.js TTS | kome-tts の音響モデル構造の元。standalone では mame-yomi と実行コードを利用 | Apache-2.0 |
| [kome-tts](https://github.com/satoru-net/kome-tts) | 日本語専用。音響モデル 15.8KB から。OS 辞書利用 | 今回の中心。chibi-tts ベースの非公式派生 | Apache-2.0 |
| [kome-tts-esp32](https://github.com/kyoro/kome-tts-esp32) | kome-tts の ESP32-S3/P4 向け非公式 C++ 移植 | kome-tts の派生。最小構成はフラッシュ52KB/RAM59KBとされる | Apache-2.0 |

mame-tts の README には、Kizuna Intelligence の「MameTTS」とは別プロジェクトだと明記されている。名前だけで同一系統と判断しない方がよい。

## 参照関係の詳細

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

場所: `tools/kome-speech/`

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
$ cd tools/kome-speech
$ npm test
✔ tests 11
✔ pass 11
✔ fail 0
```

統合テストでは vendored kome-tts を読み込み、`こんにちは。` から 24kHz の `Float32Array` を生成し、WAV ヘッダを確認した。

WAV 出力例も実行した。

```console
$ node examples/node-wav.js 'こんにちは。米の読み上げです。' /tmp/kome-speech-example.wav
/tmp/kome-speech-example.wav: 3.10 s
```

ブラウザでも確認した。リポジトリを `python3 -m http.server` で配信し、Chrome から `/tools/kome-speech/index.js` を dynamic import して `こんにちは。` を再生した。`start` と `end` が順に発火し、終了後は `speaking=false`、`pending=false`、`paused=false`、`AudioContext.state=running`、`getVoices()` は `kome-tts:mio` だった。

## 判断メモ

- chibi-tts は精度とブラウザ実績があるが、モデルと読みを合わせると MB 級。mame-tts は約 634KB で単体動作し、ストリーミングもある。kome-tts standalone は音響モデルだけなら 15.8KB と非常に小さいが、WASM ランタイム約460KBと mame-yomi 約213KBを含めると配布物全体では mame-tts より小さいとは限らない。合成はストリーミングではなく文単位/全体合成になる。
- kome-tts 本体の「OS 辞書を使う」設計は小ささと精度の両立を狙ったもので、ブラウザ向けの standalone 版はその代替として mame-yomi を持つ。したがって「kome-tts はブラウザで動かない」と「kome-tts standalone はブラウザで動く」は矛盾しない。
- アダプターは kome-tts の合成 API を置き換えるものではなく、再生制御だけを Web Speech API 風に揃える薄い層にした。読み修正は標準 API にないので `reading` 拡張として残した。

## 参照したコミット

調査時に手元で読んだコミットは次の通り。

| リポジトリ | コミット | 日時 |
| --- | --- | --- |
| satoru-net/kome-tts | `244108d` | 2026-12-27T20:17:48+09:00 |
| shunmoridev/mame-tts | `f44c29d` | 2026-12-27T08:24:56+09:00 |
| simulacra-inc/chibi-tts | `3434ee5` | 2026-12-23T03:04:27+09:00 |
