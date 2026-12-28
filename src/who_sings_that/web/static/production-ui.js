import { compareNames, comparePlaylistNames } from "./presentation-order.js?v=35";
import { AudioCommandRouter } from "./audio-protocol.js?v=35";
import { BrowserAudioPlayer } from "./audio-player.js?v=35";
import { MusicOutputWorkflow } from "./music-output.js?v=35";
import { NotificationSoundManager } from "./notification-sounds.js?v=35";
import { drawScoringGraph, LiveScoring } from "./scoring-graph.js?v=35";
import { CommandError, WstSocketClient } from "./socket-client.js?v=35";

const ACTION_SOUNDS = Object.freeze({
  connect: "connected",
  create: "gameCreated",
  join: "welcome",
  change: "welcome",
});

export class ToastMessageCenter {
  constructor({
    errorElement,
    noticeElement,
    appShell,
    noticeDurationMs = 10_000,
    setTimeoutImpl = (callback, delay) => globalThis.setTimeout(callback, delay),
    clearTimeoutImpl = (timer) => globalThis.clearTimeout(timer),
  }) {
    this.errorElement = errorElement;
    this.noticeElement = noticeElement;
    this.appShell = appShell;
    this.noticeDurationMs = noticeDurationMs;
    this.setTimeout = setTimeoutImpl;
    this.clearTimeout = clearTimeoutImpl;
    this.noticeTimer = null;
  }

  showError(message) {
    this._cancelNoticeTimer();
    this.noticeElement.hidden = true;
    this.errorElement.textContent = message;
    this.errorElement.hidden = false;
    this._syncClearance();
  }

  showNotice(message) {
    if (!this.errorElement.hidden) return;
    this._cancelNoticeTimer();
    this.noticeElement.textContent = message;
    this.noticeElement.hidden = false;
    this._syncClearance();
    this.noticeTimer = this.setTimeout(() => {
      this.noticeTimer = null;
      this.noticeElement.hidden = true;
      this._syncClearance();
    }, this.noticeDurationMs);
  }

  clear() {
    this._cancelNoticeTimer();
    this.errorElement.hidden = true;
    this.noticeElement.hidden = true;
    this._syncClearance();
  }

  _cancelNoticeTimer() {
    if (this.noticeTimer === null) return;
    this.clearTimeout(this.noticeTimer);
    this.noticeTimer = null;
  }

  _syncClearance() {
    this.appShell?.classList.toggle(
      "has-bottom-message",
      !this.errorElement.hidden || !this.noticeElement.hidden,
    );
  }
}

export class LocalActionCoordinator {
  constructor({ socket, sounds, onPending = () => {}, onNotice = () => {}, onError = () => {} }) {
    this.socket = socket;
    this.sounds = sounds;
    this.onPending = onPending;
    this.onNotice = onNotice;
    this.onError = onError;
    this.pending = null;
  }

  connect() {
    return this._run("connect", () => this.socket.connect(), "Connected to the game server.");
  }

  identify(displayName) {
    return this._run(
      "identify",
      () => this.socket.sendCommand("identify_player", { display_name: displayName }),
    );
  }

  create(displayName) {
    return this._run(
      "create",
      () => this.socket.sendCommand("create_game", { display_name: displayName }),
      "Game created. You’re the Songmaster.",
    );
  }

  join(displayName, { returning = false } = {}) {
    return this._run(
      "join",
      () => this.socket.sendCommand("join_game", { display_name: displayName }),
      returning ? "Welcome back. Your player and score were restored." : "Welcome. You joined the game.",
    );
  }

  change(displayName) {
    return this._run(
      "change",
      () => this.socket.sendCommand("change_player", { display_name: displayName }),
      "You joined as a new player.",
    );
  }

  async _run(action, operation, notice) {
    if (this.pending !== null) return null;
    try { this.sounds.initializeFromUserGesture(); } catch { /* sound is optional */ }
    this.pending = action;
    this.onPending(action);
    try {
      const result = await operation();
      if (result?.game_session_id) this.socket.rememberMembership(result.game_session_id);
      if (result?.display_name) this.socket.rememberPlayerName(result.display_name);
      if (notice) this.onNotice(notice);
      if (ACTION_SOUNDS[action]) {
        try { void Promise.resolve(this.sounds.play(ACTION_SOUNDS[action])).catch(() => {}); }
        catch { /* sound is optional */ }
      }
      return result;
    } catch (error) {
      this.onError(publicMessage(error));
      return null;
    } finally {
      this.pending = null;
      this.onPending(null);
    }
  }
}

export function entryPresentation(discovery, playerName) {
  if (!playerName) {
    return { eyebrow: "Server Connected", title: "Enter Your Player Name", detail: "Choose the name everyone will see.", action: "identify" };
  }
  if (!discovery) {
    return { eyebrow: "Server Connected", title: "Checking for an Active Game…", detail: "This will only take a moment.", action: null };
  }
  if (!discovery.active_game_exists) {
    return { eyebrow: "No Active Game", title: "Create a New Game", detail: `Create a game as ${playerName} and become the Songmaster.`, action: "create" };
  }
  if (discovery.joinable) {
    const songmaster = safeName(discovery.songmaster_display_name, "The current Songmaster");
    return { eyebrow: "Active Game", title: "Join the Game", detail: `${songmaster} is the Songmaster. Join as ${playerName}.`, action: "join" };
  }
  return { eyebrow: "Game Complete", title: "This game has ended", detail: "Wait for the Songmaster to close it before creating another game.", action: null };
}

export function playerNamePresentation(evaluation, enteredName = "") {
  if (!evaluation) {
    return {
      actionable: false,
      label: "Checking Name…",
      message: enteredName.trim() ? "Checking this name with the game server…" : "Enter a player name.",
      tone: "",
    };
  }
  const name = safeName(evaluation.display_name, enteredName.trim());
  if (evaluation.availability === "returning") {
    return { actionable: true, label: `Return as ${name}`, message: evaluation.message, tone: "returning" };
  }
  if (evaluation.availability === "new") {
    return { actionable: true, label: `Join as ${name}`, message: evaluation.message, tone: "new" };
  }
  return { actionable: false, label: "Name Unavailable", message: evaluation.message ?? "Choose another player name.", tone: "unavailable" };
}

export function buildLobbyModel(state, playlistCatalog = []) {
  if (!state?.active || !state.recipient || !Array.isArray(state.participants)) return null;
  const recipientId = state.recipient.public_participant_id;
  const operations = new Set(state.recipient.available_songmaster_operations ?? []);
  const round = state.current_round;
  const provisionalWinner = state.state === "scoring" && scoringChoices.has(round?.provisional_scoring_choice)
    ? round.buzzer_public_participant_id : null;
  const participants = state.participants.map((participant) => ({
    publicParticipantId: participant.public_participant_id,
    displayName: safeName(participant.display_name, "Player"),
    connected: participant.connected === true,
    isSongmaster: participant.is_songmaster === true || participant.public_participant_id === state.songmaster_public_participant_id,
    isSelf: participant.public_participant_id === recipientId,
    musicOutputReady: participant.music_output_ready === true,
    committedScore: participant.committed_score,
    provisionalScore: participant.public_participant_id === provisionalWinner
      ? participant.provisional_score ?? null : null,
  }));
  const byId = new Map(participants.map((player) => [player.publicParticipantId, player]));
  // The server orders ties by join order for display.
  const roster = (state.scoreboard_order ?? []).map((id) => byId.get(id)).filter(Boolean);
  const songmaster = participants.find((participant) => participant.isSongmaster);
  const selectedIds = Array.isArray(state.selected_playlist_ids)
    ? state.selected_playlist_ids.filter((value) => typeof value === "string")
    : [];
  const selectedPlaylists = Array.isArray(state.selected_playlists) && state.selected_playlists.length > 0
    ? state.selected_playlists.map((playlist) => ({
      playlistId: playlist.playlist_id,
      name: safeName(playlist.playlist_name, "Selected playlist"),
      songCount: safeCount(playlist.usable_song_count ?? playlist.playlist_song_count),
    }))
    : [];
  const settings = state.settings ?? {};
  const musicEnabled = state.recipient.audio_enabled === true;
  const musicReady = musicEnabled && state.recipient.browser_audio_usable === true;
  const isLobby = state.state === "lobby";
  const isSongmaster = state.recipient.is_songmaster === true;
  const canOpenControls = isLobby || state.state === "round_complete";
  let startReadiness = "Ready to start.";
  if (selectedIds.length === 0) startReadiness = "Select one playlist.";
  else if (!operations.has("start_game")) startReadiness = "No songs are long enough for the current playback duration.";

  return {
    isSongmaster,
    isLobby,
    canInvite: isSongmaster && (isLobby || state.state === "round_complete")
      && !state.suspended_for_songmaster_recovery,
    songmasterName: songmaster?.displayName ?? "Songmaster",
    participants,
    roster,
    selectedIds,
    selectedPlaylists,
    playlistCatalog: playlistCatalog.map((playlist) => ({
      playlistId: playlist.playlist_id,
      name: safeName(playlist.name, "Playlist"),
      songCount: safeCount(playlist.song_count),
      selected: selectedIds.includes(playlist.playlist_id),
    })),
    settings: {
      playbackOffsetSeconds: settings.playback_offset_seconds,
      playbackDurationSeconds: settings.playback_duration_seconds,
      speedBonusPlateauPercent: settings.speed_bonus_plateau_percent,
    },
    musicEnabled,
    musicReady,
    canOpenControls,
    canChangePlayer: canOpenControls && state.recipient.has_authoritative_connection === true,
    canChangeMusic: canOpenControls && !state.suspended_for_songmaster_recovery,
    canEditSettings: isSongmaster && operations.has("set_game_settings"),
    canSelectPlaylists: isSongmaster && isLobby && operations.has("select_playlist"),
    canStart: isSongmaster && operations.has("start_game") && selectedIds.length > 0,
    startReadiness,
    canCancel: isSongmaster && operations.has("cancel_game"),
    canTransfer: isSongmaster && operations.has("transfer_songmaster"),
  };
}

const scoringChoices = new Set(["artist", "title", "both", "neither"]);

