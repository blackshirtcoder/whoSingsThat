import { compareOptionalText } from "./presentation-order.js?v=57";
import { adminRequest } from "./admin-api.js?v=57";
import { fact } from "./admin-catalog.js?v=57";
import { showMessage } from "./admin-messages.js?v=57";
import { compileSongExpression, naturalSongOrder, normalizeSongSearchText } from "./admin-song-query.js?v=57";
import { bindRowSelection, byId, cell, requireResponse, showAdminModal, sortableHeadings, updateSortHeadings } from "./admin-ui.js?v=57";

const historyPath = "/game-history";
const number = new Intl.NumberFormat();
const decimal = new Intl.NumberFormat(undefined, { maximumFractionDigits: 3 });
const timestamp = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });
const dash = "—";
const unavailable = "Unavailable";
const formatTime = (value) => value == null ? "Not started" : timestamp.format(new Date(value));
const formatNumber = (value) => value == null ? unavailable : number.format(value);
const unit = (value, suffix) => value == null ? unavailable : `${decimal.format(value)}${suffix}`;
const itemCount = (value, singular, plural = `${singular}s`) =>
  `${number.format(value)} ${value === 1 ? singular : plural}`;
const compare = (a, b) => a < b ? -1 : a > b ? 1 : 0;

const completionReasons = {
  deck_exhausted: "Deck exhausted",
  songmaster_ended_game: "Ended by the Songmaster",
};
const skipReasons = {
  duration_ineligible: "Too short",
  media_unavailable: "Unavailable",
  audio_preparation_failed: "Audio preparation failed",
};
const voidReasons = {
  game_ended: "Game ended",
  playback_client_lost: "Playback client disconnected",
  songmaster_disconnected: "Songmaster disconnected",
};
const resultNames = {
  both: "Both", artist: "Artist", title: "Title", incorrect: "Incorrect",
  "no-buzz": "No buzz", skipped: "Skipped", voided: "Voided",
};

function installHistoryTable(prefix, columns, defaultDirection, open, filter) {
  const scroll = byId(`${prefix}-table`);
  const body = scroll.querySelector("tbody");
  const action = byId(prefix === "game-history" ? "game-history-details" : "round-history-information");
  let entries = [];
  let selected = null;
  let tabStop;
  let sortIndex = 0;
  let direction = defaultDirection;
  let order;

  const headings = sortableHeadings(
    scroll.querySelector("thead tr"), columns.map(({ label }, index) => [index, label]),
    (index) => {
      direction = sortIndex === index ? -direction : 1;
      sortIndex = index;
      sort();
      render();
    },
  );
  for (const { key, header, button } of headings) {
    if (columns[key].numeric) header.classList.add("number");
    if (columns[key].label.includes("\n")) button.setAttribute("aria-label", columns[key].label.replace("\n", " "));
  }

  function sort() {
    const { key, text, emptyIsMissing } = columns[sortIndex];
    const compareValues = text ? naturalSongOrder.compare : compare;
    order = entries.slice().sort((a, b) => {
      const left = a[key];
      const right = b[key];
      let primary;
      if (emptyIsMissing) {
        primary = compareOptionalText(left, right, direction);
      } else if (left == null || right == null) {
        primary = compare(left == null, right == null);
      } else {
        primary = direction * compareValues(left, right);
      }
      // Round entries use original deck position as their identity.
      return primary || compare(a.id, b.id);
    });
    updateSortHeadings(headings, sortIndex, direction);
  }

  function clearSelection() {
    selected?.row.setAttribute("aria-selected", "false");
    selected = null;
    action.disabled = true;
  }

  function select(row) {
    if (tabStop) tabStop.tabIndex = -1;
    clearSelection();
    selected = row.historyEntry;
    row.setAttribute("aria-selected", "true");
    row.tabIndex = 0;
    tabStop = row;
    action.disabled = false;
    row.focus({ preventScroll: true });
  }

  function render() {
    const predicate = filter();
    const visible = order.filter(predicate);
    const focusId = document.activeElement.closest("tbody tr")?.historyEntry?.id;
    if (!visible.includes(selected)) clearSelection();
    if (tabStop) tabStop.tabIndex = -1;
    const focused = visible.find(({ id }) => id === focusId);
    tabStop = (focused ?? selected ?? visible[0])?.row;
    if (tabStop) tabStop.tabIndex = 0;
    body.replaceChildren(...visible.map(({ row }) => row));
    scroll.hidden = visible.length === 0;
    if (focused) focused.row.focus({ preventScroll: true });
    return visible.length;
  }

  function replace(records, reset = false) {
    const selectionId = reset ? null : selected?.id;
    clearSelection();
    entries = records.map((entry) => {
      const row = document.createElement("tr");
      row.historyEntry = entry;
      entry.row = row;
      row.tabIndex = -1;
      row.setAttribute("aria-selected", "false");
      if (entry.dim) row.classList.add("muted");
      for (const { key, display, numeric } of columns) {
        cell(row, display ? display(entry) : (entry[key] ?? dash), { numeric });
      }
      if (entry.id === selectionId) selected = entry;
      return entry;
    });
    if (selected) {
      selected.row.setAttribute("aria-selected", "true");
      action.disabled = false;
    }
    if (reset) {
      sortIndex = 0;
      direction = defaultDirection;
    }
    sort();
    return render();
  }

  bindRowSelection(body, (row, event) => {
    select(row);
    if (event.type === "keydown") row.scrollIntoView({ block: "nearest", inline: "nearest" });
  });
  body.addEventListener("dblclick", (event) => {
    const row = event.target.closest("tr");
    if (row?.parentElement === body) {
      select(row);
      open(selected);
    }
  });
  action.addEventListener("click", () => {
    if (selected) open(selected);
  });
  sort();
  return { replace, render, clearSelection, scroll };
}

