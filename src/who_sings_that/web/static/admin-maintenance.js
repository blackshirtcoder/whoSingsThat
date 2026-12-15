import { adminRequest } from "./admin-api.js?v=35";
import { fact } from "./admin-catalog.js?v=35";
import { showMessage } from "./admin-messages.js?v=35";
import { byId, requireResponse, showAdminModal } from "./admin-ui.js?v=35";

const idle = { state: "idle", operation_id: null, active: false };
const number = new Intl.NumberFormat();
const percent = new Intl.NumberFormat(undefined, { style: "percent" });
const elapsed = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 });
const resultCounts = [
  ["Recordings examined", "physical_recordings_examined"],
  ["Unchanged recordings", "unchanged"], ["Updated recordings", "updated"],
  ["Relocated recordings", "relocated"], ["New recordings", "newly_cataloged"],
  ["Total catalog recordings", "final_total"],
];
const problemTypes = {
  missing_recording: "Missing recording",
  duplicate_recording: "Duplicate recording",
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

export function reconciliationProgress({ progress, cancellation_pending }) {
  const rows = [];
  let fraction = null;
  let message = "Starting reconciliation…";
  if (progress?.phase === "discovery") {
    const inspection = progress.discovery_stage === "inspection";
    message = inspection ? "Inspecting recordings…" : "Enumerating recordings…";
    rows.push(["Current directory", progress.relative_directory === "." ? "Catalog root" : progress.relative_directory ?? "—"]);
    if (inspection) {
      fraction = progress.fraction;
      rows.push(
        ["Examined", `${number.format(progress.examined)} of ${number.format(progress.inspection_total)} (${percent.format(fraction)})`],
        ["Healthy", number.format(progress.healthy)],
        ["Unhealthy", number.format(progress.unhealthy)],
      );
    } else rows.push(["Recordings discovered", number.format(progress.discovered)]);
  } else if (progress?.phase === "analysis") message = "Analyzing catalog…";
  else if (progress?.phase === "database_update") message = "Updating database…";
  return { message: cancellation_pending ? "Canceling…" : message, fraction, rows };
}

export function installMaintenance(catalog, catalogProblems, openProblems, updateMutationAvailability) {
  const action = byId("catalog-maintenance");
  const viewResults = byId("catalog-results");
  const viewProblems = byId("results-view-problems");
  const notice = byId("maintenance-notice");
  const progressDialog = byId("maintenance-progress-dialog");
  const progressNotice = byId("maintenance-progress-notice");
  const outcomeDialog = byId("maintenance-results-dialog");
  const cancel = byId("cancel-maintenance");
  let starting = false;
  let canceling;
  let progressId;
  let outcomeId;
  let statusUnavailable = false;
  let cancelError = "";
  let previousProgress;
  let outcomeNotice = false;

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
    if (!progressDialog.open) showAdminModal(progressDialog);
    renderProgress(snapshot);
  }

  function openOutcome(snapshot) {
    outcomeId = snapshot.operation_id;
    const success = snapshot.state === "succeeded";
    const message = byId("maintenance-outcome");
    const summary = byId("maintenance-summary");
    const problems = byId("maintenance-problems");
    byId("maintenance-results-heading").textContent = success ? "Reconciliation Results" : "Reconciliation Outcome";
    summary.replaceChildren();
    problems.replaceChildren();
    byId("maintenance-success-content").hidden = !success;
    viewProblems.disabled = !success || !(snapshot.result.summary.outstanding_problems > 0);
    if (success) {
      const { elapsed_seconds, summary: counts } = snapshot.result;
      showMessage(message, "Catalog reconciliation completed successfully.", "success");
      fact(summary, "Total elapsed time", `${elapsed.format(elapsed_seconds)} seconds`);
      for (const [label, key] of resultCounts) fact(summary, label, number.format(counts[key]));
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
    } else if (snapshot.state === "canceled") {
      showMessage(message, "Catalog reconciliation was canceled.", "warning");
    } else {
      showMessage(message, snapshot.failure || "Catalog reconciliation failed.", "error");
    }
    if (!outcomeDialog.open) showAdminModal(outcomeDialog);
  }

  function renderActions(snapshot) {
    action.textContent = snapshot.active ? "Reconciliation Progress" : "Reconcile Catalog";
    action.disabled = starting;
    viewResults.hidden = snapshot.state !== "succeeded";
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
    if (completed && next.state === "succeeded") {
      catalog.reconcileCompleted();
      catalogProblems.reconcileCompleted(next.operation_id);
    }
    if (completed && !changed && previous.active) {
      if (catalog.visible) openOutcome(next);
      else if (next.state !== "succeeded") {
        outcomeNotice = true;
        showMessage(notice, next.state === "canceled" ? "Catalog reconciliation was canceled."
          : next.failure || "Catalog reconciliation failed.", next.state === "canceled" ? "warning" : "error");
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

  action.addEventListener("click", async () => {
    if (starting) return;
    const before = monitor.current;
    if (before.active) {
      openProgress(before);
      return;
    }
    starting = true;
    updateMutationAvailability(false);
    renderActions(before);
    showMessage(notice);
    outcomeNotice = false;
    try {
      const { operation_id: id } = await adminRequest("/maintenance/reconcile", { method: "POST" });
      requireResponse(typeof id === "string");
      const latest = monitor.current;
      if (latest.operation_id === before.operation_id) {
        monitor.accept({ ...idle, operation_id: id, state: "running", active: true });
      } else monitor.refresh();
      const current = monitor.current;
      if (catalog.visible && current.operation_id === id) {
        if (current.active) openProgress(current);
        else if (outcomeId !== id) openOutcome(current);
      }
    } catch (error) {
      showMessage(notice, `Could not start reconciliation. ${error.message}`, "error");
      monitor.refresh();
    } finally {
      starting = false;
      updateMutationAvailability(monitor.current.catalog_mutations_allowed === true && !statusUnavailable);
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

  viewResults.addEventListener("click", () => {
    if (monitor.current.state === "succeeded") openOutcome(monitor.current);
  });
}
