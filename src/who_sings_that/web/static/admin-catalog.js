import { installMetadataEditor, installMetadataFilters, metadataFields, metadataNames, paintMetadata, readCodes } from "./admin-metadata.js?v=56";
import { showMessage } from "./admin-messages.js?v=56";
import { bindPreviewAction } from "./admin-preview.js?v=56";
import { matchesResolvedStatus, resolvedSongStatus } from "./admin-resolved.js?v=56";
import { prepareSongSearch, songDirectories } from "./admin-song-query.js?v=56";
import { installSongTable, songLength, trackCells } from "./admin-song-table.js?v=56";
import { byId, cell, compositionRequest, requireResponse, showAdminModal, validCatalogTrack, validPlaylist } from "./admin-ui.js?v=56";

const number = new Intl.NumberFormat();
const date = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const dateAdded = (track) => date.format(new Date(track.created_at));
export const fileSize = (track) => track.file_size_bytes == null ? "—" : `${number.format(track.file_size_bytes)} bytes`;

export function fact(container, label, value) {
  const term = document.createElement("dt");
  term.textContent = label;
  const description = document.createElement("dd");
  description.append(value);
  container.append(term, description);
}

export function copyable(text, label, notice, displayText = text) {
  const field = document.createElement("div");
  field.className = "copyable-fact";
  const value = document.createElement("span");
  value.textContent = displayText;
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "copy-fact";
  const icon = document.createElement("span");
  icon.className = "copy-icon";
  icon.setAttribute("aria-hidden", "true");
  copy.append(icon);
  copy.title = `Copy ${label}`;
  copy.setAttribute("aria-label", copy.title);
  copy.addEventListener("click", () => void copyText(text, value, notice, displayText));
  field.append(value, copy);
  return field;
}

export async function copyText(text, value, notice, displayText = text) {
  try {
    await navigator.clipboard.writeText(text);
  } catch {
    value.hidden = false;
    value.textContent = text;
    const range = document.createRange();
    range.selectNodeContents(value);
    const selection = window.getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    let copied = false;
    try {
      copied = document.execCommand("copy");
    } catch {
      // Leave the selected text available for manual copying.
    }
    if (!copied) {
      showMessage(notice, "Clipboard access is unavailable. The text is selected for manual copying.", "warning");
      return false;
    }
    selection.removeAllRanges();
  }
  value.textContent = displayText;
  if (notice.dataset.severity === "warning") showMessage(notice);
  return true;
}

function renderMembership(container, playlists) {
  if (!playlists.length) {
    container.textContent = "This song is in no playlists.";
    return;
  }
  const table = document.createElement("table");
  const header = table.createTHead().insertRow();
  for (const label of ["Playlist", "Membership"]) cell(header, label, { heading: true }).scope = "col";
  const body = table.createTBody();
  for (const playlist of playlists) {
    const row = body.insertRow();
    cell(row, playlist.name, { heading: true });
    cell(row, playlist.is_direct ? (playlist.is_inherited ? "Both" : "Direct") : "Inherited");
  }
  container.replaceChildren(table);
}

