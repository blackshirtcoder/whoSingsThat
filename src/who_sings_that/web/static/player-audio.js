// Measure forward media movement only during a playing interval. An explicit
// discontinuity discards the interval rather than counting the seek distance.
export class Meter {
  start(position) { this.last = position; }
  stop() { this.last = undefined; }
  sample(position, seeking) {
    if (seeking) this.stop();
    if (this.last === undefined) return 0;
    const delta = Math.max(0, position - this.last);
    this.last = position;
    return delta;
  }
}

export function transport(audio, callbacks) {
  const media = navigator.mediaSession;
  const meter = new Meter();
  let track, wanted = false, failed = false, pending = null, position = 0;
  let seekPosition = 0;
  let generation = 0, attempts = 0, watchdog, retry;
  const duration = () => Number.isFinite(audio.duration) && audio.duration > 0
    ? audio.duration : track?.duration_seconds ?? 0;

  function render(message) {
    callbacks.render({ wanted, failed, position, duration: duration(), message });
  }
  function report(state) {
    try {
      if (!media) return;
      if (state) media.playbackState = state;
      if (duration() > 0) media.setPositionState?.({
        duration: duration(), position: Math.min(position, duration()), playbackRate: audio.playbackRate,
      });
    } catch { /* Partial Media Session support. */ }
  }
  function sample(completed = false) {
    if (!track || pending !== null || audio.error || !audio.readyState) return;
    const delta = meter.sample(audio.currentTime, audio.seeking);
    if (audio.seeking) return;
    position = audio.currentTime;
    // Some browsers also fire ended when the scrubber lands at the end.
    callbacks.progress(position, delta, completed && position > seekPosition);
  }
  function cancel() {
    generation++;
    clearTimeout(watchdog);
    clearTimeout(retry);
    retry = null;
    meter.stop();
  }
  function pause() {
    if (!track) return;
    callbacks.interruptPass();
    sample();
    cancel();
    wanted = false;
    audio.pause();
    callbacks.save();
    report("paused");
    render("Paused");
  }
  // This timer only detects loss of progress. It never advances the queue.
  function watch() {
    clearTimeout(watchdog);
    if (!wanted || retry) return;
    const start = audio.currentTime;
    watchdog = setTimeout(() => {
      if (!wanted || audio.ended) return;
      if (start === audio.currentTime) recover();
      else watch();
    }, 15000);
  }
  function recover() {
    if (!wanted || retry) return;
    cancel();
    failed = true;
    audio.pause();
    callbacks.save();
    report("paused");
    const token = generation;
    const delay = [2000, 5000, 10000][attempts++];
    if (!delay) {
      wanted = false;
      render("Unable to play. Check your connection or sign in again, then retry.");
    } else {
      render("Playback interrupted. Retrying in " + delay / 1000 + "s…");
      retry = setTimeout(reload, delay);
    }
    // Media elements do not expose HTTP status. Distinguish a removed file
    // from a transient outage, without ever advancing on an error.
    callbacks.probe(track.track_id).then(status => {
      if (token !== generation || status !== 404) return;
      cancel();
      wanted = false;
      render("Recording unavailable. Retry or choose another song.");
    });
  }
  function start() {
    wanted = true;
    const token = ++generation;
    render("Loading…");
    watch();
    audio.play().catch(error => {
      if (generation !== token || !wanted) return;
      if (error.name !== "NotAllowedError") return recover();
      pause();
      render("Browser paused playback. Tap Play to continue.");
    });
  }
  function reload() {
    cancel();
    pending = position;
    audio.load();
    start();
  }
  function play() {
    if (wanted || !track) return;
    if (callbacks.restart()) return;
    attempts = 0;
    if (failed || audio.error) reload();
    else start();
  }
  function load(item, resume, autoplay) {
    cancel();
    wanted = failed = false;
    attempts = 0;
    if (!autoplay) audio.pause();
    track = item;
    seekPosition = position = resume;
    pending = resume || null;
    if (media && window.MediaMetadata) {
      try { media.metadata = new MediaMetadata({ title: track.title, artist: track.artist }); }
      catch { /* Metadata is optional. */ }
    }
    audio.src = "/api/player/tracks/" + track.track_id + "/media";
    audio.load();
    if (autoplay) return start();
    report("paused");
    render("Ready");
  }
  function close() {
    pause();
    track = null;
    audio.removeAttribute("src");
    audio.load();
    if (media) media.metadata = null;
    report("none");
  }
  function seek(value) {
    if (!track || !Number.isFinite(value)) return;
    sample();
    meter.stop();
    seekPosition = position = Math.min(duration(), Math.max(0, value));
    if (audio.readyState && !audio.error) {
      pending = null;
      audio.currentTime = position;
    } else pending = position;
    callbacks.seek(position);
    report();
    render();
  }

  audio.onloadedmetadata = () => {
    if (pending !== null) {
      audio.currentTime = Math.min(pending, duration());
      pending = null;
    }
    report();
    render();
  };
  audio.onplaying = () => {
    if (!wanted || retry || audio.paused) return;
    failed = false;
    if (!audio.seeking && pending === null) meter.start(audio.currentTime);
    watch();
    report("playing");
    render("Playing");
  };
  audio.ontimeupdate = () => {
    if (!track || audio.error || audio.seeking || audio.ended || pending !== null) return;
    if (wanted && !retry) sample();
    render();
  };
  audio.onseeking = () => meter.stop();
  audio.onseeked = () => {
    if (audio.seeking || pending !== null) return;
    seekPosition = position = audio.currentTime;
    if (wanted && !audio.paused && audio.readyState >= 3) meter.start(position);
    report();
    render();
  };
  audio.onpause = () => {
    if (wanted && !retry && audio.paused && !audio.ended && !audio.error && audio.readyState) pause();
  };
  audio.onended = async () => {
    if (!audio.ended || !wanted || retry) return;
    if (audio.error || audio.currentTime + 1 < track.duration_seconds) return recover();
    sample(true);
    cancel();
    wanted = false;
    // Keep the media session active across automatic transitions. Only
    // Repeat All needs to wait for a new source before it can load a track.
    const token = generation;
    const refresh = callbacks.end();
    if (refresh) await refresh;
    if (token !== generation) return;
    report("none");
    if (!refresh) render("Queue finished");
  };
  audio.onerror = () => {
    if (!audio.error || !track) return;
    failed = true;
    if (wanted) recover();
    else render("Recording unavailable. Check your connection, then retry.");
  };
  for (const name of ["waiting", "stalled"]) audio.addEventListener(name, () => {
    if (!wanted || retry || audio.readyState >= 3) return;
    sample();
    meter.stop();
    render("Buffering…");
    watch();
  });
  const actions = {
    play, pause, previoustrack: callbacks.previous, nexttrack: callbacks.next,
    seekto: e => seek(e.seekTime),
    seekforward: e => seek(position + (e.seekOffset ?? 10)),
    seekbackward: e => seek(position - (e.seekOffset ?? 10)),
    stop: pause,
  };
  for (const [name, action] of Object.entries(actions)) {
    try { media?.setActionHandler(name, action); } catch { /* Device-dependent. */ }
  }
  window.addEventListener("online", () => { if (wanted && retry) reload(); });
  return { play, pause, load, seek, report, close, get wanted() { return wanted; } };
}
