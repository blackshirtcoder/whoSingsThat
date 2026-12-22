import assert from "node:assert/strict";
import test from "node:test";

import {
  WstSocketClient,
  storageKeysForTests,
} from "../../src/who_sings_that/web/static/socket-client.js";

class MemoryStorage {
  values = new Map();
  getItem(key) { return this.values.get(key) ?? null; }
  setItem(key, value) { this.values.set(key, String(value)); }
  removeItem(key) { this.values.delete(key); }
}

class FakeWebSocket {
  static OPEN = 1;
  static CLOSING = 2;
  static instances = [];

  constructor(url) {
    this.url = url;
    this.readyState = FakeWebSocket.OPEN;
    this.listeners = new Map();
    this.sent = [];
    FakeWebSocket.instances.push(this);
  }

  addEventListener(name, callback) {
    const listeners = this.listeners.get(name) ?? [];
    listeners.push(callback);
    this.listeners.set(name, listeners);
  }

  emit(name, value) {
    for (const callback of this.listeners.get(name) ?? []) callback(value);
  }

  serverMessage(message) {
    this.emit("message", { data: JSON.stringify(message) });
  }

  send(raw) { this.sent.push(JSON.parse(raw)); }
  close(code = 1000) {
    this.readyState = FakeWebSocket.CLOSING;
    this.emit("close", { code });
  }
}

function transportConnected(socket) {
  socket.serverMessage({
    version: 1,
    request_id: null,
    type: "transport_connected",
    ok: true,
    result: { connection_id: "server-generated", max_message_bytes: 4096 },
  });
}

function respond(socket, request, result = {}) {
  socket.serverMessage({
    version: 1,
    request_id: request.request_id,
    type: "result",
    ok: true,
    result,
  });
}

async function connectedClient(callbacks = {}, storage = new MemoryStorage()) {
  FakeWebSocket.instances = [];
  const client = new WstSocketClient({
    url: "ws://example/ws",
    WebSocketImpl: FakeWebSocket,
    storage,
    ...callbacks,
  });
  const connecting = client.connect();
  const socket = FakeWebSocket.instances[0];
  transportConnected(socket);
  await Promise.resolve();
  const identity = socket.sent.at(-1);
  assert.equal(identity.type, "establish_identity");
  respond(socket, identity, { browser_token: "opaque-private-browser-token" });
  await connecting;
  return { client, socket, storage };
}

test("identity token persists but is never manufactured as a connection ID", async () => {
  const { client, storage } = await connectedClient();
  assert.equal(storage.getItem(storageKeysForTests.token), "opaque-private-browser-token");
  assert.equal(client.connectionId, "server-generated");
  assert.equal(FakeWebSocket.instances[0].sent[0].payload.browser_token, undefined);
  client.disconnect();
});

test("last-used player name is a separate editable convenience", async () => {
  const { client, storage } = await connectedClient();
  client.rememberPlayerName("Alice");
  assert.equal(client.lastPlayerName, "Alice");
  assert.equal(storage.getItem(storageKeysForTests.name), "Alice");
  assert.notEqual(storage.getItem(storageKeysForTests.token), "Alice");
  client.rememberPlayerName("Eve");
  assert.equal(client.lastPlayerName, "Eve");
  client.disconnect();
});

test("command results correlate correctly even when replies are reversed", async () => {
  const { client, socket } = await connectedClient();
  const firstPromise = client.sendCommand("first", {});
  const secondPromise = client.sendCommand("second", {});
  const [first, second] = socket.sent.slice(-2);
  respond(socket, second, { order: 2 });
  respond(socket, first, { order: 1 });
  assert.deepEqual(await firstPromise, { order: 1 });
  assert.deepEqual(await secondPromise, { order: 2 });
  client.disconnect();
});

test("unsolicited state and audio commands route separately and malformed messages fail safely", async () => {
  const states = [];
  const discoveries = [];
  const audio = [];
  const issues = [];
  const { client, socket } = await connectedClient({
    onState: (payload) => states.push(payload),
    onDiscovery: (payload) => discoveries.push(payload),
    onAudioCommand: (type, payload) => audio.push([type, payload]),
    onProtocolIssue: (message) => issues.push(message),
  });
  socket.serverMessage({
    version: 1,
    request_id: null,
    type: "game_discovery",
    payload: { active_game_exists: true, joinable: true, state: "lobby" },
  });
  socket.serverMessage({
    version: 1,
    request_id: null,
    type: "state_snapshot",
    payload: { game_session_id: "game", previous_game_session_id: null, revision: 2, state: "LOBBY" },
  });
  socket.serverMessage({
    version: 1,
    request_id: null,
    type: "prepare_audio",
    payload: { preparation_id: "opaque" },
  });
  socket.emit("message", { data: "not-json" });
  assert.equal(states.length, 1);
  assert.equal(discoveries.length, 1);
  assert.equal(audio[0][0], "prepare_audio");
  assert.match(issues.at(-1), /non-JSON/);
  client.disconnect();
});

