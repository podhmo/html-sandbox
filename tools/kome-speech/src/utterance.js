const eventTypes = ["start", "end", "error", "pause", "resume"];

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
    this.eventHandlers = new Map();
  }

  setEventHandler(type, handler) {
    const current = this.eventHandlers.get(type);
    if (current) this.removeEventListener(type, current.listener);
    if (typeof handler !== "function") {
      this.eventHandlers.delete(type);
      return;
    }
    const listener = event => {
      try {
        handler.call(this, event);
      } catch (error) {
        console.error(error);
      }
    };
    this.eventHandlers.set(type, { handler, listener });
    this.addEventListener(type, listener);
  }
}

for (const type of eventTypes) {
  Object.defineProperty(KomeSpeechSynthesisUtterance.prototype, `on${type}`, {
    get() {
      return this.eventHandlers.get(type)?.handler ?? null;
    },
    set(handler) {
      this.setEventHandler(type, handler);
    },
  });
}

export function speechEvent(type, detail = {}) {
  const event = new Event(type);
  Object.assign(event, detail);
  return event;
}

export function emitSpeechEvent(target, type, detail = {}) {
  target.dispatchEvent(speechEvent(type, detail));
}
