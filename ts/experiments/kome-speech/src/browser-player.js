export class BrowserAudioPlayer {
  constructor({ AudioContextClass } = {}) {
    this.AudioContextClass = AudioContextClass ??
      globalThis.AudioContext ?? globalThis.webkitAudioContext;
    this.context = null;
  }

  unlock() {
    if (!this.AudioContextClass) return undefined;
    this.context ??= new this.AudioContextClass();
    return this.context.resume();
  }

  play(pcm, { sampleRate, volume = 1 }) {
    if (pcm.length === 0) {
      let cancelled = false;
      let finished = false;
      let settle;
      const done = new Promise(resolve => { settle = resolve; });
      queueMicrotask(() => {
        if (finished) return;
        finished = true;
        settle({ cancelled });
      });
      return {
        done,
        get cancelled() { return cancelled; },
        pause() {},
        resume() {},
        cancel() {
          if (finished) return;
          cancelled = true;
          finished = true;
          settle({ cancelled });
        },
      };
    }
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
