import { adminRequest } from "./admin-api.js?v=49";
import { copyText, fileSize } from "./admin-catalog.js?v=49";
import { showMessage } from "./admin-messages.js?v=49";
import { bindPreviewAction } from "./admin-preview.js?v=49";
import { resolvedSongStatus } from "./admin-resolved.js?v=49";
import { songLength } from "./admin-song-table.js?v=49";
import { byId, cell, compositionRequest, requireResponse, showAdminModal } from "./admin-ui.js?v=49";

export const unsavedWarning = "You have unsaved playlist changes. Please save or discard those changes before performing this operation.";
const number = new Intl.NumberFormat();
const playlistLabels = {
  new: ["new playlist without conflicts", "new playlists without conflicts"],
  kept: ["existing playlist retained unchanged", "existing playlists retained unchanged"],
  replaced: ["existing playlist replaced", "existing playlists replaced"],
  renamed: ["playlist created under a new name", "playlists created under new names"],
};
const songLabels = {
  automatic: ["automatically matched direct membership", "automatically matched direct memberships"],
  manual: ["manually resolved direct membership", "manually resolved direct memberships"],
  missing: ["missing direct membership", "missing direct memberships"],
  unresolved: ["unresolved ambiguous direct membership", "unresolved ambiguous direct memberships"],
};
const renameActionLines = ["Import Under", "New Name"];
const actionLabels = {
  new: "Create", keep: "Keep Existing", replace: "Replace Existing", rename: renameActionLines.join(" "),
};

function counted(count, singular) {
  return `${number.format(count)} ${singular}${count === 1 ? "" : "s"}`;
}

async function downloadPlaylists(path, options) {
  const response = await adminRequest(path, { ...options, download: true });
  const disposition = response.headers.get("Content-Disposition");
  const encoded = disposition?.match(/filename\*=UTF-8''([^;]+)/i)?.[1];
  requireResponse(encoded && Number.isSafeInteger(Number(response.headers.get("X-WST-Collapsed-Memberships")))
    && Number.isSafeInteger(Number(response.headers.get("X-WST-Unidentifiable-Memberships"))));
  const filename = decodeURIComponent(encoded);
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.append(link);
  try {
    link.click();
  } finally {
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 0);
  }
  return {
    collapsed: Number(response.headers.get("X-WST-Collapsed-Memberships")),
    unidentifiable: Number(response.headers.get("X-WST-Unidentifiable-Memberships")),
  };
}

export function downloadAllPlaylists() {
  return downloadPlaylists("/playlists/export-all");
}

export function playlistExportWarnings({ collapsed, unidentifiable }) {
  const warnings = [];
  if (collapsed === 1) {
    warnings.push("Export completed, but 1 distinct song membership could not be individually represented because its artist and title are identical to another song in the same playlist.");
  } else if (collapsed) {
    warnings.push(`Export completed, but ${number.format(collapsed)} distinct song memberships could not be individually represented because their artist and title values are identical to other songs in the same playlist.`);
  }
  if (unidentifiable === 1) {
    warnings.push("1 direct song membership was omitted because the catalog record lacks a usable artist and title.");
  } else if (unidentifiable) {
    warnings.push(`${counted(unidentifiable, "direct song membership")} were omitted because the catalog records lack a usable artist and title.`);
  }
  return warnings;
}

function setTwoLines(cell, [first, second]) {
  const firstLine = document.createElement("span");
  firstLine.textContent = `${first} `;
  cell.replaceChildren(firstLine, second);
  cell.classList.add("two-line");
}

function table(container, labels, numericColumns = []) {
  const element = document.createElement("table");
  const header = element.createTHead().insertRow();
  labels.forEach((label, index) => {
    const lines = Array.isArray(label) ? label : [label];
    const heading = cell(header, lines.join(" "), { heading: true, numeric: numericColumns.includes(index) });
    heading.scope = "col";
    if (lines.length === 2) setTwoLines(heading, lines);
  });
  container.replaceChildren(element);
  return element.createTBody();
}

