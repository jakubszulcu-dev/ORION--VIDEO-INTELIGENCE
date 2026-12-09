# ORION Video Intelligence for mobile browsers

Run from the web directory with Node.js 22.12 or newer and npm. Install with `npm install`, run `npm test`, build with `npm run build` and serve the resulting dist directory over HTTPS. The build prepares same-origin OCR assets from pinned package inputs and verifies the engine and model digests.

Choose a local MP4, MOV or WebM, optionally attach timed SRT/VTT captions, and run the analysis. Decoding depends on browser codec support. The sampler uses playback positions, caps output at 24 thumbnails, and measures luma and change between samples. Timestamp planning and input limits adapt the Swift MediaEngine and LocalReport. The subtitle reader ports the project's Python SRT/WebVTT semantics.

OCR reads a selected thumbnail in Polish or English using a local WASM worker. Images are 320 pixels or smaller on their longest edge; fine print and stylized text may be missed. First use needs connectivity to retrieve the hosted engine and language weights. No speech transcription or scene classifier is included in this browser edition.

Reports stay in tab memory until explicit local save or JSON export. A saved report includes the filename, miniatures, any captions and any OCR text. Clear it with Usuń zapis. No media upload route or paid provider is configured. Processing in a suspended mobile browser tab can be interrupted. Details and license notices are in OCR-NOTICES.md.
