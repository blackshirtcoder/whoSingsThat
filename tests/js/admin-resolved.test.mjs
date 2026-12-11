import assert from "node:assert/strict";
import test from "node:test";

import { matchesResolvedStatus, resolvedMembership, resolvedSongStatus } from "../../src/who_sings_that/web/static/admin-resolved.js";
import { naturalSongOrder, sortSongs } from "../../src/who_sings_that/web/static/admin-song-query.js";

function status(fields = {}) {
  return resolvedSongStatus({ enabled: true, media_status: "valid", problems: [], ...fields });
}

test("resolved catalog statuses distinguish available, unknown and metadata review", () => {
  const available = status({ duration_seconds: 1 });
  assert.equal(available.label, "Available in catalog");
  assert.equal(matchesResolvedStatus({ status: available }, "available"), true);
  const unknown = status({ media_status: undefined });
  assert.equal(unknown.label, "Availability unknown");
  assert.equal(matchesResolvedStatus({ status: unknown }, "available"), false);
  assert.equal(matchesResolvedStatus({ status: unknown }, "media"), false);
  const review = status({ problems: [{ code: "metadata_unreadable" }] });
  assert.equal(review.label, "Available in catalog · Metadata needs review");
  assert.equal(matchesResolvedStatus({ status: review }, "available"), true);
  assert.equal(matchesResolvedStatus({ status: review }, "media"), false);
});

test("recorded media states and codes preserve overlapping disabled and problem categories", () => {
  for (const [media_status, code, label] of [
    ["missing", "file_missing", "Missing"],
    ["unreadable", "file_unreadable", "Inaccessible"],
    ["invalid", "invalid_mp3", "Invalid MP3"],
  ]) {
    assert.equal(status({ media_status }).label, label);
    const disabled = status({ enabled: false, problems: [{ code }] });
    assert.equal(disabled.label, `Disabled · ${label}`);
    assert.equal(matchesResolvedStatus({ status: disabled }, "all"), true);
    assert.equal(matchesResolvedStatus({ status: disabled }, "available"), false);
    assert.equal(matchesResolvedStatus({ status: disabled }, "disabled"), true);
    assert.equal(matchesResolvedStatus({ status: disabled }, "media"), true);
  }
});

test("resolved sorting uses natural metadata, numeric status and exact ID tie-breakers", () => {
  const first = 9007199254740992n;
  const second = first + 1n;
  const songs = [
    { track_id: 3, artist: "Älva 10", title: "Song", status_order: 0 },
    { track_id: second, artist: "alva 2", title: "Song", status_order: 6 },
    { track_id: first, artist: "Alva 2", title: "Song", status_order: 6 },
    { track_id: 4, artist: null, title: "Song", status_order: 2 },
  ];
  const sortIds = (key, direction) =>
    sortSongs(songs, key, direction, naturalSongOrder).map(({ track_id }) => track_id);
  assert.deepEqual(sortIds("artist", 1), [first, second, 3, 4]);
  assert.deepEqual(sortIds("artist", -1), [3, first, second, 4]);
  assert.deepEqual(sortIds("status_order", 1), [3, 4, first, second]);
  assert.deepEqual(sortIds("status_order", -1), [first, second, 4, 3]);
});

const child = (playlist_id, name) => ({ playlist: { playlist_id, name } });
const membership = (track_id, is_direct, ...inherited_from_child_ids) => ({
  track: { track_id }, is_direct, inherited_from_child_ids,
});

test("membership uses exact IDs, sorts each contribution, and counts each track once per source", () => {
  const first = 2n ** 60n;
  const children = [child("9007199254740993", "Alpha"), child("zero", "Zed"), child("9007199254740992", "alpha")];
  const tracks = [
    membership(first, true),
    membership(first + 1n, false, "9007199254740993"),
    membership(first + 2n, true, "9007199254740993", "9007199254740992", "9007199254740993"),
  ];
  const { legend, byTrack } = resolvedMembership({ direct_children: children, tracks });
  assert.deepEqual(legend.map(({ label, count }) => [label, count]),
    [["Direct membership", 2], ["alpha", 1], ["Alpha", 2], ["Zed", 0]]);
  assert.deepEqual([...byTrack], [
    [first, [legend[0]]], [first + 1n, [legend[2]]], [first + 2n, legend.slice(0, 3)],
  ]);
  assert.deepEqual(resolvedMembership({ direct_children: [...children].reverse(), tracks }).legend, legend);
});

test("palette cycles without collapsing contributing children or using reserved gray", () => {
  const children = Array.from({ length: 17 }, (_, i) => child(String(i), `Child ${String(i).padStart(2, "0")}`));
  const { legend, byTrack } = resolvedMembership({
    direct_children: children,
    tracks: [membership(1, false, ...children.map(({ playlist }) => playlist.playlist_id))],
  });
  const colors = legend.map(({ color }) => color);
  assert.equal(colors[0], "#808080");
  assert.equal(new Set(colors.slice(0, 16)).size, 16);
  assert.deepEqual(colors.slice(16), colors.slice(1, 3));
  assert.deepEqual(byTrack.get(1), legend.slice(1));
  assert.equal(legend[0].count, 0);
  assert(legend.slice(1).every(({ count }) => count === 1));
  assert.deepEqual(resolvedMembership({ direct_children: [], tracks: [] }).legend, [legend[0]]);
});