function summary(container, data, committed = false) {
  container.replaceChildren();
  for (const [title, labels, counts] of [
    ["Playlist Import Summary", playlistLabels, data.playlist_counts],
    ["Song Matching Summary", songLabels, data.song_counts],
  ]) {
    const heading = document.createElement("h3");
    heading.className = "panel-title";
    heading.textContent = title;
    const list = document.createElement("ul");
    for (const [key, [singular, plural]] of Object.entries(labels)) {
      const item = document.createElement("li");
      const wording = counts[key] === 1 ? singular : plural;
      item.textContent = `${number.format(counts[key])} ${wording}${
        committed && (key === "missing" || key === "unresolved") ? " omitted" : ""}`;
      list.append(item);
    }
    if (counts === data.song_counts) {
      const unique = document.createElement("li");
      const unresolved = data.ambiguous.filter((issue) => !issue.selected).length;
      unique.textContent = `${counted(data.missing.length, "unique missing song pair")} · ${counted(unresolved, "unique unresolved song pair")}`;
      if (!committed && data.ambiguous.length) {
        unique.append(` · ${counted(data.ambiguous.length - unresolved, "unique manually resolved song pair")}`);
      }
      list.append(unique);
    }
    container.append(heading, list);
  }
}

function omissionMessage(data, committed) {
  const { missing, unresolved } = data.song_counts;
  if (!missing && !unresolved) return "";
  const singular = missing + unresolved === 1;
  return `${number.format(missing)} missing and ${number.format(unresolved)} unresolved direct song ${singular ? "membership" : "memberships"} ${
    committed ? `${singular ? "was" : "were"} omitted.` : "will be omitted if you import these playlists."}`;
}

function setProgress(id, status) {
  byId(id).hidden = !status;
  byId(`${id}-text`).textContent = status;
}

