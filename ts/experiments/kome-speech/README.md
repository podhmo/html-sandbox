# kome-speech

A small Web Speech API-like adapter for the standalone JavaScript/WebAssembly edition of
[kome-tts](https://github.com/satoru-net/kome-tts). This is an experiment under
`ts/experiments/`, not a maintained tool.

The adapter exposes the parts of the browser `speechSynthesis` shape that are useful for
simple read-aloud UI: `speak()`, `cancel()`, `pause()`, `resume()`, `getVoices()`,
`pending`, `speaking`, `paused`, and utterance `start` / `end` / `pause` / `resume` /
`error` events.

## Use in a browser

Serve this directory from HTTP and open `examples/browser.html` for a small runner that can
switch between kome-tts and mame-tts. For example, from the repository root:

```sh
python3 -m http.server 8000
```

Then open `/ts/experiments/kome-speech/examples/browser.html` on that server. Creating speech
still has to be triggered by a user action because browsers apply their normal audio autoplay
policy. The page calls `BrowserAudioPlayer.unlock()` from its click handler for this reason.

The adapter can also be imported as an ES module:

```js
import {
  KomeSpeechSynthesisUtterance,
  loadKomeSpeechSynthesis,
} from "./ts/experiments/kome-speech/index.js";

const synthesis = await loadKomeSpeechSynthesis();

button.addEventListener("click", () => {
  const utterance = new KomeSpeechSynthesisUtterance("こんにちは。今日はいい天気ですね。");
  utterance.rate = 1;
  utterance.volume = 1;
  synthesis.speak(utterance);
});
```

`KomeSpeechSynthesisUtterance` has the familiar `text`, `lang`, `voice`, `volume`, `rate`,
and `pitch` properties. `rate` maps to kome-tts's synthesis speed and is clamped to the
engine's supported range of 0.25 through 4. `pitch` is accepted for API shape compatibility
but is not used because this kome-tts interface does not expose a pitch option. `lang` and
`voice` are metadata only; the bundled engine has one Japanese voice (`mio`).

As an extension, `utterance.reading` can carry an explicit kome-tts reading string. This is
useful for correcting names and unusual kanji readings.

## mame-tts

`loadMameSpeechSynthesis()` exposes the vendored mame-tts engine through the same Web Speech
API-like adapter. It has four voices: `yamato`, `mio`, `heart`, and `michael`.

```js
import {
  KomeSpeechSynthesisUtterance,
  loadMameSpeechSynthesis,
} from "./ts/experiments/kome-speech/index.js";

const synthesis = await loadMameSpeechSynthesis();
const utterance = new KomeSpeechSynthesisUtterance("こんにちは。今日はいい天気ですね。");
utterance.voice = synthesis.getVoices().find(voice => voice.voiceURI === "mame-tts:mio");
synthesis.speak(utterance);
```

The underlying speaker is exported as `loadMameTTS`, and its WAV encoder as `encodeMameWav`.

## Use in Node.js

Node has no `AudioContext`, so the default player is a `SilentPlayer`: it preserves queue,
event, pause, resume, and cancel timing without producing sound. Use the engine directly
when a WAV file is wanted.

```sh
node examples/node-wav.js "こんにちは。" out.wav
```

```js
import { encodeWav, loadKomeTTS } from "./index.js";

const engine = await loadKomeTTS();
const pcm = engine.speak("こんにちは。");
const bytes = encodeWav(pcm);
```

A custom player can implement this interface:

```js
{
  play(pcm, { sampleRate, volume }) => ({
    done,      // Promise resolved when playback ends or is cancelled
    cancelled, // boolean
    pause(),
    resume(),
    cancel(),
  })
}
```

## Test

```sh
npm test
```

## Vendored engine

`vendor/kome-tts/` contains the standalone kome-tts runtime and data copied from
satoru-net/kome-tts at commit `244108d` (2026-12-27). `vendor/mame-tts/` contains the
runtime and models copied from shunmoridev/mame-tts at commit `f44c29d` (2026-12-27). Both
projects are Apache-2.0; their license and notice files are kept in the vendor directories.
The adapter itself does not modify the vendored engine files.
