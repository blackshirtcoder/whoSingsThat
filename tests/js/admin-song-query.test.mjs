import assert from "node:assert/strict";
import test from "node:test";

import { PlaylistDraft } from "../../src/who_sings_that/web/static/admin-draft.js";
import {
  compileSongExpression, matchingSongs, metadataFilter, normalizeSongSearchText, prepareSongSearch, songDirectories,
  songDirectoryFilter, songInheritance, songMembershipFilter, SongSelection, sortSongs,
} from "../../src/who_sings_that/web/static/admin-song-query.js";

const search = (expression) => {
  const matches = compileSongExpression(expression);
  return (metadata) => matches(normalizeSongSearchText(metadata));
};

test("Boolean search matches case-insensitive substrings, phrases and punctuation", () => {
  for (const [expression, matching, excluded] of [
    ["BEAT", "The Beatles", "The Bats"],
    ["Rolling Stones", "Stones by The Rolling Band", "Rolling only"],
    ['"Rolling Stones"', "The Rolling Stones Live", "Rolling the Stones"],
    ['"AND"', "Candy", "OR"],
    ["AC/DC R.E.M. +Live", "R.E.M. & AC/DC +Live", "AC/DC REM +Live"],
    ['AND, OR NOT NOTABLE', "AND,", "notable"],
    [String.raw`"A \"quote\" \\ path"`, 'A "quote" \\ path', "A quote path"],
    [String.raw`A\B`, "a\\b", "ab"],
    ['" a "', "a a a", "a"],
  ]) {
    const matches = search(expression);
    assert.equal(matches(matching), true, expression);
    assert.equal(matches(excluded), false, expression);
  }
});

test("accents fold in literal operands and metadata after lexing the original expression", () => {
  for (const [expression, metadata] of [
    ["arz", "Ärzte"], ["ärz", "A\u0308rzte"], ["ärz", "Arzte"],
    ["cafe", "Café"], ["cafe\u0301", "Cafe"], ["uber", "Über"],
    ["motley crue", "Mötley Crüe"], ['"arzte theme"', "Ärzte Theme (Instrumental)"],
    ['("cafe" OR über) NOT live', "CAFÉ Studio"], ['"ÁND"', "Cándy"], ["ÁND", "Candy"],
  ]) {
    assert.equal(search(expression)(metadata), true, expression);
  }
  for (const [expression, metadata] of [
    ['"arzte theme"', "Ärzte Main Theme"], ["über NOT café", "Über Café"],
    ["aerzte", "Ärzte"], ["\u0301", ""], ['"\u0301"', "Anything"],
  ]) {
    assert.equal(search(expression)(metadata), false, expression);
  }
  assert.throws(() => compileSongExpression("café OR"), SyntaxError);
});

test("NOT binds before explicit or implicit AND, then OR; grouping can override it", () => {
  const cases = [
    ["A OR B AND C", ["a", "bc", "abc"], ["b", "c", ""]],
    ["(A OR (B AND NOT C)) D", ["ad", "bd"], ["a", "bcd", "d"]],
    ["A nOt B", ["a", "ac"], ["b", "ab", ""]],
    ["NOT NOT (A OR B)", ["a", "b"], ["c", ""]],
    ['(A)(B)"C"', ["abc", "cba"], ["ab", "bc"]],
    ["NOT (A OR B) AND C", ["c"], ["ac", "bc"]],
  ];
  for (const [expression, yes, no] of cases) {
    const matches = search(expression);
    for (const sample of yes) assert.equal(matches(sample), true, `${expression} on ${sample}`);
    for (const sample of no) assert.equal(matches(sample), false, `${expression} on ${sample}`);
  }
  assert.equal(search("(".repeat(5000) + "NOT ".repeat(5000) + "a" + ")".repeat(5000))("a"), true);
});

test("blank expressions accept missing metadata while positive terms never stringify it", () => {
  for (const missing of [null, undefined, ""]) {
    assert.equal(search("  \t ")(missing), true);
    assert.equal(search("NULL OR UNDEFINED")(missing), false);
    assert.equal(search("NOT A")(missing), true);
  }
});

test("malformed expressions fail compilation and cannot produce any fallback matches", () => {
  for (const [expression, message] of [
    ['""', /inside the quotes/], ['"   "', /inside the quotes/], ['"abc', /Close the quoted phrase/],
    ["(A", /open parenthesis/], ["A)", /unmatched closing/], ["()", /before the closing/],
    ["(A AND)", /before the closing/], ["NOT", /after the last operator/],
    ["A OR", /after the last operator/], ["OR A", /before OR/], ["A AND AND B", /before AND/],
    [String.raw`"A\n"`, /escape only/], ['"A' + "\\", /escape only/],
  ]) {
    assert.throws(() => compileSongExpression(expression), { name: "SyntaxError", message }, expression);
  }
});

