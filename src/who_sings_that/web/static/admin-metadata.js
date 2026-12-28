import { metadataFilter } from "./admin-song-query.js?v=57";
import { byId, compositionRequest, requireResponse, showAdminModal } from "./admin-ui.js?v=57";

export const metadataFields = ["release_year", "sung_language", "artist_country"];
const labels = { release_year: "Release year", sung_language: "Sung language", artist_country: "Artist country" };
let codes;
let options;
export async function readCodes() {
  if (!codes) {
    codes = await compositionRequest("/catalog/metadata-options");
    options = Object.fromEntries(Object.entries(codes).map(([key, names]) => [
      key, Object.entries(names).sort((a, b) => a[1].localeCompare(b[1])),
    ]));
  }
  return codes;
}

export function metadataNames(track, names) {
  return {
    language_name: track.sung_language?.split(",").map((code) => names.sung_language[code] ?? code).join(", "),
    country_name: names.artist_country[track.artist_country] ?? track.artist_country,
  };
}

export function paintMetadata(cell, track, key, { readOnly = false } = {}) {
  const value = key === "release_year" ? track.release_year
    : key === "sung_language" ? track.language_name : track.country_name;
  cell.dataset.field = key;
  cell.classList.toggle("missing", value == null);
  cell.textContent = value ?? "—";
  if (readOnly) return;
  cell.title = `Edit ${labels[key].toLowerCase()}${track[key] == null ? "" : " · " + track[key]}`;
}

export function parseMetadata(key, text, names) {
  text = text.trim();
  if (!text) return null;
  if (key === "release_year") {
    const last = new Date().getFullYear();
    if (!/^[1-9]\d{3}$/.test(text) || Number(text) > last) throw Error(`Enter a year from 1000 to ${last}.`);
    return Number(text);
  }
  const languages = key === "sung_language";
  const parts = languages ? text.split(",") : [text];
  const values = parts.map((part) => {
    const token = part.trim().toLowerCase();
    const code = languages ? token : token.toUpperCase();
    if (Object.hasOwn(names[key], code)) return code;
    const matches = Object.keys(names[key]).filter((c) => names[key][c].toLowerCase() === token);
    if (matches.length !== 1) throw Error(languages
      ? "Use language names or three-letter codes separated by commas."
      : "Use a country name or two-letter code.");
    return matches[0];
  });
  if (values.length !== new Set(values).size) throw Error("Enter each language once.");
  if (values.length > 1 && values.some((code) => ["zxx", "und"].includes(code))) {
    throw Error("Use Instrumental or Unknown alone.");
  }
  return values.join(",");
}

function suggest(input, key) {
  const list = byId("metadata-choices");
  const prefix = key === "sung_language" ? input.value.slice(0, input.value.lastIndexOf(",") + 1) : "";
  const search = input.value.slice(prefix.length).trim().toLowerCase();
  const matches = search ? options[key].filter(([code, name]) =>
    code.toLowerCase().startsWith(search) || name.toLowerCase().startsWith(search)) : [];
  list.replaceChildren(...matches.slice(0, 30).map(([code, name]) => new Option(name, prefix + code)));
}

function updateCell(cell, track, key, value) {
  track[key] = value;
  Object.assign(track, metadataNames(track, codes));
  paintMetadata(cell, track, key);
}

function configureInput(input, key) {
  const year = key === "release_year";
  input.inputMode = year ? "numeric" : "text";
  input.placeholder = year ? "YYYY" : key === "sung_language" ? "eng, deu" : "US";
  input.removeAttribute("list");
  if (!year) input.setAttribute("list", "metadata-choices");
  byId("metadata-choices").replaceChildren();
}

