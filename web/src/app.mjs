import { analyze, parseCaptions, MAX_CAPTION_BYTES, MAX_VIDEO_BYTES, MAX_FRAMES } from './media.mjs';
import { demoFile, poster } from './demo.mjs';
import { recognizeFrame } from './ocr.mjs';
import { evidenceText } from './evidence.mjs';

const element = id => document.getElementById(id);
const storageKey = 'orion-video.latest-report.v1';
const maxReportLength = 4000000;
let source = null;
let subtitle = null;
let active = null;
let ocrJob = null;
let report = null;
let currentFrame = 0;
let savedReport = null;
let subtitleRevision = 0;
let readingSubtitle = false;

function status(message, error = false) {
  element('status').textContent = message;
  element('status').dataset.error = String(error);
}

function size(bytes) {
  return bytes < 1048576 ? Math.ceil(bytes / 1024) + ' KiB' : (bytes / 1048576).toFixed(1) + ' MiB';
}

function clock(seconds) {
  const whole = Math.floor(seconds);
  const hh = Math.floor(whole / 3600);
  const mm = String(Math.floor(whole / 60) % 60).padStart(2, '0');
  return (hh ? hh + ':' : '') + mm + ':' + String(whole % 60).padStart(2, '0');
}

function refreshControls() {
  const busy = Boolean(active);
  for (const id of ['video-file', 'subs-file', 'interval', 'demo', 'open-saved', 'clear', 'remove-subs']) {
    element(id).disabled = busy;
  }
  element('analyze').disabled = busy || readingSubtitle || !source;
  element('open-saved').disabled = busy || !savedReport;
  element('analyze').hidden = busy;
  element('cancel').hidden = !busy;
  element('progress-row').hidden = !busy;
  element('save').disabled = !report || busy || Boolean(ocrJob);
  element('export').disabled = !report || busy || Boolean(ocrJob);
  element('export-evidence').disabled = !report || busy || Boolean(ocrJob);
  element('ocr').disabled = !report || busy || Boolean(ocrJob);
  element('cancel-ocr').hidden = !ocrJob;
  element('ocr-language').disabled = busy || Boolean(ocrJob);
}

function showSource() {
  element('filename').textContent = source ? source.name : 'Wybierz film z urządzenia';
  element('filehint').textContent = source ? size(source.size) : 'MP4, MOV lub WebM · do 512 MiB';
  element('subs-name').textContent = subtitle ? subtitle.name : 'Dodaj SRT / VTT';
  element('remove-subs').hidden = !subtitle;
  refreshControls();
}

function resetSubtitle() {
  subtitleRevision++;
  readingSubtitle = false;
  subtitle = null;
  element('subs-file').value = '';
}

function chooseFile(file) {
  if (active || !file) return;
  if (source) resetSubtitle();
  source = file;
  if (!file.size || file.size > MAX_VIDEO_BYTES) {
    source = null;
    status('Plik jest pusty lub przekracza limit 512 MiB.', true);
  } else {
    status('Film gotowy do analizy.');
  }
  element('video-file').value = '';
  showSource();
}

function stopOCR() {
  if (ocrJob) ocrJob.abort();
  ocrJob = null;
  refreshControls();
}

function frameDescription(frame) {
  const change = frame.change === null ? '' : ' · Zmiana od poprzedniej klatki ' + frame.change + '%';
  return clock(frame.seconds) + ' · Jasność ' + frame.luma + '%' + change;
}

function selectFrame(index) {
  stopOCR();
  currentFrame = index;
  const frame = report.frames[index];
  const buttons = Array.from(element('frames').children);
  buttons.forEach((button, i) => button.setAttribute('aria-pressed', String(i === index)));
  element('selected-frame').src = frame.image;
  element('selected-frame').alt = 'Klatka filmu z pozycji ' + clock(frame.seconds);
  element('selected-caption').textContent = frameDescription(frame);
  showOCR();
}

function showOCR() {
  const language = element('ocr-language').value;
  const frame = report?.frames[currentFrame];
  const cached = frame?.ocr?.[language];
  element('ocr-output').textContent = typeof cached === 'string' ? cached || 'Nie wykryto tekstu.' : '';
}