export function buildGameplayModel(state) {
  const song = state.displayed_song;
  const playlist = state.selected_playlists?.[0]?.playlist_name;
  const position = song ? `Song ${song.deck_position} of ${state.deck.original_size}` : "";
  const year = Number.isInteger(song?.release_year) && song.release_year >= 1000 && song.release_year <= 9999
    ? song.release_year : "----";
  const round = state.current_round;
  const preparationFailed = state.state === "audio_preparing"
    && round?.audio_preparation?.failure_acknowledgement_pending === true;
  const recipient = state.recipient;
  const operations = recipient?.available_songmaster_operations ?? [];
  const canControl = recipient?.is_songmaster === true
    && recipient.has_authoritative_connection === true
    && !state.suspended_for_songmaster_recovery;
  let phase = safePhase(state.state);
  if (state.suspended_for_songmaster_recovery) {
    phase = "Waiting for Songmaster";
  } else if (preparationFailed) {
    phase = "Audio Prep Failed";
  } else if (state.state === "round_complete") {
    if (state.deck?.exhausted) phase = "Deck Exhausted";
    else if (!round?.has_played_song && !song) phase = "Ready for First Song";
  }
  const canPlay = canControl && state.state === "round_complete" && operations.includes("play_song");
  const canFinish = canControl && state.state === "round_complete" && operations.includes("finish_game");
  const failedPreparationId = canControl && preparationFailed
    && operations.includes("acknowledge_audio_preparation_failure")
    ? round.preparation_id : null;
  const isPlaying = state.state === "playing";
  const isAwaitingReveal = state.state === "awaiting_reveal";
  const isScoring = state.state === "scoring";
  const revealRoundId = canControl && isAwaitingReveal && operations.includes("reveal")
    ? round?.round_id ?? null : null;
  const scoringRoundId = canControl && isScoring && operations.includes("select_score")
    ? round?.round_id ?? null : null;
  const scoringChoice = isScoring && scoringChoices.has(round?.provisional_scoring_choice)
    ? round.provisional_scoring_choice : null;
  const canAcceptScore = !!scoringRoundId && !!scoringChoice && operations.includes("accept_score");
  const buzzRoundId = state.active === true && isPlaying && state.game_session_id
    && recipient?.public_participant_id && recipient.has_authoritative_connection === true
    && recipient.eligible_to_buzz === true ? round?.round_id ?? null : null;
  const completed = state.state === "round_complete" ? round?.completed_result : null;
  const outcome = isAwaitingReveal || isScoring ? round : completed;
  const winner = outcome?.termination_reason === "buzz"
    ? state.participants?.find(
      (participant) => participant.public_participant_id === outcome.buzzer_public_participant_id,
    ) : null;
  const elapsed = outcome?.buzz_elapsed_seconds;
  const buzzTime = winner && Number.isFinite(elapsed) ? `Buzz time: ${elapsed.toFixed(2)} seconds` : "";
  const statuses = {
    round_complete: "Waiting for the Songmaster.",
    audio_preparing: preparationFailed ? "Waiting for the Songmaster." : "Getting music output ready.",
    playing: recipient?.has_authoritative_connection !== true ? "Waiting for a current connection."
      : (buzzRoundId || recipient.surrendered ? "" : "You’re ineligible to buzz this round."),
    awaiting_reveal: buzzTime
      || (round?.termination_reason === "playback_timeout" ? "Nobody buzzed before time expired." : "Playback has stopped."),
    scoring: buzzTime,
  };
  const showAnswer = !isPlaying && !isAwaitingReveal;
  return {
    phase,
    canPlay,
    canFinish,
    correctionRoundId: canControl && operations.includes("correct_score")
      ? round?.scoring_correction_round_id ?? null : null,
    failedPreparationId,
    buzzRoundId,
    isScoring,
    revealRoundId,
    scoringRoundId,
    scoringChoice,
    canAcceptScore,
    provisionalScore: scoringChoice ? `Provisional score: ${round.provisional_points} pts`
      : (isScoring ? "Waiting for the Songmaster to select a score." : ""),
    buzzWinner: winner ? `${winner.display_name} buzzed first!` : "",
    status: completed
      ? (winner ? `Awarded ${completed.awarded_points} pts. ${buzzTime}`.trim()
        : "Nobody buzzed before time expired. 0 pts awarded.")
      : (canPlay || failedPreparationId || state.suspended_for_songmaster_recovery
        ? "" : (statuses[state.state] ?? "")),
    songPosition: position,
    songPlaylist: playlist ?? "",
    songAnswer: showAnswer && song?.artist && song?.title ? `${song.artist} — ${song.title} (${year})` : "",
  };
}

export function validateSettingsProposal(values) {
  const offsetText = String(values?.playbackOffsetSeconds ?? "").trim();
  const durationText = String(values?.playbackDurationSeconds ?? "").trim();
  const plateauText = String(values?.speedBonusPlateauPercent ?? "").trim();
  if (!/^(0|[1-9]\d*)$/.test(offsetText)) {
    return { error: "Playback offset must be a whole number of zero seconds or more." };
  }
  if (!/^[1-9]\d*$/.test(durationText)) {
    return { error: "Playback duration must be a positive whole number of seconds." };
  }
  if (![offsetText, durationText].every((value) => Number.isSafeInteger(Number(value)))) {
    return { error: "Enter offset and duration values this browser can represent exactly." };
  }
  const plateau = Number(plateauText);
  if (plateauText === "" || !Number.isFinite(plateau) || plateau < 0 || plateau > 100) {
    return { error: "Speed-bonus plateau must be from 0 through 100 percent." };
  }
  return {
    proposal: {
      playback_offset_seconds: Number(offsetText),
      playback_duration_seconds: Number(durationText),
      speed_bonus_plateau_percent: plateau,
    },
  };
}

export function eligibilityWarningPresentation(warning) {
  if (
    !warning ||
    warning.code !== "duration_ineligible" ||
    !Number.isInteger(warning.remaining_song_count) ||
    !Number.isInteger(warning.ineligible_song_count) ||
    warning.remaining_song_count < 0 ||
    warning.ineligible_song_count < 1 ||
    warning.ineligible_song_count > warning.remaining_song_count
  ) {
    throw new TypeError("The server returned an invalid eligibility warning.");
  }
  const noun = warning.remaining_song_count === 1 ? "song" : "songs";
  const verb = warning.ineligible_song_count === 1 ? "is" : "are";
  return {
    message: `Of the ${warning.remaining_song_count} ${noun} remaining, ${warning.ineligible_song_count} ${verb} too short for the current playback duration and will be skipped.`,
  };
}

export function buildFinalResults(state) {
  const standings = state.final_standings ?? [];
  const winners = standings.filter(({ rank, score }) => rank === 1 && score > 0);
  return {
    standings,
    winners,
    isWinner: state.recipient?.has_authoritative_connection === true
      && winners.some((winner) => winner.public_participant_id === state.recipient.public_participant_id),
  };
}

export function isLiveCompletion(previous, state, messageType) {
  return messageType === "state_update"
    && previous?.active === true && state.active === true
    && !!previous.game_session_id && previous.game_session_id === state.game_session_id
    && previous.recipient?.has_authoritative_connection === true
    && state.recipient?.has_authoritative_connection === true
    && previous.recipient.public_participant_id === state.recipient.public_participant_id
    && previous.state !== "finished" && state.state === "finished";
}

function permitsGameOperation(state, operation) {
  return state?.recipient?.is_songmaster === true
    && state.recipient.has_authoritative_connection === true
    && !state.suspended_for_songmaster_recovery
    && state.recipient.available_songmaster_operations?.includes(operation);
}

export class ProductionApp {
  constructor({
    documentImpl = globalThis.document,
    locationImpl = globalThis.location,
    fetchImpl = globalThis.fetch?.bind(globalThis),
  } = {}) {
    this.document = documentImpl;
    this.fetch = fetchImpl;
    this.elements = collectElements(documentImpl);
    this.liveScoring = new LiveScoring(this.elements.liveScoring);
    this.messages = new ToastMessageCenter({
      errorElement: this.elements.error,
      noticeElement: this.elements.notice,
      appShell: this.elements.appShell,
    });
    this.connectionStatus = "disconnected";
    this.discovery = null;
    this.projection = null;
    this.membershipAction = null;
    this.playlistCatalog = [];
    this.playlistDiscovery = null;
    this.controlsOpen = false;
    this.pendingCommand = null;
    this.pendingRoundAction = null;
    this.pendingScoreSelection = null;
    this.eligibilityWarning = null;
    this.pendingConfirmation = null;
    this.runningConfirmation = null;
    this.factoryRequest = null;
    this.outputState = { state: "idle", pending: false, playbackStarted: false };
    this.selectingPlayer = false;
    this.nameEvaluation = null;
    this.nameEvaluationPending = false;
    this.nameEvaluationGeneration = 0;
    this.renderedEntryAction = null;

    this.sounds = new NotificationSoundManager({
      onIssue: (message) => this.showSoundIssue(message),
    });
    this.player = new BrowserAudioPlayer({
      mediaElement: this.elements.mysteryAudio,
      onRuntimeIssue: (message) => this.showError(message),
    });
    this.socket = new WstSocketClient({
      url: `${locationImpl.protocol === "https:" ? "wss" : "ws"}://${locationImpl.host}/ws`,
      resumeCurrentPlayer: true,
      onStatus: (status) => {
        this.connectionStatus = status;
        if (status === "connected") this.restoreOutputCapability();
        this.render();
      },
      onIdentity: (identity) => {
        if (!identity.display_name) this.output.reset();
      },
      onDiscovery: (discovery) => { this.discovery = discovery; this.render(); },
      onState: (state, type) => this.receiveState(state, type),
      onGameEvent: () => {},
      onAudioCommand: (type, payload) => { void this.audioRouter.handle(type, payload); },
      onProtocolIssue: (message) => this.showError(message),
      onConnectionLost: () => {
        this.liveScoring.receive({ active: false });
        this.pendingRoundAction = null;
        this.pendingScoreSelection = null;
        this.closeSettings();
        this.dismissEligibilityWarning();
        this.projection = null;
        this.stopConfetti();
        this.controlsOpen = false;
        this.resetPlayerSelection();
        this.output.reset();
        this.render();
      },
    });
    this.audioRouter = new AudioCommandRouter({
      player: this.player,
      sendCommand: (type, payload) => this.socket.sendCommand(type, payload),
      isConnected: () => this.socket.connected,
      onIssue: (message) => this.showError(message),
    });
    this.output = new MusicOutputWorkflow({
      mediaElement: this.document.getElementById("output-check-audio"),
      mysteryPlayer: this.player,
      sendCommand: (type, payload) => this.socket.sendCommand(type, payload),
      onChange: (state) => {
        this.outputState = state;
        this.render();
      },
      onError: (message) => this.showError(message),
    });
    this.actions = new LocalActionCoordinator({
      socket: this.socket,
      sounds: this.sounds,
      onPending: () => this.render(),
      onNotice: (message) => this.showNotice(message),
      onError: (message) => this.showError(message),
    });
  }

