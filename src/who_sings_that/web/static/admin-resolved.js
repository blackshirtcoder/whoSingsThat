import { showMessage } from "./admin-messages.js?v=22";
import { prepareSongSearch, songDirectories } from "./admin-song-query.js?v=22";
import { installSongTable, trackCells } from "./admin-song-table.js?v=22";
import { byId, cell, count, requireResponse, validCatalogTrack, validPlaylist } from "./admin-ui.js?v=22";

const format = new Intl.NumberFormat();
const labeledCount = (value, noun) => `${format.format(value)} ${noun}${value === 1 ? "" : "s"}`;
const mediaConditions = [
  ["invalid", "invalid_mp3", "Invalid MP3"],
  ["unreadable", "file_unreadable", "Inaccessible"],
  ["missing", "file_missing", "Missing"],
];

const directColor = "#808080";
const childColors = [
  "#F00000", "#0055FF", "#00B000", "#FFDF00", "#8500D0",
  "#FF8000", "#00DCE8", "#151515", "#FF87AC", "#006030",
  "#FFFFFF", "#854214", "#F000C8", "#80BFFF", "#800020",
];
const playlistNames = new Intl.Collator("en", { sensitivity: "base" });

export function resolvedMembership({ direct_children, tracks }) {
  const direct = { label: "Direct membership", color: directColor, count: 0, order: 0 };
  const children = direct_children.map(({ playlist }) => playlist).sort((a, b) =>
    playlistNames.compare(a.name, b.name)
    || (a.playlist_id > b.playlist_id) - (a.playlist_id < b.playlist_id));
  const childEntries = new Map(children.map(({ playlist_id, name }, index) => [
    playlist_id, { label: name, color: childColors[index % childColors.length], count: 0, order: index + 1 },
  ]));
  requireResponse(childEntries.size === children.length);

  const byTrack = new Map();
  for (const { track, is_direct, inherited_from_child_ids } of tracks) {
    const inherited = [...new Set(inherited_from_child_ids)].map((id) => childEntries.get(id));
    requireResponse(inherited.every(Boolean) && (is_direct || inherited.length > 0));
    inherited.sort((a, b) => a.order - b.order);
    const entries = is_direct ? [direct, ...inherited] : inherited;
    for (const entry of entries) entry.count += 1;
    byTrack.set(track.track_id, entries);
  }
  requireResponse(byTrack.size === tracks.length);
  return { legend: [direct, ...childEntries.values()], byTrack };
}

function membershipDot({ label, color }) {
  const dot = document.createElement("span");
  dot.className = "membership-dot";
  dot.style.setProperty("--membership-color", color);
  dot.title = label;
  dot.setAttribute("aria-hidden", "true");
  return dot;
}

function renderLegend(container, entries) {
  const fragment = document.createDocumentFragment();
  for (const entry of entries) {
    const item = document.createElement("li");
    const text = document.createElement("span");
    text.textContent = `${entry.label} (${format.format(entry.count)})`;
    item.append(membershipDot(entry), text);
    fragment.append(item);
  }
  container.replaceChildren(fragment);
  container.scrollTop = 0;
}

export function resolvedSongStatus(track) {
  const codes = new Set(track.problems.map(({ code }) => code));
  const mediaProblems = mediaConditions.filter(([status, code]) => track.media_status === status || codes.has(code));
  const hasMediaProblem = mediaProblems.length > 0;
  const knownAvailable = track.media_status === "valid" && !hasMediaProblem;
  const needsReview = track.metadata_status === "needs_review"
    || codes.has("metadata_missing") || codes.has("metadata_unreadable");
  const available = track.enabled && knownAvailable;
  const labels = [];
  if (!track.enabled) labels.push("Disabled");
  if (hasMediaProblem) labels.push(...mediaProblems.map(([, , label]) => label));
  else if (!knownAvailable) labels.push("Availability unknown");
  else if (available) labels.push("Available in catalog");
  if (needsReview) labels.push("Metadata needs review");

  // Available, metadata review, unknown, disabled, invalid, inaccessible, missing.
  const rank = hasMediaProblem ? 4 + mediaConditions.indexOf(mediaProblems.at(-1))
    : !track.enabled ? 3 : !knownAvailable ? 2 : needsReview ? 1 : 0;
  return { label: labels.join(" · "), rank, available, disabled: !track.enabled, hasMediaProblem };
}

export function matchesResolvedStatus({ status }, category) {
  switch (category) {
    case "available": return status.available;
    case "disabled": return status.disabled;
    case "media": return status.hasMediaProblem;
    default: return true;
  }
}

