import { comparePlaylistNames } from "./presentation-order.js?v=49";
import { adminRequest } from "./admin-api.js?v=49";
import { installCatalogProblems } from "./admin-catalog-problems.js?v=49";
import { installCatalog, installDetails } from "./admin-catalog.js?v=49";
import { installGameHistory } from "./admin-history.js?v=49";
import { installPlaybackScoring } from "./admin-playback-scoring.js?v=49";
import { installMaintenance } from "./admin-maintenance.js?v=49";
import { installMutations } from "./admin-mutations.js?v=49";
import { installPortablePlaylists } from "./admin-portable-playlists.js?v=49";
import { sortPlaylists } from "./admin-playlist-order.js?v=49";
import { SongSelection } from "./admin-song-query.js?v=49";
import { showMessage } from "./admin-messages.js?v=49";

import { installResolvedViewer } from "./admin-resolved.js?v=49";
import { installPlaylistEditor } from "./admin-editor.js?v=49";
import {
  bindMultiSelection, byId, cell, count, playlistPath, readCompositionResolution, readPlaylists, requireResponse,
  showAdminModal, sortableHeadings, updateSortHeadings, validPlaylist,
} from "./admin-ui.js?v=49";

const listing = byId("listing");
const playlistCount = byId("playlist-count");
const countFormat = new Intl.NumberFormat();
const rows = byId("playlist-rows");
const listingStatus = byId("listing-status");
const feedback = byId("feedback");
const refresh = byId("refresh");
const newPlaylist = byId("new-playlist");
const editPlaylist = byId("edit-playlist");
const viewResolved = byId("view-saved-resolved");
const deletePlaylist = byId("delete-playlist");

let playlists = new Map();
const selection = new SongSelection();
const selectedId = () => selection.selected.size === 1 ? selection.selected.values().next().value : null;
let portable;
let listingReady = false;
let listingRequest = 0;
let listingDirty = false;
let playlistWritesAllowed = true;
let sortField = "name";
let sortDirection = 1;
const headers = sortableHeadings(byId("playlist-sort-headings"), [
  ["name", "Playlist"],
  ["description", "Description"],
  ["direct_track_count", "Direct songs", true],
  ["direct_child_playlist_count", "Direct child playlists", true],
  ["resolved_track_count", "Unique resolved songs", true],
], (key) => {
  sortDirection = sortField === key ? -sortDirection : 1;
  sortField = key;
  renderListing();
});

function updateActions() {
  editPlaylist.disabled = !listingReady || !playlists.has(selectedId());
  viewResolved.disabled = editPlaylist.disabled;
  newPlaylist.disabled = !playlistWritesAllowed;
  deletePlaylist.disabled = !playlistWritesAllowed || !listingReady || playlists.get(selectedId())?.integrity_status !== "ok";
  portable?.updateActions();
}

function renderListing(savedId = null) {
  const ordered = sortPlaylists(playlists.values(), sortField, sortDirection);
  selection.reconcile(ordered.map(({ playlist }) => playlist.playlist_id));
  if (savedId) selection.select(savedId);
  updateSortHeadings(headers, sortField, sortDirection);
  const focusedId = document.activeElement.closest("#playlist-rows > tr")?.dataset.playlistId;
  const tabStopId = playlists.has(focusedId) ? focusedId : selectedId() ?? selection.ids[0];
  const fragment = document.createDocumentFragment();
  let restoreFocus;
  for (const entry of ordered) {
    const { playlist, integrity_status: integrity } = entry;
    const row = document.createElement("tr");
    row.dataset.playlistId = row.selectionId = playlist.playlist_id;
    row.tabIndex = playlist.playlist_id === tabStopId ? 0 : -1;
    row.setAttribute("aria-selected", String(selection.selected.has(playlist.playlist_id)));
    const title = cell(row, "", { heading: true });
    const name = document.createElement("span");
    name.className = "playlist-name";
    name.textContent = playlist.name;
    title.append(name);
    if (integrity !== "ok") {
      const warning = document.createElement("span");
      warning.className = "admin-message integrity";
      showMessage(warning, "Integrity error", "error");
      title.append(warning);
    }
    cell(row, playlist.description || "—");
    cell(row, entry.direct_track_count, { numeric: true });
    cell(row, entry.direct_child_playlist_count, { numeric: true });
    cell(row, entry.resolved_track_count ?? "Unavailable", { numeric: true });
    fragment.append(row);
    if (playlist.playlist_id === focusedId) restoreFocus = row;
  }
  rows.replaceChildren(fragment);
  listing.hidden = playlists.size === 0;
  playlistCount.textContent = ` (${countFormat.format(playlists.size)})`;
  if (restoreFocus) restoreFocus.focus({ preventScroll: true });
  else if (focusedId) refresh.focus();
}