export function installDetails() {
  const dialog = byId("song-details-dialog");
  const content = byId("song-details-content");
  const notice = byId("song-details-notice");
  const preview = bindPreviewAction(byId("preview-details-song"), byId("details-preview-notice"));
  let request = 0;
  return async (id) => {
    const sequence = ++request;
    preview.update(null);
    preview.clearNotice();
    content.hidden = true;
    showMessage(notice, "Loading song details…");
    showAdminModal(dialog);
    try {
      const { track, fingerprint, diagnostics, playlists } = await compositionRequest(`/catalog/${id}/details`);
      if (sequence !== request || !dialog.open) return;
      requireResponse(validCatalogTrack(track) && track.track_id === id
        && (fingerprint === null || typeof fingerprint === "string")
        && Array.isArray(diagnostics) && diagnostics.every((message) => typeof message === "string")
        && Array.isArray(playlists) && playlists.every((playlist) => validPlaylist(playlist)
          && typeof playlist.is_direct === "boolean" && typeof playlist.is_inherited === "boolean"
          && (playlist.is_direct || playlist.is_inherited)));
      const names = metadataNames(track, await readCodes());
      if (sequence !== request || !dialog.open) return;
      const recording = byId("recording-information");
      const health = byId("catalog-health");
      recording.replaceChildren();
      health.replaceChildren();
      for (const [label, value] of [
        ["Artist", track.artist || "—"], ["Title", track.title || "—"],
        ["Release Year", String(track.release_year ?? "—")],
        ["Sung Language", track.sung_language ? `${names.language_name} (${track.sung_language})` : "—"],
        ["Artist Country", track.artist_country ? `${names.country_name} (${track.artist_country})` : "—"],
        ["Length", songLength(track.duration_seconds)], ["File Size", fileSize(track)],
        ["Relative Path", copyable(track.relative_path, "relative path", notice)],
        ["Date Added", dateAdded(track)],
        ["Fingerprint", fingerprint ? copyable(fingerprint, "fingerprint", notice) : "Unavailable"],
      ]) fact(recording, label, value);
      const status = resolvedSongStatus(track);
      const sources = { filename: "Filename", id3: "ID3 tags", unavailable: "Unavailable" };
      const media = { valid: "Valid", invalid: "Invalid MP3", unreadable: "Inaccessible", missing: "Missing" };
      fact(health, "Status", status.label);
      fact(health, "Metadata Source", sources[track.metadata_source] ?? "Unavailable");
      fact(health, "Media Status", media[track.media_status] ?? "Unknown");
      if (!diagnostics.length) fact(health, "Diagnostics", "No recorded diagnostics.");
      for (const [index, message] of diagnostics.entries()) {
        fact(health, "Diagnostic", copyable(message, `diagnostic ${index + 1}`, notice));
      }
      renderMembership(byId("song-playlists"), playlists);
      preview.update(status.available ? track : null);
      showMessage(notice);
      content.hidden = false;
    } catch (error) {
      if (sequence === request && dialog.open) {
        showMessage(notice, `Could not load song details. ${error.message}`, "error");
      }
    }
  };
}

