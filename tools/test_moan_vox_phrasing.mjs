// No browser or recorded voice is needed for these waveform and score contracts.
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";

const studio = new URL("../docs/pms-studio/moan-vox/", import.meta.url);
globalThis.fetch = async (url) => new Response(readFileSync(new URL(url, studio)));
const { perform, fitConsonant } = await import(new URL("phrasing.js", studio));
const { compose } = await import(new URL("lyrics.js", studio));
const length = 140 * 48;
const carrier = Float32Array.from({ length }, (_, i) => Math.sin(2 * Math.PI * 8300 * i / 48000));
const fit = fitConsonant(carrier, "s", 95 * 48);
assert.equal(fit.length, 4560);
assert.deepEqual(fit.slice(0, 480), carrier.slice(0, 480));
assert.deepEqual(fit.slice(-480), carrier.slice(-480));
let crossings = 0;
for (let i = 1; i < fit.length; i++) if (fit[i - 1] < 0 && fit[i] >= 0) crossings++;
const frequency = crossings * 48000 / fit.length;
assert(Math.abs(frequency - 8300) < 20);
const stop = new Float32Array(75 * 48);
stop[2600] = 1;
stop[2601] = -0.75;
const burst = fitConsonant(stop, "k", 50 * 48);
assert.equal(burst.filter(x => x !== 0).length, 2);
assert.equal(burst[burst.indexOf(1) + 1], -0.75);
assert.throws(() => fitConsonant(stop, "t", stop.length + 1), RangeError);

const words = text => compose(text.split(" ").map(word => ({word}))).flatMap(w => w.parts);
const render = frames => {
  const n = (160 + frames.reduce((s, f) => s + f.duration, 0)) * 48;
  return new Float32Array(n).fill(frames[0].start === undefined ? 0 : .2);
};
const phrase = words("soft sparks drift past bright stars while street lights shine on silver streams");
assert(phrase.length > 12);
const batches = [];
const result = await perform(phrase, rows => {
  assert(rows.length <= 12);
  if (rows[0].start !== undefined) batches.push(rows);
  return render(rows);
}, () => true);
assert.equal(batches[0].at(-2), batches[1][0]);
assert.equal(batches[0].at(-1), batches[1][1]);
assert.equal(result.length, (phrase.at(-1).start + phrase.at(-1).duration) * 48);
assert(result.every(Number.isFinite));
assert.equal(result.at(-1), 0);
let shared = 0;
for (const u of phrase) {
  for (let j = 1; j < u.extra.length; j++) {
    const p = u.extra[j - 1], q = u.extra[j];
    if (q.start === p.start + p.duration) {
      shared++;
      assert.equal(result[48 * q.start], 0, "underlying vowel leaked into the cluster");
    }
  }
}
assert(shared > 8);
let active = true;
assert.equal(await perform(phrase, rows => {
  active = false;
  return render(rows);
}, () => active), null);

for (const input of ["straight", "street lights", "glowing ice", "strange voices", "we live", "me ".repeat(31).trim()]) {
  const units = words(input);
  const y = await perform(units, render, () => true);
  assert.equal(y.length, 48 * (units.at(-1).start + units.at(-1).duration));
  assert(y.every(Number.isFinite));
}
console.log("PASS", { frequency, shared, frames: result.length, cases: 6 });
