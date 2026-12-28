import { compareExact as compare, compareNames, naturalTextOrder as naturalSongOrder } from "./presentation-order.js?v=57";
// A quoted phrase accepts only escaped quotes and escaped backslashes.
function readPhrase(expression, start) {
  let value = "";
  for (let index = start + 1; index < expression.length; index += 1) {
    const character = expression[index];
    if (character === '"') {
      if (!value.trim()) throw new SyntaxError("Enter text inside the quotes.");
      return { value, end: index + 1 };
    }
    if (character === "\\") {
      const escaped = expression[++index];
      if (escaped !== '"' && escaped !== "\\") {
        throw new SyntaxError("Inside quotes, escape only double quotes and backslashes.");
      }
      value += escaped;
    } else {
      value += character;
    }
  }
  throw new SyntaxError("Close the quoted phrase.");
}

function* tokenize(expression) {
  const tokens = /\s+|[()"]|[^\s()"]+/gy;
  while (tokens.lastIndex < expression.length) {
    const { 0: raw, index } = tokens.exec(expression);
    if (!raw.trim()) continue;
    if (raw === '"') {
      const { value, end } = readPhrase(expression, index);
      tokens.lastIndex = end;
      yield ["term", value];
    } else {
      const operator = raw.toUpperCase();
      if (["AND", "OR", "NOT", "(", ")"].includes(operator)) yield [operator];
      else yield ["term", raw];
    }
  }
}

const precedence = { "(": 0, OR: 1, AND: 2, NOT: 3 };

export function normalizeSongSearchText(value) {
  return (value ?? "").toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
}

export function prepareSongSearch(tracks) {
  return new Map(Array.from(tracks, ({ track_id, artist, title }) => [track_id, {
    artist: normalizeSongSearchText(artist),
    title: normalizeSongSearchText(title),
  }]));
}

// The returned predicate accepts metadata prepared by normalizeSongSearchText.
export function compileSongExpression(expression) {
  if (!expression.trim()) return () => true;
  const program = [];
  const operators = [];
  let needsOperand = true;
  let depth = 0;

  function binary(operator) {
    while (precedence[operators.at(-1)] >= precedence[operator]) {
      program.push([operators.pop()]);
    }
    operators.push(operator);
  }

  // Compile to postfix using an explicit stack so nested groups and repeated
  // NOT do not consume the JavaScript call stack.
  for (const [token, value] of tokenize(expression)) {
    if (token === ")") {
      if (!depth) throw new SyntaxError("Remove the unmatched closing parenthesis.");
      if (needsOperand) throw new SyntaxError("Enter a search term before the closing parenthesis.");
      while (operators.at(-1) !== "(") program.push([operators.pop()]);
      operators.pop();
      depth -= 1;
    } else if (token === "AND" || token === "OR") {
      if (needsOperand) throw new SyntaxError(`Enter a search term before ${token}.`);
      binary(token);
      needsOperand = true;
    } else {
      if (!needsOperand) binary("AND");
      if (token === "term") program.push([token, value]);
      else {
        operators.push(token);
        if (token === "(") depth += 1;
      }
      needsOperand = token !== "term";
    }
  }
  if (depth) throw new SyntaxError("Close the open parenthesis.");
  if (needsOperand) throw new SyntaxError("Enter a search term after the last operator.");
  while (operators.length) program.push([operators.pop()]);

  for (const instruction of program) {
    if (instruction[0] === "term") instruction[1] = normalizeSongSearchText(instruction[1]);
  }

  return (text) => {
    const values = [];
    for (const [operator, term] of program) {
      if (operator === "term") values.push(term !== "" && text.includes(term));
      else if (operator === "NOT") values.push(!values.pop());
      else {
        const right = values.pop();
        const left = values.pop();
        values.push(operator === "AND" ? left && right : left || right);
      }
    }
    return values[0];
  };
}

const directoryParts = (path) => path.split("/").slice(0, -1);

export function songDirectories(tracks) {
  const directories = new Set();
  for (const { relative_path } of tracks) {
    const parts = directoryParts(relative_path);
    if (!parts.length) directories.add(".");
    for (let depth = 1; depth <= parts.length; depth += 1) {
      directories.add(parts.slice(0, depth).join("/"));
    }
  }
  const entries = [...directories].map((path) => path === "." ? [] : path.split("/"));
  entries.sort((a, b) => {
    for (let index = 0; index < Math.min(a.length, b.length); index += 1) {
      const order = compareNames(a[index], b[index], a[index], b[index]);
      if (order) return order;
    }
    return a.length - b.length;
  });
  return entries.map((parts) => parts.join("/") || ".");
}