function installBulkEditor(table, record, allowed, report, waitForInline) {
  const dialog = byId("bulk-dialog");
  const form = byId("bulk-form");
  const selected = byId("bulk-selected");
  const matching = byId("bulk-matching");
  const field = byId("bulk-field");
  const input = byId("bulk-value");
  const clear = byId("bulk-clear");
  const apply = byId("bulk-apply");
  const cancel = byId("bulk-cancel");
  const error = byId("bulk-error");
  // Freeze the two scopes while the dialog is open, even if the catalog reloads.
  let selection;
  let matches;
  const targets = () => selected.checked ? selection : matches;
  const count = (n) => n.toLocaleString();
  let saving = false;

  function describe() {
    error.textContent = "";
    const tracks = targets();
    const populated = tracks.filter((track) => track[field.value] != null).length;
    const total = count(tracks.length) + (tracks.length === 1 ? " recording" : " recordings");
    const label = labels[field.value].toLowerCase();
    const existing = count(populated) + (populated === 1 ? " existing value" : " existing values");
    byId("bulk-summary").textContent = clear.checked
      ? `Clear ${label} on ${total}. This removes ${existing}.`
      : `Set ${label} on ${total}` + (populated ? `, replacing ${existing}.` : ". All are blank.");
    clear.disabled = !populated && !clear.checked;
    input.disabled = clear.checked;
    apply.disabled = !tracks.length || (clear.checked ? !populated : !input.value.trim());
    apply.textContent = clear.checked ? "Clear field" : "Apply";
    apply.classList.toggle("danger", clear.checked);
  }

  function changeField() {
    input.value = "";
    clear.checked = false;
    configureInput(input, field.value);
    byId("bulk-help").textContent = field.value === "release_year" ? "Enter a four-digit year."
      : field.value === "artist_country" ? "Enter a country name or two-letter code."
      : "Enter names or codes separated by commas. Use Instrumental or Unknown alone.";
    describe();
  }

  byId("catalog-bulk").addEventListener("click", async () => {
    try {
      await waitForInline();
    } catch {
      return; // The inline editor reports save failures.
    }
    if (!allowed() || !table.matching.length) return;
    selection = [...table.selected].map(record);
    matches = table.matching.map(record);
    selected.disabled = !selection.length;
    selected.checked = !selected.disabled;
    matching.checked = selected.disabled;
    byId("bulk-selected-count").textContent = count(table.selected.size);
    byId("bulk-matching-count").textContent = count(table.matching.length);
    const missing = byId("catalog-missing").value;
    field.value = metadataFields.includes(missing) ? missing : "release_year";
    changeField();
    showAdminModal(dialog);
  });
  field.addEventListener("change", changeField);
  for (const option of [selected, matching, clear]) option.addEventListener("change", describe);
  input.addEventListener("input", () => {
    error.textContent = "";
    apply.disabled = !input.value.trim();
    if (field.value !== "release_year") suggest(input, field.value);
  });
  cancel.addEventListener("click", () => dialog.close());
  dialog.addEventListener("cancel", (event) => { if (saving) event.preventDefault(); });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (saving || apply.disabled) return;
    const key = field.value;
    const tracks = targets();
    try {
      if (!allowed()) throw Error("Editing unavailable. Check game and maintenance status.");
      if (tracks.some((track) => record(track.track_id) !== track)) {
        throw Error("The catalog refreshed. Close this dialog and check your selection.");
      }
      const rows = tracks.map((track) => ({ track_id: track.track_id, previous: track[key] ?? null }));
      const value = parseMetadata(key, clear.checked ? "" : input.value, codes);
      saving = true;
      form.inert = true;
      apply.textContent = "Saving…";
      const result = await compositionRequest("/catalog/metadata", {
        method: "PATCH", json: { targets: rows, field: key, value },
      });
      requireResponse(result.count === rows.length);
      for (const track of tracks) {
        if (track !== record(track.track_id)) continue;
        updateCell(table.rowFor(track.track_id).querySelector(`[data-field="${key}"]`), track, key, value);
      }
      table.refreshOrder();
      dialog.close();
      report(`${labels[key]} ${value == null ? "cleared" : "saved"} · ${count(rows.length)} ${rows.length === 1 ? "recording" : "recordings"}`);
    } catch (failure) {
      error.dataset.severity = "error";
      error.textContent = failure.message;
    } finally {
      saving = false;
      form.inert = false;
      apply.textContent = clear.checked ? "Clear field" : "Apply";
    }
  });
}