bindMultiSelection(rows.closest("table"), rows, {
  getSelection: () => selection,
  focusedId: () => document.activeElement.dataset.playlistId,
  focusRow(row, preventScroll) {
    const tabStop = rows.querySelector('[tabindex="0"]');
    if (tabStop) tabStop.tabIndex = -1;
    row.tabIndex = 0;
    row.focus({ preventScroll });
  },
  paintSelection() {
    for (const row of rows.children) {
      row.setAttribute("aria-selected", String(selection.selected.has(row.selectionId)));
    }
    updateActions();
  },
  openRow(id) {
    if (id === selectedId()) editSelection();
  },
});

async function refreshPlaylists(savedId = null) {
  const request = ++listingRequest;
  listingDirty = false;
  listingReady = false;
  updateActions();
  showMessage(listingStatus, playlists.size ? "Refreshing playlists…" : "Loading playlists…");
  try {
    const result = await readPlaylists();
    if (request !== listingRequest) return;
    playlists = result;
    listingReady = true;
    renderListing(savedId);
    showMessage(listingStatus, playlists.size ? "" : "No playlists yet.");
  } catch (error) {
    if (request !== listingRequest) return;
    const retained = playlistCount.textContent ? " Showing the last loaded listing." : "";
    showMessage(listingStatus, `Could not load playlists. ${error.message}${retained} Use Refresh to retry.`, "error");
  } finally {
    if (request === listingRequest) updateActions();
  }
}

refresh.addEventListener("click", () => {
  showMessage(feedback);
  void refreshPlaylists();
});

const portableControls = byId("portable-controls");
const portableHome = portableControls.parentElement;
function showEditorPlaylist(id) {
  byId("playlist-editor").append(portableControls);
  portableControls.setAttribute("popover", "auto");
  editor.open(id);
}

const resolvedViewer = installResolvedViewer();
const editor = installPlaylistEditor(({ result, id, refreshListing }) => {
  portableControls.removeAttribute("popover");
  portableHome.insertBefore(portableControls, refresh);
  if (result) {
    showMessage(feedback, `Saved “${result.playlist.name}”.`, "success");
  }
  if (refreshListing || listingDirty) void refreshPlaylists(result?.playlist.playlist_id);
  const returnedRow = Array.from(rows.children).find((row) => row.dataset.playlistId === id);
  (result ? refresh : returnedRow ?? newPlaylist).focus();
}, resolvedViewer);

viewResolved.addEventListener("click", () => {
  if (viewResolved.disabled) return;
  const id = selectedId();
  resolvedViewer.open(viewResolved, playlists.get(id).playlist.name,
    () => readCompositionResolution(`${playlistPath(id)}/resolved`), { saved: true });
});

newPlaylist.addEventListener("click", () => {
  showMessage(feedback);
  showEditorPlaylist(null);
});
function editSelection() {
  if (editPlaylist.disabled) return;
  showMessage(feedback);
  showEditorPlaylist(selectedId());
}
editPlaylist.addEventListener("click", editSelection);
const deleteDialog = byId("delete-dialog");
const cancelDelete = byId("cancel-delete");
const confirmDelete = byId("confirm-delete");
const deleteStatus = byId("delete-status");
const impactPanel = byId("delete-impact");
const missingDestination = "playlist_deletion_destination_not_found";

let deletion = null;

