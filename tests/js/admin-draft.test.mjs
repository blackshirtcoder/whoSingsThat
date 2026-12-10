import assert from "node:assert/strict";
import test from "node:test";

import { DraftResolution, PlaylistDraft } from "../../src/who_sings_that/web/static/admin-draft.js";

test("new drafts have empty membership and no saved identity or fingerprint", () => {
  const draft = new PlaylistDraft(null);
  assert.equal(draft.id, null);
  assert.equal(draft.expectedFingerprint, null);
  assert.equal(draft.dirty, false);
  assert.equal(draft.undoCount, 0);
  assert.equal(draft.redoCount, 0);
  assert.equal(draft.undoMembership(), false);
  assert.equal(draft.redoMembership(), false);
  assert.deepEqual(draft.composition(), {
    name: "", description: null, direct_track_ids: [], direct_child_playlist_ids: [],
  });
});

test("working sets are independent of saved state and dirty comparison ignores ordering", () => {
  const saved = {
    playlist: { playlist_id: "root", name: "Root", description: "" },
    fingerprint: "opaque",
    direct_track_ids: [1, 2],
    direct_child_playlist_ids: ["child"],
  };
  const draft = new PlaylistDraft(saved);
  assert.equal(draft.changeMembership({ addTracks: [2] }), false);
  draft.changeMembership({ removeTracks: [1] });
  assert.equal(draft.dirty, true);
  draft.changeMembership({ addTracks: [1] });
  assert.equal(draft.dirty, false);
  draft.name = " root ";
  assert.equal(draft.dirty, true);
  assert.equal(draft.composition().name, " root ");
  draft.name = "Root";
  draft.description = "New";
  assert.equal(draft.dirty, true);
  draft.description = "";
  draft.changeMembership({ removeChildren: ["child"] });
  assert.equal(draft.dirty, true);
  draft.changeMembership({ addChildren: ["child"] });
  assert.equal(draft.dirty, false);
  assert.deepEqual(draft.composition("Copy"), {
    name: "Copy", description: "", direct_track_ids: [2, 1], direct_child_playlist_ids: ["child"],
  });
  assert.deepEqual(saved.direct_track_ids, [1, 2]);
  assert.equal(draft.expectedFingerprint, "opaque");
});

test("one mixed membership edit has one reversible entry and preserves exact SQLite identities", () => {
  const first = 9007199254740992n;
  const second = 9007199254740993n;
  const draft = new PlaylistDraft({
    playlist: { playlist_id: "root", name: "Root", description: null },
    fingerprint: "saved",
    direct_track_ids: [first, second],
    direct_child_playlist_ids: ["original"],
  });
  assert.equal(draft.changeMembership({
    removeTracks: [first], addTracks: [1, 2, 2], removeChildren: ["original"], addChildren: ["new"],
  }), true);
  assert.deepEqual(draft.members(), { direct_track_ids: [second, 1, 2], direct_child_playlist_ids: ["new"] });
  assert.equal(draft.undoCount, 1);
  assert.equal(draft.redoCount, 0);
  assert.equal(draft.hasTrack(first), false);
  assert.equal(draft.hasTrack(second), true);
  draft.name = "Renamed";
  assert.equal(draft.undoMembership(), true);
  assert.deepEqual(draft.members(), { direct_track_ids: [first, second], direct_child_playlist_ids: ["original"] });
  assert.equal(draft.name, "Renamed");
  assert.equal(draft.dirty, true);
  draft.name = "Root";
  assert.equal(draft.dirty, false);
  assert.equal(draft.expectedFingerprint, "saved");
  assert.equal(draft.undoCount, 0);
  assert.equal(draft.redoCount, 1);
  assert.equal(draft.changeMembership({ removeTracks: [first], addTracks: [first] }), false);
  assert.equal(draft.changeMembership({ removeChildren: ["absent"] }), false);
  assert.equal(draft.redoCount, 1);
  assert.equal(draft.redoMembership(), true);
  assert.deepEqual(draft.members(), { direct_track_ids: [second, 1, 2], direct_child_playlist_ids: ["new"] });
  draft.undoMembership();
  draft.changeMembership({ addChildren: ["different"] });
  assert.equal(draft.redoCount, 0);
  assert.equal(draft.redoMembership(), false);
  assert.equal(draft.undoCount, 1);
});

test("the newest 50 operations can be undone and redone in sequence", () => {
  const draft = new PlaylistDraft(null);
  for (let id = 1; id <= 51; id += 1) draft.changeMembership({ addTracks: [id] });
  assert.equal(draft.undoCount, 50);
  for (let id = 51; id >= 2; id -= 1) {
    assert.equal(draft.undoMembership(), true);
    assert.equal(draft.hasTrack(id), false);
  }
  assert.equal(draft.undoMembership(), false);
  assert.equal(draft.redoCount, 50);
  assert.deepEqual(draft.members().direct_track_ids, [1]);
  for (let id = 2; id <= 51; id += 1) {
    assert.equal(draft.redoMembership(), true);
    assert.equal(draft.hasTrack(id), true);
  }
  assert.equal(draft.redoMembership(), false);
  assert.equal(draft.undoCount, 50);
  assert.equal(draft.trackCount, 51);
});

test("draft resolution accepts only the latest request and retains provenance", async () => {
  const resolution = new DraftResolution();
  const old = Promise.withResolvers();
  const next = Promise.withResolvers();
  const updates = [];
  const update = () => updates.push(resolution.status);
  const oldRead = resolution.read(() => old.promise, update);
  const nextRead = resolution.read(() => next.promise, update);
  const data = { resolved_track_count: 1, tracks: [{ is_direct: true, inherited_from_child_ids: ["child"] }] };
  next.resolve(data);
  await nextRead;
  old.reject(new Error("obsolete"));
  await oldRead;
  assert.equal(resolution.result, data);
  assert.deepEqual(updates, ["pending", "pending", "ready"]);
  const error = new Error("failed");
  await resolution.read(() => Promise.reject(error), update);
  assert.equal(resolution.status, "unavailable");
  assert.equal(resolution.error, error);
  assert.equal(resolution.result, null);

  const closing = Promise.withResolvers();
  const closingRead = resolution.read(() => closing.promise, update);
  resolution.invalidate();
  closing.resolve(data);
  await closingRead;
  assert.equal(resolution.result, null);
  assert.deepEqual(updates, ["pending", "pending", "ready", "pending", "unavailable", "pending"]);
});
