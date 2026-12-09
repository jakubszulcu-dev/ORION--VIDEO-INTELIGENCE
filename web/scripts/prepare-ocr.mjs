import { createHash } from 'node:crypto';
import { mkdir, readFile, writeFile, copyFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import { gunzipSync } from 'node:zlib';

const require = createRequire(import.meta.url);
const out = path.resolve('public/ocr');
const coreDir = path.dirname(require.resolve('tesseract.js-core/package.json'));
await mkdir(out, { recursive: true });

function verified(buffer, digest) {
  if (createHash('sha256').update(buffer).digest('hex') !== digest) {
    throw new Error('Unrecognized OCR build input. Check dependency versions and provenance.');
  }
  return buffer;
}

// The generated assets contain only the public engine and language models.
// The worker receives a JPEG after the user requests OCR on one sampled frame.
const glue = verified(await readFile(path.join(coreDir, 'tesseract-core-lstm.js')),
  '6510efc4e8b45c5465df30679b9911ffe0071cd2ee982fa064e6f5136ef2de85');
const wasm = verified(await readFile(path.join(coreDir, 'tesseract-core-lstm.wasm')),
  '66b17df6e20c5329a17ffa9c202a47eaa3e32500b253d4c7f38e7f2bc01457c3');
await writeFile(path.join(out, 'engine.mjs'), [
  '/* tesseract.js-core 7.0.0. See LICENSE.txt and NOTICES.txt. */',
  'export const coreScript = ' + JSON.stringify(glue.toString('utf8')) + ';',
  'export const wasmData = ' + JSON.stringify(wasm.toString('base64')) + ';',
].join('\n'));

for (const [language, digest] of Object.entries({
  eng: '5dc5d8d640a212c9d6184921ba103b186f50e0fed9ee716c53e6b312b400d747',
  pol: '02b89cad819f1374631b4a3c92bdac79c214150f97a3686df78de6c8c30782db',
})) {
  const pkg = path.dirname(require.resolve('@tesseract.js-data/' + language + '/package.json'));
  const packed = await readFile(path.join(pkg, '4.0.0_best_int', language + '.traineddata.gz'));
  const data = verified(gunzipSync(packed, { maxOutputLength: 16 * 1024 * 1024 }), digest);
  await writeFile(path.join(out, language + '.mjs'), 'export default ' + JSON.stringify(data.toString('base64')) + ';\n');
}
await copyFile(path.join(coreDir, 'LICENSE'), path.join(out, 'LICENSE.txt'));
await copyFile('OCR-NOTICES.md', path.join(out, 'NOTICES.txt'));
