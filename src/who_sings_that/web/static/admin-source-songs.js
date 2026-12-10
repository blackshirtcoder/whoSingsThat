import { showMessage } from "./admin-messages.js?v=12";
import {
  compileSongExpression, matchingSongs, prepareSongSearch, songDirectories, songDirectoryFilter, songMembershipFilter,
  SongSelection, sortSongs,
} from "./admin-song-query.js?v=12";
import { bindMultiSelection, byId, songColumns, sortableHeadings, updateSortHeadings } from "./admin-ui.js?v=12";

const unrestricted = compileSongExpression("");
const format = new Intl.NumberFormat();

export function installSourceSongs(renderCells, updateActions, addOne) {
  const container = byId("source-songs");
  const counts = byId("source-counts");
  const feedback = byId("source-add-feedback");
  const directory = byId("source-directory");
  const membership = byId("source-membership");
  const help = byId("source-search-help");
  const fields = ["artist", "title"].map((key) => ({
    input: byId(`source-${key}`), error: byId(`source-${key}-error`), matches: unrestricted,
  }));
  const table = document.createElement("table");
  table.className = "selectable-table";
  table.setAttribute("role", "grid");
  table.setAttribute("aria-labelledby", "mode-songs");
  table.setAttribute("aria-multiselectable", "true");
  const headings = table.createTHead().insertRow();
  const headers = sortableHeadings(headings, songColumns, (key) => {
    sortDirection = sortField === key ? -sortDirection : 1;
    sortField = key;
    sortCatalog();
    render();
  });
  const body = table.createTBody();
  const empty = document.createElement("p");
  empty.className = "muted";
  container.append(table, empty);

  const selection = new SongSelection();
  let draft;
  let resolution;
  let catalog;
  let ordered;
  let searchText;
  let sortField;
  let sortDirection;
  let focusedRow;
  let rows = new Map();
  let painted = new Set();
  let resultStatus;

  function sortCatalog() {
    ordered = sortSongs([...catalog.values()], sortField, sortDirection);
    updateSortHeadings(headers, sortField, sortDirection);
  }

  function updateCounts() {
    const matching = resultStatus === "ready" ? format.format(selection.ids.length) : "—";
    const text = `${format.format(catalog.size)} catalog songs · ${matching} matching · ${format.format(selection.selected.size)} selected`;
    if (counts.textContent !== text) counts.textContent = text;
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

  function render(reset = false) {
    const member = songMembershipFilter(membership.value, draft, resolution);
    const [artist, title] = fields.map(({ matches }) => matches);
    resultStatus = !artist || !title ? "invalid" : member.status;
    const ids = resultStatus === "ready" ? matchingSongs(ordered, searchText, {
      artist, title, directory: songDirectoryFilter(directory.value), membership: member.matches,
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
    if (reset) container.scrollTop = 0;
    empty.hidden = Boolean(ids.length);
    const message = {
      invalid: "Correct the search expression to see matching songs.",
      pending: "Calculating membership for this filter…",
      unavailable: "Membership is unavailable. Retry the draft count in Destination.",
      ready: catalog.size ? "No matching songs." : "No catalog songs.",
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
    if (field.error.dataset.message !== error) {
      showMessage(field.error, error, "error");
      field.error.dataset.message = error;
    }
  }

  function clearFilters() {
    for (const field of fields) {
      field.input.value = "";
      readExpression(field);
    }
    directory.value = "";
    membership.value = "all";
    showMessage(feedback);
  }

  for (const field of fields) {
    field.input.addEventListener("input", () => {
      readExpression(field);
      showMessage(feedback);
      render();
    });
  }
  for (const control of [directory, membership]) {
    control.addEventListener("change", () => {
      showMessage(feedback);
      render();
    });
  }
  byId("clear-source-filters").addEventListener("click", () => {
    clearFilters();
    render();
  });

  bindMultiSelection(table, body, {
    getSelection: () => selection, focusedId: () => focusedRow?.selectionId, focusRow, paintSelection, openRow: addOne,
  });

  return {
    open(records, workingDraft, draftResolution) {
      catalog = records;
      searchText = prepareSongSearch(catalog.values());
      draft = workingDraft;
      resolution = draftResolution;
      focusedRow = null;
      rows.clear();
      selection.reconcile([]);
      const options = songDirectories(catalog.values()).map((path) =>
        new Option(path === "." ? "Catalog root only" : path, path));
      directory.replaceChildren(new Option("All directories", ""), ...options);
      help.open = false;
      clearFilters();
      sortField = "artist";
      sortDirection = 1;
      sortCatalog();
      render(true);
    },
    render,
    get matching() { return selection.ids; },
    get selected() { return selection.selected; },
    contains(id) { return selection.contains(id); },
    focusFirst() {
      if (focusedRow) focusRow(focusedRow);
      else focusSort();
    },
    showAddition(added, existing) {
      showMessage(feedback, `${format.format(added)} added · ${format.format(existing)} already directly included.`,
        added ? "success" : "info");
    },
    clearFeedback() { showMessage(feedback); },
  };
}
