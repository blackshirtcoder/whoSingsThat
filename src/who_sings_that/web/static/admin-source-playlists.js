import { showMessage } from "./admin-messages.js?v=22";
import { bindPreviewAction } from "./admin-preview.js?v=22";
import { alphabetical, SongSelection, sortSongs } from "./admin-song-query.js?v=22";
import {
  bindMultiSelection, byId, cell, compositionRequest, playlistPath, readCompositionResolution,
  readPlaylists, requireResponse, songColumns, sortableHeadings, updateSortHeadings, validateEditState,
} from "./admin-ui.js?v=22";

const format = new Intl.NumberFormat();
export const sourceItemCount = (n, label) => `${format.format(n)} ${label}${n === 1 ? "" : "s"}`;
const playlistKey = (id) => `playlist:${id}`;
const songKey = (id) => `song:${id}`;

export function playlistSourceRows(playlists, catalog, saved, field, direction) {
  const children = (saved ? saved.direct_child_playlist_ids : [...playlists.keys()]).map((id) => {
    const entry = playlists.get(id);
    return { key: playlistKey(id), id, type: "playlist", name: entry?.playlist.name,
      corrupt: entry?.integrity_status === "playlist_integrity_error" };
  });
  children.sort((a, b) => {
    if (a.name == null && b.name != null) return 1;
    if (a.name != null && b.name == null) return -1;
    return alphabetical.compare(a.name ?? "", b.name ?? "") || (a.id < b.id ? -1 : a.id === b.id ? 0 : 1);
  });
  const tracks = (saved?.direct_track_ids ?? []).map((id) => catalog.get(id) ?? { track_id: id });
  return [...children, ...sortSongs(tracks, field, direction).map(({ track_id: id }) => ({
    key: songKey(id), id, type: "song",
  }))];
}

export async function readRetainedPath(path, readSaved, isCurrent) {
  const states = [];
  for (const id of path) {
    if (!isCurrent()) return null;
    const parent = states.at(-1);
    if (parent && !parent.direct_child_playlist_ids.includes(id)) {
      return { states, invalid: "A playlist is no longer included by its parent." };
    }
    try {
      states.push(await readSaved(id));
    } catch (error) {
      if (error.code !== "playlist_not_found") throw error;
      return { states, invalid: "A playlist on this path was deleted or is unavailable." };
    }
  }
  return { states };
}

export function sourceCycleMessage(error, destinationId, selectedPlaylists, playlists) {
  if (error.code !== "playlist_cycle") return null;
  const cycle = Array.isArray(error.detail?.cycle) ? error.detail.cycle : [];
  const self = cycle.length === 2 && cycle.every((id) => id === destinationId);
  if (self) return { message: "A playlist cannot include itself. No selected items were added." };
  const subject = selectedPlaylists > 1 ? "Adding the selected playlists" : "Adding the selected playlist";
  return {
    message: `${subject} would create a circular reference. No selected items were added.`,
    detail: cycle.map((id) => playlists.get(id)?.playlist.name ?? id).join(" → "),
  };
}

const readSavedPlaylist = (id) => compositionRequest(playlistPath(id)).then((state) => validateEditState(state, id));

function rowIcon(type) {
  const icon = document.createElement("span");
  icon.className = "source-row-icon";
  icon.setAttribute("aria-hidden", "true");
  icon.textContent = type === "playlist" ? "📁︎" : "♫";
  return icon;
}

