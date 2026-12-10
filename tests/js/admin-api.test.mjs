import assert from "node:assert/strict";
import test from "node:test";

import { AdminApiError, adminRequest } from "../../src/who_sings_that/web/static/admin-api.js";

test("the administrative client sends JSON without caching and returns the parsed body", async (t) => {
  const json = {
    name: "Empty",
    description: null,
    direct_track_ids: [],
    direct_child_playlist_ids: [],
  };
  t.mock.method(globalThis, "fetch", async (path, options) => {
    assert.equal(path, "/api/admin/playlists");
    assert.deepEqual(options, {
      method: "POST",
      cache: "no-store",
      headers: { Accept: "application/json", "Content-Type": "application/json" },
      body: JSON.stringify(json),
    });
    return Response.json({ playlist: { playlist_id: "1", name: "Empty" } }, { status: 201 });
  });
  assert.deepEqual(await adminRequest("/playlists", { method: "POST", json }), {
    playlist: { playlist_id: "1", name: "Empty" },
  });
});

test("structured deletion and editor conflicts retain their status and replacement payloads", async (t) => {
  for (const [code, field] of [
    ["playlist_deletion_conflict", "current_impact"],
    ["playlist_edit_conflict", "current_edit_state"],
  ]) {
    const detail = { code, message: "Review and confirm again.", [field]: { fingerprint: "opaque" } };
    const fetch = t.mock.method(globalThis, "fetch", async () =>
      Response.json({ detail }, { status: 409 })
    );
    await assert.rejects(adminRequest("/playlists/1"), (error) => {
      assert.ok(error instanceof AdminApiError);
      assert.equal(error.kind, "http");
      assert.equal(error.status, 409);
      assert.equal(error.code, code);
      assert.equal(error.message, detail.message);
      assert.deepEqual(error.detail, detail);
      assert.deepEqual(error.body, { detail });
      return true;
    });
    fetch.mock.restore();
  }
});

test("unstructured HTTP errors retain status and body", async (t) => {
  t.mock.method(globalThis, "fetch", async () =>
    Response.json({ detail: "Not Found" }, { status: 404 })
  );
  await assert.rejects(adminRequest("/unknown"), {
    kind: "http", status: 404, body: { detail: "Not Found" }, message: "Request failed (HTTP 404).",
  });
});

test("network errors differ from malformed or unexpected responses", async (t) => {
  const fetch = t.mock.method(globalThis, "fetch", async () => {
    throw new TypeError("Failed to fetch");
  });
  await assert.rejects(adminRequest("/playlists"), {
    kind: "network", status: null, message: "Network error while contacting the server.",
  });
  fetch.mock.mockImplementation(async () => new Response("<html>502</html>", { status: 502 }));
  await assert.rejects(adminRequest("/playlists"), {
    kind: "response", status: 502, message: "Unexpected server response (HTTP 502).",
  });
  fetch.mock.mockImplementation(async () => Response.json([]));
  await assert.rejects(adminRequest("/playlists"), { kind: "response", status: 200, body: [] });
});