function renderReport(value, focus = true) {
  stopOCR();
  report = value;
  element('report').hidden = false;
  element('save').textContent = 'Zapisz na urządzeniu';
  element('report-name').textContent = value.name;
  element('duration').textContent = clock(value.duration);
  element('dimensions').textContent = value.width + ' × ' + value.height;
  element('count').textContent = String(value.frames.length);
  element('size').textContent = size(value.bytes);
  const tiles = value.frames.map((frame, index) => {
    const button = document.createElement('button');
    button.className = 'frame';
    button.setAttribute('aria-label', 'Klatka ' + (index + 1) + ', ' + clock(frame.seconds));
    const img = document.createElement('img');
    img.src = frame.image;
    img.alt = '';
    const stamp = document.createElement('span');
    stamp.textContent = clock(frame.seconds);
    button.append(img, stamp);
    button.addEventListener('click', () => selectFrame(index));
    return button;
  });
  element('frames').replaceChildren(...tiles);
  const list = element('caption-list');
  list.replaceChildren();
  for (const cue of value.captions) {
    const row = document.createElement('li');
    row.textContent = clock(cue.start) + ' – ' + clock(cue.end) + ' · ' + cue.text;
    list.append(row);
  }
  element('caption-title').textContent = value.captions.length ? 'Napisy (' + value.captions.length + ')' : 'Brak dołączonych napisów';
  element('captions-panel').open = false;
  selectFrame(0);
  if (focus) element('report-title').focus();
}

async function run() {
  if (active || readingSubtitle || !source) return;
  stopOCR();
  const controller = new AbortController();
  active = controller;
  const interval = Number(element('interval').value);
  const cues = subtitle;
  element('progress').removeAttribute('value');
  status('Otwieranie filmu…');
  refreshControls();
  try {
    const result = await analyze(source, {
      signal: controller.signal, interval,
      onProgress(done, total) {
        element('progress').max = total;
        element('progress').value = done;
        status('Odczytano klatki: ' + done + ' z ' + total + '.');
      }
    });
    const output = {
      schema: 'orion.web/1', createdAt: new Date().toISOString(),
      method: 'Local browser video decode and sampled luma; timestamps are playback positions.',
      interval, ...result, captionsFile: cues?.name ?? null, captions: cues?.entries ?? []
    };
    renderReport(output);
    status('Analiza zakończona. Raport jest gotowy.');
  } catch (error) {
    if (error.name === 'AbortError') status('Anulowano analizę.');
    else status(error.message || 'Nie udało się przeanalizować filmu.', true);
  } finally {
    active = null;
    refreshControls();
  }
}

async function readOCR() {
  if (!report || ocrJob || active) return;
  const frame = report.frames[currentFrame];
  const language = element('ocr-language').value;
  if (typeof frame.ocr?.[language] === 'string') { showOCR(); return; }
  const controller = new AbortController();
  ocrJob = controller;
  refreshControls();
  element('ocr-output').textContent = 'Przygotowywanie lokalnego odczytu…';
  try {
    const output = await recognizeFrame(frame.image, {language, signal: controller.signal});
    if (ocrJob !== controller) return;
    frame.ocr ??= {};
    frame.ocr[language] = output.slice(0, 10000);
    element('save').textContent = 'Zapisz na urządzeniu';
    showOCR();
  } catch (error) {
    if (ocrJob !== controller) return;
    element('ocr-output').textContent = error.name === 'AbortError' ? 'Anulowano odczyt.' :
      'Odczyt tekstu nie powiódł się. ' + (error.message || 'Spróbuj ponownie.');
  } finally {
    if (ocrJob === controller) ocrJob = null;
    refreshControls();
  }
}

function inspectSaved(raw) {
  if (raw.length > maxReportLength) throw Error();
  const value = JSON.parse(raw);
  if (value?.schema !== 'orion.web/1' || typeof value.name !== 'string' ||
      !Number.isFinite(value.duration) || !Number.isSafeInteger(value.bytes) ||
      !Number.isSafeInteger(value.width) || !Number.isSafeInteger(value.height) ||
      !Array.isArray(value.frames) || !value.frames.length || value.frames.length > MAX_FRAMES ||
      !Array.isArray(value.captions) || value.captions.length > 2000) throw Error();
  for (const f of value.frames) {
    if (!Number.isFinite(f.seconds) || !Number.isFinite(f.luma) ||
        (f.change !== null && !Number.isFinite(f.change)) ||
        typeof f.image !== 'string' || !/^data:image\/jpeg;base64,[A-Za-z0-9+/]+=*$/.test(f.image)) throw Error();
  }
  for (const cue of value.captions) {
    if (!Number.isFinite(cue.start) || !Number.isFinite(cue.end) || typeof cue.text !== 'string') throw Error();
  }
  return value;
}

function updateSaved() {
  element('confirm-delete').hidden = true;
  try {
    const raw = localStorage.getItem(storageKey);
    savedReport = null;
    element('saved-section').hidden = raw === null;
    if (raw === null) return;
    try {
      savedReport = inspectSaved(raw);
      element('saved-name').textContent = savedReport.name;
    } catch {
      element('saved-name').textContent = 'Nie można odczytać tego zapisu. Możesz go usunąć.';
    }
    element('open-saved').disabled = !savedReport || Boolean(active);
  } catch {
    savedReport = null;
    element('saved-section').hidden = true;
  }
}

