import { compose, landmarks, lead } from "./lyrics.js";
import { perform } from "./phrasing.js?clusters=2";
// Use the same worker, score and local banks as the Connected studio.
const root = new URL(
  location.pathname.includes("/moan-vox/") ? "../connected/" : "./airflow/",
  location.href,
);
export const catalog = await fetch(new URL("scores.json", root))
  .then((r) => r.json())
  .catch(() => null);
export const names = catalog?.names ?? [
  "Avela",
  "Corven",
  "Rasko",
  "Mireli",
  "Veyra",
  "Tavren",
  "Ordan",
  "Liora",
  "Kaelia",
  "Jianor",
  "Noxen",
  "Sylva",
  "Sable",
  "Dorian",
  "Bramor",
  "Kiyra",
  "Maren",
  "Caelis",
  "Orelia",
  "Kragor",
  "Soraia",
  "Talia",
  "Elowen",
  "Solen",
  "Aurelia",
];
export const physicalVoices = [
  0, 2, 9, 5, 1, 3, 4, 6, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
  25, 26, 27, 28,
];
export function preset(words) {
  if (!catalog || !words.length) return null;
  const text = words.join(" ").toLowerCase();
  return Object.entries(catalog.phrases).find(([, p]) => p.text === text);
}
export function scoreNotes(notes) {
  if (!catalog || !notes.length) return null;
  const match = preset(notes.map((n) => n.word));
  if (!match) return compose(notes);
  return match[1].score.split("\n").map((row, i) => {
    const [c, v, k, d] = row.split(" ");
    return { ...notes[i], c, v, note: +k, duration: Math.round(d * 1000) };
  });
}
let worker,
  sequence = 0,
  busy = Promise.resolve();
export function render(
  notes,
  singer,
  tension,
  vibrato,
  active = () => true,
  mode = 12,
) {
  if (mode === 11 && !preset(notes.map((n) => n.word)))
    throw Error("Follow take needs a preset phrase");
  const run = (batch) => renderBatch(batch, singer, tension, vibrato, mode);
  return notes[0].parts
    ? perform(
        notes.flatMap((n) => n.parts),
        run,
        active,
      )
    : run(notes);
}
function renderBatch(notes, singer, tension, vibrato, mode) {
  worker ??= new Worker(new URL("worker.js?contour=25", root));
  // Serialize requests because the worker reuses one WASM heap and bank.
  const params = {
    voice: catalog.voices[singer],
    mode,
    tension,
    vibrato,
    score: notes
      .map((n) => [n.c, n.v, n.note, n.duration / 1000].join(" "))
      .join("\n"),
  };
  if (mode === 11)
    params.phrase = preset(notes.map((n) => n.word))[0];
  const job = busy.then(
    () =>
      new Promise((resolve, reject) => {
        worker.onerror = (e) => reject(Error(e.message));
        worker.onmessage = ({ data }) =>
          data.error ? reject(Error(data.error)) : resolve(data.y);
        worker.postMessage({ ...params, id: ++sequence });
      }),
  );
  busy = job.catch(() => {});
  return job;
}

// Same 5 ms frames, 32-frame lead and consonant look-ahead as airflow-connected.
const timelines = new WeakMap();
function customFrame(notes, ms, poses) {
  if (!timelines.has(notes)) {
    const units = notes.flatMap((n) => n.parts);
    timelines.set(notes, { units, points: landmarks(units) });
  }
  const { units, points } = timelines.get(notes);
  const unit = units.findLast((u) => u.start - u.attack <= ms) || units[0];
  const i = Math.max(
    0,
    points.findLastIndex(([time]) => time <= ms + 22),
  );
  const [time, p] = points[i];
  const prior = poses[points[Math.max(0, i - 1)][1]];
  const target = poses[p];
  const t = Math.min(1, Math.max(0, (ms - time + 22) / 45));
  return [
    unit.wordIndex,
    t === 1 ? target : prior.map((x, j) => x + (target[j] - x) * t),
  ];
}
export function scoreFrame(notes, ms, poses) {
  if (notes[0].parts) return customFrame(notes, ms, poses);
  let cursor = 160;
  for (let i = 0; i < notes.length; i++) {
    const n = notes[i],
      begin = cursor - 5 * (lead[n.c] ?? 16);

    if (ms < cursor + 42) {
      const prev = poses[notes[i - 1]?.v] || poses[n.c];
      const t = Math.min(1, Math.max(0, (ms - begin + 25) / 43));
      const u = Math.min(1, Math.max(0, (ms - cursor + 24) / 66));
      return [
        i,
        prev.map(
          (x, j) => (x + (poses[n.c][j] - x) * t) * (1 - u) + poses[n.v][j] * u,
        ),
      ];
    }
    cursor += n.duration;
    const next = notes[i + 1];
    if (!next || ms < cursor - 5 * (lead[next.c] ?? 16) - 25)
      return [i, poses[n.v]];
  }
  return [0, null];
}
