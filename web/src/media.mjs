/* Browser port of the bounded sampling in ios/Sources/OrionMedia/MediaEngine.swift
 * and the timestamp/cue format in src/orion_video/captions.py. */
export const MAX_VIDEO_BYTES = 512 * 1024 * 1024;
export const MAX_CAPTION_BYTES = 1024 * 1024;
export const MAX_FRAMES = 24;
const MAX_DURATION = 21600;
const MAX_PIXELS = 33177600;
const MAX_CUES = 2000;
const THUMBNAIL_SIZE = 320;

export function sampleTimes(duration, interval = 10) {
    if (!Number.isFinite(duration) || duration <= 0 || duration > MAX_DURATION) {
        throw new Error('Film musi mieć określony czas trwania, maksymalnie 6 godzin.');
    }
    if (!Number.isFinite(interval) || interval < 0.1 || interval > MAX_DURATION) {
        throw new Error('Nieprawidłowy odstęp między próbkami filmu.');
    }
    const step = Math.max(interval, duration / MAX_FRAMES);
    const count = Math.min(MAX_FRAMES, Math.ceil(duration / step));
    return Array.from({length: count}, (_, index) => index * step);
}

function captionTime(stamp) {
    const parts = stamp.replace(',', '.').split(':').map(Number);
    const seconds = parts.pop();
    const minutes = parts.pop();
    if (seconds >= 60 || minutes >= 60) return NaN;
    return (parts[0] || 0) * 3600 + minutes * 60 + seconds;
}

export function parseCaptions(text) {
    if (typeof text !== 'string' || text.length > MAX_CAPTION_BYTES ||
        new TextEncoder().encode(text).length > MAX_CAPTION_BYTES) {
        throw new Error('Plik napisów może mieć maksymalnie 1 MiB.');
    }
    const lines = text.replace(/^\uFEFF/, '').split(/\r\n|\n|\r/);
    const timing = /^((?:\d{2,4}:)?\d{2}:\d{2}[,.]\d{3})\s+-->\s+((?:\d{2,4}:)?\d{2}:\d{2}[,.]\d{3})(?:\s|$)/;
    const cues = [];
    let index = 0;
    while (index < lines.length) {
        const line = lines[index++].trim();
        if (/^(?:NOTE(?:\s|$)|STYLE$|REGION$)/.test(line)) {
            while (index < lines.length && lines[index].trim()) index++;
            continue;
        }
        const match = timing.exec(line);
        if (!match) continue;
        const start = captionTime(match[1]);
        const end = captionTime(match[2]);
        const parts = [];
        while (index < lines.length && lines[index].trim()) {
            parts.push(lines[index++].trim());
        }
        if (!(end > start) || !parts.length) continue;
        const cueText = parts.join(' ');
        if (cueText.length > 4000 || cues.length >= MAX_CUES) {
            throw new Error('Limit napisów to 2000 wpisów i 4000 znaków na wpis.');
        }
        cues.push({start, end, text: cueText});
    }
    return cues;
}

function checkActive(signal) {
    if (signal?.aborted) throw new DOMException('Przerwano analizę.', 'AbortError');
}

// Only 512 bytes may be in flight if the OS is still opening a picked file.
function readHeader(file, signal) {
    return new Promise((resolve, reject) => {
        const finish = (error, bytes) => {
            clearTimeout(timer);
            signal?.removeEventListener('abort', aborted);
            if (error) reject(error);
            else resolve(bytes);
        };
        const aborted = () => finish(new DOMException('Przerwano analizę.', 'AbortError'));
        const timer = setTimeout(() => finish(new Error('Przekroczono czas otwierania filmu.')), 15000);
        signal?.addEventListener('abort', aborted, {once: true});
        if (signal?.aborted) return aborted();
        file.slice(0, 512).arrayBuffer().then(
            (value) => finish(null, value),
            () => finish(new Error('Nie udało się odczytać lokalnego pliku.'))
        );
    });
}

async function mediaType(file, signal) {
    if (!(file instanceof Blob) || !Number.isSafeInteger(file.size) ||
        file.size < 12 || file.size > MAX_VIDEO_BYTES) {
        throw new Error('Wybierz lokalny film o rozmiarze do 512 MiB.');
    }
    const header = new Uint8Array(await readHeader(file, signal));
    const ascii = String.fromCharCode(...header);
    if (ascii.slice(4, 8) === 'ftyp') {
        return ascii.slice(8, 12) === 'qt  ' ? 'video/quicktime' : 'video/mp4';
    }
    if (header[0] === 0x1a && header[1] === 0x45 && header[2] === 0xdf &&
        header[3] === 0xa3 && ascii.includes('webm')) return 'video/webm';
    throw new Error('Wybierz plik MP4, MOV lub WebM. Listy odtwarzania i adresy URL są wyłączone.');
}

