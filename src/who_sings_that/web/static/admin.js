import { adminRequest, AdminApiError } from "./admin-api.js?v=3";
import { showMessage } from "./admin-messages.js?v=3";

const byId = (id) => document.getElementById(id);
const count = (value) => Number.isInteger(value) && value >= 0;
const validPlaylist = (playlist) => typeof playlist?.playlist_id === "string"
  && playlist.playlist_id.length > 0 && typeof playlist.name === "string";

function requireResponse(valid) {
  if (!valid) {
    throw new AdminApiError("Unexpected data in the server response.", { kind: "response" });
  }
}

function cell(row, value, { heading = false, numeric = false } = {}) {
  const element = document.createElement(heading ? "th" : "td");
  if (heading) element.scope = "row";
  if (numeric) element.className = "number";
  element.textContent = value;
  row.append(element);
  return element;
}

const listing = byId("listing");
const rows = byId("playlist-rows");
const listingStatus = byId("listing-status");
const feedback = byId("feedback");
const refresh = byId("refresh");
const newPlaylist = byId("new-playlist");
const deletePlaylist = byId("delete-playlist");

let playlists = new Map();
let selectedId = null;
let listingReady = false;
let listingRequest = 0;

function updateActions() {
  deletePlaylist.disabled = !listingReady || playlists.get(selectedId)?.integrity_status !== "ok";
}

function renderListing() {
  const focusedId = document.activeElement.closest("#playlist-rows > tr")?.dataset.playlistId;
  const tabStopId = playlists.has(focusedId) ? focusedId : selectedId ?? playlists.keys().next().value;
  const fragment = document.createDocumentFragment();
  let restoreFocus;
  for (const entry of playlists.values()) {
    const { playlist, integrity_status: integrity } = entry;
    const row = document.createElement("tr");
    row.dataset.playlistId = playlist.playlist_id;
    row.tabIndex = playlist.playlist_id === tabStopId ? 0 : -1;
    row.setAttribute("aria-selected", String(playlist.playlist_id === selectedId));
    const title = cell(row, playlist.name, { heading: true });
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
  if (restoreFocus) restoreFocus.focus({ preventScroll: true });
  else if (focusedId) refresh.focus();
}

function selectRow(row) {
  rows.querySelector('[aria-selected="true"]')?.setAttribute("aria-selected", "false");
  const tabStop = rows.querySelector('[tabindex="0"]');
  if (tabStop) tabStop.tabIndex = -1;
  selectedId = row.dataset.playlistId;
  row.setAttribute("aria-selected", "true");
  row.tabIndex = 0;
  row.focus();
  updateActions();
}

rows.addEventListener("click", (event) => {
  const row = event.target.closest("tr");
  if (row) selectRow(row);
});

rows.addEventListener("keydown", (event) => {
  const row = event.target;
  let next;
  switch (event.key) {
    case "ArrowUp": next = row.previousElementSibling; break;
    case "ArrowDown": next = row.nextElementSibling; break;
    case "Home": next = rows.firstElementChild; break;
    case "End": next = rows.lastElementChild; break;
    case "Enter":
    case " ": next = row; break;
    default: return;
  }
  event.preventDefault();
  if (next) selectRow(next);
});

async function refreshPlaylists() {
  const request = ++listingRequest;
  listingReady = false;
  updateActions();
  showMessage(listingStatus, playlists.size ? "Refreshing playlists…" : "Loading playlists…");
  try {
    const result = await adminRequest("/playlists");
    if (request !== listingRequest) return;
    requireResponse(Array.isArray(result.playlists) && result.playlists.every((entry) =>
      validPlaylist(entry?.playlist)
      && (entry.playlist.description === null || typeof entry.playlist.description === "string")
      && count(entry.direct_track_count) && count(entry.direct_child_playlist_count)
      && (entry.integrity_status === "ok" && count(entry.resolved_track_count)
        || entry.integrity_status === "playlist_integrity_error" && entry.resolved_track_count === null)
    ));
    playlists = new Map(result.playlists.map((entry) => [entry.playlist.playlist_id, entry]));
    if (!playlists.has(selectedId)) selectedId = null;
    listingReady = true;
    renderListing();
    showMessage(listingStatus, playlists.size ? "" : "No playlists yet.");
  } catch (error) {
    if (request !== listingRequest) return;
    const retained = playlists.size ? " Showing the last loaded listing." : "";
    showMessage(listingStatus, `Could not load playlists. ${error.message}${retained} Use Refresh to retry.`, "error");
  } finally {
    if (request === listingRequest) updateActions();
  }
}

refresh.addEventListener("click", () => {
  showMessage(feedback);
  void refreshPlaylists();
});

const createDialog = byId("create-dialog");
const createForm = byId("create-form");
const nameField = byId("playlist-name");
const description = byId("playlist-description");
const createError = byId("create-error");
const cancelCreate = byId("cancel-create");
const submitCreate = byId("submit-create");
let creating = false;

function setCreating(pending) {
  creating = pending;
  nameField.readOnly = description.readOnly = pending;
  cancelCreate.disabled = submitCreate.disabled = pending;
  submitCreate.textContent = pending ? "Creating…" : "Create Playlist";
}

newPlaylist.addEventListener("click", () => {
  showMessage(feedback);
  createForm.reset();
  showMessage(createError, "", "error");
  nameField.removeAttribute("aria-invalid");
  createDialog.showModal();
});
cancelCreate.addEventListener("click", () => {
  if (!creating) createDialog.close();
});
createDialog.addEventListener("cancel", (event) => {
  if (creating) event.preventDefault();
});
createForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  if (creating || !createDialog.open) return;
  showMessage(createError, "", "error");
  nameField.removeAttribute("aria-invalid");
  setCreating(true);
  try {
    const result = await adminRequest("/playlists", {
      method: "POST",
      json: {
        name: nameField.value,
        description: description.value || null,
        direct_track_ids: [],
        direct_child_playlist_ids: [],
      },
    });
    requireResponse(validPlaylist(result.playlist));
    selectedId = result.playlist.playlist_id;
    createDialog.close();
    showMessage(feedback, `Created “${result.playlist.name}”.`, "success");
    void refreshPlaylists();
  } catch (error) {
    showMessage(createError, error.message, "error");
    if (["invalid_playlist_name", "duplicate_playlist_name"].includes(error.code)) {
      nameField.setAttribute("aria-invalid", "true");
      nameField.focus();
    }
  } finally {
    setCreating(false);
  }
});

