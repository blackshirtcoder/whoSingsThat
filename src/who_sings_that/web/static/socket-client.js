const PROTOCOL_VERSION = 1;
const TOKEN_STORAGE_KEY = "wst.browserToken.v1";
const GAME_STORAGE_KEY = "wst.gameSessionId.v1";
const NAME_STORAGE_KEY = "wst.lastPlayerName.v1";
const AUDIO_COMMANDS = new Set(["prepare_audio", "play_audio", "stop_audio"]);

/** WebSocket transport, identity, and membership synchronization. */
export class WstSocketClient {
  constructor({
    url,
    WebSocketImpl = globalThis.WebSocket,
    storage = globalThis.localStorage,
    setTimer = globalThis.setTimeout.bind(globalThis),
    clearTimer = globalThis.clearTimeout.bind(globalThis),
    onStatus = () => {},
    onState = () => {},
    onDiscovery = () => {},
    onGameEvent = () => {},
    onAudioCommand = () => {},
    onProtocolIssue = () => {},
    onConnectionLost = () => {},
    onIdentity = () => {},
    resumeCurrentPlayer = false,
  }) {
    this.url = url;
    this.WebSocketImpl = WebSocketImpl;
    this.storage = storage;
    this.resumeCurrentPlayer = resumeCurrentPlayer;
    this.playerName = null;
    this._setTimer = setTimer;
    this._clearTimer = clearTimer;
    this._callbacks = {
      onStatus,
      onState,
      onDiscovery,
      onGameEvent,
      onAudioCommand,
      onProtocolIssue,
      onConnectionLost,
      onIdentity,
    };
    this.socket = null;
    this.connectionId = null;
    this.state = "disconnected";
    this.latestState = null;
    this._generation = 0;
    this._requestSequence = 0;
    this._pending = new Map();
    this._explicitlyClosed = true;
    this._retryAttempt = 0;
    this._retryTimer = null;
    this._connectPromise = null;
    this._rejectConnect = null;
  }

  get browserToken() {
    return this.storage.getItem(TOKEN_STORAGE_KEY);
  }

  get rememberedGameId() {
    return this.storage.getItem(GAME_STORAGE_KEY);
  }

  get connected() {
    return this.state === "connected" && this.socket?.readyState === this.WebSocketImpl.OPEN;
  }

  get lastPlayerName() {
    return this.storage.getItem(NAME_STORAGE_KEY) ?? "";
  }

  connect() {
    if (this._connectPromise) return this._connectPromise;
    if (this.connected) return Promise.resolve();
    this._explicitlyClosed = false;
    this._clearRetry();
    this._retryAttempt = 0;
    return this._startConnection();
  }

  _startConnection() {
    const generation = ++this._generation;
    let resolveConnect;
    let rejectConnect;
    const promise = new Promise((resolve, reject) => {
      resolveConnect = resolve;
      rejectConnect = reject;
    }).finally(() => {
      if (this._connectPromise === promise) {
        this._connectPromise = null;
        this._rejectConnect = null;
      }
    });
    this._connectPromise = promise;
    this._rejectConnect = rejectConnect;
    let socket;
    try {
      socket = new this.WebSocketImpl(this.url);
    } catch (error) {
      this._setStatus("disconnected");
      rejectConnect(error);
      return promise;
    }
    this.socket = socket;
    socket.addEventListener("message", (event) => {
      this._handleMessage(event.data, generation, resolveConnect, rejectConnect);
    });
    socket.addEventListener("error", () => {
      if (generation === this._generation && this.state === "connecting") {
        rejectConnect(new Error("WebSocket connection failed."));
      }
    });
    socket.addEventListener("close", (event) => {
      this._handleClose(event, generation);
    });
    this._setStatus("connecting");
    return promise;
  }

  disconnect() {
    const socket = this.socket;
    const generation = this._generation;
    ++this._generation;
    try {
      if (socket && socket.readyState < this.WebSocketImpl.CLOSING) socket.close(1000);
    } catch (error) {
      this._generation = generation;
      throw error;
    }
    this._explicitlyClosed = true;
    this._clearRetry();
    const error = new Error("WebSocket disconnected.");
    this._abortConnect(error);
    this._rejectPending(error);
    this.socket = null;
    this.connectionId = null;
    this.latestState = null;
    this._setStatus("disconnected");
    this._callbacks.onConnectionLost({ explicit: true, code: 1000 });
  }