  start() {
    this.elements.connect.addEventListener("click", () => { this.clearMessages(); void this.actions.connect(); });
    this.elements.disconnect.addEventListener("click", () => this.confirmDisconnect());
    this.elements.membershipForm.addEventListener("submit", (event) => {
      event.preventDefault();
      this.clearMessages();
      const name = this.elements.displayName.value;
      void this.completeMembershipSelection(name);
    });
    this.elements.displayName.addEventListener("input", () => { void this.evaluateEnteredName(); });
    this.elements.changePlayer.addEventListener("click", () => this.beginPlayerChange());
    this.elements.cancelPlayerSelection.addEventListener("click", () => this.cancelPlayerChange());
    this.elements.soundToggle.addEventListener("change", () => this.toggleSounds());
    this.elements.retrySound.addEventListener("click", () => {
      this.elements.soundIssue.hidden = true;
      void this.sounds.retryFromUserGesture();
    });
    this.elements.musicToggle.addEventListener("change", () => this.changeMusicOutput());
    this.elements.musicAction.addEventListener("click", () => this.testSpeaker());
    this.elements.outputCheckSheet.addEventListener("keydown", (event) => {
      if (event.key !== "Tab") return;
      const actions = [this.elements.heardOutput, this.elements.replayOutput, this.elements.cancelOutput]
        .filter((button) => !button.disabled);
      const index = actions.indexOf(this.document.activeElement);
      event.preventDefault();
      if (actions.length === 0) return;
      const next = index < 0 ? (event.shiftKey ? actions.length - 1 : 0)
        : (index + (event.shiftKey ? -1 : 1) + actions.length) % actions.length;
      actions[next].focus();
    });
    this.elements.heardOutput.addEventListener("click", () => { void this.output.confirmHeard(); });
    this.elements.replayOutput.addEventListener("click", () => this.output.replay());
    this.elements.cancelOutput.addEventListener("click", () => { void this.output.cancel(); });
    this.elements.openControls.addEventListener("click", () => this.openControls());
    this.elements.invitePlayers.addEventListener("click", () => this.openInvitation());
    this.elements.closeInvite.addEventListener("click", () => this.closeInvitation());
    this.elements.inviteDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      this.closeInvitation();
    });
    this.elements.inviteDialog.addEventListener("keydown", (event) => {
      if (event.key === "Tab") event.preventDefault();
    });
    const { scoringGuideButton, entryScoringGuideButton, scoringGuide } = this.elements;
    for (const button of [scoringGuideButton, entryScoringGuideButton]) {
      button.addEventListener("click", () => {
        this.guideOpener = button;
        scoringGuide.showModal();
      });
    }
    scoringGuide.addEventListener("close", () => {
      if (!scoringGuide.open && this.guideOpener?.getClientRects().length) this.guideOpener.focus();
    });
    scoringGuide.addEventListener("keydown", (event) => {
      // Close is the dialog's only interactive control.
      if (event.key === "Tab") event.preventDefault();
    });
    scoringGuide.addEventListener("click", (event) => {
      if (event.target !== scoringGuide) return;
      const { left, right, top, bottom } = scoringGuide.getBoundingClientRect();
      if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) {
        scoringGuide.close();
      }
    });
    this.elements.backToGame.addEventListener("click", () => this.returnToGame());
    this.elements.playlistSearch.addEventListener("input", () => {
      this.elements.playlistOptions.scrollTop = 0;
      const model = buildLobbyModel(this.projection, this.playlistCatalog);
      if (model?.canSelectPlaylists && this.playlistDiscovery) this.renderPlaylistChoices(model);
    });
    this.elements.preparePlaylistAgain.addEventListener("click", () => {
      const playlistId = this.projection?.selected_playlist_ids?.[0];
      if (this.playlistCatalog.some((playlist) => playlist.playlist_id === playlistId)) {
        void this.selectPlaylist(playlistId);
      }
    });
    this.elements.editSettings.addEventListener("click", () => this.openSettings());
    this.elements.closeSettings.addEventListener("click", () => {
      this.closeSettings();
      this.elements.editSettings.focus();
    });
    this.elements.restoreSettings.addEventListener("click", () => { void this.restoreFactorySettings(); });
    this.elements.settingsForm.addEventListener("submit", (event) => {
      event.preventDefault();
      void this.submitSettings();
    });
    this.elements.acknowledgeEligibilityWarning.addEventListener("click", () => this.dismissEligibilityWarning());
    this.elements.startGame.addEventListener("click", () => { void this.startGame(); });
    this.elements.playSong.addEventListener("click", () => { void this.playSong(); });
    this.elements.endGame.addEventListener("click", () => this.confirmEndGame());
    this.elements.closeGame.addEventListener("click", () => { void this.closeGame(); });
    this.elements.correctionForm.addEventListener("submit", (event) => {
      event.preventDefault();
      void this.correctScore();
    });
    this.elements.surrender.addEventListener("click", () => { void this.submitRoundAction("surrender"); });
    this.elements.buzz.addEventListener("click", () => { void this.submitRoundAction("buzz"); });
    this.elements.revealAnswer.addEventListener("click", () => { void this.revealAnswer(); });
    this.elements.scoringControls.addEventListener("change", (event) => {
      void this.selectScore(event.target.value);
    });
    this.elements.acceptScore.addEventListener("click", () => { void this.acceptScore(); });
    this.elements.acknowledgePreparationFailure.addEventListener("click", () => {
      void this.acknowledgePreparationFailure();
    });
    this.elements.noAudioTarget.addEventListener("close", () => {
      if (!this.elements.lobbyView.hidden && !this.elements.playSong.hidden) this.elements.playSong.focus();
    });
    this.elements.discardGame.addEventListener("click", () => this.confirmDiscardGame());
    this.elements.transferSongmaster.addEventListener("click", () => this.confirmTransfer());
    this.elements.confirmCancel.addEventListener("click", () => this.closeConfirmation());
    this.elements.confirmAction.addEventListener("click", () => { void this.runConfirmation(); });
    this.elements.confirmSheet.addEventListener("keydown", (event) => this.handleConfirmationKey(event));
    this.elements.confirmSheet.addEventListener("click", (event) => {
      if (event.target === this.elements.confirmSheet && this.pendingConfirmation?.dismissOnBackdrop) {
        this.closeConfirmation();
      }
    });
    globalThis.window?.addEventListener("pagehide", () => this.socket.disconnect(), { once: true });
    this.renderSoundPreference();
    this.render();
  }

  receiveState(state, messageType) {
    this.liveScoring.receive(state);
    const enteringFinished = this.projection?.state !== "finished" && state.state === "finished";
    const liveCompletion = isLiveCompletion(this.projection, state, messageType);
    const model = buildLobbyModel(state, this.playlistCatalog);
    const membershipChanged = state.game_session_id !== this.projection?.game_session_id
      || state.recipient?.public_participant_id !== this.projection?.recipient?.public_participant_id;
    if (state.active === false || state.state !== "playing" || membershipChanged
      || state.recipient?.surrendered
      || state.current_round?.round_id !== this.projection?.current_round?.round_id
      || state.recipient?.has_authoritative_connection !== true) {
      this.pendingRoundAction = null;
    }
    if (this.pendingScoreSelection) {
      const { scoringRoundId, scoringChoice } = buildGameplayModel(state);
      if (membershipChanged || scoringRoundId !== this.pendingScoreSelection.roundId
        || scoringChoice === this.pendingScoreSelection.choice) {
        this.pendingScoreSelection = null;
      }
    }
    const leavingControls = (this.controlsOpen || this.selectingPlayer) && (
      membershipChanged || !model?.canOpenControls
    );
    const lostSongmaster = this.controlsOpen && this.projection?.recipient?.is_songmaster === true
      && !model?.isSongmaster;
    const focusInSongmasterControls = lostSongmaster && (
      this.elements.songmasterControls.contains(this.document.activeElement)
      || this.pendingConfirmation || this.eligibilityWarning
    );
    if (leavingControls) {
      this.controlsOpen = false;
      this.resetPlayerSelection();
    }
    if (leavingControls || lostSongmaster) {
      this.closeSettings();
      this.dismissEligibilityWarning();
    }
    const previousAudioEnabled = this.projection?.recipient?.audio_enabled === true;
    if (state.active === false) {
      this.stopConfetti();
      this.projection = null;
      this.socket.forgetMembership();
      this.discovery = { active_game_exists: false, joinable: false, state: "no_game", songmaster_display_name: null };
    } else {
      this.projection = state;
      this.socket.rememberMembership(state.game_session_id);
    }
    if (membershipChanged || state.active === false) {
      this.output.reset({ retainCapability: model?.musicEnabled ?? previousAudioEnabled });
    } else if (leavingControls) this.output.dismissUnconfirmedCheck();
    this.restoreOutputCapability();
    this.render();
    if (enteringFinished && !this.elements.finishedView.hidden) this.elements.finishedTitle.focus();
    if (liveCompletion) {
      const results = buildFinalResults(state);
      if (results.winners.length > 0) {
        this.celebrate(state.game_session_id);
        if (results.isWinner && this.sounds.enabled) void this.sounds.play("winnerCheer", { transient: true });
      }
    }
    if (leavingControls && !this.elements.lobbyView.hidden) this.elements.lobbyTitle.focus();
    if (focusInSongmasterControls && !this.elements.controlsView.hidden) {
      this.elements.backToGame.focus();
    }
  }

  restoreOutputCapability() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (model?.canChangeMusic && this.projection.recipient.has_authoritative_connection
      && !this.projection.suspended_for_songmaster_recovery && this.socket.connected) {
      void this.output.restoreCapability(this.projection.recipient);
    }
  }

  render() {
    const connected = this.connectionStatus === "connected";
    const showingEntry = connected && (!this.projection || this.selectingPlayer);
    this.renderConnectionStatus();
    this.elements.connectionView.hidden = connected;
    this.elements.entryView.hidden = !showingEntry;
    const showingControls = connected && !showingEntry && this.controlsOpen;
    this.elements.controlsView.hidden = !showingControls;
    const showingFinished = connected && !showingEntry && this.projection?.state === "finished";
    this.elements.finishedView.hidden = !showingFinished;
    this.elements.lobbyView.hidden = !connected || showingEntry || showingControls || showingFinished;
    const idleScoring = showingEntry && !this.projection && this.discovery?.scoring;
    this.elements.entryScoringGuideButton.hidden = !idleScoring;
    if (idleScoring) this.renderScoringGuide(idleScoring);
    if (this.elements.lobbyView.hidden) {
      this.elements.buzz.disabled = true;
      this.liveScoring.render(false);
    }
    if (showingFinished) this.elements.invitePlayers.hidden = true;
    const controlsModel = showingControls ? buildLobbyModel(this.projection, this.playlistCatalog) : null;
    let playlistRequest;
    if (controlsModel?.canSelectPlaylists) {
      if (this.playlistDiscovery === null) {
        playlistRequest = { status: "loading", unavailable: [] };
        this.playlistDiscovery = playlistRequest;
      }
    } else if (this.playlistDiscovery !== null) {
      this.playlistDiscovery = null;
      this.playlistCatalog = [];
      this.elements.playlistOptions.replaceChildren();
    }
    if (!connected) this.renderConnectView();
    else if (showingEntry) this.renderEntry();
    else if (showingFinished) this.renderFinished();
    else if (controlsModel) this.renderControls(controlsModel);
    else if (this.projection) this.renderRoom();
    this.renderOutputSheet();
    this.renderEligibilityWarning();
    if (this.elements.scoringGuide.open && !this.guideOpener?.getClientRects().length) {
      this.elements.scoringGuide.close();
    }
    if (this.elements.inviteDialog.open && (
      this.elements.lobbyView.hidden || this.elements.invitePlayers.disabled
    )) this.closeInvitation();
    if (this.elements.noAudioTarget.open && (
      this.elements.lobbyView.hidden || !buildGameplayModel(this.projection).canPlay
    )) this.elements.noAudioTarget.close();
    if (this.pendingConfirmation) {
      const model = this.pendingConfirmation.inRoom && !this.elements.lobbyView.hidden
        ? buildLobbyModel(this.projection, this.playlistCatalog) : controlsModel;
      if (!model || !this.pendingConfirmation.isAllowed(model)) this.closeConfirmation();
    }
    if (playlistRequest) void this.loadPlaylists(playlistRequest);
  }

  openInvitation() {
    const { invitePlayers, inviteDialog, inviteQr, lobbyView } = this.elements;
    if (lobbyView.hidden || invitePlayers.disabled || inviteDialog.open) return;
    inviteQr.src = inviteQr.dataset.src;
    inviteDialog.showModal();
  }

  closeInvitation() {
    const { inviteDialog, invitePlayers, lobbyTitle, displayName, connect, soundToggle } = this.elements;
    inviteDialog.close();
    const target = [invitePlayers, lobbyTitle, displayName, connect, soundToggle]
      .find((element) => !element.disabled && element.getClientRects().length > 0);
    target?.focus();
  }

  openControls() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canOpenControls || !this.socket.connected) return;
    this.controlsOpen = true;
    this.elements.playlistSearch.value = "";
    this.elements.playlistOptions.scrollTop = 0;
    this.render();
    this.elements.backToGame.focus();
  }

  returnToGame() {
    this.controlsOpen = false;
    this.closeSettings();
    this.output.dismissUnconfirmedCheck();
    this.render();
    this.elements.openControls.focus();
  }

  renderConnectionStatus() {
    const labels = {
      disconnected: "Not connected",
      connecting: "Connecting…",
      reconnecting: "Reconnecting…",
      connected: "Connected",
    };
    const label = labels[this.connectionStatus] ?? "Not connected";
    if (this.elements.connectionLabel.textContent !== label) this.elements.connectionLabel.textContent = label;
    const statusClass = {
      connected: "status-ok",
      connecting: "status-warning status-pending",
      reconnecting: "status-warning",
    }[this.connectionStatus] ?? "status-warning";
    this.elements.connectionDot.className = `status-dot ${statusClass}`.trim();
    this.elements.connectionStatus.classList.toggle("online", this.connectionStatus === "connected");
  }

  renderConnectView() {
    const busy = this.actions.pending === "connect" || ["connecting", "reconnecting"].includes(this.connectionStatus);
    this.elements.connect.disabled = busy;
    this.elements.connect.textContent = busy ? "Connecting…" : "Connect to Game";
  }

  renderEntry() {
    const { playerName, lastPlayerName } = this.socket;
    let presentation = entryPresentation(this.discovery, playerName);
    if (this.selectingPlayer) {
      presentation = { eyebrow: "Current Game", title: "Change Player",
        detail: "The outgoing player keeps their score. The new player starts at zero.", action: "change" };
    }
    this.membershipAction = presentation.action;
    this.elements.entryEyebrow.textContent = presentation.eyebrow;
    this.elements.entryTitle.textContent = presentation.title;
    this.elements.entryTitle.classList.toggle("create-game-title", this.membershipAction === "create");
    this.elements.entryDetail.textContent = presentation.detail;
    this.elements.membershipForm.hidden = this.membershipAction === null;
    this.elements.cancelPlayerSelection.hidden = !this.selectingPlayer;

    const editable = ["identify", "change"].includes(this.membershipAction);
    this.elements.displayName.hidden = !editable;
    this.elements.displayNameLabel.hidden = !editable;
    this.elements.nameGuidance.hidden = this.membershipAction !== "change";
    if (this.renderedEntryAction !== this.membershipAction) {
      this.renderedEntryAction = this.membershipAction;
      this.elements.displayName.value = this.membershipAction === "identify" ? lastPlayerName : "";
      this.nameEvaluation = null;
    }
    const namePresentation = playerNamePresentation(this.nameEvaluation, this.elements.displayName.value);
    this.elements.nameGuidance.textContent = this.nameEvaluation?.availability === "returning"
      ? "Enter a different name to change players." : namePresentation.message;
    this.elements.nameGuidance.className = `name-guidance ${namePresentation.tone}`.trim();
    const labels = { create: "Create Game", join: "Join Game", identify: "Continue", change: "Change Player" };
    const pending = this.actions.pending !== null;
    this.elements.membershipAction.textContent = pending ? "Please Wait…" : labels[this.membershipAction] ?? "";
    this.elements.cancelPlayerSelection.disabled = pending;
    this.elements.membershipAction.disabled = pending || this.nameEvaluationPending
      || (editable && !this.elements.displayName.value.trim())
      || (this.selectingPlayer && this.nameEvaluation?.availability !== "new");
    this.elements.displayName.disabled = pending;
  }

  renderRoom() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model) return;
    const gameplay = model.isLobby ? null : buildGameplayModel(this.projection);
    const { gamePhase, lobbyTitle, gameplayPanel, waitingCard, gameSetup, lobbyToolbar } = this.elements;
    gamePhase.hidden = !model.isLobby;
    const title = gameplay?.phase ?? "Game Lobby";
    if (lobbyTitle.textContent !== title) lobbyTitle.textContent = title;
    gameplayPanel.hidden = model.isLobby;
    waitingCard.hidden = !model.isLobby;
    gameSetup.hidden = !model.isLobby;
    lobbyToolbar.hidden = !model.canOpenControls;
    this.elements.endGame.hidden = !permitsGameOperation(this.projection, "end_game");
    this.elements.endGame.disabled = this.pendingCommand !== null;
    lobbyToolbar.parentElement.classList.toggle("gameplay-heading", !!gameplay);

    if (gameplay) {
      const { playSong, acknowledgePreparationFailure, buzz, buzzWinner, roundDetail } = this.elements;
      playSong.hidden = !gameplay.canPlay && !gameplay.canFinish;
      playSong.disabled = playSong.hidden || this.pendingCommand !== null;
      playSong.textContent = gameplay.canFinish ? "Finish Game" : "Play Song";
      acknowledgePreparationFailure.hidden = !gameplay.failedPreparationId;
      acknowledgePreparationFailure.disabled = !gameplay.failedPreparationId || this.pendingCommand !== null;
      buzz.disabled = !gameplay.buzzRoundId || !this.socket.connected || this.pendingRoundAction !== null;
      buzz.hidden = gameplay.isScoring;
      const { surrenderRow, surrender, surrenderCount } = this.elements;
      const round = this.projection.current_round;
      const playing = this.projection.state === "playing";
      const surrendered = playing && this.projection.recipient?.surrendered === true;
      surrenderRow.hidden = !playing || !round?.eligible_connected_count;
      surrender.hidden = !gameplay.buzzRoundId && !surrendered;
      surrender.disabled = buzz.disabled;
      surrender.textContent = surrendered ? "You gave up" : "I Give Up!";
      const count = surrenderRow.hidden ? "" : `${round.surrendered_count} of ${round.eligible_connected_count} gave up`;
      if (surrenderCount.textContent !== count) surrenderCount.textContent = count;
      const sendingBuzz = this.pendingRoundAction?.operation === "buzz";
      this.liveScoring.render(
        !buzz.disabled || surrendered || this.pendingRoundAction?.operation === "surrender",
        sendingBuzz || this.projection.state === "awaiting_reveal",
      );
      const status = gameplay.buzzRoundId && sendingBuzz ? "Sending buzz…" : gameplay.status;
      if (buzzWinner.textContent !== gameplay.buzzWinner) buzzWinner.textContent = gameplay.buzzWinner;
      if (roundDetail.textContent !== status) roundDetail.textContent = status;
      this.elements.displayedSong.hidden = !gameplay.songPosition && !gameplay.songPlaylist;
      this.elements.songPosition.textContent = gameplay.songPosition;
      this.elements.songPlaylist.textContent = gameplay.songPlaylist;
      this.elements.songAnswer.textContent = gameplay.songAnswer;
      this.elements.songAnswer.hidden = !gameplay.songAnswer;
      this.renderScoring(gameplay);
    } else {
      this.liveScoring.render(false);
      this.elements.waitingTitle.textContent = model.isSongmaster ? "Set Up the Game" : `Waiting for ${model.songmasterName}`;
      this.elements.waitingDetail.textContent = model.isSongmaster
        ? (model.selectedIds.length ? "Confirm music output before playing a song." : "Select a playlist in Controls and confirm music output.")
        : "The Songmaster is preparing the game.";
    }

    this.renderPlaylists(model);
    this.elements.settingOffset.textContent = formatUnit(model.settings.playbackOffsetSeconds, "s");
    this.elements.settingDuration.textContent = formatUnit(model.settings.playbackDurationSeconds, "s");
    this.elements.settingPlateau.textContent = formatUnit(model.settings.speedBonusPlateauPercent, "%");
    this.renderScoringGuide(this.projection.scoring, model.settings.speedBonusPlateauPercent);
    this.renderParticipants(model.roster);
    this.renderSongmasterActions(model);
  }

  renderFinished() {
    const { finalStandings, winnerPanels, trophyIcon, closeGame, finishedRecovery } = this.elements;
    const { standings, winners } = buildFinalResults(this.projection);
    const trophy = () => trophyIcon.content.cloneNode(true);
    const textElement = (tag, className, content) => {
      const element = this.document.createElement(tag);
      element.className = className;
      element.textContent = content;
      return element;
    };
    const row = ({ display_name: name, score }, marker) => {
      const item = this.document.createElement("li");
      item.className = "participant final-row";
      item.append(marker, textElement("span", "participant-copy", name),
        textElement("span", "participant-score", `${score} pts`));
      return item;
    };
    finalStandings.replaceChildren(...standings.map((standing) => row(standing,
      textElement("span", "final-rank", `#${standing.rank}`))));
    winnerPanels.hidden = winners.length === 0;
    winnerPanels.className = winners.length === 2 ? "winner-panels winner-pair" : "winner-panels";
    winnerPanels.replaceChildren();
    if (winners.length > 2) {
      const panel = this.document.createElement("section");
      panel.className = "winner-panel";
      const list = this.document.createElement("ul");
      list.className = "participant-list";
      list.append(...winners.map((winner) => row(winner, trophy())));
      panel.append(textElement("h2", "winner-label", "Tied for First"), list);
      winnerPanels.append(panel);
    } else {
      for (const winner of winners) {
        const panel = this.document.createElement("section");
        panel.className = "winner-panel winner-card";
        panel.append(trophy(), textElement("h2", "winner-label", winners.length === 1
          ? "Winner" : "Tied for First"), textElement("p", "winner-name", winner.display_name),
        textElement("p", "winner-score", `${winner.score} pts`));
        winnerPanels.append(panel);
      }
    }
    closeGame.hidden = !permitsGameOperation(this.projection, "close_game");
    closeGame.disabled = this.pendingCommand !== null;
    finishedRecovery.hidden = !this.projection.suspended_for_songmaster_recovery;
  }

  celebrate(gameId) {
    this.confettiFrame = requestAnimationFrame(() => {
      this.confettiFrame = undefined;
      if (this.projection?.game_session_id !== gameId || this.elements.finishedView.hidden) return;
      const overlay = this.document.createElement("div");
      overlay.className = "confetti";
      overlay.setAttribute("aria-hidden", "true");
      this.document.body.append(overlay);
      this.confetti = overlay;
      const colors = ["#FFD166", "#FFF0B8", "#84ADFF", "#F5F5FA"];
      for (let index = 0; index < 70; index += 1) {
        const piece = this.document.createElement("span");
        piece.style.left = `${Math.random() * 100}%`;
        piece.style.backgroundColor = colors[index % colors.length];
        overlay.append(piece);
        const drift = Math.round((Math.random() - 0.5) * 160);
        piece.animate([
          { transform: "translateY(-1rem)", opacity: 0 },
          { opacity: 0.8, offset: 0.15 },
          { transform: `translate(${drift}px, 102vh) rotate(${drift * 9}deg)`, opacity: 0 },
        ], { duration: 3800 + Math.random() * 1100, delay: Math.random() * 1100, fill: "both" });
      }
      this.confettiTimer = setTimeout(() => this.stopConfetti(), 6000);
    });
  }

  stopConfetti() {
    if (this.confettiFrame !== undefined) cancelAnimationFrame(this.confettiFrame);
    this.confettiFrame = undefined;
    clearTimeout(this.confettiTimer);
    this.confetti?.remove();
    this.confetti = null;
  }

  renderScoringGuide(rules, plateauPercent) {
    const { scoringGuide, guideCurve, guideMultiplier, guidePlateauDuration, guideRampDuration } = this.elements;
    guideMultiplier.hidden = !rules;
    if (!rules || this.guideRules === rules) return;
    this.guideRules = rules;
    const { duration_seconds: duration, plateau_end_seconds: plateau } = rules;
    guidePlateauDuration.textContent = `${plateau.toFixed(2)}s`;
    guideRampDuration.textContent = `${(duration - plateau).toFixed(2)}s`;
    for (const value of scoringGuide.querySelectorAll("[data-guide-base]")) {
      value.textContent = rules.base_points[value.dataset.guideBase];
    }
    drawScoringGraph(guideCurve, rules, plateauPercent ?? (plateau / duration) * 100);
  }

  renderScoring(gameplay) {
    const { revealAnswer, scoringControls, provisionalScore, pendingScore, acceptScore } = this.elements;
    const commandPending = this.pendingCommand !== null || this.pendingScoreSelection !== null;
    const { scoreCorrection, correctionChoice, saveCorrection } = this.elements;
    const correctionRoundId = gameplay.correctionRoundId ?? "";
    if (scoreCorrection.dataset.roundId !== correctionRoundId) {
      scoreCorrection.dataset.roundId = correctionRoundId;
      scoreCorrection.open = false;
      correctionChoice.value = "";
    }
    scoreCorrection.hidden = !correctionRoundId;
    correctionChoice.disabled = commandPending || !correctionRoundId;
    saveCorrection.disabled = correctionChoice.disabled;
    revealAnswer.hidden = !gameplay.revealRoundId;
    revealAnswer.disabled = commandPending;
    scoringControls.hidden = !gameplay.scoringRoundId;
    scoringControls.disabled = !gameplay.scoringRoundId;
    acceptScore.disabled = commandPending || !gameplay.canAcceptScore;
    for (const choice of scoringControls.querySelectorAll("input")) {
      choice.checked = choice.value === gameplay.scoringChoice;
    }
    provisionalScore.textContent = gameplay.scoringRoundId
      ? (gameplay.scoringChoice ? gameplay.provisionalScore : "Select a choice to preview the score.")
      : "";
    pendingScore.hidden = !!gameplay.scoringRoundId || !gameplay.provisionalScore;
    if (pendingScore.textContent !== gameplay.provisionalScore) {
      pendingScore.textContent = gameplay.provisionalScore;
    }
  }

  async evaluateEnteredName() {
    const generation = ++this.nameEvaluationGeneration;
    const name = this.elements.displayName.value;
    this.nameEvaluation = null;
    if (this.membershipAction !== "change" || !name.trim()) {
      this.nameEvaluationPending = false;
      this.render();
      return;
    }
    this.nameEvaluationPending = true;
    this.render();
    try {
      const evaluation = await this.socket.sendCommand("evaluate_player_name", { display_name: name });
      if (generation !== this.nameEvaluationGeneration) return;
      this.nameEvaluation = evaluation;
    } catch (error) {
      if (generation !== this.nameEvaluationGeneration) return;
      this.nameEvaluation = { availability: "unavailable", display_name: null, message: publicMessage(error) };
    } finally {
      if (generation === this.nameEvaluationGeneration) {
        this.nameEvaluationPending = false;
        this.render();
      }
    }
  }

  async completeMembershipSelection(name) {
    const action = this.membershipAction;
    let result;
    if (action === "identify") result = await this.actions.identify(name);
    else if (action === "create") result = await this.actions.create();
    else if (action === "join") result = await this.actions.join();
    else if (action === "change" && this.nameEvaluation?.availability === "new"
      && !this.nameEvaluationPending) result = await this.actions.change(name);
    if (!result) return;
    this.resetPlayerSelection();
    this.render();
  }

  beginPlayerChange() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!this.controlsOpen || !model?.canChangePlayer || !this.socket.connected) return;
    this.clearMessages();
    this.selectingPlayer = true;
    this.renderedEntryAction = null;
    this.render();
    this.elements.displayName.focus();
  }

  cancelPlayerChange() {
    if (!this.selectingPlayer || this.actions.pending !== null) return;
    this.resetPlayerSelection();
    this.render();
    this.elements.changePlayer.focus();
  }

  resetPlayerSelection() {
    this.selectingPlayer = false;
    this.nameEvaluationGeneration += 1;
    this.nameEvaluationPending = false;
    this.renderedEntryAction = null;
  }

  renderPlayerControls(model) {
    this.elements.changePlayer.disabled = !model.canChangePlayer || this.outputState.pending;
    this.elements.changePlayer.title = "Choose another player on this browser.";;
    this.renderMusic(model);
  }

  renderMusic(model) {
    const checking = ["checking", "error", "enabling"].includes(this.outputState.state);
    const enabled = model.musicEnabled;
    const label = model.musicReady && enabled ? "Ready" : (enabled || checking ? "Check Needed" : "Off");
    if (this.elements.musicStatus.textContent !== label) this.elements.musicStatus.textContent = label;
    this.elements.musicStatusWarning.toggleAttribute("hidden", !enabled || model.musicReady);
    this.elements.musicStatusReady.toggleAttribute("hidden", !model.musicReady || !enabled);
    this.elements.musicToggle.checked = enabled || checking;
    this.elements.musicToggle.disabled = !model.canChangeMusic || this.outputState.pending;
    this.elements.musicAction.disabled = !model.canChangeMusic || !enabled || this.outputState.pending;
  }

  renderPlaylists(model) {
    const playlist = model.selectedPlaylists[0];
    const summary = playlist ? `${playlist.name} · ${playlistSongCount(playlist)}`
      : "None Selected";
    if (this.elements.selectedPlaylist.textContent !== summary) {
      this.elements.selectedPlaylist.textContent = summary;
    }
  }

  renderPlaylistChoices(model) {
    const query = this.elements.playlistSearch.value.trim().toLowerCase();
    const { playlistOptions, playlistStatus, playlistUnavailable, preparePlaylistAgain } = this.elements;
    if (!playlistOptions.hasChildNodes()) {
      playlistOptions.append(...model.playlistCatalog.map((playlist) => {
        const row = playlistChoiceElement(this.document, playlist);
        const radio = row.firstElementChild;
        radio.addEventListener("click", (event) => {
          if (this.pendingCommand !== null) event.preventDefault();
        });
        radio.addEventListener("change", () => { void this.selectPlaylist(playlist.playlistId); });
        return row;
      }));
    }

    let matches = 0;
    model.playlistCatalog.forEach((playlist, index) => {
      const row = playlistOptions.children[index];
      const radio = row.firstElementChild;
      const matchesSearch = playlist.name.toLowerCase().includes(query);
      row.hidden = !matchesSearch;
      if (matchesSearch) matches += 1;
      radio.checked = playlist.selected;
      radio.setAttribute("aria-disabled", String(this.pendingCommand !== null));
    });

    const discovery = this.playlistDiscovery;
    const status = discovery.status === "loading" ? "Loading playlists…"
      : discovery.status === "failed" ? "Playlists could not be loaded. Reopen Controls to retry."
      : model.playlistCatalog.length === 0 ? "No playlists are available."
      : matches === 0 ? "No playlists match your search." : "";
    playlistStatus.textContent = status;
    playlistOptions.hidden = !!status;
    playlistUnavailable.hidden = discovery.unavailable.length === 0;
    playlistUnavailable.textContent = discovery.unavailable.length
      ? `Playlist integrity problem. Unavailable playlists: ${discovery.unavailable.join(", ")}.` : "";
    preparePlaylistAgain.hidden = !model.playlistCatalog.some((playlist) => playlist.selected);
    preparePlaylistAgain.disabled = this.pendingCommand !== null;
  }

  renderParticipants(participants) {
    const connectedCount = participants.filter((participant) => participant.connected).length;
    this.elements.participantCount.textContent = `${connectedCount} of ${participants.length} here`;
    this.elements.participantList.replaceChildren(...participants.map(
      (participant) => participantElement(this.document, participant),
    ));
  }

  renderSongmasterActions(model) {
    this.elements.openControls.hidden = !model.canOpenControls;
    const { invitePlayers, inviteQr } = this.elements;
    const hasAddress = inviteQr.dataset.src.startsWith("data:image/svg+xml");
    invitePlayers.hidden = !model.isSongmaster || !model.canOpenControls;
    invitePlayers.disabled = !model.canInvite || !hasAddress || !this.socket.connected;
    invitePlayers.title = hasAddress ? "Invite Players" : "Set WST_PUBLIC_URL to enable invitations.";
    this.elements.songmasterActions.hidden = !(model.isSongmaster && model.isLobby);
    if (this.elements.songmasterActions.hidden) return;
    this.elements.readinessText.textContent = model.startReadiness;
    this.elements.readinessDot.className = `status-dot ${model.canStart ? "status-ok" : "status-warning"}`;
    this.elements.startGame.disabled = !model.canStart || this.pendingCommand !== null;
    this.elements.startGame.textContent = this.pendingCommand === "start_game" ? "Starting…" : "Start Game";
  }

  renderControls(model) {
    this.elements.backToGame.textContent = model.isLobby ? "Back to Lobby" : "Back to Game";
    this.renderPlayerControls(model);
    this.elements.songmasterControls.hidden = !model.isSongmaster;
    if (!model.isSongmaster) return;

    this.elements.playlistControls.hidden = !model.canSelectPlaylists;
    const prepared = model.selectedPlaylists[0];
    this.elements.playlistLocked.textContent = model.canSelectPlaylists && prepared
      ? `Prepared selection: ${prepared.name} · ${playlistSongCount(prepared)}`
      : prepared?.name ?? "No playlist selected.";
    if (model.canSelectPlaylists) this.renderPlaylistChoices(model);

    const { playbackOffsetSeconds, playbackDurationSeconds, speedBonusPlateauPercent } = model.settings;
    this.elements.settingsCurrent.textContent = [
      `Offset ${formatUnit(playbackOffsetSeconds, "s")}`,
      `Duration ${formatUnit(playbackDurationSeconds, "s")}`,
      `Speed Plateau ${formatUnit(speedBonusPlateauPercent, "%")}`,
    ].join(" · ");
    this.elements.editSettings.hidden = !model.canEditSettings;
    this.elements.editSettings.disabled = this.pendingCommand !== null;
    const settingsBusy = this.pendingCommand !== null || this.factoryRequest !== null;
    for (const field of [
      this.elements.settingsOffset, this.elements.settingsDuration, this.elements.settingsPlateau,
      this.elements.saveSettings, this.elements.restoreSettings,
    ]) field.disabled = !model.canEditSettings || settingsBusy;
    if (!model.canEditSettings) this.closeSettings();

    this.elements.administration.hidden = !model.canTransfer && !model.canCancel;
    this.elements.discardGame.hidden = !model.canCancel;
    this.elements.discardGame.disabled = this.pendingCommand !== null;
    this.elements.transferControls.hidden = !model.canTransfer;
    const currentValue = this.elements.transferRecipient.value;
    const targets = model.participants.filter((participant) => participant.connected && !participant.isSelf)
      .sort((a, b) => compareNames(a.displayName, b.displayName, a.publicParticipantId, b.publicParticipantId));
    const options = [optionElement(this.document, "", targets.length ? "Choose a Connected Player" : "No Connected Player Available")];
    options.push(...targets.map((participant) => optionElement(this.document, participant.publicParticipantId, participant.displayName)));
    this.elements.transferRecipient.replaceChildren(...options);
    if (targets.some((participant) => participant.publicParticipantId === currentValue)) this.elements.transferRecipient.value = currentValue;
    this.elements.transferRecipient.disabled = this.pendingCommand !== null || targets.length === 0;
    this.elements.transferSongmaster.disabled = this.pendingCommand !== null || targets.length === 0 || !this.elements.transferRecipient.value;
    this.elements.transferRecipient.onchange = () => {
      this.elements.transferSongmaster.disabled = !this.elements.transferRecipient.value || this.pendingCommand !== null;
    };
  }

  renderOutputSheet() {
    const open = !this.elements.controlsView.hidden
      && ["checking", "error", "enabling"].includes(this.outputState.state);
    const wasOpen = !this.elements.outputCheckSheet.hidden;
    this.elements.outputCheckSheet.hidden = !open;
    this.elements.controlsView.inert = open;
    if (!open) {
      if (wasOpen && !this.elements.controlsView.hidden) {
        const trigger = this.outputTrigger;
        (trigger && !trigger.disabled ? trigger : this.elements.musicToggle).focus();
      }
      return;
    }
    const failed = this.outputState.state === "error";
    const enabling = this.outputState.state === "enabling";
    this.elements.outputCheckDetail.textContent = failed
      ? "The voice recording did not play. Retry it, or cancel and leave music off."
      : (enabling ? "Saving your confirmed music output…" : "Confirm only if you heard the entire phrase.");
    this.elements.heardOutput.disabled = enabling || !this.outputState.playbackStarted;
    this.elements.replayOutput.disabled = enabling;
    this.elements.cancelOutput.disabled = enabling;
    if (!wasOpen) this.elements.replayOutput.focus();
  }

  async loadPlaylists(request) {
    try {
      const response = await this.fetch("/api/playlists", { cache: "no-store" });
      if (!response.ok) throw new Error("Playlists could not be loaded.");
      const payload = await response.json();
      if (!Array.isArray(payload.playlists)) throw new Error("Playlist data was invalid.");
      if (this.playlistDiscovery !== request) return;
      const catalog = payload.playlists.filter((playlist) => (
        typeof playlist?.playlist_id === "string" && typeof playlist?.name === "string"
      )).sort(comparePlaylistNames);
      const unavailable = (payload.unavailable_playlists ?? [])
        .filter((playlist) => typeof playlist?.name === "string")
        .sort(comparePlaylistNames).map((playlist) => playlist.name);
      this.playlistCatalog = catalog;
      request.unavailable = unavailable;
      request.status = "loaded";
    } catch {
      if (this.playlistDiscovery !== request) return;
      request.status = "failed";
    }
    this.render();
  }

  changeMusicOutput() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!this.controlsOpen || !model?.canChangeMusic || this.outputState.pending) return;
    this.clearMessages();
    if (this.elements.musicToggle.checked) {
      this.outputTrigger = this.elements.musicToggle;
      this.output.begin();
    } else {
      void this.output.disable();
    }
  }

  testSpeaker() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!this.controlsOpen || !model?.canChangeMusic || !model.musicEnabled || this.outputState.pending) return;
    this.clearMessages();
    this.outputTrigger = this.elements.musicAction;
    this.output.begin({ retainOutput: model.musicReady, alreadyEnabled: true });
  }

  async selectPlaylist(playlistId) {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canSelectPlaylists) return;
    const result = await this.runCommand("select_playlist", "select_playlist", { playlist_id: playlistId });
    if (result?.warning) this.showEligibilityWarning(result.warning);
  }

  openSettings() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canEditSettings) return;
    if (!this.elements.settingsForm.hidden) {
      this.closeSettings();
      return;
    }
    this.fillSettings({
      playback_offset_seconds: model.settings.playbackOffsetSeconds,
      playback_duration_seconds: model.settings.playbackDurationSeconds,
      speed_bonus_plateau_percent: model.settings.speedBonusPlateauPercent,
    });
    this.elements.settingsForm.hidden = false;
    this.elements.settingsCurrent.hidden = true;
    this.elements.editSettings.setAttribute("aria-expanded", "true");
    this.elements.settingsOffset.focus();
  }

  fillSettings(values) {
    this.elements.settingsOffset.value = String(values.playback_offset_seconds ?? "");
    this.elements.settingsDuration.value = String(values.playback_duration_seconds ?? "");
    this.elements.settingsPlateau.value = String(values.speed_bonus_plateau_percent ?? "");
    this.elements.settingsError.hidden = true;
  }

  closeSettings() {
    this.factoryRequest?.abort();
    this.factoryRequest = null;
    this.elements.settingsForm.hidden = true;
    this.elements.settingsCurrent.hidden = false;
    this.elements.editSettings.setAttribute("aria-expanded", "false");
    this.elements.settingsError.hidden = true;
  }

  async restoreFactorySettings() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canEditSettings || this.elements.settingsForm.hidden || this.factoryRequest || this.pendingCommand !== null) return;
    const request = new AbortController();
    this.factoryRequest = request;
    this.clearMessages();
    this.render();
    try {
      const response = await this.fetch("/api/playback-factory-defaults", {
        cache: "no-store", signal: request.signal,
      });
      if (!response.ok) throw new Error("Factory defaults could not be loaded. Check the saved factory values.");
      const values = await response.json();
      if (this.factoryRequest === request) this.fillSettings(values);
    } catch (error) {
      if (this.factoryRequest === request) this.showError(publicMessage(error));
    } finally {
      if (this.factoryRequest === request) {
        this.factoryRequest = null;
        this.render();
        this.elements.restoreSettings.focus();
      }
    }
  }

  async submitSettings() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canEditSettings || this.elements.settingsForm.hidden || this.factoryRequest || this.pendingCommand !== null) return;
    const validated = validateSettingsProposal({
      playbackOffsetSeconds: this.elements.settingsOffset.value,
      playbackDurationSeconds: this.elements.settingsDuration.value,
      speedBonusPlateauPercent: this.elements.settingsPlateau.value,
    });
    if (validated.error) {
      this.elements.settingsError.textContent = validated.error;
      this.elements.settingsError.hidden = false;
      return;
    }
    this.elements.settingsError.hidden = true;
    await this.savePlaybackSettings(validated.proposal);
  }

  async savePlaybackSettings(proposal) {
    const result = await this.runCommand("settings", "set_game_settings", proposal, { quiet: true });
    if (!result) return;
    if (!result.applied) {
      if (this.elements.settingsForm.hidden) return;
      const warnings = result.confirmations_required;
      const details = [];
      if (warnings.includes("long_offset")) {
        details.push(`The playback offset is ${proposal.playback_offset_seconds} seconds. Confirm that you want to use an offset over 120 seconds.`);
      }
      if (warnings.includes("majority_ineligible")) {
        details.push(`${result.warning.ineligible_song_count} of ${result.warning.remaining_song_count} remaining songs are too short for this duration and will be skipped.`);
      }
      this.openConfirmation({
        title: "Save Playback Settings?",
        detail: details.join("\n\n"),
        label: "Save Settings",
        trapFocus: true,
        trigger: this.elements.saveSettings,
        isAllowed: (model) => model.canEditSettings && !this.elements.settingsForm.hidden,
        run: () => {
          this.closeConfirmation();
          return this.savePlaybackSettings({
            ...proposal,
            confirmed_warnings: [...(proposal.confirmed_warnings ?? []), ...warnings],
          });
        },
      });
      return;
    }
    this.closeSettings();
    this.showNotice("Game settings updated.");
    if (result.warning) this.showEligibilityWarning(result.warning);
  }

  renderEligibilityWarning() {
    const warning = this.eligibilityWarning;
    this.elements.eligibilityWarningSheet.hidden = warning === null || !this.elements.outputCheckSheet.hidden;
    if (!warning) return;
    this.elements.warningConditions.textContent = warning.message;
  }

  showEligibilityWarning(warning) {
    if (this.elements.controlsView.hidden || this.elements.songmasterControls.hidden) return;
    try {
      this.eligibilityWarning = eligibilityWarningPresentation(warning);
      this.renderEligibilityWarning();
    } catch (error) {
      this.showError(publicMessage(error));
    }
  }

  dismissEligibilityWarning() {
    this.eligibilityWarning = null;
    this.elements.eligibilityWarningSheet.hidden = true;
  }

  async startGame() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canStart) return;
    const result = await this.runCommand("start_game", "start_game", {}, { quiet: true });
    if (result) this.showNotice("Game started.");
  }

  async playSong() {
    if (!this.socket.connected || this.elements.lobbyView.hidden) return;
    const { canPlay, canFinish } = buildGameplayModel(this.projection);
    if (canFinish) {
      this.sounds.initializeFromUserGesture();
      await this.runCommand("finish_game", "finish_game",
        { game_session_id: this.projection.game_session_id }, { quiet: true });
    } else if (canPlay) {
      await this.runCommand("play_song", "play_song", {}, { quiet: true });
    }
  }

  confirmEndGame() {
    if (!permitsGameOperation(this.projection, "end_game")) return;
    const gameId = this.projection.game_session_id;
    this.openConfirmation({
      title: "End This Game?",
      detail: "The game will finish and final standings will be saved. An unresolved round will not award points.",
      label: "End Game",
      destructive: true,
      dismissOnBackdrop: true,
      inRoom: true,
      trigger: this.elements.endGame,
      isAllowed: () => this.projection?.game_session_id === gameId
        && permitsGameOperation(this.projection, "end_game"),
      run: () => {
        this.sounds.initializeFromUserGesture();
        return this.runCommand("end_game", "end_game", { game_session_id: gameId }, { quiet: true });
      },
    });
  }

  async closeGame() {
    if (!permitsGameOperation(this.projection, "close_game")) return;
    await this.runCommand("close_game", "close_game",
      { game_session_id: this.projection.game_session_id }, { quiet: true });
  }

  async correctScore() {
    const choice = this.elements.correctionChoice.value;
    const roundId = this.projection && buildGameplayModel(this.projection).correctionRoundId;
    if (!roundId || !scoringChoices.has(choice) || this.elements.lobbyView.hidden) return;
    const result = await this.runCommand("correct_score", "correct_score",
      { round_id: roundId, scoring_choice: choice }, { quiet: true });
    if (result && this.elements.scoreCorrection.dataset.roundId === roundId) {
      this.elements.scoreCorrection.open = false;
      this.elements.correctionChoice.value = "";
      this.elements.scoreCorrection.querySelector("summary").focus();
    }
  }

  async submitRoundAction(operation) {
    if (!this.socket.connected || !this.projection || this.elements.lobbyView.hidden || this.pendingRoundAction) return;
    const roundId = buildGameplayModel(this.projection).buzzRoundId;
    if (!roundId) return;
    const submission = { operation };
    this.pendingRoundAction = submission;
    this.clearMessages();
    this.render();
    try {
      // The authenticated socket is already bound to the game and member.
      await this.socket.sendCommand(operation, { round_id: roundId });
      // Keep both actions disabled until the authoritative state reflects the result.
    } catch (error) {
      if (this.pendingRoundAction !== submission) return;
      this.pendingRoundAction = null;
      if (error instanceof CommandError && error.code === "buzz_not_allowed") {
        this.liveScoring.lockOut();
      }
      this.showError(publicMessage(error));
      this.render();
    }
  }

  async acknowledgePreparationFailure() {
    if (!this.socket.connected || this.elements.lobbyView.hidden) return;
    const preparationId = buildGameplayModel(this.projection).failedPreparationId;
    if (!preparationId) return;
    await this.runCommand("acknowledge_audio_preparation_failure", "acknowledge_audio_preparation_failure",
      { preparation_id: preparationId }, { quiet: true });
  }

  async revealAnswer() {
    if (!this.socket.connected || !this.projection || this.elements.lobbyView.hidden) return;
    const roundId = buildGameplayModel(this.projection).revealRoundId;
    if (!roundId) return;
    await this.runCommand("reveal", "reveal", { round_id: roundId }, { quiet: true });
  }

  async selectScore(choice) {
    if (!this.socket.connected || !this.projection || this.elements.lobbyView.hidden) return;
    const gameplay = buildGameplayModel(this.projection);
    if (this.pendingCommand !== null || this.pendingScoreSelection) {
      this.renderScoring(gameplay);
      return;
    }
    const roundId = gameplay.scoringRoundId;
    if (!roundId || !scoringChoices.has(choice) || choice === gameplay.scoringChoice) return;
    const selection = { choice, roundId };
    this.pendingScoreSelection = selection;
    const result = await this.runCommand("select_score", "select_score",
      { round_id: roundId, scoring_choice: choice }, { quiet: true });
    // A command result can arrive before its state update. Keep acceptance
    // disabled until the new choice and award are visible in the projection.
    if (!result && this.pendingScoreSelection === selection) {
      this.pendingScoreSelection = null;
      this.render();
    }
  }

  async acceptScore() {
    if (!this.socket.connected || !this.projection || this.elements.lobbyView.hidden || this.pendingScoreSelection) return;
    const gameplay = buildGameplayModel(this.projection);
    if (!gameplay.canAcceptScore) return;
    await this.runCommand("accept_score", "accept_score", {
      round_id: gameplay.scoringRoundId, scoring_choice: gameplay.scoringChoice,
    }, { quiet: true });
  }

  confirmDisconnect() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!this.controlsOpen || !this.socket.connected || !model?.canOpenControls) return;
    const isSongmaster = model.isSongmaster;
    this.openConfirmation({
      title: "Disconnect from Game?",
      detail: isSongmaster
        ? "This device will disconnect from the current game. Your player name and earned points will be retained.\n\nThe game may assign another connected player as Songmaster. You can reconnect from this device, but you may no longer be Songmaster."
        : "This device will disconnect from the current game. Your player name and any points you've earned will be retained.\n\nYou can reconnect from this device to resume participating.",
      label: "Disconnect",
      destructive: true,
      dismissOnBackdrop: true,
      trigger: this.elements.disconnect,
      isAllowed: (current) => current.isSongmaster === isSongmaster && this.socket.connected,
      run: async () => {
        this.clearMessages();
        try {
          await this.socket.disconnect();
          this.elements.connect.focus();
          return true;
        } catch {
          this.closeConfirmation();
          this.showError("Could not disconnect from the game. Please try again.");
          return false;
        }
      },
    });
  }

  confirmDiscardGame() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canCancel) return;
    const gameId = this.projection.game_session_id;
    this.openConfirmation({
      title: "Discard This Game?",
      detail: "The current game and its player scores will be discarded. Saved playlists will not be affected.",
      label: "Discard Game",
      destructive: true,
      danger: true,
      trigger: this.elements.discardGame,
      isAllowed: (model) => model.canCancel && this.projection?.game_session_id === gameId,
      run: () => this.runCommand("cancel_game", "cancel_game", { game_session_id: gameId }, { quiet: true }),
    });
  }

  confirmTransfer() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    const participantId = this.elements.transferRecipient.value;
    const recipient = model?.participants.find((participant) => participant.publicParticipantId === participantId && participant.connected && !participant.isSelf);
    if (!model?.canTransfer || !recipient) return;
    this.openConfirmation({
      title: `Make ${recipient.displayName} the Songmaster?`,
      detail: "They will immediately receive Songmaster controls. Scores and game setup stay unchanged.",
      label: "Transfer Songmaster",
      cancelLabel: "Go Back",
      isAllowed: (model) => model.canTransfer && model.participants.some(
        (participant) => participant.publicParticipantId === participantId && participant.connected,
      ),
      run: () => this.runCommand("transfer_songmaster", "transfer_songmaster", { recipient_public_participant_id: participantId }, { quiet: true }),
    });
  }

  openConfirmation(confirmation) {
    if (this.pendingConfirmation) return;
    this.pendingConfirmation = confirmation;
    const { appShell, confirmTitle, confirmDetail, confirmAction, confirmCancel, confirmSheet } = this.elements;
    const destructive = confirmation.destructive === true;
    confirmTitle.textContent = confirmation.title;
    confirmDetail.textContent = confirmation.detail;
    confirmAction.textContent = confirmation.label;
    confirmCancel.textContent = confirmation.cancelLabel ?? "Cancel";
    confirmAction.disabled = false;
    confirmAction.classList.toggle("danger", confirmation.danger === true);
    confirmSheet.hidden = false;
    if (destructive || confirmation.trapFocus) {
      appShell.inert = true;
      confirmCancel.focus();
    }
  }

  handleConfirmationKey(event) {
    if (!this.pendingConfirmation?.destructive && !this.pendingConfirmation?.trapFocus) return;
    const { confirmCancel, confirmAction } = this.elements;
    if (event.key === "Escape") {
      event.preventDefault();
      this.closeConfirmation();
    }
    if (event.key === "Tab" && event.target === (event.shiftKey ? confirmCancel : confirmAction)) {
      event.preventDefault();
      (event.shiftKey ? confirmAction : confirmCancel).focus();
    }
  }

  closeConfirmation() {
    const confirmation = this.pendingConfirmation;
    this.pendingConfirmation = null;
    this.elements.confirmSheet.hidden = true;
    if (confirmation?.destructive || confirmation?.trapFocus) {
      const { appShell, backToGame, displayName, membershipAction, lobbyTitle, connect, soundToggle } = this.elements;
      appShell.inert = false;
      const target = [confirmation.trigger, backToGame, displayName, membershipAction, lobbyTitle, connect, soundToggle]
        .find((element) => !element.disabled && element.getClientRects().length > 0);
      target?.focus();
    }
  }

  async runConfirmation() {
    const confirmation = this.pendingConfirmation;
    if (!confirmation || this.runningConfirmation || this.pendingCommand !== null) return;
    this.runningConfirmation = confirmation;
    this.elements.confirmAction.disabled = true;
    try {
      const result = await confirmation.run();
      if (result && this.pendingConfirmation === confirmation) this.closeConfirmation();
    } finally {
      this.runningConfirmation = null;
      if (this.pendingConfirmation === confirmation) this.elements.confirmAction.disabled = false;
    }
  }

  async runCommand(key, operation, payload = {}, { quiet = false } = {}) {
    if (this.pendingCommand !== null) return null;
    this.clearMessages();
    this.pendingCommand = key;
    this.render();
    try {
      const result = await this.socket.sendCommand(operation, payload);
      if (!quiet) this.showNotice("Game setup updated.");
      return result;
    } catch (error) {
      if (operation === "play_song" && error instanceof CommandError && error.code === "no_valid_audio_target") {
        if (!this.elements.lobbyView.hidden && buildGameplayModel(this.projection).canPlay) {
          this.elements.noAudioTarget.showModal();
        }
      } else {
        this.showError(publicMessage(error));
      }
      return null;
    } finally {
      this.pendingCommand = null;
      this.render();
    }
  }

  toggleSounds() {
    const enabled = this.elements.soundToggle.checked;
    this.clearMessages();
    this.sounds.setEnabled(enabled);
    if (enabled) this.sounds.initializeFromUserGesture();
    this.renderSoundPreference();
    if (!enabled) this.elements.soundIssue.hidden = true;
    this.showNotice(`Interface sounds ${enabled ? "on" : "off"}.`);
  }

  renderSoundPreference() {
    const enabled = this.sounds.enabled;
    this.elements.soundToggle.checked = enabled;
  }

  showError(message) {
    this.messages.showError(message);
  }

  showNotice(message) {
    this.messages.showNotice(message);
  }

  showSoundIssue(message) {
    this.elements.soundIssueText.textContent = message;
    this.elements.soundIssue.hidden = false;
  }

  clearMessages() {
    this.messages.clear();
  }
}