export function installMetadataEditor(container, table, record, allowed) {
  const status = byId("catalog-save");
  let pending;
  function report(message, error = false) {
    status.textContent = message;
    status.classList.toggle("invalid", error);
  }

  installBulkEditor(table, record, allowed, report, () => pending);

  async function start(cell, saved = "") {
    if (pending) await pending;
    if (!cell?.isConnected || cell.querySelector("input")) return;
    if (!allowed()) {
      report("Editing unavailable. Check game and maintenance status.", true);
      return;
    }
    const row = cell.parentElement;
    const track = record(row.selectionId);
    const key = cell.dataset.field;
    const initial = track[key] ?? null;
    const input = document.createElement("input");
    input.setAttribute("aria-label", `${labels[key]} for ${track.artist} – ${track.title}`);
    input.autocomplete = "off";
    input.spellcheck = false;
    input.value = initial ?? "";
    configureInput(input, key);
    report(saved || (key === "sung_language" ? "Names or codes · Comma for multiple · zxx instrumental · und unknown"
      : key === "artist_country" ? "Country name or two-letter code" : "Four digits · Blank to clear"));
    cell.replaceChildren(input);
    row.scrollIntoView({ block: "nearest" });
    input.focus({ preventScroll: true });
    input.select();

    let done = false;
    function restore() {
      done = true;
      paintMetadata(cell, track, key);
    }
    async function finish(move) {
      if (done) return;
      const step = move?.shiftKey ? -1 : 1;
      let column = metadataFields.indexOf(key);
      if (move?.key === "Tab") column += step;
      const vertical = move?.key === "Enter" || column < 0 || column >= metadataFields.length;
      const adjacent = step === 1 ? row.nextElementSibling : row.previousElementSibling;
      const nextKey = metadataFields.at(column % metadataFields.length);
      let value;
      let saved = "";
      try {
        value = input.value === String(initial ?? "") ? initial : parseMetadata(key, input.value, codes);
      } catch (error) {
        report(error.message, true);
        if (move) {
          input.setAttribute("aria-invalid", "true");
          input.select();
        } else restore();
        return;
      }
      restore();
      if (value !== initial) {
        report("Saving…");
        try {
          pending = compositionRequest(`/catalog/${track.track_id}/metadata`, {
            method: "PATCH", json: { field: key, previous: initial, value },
          });
          await pending;
          updateCell(cell, track, key, value);
          table.refreshOrder();
          saved = `${value == null ? "Cleared" : "Saved"} · ${track.title}`;
          report(saved);
        } catch (error) {
          report(`Not saved. ${error.message}`, true);
          table.focusTrack(track.track_id);
          return;
        } finally {
          pending = null;
        }
      } else report("");
      if (!move) return;
      const target = vertical || !row.isConnected ? adjacent : row;
      if (target?.isConnected) {
        void start(target.querySelector(`[data-field="${nextKey}"]`), saved);
      } else table.focusTrack(row.selectionId);
    }
    input.addEventListener("input", () => {
      input.removeAttribute("aria-invalid");
      report("");
      if (key !== "release_year") suggest(input, key);
    });
    input.addEventListener("blur", () => void finish());
    input.addEventListener("keydown", (event) => {
      event.stopPropagation();
      if (event.isComposing) return;
      if (event.key === "Escape") {
        event.preventDefault();
        restore();
        report("");
        table.focusTrack(track.track_id);
      } else if (event.key === "Enter" || event.key === "Tab") {
        event.preventDefault();
        void finish(event);
      }
    });
  }

  container.addEventListener("click", (event) => {
    const cell = event.target.closest("[data-field]");
    if (!cell || event.ctrlKey || event.shiftKey || event.metaKey) return;
    event.stopPropagation();
    if (event.target === cell) void start(cell);
  }, true);
  container.addEventListener("dblclick", (event) => {
    if (event.target.closest("[data-field]")) event.stopPropagation();
  }, true);
  container.addEventListener("keydown", (event) => {
    if (event.key === "F2" && event.target.matches("tbody tr") && !container.closest(".file-view")) {
      event.preventDefault();
      const row = event.target;
      void start(row.querySelector(".missing[data-field]") ?? row.querySelector("[data-field]"));
    }
  });
}

export function installMetadataFilters(panel, onChange) {
  const control = (name) => byId(`${panel}-${name}`);
  const fields = control("metadata-fields");
  const controls = byId("metadata-filter-controls").content.cloneNode(true);
  for (const attr of ["id", "for", "aria-describedby"]) {
    for (const node of controls.querySelectorAll(`[${attr}]`)) {
      node.setAttribute(attr, `${panel}-${node.getAttribute(attr)}`);
    }
  }
  fields.append(controls);
  const year = control("year");
  const language = control("language");
  const country = control("country");
  const range = control("year-range");
  const from = control("year-from");
  const to = control("year-to");
  const note = control("year-note");
  let matches;

  function update() {
    for (const option of fields.querySelectorAll("[data-retired]:not(:checked)")) option.remove();
    const bounded = year.value === "range";
    range.hidden = !bounded;
    matches = metadataFilter({
      year: year.value, from: from.value.trim(), to: to.value.trim(),
      language: language.value, country: country.value,
    });
    for (const input of [from, to]) input.setAttribute("aria-invalid", String(!matches));
    note.textContent = matches ? "Inclusive" : "Enter two four-digit years in order.";
  }

  function reset() {
    for (const control of [year, from, to, language, country]) control.value = "";
    update();
  }

  fields.addEventListener("input", () => {
    update();
    onChange();
  });

  return {
    open(tracks, names = codes) {
      const years = new Set();
      const languages = new Set();
      const countries = new Set();
      for (const track of tracks) {
        if (track.release_year != null) years.add(track.release_year);
        if (track.artist_country) countries.add(track.artist_country);
        for (const code of track.sung_language?.split(",") ?? []) {
          if (code !== "mul") languages.add(code);
        }
      }
      // Keep an active filter even when editing removes its last match.
      // Silently widening the scope would be unsafe for All matching.
      const active = panel === "catalog"
        ? [year, language, country].map((select) => [select, select.selectedOptions[0]]) : [];
      const choices = (set, names) => [...set].map((key) => new Option(names[key] ?? key, key))
        .sort((a, b) => a.text.localeCompare(b.text));
      year.options.length = 3;
      year.append(...[...years].sort((a, b) => b - a).map((value) => new Option(value, value)));
      language.replaceChildren(new Option("Any language", ""), new Option("Missing language", "missing"),
        new Option("Multilingual", "multi"), ...choices(languages, names.sung_language));
      country.replaceChildren(new Option("Any country", ""), new Option("Missing country", "missing"),
        ...choices(countries, names.artist_country));
      for (const [select, option] of active) {
        if (!option) continue;
        select.value = option.value;
        if (select.selectedIndex < 0) {
          option.dataset.retired = "";
          select.add(option);
          option.selected = true;
        }
      }
      update();
    },
    clear: reset,
    get matches() { return matches; },
    get invalid() { return !matches; },
  };
}
