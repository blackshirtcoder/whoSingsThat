import { adminRequest, AdminApiError } from "./admin-api.js?v=46";

export const byId = (id) => document.getElementById(id);
export const count = (value) => Number.isInteger(value) && value >= 0;
export const validPlaylist = (playlist) => typeof playlist?.playlist_id === "string"
  && playlist.playlist_id.length > 0 && typeof playlist.name === "string";

export function requireResponse(valid) {
  if (!valid) {
    throw new AdminApiError("Unexpected data in the server response.", { kind: "response" });
  }
}

export function cell(row, value, { heading = false, numeric = false } = {}) {
  const element = document.createElement(heading ? "th" : "td");
  if (heading) element.scope = "row";
  if (numeric) element.className = "number";
  element.textContent = value;
  row.append(element);
  return element;
}

export const playlistPath = (id) => `/playlists/${encodeURIComponent(id)}`;

export const compositionRequest = (path, options) => adminRequest(path, { ...options, exactTrackIds: true });
export const trackId = (id) => (typeof id === "bigint" || Number.isSafeInteger(id)) && id > 0;
export const childId = (id) => typeof id === "string" && id.length > 0;

export function validCatalogTrack(track) {
  return trackId(track?.track_id)
    && typeof track.relative_path === "string"
    && (track.artist === null || typeof track.artist === "string")
    && (track.title === null || typeof track.title === "string")
    && (track.duration_seconds === null || Number.isFinite(track.duration_seconds))
    && Array.isArray(track.problems);
}

export function validateEditState(state, id) {
  const playlist = state?.playlist;
  requireResponse(validPlaylist(playlist)
    && (id === null || playlist.playlist_id === id)
    && (playlist.description === null || typeof playlist.description === "string")
    && typeof playlist.created_at === "string"
    && typeof state.fingerprint === "string" && state.fingerprint.length > 0
    && Array.isArray(state.direct_track_ids) && state.direct_track_ids.every(trackId)
    && Array.isArray(state.direct_child_playlist_ids) && state.direct_child_playlist_ids.every(childId));
  return state;
}

export async function readCompositionResolution(path, options) {
  const result = await compositionRequest(path, options);
  requireResponse(count(result.resolved_track_count) && Array.isArray(result.tracks)
    && result.tracks.length === result.resolved_track_count
    && result.tracks.every((entry) => trackId(entry?.track?.track_id)
      && Array.isArray(entry.inherited_from_child_ids)
      && entry.inherited_from_child_ids.every(childId)));
  return result;
}

export async function readPlaylists() {
  const result = await adminRequest("/playlists");
  requireResponse(Array.isArray(result.playlists) && result.playlists.every((entry) =>
    validPlaylist(entry?.playlist)
    && (entry.playlist.description === null || typeof entry.playlist.description === "string")
    && count(entry.direct_track_count) && count(entry.direct_child_playlist_count)
    && (entry.integrity_status === "ok" && count(entry.resolved_track_count)
      || entry.integrity_status === "playlist_integrity_error" && entry.resolved_track_count === null)
  ));
  return new Map(result.playlists.map((entry) => [entry.playlist.playlist_id, entry]));
}

export function bindRowSelection(body, select) {
  body.addEventListener("click", (event) => {
    const row = event.target.closest("tr");
    if (row?.parentElement === body) select(row, event);
  });
  body.addEventListener("keydown", (event) => {
    const row = event.target;
    let next;
    switch (event.key) {
      case "ArrowUp": next = row.previousElementSibling; break;
      case "ArrowDown": next = row.nextElementSibling; break;
      case "Home": next = body.firstElementChild; break;
      case "End": next = body.lastElementChild; break;
      case "Enter":
      case " ": next = row; break;
      default: return;
    }
    event.preventDefault();
    if (next) select(next, event);
  });
}

export const songColumns = [["artist", "Artist"], ["title", "Title"], ["duration_seconds", "Length"]];

export function sortableHeadings(row, columns, onSort) {
  return columns.map(([key, label, numeric]) => {
    const length = key === "duration_seconds";
    const header = cell(row, "", { heading: true, numeric: numeric || length });
    header.scope = "col";
    if (length) header.classList.add("song-length");
    header.classList.add("sortable-heading");
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    const indicator = document.createElement("span");
    indicator.className = "sort-indicator";
    indicator.setAttribute("aria-hidden", "true");
    button.append(indicator);
    header.append(button);
    button.addEventListener("click", () => onSort(key));
    return { key, header, button };
  });
}

