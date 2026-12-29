import assert from "node:assert/strict";
import test from "node:test";

import { observeMaintenance, reconciliationProgress } from "../../src/who_sings_that/web/static/admin-maintenance.js";

const drain = () => new Promise(setImmediate);
const idle = { operation_id: null, state: "idle", active: false };
const running = (id) => ({ operation_id: id, state: "running", active: true });
const terminal = (id) => ({ operation_id: id, state: "succeeded", active: false });

test("maintenance polling serializes reads, discards superseded responses, and recovers", async () => {
  let timer;
  const reads = [];
  const updates = [];
  let failures = 0;
  const monitor = observeMaintenance(
    () => new Promise((resolve, reject) => reads.push({ resolve, reject })),
    (next, previous) => updates.push([next, previous]),
    () => { failures += 1; },
    {
      schedule(callback, delay) { return (timer = { callback, delay }); },
      unschedule() { timer = undefined; },
    },
  );
  assert.equal(reads.length, 1);
  reads[0].resolve(idle);
  await drain();
  assert.equal(timer.delay, 2000);
  timer.callback();
  monitor.accept(running("new"));
  monitor.refresh();
  assert.equal(reads.length, 2);
  reads[1].resolve(terminal("old"));
  await drain();
  assert.equal(monitor.current.operation_id, "new");
  assert.equal(updates.length, 2);
  assert.equal(timer.delay, 0);
  timer.callback();
  reads[2].reject(new Error("lost connection"));
  await drain();
  assert.equal(failures, 1);
  assert.equal(timer.delay, 250);
  timer.callback();
  reads[3].resolve(terminal("new"));
  await drain();
  assert.deepEqual(updates.at(-1), [terminal("new"), running("new")]);
  assert.equal(timer.delay, 2000);
  timer.callback();
  reads[4].resolve(running("external"));
  await drain();
  assert.equal(monitor.current.operation_id, "external");
  assert.equal(timer.delay, 250);
});

test("only the server's inspection fraction is rendered as determinate progress", () => {
  const snapshot = {
    progress: { phase: "discovery", discovery_stage: "enumeration", discovered: 10, relative_directory: "." },
  };
  assert.deepEqual(reconciliationProgress(snapshot), {
    message: "Enumerating files…", fraction: null,
    rows: [["Current directory", "Catalog root"], ["Files discovered", "10"]],
  });
  Object.assign(snapshot.progress, {
    discovery_stage: "inspection", relative_directory: "Rock", examined: 7,
    inspection_total: 10, fraction: 0.7, healthy: 6, unhealthy: 1,
  });
  assert.deepEqual(reconciliationProgress(snapshot), {
    message: "Inspecting files…", fraction: 0.7,
    rows: [["Current directory", "Rock"], ["Examined", "7 of 10 (70%)"], ["Healthy", "6"], ["Unhealthy", "1"]],
  });
  snapshot.cancellation_pending = true;
  assert.equal(reconciliationProgress(snapshot).message, "Canceling…");
  snapshot.cancellation_pending = false;
  for (const [phase, message] of [["analysis", "Analyzing catalog…"], ["database_update", "Updating database…"]]) {
    snapshot.progress.phase = phase;
    assert.deepEqual(reconciliationProgress(snapshot), { message, fraction: null, rows: [] });
  }
});

test("post-commit metadata progress reports incomplete recordings checked", () => {
  const progress = {
    phase: "metadata", fraction: 0.5,
    metadata: { processed: 10, total: 20, updated: 7, failed: 1 },
  };
  assert.deepEqual(reconciliationProgress({ progress }), {
    message: "Looking up metadata for all four collections…", fraction: 0.5,
    rows: [["Checked", "10 of 20"], ["Recordings updated", "7"], ["Lookup failures", "1"]],
  });
});
