export class SilentPlayer {
  play(pcm, { sampleRate }) {
    let cancelled = false;
    let finished = false;
    let paused = false;
    let remaining = (pcm.length / sampleRate) * 1000;
    let startedAt = Date.now();
    let timer;
    let finish;
    const done = new Promise(resolve => { finish = resolve; });
    const complete = () => {
      if (finished) return;
      finished = true;
      finish({ cancelled });
    };
    timer = setTimeout(complete, remaining);

    return {
      done,
      get cancelled() { return cancelled; },
      pause() {
        if (paused || finished || cancelled) return;
        clearTimeout(timer);
        remaining = Math.max(0, remaining - (Date.now() - startedAt));
        paused = true;
      },
      resume() {
        if (!paused || finished || cancelled) return;
        startedAt = Date.now();
        timer = setTimeout(complete, remaining);
        paused = false;
      },
      cancel() {
        if (finished) return;
        cancelled = true;
        clearTimeout(timer);
        complete();
      },
    };
  }
}