test("remembered membership reconnects after identity and does not expose the token", async () => {
  const storage = new MemoryStorage();
  storage.setItem(storageKeysForTests.token, "remembered-browser-token");
  storage.setItem(storageKeysForTests.game, "11111111-1111-4111-8111-111111111111");
  FakeWebSocket.instances = [];
  const client = new WstSocketClient({
    url: "ws://example/ws",
    WebSocketImpl: FakeWebSocket,
    storage,
  });
  const connecting = client.connect();
  const socket = FakeWebSocket.instances[0];
  transportConnected(socket);
  await Promise.resolve();
  const identity = socket.sent.at(-1);
  assert.equal(identity.payload.browser_token, "remembered-browser-token");
  respond(socket, identity, { browser_token: "remembered-browser-token" });
  await Promise.resolve();
  await Promise.resolve();
  const reconnect = socket.sent.at(-1);
  assert.equal(reconnect.type, "reconnect");
  assert.deepEqual(reconnect.payload, {
    game_session_id: "11111111-1111-4111-8111-111111111111",
  });
  respond(socket, reconnect, { game_session_id: reconnect.payload.game_session_id });
  await connecting;
  client.disconnect();
});

test("replacement closes locally without an automatic reconnect loop", async () => {
  const timers = [];
  const losses = [];
  const issues = [];
  const { client, socket } = await connectedClient({
    setTimer: (callback, delay) => {
      timers.push({ callback, delay });
      return timers.length;
    },
    clearTimer: () => {},
    onConnectionLost: (loss) => losses.push(loss),
    onProtocolIssue: (message) => issues.push(message),
  });
  socket.emit("close", { code: 4001 });
  assert.equal(losses.length, 1);
  assert.equal(timers.length, 0);
  assert.match(issues.at(-1), /replaced/);
  client.disconnect();
});

test("unexpected closure restores membership automatically after backoff", async () => {
  const timers = [];
  const losses = [];
  const { client, socket } = await connectedClient({
    setTimer: (callback, delay) => {
      timers.push({ callback, delay });
      return timers.length;
    },
    clearTimer: () => {},
    onConnectionLost: (loss) => losses.push(loss),
    resumeCurrentPlayer: true,
  });
  const pending = client.sendCommand("select_playlist", { playlist_id: "favorites" });
  socket.emit("close", { code: 1006 });
  await assert.rejects(pending, /closed/);
  assert.deepEqual(losses, [{ explicit: false, code: 1006 }]);
  assert.equal(timers[0].delay, 500);
  timers[0].callback();
  assert.equal(FakeWebSocket.instances.length, 2);
  const retry = client.socket;
  transportConnected(retry);
  respond(retry, retry.sent[0], { browser_token: client.browserToken, display_name: "Returning Host" });
  await new Promise(setImmediate);
  assert.equal(retry.sent[1].type, "resume_player");
  retry.serverMessage({
    version: 1, request_id: null, type: "state_snapshot",
    payload: {
      active: true, game_session_id: "original-game", previous_game_session_id: null,
      revision: 4, selected_playlist_ids: ["favorites"],
    },
  });
  respond(retry, retry.sent[1], { game_session_id: "original-game" });
  await client._connectPromise;
  assert.equal(client.connected, true);
  assert.equal(client.socket, retry);
  assert.deepEqual(client.latestState.selected_playlist_ids, ["favorites"]);
  assert.deepEqual(retry.sent.map(({ type }) => type), ["establish_identity", "resume_player"]);
  assert.equal(timers.length, 1);
  client.disconnect();
});

test("ordinary retry failures keep the four-attempt backoff limit", async () => {
  const timers = [];
  const issues = [];
  const { client, socket } = await connectedClient({
    setTimer: (fire, delay) => timers.push({ fire, delay }),
    clearTimer: () => {},
    onProtocolIssue: (message) => issues.push(message),
  });
  socket.close(1006);
  for (const [index, delay] of [500, 1000, 2000, 4000].entries()) {
    assert.equal(timers[index].delay, delay);
    timers[index].fire();
    client.socket.close(1006);
    await new Promise(setImmediate);
  }
  assert.equal(timers.length, 4);
  assert.equal(FakeWebSocket.instances.length, 5);
  assert.equal(client.state, "disconnected");
  assert.deepEqual(issues, ["Automatic reconnect stopped after four attempts."]);
  client.disconnect();
});