const id = 9007199254740993n;
const tracks = [
  { track_id: 1, artist: "The Beatles", title: "Come Together", relative_path: "Rock/a.mp3", duration_seconds: 600 },
  { track_id: 2, artist: "BEATLES", title: "Come Together Live", relative_path: "Rock/Archive/b.mp3", duration_seconds: 120 },
  { track_id: 3, artist: "The Beatles", title: "Come Together", relative_path: "Rockabilly/Archive/c.mp3", duration_seconds: 7425 },
  { track_id: 4, artist: null, title: null, relative_path: "d.mp3", duration_seconds: null },
  { track_id: id, artist: "the beatles", title: "Come Together", relative_path: "Rock/Archive/e.mp3", duration_seconds: 600 },
];
const trackIds = (values) => values.map(({ track_id }) => track_id);
const resolve = (entries) => ({
  status: "ready",
  result: { tracks: entries.map(([trackId, children]) => ({
    track: { track_id: trackId }, inherited_from_child_ids: children,
  })) },
});

test("directory options include ancestors and distinguish full paths and root tracks", () => {
  assert.deepEqual(songDirectories(tracks), [".", "Rock", "Rock/Archive", "Rockabilly", "Rockabilly/Archive"]);
  for (const [directory, ids] of [
    ["", [1, 2, 3, 4, id]], ["Rock", [1, 2, id]], ["Rock/Archive", [2, id]],
    ["Rockabilly/Archive", [3]], [".", [4]], ["rock", []],
  ]) {
    assert.deepEqual(trackIds(tracks.filter((track) => songDirectoryFilter(directory)(track.relative_path))), ids);
  }
});

test("directory names retain case, accents and Unicode composition", () => {
  const matches = songDirectoryFilter("Café");
  assert.equal(matches("Café/Archive/song.mp3"), true);
  assert.equal(matches("Cafe/Archive/song.mp3"), false);
  assert.equal(matches("Cafe\u0301/Archive/song.mp3"), false);
});

test("independent artist, title, directory and membership checks combine with AND", () => {
  const draft = new PlaylistDraft(null);
  draft.changeMembership({ addTracks: [1], addChildren: ["child"] });
  const resolution = resolve([[1, []], [2, ["child"]], [3, ["child"]], [id, ["child"]]]);
  const filters = {
    artist: compileSongExpression("beat"),
    title: compileSongExpression('"come together" NOT Live'),
    directory: songDirectoryFilter("Rock"),
    membership: songMembershipFilter("inherited", draft, resolution).matches,
  };
  const searchText = prepareSongSearch(tracks);
  assert.deepEqual(trackIds(matchingSongs(tracks, searchText, filters)), [id]);
  assert.deepEqual(matchingSongs(tracks, searchText, { ...filters, artist: compileSongExpression("Together") }), []);
  assert.deepEqual(matchingSongs(tracks, searchText, { ...filters, title: compileSongExpression("Beatles") }), []);
});

test("working membership uses current direct IDs and authoritative inheritance paths", () => {
  const draft = new PlaylistDraft(null);
  draft.changeMembership({ addTracks: [1, id], addChildren: ["left", "right"] });
  const ready = resolve([[1, []], [2, ["left"]], [id, ["left", "right"]]]);
  const classifications = (status = ready) => ["direct", "inherited", "both", "absent"].map((category) =>
    [1, 2, 3, id].filter(songMembershipFilter(category, draft, status).matches));
  assert.deepEqual(classifications(), [[1], [2], [id], [3]]);
  draft.changeMembership({ addTracks: [2], removeTracks: [1] });
  assert.deepEqual(classifications(resolve([[2, ["left"]], [id, ["left", "right"]]])), [[], [], [2, id], [1, 3]]);
  for (const status of ["pending", "unavailable"]) {
    const obsolete = { ...ready, status };
    assert.deepEqual(songMembershipFilter("absent", draft, obsolete), { status });
    assert.equal(songMembershipFilter("all", draft, obsolete).matches(2), true);
  }
  draft.changeMembership({ removeChildren: ["left", "right"] });
  assert.deepEqual(classifications({ status: "pending" }), [[2, id], [], [], [1, 3]]);
  draft.undoMembership();
  assert.deepEqual(songMembershipFilter("both", draft, { status: "pending" }), { status: "pending" });
  draft.undoMembership();
  assert.deepEqual(classifications(), [[1], [2], [id], [3]]);
  draft.redoMembership();
  draft.redoMembership();
  assert.deepEqual(classifications({ status: "unavailable" }), [[2, id], [], [], [1, 3]]);
});

