import anyAscii from "./vendor/any-ascii/any-ascii.js";
// The local CMUdict data (see vendor/CMU-LICENSE) contains the first
// pronunciation for each headword, including lexical stress.
async function loadLexicon() {
  const response = await fetch("vendor/cmudict.gz");
  if (!response.ok) throw Error("Missing pronunciation dictionary");
  const data = await new Response(
    response.body.pipeThrough(new DecompressionStream("gzip")),
  ).text();
  const lexicon = new Map();
  for (const line of data.split("\n")) {
    const i = line.indexOf(" ");
    lexicon.set(line.slice(0, i), line.slice(i + 1));
  }
  return lexicon;
}
const lexicon = await loadLexicon().catch((err) => {
  console.warn(err);
  return new Map();
});
const vowels = {
  aa: "aa",
  ae: "ae",
  ah: "ah",
  ao: "ow",
  aw: "aa",
  ay: "aa",
  eh: "eh",
  er: "er",
  ey: "ey",
  ih: "ih",
  iy: "iy",
  ow: "ow",
  oy: "ow",
  uh: "uw",
  uw: "uw",
};
const glide = { aw: "uw", ay: "iy", oy: "iy" };
const cons = { ch: "t sh", jh: "d sh", ng: "n", th: "dh", z: "s", zh: "sh" };
const spelling = {
  tion: "sh ah0 n",
  ing: "ih0 ng",
  ee: "iy1",
  ea: "iy1",
  ie: "iy1",
  oo: "uw1",
  ou: "aw1",
  ow: "ow1",
  oi: "oy1",
  oy: "oy1",
  ai: "ey1",
  ay: "ey1",
  er: "er0",
  ar: "aa1 r",
  or: "ao1 r",
  ch: "ch",
  sh: "sh",
  ph: "f",
  th: "th",
  ng: "ng",
  qu: "k w",
  ck: "k",
  a: "ae1",
  e: "eh1",
  i: "ih1",
  o: "ow1",
  u: "ah1",
  y: "iy0",
  c: "k",
  h: "hh",
  j: "jh",
  q: "k",
  x: "k s",
};
const digits = "zero one two three four five six seven eight nine".split(" ");
function phones(input) {
  const word = anyAscii(input)
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replaceAll("’", "'");
  if (!word) return ["ah1"];
  if (lexicon.has(word)) return lexicon.get(word).split(" ");
  if (/\d/.test(word))
    return word.match(/\d|[^\d]+/g).flatMap((p) => phones(digits[p] || p));
  const sounds = [];
  let rest = word.replace(/[^a-z]/g, "");
  while (rest) {
    const key =
      [4, 3, 2, 1]
        .map((n) => rest.slice(0, n))
        .find((k) => Object.hasOwn(spelling, k)) || rest[0];
    sounds.push(...(spelling[key] || key).split(" "));
    rest = rest.slice(key.length);
  }
  if (!sounds.some((p) => /\d/.test(p))) sounds.push("ah1");
  return sounds;
}
function syllables(word) {
  const result = [];
  let cluster = [];
  for (const p of phones(word)) {
    const vowel = p.slice(0, -1);
    if (!vowels[vowel]) {
      cluster.push(...(cons[p] || p).split(" "));
      continue;
    }
    // Keep common English onset clusters together. Other intervening
    // consonants close the previous syllable.
    if (result.length && cluster.length > 1) {
      const pair = cluster.slice(-2).join("");
      const keep = /^(?:[bdfgkptv][rl]|s[ktmpnlw]|[td]sh|[kgt]w)$/.test(pair)
        ? 2
        : 1;
      result.at(-1).tail.push(...cluster.splice(0, cluster.length - keep));
    }
    const c = cluster.pop();
    result.push({
      c: c || "hh",
      bare: !c,
      prefix: cluster,
      v: vowels[vowel],
      glide: glide[vowel],
      tail: [],
      stress: p.endsWith("1"),
    });
    cluster = [];
  }
  if (!result.length)
    return [{ c: "hh", v: "ah", bare: true, prefix: [], tail: cluster }];
  result.at(-1).tail.push(...cluster);
  return result;
}
export const lead = {
  s: 28,
  sh: 28,
  f: 19,
  b: 11,
  d: 11,
  g: 11,
  m: 17,
  n: 17,
  w: 15,
  y: 15,
  p: 15,
  k: 15,
  dh: 14,
};
export const pre = (c) => 5 * (lead[c] ?? 16);
const span = (c) =>
  ["s", "sh", "f", "v"].includes(c)
    ? 95
    : ["p", "t", "k", "b", "d", "g"].includes(c)
      ? 50
      : 70;
export function compose(words) {
  const tune = [60, 62, 64, 62, 65, 64, 62, 60, 62, 64, 67, 65, 64, 62, 60, 60];
  const units = words.flatMap((item, wordIndex) =>
    syllables(item.word).map((s) => ({ ...s, wordIndex })),
  );
  let cursor = 160;
  for (const [i, u] of units.entries()) {
    const next = units[i + 1];
    u.note = tune[i % tune.length];
    if (!next) u.note = 60;
    u.start = cursor;
    u.attack = u.bare ? 10 : pre(u.c);
    const extra = [...u.tail, ...(next?.prefix || [])];
    const base = !next ? 620 : u.stress ? 415 : 300;
    const length = extra.reduce((a, c) => a + span(c), 0);
    u.duration = base + length + (u.glide ? 100 : 0);
    const end =
      cursor + u.duration - (next ? (next.bare ? 10 : pre(next.c)) : 12);
    let t = end - length;
    u.vowelEnd = t;
    u.extra = extra.map((c) => {
      const entry = { c, start: t, duration: span(c) };
      t += entry.duration;
      return entry;
    });
    if (!i && u.prefix.length) {
      const width = Math.max(0, 160 - u.attack);
      const count = Math.min(u.prefix.length, Math.floor(width / 32));
      for (let j = count; j > 0; j--)
        u.extra.unshift({
          c: u.prefix[j - 1],
          start: ((j - 1) * width) / count,
          duration: width / count,
        });
    }
    cursor += u.duration;
  }
  // Mark full words for keyboard, lyric tokens, and click-to-audition.
  return words.map((w, i) => {
    const parts = units.filter((u) => u.wordIndex === i);
    return {
      ...w,
      parts,
      note: parts[0].note,
      duration: parts.reduce((n, u) => n + u.duration, 0),
    };
  });
}
export function landmarks(units) {
  const points = [];
  for (const u of units) {
    if (!u.bare) points.push([u.start - u.attack, u.c]);
    points.push([u.start, u.v]);
    if (u.glide)
      points.push([u.start + (u.vowelEnd - u.start) * 0.65, u.glide]);
    for (const e of u.extra) points.push([e.start, e.c]);
  }
  return points.sort((a, b) => a[0] - b[0]);
}
