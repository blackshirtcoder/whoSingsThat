import { showMessage } from "./admin-messages.js?v=49";
import { previewReady, validPreviewRequest } from "./admin-preview.js?v=49";
import { byId } from "./admin-ui.js?v=49";

const volumeKey = "wst-admin-preview-volume";
const origin = window.location.origin;
const opener = window.opener;
const title = byId("preview-title");
const artist = byId("preview-artist");
const time = byId("preview-time");
const seek = byId("preview-seek");
const play = byId("preview-play");
const stop = byId("preview-stop");
const volume = byId("preview-volume");
const mute = byId("preview-mute");
const status = byId("preview-status");
const notice = byId("preview-error");

let current = null;
let latest = 0;
let muted = false;

try {
  const saved = localStorage.getItem(volumeKey);
  if (saved !== null && /^(?:100|[0-9]{1,2})$/.test(saved)) volume.value = saved;
} catch {
  // Playback and the volume controls still work when browser storage is disabled.
}

function clock(seconds) {
  const total = Math.floor(seconds);
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, "0")}`;
}

function render() {
  if (!current) return;
  const { audio, playing, stopped, blocked } = current;
  const duration = Number.isFinite(audio.duration) ? audio.duration : 0;
  const failed = Boolean(audio.error);
  seek.disabled = !duration || failed;
  seek.max = duration;
  seek.value = audio.currentTime;
  const elapsed = clock(audio.currentTime);
  const length = duration ? clock(duration) : "—";
  seek.setAttribute("aria-valuetext", `${elapsed} of ${length}`);
  time.textContent = `${elapsed} / ${length}`;

  play.textContent = audio.paused || audio.ended || failed ? "Play" : "Pause";
  play.disabled = failed;
  stop.disabled = failed || (audio.paused && audio.currentTime === 0);

  let label;
  if (failed) label = "Playback unavailable";
  else if (blocked) label = "Ready for manual playback";
  else if (stopped) label = "Stopped";
  else if (audio.ended) label = "Finished";
  else if (audio.seeking) label = "Seeking…";
  else if (audio.readyState < HTMLMediaElement.HAVE_METADATA) label = "Loading…";
  else if (audio.paused) label = "Paused";
  else if (playing && audio.readyState >= HTMLMediaElement.HAVE_FUTURE_DATA) label = "Playing";
  else label = "Buffering…";
  if (status.textContent !== label) status.textContent = label;
}

async function start(song) {
  const { audio } = song;
  const attempt = ++song.attempt;
  song.stopped = song.blocked = false;
  showMessage(notice);
  if (audio.ended) audio.currentTime = 0;
  try {
    const pending = audio.play();
    render();
    await pending;
  } catch (error) {
    if (current !== song || attempt !== song.attempt || audio.error) return;
    song.blocked = true;
    if (error.name === "NotAllowedError") {
      showMessage(notice, "Autoplay was blocked. Press Play to begin.", "warning");
    } else {
      showMessage(notice, "Playback could not start. Press Play to retry.", "error");
    }
    render();
  }
}

async function reportMediaError(song) {
  const { audio, lifetime } = song;
  const code = audio.error?.code;
  let message = "The preview media could not be loaded.";
  if (code === MediaError.MEDIA_ERR_DECODE) {
    message = "The audio file could not be decoded.";
  } else if (code === MediaError.MEDIA_ERR_NETWORK) {
    message = "The audio connection was interrupted. Request the preview again.";
  } else {
    // Audio errors can report an HTTP failure and an unsupported file with
    // the same code. Probe headers only after failure to distinguish them.
    try {
      const response = await fetch(audio.src, { method: "HEAD", signal: lifetime.signal });
      if (response.status === 404) message = "The requested audio file is unavailable.";
      else if (response.status === 415 || response.ok) message = "The audio format is unsupported or the file is damaged.";
      else message = `The media request failed (HTTP ${response.status}).`;
    } catch {
      message = "The audio request failed. Check the connection and request the preview again.";
    }
  }
  if (current === song) showMessage(notice, message, "error");
}

function unloadSong() {
  if (!current) return;
  const { audio, lifetime } = current;
  current = null;
  lifetime.abort();
  audio.pause();
  audio.removeAttribute("src");
  audio.load();
  audio.remove();
}

function loadSong(request) {
  unloadSong();
  title.textContent = title.title = request.title;
  artist.textContent = artist.title = request.artist;
  const audio = document.createElement("audio");
  const lifetime = new AbortController();
  const song = { audio, lifetime, playing: false, stopped: false, blocked: false, attempt: 0 };
  current = song;
  audio.hidden = true;
  document.body.append(audio);
  audio.volume = Number(volume.value) / 100;
  audio.muted = muted;
  const options = { signal: lifetime.signal };
  for (const type of ["loadedmetadata", "loadeddata", "canplay", "durationchange", "timeupdate",
    "play", "pause", "playing", "waiting", "seeking", "seeked", "ended", "error"]) {
    audio.addEventListener(type, () => {
      if (current !== song) return;
      if (type === "playing") song.playing = true;
      if (["waiting", "pause", "ended", "error"].includes(type)) song.playing = false;
      if (type === "error") void reportMediaError(song);
      render();
    }, options);
  }
  audio.src = request.mediaUrl ?? `/api/admin/catalog/${request.trackId}/media`;
  void start(song);
}

play.addEventListener("click", () => {
  if (!current || current.audio.error) return;
  const { audio } = current;
  if (audio.paused || audio.ended) void start(current);
  else {
    current.attempt += 1;
    audio.pause();
    render();
  }
});
stop.addEventListener("click", () => {
  if (!current) return;
  current.attempt += 1;
  current.audio.pause();
  current.audio.currentTime = 0;
  current.stopped = true;
  current.blocked = false;
  showMessage(notice);
  render();
});
seek.addEventListener("input", () => {
  if (!current || seek.disabled) return;
  current.stopped = false;
  current.audio.currentTime = Number(seek.value);
  render();
});
volume.addEventListener("input", () => {
  if (current) current.audio.volume = Number(volume.value) / 100;
  try {
    localStorage.setItem(volumeKey, volume.value);
  } catch {
    // This window retains the current volume until it closes.
  }
});
mute.addEventListener("click", () => {
  muted = !muted;
  if (current) current.audio.muted = muted;
  mute.setAttribute("aria-pressed", String(muted));
  mute.textContent = muted ? "Unmute" : "Mute";
});

function administrativeDocument() {
  try {
    if (opener && !opener.closed && opener.location.pathname === "/admin") return opener.document;
  } catch {
    // A cross-origin navigation also ends this administrative session.
  }
  return null;
}

const owner = administrativeDocument();
if (owner) {
  window.addEventListener("message", (event) => {
    if (event.origin !== origin || event.source !== opener || !validPreviewRequest(event.data)
        || event.data.requestId <= latest || administrativeDocument() !== owner) return;
    latest = event.data.requestId;
    loadSong(event.data);
  });
  const checkOwner = window.setInterval(() => {
    if (administrativeDocument() === owner) return;
    unloadSong();
    window.close();
  }, 1000);
  window.addEventListener("pagehide", () => {
    window.clearInterval(checkOwner);
    unloadSong();
  });
  opener.postMessage({ type: previewReady }, origin);
} else {
  showMessage(notice, "Open the player using Preview Song in Administration.", "warning");
}