export function installSourcePlaylists(renderTrackCells, updateActions, addOne) {
  const container = byId("source-playlist-rows");
  const breadcrumbs = byId("source-path");
  const trailList = breadcrumbs.querySelector("ol");
  const scrollLeft = byId("source-path-left");
  const scrollRight = byId("source-path-right");
  const pathStatus = byId("source-path-status");
  const up = byId("source-up");
  const refresh = byId("refresh-source-playlists");
  const notice = byId("source-saved-notice");
  const copyHelp = byId("source-playlist-copy-help");
  const counts = byId("source-playlist-counts");
  const resolvedCount = byId("source-resolved-count");
  const status = byId("source-playlist-status");
  const resolvedStatus = byId("source-resolved-status");
  const feedback = byId("source-playlist-add-feedback");
  const preview = bindPreviewAction(byId("preview-source-playlist-song"), byId("source-playlist-preview-notice"));
  const table = document.createElement("table");
  table.className = "selectable-table";
  table.setAttribute("role", "grid");
  table.setAttribute("aria-label", "Saved playlist contents");
  table.setAttribute("aria-multiselectable", "true");
  const head = table.createTHead();
  const rootHead = head.insertRow();
  const rootTitle = cell(rootHead, "Playlist", { heading: true });
  rootTitle.scope = "col";
  rootTitle.colSpan = 3;
  rootTitle.setAttribute("aria-sort", "ascending");
  const songHead = head.insertRow();
  const headers = sortableHeadings(songHead, songColumns, (key) => {
    direction = field === key ? -direction : 1;
    field = key;
    rememberRows();
    renderRows();
  });
  const body = table.createTBody();
  const empty = document.createElement("p");
  empty.className = "muted";
  container.append(table, empty);

  let locations, catalog, playlists, destinationId;
  let trail, depth, field, direction, request, pathCheck;
  let focusedRow;
  let rows = new Map();
  let records = new Map();

  function rememberRows() {
    if (!request?.ready) return;
    request.location.scroll = container.scrollTop;
    request.location.focused = focusedRow?.selectionId;
  }

  function rowFocus(row, preventScroll = false) {
    if (focusedRow) focusedRow.tabIndex = -1;
    focusedRow = row;
    row.tabIndex = 0;
    row.focus({ preventScroll });
  }

  function selectedMembers() {
    const children = [];
    const tracks = [];
    const selection = request?.ready ? request.location.selection.selected : [];
    for (const key of selection) {
      const { type, id } = records.get(key);
      (type === "playlist" ? children : tracks).push(id);
    }
    return { children, tracks };
  }

  function updateCounts() {
    const { children, tracks } = selectedMembers();
    preview.update(!children.length && tracks.length === 1 ? catalog.get(tracks[0]) : null);
    counts.textContent = request?.ready
      ? `${sourceItemCount(rows.size, "item")} · ${sourceItemCount(children.length, "playlist")} and ${sourceItemCount(tracks.length, "song")} selected`
      : "";
    updateActions();
  }

  function paintSelection() {
    for (const [key, row] of rows) {
      const selected = String(request.location.selection.selected.has(key));
      if (row.getAttribute("aria-selected") !== selected) row.setAttribute("aria-selected", selected);
    }
    updateCounts();
  }

  function updateOverflow() {
    const limit = breadcrumbs.scrollWidth - breadcrumbs.clientWidth;
    const overflowing = breadcrumbs.clientWidth > 0 && limit > 0;
    breadcrumbs.parentElement.toggleAttribute("data-overflow", overflowing);
    scrollLeft.disabled = !overflowing || breadcrumbs.scrollLeft <= 0;
    scrollRight.disabled = !overflowing || breadcrumbs.scrollLeft >= limit - 1;
  }

  function revealCurrent() {
    const current = trailList.querySelector("[aria-current]");
    if (current && breadcrumbs.clientWidth) {
      const viewport = breadcrumbs.getBoundingClientRect();
      const item = current.getBoundingClientRect();
      const left = item.left - viewport.left;
      const right = item.right - viewport.right;
      const inset = 3;
      if (left < inset || item.width > viewport.width - 2 * inset) {
        breadcrumbs.scrollLeft += left - inset;
      } else if (right > -inset) {
        breadcrumbs.scrollLeft += right + inset;
      }
    }
    updateOverflow();
  }

  function drawPath(focus) {
    const fragment = document.createDocumentFragment();
    const focusedDepth = [...trailList.children].indexOf(document.activeElement?.parentElement);
    [null, ...trail].forEach((id, index) => {
      const item = document.createElement("li");
      if (index) {
        const separator = document.createElement("span");
        separator.className = "breadcrumb-separator";
        separator.setAttribute("aria-hidden", "true");
        separator.textContent = "/";
        item.append(separator);
      }
      const crumb = document.createElement(index === depth ? "span" : "a");
      crumb.textContent = id === null ? "Playlists" : playlists.get(id)?.playlist.name ?? `Playlist ${id}`;
      crumb.title = crumb.textContent;
      if (index === depth) {
        crumb.setAttribute("aria-current", "location");
        crumb.tabIndex = -1;
      } else {
        crumb.href = "#source-path";
        crumb.addEventListener("click", (event) => {
          event.preventDefault();
          visit(index);
        });
      }
      item.append(crumb);
      fragment.append(item);
    });
    trailList.replaceChildren(fragment);
    const focusIndex = focus ? depth : focusedDepth;
    if (focusIndex >= 0) {
      trailList.children[focusIndex]?.lastElementChild.focus({ preventScroll: true });
    }
    revealCurrent();
    up.disabled = depth === 0;
    notice.hidden = !depth || trail[depth - 1] !== destinationId;
    resolvedCount.hidden = copyHelp.hidden = !depth;
  }

  breadcrumbs.addEventListener("scroll", updateOverflow);
  scrollLeft.addEventListener("click", () => {
    breadcrumbs.scrollLeft -= Math.max(40, breadcrumbs.clientWidth * .75);
  });
  scrollRight.addEventListener("click", () => {
    breadcrumbs.scrollLeft += Math.max(40, breadcrumbs.clientWidth * .75);
  });
  const breadcrumbResize = new ResizeObserver(revealCurrent);
  breadcrumbResize.observe(breadcrumbs);
  breadcrumbResize.observe(trailList);

  function renderRows() {
    const { id, location, saved, ready } = request;
    const items = ready ? playlistSourceRows(playlists, catalog, saved, field, direction) : [];
    records = new Map(items.map((record) => [record.key, record]));
    rows = new Map();
    if (ready) location.selection.reconcile([...records.keys()]);
    const fragment = document.createDocumentFragment();
    for (const { key, id: memberId, type, name, corrupt } of items) {
      const row = document.createElement("tr");
      row.selectionId = key;
      row.dataset.sourceKey = key;
      row.dataset.sourceType = type;
      row.tabIndex = -1;
      row.setAttribute("aria-selected", String(location.selection.selected.has(key)));
      if (type === "playlist") {
        const title = cell(row, name ?? `Unavailable playlist (ID ${memberId})`, { heading: true });
        title.colSpan = 3;
        title.prepend(rowIcon(type));
        if (corrupt) {
          const warning = document.createElement("small");
          warning.className = "source-row-warning";
          warning.textContent = "Integrity error";
          title.append(warning);
        }
      } else {
        renderTrackCells(row, memberId, catalog.get(memberId));
        row.cells[1].prepend(rowIcon(type));
      }
      rows.set(key, row);
      fragment.append(row);
    }
    focusedRow = rows.get(location.focused) ?? fragment.firstElementChild;
    if (focusedRow) focusedRow.tabIndex = 0;
    body.replaceChildren(fragment);
    rootHead.hidden = id !== null;
    songHead.hidden = id === null;
    updateSortHeadings(headers, field, direction);
    table.hidden = !items.length;
    empty.hidden = !ready || Boolean(items.length);
    empty.textContent = id === null ? "No saved playlists." : "This playlist has no immediate items.";
    updateCounts();
    container.scrollTop = location.scroll;
  }

  function displayResolution() {
    const { id, resolvedIds, immediateError, resolutionError } = request;
    const error = immediateError ?? resolutionError;
    resolvedCount.textContent = id === null ? "" : resolvedIds && !error
      ? sourceItemCount(resolvedIds.length, "resolved song")
      : error ? "Resolved songs unavailable" : "Resolving saved songs…";
    showMessage(resolvedStatus, resolutionError && !immediateError
      ? `Could not resolve saved songs. ${resolutionError.message} Use Refresh Source to retry.` : "", "error");
    updateActions();
  }

  function navigate(nextDepth, { focus = false, reloadListing = false, savedState = null, warning = "" } = {}) {
    rememberRows();
    pathCheck = null;
    depth = nextDepth;
    const key = JSON.stringify(trail.slice(0, depth));
    if (!locations.has(key)) locations.set(key, { selection: new SongSelection(), scroll: 0 });
    const id = trail[depth - 1] ?? null;
    const reading = request = { id, location: locations.get(key), ready: false };
    drawPath(focus);
    showMessage(pathStatus, warning, "warning");
    showMessage(status, id === null ? "Loading saved playlists…" : "Loading saved playlist contents…");
    renderRows();
    displayResolution();
    const listing = id === null || reloadListing ? readPlaylists().catch((error) => {
      if (id === null) throw error;
      reading.listingError = error;
      return playlists;
    }) : Promise.resolve(playlists);
    const immediate = savedState ?? (id === null ? null : readSavedPlaylist(id));
    void Promise.all([listing, immediate]).then(([entries, saved]) => {
      if (reading !== request) return;
      playlists = entries;
      if (saved) {
        // The edit state supplies the current name even if the listing is older.
        playlists.set(id, { ...playlists.get(id), playlist: saved.playlist });
      }
      Object.assign(reading, { saved, ready: true });
      drawPath(false);
      showMessage(status, reading.listingError
        ? `Could not refresh playlist names. ${reading.listingError.message} Use Refresh Source to retry.` : "", "warning");
      renderRows();
      displayResolution();
    }).catch((error) => {
      if (reading !== request) return;
      reading.immediateError = error;
      showMessage(status, error.code === "playlist_not_found"
        ? "This saved playlist is no longer available. Go Up or use Refresh Source to retry."
        : `Could not load saved contents. ${error.message} Use Refresh Source to retry.`, "error");
      displayResolution();
    });
    if (id !== null) {
      void readCompositionResolution(`${playlistPath(id)}/resolved`).then((result) => {
        if (reading !== request) return;
        requireResponse(result.playlist?.playlist_id === id);
        reading.resolvedIds = [...new Set(result.tracks.map(({ track }) => track.track_id))];
        displayResolution();
      }).catch((error) => {
        if (reading !== request) return;
        reading.resolutionError = error;
        displayResolution();
      });
    }
  }

  async function visit(index) {
    if (index <= depth) {
      navigate(index, { focus: true });
      return;
    }
    const ticket = pathCheck = {};
    showMessage(pathStatus, "Checking the saved playlist path…");
    try {
      const result = await readRetainedPath(trail.slice(0, index), readSavedPlaylist, () => ticket === pathCheck);
      if (ticket !== pathCheck) return;
      const { states, invalid } = result;
      for (const { playlist } of states) {
        playlists.set(playlist.playlist_id, { ...playlists.get(playlist.playlist_id), playlist });
      }
      if (invalid) trail = trail.slice(0, states.length);
      const nextDepth = invalid ? Math.min(depth, states.length) : index;
      navigate(nextDepth, {
        focus: true,
        savedState: states[nextDepth - 1],
        warning: invalid ? `Saved playlist path changed. ${invalid}` : "",
      });
    } catch (error) {
      if (ticket !== pathCheck) return;
      pathCheck = null;
      showMessage(pathStatus, `Could not check the saved playlist path. ${error.message} Select the breadcrumb to retry.`, "error");
    }
  }

  function openRow(key, playlistsOnly = false) {
    const record = records.get(key);
    if (record?.type === "playlist") {
      if (record.id === trail[depth]) {
        void visit(depth + 1);
      } else {
        trail = [...trail.slice(0, depth), record.id];
        navigate(depth + 1, { focus: true });
      }
      return true;
    }
    if (!playlistsOnly && record?.type === "song") addOne(record.id);
    return false;
  }

  bindMultiSelection(table, body, {
    getSelection: () => request.location.selection,
    focusedId: () => focusedRow?.selectionId,
    focusRow: rowFocus,
    paintSelection,
    openRow,
    enterRow: (key) => openRow(key, true),
  });
  up.addEventListener("click", () => {
    if (depth) navigate(depth - 1, { focus: true });
  });
  refresh.addEventListener("click", () => navigate(depth, { reloadListing: true }));

  return {
    open(tracks, entries, id) {
      catalog = tracks;
      playlists = new Map(entries);
      destinationId = id;
      locations = new Map();
      trail = [];
      depth = 0;
      pathCheck = null;
      field = "artist";
      direction = 1;
      request = null;
      showMessage(feedback);
      preview.clearNotice();
    },
    show() { navigate(depth, { reloadListing: true }); },
    hide() {
      rememberRows();
      request = pathCheck = null;
    },
    close() { request = pathCheck = null; },
    hasSong(id) { return records.has(songKey(id)) && Boolean(request?.ready); },
    get selected() { return selectedMembers(); },
    get hasSelection() { return Boolean(request?.ready && request.location.selection.selected.size); },
    get insidePlaylist() { return Boolean(depth); },
    get resolvedIds() {
      return request?.ready ? request.resolvedIds ?? null : null;
    },
    focusFirst() {
      if (focusedRow) rowFocus(focusedRow, true);
      else trailList.querySelector("[aria-current]")?.focus();
    },
    showFeedback(message, tone, detail) { showMessage(feedback, message, tone, detail); },
    clearFeedback() { showMessage(feedback); },
  };
}
