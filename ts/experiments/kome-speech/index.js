export { load as loadKomeTTS, wav as encodeWav } from "./vendor/kome-tts/index.js";
export { BrowserAudioPlayer } from "./src/browser-player.js";
export { SilentPlayer } from "./src/silent-player.js";
export {
  createKomeSpeechSynthesis,
  KomeSpeechSynthesis,
  komeMioVoice,
} from "./src/synthesis.js";
export { KomeSpeechSynthesisUtterance } from "./src/utterance.js";

import { load as loadKomeTTS } from "./vendor/kome-tts/index.js";
import { createKomeSpeechSynthesis } from "./src/synthesis.js";

export async function loadKomeSpeechSynthesis(options = {}) {
  const engine = await loadKomeTTS(options.files ?? {});
  return createKomeSpeechSynthesis(engine, options);
}
