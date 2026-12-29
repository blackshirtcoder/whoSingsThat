import { adminRequest } from "./admin-api.js?v=57";
import { fact } from "./admin-catalog.js?v=57";
import { showMessage } from "./admin-messages.js?v=57";
import { downloadAllPlaylists, playlistExportWarnings, unsavedWarning } from "./admin-portable-playlists.js?v=57";
import { byId, requireResponse, showAdminModal } from "./admin-ui.js?v=57";

const idle = { state: "idle", operation_id: null, active: false };
const number = new Intl.NumberFormat();
const percent = new Intl.NumberFormat(undefined, { style: "percent" });
const elapsed = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const resultCounts = [
  ["Files examined", "physical_recordings_examined"],
  ["Unchanged songs", "unchanged"], ["Updated songs", "updated"],
  ["Relocated songs", "relocated"], ["New songs", "newly_cataloged"],
  ["Total catalog songs", "final_total"],
];
const rebuildCounts = [
  ["Previous catalog songs removed", "songs"],
  ["Previous playlists removed", "playlists"],
  ["Previous Catalog Problems removed", "problems"],
];
const rebuildResultCounts = [
  ["Physical files inspected", "physical_recordings_examined"],
  ["New catalog songs added", "newly_cataloged"],
  ["New Catalog Problems identified", "outstanding_problems"],
];
const problemTypes = {
  missing_recording: "Missing file",
  duplicate_recording: "Duplicate song",
  ambiguous_relocation: "Ambiguous relocation",
  fingerprint_conflict: "Fingerprint conflict",
  invalid_media: "Invalid media",
  invalid_metadata: "Invalid metadata",
};

// A mutation can supersede an outstanding GET. Discard its response, then
// read again as soon as the outstanding request settles.
export function observeMaintenance(read, update, unavailable, {
  schedule = setTimeout, unschedule = clearTimeout,
} = {}) {
  let current = idle;
  let timer;
  let inFlight = false;
  let generation = 0;

  function publish(next) {
    const previous = current;
    current = next;
    update(next, previous);
  }

  async function poll() {
    if (inFlight) return;
    inFlight = true;
    const sent = generation;
    try {
      const next = await read();
      if (sent === generation) publish(next);
    } catch {
      if (sent === generation) unavailable();
    } finally {
      inFlight = false;
      timer = schedule(poll, sent !== generation ? 0 : current.active ? 250 : 2000);
    }
  }

  function refresh() {
    generation += 1;
    unschedule(timer);
    void poll();
  }

  void poll();
  return {
    get current() { return current; },
    accept(next) {
      publish(next);
      refresh();
    },
    refresh,
  };
}

export function reconciliationProgress({ progress, cancellation_pending, operation_type }) {
  const rows = [];
  let fraction = null;
  let message = operation_type === "rebuild" ? "Starting rebuild…" : "Starting reconciliation…";
  if (progress?.phase === "discovery") {
    const inspection = progress.discovery_stage === "inspection";
    message = inspection ? "Inspecting files…" : "Enumerating files…";
    rows.push(["Current directory", progress.relative_directory === "." ? "Catalog root" : progress.relative_directory ?? "—"]);
    if (inspection) {
      fraction = progress.fraction;
      rows.push(
        ["Examined", `${number.format(progress.examined)} of ${number.format(progress.inspection_total)} (${percent.format(fraction)})`],
        ["Healthy", number.format(progress.healthy)],
        ["Unhealthy", number.format(progress.unhealthy)],
      );
    } else rows.push(["Files discovered", number.format(progress.discovered)]);
  } else if (progress?.phase === "analysis") message = "Analyzing catalog…";
  else if (progress?.phase === "database_update") message = "Updating database…";
  else if (progress?.phase === "metadata") {
    const { processed, total, updated, failed } = progress.metadata;
    message = "Looking up metadata for all four collections…";
    fraction = progress.fraction;
    rows.push(
      ["Checked", `${number.format(processed)} of ${number.format(total)}`],
      ["Recordings updated", number.format(updated)],
      ["Lookup failures", number.format(failed)],
    );
  }
  return { message: cancellation_pending ? "Canceling…" : message, fraction, rows };
}