test("Destination can repair missing catalog references without treating them as root files", () => {
  const missing = id + 1n;
  const direct = [{ track_id: missing }, tracks[3]];
  const filters = {
    artist: compileSongExpression("NOT Beatles"),
    title: compileSongExpression(""),
    membership: () => true,
  };
  const searchText = prepareSongSearch(tracks);
  assert.deepEqual(trackIds(matchingSongs(direct, searchText, {
    ...filters, directory: songDirectoryFilter(""),
  })), [missing, 4]);
  assert.deepEqual(trackIds(matchingSongs(direct, searchText, {
    ...filters, directory: songDirectoryFilter("."),
  })), [4]);
  assert.deepEqual(matchingSongs(direct, searchText, {
    ...filters, directory: songDirectoryFilter("Rock"),
  }), []);
});

test("Destination inheritance labels use the same current provenance as membership filtering", () => {
  const draft = new PlaylistDraft(null);
  draft.changeMembership({ addTracks: [1, id], addChildren: ["left", "right"] });
  const ready = resolve([[1, []], [id, ["left", "right"]]]);
  const inheritance = songInheritance(draft, ready);
  assert.equal(inheritance, songInheritance(draft, ready));
  assert.equal(inheritance.has(id), true);
  assert.equal(inheritance.has(1), false);
  for (const status of ["pending", "unavailable"]) {
    assert.deepEqual(songInheritance(draft, { ...ready, status }), { status });
  }
  const current = resolve([[1, ["left"]], [id, []]]);
  assert.equal(songInheritance(draft, current).has(1), true);
  assert.equal(songInheritance(draft, current).has(id), false);
  draft.changeMembership({ removeChildren: ["left", "right"] });
  assert.equal(songInheritance(draft, { status: "pending" }).has(id), false);
});

test("sort order is case insensitive, numeric for Length, with fixed secondary ordering and exact ID ties", () => {
  for (const [column, direction, ids] of [
    ["artist", 1, [2, 1, 3, id, 4]], ["artist", -1, [1, 3, id, 2, 4]],
    ["title", 1, [1, 3, id, 2, 4]], ["title", -1, [2, 1, 3, id, 4]],
    ["duration_seconds", 1, [2, 1, id, 3, 4]], ["duration_seconds", -1, [3, 1, id, 2, 4]],
  ]) {
    assert.deepEqual(trackIds(sortSongs([...tracks].reverse(), column, direction)), ids);
  }
  assert.deepEqual(trackIds(sortSongs(tracks)), [2, 1, 3, id, 4]);
});

test("English natural sorting groups accents and case, then uses secondary metadata and exact IDs", () => {
  const accented = [
    { track_id: id, artist: "Älva", title: "Écho" },
    { track_id: id - 1n, artist: "ALVA", title: "Echo" },
    { track_id: 1, artist: "Alva", title: "Örb" },
    { track_id: 2, artist: "Örn", title: "Ünite" },
    { track_id: 3, artist: "Ülla", title: "Ärc" },
    { track_id: 4, artist: "Zed", title: "Zoo" },
    { track_id: 5, artist: "", title: null },
  ];
  assert.deepEqual(trackIds(sortSongs(accented, "artist")), [id - 1n, id, 1, 2, 3, 4, 5]);
  assert.deepEqual(trackIds(sortSongs(accented, "artist", -1)), [4, 3, 2, id - 1n, id, 1, 5]);
  assert.deepEqual(trackIds(sortSongs(accented, "title")), [3, id - 1n, id, 1, 2, 4, 5]);
  assert.deepEqual(trackIds(sortSongs(accented, "title", -1)), [4, 2, 1, id - 1n, id, 3, 5]);
  assert.equal(sortSongs(accented)[1].artist, "Älva");
});

test("selection uses exact IDs and visible ranges, retaining only visible identities across changes", () => {
  const selection = new SongSelection();
  const adjacent = id - 1n;
  selection.reconcile([1, adjacent, id, 4, 5]);
  selection.select(adjacent);
  selection.select(id, { toggle: true });
  assert.deepEqual([...selection.selected], [adjacent, id]);
  selection.select(id, { toggle: true });
  assert.deepEqual([...selection.selected], [adjacent]);
  selection.select(5, { range: true, toggle: true });
  assert.deepEqual([...selection.selected], [adjacent, id, 4, 5]);
  selection.reconcile([5, id, 4, adjacent, 1]);
  selection.select(4, { range: true });
  assert.deepEqual([...selection.selected], [id, 4]);
  selection.reconcile([5, 4, 6]);
  assert.deepEqual([...selection.selected], [4]);
  assert.equal(selection.anchor, null);
  selection.select(6, { range: true, from: 4 });
  assert.deepEqual([...selection.selected], [4, 6]);
  selection.selectAll(4);
  assert.deepEqual([...selection.selected], [5, 4, 6]);
  selection.reconcile([5, 4, 6, id]);
  assert.equal(selection.selected.has(id), false);
});

