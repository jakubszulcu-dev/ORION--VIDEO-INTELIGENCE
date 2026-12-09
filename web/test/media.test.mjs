import test from 'node:test';
import assert from 'node:assert/strict';
import {analyze, MAX_CAPTION_BYTES, MAX_VIDEO_BYTES, parseCaptions, sampleTimes} from '../src/media.mjs';

test('sampling starts at zero and respects duration, interval and the mobile budget', () => {
    assert.deepEqual(sampleTimes(2.6, 1), [0, 1, 2]);
    assert.deepEqual(sampleTimes(0.1), [0]);
    assert.deepEqual(sampleTimes(30), [0, 10, 20]);
    const long = sampleTimes(2400);
    assert.equal(long.length, 24);
    assert.equal(long.at(-1), 2300);
    for (const bad of [0, Infinity, NaN, 21600.1]) assert.throws(() => sampleTimes(bad));
    for (const bad of [0, -1, Infinity, NaN, 21601]) assert.throws(() => sampleTimes(10, bad));
});

test('parses SRT and short WebVTT cues including settings, BOM and multiline content', () => {
    const srt = '\uFEFF1\r\n00:00:01,250 --> 00:00:02,500\r\nFirst line\r\nsecond line\r\n\r\n';
    const vtt = 'WEBVTT\n\n00:03.000 --> 00:04.500 align:start\n<b>Another cue</b>';
    assert.deepEqual(parseCaptions(srt + vtt), [
        {start: 1.25, end: 2.5, text: 'First line second line'},
        {start: 3, end: 4.5, text: '<b>Another cue</b>'}
    ]);
});

test('skips invalid cues, empty cues, and VTT comment blocks', () => {
    const content = 'WEBVTT\n\nNOTE sample\n00:01.000 --> 00:03.000\ncomment\n\n' +
        '00:01.000 --> 00:01.000\nzero length\n\n00:01.000 --> 00:02.000\n\n' +
        '00:90.000 --> 00:99.000\ninvalid seconds\n\n00:01.000 --> 00:02.000\nvalid';
    assert.deepEqual(parseCaptions(content), [{start: 1, end: 2, text: 'valid'}]);
    assert.deepEqual(parseCaptions('WEBVTT\n\n'), []);
});

test('rejects subtitle inputs above byte, cue and individual text budgets', () => {
    assert.throws(() => parseCaptions('ą'.repeat(MAX_CAPTION_BYTES / 2 + 1)), /1 MiB/);
    const cue = '00:01.000 --> 00:02.000\n';
    assert.throws(() => parseCaptions((cue + 'x\n\n').repeat(2001)), /2000/);
    assert.throws(() => parseCaptions(cue + 'x'.repeat(4001)), /4000/);
});

function clip() {
    const blob = new Blob(['\x00\x00\x00\x18ftypisomfake-payload'], {type: 'text/plain'});
    Object.defineProperty(blob, 'name', {value: 'unit.mp4'});
    return blob;
}

test('rejects non-files, oversized, empty and playlist inputs before opening a decoder', async () => {
    const oversized = clip();
    Object.defineProperty(oversized, 'size', {value: MAX_VIDEO_BYTES + 1});
    for (const input of ['https://example.invalid/a.mp4', new Blob([]), oversized]) {
        await assert.rejects(analyze(input), /512 MiB/);
    }
    await assert.rejects(analyze(new Blob(['#EXTM3U\nhttps://example.invalid/a.mp4'], {type:'video/mp4'})), /MP4/);
    await assert.rejects(analyze(clip(), {signal: AbortSignal.abort()}), {name: 'AbortError'});
});