for (const phase of ["identity", "membership", "pending retry"]) {
  test(`replacement during automatic recovery (${phase}) is terminal and explicit Connect succeeds`, async () => {
    const timers = [];
    const cleared = [];
    const losses = [];
    const issues = [];
    const { client, socket } = await connectedClient({
      resumeCurrentPlayer: true,
      setTimer: (callback) => timers.push(callback),
      clearTimer: (id) => cleared.push(id),
      onConnectionLost: (loss) => losses.push(loss),
      onProtocolIssue: (message) => issues.push(message),
    });
    const token = client.browserToken;
    socket.close(1006);
    timers[0]();
    const recovering = client.socket;
    const rejected = assert.rejects(client._connectPromise, /replaced|connection failed/i);
    if (phase === "pending retry") {
      recovering.emit("error", {});
      await rejected;
      await new Promise(setImmediate);
      assert.equal(timers.length, 2);
    } else {
      transportConnected(recovering);
      if (phase === "membership") {
        respond(recovering, recovering.sent[0], { browser_token: token, display_name: "Host" });
        await new Promise(setImmediate);
        assert.equal(recovering.sent[1].type, "resume_player");
      }
    }

    recovering.close(4001);
    await rejected;
    await new Promise(setImmediate);
    assert.deepEqual(losses, [{ explicit: false, code: 1006 }, { explicit: false, code: 4001 }]);
    assert.match(issues.at(-1), /replaced/);
    assert.equal(client.state, "disconnected");
    assert.equal(timers.length, phase === "pending retry" ? 2 : 1);
    assert.deepEqual(cleared, phase === "pending retry" ? [2] : []);
    for (const fire of timers) fire();
    assert.equal(FakeWebSocket.instances.length, 2);

    const explicit = client.connect();
    const current = client.socket;
    // Exercise callbacks that were already queued when the old socket closed.
    for (const fire of timers) fire();
    recovering.emit("close", { code: 1006 });
    if (recovering.sent.length) {
      respond(recovering, recovering.sent.at(-1), { browser_token: "obsolete" });
    }
    assert.equal(client.connect(), explicit);
    assert.equal(client.socket, current);
    transportConnected(current);
    respond(current, current.sent[0], { browser_token: token, display_name: "Host" });
    await new Promise(setImmediate);
    respond(current, current.sent[1], { game_session_id: "current-game" });
    await explicit;
    assert.equal(client.connected, true);
    assert.equal(client.browserToken, token);
    assert.equal(FakeWebSocket.instances.length, 3);
    client.disconnect();
  });
}

test("a resolved identity and closing handshake cannot mutate an immediate explicit connection", async () => {
  const { client, socket } = await connectedClient();
  socket.close(4001);
  const first = client.connect();
  const replaced = client.socket;
  transportConnected(replaced);
  respond(replaced, replaced.sent[0], { browser_token: "obsolete-token", display_name: "Obsolete" });
  replaced.close(4001);
  const current = client.connect();
  const currentSocket = client.socket;
  await assert.rejects(first, /replaced/);
  assert.equal(client.connect(), current);
  assert.equal(client.browserToken, "opaque-private-browser-token");
  assert.equal(client.playerName, null);
  transportConnected(currentSocket);
  respond(currentSocket, currentSocket.sent[0], { browser_token: "current-token" });
  await current;
  assert.equal(client.socket, currentSocket);
  client.disconnect();
});

test("a failed explicit close leaves the connected socket usable", async () => {
  const losses = [];
  const { client, socket } = await connectedClient({
    onConnectionLost: (loss) => losses.push(loss),
  });
  const close = socket.close.bind(socket);
  socket.close = () => { throw new Error("close failed"); };
  assert.throws(() => client.disconnect(), /close failed/);
  assert.equal(client.connected, true);
  assert.deepEqual(losses, []);

  const command = client.sendCommand("still_connected");
  respond(socket, socket.sent.at(-1), { accepted: true });
  assert.deepEqual(await command, { accepted: true });
  socket.close = close;
  client.disconnect();
  assert.equal(client.connected, false);
  assert.deepEqual(losses, [{ explicit: true, code: 1000 }]);
});