function installFilters(prefix, fields, update) {
  const inputs = Object.fromEntries(fields.map((key) => [key, byId(`${prefix}-${key}`)]));
  const clear = byId(`${prefix}-clear`);
  const sync = () => {
    clear.disabled = Object.values(inputs).every((input) => !input.value);
    update();
  };
  function reset() {
    for (const input of Object.values(inputs)) input.value = "";
    clear.disabled = true;
  }
  clear.addEventListener("click", () => {
    reset();
    Object.values(inputs)[0].focus();
    update();
  });
  for (const input of Object.values(inputs)) input.addEventListener("input", sync);
  reset();
  return { ...inputs, reset };
}

function loadDialog(id) {
  const dialog = byId(id);
  let request;
  dialog.querySelector("[data-history-close]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("close", () => {
    if (!dialog.open) request?.abort();
  });
  return () => {
    request?.abort();
    request = new AbortController();
    showAdminModal(dialog);
    return request.signal;
  };
}

function renderFacts(id, facts) {
  const list = byId(id);
  list.replaceChildren();
  for (const [label, value] of facts) fact(list, label, value ?? unavailable);
}

function renderGameDetails(game) {
  renderFacts("game-history-info", [
    ["Started", formatTime(game.started_at)],
    ["Finished", formatTime(game.ended_at)],
    ["Playlist", game.playlist_names.join(", ") || "No playlist recorded"],
    ["Original deck size", formatNumber(game.original_deck_size)],
    ["Rounds played", formatNumber(game.rounds_played)],
    ["Songs skipped", formatNumber(game.songs_skipped)],
    ["Completion reason", completionReasons[game.end_reason]],
  ]);
  const standings = byId("game-history-standings");
  standings.replaceChildren(...game.standings.map((player) => {
    const row = document.createElement("tr");
    cell(row, formatNumber(player.final_rank), { numeric: true });
    cell(row, player.display_name);
    cell(row, formatNumber(player.final_score), { numeric: true });
    return row;
  }));
  renderFacts("game-history-scoring", [
    ["Artist base points", formatNumber(game.artist_base_score)],
    ["Title base points", formatNumber(game.title_base_score)],
    ["Both base points", formatNumber(game.both_base_score)],
    ["Neither points", formatNumber(game.neither_base_score)],
    ["Maximum speed multiplier", game.maximum_score_multiplier == null ? unavailable : `${game.maximum_score_multiplier}×`],
  ]);
}

function roundEntry(round) {
  const dim = round.outcome !== "completed";
  const resultKey = dim ? round.outcome
    : round.scoring_choice === "neither" ? "incorrect"
      : round.scoring_choice ?? (round.round_termination_reason === "playback_timeout" ? "no-buzz" : null);
  const result = (resultKey === "skipped" && skipReasons[round.skip_reason])
    || resultNames[resultKey] || unavailable;
  return {
    ...round, id: round.original_position, dim, resultKey, result,
    points: dim ? null : round.awarded_points,
    searchArtist: normalizeSongSearchText(round.artist),
    searchTitle: normalizeSongSearchText(round.title),
    searchPlayer: normalizeSongSearchText(round.accepted_player),
  };
}

