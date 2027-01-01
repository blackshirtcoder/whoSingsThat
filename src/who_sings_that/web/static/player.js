import { buildQueue, modes, occurrence, qualify, reorder, repeats, retryable, storage } from "./player-queue.js";
import { transport } from "./player-audio.js";
import { setupBrowser } from "./player-browser.js";

const $ = id => document.getElementById(id);
const time = n => Math.floor(n / 60) + ":" + String(Math.floor(n % 60)).padStart(2, "0");
const notice = text => $("notice").textContent = text;
const creditNotice = text => $("credit-notice").textContent = text;
function status(text) {
  $("status").textContent = text;
  $("status").classList.toggle("sr", ["Ready", "Playing", "Paused"].includes(text));
}
function showPosition() {
  const seek = $("seek");
  const position = seek.valueAsNumber;
  seek.style.setProperty("--progress", 100 * position / (Number(seek.max) || 1) + "%");
  seek.setAttribute("aria-valuetext", time(position) + " of " + time(Number(seek.max)));
  $("elapsed").textContent = time(position);
}
const toggle = label => $("toggle").setAttribute("aria-label", label);
let listener, locked = false, player;
const channel = typeof BroadcastChannel === "function" ? new BroadcastChannel("wst.player.account") : null;

function lock() {
  if (locked) return;
  locked = true;
  player?.close();
  document.querySelectorAll("dialog[open]").forEach(d => d.close());
  $("app").hidden = true;
  $("login").hidden = false;
}
async function api(path, { method = "GET", body, signal } = {}) {
  if (locked) throw new Error();
  const headers = {};
  if (listener) headers["X-WST-Listener"] = listener.id;
  if (body) headers["Content-Type"] = "application/json";
  const timeout = AbortSignal.timeout(15000);
  const response = await fetch("/api/player" + path, {
    cache: "no-store", method, headers, body: JSON.stringify(body),
    signal: signal ? AbortSignal.any([timeout, signal]) : timeout,
  });
  if (response.status === 401) lock();
  if (!response.ok || locked) throw Object.assign(new Error(), { status: response.status });
  return method === "HEAD" ? response.status : response.json();
}

