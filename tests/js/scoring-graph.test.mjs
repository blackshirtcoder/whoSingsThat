import assert from "node:assert/strict";
import test from "node:test";

import { previewPoints, scoringPosition } from "../../src/who_sings_that/web/static/scoring-graph.js";

const rules = (duration, plateau, timeout = 1) => ({
  duration_seconds: duration,
  plateau_end_seconds: plateau,
  maximum_multiplier: 3,
  minimum_multiplier: 1,
  timeout_multiplier: timeout,
});

test("the marker uses elapsed time on the plateau and interpolates along the ramp", () => {
  for (const [duration, plateau] of [[20, 6], [37, 4.625], [10, 0]]) {
    const curve = rules(duration, plateau);
    const start = scoringPosition(curve, 0);
    const boundary = scoringPosition(curve, plateau);
    const middle = scoringPosition(curve, (duration + plateau) / 2);
    const timeout = scoringPosition(curve, duration);
    assert.equal(start.multiplier, 3);
    assert.equal(boundary.multiplier, 3);
    assert.equal(boundary.y, start.y);
    assert.equal(boundary.x, start.x + (timeout.x - start.x) * plateau / duration);
    assert.equal(middle.multiplier, 2);
    assert.equal(middle.x, (boundary.x + timeout.x) / 2);
    assert.equal(middle.y, (boundary.y + timeout.y) / 2);
    assert.equal(middle.remaining, (duration - plateau) / 2);
    assert.equal(timeout.multiplier, 1);
    assert.equal(timeout.remaining, 0);
    assert.deepEqual(scoringPosition(curve, -1), start);
    assert.deepEqual(scoringPosition(curve, duration + 1), timeout);
  }
});

test("a full plateau reaches timeout at maximum multiplier", () => {
  const curve = rules(7, 7, 3);
  const start = scoringPosition(curve, 0);
  const timeout = scoringPosition(curve, 7);
  assert.equal(timeout.multiplier, 3);
  assert.equal(timeout.y, start.y);
  assert.ok(timeout.x > start.x);
});

test("point preview uses server cutoffs, including instants with the same display multiplier", () => {
  // A 20-point score on the server's 40-second, zero-plateau ramp.
  const artist = { initial_points: 60, drop_times: [1.0000000000000002e-26, 1.0000000000000002, 2.0000000000000004] };
  for (const [elapsed, expected] of [[0, 60], [1, 59], [1.0000000000000002, 58], [2, 58], [2.0000000000000004, 57]]) {
    assert.equal(previewPoints(artist, elapsed), expected);
  }
  assert.equal(previewPoints({ ...artist, drop_times: [] }, 10), 60);
});