function renderRoundInformation(round) {
  renderFacts("round-song-facts", [
    ["Artist", round.artist],
    ["Title", round.title],
    ["Original deck position", formatNumber(round.original_position)],
    ["Song duration", unit(round.track_duration_seconds, " s")],
  ]);
  renderFacts("round-playback-facts", [
    ["Configured playback offset", unit(round.configured_playback_offset_seconds, " s")],
    ["Effective playback offset", unit(round.effective_playback_offset_seconds, " s")],
    ["Playback duration", unit(round.playback_duration_seconds, " s")],
    ["Speed bonus plateau", unit(round.speed_bonus_plateau_percent, "%")],
  ]);
  const outcome = [[round.dim ? "Result" : "Answer result", round.dim ? resultNames[round.resultKey] : round.result]];
  if (round.resultKey === "skipped") outcome.push(["Skip reason", skipReasons[round.skip_reason]]);
  if (round.resultKey === "voided") outcome.push(["Void reason", voidReasons[round.void_reason]]);
  if (round.round_termination_reason === "buzz" || round.accepted_player != null) {
    outcome.push(
      ["Accepted player", round.accepted_player],
      ["Elapsed time before buzzing", unit(round.buzz_elapsed_seconds, " s")],
    );
  }
  if (!round.dim) {
    if (round.scoring_choice != null || round.round_termination_reason === "buzz") {
      outcome.push(["Applied speed multiplier", unit(round.scoring_multiplier, "×")]);
    }
    outcome.push(["Final points awarded", formatNumber(round.awarded_points)]);
  }
  renderFacts("round-outcome-facts", outcome);
}

function installRoundHistory() {
  const prefix = "round-history";
  const errors = byId(`${prefix}-filter-errors`);
  const count = byId(`${prefix}-count`);
  const status = byId(`${prefix}-status`);
  const help = byId(`${prefix}-search-help`);
  help.querySelector(".search-help-content").append(byId("shared-song-search-help").content.cloneNode(true));
  const showRounds = loadDialog("round-history-dialog");
  const showInformation = loadDialog("round-information-dialog");
  let summary = "";
  let total = 0;
  const fields = installFilters(prefix, ["artist", "title", "player", "result"], () => {
    table.scroll.scrollTop = 0;
    updateCount(table.render());
  });

  function predicate() {
    const issues = [];
    function compile(key, label) {
      const input = fields[key];
      input.removeAttribute("aria-invalid");
      try {
        return compileSongExpression(input.value);
      } catch (error) {
        input.setAttribute("aria-invalid", "true");
        issues.push(`${label}: ${error.message}`);
        return () => false;
      }
    }
    const artist = compile("artist", "Artist");
    const title = compile("title", "Title");
    const player = normalizeSongSearchText(fields.player.value.trim());
    const result = fields.result.value;
    showMessage(errors, issues.join(" "), "error");
    return (row) => artist(row.searchArtist) && title(row.searchTitle) && row.searchPlayer.includes(player)
      && (!result || result === row.resultKey);
  }

  function updateCount(visible) {
    count.textContent = summary;
    if (visible !== total && !errors.textContent) {
      count.textContent += visible ? ` · ${itemCount(visible, "matching entry", "matching entries")}`
        : " · No entries match the filters.";
    }
  }

  const table = installHistoryTable(prefix, [
    { key: "id", label: "Deck\nPosition", numeric: true },
    { key: "artist", label: "Artist", emptyIsMissing: true },
    { key: "title", label: "Title", emptyIsMissing: true },
    { key: "accepted_player", label: "Player", text: true },
    { key: "result", label: "Result", text: true },
    { key: "points", label: "Points", numeric: true, display: (row) => row.dim ? dash : formatNumber(row.points) },
  ], 1, (round) => {
    renderRoundInformation(round);
    showInformation();
    byId("round-information-dialog").querySelector(".dialog-body").scrollTop = 0;
  }, predicate);

  return async (gameId, game) => {
    total = 0;
    summary = "";
    fields.reset();
    help.open = false;
    table.replace([], true);
    updateCount(0);
    showMessage(status, "Loading round history…");
    const signal = showRounds();
    byId("round-history-dialog").querySelector(".dialog-body").scrollTop = 0;
    table.scroll.scrollTop = 0;
    table.scroll.scrollLeft = 0;
    try {
      const { rounds } = await adminRequest(`${historyPath}/${gameId}/rounds`, { signal });
      if (signal.aborted) return;
      requireResponse(Array.isArray(rounds));
      total = rounds.length;
      summary = [
        `${itemCount(game.rounds_played, "round")} played`,
        `${itemCount(game.songs_skipped, "song")} skipped`,
        itemCount(game.rounds_voided, "voided round"),
      ].join(" · ");
      showMessage(status, total ? "" : "No rounds or skipped songs were recorded.");
      updateCount(table.replace(rounds.map(roundEntry)));
    } catch (error) {
      if (!signal.aborted) showMessage(status, `Could not load round history. ${error.message} Close and try again.`, "error");
    }
  };
}

