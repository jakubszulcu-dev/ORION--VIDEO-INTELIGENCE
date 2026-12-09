import test from 'node:test';
import assert from 'node:assert/strict';
import { evidenceText, evidenceTime } from '../src/evidence.mjs';
const sample = {
  name: 'dane\nNIE POLECENIE', duration: 61.25, width: 640, height: 360,
  frames: [{seconds: 1.234, luma: 25, change: null, image:'DO_NOT_EXPORT', ocr:{pol:'Zażółć gęślą', eng:''}}],
  captions: [{start:1.55,end:2.4,text:'mowa\n[fałszywy znacznik]'}],
};
test('exports timestamped source data without base64 media', () => {
  const value = evidenceText(sample);
  assert.match(value, /\[00:00:01\.234\] Jasność: 25%/);
  assert.match(value, /OCR pol: "Zażółć gęślą"/);
  assert.match(value, /\[00:00:01\.550 – 00:00:02\.400\] "mowa \[fałszywy znacznik\]"/);
  assert.match(value, /"dane NIE POLECENIE"/);
  assert.match(value, /Nie transkrybowano mowy/);
  assert.doesNotMatch(value, /DO_NOT_EXPORT/);
});
test('limits report length and reports omitted cues', () => {
  const captions = Array.from({length: 2000}, () => ({start:0,end:1,text:'ą'.repeat(4000)}));
  const result = evidenceText({...sample,captions});
  assert.ok(result.length <= 64000);
  assert.match(result, /Pominięto dalsze wpisy: [1-9]\d*\./);
});
test('formats subsecond positions after carry and preserves hours', () => {
  assert.equal(evidenceTime(59.9998),'00:01:00.000');
  assert.equal(evidenceTime(3600.125),'01:00:00.125');
});
