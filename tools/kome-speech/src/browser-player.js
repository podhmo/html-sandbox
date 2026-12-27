export class BrowserAudioPlayer {
  constructor({ AudioContextClass } = {}) {
    this.AudioContextClass = AudioContextClass ??
      globalThis.AudioContext ?? globalThis.webkitAudioContext;
    this.context = null;
  }

  play(pcm, { sampleRate, volume = 1 }) {
    if (!this.AudioContextClass) throw new Error("AudioContext is not available");
    this.context ??= new this.AudioContextClass();
    const context = this.context;
    const buffer = context.createBuffer(1, pcm.length, sampleRate);
    buffer.getChannelData(0).set(pcm);

    const source = context.createBufferSource();
    const gain = context.createGain();
    gain.gain.value = volume;
    source.buffer = buffer;
    source.connect(gain).connect(context.destination);

    let cancelled = false;
    let settle;
    const done = new Promise(resolve => { settle = resolve; });
    source.onended = () => settle({ cancelled });
    source.start();

    return {
      done,
      get cancelled() { return cancelled; },
      pause() {
        if (!cancelled) context.suspend();
      },
      resume() {
        if (!cancelled) context.resume();
      },
      cancel() {
        if (cancelled) return;
        cancelled = true;
        try { source.stop(); } catch { /* already stopped */ }
        if (context.state === "suspended") context.resume();
      },
    };
  }

  close() {
    const context = this.context;
    this.context = null;
    return context?.close();
  }
}

export function createDefaultPlayer({ SilentPlayerClass }) {
  if (globalThis.AudioContext || globalThis.webkitAudioContext) return new BrowserAudioPlayer();
  return new SilentPlayerClass();
}