function showImpact(workflow, impact) {
  requireResponse(validPlaylist(impact) && impact.playlist_id === workflow.id
    && count(impact.resolved_track_count)
    && typeof impact.fingerprint === "string" && impact.fingerprint.length > 0
    && Array.isArray(impact.affected_playlists) && impact.affected_playlists.every((ancestor) =>
      validPlaylist(ancestor) && typeof ancestor.directly_references_target === "boolean"
      && count(ancestor.before_track_count) && count(ancestor.after_track_count)
      && count(ancestor.lost_track_count)
    ));
  const body = byId("affected-rows");
  const fragment = document.createDocumentFragment();
  for (const ancestor of [...impact.affected_playlists].sort(comparePlaylistNames)) {
    const row = document.createElement("tr");
    cell(row, ancestor.name, { heading: true });
    cell(row, ancestor.directly_references_target ? "Direct" : "Indirect");
    cell(row, ancestor.before_track_count, { numeric: true });
    cell(row, ancestor.after_track_count, { numeric: true });
    cell(row, ancestor.lost_track_count, { numeric: true });
    fragment.append(row);
  }
  body.replaceChildren(fragment);
  const songs = impact.resolved_track_count === 1 ? "song" : "songs";
  byId("delete-target").textContent =
    `You are about to delete “${impact.name},” which contains ${impact.resolved_track_count} ${songs}.`;
  const affected = impact.affected_playlists.length;
  byId("affected-summary").textContent = affected
    ? "The playlists listed below include this playlist, either directly or through other included playlists. " +
      "Deleting it will affect their song counts as shown."
    : "No other playlists include this playlist, directly or indirectly.";
  byId("affected-table").hidden = !affected;
  impactPanel.hidden = false;
  workflow.impact = impact;
}

function closeDeletion() {
  deletion = null;
  deleteDialog.close();
}

function finishDeletion(message, tone) {
  closeDeletion();
  showMessage(feedback, message, tone);
  void refreshPlaylists();
  refresh.focus();
}

deletePlaylist.addEventListener("click", async () => {
  if (deletePlaylist.disabled || deletion) return;
  const workflow = { id: selectedId(), impact: null, pending: false, changes: 0 };
  deletion = workflow;
  showMessage(feedback);
  impactPanel.hidden = true;
  confirmDelete.disabled = true;
  showMessage(deleteStatus, "Loading deletion impact…");
  showAdminModal(deleteDialog);
  byId("delete-body").scrollTop = 0;
  try {
    const impact = await adminRequest(`${playlistPath(workflow.id)}/deletion-impact`);
    if (deletion !== workflow) return;
    showImpact(workflow, impact);
    showMessage(deleteStatus);
    confirmDelete.disabled = !playlistWritesAllowed;
  } catch (error) {
    if (deletion !== workflow) return;
    if (error.code === missingDestination) {
      finishDeletion("This playlist no longer exists.", "warning");
      return;
    }
    showMessage(deleteStatus, `Could not preview deletion. ${error.message} Cancel and try again.`, "error");
  }
});

cancelDelete.addEventListener("click", () => {
  if (deletion && !deletion.pending) closeDeletion();
});
deleteDialog.addEventListener("cancel", (event) => {
  event.preventDefault();
  if (deletion && !deletion.pending) closeDeletion();
});

confirmDelete.addEventListener("click", async () => {
  const workflow = deletion;
  if (!playlistWritesAllowed || !workflow?.impact || workflow.pending) return;
  const confirmed = workflow.impact;
  workflow.impact = null;
  workflow.pending = true;
  confirmDelete.disabled = cancelDelete.disabled = true;
  showMessage(deleteStatus, "Deleting playlist…");
  try {
    const result = await adminRequest(`${playlistPath(workflow.id)}/delete`, {
      method: "POST",
      json: { confirmed_fingerprint: confirmed.fingerprint },
    });
    if (deletion !== workflow) return;
    requireResponse(result.playlist_id === workflow.id && result.deleted === true);
    finishDeletion(`Deleted “${confirmed.name}”.`, "success");
  } catch (error) {
    if (deletion !== workflow) return;
    if (error.code === "playlist_deletion_conflict") {
      try {
        showImpact(workflow, error.detail.current_impact);
        workflow.changes += 1;
        const change = workflow.changes === 1
          ? "The playlist or its deletion consequences changed."
          : `The deletion consequences changed again (${workflow.changes} changes since the first preview).`;
        showMessage(deleteStatus, `${change} Review the revised impact and confirm again.`, "warning");
      } catch (responseError) {
        impactPanel.hidden = true;
        showMessage(deleteStatus, `${responseError.message} Cancel and request a new preview.`, "error");
      }
    } else if (error.code === missingDestination) {
      finishDeletion("This playlist no longer exists.", "warning");
    } else if (error.kind !== "http" || error.status >= 500) {
      finishDeletion(`Deletion could not be confirmed. ${error.message} Check the refreshed listing before trying again.`, "error");
    } else {
      impactPanel.hidden = true;
      showMessage(deleteStatus, `Could not delete the playlist. ${error.message} Cancel and request a new preview.`, "error");
    }
  } finally {
    workflow.pending = false;
    cancelDelete.disabled = false;
    if (deletion === workflow) {
      confirmDelete.disabled = !playlistWritesAllowed || !workflow.impact;
      byId("delete-body").scrollTop = 0;
      cancelDelete.focus();
    }
  }
});