async function initialize() {
  listener = await api("/me");
  const prefs = listener.preferences;
  const store = storage(listener.id, text => $("storage").textContent = text);
  const state = store.restore() ?? {
    source: null, rows: [], index: 0, mode: prefs.ordering, pending: [], position: 0,
  };
  const current = () => state.rows[state.index];
  let superseded = false;
  const save = (changed = false) => {
    if (!superseded) store.save(state, changed);
  };
  let checkpoint = performance.now(), dragging = false, transition = 0;
  let preferences = Promise.resolve(), rating = Promise.resolve(), ratingBusy = false;
  let sending, retryTimer, rebuilding = false;
  let detailVersion = 0;

  function renderSettings() {
    for (const mode of modes) $(mode).checked = state.mode === mode;
    $("repeat").classList.toggle("active", prefs.repeat !== "off");
    $("repeat-mode").textContent = "Repeat " + ({ off: "Off", all: "All", one: "One" })[prefs.repeat];
    $("skip").checked = prefs.skip_disliked;
  }
  function renderRating() {
    for (const name of ["liked", "disliked"]) {
      $(name).disabled = !current() || ratingBusy;
      $(name).setAttribute("aria-pressed", current()?.rating === name);
    }
  }
  function render({ wanted, failed, position, duration, message }) {
    if (!current()) return;
    if (!dragging) {
      $("seek").max = duration;
      $("seek").value = position;
      showPosition();
    }
    $("duration").textContent = time(duration);
    toggle(wanted || rebuilding ? "Pause" : failed ? "Retry" : "Play");
    $("previous").disabled = state.index === 0 && position === 0;
    $("next").disabled = state.index === state.rows.length - 1 && prefs.repeat !== "all";
    if (message) status(message);
  }
  function rememberCredit(completed) {
    const packet = qualify(state.event, current(), listener.threshold_seconds, completed);
    if (!packet) return;
    state.pending.push(packet);
    if (state.pending.length > 32) {
      state.pending.shift();
      creditNotice("Some older listening statistics could not be saved.");
    }
    save();
    void flush();
  }
  // Attempt counts survive reload. A lost response can only retry the exact
  // original body, including when the user has already advanced to another song.
  function flush() {
    if (sending || locked) return sending;
    clearTimeout(retryTimer);
    sending = (async () => {
      for (const item of [...state.pending]) {
        if (locked) break;
        if (!retryable(item)) {
          state.pending = state.pending.filter(entry => entry !== item);
          save();
          continue;
        }
        item.attempts++;
        save();
        try {
          const result = await api("/tracks/" + item.id + "/plays", { method: "POST", body: item.body });
          if (item.body.occurrence === state.event.credit) creditNotice("");
          const row = state.rows.find(t => t.track_id === item.id);
          if (row) row.last_heard_ms = result.last_heard_ms;
        } catch (error) {
          if (error.status === 401) { item.attempts--; save(); break; }
          if (![404, 422].includes(error.status) && retryable(item)) continue;
          // A late failure can belong to a previous pass of the same song.
          creditNotice(item.body.occurrence === state.event.credit
            ? "This play could not be saved." : "An earlier play could not be saved.");
        }
        state.pending = state.pending.filter(entry => entry !== item);
        save();
      }
    })().finally(() => {
      sending = null;
      if (state.pending.length && !locked) {
        const next = state.pending[0].attempts;
        retryTimer = setTimeout(flush, [0, 2000, 5000, 10000][next] ?? 10000);
      }
    });
    return sending;
  }

  function progress(position, delta, completed) {
    state.position = position;
    state.event.played += delta;
    rememberCredit(completed);
    if (performance.now() - checkpoint >= 3000) {
      checkpoint = performance.now();
      save();
      player.report();
    }
  }
  function load(autoplay) {
    const t = current();
    creditNotice("");
    const version = ++detailVersion;
    dragging = false;
    $("source").textContent = state.source.label;
    $("count").textContent = (state.index + 1) + " of " + state.rows.length;
    $("title").textContent = t.title;
    $("artist").textContent = t.artist;
    $("toggle").disabled = $("seek").disabled = false;
    renderRating();
    renderSettings();
    player.load(t, state.position, autoplay);
    if (state.finished) status("Queue finished. Play starts a new pass.");
    // Refresh facts only. A missing recording keeps its place in the queue.
    rating.then(() => api("/tracks/" + t.track_id)).then(result => {
      if (version !== detailVersion || locked) return;
      Object.assign(t, result);
      $("title").textContent = t.title;
      $("artist").textContent = t.artist;
      renderRating();
    }).catch(error => {
      if (version === detailVersion && error.status === 404) status("Recording removed. Choose another song.");
    });
  }
  function interruptPass() {
    transition++;
    rebuilding = false;
  }
  function move(index, autoplay, changed = false) {
    interruptPass();
    if (player.wanted) player.pause();
    Object.assign(state, { index, position: 0, event: occurrence(), finished: false });
    save(changed);
    load(autoplay);
  }
  async function select(source, first, valid, repeat = null) {
    const settings = preferences, ratings = rating;
    await Promise.all([settings, ratings]);
    if (!valid()) return false;
    const me = await api("/me");
    const mode = repeat ? state.mode : me.preferences.ordering;
    if (mode === "lrh") await sending;
    const result = await api("/source?" + new URLSearchParams({ kind: source.kind, value: source.value }));
    if (!valid() || locked) return false;
    // A pass refresh can overlap controls on the still visible player.
    // Never install a stale order, preference or rating snapshot.
    if (settings !== preferences || ratings !== rating) return select(source, first, valid, repeat);
    const rows = buildQueue(result.tracks, mode, me.preferences.skip_disliked, first);
    if (!rows.length) return false;
    if (player.wanted) player.pause();
    state.mode = mode;
    listener.threshold_seconds = me.threshold_seconds;
    Object.assign(prefs, me.preferences);
    state.source = source;
    state.rows = rows;
    move(0, repeat?.autoplay ?? false, true);
    return true;
  }
  async function anotherPass(autoplay) {
    if (rebuilding) return;
    if (player.wanted) player.pause();
    rebuilding = true;
    const token = ++transition;
    toggle("Pause");
    status("Refreshing source…");
    let message;
    try {
      if (await select(state.source, null, () => token === transition, { autoplay })) return;
      message = "No playable songs in this source. Choose another source or check preferences.";
    } catch {
      message = "Could not refresh this source. Tap Play to retry or choose another.";
    }
    if (transition !== token) return;
    rebuilding = false;
    toggle("Play");
    status(message);
  }
  function end() {
    if (prefs.repeat === "one") return move(state.index, true);
    if (state.index + 1 < state.rows.length) return move(state.index + 1, true);
    state.finished = true;
    save();
    if (prefs.repeat === "all") return anotherPass(true);
  }
  function previous() {
    if (!current() || locked) return;
    if (state.position > 3 || !state.index) player.seek(0);
    else move(state.index - 1, player.wanted);
  }
  function next() {
    if (!current() || locked) return;
    if (state.index + 1 < state.rows.length) move(state.index + 1, player.wanted);
    else if (prefs.repeat === "all") void anotherPass(player.wanted);
  }
  player = transport($("audio"), {
    progress, render, save, end, previous, next, interruptPass,
    seek(position) {
      interruptPass();
      state.position = position;
      state.finished = false;
      save();
    },
    restart() {
      if (!state.finished) return false;
      if (prefs.repeat === "all") void anotherPass(true);
      else move(0, true);
      return true;
    },
    probe: id => api("/tracks/" + id + "/media", { method: "HEAD" }).catch(e => e.status),
  });

  function changePreference(field, value) {
    notice("");
    const old = prefs[field];
    prefs[field] = value;
    renderSettings();
    preferences = preferences.then(async () => {
      try {
        await api("/preferences", { method: "PATCH", body: { [field]: value } });
      } catch {
        if (prefs[field] === value && field !== "ordering") prefs[field] = old;
        renderSettings();
        notice("Preference could not be saved. Check your connection.");
      }
    });
  }
  for (const mode of modes) $(mode).onchange = () => {
    state.mode = mode;
    state.rows = reorder(state.rows, state.index, mode);
    save(true);
    changePreference("ordering", mode);
  };
  $("skip").onchange = () => changePreference("skip_disliked", $("skip").checked);
  $("repeat").onclick = () => {
    if (rebuilding) player.pause();
    changePreference("repeat", repeats[(repeats.indexOf(prefs.repeat) + 1) % repeats.length]);
    $("next").disabled = !current() || (state.index === state.rows.length - 1 && prefs.repeat !== "all");
  };
  for (const name of ["liked", "disliked"]) $(name).onclick = () => {
    const row = current();
    const value = row.rating === name ? "unrated" : name;
    detailVersion++;
    notice("");
    ratingBusy = true;
    renderRating();
    rating = api("/tracks/" + row.track_id + "/rating", { method: "PUT", body: { rating: value } })
      .then(result => { row.rating = result.rating; })
      .catch(() => notice("Rating could not be saved. Please try again."))
      .finally(() => { ratingBusy = false; renderRating(); });
  };
  $("previous").onclick = previous;
  $("next").onclick = next;
  $("toggle").onclick = () => {
    if (rebuilding) { interruptPass(); player.pause(); }
    else if (player.wanted) player.pause();
    else player.play();
  };
  $("seek").oninput = () => { dragging = true; showPosition(); };
  $("seek").onchange = () => { dragging = false; player.seek(Number($("seek").value)); };
  $("account").onclick = () => $("settings").showModal();
  $("listener").textContent = listener.name;
  $("admin").hidden = $("administrator").hidden = !listener.administrator;
  for (const dialog of document.querySelectorAll("dialog")) {
    dialog.addEventListener("click", e => {
      if (e.target !== dialog) return;
      const box = dialog.getBoundingClientRect();
      if (e.clientX < box.left || e.clientX > box.right || e.clientY < box.top || e.clientY > box.bottom)
        dialog.close();
    });
  }
  setupBrowser(api, select);
  renderSettings();
  $("app").hidden = false;
  if (state.source) load(false);
  void flush();
  window.addEventListener("offline", () => $("network").textContent = "Offline. Buffered music can still play.");
  window.addEventListener("online", () => { $("network").textContent = ""; void flush(); });
  document.addEventListener("visibilitychange", () => {
    if (document.hidden) save();
    else void api("/me").catch(() => {});
  });
  window.addEventListener("pagehide", () => {
    $("app").hidden = true;
    if (!locked) player.pause();
  });
  window.addEventListener("pageshow", e => { if (e.persisted) location.reload(); });
  channel?.addEventListener("message", e => { if (e.data !== listener.id) lock(); });
  channel?.postMessage(listener.id);
  // A second player tab must not overwrite a newer cursor with stale
  // progress or a second qualification time for the same occurrence.
  window.addEventListener("storage", e => {
    if (locked || e.key !== store.key) return;
    superseded = true;
    lock();
    $("reason").textContent = "Another tab updated this queue. Reload to resume.";
  });
  for (const form of document.querySelectorAll("form[method=post]")) form.onsubmit = () => {
    interruptPass();
    player.pause();
    channel?.postMessage(null);
  };
}
initialize().catch(() => {
  if (!locked) {
    $("login").hidden = false;
    $("reason").textContent = "Player unavailable. Check your connection and reload.";
  }
});
