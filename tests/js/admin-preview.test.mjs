import assert from "node:assert/strict";
import test from "node:test";

import {
  createPreviewSession, previewLoad, previewReady, validPreviewRequest,
} from "../../src/who_sings_that/web/static/admin-preview.js";

const origin = "http://wst.lan:8000";
const first = { track_id: 9007199254740992n, artist: null, title: "", relative_path: "First.mp3" };
const second = { track_id: 9007199254740993n, artist: "Artist", title: "Second" };

function host() {
  const listeners = new Map();
  const opens = [];
  return {
    crypto: globalThis.crypto,
    location: { origin },
    opens,
    blocked: false,
    addEventListener(type, listener) { listeners.set(type, listener); },
    dispatch(type, data) { listeners.get(type)(data); },
    open(...args) {
      const popup = this.blocked ? null : {
        messages: [], closed: false,
        postMessage(...message) { this.messages.push(message); },
        close() { this.closed = true; },
      };
      opens.push({ args, popup });
      return popup;
    },
    ready(source, from = origin, type = previewReady) {
      this.dispatch("message", { origin: from, source, data: { type } });
    },
  };
}

test("opens synchronously, validates ready messages and sends only the most recent pending request", () => {
  const owner = host();
  const session = createPreviewSession(owner);
  assert.equal(session.request(first), true);
  const [{ args, popup }] = owner.opens;
  assert.equal(args[0], "/admin/preview");
  assert.match(args[1], /^wst-preview-[a-f0-9]{32}$/);
  assert.equal(args[2], "popup,width=440,height=220");
  session.request(second);
  owner.ready(popup, "https://other.test");
  owner.ready({}, origin);
  owner.ready(popup, origin, previewLoad);
  assert.deepEqual(popup.messages, []);
  owner.ready(popup);
  assert.deepEqual(popup.messages, [[
    { type: previewLoad, requestId: 2, trackId: "9007199254740993", title: "Second", artist: "Artist" },
    origin,
  ]]);

  session.request(first);
  assert.equal(owner.opens.length, 1);
  assert.deepEqual(popup.messages.at(-1), [
    { type: previewLoad, requestId: 3, trackId: "9007199254740992", title: "First.mp3", artist: "Unknown artist" },
    origin,
  ]);
});

test("retries a blocked opening, handles closure before ready, and closes with the owner", () => {
  const owner = host();
  const session = createPreviewSession(owner);
  owner.blocked = true;
  assert.equal(session.request(first), false);
  assert.equal(owner.opens[0].popup, null);

  owner.blocked = false;
  assert.equal(session.request(second), true);
  const abandoned = owner.opens[1].popup;
  abandoned.close();
  assert.equal(session.request(first), true);
  const replacement = owner.opens[2].popup;
  assert.equal(owner.opens[2].args[1], owner.opens[1].args[1]);
  owner.ready(abandoned);
  assert.deepEqual(replacement.messages, []);
  owner.ready(replacement);
  assert.equal(replacement.messages[0][0].trackId, "9007199254740992");
  owner.dispatch("pagehide", {});
  assert.equal(replacement.closed, true);
});

test("independent administration documents have distinct window identities", () => {
  const firstOwner = host();
  const secondOwner = host();
  createPreviewSession(firstOwner).request(first);
  createPreviewSession(secondOwner).request(first);
  assert.notEqual(firstOwner.opens[0].args[1], secondOwner.opens[0].args[1]);
  firstOwner.ready(secondOwner.opens[0].popup);
  assert.deepEqual(firstOwner.opens[0].popup.messages, []);
});

test("preview payload validation keeps exact SQLite track IDs and rejects malformed requests", () => {
  const request = {
    type: previewLoad, requestId: 1, trackId: "9223372036854775807", title: "Song", artist: "Artist",
  };
  assert.ok(validPreviewRequest(request));
  for (const trackId of ["9223372036854775808", "0001", "0", "-1", "1e2", "../song", 42, 42n]) {
    assert.equal(validPreviewRequest({ ...request, trackId }), false);
  }
  for (const fields of [{ requestId: -1 }, { requestId: "2" }, { title: {} }, { artist: null }, { type: previewReady }]) {
    assert.equal(validPreviewRequest({ ...request, ...fields }), false);
  }
  assert.equal(validPreviewRequest(null), false);
});

test("loads an associated problem media URL through the existing preview session", () => {
  const owner = host();
  const session = createPreviewSession(owner);
  const mediaUrl = "/api/admin/catalog-problems/9007199254740993/media?path=Folder%2FSong.mp3";
  const candidate = { artist: "Artist", title: "Physical file", mediaUrl };
  session.request(first);
  const [{ popup }] = owner.opens;
  owner.ready(popup);
  session.request(candidate);
  const [request, destination] = popup.messages.at(-1);
  assert.equal(destination, origin);
  assert.equal(request.requestId, 2);
  assert.equal(request.mediaUrl, mediaUrl);
  assert.equal(request.trackId, undefined);
  assert.equal(validPreviewRequest(request), true);
  assert.equal(validPreviewRequest({ ...request, trackId: "1" }), false);
  for (const url of [
    "https://other.test" + mediaUrl, "//other.test" + mediaUrl,
    "/api/admin/catalog/1/media", "/api/admin/catalog-problems/1/media",
    mediaUrl + "#fragment", mediaUrl + "&path=alternate.mp3",
    "/api/admin/catalog-problems/9223372036854775808/media?path=song.mp3",
    "/api/admin/catalog-problems/1/../2/media?path=song.mp3",
  ]) assert.equal(validPreviewRequest({ ...request, mediaUrl: url }), false, url);
  session.request(second);
  assert.equal(popup.messages.at(-1)[0].trackId, String(second.track_id));
  assert.equal(popup.messages.at(-1)[0].mediaUrl, undefined);
});
