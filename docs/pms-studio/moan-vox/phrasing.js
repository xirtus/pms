// The Rust renderer handles onset + vowel. Use the same singer for missing
// transitions and endings, with one continuous mix per consonant cluster.
import { pre } from "./lyrics.js";

const sample = (ms) => Math.round(48 * ms);
const clamp = (x, a, b) => Math.max(a, Math.min(x, b));
const smooth = (t) => t * t * (3 - 2 * t);
const stops = new Set(["k", "p", "t", "b", "d", "g"]);
const hiss = new Set(["s", "sh", "f"]);

function compare(a, start, b, offset, n) {
  let aa = 0, bb = 0, ab = 0;
  for (let i = 0; i < n; i += 2) {
    const x = a[start + i], y = b[offset + i];
    aa += x * x;
    bb += y * y;
    ab += x * y;
  }
  const correlation = ab / Math.sqrt((aa + 1e-12) * (bb + 1e-12));
  const levelCost = Math.abs(Math.log((aa + 1e-9) / (bb + 1e-9)));
  return { correlation, score: correlation - 0.12 * levelCost };
}

function mix(x, y, t, coherence) {
  const a = smooth(t);
  const norm = Math.sqrt(1 - 2 * a * (1 - a) * (1 - clamp(coherence, 0, 1)));
  return (x + (y - x) * a) / norm;
}

// A slot always reads native-rate samples. For a stop, put the burst in
// the slot and retain its neighbours. For a long fricative, shorten the
// middle of the turbulence and leave the attack and release untouched.
export function fitConsonant(clip, c, size) {
  const n = clip.length;
  if (size < 1 || size > n) throw RangeError("Consonant exceeds carrier");
  if (size === n) return clip;
  const remove = n - size;
  if (stops.has(c)) {
    let peak = 0, at = Math.floor(n * 0.65);
    const step = sample(2);
    for (let i = 1; i + step <= n; i += step) {
      let power = 0;
      for (let j = i; j < i + step; j++)
        power += (clip[j] - clip[j - 1]) ** 2;
      if (power > peak) {
        peak = power;
        at = i + step / 2;
      }
    }
    const start = clamp(Math.round(at - size * 0.64), 0, remove);
    return clip.subarray(start, start + size);
  }
  if (!hiss.has(c) || remove < sample(4)) {
    const start = Math.floor(remove / 2);
    return clip.subarray(start, start + size);
  }
  const width = Math.min(sample(8), Math.floor(size / 4));
  const margin = Math.floor((size - width) * 0.3);
  let best = -Infinity, at = margin, coherence = 0;
  for (let i = margin; i <= size - width - margin; i += 24) {
    const { score, correlation } = compare(clip, i, clip, i + remove, width);
    if (score > best) {
      best = score;
      at = i;
      coherence = correlation;
    }
  }
  const out = clip.slice(0, size);
  for (let j = 0; j < width; j++) {
    const i = j + at;
    out[i] = mix(clip[i], clip[i + remove], j / width, coherence);
  }
  out.set(clip.subarray(at + width + remove), at + width);
  return out;
}

// Preserve a shared sung context at both sides of a 12-note window.
// Select a seam in the common vowel, always on the same score clock.
function append(audio, pcm, start, shared) {
  if (!shared) {
    audio.set(pcm);
    return;
  }
  const width = sample(20);
  const lo = sample(shared.start + 48);
  const hi = sample(Math.max(shared.start + 48, shared.vowelEnd - 50));
  let best = -Infinity, at = lo, coherence = 0;
  for (let i = lo; i <= hi; i += 48) {
    const { score, correlation } = compare(audio, i, pcm, i - start, width);
    if (score > best) {
      at = i;
      best = score;
      coherence = correlation;
    }
  }
  for (let j = 0; j < width; j++) {
    const i = at + j;
    audio[i] = mix(audio[i], pcm[i - start], j / width, coherence);
  }
  audio.set(pcm.subarray(at + width - start), at + width);
}

function replace(audio, start, end, read, fadeIn, fadeOut) {
  for (let i = start; i < end; i++) {
    const weight = smooth(Math.min(1, (i - start) / fadeIn, (end - i) / fadeOut));
    audio[i] += (read(i - start, i) - audio[i]) * weight;
  }
}

