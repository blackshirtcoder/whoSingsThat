import { copyable, fact } from "./admin-catalog.js?v=49";
import { compareExact, compareNames, compareOptionalText } from "./presentation-order.js?v=49";
import { cell } from "./admin-ui.js?v=49";

const explanations = {
  missing_recording: "Reconciliation could not find the file at its expected path.",
  duplicate_recording: "Multiple files are associated with the same fingerprint.",
  ambiguous_relocation: "Reconciliation found multiple candidate files and could not unambiguously select one for the original catalog record.",
  fingerprint_conflict: "Incompatible fingerprint claims prevented some proposed changes. The retained catalog information and the observed file information are shown separately.",
  invalid_media: "Reconciliation could not successfully inspect the MP3.",
  invalid_metadata: "Reconciliation could not determine usable artist and title information.",
};

const guidance = {
  missing_recording: "Restore the file, locate it elsewhere in the music collection, or consider deleting the obsolete catalog record.",
  duplicate_recording: "Review the associated files and remove unwanted physical copies externally if appropriate.",
  ambiguous_relocation: "Identify which candidate file corresponds to the original catalog record.",
  invalid_media: "Repair or replace the unreadable or invalid MP3 file as appropriate.",
  invalid_metadata: "Correct the filename or embedded metadata so artist and title can be determined.",
};

const conflictReasons = {
  continuing_owner: "A catalog record continued to hold the fingerprint",
  competing_claims: "Multiple catalog records proposed the same fingerprint",
  restored_owner: "A rejected change restored the prior owner's fingerprint",
};
const blockedReasons = {
  disputed_unowned: "The file carries a disputed fingerprint",
  stale_retained_owner: "A retained catalog fingerprint blocked this file from being added",
};
const metadataSources = { filename: "Filename", id3: "ID3 tags", unavailable: "Unavailable" };
const mediaStates = { valid: "Valid MP3", invalid: "Invalid MP3", unreadable: "Unreadable", missing: "Missing" };
const songName = (record) => [record?.artist, record?.title].filter(Boolean).join(" / ");
function comparisonName(record) {
  if (!record) return "No file observation at the catalog path";
  if (record.artist || record.title) return `${record.artist || "—"} / ${record.title || "—"}`;
  return record.metadata_unexamined ? "Metadata unexamined" : "—";
}
const array = (value) => Array.isArray(value) ? value.filter((entry) => entry != null) : [];

export const compareCandidatePaths = (a, b) => compareNames(a, b, a, b);

// Version 1 fingerprints have 16 hexadecimal digits. Keep any other stored
// value intact, including a value already formatted for display.
export const groupedFingerprint = (value) => /^[a-f0-9]{16}$/i.test(value)
  ? value.match(/.{4}/g).join("-") : value;

export const diagnosticSentenceCase = (message) =>
  message.replace(/(^\s*|[.!?]\s+)(\p{Ll})/gu, (_, prefix, letter) => prefix + letter.toUpperCase());

const catalogFields = [
  ["Metadata source", "metadata_source", (value) => metadataSources[value]],
  ["Metadata status", "metadata_status", (value) => ({ complete: "Complete", needs_review: "Needs review" })[value]],
  ["Media status", "media_status", (value) => mediaStates[value]],
  ["Duration (seconds)", "duration_seconds", String],
  ["File size (bytes)", "file_size_bytes", String],
];

function catalogChanges(original, retained) {
  if (!original || !retained) return [];
  return catalogFields.filter(([, key]) => original[key] !== retained[key]);
}

export function numberedConflictRecords(tracks) {
  return array(tracks).toSorted((left, right) => {
    const a = left.original ?? left.final;
    const b = right.original ?? right.final;
    return compareOptionalText(a?.artist, b?.artist)
      || compareOptionalText(a?.title, b?.title)
      || compareCandidatePaths(a?.relative_path, b?.relative_path)
      || compareExact(a?.track_id ?? "", b?.track_id ?? "");
  });
}

