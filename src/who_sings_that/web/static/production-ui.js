import { AudioCommandRouter } from "./audio-protocol.js?v=14";
import { BrowserAudioPlayer } from "./audio-player.js?v=14";
import { MusicOutputWorkflow } from "./music-output.js?v=14";
import { NotificationSoundManager } from "./notification-sounds.js?v=14";
import { CommandError, WstSocketClient } from "./socket-client.js?v=14";

const ACTION_SOUNDS = Object.freeze({
  connect: "connected",
  create: "gameCreated",
  join: "welcome",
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

  async _run(action, operation, notice) {
    if (this.pending !== null) return null;
    try { this.sounds.initializeFromUserGesture(); } catch { /* sound is optional */ }
    this.pending = action;
    this.onPending(action);
    try {
      const result = await operation();
      if (result?.game_session_id) this.socket.rememberMembership(result.game_session_id);
      if (result?.display_name) this.socket.rememberPlayerName(result.display_name);
      this.onNotice(notice);
      try { void Promise.resolve(this.sounds.play(ACTION_SOUNDS[action])).catch(() => {}); }
      catch { /* sound is optional */ }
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

export function entryPresentation(discovery) {
  if (!discovery) {
    return { eyebrow: "Server Connected", title: "Checking for an Active Game…", detail: "This will only take a moment.", action: null };
  }
  if (!discovery.active_game_exists) {
    return { eyebrow: "No Active Game", title: "Create a New Game", detail: "Enter your display name to become the Songmaster.", action: "create" };
  }
  if (discovery.joinable) {
    const songmaster = safeName(discovery.songmaster_display_name, "The current Songmaster");
    return { eyebrow: "Active Game", title: "Join the Game", detail: `${songmaster} is the Songmaster. Enter your display name to join.`, action: "join" };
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
  const participants = state.participants.map((participant) => ({
    publicParticipantId: participant.public_participant_id,
    displayName: safeName(participant.display_name, "Player"),
    connected: participant.connected === true,
    isSongmaster: participant.is_songmaster === true || participant.public_participant_id === state.songmaster_public_participant_id,
    isSelf: participant.public_participant_id === recipientId,
    musicOutputReady: participant.music_output_ready === true,
    committedScore: participant.committed_score,
  }));
  const byId = new Map(participants.map((player) => [player.publicParticipantId, player]));
  // The server orders ties by join order for display. D4a shows committed totals.
  const roster = (state.scoreboard_order ?? []).map((id) => byId.get(id)).filter(Boolean);
  const songmaster = participants.find((participant) => participant.isSongmaster);
  const catalogById = new Map(
    playlistCatalog.map((playlist) => [playlist.playlist_id, playlist]),
  );
  const selectedIds = Array.isArray(state.selected_playlist_ids)
    ? state.selected_playlist_ids.filter((value) => typeof value === "string")
    : [];
  const selectedPlaylists = Array.isArray(state.selected_playlists) && state.selected_playlists.length > 0
    ? state.selected_playlists.map((playlist) => ({
      playlistId: playlist.playlist_id,
      name: safeName(playlist.playlist_name, "Selected playlist"),
      songCount: safeCount(playlist.playlist_song_count),
    }))
    : selectedIds.map((playlistId) => {
      const playlist = catalogById.get(playlistId);
      return {
        playlistId,
        name: safeName(playlist?.name, "Selected playlist"),
        songCount: safeCount(playlist?.song_count),
      };
    });
  const settings = state.settings ?? {};
  const musicEnabled = state.recipient.audio_enabled === true;
  const musicReady = musicEnabled && state.recipient.browser_audio_usable === true;
  const isLobby = state.state === "lobby";
  const isSongmaster = state.recipient.is_songmaster === true;
  const canOpenPlayerControls = isLobby || state.state === "round_complete";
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
    canOpenPlayerControls,
    canChangePlayer: canOpenPlayerControls && !isSongmaster,
    canOpenControls: isSongmaster && canOpenPlayerControls,
    canChangeMusic: canOpenPlayerControls,
    canEditSettings: isSongmaster && operations.has("set_game_settings"),
    canSelectPlaylists: isSongmaster && isLobby && operations.has("select_playlist"),
    canStart: isSongmaster && operations.has("start_game") && selectedIds.length > 0,
    startReadiness,
    canCancel: isSongmaster && operations.has("cancel_game"),
    canTransfer: isSongmaster && operations.has("transfer_songmaster"),
  };
}

export function buildGameplayModel(state) {
  const song = state.displayed_song;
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
  const failedPreparationId = canControl && preparationFailed
    && operations.includes("acknowledge_audio_preparation_failure")
    ? round.preparation_id : null;
  const isPlaying = state.state === "playing";
  const isAwaitingReveal = state.state === "awaiting_reveal";
  const buzzRoundId = state.active === true && isPlaying && state.game_session_id
    && recipient?.public_participant_id && recipient.has_authoritative_connection === true
    && recipient.eligible_to_buzz === true ? round?.round_id ?? null : null;
  const winner = isAwaitingReveal && round?.termination_reason === "buzz"
    && round.buzzer_public_participant_id
    ? state.participants?.find(
      (participant) => participant.public_participant_id === round.buzzer_public_participant_id,
    ) : null;
  const elapsed = round?.buzz_elapsed_seconds;
  const statuses = {
    round_complete: "Waiting for the Songmaster.",
    audio_preparing: preparationFailed ? "Waiting for the Songmaster." : "Getting music output ready.",
    playing: recipient?.has_authoritative_connection !== true ? "Waiting for a current connection."
      : (buzzRoundId ? "" : "You’re ineligible to buzz this round."),
    awaiting_reveal: winner && Number.isFinite(elapsed)
      ? `Buzz time: ${elapsed.toFixed(2)} seconds`
      : (round?.termination_reason === "playback_timeout" ? "The playback interval expired." : "Playback has stopped."),
  };
  const showAnswer = !isPlaying && !isAwaitingReveal;
  return {
    phase,
    finished: state.state === "finished",
    canPlay,
    failedPreparationId,
    buzzRoundId,
    buzzWinner: winner ? `${winner.display_name} buzzed first!` : "",
    status: canPlay || failedPreparationId || state.suspended_for_songmaster_recovery
      ? "" : (statuses[state.state] ?? ""),
    songPosition: song ? `Song ${song.deck_position} of ${state.deck.original_size}` : "",
    songAnswer: showAnswer && song?.artist && song?.title ? `${song.artist} — ${song.title}` : "",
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

export class ProductionApp {
  constructor({
    documentImpl = globalThis.document,
    locationImpl = globalThis.location,
    fetchImpl = globalThis.fetch?.bind(globalThis),
  } = {}) {
    this.document = documentImpl;
    this.fetch = fetchImpl;
    this.elements = collectElements(documentImpl);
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
    this.playlistsLoaded = false;
    this.playlistsLoading = false;
    this.controlsGameId = null;
    this.playerControlsOpen = false;
    this.pendingCommand = null;
    this.pendingBuzz = null;
    this.eligibilityWarning = null;
    this.pendingConfirmation = null;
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
      onStatus: (status) => { this.connectionStatus = status; this.render(); },
      onDiscovery: (discovery) => { this.discovery = discovery; this.render(); },
      onState: (state) => this.receiveState(state),
      onGameEvent: () => {},
      onAudioCommand: (type, payload) => { void this.audioRouter.handle(type, payload); },
      onProtocolIssue: (message) => this.showError(message),
      onConnectionLost: () => {
        this.pendingBuzz = null;
        this.closeSettings();
        this.dismissEligibilityWarning();
        this.projection = null;
        this.controlsGameId = null;
        this.playerControlsOpen = false;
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
      mediaElement: this.elements.outputCheckAudio,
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
    this.elements.disconnect.addEventListener("click", () => {
      this.clearMessages();
      this.socket.disconnect();
      this.elements.connect.focus();
    });
    this.elements.membershipForm.addEventListener("submit", (event) => {
      event.preventDefault();
      this.clearMessages();
      const name = this.elements.displayName.value;
      void this.completeMembershipSelection(name);
    });
    this.elements.displayName.addEventListener("input", () => { void this.evaluateEnteredName(); });
    this.elements.playerControls.addEventListener("click", () => {
      const model = buildLobbyModel(this.projection, this.playlistCatalog);
      if (!model?.canOpenPlayerControls || !this.socket.connected) return;
      this.playerControlsOpen = true;
      this.render();
      this.elements.playerControlsBack.focus();
    });
    this.elements.playerControlsBack.addEventListener("click", () => {
      this.playerControlsOpen = false;
      this.render();
      this.elements.playerControls.focus();
    });
    this.elements.changePlayer.addEventListener("click", () => this.beginPlayerChange());
    this.elements.cancelPlayerSelection.addEventListener("click", () => this.cancelPlayerChange());
    this.elements.soundToggle.addEventListener("click", () => this.toggleSounds());
    this.elements.retrySound.addEventListener("click", () => {
      this.elements.soundIssue.hidden = true;
      void this.sounds.retryFromUserGesture();
    });
    this.elements.musicAction.addEventListener("click", () => this.changeMusicOutput());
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
    this.elements.smControls.addEventListener("click", () => this.openControls());
    this.elements.invitePlayers.addEventListener("click", () => this.openInvitation());
    this.elements.closeInvite.addEventListener("click", () => this.closeInvitation());
    this.elements.inviteDialog.addEventListener("cancel", (event) => {
      event.preventDefault();
      this.closeInvitation();
    });
    this.elements.inviteDialog.addEventListener("keydown", (event) => {
      if (event.key === "Tab") event.preventDefault();
    });
    this.elements.backToGame.addEventListener("click", () => this.returnToGame());
    this.elements.playlistSearch.addEventListener("input", () => {
      this.elements.playlistOptions.scrollTop = 0;
      const model = buildLobbyModel(this.projection, this.playlistCatalog);
      if (model?.canSelectPlaylists) this.renderPlaylistChoices(model);
    });
    this.elements.editSettings.addEventListener("click", () => this.openSettings());
    this.elements.closeSettings.addEventListener("click", () => {
      this.closeSettings();
      this.elements.editSettings.focus();
    });
    this.elements.settingsForm.addEventListener("submit", (event) => {
      event.preventDefault();
      void this.submitSettings();
    });
    this.elements.acknowledgeEligibilityWarning.addEventListener("click", () => this.dismissEligibilityWarning());
    this.elements.startGame.addEventListener("click", () => { void this.startGame(); });
    this.elements.playSong.addEventListener("click", () => { void this.playSong(); });
    this.elements.buzz.addEventListener("click", () => { void this.buzzIn(); });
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
    globalThis.window?.addEventListener("pagehide", () => this.socket.disconnect(), { once: true });
    this.renderSoundPreference();
    this.render();
    if (globalThis.performance?.getEntriesByType("navigation")[0]?.type === "reload"
        && this.socket.browserToken && this.socket.rememberedGameId) {
      // A reload resumes membership without replaying the explicit Connect sound.
      void this.socket.connect().catch((error) => this.showError(publicMessage(error)));
    }
  }

  receiveState(state) {
    const model = buildLobbyModel(state, this.playlistCatalog);
    const membershipChanged = state.game_session_id !== this.projection?.game_session_id
      || state.recipient?.public_participant_id !== this.projection?.recipient?.public_participant_id;
    if (state.active === false || state.state !== "playing" || membershipChanged
      || state.current_round?.round_id !== this.projection?.current_round?.round_id
      || state.recipient?.has_authoritative_connection !== true) {
      this.pendingBuzz = null;
    }
    const leavingPlayerView = (this.playerControlsOpen || this.selectingPlayer) && (
      membershipChanged || !model?.canOpenPlayerControls || (this.selectingPlayer && !model.canChangePlayer)
    );
    if (leavingPlayerView) {
      this.playerControlsOpen = false;
      this.resetPlayerSelection();
    }
    if (this.controlsGameId !== null && (
      !model?.canOpenControls || membershipChanged
      || (this.projection?.state === "lobby" && state.state === "round_complete")
    )) {
      this.controlsGameId = null;
      this.closeSettings();
      this.dismissEligibilityWarning();
    }
    if (state.active === false) {
      this.projection = null;
      this.socket.forgetMembership();
      this.discovery = { active_game_exists: false, joinable: false, state: "no_game", songmaster_display_name: null };
    } else {
      this.projection = state;
      this.socket.rememberMembership(state.game_session_id);
    }
    if (membershipChanged) this.output.reset();
    else if (leavingPlayerView) this.output.dismissUnconfirmedCheck();
    this.render();
    if (leavingPlayerView && !this.elements.lobbyView.hidden) this.elements.lobbyTitle.focus();
  }

  render() {
    const connected = this.connectionStatus === "connected";
    const showingEntry = connected && (!this.projection || this.selectingPlayer);
    this.renderConnectionStatus();
    this.elements.connectionView.hidden = connected;
    this.elements.entryView.hidden = !showingEntry;
    const showingControls = connected && !showingEntry && this.controlsGameId !== null
      && this.projection.recipient?.is_songmaster === true;
    this.elements.controlsView.hidden = !showingControls;
    const showingPlayerControls = connected && !showingEntry && this.playerControlsOpen;
    this.elements.playerControlsView.hidden = !showingPlayerControls;
    this.elements.lobbyView.hidden = !connected || showingEntry || showingControls || showingPlayerControls;
    if (this.elements.lobbyView.hidden) this.elements.buzz.disabled = true;
    const controlsModel = showingControls ? buildLobbyModel(this.projection, this.playlistCatalog) : null;
    if (!connected) this.renderConnectView();
    else if (showingEntry) this.renderEntry();
    else if (controlsModel) this.renderControls(controlsModel);
    else if (showingPlayerControls) this.renderPlayerControls(buildLobbyModel(this.projection, this.playlistCatalog));
    else if (this.projection) this.renderRoom();
    this.renderOutputSheet();
    if (this.elements.inviteDialog.open && (
      this.elements.lobbyView.hidden || this.elements.invitePlayers.disabled
    )) this.closeInvitation();
    if (this.elements.noAudioTarget.open && (
      this.elements.lobbyView.hidden || !buildGameplayModel(this.projection).canPlay
    )) this.elements.noAudioTarget.close();
    if (this.pendingConfirmation && (!controlsModel || !this.pendingConfirmation.isAllowed(controlsModel))) {
      this.closeConfirmation();
    }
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
    this.controlsGameId = this.projection.game_session_id;
    this.elements.playlistSearch.value = "";
    this.elements.playlistOptions.scrollTop = 0;
    this.render();
    this.elements.backToGame.focus();
    if (model.canSelectPlaylists) void this.loadPlaylists();
  }

  returnToGame() {
    this.controlsGameId = null;
    this.closeSettings();
    this.render();
    const focusTarget = this.elements.smControls.disabled ? this.elements.lobbyTitle : this.elements.smControls;
    focusTarget.focus();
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
    const presentation = entryPresentation(this.discovery);
    this.membershipAction = this.selectingPlayer ? "join" : presentation.action;
    this.elements.entryEyebrow.textContent = presentation.eyebrow;
    this.elements.entryTitle.textContent = presentation.title;
    this.elements.entryTitle.classList.toggle("create-game-title", this.membershipAction === "create");
    this.elements.entryDetail.textContent = presentation.detail;
    this.elements.membershipForm.hidden = this.membershipAction === null;
    this.elements.cancelPlayerSelection.hidden = !this.selectingPlayer;
    if (this.renderedEntryAction !== `${this.membershipAction}:${this.selectingPlayer}`) {
      this.renderedEntryAction = `${this.membershipAction}:${this.selectingPlayer}`;
      this.elements.displayName.value = this.socket.lastPlayerName;
      this.nameEvaluation = null;
      void this.evaluateEnteredName();
    }
    const namePresentation = playerNamePresentation(this.nameEvaluation, this.elements.displayName.value);
    this.elements.nameGuidance.textContent = this.membershipAction === "create"
      ? "Creating the game makes this player the Songmaster."
      : namePresentation.message;
    this.elements.nameGuidance.className = `name-guidance ${namePresentation.tone}`.trim();
    this.elements.membershipAction.textContent = this.membershipAction === "create"
      ? "Create Game"
      : namePresentation.label;
    const pending = this.actions.pending !== null;
    this.elements.cancelPlayerSelection.disabled = pending;
    this.elements.membershipAction.disabled = pending || this.nameEvaluationPending || (
      this.membershipAction === "join" && !namePresentation.actionable
    ) || !this.elements.displayName.value.trim();
    this.elements.displayName.disabled = pending;
    if (pending) this.elements.membershipAction.textContent = this.membershipAction === "create" ? "Creating…" : "Joining…";
  }

  renderRoom() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model) return;
    const gameplay = model.isLobby ? null : buildGameplayModel(this.projection);
    const { gamePhase, lobbyTitle, gameplayPanel, waitingCard, gameSetup, lobbyToolbar } = this.elements;
    gamePhase.hidden = !model.isLobby;
    const title = gameplay?.phase ?? "Game Lobby";
    if (lobbyTitle.textContent !== title) lobbyTitle.textContent = title;
    gameplayPanel.hidden = model.isLobby || gameplay.finished;
    waitingCard.hidden = !model.isLobby;
    gameSetup.hidden = !model.isLobby;
    lobbyToolbar.hidden = !model.canOpenPlayerControls;
    lobbyToolbar.parentElement.classList.toggle("gameplay-heading", !!gameplay);

    if (gameplay) {
      const { playSong, acknowledgePreparationFailure, buzz, buzzWinner, roundDetail } = this.elements;
      playSong.hidden = !gameplay.canPlay;
      playSong.disabled = !gameplay.canPlay || this.pendingCommand !== null;
      acknowledgePreparationFailure.hidden = !gameplay.failedPreparationId;
      acknowledgePreparationFailure.disabled = !gameplay.failedPreparationId || this.pendingCommand !== null;
      buzz.disabled = !gameplay.buzzRoundId || !this.socket.connected || this.pendingBuzz !== null;
      const status = gameplay.buzzRoundId && this.pendingBuzz ? "Sending buzz…" : gameplay.status;
      if (buzzWinner.textContent !== gameplay.buzzWinner) buzzWinner.textContent = gameplay.buzzWinner;
      if (roundDetail.textContent !== status) roundDetail.textContent = status;
      this.elements.displayedSong.hidden = !gameplay.songPosition;
      this.elements.songPosition.textContent = gameplay.songPosition;
      this.elements.songAnswer.textContent = gameplay.songAnswer;
      this.elements.songAnswer.hidden = !gameplay.songAnswer;
    } else {
      this.elements.waitingTitle.textContent = model.isSongmaster ? "Set Up the Game" : `Waiting for ${model.songmasterName}`;
      this.elements.waitingDetail.textContent = model.isSongmaster
        ? "Select a playlist in SM Controls and confirm music output."
        : "The Songmaster is preparing the game.";
    }

    this.renderPlaylists(model);
    this.elements.settingOffset.textContent = formatUnit(model.settings.playbackOffsetSeconds, "s");
    this.elements.settingDuration.textContent = formatUnit(model.settings.playbackDurationSeconds, "s");
    this.elements.settingPlateau.textContent = formatUnit(model.settings.speedBonusPlateauPercent, "%");
    this.elements.playersTitle.textContent = gameplay?.finished ? "Final Standings"
      : (gameplay ? "Players and Scores" : "Players");
    this.renderParticipants(model.roster);
    this.renderSongmasterActions(model);
  }

  async evaluateEnteredName() {
    const generation = ++this.nameEvaluationGeneration;
    const name = this.elements.displayName.value;
    this.nameEvaluation = null;
    if (this.membershipAction !== "join" || !name.trim()) {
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
    if (this.membershipAction === "join") {
      const presentation = playerNamePresentation(this.nameEvaluation, name);
      if (!presentation.actionable || this.nameEvaluationPending) return;
    }
    const result = this.membershipAction === "create"
      ? await this.actions.create(name)
      : await this.actions.join(name, {
        returning: this.nameEvaluation?.availability === "returning",
      });
    if (!result) return;
    this.selectingPlayer = false;
    this.renderedEntryAction = null;
    this.render();
  }

  beginPlayerChange() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!this.playerControlsOpen || !model?.canChangePlayer || !this.socket.connected) return;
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
    this.elements.playerControlsBack.textContent = model.isLobby ? "Back to Lobby" : "Back to Game";
    this.elements.changePlayer.disabled = !model.canChangePlayer || this.outputState.pending;
    this.elements.changePlayer.title = model.isSongmaster
      ? "Transfer the Songmaster role before changing players."
      : "Choose another player on this browser.";
    this.renderMusic(model);
  }

  renderMusic(model) {
    let label = "Off";
    let detail = "Mystery songs will play somewhere else.";
    if (model.musicEnabled && !model.musicReady) {
      label = "Check Needed";
      detail = "The preference is selected, but audible output is not confirmed for this connection.";
    }
    if (model.musicReady) {
      label = "Ready";
      detail = "This device can be selected for mystery-song playback.";
    }
    if (this.outputState.pending) detail = "Saving this device’s music-output choice…";
    if (this.elements.musicStatus.textContent !== label) this.elements.musicStatus.textContent = label;
    this.elements.musicStatusWarning.toggleAttribute("hidden", !model.musicEnabled || model.musicReady);
    this.elements.musicStatusReady.toggleAttribute("hidden", !model.musicReady);
    this.elements.musicDetail.textContent = detail;
    this.elements.musicAction.hidden = !model.canChangeMusic;
    this.elements.musicAction.disabled = this.outputState.pending;
    this.elements.musicAction.textContent = model.musicReady ? "Disable Music on This Device" : "Check Music Output";
  }

  renderPlaylists(model) {
    const playlist = model.selectedPlaylists[0];
    const summary = playlist ? `${playlist.name} · ${playlistSongCount(playlist)}` : "None Selected";
    if (this.elements.selectedPlaylist.textContent !== summary) {
      this.elements.selectedPlaylist.textContent = summary;
    }
  }

  renderPlaylistChoices(model) {
    const query = this.elements.playlistSearch.value.trim().toLowerCase();
    const { playlistOptions, playlistStatus } = this.elements;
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

    const status = this.playlistsLoading ? "Loading playlists…"
      : !this.playlistsLoaded ? "Playlists could not be loaded."
      : model.playlistCatalog.length === 0 ? "No playlists are available."
      : matches === 0 ? "No playlists match your search." : "";
    playlistStatus.textContent = status;
    playlistOptions.hidden = !!status;
  }

  renderParticipants(participants) {
    const connectedCount = participants.filter((participant) => participant.connected).length;
    this.elements.participantCount.textContent = `${connectedCount} of ${participants.length} here`;
    this.elements.participantList.replaceChildren(...participants.map(
      (participant) => participantElement(this.document, participant),
    ));
  }

  renderSongmasterActions(model) {
    this.elements.playerControls.hidden = !model.canOpenPlayerControls;
    this.elements.smControls.hidden = !model.canOpenControls;
    this.elements.smControls.disabled = !model.canOpenControls;
    const { invitePlayers, inviteQr } = this.elements;
    const hasAddress = inviteQr.dataset.src.startsWith("data:image/svg+xml");
    invitePlayers.hidden = !model.canOpenControls;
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
    this.elements.playlistControls.hidden = !model.canSelectPlaylists;
    this.elements.playlistLocked.hidden = model.canSelectPlaylists;
    if (model.canSelectPlaylists) this.renderPlaylistChoices(model);
    else this.elements.playlistLocked.textContent = model.selectedPlaylists[0]?.name ?? "No playlist selected.";

    const { playbackOffsetSeconds, playbackDurationSeconds, speedBonusPlateauPercent } = model.settings;
    this.elements.settingsCurrent.textContent = [
      `Offset ${formatUnit(playbackOffsetSeconds, "s")}`,
      `Duration ${formatUnit(playbackDurationSeconds, "s")}`,
      `Speed Plateau ${formatUnit(speedBonusPlateauPercent, "%")}`,
    ].join(" · ");
    this.elements.editSettings.hidden = !model.canEditSettings;
    this.elements.editSettings.disabled = this.pendingCommand !== null;
    this.elements.saveSettings.disabled = !model.canEditSettings || this.pendingCommand !== null;
    if (!model.canEditSettings) this.closeSettings();

    this.elements.administration.hidden = !model.canTransfer && !model.canCancel;
    this.elements.discardGame.hidden = !model.canCancel;
    this.elements.discardGame.disabled = this.pendingCommand !== null;
    this.elements.transferControls.hidden = !model.canTransfer;
    const currentValue = this.elements.transferRecipient.value;
    const targets = model.participants.filter((participant) => participant.connected && !participant.isSelf);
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
    const open = !this.elements.playerControlsView.hidden
      && ["checking", "error", "enabling"].includes(this.outputState.state);
    const wasOpen = !this.elements.outputCheckSheet.hidden;
    this.elements.outputCheckSheet.hidden = !open;
    this.elements.playerControlsView.inert = open;
    if (!open) {
      if (wasOpen && !this.elements.playerControlsView.hidden) this.elements.musicAction.focus();
      return;
    }
    const failed = this.outputState.state === "error";
    const enabling = this.outputState.state === "enabling";
    this.elements.outputCheckDetail.textContent = failed
      ? "The chime did not play. Retry it, or cancel and leave music off."
      : (enabling ? "Saving your confirmed music output…" : "Confirm only if the full chime is audible on this device.");
    this.elements.heardOutput.disabled = enabling || !this.outputState.playbackStarted;
    this.elements.replayOutput.disabled = enabling;
    this.elements.cancelOutput.disabled = enabling;
    if (!wasOpen) this.elements.replayOutput.focus();
  }

  async loadPlaylists() {
    if (this.playlistsLoading || this.playlistsLoaded || !this.fetch) return;
    this.playlistsLoading = true;
    this.render();
    try {
      const response = await this.fetch("/api/playlists", { cache: "no-store" });
      if (!response.ok) throw new Error("Playlists could not be loaded.");
      const payload = await response.json();
      if (!Array.isArray(payload.playlists)) throw new Error("Playlist data was invalid.");
      this.playlistCatalog = payload.playlists.filter((playlist) => (
        typeof playlist?.playlist_id === "string" && typeof playlist?.name === "string"
      ));
      this.playlistsLoaded = true;
    } catch (error) {
      this.showError(publicMessage(error));
    } finally {
      this.playlistsLoading = false;
      this.render();
    }
  }

  changeMusicOutput() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!this.playerControlsOpen || !model?.canChangeMusic || this.outputState.pending) return;
    this.clearMessages();
    if (model.musicReady) void this.output.disable();
    else this.output.begin();
  }

  async selectPlaylist(playlistId) {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canSelectPlaylists || model.selectedIds.includes(playlistId)) return;
    const result = await this.runCommand("select_playlist", "select_playlist", { playlist_id: playlistId });
    if (result?.warning) this.showEligibilityWarning(result.warning);
  }

  openSettings() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canEditSettings) return;
    const values = {
      playback_offset_seconds: model.settings.playbackOffsetSeconds,
      playback_duration_seconds: model.settings.playbackDurationSeconds,
      speed_bonus_plateau_percent: model.settings.speedBonusPlateauPercent,
    };
    this.elements.settingsOffset.value = String(values.playback_offset_seconds ?? "");
    this.elements.settingsDuration.value = String(values.playback_duration_seconds ?? "");
    this.elements.settingsPlateau.value = String(values.speed_bonus_plateau_percent ?? "");
    this.elements.settingsError.hidden = true;
    this.elements.settingsForm.hidden = false;
    this.elements.settingsCurrent.hidden = true;
    this.elements.editSettings.setAttribute("aria-expanded", "true");
    this.elements.settingsOffset.focus();
  }

  closeSettings() {
    this.elements.settingsForm.hidden = true;
    this.elements.settingsCurrent.hidden = false;
    this.elements.editSettings.setAttribute("aria-expanded", "false");
    this.elements.settingsError.hidden = true;
  }

  async submitSettings() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canEditSettings || this.pendingCommand !== null) return;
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
    const result = await this.runCommand("settings", "set_game_settings", validated.proposal, { quiet: true });
    if (!result) return;
    this.closeSettings();
    this.showNotice("Game settings updated.");
    if (result.warning) this.showEligibilityWarning(result.warning);
  }

  renderEligibilityWarning() {
    const warning = this.eligibilityWarning;
    this.elements.eligibilityWarningSheet.hidden = warning === null;
    if (!warning) return;
    this.elements.warningConditions.textContent = warning.message;
  }

  showEligibilityWarning(warning) {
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
    if (!this.socket.connected || this.elements.lobbyView.hidden
      || !buildGameplayModel(this.projection).canPlay) return;
    await this.runCommand("play_song", "play_song", {}, { quiet: true });
  }

  async buzzIn() {
    if (!this.socket.connected || !this.projection || this.elements.lobbyView.hidden || this.pendingBuzz) return;
    const roundId = buildGameplayModel(this.projection).buzzRoundId;
    if (!roundId) return;
    const submission = {};
    this.pendingBuzz = submission;
    this.clearMessages();
    this.render();
    try {
      // The authenticated socket is already bound to the game and member.
      await this.socket.sendCommand("buzz", { round_id: roundId });
      // Keep the buzzer disabled until the authoritative state leaves this round.
    } catch (error) {
      if (this.pendingBuzz !== submission) return;
      this.pendingBuzz = null;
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

  confirmDiscardGame() {
    const model = buildLobbyModel(this.projection, this.playlistCatalog);
    if (!model?.canCancel) return;
    this.openConfirmation({
      title: "Discard This Game?",
      detail: "The current game and its player scores will be discarded. Saved playlists will not be affected.",
      label: "Discard Game",
      destructive: true,
      isAllowed: (model) => model.canCancel,
      run: () => this.runCommand("cancel_game", "cancel_game", {}, { quiet: true }),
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
    confirmAction.classList.toggle("primary-button", !destructive);
    confirmAction.classList.toggle("secondary-button", destructive);
    confirmCancel.classList.toggle("primary-button", destructive);
    confirmCancel.classList.toggle("secondary-button", !destructive);
    confirmSheet.hidden = false;
    if (destructive) {
      appShell.inert = true;
      confirmCancel.focus();
    }
  }

  handleConfirmationKey(event) {
    if (!this.pendingConfirmation?.destructive) return;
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
    if (confirmation?.destructive) {
      const { appShell, discardGame, backToGame, displayName, lobbyTitle, connect, soundToggle } = this.elements;
      appShell.inert = false;
      // The discard button can disappear when a server update closes the sheet.
      const target = [discardGame, backToGame, displayName, lobbyTitle, connect, soundToggle]
        .find((element) => !element.disabled && element.getClientRects().length > 0);
      target?.focus();
    }
  }

  async runConfirmation() {
    const confirmation = this.pendingConfirmation;
    if (!confirmation || this.pendingCommand !== null) return;
    const result = await confirmation.run();
    if (result && this.pendingConfirmation === confirmation) this.closeConfirmation();
  }

  async runCommand(key, operation, payload = {}, { quiet = false } = {}) {
    if (this.pendingCommand !== null) return null;
    this.clearMessages();
    this.pendingCommand = key;
    this.render();
    this.renderEligibilityWarning();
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
      this.renderEligibilityWarning();
    }
  }

  toggleSounds() {
    const enabled = !this.sounds.enabled;
    this.sounds.setEnabled(enabled);
    if (enabled) this.sounds.initializeFromUserGesture();
    this.renderSoundPreference();
    if (!enabled) this.elements.soundIssue.hidden = true;
    this.showNotice(`Interface sounds ${enabled ? "on" : "off"}.`);
  }

  renderSoundPreference() {
    const enabled = this.sounds.enabled;
    this.elements.soundToggle.setAttribute("aria-pressed", String(enabled));
    this.elements.soundToggle.setAttribute("aria-label", `Turn Interface Sounds ${enabled ? "Off" : "On"}`);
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
  item.append(
    copy,
    textElement(documentImpl, "span", "participant-score", `${participant.committedScore} pts`),
  );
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
  return {
    appShell: documentImpl.querySelector(".app-shell"),
    connectionStatus: get("connection-status"), soundToggle: get("sound-toggle"), connectionDot: get("connection-dot"), connectionLabel: get("connection-label"),
    disconnect: get("disconnect"), connectionView: get("connection-view"), connect: get("connect"), entryView: get("entry-view"),
    entryEyebrow: get("entry-eyebrow"), entryTitle: get("entry-title"), entryDetail: get("entry-detail"), membershipForm: get("membership-form"),
    displayName: get("display-name"), nameGuidance: get("name-guidance"), membershipAction: get("membership-action"), cancelPlayerSelection: get("cancel-player-selection"), lobbyView: get("lobby-view"), gamePhase: get("game-phase"),
    lobbyTitle: get("lobby-title"), changePlayer: get("change-player"), waitingTitle: get("waiting-title"), waitingDetail: get("waiting-detail"),
    musicStatus: get("music-status"), musicStatusWarning: get("music-status-warning"), musicStatusReady: get("music-status-ready"), musicDetail: get("music-detail"), musicAction: get("music-action"),
    lobbyToolbar: get("lobby-toolbar"), playerControls: get("player-controls"),
    playerControlsView: get("player-controls-view"), playerControlsBack: get("player-controls-back"),
    smControls: get("sm-controls"), controlsView: get("controls-view"), backToGame: get("back-to-game"),
    invitePlayers: get("invite-players"), inviteDialog: get("invite-dialog"),
    inviteQr: get("invite-qr"), closeInvite: get("close-invite"),
    playlistSearch: get("playlist-search"), playlistStatus: get("playlist-status"), playlistLocked: get("playlist-locked"),
    selectedPlaylist: get("selected-playlist"), playlistControls: get("playlist-controls"), playlistOptions: get("playlist-options"),
    editSettings: get("edit-settings"), settingOffset: get("setting-offset"), settingDuration: get("setting-duration"), settingPlateau: get("setting-plateau"),
    gameplayPanel: get("gameplay-panel"), displayedSong: get("displayed-song"), songPosition: get("song-position"), songAnswer: get("song-answer"),
    buzzWinner: get("buzz-winner"), roundDetail: get("round-detail"), buzz: get("buzz"),
    playSong: get("play-song"), acknowledgePreparationFailure: get("acknowledge-preparation-failure"),
    noAudioTarget: get("no-audio-target"),
    waitingCard: get("waiting-card"), gameSetup: get("game-setup"), playersTitle: get("players-title"),
    participantCount: get("participant-count"), participantList: get("participant-list"),
    songmasterActions: get("songmaster-actions"), readinessDot: get("readiness-dot"), readinessText: get("readiness-text"), startGame: get("start-game"),
    administration: get("administration"), settingsCurrent: get("settings-current"),
    transferControls: get("transfer-controls"), transferRecipient: get("transfer-recipient"), transferSongmaster: get("transfer-songmaster"), discardGame: get("discard-game"),
    error: get("error"), notice: get("notice"), soundIssue: get("sound-issue"), soundIssueText: get("sound-issue-text"), retrySound: get("retry-sound"),
    settingsForm: get("settings-form"), settingsOffset: get("settings-offset"), settingsDuration: get("settings-duration"), settingsPlateau: get("settings-plateau"),
    settingsError: get("settings-error"), closeSettings: get("close-settings"), saveSettings: get("save-settings"),
    eligibilityWarningSheet: get("eligibility-warning-sheet"), warningConditions: get("warning-conditions"), acknowledgeEligibilityWarning: get("acknowledge-eligibility-warning"),
    outputCheckSheet: get("output-check-sheet"), outputCheckDetail: get("output-check-detail"), heardOutput: get("heard-output"), replayOutput: get("replay-output"), cancelOutput: get("cancel-output"),
    confirmSheet: get("confirm-sheet"), confirmTitle: get("confirm-title"), confirmDetail: get("confirm-detail"), confirmCancel: get("confirm-cancel"), confirmAction: get("confirm-action"),
    mysteryAudio: get("mystery-audio"), outputCheckAudio: get("output-check-audio"),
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