void refreshPlaylists();

const mutations = installMutations({
  hasUnsavedChanges: () => editor.hasUnsavedChanges,
  onSuccess() {
    catalog.reconcileCompleted();
    problems.invalidate();
    editor.invalidateCatalog();
    listingRequest += 1;
    listingDirty = true;
    listingReady = false;
    updateActions();
  },
});
const openDetails = installDetails();
const catalog = installCatalog(mutations, openDetails);
const problems = installCatalogProblems(mutations);
portable = installPortablePlaylists({
  listing: () => ({ size: playlists.size, selected: selection.selected }),
  hasUnsavedChanges: () => editor.hasUnsavedChanges,
  openDetails,
  onImport() {
    selection.clear();
    byId("listing").scrollTop = 0;
    catalog.invalidateMemberships();
    problems.invalidate();
    editor.invalidateCatalog();
    editor.enter();
    void refreshPlaylists();
  },
});
portable.updateActions();
const history = installGameHistory();
const workspaces = [
  { tab: byId("playlists-tab"), panel: byId("playlist-workspace") },
  { tab: byId("catalog-tab"), panel: byId("catalog-workspace"), workspace: catalog },
  { tab: byId("problems-tab"), panel: byId("problems-workspace"), workspace: problems },
  { tab: byId("game-history-tab"), panel: byId("game-history-workspace"), workspace: history },
];
let active = workspaces[0];

function switchWorkspace(next, fresh = false) {
  if (active !== next) active.workspace?.leave?.();
  for (const { tab, panel } of workspaces) {
    panel.hidden = panel !== next.panel;
    if (panel.hidden) tab.removeAttribute("aria-current");
    else tab.setAttribute("aria-current", "page");
  }
  active = next;
  next.workspace?.enter(fresh);
  if (next === workspaces[0] && !editor.enter() && listingDirty) void refreshPlaylists();
}

for (const entry of workspaces) {
  entry.tab.addEventListener("click", (event) => {
    if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    if (active !== entry) switchWorkspace(entry);
  });
}
switchWorkspace(workspaces.find(({ panel }) => location.hash === `#${panel.id}`) ?? active);
installPlaybackScoring();
installMaintenance(catalog, problems, {
  isHistoryVisible: () => active.workspace === history,
  openProblems() {
    switchWorkspace(workspaces[2], true);
    byId("problems-heading").focus();
  },
  hasUnsavedChanges: () => editor.hasUnsavedChanges,
  updateMutationAvailability(allowed) {
    mutations.setAllowed(allowed);
    catalog.updateActions();
    problems.updateActions();
  },
  updatePlaylistAvailability(allowed) {
    if (allowed === playlistWritesAllowed) return;
    playlistWritesAllowed = allowed;
    editor.setWritesAllowed(allowed);
    portable.setImportAllowed(allowed);
    if (deletion) confirmDelete.disabled = !allowed || deletion.pending || !deletion.impact;
    updateActions();
  },
  resetWorkspaces() {
    if (deletion) closeDeletion();
    resolvedViewer.close();
    mutations.reset();
    portable.reset();
    if (byId("song-details-dialog").open) byId("song-details-dialog").close();
    editor.reset();
    catalog.rebuildCompleted();
    problems.rebuildCompleted();
    listingRequest += 1;
    listingDirty = true;
    listingReady = false;
    playlists.clear();
    selection.clear();
    listing.scrollTo(0, 0);
    showMessage(feedback);
    showMessage(listingStatus);
    renderListing();
    if (active === workspaces[0]) void refreshPlaylists();
    else updateActions();
    if (active.workspace !== history) window.scrollTo(0, 0);
  },
});
