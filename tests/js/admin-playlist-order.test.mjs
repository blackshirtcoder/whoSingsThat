import assert from "node:assert/strict";
import test from "node:test";

import { sortPlaylists } from "../../src/who_sings_that/web/static/admin-playlist-order.js";
import { comparePlaylistNames } from "../../src/who_sings_that/web/static/presentation-order.js";

const wide = "9007199254740992";
const adjacent = "9007199254740993";
const entries = [
  [adjacent, "CAFÉ 02", "session 02", 2, 0, 2],
  ["b", "Lounge 10", "", 10, 2, 10],
  ["a", "Lounge 2", null, 0, 10, 0],
  [wide, "Cafe\u0301 2", "Session 2", 2, 0, 2],
  ["c", "Café 10", "Session 10", 0, 2, null],
].map(([playlist_id, name, description, direct_track_count, direct_child_playlist_count, resolved_track_count]) => ({
  playlist: { playlist_id, name, description },
  direct_track_count, direct_child_playlist_count, resolved_track_count,
}));

test("playlist columns use natural text, numeric counts, missing-last and ascending exact ties", () => {
  for (const [field, ascending, descending] of [
    ["name", [wide, adjacent, "c", "a", "b"], ["b", "a", "c", wide, adjacent]],
    ["description", [wide, adjacent, "c", "a", "b"], ["c", wide, adjacent, "a", "b"]],
    ["direct_track_count", ["c", "a", wide, adjacent, "b"], ["b", wide, adjacent, "c", "a"]],
    ["direct_child_playlist_count", [wide, adjacent, "c", "b", "a"], ["a", "c", "b", wide, adjacent]],
    ["resolved_track_count", ["a", wide, adjacent, "b", "c"], ["b", wide, adjacent, "a", "c"]],
  ]) {
    for (const [direction, expected] of [[1, ascending], [-1, descending]]) {
      assert.deepEqual(sortPlaylists(entries, field, direction).map(({ playlist }) => playlist.playlist_id), expected);
    }
  }
  assert.equal(sortPlaylists(entries)[0].playlist.name, "Cafe\u0301 2");
  assert.equal(entries[0].playlist.playlist_id, adjacent);
});

test("presentation order breaks equivalent numeric and Unicode names by exact identity", () => {
  const entries = [
    { name: "Café 10", playlist_id: "0" },
    { name: "Café 2", playlist_id: "b" },
    { name: "cafe\u0301 02", playlist_id: "a" },
    { name: "CAFE 2", playlist_id: "A" },
    { name: null, playlist_id: "!" },
  ];
  assert.deepEqual(entries.sort(comparePlaylistNames).map(({ playlist_id }) => playlist_id),
    ["A", "a", "b", "0", "!"]);
});
