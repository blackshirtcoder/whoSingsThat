import { copyable, fact } from "./admin-catalog.js?v=41";
import { showMessage } from "./admin-messages.js?v=41";
import { bindPreviewAction } from "./admin-preview.js?v=41";
import { groupedFingerprint, numberedConflictRecords } from "./admin-problem-details.js?v=41";
import { naturalSongOrder, prepareSongSearch } from "./admin-song-query.js?v=41";
import { installSongTable, trackCells } from "./admin-song-table.js?v=41";
import { byId, cell, compositionRequest, count, requireResponse, showAdminModal, validCatalogTrack } from "./admin-ui.js?v=41";

const actions = {
  delete: ["Delete Catalog Records", "Delete Songs", "Deleting…"],
  replace: ["Replace Song in All Playlists", "Replace Song", "Replacing…"],
  relocation: ["Resolve Relocation", "Resolve Relocation", "Resolving…"],
  conflict: ["Resolve Conflict", "Resolve Conflict", "Resolving…"],
};
const explanation = "No physical MP3 files will be modified.";
const recatalog = "A later reconciliation may catalog files that remain in the music collection again. Previous playlist memberships will not be restored.";
const labelSong = (track) => [track.artist, track.title].filter(Boolean).join(" / ") || track.relative_path;
const byName = (a, b) => naturalSongOrder.compare(a.name, b.name);
const membershipCount = (playlists, trackId) => playlists.filter((playlist) => playlist.track_ids.includes(String(trackId))).length;
const literalExpression = (text) => text?.trim() ? `"${text.replaceAll("\\", "\\\\").replaceAll('"', '\\"')}"` : "";

function paragraph(parent, text) {
  const p = document.createElement("p");
  p.textContent = text;
  parent.append(p);
  return p;
}

function messageHost(parent) {
  const host = paragraph(parent, "");
  host.className = "admin-message";
  host.setAttribute("role", "status");
  return host;
}

function section(parent, title) {
  const panel = document.createElement("section");
  const heading = document.createElement("h3");
  heading.className = "panel-title catalog-section-heading";
  heading.textContent = title;
  panel.append(heading);
  parent.append(panel);
  return panel;
}

function facts(parent) {
  const list = document.createElement("dl");
  list.className = "catalog-facts";
  parent.append(list);
  return list;
}

function songFacts(list, track, notice) {
  fact(list, "Artist", track.artist || "—");
  fact(list, "Title", track.title || "—");
  fact(list, "Relative Path", copyable(track.relative_path, "relative path", notice));
}

function fingerprint(list, label, value, notice) {
  fact(list, label, value ? copyable(groupedFingerprint(value), label.toLowerCase(), notice) : "Unavailable");
}

function scrollTable(panel, headings, items) {
  const scroll = document.createElement("div");
  scroll.className = "table-scroll";
  scroll.tabIndex = 0;
  scroll.setAttribute("role", "region");
  scroll.setAttribute("aria-label", panel.firstElementChild.textContent);
  const table = document.createElement("table");
  const header = table.createTHead().insertRow();
  for (const name of headings) cell(header, name, { heading: true }).scope = "col";
  const body = table.createTBody();
  for (const item of items) {
    const row = body.insertRow();
    for (const value of item) cell(row, value);
  }
  scroll.append(table);
  panel.append(scroll);
}

function affectedPlaylists(parent, playlists, describe) {
  const panel = section(parent, "Affected Playlists");
  if (playlists.length) {
    scrollTable(panel, ["Playlist", "Direct Membership Impact"],
      playlists.toSorted(byName).map((playlist) => [playlist.name, describe(playlist)]));
  } else paragraph(panel, "No direct playlist memberships are affected.");
}

function labeledChoice(parent, type, name, label, onChange) {
  const field = document.createElement("label");
  field.className = "mutation-choice";
  const input = document.createElement("input");
  input.type = type;
  input.name = name;
  input.addEventListener("change", () => onChange(input.checked));
  field.append(input, label);
  parent.append(field);
}

function button(parent, label, onClick) {
  const control = document.createElement("button");
  control.type = "button";
  control.textContent = label;
  if (onClick) control.addEventListener("click", onClick);
  parent.append(control);
  return control;
}

function previewSource(problem, observation) {
  return {
    ...observation,
    mediaUrl: `/api/admin/catalog-problems/${problem.problem_id}/media?${new URLSearchParams({ path: observation.relative_path })}`,
  };
}

