import { metadataFilter } from "./admin-song-query.js?v=52";
import { byId, compositionRequest } from "./admin-ui.js?v=52";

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

export function paintMetadata(cell, track, key) {
  const value = key === "release_year" ? track.release_year
    : key === "sung_language" ? track.language_name : track.country_name;
  cell.dataset.field = key;
  cell.classList.toggle("missing", value == null);
  cell.textContent = value ?? "—";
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

export function installMetadataEditor(container, table, record, allowed) {
  const status = byId("catalog-save");
  let pending;
  function report(message, error = false) {
    status.textContent = message;
    status.classList.toggle("invalid", error);
  }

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
    if (key === "release_year") {
      input.inputMode = "numeric";
      input.placeholder = "YYYY";
    } else {
      input.placeholder = key === "sung_language" ? "eng, deu" : "US";
      input.setAttribute("list", "metadata-choices");
      byId("metadata-choices").replaceChildren();
    }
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
          track[key] = value;
          Object.assign(track, metadataNames(track, codes));
          paintMetadata(cell, track, key);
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

// Only offer codes found in the editor snapshot. Missing is distinct from an
// explicitly unknown language, and a recording can match several languages.
export function installMetadataFilters(onChange) {
  const fields = byId("source-metadata-fields");
  const year = byId("source-year");
  const language = byId("source-language");
  const country = byId("source-country");
  const range = byId("source-year-range");
  const from = byId("source-year-from");
  const to = byId("source-year-to");
  const note = byId("source-year-note");
  let matches;

  function update() {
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
    open(tracks, codes) {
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
      const choices = (set, names) => [...set].map((key) => new Option(names[key] ?? key, key))
        .sort((a, b) => a.text.localeCompare(b.text));
      year.options.length = 3;
      year.append(...[...years].sort((a, b) => b - a).map((value) => new Option(value, value)));
      language.replaceChildren(new Option("Any language", ""), new Option("Missing language", "missing"),
        new Option("Multilingual", "multi"), ...choices(languages, codes.sung_language));
      country.replaceChildren(new Option("Any country", ""), new Option("Missing country", "missing"),
        ...choices(countries, codes.artist_country));
    },
    clear: reset,
    get matches() { return matches; },
    get invalid() { return !matches; },
  };
}