export function renderProblemDetails(container, problem, title, notice, resolve) {
  const { facts: data, problem_type: type, resolution } = problem;
  const renderedPaths = new Set();
  function section(title) {
    const section = document.createElement("section");
    const heading = document.createElement("h4");
    heading.className = "panel-title catalog-section-heading";
    heading.textContent = title;
    section.append(heading);
    container.append(section);
    return section;
  }

  function paragraph(parent, text) {
    const paragraph = document.createElement("p");
    paragraph.textContent = text;
    parent.append(paragraph);
  }

  function copy(text, label) {
    return text ? copyable(text, label, notice) : "—";
  }

  function fingerprint(text, label) {
    return text ? copy(groupedFingerprint(text), label) : "—";
  }

  function diagnostic(text, label) {
    return copyable(text, label, notice, diagnosticSentenceCase(text));
  }

  function path(text) {
    if (text) renderedPaths.add(text);
    return copy(text, "relative path");
  }

  function fields(parent, entries) {
    const list = document.createElement("dl");
    list.className = "catalog-facts";
    for (const [label, value] of entries) {
      if (value !== null && value !== undefined && value !== "") fact(list, label, value);
    }
    if (list.childElementCount) parent.append(list);
  }

  function table(parent, headings, rows, className = "") {
    if (!rows.length) return;
    const viewport = document.createElement("div");
    viewport.className = "table-scroll";
    viewport.append(document.createElement("table"));
    const table = viewport.firstElementChild;
    table.className = className;
    const header = table.createTHead().insertRow();
    for (const label of headings) cell(header, label, { heading: true }).scope = "col";
    const body = table.createTBody();
    for (const values of rows) {
      const row = body.insertRow();
      for (const value of values) {
        const column = cell(row, "");
        column.append(value ?? "—");
      }
    }
    parent.append(viewport);
  }

  function recordFields(parent, record, pathLabel, fingerprintLabel, fallbackPath) {
    const relativePath = record?.relative_path || fallbackPath;
    fields(parent, [
      ["Artist", record?.artist], ["Title", record?.title],
      [pathLabel, relativePath && path(relativePath)],
      [fingerprintLabel, record?.fingerprint && fingerprint(record.fingerprint, "fingerprint")],
    ]);
  }

  function observationRows(observations) {
    return observations.toSorted((a, b) => compareCandidatePaths(a.relative_path, b.relative_path)).map((record) => [
      path(record.relative_path), songName(record) || "—", fingerprint(record.fingerprint, "observed fingerprint"),
      record.metadata_unexamined ? "Metadata unexamined" : metadataSources[record.metadata_source],
    ]);
  }

  function compareConflict(panel, { original, final, exact_observation, relocation_candidates }) {
    const candidates = array(relocation_candidates).toSorted((a, b) => compareCandidatePaths(a.relative_path, b.relative_path));
    const observed = exact_observation ?? (candidates.length === 1 ? candidates[0] : null);
    const changes = catalogChanges(original, final);
    const split = original && final && (changes.length || ["relative_path", "artist", "title", "fingerprint"]
      .some((key) => original[key] !== final[key]));

    const primaryPath = observed?.relative_path ?? final?.relative_path ?? original?.relative_path;
    if (primaryPath) {
      const prominent = document.createElement("div");
      prominent.className = "conflict-path";
      prominent.append(path(primaryPath));
      panel.append(prominent);
    }
    const originalPath = original?.relative_path;
    const finalPath = final?.relative_path;
    fields(panel, [
      ["Original catalog path", originalPath && originalPath !== primaryPath ? path(originalPath) : null],
      ["Retained catalog path", finalPath && finalPath !== primaryPath && finalPath !== originalPath ? path(finalPath) : null],
    ]);

    // Accepted proposals are the retained row. Rejected acquisitions come
    // from a healthy exact-path observation, which is already the File row.
    const catalog = split ? [["Catalog (orig)", original], ["Catalog (new)", final]]
      : [[final ? "Catalog" : "Catalog (orig)", final ?? original]];
    const rows = catalog.filter(([, record]) => record);
    rows.push(["File", observed]);
    table(panel, ["Location", "Artist / Title", "Fingerprint"], rows.map(([role, record]) => [
      role, comparisonName(record),
      fingerprint(record?.fingerprint, `${role.toLowerCase()} fingerprint`),
    ]));

    if (observed) {
      const status = document.createElement("p");
      status.className = "muted conflict-file-status";
      status.textContent = [
        observed.metadata_unexamined ? "Metadata unexamined" : metadataSources[observed.metadata_source],
        mediaStates[observed.media_status],
      ].filter(Boolean).join(" · ");
      if (status.textContent) panel.append(status);
    }
    if (changes.length) {
      fields(panel, changes.map(([label, key, format]) => [
        `Catalog ${label.toLowerCase()}`,
        [original[key], final[key]].map((value) => value == null ? "Unavailable" : format(value) ?? value).join(" → "),
      ]));
    }
    if (candidates.length > 1) {
      paragraph(panel, "Candidate files");
      table(panel, ["Relative Path", "Artist / Title", "Observed Fingerprint", "Metadata Source"], observationRows(candidates));
    }
    const fileMessages = new Set([exact_observation, ...candidates].filter(Boolean)
      .flatMap((record) => array(record.diagnostics)).map(({ message }) => message).filter(Boolean));
    fields(panel, [...fileMessages].map((message) => ["File diagnostic", diagnostic(message, "diagnostic")]));
    const originalMessages = new Set(array(original?.diagnostics).map(({ message }) => message).filter(Boolean));
    const retainedMessages = new Set(array(final?.diagnostics).map(({ message }) => message).filter(Boolean));
    if (original && final) {
      fields(panel, [
        ...[...originalMessages].filter((message) => !retainedMessages.has(message) && !fileMessages.has(message))
          .map((message) => ["Original catalog diagnostic", diagnostic(message, "original catalog diagnostic")]),
        ...[...retainedMessages].filter((message) => !originalMessages.has(message) && !fileMessages.has(message))
          .map((message) => ["Retained catalog diagnostic", diagnostic(message, "retained catalog diagnostic")]),
      ]);
    }
  }

  function conflictDetails() {
    const tracks = numberedConflictRecords(data.tracks);
    const records = new Map();
    for (const entry of tracks) {
      const record = entry.original ?? entry.final;
      const identity = record?.track_id;
      const name = songName(record) || record?.relative_path || "Catalog record";
      if (identity && !records.has(identity)) records.set(identity, { number: records.size + 1, name });
      const label = records.get(identity);
      compareConflict(section(label ? `#${label.number} — ${name}` : name), entry);
    }
    const events = array(data.conflicts);
    const blocked = array(data.blocked_admissions).toSorted((a, b) =>
      compareCandidatePaths(a.observation?.relative_path, b.observation?.relative_path));
    if (!events.length && !blocked.length) return;
    const panel = section("Fingerprint Claims");
    let tooltipId = 0;
    function reference(id) {
      const record = records.get(id);
      if (!record) return "—";
      const ref = document.createElement("span");
      ref.className = "conflict-reference";
      ref.tabIndex = 0;
      ref.textContent = `#${record.number}`;
      const tooltip = document.createElement("span");
      tooltip.id = `conflict-reference-tooltip-${++tooltipId}`;
      tooltip.className = "conflict-reference-tooltip";
      tooltip.setAttribute("role", "tooltip");
      tooltip.popover = "auto";
      tooltip.textContent = record.name;
      ref.setAttribute("aria-describedby", tooltip.id);

      function showTooltip() {
        tooltip.showPopover();
        const anchor = ref.getBoundingClientRect();
        const x = Math.max(8, Math.min(anchor.left, document.documentElement.clientWidth - tooltip.offsetWidth - 8));
        const y = anchor.bottom + tooltip.offsetHeight + 8 <= window.innerHeight
          ? anchor.bottom + 4 : Math.max(8, anchor.top - tooltip.offsetHeight - 4);
        tooltip.style.left = `${x}px`;
        tooltip.style.top = `${y}px`;
      }

      ref.addEventListener("focus", showTooltip);
      ref.addEventListener("mouseenter", showTooltip);
      ref.addEventListener("blur", () => tooltip.hidePopover());
      ref.addEventListener("mouseleave", () => {
        if (document.activeElement !== ref) tooltip.hidePopover();
      });
      ref.addEventListener("keydown", (event) => {
        if (event.key === "Escape") tooltip.hidePopover();
      });
      panel.append(tooltip);
      return ref;
    }

    function references(ids) {
      const identities = array(ids);
      if (!identities.length) return "—";
      const list = document.createDocumentFragment();
      identities.forEach((id, index) => {
        if (index) list.append(", ");
        list.append(reference(id));
      });
      return list;
    }
    table(panel, ["Conflict", "Fingerprint", "Owner", "Claimants", "Rejected Updates"], events.map((event) => [
      event.kind === "restored_owner" && event.rejected_track_ids?.length
        ? `${conflictReasons.restored_owner} and blocked another claim` : conflictReasons[event.kind] ?? "Fingerprint claim",
      fingerprint(event.fingerprint, "conflicting fingerprint"),
      reference(event.owner_track_id), references(event.claimant_track_ids), references(event.rejected_track_ids),
    ]), "conflict-claims");
    table(panel, ["Additional File", "Observed Fingerprint", "Reason", "Catalog Owner"], blocked.map((entry) => [
      path(entry.observation?.relative_path), fingerprint(entry.observation?.fingerprint, "observed fingerprint"),
      blockedReasons[entry.reason] ?? "File admission was blocked", reference(entry.owner_track_id),
    ]), "conflict-additional-files");
  }

  container.replaceChildren();
  paragraph(section(title), explanations[type]);
  const singlePath = problem.relative_paths.length === 1 ? problem.relative_paths[0] : null;
  if (type === "missing_recording" || type === "ambiguous_relocation") {
    if (data.original || singlePath) {
      recordFields(section("Original Catalog Record"), data.original, "Expected relative path", "Stored fingerprint", singlePath);
    }
    const candidates = array(data.relocation_candidates);
    if (candidates.length) {
      table(section("Candidate Files"), ["Relative Path", "Artist / Title", "Observed Fingerprint", "Metadata Source"],
        observationRows(candidates));
    }
  } else if (type === "duplicate_recording") {
    const retained = data.retained;
    const record = retained?.track?.final ?? retained?.observation;
    if (record || retained?.insertion_path || data.fingerprint) {
      const panel = section("Retained Catalog Record");
      const hasSharedFingerprint = data.fingerprint && data.fingerprint === record?.fingerprint;
      recordFields(panel, record, "Retained relative path",
        hasSharedFingerprint ? "Shared fingerprint" : "Stored fingerprint", retained?.insertion_path);
      if (data.fingerprint && !hasSharedFingerprint) {
        fields(panel, [["Shared fingerprint", fingerprint(data.fingerprint, "shared fingerprint")]]);
      }
      if (retained?.healthy_physical_match === false) {
        paragraph(panel, "The other files match the stored fingerprint. Reconciliation could not verify a healthy match at the retained path.");
      } else if (retained?.healthy_physical_match === true || (retained?.insertion_path && retained.observation)) {
        paragraph(panel, "Inspection verified a healthy file at the retained path with the shared fingerprint.");
      }
    }
    const duplicates = array(data.redundant_observations);
    if (duplicates.length) {
      table(section("Associated Duplicate Files"),
        ["Relative Path", "Artist / Title", "Observed Fingerprint", "Metadata Source"],
        observationRows(duplicates));
    }
  } else if (type === "fingerprint_conflict") {
    conflictDetails();
  } else {
    const observed = data.exact_observation ?? data.observation;
    const panel = section("Affected File");
    recordFields(panel, observed, "Relative path", "Observed fingerprint", singlePath);
    fields(panel, [
      ["Media status", type === "invalid_media" && observed ? mediaStates[observed.media_status] : null],
      ["Metadata source", observed?.metadata_unexamined ? "Metadata was not examined" : metadataSources[observed?.metadata_source]],
      ["Catalog artist", data.original?.artist],
      ["Catalog title", data.original?.title],
    ]);
    const metadataCodes = ["metadata_missing", "metadata_unreadable"];
    const relevant = array(observed?.diagnostics).filter(({ code }) =>
      type === "invalid_metadata" ? !observed.metadata_unexamined && metadataCodes.includes(code) : !metadataCodes.includes(code));
    const messages = [...new Set(relevant.map(({ message }) => message))]
      .filter((message) => message && message !== problem.diagnostic_message);
    if (messages.length) fields(panel, messages.map((message) => ["Inspection diagnostic", diagnostic(message, "diagnostic")]));
  }

  const remainingPaths = problem.relative_paths.filter((relativePath) => !renderedPaths.has(relativePath)).sort(compareCandidatePaths);
  if (remainingPaths.length) {
    table(section("Associated Paths"), ["Relative Path"], remainingPaths.map((relativePath) => [path(relativePath)]));
  }

  const diagnosticSection = section("Reconciliation Diagnostic");
  diagnosticSection.append(diagnostic(problem.diagnostic_message, "reconciliation diagnostic"));
  if (problem.track_ids.length) {
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = "Catalog record IDs";
    details.append(summary);
    paragraph(details, problem.track_ids.join(", "));
    diagnosticSection.append(details);
  }

  const nextSteps = section("Resolution");
  fields(nextSteps, [["Classification", resolution]]);
  if (resolve) nextSteps.append(resolve);
  paragraph(nextSteps, type !== "fingerprint_conflict" ? guidance[type]
    : resolution === "Assisted"
      ? "Choose which catalog record to retain and combine its playlist memberships with those of the other record."
      : "Investigate the affected catalog records, files, and fingerprint claims. Correct the underlying circumstances externally.");
  paragraph(nextSteps, "After making external changes, reconcile the catalog again. Who Sings That? does not modify physical MP3 files.");
}