function renderDelete(content, { tracks, playlists }) {
  paragraph(content, `${tracks.length} ${tracks.length === 1 ? "song" : "songs"} selected.`);
  const selected = tracks.toSorted((a, b) => naturalSongOrder.compare(labelSong(a), labelSong(b)));
  scrollTable(section(content, "Affected Songs"), ["Artist", "Title"],
    selected.map((track) => [track.artist || "—", track.title || track.relative_path]));
  affectedPlaylists(content, playlists, ({ track_ids }) =>
    `${track_ids.length} selected ${track_ids.length === 1 ? "song" : "songs"}`);
  showMessage(messageHost(content), "Catalog records and their direct playlist memberships will be removed. Physical MP3 files will not be deleted.", "warning");
  paragraph(content, recatalog);
}

function renderReplacement(content, notice, workflow, update) {
  const { tracks: [original, replacement], playlists } = workflow.confirmation;
  songFacts(facts(section(content, "Original Song")), original, notice);
  songFacts(facts(section(content, "Replacement Song")), replacement, notice);
  affectedPlaylists(content, playlists, ({ track_ids }) => track_ids.includes(String(replacement.track_id))
    ? "Replacement already belongs to this playlist. Remove original membership."
    : "Transfer original membership to the replacement.");
  let consequence;
  labeledChoice(content, "checkbox", "delete-original", "Delete original song from catalog after replacement", (checked) => {
    workflow.deleteOriginal = checked;
    if (checked) showMessage(consequence, `The original catalog record will be deleted. ${recatalog}`, "warning");
    else showMessage(consequence, "Both songs will remain in the catalog.");
    update();
  });
  consequence = messageHost(content);
  showMessage(consequence, "Both songs will remain in the catalog.");
  paragraph(content, explanation);
}

function renderRelocation(content, notice, workflow, update) {
  const { problem } = workflow.confirmation;
  const list = facts(section(content, "Existing Catalog Record"));
  songFacts(list, problem.facts.original, notice);
  fingerprint(list, "Stored Fingerprint", problem.facts.original.fingerprint, notice);
  const panel = section(content, "Select Correct File");
  const choices = document.createElement("div");
  choices.className = "table-scroll";
  panel.append(choices);
  const preview = bindPreviewAction(button(panel, "Preview Song"), messageHost(panel));
  preview.update(null);
  const candidates = problem.facts.relocation_candidates.toSorted((a, b) =>
    naturalSongOrder.compare(a.relative_path, b.relative_path) || (a.relative_path < b.relative_path ? -1 : 1));
  for (const candidate of candidates) {
    labeledChoice(choices, "radio", "relocation-file", candidate.relative_path, () => {
      workflow.candidatePath = candidate.relative_path;
      preview.update(previewSource(problem, candidate));
      preview.clearNotice();
      update();
    });
  }
  paragraph(content, "The chosen file will be associated with the existing catalog record. Its identity, original Date Added, and playlist memberships will be preserved.");
  paragraph(content, "Remaining matching files will be reported as duplicates.");
  paragraph(content, explanation);
}

function renderConflict(content, notice, workflow, update) {
  const { problem, playlists, tracks } = workflow.confirmation;
  const entries = numberedConflictRecords(problem.facts.tracks);
  const summary = document.createElement("div");
  summary.className = "mutation-summary";
  const recordName = (index) => `#${index + 1} — ${labelSong(entries[index].original)}`;
  for (const [index, entry] of entries.entries()) {
    const { original, final, proposed } = entry;
    const observation = [entry.exact_observation, ...entry.relocation_candidates].find((item) =>
      item?.relative_path === final.relative_path && item.media_status === "valid"
        && item.metadata_status === "complete" && item.metadata_unexamined === false);
    const panel = section(content, recordName(index));
    paragraph(panel, "Original Catalog Record");
    const stored = facts(panel);
    songFacts(stored, original, notice);
    fingerprint(stored, "Stored Fingerprint", original.fingerprint, notice);
    fact(stored, "Direct Playlist Memberships", String(membershipCount(playlists, original.track_id)));
    paragraph(panel, "Current Physical File");
    const observed = facts(panel);
    songFacts(observed, observation, notice);
    if (observation.fingerprint !== original.fingerprint) {
      fingerprint(observed, "Observed Fingerprint", observation.fingerprint, notice);
    }
    if (proposed.fingerprint !== original.fingerprint && proposed.fingerprint !== observation.fingerprint) {
      fingerprint(observed, "Proposed Fingerprint", proposed.fingerprint, notice);
    }
    const preview = bindPreviewAction(button(panel, "Preview Song"), messageHost(panel));
    preview.update(previewSource(problem, observation));
    labeledChoice(panel, "radio", "retain-record", `Retain record #${index + 1}`, () => {
      workflow.retainedId = tracks.find((track) => String(track.track_id) === original.track_id).track_id;
      const removed = entries[1 - index].original.track_id;
      summary.replaceChildren();
      const impact = section(summary, "Resolution Summary");
      const list = facts(impact);
      fact(list, "Retain", recordName(index));
      fact(list, "Delete", recordName(1 - index));
      affectedPlaylists(summary, playlists, ({ track_ids }) =>
        !track_ids.includes(removed) ? "Retained record already belongs to this playlist."
          : track_ids.includes(original.track_id) ? "Consolidate both memberships into one."
            : "Transfer membership to the retained record.");
      showMessage(messageHost(summary), "The redundant catalog record will be deleted.", "warning");
      paragraph(summary, explanation);
      update();
    });
  }
  content.append(summary);
}

