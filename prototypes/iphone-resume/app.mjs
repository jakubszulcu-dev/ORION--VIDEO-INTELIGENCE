import { initialUpload } from "./upload-machine.mjs";
import { restoreDemo, shouldShowReport, transitionDemo } from "./demo-flow.mjs";

const key = "orion-demo-resume-v1";
const view = {
  idle: ["Gotowe do próby", "Pięć fikcyjnych części. Żaden plik nie zostanie wysłany.", "Rozpocznij próbę"],
  running: ["Trwa symulacja", "Potwierdzamy kolejne części filmu testowego.", "Przesyłanie…"],
  paused: ["Połączenie przerwane", "Zachowaliśmy części 1–3. Stuknij Wznów, aby dokończyć tylko części 4 i 5.", "Wznów"],
  complete: ["Gotowe: 5 z 5 części", "Części 1–3 nie zostały powtórzone. Przykładowy raport jest poniżej.", "Zacznij od nowa"],
  cancelled: ["Próba anulowana", "Wyczyściliśmy postęp tej symulacji. Możesz rozpocząć nową próbę.", "Nowa próba"],
};

function restore() {
  try { return restoreDemo(localStorage.getItem(key)); }
  catch { return initialUpload(); }
}

const primary = document.querySelector("#primary");
const cancel = document.querySelector("#cancel");
const report = document.querySelector("#report");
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
  cancel.hidden = !["paused", "running"].includes(state.phase);
  report.hidden = !shouldShowReport(state);
  if (state.phase === "running") timer = setTimeout(() => dispatch("tick"), 440);
}

function dispatch(event) {
  const prior = state.phase;
  state = transitionDemo(state, event);
  try { localStorage.setItem(key, JSON.stringify(state)); } catch { /* simulation still works */ }
  render();
  if (event === "tick" && prior !== state.phase) primary.focus({ preventScroll: true });
}

primary.addEventListener("click", () => {
  if (state.phase === "idle") dispatch("start");
  else if (state.phase === "paused") dispatch("resume");
  else if (["complete", "cancelled"].includes(state.phase)) dispatch("reset");
});
cancel.addEventListener("click", () => {
  dispatch("cancel");
  primary.focus({ preventScroll: true });
});
render();
