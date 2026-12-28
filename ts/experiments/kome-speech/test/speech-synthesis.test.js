import test from "node:test";
import assert from "node:assert/strict";
import {
  BrowserAudioPlayer,
  createKomeSpeechSynthesis,
  encodeWav,
  KomeSpeechSynthesisUtterance,
  loadKomeTTS,
  SilentPlayer,
} from "../index.js";

const tick = () => new Promise(resolve => setTimeout(resolve, 0));

function immediatePlayer() {
  const plays = [];
  return {
    plays,
    play(pcm, options) {
      plays.push({ pcm, options });
      const playback = {
        cancelled: false,
        done: Promise.resolve({ cancelled: false }),
        pause() {},
        resume() {},
        cancel() { this.cancelled = true; },
      };
      return playback;
    },
  };
}

function engine(pcm = new Float32Array(2400)) {
  return {
    sampleRate: 24000,
    speak(text, options) {
      return pcm;
    },
  };
}

test("utterance uses Web Speech API-like defaults", () => {
  const utterance = new KomeSpeechSynthesisUtterance("こんにちは");
  assert.equal(utterance.text, "こんにちは");
  assert.equal(utterance.lang, "ja-JP");
  assert.equal(utterance.volume, 1);
  assert.equal(utterance.rate, 1);
  assert.equal(utterance.pitch, 1);
});

test("speak accepts utterance-like objects and copies handlers", async () => {
  const player = immediatePlayer();
  const synth = createKomeSpeechSynthesis(engine(), { player });
  const events = [];
  synth.speak({
    text: "plain object",
    rate: 1.2,
    volume: 0.5,
    onend: () => events.push("end"),
  });

  await tick();
  assert.deepEqual(events, ["end"]);
  assert.equal(player.plays[0].options.volume, 0.5);
});

test("speak copies handlers from a custom EventTarget utterance", async () => {
  const player = immediatePlayer();
  const synth = createKomeSpeechSynthesis(engine(), { player });
  const events = [];
  const source = new EventTarget();
  source.text = "custom target";
  source.onend = () => events.push("end");

  synth.speak(source);
  await tick();

  assert.deepEqual(events, ["end"]);
});

test("start handlers receive event.target and cannot break the playback queue", async () => {
  const player = immediatePlayer();
  const synth = createKomeSpeechSynthesis(engine(), { player });
  const events = [];
  const errors = [];
  const originalError = console.error;
  console.error = error => errors.push(error);
  try {
    const first = new KomeSpeechSynthesisUtterance("最初");
    const second = new KomeSpeechSynthesisUtterance("次");
    first.onstart = event => {
      events.push(`first:start:${event.target.text}`);
      throw new Error("handler failure");
    };
    first.onend = () => events.push("first:end");
    second.onstart = () => events.push("second:start");
    second.onend = () => events.push("second:end");

    synth.speak(first);
    synth.speak(second);
    await tick();
    await tick();

    assert.deepEqual(events, ["first:start:最初", "first:end", "second:start", "second:end"]);
    assert.equal(errors.length, 1);
    assert.equal(player.plays.length, 2);
  } finally {
    console.error = originalError;
  }
});

test("rate is clamped to the kome-tts engine range", async () => {
  const speeds = [];
  const player = immediatePlayer();
  const synth = createKomeSpeechSynthesis({
    sampleRate: 24000,
    speak(text, { speed }) {
      speeds.push(speed);
      return new Float32Array(24);
    },
  }, { player });

  synth.speak({ text: "低速", rate: 0.2 });
  await tick();
  assert.deepEqual(speeds, [0.25]);
});

test("pause before speaking keeps utterances pending until resume", async () => {
  const player = immediatePlayer();
  const synth = createKomeSpeechSynthesis(engine(), { player });
  const events = [];
  const utterance = new KomeSpeechSynthesisUtterance("待機");
  utterance.onstart = () => events.push("start");
  utterance.onend = () => events.push("end");

  synth.pause();
  synth.speak(utterance);
  assert.equal(synth.pending, true);
  assert.equal(synth.speaking, false);
  assert.equal(player.plays.length, 0);

  synth.resume();
  await tick();
  assert.deepEqual(events, ["start", "end"]);
  assert.equal(player.plays.length, 1);
});

