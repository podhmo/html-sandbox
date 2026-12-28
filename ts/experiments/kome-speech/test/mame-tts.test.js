import test from "node:test";
import assert from "node:assert/strict";
import {
  createMameSpeechSynthesis,
  encodeMameWav,
  KomeSpeechSynthesisUtterance,
  loadMameSpeechSynthesis,
  loadMameTTS,
} from "../index.js";

function immediatePlayer() {
  return {
    play() {
      return {
        cancelled: false,
        done: Promise.resolve({ cancelled: false }),
        pause() {},
        resume() {},
        cancel() { this.cancelled = true; },
      };
    },
  };
}

test("mame adapter exposes the four upstream voices", async () => {
  const synth = await loadMameSpeechSynthesis({ player: immediatePlayer() });
  assert.deepEqual(
    synth.getVoices().map(voice => voice.voiceURI),
    ["mame-tts:yamato", "mame-tts:mio", "mame-tts:heart", "mame-tts:michael"],
  );
});

test("mame adapter maps the selected voice object to the upstream voice name", async () => {
  const calls = [];
  const speaker = {
    sampleRate: 24000,
    voices: ["yamato", "mio", "heart", "michael"],
    speak(text, options) {
      calls.push({ text, options });
      return { audio: new Float32Array(24) };
    },
  };
  const synth = createMameSpeechSynthesis(speaker, { player: immediatePlayer() });
  const utterance = new KomeSpeechSynthesisUtterance("こんにちは");
  utterance.voice = synth.getVoices().find(voice => voice.voiceURI === "mame-tts:mio");
  const ended = new Promise(resolve => { utterance.onend = resolve; });

  synth.speak(utterance);
  await ended;

  assert.equal(calls.length, 1);
  assert.equal(calls[0].text, "こんにちは");
  assert.equal(calls[0].options.voice, "mio");
});

test("vendored mame-tts synthesizes Japanese speech", async () => {
  const speaker = await loadMameTTS();
  const synthesized = speaker.speak("こんにちは。", { voice: "mio" });
  assert.equal(synthesized.sampleRate, 24000);
  assert.ok(synthesized.audio instanceof Float32Array);
  assert.ok(synthesized.audio.length > 24000 / 2);

  const bytes = encodeMameWav(synthesized.audio, synthesized.sampleRate);
  assert.equal(new TextDecoder().decode(bytes.slice(0, 4)), "RIFF");
  assert.equal(new TextDecoder().decode(bytes.slice(8, 12)), "WAVE");
});