export function participantPresentation(participant) {
  return {
    role: participant.isSongmaster ? "Songmaster" : "Contestant",
    roleClass: `participant-role${participant.isSongmaster ? " songmaster" : ""}`,
    connection: participant.connected ? "Connected" : "Disconnected",
    connectionClass: `connection-state${participant.connected ? " online" : ""}`,
    showMusicOutputIndicator: participant.musicOutputReady === true,
  };
}

export function participantElement(documentImpl, participant) {
  const item = documentImpl.createElement("li");
  item.className = "participant";
  const copy = documentImpl.createElement("div");
  copy.className = "participant-copy";
  const name = documentImpl.createElement("div");
  name.className = "participant-name";
  name.append(textElement(documentImpl, "span", "", participant.displayName));
  if (participant.isSelf) name.append(textElement(documentImpl, "span", "you-tag", "YOU"));
  const presentation = participantPresentation(participant);
  if (presentation.showMusicOutputIndicator) {
    const indicator = textElement(documentImpl, "span", "music-output-indicator", "◆");
    indicator.setAttribute("aria-label", "Music output ready");
    name.append(indicator);
  }
  const state = documentImpl.createElement("div");
  state.className = "participant-state";
  state.append(
    textElement(documentImpl, "span", presentation.roleClass, presentation.role),
    documentImpl.createTextNode(" · "),
    textElement(documentImpl, "span", presentation.connectionClass, presentation.connection),
  );
  copy.append(name, state);
  const score = textElement(documentImpl, "span", "participant-score",
    `${participant.committedScore} pts`);
  if (participant.provisionalScore != null) {
    score.append(textElement(documentImpl, "span", "participant-provisional",
      `${participant.provisionalScore < 0 ? "" : "+"}${participant.provisionalScore} provisional`));
  }
  item.append(copy, score);
  return item;
}

