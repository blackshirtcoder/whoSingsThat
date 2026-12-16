import { adminRequest } from "./admin-api.js?v=37";
import { showMessage } from "./admin-messages.js?v=37";
import { renderProblemDetails } from "./admin-problem-details.js?v=37";
import { naturalSongOrder } from "./admin-song-query.js?v=37";
import { bindRowSelection, byId, cell, requireResponse, sortableHeadings, updateSortHeadings } from "./admin-ui.js?v=37";

const labels = new Map([
  ["missing_recording", "Missing file"],
  ["duplicate_recording", "Duplicate song"],
  ["ambiguous_relocation", "Ambiguous relocation"],
  ["fingerprint_conflict", "Fingerprint conflict"],
  ["invalid_media", "Invalid media"],
  ["invalid_metadata", "Invalid metadata"],
]);
const route = "/catalog-problems";
const number = new Intl.NumberFormat();
const date = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "medium" });
const columns = [["problem_type", "Problem Type"], ["subject", "Artist / Title or File"], ["resolution", "Resolution"]];
const subject = ({ artist, title, relative_path }) =>
  artist && title ? `${artist} / ${title}` : relative_path || artist || title;

export function sortProblems(problems, field, direction) {
  const text = (a, b) => naturalSongOrder.compare(a, b);
  const order = {
    problem_type: (a, b) => text(labels.get(a.problem_type), labels.get(b.problem_type)),
    subject(a, b, sign = 1) {
      const first = subject(a);
      const second = subject(b);
      if (!first || !second) return Number(!first) - Number(!second);
      return sign * text(a.artist && a.title ? a.artist : first, b.artist && b.title ? b.artist : second)
        || text(a.artist && a.title ? a.title : "", b.artist && b.title ? b.title : "");
    },
    resolution: (a, b) => text(a.resolution, b.resolution),
  };
  return problems.toSorted((a, b) =>
    (field === "subject" ? order.subject(a, b, direction) : direction * order[field](a, b))
    || order.subject(a, b) || order.problem_type(a, b) || order.resolution(a, b)
    || (BigInt(a.problem_id) < BigInt(b.problem_id) ? -1 : Number(a.problem_id !== b.problem_id)));
}

function installDivider(panels, divider) {
  let share = 50;
  let drag;
  function resize(value) {
    share = Math.round(Math.max(20, Math.min(80, value)));
    panels.style.setProperty("--problems-table-share", `${share}fr`);
    panels.style.setProperty("--problems-details-share", `${100 - share}fr`);
    divider.setAttribute("aria-valuenow", share);
  }
  divider.addEventListener("pointerdown", (event) => {
    if (event.button !== 0 || drag) return;
    drag = { pointer: event.pointerId, offset: event.clientY - divider.getBoundingClientRect().top };
    divider.setPointerCapture(event.pointerId);
  });
  divider.addEventListener("pointermove", (event) => {
    if (event.pointerId !== drag?.pointer) return;
    const rect = panels.getBoundingClientRect();
    resize(100 * (event.clientY - drag.offset - rect.top) / (rect.height - divider.offsetHeight));
  });
  divider.addEventListener("lostpointercapture", () => { drag = undefined; });
  divider.addEventListener("keydown", (event) => {
    const values = { ArrowUp: share - 5, ArrowDown: share + 5, Home: 20, End: 80 };
    if (!Object.hasOwn(values, event.key)) return;
    event.preventDefault();
    resize(values[event.key]);
  });
  return () => resize(50);
}

