import { compareNames } from "./presentation-order.js?v=57";
import { sortPlaylists } from "./admin-playlist-order.js?v=57";
import { DraftResolution, PlaylistDraft } from "./admin-draft.js?v=57";
import { installSourcePlaylists, sourceCycleMessage, sourceItemCount } from "./admin-source-playlists.js?v=57";
import { prepareSongSearch, songDirectories, sortSongs } from "./admin-song-query.js?v=57";
import { installMetadataFilters, readCodes } from "./admin-metadata.js?v=57";
import { installSongTable, trackCells } from "./admin-song-table.js?v=57";
import { showMessage } from "./admin-messages.js?v=57";
import {
  bindRowSelection, byId, cell, childId, compositionRequest, playlistPath, readCompositionResolution,
  readPlaylists, requireResponse, showAdminModal, validCatalogTrack, validateEditState,
} from "./admin-ui.js?v=57";

const format = new Intl.NumberFormat();

async function readCatalog() {
  const { tracks } = await compositionRequest("/catalog");
  requireResponse(Array.isArray(tracks) && tracks.every(validCatalogTrack));
  return new Map(tracks.map((track) => [track.track_id, track]));
}

function memberTable(id, columns, emptyText, renderCells, updateActions) {
  const container = byId(id);
  const table = document.createElement("table");
  table.className = "selectable-table";
  table.setAttribute("role", "grid");
  table.setAttribute("aria-labelledby", `${id}-heading`);
  const headings = table.createTHead().insertRow();
  for (const column of columns) {
    const header = cell(headings, column, { heading: true });
    header.scope = "col";
  }
  const body = table.createTBody();
  const empty = document.createElement("p");
  empty.className = "muted";
  empty.textContent = emptyText;
  let selection = null;
  let selectedRow = null;
  const byRow = new Map();

  bindRowSelection(body, (row) => {
    selectedRow?.setAttribute("aria-selected", "false");
    body.querySelector('[tabindex="0"]')?.setAttribute("tabindex", "-1");
    selection = byRow.get(row);
    selectedRow = row;
    row.setAttribute("aria-selected", "true");
    row.tabIndex = 0;
    row.focus();
    updateActions();
  });

  return {
    get selected() { return selection; },
    render(ids, records, reset = false) {
      const fragment = document.createDocumentFragment();
      const focusedId = byRow.get(document.activeElement);
      let focusedRow;
      byRow.clear();
      if (reset || !ids.includes(selection)) selection = null;
      selectedRow = null;
      for (const key of ids) {
        const row = document.createElement("tr");
        byRow.set(row, key);
        row.dataset.memberId = key;
        const selected = key === selection;
        row.tabIndex = selected || (selection === null && !fragment.firstChild) ? 0 : -1;
        row.setAttribute("aria-selected", String(selected));
        renderCells(row, key, records.get(key));
        fragment.append(row);
        if (key === focusedId) focusedRow = row;
        if (selected) selectedRow = row;
      }
      body.replaceChildren(fragment);
      if (container.firstChild !== (ids.length ? table : empty)) {
        container.replaceChildren(ids.length ? table : empty);
      }
      if (focusedId !== undefined) {
        (focusedRow ?? body.querySelector('[tabindex="0"]'))?.focus({ preventScroll: true });
      }
    },
    focusFirst() {
      const row = body.querySelector('[tabindex="0"]');
      row?.focus();
      return Boolean(row);
    },
  };
}

function describeError(error, playlists) {
  if (error.code === "playlist_reference_not_found" && childId(error.detail.playlist_id)) {
    const id = error.detail.playlist_id;
    return `${error.message} ${playlists.get(id)?.playlist.name ?? id}`;
  }
  if (error.code === "playlist_cycle" && Array.isArray(error.detail.cycle)) {
    const path = error.detail.cycle.map((id) => playlists.get(id)?.playlist.name ?? id).join(" → ");
    return `${error.message} ${path}`;
  }
  return error.message;
}

function summaryLine(container, text) {
  const line = document.createElement("p");
  line.textContent = text;
  container.append(line);
}

function orderedChildIds(ids, playlists) {
  return [...ids].sort((a, b) => compareNames(
    playlists.get(a)?.playlist.name, playlists.get(b)?.playlist.name, a, b,
  ));
}