function resolvedCells(row, id, track) {
  trackCells(row, id, track, { showCatalogNotes: false });
  const status = cell(row, track.status.label);
  status.className = "resolved-catalog-status";
  status.dataset.severity = track.status.hasMediaProblem ? "error"
    : track.status.rank === 0 ? "success" : track.status.disabled ? "muted" : "warning";
  if (track.problems.length) {
    const detail = document.createElement("small");
    detail.className = "track-status muted";
    detail.textContent = track.problems.map(({ message }) => message).join(" · ");
    status.append(detail);
  }
  const membership = cell(row, "");
  const dots = document.createElement("div");
  dots.className = "membership-dots";
  const description = document.createElement("span");
  description.id = `resolved-membership-${id}`;
  description.className = "membership-description";
  description.textContent = track.membership.map(({ label }) => label).join(" · ");
  row.setAttribute("aria-describedby", description.id);
  dots.append(...track.membership.map(membershipDot));
  membership.append(dots, description);
}

function resolvedCatalog(result) {
  requireResponse(count(result.direct_track_count) && count(result.direct_child_playlist_count)
    && Array.isArray(result.direct_children) && result.direct_children.length === result.direct_child_playlist_count
    && result.direct_children.every(({ playlist }) => validPlaylist(playlist))
    && result.tracks.every(({ track, is_direct }) => typeof is_direct === "boolean" && validCatalogTrack(track)
      && track.problems.every((problem) => typeof problem?.code === "string" && typeof problem.message === "string"))
    && result.tracks.filter(({ is_direct }) => is_direct).length === result.direct_track_count);
  const { legend, byTrack } = resolvedMembership(result);
  const catalog = new Map(result.tracks.map(({ track }) => {
    const status = resolvedSongStatus(track);
    return [track.track_id, { ...track, status, status_order: status.rank, membership: byTrack.get(track.track_id) }];
  }));
  requireResponse(catalog.size === result.resolved_track_count);
  return { catalog, legend };
}

export function installResolvedViewer() {
  const dialog = byId("resolved-dialog");
  const title = byId("resolved-heading");
  const closeButton = byId("close-resolved");
  const retry = byId("retry-resolved");
  const notice = byId("resolved-notice");
  const content = byId("resolved-content");
  const summary = byId("resolved-summary");
  const legendList = byId("resolved-membership-legend");
  const scroll = byId("resolved-songs");
  const table = installSongTable("resolved", resolvedCells, () => {}, undefined,
    { statusMatches: matchesResolvedStatus });
  let session = null;

  async function load(workflow) {
    if (workflow.pending) return;
    workflow.pending = true;
    if (document.activeElement === retry) closeButton.focus();
    retry.hidden = true;
    content.hidden = true;
    showMessage(notice, "Resolving playlist membership…");
    try {
      const result = await workflow.resolve();
      if (session !== workflow) return;
      const { catalog, legend } = resolvedCatalog(result);
      renderLegend(legendList, legend);
      table.open(catalog, prepareSongSearch(catalog.values()), songDirectories(catalog.values()));
      if (workflow.saved && validPlaylist(result.playlist)) {
        title.textContent = title.title = `Resolved Songs — ${result.playlist.name}`;
      }
      summary.textContent = [
        labeledCount(result.direct_track_count, "direct song"),
        labeledCount(result.direct_child_playlist_count, "included playlist"),
        labeledCount(result.resolved_track_count, "unique resolved song"),
      ].join(" · ");
      showMessage(notice);
      content.hidden = false;
      scroll.scrollTop = scroll.scrollLeft = 0;
    } catch (error) {
      if (session !== workflow) return;
      showMessage(notice, `Could not resolve playlist membership. ${error.message}`, "error");
      retry.hidden = false;
    } finally {
      workflow.pending = false;
    }
  }

  function close() {
    if (!session) return;
    const { opener } = session;
    session = null;
    dialog.close();
    content.hidden = true;
    legendList.replaceChildren();
    table.open(new Map(), new Map(), []);
    opener.focus({ preventScroll: true });
  }

  closeButton.addEventListener("click", close);
  dialog.addEventListener("cancel", (event) => {
    event.preventDefault();
    close();
  });
  dialog.addEventListener("keydown", (event) => event.stopPropagation());
  retry.addEventListener("click", () => {
    if (session) void load(session);
  });

  return {
    open(opener, name, resolve, { saved = false } = {}) {
      if (session) return;
      session = { opener, resolve, saved };
      title.textContent = title.title = `Resolved Songs — ${name}`;
      dialog.showModal();
      void load(session);
    },
  };
}
