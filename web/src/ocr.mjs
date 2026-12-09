// Fixed static imports are resolved relative to the app's public base.
// The engine and language files contain only shipped code and public weights.
function loadAsset(name) {
  const url = new URL('./ocr/' + name + '.mjs', document.baseURI);
  if (url.origin !== location.origin) throw new Error('Nieprawidłowe źródło OCR.');
  return import(/* @vite-ignore */ url.href);
}

const IMAGE_PREFIX = 'data:image/jpeg;base64,';
const MAX_JPEG_BYTES = 192 * 1024;
const MAX_SIDE = 320;
let busy = false;

function thumbnailBytes(image) {
  if (typeof image !== 'string' || !image.startsWith(IMAGE_PREFIX) ||
      image.length > IMAGE_PREFIX.length + Math.ceil(MAX_JPEG_BYTES / 3) * 4) {
    throw new Error('OCR wymaga miniatury utworzonej przez ORION.');
  }
  const bytes = Uint8Array.from(atob(image.slice(IMAGE_PREFIX.length)), (char) => char.charCodeAt(0));
  if (bytes[0] === 255 && bytes[1] === 216) {
    for (let i = 2; i + 8 < bytes.length && bytes[i] === 255;) {
      const marker = bytes[i + 1];
      const size = (bytes[i + 2] << 8) | bytes[i + 3];
      if (size < 2 || i + 2 + size > bytes.length || marker === 218) break;
      if ([192, 193, 194].includes(marker) && size >= 8) {
        const height = (bytes[i + 5] << 8) | bytes[i + 6];
        const width = (bytes[i + 7] << 8) | bytes[i + 8];
        if (width > 0 && height > 0 && Math.max(width, height) <= MAX_SIDE) return bytes;
        break;
      }
      i += 2 + size;
    }
  }
  throw new Error('Nieprawidłowy rozmiar lub format miniatury OCR.');
}

export async function recognizeFrame(image, { language = 'pol', signal } = {}) {
  if (signal?.aborted) throw new DOMException('Anulowano OCR.', 'AbortError');
  if (busy) throw new Error('Trwa już odczyt innej klatki.');
  if (language !== 'pol' && language !== 'eng') throw new Error('Nieobsługiwany język OCR.');
  if (typeof Worker === 'undefined' || typeof WebAssembly === 'undefined') {
    throw new Error('Ta przeglądarka nie obsługuje lokalnego OCR.');
  }

  const bytes = thumbnailBytes(image);
  let worker;
  let workerUrl;
  let timer;
  let stopped = false;
  let abort;
  busy = true;
  try {
    return await new Promise((resolve, reject) => {
      abort = () => {
        stopped = true;
        reject(new DOMException('Anulowano OCR.', 'AbortError'));
      };
      signal?.addEventListener('abort', abort, { once: true });
      timer = setTimeout(() => {
        stopped = true;
        reject(new Error('Upłynął czas lokalnego odczytu OCR.'));
      }, 60000);
      Promise.all([loadAsset('engine'), loadAsset(language)]).then(([engine, model]) => {
        if (stopped) return;
        // The blob worker inherits the page's connect-src none policy. No runtime
        // download is necessary in the worker, including for the WASM binary.
        const bootstrap = [
          engine.coreScript,
          '\nself.onmessage = async function (event) {',
          '  try {',
          '    const decode = (s) => Uint8Array.from(atob(s), c => c.charCodeAt(0));',
          '    const { image, language, wasm, weights } = event.data;',
          '    const mod = await TesseractCore({ wasmBinary: decode(wasm), print: () => {}, printErr: () => {} });',
          '    mod.FS.writeFile(language + ".traineddata", decode(weights));',
          '    mod.FS.writeFile("/input", image);',
          '    const api = new mod.TessBaseAPI();',
          '    if (api.Init(null, language, 1) !== 0 || api.SetImageFile(1, 0) !== 0) throw Error();',
          '    api.SetPageSegMode(11);',
          '    if (api.Recognize(null) !== 0) throw Error();',
          '    const text = api.GetUTF8Text().trim().slice(0, 8192);',
          '    api.End();',
          '    self.postMessage({ text });',
          '  } catch { self.postMessage({ error: true }); }',
          '};',
        ];
        workerUrl = URL.createObjectURL(new Blob([bootstrap.join('\n')], { type: 'text/javascript' }));
        worker = new Worker(workerUrl);
        worker.onerror = () => reject(new Error('Nie udało się uruchomić lokalnego silnika OCR.'));
        worker.onmessage = ({ data }) => {
          if (typeof data?.text === 'string') resolve(data.text);
          else reject(new Error('Nie udało się odczytać obrazu na tym urządzeniu.'));
        };
        worker.postMessage({ image: bytes, language, wasm: engine.wasmData, weights: model.default }, [bytes.buffer]);
      }).catch(() => reject(new Error('Nie udało się wczytać lokalnego modułu OCR.')));
    });
  } finally {
    stopped = true;
    clearTimeout(timer);
    signal?.removeEventListener('abort', abort);
    worker?.terminate();
    if (workerUrl) URL.revokeObjectURL(workerUrl);
    busy = false;
  }
}