export function installCatalogProblems(mutations) {
  const workspace = byId("problems-workspace");
  const refreshButton = byId("problems-refresh");
  const filter = byId("problems-filter");
  const table = byId("problems-table");
  const body = table.tBodies[0];
  const viewport = byId("problems-table-scroll");
  const counts = byId("problems-counts");
  const notice = byId("problems-notice");
  const empty = byId("problems-empty");
  const detail = byId("problem-details");
  const detailStatus = byId("problem-details-status");
  const detailNotice = byId("problem-details-notice");
  const content = byId("problem-details-content");
  let problems = [];
  let loaded = false;
  let stale = true;
  let loading = false;
  let selectedId = null;
  let request = 0;
  let detailRequest = 0;
  let field = "problem_type";
  let direction = 1;
  let lastCompletion;
  let resolveButton;
  let tableScroll = [0, 0];
  let detailScroll = [0, 0];

  for (const [type, label] of labels) filter.add(new Option(label, type));
  const resetDivider = installDivider(byId("problems-panels"), byId("problems-divider"));
  const headers = sortableHeadings(table.tHead.rows[0], columns, (key) => {
    direction = field === key ? -direction : 1;
    field = key;
    render();
  });

  function resetDetails(message = "Select a catalog problem to view its details.") {
    detailRequest += 1;
    selectedId = null;
    resolveButton = null;
    detailStatus.textContent = message;
    showMessage(detailNotice);
    content.replaceChildren();
    detail.scrollTo(0, 0);
    detailScroll = [0, 0];
  }

  function render() {
    const matching = sortProblems(problems.filter((row) => !filter.value || filter.value === row.problem_type), field, direction);
    if (selectedId !== null && !matching.some((row) => row.problem_id === selectedId)) resetDetails();
    const rows = document.createDocumentFragment();
    let tabStop;
    for (const problem of matching) {
      const row = document.createElement("tr");
      row.dataset.problemId = problem.problem_id;
      row.tabIndex = -1;
      const selected = problem.problem_id === selectedId;
      row.setAttribute("aria-selected", String(selected));
      if (selected || !tabStop) tabStop = row;
      cell(row, labels.get(problem.problem_type));
      cell(row, subject(problem) || "—").className = "problem-subject";
      cell(row, problem.resolution);
      rows.append(row);
    }
    if (tabStop) tabStop.tabIndex = 0;
    updateSortHeadings(headers, field, direction);
    body.replaceChildren(rows);
    table.hidden = !matching.length;
    counts.textContent = loaded
      ? `${number.format(problems.length)} catalog ${problems.length === 1 ? "problem" : "problems"} · ${number.format(matching.length)} matching` : "";
    empty.textContent = problems.length && !matching.length ? "No matching catalog problems." : "";
  }

  async function select(row) {
    if (loading) return;
    const id = row.dataset.problemId;
    row.focus();
    if (id === selectedId && detailNotice.dataset.severity !== "error") return;
    resetDetails("Loading problem details…");
    body.querySelector('[aria-selected="true"]')?.setAttribute("aria-selected", "false");
    const formerTabStop = body.querySelector('[tabindex="0"]');
    if (formerTabStop) formerTabStop.tabIndex = -1;
    row.tabIndex = 0;
    row.setAttribute("aria-selected", "true");
    selectedId = id;
    const sequence = detailRequest;
    try {
      const result = await adminRequest(`${route}/${id}`);
      if (sequence !== detailRequest) return;
      requireResponse(result.problem_id === id && labels.has(result.problem_type)
        && result.facts && Array.isArray(result.relative_paths) && Array.isArray(result.track_ids));
      detailStatus.textContent = "";
      if (result.resolution === "Assisted") {
        const relocation = result.problem_type === "ambiguous_relocation";
        resolveButton = document.createElement("button");
        resolveButton.type = "button";
        resolveButton.textContent = relocation ? "Resolve Relocation" : "Resolve Conflict";
        resolveButton.setAttribute("aria-haspopup", "dialog");
        resolveButton.disabled = !mutations.allowed;
        resolveButton.addEventListener("click", () => void mutations.open({
          operation: relocation ? "relocation" : "conflict", problem_id: BigInt(id),
        }));
      }
      renderProblemDetails(content, result, labels.get(result.problem_type), detailNotice, resolveButton);
    } catch (error) {
      if (sequence !== detailRequest) return;
      if (error.code === "catalog_problem_not_found") {
        resetDetails();
        render();
        if (!workspace.hidden) refreshButton.focus();
        showMessage(detailNotice, `${error.message} Use Refresh Table to load the current results.`, "info");
      } else {
        detailStatus.textContent = "";
        showMessage(detailNotice, `Could not load problem details. ${error.message}`, "error");
      }
    }
  }

  async function refresh() {
    const sequence = ++request;
    loading = refreshButton.disabled = true;
    resetDetails();
    render();
    viewport.scrollTo(0, 0);
    tableScroll = [0, 0];
    showMessage(notice, loaded ? "Refreshing catalog problems…" : "Loading catalog problems…");
    try {
      const result = await adminRequest(route);
      if (sequence !== request) return;
      requireResponse(Array.isArray(result.problems) && result.total === result.problems.length
        && result.problems.every((item) => /^\d+$/.test(item.problem_id) && labels.has(item.problem_type)
          && ["Assisted", "External"].includes(item.resolution))
        && (result.last_successful_reconciliation_at === null
          || Number.isFinite(Date.parse(result.last_successful_reconciliation_at))));
      const timestamp = result.last_successful_reconciliation_at;
      byId("problems-timestamp").textContent = `Last successful reconciliation: ${timestamp ? date.format(new Date(timestamp)) : "None"}`;
      problems = result.problems;
      loaded = true;
      stale = false;
      render();
      if (problems.length) showMessage(notice);
      else if (timestamp) showMessage(notice, "No outstanding catalog problems.", "success");
      else showMessage(notice, "The catalog has not yet been reconciled.");
    } catch (error) {
      if (sequence !== request) return;
      if (!loaded) byId("problems-timestamp").textContent = "Last successful reconciliation: Unavailable";
      showMessage(notice, `Could not load catalog problems. ${error.message}${loaded ? " Showing the last loaded results." : ""}`, "error");
    } finally {
      if (sequence === request) loading = refreshButton.disabled = false;
    }
  }

  bindRowSelection(body, (row) => void select(row));
  filter.addEventListener("change", () => {
    render();
    viewport.scrollTop = 0;
  });
  refreshButton.addEventListener("click", () => void refresh());

  function invalidate() {
    stale = true;
    if (!workspace.hidden) void refresh();
    else {
      request += 1;
      loading = refreshButton.disabled = false;
      resetDetails();
      tableScroll = [0, 0];
      render();
    }
  }

  return {
    updateActions() { if (resolveButton) resolveButton.disabled = !mutations.allowed; },
    invalidate,
    enter(fresh) {
      if (fresh) {
        filter.value = "";
        void refresh();
      } else if (stale && !loading) void refresh();
      else {
        viewport.scrollTo(...tableScroll);
        detail.scrollTo(...detailScroll);
      }
    },
    leave() {
      tableScroll = [viewport.scrollLeft, viewport.scrollTop];
      detailScroll = [detail.scrollLeft, detail.scrollTop];
    },
    rebuildCompleted() {
      problems = [];
      loaded = false;
      filter.value = "";
      field = "problem_type";
      direction = 1;
      resetDivider();
      viewport.scrollTo(0, 0);
      byId("problems-timestamp").textContent = "";
      showMessage(notice);
      invalidate();
    },
    reconcileCompleted(operationId) {
      if (lastCompletion === operationId) return;
      lastCompletion = operationId;
      invalidate();
    },
  };
}
