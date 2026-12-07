import { initialUpload, transition } from "./upload-machine.mjs";

const key = "orion-demo-resume-v1";
const standard = [1, 2, 3, 4, 5];
const view = {
  idle: ["Gotowe do próby", "Pięć fikcyjnych części. Żaden plik nie zostanie wysłany.", "Rozpocznij próbę"],
  running: ["Trwa symulacja", "Potwierdzamy kolejne części filmu testowego.", "Przesyłanie…"],
  paused: ["Połączenie przerwane", "Zachowaliśmy części 1–3. Stuknij Wznów, aby dokończyć tylko części 4 i 5.", "Wznów"],
  complete: ["Gotowe: 5 z 5 części", "Części 1–3 nie zostały powtórzone. Symulacja przesłała po wznowieniu tylko 4 i 5.", "Zacznij od nowa"],
};

function restore() {
  try {
    const saved = JSON.parse(localStorage.getItem(key));
    if (!saved || typeof saved !== "object") return initialUpload();
    const n = saved.confirmed?.length;
    if (!Number.isInteger(n) || n < 0 || n > 5) return initialUpload();
    const expected = JSON.stringify(standard.slice(0, n));
    if (JSON.stringify(saved.confirmed) !== expected || JSON.stringify(saved.attempts) !== expected) {
      return initialUpload();
    }
    const phase = n === 5 ? "complete" : n === 3 && saved.phase === "paused" ? "paused"
      : saved.phase === "running" && n < 5 ? "running" : "idle";
    if (phase === "idle") return initialUpload();
    return { phase, confirmed: saved.confirmed, attempts: saved.attempts };
  } catch {
    return initialUpload();
  }
}

const primary = document.querySelector("#primary");
const reset = document.querySelector("#reset");
const progress = document.querySelector("#progress");
const count = document.querySelector("#progress-num");
const status = document.querySelector("#status");
const title = document.querySelector("#status-title");
const detail = document.querySelector("#status-detail");
const chunks = [...document.querySelectorAll(".chunks li")];
let state = restore();
let timer;

function render() {
  clearTimeout(timer);
  const completed = state.confirmed.length;
  const [heading, description, button] = view[state.phase];
  progress.value = completed;
  count.firstChild.nodeValue = String(completed);
  chunks.forEach((element, index) => {
    const done = state.confirmed.includes(index + 1);
    element.classList.toggle("done", done);
    element.querySelector("small").textContent = done ? "Gotowa" : "Oczekuje";
  });
  const changed = status.dataset.phase !== state.phase;
  if (changed) {
    status.dataset.phase = state.phase;
    title.textContent = heading;
    detail.textContent = description;
    primary.textContent = button;
  }
  primary.disabled = state.phase === "running";
  reset.hidden = !["paused", "running"].includes(state.phase);
  if (state.phase === "running") timer = setTimeout(() => dispatch("tick"), 440);
}

function dispatch(event) {
  const prior = state.phase;
  state = transition(state, event);
  try { localStorage.setItem(key, JSON.stringify(state)); } catch { /* simulation still works */ }
  render();
  if (event === "tick" && prior !== state.phase) primary.focus({ preventScroll: true });
}

primary.addEventListener("click", () => {
  if (state.phase === "idle") dispatch("start");
  else if (state.phase === "paused") dispatch("resume");
  else if (state.phase === "complete") dispatch("reset");
});
reset.addEventListener("click", () => {
  dispatch("reset");
  primary.focus({ preventScroll: true });
});
render();