function showSavedComposition(container, state, workflow) {
  container.replaceChildren();
  summaryLine(container, `Saved playlist: ${state.playlist.name}`);
  summaryLine(container, `Description: ${state.playlist.description || "—"}`);
  for (const [label, ids, describe] of [
    ["Direct playlists", orderedChildIds(state.direct_child_playlist_ids, workflow.playlists), (id) => workflow.playlists.get(id)?.playlist.name ?? id],
    ["Direct songs", sortSongs(state.direct_track_ids.map((id) =>
      workflow.catalog.get(id) ?? { track_id: id })).map(({ track_id }) => track_id), (id) => {
      const track = workflow.catalog.get(id);
      return track ? [track.artist, track.title || track.relative_path].filter(Boolean).join(" — ") : `Track ID ${id}`;
    }],
  ]) {
    summaryLine(container, `${label}: ${ids.length}`);
    if (!ids.length) continue;
    const list = document.createElement("ul");
    for (const id of ids) {
      const item = document.createElement("li");
      item.textContent = describe(id);
      list.append(item);
    }
    container.append(list);
  }
}

const nameErrors = new Set(["invalid_playlist_name", "duplicate_playlist_name"]);

export function installPlaylistEditor(onReturn, resolvedViewer) {
  const view = byId("playlist-editor");
  const management = byId("playlist-management");
  const heading = byId("editor-heading");
  const workspace = byId("editor-workspace");
  const status = byId("editor-status");
  const counts = byId("draft-counts");
  const viewResolved = byId("view-draft-resolved");
  const resolutionStatus = byId("resolution-status");
  const retryResolution = byId("retry-resolution");
  const retry = byId("retry-editor");
  const inspect = byId("inspect-save");
  const name = byId("playlist-name");
  const description = byId("playlist-description");
  const save = byId("save-playlist");
  const saveAs = byId("save-as-playlist");
  const cancel = byId("cancel-editor");
  const add = byId("add-selected-songs");
  const addAll = byId("add-all-matching");
  const addItems = byId("add-selected-playlist-items");
  const copySongs = byId("add-resolved-songs");
  const modeSongs = byId("mode-songs");
  const modePlaylists = byId("mode-playlists");
  const songsView = byId("source-songs-view");
  const playlistsView = byId("source-playlists-view");
  const songsScroll = byId("source-songs");
  const removeSelected = byId("remove-selected-songs");
  const removeAll = byId("remove-all-matching");
  const removeChild = byId("remove-playlist-member");
  const undo = byId("undo-membership");
  const redo = byId("redo-membership");
  const leaveDialog = byId("leave-editor-dialog");
  const asDialog = byId("save-as-dialog");
  const asName = byId("save-as-name");
  const asStatus = byId("save-as-status");
  const asSubmit = byId("submit-save-as");
  const asCancel = byId("cancel-save-as");
  const overwriteDialog = byId("overwrite-dialog");
  const overwriteSubmit = byId("confirm-overwrite");
  const inspection = byId("inspect-save-dialog");

  let current = null;
  let overwrite = null;
  let playlistMode = false;
  let songScrollTop = 0;
  let catalogStale = false;
  let writesAllowed = true;

  const metadata = installMetadataFilters("source", () => {
    source.clearFeedback();
    source.render();
  });
  const source = installSongTable("source", trackCells, updateActions, (id) => addSongs([id]), { metadata });
  const sourcePlaylists = installSourcePlaylists(trackCells, updateActions, (id) => {
    if (sourcePlaylists.hasSong(id)) void addPlaylistItems({ tracks: [id], children: [] });
  });
  const songs = installSongTable("destination", trackCells, updateActions);
  const children = memberTable("direct-playlists", ["Playlist", "Description"], "No included playlists.",
    (row, id, entry) => {
      cell(row, entry?.playlist.name ?? `Unavailable playlist (ID ${id})`, { heading: true });
      cell(row, entry?.playlist.description || "—");
    }, updateActions);

  function beforeUnload(event) {
    event.preventDefault();
    event.returnValue = true;
  }

  function updateActions() {
    const draft = current?.draft;
    const pending = current?.pending || current?.validating;
    const blocked = !draft || pending || current?.uncertain?.needsCheck;
    viewResolved.disabled = !draft || Boolean(pending);
    save.disabled = !writesAllowed || blocked || current?.deleted;
    saveAs.disabled = !writesAllowed || blocked || !draft?.id;
    cancel.disabled = name.readOnly = description.readOnly = Boolean(pending);
    save.textContent = current?.pending && !asDialog.open ? "Saving…" : "Save";
    asName.readOnly = asCancel.disabled = Boolean(pending);
    overwriteSubmit.disabled = !writesAllowed;
    asSubmit.disabled = !writesAllowed || Boolean(pending);
    inspect.hidden = !current?.uncertain;
    inspect.disabled = Boolean(pending);
    add.disabled = !draft || pending || ![...source.selected].some((id) => !draft.hasTrack(id));
    addAll.disabled = !draft || pending || !source.matching.length;
    addItems.disabled = !draft || pending || !sourcePlaylists.hasSelection;
    copySongs.hidden = !sourcePlaylists.insidePlaylist;
    copySongs.disabled = !draft || pending || !sourcePlaylists.resolvedIds?.length;
    removeSelected.disabled = !draft || pending || !songs.selected.size;
    removeAll.disabled = !draft || pending || !songs.matching.length;
    removeChild.disabled = !draft || pending || children.selected === null;
    undo.textContent = `Undo (${draft?.undoCount ?? 0})`;
    redo.textContent = `Redo (${draft?.redoCount ?? 0})`;
    undo.disabled = !draft?.undoCount || Boolean(pending);
    redo.disabled = !draft?.redoCount || Boolean(pending);
    if (draft?.dirty || pending || current?.uncertain) {
      window.addEventListener("beforeunload", beforeUnload);
    } else {
      window.removeEventListener("beforeunload", beforeUnload);
    }
  }

  function finish(result = null) {
    const workflow = current;
    current = overwrite = null;
    workflow.resolution.invalidate();
    sourcePlaylists.close();
    updateActions();
    view.hidden = true;
    management.hidden = false;
    onReturn({ result, id: workflow.id, refreshListing: Boolean(result || workflow.id || workflow.uncertain) });
  }

  function leave() {
    if (!current || current.pending || current.validating) return;
    if (current.draft?.dirty) {
      showAdminModal(leaveDialog);
    } else {
      finish();
    }
  }

  function drawResolution(workflow) {
    const { draft, resolution } = workflow;
    const resolved = resolution.status === "ready" ? resolution.result.resolved_track_count
      : resolution.status === "pending" ? "Calculating…" : "Unavailable";
    counts.textContent = `Direct songs: ${draft.trackCount} · Included playlists: ${draft.childCount} · Resolved songs: ${resolved}`;
    retryResolution.hidden = !resolution.error;
    showMessage(resolutionStatus, resolution.error
      ? `Could not resolve the draft. ${describeError(resolution.error, workflow.playlists)}` : "", "error");
  }

  function resolveMembers(workflow, members) {
    const json = { playlist_id: workflow.deleted ? null : workflow.id, ...members };
    return readCompositionResolution("/playlists/resolve-draft", { method: "POST", json });
  }

  function resolve(workflow, validated) {
    return workflow.resolution.read(() => validated ?? resolveMembers(workflow, workflow.draft.members()), () => {
      drawResolution(workflow);
      source.render();
      songs.render();
    });
  }

  function setSourceMode(showPlaylists) {
    if (playlistMode === showPlaylists) return;
    if (showPlaylists) songScrollTop = songsScroll.scrollTop;
    else sourcePlaylists.hide();
    playlistMode = showPlaylists;
    songsView.hidden = showPlaylists;
    playlistsView.hidden = !showPlaylists;
    modeSongs.setAttribute("aria-pressed", String(!showPlaylists));
    modePlaylists.setAttribute("aria-pressed", String(showPlaylists));
    if (showPlaylists) sourcePlaylists.show();
    else {
      source.render();
      songsScroll.scrollTop = songScrollTop;
    }
  }

  function focusSource() {
    (playlistMode ? sourcePlaylists : source).focusFirst();
  }

  function renderChildren(childIds, playlists, reset = false) {
    children.render(orderedChildIds(childIds, playlists), playlists, reset);
  }

  function renderDestination(workflow) {
    const { direct_track_ids: tracks, direct_child_playlist_ids: childIds } = workflow.draft.members();
    songs.setDirectTracks(tracks);
    renderChildren(childIds, workflow.playlists);
  }

  async function load(workflow) {
    retry.hidden = true;
    showMessage(status, "Loading playlist editor…");
    try {
      const [saved, catalog, playlists, codes] = await Promise.all([
        workflow.id ? compositionRequest(playlistPath(workflow.id)).then((state) => validateEditState(state, workflow.id)) : null,
        readCatalog(),
        readPlaylists(),
        readCodes(),
      ]);
      if (current !== workflow) return;
      const draft = new PlaylistDraft(saved);
      Object.assign(workflow, { draft, catalog, playlists });
      name.value = draft.name;
      description.value = draft.description ?? "";
      workflow.originalDescriptionField = description.value;
      name.removeAttribute("aria-invalid");
      heading.textContent = workflow.id ? `Edit Playlist — ${draft.name}` : "New Playlist";
      sourcePlaylists.open(catalog, playlists, workflow.id);
      if (playlistMode) {
        playlistMode = false;
        songsView.hidden = false;
        playlistsView.hidden = true;
        modeSongs.setAttribute("aria-pressed", "true");
        modePlaylists.setAttribute("aria-pressed", "false");
      }
      const searchText = prepareSongSearch(catalog.values());
      const directories = songDirectories(catalog.values());
      const { direct_track_ids: tracks, direct_child_playlist_ids: childIds } = draft.members();
      metadata.open(catalog.values(), codes);
      source.open(catalog, searchText, directories, draft, workflow.resolution);
      songs.open(catalog, searchText, directories, draft, workflow.resolution, tracks);
      renderChildren(childIds, playlists, true);
      showMessage(status);
      workspace.hidden = false;
      // The browser can retain scroll offsets while the workspace is hidden.
      songScrollTop = 0;
      for (const scroller of [songsScroll, byId("direct-playlists"), byId("direct-songs")]) {
        scroller.scrollTop = 0;
      }
      updateActions();
      name.focus();
      void resolve(workflow);
    } catch (error) {
      if (current !== workflow) return;
      showMessage(status, `Could not load the playlist editor. ${error.message}`, "error");
      retry.hidden = false;
      retry.focus();
    }
  }

  function open(id) {
    if (current) return;
    current = { id, resolution: new DraftResolution() };
    catalogStale = false;
    management.hidden = true;
    workspace.hidden = true;
    view.hidden = false;
    heading.textContent = id ? "Edit Playlist" : "New Playlist";
    updateActions();
    heading.focus();
    void load(current);
  }

  function canEditMembership() {
    return current?.draft && !current.pending && !current.validating && !document.querySelector("dialog[open]");
  }

  function changeMembership(changes, focus, validated) {
    if (!canEditMembership()) return false;
    const workflow = current;
    if (!workflow.draft.changeMembership(changes)) return false;
    renderDestination(workflow);
    void resolve(workflow, validated);
    if (focus) focus();
    return true;
  }

  function addSongs(ids) {
    if (playlistMode || !canEditMembership() || !ids.length || !ids.every((id) => source.contains(id))) return;
    const additions = ids.filter((id) => !current.draft.hasTrack(id));
    const focused = document.activeElement;
    if (additions.length) changeMembership({ addTracks: additions });
    source.showFeedback(`${format.format(additions.length)} added · ${format.format(ids.length - additions.length)} already directly included.`,
      additions.length ? "success" : "info");
    if (focused === add || focused === addAll) source.focusFirst();
  }

  async function addPlaylistItems({ children, tracks }, { copy = false } = {}) {
    if (!playlistMode || !canEditMembership() || !(children.length || tracks.length)) return;
    const workflow = current;
    const { draft } = workflow;
    const existing = children.length ? draft.members() : null;
    const existingChildren = new Set(existing?.direct_child_playlist_ids);
    const addChildren = [...new Set(children)].filter((id) => !existingChildren.has(id));
    const addTracks = [...new Set(tracks)].filter((id) => !draft.hasTrack(id));
    const trigger = document.activeElement;
    const focusAfterAddition = () => {
      if (playlistMode && (trigger === addItems || trigger === copySongs)
          && (document.activeElement === trigger || document.activeElement === document.body)) focusSource();
    };
    let validated;
    if (addChildren.length || (addTracks.length && children.length)
        || (!copy && addTracks.some((id) => !workflow.catalog.has(id)))) {
      workflow.validating = true;
      updateActions();
      sourcePlaylists.showFeedback("Validating selected items…");
      try {
        const previous = existing ?? draft.members();
        validated = await resolveMembers(workflow, {
          direct_child_playlist_ids: [...previous.direct_child_playlist_ids, ...addChildren],
          direct_track_ids: [...previous.direct_track_ids, ...addTracks],
        });
      } catch (error) {
        if (current === workflow) {
          const cycle = sourceCycleMessage(error, draft.id, children.length, workflow.playlists);
          sourcePlaylists.showFeedback(
            cycle?.message ?? `Could not add selected items. ${describeError(error, workflow.playlists)}`,
            "error", cycle?.detail,
          );
        }
        return;
      } finally {
        workflow.validating = false;
        if (current === workflow) {
          updateActions();
          if (!validated) focusAfterAddition();
        }
      }
      if (current !== workflow || !canEditMembership()) return;
    }
    const changed = Boolean(addChildren.length || addTracks.length)
      && changeMembership({ addChildren, addTracks }, null, validated);
    const added = `${sourceItemCount(addChildren.length, "playlist")} and ${sourceItemCount(addTracks.length, "song")} added`;
    const skipped = `${sourceItemCount(children.length - addChildren.length, "playlist")} and ${sourceItemCount(tracks.length - addTracks.length, "song")} already directly included`;
    sourcePlaylists.showFeedback(copy
      ? `${sourceItemCount(addTracks.length, "song")} copied · ${tracks.length - addTracks.length} already directly included.`
      : `${added} · ${skipped}.`, changed ? "success" : "info");
    focusAfterAddition();
  }

  function clearSourceFeedback() {
    source.clearFeedback();
    sourcePlaylists.clearFeedback();
  }

  function removeTracks(ids) {
    if (!ids.length || !ids.every((id) => songs.contains(id))) return;
    if (changeMembership({ removeTracks: ids }, songs.focusFirst)) {
      clearSourceFeedback();
      songs.showFeedback(`${sourceItemCount(ids.length, "direct song")} removed.`, "success");
    }
  }

  function removePlaylist() {
    if (children.selected !== null && changeMembership({ removeChildren: [children.selected] }, () => {
      if (!children.focusFirst()) focusSource();
    })) {
      clearSourceFeedback();
      songs.clearFeedback();
    }
  }

  function navigateHistory(direction) {
    if (!canEditMembership()) return;
    const workflow = current;
    const focused = document.activeElement;
    const changed = direction === "undo" ? workflow.draft.undoMembership() : workflow.draft.redoMembership();
    if (!changed) return;
    clearSourceFeedback();
    songs.clearFeedback();
    renderDestination(workflow);
    void resolve(workflow);
    if (focused === undo && undo.disabled) redo.focus();
    else if (focused === redo && redo.disabled) undo.focus();
    else if (document.activeElement === document.body) focusSource();
  }

  function offerOverwrite(workflow, saved, json, repeated) {
    overwrite = { json, fingerprint: saved.fingerprint };
    byId("overwrite-title").textContent = repeated ? "Playlist Modified Again" : "Playlist Modified";
    showMessage(byId("overwrite-warning"), repeated
      ? "This playlist was modified again while you were reviewing the previous overwrite warning."
      : "The saved playlist was modified after you began editing.", "warning");
    showSavedComposition(byId("overwrite-current"), saved, workflow);
    showAdminModal(overwriteDialog);
  }

  function destinationDeleted(workflow) {
    workflow.deleted = true;
    showMessage(status, "The original playlist no longer exists. Use Save As to keep this working composition.", "warning");
    void resolve(workflow);
  }

  async function persist({ copy = false, confirmed = null } = {}) {
    const workflow = current;
    if (!writesAllowed || !workflow?.draft || workflow.pending || workflow.validating || workflow.uncertain?.needsCheck) return;
    const { draft } = workflow;
    const id = copy ? null : draft.id;
    if (id && workflow.deleted) return;
    const json = confirmed?.json ?? draft.composition(copy ? asName.value : draft.name);
    const target = copy ? asStatus : status;
    const input = copy ? asName : name;
    workflow.pending = true;
    workflow.uncertain = null;
    input.removeAttribute("aria-invalid");
    showMessage(target, "Saving playlist…");
    updateActions();
    try {
      const result = validateEditState(await compositionRequest(id ? playlistPath(id) : "/playlists", {
        method: id ? "PUT" : "POST",
        json: id ? { ...json, expected_fingerprint: confirmed?.fingerprint ?? draft.expectedFingerprint } : json,
      }), id);
      if (current !== workflow) return;
      if (copy) asDialog.close();
      finish(result);
    } catch (error) {
      if (current !== workflow) return;
      if (id && error.code === "playlist_edit_conflict") {
        try {
          const saved = validateEditState(error.detail.current_edit_state, id);
          showMessage(status);
          offerOverwrite(workflow, saved, json, Boolean(confirmed));
        } catch (responseError) {
          showMessage(status, `${responseError.message} Save was rejected. Try again to retrieve the current state.`, "error");
        }
      } else if (id && error.code === "playlist_save_destination_not_found") {
        destinationDeleted(workflow);
      } else if (error.kind !== "http" || error.status >= 500) {
        workflow.uncertain = { id, needsCheck: true };
        if (copy) asDialog.close();
        showMessage(status, `Save could not be confirmed. ${error.message} Check saved state before submitting again.`, "warning");
      } else {
        showMessage(target, describeError(error, workflow.playlists), "error");
        if (nameErrors.has(error.code)) input.setAttribute("aria-invalid", "true");
      }
    } finally {
      workflow.pending = false;
      if (current === workflow) {
        updateActions();
        if (input.hasAttribute("aria-invalid")) input.focus();
        else if (workflow.uncertain) inspect.focus();
        else if (asDialog.open) asSubmit.focus();
        else if (workflow.deleted) saveAs.focus();
        else if (!overwriteDialog.open) save.focus();
      }
    }
  }

  async function inspectSavedState() {
    const workflow = current;
    const uncertain = workflow.uncertain;
    const result = byId("inspect-save-result");
    const notice = byId("inspect-save-status");
    result.replaceChildren();
    showMessage(notice, "Loading current saved state…");
    showAdminModal(inspection);
    // Closing the dialog invalidates this read, including on an immediate reopen.
    const check = uncertain.check = {};
    const active = () => current === workflow && inspection.open && uncertain.check === check;
    try {
      if (uncertain.id) {
        const state = validateEditState(await compositionRequest(playlistPath(uncertain.id)), uncertain.id);
        if (!active()) return;
        showSavedComposition(result, state, workflow);
      } else {
        const saved = await readPlaylists();
        if (!active()) return;
        summaryLine(result, saved.size ? "Currently saved playlists" : "No playlists are currently saved.");
        if (saved.size) {
          const list = document.createElement("ul");
          for (const { playlist, direct_track_count, direct_child_playlist_count } of sortPlaylists(saved.values())) {
            const item = document.createElement("li");
            item.textContent = `${playlist.name} · ${direct_track_count} direct songs · ${direct_child_playlist_count} direct playlists · ID ${playlist.playlist_id}`;
            list.append(item);
          }
          result.append(list);
        }
      }
      uncertain.needsCheck = false;
      showMessage(notice, "This is the current saved state. The outcome of the earlier request remains unconfirmed.", "warning");
      showMessage(status, "The earlier Save remains unconfirmed. The draft is unchanged.", "warning");
    } catch (error) {
      if (!active()) return;
      if (uncertain.id && error.code === "playlist_not_found") {
        uncertain.needsCheck = false;
        destinationDeleted(workflow);
        showMessage(notice, "The original playlist no longer exists.", "warning");
      } else {
        showMessage(notice, `Could not check saved state. ${error.message} Close this dialog and try again.`, "error");
      }
    } finally {
      if (active()) updateActions();
    }
  }

  name.addEventListener("input", () => {
    current.draft.name = name.value;
    name.removeAttribute("aria-invalid");
    updateActions();
  });
  description.addEventListener("input", () => {
    const draft = current.draft;
    draft.description = description.value === current.originalDescriptionField
      ? draft.original.description : description.value || null;
    updateActions();
  });
  byId("stay-in-editor").addEventListener("click", () => leaveDialog.close());
  byId("discard-draft").addEventListener("click", () => {
    leaveDialog.close();
    finish();
  });
  byId("playlists-tab").addEventListener("click", (event) => {
    if (!current || view.closest("[hidden]") || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    leave();
  });
  cancel.addEventListener("click", leave);
  retry.addEventListener("click", () => void load(current));
  viewResolved.addEventListener("click", () => {
    if (!canEditMembership()) return;
    const workflow = current;
    const members = workflow.draft.members();
    resolvedViewer.open(viewResolved, workflow.draft.name.trim() || "Unnamed Playlist",
      () => resolveMembers(workflow, members));
  });
  retryResolution.addEventListener("click", () => {
    counts.tabIndex = -1;
    counts.focus();
    void resolve(current);
  });
  add.addEventListener("click", () => addSongs([...source.selected]));
  addAll.addEventListener("click", () => addSongs(source.matching));
  modeSongs.addEventListener("click", () => setSourceMode(false));
  modePlaylists.addEventListener("click", () => setSourceMode(true));
  addItems.addEventListener("click", () => void addPlaylistItems(sourcePlaylists.selected));
  copySongs.addEventListener("click", () => {
    const tracks = sourcePlaylists.resolvedIds;
    if (tracks) void addPlaylistItems({ tracks, children: [] }, { copy: true });
  });
  removeSelected.addEventListener("click", () => removeTracks([...songs.selected]));
  removeAll.addEventListener("click", () => removeTracks(songs.matching));
  removeChild.addEventListener("click", removePlaylist);
  undo.addEventListener("click", () => navigateHistory("undo"));
  redo.addEventListener("click", () => navigateHistory("redo"));
  document.addEventListener("keydown", (event) => {
    if (!current || view.closest("[hidden]") || event.defaultPrevented || !event.ctrlKey || event.altKey || event.metaKey) return;
    const key = event.key.toLowerCase();
    if (key !== "z" && (key !== "y" || event.shiftKey)) return;
    const target = event.target;
    if (target instanceof Element
        && (target.isContentEditable || target.closest("input, textarea, select, [role='textbox']"))) return;
    if (!canEditMembership()) return;
    event.preventDefault();
    navigateHistory(key === "z" && !event.shiftKey ? "undo" : "redo");
  });
  save.addEventListener("click", () => void persist());
  saveAs.addEventListener("click", () => {
    asName.value = "";
    asName.removeAttribute("aria-invalid");
    showMessage(asStatus);
    showAdminModal(asDialog);
  });
  byId("save-as-form").addEventListener("submit", (event) => {
    event.preventDefault();
    if (asDialog.open) void persist({ copy: true });
  });
  asCancel.addEventListener("click", () => asDialog.close());
  asDialog.addEventListener("cancel", (event) => {
    if (current.pending) event.preventDefault();
  });
  function cancelOverwrite() {
    overwrite = null;
    overwriteDialog.close();
    save.focus();
  }
  byId("cancel-overwrite").addEventListener("click", cancelOverwrite);
  overwriteDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    cancelOverwrite();
  });
  overwriteSubmit.addEventListener("click", () => {
    const confirmed = overwrite;
    overwrite = null;
    overwriteDialog.close();
    if (confirmed) void persist({ confirmed });
  });
  inspect.addEventListener("click", () => void inspectSavedState());
  byId("close-save-inspection").addEventListener("click", () => inspection.close());

  return {
    open,
    setWritesAllowed(allowed) {
      writesAllowed = allowed;
      updateActions();
    },
    reset() {
      if (!current) return;
      for (const dialog of [leaveDialog, asDialog, overwriteDialog, inspection]) {
        if (dialog.open) dialog.close();
      }
      catalogStale = false;
      finish();
    },
    get hasUnsavedChanges() {
      return Boolean(current?.draft?.dirty || current?.pending || current?.validating || current?.uncertain);
    },
    invalidateCatalog() {
      if (!current) return;
      catalogStale = true;
      current.resolution.invalidate();
      sourcePlaylists.close();
      // Discard results from any catalog request started before the mutation.
      current = { ...current };
    },
    enter() {
      if (!catalogStale || !current) return false;
      const { id } = current;
      current = null;
      open(id);
      return true;
    },
  };
}
