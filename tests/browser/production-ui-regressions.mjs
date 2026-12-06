import {
  ProductionApp,
  ToastMessageCenter,
  participantElement,
  playerNamePresentation,
} from "/src/who_sings_that/web/static/production-ui.js?v=11";

const fixture = document.querySelector("#fixture");
const results = document.querySelector("#results");
const keyboardTest = new URLSearchParams(location.search).has("keyboard");
const invitationTest = new URLSearchParams(location.search).has("invitation");
const gold = "rgb(255, 209, 102)";
const blue = "rgb(20, 43, 89)";
const white = "rgb(245, 245, 250)";

function assertEqual(actual, expected, message) {
  if (actual !== expected) {
    throw new Error(`${message}: expected ${expected}, received ${actual}`);
  }
}

function checkAction(button, { disabled = false, secondary = false } = {}) {
  const style = getComputedStyle(button);
  const name = button.id;
  assertEqual(button.disabled, disabled, `${name} disabled state`);
  assertEqual(style.backgroundColor, disabled ? "rgb(41, 67, 111)" : secondary ? blue : gold, `${name} fill`);
  assertEqual(style.color, disabled ? "rgb(169, 187, 221)" : secondary ? gold : blue, `${name} text`);
  assertEqual(style.borderTopColor, disabled ? "rgb(81, 113, 167)" : gold, `${name} border`);
  assertEqual(style.borderTopStyle, "solid", `${name} border style`);
  assertEqual(style.cursor, disabled ? "default" : "pointer", `${name} cursor`);
}

function checkMusicIcon(icon, label, shape) {
  const bounds = icon.getBoundingClientRect();
  const labelBounds = label.getBoundingClientRect();
  const outline = icon.querySelector(shape);
  const glyph = icon.querySelector(".status-glyph");
  assertEqual(bounds.width >= 24 && bounds.height > labelBounds.height, true, `${icon.id} renders larger than text`);
  assertEqual(Math.abs((bounds.top + bounds.bottom) - (labelBounds.top + labelBounds.bottom)) < 2, true, `${icon.id} vertically centered`);
  assertEqual(outline.getBBox().height >= 20, true, `${icon.id} shape fills the icon`);
  assertEqual(getComputedStyle(outline).fill, blue, `${icon.id} shape color`);
  assertEqual(getComputedStyle(glyph).stroke, white, `${icon.id} contrasting glyph`);
  assertEqual(glyph.getTotalLength() > 0, true, `${icon.id} glyph has a drawable path`);
}

function checkNativeWindowTimers() {
  const errorElement = document.createElement("div");
  errorElement.hidden = true;
  const noticeElement = document.createElement("div");
  noticeElement.hidden = true;
  const messages = new ToastMessageCenter({
    errorElement,
    noticeElement,
    appShell: fixture,
    noticeDurationMs: 10_000,
  });

  messages.showNotice("Connected.");
  assertEqual(noticeElement.hidden, false, "notice was shown");
  messages.clear();
  assertEqual(noticeElement.hidden, true, "notice was cleared");
  assertEqual(fixture.classList.contains("has-bottom-message"), false, "toast clearance was removed");
}

function checkComputedRosterColors() {
  const songmaster = participantElement(document, {
    displayName: "Songmaster",
    isSelf: false,
    committedScore: 0,
    isSongmaster: true,
    connected: true,
    musicOutputReady: true,
  });
  const contestant = participantElement(document, {
    displayName: "Contestant",
    isSelf: false,
    committedScore: 0,
    isSongmaster: false,
    connected: true,
    musicOutputReady: false,
  });
  fixture.append(songmaster, contestant);

  assertEqual(getComputedStyle(songmaster.querySelector(".participant-role")).color, "rgb(255, 209, 102)", "Songmaster role color");
  assertEqual(getComputedStyle(songmaster.querySelector(".connection-state")).color, "rgb(34, 197, 94)", "connected status color");
  assertEqual(getComputedStyle(songmaster.querySelector(".music-output-indicator")).color, "rgb(34, 197, 94)", "music-output diamond color");
  assertEqual(getComputedStyle(contestant.querySelector(".participant-role")).color, "rgb(193, 208, 236)", "Contestant role color");
  assertEqual(contestant.querySelector(".music-output-indicator"), null, "unconfirmed output has no diamond");
}

