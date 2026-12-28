import { load as loadMameTTS } from "../vendor/mame-tts/src/index.js";
import { createKomeSpeechSynthesis } from "./synthesis.js";

const voiceNames = ["yamato", "mio", "heart", "michael"];

export const mameVoices = Object.freeze(voiceNames.map((name, index) => Object.freeze({
  name: `mame-tts ${name}`,
  voiceURI: `mame-tts:${name}`,
  lang: index < 2 ? "ja-JP" : "en-US",
  localService: true,
  default: index === 0,
})));

function voiceName(voice) {
  const id = typeof voice === "string" ? voice : voice?.voiceURI ?? voice?.name;
  return voiceNames.find(name => id === name || id === `mame-tts:${name}` || id === `mame-tts ${name}`);
}

export function createMameSpeechSynthesis(speaker, options = {}) {
  if (!speaker || typeof speaker.speak !== "function") {
    throw new TypeError("speaker must provide speak(text, options)");
  }
  const engine = {
    sampleRate: speaker.sampleRate,
    speak(text, { speed = 1, voice } = {}) {
      const synthesized = speaker.speak(text, {
        speed,
        voice: voiceName(voice) ?? voiceNames[0],
      });
      return { pcm: synthesized.audio };
    },
  };
  return createKomeSpeechSynthesis(engine, {
    ...options,
    voices: options.voices ?? mameVoices,
  });
}

export async function loadMameSpeechSynthesis(options = {}) {
  const speaker = await loadMameTTS();
  return createMameSpeechSynthesis(speaker, options);
}
