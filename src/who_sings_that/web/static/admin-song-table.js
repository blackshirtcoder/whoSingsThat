import { showMessage } from "./admin-messages.js?v=57";
import { bindPreviewAction } from "./admin-preview.js?v=57";
import {
  compileSongExpression, matchingSongs, songDirectoryFilter, songInheritance, songMembershipFilter,
  SongSelection, sortSongs,
} from "./admin-song-query.js?v=57";
import { bindMultiSelection, bindRowSelection, byId, cell, songColumns, sortableHeadings, updateSortHeadings } from "./admin-ui.js?v=57";

const unrestricted = compileSongExpression("");
const format = new Intl.NumberFormat();

export function trackCells(row, id, track, { showCatalogNotes = true } = {}) {
  cell(row, track?.artist || "—");
  const title = cell(row, track ? track.title || track.relative_path : `Unavailable track (ID ${id})`, { heading: true });
  title.classList.add("song-title");
  if (track) title.title = track.relative_path;
  if (showCatalogNotes && track?.problems.length) {
    const note = document.createElement("small");
    note.className = "track-status muted";
    note.textContent = track.problems.map(({ message }) => message).filter(Boolean).join(" · ");
    title.append(note);
  }
  cell(row, songLength(track?.duration_seconds), { numeric: true }).classList.add("song-length");
}

export function songLength(seconds) {
  const rounded = Math.round(seconds);
  return seconds == null ? "—"
    : `${Math.floor(rounded / 60)}:${String(rounded % 60).padStart(2, "0")}`;
}

const metadataColumns = [
  ["release_year", "Year", true], ["language_name", "Language"], ["country_name", "Country"],
];
const catalogColumns = [
  ...songColumns, ["file_size_bytes", "File Size"], ["relative_path", "Relative Path"],
  ["date_added_order", "Date Added"], ...metadataColumns, ["status_order", "Status"],
];