function checkSharedBrowserNameWorkflow() {
  const returning = playerNamePresentation({
    availability: "returning",
    display_name: "Alice",
    message: "Existing score restored.",
  }, "aLIcE");
  const joining = playerNamePresentation({
    availability: "new",
    display_name: "Eve",
    message: "Starts at zero.",
  }, "Eve");
  const unavailable = playerNamePresentation({
    availability: "unavailable",
    display_name: "Alice",
    message: "That name belongs to another browser.",
  }, "Alice");
  assertEqual(returning.label, "Return as Alice", "returning action label");
  assertEqual(joining.label, "Join as Eve", "new-player action label");
  assertEqual(unavailable.actionable, false, "unavailable player is not actionable");
}

async function checkSongmasterControls() {
  const html = await fetch("/src/who_sings_that/web/static/index.html").then((response) => response.text());
  const markup = new DOMParser().parseFromString(html, "text/html");
  markup.querySelector("script").remove();
  fixture.replaceWith(...markup.body.children);

  const commands = [];
  let catalogRequests = 0;
  const catalog = Array.from({ length: 100 }, (_, index) => ({
    playlist_id: String(index),
    name: `Playlist ${index}`,
    song_count: 2,
  }));
  const app = new ProductionApp({
    fetchImpl: async () => {
      catalogRequests += 1;
      return { ok: true, json: async () => ({ playlists: catalog }) };
    },
  });
  const warning = {
    code: "duration_ineligible", remaining_song_count: 2,
    ineligible_song_count: 1, eligible_song_count: 1,
  };
  const projection = {
    active: true, state: "lobby", game_session_id: "game",
    songmaster_public_participant_id: "host",
    selected_playlist_ids: ["0"],
    scoreboard_order: ["host", "guest"],
    participants: [
      { public_participant_id: "host", display_name: "hOST", committed_score: 0, connected: true, is_songmaster: true },
      { public_participant_id: "guest", display_name: "Guest", committed_score: 0, connected: true },
    ],
    settings: { playback_offset_seconds: 30, playback_duration_seconds: 30, speed_bonus_plateau_percent: 10 },
    recipient: {
      public_participant_id: "host", is_songmaster: true, audio_enabled: true, browser_audio_usable: true,
      available_songmaster_operations: ["select_playlist", "set_game_settings", "transfer_songmaster", "cancel_game", "start_game"],
    },
  };
  Object.defineProperty(app.socket, "connected", { get: () => app.connectionStatus === "connected" });
  app.socket.rememberMembership = () => {};
  let applyPlaylistSelection;
  let finishDiscard;
  app.socket.sendCommand = async (operation, payload) => {
    if (operation === "evaluate_player_name") {
      return { availability: "new", display_name: payload.display_name, message: "Starts at zero." };
    }
    commands.push({ operation, payload });
    if (operation === "transfer_songmaster") {
      app.receiveState({
        ...projection, songmaster_public_participant_id: "guest",
        participants: projection.participants.map((player) => ({ ...player, is_songmaster: player.public_participant_id === "guest" })),
        recipient: { ...projection.recipient, is_songmaster: false, available_songmaster_operations: [] },
      });
    }
    if (operation === "cancel_game") {
      app.receiveState({ active: false });
      finishDiscard?.();
    }
    if (operation === "select_playlist") {
      await new Promise((resolve) => { applyPlaylistSelection = resolve; });
      projection.selected_playlist_ids = [payload.playlist_id];
      app.receiveState(projection);
    }
    if (operation === "set_game_settings") {
      projection.settings = payload;
      app.receiveState(projection);
    }
    return { warning };
  };
  const id = (name) => document.getElementById(name);
  const click = (name) => id(name).click();
  const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

  app.start();
  checkAction(id("connect"));
  assertEqual(id("sound-toggle").getClientRects().length, 0, "disconnected sound toggle hidden");
  app.connectionStatus = "connected";
  app.receiveState({ active: false });
  assertEqual(id("membership-action").textContent, "Create Game", "create action label");
  const titleRange = document.createRange();
  titleRange.selectNodeContents(id("entry-title"));
  assertEqual(titleRange.getClientRects().length, 1, "Create a New Game fits at regression viewport");
  id("display-name").value = "Alice";
  app.render();
  checkAction(id("membership-action"));
  app.discovery = { active_game_exists: true, joinable: true, songmaster_display_name: "Host" };
  app.render();
  id("display-name").value = "Guest";
  await app.evaluateEnteredName();
  assertEqual(id("membership-action").textContent, "Join as Guest", "join action label");
  checkAction(id("membership-action"));
  app.receiveState(projection);
  const invite = id("invite-players");
  const qr = id("invite-qr");
  const dialog = id("invite-dialog");
  checkAction(invite, { disabled: true });
  qr.dataset.src = "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='32' height='32'/%3E";
  id("invite-address").textContent = "http://steve.local:8000/";
  app.render();
  checkAction(invite);
  const changeBounds = id("player-controls").getBoundingClientRect();
  const controlsBounds = id("sm-controls").getBoundingClientRect();
  const inviteBounds = invite.getBoundingClientRect();
  const toolbarBounds = document.querySelector(".lobby-toolbar").getBoundingClientRect();
  assertEqual(changeBounds.width, controlsBounds.width, "text button widths");
  assertEqual(changeBounds.left, toolbarBounds.left, "left boundary");
  assertEqual(inviteBounds.right, toolbarBounds.right, "right boundary");
  for (const bounds of [controlsBounds, inviteBounds]) {
    assertEqual(bounds.top, changeBounds.top, "same toolbar row");
    assertEqual(bounds.height, changeBounds.height, "toolbar button heights match");
  }
  assertEqual(inviteBounds.width, inviteBounds.height, "square QR button");
  assertEqual(document.documentElement.scrollWidth, innerWidth, "no horizontal overflow");
  if (invitationTest) {
    results.textContent = "Ready for invitation input";
    window.finishInvitationTest = () => {
      assertEqual(dialog.open, false, "keyboard dismissal closes invitation");
      assertEqual(commands.length, 0, "keyboard interaction sent no command");
      results.className = "pass";
      results.textContent = "PASS: invitation keyboard interaction";
    };
    return;
  }
  const openInvitation = () => {
    invite.click();
    assertEqual(dialog.open, true, "invitation opens");
    assertEqual(document.activeElement, id("close-invite"), "Close initially focused");
    checkAction(id("close-invite"));
  };
  openInvitation();
  click("close-invite");
  assertEqual(document.activeElement, invite, "focus returns to Invite Players");
  for (const update of [
    { state: "audio_preparing" },
    { state: "playing" },
    { state: "awaiting_reveal" },
    { state: "scoring" },
    { state: "finished" },
    { suspended_for_songmaster_recovery: true },
  ]) {
    openInvitation();
    app.receiveState({ ...projection, ...update });
    if (update.state) assertEqual(invite.hidden, true, "active invitation hidden");
    else checkAction(invite, { disabled: true });
    invite.click();
    assertEqual(dialog.open, false, "ineligible projection revokes invitation");
    assertEqual(document.activeElement, id("lobby-title"), "revocation focuses heading");
    app.receiveState(projection);
  }
  app.receiveState({ ...projection, state: "round_complete" });
  openInvitation();
  app.receiveState({
    ...projection, songmaster_public_participant_id: "guest",
    recipient: { ...projection.recipient, is_songmaster: false },
  });
  assertEqual(dialog.open, false, "new Songmaster revokes invitation");
  assertEqual(invite.hidden, true, "contestant invitation hidden");
  app.receiveState(projection);
  openInvitation();
  app.receiveState({ active: false });
  assertEqual(dialog.open, false, "game closure dismisses invitation");
  app.receiveState(projection);
  assertEqual(commands.length, 0, "invitations sent no game commands");
  assertEqual(getComputedStyle(document.body).backgroundColor, blue, "main background");
  assertEqual(getComputedStyle(id("waiting-card")).backgroundColor, "rgb(29, 57, 113)", "panel background");
  assertEqual(getComputedStyle(document.body).color, white, "foreground");
  checkAction(id("start-game"));
  checkAction(id("sm-controls"));
  click("player-controls");
  assertEqual(document.activeElement, id("player-controls-back"), "player controls back receives focus");
  for (const name of ["disconnect", "music-action", "sound-toggle"]) {
    checkAction(id(name));
  }
  checkAction(id("change-player"), { disabled: true });
  assertEqual(id("sound-toggle").getAttribute("aria-label"), "Turn Interface Sounds Off", "icon button name");
  click("sound-toggle");
  assertEqual(id("sound-toggle").getAttribute("aria-pressed"), "false", "sound toggle retains pressed semantics");
  assertEqual(id("sound-toggle").getAttribute("aria-label"), "Turn Interface Sounds On", "muted toggle action name");
  const pill = id("music-status").parentElement;
  const pillStyle = getComputedStyle(pill);
  assertEqual(pill.getAttribute("role"), "status", "pill announces status");
  assertEqual(pillStyle.backgroundColor, white, "pill fill");
  assertEqual(pillStyle.color, blue, "pill text");
  assertEqual(pillStyle.cursor, "auto", "pill is passive");
  assertEqual(parseFloat(pillStyle.borderRadius) > pill.clientHeight, true, "pill is fully rounded");
  assertEqual(id("music-status").textContent, "Ready", "ready label");
  checkMusicIcon(id("music-status-ready"), id("music-status"), "circle");
  assertEqual(id("music-status-warning").getClientRects().length, 0, "warning is hidden when ready");
  app.receiveState({ ...projection, recipient: { ...projection.recipient, browser_audio_usable: false } });
  assertEqual(id("music-status").textContent, "Check Needed", "warning label");
  checkMusicIcon(id("music-status-warning"), id("music-status"), "path");
  assertEqual(id("music-status-ready").getClientRects().length, 0, "ready icon is hidden on warning");
  assertEqual(id("music-action").textContent, "Check Music Output", "music action label");
  checkAction(id("music-action"));
  assertEqual(id("start-game").getClientRects().length, 0, "start action stays in lobby");
  app.receiveState({ ...projection, recipient: { ...projection.recipient, audio_enabled: false } });
  assertEqual(id("music-status").textContent, "Off", "output off label");
  assertEqual(pill.querySelectorAll("svg:not([hidden])").length, 0, "output off has no icon");
  app.receiveState(projection);
  click("player-controls-back");
  assertEqual(document.activeElement, id("player-controls"), "focus returns to player controls entry");
  assertEqual(id("lobby-title").textContent, "Game Lobby", "shared room title");
  assertEqual(document.querySelector(".role-badge"), null, "Songmaster heading badge removed");
  assertEqual(document.querySelector(".participant-name > span").textContent, "hOST", "player name case preserved");
  assertEqual(id("waiting-detail").textContent, "Select a playlist in SM Controls and confirm music output.", "sentence case preserved");
  const setup = id("game-setup-title").parentElement;
  assertEqual([...setup.querySelectorAll("dt")].map((label) => label.textContent).join(", "), "Offset, Duration, Speed Plateau, Playlist", "setup panel label order");
  assertEqual(id("sm-controls").disabled, false, "lobby controls enabled");
  assertEqual(id("lobby-view").contains(id("playlist-options")), false, "playlist chooser is outside the shared room");

  click("sm-controls");
  await settle();
  assertEqual(id("lobby-view").hidden, true, "room hidden during local navigation");
  assertEqual(id("controls-view").hidden, false, "controls visible");
  assertEqual(document.activeElement, id("back-to-game"), "back action receives focus");
  for (const name of ["back-to-game", "edit-settings", "discard-game"]) checkAction(id(name));
  checkAction(id("transfer-songmaster"), { disabled: true });
  const list = id("playlist-options");
  assertEqual(list.scrollHeight > list.clientHeight, true, "bounded playlist list scrolls");
  list.scrollTop = list.scrollHeight;
  assertEqual(document.documentElement.scrollWidth, window.innerWidth, "no horizontal overflow");

  const search = id("playlist-search");
  search.value = "no matching playlist";
  search.dispatchEvent(new Event("input"));
  assertEqual(id("playlist-status").textContent, "No playlists match your search.", "empty results");
  search.value = "pLaYLiSt 99";
  search.dispatchEvent(new Event("input"));
  const choice = [...list.children].find((row) => !row.hidden);
  const radio = choice.querySelector('input[type="radio"]');
  assertEqual(list.getAttribute("role"), "radiogroup", "radio group semantics");
  assertEqual(radio.labels[0], choice, "entire playlist row labels the native radio");
  assertEqual(choice.querySelector("span").textContent, "Playlist 99", "case-insensitive filter");
  assertEqual(choice.querySelector("small").textContent, "2 songs", "playlist song count stays visible");
  radio.focus();
  assertEqual(document.activeElement, radio, "native radio receives focus");
  assertEqual(list.querySelector(":checked").value, "0", "filter retains hidden selection");
  assertEqual(commands.length, 0, "search, scroll and focus sent no command");
  assertEqual(catalogRequests, 1, "filtering used the local catalog");
  choice.click();
  assertEqual(commands[0].operation, "select_playlist", "explicit playlist selection");
  assertEqual(list.querySelector(":checked").value, "0", "pending command retains authoritative choice");
  assertEqual(radio.getAttribute("aria-disabled"), "true", "pending radio availability is announced");
  choice.click();
  assertEqual(commands.length, 1, "pending selection cannot be submitted twice");
  applyPlaylistSelection();
  await settle();
  assertEqual(list.querySelectorAll(":checked").length, 1, "exactly one authoritative choice");
  assertEqual(radio.checked, true, "authoritative selection updated");
  assertEqual(id("eligibility-warning-sheet").hidden, false, "selection warning shown");
  click("acknowledge-eligibility-warning");

  const playback = id("edit-settings");
  assertEqual(playback.textContent.trim(), "Playback Settings", "settings button label");
  assertEqual(playback.querySelector("svg").getAttribute("aria-hidden"), "true", "decorative sliders icon");
  click("edit-settings");
  assertEqual(playback.getAttribute("aria-expanded"), "true", "settings button reports open editor");
  checkAction(id("save-settings"));
  checkAction(id("close-settings"));
  click("close-settings");
  assertEqual(playback.getAttribute("aria-expanded"), "false", "settings button reports closed editor");
  assertEqual(document.activeElement, playback, "Cancel restores settings button focus");
  assertEqual(id("settings-current").hidden, false, "closed editor shows summary");
  click("edit-settings");
  assertEqual(id("settings-offset").value, "30", "editor uses projected settings");
  id("settings-duration").value = "0";
  click("save-settings");
  assertEqual(commands.length, 1, "invalid duration rejected by form");
  id("settings-duration").value = "40";
  click("save-settings");
  await settle();
  assertEqual(commands[1].payload.playback_duration_seconds, 40, "settings submit sends authoritative request");
  assertEqual(id("eligibility-warning-sheet").hidden, false, "settings warning shown");
  click("acknowledge-eligibility-warning");

  app.receiveState({ ...projection, state: "playing", recipient: { ...projection.recipient, available_songmaster_operations: [] } });
  assertEqual(id("controls-view").hidden, true, "active round returns to gameplay");
  assertEqual(id("sm-controls").hidden, true, "playing controls hidden");
  assertEqual(commands.length, 2, "back and warning dismissal sent no command");
  app.receiveState({ ...projection, state: "round_complete", recipient: {
    ...projection.recipient, available_songmaster_operations: ["set_game_settings", "transfer_songmaster", "play_song"],
  } });
  assertEqual(id("sm-controls").disabled, false, "between-round controls enabled");
  click("sm-controls");
  assertEqual(id("playlist-controls").hidden, true, "playlist locked after Start Game");
  assertEqual(id("discard-game").hidden, true, "discard stays lobby-only");

  id("transfer-recipient").value = "guest";
  id("transfer-recipient").dispatchEvent(new Event("change"));
  checkAction(id("transfer-songmaster"));
  click("transfer-songmaster");
  assertEqual(id("confirm-sheet").hidden, false, "transfer requires confirmation");
  checkAction(id("confirm-action"));
  checkAction(id("confirm-cancel"), { secondary: true });
  click("confirm-action");
  await settle();
  assertEqual(commands[2].operation, "transfer_songmaster", "confirmed transfer sent");
  assertEqual(id("controls-view").hidden, true, "role loss closes Controls");
  assertEqual(id("sm-controls").hidden, true, "contestant has no administrative entry");
  assertEqual(invite.hidden, true, "transfer removes contestant invitation access");
  assertEqual(document.querySelector(".role-badge"), null, "contestant heading badge removed");
  assertEqual(id("selected-playlist").textContent, "Playlist 99 · 2 songs", "contestant sees playlist and count");
  assertEqual(id("setting-duration").textContent, "40s", "contestant sees applied settings");
  click("player-controls");
  checkAction(id("change-player"));
  click("change-player");
  assertEqual(document.activeElement, id("display-name"), "player name receives focus");
  click("cancel-player-selection");
  assertEqual(document.activeElement, id("change-player"), "cancel restores player change focus");
  click("player-controls-back");

  app.receiveState(projection);
  click("sm-controls");
  click("discard-game");
  assertEqual(id("confirm-sheet").hidden, false, "discard requires confirmation");
  assertEqual(id("confirm-title").textContent, "Discard This Game?", "discard confirmation title");
  assertEqual(id("confirm-detail").textContent, "The current game and its player scores will be discarded. Saved playlists will not be affected.", "discard confirmation detail");
  assertEqual(id("confirm-action").textContent, "Discard Game", "discard confirmation label");
  checkAction(id("confirm-cancel"));
  checkAction(id("confirm-action"), { secondary: true });
  assertEqual(document.activeElement, id("confirm-cancel"), "Go Back initially focused");
  assertEqual(commands.length, 3, "opening the sheet sends no command");
  click("confirm-cancel");
  assertEqual(id("confirm-sheet").hidden, true, "Go Back dismisses the confirmation");
  assertEqual(document.activeElement, id("discard-game"), "focus returns to discard action");
  assertEqual(app.projection, projection, "Go Back preserves the projected game");
  assertEqual(commands.length, 3, "Go Back sends no command");

  if (keyboardTest) {
    results.textContent = "Ready for keyboard input";
    await new Promise((resolve) => { finishDiscard = resolve; });
  } else {
    click("discard-game");
    click("confirm-action");
  }
  await settle();
  assertEqual(commands.length, 4, "only one discard command was sent");
  assertEqual(commands[3].operation, "cancel_game", "confirmed discard sends the existing command");
  assertEqual(id("entry-view").hidden, false, "discard clears room membership view");
  assertEqual(document.activeElement, id("display-name"), "focus moves to the new game form");
}

try {
  checkNativeWindowTimers();
  checkComputedRosterColors();
  checkSharedBrowserNameWorkflow();
  await checkSongmasterControls();
  if (!invitationTest) {
    results.className = "pass";
    results.textContent = "PASS: design system, shared setup, playlist radios, Songmaster Controls, timers, and shared-browser names";
    document.title = "WST browser regressions: PASS";
  }
} catch (error) {
  results.className = "fail";
  results.textContent = `FAIL: ${error.message}\n${error.stack ?? ""}`;
  document.title = "WST browser regressions: FAIL";
  throw error;
}
