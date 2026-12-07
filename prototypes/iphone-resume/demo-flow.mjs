import { initialUpload, transition } from "./upload-machine.mjs";

const parts = [1, 2, 3, 4, 5];

export function transitionDemo(state, event) {
  if (event === "cancel") {
    return ["running", "paused"].includes(state.phase)
      ? { ...initialUpload(), phase: "cancelled" }
      : state;
  }
  return transition(state, event);
}

export function restoreDemo(raw) {
  try {
    const saved = JSON.parse(raw);
    const n = saved?.confirmed?.length;
    if (!Number.isInteger(n) || n < 0 || n > parts.length) return initialUpload();
    const prefix = JSON.stringify(parts.slice(0, n));
    if (JSON.stringify(saved.confirmed) !== prefix || JSON.stringify(saved.attempts) !== prefix) {
      return initialUpload();
    }
    const phase = saved.phase;
    if (!(phase === "idle" && n === 0 || phase === "cancelled" && n === 0
      || phase === "running" && n < 5 || phase === "paused" && n === 3
      || phase === "complete" && n === 5)) return initialUpload();
    return { phase, confirmed: [...saved.confirmed], attempts: [...saved.attempts] };
  } catch {
    return initialUpload();
  }
}

export function shouldShowReport(state) {
  return state.phase === "complete" && state.confirmed.join(",") === "1,2,3,4,5";
}
