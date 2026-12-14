import assert from "node:assert/strict";
import test from "node:test";
import { sortProblems } from "../../src/who_sings_that/web/static/admin-catalog-problems.js";
import { diagnosticSentenceCase, groupedFingerprint } from "../../src/who_sings_that/web/static/admin-problem-details.js";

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
