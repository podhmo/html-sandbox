import {
  BrowserAudioPlayer,
  KomeSpeechSynthesisUtterance,
  komeMioVoice,
  loadKomeSpeechSynthesis,
  loadMameSpeechSynthesis,
  mameVoices,
} from "../index.js";

const $ = id => document.getElementById(id);
const elements = {
  engine: $("engine"),
  voice: $("voice"),
  text: $("text"),
  rate: $("rate"),
  rateValue: $("rate-value"),
  volume: $("volume"),
  volumeValue: $("volume-value"),
  speak: $("speak"),
  pause: $("pause"),
  resume: $("resume"),
  cancel: $("cancel"),
  status: $("status"),
};

const player = new BrowserAudioPlayer();
const engines = {
  kome: {
    label: "kome-tts",
    voices: [komeMioVoice],
    load: () => loadKomeSpeechSynthesis({ player }),
  },
  mame: {
    label: "mame-tts",
    voices: mameVoices,
    load: () => loadMameSpeechSynthesis({ player }),
  },
};
const loading = new Map();
let active = null;

const status = message => { elements.status.textContent = message; };

function updateVoices() {
  const { voices } = engines[elements.engine.value];
  elements.voice.replaceChildren(...voices.map(voice => {
    const option = document.createElement("option");
    option.value = voice.voiceURI;
    option.textContent = voice.name;
    return option;
  }));
}

function loadEngine(kind) {
  if (!loading.has(kind)) {
    loading.set(kind, engines[kind].load().catch(error => {
      loading.delete(kind);
      throw error;
    }));
  }
  return loading.get(kind);
}

function updateOutputs() {
  elements.rateValue.value = Number(elements.rate.value).toFixed(2);
  elements.volumeValue.value = Number(elements.volume.value).toFixed(1);
}

async function speak() {
  const kind = elements.engine.value;
  const text = elements.text.value.trim();
  if (!text) {
    status("Enter some text.");
    return;
  }

  player.unlock()?.catch(() => {});
  active?.synthesis.cancel();
  elements.speak.disabled = true;
  status(`${engines[kind].label} is loading…`);

  try {
    const synthesis = await loadEngine(kind);
    const voice = engines[kind].voices.find(item => item.voiceURI === elements.voice.value) ?? null;
    const utterance = new KomeSpeechSynthesisUtterance(text);
    utterance.rate = Number(elements.rate.value);
    utterance.volume = Number(elements.volume.value);
    utterance.voice = voice;

    utterance.onstart = () => status(`${engines[kind].label}: playing.`);
    utterance.onend = () => {
      if (active?.utterance === utterance) active = null;
      status(`${engines[kind].label}: playback finished.`);
    };
    utterance.onerror = event => {
      if (active?.utterance === utterance) active = null;
      status(`${engines[kind].label}: error: ${event.error?.message ?? event.error ?? "unknown error"}`);
    };

    active = { synthesis, utterance };
    status(`${engines[kind].label}: synthesizing audio…`);
    synthesis.speak(utterance);
  } catch (error) {
    console.error(error);
    status(`${engines[kind].label}: loading or synthesis failed: ${error.message}`);
  } finally {
    elements.speak.disabled = false;
  }
}

elements.engine.addEventListener("change", updateVoices);
elements.rate.addEventListener("input", updateOutputs);
elements.volume.addEventListener("input", updateOutputs);
elements.speak.addEventListener("click", speak);
elements.pause.addEventListener("click", () => active?.synthesis.pause());
elements.resume.addEventListener("click", () => active?.synthesis.resume());
elements.cancel.addEventListener("click", () => {
  active?.synthesis.cancel();
  active = null;
  status("Stopped.");
});

updateVoices();
updateOutputs();