test("BrowserAudioPlayer completes empty audio without creating a zero-length buffer", async () => {
  const playback = new BrowserAudioPlayer().play(new Float32Array(0), { sampleRate: 24000 });
  assert.deepEqual(await playback.done, { cancelled: false });
});

test("speak plays queued utterances in order and emits start/end", async () => {
  const player = immediatePlayer();
  const synth = createKomeSpeechSynthesis(engine(), { player });
  const events = [];
  const first = new KomeSpeechSynthesisUtterance("一つ目");
  const second = new KomeSpeechSynthesisUtterance("二つ目");
  first.onstart = () => events.push("first:start");
  first.onend = () => events.push("first:end");
  second.onstart = () => events.push("second:start");
  second.onend = () => events.push("second:end");

  synth.speak(first);
  synth.speak(second);
  assert.equal(synth.speaking, true);

  await tick();
  await tick();
  assert.deepEqual(events, ["first:start", "first:end", "second:start", "second:end"]);
  assert.equal(player.plays.length, 2);
  assert.equal(synth.speaking, false);
  assert.equal(synth.pending, false);
});

test("cancel drops pending utterances and suppresses end for the active utterance", async () => {
  let finish;
  const player = {
    play() {
      return {
        cancelled: false,
        done: new Promise(resolve => { finish = resolve; }),
        pause() {},
        resume() {},
        cancel() { this.cancelled = true; finish({ cancelled: true }); },
      };
    },
  };
  const synth = createKomeSpeechSynthesis(engine(), { player });
  const events = [];
  const active = new KomeSpeechSynthesisUtterance("再生中");
  const pending = new KomeSpeechSynthesisUtterance("待機中");
  active.onend = () => events.push("active:end");
  pending.onstart = () => events.push("pending:start");

  synth.speak(active);
  synth.speak(pending);
  await tick();
  synth.cancel();
  await tick();

  assert.deepEqual(events, []);
  assert.equal(synth.speaking, false);
  assert.equal(synth.pending, false);
});

test("pause and resume control the active playback", async () => {
  const calls = [];
  const player = {
    play() {
      return {
        cancelled: false,
        done: new Promise(() => {}),
        pause() { calls.push("pause"); },
        resume() { calls.push("resume"); },
        cancel() {},
      };
    },
  };
  const synth = createKomeSpeechSynthesis(engine(), { player });
  const utterance = new KomeSpeechSynthesisUtterance("一時停止");
  const events = [];
  utterance.onpause = () => events.push("pause");
  utterance.onresume = () => events.push("resume");

  synth.speak(utterance);
  await tick();
  synth.pause();
  synth.resume();

  assert.deepEqual(calls, ["pause", "resume"]);
  assert.deepEqual(events, ["pause", "resume"]);
  assert.equal(synth.paused, false);
  synth.cancel();
});

test("SilentPlayer finishes after the PCM duration", async () => {
  const player = new SilentPlayer();
  const playback = player.play(new Float32Array(24), { sampleRate: 24000 });
  playback.cancel();
  assert.deepEqual(await playback.done, { cancelled: true });
});

test("vendored kome-tts synthesizes Japanese speech", async () => {
  const kome = await loadKomeTTS();
  const pcm = kome.speak("こんにちは。");
  assert.equal(kome.sampleRate, 24000);
  assert.ok(pcm instanceof Float32Array);
  assert.ok(pcm.length > 24000 / 2);

  const bytes = encodeWav(pcm);
  assert.equal(new TextDecoder().decode(bytes.slice(0, 4)), "RIFF");
  assert.equal(new TextDecoder().decode(bytes.slice(8, 12)), "WAVE");
});