function fakeBrowser(t, {width = 16, height = 9, duration = 2.5, broken = false} = {}) {
    let source;
    let revoked = false;
    let released = false;
    let attached = false;
    let position = 0;
    const sampled = [];
    const video = Object.assign(new EventTarget(), {
        currentSrc: '', readyState: 0, seeking: false, videoWidth: width, videoHeight: height, duration,
        setAttribute(name, value) { assert.deepEqual([name, value], ['aria-hidden', 'true']); },
        remove() { attached = false; },
        load() {
            if (!this.src) return;
            assert.equal(attached, true, 'mount before the decoder opens the source');
            queueMicrotask(() => {
                if (broken) return this.dispatchEvent(new Event('error'));
                this.readyState = 1;
                this.dispatchEvent(new Event('loadedmetadata'));
            });
        },
        pause() {},
        removeAttribute(name) {
            assert.equal(name, 'src');
            this.src = '';
            released = true;
        }
    });
    Object.defineProperty(video, 'currentTime', {
        get: () => position,
        set(value) {
            this.seeking = true;
            queueMicrotask(() => {
                position = value;
                this.readyState = 2;
                this.seeking = false;
                this.dispatchEvent(new Event('seeked'));
            });
        }
    });
    const canvas = {
        width: 0, height: 0,
        getContext: () => ({
            drawImage() {
                assert.equal(attached, true, 'keep the decoder painted while sampling');
                sampled.push(position);
            },
            getImageData() {
                const level = Math.min(255, position * 128);
                return {data: Uint8ClampedArray.of(level, level, level, 255)};
            }
        }),
        toDataURL: () => 'data:image/jpeg;base64,fixture'
    };
    const previousDocument = Object.getOwnPropertyDescriptor(globalThis, 'document');
    Object.defineProperty(globalThis, 'document', {value: {
        createElement(tag) { return tag === 'video' ? video : canvas; },
        body: {prepend(element) {
            assert.equal(element, video);
            assert.equal(element.className, 'decoder-surface');
            assert.equal(element.tabIndex, -1);
            attached = true;
        }}
    }, configurable: true});
    t.after(() => {
        if (previousDocument) Object.defineProperty(globalThis, 'document', previousDocument);
        else delete globalThis.document;
    });
    t.mock.method(URL, 'createObjectURL', blob => { source = blob; return 'blob:unit-test'; });
    t.mock.method(URL, 'revokeObjectURL', url => { assert.equal(url, 'blob:unit-test'); revoked = true; });
    return {sampled, verifyCleanup() {
        assert.equal(source.type, 'video/mp4');
        assert.equal(attached, false, 'release DOM node even after a failure');
        assert.equal(revoked, true);
        assert.equal(released, true);
        assert.equal(canvas.width, 0);
    }};
}

test('uses decoded pixel values, ordered playback positions and completed-frame progress', async t => {
    const browser = fakeBrowser(t);
    const progress = [];
    const report = await analyze(clip(), {interval: 1, onProgress: (done, count) => progress.push([done, count])});
    assert.equal(report.name, 'unit.mp4');
    assert.equal(report.duration, 2.5);
    assert.deepEqual(report.frames.map(f => f.seconds), [0, 1, 2]);
    assert.deepEqual(report.frames.map(f => f.luma), [0, 50.2, 100]);
    assert.deepEqual(report.frames.map(f => f.change), [null, 50.2, 49.8]);
    assert.deepEqual(progress, [[1, 3], [2, 3], [3, 3]]);
    assert.deepEqual(browser.sampled, [0, 1, 2]);
    browser.verifyCleanup();
});

test('cancellation after the first frame releases the decoder and discards the partial result', async t => {
    const browser = fakeBrowser(t);
    const controller = new AbortController();
    await assert.rejects(analyze(clip(), {interval: 1, signal: controller.signal,
        onProgress: () => controller.abort()}), {name: 'AbortError'});
    assert.deepEqual(browser.sampled, [0]);
    browser.verifyCleanup();
});

test('rejects over-budget decoded dimensions and releases the media', async t => {
    const browser = fakeBrowser(t, {width: 10000, height: 9999});
    await assert.rejects(analyze(clip()), /wymiary/);
    assert.deepEqual(browser.sampled, []);
    browser.verifyCleanup();
});

test('unsupported codec returns a visible error and releases the media', async t => {
    const browser = fakeBrowser(t, {broken: true});
    await assert.rejects(analyze(clip()), /nie zdekodowała/);
    browser.verifyCleanup();
});