function glide(audio, unit, clip) {
  const n = sample(Math.min(170, (unit.vowelEnd - unit.start) * 0.48));
  const end = sample(unit.vowelEnd), start = end - n;
  const center = Math.round(n * 0.3), width = sample(16);
  const period = Math.ceil(48000 / (440 * 2 ** ((unit.note - 69) / 12)));
  let lag = 0, best = -Infinity;
  for (let j = 0; j <= Math.min(period, clip.length - n); j += 2) {
    const { score } = compare(audio, start + center, clip, center + j, width);
    if (score > best) { best = score; lag = j; }
  }
  replace(audio, start, end, j => clip[j + lag], n * 0.6, sample(16));
}

function cluster(audio, group, get, final) {
  const start = sample(group[0].start);
  const last = group.at(-1);
  const end = sample(last.start + last.duration);
  const layer = new Float32Array(end - start);
  const overlap = sample(5);
  group.forEach((e, i) => {
    const left = sample(e.start) - start - (i ? overlap : 0);
    const right = sample(e.start + e.duration) - start +
      (i + 1 < group.length ? overlap : 0);
    const size = right - left;
    const { pcm, center } = get(e.c);
    const n = Math.max(size, sample(pre(e.c)));
    const first = center - Math.round((n + sample(pre(e.c))) / 2);
    const clip = fitConsonant(pcm.subarray(first, first + n), e.c, size);
    const nasal = e.c === "m" || e.c === "n";
    const rms = Math.sqrt(clip.reduce((s, x) => s + x * x, 0) / clip.length);
    const target = nasal ? 0.048 : stops.has(e.c) ? 0.037 : hiss.has(e.c) ? 0.042 : 0.057;
    const level = Math.min(1.65, target / Math.max(0.001, rms));
    let low = 0;
    for (let j = 0; j < size; j++) {
      const x = clip[j];
      low += 0.105 * (x - low);
      const value = level * (nasal ? 0.85 * low + 0.15 * x : x);
      const k = left + j;
      layer[k] = i && j < 2 * overlap
        ? mix(layer[k], value, j / (2 * overlap), 0)
        : value;
    }
  });
  const fade = sample(hiss.has(group[0].c) || stops.has(group[0].c) ? 9 : 18);
  replace(audio, start, end, j => layer[j], fade, final ? 1 : sample(11));
  if (final) {
    for (let j = 1; j < sample(16); j++) audio[end - j] *= smooth(j / sample(16));
    audio.fill(0, end);
  }
}

export async function perform(units, render, active) {
  const length = sample(units.at(-1).start + units.at(-1).duration);
  const audio = new Float32Array(length);
  const clips = new Map();
  function need(c, v, note) {
    const key = [c, v, note].join(":");
    if (!clips.has(key)) clips.set(key, { c, v, note, duration: 380 });
    return clips.get(key);
  }
  for (const u of units) {
    if (u.glide) need("hh", u.glide, u.note);
    for (const e of u.extra) need(e.c, u.v, u.note);
  }
  // For long lines give the next batch a complete preceding vowel. The
  // previous batch also receives the first upcoming onset as look-ahead.
  for (let offset = 0; offset < units.length;) {
    if (!active()) return null;
    const a = Math.max(0, offset - 1);
    const batch = units.slice(a, a + 12);
    const pcm = await render(batch);
    if (!active()) return null;
    append(audio, pcm, sample(batch[0].start - 160), offset ? batch[0] : null);
    if (a + batch.length === units.length) break;
    offset = a + batch.length - 1;
  }
  const carriers = [...clips.values()];
  for (let i = 0; i < carriers.length; i += 12) {
    if (!active()) return null;
    const batch = carriers.slice(i, i + 12);
    const pcm = await render(batch);
    if (!active()) return null;
    batch.forEach((clip, j) => {
      clip.center = sample(160 + j * 380);
      clip.pcm = pcm;
    });
  }
  for (const [index, u] of units.entries()) {
    if (u.bare) {
      replace(audio, sample(u.start - pre("hh")), sample(u.start + 42),
        (_, i) => audio[i] * 0.035, sample(18), sample(28));
    }
    if (u.glide) {
      const { pcm, center } = need("hh", u.glide, u.note);
      glide(audio, u, pcm.subarray(center + sample(35), center + sample(220)));
    }
    for (let i = 0; i < u.extra.length;) {
      let end = i + 1;
      while (end < u.extra.length &&
          sample(u.extra[end - 1].start + u.extra[end - 1].duration) === sample(u.extra[end].start))
        end++;
      const final = index === units.length - 1 && u.tail.length > 0 && end === u.extra.length;
      cluster(audio, u.extra.slice(i, end), c => need(c, u.v, u.note), final);
      i = end;
    }
  }
  for (let j = 0; j < audio.length; j++) audio[j] = clamp(audio[j], -0.99, 0.99);
  return audio;
}
