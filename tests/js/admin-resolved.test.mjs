import assert from "node:assert/strict";
import test from "node:test";

import { matchesResolvedStatus, resolvedSongStatus } from "../../src/who_sings_that/web/static/admin-resolved.js";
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