export function installGameHistory() {
  const prefix = "game-history";
  const status = byId(`${prefix}-status`);
  const count = byId(`${prefix}-count`);
  const refresh = byId(`${prefix}-refresh`);
  const detailContent = byId("game-history-dialog-content");
  const detailStatus = byId("game-history-dialog-status");
  const roundDetails = byId("round-history-open");
  const showDetails = loadDialog("game-history-dialog");
  const openRounds = installRoundHistory();
  let load;
  let gameCount;
  let scrollTop = 0;
  let scrollLeft = 0;

  const fields = installFilters(prefix, ["playlist", "player"], () => {
    table.scroll.scrollTop = 0;
    updateCount(table.render());
  });

  function predicate() {
    const playlist = normalizeSongSearchText(fields.playlist.value.trim());
    const player = normalizeSongSearchText(fields.player.value.trim());
    return (row) => (!playlist || row.searchPlaylists.some((name) => name.includes(playlist)))
      && (!player || row.searchPlayers.some((name) => name.includes(player)));
  }

  function updateCount(visible) {
    count.textContent = gameCount === undefined ? "" : itemCount(visible, "game shown", "games shown");
    if (gameCount === 0) count.textContent += " · No completed games have been recorded.";
    else if (gameCount && !visible) count.textContent += " · No games match the filters.";
  }

  const table = installHistoryTable(prefix, [
    { key: "startedOrder", label: "Date played", display: (row) => formatTime(row.started_at) },
    { key: "playlist", label: "Playlist", text: true },
    { key: "playerCount", label: "Players", numeric: true, display: (row) => formatNumber(row.playerCount) },
    { key: "rounds_played", label: "Rounds", numeric: true, display: (row) => formatNumber(row.rounds_played) },
    { key: "winners", label: "Winner(s)", text: true },
    { key: "winning_score", label: "Winning score", numeric: true, display: (row) => row.winning_score == null ? dash : formatNumber(row.winning_score) },
  ], -1, async ({ id }) => {
    roundDetails.disabled = true;
    roundDetails.onclick = null;
    detailContent.hidden = true;
    showMessage(detailStatus, "Loading game details…");
    const signal = showDetails();
    byId("game-history-dialog").querySelector(".dialog-body").scrollTop = 0;
    try {
      const game = await adminRequest(`${historyPath}/${id}`, { signal });
      if (signal.aborted) return;
      renderGameDetails(game);
      detailContent.hidden = false;
      roundDetails.disabled = false;
      roundDetails.onclick = () => void openRounds(id, game);
      showMessage(detailStatus);
    } catch (error) {
      if (!signal.aborted) showMessage(detailStatus, `Could not load game details. ${error.message} Close and try again.`, "error");
    }
  }, predicate);

  async function loadGames() {
    load?.abort();
    const { signal } = load = new AbortController();
    // Leave the Refresh button focusable while loading. A new request cancels the previous one.
    showMessage(status, gameCount === undefined ? "Loading game history…" : "Refreshing game history…");
    try {
      const { games } = await adminRequest(historyPath, { signal });
      if (signal.aborted) return;
      requireResponse(Array.isArray(games));
      const top = table.scroll.scrollTop;
      const left = table.scroll.scrollLeft;
      gameCount = games.length;
      showMessage(status);
      updateCount(table.replace(games.map((game) => ({
        ...game,
        id: game.game_id,
        // The server serializes UTC timestamps with six fraction digits or
        // omits the fraction entirely. Preserve sub-millisecond ordering.
        startedOrder: game.started_at?.replace(/(?<=:\d{2})Z$/, ".000000Z") ?? null,
        playlist: game.playlist_names.join(", ") || null,
        playerCount: game.player_names.length,
        winners: game.winner_names.join(", ") || null,
        searchPlaylists: game.playlist_names.map(normalizeSongSearchText),
        searchPlayers: game.player_names.map(normalizeSongSearchText),
      }))));
      table.scroll.scrollTo(left, top);
    } catch (error) {
      if (!signal.aborted) showMessage(status, `Could not load game history. ${error.message} Use Refresh to retry.`, "error");
    }
  }

  refresh.addEventListener("click", () => {
    table.clearSelection();
    table.scroll.scrollTo(0, 0);
    void loadGames();
  });
  return {
    enter() {
      table.scroll.scrollTo(scrollLeft, scrollTop);
      void loadGames();
    },
    leave() {
      load?.abort();
      scrollTop = table.scroll.scrollTop;
      scrollLeft = table.scroll.scrollLeft;
    },
  };
}