export function installPortablePlaylists({ listing, hasUnsavedChanges, openDetails, onImport }) {
  const exportSelected = byId("export-selected-playlists");
  const exportAll = byId("export-all-playlists");
  const chooseFile = byId("import-playlists");
  const input = byId("portable-file");
  const notice = byId("portable-notice");
  const reviewDialog = byId("portable-review");
  const reviewNotice = byId("portable-review-notice");
  const confirm = byId("portable-confirm");
  const cancel = byId("portable-cancel");
  const reanalyze = byId("portable-reanalyze");
  const missingButton = byId("portable-missing");
  const matchButton = byId("portable-ambiguous");
  const conflictButton = byId("portable-conflicts");
  const issuesDialog = byId("portable-issues");
  const matchDialog = byId("portable-match-dialog");
  const conflictDialog = byId("portable-conflict-dialog");
  const resultsDialog = byId("portable-results");
  const previous = byId("portable-previous");
  const next = byId("portable-next");
  const clear = byId("portable-clear");
  const details = byId("portable-details");
  const preview = bindPreviewAction(byId("portable-preview"), byId("portable-preview-notice"));

  let busy = false;
  let importAllowed = true;
  let resetGeneration = 0;
  let file;
  let review;
  let results;
  let needsReview = false;
  let conflicts = new Map();
  let matches = new Map();
  let issueText = "";
  let position = 0;
  let selectedCandidate = null;

  function updateActions() {
    const { size, selected } = listing();
    exportSelected.disabled = busy || !selected.size;
    exportAll.disabled = busy || !size;
    chooseFile.disabled = busy || !importAllowed;
    cancel.disabled = busy;
    confirm.disabled = !importAllowed || busy || needsReview || !review?.can_import;
    reanalyze.hidden = !needsReview;
    reanalyze.disabled = !importAllowed || busy;
    missingButton.disabled = busy || !review?.missing.length;
    matchButton.disabled = !importAllowed || busy || !review?.ambiguous.length;
    conflictButton.disabled = !importAllowed || busy || !review?.playlists.some((entry) => entry.existing);
  }

  function setBusy(status = "", inReview = false) {
    busy = Boolean(status);
    setProgress(inReview ? "portable-review-progress" : "portable-progress", status);
    updateActions();
  }

  async function exportFile(operation) {
    if (busy) return;
    setBusy("Exporting Playlists…");
    showMessage(notice);
    try {
      const warnings = playlistExportWarnings(await operation());
      showMessage(notice, warnings.join(" ") || "Playlist export sent to your browser for download.", warnings.length ? "warning" : "success");
    } catch (error) {
      showMessage(notice, error.message, "error");
    } finally {
      setBusy();
    }
  }

  exportSelected.addEventListener("click", () => {
    if (exportSelected.disabled) return;
    const playlist_ids = [...listing().selected];
    void exportFile(() => downloadPlaylists("/playlists/export-selected", {
      method: "POST", json: { playlist_ids },
    }));
  });
  exportAll.addEventListener("click", () => void exportFile(downloadAllPlaylists));

  function importRequest(execute = false) {
    const form = new FormData();
    form.set("file", file);
    form.set("options", JSON.stringify({
      conflicts: Object.fromEntries(conflicts),
      matches: Object.fromEntries(matches),
      token: execute ? review.token : null,
      unsaved_changes: hasUnsavedChanges(),
    }, (_key, value) => typeof value === "bigint" ? JSON.rawJSON(value.toString()) : value));
    return compositionRequest(execute ? "/playlists/import" : "/playlists/import-review", { method: "POST", form });
  }

  function renderReview() {
    byId("portable-filename").textContent = file.name;
    summary(byId("portable-summary"), review);
    const action = review.playlist_counts.replaced > 0;
    confirm.classList.toggle("danger", action);
    showMessage(byId("portable-omissions"), omissionMessage(review, false), "warning");
    showMessage(byId("portable-replacement"), action
      ? "Replacement removes the existing direct songs, child playlists, and description. Other playlists that include a replaced playlist will inherit the changed contents."
      : "", "warning");
    const body = table(byId("portable-definitions"), [
      "Playlist", "Destination", "Action", ["Direct song", "references"],
      ["Direct songs", "after import"], ["Direct children", "after import"],
    ], [3, 4, 5]);
    for (const entry of review.playlists) {
      const row = body.insertRow();
      const name = cell(row, entry.name, { heading: true });
      if (entry.description) name.title = entry.description;
      cell(row, entry.destination);
      const actionCell = cell(row, actionLabels[entry.action]);
      if (entry.action === "rename") setTwoLines(actionCell, renameActionLines);
      cell(row, number.format(entry.songs), { numeric: true });
      cell(row, number.format(entry.final_songs), { numeric: true });
      cell(row, number.format(entry.final_children), { numeric: true });
    }
    const noChanges = !review.can_import && !review.errors.length;
    showMessage(reviewNotice, review.errors.join(" ") || (noChanges ? "There are no playlist changes to import." : ""), noChanges ? "info" : "error");
  }

  async function analyze({ fresh = false, focus = cancel } = {}) {
    if (busy || !file) return;
    const generation = resetGeneration;
    const inReview = reviewDialog.open;
    showMessage(inReview ? reviewNotice : notice);
    setBusy("Analyzing Import…", inReview);
    const priorConflicts = conflicts;
    const priorMatches = matches;
    try {
      let updated;
      if (fresh) {
        const priorPlans = new Map(review.playlists.map((entry) => [entry.key, entry]));
        conflicts = new Map();
        matches = new Map();
        updated = await importRequest();
        if (generation !== resetGeneration) return;
        // Preserve a replacement choice only when its saved contents still
        // match the earlier review. Every refreshed proposal requires confirmation.
        for (const entry of updated.playlists) {
          const choice = priorConflicts.get(entry.key);
          if (choice && entry.existing?.id === choice.existing_id
              && (choice.action !== "replace" || entry.existing.revision === priorPlans.get(entry.key)?.existing?.revision)) {
            conflicts.set(entry.key, choice);
          }
        }
        if (conflicts.size) updated = await importRequest();
        if (generation !== resetGeneration) return;
        for (const issue of updated.ambiguous) {
          const selected = priorMatches.get(issue.key);
          if (issue.candidates.some((candidate) => candidate.track_id === selected)) {
            matches.set(issue.key, selected);
          }
        }
        if (matches.size) updated = await importRequest();
      } else {
        updated = await importRequest();
      }
      if (generation !== resetGeneration) return;
      requireResponse(typeof updated.token === "string" && Array.isArray(updated.playlists)
        && Array.isArray(updated.missing) && Array.isArray(updated.ambiguous));
      review = updated;
      needsReview = updated.stale_choices;
      renderReview();
      if (!inReview) {
        setBusy();
        chooseFile.focus();
        showAdminModal(reviewDialog);
        reviewDialog.querySelector(".dialog-body").scrollTop = 0;
      }
    } catch (error) {
      if (generation !== resetGeneration) return;
      conflicts = priorConflicts;
      matches = priorMatches;
      needsReview = inReview;
      showMessage(inReview ? reviewNotice : notice, error.message,
        error.code === "unsaved_playlist_changes" ? "warning" : "error");
    } finally {
      setBusy("", inReview);
      if (reviewDialog.open) (focus.disabled ? cancel : focus).focus({ preventScroll: true });
    }
  }

  chooseFile.addEventListener("click", () => {
    if (hasUnsavedChanges()) {
      showMessage(notice, unsavedWarning, "warning");
      return;
    }
    input.value = "";
    input.click();
  });
  input.addEventListener("change", () => {
    const selected = input.files[0];
    if (!selected || busy || !importAllowed) return;
    file = selected;
    review = null;
    conflicts = new Map();
    matches = new Map();
    needsReview = false;
    void analyze();
  });
  reanalyze.addEventListener("click", () => void analyze({ fresh: true }));
  function closeReview() {
    reviewDialog.close();
    review = null;
    file = null;
    if (!chooseFile.checkVisibility()) byId("editor-portable").focus();
  }

  cancel.addEventListener("click", closeReview);
  reviewDialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    if (!busy) closeReview();
  });

  function showIssues(issues, missing, committed) {
    const kind = missing ? "missing" : "unresolved";
    const singleMembership = (committed ? results : review).song_counts[kind] === 1;
    const memberships = singleMembership ? "This membership" : "These memberships";
    const omission = committed ? `${singleMembership ? "was" : "were"} omitted.` : "will be omitted if you import.";
    byId("portable-issues-title").textContent = missing ? "Missing Songs" : "Unresolved Matches";
    byId("portable-issues-summary").textContent = `${counted(issues.length, `unique ${kind} artist/title pair`)}. ${memberships} ${omission} The original JSON file is unchanged.`;
    const labels = ["Artist", "Title", "Affected Playlists"];
    const body = table(byId("portable-issues-table"), labels);
    const lines = [labels.join("\t")];
    for (const issue of issues) {
      const values = [issue.artist, issue.title, issue.playlists.join(", ")];
      const row = body.insertRow();
      values.forEach((value) => cell(row, value));
      lines.push(values.map((value) => value.replaceAll("\t", " ").replaceAll("\n", " ")).join("\t"));
    }
    issueText = lines.join("\n");
    byId("portable-copy-text").hidden = true;
    showMessage(byId("portable-copy-notice"));
    showAdminModal(issuesDialog);
    issuesDialog.querySelector(".dialog-body").scrollTop = 0;
  }

  byId("portable-copy").addEventListener("click", async () => {
    const text = byId("portable-copy-text");
    const copied = await copyText(issueText, text, byId("portable-copy-notice"));
    if (copied) {
      text.hidden = true;
      showMessage(byId("portable-copy-notice"), "List copied.", "success");
    }
  });
  byId("portable-close-issues").addEventListener("click", () => issuesDialog.close());
  missingButton.addEventListener("click", () => showIssues(review.missing, true, false));

  function renderMatch({ focusCandidate = false } = {}) {
    const issues = review.ambiguous;
    const issue = issues[position];
    const resolved = issues.filter((entry) => matches.has(entry.key)).length;
    byId("portable-match-count").textContent = `Song ${position + 1} of ${issues.length} · ${resolved} resolved · ${issues.length - resolved} unresolved`;
    byId("portable-match-song").textContent = `${issue.artist} — ${issue.title}`;
    byId("portable-match-playlists").textContent = `Affected ${issue.playlists.length === 1 ? "playlist" : "playlists"}: ${issue.playlists.join(", ")}`;
    selectedCandidate = issue.candidates.find((candidate) => candidate.track_id === matches.get(issue.key));
    preview.update(selectedCandidate && resolvedSongStatus(selectedCandidate).available ? selectedCandidate : null);
    preview.clearNotice();
    details.disabled = clear.disabled = !selectedCandidate;
    previous.disabled = position === 0;
    next.disabled = position === issues.length - 1;
    const body = table(byId("portable-candidates"), ["Select", "Artist", "Title", "Relative Path", "Length", "File Size", "Catalog Health"], [4, 5]);
    let checked;
    for (const candidate of issue.candidates) {
      const row = body.insertRow();
      const control = document.createElement("input");
      control.type = "radio";
      control.name = "portable-candidate";
      control.setAttribute("aria-label", candidate.relative_path);
      control.checked = candidate === selectedCandidate;
      if (control.checked) checked = control;
      control.addEventListener("change", () => {
        matches.set(issue.key, candidate.track_id);
        // Keep the focused control and its native radio navigation in place.
        selectedCandidate = candidate;
        preview.update(resolvedSongStatus(candidate).available ? candidate : null);
        preview.clearNotice();
        details.disabled = clear.disabled = false;
        const selected = issues.filter((entry) => matches.has(entry.key)).length;
        byId("portable-match-count").textContent = `Song ${position + 1} of ${issues.length} · ${selected} resolved · ${issues.length - selected} unresolved`;
      });
      cell(row, "").append(control);
      cell(row, candidate.artist);
      cell(row, candidate.title);
      cell(row, candidate.relative_path);
      cell(row, songLength(candidate.duration_seconds), { numeric: true });
      cell(row, fileSize(candidate), { numeric: true });
      cell(row, resolvedSongStatus(candidate).label);
    }
    if (focusCandidate) (checked ?? body.querySelector("input")).focus();
  }

  let matchEdits;
  matchButton.addEventListener("click", () => {
    matchEdits = new Map(matches);
    position = 0;
    renderMatch();
    showAdminModal(matchDialog);
    matchDialog.querySelector(".dialog-body").scrollTop = 0;
  });
  function navigateMatch(offset) {
    position += offset;
    renderMatch();
    if ((offset < 0 ? previous : next).disabled) (offset < 0 ? next : previous).focus();
  }
  previous.addEventListener("click", () => navigateMatch(-1));
  next.addEventListener("click", () => navigateMatch(1));
  clear.addEventListener("click", () => {
    matches.delete(review.ambiguous[position].key);
    renderMatch({ focusCandidate: true });
  });
  details.addEventListener("click", () => {
    if (selectedCandidate) void openDetails(selectedCandidate.track_id);
  });
  byId("portable-done-matches").addEventListener("click", () => matchDialog.close());
  matchDialog.addEventListener("close", () => {
    if (matches.size !== matchEdits.size || [...matches].some(([key, value]) => matchEdits.get(key) !== value)) {
      void analyze({ focus: matchButton });
    }
  });

  const conflictList = byId("portable-conflict-list");
  let conflictEdits;
  function renderConflicts() {
    conflictList.replaceChildren();
    for (const entry of review.playlists.filter((playlist) => playlist.existing)) {
      const field = document.createElement("fieldset");
      const legend = document.createElement("legend");
      legend.textContent = entry.name;
      const counts = document.createElement("p");
      counts.textContent = `Existing “${entry.existing.name}” has ${counted(entry.existing.songs, "direct song")} and ${counted(entry.existing.children, "direct child playlist")}. Imported definition has ${counted(entry.songs, "direct song reference")} and ${counted(entry.children, "direct child playlist")}.`;
      const select = document.createElement("select");
      select.setAttribute("aria-label", `Resolution for ${entry.name}`);
      for (const action of ["keep", "replace", "rename"]) select.add(new Option(actionLabels[action], action));
      select.value = conflicts.get(entry.key)?.action ?? "keep";
      const nameLabel = document.createElement("label");
      nameLabel.append("New playlist name");
      const name = document.createElement("input");
      name.value = conflicts.get(entry.key)?.name ?? "";
      nameLabel.append(name);
      const warning = document.createElement("p");
      warning.className = "admin-message";
      showMessage(warning, "Replacing overwrites this playlist’s direct contents. Playlists that include it will inherit the changes.", "warning");
      function showChoice() {
        nameLabel.hidden = select.value !== "rename";
        warning.hidden = select.value !== "replace";
      }
      function saveChoice() {
        conflicts.set(entry.key, { action: select.value, name: name.value, existing_id: entry.existing.id });
        showChoice();
      }
      select.addEventListener("change", saveChoice);
      name.addEventListener("input", saveChoice);
      showChoice();
      field.append(legend, counts, select, nameLabel, warning);
      conflictList.append(field);
    }
  }

  function bulkConflictChoice(action) {
    for (const { key, existing } of review.playlists) {
      if (existing) conflicts.set(key, { action, name: conflicts.get(key)?.name ?? "", existing_id: existing.id });
    }
    renderConflicts();
  }
  conflictButton.addEventListener("click", () => {
    conflictEdits = JSON.stringify([...conflicts]);
    renderConflicts();
    showAdminModal(conflictDialog);
    conflictList.scrollTop = 0;
  });
  byId("portable-keep-all").addEventListener("click", () => bulkConflictChoice("keep"));
  byId("portable-replace-all").addEventListener("click", () => bulkConflictChoice("replace"));
  byId("portable-done-conflicts").addEventListener("click", () => conflictDialog.close());
  conflictDialog.addEventListener("close", () => {
    if (conflictEdits !== JSON.stringify([...conflicts])) void analyze({ focus: conflictButton });
  });

  confirm.addEventListener("click", async () => {
    if (confirm.disabled || busy) return;
    if (hasUnsavedChanges()) {
      showMessage(reviewNotice, unsavedWarning, "warning");
      return;
    }
    const generation = resetGeneration;
    showMessage(reviewNotice);
    setBusy("Importing Playlists…", true);
    try {
      const committed = await importRequest(true);
      if (generation !== resetGeneration) return;
      results = committed;
      requireResponse(results.playlist_counts && results.song_counts && Array.isArray(results.missing)
        && Array.isArray(results.ambiguous) && Number.isFinite(results.elapsed_seconds));
      summary(byId("portable-results-summary"), results, true);
      showMessage(byId("portable-results-notice"), "Playlist import completed.", "success");
      showMessage(byId("portable-results-omissions"), omissionMessage(results, true), "warning");
      const elapsed = results.elapsed_seconds.toFixed(3);
      byId("portable-elapsed").textContent = `Elapsed time: ${elapsed} ${elapsed === "1.000" ? "second" : "seconds"}`;
      byId("portable-result-missing").disabled = !results.missing.length;
      byId("portable-result-unresolved").disabled = !results.ambiguous.length;
      closeReview();
      onImport();
      setBusy("", true);
      chooseFile.focus();
      showAdminModal(resultsDialog);
      resultsDialog.querySelector(".dialog-body").scrollTop = 0;
    } catch (error) {
      if (generation !== resetGeneration) return;
      needsReview = error.code === "playlist_import_stale";
      showMessage(reviewNotice, error.message, "error");
    } finally {
      setBusy("", true);
      if (reviewDialog.open) (confirm.disabled ? reanalyze : confirm).focus({ preventScroll: true });
    }
  });

  byId("portable-result-missing").addEventListener("click", () => showIssues(results.missing, true, true));
  byId("portable-result-unresolved").addEventListener("click", () => showIssues(results.ambiguous, false, true));
  byId("portable-close-results").addEventListener("click", () => resultsDialog.close());
  resultsDialog.addEventListener("close", () => {
    if (!chooseFile.checkVisibility()) byId("editor-portable").focus();
  });
  return {
    updateActions,
    setImportAllowed(allowed) {
      importAllowed = allowed;
      updateActions();
    },
    reset() {
      resetGeneration += 1;
      for (const dialog of [matchDialog, conflictDialog, issuesDialog, reviewDialog, resultsDialog]) {
        if (dialog.open) dialog.close();
      }
      file = review = results = undefined;
      input.value = "";
      needsReview = false;
      preview.update(null);
      showMessage(notice);
      updateActions();
    },
  };
}
