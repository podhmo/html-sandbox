# kome-speech

A small Web Speech API-like adapter for the standalone JavaScript/WebAssembly edition of
[kome-tts](https://github.com/satoru-net/kome-tts). This is an experiment under
`ts/experiments/`, not a maintained tool.

The adapter exposes the parts of the browser `speechSynthesis` shape that are useful for
simple read-aloud UI: `speak()`, `cancel()`, `pause()`, `resume()`, `getVoices()`,
`pending`, `speaking`, `paused`, and utterance `start` / `end` / `pause` / `resume` /
`error` events.

## Use in a browser

Serve this directory from HTTP and import it as an ES module. Creating speech still has to
be triggered by a user action because browsers apply their normal audio autoplay policy.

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
satoru-net/kome-tts at commit `244108d` (2026-12-27). That project is Apache-2.0; its
`LICENSE`, `NOTICE`, and the IPA dictionary license are kept in the vendor directory. The
adapter itself does not modify the vendored engine files.