test("production resumes by recognized browser identity without sending a saved game ID", async () => {
  const storage = new MemoryStorage();
  storage.setItem(storageKeysForTests.token, "same-running-server-token");
  storage.setItem(storageKeysForTests.game, "previous-game");
  const client = new WstSocketClient({
    url: "ws://example/ws", WebSocketImpl: FakeWebSocket, storage, resumeCurrentPlayer: true,
  });
  const connecting = client.connect();
  assert.equal(client.connect(), connecting);
  const socket = client.socket;
  transportConnected(socket);
  const identity = socket.sent[0];
  assert.deepEqual(identity.payload, { browser_token: "same-running-server-token" });
  respond(socket, identity, { browser_token: "same-running-server-token", display_name: "Alice" });
  await new Promise(setImmediate);
  assert.equal(socket.sent[1].type, "resume_player");
  assert.deepEqual(socket.sent[1].payload, {});
  respond(socket, socket.sent[1], { game_session_id: "new-game", display_name: "Alice" });
  await connecting;
  assert.equal(client.playerName, "Alice");
  assert.equal(client.rememberedGameId, null);
  client.disconnect();
});

test("an unrecognized server-run token leaves the remembered name available for editing", async () => {
  const storage = new MemoryStorage();
  storage.setItem(storageKeysForTests.token, "old-server-token");
  storage.setItem(storageKeysForTests.game, "old-game");
  storage.setItem(storageKeysForTests.name, "Alice");
  const client = new WstSocketClient({
    url: "ws://example/ws", WebSocketImpl: FakeWebSocket, storage, resumeCurrentPlayer: true,
  });
  const connecting = client.connect();
  const socket = client.socket;
  transportConnected(socket);
  respond(socket, socket.sent[0], { browser_token: "new-server-token", display_name: null });
  await connecting;
  assert.equal(socket.sent.length, 1);
  assert.equal(client.playerName, null);
  assert.equal(client.browserToken, "new-server-token");
  assert.equal(client.lastPlayerName, "Alice");
  assert.equal(client.rememberedGameId, null);
  client.disconnect();
});

test("state delivery rejects revision regressions and stale games on the same socket", async () => {
  const states = [];
  const issues = [];
  const { client, socket } = await connectedClient({
    onState: (payload) => states.push(payload),
    onProtocolIssue: (message) => issues.push(message),
  });
  const first = "11111111-1111-4111-8111-111111111111";
  const second = "22222222-2222-4222-8222-222222222222";
  function state(type, gameId, revision, active = true, predecessor = null) {
    socket.serverMessage({
      version: 1,
      request_id: null,
      type,
      payload: { game_session_id: gameId, revision, active, previous_game_session_id: predecessor },
    });
  }
  state("state_snapshot", first, 3);
  state("state_update", first, 2);
  state("state_snapshot", first, 2);
  state("state_update", first, 3);
  state("state_update", undefined, 4);
  state("state_update", first, "4");
  state("state_update", first, 4, false);
  state("state_update", first, 5);
  state("state_update", second, 2);
  state("state_snapshot", second, 1, true, first);
  state("state_snapshot", first, 6);
  state("state_update", first, 7, false);
  state("state_update", second, 2);
  assert.deepEqual(states.map(({ game_session_id, revision }) => [game_session_id, revision]), [
    [first, 3], [first, 4], [second, 1], [second, 2],
  ]);
  assert.equal(client.latestState, states.at(-1));
  assert.equal(issues.length, 2);
  client.disconnect();
});

test("ordered membership snapshots reject delayed state from any earlier game with bounded records", async () => {
  const states = [];
  const { client, socket } = await connectedClient({ onState: (state) => states.push(state) });
  const captures = [];
  let previousGameId = null;
  let maxRetainedIds = 0;
  for (let index = 1; index <= 40; index++) {
    const snapshot = {
      version: 1, request_id: null, type: "state_snapshot",
      payload: {
        game_session_id: `game-${index}`, previous_game_session_id: previousGameId,
        revision: 1, active: true, state: "lobby",
      },
    };
    const terminal = {
      ...snapshot,
      payload: { ...snapshot.payload, revision: 4, active: false, state: "no_game" },
    };
    socket.serverMessage(snapshot);
    assert.equal(states.at(-1).game_session_id, snapshot.payload.game_session_id);
    socket.serverMessage(terminal);
    assert.equal(states.at(-1).active, false);
    captures.push(snapshot, terminal);
    for (const old of captures) {
      socket.serverMessage(old);
      socket.serverMessage({ ...old, type: "state_update" });
    }
    assert.equal(states.length, index * 2);
    const retained = new Set([
      client.latestState.game_session_id, client.latestState.previous_game_session_id,
    ].filter(Boolean));
    maxRetainedIds = Math.max(maxRetainedIds, retained.size);
    assert.equal(client._retiredGameIds, undefined);
    previousGameId = snapshot.payload.game_session_id;
  }
  assert.equal(maxRetainedIds, 2);
  client.disconnect();
  assert.equal(client.latestState, null);
});