export function songDirectoryFilter(directory) {
  if (!directory) return () => true;
  if (directory === ".") return (path) => path != null && directoryParts(path).length === 0;
  const expected = directory.split("/");
  return (path) => {
    if (path == null) return false;
    const actual = directoryParts(path);
    return expected.every((part, index) => part === actual[index]);
  };
}

const inheritanceByResult = new WeakMap();
const noInheritance = { status: "ready", has: () => false };

export function songInheritance(draft, resolution) {
  if (!draft.childCount) return noInheritance;
  if (resolution.status !== "ready") return { status: resolution.status };
  if (!inheritanceByResult.has(resolution.result)) {
    const inherited = new Set();
    for (const { track, inherited_from_child_ids } of resolution.result.tracks) {
      if (inherited_from_child_ids.length) inherited.add(track.track_id);
    }
    inheritanceByResult.set(resolution.result, { status: "ready", has: (id) => inherited.has(id) });
  }
  return inheritanceByResult.get(resolution.result);
}

export function songMembershipFilter(category, draft, resolution) {
  if (category === "all") return { status: "ready", matches: () => true };
  const inheritance = songInheritance(draft, resolution);
  if (inheritance.status !== "ready") return { status: inheritance.status };
  return {
    status: "ready",
    matches(id) {
      const direct = draft.hasTrack(id);
      const fromChild = inheritance.has(id);
      const membership = direct ? (fromChild ? "both" : "direct") : (fromChild ? "inherited" : "absent");
      return membership === category;
    },
  };
}

export function metadataFilter({ year, from, to, language, country }) {
  if (year === "range" && (!/^[1-9]\d{3}$/.test(from) || !/^[1-9]\d{3}$/.test(to) || from > to)) {
    return null;
  }
  return (track) => {
    const release = track.release_year;
    if (year === "missing" && release != null) return false;
    if (year === "range" && (release == null || release < Number(from) || release > Number(to))) return false;
    if (year && year !== "range" && year !== "missing" && release !== Number(year)) return false;
    if (country && (country === "missing" ? track.artist_country != null : track.artist_country !== country)) return false;
    if (!language) return true;
    if (language === "missing") return track.sung_language == null;
    const languages = track.sung_language?.split(",") ?? [];
    if (language === "multi") return languages.length > 1 || languages.includes("mul");
    return languages.includes(language);
  };
}

export function matchingSongs(tracks, searchText, { artist, title, directory, membership, metadata }) {
  return tracks.filter((track) => {
    const { track_id, relative_path } = track;
    const text = searchText.get(track_id);
    return artist(text?.artist ?? "") && title(text?.title ?? "") && directory(relative_path)
      && membership(track_id) && (!metadata || metadata(track));
  });
}

export { naturalSongOrder };

export function sortSongs(tracks, field = "artist", direction = 1) {
  const columns = [field, ...["artist", "title"].filter((key) => key !== field)];
  const entries = tracks.map((track) => ({
    track,
    values: columns.map((key) => track[key] === "" ? null : track[key]),
  }));
  entries.sort((a, b) => {
    for (let index = 0; index < columns.length; index += 1) {
      const left = a.values[index];
      const right = b.values[index];
      if (left == null && right == null) continue;
      if (left == null) return 1;
      if (right == null) return -1;
      const difference = typeof left === "number" && typeof right === "number"
        ? compare(left, right) : naturalSongOrder.compare(left, right);
      if (difference) return index === 0 ? direction * difference : difference;
    }
    return compare(a.track.track_id, b.track.track_id);
  });
  return entries.map(({ track }) => track);
}

// The order and range endpoints are based on the displayed result, while
// selected identities survive reordering and intersect with each new result.
export class SongSelection {
  ids = [];
  selected = new Set();
  anchor = null;
  #indices = new Map();

  reconcile(ids) {
    this.ids = ids;
    this.#indices = new Map(ids.map((id, index) => [id, index]));
    this.selected = new Set([...this.selected].filter((id) => this.#indices.has(id)));
    if (!this.#indices.has(this.anchor)) this.anchor = null;
  }

  contains(id) {
    return this.#indices.has(id);
  }

  select(id, { toggle = false, range = false, from = id } = {}) {
    if (!this.contains(id)) return;
    if (range) {
      this.anchor ??= this.contains(from) ? from : id;
      const start = this.#indices.get(this.anchor);
      const end = this.#indices.get(id);
      const span = this.ids.slice(Math.min(start, end), Math.max(start, end) + 1);
      this.selected = new Set(toggle ? [...this.selected, ...span] : span);
    } else {
      this.anchor = id;
      if (!toggle) this.selected = new Set([id]);
      else if (!this.selected.delete(id)) this.selected.add(id);
    }
  }

  clear() {
    this.selected.clear();
    this.anchor = null;
  }

  selectAll(from) {
    this.anchor ??= this.contains(from) ? from : this.ids[0] ?? null;
    this.selected = new Set(this.ids);
  }
}
