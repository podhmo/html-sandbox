import { BrowserAudioPlayer } from "./browser-player.js";
import { SilentPlayer } from "./silent-player.js";
import { KomeSpeechSynthesisUtterance, emitSpeechEvent } from "./utterance.js";

const clamp = (value, min, max) => Math.min(max, Math.max(min, value));
const numberOr = (value, fallback) => Number.isFinite(Number(value)) ? Number(value) : fallback;

function normalizeUtterance(input) {
  if (input instanceof KomeSpeechSynthesisUtterance) return input;
  const NativeUtterance = globalThis.SpeechSynthesisUtterance;
  if (typeof NativeUtterance === "function" && input instanceof NativeUtterance) return input;
  const source = typeof input === "object" && input !== null ? input : { text: input };
  const utterance = new KomeSpeechSynthesisUtterance(source.text ?? "");
  for (const key of ["lang", "voice", "volume", "rate", "pitch", "reading", "onstart", "onend", "onerror", "onpause", "onresume"]) {
    if (source[key] !== undefined) utterance[key] = source[key];
  }
  return utterance;
}

export const komeMioVoice = Object.freeze({
  name: "kome-tts mio",
  voiceURI: "kome-tts:mio",
  lang: "ja-JP",
  localService: true,
  default: true,
});

export class KomeSpeechSynthesis extends EventTarget {
  constructor(engine, { player, voices = [komeMioVoice] } = {}) {
    super();
    if (!engine || typeof engine.speak !== "function") {
      throw new TypeError("engine must provide speak(text, options)");
    }
    this.engine = engine;
    this.player = player ?? ((globalThis.AudioContext || globalThis.webkitAudioContext)
      ? new BrowserAudioPlayer()
      : new SilentPlayer());
    this.voices = voices;
    this.queue = [];
    this.active = null;
    this.isPaused = false;
  }

  get pending() {
    return this.queue.length > 0;
  }

  get speaking() {
    return this.active !== null;
  }

  get paused() {
    return this.isPaused;
  }

  getVoices() {
    return [...this.voices];
  }

  speak(utterance) {
    this.queue.push(normalizeUtterance(utterance));
    this.#drain();
  }

  cancel() {
    this.queue.length = 0;
    if (!this.active) return;
    this.active.cancelled = true;
    this.active.playback?.cancel();
  }

  pause() {
    if (this.isPaused) return;
    this.isPaused = true;
    this.active?.playback?.pause();
    if (this.active) emitSpeechEvent(this.active.utterance, "pause");
  }

  resume() {
    if (!this.isPaused) return;
    this.isPaused = false;
    this.active?.playback?.resume();
    if (this.active) emitSpeechEvent(this.active.utterance, "resume");
    this.#drain();
  }

  #drain() {
    if (this.active || this.isPaused || this.queue.length === 0) return;
    const utterance = this.queue.shift();
    const active = { utterance, playback: null, cancelled: false };
    this.active = active;
    this.#run(active).finally(() => {
      if (this.active === active) this.active = null;
      this.#drain();
    });
  }

  async #run(active) {
    const { utterance } = active;
    try {
      const speed = clamp(numberOr(utterance.rate, 1), 0.25, 4);
      const volume = clamp(numberOr(utterance.volume, 1), 0, 1);
      const synthesized = utterance.reading !== undefined && typeof this.engine.say === "function"
        ? this.engine.say(utterance.text, { speed, reading: utterance.reading })
        : this.engine.speak(utterance.text, { speed, voice: utterance.voice });
      const pcm = synthesized?.pcm ?? synthesized;
      if (!(pcm instanceof Float32Array)) throw new TypeError("engine returned no Float32Array audio");

      const playback = this.player.play(pcm, {
        sampleRate: this.engine.sampleRate ?? 24000,
        volume,
      });
      active.playback = playback;
      if (active.cancelled) playback.cancel();
      else if (this.isPaused) playback.pause();
      emitSpeechEvent(utterance, "start", { utterance });

      await playback.done;
      if (!active.cancelled && !playback.cancelled) {
        emitSpeechEvent(utterance, "end", { utterance });
      }
    } catch (error) {
      if (!active.cancelled) emitSpeechEvent(utterance, "error", { utterance, error });
    }
  }
}

export function createKomeSpeechSynthesis(engine, options) {
  return new KomeSpeechSynthesis(engine, options);
}
