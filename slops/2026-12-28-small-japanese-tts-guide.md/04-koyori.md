# 04. Koyori NanoとPico――組込みへ降りると問題設定が変わる

## Koyori系はchibi直系ではなく独立した組込み路線

[Koyori-TTS-Nano](https://github.com/yossy79/Koyori-TTS-Nano)と[Koyori-TTS-Pico](https://github.com/yossy79/Koyori-TTS-Pico)は、chibiやmameと似た部品を使いながらも、目指す場所が違う。ブラウザや普通のPCだけでなく、ESP32系マイコンのようなRAMもFPUも乏しい環境へTTSを降ろすことを考えている。

この系統で特に大事なのは、小ささが「モデル圧縮」だけでは説明できないことだ。Koyori Picoの996バイトは、入力を発音カナ列とアクセント記号に限定することで、自然文の読み推定を問題の外へ出している。

## NanoはIrodori由来の合成話者を内側へ蒸留する

固定commitの[Koyori Nano MODEL_CARD](https://github.com/yossy79/Koyori-TTS-Nano/blob/5c923f01cc77edd9ccd8f4e3f8e8b6beb5d91c88/speakers/koyori/MODEL_CARD.md)によると、話者`koyori`はIrodori-TTSによって設計された合成話者で、録音人声ではない。モデルA34は122,599 parameters、34,000 updatesで学習され、教師はLarge Cとされる。主要な行列はrow-wise INT8でC++ headerへ埋め込まれる。

学習データはROHAN 3,930文とTatoeba 14,000文。蒸留対象は最終音声だけでなく、phoneme duration、中間表現、acoustic control valuesまで含む。1回の合成で最大64 phonemes、silenceを含む、という制限がある。

ここで「内側へ蒸留する」という言い方をしたい。通常の音声蒸留なら、教師が出した波形やmel spectrogramに近づければよい。しかしKoyori Nanoでは、durationや中間表現や制御値まで合わせる。小型モデルは音声の表面だけでなく、教師がどう時間と音色を制御したかを学ぶ。

## Nanoの実行パイプライン

[Koyori Nano TECHNICAL](https://github.com/yossy79/Koyori-TTS-Nano/blob/5c923f01cc77edd9ccd8f4e3f8e8b6beb5d91c88/TECHNICAL.md)では、ブラウザではreading estimatorが読みを作り、G2P Nanoがカナをphonemeと18次元featureへ変え、A34がduration、pitch、timbreを出し、Pulse DDSPが128 samples単位で24kHz音声を生成する。

組込み側ではさらに制約が見える。Atom S3RのESP32-S3、240MHz、PSRAMなしという環境で2.583倍速、最初の128 samplesまで平均73.7ms。ESP32-C3ではFPUがないため整数経路を使い、2.12倍速、最初の128 samplesまで90.1msとされる。

ここでいう「倍速」はreal-time ratioの読み方に注意が必要だが、少なくともリアルタイムより速く生成できる報告である。重要なのは、ブラウザで動くこととマイコンで動くことが別問題であり、FPUの有無が実装を左右することだ。

Arduino環境では漢字をそのまま読めず、事前に読みをカナへ変換しておく必要がある。つまりNanoの段階でも、自然文の言語処理は完全には内蔵されていない。

## Picoは何を予測するモデルか

固定commitの[Koyori Pico MODEL_CARD](https://github.com/yossy79/Koyori-TTS-Pico/blob/d5342f7b6f7b8b6270d78ea66b54a871624495bd/speakers/koyori/MODEL_CARD.md)では、入力は発音カナとアクセント記号。出力はphoneme duration、pitch、periodic ratio、spectral envelopeである。768文を使い、Nano v2.0.3の内部制御値から学習する。

ネットワークはhidden 16 dimsで、同じresidual layerを4回使う。`F_Color`はdurationとpitchを固定し、timbreだけを調整する。612個のtarget valuesのうち、800 updates後に変わったのは77個の4bit valuesだったという。

この記述はかなり重要だ。Picoは「汎用の大きな音声モデルを小さくした」というより、「既に制御値の形が決まっている小さな問題へ、ほんの少しの重みで色を付けた」ように見える。996バイトという数字は、問題設定の狭さと重み共有と4bit表現が揃って初めて意味を持つ。

## KYR4の996バイトの内訳

PicoのKYR4形式は、次のように正確に分解できる。

| 部分 | サイズ |
|---|---:|
| magic `KYR4` | 4 bytes |
| half-precision scale 10個 | 20 bytes |
| 1,944個の4bit重み・bias | 972 bytes |
| 合計 | 996 bytes |

SHA-256は`b7c6545191264cb9dbb7c52cd2c662cd1d7acb95df672f7422971034411e37a0`とMODEL_CARDに記載されている。

固定の[docs/engine.mjs](https://github.com/yossy79/Koyori-TTS-Pico/blob/d5342f7b6f7b8b6270d78ea66b54a871624495bd/docs/engine.mjs)では、unpackの実装がほぼそのままサイズ表になっている。

```javascript
export function unpack(bytes) {
  if (bytes.length!==996 || String.fromCharCode(...bytes.slice(0,4))!=='KYR4')
    throw Error('996バイトのKYR4モデルを指定してください。');
  const data=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  let k=0;
  return [560,288,16,256,16,608,38,144,6,12].map((n,i)=>{
    const scale=half(data.getUint16(4+2*i,true)), w=zeros(n);
    for(let j=0;j<n;j++,k++) w[j]=(((bytes[24+(k>>1)]>>((k&1)*4))&15)-8)*scale;
    return w;
  });
}
```

4bit値をnibbleから取り出し、8を引いて符号付きにし、行列ごとのscaleを掛ける。重みは全部で1,944個なので972 bytes。つまり996バイトの大半は実際に重みで、headerやscaleはわずかだ。

## QRコードに入るという発想

PicoのREADMEでは、URL fragment `#P1.`に`pico.bin`全体を入れる方法が説明されている。5 bytesを8文字の大文字base36へ、最後のbyteを2文字へ変換し、合計1,594文字。QR alphanumeric modeで運べる。ブラウザ側は合成前にSHA-256を検査し、zipやgzipは使わない。

これは単なる話題作りではなく、モデルサイズが1KB未満になると「配布」そのものが変わることを示している。通常、音声モデルはダウンロードするファイルだ。しかし996バイトならURLに入る。URLに入るならQRコードに入る。ネットワークから落とすものではなく、印刷物や画面越しに手渡せる。

## Picoでも実行系は別に要る

996バイトは声の重みであって、実行系全部ではない。[docs/engine.mjs](https://github.com/yossy79/Koyori-TTS-Pico/blob/d5342f7b6f7b8b6270d78ea66b54a871624495bd/docs/engine.mjs)ではRATE 24000、HOP 128、FFT 512が使われ、network outputは38 values。durationはphonemeごと、frameはphaseに依存し、voiced/unvoiced spectral shapingをFFTとdeterministic noiseで行う。

つまり、モデルが小さくても、音声合成器、QRやURL decoder、UI、メモリ、音の再生系は別に存在する。Picoが削ったのは声と制御ネットワークの表現であって、TTSシステム全部ではない。

## NanoとPicoの違い

| 観点 | Koyori Nano | Koyori Pico |
|---|---|---|
| 主な目標 | ブラウザとESP32で実用的に動かす | 声モデルを1KB未満へ |
| 入力 | 読み推定やG2Pを含むことがある | 発音カナ + accent marks |
| 学習信号 | Irodori系話者、内部制御値 | Nano v2.0.3の内部制御値 |
| サイズの性質 | INT8行列、マイコン実装 | KYR4 996 bytes、4bit重み |
| 制限 | 最大64 phonemesなど | 自然文の読みは外 |
| 面白さ | FPUなし整数経路まで意識 | URL/QRで配布できる |

## 問題を小さくするという圧縮

Koyoriで最も大事な教訓は、圧縮には「問題を小さくする」という方法があることだ。

発音カナ列がすでに分かっているなら、漢字語彙や文脈読みをモデルへ入れる必要はない。durationやpitchが教師から強く制約されるなら、音色だけを少量の重みで修正できる。残った重みが4bitで表せるなら、1,944個でも1KB未満になる。

ただしこれは「自然文TTSが996バイトになった」という意味ではない。正確には「発音カナ列を指定話者の音声へ変換する音響部品が996バイトになった」である。この区別が分かると、次章の[awa-tts](https://github.com/sizumita/awa-tts)の754バイトも正しく読める。