const deleteDialog = byId("delete-dialog");
const cancelDelete = byId("cancel-delete");
const confirmDelete = byId("confirm-delete");
const deleteStatus = byId("delete-status");
const impactPanel = byId("delete-impact");
const missingDestination = "playlist_deletion_destination_not_found";
const playlistPath = (id) => `/playlists/${encodeURIComponent(id)}`;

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
  for (const ancestor of impact.affected_playlists) {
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
  const workflow = { id: selectedId, impact: null, pending: false, changes: 0 };
  deletion = workflow;
  showMessage(feedback);
  impactPanel.hidden = true;
  confirmDelete.disabled = true;
  showMessage(deleteStatus, "Loading deletion impact…");
  deleteDialog.showModal();
  byId("delete-body").scrollTop = 0;
  try {
    const impact = await adminRequest(`${playlistPath(workflow.id)}/deletion-impact`);
    if (deletion !== workflow) return;
    showImpact(workflow, impact);
    showMessage(deleteStatus);
    confirmDelete.disabled = false;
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
  if (!workflow?.impact || workflow.pending) return;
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
    requireResponse(result.playlist_id === workflow.id && result.deleted === true);
    finishDeletion(`Deleted “${confirmed.name}”.`, "success");
  } catch (error) {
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
      confirmDelete.disabled = !workflow.impact;
      byId("delete-body").scrollTop = 0;
      cancelDelete.focus();
    }
  }
});

void refreshPlaylists();