  async sendCommand(type, payload = {}) {
    if (!this.connected) throw new Error("WebSocket is not connected.");
    const requestId = `web-${Date.now().toString(36)}-${++this._requestSequence}`;
    const response = new Promise((resolve, reject) => {
      this._pending.set(requestId, { resolve, reject, type });
    });
    try {
      this.socket.send(
        JSON.stringify({
          version: PROTOCOL_VERSION,
          request_id: requestId,
          type,
          payload,
        }),
      );
    } catch (error) {
      this._pending.delete(requestId);
      throw error;
    }
    return response;
  }

  rememberMembership(gameSessionId) {
    if (typeof gameSessionId !== "string" || gameSessionId.length === 0) return;
    if (!this.resumeCurrentPlayer) this.storage.setItem(GAME_STORAGE_KEY, gameSessionId);
  }

  forgetMembership() {
    this.storage.removeItem(GAME_STORAGE_KEY);
  }

  rememberPlayerName(displayName) {
    if (typeof displayName !== "string" || displayName.length === 0) return;
    this.playerName = displayName;
    this.storage.setItem(NAME_STORAGE_KEY, displayName);
  }

  async _handleMessage(raw, generation, resolveConnect, rejectConnect) {
    if (generation !== this._generation) return;
    let message;
    try {
      message = JSON.parse(raw);
    } catch {
      this._callbacks.onProtocolIssue("Ignored non-JSON WebSocket message.");
      return;
    }
    if (!message || typeof message !== "object" || message.version !== PROTOCOL_VERSION) {
      this._callbacks.onProtocolIssue("Ignored an invalid protocol envelope.");
      return;
    }

    if (message.type === "transport_connected") {
      const connectionId = message.result?.connection_id;
      if (typeof connectionId !== "string") {
        rejectConnect(new Error("Server did not provide a transport connection ID."));
        return;
      }
      this.connectionId = connectionId;
      // Transport is now writable; public status remains "connecting" until
      // identity establishment and optional membership restoration complete.
      this.state = "connected";
      try {
        await this._establishAndRestore(generation);
        if (generation !== this._generation) return;
        this._retryAttempt = 0;
        this._setStatus("connected");
        resolveConnect();
      } catch (error) {
        if (generation !== this._generation) return;
        rejectConnect(error);
        this._callbacks.onProtocolIssue(publicError(error));
      }
      return;
    }

    if (message.type === "result") {
      const pending = this._pending.get(message.request_id);
      if (!pending) {
        this._callbacks.onProtocolIssue("Received an uncorrelated command result.");
        return;
      }
      this._pending.delete(message.request_id);
      if (message.ok === true) pending.resolve(message.result ?? {});
      else {
        const error = new CommandError(
          message.error?.code ?? "command_failed",
          message.error?.message ?? "The server rejected the command.",
        );
        if (this.resumeCurrentPlayer && error.code === "duplicate_player_name"
          && ["join_game", "resume_player"].includes(pending.type)) {
          // Use editable name entry while keeping the remembered name as its prefill.
          this.playerName = null;
        }
        pending.reject(error);
      }
      return;
    }

    if (message.request_id !== null) {
      this._callbacks.onProtocolIssue("Ignored an unsolicited message with a request ID.");
      return;
    }
    if (message.type === "state_snapshot" || message.type === "state_update") {
      const payload = message.payload;
      if (typeof payload?.game_session_id !== "string" || !payload.game_session_id
        || !Number.isSafeInteger(payload.revision) || payload.revision < 1) {
        this._callbacks.onProtocolIssue("Ignored an invalid state message.");
        return;
      }
      const previous = this.latestState;
      if (payload.game_session_id !== previous?.game_session_id) {
        // The sender delivers closure before the next game's membership snapshot.
        // Each new game names that predecessor on this socket (null for the first).
        if (message.type !== "state_snapshot" || (previous && previous.active !== false)
          || payload.previous_game_session_id !== (previous?.game_session_id ?? null)) return;
      } else if (previous.active === false || payload.revision < previous.revision
        || (payload.revision === previous.revision && message.type === "state_update")) {
        return;
      }
      this.latestState = payload;
      this._callbacks.onState(payload, message.type);
      return;
    }
    if (message.type === "game_discovery") {
      if (!message.payload || typeof message.payload !== "object") {
        this._callbacks.onProtocolIssue("Ignored an invalid game discovery message.");
        return;
      }
      this._callbacks.onDiscovery(message.payload);
      return;
    }
    if (message.type === "game_event") {
      this._callbacks.onGameEvent(message.payload ?? {});
      return;
    }
    if (AUDIO_COMMANDS.has(message.type)) {
      if (!message.payload || typeof message.payload !== "object") {
        this._callbacks.onProtocolIssue(`Ignored invalid ${message.type}.`);
        return;
      }
      this._callbacks.onAudioCommand(message.type, message.payload);
      return;
    }
    this._callbacks.onProtocolIssue("Ignored an unknown unsolicited message type.");
  }