function waitForVideo(video, events, ready, start, signal, deadline) {
    return new Promise((resolve, reject) => {
        const stop = (error) => {
            clearTimeout(timer);
            for (const event of events) video.removeEventListener(event, check);
            video.removeEventListener('error', failed);
            signal?.removeEventListener('abort', aborted);
            if (error) reject(error);
            else resolve();
        };
        const check = () => { if (ready()) stop(); };
        const failed = () => stop(new Error('Przeglądarka nie zdekodowała filmu. Spróbuj pliku MP4 z kodekiem H.264.'));
        const aborted = () => stop(new DOMException('Przerwano analizę.', 'AbortError'));
        const timer = setTimeout(() => stop(new Error('Przekroczono czas dekodowania filmu.')),
            Math.max(0, Math.min(15000, deadline - performance.now())));
        for (const event of events) video.addEventListener(event, check);
        video.addEventListener('error', failed);
        signal?.addEventListener('abort', aborted, {once: true});
        try {
            checkActive(signal);
            start();
        } catch (error) {
            stop(error);
        }
    });
}

function measure(pixels, previous) {
    const levels = new Uint8Array(pixels.length / 4);
    let sum = 0;
    let delta = 0;
    for (let i = 0; i < levels.length; i++) {
        const j = 4 * i;
        levels[i] = Math.round(pixels[j] * 0.2126 + pixels[j + 1] * 0.7152 + pixels[j + 2] * 0.0722);
        sum += levels[i];
        if (previous) delta += Math.abs(levels[i] - previous[i]);
    }
    const percent = (total) => Math.round(total * 1000 / (levels.length * 255)) / 10;
    return {levels, luma: percent(sum), change: previous ? percent(delta) : null};
}

export async function analyze(file, {signal, onProgress, interval = 10} = {}) {
    checkActive(signal);
    const mime = await mediaType(file, signal);
    checkActive(signal);
    const video = document.createElement('video');
    const canvas = document.createElement('canvas');
    const context = canvas.getContext('2d', {alpha: false, willReadFrequently: true});
    if (!context) throw new Error('Przeglądarka nie udostępnia odczytu obrazu.');
    video.className = 'decoder-surface';
    video.setAttribute('aria-hidden', 'true');
    video.tabIndex = -1;
    video.muted = true;
    video.playsInline = true;
    video.preload = 'auto';
    // Ignore the filename/MIME supplied by the file picker when assigning the source.
    const url = URL.createObjectURL(file.slice(0, file.size, mime));
    const deadline = performance.now() + 120000;
    try {
        // WebKit can report loaded frames but draw black pixels for a detached video.
        document.body.prepend(video);
        await waitForVideo(video, ['loadedmetadata'], () => video.readyState >= 1, () => {
            video.src = url;
            video.load();
        }, signal, deadline);
        const {duration, videoWidth: width, videoHeight: height} = video;
        const times = sampleTimes(duration, interval);
        if (!Number.isSafeInteger(width) || !Number.isSafeInteger(height) ||
            width < 1 || height < 1 || width * height > MAX_PIXELS) {
            throw new Error('Nieprawidłowe wymiary lub brak obsługiwanego obrazu w filmie.');
        }
        const scale = Math.min(1, THUMBNAIL_SIZE / Math.max(width, height));
        canvas.width = Math.max(1, Math.round(width * scale));
        canvas.height = Math.max(1, Math.round(height * scale));
        const frames = [];
        let previous = null;
        for (const time of times) {
            checkActive(signal);
            if (performance.now() >= deadline) throw new Error('Przekroczono czas analizy filmu.');
            if (video.readyState < 2 || video.seeking || video.currentTime !== time) {
                await waitForVideo(video, ['seeked', 'loadeddata', 'canplay'],
                    () => !video.seeking && video.readyState >= 2,
                    () => { video.currentTime = time; }, signal, deadline);
            }
            checkActive(signal);
            context.drawImage(video, 0, 0, canvas.width, canvas.height);
            const {data} = context.getImageData(0, 0, canvas.width, canvas.height);
            const {levels, luma, change} = measure(data, previous);
            previous = levels;
            const image = canvas.toDataURL('image/jpeg', 0.65);
            if (!image.startsWith('data:image/jpeg;base64,')) {
                throw new Error('Przeglądarka nie wyeksportowała klatki do JPEG.');
            }
            // currentTime is a playback position, not a decoded frame presentation timestamp.
            frames.push({seconds: video.currentTime, image, luma, change});
            onProgress?.(frames.length, times.length);
        }
        checkActive(signal);
        return {name: file.name || 'Film', bytes: file.size, duration, width, height, frames};
    } finally {
        try {
            video.pause();
            video.removeAttribute('src');
            video.load();
        } finally {
            video.remove();
            URL.revokeObjectURL(url);
            canvas.width = canvas.height = 0;
        }
    }
}
