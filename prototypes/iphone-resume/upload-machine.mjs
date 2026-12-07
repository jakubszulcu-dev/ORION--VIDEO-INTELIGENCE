// Pure state machine for the synthetic ORION upload, with no network or file access.
export function initialUpload() {
  return { phase: "idle", confirmed: [], attempts: [] };
}

export function transition(state, event) {
  if (event === "reset") return initialUpload();
  if (event === "start" && state.phase === "idle") {
    return { ...state, phase: "running" };
  }
  if (event === "resume" && state.phase === "paused") {
    return { ...state, phase: "running" };
  }
  if (event !== "tick" || state.phase !== "running") return state;
  const next = [1, 2, 3, 4, 5].find((part) => !state.confirmed.includes(part));
  const confirmed = [...state.confirmed, next];
  const attempts = [...state.attempts, next];
  const phase = next === 5 ? "complete" : next === 3 ? "paused" : "running";
  return { phase, confirmed, attempts };
}