function successMessage(workflow, result) {
  const { operation } = workflow.selection;
  if (operation === "relocation") return "Relocation resolved. Existing playlist memberships preserved.";
  if (operation === "conflict") return "Fingerprint conflict resolved. Playlist memberships combined and redundant catalog record deleted.";
  const plural = (value, word) => `${value} ${word}${value === 1 ? "" : "s"}`;
  if (operation === "delete") {
    return `Deleted ${plural(result.deleted_records, "catalog record")} and removed ${plural(result.removed_memberships, "playlist membership")}.`;
  }
  return `Replaced song in ${plural(result.affected_playlists, "playlist")}${result.deleted_records
    ? " and deleted the original catalog record" : ""}.`;
}

export function installMutations({ hasUnsavedChanges, onSuccess }) {
  const dialog = byId("catalog-mutation-dialog");
  const notice = byId("catalog-mutation-status");
  const content = byId("catalog-mutation-content");
  const cancel = byId("cancel-catalog-mutation");
  const apply = byId("apply-catalog-mutation");
  const selector = byId("replacement-dialog");
  const selectorNotice = byId("replacement-notice");
  const selectorContent = byId("replacement-content");
  const details = byId("replacement-details");
  const next = byId("continue-replacement");
  let allowed = false;
  let workflow;
  let replacement;

  function workspacePrefix(operation) {
    return operation === "delete" || operation === "replace" ? "catalog" : "problems";
  }

  function workspaceNotice(operation) {
    return byId(`${workspacePrefix(operation)}-mutation-notice`);
  }

  function canInitiate(notice) {
    if (hasUnsavedChanges()) {
      showMessage(notice, "You have unsaved playlist changes. Please save or discard those changes before performing this operation.", "warning");
      return false;
    }
    return allowed;
  }

  function readConfirmation(selection) {
    return compositionRequest("/catalog-mutations/confirmation", { method: "POST", json: selection });
  }

  function update() {
    if (!workflow) return;
    const { selection, pending, confirmation, stale, deleteOriginal, retainedId, candidatePath } = workflow;
    const operation = selection.operation;
    const [, label, working] = actions[operation];
    const actionable = Boolean(confirmation) && (operation !== "conflict" || retainedId)
      && (operation !== "relocation" || candidatePath);
    apply.classList.toggle("danger", operation === "delete" || operation === "conflict" || Boolean(deleteOriginal));
    apply.disabled = !allowed || !actionable || pending || stale;
    apply.textContent = pending ? working : deleteOriginal ? "Replace and Delete" : label;
    cancel.disabled = pending;
    content.inert = pending;
  }

  const table = installSongTable("replacement", (row, id, track) => {
    trackCells(row, id, track, { showCatalogNotes: false });
  }, () => {
    details.disabled = !replacement?.ready || table.selected.size !== 1;
    next.disabled = details.disabled || !allowed;
  }, () => {
    if (!details.disabled) void replacement.openDetails(table.selected.values().next().value);
  }, { singleSelection: true });

  async function open(selection) {
    const feedback = workspaceNotice(selection.operation);
    if (dialog.open || !canInitiate(feedback)) return;
    const current = { selection, pending: false, stale: false, deleteOriginal: false };
    workflow = current;
    byId("catalog-mutation-heading").textContent = actions[selection.operation][0];
    content.replaceChildren();
    update();
    showMessage(feedback);
    showMessage(notice, "Loading confirmation…");
    showAdminModal(dialog);
    cancel.focus();
    byId("catalog-mutation-body").scrollTop = 0;
    try {
      const confirmation = await readConfirmation(selection);
      if (workflow !== current || !dialog.open) return;
      requireResponse(confirmation.tracks.every(validCatalogTrack) && Array.isArray(confirmation.playlists)
        && confirmation.tokens);
      current.confirmation = confirmation;
      showMessage(notice);
      if (selection.operation === "delete") renderDelete(content, confirmation);
      else if (selection.operation === "replace") renderReplacement(content, notice, current, update);
      else if (selection.operation === "relocation") renderRelocation(content, notice, current, update);
      else renderConflict(content, notice, current, update);
    } catch (error) {
      if (workflow !== current || !dialog.open) return;
      current.confirmation = null;
      showMessage(notice, error.message, "error");
    }
    update();
  }

  async function chooseReplacement(originalId, records, openDetails) {
    const selection = { operation: "replace", original_id: originalId };
    if (selector.open || !canInitiate(workspaceNotice("replace"))) return;
    const current = { selection, openDetails };
    replacement = current;
    details.disabled = next.disabled = true;
    selectorContent.hidden = true;
    showMessage(selectorNotice, "Loading original song…");
    showAdminModal(selector);
    try {
      const { tracks: [original], playlists } = await readConfirmation(selection);
      if (replacement !== current || !selector.open) return;
      requireResponse(validCatalogTrack(original));
      const originalFacts = byId("replacement-original");
      originalFacts.replaceChildren();
      songFacts(originalFacts, original, selectorNotice);
      fact(originalFacts, "Direct Playlist Memberships", String(playlists.length));
      const eligible = new Map([...records].filter(([id, track]) =>
        id !== originalId && track.media_status === "valid" && track.metadata_status === "complete"
          && track.artist !== null && track.title !== null
          && track.duration_seconds !== null && track.file_size_bytes !== null));
      current.ready = true;
      table.open(eligible, prepareSongSearch(eligible.values()), [], null, null, [], {
        artist: literalExpression(original.artist),
      });
      showMessage(selectorNotice);
      selectorContent.hidden = false;
      byId("replacement-artist").focus();
    } catch (error) {
      if (replacement === current && selector.open) showMessage(selectorNotice, error.message, "error");
    }
  }

  details.addEventListener("click", () => {
    if (!details.disabled) void replacement.openDetails(table.selected.values().next().value);
  });
  next.addEventListener("click", () => {
    if (next.disabled || !canInitiate(selectorNotice)) return;
    const selection = { ...replacement.selection, replacement_id: table.selected.values().next().value };
    selector.close();
    void open(selection);
  });

  cancel.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => {
    if (workflow?.pending) event.preventDefault();
  });
  apply.addEventListener("click", async () => {
    if (apply.disabled || !canInitiate(notice)) return;
    const current = workflow;
    const { selection, confirmation, retainedId, candidatePath, deleteOriginal } = current;
    const token = confirmation.tokens[retainedId ?? (deleteOriginal ? "delete" : "apply")];
    current.pending = true;
    update();
    showMessage(notice);
    try {
      const result = await compositionRequest("/catalog-mutations", {
        method: "POST",
        json: { selection, token, retained_id: retainedId, candidate_path: candidatePath, delete_original: deleteOriginal },
      });
      if (workflow !== current) return;
      requireResponse(count(result.deleted_records) && count(result.removed_memberships) && count(result.affected_playlists));
      dialog.close();
      showMessage(workspaceNotice(selection.operation), successMessage(current, result), "success");
      onSuccess();
      byId(`${workspacePrefix(selection.operation)}-heading`).focus({ preventScroll: true });
    } catch (error) {
      if (workflow !== current) return;
      current.stale = ["catalog_confirmation_stale", "catalog_resolution_stale"].includes(error.code);
      showMessage(notice, error.message, "error", current.stale ? "Cancel and review the operation again." : "");
      if (!current.stale && error.kind !== "http") onSuccess();
    } finally {
      current.pending = false;
      update();
      if (dialog.open) (apply.disabled ? cancel : apply).focus({ preventScroll: true });
    }
  });

  return {
    get allowed() { return allowed; },
    setAllowed(value) {
      allowed = value;
      if (selector.open) next.disabled = details.disabled || !allowed;
      update();
    },
    reset() {
      workflow = replacement = undefined;
      dialog.close();
      selector.close();
      table.reset();
      showMessage(workspaceNotice("delete"));
      showMessage(workspaceNotice("relocation"));
    },
    open,
    chooseReplacement,
  };
}
