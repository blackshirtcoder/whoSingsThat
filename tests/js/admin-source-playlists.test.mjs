import assert from "node:assert/strict";
import test from "node:test";

import { PlaylistDraft } from "../../src/who_sings_that/web/static/admin-draft.js";
import { SongSelection } from "../../src/who_sings_that/web/static/admin-song-query.js";
import {
  playlistSourceRows, readRetainedPath, sourceCycleMessage,
} from "../../src/who_sings_that/web/static/admin-source-playlists.js";

const playlists = new Map([
  ["beta", { playlist: { name: "Beta" } }],
  ["1", { playlist: { name: "Älbum" }, integrity_status: "playlist_integrity_error" }],
  ["a", { playlist: { name: "album" } }],
]);
const catalog = new Map([
  [1, { track_id: 1, artist: "Artist", title: "Long", duration_seconds: 600 }],
  [2, { track_id: 2, artist: "Artist", title: "Short", duration_seconds: 90 }],
  [3, { track_id: 3, artist: "Artist", title: "Inherited", duration_seconds: 120 }],
]);
const saved = { direct_child_playlist_ids: ["missing", "1"], direct_track_ids: [1, 2, 9007199254740993n] };

test("root lists playlists in case- and accent-insensitive order with a stable identity tie-breaker", () => {
  const rows = playlistSourceRows(playlists, catalog, null);
  assert.deepEqual(rows.map(({ key }) => key), ["playlist:1", "playlist:a", "playlist:beta"]);
  assert.equal(rows[0].corrupt, true);
});

test("immediate rows preserve typed identities and put playlists above numerically sorted songs", () => {
  const rows = playlistSourceRows(playlists, catalog, saved, "duration_seconds", -1);
  assert.deepEqual(rows.map(({ key }) => key),
    ["playlist:1", "playlist:missing", "song:1", "song:2", "song:9007199254740993"]);
  assert.equal(rows[1].name, undefined);
  assert.equal(rows.at(-1).id, 9007199254740993n);
});

test("selection ranges span row types and reconcile by typed IDs after sort and refresh", () => {
  const selection = new SongSelection();
  selection.reconcile(playlistSourceRows(playlists, catalog, saved, "duration_seconds", 1).map(({ key }) => key));
  selection.select("playlist:missing");
  selection.select("song:1", { range: true });
  assert.deepEqual([...selection.selected], ["playlist:missing", "song:2", "song:1"]);
  const updated = { ...saved, direct_child_playlist_ids: ["1"] };
  selection.reconcile(playlistSourceRows(playlists, catalog, updated, "duration_seconds", -1).map(({ key }) => key));
  assert.deepEqual([...selection.selected], ["song:2", "song:1"]);
  assert.equal(selection.anchor, null);
  selection.selectAll();
  assert.deepEqual([...selection.selected], ["playlist:1", "song:1", "song:2", "song:9007199254740993"]);
});

test("mixed history preserves direct songs and child references with overlapping identities", () => {
  const draft = new PlaylistDraft(null);
  assert.equal(draft.changeMembership({ addTracks: [1], addChildren: ["1"] }), true);
  assert.equal(draft.changeMembership({ addTracks: [2] }), true);
  draft.undoMembership();
  assert.equal(draft.changeMembership({ addTracks: [1], addChildren: ["1"] }), false);
  assert.equal(draft.redoCount, 1);
  draft.undoMembership();
  assert.deepEqual(draft.members(), { direct_track_ids: [], direct_child_playlist_ids: [] });
  draft.redoMembership();
  assert.deepEqual(draft.members(), { direct_track_ids: [1], direct_child_playlist_ids: ["1"] });
});


test("retained path reads every saved edge and reports the longest valid prefix", async () => {
  const calls = [];
  const saved = new Map([
    ["root", { direct_child_playlist_ids: ["left", "right"] }],
    ["left", { direct_child_playlist_ids: [] }],
    ["right", { direct_child_playlist_ids: ["leaf"] }],
    ["leaf", { direct_child_playlist_ids: [] }],
  ]);
  const read = async (id) => {
    calls.push(id);
    return saved.get(id);
  };
  const detached = await readRetainedPath(["root", "left", "leaf"], read, () => true);
  assert.deepEqual(detached.states, [saved.get("root"), saved.get("left")]);
  assert.match(detached.invalid, /no longer included/);
  assert.deepEqual(calls, ["root", "left"]);
  const valid = await readRetainedPath(["root", "right", "leaf"], read, () => true);
  assert.equal(valid.states.length, 3);
  assert.equal(valid.invalid, undefined);
});

test("retained path distinguishes deletion from a temporary read failure", async () => {
  const missing = Object.assign(new Error("Missing"), { code: "playlist_not_found" });
  const unavailable = new Error("Network unavailable");
  const failedRead = (error) => async (id) => {
    if (id === "leaf") throw error;
    return { direct_child_playlist_ids: ["leaf"] };
  };
  const result = await readRetainedPath(["parent", "leaf"], failedRead(missing), () => true);
  assert.equal(result.states.length, 1);
  assert.match(result.invalid, /deleted or is unavailable/);
  await assert.rejects(readRetainedPath(["parent", "leaf"], failedRead(unavailable), () => true), unavailable);
});

test("an obsolete validation stops reading downstream playlists", async () => {
  const calls = [];
  let active = true;
  const result = await readRetainedPath(["root", "leaf"], async (id) => {
    calls.push(id);
    active = false;
    return { direct_child_playlist_ids: ["leaf"] };
  }, () => active);
  assert.equal(result, null);
  assert.deepEqual(calls, ["root"]);
});

test("source cycle copy uses structured identities, with separate indirect diagnostics", () => {
  const names = new Map([
    ["root", { playlist: { name: "Destination" } }],
    ["child", { playlist: { name: "Nested Source" } }],
  ]);
  const cycle = (...ids) => ({ code: "playlist_cycle", detail: { cycle: ids } });
  assert.deepEqual(sourceCycleMessage(cycle("root", "root"), "root", 1, names), {
    message: "A playlist cannot include itself. No selected items were added.",
  });
  assert.deepEqual(sourceCycleMessage(cycle("root", "child", "root"), "root", 2, names), {
    message: "Adding the selected playlists would create a circular reference. No selected items were added.",
    detail: "Destination → Nested Source → Destination",
  });
  assert.equal(sourceCycleMessage({ code: "playlist_integrity_error" }, "root", 1, names), null);
});

test("playlist folders sort by natural name and exact ID before missing folders and songs", () => {
  const entries = new Map([
    ["last", { playlist: { name: "Café 10" } }],
    ["a", { playlist: { name: "Cafe\u0301 02" } }],
    ["A", { playlist: { name: "CAFE 2" } }],
  ]);
  const composition = {
    direct_child_playlist_ids: ["missing", "last", "a", "A"],
    direct_track_ids: [1],
  };
  assert.deepEqual(playlistSourceRows(entries, new Map(), composition, "title", -1).map(({ key }) => key),
    ["playlist:A", "playlist:a", "playlist:last", "playlist:missing", "song:1"]);
});
