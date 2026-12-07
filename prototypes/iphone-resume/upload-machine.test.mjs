import test from "node:test";
import assert from "node:assert/strict";

const { initialUpload, transition } = await import(
  process.env.ORION_CANDIDATE || "./upload-machine.mjs"
);

const run = (state, ...events) => events.reduce(transition, state);
const interrupted = () => run(initialUpload(), "start", "tick", "tick", "tick");

test("starts empty and won't advance before start", () => {
  const initial = initialUpload();
  assert.deepEqual(initial, { phase: "idle", confirmed: [], attempts: [] });
  assert.deepEqual(transition(initial, "tick"), initial);
});

test("interrupts after three confirmed parts", () => {
  assert.deepEqual(interrupted(), { phase: "paused", confirmed: [1, 2, 3], attempts: [1, 2, 3] });
});

test("paused progress survives reload and extra ticks", () => {
  const restored = JSON.parse(JSON.stringify(interrupted()));
  assert.deepEqual(run(restored, "tick", "tick", "start"), interrupted());
});

test("resumes only missing parts, even if resume is tapped twice", () => {
  const resumed = run(interrupted(), "resume", "resume", "tick");
  assert.deepEqual(resumed, { phase: "running", confirmed: [1, 2, 3, 4], attempts: [1, 2, 3, 4] });
  const result = run(resumed, "tick", "tick", "resume", "start");
  assert.deepEqual(result, { phase: "complete", confirmed: [1, 2, 3, 4, 5], attempts: [1, 2, 3, 4, 5] });
});

test("reset starts a clean independent run", () => {
  const reset = run(interrupted(), "reset", "tick", "resume");
  assert.deepEqual(reset, initialUpload());
  assert.deepEqual(run(reset, "start", "tick").confirmed, [1]);
});

test("transition never mutates prior state", () => {
  const paused = interrupted();
  Object.freeze(paused.confirmed);
  Object.freeze(paused.attempts);
  Object.freeze(paused);
  assert.deepEqual(run(paused, "resume", "tick").confirmed, [1, 2, 3, 4]);
  assert.deepEqual(paused.confirmed, [1, 2, 3]);
});
