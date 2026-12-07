import assert from "node:assert/strict";
import test from "node:test";

const { restoreDemo, transitionDemo, shouldShowReport } = await import(
  process.env.ORION_FLOW || "./demo-flow.mjs"
);

const start = () => restoreDemo(null);
const run = (state, ...events) => events.reduce(transitionDemo, state);
const paused = () => run(start(), "start", "tick", "tick", "tick");
const finished = () => run(paused(), "resume", "tick", "tick");

test("cancel while running clears the run and rejects a late tick", () => {
  const x = run(start(), "start", "tick", "cancel", "tick");
  assert.deepEqual(x, { phase: "cancelled", confirmed: [], attempts: [] });
  assert.equal(shouldShowReport(x), false);
});

test("cancel while paused prevents resuming that run", () => {
  const x = run(paused(), "cancel", "resume", "tick");
  assert.equal(x.phase, "cancelled");
  assert.deepEqual(x.confirmed, []);
  assert.equal(shouldShowReport(x), false);
});

test("reloading a cancelled run cannot resurrect it", () => {
  const x = run(paused(), "cancel");
  assert.deepEqual(restoreDemo(JSON.stringify(x)), x);
  assert.deepEqual(run(x, "reset", "start", "tick").confirmed, [1]);
});

test("report only after successful completion, not after reset", () => {
  assert.equal(shouldShowReport(paused()), false);
  assert.equal(shouldShowReport(finished()), true);
  assert.equal(shouldShowReport(run(finished(), "reset")), false);
});

test("restores only consistent saved states and ignores duplicate parts", () => {
  assert.deepEqual(restoreDemo(JSON.stringify(finished())), finished());
  const bad = { phase: "complete", confirmed: [1, 2, 3, 4, 4], attempts: [1, 2, 3, 4, 4] };
  assert.deepEqual(restoreDemo(JSON.stringify(bad)), start());
  assert.deepEqual(restoreDemo(JSON.stringify({ ...paused(), phase: "complete" })), start());
  assert.deepEqual(restoreDemo("not json"), start());
});

test("does not mutate the cancelled source state", () => {
  const x = paused();
  Object.freeze(x);
  Object.freeze(x.confirmed);
  Object.freeze(x.attempts);
  const y = run(x, "cancel");
  assert.deepEqual(x.confirmed, [1, 2, 3]);
  assert.deepEqual(y.confirmed, []);
});