function terminalMessage(snapshot) {
  const canceled = snapshot.state === "canceled";
  if (snapshot.operation_type === "rebuild") {
    const outcome = canceled ? "Rebuild canceled." : "Rebuild failed.";
    const assurance = "The existing catalog, playlists, and Catalog Problems remain unchanged.";
    return [outcome, assurance, !canceled && snapshot.failure].filter(Boolean).join(" ");
  }
  return canceled ? "Catalog reconciliation was canceled." : snapshot.failure || "Catalog reconciliation failed.";
}

export function installMaintenance(catalog, catalogProblems, {
  openProblems, updateMutationAvailability, updatePlaylistAvailability, resetWorkspaces, hasUnsavedChanges,
  isHistoryVisible,
}) {
  const action = byId("catalog-maintenance");
  const rebuild = byId("catalog-rebuild");
  const confirmation = byId("rebuild-confirmation-dialog");
  const confirmationNotice = byId("rebuild-confirmation-notice");
  const rebuildCancel = byId("rebuild-cancel");
  const rebuildSubmit = byId("rebuild-submit");
  const rebuildExport = byId("rebuild-export");
  const viewResults = byId("catalog-results");
  const viewProblems = byId("results-view-problems");
  const notice = byId("maintenance-notice");
  const progressDialog = byId("maintenance-progress-dialog");
  const progressNotice = byId("maintenance-progress-notice");
  const outcomeDialog = byId("maintenance-results-dialog");
  const settingsDialog = byId("playback-scoring-dialog");
  const cancel = byId("cancel-maintenance");
  let starting = false;
  let reviewing;
  let exporting = false;
  let lastRebuild;
  let canceling;
  let progressId;
  let outcomeId;
  let statusUnavailable = false;
  let cancelError = "";
  let previousProgress;
  let outcomeNotice = false;
  let deferredOutcome;

  function renderProgress(snapshot) {
    if (!progressDialog.open || snapshot.operation_id !== progressId) return;
    const pending = snapshot.cancellation_pending;
    cancel.disabled = !snapshot.cancellation_available || pending || canceling === progressId;
    const progress = reconciliationProgress(snapshot);
    const serialized = JSON.stringify(progress);
    if (serialized !== previousProgress) {
      previousProgress = serialized;
      byId("maintenance-phase").textContent = progress.message;
      const bar = byId("maintenance-progress");
      if (progress.fraction === null) bar.removeAttribute("value");
      else bar.value = progress.fraction;
      const counts = byId("maintenance-counts");
      counts.replaceChildren();
      for (const [label, value] of progress.rows) fact(counts, label, value);
    }
    const cancellation = byId("maintenance-cancellation");
    const explanation = pending ? "Waiting for the operation to stop."
      : snapshot.progress?.phase === "database_update" ? "The database transaction is being completed."
      : snapshot.progress?.phase === "metadata" ? "Cancel after the current lookup to keep catalog changes and completed updates. Reconcile again to retry gaps."
      : snapshot.cancellation_available ? "Canceling before the database update leaves the catalog unchanged." : "";
    if (cancellation.textContent !== explanation) cancellation.textContent = explanation;
    const message = cancelError || (statusUnavailable ? "Maintenance status is temporarily unavailable. Monitoring will resume when the server responds." : "");
    if (progressNotice.dataset.message !== message) {
      progressNotice.dataset.message = message;
      showMessage(progressNotice, message, cancelError ? "error" : "warning");
    }
  }

  function openProgress(snapshot) {
    progressId = snapshot.operation_id;
    byId("maintenance-progress-heading").textContent =
      snapshot.operation_type === "rebuild" ? "Rebuild Catalog Progress" : "Reconciliation Progress";
    if (!progressDialog.open) showAdminModal(progressDialog);
    renderProgress(snapshot);
  }

  function openOutcome(snapshot) {
    if (settingsDialog.open) {
      deferredOutcome = snapshot;
      return;
    }
    outcomeId = snapshot.operation_id;
    const success = snapshot.state === "succeeded";
    const rebuilt = snapshot.operation_type === "rebuild";
    const message = byId("maintenance-outcome");
    const summary = byId("maintenance-summary");
    const problems = byId("maintenance-problems");
    const title = rebuilt ? "Rebuild Catalog" : "Reconciliation";
    byId("maintenance-results-heading").textContent = `${title} ${success ? "Results" : "Outcome"}`;
    byId("maintenance-summary-heading").textContent = `${title} Summary`;
    byId("rebuild-results-guidance").hidden = !rebuilt;
    viewProblems.textContent = rebuilt ? "View Catalog Problems" : "View Problems";
    summary.replaceChildren();
    problems.replaceChildren();
    byId("maintenance-success-content").hidden = !success;
    viewProblems.disabled = !success || !(snapshot.result.summary.outstanding_problems > 0);
    viewProblems.hidden = rebuilt && viewProblems.disabled;
    if (success) {
      const { elapsed_seconds, summary: counts } = snapshot.result;
      showMessage(message, rebuilt ? "Catalog rebuild completed successfully." : "Catalog reconciliation completed successfully.", "success");
      fact(summary, "Total elapsed time", `${elapsed.format(elapsed_seconds)} seconds`);
      if (rebuilt) {
        for (const [label, key] of rebuildCounts) fact(summary, label, number.format(counts.removed[key]));
      }
      for (const [label, key] of rebuilt ? rebuildResultCounts : resultCounts) fact(summary, label, number.format(counts[key]));
      const metadata = snapshot.result.metadata;
      if (metadata) {
        if (metadata.canceled) {
          showMessage(message, "Catalog saved. Metadata lookup canceled. Reconcile again to retry missing values.", "warning");
        } else if (metadata.interrupted) {
          fact(summary, "Metadata lookup", "Stopped early. See the server log.");
        }
        fact(summary, "Metadata checked", `${number.format(metadata.processed)} of ${number.format(metadata.total)}`);
        fact(summary, "Recordings with metadata added", number.format(metadata.updated));
        fact(summary, "Still missing metadata", number.format(metadata.incomplete));
        if (metadata.failed) fact(summary, "Lookup failures", number.format(metadata.failed));
        if (metadata.skipped) fact(summary, "Missing artist or title", number.format(metadata.skipped));
      }
      if (counts.outstanding_problems) {
        const list = document.createElement("ul");
        for (const [type, count] of counts.problems_by_type) {
          if (!count) continue;
          const item = document.createElement("li");
          item.textContent = `${problemTypes[type] ?? type} · ${number.format(count)}`;
          list.append(item);
        }
        problems.append(list);
      } else {
        const empty = document.createElement("p");
        empty.textContent = "No outstanding catalog problems.";
        problems.append(empty);
      }
      const total = document.createElement("p");
      total.className = "catalog-problem-total";
      total.textContent = `Total outstanding problems · ${number.format(counts.outstanding_problems)}`;
      problems.append(total);
    } else {
      showMessage(message, terminalMessage(snapshot), snapshot.state === "canceled" ? "warning" : "error");
    }
    if (!outcomeDialog.open) showAdminModal(outcomeDialog);
  }

  function renderActions(snapshot) {
    const rebuilding = snapshot.active && snapshot.operation_type === "rebuild";
    action.textContent = snapshot.active && !rebuilding ? "Reconciliation Progress" : "Reconcile Catalog";
    action.disabled = starting || rebuilding;
    rebuild.textContent = rebuilding ? "View Progress…" : "Rebuild Catalog…";
    rebuild.disabled = starting || (snapshot.active && !rebuilding);
    rebuildSubmit.disabled = starting || exporting || snapshot.active || !reviewing?.fingerprint;
    rebuildCancel.disabled = starting;
    rebuildExport.disabled = starting || exporting;
    viewResults.hidden = snapshot.state !== "succeeded";
    viewResults.textContent = snapshot.operation_type === "rebuild" ? "Rebuild Catalog Results" : "Reconciliation Results";
    updatePlaylistAvailability(!rebuilding);
  }

  function update(next, previous) {
    statusUnavailable = false;
    updateMutationAvailability(next.catalog_mutations_allowed === true && !starting);
    const changed = next.operation_id !== previous.operation_id;
    if (changed) {
      cancelError = "";
      if (outcomeDialog.open && next.operation_id !== outcomeId) outcomeDialog.close();
      if (outcomeNotice) {
        showMessage(notice);
        outcomeNotice = false;
      }
    }
    renderActions(next);
    const terminal = !next.active && next.state !== "idle";
    const completed = terminal && (changed || previous.active);
    if (progressDialog.open && (!next.active || next.operation_id !== progressId)) progressDialog.close();
    if (next.last_successful_rebuild_id && next.last_successful_rebuild_id !== lastRebuild) {
      lastRebuild = next.last_successful_rebuild_id;
      if (confirmation.open && !starting) closeConfirmation();
      resetWorkspaces();
    }
    if (completed && next.state === "succeeded" && next.operation_type !== "rebuild") {
      catalog.reconcileCompleted();
      catalogProblems.reconcileCompleted(next.operation_id);
    }
    if (completed && next.operation_type === "rebuild" && (catalog.visible || previous.active && !isHistoryVisible())) {
      openOutcome(next);
    } else if (completed && !changed && previous.active) {
      if (catalog.visible) openOutcome(next);
      else if (next.state !== "succeeded") {
        outcomeNotice = true;
        showMessage(notice, terminalMessage(next), next.state === "canceled" ? "warning" : "error");
      }
    }
    renderProgress(next);
  }

  async function read() {
    const snapshot = await adminRequest("/maintenance", { signal: AbortSignal.timeout(10000) });
    requireResponse(["idle", "running", "succeeded", "canceled", "failed"].includes(snapshot.state)
      && snapshot.active === (snapshot.state === "running")
      && (snapshot.state === "idle" ? snapshot.operation_id === null : typeof snapshot.operation_id === "string")
      && (snapshot.state !== "succeeded" || snapshot.result?.summary));
    return snapshot;
  }

  const monitor = observeMaintenance(read, update, () => {
    statusUnavailable = true;
    updateMutationAvailability(false);
    renderProgress(monitor.current);
  });

  async function start(operationType, fingerprint) {
    const before = monitor.current;
    starting = true;
    updateMutationAvailability(false);
    renderActions(before);
    showMessage(notice);
    outcomeNotice = false;
    try {
      const options = { method: "POST" };
      if (fingerprint) options.json = { confirmed_fingerprint: fingerprint };
      const { operation_id: id } = await adminRequest(`/maintenance/${operationType}`, options);
      requireResponse(typeof id === "string");
      if (operationType === "rebuild") closeConfirmation();
      if (monitor.current.operation_id === before.operation_id) {
        monitor.accept({ ...idle, operation_id: id, operation_type: operationType, state: "running", active: true });
      } else monitor.refresh();
      const current = monitor.current;
      if (catalog.visible && current.operation_id === id) {
        if (current.active) openProgress(current);
        else if (outcomeId !== id) openOutcome(current);
      }
    } catch (error) {
      if (operationType === "rebuild" && confirmation.open) {
        if (error.code === "stale_rebuild_confirmation") await reviewConfirmation(error.message);
        else showMessage(confirmationNotice, `Could not start rebuild. ${error.message}`, "error");
      } else {
        showMessage(notice, `Could not start reconciliation. ${error.message}`, "error");
      }
      monitor.refresh();
    } finally {
      starting = false;
      updateMutationAvailability(monitor.current.catalog_mutations_allowed === true && !statusUnavailable);
      renderActions(monitor.current);
      if (confirmation.open) rebuildCancel.focus();
    }
  }

  function closeConfirmation() {
    reviewing = undefined;
    confirmation.close();
  }

  async function reviewConfirmation(warning) {
    const review = reviewing = {};
    const counts = byId("rebuild-confirmation-counts");
    counts.replaceChildren();
    renderActions(monitor.current);
    showMessage(confirmationNotice, "Loading rebuild confirmation…");
    try {
      const state = await adminRequest("/maintenance/rebuild-confirmation");
      if (reviewing !== review) return;
      requireResponse(typeof state.fingerprint === "string" && ["songs", "playlists", "problems"]
        .every((key) => Number.isSafeInteger(state[key]) && state[key] >= 0));
      for (const [label, key] of [["Catalog songs", "songs"], ["Playlists", "playlists"], ["Catalog Problems", "problems"]]) {
        fact(counts, label, number.format(state[key]));
      }
      review.fingerprint = state.fingerprint;
      showMessage(confirmationNotice, warning || "", "warning");
    } catch (error) {
      if (reviewing === review) showMessage(confirmationNotice, `Could not load rebuild confirmation. ${error.message}`, "error");
    } finally {
      renderActions(monitor.current);
    }
  }

  action.addEventListener("click", () => {
    if (starting) return;
    if (monitor.current.active) openProgress(monitor.current);
    else void start("reconcile");
  });

  rebuild.addEventListener("click", () => {
    if (starting) return;
    if (monitor.current.active) {
      openProgress(monitor.current);
      return;
    }
    if (hasUnsavedChanges()) {
      showMessage(notice, unsavedWarning, "warning");
      return;
    }
    showMessage(notice);
    showMessage(byId("rebuild-export-notice"));
    showAdminModal(confirmation);
    confirmation.querySelector(".dialog-body").scrollTop = 0;
    void reviewConfirmation();
  });

  rebuildCancel.addEventListener("click", closeConfirmation);
  confirmation.addEventListener("cancel", (event) => {
    event.preventDefault();
    if (!starting) closeConfirmation();
  });
  rebuildSubmit.addEventListener("click", () => {
    if (!rebuildSubmit.disabled && !hasUnsavedChanges()) void start("rebuild", reviewing.fingerprint);
  });
  rebuildExport.addEventListener("click", async () => {
    const notice = byId("rebuild-export-notice");
    exporting = true;
    renderActions(monitor.current);
    showMessage(notice, "Exporting playlists…");
    try {
      const warnings = playlistExportWarnings(await downloadAllPlaylists());
      showMessage(notice, warnings.join(" ") || "Playlist export sent to your browser for download.", warnings.length ? "warning" : "success");
    } catch (error) {
      showMessage(notice, error.message, "error");
    } finally {
      exporting = false;
      renderActions(monitor.current);
    }
  });

  cancel.addEventListener("click", async () => {
    const current = monitor.current;
    const id = current.operation_id;
    if (id !== progressId || !current.active || !current.cancellation_available || canceling === id) return;
    canceling = id;
    cancelError = "";
    renderProgress(current);
    try {
      const next = await adminRequest(`/maintenance/${id}/cancel`, { method: "POST" });
      requireResponse(next.operation_id === id);
      if (monitor.current.operation_id === id && monitor.current.active) monitor.accept(next);
    } catch (error) {
      if (monitor.current.operation_id === id && monitor.current.active) cancelError = error.message;
    } finally {
      if (canceling === id) canceling = undefined;
      renderProgress(monitor.current);
      monitor.refresh();
    }
  });

  viewProblems.addEventListener("click", () => {
    if (viewProblems.disabled || !outcomeDialog.open) return;
    outcomeDialog.close();
    openProblems();
  });

  settingsDialog.addEventListener("close", () => {
    if (deferredOutcome && deferredOutcome.operation_id === monitor.current.operation_id) {
      openOutcome(deferredOutcome);
    }
    deferredOutcome = undefined;
  });

  viewResults.addEventListener("click", () => {
    if (monitor.current.state === "succeeded") openOutcome(monitor.current);
  });
}
