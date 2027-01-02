import test from "node:test";
import assert from "node:assert/strict";
import { Meter } from "../../src/who_sings_that/web/static/player-audio.js";
import {
  buildQueue, occurrence, ordered, qualify, reorder, retryable, storage, windowMs,
} from "../../src/who_sings_that/web/static/player-queue.js";

const rows = [5, 4, null, 4, null, 7].map((ms, rank) => ({
  artist: "Élan", title: "Song " + rank, duration_seconds: 90, track_id: String(rank + 1),
  rank, rating: rank === 2 ? "disliked" : "unrated", last_heard_ms: ms,
}));
const ids = items => items.map(t => t.track_id).join("");

test("sequential API ranks, deduplication and explicit Search exemption on first pass", () => {
  assert.equal(ids(buildQueue([...rows, ...rows], "sequential", true)), "12456");
  assert.equal(ids(buildQueue(rows, "sequential", true, "3")), "3456");
  assert.equal(ids(buildQueue(rows, "sequential", true, "2")), "2456");
  assert.deepEqual(buildQueue(rows, "sequential", false, "99"), []);
  assert.deepEqual(buildQueue([rows[2]], "shuffle", true), []);
  for (const mode of ["shuffle", "lrh"]) {
    const queue = buildQueue(rows, mode, true, "3");
    assert.equal(queue[0].track_id, "3");
    assert.equal(ids(queue).split("").sort().join(""), "123456");
    assert.equal(buildQueue(rows, mode, true).length, 5);
  }
});

test("LRP randomizes both never-played and equal-time tiers", () => {
  const unchanged = ordered(rows, "lrh", () => .999);
  const varied = ordered(rows, "lrh", () => .2);
  assert.equal(ids(unchanged), "352416");
  assert.equal(ids(varied), "534216");
  assert.equal(ids(ordered(rows, "shuffle", () => 0)), "234561");
});

test("reorder preserves through current track, restores sequential suffix from original ranks", () => {
  const queue = ordered(rows, "shuffle", () => 0);
  assert.equal(ids(reorder(queue, 1, "sequential")), "231456");
  assert.equal(ids(reorder(queue, 1, "shuffle", () => 0)), "235614");
  assert.equal(ids(reorder(queue, 5, "lrh")), ids(queue));
  assert.equal(ids(queue), "234561");
});

test("meter discards discontinuities, paused time and buffering", () => {
  const meter = new Meter();
  assert.equal(meter.sample(8), 0);
  meter.start(8);
  assert.equal(meter.sample(10), 2);
  assert.equal(meter.sample(60, true), 0);
  assert.equal(meter.sample(68), 0);
  meter.start(68);
  assert.equal(meter.sample(69), 1);
  meter.stop();
  assert.equal(meter.sample(72), 0);
  meter.start(72);
  assert.equal(meter.sample(72), 0);
});

test("once per occurrence, independent Repeat One, short songs require natural 90 percent", () => {
  const event = occurrence();
  event.played = 29.9;
  assert.equal(qualify(event, rows[0], 30, false), null);
  event.played = 30;
  const packet = qualify(event, rows[0], 30, false);
  assert.ok(retryable(packet));
  assert.equal(qualify(event, rows[0], 30, true), null);
  const replay = occurrence();
  replay.played = 8.9;
  const short = { ...rows[0], duration_seconds: 10 };
  assert.equal(qualify(replay, short, 30, true), null);
  replay.played = 9;
  assert.equal(qualify(replay, short, 30, false), null);
  assert.notEqual(qualify(replay, short, 30, true).body.occurrence, packet.body.occurrence);
});

function browser(t) {
  const map = new Map();
  Object.defineProperty(globalThis, "localStorage", { configurable: true, value: {
    getItem: k => map.get(k) ?? null,
    setItem: (k, v) => map.set(k, v),
  } });
  t.after(() => delete globalThis.localStorage);
  return map;
}

function saved() {
  return { source: { kind: "playlist", label: "Road", value: "p" }, rows: ordered(rows, "shuffle"),
    mode: "shuffle", index: 2, position: 35, event: occurrence(), finished: false, pending: [] };
}

test("exact queue and cursor isolated by listener, damage fails closed", t => {
  const map = browser(t);
  const state = saved();
  let warnings = 0;
  const store = storage("a", () => warnings++);
  store.save(state, true);
  state.position = 42;
  store.save(state);
  assert.deepEqual(store.restore(), state);
  assert.equal(storage("b", assert.fail).restore(), null);
  assert.equal(warnings, 0);
  for (const value of ["{", "{}", JSON.stringify({ ...state, index: 99 })]) {
    map.set("wst.player.v1.a", value);
    assert.equal(store.restore(), null);
  }
  assert.equal(warnings, 3);
});

for (const lost of [false, true]) test("restoring expired " + (lost ? "unacknowledged" : "confirmed") + " credit", t => {
  browser(t);
  const store = storage("a", assert.fail);
  const state = saved();
  state.event.played = 35;
  const packet = qualify(state.event, state.rows[2], 30, false, Date.now() - windowMs - 1);
  assert.equal(retryable(packet), false);
  if (lost) state.pending.push(packet);
  store.save(state, true);
  const restored = store.restore();
  assert.equal(restored.pending.length, 0);
  assert.equal(qualify(restored.event, restored.rows[2], 30, true), null);
  assert.equal(restored.event.credit, packet.body.occurrence);
});

test("failed credit checkpoint cannot leave an older uncredited cursor", t => {
  const map = browser(t);
  const state = saved();
  let warnings = 0;
  const store = storage("a", () => warnings++);
  store.save(state, true);
  localStorage.setItem = () => { throw new Error("quota"); };
  localStorage.removeItem = key => map.delete(key);
  state.event.played = 40;
  state.pending.push(qualify(state.event, state.rows[2], 30, false));
  store.save(state);
  assert.equal(store.restore(), null);
  assert.equal(warnings, 1);
});

test("bounded retry stops after four submissions", () => {
  const event = occurrence();
  event.played = 35;
  const packet = qualify(event, rows[0], 30, false);
  packet.attempts = 3;
  assert.equal(retryable(packet), true);
  packet.attempts++;
  assert.equal(retryable(packet), false);
});