export function installCatalog(mutations, openDetails) {
  const workspace = byId("catalog-workspace");
  const details = byId("catalog-details");
  const notice = byId("catalog-notice");
  const refreshButton = byId("catalog-refresh");
  const content = byId("catalog-content");
  const scroller = byId("catalog-songs");
  const deleteSongs = byId("catalog-delete-songs");
  const replaceSong = byId("catalog-replace-song");
  const collection = byId("catalog-collection");
  const missing = byId("catalog-missing");
  const files = byId("catalog-files");
  let records = new Map();
  let directCounts = {};
  let stale = true;
  let loading = false;
  let request = 0;
  let resetViewport = false;

  function updateActions() {
    byId("catalog-bulk").disabled = loading || stale || !mutations.allowed || !table.matching.length;
    details.disabled = loading || table.selected.size !== 1;
    deleteSongs.disabled = loading || stale || !table.selected.size || !mutations.allowed;
    replaceSong.disabled = deleteSongs.disabled || table.selected.size !== 1
      || !(directCounts[table.selected.values().next().value] > 0);
  }

  function openSelected() {
    if (!details.disabled) void openDetails(table.selected.values().next().value);
  }

  const metadata = installMetadataFilters("catalog", () => table.render());
  const table = installSongTable("catalog", (row, id, track) => {
    trackCells(row, id, track, { showCatalogNotes: false });
    cell(row, fileSize(track), { numeric: true });
    cell(row, track.relative_path);
    cell(row, dateAdded(track));
    for (const key of metadataFields) paintMetadata(cell(row, ""), track, key);
    const status = cell(row, track.status.label === "Available in catalog" ? "Available" : track.status.label);
    status.className = "resolved-catalog-status";
    status.dataset.severity = track.status.hasMediaProblem ? "error"
      : track.status.rank === 0 ? "success" : "warning";
  }, updateActions, openSelected, {
    filters: [collection, missing], metadata,
    statusMatches: (track, category) => {
      if (collection.value && !track.relative_path.startsWith(collection.value + "/")) return false;
      if (missing.value === "any" ? metadataFields.every((key) => track[key] != null)
        : missing.value && track[missing.value] != null) return false;
      return category === "metadata" ? track.status.needsReview : matchesResolvedStatus(track, category);
    },
    canPreview: (track) => track.status.available,
  });

  files.addEventListener("click", () => {
    const active = content.classList.toggle("file-view");
    files.setAttribute("aria-pressed", String(active));
    files.textContent = active ? "Metadata columns" : "File columns";
  });
  installMetadataEditor(scroller, table, (id) => records.get(id),
    () => !loading && !stale && mutations.allowed);

  async function refresh() {
    const sequence = ++request;
    loading = refreshButton.disabled = true;
    updateActions();
    showMessage(notice, content.hidden ? "Loading catalog songs…" : "Refreshing catalog songs…");
    try {
      const [{ tracks, direct_playlist_counts = {} }, codes] = await Promise.all([
        compositionRequest("/catalog"), readCodes(),
      ]);
      if (sequence !== request) return;
      requireResponse(Array.isArray(tracks) && tracks.every(validCatalogTrack));
      directCounts = direct_playlist_counts;
      records = new Map(tracks.map((track) => {
        const status = resolvedSongStatus(track);
        // The server returns UTC timestamps. Its serializer omits a zero
        // fraction, so pad that case before comparing the stored timestamps.
        const date_added_order = track.created_at.replace(/(?<=:\d{2})Z$/, ".000000Z");
        return [track.track_id, { ...track, ...metadataNames(track, codes), status, status_order: status.rank, date_added_order }];
      }));
      const directories = songDirectories(records.values());
      const previous = collection.value;
      const collections = directories.filter((path) => path !== "." && !path.includes("/"));
      collection.replaceChildren(new Option("All collections", ""), ...collections.map((path) => new Option(path, path)));
      if (collections.includes(previous)) collection.value = previous;
      metadata.open(records.values(), codes);
      table.replaceCatalog(records, prepareSongSearch(records.values()), directories);
      content.hidden = false;
      if (resetViewport && !workspace.hidden) {
        scroller.scrollTo(0, 0);
        resetViewport = false;
      }
      stale = false;
      showMessage(notice);
    } catch (error) {
      if (sequence === request) showMessage(notice, `Could not load catalog songs. ${error.message}`, "error");
    } finally {
      if (sequence === request) {
        loading = refreshButton.disabled = false;
        updateActions();
      }
    }
  }

  refreshButton.addEventListener("click", () => void refresh());
  details.addEventListener("click", openSelected);
  deleteSongs.addEventListener("click", () => {
    if (!deleteSongs.disabled) void mutations.open({ operation: "delete", track_ids: [...table.selected] });
  });
  replaceSong.addEventListener("click", () => {
    if (!replaceSong.disabled) void mutations.chooseReplacement(
      table.selected.values().next().value, records, openDetails,
    );
  });

  function invalidateMemberships() {
    stale = true;
    if (!workspace.hidden) void refresh();
    else {
      request += 1;
      loading = refreshButton.disabled = false;
      updateActions();
    }
  }

  return {
    updateActions,
    invalidateMemberships,
    enter() {
      if (stale && !loading) void refresh();
      else if (resetViewport) {
        scroller.scrollTo(0, 0);
        resetViewport = false;
      }
    },
    get visible() { return !workspace.hidden; },
    rebuildCompleted() {
      resetViewport = true;
      records.clear();
      directCounts = {};
      table.reset();
      content.hidden = true;
      showMessage(notice);
      invalidateMemberships();
    },
    reconcileCompleted() {
      if (!content.hidden) table.clearSelection();
      scroller.scrollTop = 0;
      invalidateMemberships();
    },
  };
}