export function installSongTable(panel, renderCells, updateActions, openRow, {
  filters = [], metadata, statusMatches, canPreview = () => true, singleSelection = false,
} = {}) {
  const isReplacement = panel === "replacement";
  const isCatalog = panel === "catalog";
  const isResolved = panel === "resolved";
  const isDestination = panel === "destination";
  const container = byId(isDestination ? "direct-songs" : `${panel}-songs`);
  const counts = byId(`${panel}-counts`);
  const preview = bindPreviewAction(byId(`preview-${panel}-song`), byId(`${panel}-preview-notice`));
  const feedback = isResolved || isCatalog || isReplacement ? null : byId(isDestination ? "destination-removal-feedback" : "source-add-feedback");
  const directory = isReplacement ? null : byId(`${panel}-directory`);
  const category = isReplacement ? null : byId(statusMatches ? `${panel}-status-filter` : `${panel}-membership`);
  const help = byId(`${panel}-search-help`);
  help.querySelector(".shared-search-help").replaceWith(byId("shared-song-search-help").content.cloneNode(true));
  const errors = byId(`${panel}-filter-errors`);
  const fields = [["artist", "Artist"], ["title", "Title"]].map(([key, label]) => ({
    label,
    input: byId(`${panel}-${key}`), error: byId(`${panel}-${key}-error`), matches: unrestricted,
  }));
  const table = document.createElement("table");
  table.className = "selectable-table";
  table.setAttribute("role", "grid");
  table.setAttribute("aria-labelledby", isReplacement ? "replacement-heading" : isCatalog ? "catalog-heading" : isResolved ? "resolved-heading" : isDestination ? "direct-songs-heading" : "mode-songs");
  table.setAttribute("aria-multiselectable", String(!singleSelection));
  const headings = table.createTHead().insertRow();
  const columns = isCatalog ? catalogColumns : isResolved ? [...songColumns, ...metadataColumns, ["status_order", "Status"]] : songColumns;
  const headers = sortableHeadings(headings, columns, (key) => {
    sortDirection = sortField === key ? -sortDirection : 1;
    sortField = key;
    sortRecords();
    render();
  });
  if (isDestination || isResolved) {
    const header = cell(headings, "Membership", { heading: true });
    header.scope = "col";
    header.className = isResolved ? "resolved-membership" : "direct-membership";
    if (isDestination) header.title = "Whether a direct song is also inherited through an included playlist";
  }
  const body = table.createTBody();
  const empty = document.createElement("p");
  empty.className = "muted";
  container.append(table, empty);

  const selection = new SongSelection();
  let draft;
  let resolution;
  let catalog;
  let records;
  let ordered;
  let searchText;
  let sortField;
  let sortDirection;
  let focusedRow;
  let rows = new Map();
  let painted = new Set();
  let resultStatus;
  let inheritance;
  let directIds = [];

  function sortRecords() {
    ordered = sortSongs(records, sortField, sortDirection);
    updateSortHeadings(headers, sortField, sortDirection);
  }

  function updateCounts() {
    const matching = resultStatus === "ready" ? format.format(selection.ids.length) : "—";
    const totalLabel = isDestination ? "direct songs" : "catalog songs";
    const total = isResolved ? "" : `${format.format(records.length)} ${totalLabel} · `;
    const text = `${total}${matching} matching · ${format.format(selection.selected.size)} selected`;
    if (counts.textContent !== text) counts.textContent = text;
    const track = selection.selected.size === 1 ? catalog.get(selection.selected.values().next().value) : null;
    preview.update(track && canPreview(track) ? track : null);
    updateActions();
  }

  function paintSelection() {
    for (const id of painted) {
      if (!selection.selected.has(id)) rows.get(id).setAttribute("aria-selected", "false");
    }
    for (const id of selection.selected) {
      if (!painted.has(id)) rows.get(id).setAttribute("aria-selected", "true");
    }
    painted = new Set(selection.selected);
    updateCounts();
  }

  function focusRow(row, preventScroll = false) {
    if (focusedRow && row !== focusedRow) focusedRow.tabIndex = -1;
    focusedRow = row;
    if (row) {
      row.tabIndex = 0;
      row.focus({ preventScroll });
    }
  }

  function focusSort() {
    headers.find(({ key }) => key === sortField).button.focus({ preventScroll: true });
  }

  function paintInheritance(row) {
    const status = inheritance.status;
    const label = status === "ready" ? (inheritance.has(row.selectionId) ? "Direct + inherited" : "Direct only")
      : status === "pending" ? "Checking…" : "Unavailable";
    const indicator = row.lastElementChild;
    if (indicator.textContent !== label) indicator.textContent = label;
  }

  function render(reset = false) {
    let updateInheritance = false;
    if (isDestination) {
      const next = songInheritance(draft, resolution);
      updateInheritance = inheritance !== next && (inheritance?.status !== next.status || next.status === "ready");
      inheritance = next;
    }
    const member = statusMatches
      ? { status: "ready", matches: (id) => statusMatches(catalog.get(id), category.value) }
      : songMembershipFilter(category?.value ?? "all", draft, resolution);
    const [artist, title] = fields.map(({ matches }) => matches);
    resultStatus = !artist || !title || metadata?.invalid ? "invalid" : member.status;
    const ids = resultStatus === "ready" ? matchingSongs(ordered, searchText, {
      artist, title, directory: songDirectoryFilter(directory?.value ?? ""), membership: member.matches,
      metadata: metadata?.matches,
    }).map((track) => track.track_id) : [];
    if (reset || ids.length !== selection.ids.length || ids.some((id, index) => id !== selection.ids[index])) {
      const previous = focusedRow;
      const restoreFocus = previous && document.activeElement === previous;
      selection.reconcile(ids);
      if (previous) previous.tabIndex = -1;
      const fragment = document.createDocumentFragment();
      const visible = new Map();
      for (const id of ids) {
        let row = rows.get(id);
        if (!row) {
          row = document.createElement("tr");
          row.selectionId = id;
          row.dataset.memberId = id;
          row.tabIndex = -1;
          row.setAttribute("aria-selected", "false");
          renderCells(row, id, catalog.get(id));
          if (isDestination) {
            cell(row, "").className = "direct-membership muted";
            if (!updateInheritance) paintInheritance(row);
          }
        }
        visible.set(id, row);
        fragment.append(row);
      }
      rows = visible;
      focusedRow = rows.get(previous?.selectionId) ?? fragment.firstElementChild;
      if (focusedRow) focusedRow.tabIndex = 0;
      body.replaceChildren(fragment);
      painted = new Set(selection.selected);
      if (restoreFocus) {
        if (focusedRow) focusRow(focusedRow, true);
        else focusSort();
      }
    }
    if (updateInheritance) {
      for (const row of rows.values()) paintInheritance(row);
    }
    empty.hidden = Boolean(ids.length);
    const message = {
      invalid: metadata?.invalid ? "Correct the year range to see matching songs." : "Correct the search expression to see matching songs.",
      pending: "Calculating membership for this filter…",
      unavailable: "Membership is unavailable. Retry the draft count in Destination.",
      ready: records.length ? "No matching songs." : {
        catalog: "No catalog songs.", replacement: "No eligible replacement songs.",
        resolved: "This composition contains no songs.", destination: "No direct songs.", source: "No catalog songs.",
      }[panel],
    }[resultStatus];
    if (empty.textContent !== message) empty.textContent = message;
    updateCounts();
  }

  function readExpression(field) {
    let error = "";
    try {
      field.matches = compileSongExpression(field.input.value);
    } catch (syntaxError) {
      if (!(syntaxError instanceof SyntaxError)) throw syntaxError;
      field.matches = null;
      error = syntaxError.message;
    }
    if (error) field.input.setAttribute("aria-invalid", "true");
    else field.input.removeAttribute("aria-invalid");
    const message = error ? `${field.label}: ${error}` : "";
    if (field.error.textContent !== message) field.error.textContent = message;
    errors.hidden = fields.every(({ matches }) => matches);
  }

  function clearFilters() {
    for (const field of fields) {
      field.input.value = "";
      readExpression(field);
    }
    if (directory) directory.value = "";
    if (category) category.value = "all";
    for (const filter of filters) filter.value = "";
    metadata?.clear();
    if (feedback) showMessage(feedback);
  }

  for (const field of fields) {
    field.input.addEventListener("input", () => {
      readExpression(field);
      if (feedback) showMessage(feedback);
      render();
    });
  }
  for (const control of [directory, category, ...filters].filter(Boolean)) {
    control.addEventListener("change", () => {
      if (feedback) showMessage(feedback);
      render();
    });
  }
  byId(`clear-${panel}-filters`).addEventListener("click", () => {
    clearFilters();
    render();
  });

  if (singleSelection) {
    bindRowSelection(body, (row) => {
      selection.select(row.selectionId);
      focusRow(row);
      paintSelection();
    });
    body.addEventListener("dblclick", (event) => {
      const row = event.target.closest("tr");
      if (row?.parentElement === body) openRow?.(row.selectionId);
    });
  } else bindMultiSelection(table, body, {
    getSelection: () => selection, focusedId: () => focusedRow?.selectionId, focusRow, paintSelection, openRow,
  });

  function setDirectTracks(ids) {
    if (ordered && ids.length === directIds.length && ids.every((id, index) => id === directIds[index])) return;
    directIds = ids;
    records = ids.map((id) => catalog.get(id) ?? { track_id: id });
    sortRecords();
  }

  function loadRecords(catalogRecords, preparedSearch, directories, resetFilters) {
    catalog = catalogRecords;
    preview.clearNotice();
    searchText = preparedSearch;
    rows.clear();
    selection.reconcile([]);
    const previousDirectory = directory?.value;
    const options = directories.map((path) =>
      new Option(path === "." ? "Catalog root only" : path, path));
    directory?.replaceChildren(new Option("All directories", ""), ...options);
    if (resetFilters) {
      help.open = false;
      clearFilters();
      sortField = "artist";
      sortDirection = 1;
    } else if (directory && directories.includes(previousDirectory)) {
      directory.value = previousDirectory;
    }
  }

  return {
    replaceCatalog(catalogRecords, preparedSearch, directories) {
      loadRecords(catalogRecords, preparedSearch, directories, sortField === undefined);
      records = [...catalog.values()];
      sortRecords();
      render(true);
      container.scrollTop = 0;
    },
    reset() {
      focusedRow = null;
      loadRecords(new Map(), new Map(), [], true);
      records = [];
      sortRecords();
      render(true);
      container.scrollTo(0, 0);
    },
    clearSelection() {
      selection.clear();
      paintSelection();
    },
    open(catalogRecords, preparedSearch, directories, workingDraft, draftResolution, tracks, { artist = "" } = {}) {
      draft = workingDraft;
      resolution = draftResolution;
      focusedRow = null;
      inheritance = null;
      loadRecords(catalogRecords, preparedSearch, directories, true);
      if (artist) {
        fields[0].input.value = artist;
        readExpression(fields[0]);
      }
      ordered = null;
      if (isDestination) setDirectTracks(tracks);
      else {
        records = [...catalog.values()];
        sortRecords();
      }
      render(true);
    },
    setDirectTracks,
    render,
    refreshOrder() {
      metadata?.open(records);
      sortRecords();
      render();
    },
    focusTrack(id) {
      if (rows.has(id)) focusRow(rows.get(id));
      else focusSort();
    },
    rowFor(id) { return rows.get(id); },
    get matching() { return selection.ids; },
    get selected() { return selection.selected; },
    contains(id) { return selection.contains(id); },
    focusFirst() {
      if (focusedRow) focusRow(focusedRow);
      else focusSort();
    },
    showFeedback(message, severity) { showMessage(feedback, message, severity); },
    clearFeedback() { showMessage(feedback); },
  };
}