element('video-file').addEventListener('change', event => chooseFile(event.target.files[0]));
element('subs-file').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  resetSubtitle();
  const revision = subtitleRevision;
  readingSubtitle = true;
  refreshControls();
  try {
    if (file.size > MAX_CAPTION_BYTES) throw Error('Plik napisów może mieć maksymalnie 1 MiB.');
    const entries = parseCaptions(await file.text());
    if (revision !== subtitleRevision) return;
    if (!entries.length) throw Error('Nie znaleziono wpisów z czasem. Sprawdź format SRT lub VTT.');
    subtitle = {name: file.name, entries};
    status('Wczytano napisy: ' + entries.length + '.');
  } catch (error) {
    if (revision === subtitleRevision) status(error.message || 'Nie można odczytać napisów.', true);
  }
  if (revision === subtitleRevision) readingSubtitle = false;
  showSource();
});
element('remove-subs').addEventListener('click', () => { resetSubtitle(); showSource(); status('Usunięto wybrane napisy.'); });
const drop = element('drop');
for (const type of ['dragenter', 'dragover']) drop.addEventListener(type, event => {
  event.preventDefault();
  if (!active) drop.classList.add('drag');
});
drop.addEventListener('dragleave', () => drop.classList.remove('drag'));
drop.addEventListener('drop', event => {
  event.preventDefault();
  drop.classList.remove('drag');
  chooseFile(event.dataTransfer.files[0]);
});
element('analyze').addEventListener('click', run);
element('cancel').addEventListener('click', () => active?.abort());
element('demo').addEventListener('click', () => {
  if (active) return;
  resetSubtitle();
  chooseFile(demoFile());
  run();
});
element('ocr').addEventListener('click', readOCR);
element('cancel-ocr').addEventListener('click', () => { stopOCR(); element('ocr-output').textContent = 'Anulowano odczyt.'; });
element('ocr-language').addEventListener('change', () => { stopOCR(); showOCR(); });
element('save').addEventListener('click', () => {
  if (!report) return;
  try {
    const raw = JSON.stringify(report);
    if (raw.length > maxReportLength) throw Error();
    localStorage.setItem(storageKey, raw);
    updateSaved();
    status('Zapisano ostatni raport na tym urządzeniu.');
    element('save').textContent = 'Zapisano na urządzeniu';
  } catch { status('Brak miejsca lub dostępu do zapisu. Możesz pobrać raport jako JSON.', true); }
});
function downloadReport(body, type, filename) {
  const url = URL.createObjectURL(new Blob([body], { type }));
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  document.body.append(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
}
element('export').addEventListener('click', () => {
  if (report) downloadReport(JSON.stringify(report, null, 2), 'application/json', 'orion-raport.json');
});
element('export-evidence').addEventListener('click', () => {
  if (report) downloadReport(evidenceText(report), 'text/plain;charset=utf-8', 'orion-do-analizy.txt');
});
element('clear').addEventListener('click', () => {
  stopOCR();
  report = null;
  currentFrame = 0;
  source = null;
  resetSubtitle();
  element('frames').replaceChildren();
  element('selected-frame').removeAttribute('src');
  element('caption-list').replaceChildren();
  element('report-name').textContent = '';
  element('ocr-output').textContent = '';
  element('report').hidden = true;
  showSource();
  status('Zamknięto bieżący raport.');
  element('video-file').focus();
});
element('open-saved').addEventListener('click', () => {
  if (savedReport) renderReport(structuredCopy(savedReport));
});
function structuredCopy(value) { return JSON.parse(JSON.stringify(value)); }
element('delete').addEventListener('click', () => {
  element('confirm-delete').hidden = false;
  element('delete-no').focus();
});
element('delete-no').addEventListener('click', () => {
  element('confirm-delete').hidden = true;
  element('delete').focus();
});
element('delete-yes').addEventListener('click', () => {
  try {
    localStorage.removeItem(storageKey);
    updateSaved();
    element('save').textContent = 'Zapisz na urządzeniu';
    status('Usunięto zapis z tej przeglądarki.');
  } catch { status('Nie udało się usunąć zapisu.', true); }
});
window.addEventListener('storage', event => { if (!event.key || event.key === storageKey) updateSaved(); });
window.addEventListener('pagehide', () => { active?.abort(); stopOCR(); });
element('poster').src = poster;
showSource();
updateSaved();
