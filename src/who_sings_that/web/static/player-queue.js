// The API resolves membership and supplies WST natural order. Preserve its rank
// so a later local reorder never needs to resolve a changed source again.
export const modes = ["sequential", "shuffle", "lrh"];
export const repeats = ["off", "all", "one"];
export const windowMs = 30 * 86400 * 1000;

export function ordered(rows, mode, random = Math.random) {
  const result = [...rows];
  if (mode === "sequential") return result.sort((a, b) => a.rank - b.rank);
  for (let i = result.length - 1; i > 0; i--) {
    const j = Math.floor(random() * (i + 1));
    [result[i], result[j]] = [result[j], result[i]];
  }
  // Stable sort retains the random permutation within each tier.
  if (mode === "lrh") result.sort((a, b) => (a.last_heard_ms ?? -1) - (b.last_heard_ms ?? -1));
  return result;
}

export function buildQueue(tracks, mode, skip, first = null, random = Math.random) {
  const rows = [];
  const seen = new Set();
  for (const { track_id, title, artist, duration_seconds, rating, last_heard_ms } of tracks) {
    if (seen.has(track_id) || (skip && rating === "disliked" && first !== track_id)) continue;
    seen.add(track_id);
    rows.push({ track_id, title, artist, duration_seconds, rating, last_heard_ms, rank: rows.length });
  }
  if (!first) return ordered(rows, mode, random);
  const i = rows.findIndex(row => row.track_id === first);
  if (i < 0) return [];
  if (mode === "sequential") return rows.slice(i);
  const [selected] = rows.splice(i, 1);
  return [selected, ...ordered(rows, mode, random)];
}

export function reorder(rows, index, mode, random = Math.random) {
  return [...rows.slice(0, index + 1), ...ordered(rows.slice(index + 1), mode, random)];
}

export function occurrence() {
  return { uuid: crypto.randomUUID(), played: 0, credit: null };
}

// A terminal credit marker survives even when a receipt or a pending request
// expires. Never derive a second qualification time from restored progress.
export function qualify(event, track, threshold, completed, now = Date.now()) {
  if (event.credit !== null) return null;
  const short = track.duration_seconds < threshold;
  if (short ? !completed || event.played < .9 * track.duration_seconds : event.played < threshold) return null;
  event.credit = now + "." + event.uuid;
  return { id: track.track_id, attempts: 0,
    body: { occurrence: event.credit, played_seconds: event.played, completed } };
}

const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const validKey = key => typeof key === "string" && /^\d{13}\./.test(key) && uuid.test(key.slice(14));
const id = value => typeof value === "string" && /^[1-9]\d{0,18}$/.test(value);
const seconds = n => Number.isFinite(n) && n >= 0;

export function retryable(item, now = Date.now()) {
  return id(item?.id) && validKey(item.body?.occurrence) && seconds(item.body.played_seconds)
    && typeof item.body.completed === "boolean" && Number.isInteger(item.attempts)
    && item.attempts >= 0 && item.attempts < 4
    && now - Number(item.body.occurrence.slice(0, 13)) <= windowMs;
}

function validTrack(t) {
  return id(t?.track_id) && typeof t.artist === "string" && typeof t.title === "string"
    && seconds(t.duration_seconds) && t.duration_seconds > 0 && Number.isSafeInteger(t.rank)
    && ["liked", "disliked", "unrated"].includes(t.rating)
    && (t.last_heard_ms === null || seconds(t.last_heard_ms));
}

// Large membership changes rarely. The small cursor and pending credits are
// checkpointed together, including before the first POST. Mismatches fail closed.
export function storage(listener, warn) {
  const key = "wst.player.v1." + listener;
  const members = key + ".queue";
  let version;
  return {
    key,
    restore() {
      try {
        const raw = localStorage.getItem(key);
        if (raw === null) return null;
        const cursor = JSON.parse(raw);
        const queue = JSON.parse(localStorage.getItem(members));
        const { source, rows, mode } = queue;
        const { event, index, position, pending } = cursor;
        if (queue.version !== cursor.version || !uuid.test(queue.version)
          || !["collection", "playlist", "artist"].includes(source.kind)
          || typeof source.label !== "string" || typeof source.value !== "string"
          || !modes.includes(mode) || !Array.isArray(rows) || !rows.every(validTrack)
          || new Set(rows.map(t => t.track_id)).size !== rows.length
          || !Number.isInteger(index) || rows[index]?.track_id !== cursor.track || !id(cursor.track)
          || !seconds(position) || position > rows[index].duration_seconds + 2
          || !uuid.test(event.uuid) || !seconds(event.played)
          || !(event.credit === null || (validKey(event.credit) && event.credit.slice(14) === event.uuid))
          || typeof cursor.finished !== "boolean" || !Array.isArray(pending)) throw new Error();
        version = queue.version;
        return { source, rows, mode, index, position, event, finished: cursor.finished,
          pending: pending.filter(item => retryable(item)).slice(-32) };
      } catch {
        warn("Saved playback is unavailable. Choose a new source.");
        return null;
      }
    },
    save(state, changed = false) {
      const { source, rows, mode, index, position, event, pending, finished } = state;
      if (!source) return;
      try {
        if (changed || !version) {
          const next = crypto.randomUUID();
          localStorage.setItem(members, JSON.stringify({ version: next, source, rows, mode }));
          version = next;
        }
        localStorage.setItem(key, JSON.stringify({ version, index, track: rows[index].track_id,
          position, event, finished, pending }));
      } catch {
        version = undefined;
        // If quota was exhausted with an earlier, uncredited cursor on disk,
        // never let the next launch requalify it with a fresh timestamp.
        try { localStorage.removeItem(key); } catch { /* Storage blocked. */ }
        warn("Browser storage is unavailable. Resume and play credit may be lost.");
      }
    },
  };
}