function playlistSongCount(playlist) {
  return `${playlist.songCount} ${playlist.songCount === 1 ? "song" : "songs"}`;
}

function playlistChoiceElement(documentImpl, playlist) {
  const row = documentImpl.createElement("label");
  row.className = "playlist-choice";
  const radio = documentImpl.createElement("input");
  radio.type = "radio";
  radio.name = "game-playlist";
  radio.value = playlist.playlistId;
  row.append(
    radio,
    textElement(documentImpl, "span", "", playlist.name),
    textElement(documentImpl, "small", "", playlistSongCount(playlist)),
  );
  return row;
}

function optionElement(documentImpl, value, label) {
  const option = documentImpl.createElement("option");
  option.value = value;
  option.textContent = label;
  return option;
}

function textElement(documentImpl, tag, className, text) {
  const element = documentImpl.createElement(tag);
  if (className) element.className = className;
  element.textContent = text;
  return element;
}

function collectElements(documentImpl) {
  const get = (id) => documentImpl.getElementById(id);
  const songPosition = get("song-position");
  const songPlaylist = textElement(documentImpl, "p", "section-kicker song-playlist", "");
  songPosition.after(songPlaylist);
  return {
    appShell: documentImpl.querySelector(".app-shell"),
    connectionStatus: get("connection-status"), soundToggle: get("sound-toggle"), connectionDot: get("connection-dot"), connectionLabel: get("connection-label"),
    disconnect: get("disconnect"), connectionView: get("connection-view"), connect: get("connect"), entryView: get("entry-view"),
    entryEyebrow: get("entry-eyebrow"), entryTitle: get("entry-title"), entryDetail: get("entry-detail"), membershipForm: get("membership-form"),
    displayNameLabel: get("display-name-label"), displayName: get("display-name"), nameGuidance: get("name-guidance"), membershipAction: get("membership-action"), cancelPlayerSelection: get("cancel-player-selection"), lobbyView: get("lobby-view"), gamePhase: get("game-phase"),
    lobbyTitle: get("lobby-title"), changePlayer: get("change-player"), waitingTitle: get("waiting-title"), waitingDetail: get("waiting-detail"),
    musicStatus: get("music-status"), musicStatusWarning: get("music-status-warning"), musicStatusReady: get("music-status-ready"), musicToggle: get("music-toggle"), musicAction: get("music-action"),
    lobbyToolbar: get("lobby-toolbar"), openControls: get("open-controls"),
    controlsView: get("controls-view"), backToGame: get("back-to-game"), songmasterControls: get("songmaster-controls"),
    scoringGuideButton: get("scoring-guide-button"), scoringGuide: get("scoring-guide"),
    entryScoringGuideButton: get("entry-scoring-guide-button"),
    guideMultiplier: get("guide-multiplier"), guidePlateauDuration: get("guide-plateau-duration"),
    guideRampDuration: get("guide-ramp-duration"), guideCurve: get("guide-curve"),
    invitePlayers: get("invite-players"), inviteDialog: get("invite-dialog"),
    inviteQr: get("invite-qr"), closeInvite: get("close-invite"),
    playlistSearch: get("playlist-search"), playlistStatus: get("playlist-status"), playlistLocked: get("playlist-locked"),
    playlistUnavailable: get("playlist-unavailable"), preparePlaylistAgain: get("prepare-playlist-again"),
    selectedPlaylist: get("selected-playlist"), playlistControls: get("playlist-controls"), playlistOptions: get("playlist-options"),
    editSettings: get("edit-settings"), settingOffset: get("setting-offset"), settingDuration: get("setting-duration"), settingPlateau: get("setting-plateau"),
    gameplayPanel: get("gameplay-panel"), displayedSong: get("displayed-song"), songPosition, songPlaylist, songAnswer: get("song-answer"),
    buzzWinner: get("buzz-winner"), roundDetail: get("round-detail"), buzz: get("buzz"),
    surrenderRow: get("surrender-row"), surrender: get("surrender"), surrenderCount: get("surrender-count"),
    liveScoring: get("live-scoring"),
    revealAnswer: get("reveal-answer"), scoringControls: get("scoring-controls"),
    provisionalScore: get("provisional-score"), pendingScore: get("pending-score"), acceptScore: get("accept-score"),
    playSong: get("play-song"), acknowledgePreparationFailure: get("acknowledge-preparation-failure"),
    noAudioTarget: get("no-audio-target"),
    endGame: get("end-game"), closeGame: get("close-game"),
    finishedView: get("finished-view"), finishedTitle: get("finished-title"),
    finalStandings: get("final-standings"), winnerPanels: get("winner-panels"),
    trophyIcon: get("trophy-icon"), finishedRecovery: get("finished-recovery"),
    scoreCorrection: get("score-correction"), correctionForm: get("correction-form"),
    correctionChoice: get("correction-choice"), saveCorrection: get("save-correction"),
    waitingCard: get("waiting-card"), gameSetup: get("game-setup"),
    participantCount: get("participant-count"), participantList: get("participant-list"),
    songmasterActions: get("songmaster-actions"), readinessDot: get("readiness-dot"), readinessText: get("readiness-text"), startGame: get("start-game"),
    administration: get("administration"), settingsCurrent: get("settings-current"),
    transferControls: get("transfer-controls"), transferRecipient: get("transfer-recipient"), transferSongmaster: get("transfer-songmaster"), discardGame: get("discard-game"),
    error: get("error"), notice: get("notice"), soundIssue: get("sound-issue"), soundIssueText: get("sound-issue-text"), retrySound: get("retry-sound"),
    settingsForm: get("settings-form"), settingsOffset: get("settings-offset"), settingsDuration: get("settings-duration"), settingsPlateau: get("settings-plateau"),
    settingsError: get("settings-error"), closeSettings: get("close-settings"), saveSettings: get("save-settings"), restoreSettings: get("restore-settings"),
    eligibilityWarningSheet: get("eligibility-warning-sheet"), warningConditions: get("warning-conditions"), acknowledgeEligibilityWarning: get("acknowledge-eligibility-warning"),
    outputCheckSheet: get("output-check-sheet"), outputCheckDetail: get("output-check-detail"), heardOutput: get("heard-output"), replayOutput: get("replay-output"), cancelOutput: get("cancel-output"),
    confirmSheet: get("confirm-sheet"), confirmTitle: get("confirm-title"), confirmDetail: get("confirm-detail"), confirmCancel: get("confirm-cancel"), confirmAction: get("confirm-action"),
    mysteryAudio: get("mystery-audio"),
  };
}

function safeName(value, fallback) {
  return typeof value === "string" && value.trim() ? value : fallback;
}

function safeCount(value) {
  return Number.isInteger(value) && value >= 0 ? value : 0;
}

function safePhase(value) {
  const labels = { lobby: "Lobby", finished: "Game Complete", round_complete: "Between Songs", audio_preparing: "Preparing Audio", playing: "Song Playing", awaiting_reveal: "Waiting for Reveal", scoring: "Scoring" };
  return labels[value] ?? "Game Room";
}

function formatUnit(value, unit) {
  return value === null || value === undefined || value === "" ? "—" : `${value}${unit}`;
}

function publicMessage(error) {
  if (error instanceof CommandError) return error.message;
  return error instanceof Error ? error.message : "The operation could not be completed.";
}
