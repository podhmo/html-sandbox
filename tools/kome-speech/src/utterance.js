export class KomeSpeechSynthesisUtterance extends EventTarget {
  constructor(text = "") {
    super();
    this.text = String(text);
    this.lang = "ja-JP";
    this.voice = null;
    this.volume = 1;
    this.rate = 1;
    this.pitch = 1;
    this.reading = undefined;
  }
}

export function speechEvent(type, detail = {}) {
  const event = new Event(type);
  Object.assign(event, detail);
  return event;
}

export function emitSpeechEvent(target, type, detail = {}) {
  const event = speechEvent(type, detail);
  target[`on${type}`]?.call(target, event);
  target.dispatchEvent(event);
}