test("song sorting treats embedded 2 and 02 as equal and preserves display text", () => {
  const songs = [
    { track_id: id, artist: "CAFÉ 02", title: "Take 2", duration_seconds: 0 },
    { track_id: id - 1n, artist: "Cafe\u0301 2", title: "Take 02", duration_seconds: 0 },
    { track_id: 1, artist: "Cafe 2", title: "Take 10", duration_seconds: 10 },
    { track_id: 2, artist: "Café 10", title: "Take 1", duration_seconds: 2 },
    { track_id: 3, artist: "", title: null, duration_seconds: null },
  ];
  const sorted = sortSongs(songs, "artist");
  assert.deepEqual(trackIds(sorted), [id - 1n, id, 1, 2, 3]);
  assert.equal(sorted[0].artist, "Cafe\u0301 2");
  assert.deepEqual(trackIds(sortSongs(songs, "artist", -1)), [2, id - 1n, id, 1, 3]);
  assert.deepEqual(trackIds(sortSongs(songs, "title", -1)), [1, id - 1n, id, 2, 3]);
  assert.deepEqual(trackIds(sortSongs(songs, "duration_seconds")), [id - 1n, id, 2, 1, 3]);
});

test("directory selectors keep the root and each exact hierarchy together in natural sibling order", () => {
  const paths = [
    "Café 10/A/song.mp3", "Café 2/Set 10/song.mp3", "Cafe\u0301 02/Z/song.mp3",
    "CAFE 2/A/song.mp3", "Café 2/Set 2/song.mp3", "root.mp3",
  ];
  assert.deepEqual(songDirectories(paths.map((relative_path) => ({ relative_path }))), [
    ".", "CAFE 2", "CAFE 2/A", "Cafe\u0301 02", "Cafe\u0301 02/Z",
    "Café 2", "Café 2/Set 2", "Café 2/Set 10", "Café 10", "Café 10/A",
  ]);
});

const recordings = [
  { track_id: 1, release_year: 1980, sung_language: "deu,eng", artist_country: "AT" },
  { track_id: 2, release_year: 1989, sung_language: "eng", artist_country: "GB" },
  { track_id: 3, release_year: 1990, sung_language: "zxx", artist_country: "AT" },
  { track_id: 4, release_year: null, sung_language: "und", artist_country: null },
  { track_id: 5, release_year: null, sung_language: null, artist_country: null },
  { track_id: 6, release_year: 1985, sung_language: "mul", artist_country: "DE" },
];
const filtered = (criteria) => recordings.filter(metadataFilter(criteria)).map(({ track_id }) => track_id);

test("exact years and inclusive year ranges exclude missing dates and reject invalid bounds", () => {
  assert.deepEqual(filtered({}), [1, 2, 3, 4, 5, 6]);
  assert.deepEqual(filtered({ year: "1980" }), [1]);
  assert.deepEqual(filtered({ year: "missing" }), [4, 5]);
  assert.deepEqual(filtered({ year: "range", from: "1980", to: "1989" }), [1, 2, 6]);
  assert.deepEqual(filtered({ year: "range", from: "1989", to: "1989" }), [2]);
  for (const [from, to] of [["", "1980"], ["1980", ""], ["1989", "1980"], ["19xx", "2020"], ["1e03", "1990"]]) {
    assert.equal(metadataFilter({ year: "range", from, to }), null);
  }
});

test("language codes are whole tokens, including secondary languages and special values", () => {
  assert.deepEqual(filtered({ language: "deu" }), [1]);
  assert.deepEqual(filtered({ language: "eng" }), [1, 2]);
  assert.deepEqual(filtered({ language: "en" }), []);
  assert.deepEqual(filtered({ language: "multi" }), [1, 6]);
  assert.deepEqual(filtered({ language: "zxx" }), [3]);
  assert.deepEqual(filtered({ language: "und" }), [4]);
  assert.deepEqual(filtered({ language: "missing" }), [5]);
  assert.deepEqual(filtered({ country: "missing" }), [4, 5]);
  assert.deepEqual(filtered({ country: "AT" }), [1, 3]);
  assert.deepEqual(filtered({ language: "eng", country: "AT", year: "range", from: "1980", to: "1989" }), [1]);
});
