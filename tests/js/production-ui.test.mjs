import assert from "node:assert/strict";
import test from "node:test";

import {
  LocalActionCoordinator,
  ProductionApp,
  ToastMessageCenter,
  buildGameplayModel,
  buildFinalResults,
  isLiveCompletion,
  buildLobbyModel,
  eligibilityWarningPresentation,
  entryPresentation,
  participantPresentation,
  playerNamePresentation,
  validateSettingsProposal,
} from "../../src/who_sings_that/web/static/production-ui.js";
import { CommandError } from "../../src/who_sings_that/web/static/socket-client.js?v=35";

function deferred() {
  let resolve;
  let reject;
  const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

class FakeSounds {
  events = [];
  initializeFromUserGesture() { this.events.push("initialize"); }
  play(name) { this.events.push(`play:${name}`); return Promise.resolve(true); }
}

test("success notices auto-dismiss while errors remain until explicitly cleared", () => {
  const errorElement = { hidden: true, textContent: "" };
  const noticeElement = { hidden: true, textContent: "" };
  const classes = new Set();
  const appShell = {
    classList: {
      toggle(name, enabled) {
        if (enabled) classes.add(name);
        else classes.delete(name);
      },
    },
  };
  const timers = new Map();
  let nextTimer = 0;
  const messages = new ToastMessageCenter({
    errorElement,
    noticeElement,
    appShell,
    setTimeoutImpl: (callback, delay) => {
      const id = ++nextTimer;
      timers.set(id, { callback, delay });
      return id;
    },
    clearTimeoutImpl: (id) => timers.delete(id),
  });

  messages.showNotice("Game started.");
  assert.equal(noticeElement.hidden, false);
  assert.equal(timers.get(1).delay, 10_000);
  assert.equal(classes.has("has-bottom-message"), true);
  timers.get(1).callback();
  assert.equal(noticeElement.hidden, true);
  assert.equal(classes.has("has-bottom-message"), false);

  messages.showError("Audio output failed.");
  assert.equal(errorElement.hidden, false);
  assert.equal(timers.size, 1);
  assert.equal(classes.has("has-bottom-message"), true);
  messages.showNotice("This must not obscure the error.");
  assert.equal(noticeElement.hidden, true);
  assert.equal(errorElement.hidden, false);
  messages.clear();
  assert.equal(errorElement.hidden, true);
  assert.equal(classes.has("has-bottom-message"), false);
});

test("default toast timers keep the host binding required by browser Window timers", () => {
  const originalSetTimeout = globalThis.setTimeout;
  const originalClearTimeout = globalThis.clearTimeout;
  const timers = new Map();
  const host = globalThis;
  let nextTimer = 0;
  globalThis.setTimeout = function (callback, delay) {
    assert.equal(this, host);
    const id = ++nextTimer;
    timers.set(id, { callback, delay });
    return id;
  };
  globalThis.clearTimeout = function (timer) {
    assert.equal(this, host);
    timers.delete(timer);
  };

  try {
    const messages = new ToastMessageCenter({
      errorElement: { hidden: true, textContent: "" },
      noticeElement: { hidden: true, textContent: "" },
      appShell: null,
    });
    messages.showNotice("Connected.");
    assert.equal(timers.get(1).delay, 10_000);
    messages.clear();
    assert.equal(timers.size, 0);
  } finally {
    globalThis.setTimeout = originalSetTimeout;
    globalThis.clearTimeout = originalClearTimeout;
  }
});

test("roster styling separates role, connection, and authoritative music output", () => {
  assert.deepEqual(participantPresentation({
    isSongmaster: true,
    connected: true,
    musicOutputReady: true,
  }), {
    role: "Songmaster",
    roleClass: "participant-role songmaster",
    connection: "Connected",
    connectionClass: "connection-state online",
    showMusicOutputIndicator: true,
  });
  assert.equal(participantPresentation({
    isSongmaster: false,
    connected: true,
    musicOutputReady: false,
  }).showMusicOutputIndicator, false);
  assert.equal(participantPresentation({
    isSongmaster: false,
    connected: false,
    musicOutputReady: false,
  }).connectionClass, "connection-state");
});

test("explicit connection initializes sound in the gesture path and plays only on success", async () => {
  const sounds = new FakeSounds();
  const order = sounds.events;
  const socket = {
    connect: async () => { order.push("connect"); },
    rememberMembership() {},
  };
  const coordinator = new LocalActionCoordinator({ socket, sounds });
  await coordinator.connect();
  assert.deepEqual(order, ["initialize", "connect", "play:connected"]);

  // Status callbacks and automatic reconnects do not pass through the local action.
  order.push("automatic-reconnect");
  assert.equal(order.filter((item) => item === "play:connected").length, 1);
});

test("failed explicit connection is reported without a Connected sound", async () => {
  const sounds = new FakeSounds();
  const errors = [];
  const coordinator = new LocalActionCoordinator({
    socket: {
      connect: async () => { throw new Error("WebSocket connection failed."); },
      rememberMembership() {},
    },
    sounds,
    onError: (message) => errors.push(message),
  });
  assert.equal(await coordinator.connect(), null);
  assert.deepEqual(sounds.events, ["initialize"]);
  assert.deepEqual(errors, ["WebSocket connection failed."]);
});

test("rejected commands make no success sound and sound failures do not reject game work", async () => {
  const sounds = new FakeSounds();
  const errors = [];
  const socket = {
    sendCommand: async () => { throw new Error("Server rejected the command."); },
    rememberMembership() {},
  };
  const coordinator = new LocalActionCoordinator({
    socket,
    sounds,
    onError: (message) => errors.push(message),
  });
  assert.equal(await coordinator.create("Alice"), null);
  assert.deepEqual(sounds.events, ["initialize"]);
  assert.deepEqual(errors, ["Server rejected the command."]);

  sounds.play = () => { throw new Error("device unavailable"); };
  socket.sendCommand = async () => ({ game_session_id: "private-game-id" });
  socket.rememberMembership = () => {};
  assert.deepEqual(await coordinator.join("Bob"), { game_session_id: "private-game-id" });
});

test("pending Create or Join cannot be submitted twice", async () => {
  const pending = deferred();
  let calls = 0;
  const socket = {
    sendCommand: () => { calls += 1; return pending.promise; },
    rememberMembership() {},
  };
  const coordinator = new LocalActionCoordinator({ socket, sounds: new FakeSounds() });
  const first = coordinator.join("Bob");
  const duplicate = coordinator.join("Bob");
  assert.equal(await duplicate, null);
  assert.equal(calls, 1);
  pending.resolve({ game_session_id: "private-game-id" });
  await first;
});

test("authoritative discovery selects Create or Join without exposing an ID", () => {
  assert.equal(entryPresentation({ active_game_exists: false }).action, "identify");
  const create = entryPresentation({ active_game_exists: false }, "Bob");
  assert.deepEqual(create, {
    eyebrow: "No Active Game",
    title: "Create a New Game",
    detail: "Create a game as Bob and become the Songmaster.",
    action: "create",
  });
  const join = entryPresentation({
    active_game_exists: true,
    joinable: true,
    songmaster_display_name: "aLiCe",
    game_session_id: "must-not-be-used",
  }, "Bob");
  assert.equal(join.action, "join");
  assert.equal(join.title, "Join the Game");
  assert.equal(join.detail, "aLiCe is the Songmaster. Join as Bob.");
  assert.doesNotMatch(JSON.stringify(join), /must-not-be-used/);
  assert.equal(entryPresentation({ active_game_exists: true, joinable: false }, "Bob").action, null);
});

test("player-name guidance distinguishes returning, new, and unavailable names", () => {
  assert.deepEqual(playerNamePresentation({
    availability: "returning",
    display_name: "Alice",
    message: "Return as Alice, keeping the existing score.",
  }, "aLIcE"), {
    actionable: true,
    label: "Return as Alice",
    message: "Return as Alice, keeping the existing score.",
    tone: "returning",
  });
  assert.deepEqual(playerNamePresentation({
    availability: "new",
    display_name: "Eve",
    message: "Eve will join as a new player with zero points.",
  }, "  Ｅve  "), {
    actionable: true,
    label: "Join as Eve",
    message: "Eve will join as a new player with zero points.",
    tone: "new",
  });
  const unavailable = playerNamePresentation({
    availability: "unavailable",
    display_name: "Alice",
    message: "That name belongs to another player in this game.",
  }, "Alice");
  assert.equal(unavailable.actionable, false);
  assert.equal(unavailable.label, "Name Unavailable");
});

test("lobby presentation derives role and connection states but omits secret round data", () => {
  const projection = {
    active: true,
    state: "lobby",
    game_session_id: "private-game-id",
    songmaster_public_participant_id: "alice-public-id",
    recipient: {
      public_participant_id: "bob-public-id",
      is_songmaster: false,
      audio_enabled: false,
      browser_audio_usable: false,
      available_songmaster_operations: [],
    },
    participants: [
      { public_participant_id: "alice-public-id", display_name: "Alice", connected: true, music_output_ready: true },
      { public_participant_id: "bob-public-id", display_name: "Bob", connected: false },
    ],
    displayed_song: { artist: "Secret Artist", title: "Secret Title" },
    current_round: { answer: "must never render" },
  };
  const contestant = buildLobbyModel(projection);
  assert.equal(contestant.isSongmaster, false);
  assert.equal(contestant.songmasterName, "Alice");
  assert.deepEqual(contestant.participants, [
    { publicParticipantId: "alice-public-id", displayName: "Alice", connected: true, isSongmaster: true, isSelf: false, musicOutputReady: true, committedScore: undefined, provisionalScore: null },
    { publicParticipantId: "bob-public-id", displayName: "Bob", connected: false, isSongmaster: false, isSelf: true, musicOutputReady: false, committedScore: undefined, provisionalScore: null },
  ]);
  assert.doesNotMatch(JSON.stringify(contestant), /Secret|answer|private-game-id/);
  assert.equal(contestant.canSelectPlaylists, false);
  assert.equal(contestant.canEditSettings, false);
  assert.equal(contestant.canStart, false);
  assert.equal(contestant.canCancel, false);
  assert.equal(contestant.canTransfer, false);

  projection.recipient = {
    public_participant_id: "alice-public-id",
    is_songmaster: true,
    audio_enabled: true,
    browser_audio_usable: true,
    available_songmaster_operations: [
      "select_playlist",
      "start_game",
      "set_game_settings",
      "cancel_game",
      "transfer_songmaster",
    ],
  };
  projection.selected_playlist_ids = ["playlist-one"];
  projection.selected_playlists = [{
    playlist_id: "playlist-one",
    playlist_name: "Prepared Favorites",
    playlist_song_count: 12,
    usable_song_count: 9,
  }];
  const songmaster = buildLobbyModel(projection, [
    { playlist_id: "playlist-one", name: "Changed Catalog Name", song_count: 99 },
  ]);
  assert.equal(songmaster.isSongmaster, true);
  assert.equal(songmaster.canSelectPlaylists, true);
  assert.equal(songmaster.canEditSettings, true);
  assert.equal(songmaster.canStart, true);
  assert.equal(songmaster.canCancel, true);
  assert.equal(songmaster.canTransfer, true);
  assert.deepEqual(songmaster.selectedPlaylists, [
    { playlistId: "playlist-one", name: "Prepared Favorites", songCount: 9 },
  ]);
});

test("Controls entry depends on phase, with identity and setup actions gated by role", () => {
  for (const state of ["lobby", "round_complete", "audio_preparing", "playing", "awaiting_reveal", "scoring", "finished"]) {
    for (const isSongmaster of [true, false]) {
      const model = buildLobbyModel({
        active: true,
        state,
        participants: [],
        recipient: {
          is_songmaster: isSongmaster,
          has_authoritative_connection: true,
          available_songmaster_operations: {
            lobby: ["select_playlist", "cancel_game"],
            round_complete: ["cancel_game"],
          }[state] ?? [],
        },
      });
      const safePhase = ["lobby", "round_complete"].includes(state);
      assert.equal(model.canOpenControls, safePhase);
      assert.equal(model.canChangeMusic, safePhase);
      assert.equal(model.canChangePlayer, safePhase);
      assert.equal(model.canInvite, safePhase && isSongmaster);
      assert.equal(model.canSelectPlaylists, isSongmaster && state === "lobby");
      assert.equal(model.canCancel, isSongmaster && safePhase);
    }
  }
});

test("playlist eligibility determines lobby start readiness independently of local output", () => {
  const base = {
    active: true,
    state: "lobby",
    started: false,
    songmaster_public_participant_id: "songmaster",
    participants: [
      { public_participant_id: "songmaster", display_name: "Alice", connected: true, is_songmaster: true },
    ],
    selected_playlist_ids: [],
    selected_playlists: [],
    settings: {
      playback_offset_seconds: 30,
      playback_duration_seconds: 30,
      speed_bonus_plateau_percent: "10",
    },
    recipient: {
      public_participant_id: "songmaster",
      is_songmaster: true,
      audio_enabled: true,
      browser_audio_usable: false,
      available_songmaster_operations: ["select_playlist", "start_game"],
    },
  };
  const catalog = [{ playlist_id: "rock", name: "Rock", song_count: 8 }];
  const none = buildLobbyModel(base, catalog);
  assert.equal(none.canStart, false);
  assert.match(none.startReadiness, /playlist/i);

  const selected = buildLobbyModel({
    ...base,
    selected_playlist_ids: ["rock"],
    selected_playlists: [{ playlist_id: "rock", playlist_name: "Prepared Rock", playlist_song_count: 6 }],
  }, catalog);
  assert.equal(selected.canStart, true);
  assert.equal(selected.startReadiness, "Ready to start.");
  assert.deepEqual(selected.selectedPlaylists, [
    { playlistId: "rock", name: "Prepared Rock", songCount: 6 },
  ]);
  assert.deepEqual(selected.playlistCatalog, [
    { playlistId: "rock", name: "Rock", songCount: 8, selected: true },
  ]);

  const ready = buildLobbyModel({
    ...base,
    selected_playlist_ids: ["rock"],
    recipient: { ...base.recipient, browser_audio_usable: true },
  }, catalog);
  assert.equal(ready.canStart, true);

  const disabled = buildLobbyModel({
    ...base,
    selected_playlist_ids: ["rock"],
    recipient: { ...base.recipient, audio_enabled: false },
  }, catalog);
  assert.equal(disabled.canStart, true);
  assert.equal(disabled.startReadiness, "Ready to start.");

  const ineligible = buildLobbyModel({
    ...base,
    selected_playlist_ids: ["rock"],
    recipient: { ...base.recipient, available_songmaster_operations: ["select_playlist"] },
  }, catalog);
  assert.equal(ineligible.canStart, false);
  assert.match(ineligible.startReadiness, /no songs are long enough/i);

  const locked = buildLobbyModel({
    ...base,
    state: "round_complete",
    started: true,
    selected_playlist_ids: ["rock"],
    selected_playlists: [{ playlist_id: "rock", playlist_name: "Frozen Rock", playlist_song_count: 7 }],
  }, [{ playlist_id: "rock", name: "Changed later", song_count: 99 }]);
  assert.deepEqual(locked.selectedPlaylists, [
    { playlistId: "rock", name: "Frozen Rock", songCount: 7 },
  ]);
  assert.equal(locked.canSelectPlaylists, false);
});

test("settings validation follows server positivity rules without arbitrary upper limits", () => {
  assert.deepEqual(validateSettingsProposal({
    playbackOffsetSeconds: "120",
    playbackDurationSeconds: "30",
    speedBonusPlateauPercent: "10.5",
  }).proposal, {
    playback_offset_seconds: 120,
    playback_duration_seconds: 30,
    speed_bonus_plateau_percent: 10.5,
  });
  assert.equal(validateSettingsProposal({
    playbackOffsetSeconds: "999999",
    playbackDurationSeconds: "999999",
    speedBonusPlateauPercent: "100",
  }).error, undefined);
  assert.match(validateSettingsProposal({
    playbackOffsetSeconds: "-1",
    playbackDurationSeconds: "30",
    speedBonusPlateauPercent: "10",
  }).error, /offset/i);
  assert.match(validateSettingsProposal({
    playbackOffsetSeconds: "0",
    playbackDurationSeconds: "0",
    speedBonusPlateauPercent: "10",
  }).error, /duration/i);
});

test("eligibility warnings are informational authoritative counts", () => {
  const warning = eligibilityWarningPresentation({
    code: "duration_ineligible",
    remaining_song_count: 7,
    ineligible_song_count: 1,
    eligible_song_count: 6,
  });
  assert.match(warning.message, /Of the 7 songs remaining, 1 is too short/);
  assert.doesNotMatch(JSON.stringify(warning), /token|confirm|proposal/);

  assert.throws(() => eligibilityWarningPresentation({
    code: "duration_ineligible",
    remaining_song_count: 7,
    ineligible_song_count: 0,
  }), /invalid eligibility warning/);
});

test("lobby and gameplay share projected roster order, identities, and committed scores", () => {
  const state = {
    active: true,
    state: "round_complete",
    recipient: { public_participant_id: "host", is_songmaster: true },
    participants: [
      { public_participant_id: "host", display_name: "hOST", committed_score: 12, effective_score: 90, is_songmaster: true, connected: true, music_output_ready: true },
      { public_participant_id: "guest", display_name: "gUESt", committed_score: 20, connected: false },
    ],
    scoreboard_order: ["guest", "host"],
  };
  const lobby = buildLobbyModel({ ...state, state: "lobby" }).roster;
  const gameplay = buildLobbyModel(state).roster;
  assert.deepEqual(lobby, gameplay);
  assert.deepEqual(lobby, [
    { publicParticipantId: "guest", displayName: "gUESt", committedScore: 20, provisionalScore: null,
      connected: false, isSongmaster: false, isSelf: false, musicOutputReady: false },
    { publicParticipantId: "host", displayName: "hOST", committedScore: 12, provisionalScore: null,
      connected: true, isSongmaster: true, isSelf: true, musicOutputReady: true },
  ]);
  const scoring = buildLobbyModel({
    ...state,
    state: "scoring",
    current_round: { provisional_scoring_choice: "both", buzzer_public_participant_id: "host" },
    participants: [{ ...state.participants[0], provisional_score: 78 }, state.participants[1]],
    scoreboard_order: ["host", "guest"],
  }).roster;
  assert.equal(scoring[0].committedScore, 12);
  assert.equal(scoring[0].provisionalScore, 78);
  assert.equal(scoring[1].provisionalScore, null);
});

test("gameplay keeps displayed song separate from the deck pointer", () => {
  const state = {
    state: "round_complete",
    deck: { original_size: 123, next_position: 20 },
    selected_playlists: [{ playlist_name: "Parent" }],
    displayed_song: null,
    current_round: { has_played_song: false },
  };
  const render = (update) => buildGameplayModel({ ...state, ...update });

  const first = render({});
  assert.equal(first.phase, "Ready for First Song");
  assert.equal(first.songPosition, "");
  assert.equal(first.songPlaylist, "Parent");
  assert.equal(first.songAnswer, "");
  assert.equal(render({ current_round: { has_played_song: true } }).phase, "Between Songs");

  assert.equal(render({ deck: { ...state.deck, exhausted: true } }).phase, "Deck Exhausted");

  const revealed = { deck_position: 17, artist: "The Police", title: "Every Breath You Take", release_year: 1983 };
  for (const phase of ["round_complete", "audio_preparing", "scoring"]) {
    const previous = render({ state: phase, displayed_song: revealed });
    assert.equal(previous.songPosition, "Song 17 of 123");
    assert.equal(previous.songPlaylist, "Parent");
    assert.equal(previous.songAnswer, "The Police — Every Breath You Take (1983)");
  }
  for (const release_year of [null, undefined, 999, 10000, 1983.5]) {
    const missing = render({ displayed_song: { ...revealed, release_year } });
    assert.equal(missing.songAnswer, "The Police — Every Breath You Take (----)");
  }
  for (const phase of ["playing", "awaiting_reveal"]) {
    assert.equal(render({ state: phase, displayed_song: revealed }).songAnswer, "");
    const current = render({
      state: phase,
      displayed_song: { deck_position: 20, artist: null, title: null },
      current_round: { artist: "Unrevealed Artist", title: "Unrevealed Title" },
    });
    assert.equal(current.songPosition, "Song 20 of 123");
    assert.equal(current.songPlaylist, "Parent");
    assert.equal(current.songAnswer, "");
  }
});

const buzzProjection = {
  active: true,
  state: "playing",
  game_session_id: "game",
  current_round: { round_id: "actual-round" },
  participants: [
    { public_participant_id: "host", display_name: "StEvE" },
    { public_participant_id: "guest", display_name: "Guest" },
  ],
  recipient: {
    public_participant_id: "guest",
    eligible_to_buzz: true,
    has_authoritative_connection: true,
    audio_enabled: false,
    browser_audio_usable: false,
  },
};

test("the buzzer requires a current eligible recipient and actual playing round", () => {
  const render = (update) => buildGameplayModel({ ...buzzProjection, ...update });
  assert.equal(render({}).buzzRoundId, "actual-round");
  assert.equal(render({ recipient: { ...buzzProjection.recipient, is_songmaster: true } }).buzzRoundId, "actual-round");
  const late = render({ recipient: { ...buzzProjection.recipient, eligible_to_buzz: false } });
  assert.equal(late.buzzRoundId, null);
  assert.match(late.status, /ineligible to buzz/);
  assert.equal(render({ recipient: { ...buzzProjection.recipient, has_authoritative_connection: false } }).buzzRoundId, null);
  assert.equal(render({ current_round: { preparation_id: "preparing" } }).buzzRoundId, null);
  assert.equal(render({ active: false }).buzzRoundId, null);
  for (const state of ["audio_preparing", "awaiting_reveal", "round_complete", "finished"]) {
    assert.equal(render({ state }).buzzRoundId, null);
  }
});

test("answer stays hidden and only a projected buzz outcome has a winner and time", () => {
  const state = {
    ...buzzProjection,
    state: "awaiting_reveal",
    deck: { original_size: 3 },
    displayed_song: { deck_position: 1, artist: "Secret Artist", title: "Secret Title" },
    current_round: {
      round_id: "actual-round",
      termination_reason: "buzz",
      buzzer_public_participant_id: "host",
      buzz_elapsed_seconds: 4.267,
    },
  };
  const buzz = buildGameplayModel(state);
  assert.equal(buzz.buzzWinner, "StEvE buzzed first!");
  assert.equal(buzz.status, "Buzz time: 4.27 seconds");
  assert.equal(buzz.songAnswer, "");
  assert.equal(state.current_round.buzz_elapsed_seconds, 4.267);
  const timeout = buildGameplayModel({
    ...state,
    current_round: { ...state.current_round, termination_reason: "playback_timeout" },
  });
  assert.equal(timeout.phase, "Waiting for Reveal");
  assert.equal(timeout.buzzWinner, "");
  assert.equal(timeout.status, "Nobody buzzed before time expired.");
  assert.equal(timeout.songAnswer, "");
  const playing = buildGameplayModel({ ...state, state: "playing" });
  assert.equal(playing.buzzWinner, "");
  assert.equal(playing.songAnswer, "");
});

test("reveal and scoring actions follow the projected role, round and choice", () => {
  const host = {
    ...buzzProjection.recipient,
    is_songmaster: true,
    available_songmaster_operations: ["reveal", "select_score", "accept_score"],
  };
  const round = {
    round_id: "actual-round",
    termination_reason: "buzz",
    buzzer_public_participant_id: "host",
    buzz_elapsed_seconds: 4.267,
  };
  const state = {
    ...buzzProjection, state: "awaiting_reveal", current_round: round, recipient: host,
    deck: { original_size: 3 },
    displayed_song: { deck_position: 1, artist: "The Artist", title: "The Title" },
  };
  assert.equal(buildGameplayModel(state).revealRoundId, "actual-round");
  assert.equal(buildGameplayModel(state).songAnswer, "");
  assert.equal(buildGameplayModel({ ...state, recipient: buzzProjection.recipient }).revealRoundId, null);

  const scoring = { ...state, state: "scoring" };
  assert.equal(buildGameplayModel(scoring).songAnswer, "The Artist — The Title (----)");
  assert.equal(buildGameplayModel(scoring).revealRoundId, null);
  assert.equal(buildGameplayModel(scoring).canAcceptScore, false);
  for (const [choice, points] of [["artist", 43], ["title", 43], ["both", 130], ["neither", 0]]) {
    const snapshot = {
      ...scoring,
      current_round: { ...round, provisional_scoring_choice: choice, provisional_points: points },
    };
    const view = buildGameplayModel(snapshot);
    assert.equal(view.canAcceptScore, true);
    assert.equal(view.scoringChoice, choice);
    assert.equal(view.provisionalScore, `Provisional score: ${points} pts`);
    const contestant = buildGameplayModel({ ...snapshot, recipient: buzzProjection.recipient });
    assert.equal(contestant.scoringRoundId, null);
    assert.equal(contestant.canAcceptScore, false);
    assert.equal(contestant.provisionalScore, view.provisionalScore);
  }
});

test("completed round is projected independently of the next deck position", () => {
  const state = {
    ...buzzProjection, state: "round_complete",
    deck: { original_size: 3, next_position: 3 },
    displayed_song: { deck_position: 1, artist: "The Artist", title: "The Title" },
    current_round: { completed_result: { termination_reason: "playback_timeout", awarded_points: 0 } },
  };
  const timeout = buildGameplayModel(state);
  assert.equal(timeout.songPosition, "Song 1 of 3");
  assert.equal(timeout.songAnswer, "The Artist — The Title (----)");
  assert.match(timeout.status, /0 pts awarded/);
  assert.equal(timeout.canAcceptScore, false);
});

function buzzApp() {
  const sent = [];
  const errors = [];
  const app = Object.assign(Object.create(ProductionApp.prototype), {
    pendingRoundAction: null,
    liveScoring: { receive() {}, lockOut() { this.lockedOut = true; } },
    projection: buzzProjection,
    elements: { lobbyView: { hidden: false }, playlistOptions: { replaceChildren() {} } },
    controlsOpen: false,
    socket: {
      connected: true,
      rememberMembership() {},
      forgetMembership() {},
      sendCommand(type, payload) {
        const reply = deferred();
        sent.push({ type, payload, reply });
        return reply.promise;
      },
    },
    output: { reset() {} },
    render() {},
    clearMessages() {},
    showError(message) { errors.push(message); },
  });
  return { app, sent, errors };
}

test("buzz submission sends the actual round once and waits for the projection after success", async () => {
  const { app, sent, errors } = buzzApp();
  const first = app.submitRoundAction("buzz");
  await app.submitRoundAction("buzz");
  assert.equal(sent.length, 1);
  assert.equal(sent[0].type, "buzz");
  assert.deepEqual(sent[0].payload, { round_id: "actual-round" });
  sent[0].reply.reject(new CommandError("buzz_not_allowed", "Buzzing is not allowed for this member or round."));
  await first;
  assert.equal(app.pendingRoundAction, null);
  assert.equal(app.liveScoring.lockedOut, true);
  assert.deepEqual(errors, ["Buzzing is not allowed for this member or round."]);

  const retry = app.submitRoundAction("buzz");
  sent[1].reply.resolve({ accepted: true, state: "awaiting_reveal" });
  await retry;
  await app.submitRoundAction("buzz");
  assert.equal(sent.length, 2);
  assert.equal(app.projection.state, "playing");
  app.receiveState({ ...buzzProjection, state: "awaiting_reveal" });
  assert.equal(app.pendingRoundAction, null);
});

test("delayed buzz rejection cannot clear a newer submission or surface stale errors", async () => {
  for (const update of [
    { current_round: { round_id: "another-round" } },
    { game_session_id: "another-game" },
    { recipient: { ...buzzProjection.recipient, public_participant_id: "host" } },
    { recipient: { ...buzzProjection.recipient, has_authoritative_connection: false } },
    { state: "finished" },
    { active: false },
  ]) {
    const { app, sent, errors } = buzzApp();
    app.elements.finishedView = { hidden: true };
    const old = app.submitRoundAction("buzz");
    app.receiveState({ ...buzzProjection, ...update });
    assert.equal(app.pendingRoundAction, null);
    app.receiveState(buzzProjection);
    const current = app.submitRoundAction("buzz");
    const guard = app.pendingRoundAction;
    sent[0].reply.reject(new Error("Old rejection"));
    await old;
    assert.equal(app.pendingRoundAction, guard);
    assert.deepEqual(errors, []);
    sent[1].reply.resolve({ accepted: true });
    await current;
  }
});

test("finished winner eligibility uses authoritative rank, score and membership", () => {
  const tied = [
    { rank: 1, score: 90, public_participant_id: "first" },
    { rank: 1, score: 90, public_participant_id: "second" },
    { rank: 3, score: 20, public_participant_id: "third" },
  ];
  for (const id of ["first", "second", "third", "spectator"]) {
    const result = buildFinalResults({
      final_standings: tied,
      recipient: { public_participant_id: id, has_authoritative_connection: true },
    });
    assert.equal(result.standings, tied);
    assert.deepEqual(result.winners, tied.slice(0, 2));
    assert.equal(result.isWinner, ["first", "second"].includes(id));
  }
  const zero = buildFinalResults({
    final_standings: [{ rank: 1, score: 0, public_participant_id: "first" }],
    recipient: { public_participant_id: "first", has_authoritative_connection: true },
  });
  assert.deepEqual(zero.winners, []);
  assert.equal(zero.isWinner, false);
});

test("only a continuous authoritative state update can celebrate", () => {
  const finished = { ...buzzProjection, state: "finished" };
  assert.equal(isLiveCompletion(buzzProjection, finished, "state_update"), true);
  assert.equal(isLiveCompletion(buzzProjection, finished, "state_snapshot"), false);
  assert.equal(isLiveCompletion(null, finished, "state_update"), false);
  assert.equal(isLiveCompletion(finished, finished, "state_update"), false);
  assert.equal(isLiveCompletion(buzzProjection, { ...finished, active: false }, "state_update"), false);
  assert.equal(isLiveCompletion(buzzProjection, { ...finished, game_session_id: "other" }, "state_update"), false);
  assert.equal(isLiveCompletion(buzzProjection, {
    ...finished, recipient: { ...finished.recipient, public_participant_id: "other" },
  }, "state_update"), false);
});

test("confirming a name cannot also submit the newly displayed Create or Join action", async () => {
  for (const nextAction of ["create", "join"]) {
    const calls = [];
    const app = {
      membershipAction: "identify",
      actions: {
        async identify(name) {
          calls.push(["identify", name]);
          app.membershipAction = nextAction;
          return { display_name: name };
        },
        async create() { calls.push(["create"]); },
        async join() { calls.push(["join"]); },
      },
      resetPlayerSelection() {},
      render() {},
    };
    await ProductionApp.prototype.completeMembershipSelection.call(app, "Alice");
    assert.deepEqual(calls, [["identify", "Alice"]]);
    assert.equal(app.membershipAction, nextAction);
  }
});

test("playlist selection suppresses duplicate and competing requests until settled", async () => {
  const pending = deferred();
  const sent = [];
  const app = Object.assign(Object.create(ProductionApp.prototype), {
    pendingCommand: null,
    projection: {
      active: true, state: "lobby", participants: [],
      recipient: { is_songmaster: true, available_songmaster_operations: ["select_playlist"] },
    },
    socket: {
      sendCommand(operation, payload) {
        sent.push([operation, payload]);
        return pending.promise;
      },
    },
    render() {}, clearMessages() {}, showNotice() {}, showError() {},
  });
  const first = app.selectPlaylist("one");
  await app.selectPlaylist("one");
  await app.selectPlaylist("two");
  assert.deepEqual(sent, [["select_playlist", { playlist_id: "one" }]]);
  pending.resolve({ accepted: true });
  await first;
  await app.selectPlaylist("one");
  assert.equal(sent.length, 2);
  assert.equal(app.pendingCommand, null);
});

test("surrender blocks repeat taps and buzz until the authoritative update", async () => {
  const { app, sent } = buzzApp();
  const request = app.submitRoundAction("surrender");
  assert.equal(sent[0].type, "surrender");
  assert.deepEqual(sent[0].payload, { round_id: "actual-round" });
  sent[0].reply.resolve({ accepted: true });
  await request;
  await app.submitRoundAction("buzz");
  await app.submitRoundAction("surrender");
  app.receiveState({
    ...buzzProjection,
    recipient: { ...buzzProjection.recipient, surrendered: true, eligible_to_buzz: false },
  });
  assert.equal(app.pendingRoundAction, null);
  await app.submitRoundAction("buzz");
  await app.submitRoundAction("surrender");
  assert.equal(sent.length, 1);
});