export function updateSortHeadings(headers, field, direction) {
  for (const { key, header } of headers) {
    if (key === field) header.setAttribute("aria-sort", direction === 1 ? "ascending" : "descending");
    else header.removeAttribute("aria-sort");
  }
}

export function bindMultiSelection(table, body, {
  getSelection, focusedId, focusRow, paintSelection, openRow, enterRow,
}) {
  body.addEventListener("click", (event) => {
    const row = event.target.closest("tr");
    if (row?.parentElement !== body) return;
    getSelection().select(row.selectionId, { toggle: event.ctrlKey, range: event.shiftKey });
    focusRow(row, true);
    paintSelection();
  });
  body.addEventListener("dblclick", (event) => {
    const row = event.target.closest("tr");
    if (row?.parentElement === body) openRow?.(row.selectionId);
  });
  table.addEventListener("keydown", (event) => {
    if (event.altKey || event.metaKey) return;
    if (event.ctrlKey && !event.shiftKey && event.key.toLowerCase() === "a") {
      event.preventDefault();
      getSelection().selectAll(focusedId());
      paintSelection();
      return;
    }
    const row = event.target;
    if (row.parentElement !== body || event.ctrlKey && !event.shiftKey) return;
    if (event.key === "Enter" && !event.shiftKey && enterRow?.(row.selectionId)) {
      event.preventDefault();
      return;
    }
    let next;
    switch (event.key) {
      case "ArrowUp": next = row.previousElementSibling; break;
      case "ArrowDown": next = row.nextElementSibling; break;
      case "Home": next = body.firstElementChild; break;
      case "End": next = body.lastElementChild; break;
      case "Enter":
      case " ": next = row; break;
      default: return;
    }
    event.preventDefault();
    if (!next) return;
    getSelection().select(next.selectionId, { toggle: event.ctrlKey, range: event.shiftKey, from: row.selectionId });
    focusRow(next);
    paintSelection();
  });
}

const modalControls = [
  "a[href]", "button", "input", "select", "textarea", "summary:first-of-type",
  "[tabindex]", ".dialog-body", ".table-scroll",
].join(", ");
let openModals = [];

function isModalTabStop(control) {
  const explicitTabIndex = control.hasAttribute("tabindex");
  if (explicitTabIndex && control.tabIndex < 0) return false;
  if (control.matches(":disabled, input[type=hidden]") || control.closest("[inert], [hidden]")
      || !control.checkVisibility({ visibilityProperty: true })) return false;
  if (control.tabIndex >= 0) return true;
  if (explicitTabIndex) return false;

  // Firefox also tabs to overflow regions without an explicit tabindex.
  const { overflowX, overflowY } = getComputedStyle(control);
  const scrollable = (overflow) => overflow === "auto" || overflow === "scroll";
  return (scrollable(overflowX) && control.scrollWidth > control.clientWidth)
    || (scrollable(overflowY) && control.scrollHeight > control.clientHeight);
}

function wrapModalTab(event) {
  if (event.defaultPrevented || event.key !== "Tab" || event.altKey || event.ctrlKey || event.metaKey) return;
  const dialog = openModals.findLast((candidate) => candidate.matches(":modal"));
  if (!dialog) return;

  const stops = Array.from(dialog.querySelectorAll(modalControls)).filter(isModalTabStop);
  const tabOrder = (control) => control.tabIndex > 0 ? control.tabIndex : Infinity;
  const ordered = stops.filter((control) => !control.matches('input[type="radio"][name]:not(:checked)')
    || !stops.some((candidate) => candidate.matches('input[type="radio"]:checked')
      && candidate.name === control.name && candidate.form === control.form))
    .sort((a, b) => tabOrder(a) - tabOrder(b));
  const focused = document.activeElement;
  const boundary = event.shiftKey ? ordered[0] : ordered.at(-1);
  if (focused !== boundary && ordered.includes(focused)) return;

  event.preventDefault();
  const target = event.shiftKey ? ordered.at(-1) : ordered[0];
  (target ?? dialog).focus();
}

export function showAdminModal(dialog) {
  // Keep the browser's native autofocus, Escape handling, and focus restoration.
  dialog.showModal();
  openModals = openModals.filter((candidate) => candidate !== dialog && candidate.matches(":modal"));
  openModals.push(dialog);
  document.addEventListener("keydown", wrapModalTab);
}
