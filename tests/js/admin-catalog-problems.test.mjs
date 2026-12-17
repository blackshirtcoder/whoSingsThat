import assert from "node:assert/strict";
import test from "node:test";
import { sortProblems } from "../../src/who_sings_that/web/static/admin-catalog-problems.js";
import { compareCandidatePaths, diagnosticSentenceCase, groupedFingerprint, numberedConflictRecords } from "../../src/who_sings_that/web/static/admin-problem-details.js";

const problem = (id, fields = {}) => ({
  problem_id: String(id), problem_type: "duplicate_recording", resolution: "External", ...fields,
});
const ids = (rows, field, direction) => sortProblems(rows, field, direction).map((row) => row.problem_id);

test("problem subjects sort naturally and absent subjects stay last", () => {
  const rows = [
    problem(1),
    problem(2, { relative_path: "Étude 10.mp3" }),
    problem(3, { relative_path: "etude 2.mp3" }),
    problem(4, { artist: "Étude 20", title: "Song" }),
  ];
  assert.deepEqual(ids(rows, "subject", 1), ["3", "2", "4", "1"]);
  assert.deepEqual(ids(rows, "subject", -1), ["4", "2", "3", "1"]);
});

test("case and accent ties use ascending title and exact deterministic identity", () => {
  const first = "9007199254740992";
  const second = "9007199254740993";
  const rows = [
    problem(second, { artist: "Zoë", title: "Track 2" }),
    problem(2, { artist: "zoe", title: "Track 10" }),
    problem(first, { artist: "ZOË", title: "Track 2" }),
    problem(1, { artist: "Ada", title: "Track 1", resolution: "Assisted", problem_type: "ambiguous_relocation" }),
  ];
  assert.deepEqual(ids(rows, "subject", -1), [first, second, "2", "1"]);
  assert.deepEqual(ids(rows, "resolution", -1), [first, second, "2", "1"]);
  assert.deepEqual(ids(rows, "problem_type", 1), ["1", first, second, "2"]);
  assert.deepEqual(ids(rows.toReversed(), "problem_type", 1), ["1", first, second, "2"]);
});

test("fingerprint grouping preserves all stored characters", () => {
  assert.equal(groupedFingerprint("0123456789abcdef"), "0123-4567-89ab-cdef");
  assert.equal(groupedFingerprint("ABCDEF0123456789"), "ABCD-EF01-2345-6789");
  assert.equal(groupedFingerprint("0123-4567-89ab-cdef"), "0123-4567-89ab-cdef");
  assert.equal(groupedFingerprint("0123456789abcdef01"), "0123456789abcdef01");
});

test("diagnostic sentence case preserves technical details", () => {
  assert.equal(diagnosticSentenceCase("incompatible claims. a file at folder/song.mp3 is unexamined."),
    "Incompatible claims. A file at folder/song.mp3 is unexamined.");
  assert.equal(diagnosticSentenceCase("  élémént missing (OSError)"), "  Élémént missing (OSError)");
});

test("candidate path order is reflexive, antisymmetric, and transitive", () => {
  const paths = ["Étude 10.mp3", "étude 2.mp3", "E\u0301tude 2.mp3", "Etude 02.mp3", "ETUDE 2.mp3"];
  const expected = [...paths.slice(1)].sort().concat(paths[0]);
  assert.deepEqual(paths.toSorted(compareCandidatePaths), expected);
  for (const a of paths) {
    assert.equal(compareCandidatePaths(a, a), 0);
    for (const b of paths) {
      const ab = compareCandidatePaths(a, b);
      assert.equal(ab + compareCandidatePaths(b, a), 0);
      for (const c of paths) {
        if (ab <= 0 && compareCandidatePaths(b, c) <= 0) {
          assert.ok(compareCandidatePaths(a, c) <= 0);
        }
      }
    }
  }
});

test("conflict candidate order uses missing metadata last and exact paths and IDs for ties", () => {
  const entry = (track_id, artist, title, relative_path) => ({
    original: { track_id, artist, title, relative_path },
  });
  const first = entry("9007199254740992", "Zoë 2", "Chanson", "Étude 2.mp3");
  const second = entry("9007199254740993", "Zoe\u0308 02", "CHANSON", "Étude 2.mp3");
  const earlierPath = entry("9", "ZOË 2", "Chanson", "Etude 02.mp3");
  const noPath = entry("1", "Zoë 2", "Chanson");
  const noTitle = entry("2", "Zoë 2", "", "A.mp3");
  const noArtist = entry("3", null, "A", "A.mp3");
  const expected = [earlierPath, first, second, noPath, noTitle, noArtist];
  const input = expected.toReversed();
  const sorted = numberedConflictRecords(input);
  assert.deepEqual(sorted, expected);
  assert.deepEqual(numberedConflictRecords(expected), expected);
  sorted.forEach((record, index) => assert.equal(record, expected[index]));
  assert.deepEqual(input, expected.toReversed());
});
