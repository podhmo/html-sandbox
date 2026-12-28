import fs from "node:fs";
import { encodeWav, loadKomeTTS } from "../index.js";

const [text = "こんにちは。今日はいい天気ですね。", output = "kome.wav"] = process.argv.slice(2);
const engine = await loadKomeTTS();
const pcm = engine.speak(text);
fs.writeFileSync(output, encodeWav(pcm));
console.log(`${output}: ${(pcm.length / engine.sampleRate).toFixed(2)} s`);