  async _establishAndRestore(generation) {
    const token = this.browserToken;
    const identity = await this.sendCommand(
      "establish_identity",
      token ? { browser_token: token } : {},
    );
    if (generation !== this._generation) return;
    if (typeof identity.browser_token !== "string") {
      throw new Error("Server identity response was invalid.");
    }
    this.storage.setItem(TOKEN_STORAGE_KEY, identity.browser_token);
    this.playerName = null;
    if (typeof identity.display_name === "string") this.rememberPlayerName(identity.display_name);
    this._callbacks.onIdentity(identity);
    if (generation !== this._generation) return;

    if (this.resumeCurrentPlayer) {
      this.forgetMembership();
      if (!this.playerName) return;
      try {
        await this.sendCommand("resume_player");
      } catch (error) {
        if (generation !== this._generation) return;
        if (!(error instanceof CommandError)
          || !["duplicate_player_name", "illegal_state", "game_unavailable", "wrong_game"].includes(error.code)) throw error;
        this._callbacks.onProtocolIssue(publicError(error));
      }
      return;
    }

    const gameId = this.rememberedGameId;
    if (!gameId) return;
    try {
      const result = await this.sendCommand("reconnect", { game_session_id: gameId });
      if (generation !== this._generation) return;
      this.rememberMembership(result.game_session_id ?? gameId);
    } catch (error) {
      if (generation !== this._generation) return;
      if (error instanceof CommandError && ["wrong_game", "invalid_membership"].includes(error.code)) {
        this.forgetMembership();
        return;
      }
      throw error;
    }
  }

  _handleClose(event, generation) {
    if (generation !== this._generation) return;
    const closedGeneration = ++this._generation;
    const explicit = this._explicitlyClosed;
    const replaced = event.code === 4001;
    if (replaced) {
      this._explicitlyClosed = true;
      this._clearRetry();
    }
    const replacementMessage = "This browser connection was replaced by another connection.";
    this._abortConnect(new Error(replaced ? replacementMessage : "WebSocket closed during connection."));
    this.socket = null;
    this.connectionId = null;
    this.latestState = null;
    this._rejectPending(new Error("WebSocket connection closed."));
    this._setStatus(this._retryTimer === null ? "disconnected" : "reconnecting");
    if (closedGeneration !== this._generation) return;
    this._callbacks.onConnectionLost({
      explicit,
      code: event.code,
    });
    if (closedGeneration !== this._generation) return;
    if (replaced) {
      this._callbacks.onProtocolIssue(replacementMessage);
    } else if (!this._explicitlyClosed && this._retryTimer === null) {
      this._scheduleReconnect();
    }
  }

  _scheduleReconnect() {
    if (this._retryAttempt >= 4 || this._retryTimer !== null) {
      if (this._retryAttempt >= 4) {
        this._callbacks.onProtocolIssue("Automatic reconnect stopped after four attempts.");
      }
      return;
    }
    const delay = 500 * 2 ** this._retryAttempt;
    this._retryAttempt += 1;
    const retry = { timer: null };
    this._retryTimer = retry;
    retry.timer = this._setTimer(() => {
      if (this._retryTimer !== retry) return;
      this._retryTimer = null;
      const generation = this._generation + 1;
      this._startConnection().catch(() => {
        if (generation === this._generation && !this._explicitlyClosed) {
          this._scheduleReconnect();
        }
      });
    }, delay);
    this._setStatus("reconnecting");
  }

  _clearRetry() {
    if (this._retryTimer !== null) this._clearTimer(this._retryTimer.timer);
    this._retryTimer = null;
  }

  _abortConnect(error) {
    const reject = this._rejectConnect;
    this._connectPromise = null;
    this._rejectConnect = null;
    reject?.(error);
  }

  _rejectPending(error) {
    for (const pending of this._pending.values()) pending.reject(error);
    this._pending.clear();
  }

  _setStatus(status) {
    this.state = status;
    this._callbacks.onStatus(status);
  }
}

export class CommandError extends Error {
  constructor(code, message) {
    super(message);
    this.name = "CommandError";
    this.code = code;
  }
}

function publicError(error) {
  return error instanceof Error ? error.message : "WebSocket operation failed.";
}

export const storageKeysForTests = Object.freeze({
  token: TOKEN_STORAGE_KEY,
  game: GAME_STORAGE_KEY,
  name: NAME_STORAGE_KEY,
});
