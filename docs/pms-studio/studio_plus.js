/* Studio Plus: photoreal stage, glass performance strips and a modulation engine for PMS Studio.
 * Loads after the page's own script and replaces a handful of its functions; nothing else in the page changes.
 * Every control here ends in the real Rust engine (14-bit NRPN, CC 11, pitch bend or note velocity). */
(() => {
"use strict";
const { manifest: ART, defaults: DEF } = window.STUDIO_PLUS;
// look and wording for families the page itself has no entry for; anything newer falls back to the strings theme
for (const [id, m] of Object.entries({
  freereeds: { label: "Free Reeds", sub: "Free-Reed Physics", exciterTab: "Reed & Bellows", accent: "#f43f5e", accent2: "#fda4af" },
  organs: { label: "Organs", sub: "Tonewheel & Pipe", exciterTab: "Wheels & Wind", accent: "#e08a3c", accent2: "#fcd39a" },
  mallets: { label: "Mallets & Hand Drums", sub: "Modal Bars & Skins", exciterTab: "Mallet & Bar", accent: "#14b8a6", accent2: "#99f6e4" },
  didgeridoo: { label: "Didgeridoo", sub: "Lip, Mouth & Bore Physics", exciterTab: "Lips & Mouth", accent: "#e2702b", accent2: "#fdba74" } })) FAMILY_META[id] = { ...FAMILY_META.strings, artics: ["Open"], ...m, ...(FAMILY_META[id] || {}) };
const metaOf = f => FAMILY_META[f] || FAMILY_META.strings, FAMS = [...new Set(["strings", "brass", "flutes", "reeds", "freereeds", "organs", "pianos", "mallets", "drums", "basses", "plucked", ...SCHEMA.map(x => x.family)])].filter(f => SCHEMA.some(x => x.family === f));
const $ = id => document.getElementById(id);
const el = (tag, cls, html) => { const e = document.createElement(tag); if (cls) e.className = cls; if (html !== undefined) e.innerHTML = html; return e; };
const NS = "http://www.w3.org/2000/svg";
const sv = (tag, at, parent) => { const e = document.createElementNS(NS, tag); for (const k in at) e.setAttribute(k, at[k]); if (parent) parent.appendChild(e); return e; };
const lerp = (a, b, t) => a + (b - a) * t;
const RM = matchMedia("(prefers-reduced-motion: reduce)");

// ───────────────────────── what each control is called and how its value reads
const spec = id => state.inst.pro.find(p => p.id === id);
const has = id => !!spec(id);
const first = (...ids) => ids.find(has);
const NICE = { vibrato_depth: "Vibrato", vibrato_rate: "Vib Rate", bow_pressure: "Bow Weight", bow_position: "Bow Point", bow_noise: "Bow Noise", portamento_time: "Glide", portamento: "Glide",
  sympathetic_resonance: "Sympathetic", hammer_hardness_mezzo: "Hammer", hammer_hardness_piano: "Hammer pp", hammer_hardness_forte: "Hammer ff", damping_duration: "Damping", lid_position: "Lid",
  overhead_level: "Overheads", room_level: "Room Mic", close_level: "Close Mic", body_resonance: "Body", finger_hardness: "Fingertip", pluck_hardness: "Attack", breath_noise: "Breath",
  formant_shift: "Formant", air_support: "Air", lip_tension: "Lip", room: "Room", hihat_open: "Hi-hat Pedal", string_age: "String Age", spectrum_profile: "Spectrum", mic_spread: "Mic Width" };
const nice = id => id === "pitch" ? "Pitch Bend" : id === "velocity" ? "Velocity" : id === "cc11" ? "Expression" : NICE[id] || id.split("_").map(w => w[0].toUpperCase() + w.slice(1)).join(" ");
const longName = id => ({ pitch: "Pitch bend (±2 semitones)", velocity: "Note velocity", cc11: "Expression: bow speed (CC 11)" })[id] || (spec(id) ? spec(id).name : id);
const steps = id => {
  const f = state.inst.family;
  if (id === "mute" && f === "brass") return ["Open", "Straight", "Cup", "Harmon", "Harmon+", "Bucket", "Plunger", "Practice", "Solotone"];
  if (id === "articulation") return f === "strings" ? ["Arco", "Pizz", "Col legno"] : ["Finger", "Pick", "Slap", "Pop", "Palm mute", "Harmonic", "Ghost"];
  if (id === "breath_pattern") return ["Steady", "Pulse", "Heartbeat", "Gallop", "Traditional", "Huff", "Bounce", "Wa-wa", "Vowels", "Talking", "Diddly", "Throat song", "Growl", "Dingo", "Kookaburra", "Toot bounce", "Scoop", "Fast run", "Warble", "Yips", "Squeal", "Whistle"];
  if (id === "register") return ["Low", "Middle", "Musette", "Full"];
  if (id === "harmonics" && f === "strings") return ["Off", "Octave", "Twelfth", "2 octaves"];
  return null;
};
const bipolar = id => id === "pitch" || !!(spec(id) && (spec(id).bipolar || (DEF[state.inst.id] || {})[id] === 0.5));
function fmt(id, v) {
  if (id === "pitch") { const st = (v - .5) * 4; return (st > .004 ? "+" : "") + st.toFixed(2); }
  if (id === "velocity") return String(Math.round(v * 127));
  const s = steps(id); if (s) return s[Math.round(v * (s.length - 1))];
  if (bipolar(id)) { const b = Math.round((v - .5) * 200); return (b > 0 ? "+" : "") + b; }
  return Math.round(v * 100) + "%";
}
const defaultOf = id => id === "pitch" ? .5 : id === "velocity" ? .82 : id === "cc11" ? .75 : (DEF[state.inst.id] || {})[id] ?? (state.inst.easy.find(e => e.id === id) || {}).default ?? (spec(id) && spec(id).bipolar ? .5 : 0);

// ───────────────────────── modulation sources
const SRC = [
  { id: "lfo1", name: "LFO 1", col: "#38bdf8" }, { id: "lfo2", name: "LFO 2", col: "#a78bfa" }, { id: "env", name: "Envelope", col: "#f472b6" },
  { id: "follow", name: "Follower", col: "#34d399" }, { id: "drift", name: "Drift", col: "#facc15" }, { id: "vel", name: "Velocity", col: "#fb923c" },
  { id: "key", name: "Key", col: "#e2e8f0" }, { id: "touch", name: "Touch", col: "#f87171" } ];
const SHAPES = ["sine", "tri", "ramp", "saw", "pulse", "step", "wander"];
const RACK0 = () => ({ lfo1: { rate: .46, shape: 0, sync: 0 }, lfo2: { rate: .2, shape: 1, sync: 0 }, env: { a: .12, d: .4, s: .35 }, follow: { rise: .2, fall: .45, gain: .5 }, drift: { rate: .3, rough: .35 } });
let rack = RACK0();
const lfoHz = r => .05 * Math.pow(400, r);               // 0.05 Hz to 20 Hz
const secs = x => .004 * Math.pow(1500, x);               // 4 ms to 6 s
const src = { lfo1: 0, lfo2: 0, env: 0, follow: 0, drift: 0, vel: 0, key: 0, touch: 0 };
const ph = { lfo1: 0, lfo2: 0, d1: 0 };
const held = { lfo1: [0, 0], lfo2: [0, 0] };
let envStage = 0, envV = 0, level = 0;                     // 0 idle, 1 attack, 2 decay and sustain
const noise = [...Array(512)].map(() => Math.random() * 2 - 1);
const smoothNoise = x => { const i = Math.floor(x), f = x - i, u = f * f * (3 - 2 * f); return lerp(noise[i & 511], noise[(i + 1) & 511], u); };
function shape(k, p, h) {
  switch (SHAPES[k]) {
    case "sine": return Math.sin(p * 2 * Math.PI);
    case "tri": return 1 - 4 * Math.abs(((p + .25) % 1) - .5);
    case "ramp": return 2 * p - 1;
    case "saw": return 1 - 2 * p;
    case "pulse": return p < .5 ? 1 : -1;
    case "step": return h[1];
    default: { const u = p * p * (3 - 2 * p); return lerp(h[0], h[1], u); }
  }
}

// ───────────────────────── lanes: one per controlled parameter
let lanes = new Map(), strips = [], selected = null;
const newLane = id => ({ id, base: defaultOf(id), min: 0, max: 1, bend: 0, smooth: id === "pitch" ? .08 : .12, mode: id === "pitch" ? "spring" : "hold", mods: {}, loop: null, rec: null, loopAt: 0, out: defaultOf(id), sent: null, vel: 0, held: false, trail: new Float32Array(48).fill(defaultOf(id)), hot: 0 });
const lane = id => { if (!lanes.has(id)) lanes.set(id, newLane(id)); return lanes.get(id); };
const bendK = b => Math.pow(2, -b * 2.6);
const curve = (L, x) => L.min + (L.max - L.min) * Math.pow(clamp(x, 0, 1), bendK(L.bend));
const uncurve = (L, v) => Math.abs(L.max - L.min) < 1e-4 ? L.base : Math.pow(clamp((v - L.min) / (L.max - L.min), 0, 1), 1 / bendK(L.bend));
const modded = L => SRC.some(s => L.mods[s.id]);
const shaped = L => L.min > 0 || L.max < 1 || L.bend || modded(L) || L.loop || L.mode !== (L.id === "pitch" ? "spring" : "hold") || Math.abs(L.smooth - (L.id === "pitch" ? .08 : .12)) > .001;
const modSum = L => { let m = 0; for (const s of SRC) { const a = L.mods[s.id]; if (a) m += a * src[s.id]; } return m; };

function emit(id, v) {
  if (id === "pitch") { state.meters.pitch = v; sendLivePitchBend(v); return; }
  if (id === "velocity") { state.meters.velocity = v; return; }
  if (id === "cc11") { state.meters.expression = v; sendWasmMsg({ type: "cc", cc: 11, value: Math.round(v * 127) }); rustGain(v); return; }
  state.params[id] = v;
  (state.touchedParams ||= new Set()).add(id);
  const p = spec(id);
  if (p) { const n = Math.round(v * 16383); for (const [cc, value] of [[99, p.nrpn >> 7], [98, p.nrpn & 127], [6, n >> 7], [38, n & 127]]) sendWasmMsg({ type: "cc", cc, value }); }
  if (id === "vibrato_depth") state.meters.vibrato = v;
  if (id === "expression" || id === "dynamics") { state.meters.expression = v; rustGain(v); }
  if (id === "angle") { state.mic.x = v; micDirty = true; }
  if (id === "room" || id === "room_size") { state.mic.y = 1 - v * .78; micDirty = true; }
  dirtyPro.add(id);
}
function rustGain(v) {
  if (!audioCtx) return;
  const g = clamp(state.masterGain * (.35 + .85 * v), .05, 1.5);
  activeRustVoices.forEach(r => { if (!r.released) r.gain.gain.setTargetAtTime(g, audioCtx.currentTime, .025); });
}
let micDirty = false, dirtyPro = new Set();

// a hand (mouse, pads, hardware) sets a lane's resting place
function setBase(id, x, quick) {
  const L = lane(id); L.base = clamp(x, 0, 1); L.hot = 1; L.mode === "glide" || (L.vel = 0);
  if (quick) { L.out = clamp(curve(L, L.base + modSum(L)), 0, 1); push(L); }
}
function push(L) { if (!Number.isFinite(L.out)) { L.base = L.out = defaultOf(L.id); L.loop = null; } if (L.sent === null || Math.abs(L.out - L.sent) > 2e-4) { L.sent = L.out; emit(L.id, L.out); } }

// the page's own callers give a finished value, so run it backwards through the curve
setParam = (id, v) => { const L = lane(id); setBase(id, uncurve(L, clamp(v, 0, 1)), true); state.stringExcite = Math.min(1, state.stringExcite + .2); };
applyFaderValue = (key, v) => { const id = { pitch: "pitch", velocity: "velocity", vibrato: first("vibrato_depth", "vibrato"), expression: exprId() }[key]; if (id) { lane(id).held = key === "pitch"; setBase(id, v, true); } };
updateMetersUI = () => { if (Math.abs(state.meters.pitch - lane("pitch").out) > .002) { const L = lane("pitch"); L.base = L.out = L.sent = state.meters.pitch; L.held = true; } };
const exprId = () => state.inst.family === "strings" ? "cc11" : first("expression", "dynamics", "volume") || "velocity";

function tick(dt, now) {
  for (const k of ["lfo1", "lfo2"]) {
    const r = rack[k]; ph[k] += dt * lfoHz(r.rate);
    if (ph[k] >= 1) { ph[k] %= 1; held[k] = [held[k][1], Math.random() * 2 - 1]; }
    src[k] = shape(r.shape, ph[k], held[k]);
  }
  const E = rack.env;
  if (envStage === 1) { envV += dt / secs(E.a); if (envV >= 1) { envV = 1; envStage = 2; } }
  else { const to = envStage === 2 ? E.s : 0; envV += (to - envV) * (1 - Math.exp(-dt / (secs(E.d) * .35))); if (envV < .0005 && !envStage) envV = 0; }
  src.env = envV;
  readScope();
  const F = rack.follow, x = clamp(level * Math.pow(10, F.gain * 2.4 - .6), 0, 1);
  src.follow += (x - src.follow) * (1 - Math.exp(-dt / (secs(x > src.follow ? F.rise * .7 : F.fall * .85))));
  ph.d1 += dt * lfoHz(rack.drift.rate * .72);
  src.drift = clamp(smoothNoise(ph.d1) * (1 - rack.drift.rough * .5) + smoothNoise(ph.d1 * 5.3 + 91) * rack.drift.rough * .7, -1, 1);
  src.touch = state.aftertouch || 0;
  for (const L of lanes.values()) {
    if (L.rec) { L.rec.push(L.base); if (L.rec.length > 1200) stopRec(L); }
    else if (L.loop && !L.held) { L.loopAt = (L.loopAt + dt * 60) % L.loop.length; const i = Math.floor(L.loopAt); L.base = lerp(L.loop[i], L.loop[(i + 1) % L.loop.length], L.loopAt - i); }
    else if (!L.held && L.mode === "spring") { const d = defaultOf(L.id); L.base += (d - L.base) * (1 - Math.exp(-dt * 13)); if (Math.abs(d - L.base) < .0008) L.base = d; }
    else if (!L.held && L.mode === "glide" && L.vel) { L.base += L.vel * dt; if (L.base < 0 || L.base > 1) { L.base = clamp(L.base, 0, 1); L.vel *= -.55; } L.vel *= Math.exp(-dt * 1.5); if (Math.abs(L.vel) < .01) L.vel = 0; }
    const want = clamp(curve(L, L.base + modSum(L)), 0, 1);
    L.out += (want - L.out) * (1 - Math.exp(-dt / (.0015 + L.smooth * L.smooth * 1.4)));
    if (Math.abs(want - L.out) < 1e-4) L.out = want;
    if (L.sent !== null || Math.abs(L.out - defaultOf(L.id)) > 1e-3) push(L);
    L.hot *= Math.exp(-dt * 3);
    L.tr = (L.tr || 0) + dt; if (L.tr > 1 / 45) { L.tr = 0; L.trail.copyWithin(1, 0); L.trail[0] = L.out; }
  }
}
const startRec = L => { L.loop = null; L.rec = []; };
const stopRec = L => { if (L.rec && L.rec.length > 12) { L.loop = L.rec; L.loopAt = 0; } L.rec = null; };

// ───────────────────────── real signal: studio EQ, scope and level taken from the engine's output
const EQF = [60, 180, 420, 1000, 2800, 6500, 14000];
let eq = null, scope = null, wave = null, spec8 = null, hooked = null;
function hook() {
  if (!wasmWorkletNode || hooked === wasmWorkletNode || !wasmWorkletNode._outGain) return;
  hooked = wasmWorkletNode; const out = hooked._outGain; out.disconnect();
  eq = EQF.map((f, i) => { const b = audioCtx.createBiquadFilter(); b.type = i === 0 ? "lowshelf" : i === 6 ? "highshelf" : "peaking"; b.frequency.value = f; b.Q.value = .9; return b; });
  scope = audioCtx.createAnalyser(); scope.fftSize = 4096; scope.smoothingTimeConstant = .6; wave = new Float32Array(4096); spec8 = new Float32Array(2048);
  [out, ...eq, scope, audioCtx.destination].reduce((a, b) => (a.connect(b), b));
  for (const L of lanes.values()) if (L.sent !== null) emit(L.id, L.out);      // moves made before the engine woke up
  if (state.params.sustain_pedal === undefined) setEq();
  setEq(true);
}
let eqTouched = false;
function setEq() { if (eq) state.eqBands.forEach((b, i) => eq[i].gain.setTargetAtTime(eqTouched ? b.gain : 0, audioCtx.currentTime, .03)); }
const globals0 = updateAudioGlobals; updateAudioGlobals = () => { globals0(); setEq(); };
function readScope() {
  hook(); if (!scope) return;
  scope.getFloatTimeDomainData(wave); let s = 0; for (let i = 2048; i < 4096; i++) s += wave[i] * wave[i];
  level = Math.sqrt(s / 2048); if (audioCtx.state !== "running") level = 0;
}

// ───────────────────────── drawing helpers
let AC = "#f59e0b", AC2 = "#fbbf24", ARGB = "245,158,11";
const readTheme = () => { const c = getComputedStyle(document.body); AC = c.getPropertyValue("--accent").trim() || AC; AC2 = c.getPropertyValue("--accent2").trim() || AC2; ARGB = c.getPropertyValue("--accent-rgb").trim() || ARGB; };
const rr = (g, x, y, w, h, r) => { g.beginPath(); g.roundRect(x, y, w, h, r); };

// ───────────────────────── glass strips
function makeStrip(id, big) {
  const S = { id, big };
  const box = S.el = el("div", "sp-strip" + (big ? " big" : "")); box.tabIndex = 0;
  box.setAttribute("role", "slider"); box.setAttribute("aria-orientation", "vertical"); box.setAttribute("aria-valuemin", "0"); box.setAttribute("aria-valuemax", "100");
  box.innerHTML = `<span class="sp-val"></span><canvas></canvas><span class="sp-dots"></span><span class="sp-name"></span>`;
  [S.valEl, S.cv, S.dots, S.nameEl] = box.children;
  const pos = e => { const r = S.cv.getBoundingClientRect(); return { x: (e.clientX - r.left) / r.width, y: clamp(1 - (e.clientY - r.top - 12) / (r.height - 24), 0, 1) }; };
  S.cv.addEventListener("pointerdown", e => {
    if (state.midiLearnMode) return;
    e.preventDefault(); box.focus({ preventScroll: true }); S.cv.setPointerCapture(e.pointerId); select(S.id);
    const L = lane(S.id), p0 = pos(e); let part = "value";
    if (p0.x > .74) part = Math.abs(p0.y - L.max) < Math.abs(p0.y - L.min) ? "max" : "min";
    const grab = part === "value" && Math.abs(p0.y - L.base) < .07 ? L.base - p0.y : 0;
    let lastY = p0.y, lastT = performance.now(), b0 = L.base, y0 = p0.y;
    const set = ev => {
      const p = pos(ev), t = performance.now();
      if (part !== "value") { if (part === "max") L.max = Math.max(L.min + .02, p.y > .985 ? 1 : p.y); else L.min = Math.min(L.max - .02, p.y < .015 ? 0 : p.y); L.hot = 1; inspect(); save(); return; }
      const y = ev.shiftKey ? b0 + (p.y - y0) * .15 : p.y + grab; if (!ev.shiftKey) { b0 = y; y0 = p.y; }
      if (t > lastT) L.vel = lerp(L.vel, (p.y - lastY) / (t - lastT) * 1000, .5); lastY = p.y; lastT = t;
      const v = L.vel; setBase(S.id, y); L.vel = v;
    };
    L.held = part === "value"; set(e);
    const up = () => { L.held = false; if (L.mode !== "glide") L.vel = 0; S.cv.removeEventListener("pointermove", set); if (L.rec) { stopRec(L); inspect(); } save(); };
    S.cv.addEventListener("pointermove", set); S.cv.addEventListener("pointerup", up, { once: true }); S.cv.addEventListener("pointercancel", up, { once: true });
  });
  S.cv.addEventListener("dblclick", () => { const L = lane(S.id); L.loop = null; setBase(S.id, uncurve(L, defaultOf(S.id))); save(); inspect(); });
  S.cv.addEventListener("wheel", e => { e.preventDefault(); const L = lane(S.id); setBase(S.id, L.base - Math.sign(e.deltaY) * (e.shiftKey ? .004 : .02)); }, { passive: false });
  box.addEventListener("keydown", e => {
    const d = { ArrowUp: .02, ArrowRight: .02, ArrowDown: -.02, ArrowLeft: -.02, PageUp: .1, PageDown: -.1 }[e.key]; const L = lane(S.id);
    if (d) { e.preventDefault(); e.stopPropagation(); setBase(S.id, L.base + d * (e.shiftKey ? .2 : 1)); } else if (e.key === "Home" || e.key === "End") { e.preventDefault(); setBase(S.id, e.key === "End" ? 1 : 0); }
  });
  box.addEventListener("focus", () => select(S.id));
  box.addEventListener("click", e => { if (state.midiLearnMode) { e.preventDefault(); e.stopPropagation(); armMidiLearn(box.dataset.midiLearn, box); } else select(S.id); });
  assign(S, id); return S;
}
const learnKey = id => id === "pitch" || id === "velocity" ? "meter:" + id : id === "cc11" ? "meter:expression" : "param:" + id;
function assign(S, id) { S.id = id; S.nameEl.textContent = nice(id); S.el.title = longName(id) + "\nDrag to play · Shift for fine · drag the right edge to limit the range · double-click to reset"; S.el.dataset.midiLearn = learnKey(id); S.el.dataset.lane = id; S.el.setAttribute("aria-label", nice(id)); S.txt = null; }

function drawStrip(S, now) {
  const L = lane(S.id), { ctx: g, w, h } = sizeCanvas(S.cv), top = 12, H = h - 24, Y = v => top + (1 - clamp(v, 0, 1)) * H, cx = Math.round(w * .46), tw = S.big ? 15 : 12, sel = selected === S.id, bi = bipolar(S.id);
  g.clearRect(0, 0, w, h);
  // wake: the last second of movement spreads out from the handle like light on glass
  const n = L.trail.length, half = w * .46;
  for (const side of [-1, 1]) {
    g.beginPath(); for (let i = 0; i < n; i++) { const x = cx + side * i / (n - 1) * half; i ? g.lineTo(x, Y(L.trail[i])) : g.moveTo(x, Y(L.trail[i])); }
    const gr = g.createLinearGradient(cx, 0, cx + side * half, 0); gr.addColorStop(0, `rgba(${ARGB},.85)`); gr.addColorStop(1, `rgba(${ARGB},0)`);
    g.strokeStyle = gr; g.lineWidth = 1.4; g.stroke();
  }
  // etched scale
  for (let i = 0; i <= 20; i++) { const y = Y(i / 20), m = i % 5 === 0; g.fillStyle = m ? "rgba(226,236,255,.34)" : "rgba(226,236,255,.13)"; g.fillRect(cx - tw / 2 - (m ? 11 : 8), y - .5, m ? 6 : 3, 1); }
  // tube
  let gr = g.createLinearGradient(cx - tw / 2, 0, cx + tw / 2, 0); gr.addColorStop(0, "#020408"); gr.addColorStop(.5, "#0c121d"); gr.addColorStop(1, "#05080e");
  rr(g, cx - tw / 2, top - 6, tw, H + 12, tw / 2); g.fillStyle = gr; g.fill(); g.strokeStyle = sel ? `rgba(${ARGB},.75)` : "rgba(170,190,225,.24)"; g.lineWidth = 1; g.stroke();
  // light column
  if (bi) { g.save(); rr(g, cx - tw / 2 + 1.5, top - 5, tw - 3, H + 10, tw / 2 - 1.5); g.clip(); const q = g.createLinearGradient(0, top + H, 0, Y(L.out)); q.addColorStop(0, `rgba(${ARGB},.1)`); q.addColorStop(1, `rgba(${ARGB},.42)`); g.fillStyle = q; g.fillRect(cx - tw / 2, Y(L.out), tw, h); g.restore(); }
  const y0 = bi ? Y(.5) : top + H + 5, y1 = Y(L.out), a = Math.min(y0, y1), b = Math.max(y0, y1);
  g.save(); rr(g, cx - tw / 2 + 1.5, top - 5, tw - 3, H + 10, tw / 2 - 1.5); g.clip();
  gr = g.createLinearGradient(0, y0, 0, y1 + (y1 === y0 ? .01 : 0)); gr.addColorStop(0, `rgba(${ARGB},.16)`); gr.addColorStop(.65, `rgba(${ARGB},.62)`); gr.addColorStop(1, AC2);
  g.fillStyle = gr; g.fillRect(cx - tw / 2, a, tw, b - a);
  g.fillStyle = "rgba(4,7,12,.42)"; for (let y = top + H + 3; y > a; y -= 4) if (y < b) g.fillRect(cx - tw / 2, y, tw, 1);
  gr = g.createLinearGradient(cx - tw / 2, 0, cx + tw / 2, 0); gr.addColorStop(0, "rgba(255,255,255,0)"); gr.addColorStop(.26, "rgba(255,255,255,.34)"); gr.addColorStop(.42, "rgba(255,255,255,.04)"); gr.addColorStop(1, "rgba(0,0,0,.25)");
  g.fillStyle = gr; g.fillRect(cx - tw / 2, top - 6, tw, H + 12); g.restore();
  if (bi) { g.fillStyle = "rgba(255,255,255,.55)"; g.fillRect(cx - tw / 2 - 3, Y(.5) - .5, tw + 6, 1); }
  // range rail, right edge
  const rx = w - 9, lim = L.min > 0 || L.max < 1; g.fillStyle = "rgba(255,255,255,.07)"; g.fillRect(rx, top, 2, H); g.fillStyle = lim ? `rgba(${ARGB},.9)` : "rgba(200,215,240,.22)"; g.fillRect(rx, Y(L.max), 2, Y(L.min) - Y(L.max));
  for (const [v, d] of [[L.max, 1], [L.min, -1]]) { const y = Y(v); g.beginPath(); g.moveTo(rx - 3, y); g.lineTo(rx + 6, y); g.lineTo(rx + 6, y + d * 6); g.closePath(); g.fillStyle = lim ? AC2 : "rgba(200,215,240,.42)"; g.fill(); }
  // modulation reach, one arc of colour per source
  let k = 0; for (const s of SRC) { const m = L.mods[s.id]; if (!m) continue; const x = cx + tw / 2 + 3 + k++ * 3; if (x > rx - 4) break; const bp = ["lfo1", "lfo2", "drift"].includes(s.id), lo = Y(curve(L, L.base - (bp ? Math.abs(m) : Math.min(0, -m)) * (bp ? 1 : 0))), hi = Y(curve(L, L.base + (bp ? Math.abs(m) : m))); g.fillStyle = s.col; g.globalAlpha = .85; rr(g, x, Math.min(lo, hi), 1.7, Math.max(2, Math.abs(lo - hi)), 1); g.fill(); g.globalAlpha = 1; }
  // blade handle at the hand position, spark at the live value
  const hy = Y(curve(L, L.base)), bw = S.big ? 38 : 32, bh = 13, hot = Math.max(L.hot, L.held ? 1 : 0);
  if (Math.abs(hy - y1) > 1.5) { g.strokeStyle = `rgba(${ARGB},.6)`; g.lineWidth = 1; g.beginPath(); g.moveTo(cx, hy); g.lineTo(cx, y1); g.stroke(); g.fillStyle = "#fff"; g.shadowColor = AC2; g.shadowBlur = 10; g.beginPath(); g.arc(cx, y1, 3, 0, 7); g.fill(); g.shadowBlur = 0; }
  g.shadowColor = "rgba(0,0,0,.8)"; g.shadowBlur = 7; g.shadowOffsetY = 3; rr(g, cx - bw / 2, hy - bh / 2, bw, bh, 4.5);
  gr = g.createLinearGradient(0, hy - bh / 2, 0, hy + bh / 2); gr.addColorStop(0, "rgba(214,228,255,.55)"); gr.addColorStop(.16, "rgba(120,140,175,.34)"); gr.addColorStop(.5, "rgba(22,30,46,.86)"); gr.addColorStop(.86, "rgba(46,58,82,.8)"); gr.addColorStop(1, "rgba(150,170,205,.42)");
  g.fillStyle = gr; g.fill(); g.shadowBlur = 0; g.shadowOffsetY = 0; g.strokeStyle = "rgba(220,232,255,.5)"; g.lineWidth = .8; g.stroke();
  g.shadowColor = AC; g.shadowBlur = 8 + 12 * hot; g.fillStyle = hot > .3 ? "#fff" : AC2; rr(g, cx - bw / 2 + 5, hy - 1, bw - 10, 2, 1); g.fill(); if (hot > .05) g.fill(); g.shadowBlur = 0;
  if (L.rec) { g.fillStyle = "#ef4444"; g.beginPath(); g.arc(8, 8, 3.2 + Math.sin(now / 130), 0, 7); g.fill(); } else if (L.loop) { g.strokeStyle = AC2; g.lineWidth = 1.5; g.beginPath(); g.arc(8, 8, 3.6, -1.57, -1.57 + 6.28 * L.loopAt / L.loop.length); g.stroke(); }
  const t = fmt(S.id, L.out); if (t !== S.txt) { S.txt = t; S.valEl.textContent = t; S.el.setAttribute("aria-valuenow", Math.round(L.out * 100)); S.el.setAttribute("aria-valuetext", t); }
  const key = SRC.filter(s => L.mods[s.id]).map(s => s.id).join(); if (key !== S.key) { S.key = key; S.dots.innerHTML = SRC.filter(s => L.mods[s.id]).map(s => `<i style="background:${s.col}"></i>`).join(""); }
  S.el.classList.toggle("sel", sel);
}

// ───────────────────────── which controls each family starts with
const E_PIANO = ["bark", "pickup_position", "tremolo_depth", "tremolo_rate", "brightness", "voicing", "damping_duration", "reverb"];
const BANK = {
  strings: ["bow_pressure", "bow_position", "vibrato_rate", "attack", "bow_noise", "brightness", "section_spread", "sympathetic", "room"],
  brass: ["air_support", "lip_tension", "brassiness", "breath_noise", "growl", "flutter", "mute_wah", "room"],
  reeds: ["embouchure", "reed_strength", "breath_noise", "growl", "subtone", "formant_shift", "tongue", "room"],
  flutes: ["jet_angle", "aperture", "breath_hiss", "air_tone", "overblow", "flutter", "formant", "room"],
  basses: ["pluck_position", "pluck_hardness", "mute", "tone", "drive", "pickup_blend", "string_age", "cab", "body_size", "body_damping", "ambience"],
  plucked: ["pluck_position", "finger_hardness", "nail", "brightness", "decay", "body_resonance", "sympathetic", "room"],
  pianos: ["voicing", "brightness", "hammer_hardness_mezzo", "strike_point", "sympathetic_resonance", "lid_position", "key_noise", "reverb"],
  drums: ["kick_tune", "snare_tune", "tom_tune", "cymbal_tune", "snare_wires", "cymbal_wash", "overhead_level", "room_level"],
  freereeds: ["bellows_shake", "musette", "register", "hand_wah", "brightness", "air_noise", "reed_stiffness", "attack", "room"],
  organs: ["drawbar_sub", "drawbar_fifth", "drawbar_fund", "drawbar_upper", "drive", "percussion", "vibrato_chorus", "key_click", "chiff", "room"],
  didgeridoo: ["jaw", "tongue", "voice", "voice_pitch", "growl", "rhythm_rate", "tract_strength", "falsetto"],
  mallets: ["mallet_hardness", "strike_pos", "resonator", "damping", "bloom", "pitch_glide", "slap_amount", "room"] };
const anyBank = () => state.inst.pro.map(p => p.id).filter(i => !["volume", "expression", "vibrato_depth"].includes(i));
function bankFor() {
  const f = state.inst.family, pn = f === "pianos", dr = f === "drums";
  if (state.inst.id === "variflute") return { left: ["pitch", "vibrato_depth"], right: ["velocity", "expression"], bank: ["bore_type", "split", "edge", "flutter", "borealis_response", "aperture", "air_tone", "formant"] };
  if (state.inst.id === "pipe_organ") return { left: ["pitch", "key_click"], right: ["velocity", "expression"], bank: ["drawbar_sub", "drawbar_fifth", "drawbar_fund", "drawbar_upper", "chiff", "vibrato_chorus", "percussion", "room"] };
  const left = dr ? ["hihat_open", "strike_pos"] : pn ? ["sustain_pedal", first("una_corda", "condition")] : ["pitch", first("vibrato_depth", "vibrato", "rotary_speed", "motor_speed", "damping") || state.inst.pro[0].id];
  return { left, right: ["velocity", exprId()], bank: [...new Set([...(has("bark") ? E_PIANO : BANK[f] || []), ...anyBank()])].filter(i => has(i) && !left.includes(i)).slice(0, 8) };
}

// what a player's button press really sets, per family; everything listed is returned to the instrument's own setting first
const PADS = {
  strings: [["Arco", {}], ["Spiccato", { bounce: .62 }], ["Pizzicato", { articulation: .5 }], ["Col legno", { articulation: 1 }], ["Tremolo", { tremolo: .62 }], ["Harmonics", { harmonics: .34 }]],
  brass: [["Legato", {}], ["Staccato", { staccato: .85 }], ["Accent", { tongue: .95, brassiness: .75 }], ["Scoop", { scoop: .7 }], ["Fall", { fall: .12 }], ["Shake", { shake: .7 }], ["Flutter", { flutter: .8 }]],
  reeds: [["Legato", {}], ["Staccato", { staccato: .85 }], ["Subtone", { subtone: .8 }], ["Growl", { growl: .7 }], ["Flutter", { flutter: .75 }], ["Slap", { slap_tongue: 1 }], ["Multiphonic", { multiphonic: .8 }]],
  flutes: [["Ordinary", {}], ["Flutter", { flutter: .8 }], ["Overblow", { overblow: .7 }], ["Jet whistle", { jet_whistle: .85 }], ["Whisper", { whisper: .85 }], ["Sing + play", { sing: .7 }]],
  basses: [["Finger", {}], ["Pick", { articulation: 1 / 6 }], ["Slap", { articulation: 2 / 6 }], ["Pop", { articulation: 3 / 6 }], ["Palm mute", { articulation: 4 / 6 }], ["Harmonic", { articulation: 5 / 6 }], ["Ghost", { articulation: 1 }]],
  plucked: [["Finger", {}], ["Nail", { nail: .95, finger_hardness: .8 }], ["Near bridge", { pluck_position: .08 }], ["Harmonics", { harmonic: .25 }], ["Muted", { mute: .7 }], ["Rest stroke", { stroke: 1 }]],
  pianos: [["Open", {}], ["Una corda", { una_corda: 1 }], ["Felt", { felt_mute: .8 }], ["Mellow", { voicing: .3, brightness: .5 }], ["Pinch harmonic", { pinch_harmonic: .6 }], ["Bark", { bark: .95 }], ["Tremolo", { tremolo_depth: .8 }]],
  drums: [["Centre", {}], ["Edge", { strike_pos: .85 }], ["Open hat", { hihat_open: 1 }], ["Snares off", { snare_wires: 0 }], ["Dry", { room_level: .1, overhead_level: .5 }], ["Big room", { room_level: 1, room_size: .95 }]],
  freereeds: [["Straight", {}], ["Bellows shake", { bellows_shake: .75 }], ["Dry reeds", { musette: 0 }], ["Wet musette", { musette: .85, register: .62 }], ["Cupped hands", { hand_wah: .12 }], ["Breathy", { air_noise: .8, attack: .7 }]],
  organs: [["As built", {}], ["Full organ", { drawbar_sub: 1, drawbar_fund: 1, drawbar_upper: 1, drawbar_fifth: 1 }], ["Flutes", { drawbar_sub: .3, drawbar_fund: 1, drawbar_upper: .1, drawbar_fifth: 0 }], ["Jazz", { drawbar_sub: 1, drawbar_fund: 1, drawbar_upper: 0, drawbar_fifth: .9, percussion: .85 }], ["Overdriven", { drive: .85 }], ["Chorus", { vibrato_chorus: .85 }]],
  mallets: [["Open", {}], ["Soft mallets", { mallet_hardness: .1 }], ["Hard mallets", { mallet_hardness: .95 }], ["Near the edge", { strike_pos: .95 }], ["Damped", { damping: .85 }], ["Slap", { slap_amount: .95 }]] };
PADS.didgeridoo = [["Steady", 0], ["Traditional", 4], ["Talking", 9], ["Dingo", 13], ["Kookaburra", 14], ["Warble", 18], ["Yips", 19], ["Whistle", 21]].map(([n, i]) => [n, { breath_pattern: i / 21 }]);
PADS.variflute = [...PADS.flutes, ["Third mode", { split: 1, bore_type: 0 }], ["Edge", { edge: .85 }], ["Panpipe", { bore_type: .5 }], ["Traverso", { bore_type: 1 }]];
const SLAPS = ["bongos", "congas"];
renderArticPads = () => {
  const box = $("articPads"); box.innerHTML = ""; const sides = [el("div", "pa"), el("div", "pb")]; box.append(...sides); const id = state.inst.id, all = PADS[id] || PADS[state.inst.family] || [["Open", {}]], list = all.filter(([n, s]) => Object.keys(s).every(has) && !(n === "Slap" && s.slap_amount && !SLAPS.includes(id)) && !(id === "pipe_organ" && (n === "Jazz" || n === "Overdriven")) && !(n === "Cupped hands" && id !== "harmonica")), keys = [...new Set(all.flatMap(([, s]) => Object.keys(s)))].filter(has);
  list.forEach(([name, s], i) => { const b = el("button", "sp-pad" + (state.articIdx === i ? " on" : ""), `<i></i>${name}`); b.onclick = () => { state.articIdx = i; keys.forEach(k => setParam(k, s[k] ?? defaultOf(k))); save(); renderArticPads(); }; sides[i < Math.ceil(list.length / 2) ? 0 : 1].appendChild(b); });
};
renderEasyKnobs = updateEasyKnobVisuals = () => {};

// ───────────────────────── the inspector: everything about the selected control
let I = {};
function buildInspector(host) {
  host.innerHTML = `
    <div class="sp-ihead"><span class="sp-led"></span><select class="sp-dest" aria-label="Control assigned to this slider"></select><button class="sp-btn" data-a="learn" title="Then move a knob on your MIDI controller">MIDI learn</button><button class="sp-btn" data-a="reset">Reset</button></div>
    <div class="sp-ibody">
      <div class="sp-curve"><canvas title="Response curve: drag up or down to bend, double-click to straighten"></canvas><span class="sp-cap">Response</span></div>
      <div class="sp-mods">${SRC.map(s => `<div class="sp-mod" data-s="${s.id}" style="--c:${s.col}" title="${s.name} amount: drag up or down, double-click for none"><div class="sp-mbar"><i></i><b></b></div><span>${{ lfo1: "L1", lfo2: "L2", env: "Env", follow: "Fol", drift: "Dri", vel: "Vel", key: "Key", touch: "Tch" }[s.id]}</span></div>`).join("")}</div>
      <div class="sp-feel"><div class="sp-seg" role="radiogroup" aria-label="What happens when you let go"><button data-m="hold" title="Stays where you leave it">Hold</button><button data-m="spring" title="Returns to its home when you let go">Spring</button><button data-m="glide" title="Keeps moving when you throw it, and bounces off the ends">Throw</button></div>
        <label class="sp-smooth"><span>Smooth</span><input type="range" min="0" max="1" step=".01"></label>
        <button class="sp-btn sp-rec" data-a="rec"></button></div>
    </div>`;
  I = { host, dest: host.querySelector(".sp-dest"), cv: host.querySelector(".sp-curve canvas"), rec: host.querySelector(".sp-rec"), smooth: host.querySelector("input"), mods: [...host.querySelectorAll(".sp-mod")], seg: [...host.querySelectorAll(".sp-seg button")], learn: host.querySelector('[data-a="learn"]') };
  I.dest.onchange = () => { const S = strips.find(s => s.id === selected) || strips.find(s => !s.big); assign(S, I.dest.value); select(S.id); save(); };
  host.querySelector('[data-a="reset"]').onclick = () => { const id = selected; lanes.set(id, { ...newLane(id), sent: -1 }); inspect(); save(); };
  I.learn.onclick = () => { if (!state.midiLearnMode) toggleMidiLearn(); armMidiLearn(learnKey(selected), (strips.find(s => s.id === selected) || {}).el); };
  I.rec.onclick = () => { const L = lane(selected); if (L.rec) stopRec(L); else if (L.loop) L.loop = null; else startRec(L); inspect(); };
  I.smooth.oninput = () => { lane(selected).smooth = +I.smooth.value; save(); };
  I.seg.forEach(b => b.onclick = () => { lane(selected).mode = b.dataset.m; inspect(); save(); });
  drag(I.cv, (dx, dy, s) => { const L = lane(selected); L.bend = clamp(s + dy / 90, -1, 1); }, () => lane(selected).bend, () => { lane(selected).bend = 0; });
  I.mods.forEach(m => drag(m, (dx, dy, s) => { const a = clamp(s + dy / 70, -1, 1); setMod(selected, m.dataset.s, Math.abs(a) < .03 ? 0 : a); }, () => lane(selected).mods[m.dataset.s] || 0, () => setMod(selected, m.dataset.s, 0)));
}
function drag(node, move, start, dbl) {
  node.addEventListener("pointerdown", e => { e.preventDefault(); node.setPointerCapture(e.pointerId); const x = e.clientX, y = e.clientY, s = start(); const mv = ev => move(ev.clientX - x, y - ev.clientY, s, ev); node.addEventListener("pointermove", mv); const up = () => { node.removeEventListener("pointermove", mv); save(); }; node.addEventListener("pointerup", up, { once: true }); node.addEventListener("pointercancel", up, { once: true }); });
  if (dbl) node.addEventListener("dblclick", () => { dbl(); save(); });
}
const setMod = (id, s, a) => { const L = lane(id); if (a) L.mods[s] = a; else delete L.mods[s]; dirtyPro.add(id); };
function select(id) { if (selected === id) return; const o = selected; selected = id; dirtyPro.add(o); dirtyPro.add(id); inspect(); }
function inspect() {
  if (!I.host || !selected) return; const L = lane(selected);
  if (I.for !== state.inst.id) { I.for = state.inst.id; const g = {}; state.inst.pro.forEach(p => (g[p.group] ||= []).push(p)); I.dest.innerHTML = `<optgroup label="Playing"><option value="pitch">Pitch Bend</option><option value="velocity">Velocity</option>${state.inst.family === "strings" ? '<option value="cc11">Expression</option>' : ""}</optgroup>` + Object.entries(g).map(([k, v]) => `<optgroup label="${k}">${v.map(p => `<option value="${p.id}">${nice(p.id)}</option>`).join("")}</optgroup>`).join(""); }
  I.dest.value = selected; I.dest.title = longName(selected);
  I.smooth.value = L.smooth; I.seg.forEach(b => { b.classList.toggle("on", b.dataset.m === L.mode); b.setAttribute("aria-checked", b.dataset.m === L.mode); });
  I.rec.textContent = L.rec ? "■ Stop" : L.loop ? "✕ Clear loop" : "● Record motion"; I.rec.classList.toggle("on", !!(L.rec || L.loop)); I.rec.title = "Press, then move the slider: your movement repeats as a loop";
  const cc = Object.entries(state.midiMap).find(([, t]) => t === learnKey(selected)); const p = spec(selected); I.learn.textContent = cc ? `CC ${cc[0]} learned` : p && p.cc !== null ? `MIDI learn · CC ${mappedCC(p)}` : "MIDI learn";
}
function drawInspector() {
  if (!selected || !I.cv.clientWidth) return; const L = lane(selected), { ctx: g, w, h } = sizeCanvas(I.cv), P = 7, X = x => P + x * (w - 2 * P), Y = y => h - P - y * (h - 2 * P);
  g.clearRect(0, 0, w, h); g.strokeStyle = "rgba(200,215,240,.09)"; g.lineWidth = 1; for (let i = 0; i <= 4; i++) { g.beginPath(); g.moveTo(X(i / 4), Y(0)); g.lineTo(X(i / 4), Y(1)); g.moveTo(X(0), Y(i / 4)); g.lineTo(X(1), Y(i / 4)); g.stroke(); }
  g.beginPath(); for (let i = 0; i <= 40; i++) g.lineTo(X(i / 40), Y(curve(L, i / 40))); g.strokeStyle = AC; g.lineWidth = 2; g.shadowColor = AC; g.shadowBlur = 9; g.stroke(); g.shadowBlur = 0; g.lineTo(X(1), Y(0)); g.lineTo(X(0), Y(0)); g.closePath(); g.fillStyle = `rgba(${ARGB},.12)`; g.fill();
  const x = clamp(L.base + modSum(L), 0, 1); g.fillStyle = "#fff"; g.shadowColor = AC2; g.shadowBlur = 10; g.beginPath(); g.arc(X(x), Y(curve(L, x)), 3.4, 0, 7); g.fill(); g.shadowBlur = 0;
  for (const m of I.mods) { const a = L.mods[m.dataset.s] || 0, bar = m.firstChild, [fill, dot] = bar.children; fill.style.top = (a > 0 ? 50 - a * 50 : 50) + "%"; fill.style.height = Math.abs(a) * 50 + "%"; dot.style.top = 50 - clamp(src[m.dataset.s], -1, 1) * (a || .18) * 50 + "%"; m.classList.toggle("on", !!a); }
}

// ───────────────────────── the modulator rack
const TILES = [
  { s: "lfo1", nums: [["rate", "Rate", v => lfoHz(v) < 1 ? lfoHz(v).toFixed(2)+ "Hz" : lfoHz(v).toFixed(1)+ "Hz"], ["shape", "Shape", v => SHAPES[v]]] },
  { s: "lfo2", nums: [["rate", "Rate", v => lfoHz(v) < 1 ? lfoHz(v).toFixed(2)+ "Hz" : lfoHz(v).toFixed(1)+ "Hz"], ["shape", "Shape", v => SHAPES[v]]] },
  { s: "env", nums: [["a", "Att", v => secs(v) < 1 ? Math.round(secs(v) * 1000)+ "ms" : secs(v).toFixed(1) + "s"], ["d", "Dec", v => secs(v) < 1 ? Math.round(secs(v) * 1000)+ "ms" : secs(v).toFixed(1) + "s"], ["s", "Sus", v => Math.round(v * 100) + "%"]] },
  { s: "follow", nums: [["rise", "Rise", v => Math.round(secs(v * .7) * 1000)+ "ms"], ["fall", "Fall", v => Math.round(secs(v * .85) * 1000)+ "ms"], ["gain", "Gain", v => (v > .5 ? "+" : "") + Math.round((v - .5) * 48) + "dB"]] },
  { s: "drift", nums: [["rate", "Speed", v => lfoHz(v * .72).toFixed(2)+ "Hz"], ["rough", "Rough", v => Math.round(v * 100) + "%"]] } ];
function buildRack(host) {
  for (const T of TILES) {
    const m = SRC.find(x => x.id === T.s), t = T.el = el("div", "sp-tile"); t.style.setProperty("--c", m.col);
    t.innerHTML = `<div class="sp-thead"><span class="sp-plug" title="Drag onto any slider or knob to make ${m.name} move it"></span><span>${m.name}</span></div><canvas></canvas><div class="sp-nums">${T.nums.map(([k, n]) => `<button data-k="${k}"><small>${n}</small><b></b></button>`).join("")}</div>`;
    T.cv = t.querySelector("canvas"); T.hist = new Float32Array(90); T.btn = [...t.querySelectorAll("button")];
    const paint = T.paint = () => T.btn.forEach((b, i) => b.lastChild.textContent = T.nums[i][2](rack[T.s][T.nums[i][0]]));
    T.btn.forEach((b, i) => { const k = T.nums[i][0]; if (k === "shape") { b.title = "Click for the next shape"; b.onclick = () => { rack[T.s].shape = (rack[T.s].shape + 1) % SHAPES.length; paint(); save(); }; } else { b.title = "Drag up or down"; drag(b, (dx, dy, s) => { rack[T.s][k] = clamp(s + (dy + dx) / 160, 0, 1); paint(); }, () => rack[T.s][k], () => { rack[T.s][k] = RACK0()[T.s][k]; paint(); }); } });
    const k0 = T.nums[0][0], k1 = T.nums[1][0]; let k1s = 0;
    drag(T.cv, (dx, dy, s) => { rack[T.s][k0] = clamp(s + dx / 150, 0, 1); if (k1 !== "shape") rack[T.s][k1] = clamp(k1s + dy / 110, 0, 1); paint(); }, () => { if (k1 !== "shape") k1s = rack[T.s][k1]; return rack[T.s][k0]; });
    const plug = t.querySelector(".sp-thead"); plug.addEventListener("pointerdown", e => patch(e, m)); host.appendChild(t);
  }
}
// drag a source's plug onto any strip or knob
function patch(e, m) {
  e.preventDefault(); const cable = $("spCable"), path = cable.firstElementChild, r = e.currentTarget.firstElementChild.getBoundingClientRect(), x0 = r.left + r.width / 2, y0 = r.top + r.height / 2; path.setAttribute("stroke", m.col); cable.style.display = "block"; document.body.classList.add("sp-patching"); let over = null;
  const at = ev => { const n = document.elementFromPoint(ev.clientX, ev.clientY); return n && n.closest("[data-lane]"); };
  const mv = ev => { const sag = 40 + Math.hypot(ev.clientX - x0, ev.clientY - y0) * .25; path.setAttribute("d", `M${x0} ${y0} C${x0} ${y0 + sag} ${ev.clientX} ${ev.clientY + sag} ${ev.clientX} ${ev.clientY}`); const n = at(ev); if (n !== over) { over && over.classList.remove("sp-drop"); n && n.classList.add("sp-drop"); over = n; } };
  const up = ev => { removeEventListener("pointermove", mv); removeEventListener("pointerup", up); cable.style.display = "none"; document.body.classList.remove("sp-patching"); if (over) { over.classList.remove("sp-drop"); const id = over.dataset.lane; setMod(id, m.id, lane(id).mods[m.id] || .3); select(id); inspect(); save(); } };
  mv(e); addEventListener("pointermove", mv); addEventListener("pointerup", up);
}
function drawRack() {
  for (const T of TILES) {
    if (!T.cv.clientWidth) return; const { ctx: g, w, h } = sizeCanvas(T.cv), m = SRC.find(x => x.id === T.s), r = rack[T.s], v = src[T.s]; g.clearRect(0, 0, w, h); g.strokeStyle = "rgba(200,215,240,.1)"; g.lineWidth = 1; g.beginPath(); g.moveTo(0, h / 2); g.lineTo(w, h / 2); g.stroke();
    const Yb = u => h / 2 - u * (h / 2 - 5), Yu = u => h - 5 - u * (h - 10); g.beginPath(); let dx, dy;
    if (T.s[0] === "l") { const H = held[T.s], k = r.shape; for (let i = 0; i <= w; i++) { const q = i / w * 2 % 1; g.lineTo(i, Yb(i < w / 2 ? shape(k, q, H) : shape(k, q, [H[1], k === 6 ? H[0] : H[0]]))); } dx = ph[T.s] * w / 2; dy = Yb(v); }
    else if (T.s === "env") { const A = secs(r.a), D = secs(r.d), tot = A + D * 1.6, ax = clamp(A / tot, .06, .8) * w; g.moveTo(0, Yu(0)); g.lineTo(ax, Yu(1)); for (let i = 0; i <= 30; i++) g.lineTo(ax + (w - ax) * i / 30, Yu(r.s + (1 - r.s) * Math.exp(-i / 30 * 4.2))); dx = envStage === 1 ? ax * envV : envStage ? ax + (w - ax) * clamp(-Math.log(Math.max(.015, (envV - r.s) / (1 - r.s + 1e-6))) / 4.2, 0, 1) : w - 3; dy = Yu(v); }
    else { T.hist.copyWithin(0, 1); T.hist[89] = v; const f = T.s === "follow" ? Yu : Yb; for (let i = 0; i < 90; i++) g.lineTo(i / 89 * (w - 5), f(T.hist[i])); dx = w - 5; dy = f(v); }
    g.strokeStyle = m.col; g.lineWidth = 1.7; g.shadowColor = m.col; g.shadowBlur = 7; g.stroke(); g.fillStyle = "#fff"; g.beginPath(); g.arc(dx, dy, 2.8, 0, 7); g.fill(); g.shadowBlur = 0;
  }
}

// ───────────────────────── Pro knobs: thin light arcs that share the same lanes
const arc = (r, a, b, c = 30) => { const t = v => (-225 + v * 270) * Math.PI / 180, p = v => `${(c + r * Math.cos(t(v))).toFixed(2)} ${(c + r * Math.sin(t(v))).toFixed(2)}`; if (Math.abs(b - a) < .004) b = a + .004; return `M${p(a)} A${r} ${r} 0 ${Math.abs(b - a) * 270 > 180 ? 1 : 0} ${b > a ? 1 : 0} ${p(b)}`; };
let knobs = new Map();
renderProMatrix = () => {
  const inst = state.inst; $("proCount").textContent = inst.pro.length; const tabs = $("proGroupTabs"), list = $("proParamList"); tabs.innerHTML = list.innerHTML = ""; knobs.clear();
  const groups = ["All", ...new Set(inst.pro.map(p => p.group))]; if (!groups.includes(state.proGroup)) state.proGroup = "All";
  groups.forEach(g => { const b = el("button", "pane-tab" + (state.proGroup === g ? " active" : ""), g); b.onclick = () => { state.proGroup = g; renderProMatrix(); }; tabs.appendChild(b); });
  inst.pro.filter(p => state.proGroup === "All" || p.group === state.proGroup).forEach(p => {
    const c = el("div", "sp-knob"); c.dataset.lane = p.id; c.dataset.midiLearn = "param:" + p.id; c.title = p.name; c.tabIndex = 0;
    c.innerHTML = `<svg viewBox="0 0 60 60"><path class="t" d="${arc(25, 0, 1)}"/><path class="f"/><circle class="d" r="3"/><g class="m"></g></svg><b></b><span>${nice(p.id)}</span>`;
    const K = { el: c, f: c.querySelector(".f"), d: c.querySelector(".d"), m: c.querySelector(".m"), v: c.querySelector("b") }; knobs.set(p.id, K); list.appendChild(c);
    c.addEventListener("click", () => { if (state.midiLearnMode) armMidiLearn("param:" + p.id, c); });
    drag(c, (dx, dy, s, ev) => { if (!state.midiLearnMode) setBase(p.id, s + (dy + dx * .5) / (ev.shiftKey ? 700 : 150)); }, () => { select(p.id); return lane(p.id).base; }, () => setBase(p.id, uncurve(lane(p.id), defaultOf(p.id))));
    c.addEventListener("wheel", e => { e.preventDefault(); setBase(p.id, lane(p.id).base - Math.sign(e.deltaY) * .02); }, { passive: false });
    c.addEventListener("keydown", e => { const d = { ArrowUp: .02, ArrowDown: -.02 }[e.key]; if (d) { e.preventDefault(); setBase(p.id, lane(p.id).base + d); } });
    paintKnob(p.id);
  });
};
updateProSliderVisual = id => dirtyPro.add(id);
function paintKnob(id) {
  const K = knobs.get(id); if (!K) return; const L = lanes.get(id), v = L ? L.out : state.params[id], a = (-225 + v * 270) * Math.PI / 180;
  K.f.setAttribute("d", arc(25, bipolar(id) ? .5 : 0, v)); K.d.setAttribute("cx", 30 + 25 * Math.cos(a)); K.d.setAttribute("cy", 30 + 25 * Math.sin(a)); K.v.textContent = fmt(id, v); K.el.classList.toggle("sel", selected === id);
  const on = L ? SRC.filter(s => L.mods[s.id]) : [], key = on.map(s => s.id + L.mods[s.id].toFixed(2)).join() + (on.length ? L.base.toFixed(2) : ""); if (key !== K.key) { K.key = key; K.m.innerHTML = on.slice(0, 3).map((s, i) => `<path d="${arc(20.5 - i * 3, clamp(L.base - (["lfo1", "lfo2", "drift"].includes(s.id) ? Math.abs(L.mods[s.id]) : 0), 0, 1), clamp(L.base + (["lfo1", "lfo2", "drift"].includes(s.id) ? Math.abs(L.mods[s.id]) : L.mods[s.id]), 0, 1))}" stroke="${s.col}"/>`).join(""); }
}

// ───────────────────────── finishes: the same instrument in another lacquer, plate or timber
const FKEY = "pms-studio-finishes", chosen = (() => { try { return JSON.parse(localStorage.getItem(FKEY)) || {}; } catch { return {}; } })();
const finishes = id => (ART[id] && ART[id].finishes) || [], finishOf = id => finishes(id).find(f => f.key === (chosen[id] || "")) || finishes(id)[0] || { key: "", name: "" };
const fileOf = id => { const k = finishOf(id).key; return k ? `finishes/${id}.${k}` : id; };
function setFinish(id, key) {
  chosen[id] = key; try { localStorage.setItem(FKEY, JSON.stringify(chosen)); } catch {}
  const im = document.querySelector(".sp-stage > img"); if (im && state.inst.id === id) { const n = new Image(); n.onload = () => { if (state.inst.id === id && finishOf(id).key === key) { im.src = n.src; agePlate(true); } }; n.src = plateSrc(id); if (G && G.slideImg) G.slideImg.setAttribute("href", `svg_plates/${fileOf(id)}.slide.svg`); }
  document.querySelectorAll(`img[data-inst="${id}"]`).forEach(i => i.src = thumb(id)); drawFinishes();
}
function drawFinishes() {
  const L = finishes(state.inst.id), cur = finishOf(state.inst.id), sp = INST_SPECS[state.inst.id] || {}, bar = $("stageSpecStrip"); bar.innerHTML = `<span class="sp-model"><strong>${sp.model || state.inst.name.toUpperCase()}</strong></span>`; if (L.length < 2) return;
  const box = el("span", "sp-fin", `<em>${cur.name}</em>`); L.forEach(f => { const b = el("button", f.key === cur.key ? "on" : ""); b.style.setProperty("--s", f.swatch); b.title = f.name; b.setAttribute("aria-label", "Finish: " + f.name); b.onmouseenter = () => box.firstChild.textContent = f.name; b.onmouseleave = () => box.firstChild.textContent = finishOf(state.inst.id).name; b.onclick = () => setFinish(state.inst.id, f.key); box.appendChild(b); }); bar.appendChild(box);
}
// grime and tarnish: some finishes come with it, and the Wear rack adds more
let ageNow = -1;
function agePlate(force) {
  const im = document.querySelector(".sp-stage > img"); if (!im) return; const v = Math.round(clamp(Math.max(finishOf(state.inst.id).grime || 0, (state.wear.age - .2) / .8), 0, 1) * 20) / 20; if (v === ageNow && !force) return; ageNow = v;
  if (v < .05) { im.style.filter = ""; return; } $("spAgeM").setAttribute("values", `0 0 0 0 .13  0 0 0 0 .085  0 0 0 0 .035  ${(1.9).toFixed(2)} 0 0 0 ${(-1.1 + v * .5).toFixed(2)}`); $("spAgeS").setAttribute("values", (1 - v * .3).toFixed(2)); im.style.filter = ""; void im.offsetWidth; im.style.filter = "url(#spAge)";
}

// ───────────────────────── menus: every instrument shown as itself
const plateSrc = id => `svg_plates/${fileOf(id)}${ART[id] && ART[id].slide ? ".body" : ""}.svg`;
const thumb = id => `svg_plates/thumbs/${fileOf(id).replace("finishes/", "")}.webp`;
const icon0 = getMiniInstIcon; getMiniInstIcon = inst => !ART[inst.id] ? icon0(inst) : `<img data-inst="${inst.id}" src="${thumb(inst.id)}" alt="" loading="lazy" draggable="false">`;
renderBrowserList = () => {
  const list = $("instList"), q = state.search.trim().toLowerCase(), hit = SCHEMA.filter(x => (state.famFilter === "all" || x.family === state.famFilter) && (!q || x.name.toLowerCase().includes(q) || x.family.includes(q)));
  $("instCountBadge").textContent = `${hit.length}/${SCHEMA.length}`; list.innerHTML = hit.length ? "" : `<p class="sp-none">No instrument matches “${q.replace(/[<&]/g, "")}”.</p>`;
  FAMS.forEach(f => {
    const items = hit.filter(x => x.family === f); if (!items.length) return; const sec = el("div", "", `<div class="fam-group-title" style="color:${metaOf(f).accent}"><span>${metaOf(f).label}</span><span class="sp-ct">${items.length}</span></div>`), grid = el("div", "sp-cards");
    items.forEach(inst => { const c = el("button", "sp-card" + (inst.id === state.inst.id ? " on" : ""), `${ART[inst.id] ? `<img data-inst="${inst.id}" src="${thumb(inst.id)}" alt="" loading="lazy">` : `<span class="sp-noart">${icon0(inst)}</span>`}<b>${inst.name}</b><small>${midiToName(inst.range[0])}–${midiToName(inst.range[1])}</small>`); c.style.setProperty("--c", metaOf(f).accent); c.onclick = () => { selectInstrument(inst); $("browserModal").classList.remove("open"); }; grid.appendChild(c); }); sec.appendChild(grid); list.appendChild(sec); });
};

// ───────────────────────── the stage: photoreal plate with controls on the instrument itself
let G = null;                                             // everything drawn over the current plate
const stage0 = renderDiegeticStage, plate0 = updateStagePlate; updateStagePlate = inst => { if (!ART[inst.id]) return plate0(inst); const w = $("stageSvgWrap"); w.classList.remove("has-plate"); $("stagePlateImg").removeAttribute("src"); };
const note = () => { const a = [...state.activeNotes]; return a.length ? a[a.length - 1] : null; };
const OPEN = { solo_violin: [76, 69, 62, 55], solo_viola: [69, 62, 55, 48], solo_cello: [57, 50, 43, 36], solo_bass: [43, 38, 33, 28], classical_guitar: [40, 45, 50, 55, 59, 64], guitar_arpeggios: [40, 45, 50, 55, 59, 64], imperial6: [23, 28, 33, 38, 43, 48], steel_guitar: [40, 45, 50, 55, 59, 64], twelve_string_guitar: [40, 45, 50, 55, 59, 64], banjo: [50, 55, 59, 62, 67], mandolin: [55, 62, 69, 76], sitar: [41, 48, 53, 55, 60, 65, 72], oud: [41, 45, 50, 55, 60, 65] };
const openStrings = (id, n) => OPEN[id] || (n === 5 ? [23, 28, 33, 38, 43] : n === 6 ? OPEN.imperial6 : [28, 33, 38, 43]);
const part = (name, x, y, w, h, at = {}) => sv("image", { href: `svg_plates/parts/${name}.svg`, x, y, width: w, height: h, ...at }, G.svg);

function tip(txt, x, y) { if (!txt) { G.tip.style.opacity = 0; return; } G.tip.innerHTML = txt; G.tip.style.left = x / 8 + "%"; G.tip.style.top = y / 3.2 + "%"; G.tip.style.opacity = 1; }
const toView = e => { const r = G.svg.getBoundingClientRect(); return [(e.clientX - r.left) / r.width * 800, (e.clientY - r.top) / r.height * 320]; };
function grab(node, down, move, up) {
  node.addEventListener("pointerdown", e => { if (e.button) return; e.preventDefault(); node.setPointerCapture(e.pointerId); const p0 = toView(e), s = down(p0, e) || {}; const mv = ev => move(toView(ev), p0, s, ev); node.addEventListener("pointermove", mv); const end = () => { node.removeEventListener("pointermove", mv); tip(); up && up(s); save(); }; node.addEventListener("pointerup", end, { once: true }); node.addEventListener("pointercancel", end, { once: true }); });
}
const read2 = (a, b) => [a, b].filter(Boolean).map(id => `<span>${nice(id)}</span> ${fmt(id, lane(id).out)}`).join("<br>");
// a two-way control floating on a part of the instrument: left/right is one parameter, up/down another
function orb(x, y, r, ix, iy, label) {
  if (G.view) { x = clamp(x, G.view[0] + r + 6, G.view[2] - r - 6); y = clamp(y, G.view[1] + r + 6, G.view[3] - r - 6); }
  ix = ix && has(ix) ? ix : null; iy = iy && has(iy) ? iy : null; if (!ix && !iy) return;
  const g = sv("g", { class: "sp-orb", transform: `translate(${x} ${y})` }, G.svg), hit = sv("circle", { r: r + 8, class: "hit" }, g); sv("circle", { r, class: "ring" }, g);
  if (ix) sv("path", { d: `M${-r} 0H${r}`, class: "ax" }, g); if (iy) sv("path", { d: `M0 ${-r}V${r}`, class: "ax" }, g); const dot = sv("circle", { r: 4.6, class: "dot" }, g);
  sv("title", {}, g).textContent = [label, ix && "left/right: " + longName(ix), iy && "up/down: " + longName(iy)].filter(Boolean).join("\n");
  g.addEventListener("pointerenter", () => tip(read2(ix, iy), x, y - r - 6)); g.addEventListener("pointerleave", () => G.busy || tip());
  grab(g, () => { G.busy = 1; select(ix || iy); return { a: ix && lane(ix).base, b: iy && lane(iy).base }; }, (p, p0, s) => { if (ix) setBase(ix, s.a + (p[0] - p0[0]) / (2 * r)); if (iy) setBase(iy, s.b - (p[1] - p0[1]) / (2 * r)); tip(read2(ix, iy), x, y - r - 6); }, () => { G.busy = 0; });
  G.upd.push(() => { const u = ix ? lane(ix).out - .5 : 0, v = iy ? lane(iy).out - .5 : 0; dot.setAttribute("cx", u * 2 * r * .9); dot.setAttribute("cy", -v * 2 * r * .9); });
}
function playHit(node, pitch) { grab(node, () => { const n = pitch() - state.transpose; noteOn(n); return { n }; }, () => {}, s => noteOff(s.n)); }

// a run of keys from one point to another: click, slide, and lamps on whatever is sounding
function keybed(p0, p1, lo, hi, wide = 18) {
  const at = n => { const u = clamp((n - lo) / (hi - lo), 0, 1); return [lerp(p0[0], p1[0], u), lerp(p0[1], p1[1], u)]; }, dx = p1[0] - p0[0], dy = p1[1] - p0[1], LL = dx * dx + dy * dy, n2k = p => Math.round(lerp(lo, hi, clamp(((p[0] - p0[0]) * dx + (p[1] - p0[1]) * dy) / LL, 0, 1)));
  const hit = sv("path", { d: `M${p0}L${p1}`, class: "sp-strhit" }, G.svg), go = (n, s) => { if (s.n === n) return; if (s.n !== undefined) noteOff(s.n); s.n = n; noteOn(n); }; hit.style.strokeWidth = wide; sv("title", {}, hit).textContent = "Play here: click, or slide across";
  grab(hit, p => { const s = {}; go(n2k(p) - state.transpose, s); return s; }, (p, q, s) => go(n2k(p) - state.transpose, s), s => noteOff(s.n));
  const lamps = [...Array(10)].map(() => sv("ellipse", { rx: 4.5, ry: 7, class: "sp-lamp" }, G.svg)); G.upd.push(() => { const A = [...state.activeNotes]; lamps.forEach((l, i) => { if (A[i] === undefined) { l.style.opacity = 0; return; } const [x, y] = at(A[i]); l.setAttribute("cx", x); l.setAttribute("cy", y); l.style.opacity = 1; }); });
}
// spots that light while their note sounds and can be struck; height within the spot is where it is struck
function spots(list, strike) {
  const heat = new Map(); for (const z of list) { const e = sv(z.d ? "path" : "ellipse", { class: "sp-spot", ...z.at }, G.svg); sv("title", {}, e).textContent = z.title || `Strike ${midiToName(z.n)}`; heat.set(z, 0);
    grab(e, p => { if (strike && has("strike_pos")) setParam("strike_pos", clamp(strike(p, z), 0, 1)); heat.set(z, 1); const s = { n: z.n - state.transpose, z }; noteOn(s.n); return s; }, (p, q, s) => { const o = list.find(k => k !== s.z && Math.abs(p[0] - k.x) < k.w && Math.abs(p[1] - k.y) < k.h); if (o) { noteOff(s.n); s.z = o; s.n = o.n - state.transpose; heat.set(o, 1); noteOn(s.n); } }, s => noteOff(s.n));
    G.upd.push((t, dt) => { let h = heat.get(z) * Math.exp(-dt * 3.4); if (state.activeNotes.has(z.n)) h = Math.max(h, .55); heat.set(z, h); e.style.fillOpacity = h * .6; e.style.strokeOpacity = h; }); }
}
const DRUM_P = { kick: ["kick_tune", "kick_damp"], snare: ["snare_tune", "snare_damp"], tom: ["tom_tune", "tom_damp"], cym: ["cymbal_tune", "cymbal_damp"] };
const STAGE = {
  strings(a, sec) {
    const wrap = G.svg; let x0 = a.bow_min_x, x1 = a.bow_max_x, k = sec ? a.scale : 1, tilt = sec ? a.tilt : 0;
    if (!sec) { const op = OPEN[state.inst.id], ln = a.strings.map(([ya, yb]) => sv("path", { class: "sp-str" }, wrap)), dot = sv("circle", { r: 6, class: "sp-finger" }, wrap);
      a.strings.forEach(([yn, yb], i) => { const h = sv("path", { d: `M${a.nut_x} ${yn}L${x0 - 12} ${lerp(yn, yb, (x0 - 12 - a.nut_x) / (a.bridge_x - a.nut_x))}`, class: "sp-strhit" }, wrap); sv("title", {}, h).textContent = `Play open ${midiToName(op[i])}`; playHit(h, () => op[i]); });
      G.upd.push(t => { const n = note(); let s = -1, fx = a.nut_x; if (n !== null) { s = op.findIndex(o => o <= n); if (s < 0) s = 3; fx = a.nut_x + (a.bridge_x - a.nut_x) * (1 - Math.pow(2, -Math.max(0, n - op[s]) / 12)); }
        ln.forEach((l, i) => { if (i !== s) { l.style.opacity = 0; return; } const [yn, yb] = a.strings[i], Y = x => lerp(yn, yb, (x - a.nut_x) / (a.bridge_x - a.nut_x)), m = (fx + a.bridge_x) / 2, A = 2 + Math.min(5, level * 40) ; l.style.opacity = .75; l.setAttribute("d", `M${fx} ${Y(fx)}Q${m} ${Y(m) - A} ${a.bridge_x} ${Y(a.bridge_x)}Q${m} ${Y(m) + A} ${fx} ${Y(fx)}Z`); });
        const on = s >= 0 && n > op[s]; dot.style.opacity = on ? 1 : 0; if (on) { dot.setAttribute("cx", fx + Math.sin(t / 30) * 2.2 * (lane("vibrato_depth").out)); dot.setAttribute("cy", lerp(...a.strings[s], (fx - a.nut_x) / (a.bridge_x - a.nut_x))); } }); }
    const sb = part("sordino", -20 * k, -60 * k, 40 * k, 120 * k, { class: "sp-part" }), sH = 62 * k / 120; sv("title", {}, sb).textContent = "Sordino: click to put it on or take it off";
    sb.addEventListener("pointerdown", () => { setParam("sordino", lane("sordino").out > .45 ? 0 : 1); select("sordino"); save(); });
    const b = part("bow", -20, -150, 40, 300, { class: "sp-part sp-bow" }); let stroke = 0, dir = 1, off = 0;
    grab(b, () => { select("bow_position"); return { a: lane("bow_position").base, b: lane("bow_pressure").base }; }, (p, p0, s) => { setBase("bow_position", s.a + (p[0] - p0[0]) / Math.max(30, x1 - x0)); setBase("bow_pressure", s.b + (p[1] - p0[1]) / 160); tip(read2("bow_position", "bow_pressure"), p[0], 60); });
    sv("title", {}, b).textContent = "Bow: left/right moves it from fingerboard to bridge, up/down sets its weight";
    G.upd.push((t, dt) => { const u = lane("bow_position").out, arco = lane("articulation").out < .25, n = note() !== null, sp = (.3 + lane("cc11").out) * 60; if (n && arco) { stroke += dir * dt * sp; if (Math.abs(stroke) > 58) { dir = -Math.sign(stroke); stroke = clamp(stroke, -58, 58); } if (lane("tremolo").out > .05) stroke += Math.sin(t / 22) * 2.4; } else stroke *= Math.exp(-dt * 2);
      off += ((arco ? 0 : 1) - off) * (1 - Math.exp(-dt * 7)); const bx = lerp(sec ? a.bow_min[0] : x0, sec ? a.bow_max[0] : x1, u), by = sec ? lerp(a.bow_min[1], a.bow_max[1], u) : a.string_y; b.setAttribute("transform", `translate(${bx} ${by}) rotate(${tilt}) translate(${off * 90 * k} ${stroke * k}) scale(${k * .98})`); b.style.opacity = 1 - off * .75;
      const on = lane("sordino").out > .45; sb.setAttribute("transform", `translate(${on ? a.bridge_x : sec ? 40 : a.body_x0 - 46} ${on ? a.bridge_y : 262}) rotate(${on ? tilt : 0}) scale(${on ? .62 : .55 / k})`); });
  },
  brass(a) {
    const d = a.bell_dir, ang = Math.atan2(d[1], d[0]) * 180 / Math.PI, up = Math.abs(d[1]) > .7, k = Math.min(1.25, a.bell_r / 60 * .95), R = a.bell_r;
    // only what stands proud of the rim can be seen
    const at = `translate(${a.bell_x} ${a.bell_y}) rotate(${ang})`, cp = sv("clipPath", { id: "spBell" }, sv("defs", {}, G.svg)); sv("path", { d: `M0 ${-R}A${R * .13} ${R} 0 0 0 0 ${R}H260V${-R}Z` }, cp);
    const mg = sv("g", { transform: at }, G.svg), cg = sv("g", { "clip-path": "url(#spBell)" }, mg), imgs = ["straight", "cup", "harmon"].map(n => sv("image", { href: `svg_plates/parts/${n}.svg`, x: -75, y: -60, width: 150, height: 120, class: "sp-mute" }, cg)); glow(a);
    G.upd.push(() => { const m = Math.round(lane("mute").out * 8), w = [0, 1, 2, 3, 3, 2, 2, 1, 1][m]; imgs.forEach((im, i) => { const on = w === i + 1; im.style.opacity = on ? 1 : 0; im.style.transform = `translateX(${(on ? 0 : 70) - (up ? 34 : 6)}px) scale(${k})`; }); });
    if (a.valves.length) { const vs = a.valves.map(([x, y, r]) => sv("circle", { cx: x, cy: y, r: r + 2.5, class: "sp-key" }, G.svg)), F = [0, 2, 1, 3, 6, 5, 7]; G.upd.push(() => { const n = note(); let m = 0; if (n !== null) { const hs = [0, 7, 12, 16, 19, 24, 28, 31, 36], base = G.low; let k = 0; k = hs.find(h => base + h >= n) ?? 36; m = F[clamp(base + k - n, 0, 6)] || 0; } vs.forEach((v, i) => v.classList.toggle("on", !!(m >> i & 1))); }); G.low = { bb_trumpet: 58, c_trumpet: 60, piccolo_trumpet: 70, bb_flugelhorn: 58, eb_flugelhorn: 63, french_horn_f: 53, french_horn_bb: 58, euphonium: 46, bass_tuba: 41, contrabass_tuba: 34 }[state.inst.id] || 58; }
    if (a.slide_x0) { // the outer slide is its own picture: it travels out to the seven positions, and can be played by dragging it
      const id = state.inst.id, ext = a.slide_ext || (a.slide_x1 - a.slide_x0) * .5, lo = { alto_trombone: 51, double_bass_trombone: 34 }[id] || 46, HS = [0, 7, 12, 16, 19, 24, 28, 31, 36];
      const g = sv("g", { class: "sp-tslide" }); G.svg.insertBefore(g, G.svg.firstChild); G.slideImg = ART[id].slide ? sv("image", { href: `svg_plates/${fileOf(id)}.slide.svg`, x: 0, y: 0, width: 800, height: 320 }, g) : null;
      const y0 = a.slide_y0 || a.slide_y - 27, y1 = a.slide_y1 || a.slide_y + 27, lab = sv("text", { class: "sp-tpos", x: a.slide_x1 - 70, y: y1 + 16 }, g), grip = sv("rect", { x: a.slide_x1 - 170, y: y0 - 8, width: 186, height: y1 - y0 + 16, rx: 10, class: "sp-hit sp-tgrip" }, g);
      sv("title", {}, grip).textContent = "Slide: drag out and in through the seven positions, up/down for the next harmonic";
      const posOf = n => { const k = HS.find(h => lo + h >= n) ?? 36; return { k, pos: clamp(lo + k - n, 0, 6) }; }; let D = 0, drag = null;
      const play = s => { const ki = clamp(drag.k + drag.dk, 0, HS.length - 1), n = lo + HS[ki] - Math.round(drag.D / ext * 6) - state.transpose; if (n === s.n) return; if (s.n !== null) noteOff(s.n); s.n = n; noteOn(n); };
      grab(grip, p => { const n0 = note(); drag = { k: HS.indexOf(n0 !== null ? posOf(n0).k : 12), dk: 0, D0: D, D }; const s = { n: null }; select(first("lip_tension", "air_support") || "lip_tension"); play(s); return s; }, (p, q, s) => { drag.D = clamp(drag.D0 + p[0] - q[0], 0, ext); drag.dk = Math.round((q[1] - p[1]) / 28); play(s); }, s => { if (s.n !== null) noteOff(s.n); drag = null; });
      G.upd.push((t, dt) => { const n = note(); let T = D; if (drag) T = drag.D; else if (n !== null) T = posOf(n).pos / 6 * ext; D = drag ? T : D + (T - D) * (1 - Math.exp(-dt * 13)); const vib = n !== null && has("vibrato_depth") ? Math.sin(t / 85) * lane("vibrato_depth").out * 4 : 0;
        g.setAttribute("transform", `translate(${(D + vib).toFixed(2)} 0)`); lab.textContent = "position " + (Math.round(D / ext * 6) + 1); g.style.setProperty("--on", n === null ? .45 : 1); });
    }
    orb(a.mouth_x + 16, a.mouth_y, 22, "lip_tension", "air_support", "Lips and air"); orb(a.bell_x - d[0] * R * 1.7, a.bell_y - d[1] * R * 1.15, 22, "mute_wah", state.inst.id.startsWith("french") ? "hand_stop" : "brassiness", "Bell");
  },
  winds(a, fl) {
    glow(a); const ks = a.keys.map(([x, y]) => sv("circle", { cx: x, cy: y, r: 8.5, class: "sp-key" }, G.svg)); G.upd.push(() => { const n = note(), c = n === null ? 0 : ks.length - Math.round(((n - state.inst.range[0]) % 12) / 11 * ks.length); ks.forEach((k, i) => k.classList.toggle("on", i < c)); });
    if (fl) { orb(a.mouth_x, a.mouth_y, 24, "jet_angle", "aperture", "Lips over the mouth hole"); orb(a.bell_x - 46, a.bell_y, 20, "formant", "overblow", "Bore"); } else { orb(clamp(a.mouth_x, 34, 766), clamp(a.mouth_y, 34, 286), 22, "embouchure", "reed_strength", "Mouthpiece and reed"); orb(clamp(a.bell_x, 34, 766), clamp(a.bell_y, 34, 286), 22, "formant_shift", "bell_mute", "Bell"); }
  },
  fretted(a) {
    const op = openStrings(state.inst.id, a.strings.length), hard = first("pluck_hardness", "finger_hardness"), ln = a.strings.map(([yb, yn], i) => { const l = sv("path", { class: "sp-str" }, G.svg), h = sv("path", { d: `M${a.bridge_x} ${yb}L${a.nut_x} ${yn}`, class: "sp-strhit" }, G.svg); sv("title", {}, h).textContent = `Play open ${midiToName(op[i])}`; playHit(h, () => op[i]); return l; }), dot = sv("circle", { r: 6, class: "sp-finger" }, G.svg);
    G.upd.push(() => { const n = note(); let s = -1, fx = a.nut_x; if (n !== null) { for (let i = 0; i < op.length; i++) if (op[i] <= n) s = i; if (s < 0) s = 0; fx = a.nut_x + (a.bridge_x - a.nut_x) * (1 - Math.pow(2, -Math.max(0, n - op[s]) / 12)); } ln.forEach((l, i) => { l.style.opacity = i === s ? .8 : 0; if (i !== s) return; const [yb, yn] = a.strings[i], Y = x => lerp(yb, yn, (x - a.bridge_x) / (a.nut_x - a.bridge_x)), m = (fx + a.bridge_x) / 2, A = 1.5 + Math.min(5, level * 40); l.setAttribute("d", `M${fx} ${Y(fx)}Q${m} ${Y(m) - A} ${a.bridge_x} ${Y(a.bridge_x)}Q${m} ${Y(m) + A} ${fx} ${Y(fx)}Z`); }); const on = s >= 0 && n > op[s]; dot.style.opacity = on ? 1 : 0; if (on) { dot.setAttribute("cx", fx); dot.setAttribute("cy", lerp(...a.strings[s], (fx - a.bridge_x) / (a.nut_x - a.bridge_x))); } });
    if (a.hole_x) orb(a.hole_x, a.string_y, a.hole_r * .8, "body_size", "body_resonance", "Body air"); (a.pickups || []).forEach(([x, y], i) => i || orb(x + (a.pickups.length > 1 ? (a.pickups[1][0] - x) / 2 : 0), a.string_y, 19, "pickup_blend", "pickup_height", "Pickups"));
    (a.knobs || []).slice(0, 4).forEach(([x, y, r], i) => { const id = ["volume", "tone", "eq_bass", "eq_treble"][i]; if (!has(id)) return; const g = sv("g", { class: "sp-pot" }, G.svg); sv("circle", { cx: x, cy: y, r: r + 7, class: "hit" }, g); const p = sv("path", {}, g); sv("title", {}, g).textContent = nice(id) + ": drag up or down"; grab(g, () => { select(id); return { a: lane(id).base }; }, (q, q0, s) => { setBase(id, s.a - (q[1] - q0[1]) / 90); tip(read2(id), x, y - 16); }); G.upd.push(() => { const v = lane(id).out, R = r + 3.5, T = u => (-225 + u * 270) * Math.PI / 180; p.setAttribute("d", `M${x + R * Math.cos(T(0))} ${y + R * Math.sin(T(0))}A${R} ${R} 0 ${v > .667 ? 1 : 0} 1 ${x + R * Math.cos(T(v + .003))} ${y + R * Math.sin(T(v + .003))}`); }); });
    const pk = part("plectrum", -16, -18, 32, 37, { class: "sp-part" }); sv("title", {}, pk).textContent = "Plucking point: left/right along the string, up/down for a harder or softer attack"; let jig = 0;
    grab(pk, () => { select("pluck_position"); return { a: lane("pluck_position").base, b: lane(hard).base }; }, (p, p0, s) => { setBase("pluck_position", s.a + (p[0] - p0[0]) / (a.pluck_max_x - a.pluck_min_x)); setBase(hard, s.b - (p[1] - p0[1]) / 140); tip(read2("pluck_position", hard), p[0], 96); });
    G.hit.push(() => jig = 1); G.upd.push((t, dt) => { jig *= Math.exp(-dt * 9); pk.setAttribute("transform", `translate(${lerp(a.pluck_min_x, a.pluck_max_x, lane("pluck_position").out)} ${Math.max(...a.strings.map(s => s[0])) + 13 - jig * 20}) rotate(${-14 * jig})`); });
  },
  harp(a) {
    const N = a.harp.length, dia = [0, 2, 4, 5, 7, 9, 11], lo = state.inst.range[0], pitches = []; for (let m = lo; pitches.length < N && m <= state.inst.range[1]; m++) if (dia.includes(m % 12)) pitches.push(m);
    const asc = a.harp[0][2] - a.harp[0][1] > a.harp[N - 1][2] - a.harp[N - 1][1] ? (i => i) : (i => N - 1 - i), pitch = i => pitches[Math.round(asc(i) / (N - 1) * (pitches.length - 1))];
    const ln = a.harp.map(([x, t, b]) => sv("path", { d: `M${x} ${t}V${b}`, class: "sp-hs" }, G.svg)), heat = new Float32Array(N), xs = a.harp.map(h => h[0]), L = Math.min(...xs), R = Math.max(...xs), hit = sv("path", { d: `M${a.harp.map(h => h[0] + " " + h[1]).join("L")}L${[...a.harp].reverse().map(h => h[0] + " " + h[2]).join("L")}Z`, class: "sp-hit" }, G.svg); sv("title", {}, hit).textContent = "Pluck a string, or sweep across for a glissando";
    const near = x => xs.reduce((b, v, i) => Math.abs(v - x) < Math.abs(xs[b] - x) ? i : b, 0), pluck = (i, s) => { if (s.i === i) return; if (s.n !== undefined) noteOff(s.n); s.i = i; s.n = pitch(i) - state.transpose; noteOn(s.n); heat[i] = 1; };
    grab(hit, p => { const s = {}; pluck(near(p[0]), s); return s; }, (p, p0, s) => pluck(near(p[0]), s), s => noteOff(s.n));
    G.upd.push((t, dt) => { const n = note(); ln.forEach((l, i) => { if (n !== null && pitch(i) === n) heat[i] = 1; heat[i] *= Math.exp(-dt * 2.2); l.style.opacity = heat[i]; }); }); const mid = a.harp[N >> 1]; orb(mid[0] + 12, mid[2] + 16, 17, "body_resonance", "sympathetic", "Soundboard"); orb(a.bridge_x - 110, 168, 22, "pluck_position", "finger_hardness", "Hand: plucking point and fingertip");
  },
  keys(a) {
    const [p0, p1] = a.keys_line, ep = has("bark"), [lo, hi] = { rhodes: [28, 100], wurlitzer: [33, 96], fortepiano: [29, 89] }[state.inst.id] || state.inst.range, at = n => { const u = clamp((n - lo) / (hi - lo), 0, 1); return [lerp(p0[0], p1[0], u), lerp(p0[1], p1[1], u)]; };
    const hit = sv("path", { d: `M${p0}L${p1}`, class: "sp-strhit", "stroke-width": 16 }, G.svg), n2k = p => Math.round(lerp(lo, hi, clamp((p[0] - p0[0]) / (p1[0] - p0[0]), 0, 1))), go = (n, s) => { if (s.n === n) return; if (s.n !== undefined) noteOff(s.n); s.n = n; noteOn(n); }; hit.style.strokeWidth = 18; sv("title", {}, hit).textContent = "Play the keys";
    grab(hit, p => { const s = {}; go(n2k(p) - state.transpose, s); return s; }, (p, q, s) => go(n2k(p) - state.transpose, s), s => noteOff(s.n));
    const lamps = [...Array(10)].map(() => sv("ellipse", { rx: 4.5, ry: 7, class: "sp-lamp" }, G.svg)); G.upd.push(() => { const A = [...state.activeNotes]; lamps.forEach((l, i) => { if (A[i] === undefined) { l.style.opacity = 0; return; } const [x, y] = at(A[i]); l.setAttribute("cx", x); l.setAttribute("cy", y); l.style.opacity = 1; }); });
    if (ep) { orb(a.hammer[0], a.hammer[1], 20, "pickup_position", "bark", "Tines and pickups"); orb(a.hammer[0] + 120, a.hammer[1] - 12, 18, "tremolo_rate", "tremolo_depth", "Tremolo"); }
    else { orb(a.hammer[0], a.hammer[1], 20, "strike_point", "hammer_hardness_mezzo", "Hammers"); const l = a.lid && a.lid[1]; if (l) orb(clamp(l[0], 40, 760), clamp(l[1], 34, 280), 18, "soundboard_size", "lid_position", "Lid: up opens it"); }
  },
  free(a) {
    const r = state.inst.range; if (a.vkeys) keybed(a.vkeys[0], a.vkeys[1], ...r, 48); else if (a.keys_line) keybed(...a.keys_line, ...(state.inst.id === "harmonica" ? r : [36, 96]), state.inst.id === "harmonica" ? 22 : 16);
    else spots([...Array(r[1] - r[0] + 1)].map((_, i) => { const x = a.buttons[0] - 26 + (i % 7) * 8.6, y = a.buttons[1] - 34 + Math.floor(i / 7) * 10.5 + (i % 7) * 3; return { n: r[0] + i, x, y, w: 4.4, h: 5, at: { cx: x, cy: y, rx: 4.4, ry: 5 } }; }));
    if (a.slide) orb(a.slide[0] + 30, a.slide[1], 17, "vibrato_rate", "vibrato_depth", "Slide hand"); orb(a.bellows[0], a.bellows[1] + (a.slide ? 58 : 0), 24, "air_noise", "bellows_shake", a.slide ? "Breath" : "Bellows"); orb(a.grille ? a.grille[0] : a.hammer[0], a.grille ? a.grille[1] : a.hammer[1], 20, "musette", "hand_wah", "Reeds and shutter");
  },
  organ(a) {
    const pipe = !!a.pipes; keybed(...a.keys_line, ...(pipe ? state.inst.range : [36, 96]), 14);
    if (pipe) { const P = [...a.pipes].sort((x, y) => (y[2] - y[1]) - (x[2] - x[1])), [lo, hi] = state.inst.range, L = P.map(([x, t, b]) => sv("path", { d: `M${x} ${t}V${b}`, class: "sp-hs sp-pipe" }, G.svg)), heat = new Float32Array(P.length); G.upd.push((t, dt) => { for (const n of state.activeNotes) heat[Math.round(clamp((n - lo) / (hi - lo), 0, 1) * (P.length - 1))] = 1; L.forEach((l, i) => { heat[i] *= Math.exp(-dt * 5); l.style.opacity = heat[i]; }); }); orb(400 - 150, 268, 19, "drawbar_fifth", "drawbar_sub", "Deep stops"); orb(400 + 150, 268, 19, "chiff", "drawbar_upper", "Bright stops"); return; }
    const bar = (id, p, lbl) => { const g = sv("g", { class: "sp-draw" }, G.svg), y0 = p[1] - 6; sv("rect", { x: p[0] - 8, y: y0 - 6, width: 16, height: 46, class: "hit" }, g); const k = sv("rect", { x: p[0] - 5, width: 10, height: 7, rx: 2 }, g), tx = sv("text", { x: p[0], y: y0 - 9 }, g); tx.textContent = lbl; sv("title", {}, g).textContent = longName(id) + ": pull down for more"; grab(g, () => { select(id); return { a: lane(id).base }; }, (q, q0, s) => { setBase(id, s.a + (q[1] - q0[1]) / 60); tip(read2(id), p[0], y0 - 16); }); G.upd.push(() => k.setAttribute("y", y0 + lane(id).out * 26)); };
    const [d0, d1] = a.drawbars, [e0, e1] = a.drawbars2, up = p => [p[0], p[1] - 62]; [["drawbar_sub", d0, "16'"], ["drawbar_fifth", d1, "5⅓'"], ["drawbar_fund", e0, "8'"], ["drawbar_upper", e1, "4'+"]].forEach(([i, p, l]) => bar(i, [p[0], p[1]], l)); orb(d0[0] - 92, d0[1] + 6, 19, "percussion", "key_click", "Percussion and contacts"); orb(e1[0] + 88, e1[1] + 2, 19, "drive", "rotary_mix", "Preamp and rotary speaker");
  },
  mallets(a) {
    if (a.keys_line) { keybed(...a.keys_line, 60, 108, 18); orb(a.hammer[0], a.hammer[1], 19, "mallet_hardness", "resonator", "Hammers and plates"); return; }
    if (a.bars) { const n0 = a.bars[0][0], n1 = a.bars[a.bars.length - 1][0]; spots([...a.bars].sort((x, y) => x[2] - y[2]).map(([n, x, y]) => { const u = (n - n0) / (n1 - n0), h = lerp(a.bar_h, a.bar_h1, u) * .92; return { n, x, y, w: a.bar_w, h, at: { cx: x, cy: y, rx: a.bar_w, ry: h } }; }), (p, z) => Math.abs(p[1] - z.y) / z.h); orb(a.resonator[0] + 60, a.resonator[1] + 12, 20, "damping", "resonator", "Resonator tubes"); if (has("motor_speed") && state.inst.id === "vibraphone") orb(a.motor[0] + 26, a.motor[1], 18, "motor_speed", "motor_depth", "Fan motor"); orb(a.bars[0][1] - 52, a.bars[0][2] - 70, 18, "bloom", "mallet_hardness", "Mallet head"); }
    else if (a.chimes) { spots(a.chimes.map(([n, x, t, b]) => ({ n, x, y: (t + b) / 2, w: 6, h: (b - t) / 2, at: { cx: x, cy: (t + b) / 2, rx: 6, ry: (b - t) / 2 } })), (p, z) => (p[1] - z.y + z.h) / (2 * z.h)); orb(a.damper[0], a.damper[1] + 208, 18, "bloom", "damping", "Damper pedal"); orb(a.hammer[0] + 20, a.hammer[1], 20, "strike_pos", "mallet_hardness", "Hammer"); }
    else { const r = state.inst.range, H = a.heads, N = state.inst.id === "bongos" ? { low: 60, high: 67 } : { low: 55, mid: 60, high: 64 }; spots(Object.entries(H).map(([k, [x, y, rx, ry]]) => ({ n: N[k], x, y, w: rx, h: ry, title: `${k} drum: the middle is round and full, the rim is bright`, at: { cx: x, cy: y, rx, ry } })), (p, z) => Math.hypot((p[0] - z.x) / z.w, (p[1] - z.y) / z.h)); orb(a.shell[0], a.shell[1], 20, "pitch_glide", "resonator", "Shell"); const m = H.mid || H.high; orb(m[0], a.shell[1], 18, "damping", "slap_amount", "Hand"); }
  },
  didge(a) {
    glow(a); const [x0, x1] = a.body, y = a.mid[1], hit = sv("path", { d: `M${x0 + 20} ${y}L${x1 - 30} ${y}`, class: "sp-strhit" }, G.svg); hit.style.strokeWidth = 46;
    sv("title", {}, hit).textContent = "Blow: hold to drone on the last key you played"; let lastDrone = null; G.upd.push(() => { const n = note(); if (n !== null && n < DIDGE_KEYS) lastDrone = n; }); playHit(hit, () => lastDrone || state.inst.range[0] + 6);
    orb(a.mouth_x + 34, a.mouth_y, 22, "lip_tension", "expression", "Lips and breath"); orb(a.mid[0] - 60, y, 26, "jaw", "tongue", "Mouth shape: jaw left/right, tongue up/down"); orb(a.bell_x - a.bell_r * 1.4, a.bell_y, 22, "voice_pitch", "voice", "Voice: pitch left/right, loudness up/down");
  },
  drums(a) {
    for (const [id, [x, y, rx, ry]] of Object.entries(a.pieces)) {
      const pid = { tom3: "tom2", floortom2: "floortom" }[id] || id, g = sv("g", { class: "sp-drum" }, G.svg), ring = sv("ellipse", { cx: x, cy: y, rx, ry }, g), cy = /crash|ride|hihat/.test(id), P = DRUM_P[id === "kick" || id === "snare" ? id : cy ? "cym" : "tom"]; let heat = 0;
      sv("title", {}, g).textContent = `${id.replace(/\d/, "").replace("floortom", "floor tom")}: click to hit (nearer the rim sounds like the edge), drag up/down to tune, left/right to damp`;
      grab(g, p => { const d = Math.min(1, Math.hypot((p[0] - x) / rx, (p[1] - y) / ry)); setParam("strike_pos", d); state.drumSelected = pid; triggerDrumPiece(pid); heat = 1; hitAll(.8, null); select(P[0]); return { a: lane(P[0]).base, b: lane(P[1]).base }; }, (p, q, s) => { if (Math.hypot(p[0] - q[0], p[1] - q[1]) < 5) return; setBase(P[0], s.a - (p[1] - q[1]) / 120); setBase(P[1], s.b + (p[0] - q[0]) / 160); tip(read2(...P), x, y - ry - 8); });
      G.drum[pid] = [...(G.drum[pid] || []), () => heat = 1]; G.upd.push((t, dt) => { heat *= Math.exp(-dt * (cy ? 2.2 : 6)); ring.style.strokeOpacity = .1 + heat * .9; ring.style.fillOpacity = heat * .3; ring.setAttribute("transform", cy ? `rotate(${Math.sin(t / 90) * heat * 5} ${x} ${y})` : `translate(0 ${heat * 1.2})`); });
    }
  } };
// hand drums and tuned metals: zones that light and can be struck like keys, a ripple where each stroke lands
function ripples(zs) {
  const R = [...Array(8)].map(() => sv("ellipse", { class: "sp-wave sp-ripple" }, G.svg)), born = []; let k = 0;
  G.hit.push(() => { const n = G.lastN; if (n === null || n === undefined || !zs.length) return; const z = zs.reduce((b, q) => Math.abs(q[0] - n) < Math.abs(b[0] - n) ? q : b); born[k++ % R.length] = { z, t: -1 }; });
  G.upd.push(t => R.forEach((r, i) => { const b = born[i]; if (!b) { r.style.opacity = 0; return; } if (b.t < 0) b.t = t; const u = (t - b.t) / 650; if (u > 1) { r.style.opacity = 0; return; } const [, x, y, w, h] = b.z; r.setAttribute("cx", x); r.setAttribute("cy", y); r.setAttribute("rx", w * (.25 + u * .95)); r.setAttribute("ry", h * (.25 + u * .95)); r.style.opacity = (1 - u) * .95; r.style.strokeWidth = 2.4 * (1 - u) + .4; }));
}
STAGE.zones = a => {
  const Z = a.zones || [];
  if (Z.length) spots(Z.map(([n, x, y, w, h]) => ({ n, x, y, w, h, at: { cx: x, cy: y, rx: w, ry: h }, title: `Strike ${midiToName(n)}` })), (p, z) => Math.hypot((p[0] - z.x) / z.w, (p[1] - z.y) / z.h));
  if (a.keys_line) keybed(a.keys_line[0], a.keys_line[1], ...state.inst.range, a.kw || 18);
  ripples(a.hitzones || Z);
};
// bagpipes: the bag swells while it is played and with every breath, air leaves the drones, the chanter fingers its holes
STAGE.pipes = a => {
  const cp = sv("clipPath", { id: "spBag" }, sv("defs", {}, G.svg)); sv("path", { d: "M" + a.bag.map(p => p.join(" ")).join("L") + "Z" }, cp);
  const bag = sv("g", { "clip-path": "url(#spBag)" }, G.svg); sv("image", { href: `svg_plates/${fileOf(state.inst.id)}.svg`, x: 0, y: 0, width: 800, height: 320 }, bag);
  const hit = sv("path", { d: "M" + a.bag.map(p => p.join(" ")).join("L") + "Z", class: "sp-hit" }, G.svg); sv("title", {}, hit).textContent = "Squeeze the bag: hold to sound the last note"; playHit(hit, () => state.activeNote || state.inst.range[0] + 7);
  let inf = .2; const [cx, cy] = a.bag_c;
  G.upd.push((t, dt) => { const on = state.activeNotes.size > 0; inf += ((on ? 1 : .2) - inf) * (1 - Math.exp(-dt * (on ? 2.4 : .5))); const br = on ? Math.pow(Math.max(0, Math.sin(t / 2600 * 2 * Math.PI)), 6) : 0, s = 1 + .03 * inf + .014 * br + .003 * Math.sin(t / 130) * inf; bag.setAttribute("transform", `translate(${cx} ${cy}) scale(${s} ${1 + (s - 1) * 1.6}) translate(${-cx} ${-cy})`); });
  const air = []; a.drones.forEach(([x, y, dx, dy, r], j) => { for (let i = 0; i < 8; i++) air.push({ e: sv("circle", { class: "sp-air" }, G.svg), x, y, dx, dy, r, ph: i / 8 + j * .17 }); });
  G.upd.push(t => { const on = state.activeNotes.size ? .45 + Math.min(.55, level * 8) : 0; air.forEach(p => { const u = (t / 1150 + p.ph) % 1, sw = Math.sin(t / 240 + p.ph * 9) * 7 * u, px = p.x + p.dx * u * 78 - p.dy * sw, py = p.y + p.dy * u * 78 + p.dx * sw; p.e.setAttribute("cx", px); p.e.setAttribute("cy", py); p.e.setAttribute("r", p.r * (.3 + u * 1.2)); p.e.style.opacity = on * (1 - u) * .5; }); });
  glow(a); keybed(a.chanter[0], a.chanter[1], ...state.inst.range, 16);
  const ks = a.keys.map(([x, y]) => sv("circle", { cx: x, cy: y, r: 4.8, class: "sp-key" }, G.svg)); G.upd.push(() => { const n = note(), c = n === null ? 0 : ks.length - Math.round(((n - state.inst.range[0]) % 12) / 11 * ks.length); ks.forEach((k, i) => k.classList.toggle("on", n !== null && i < c)); });
  orb(a.mouth_x + 26, a.mouth_y + 40, 18, "drone_level", "breath", "Blowpipe: drones left/right, breath up/down");
};
// didgeridoo performance keys (engine: MIDI 60 and up) as pads, and the same keys by OSC
const DIDGE_KEYS = 60, DIDGE_CALL = { warble: 72, whistle: 74, yips: 76, squeal: 77, chirps: 79, whoops: 81 }, DIDGE_REF = { warble: 84, whistle: 86, yips: 88, squeal: 89, chirps: 91, whoops: 93 };
const DIDGE_GEST = { accent: 60, double: 61, wa: 62, huff: 63, ee: 64, oo: 65, sniff: 66, ah: 67, hum: 68, growl: 69, scoop: 70, toot: 71 };
const keyDown = (k, v) => noteOn(k - state.transpose, v ?? state.meters.velocity), keyUp = k => noteOff(k - state.transpose);
function didgePads() {
  const bar = el("div", "sp-padbar"), grp = t => { const g = el("div", "sp-padgrp"); g.appendChild(el("span", "sp-padlab", t)); bar.appendChild(g); return g; }; let q = grp("Calls");
  const pad = (label, k, tip) => { const b = el("button", "sp-chip sp-pad", label); b.title = `${tip} (${midiToName(k)})`; let down = false; b.onpointerdown = e => { e.preventDefault(); down = true; b.setPointerCapture(e.pointerId); keyDown(k); }; b.onpointerup = b.onpointercancel = () => { if (down) { down = false; keyUp(k); } }; q.appendChild(b); G.upd.push(() => b.classList.toggle("on", state.activeNotes.has(k))); };
  for (const [n, k] of Object.entries(DIDGE_CALL)) pad(n[0].toUpperCase() + n.slice(1), k, "Falsetto call over the drone: hold for as long as it lasts");
  pad("Ref 1", DIDGE_REF.warble, "The whole warble of reference 1, as recorded"); q = grp("Mouth");
  for (const n of ["wa", "ee", "oo", "ah", "growl", "huff"]) pad(n[0].toUpperCase() + n.slice(1), DIDGE_GEST[n], "Mouth gesture");
  const m = el("button", "sp-chip", "Match recordings"); m.title = "Phone-recording character, steady breath (no automatic calls): drone C#2 for reference 1, F#2 for 2-6, then play the call pads"; m.onclick = () => { setParam("recorded", 1); setParam("breath_pattern", 0); setParam("falsetto_pitch", .5); select("recorded"); save(); }; grp("").appendChild(m); $("diegeticStage").appendChild(bar);
}
const OSC_HOLD = { call: 3.2, ref: 6, gesture: .3 };
function oscDispatch({ a, v = [] }) {
  const p = a.split("/").filter(Boolean); if (p[0] !== "pms") return; const n0 = v[0], vel = x => x == null ? state.meters.velocity : x > 1 ? x / 127 : x;
  const hold = (k, x, sec) => { keyDown(k, vel(x)); setTimeout(() => keyUp(k), 1000 * sec); };
  switch (p[1]) {
    case "midi": return handleMidiMessage({ data: v.map(x => x | 0) });
    case "note": return v[1] === 0 ? keyUp(n0 | 0) : keyDown(n0 | 0, vel(v[1]));
    case "noteoff": return keyUp(n0 | 0);
    case "cc": return handleMidiMessage({ data: [0xB0, n0 | 0, v[1] > 1 ? v[1] | 0 : Math.round((v[1] || 0) * 127)] });
    case "bend": { const b = Math.round(clamp(n0 || 0, -1, 1) * 8191 + 8192); return handleMidiMessage({ data: [0xE0, b & 127, b >> 7] }); }
    case "param": return p[2] && has(p[2]) && setParam(p[2], clamp(+n0, 0, 1));
    case "instrument": { const i = SCHEMA.find(x => x.id === n0); return i && selectInstrument(i); }
    case "didge": {
      const t = p[2], name = p[3];
      if (t === "drone") return name === "off" ? keyUp(n0 | 0) : keyDown(n0 | 0, vel(v[1]));
      if (t === "pattern") return setParam("breath_pattern", typeof n0 === "number" ? clamp(n0, 0, 21) / 21 : 0);
      if (t === "match") return setParam("recorded", 1), setParam("breath_pattern", 0), setParam("falsetto_pitch", .5);
      const k = { call: DIDGE_CALL, ref: DIDGE_REF, gesture: DIDGE_GEST }[t]?.[name]; if (k) hold(k, n0, v[1] ?? OSC_HOLD[t]);
    }
  }
}
if (/^https?:/.test(location.protocol)) fetch("api/health").then(r => r.ok && r.json()).then(h => { if (h && h.osc) new EventSource("api/osc").onmessage = e => { try { oscDispatch(JSON.parse(e.data)); } catch { /* a malformed message is dropped */ } }; }).catch(() => {});
// sound leaving a bell
function glow(a) { const g = [0, 1, 2].map(() => sv("circle", { class: "sp-wave", cx: a.bell_x, cy: a.bell_y }, G.svg)), r = Math.max(16, a.bell_r); G.upd.push(t => g.forEach((c, i) => { const u = (t / 900 + i / 3) % 1; c.setAttribute("r", r * (.5 + u * 1.5)); c.setAttribute("cx", a.bell_x + a.bell_dir[0] * r * u * 1.4); c.setAttribute("cy", a.bell_y + a.bell_dir[1] * r * u * 1.4); c.style.opacity = Math.min(1, level * 9) * (1 - u) * .5; })); }

// the window takes the shape that shows the instrument largest; tall ones get a tall window with the playing styles either side
function fitStage() {
  const id = state.inst.id, art = ART[id]; if (!art || !art.box || !G || !G.svg) return; let [x, y, w, h] = art.box; if (art.slide && !document.body.classList.contains("sp-tall")) w += art.anchor.slide_ext * .35; const wide = document.querySelector(".center-col").clientWidth, cl = document.body.classList;
  const tw = wide - 2 * (wide > 860 ? 258 : 226), tall = innerWidth > 1180 && tw > 250 && Math.min(tw / (w + 24), 462 / (h + 24)) > 1.2 * Math.min((wide - 284) / (w + 40), (wide - 284) / 2.5 / (h + 16)); cl.toggle("sp-tall", tall);
  const box = $("stageSvgWrap"), W = box.clientWidth, H = box.clientHeight, st = document.querySelector(".sp-stage"); if (!W || !H || !st) return;
  const str = state.inst.family === "strings", px = tall ? 26 : 44, k = Math.min(W / (w + px), H / ((str ? Math.max(h, 296) : h) + (tall ? 22 : 12)), 1.9), cx = x + w / 2, cy = str ? 160 : y + h / 2;
  Object.assign(st.style, { width: 800 * k + "px", height: 320 * k + "px", left: W / 2 - cx * k + "px", top: H / 2 - cy * k + "px" }); G.view = [cx - W / 2 / k, cy - H / 2 / k, cx + W / 2 / k, cy + H / 2 / k];
}
renderDiegeticStage = () => {
  const inst = state.inst; if (G && G.id === inst.id) return; const host = $("stageSvgContainer"), f = inst.family;
  document.body.classList.toggle("sp-tbone", !!(ART[inst.id] && ART[inst.id].slide)); if (!ART[inst.id]) { document.body.classList.remove("sp-tall"); host.innerHTML = ""; G = { id: inst.id, upd: [], hit: [], drum: {} }; plate0(inst); try { stage0(); } catch { /* the page has no drawing for it either */ } return; }
  $("stageSvgWrap").classList.remove("has-plate"); $("stagePlateImg").removeAttribute("src"); const a = ART[inst.id].anchor;
  host.innerHTML = `<div class="sp-stage"><img src="${plateSrc(inst.id)}" alt="${inst.name}" draggable="false"><svg viewBox="0 0 800 320" preserveAspectRatio="xMidYMid meet"></svg><div class="sp-tip"></div></div>`;
  G = { id: inst.id, svg: host.querySelector("svg"), tip: host.querySelector(".sp-tip"), upd: [], hit: [], drum: {} }; fitStage(); agePlate(true);
  if (state.inst.id === "bagpipes" && a.bag) STAGE.pipes(a); else if (a.zones || a.hitzones) STAGE.zones(a); else if (f === "historic_keys" && a.keys_line) STAGE.keys(a); else if (f === "historic_keys" && a.bars) STAGE.mallets(a); else if (f === "strings") STAGE.strings(a, !!a.seats); else if (f === "brass") STAGE.brass(a); else if (f === "reeds" || f === "flutes") STAGE.winds(a, f === "flutes"); else if (f === "pianos") STAGE.keys(a); else if (f === "drums") STAGE.drums(a); else if (f === "freereeds") STAGE.free(a); else if (f === "organs") STAGE.organ(a); else if (f === "mallets") STAGE.mallets(a); else if (f === "didgeridoo") STAGE.didge(a); else if (a.harp) STAGE.harp(a); else if (a.strings) STAGE.fretted(a);
  $("stageFamilyTag").textContent = metaOf(f).label.toUpperCase(); drawFinishes();
  const q = $("stageQuickControls"); q.innerHTML = ""; const opt = f === "brass" ? ["mute", [["Open", 0], ["Straight", 1 / 8], ["Cup", 2 / 8], ["Harmon", 3 / 8], ["Bucket", 5 / 8], ["Plunger", 6 / 8]]] : f === "strings" ? ["sordino", [["Open", 0], ["Sordino", 1]]] : f === "didgeridoo" ? ["toot", [["Drone", 0], ["Toot", 1]]] : inst.id === "tonewheel_organ" ? ["rotary_speed", [["Brake", 0], ["Slow", .3], ["Fast", 1]]] : f === "freereeds" && inst.id !== "harmonica" ? ["register", [["Low", 0], ["Middle", 1 / 3], ["Musette", 2 / 3], ["Full", 1]]] : has("sustain_pedal") ? ["sustain_pedal", [["Pedal up", 0], ["Pedal down", 1]]] : null;
  document.querySelectorAll(".sp-padbar").forEach(e => e.remove()); if (f === "didgeridoo") didgePads();
  if (opt) opt[1].forEach(([n, v]) => { const b = el("button", "sp-chip", n); b.onclick = () => { setParam(opt[0], v); select(opt[0]); save(); }; q.appendChild(b); G.upd.push(() => b.classList.toggle("on", Math.abs(lane(opt[0]).out - v) < .06)); });
};
const hitAll = (v, n) => { if (G) G.lastN = n; envStage = 1; src.vel = v; if (n !== null) src.key = clamp((n - 60) / 36, -1, 1); G && G.hit.forEach(f => f()); };
const on0 = noteOn, off0 = noteOff, dr0 = triggerDrumPiece;
// the very first note waits for the engine instead of sounding on the page's placeholder tone
const waiting = new Set(), began = { t: 0 };
const waking = () => !wasmWorkletReady && location.protocol !== "file:" && (!began.t || performance.now() - began.t < 3000);
noteOn = (n, v = state.meters.velocity) => {
  if (waking()) { ensureAudio(); began.t ||= performance.now(); waiting.add(n); const go = () => { if (!waiting.has(n)) return; if (waking()) return setTimeout(go, 25); waiting.delete(n); hitAll(v, n); on0(n, v); }; go(); return; }
  hitAll(v, n); on0(n, v);
};
for (const ev of ["pointerdown", "keydown"]) addEventListener(ev, () => { began.t ||= performance.now(); ensureAudio(); }, { once: true, capture: true });
noteOff = (n, r) => { if (waiting.delete(n)) return; off0(n, r); if (!state.activeNotes.size) envStage = 0; };
triggerDrumPiece = p => { dr0(p); hitAll(state.meters.velocity, null); setTimeout(() => envStage = state.activeNotes.size ? envStage : 0, 140); if (G && G.drum[p]) G.drum[p].forEach(f => f()); };

// ───────────────────────── viewport: the engine's real waveform and partials once it is sounding
const view0 = drawPhysicsViewport;
let eqKey = "";
drawPhysicsViewport = () => {
  const k = state.eqBands.map(b => b.gain.toFixed(2)).join(); if (eqKey && k !== eqKey) { eqTouched = true; setEq(); } eqKey = k;
  if (state.vpTab === "eq" || state.mode === "ensemble") return view0();
  const { ctx: g, w, h } = sizeCanvas($("physicsCanvas")); g.clearRect(0, 0, w, h); g.strokeStyle = "rgba(200,215,240,.06)"; g.lineWidth = 1; for (let i = 1; i < 12; i++) { g.beginPath(); g.moveTo(i * w / 12, 0); g.lineTo(i * w / 12, h); g.stroke(); } for (let i = 1; i < 4; i++) { g.beginPath(); g.moveTo(0, i * h / 4); g.lineTo(w, i * h / 4); g.stroke(); }
  const live = scope && level > 1e-4, f0 = midiToFreq(state.activeNote), rd = $("scopeReadout");
  if (live) scope.getFloatFrequencyData(spec8);
  const hz = live ? audioCtx.sampleRate / 4096 : 1;
  if (state.vpTab === "harmonics") {
    const n = 16, bw = (w - 40) / n; for (let i = 0; i < n; i++) { let db = -100; if (live) { const c = Math.round(f0 * (i + 1) / hz); for (let j = c - 2; j <= c + 2; j++) if (j > 0 && j < 2048) db = Math.max(db, spec8[j]); } const v = clamp((db + 92) / 70, .015, 1), x = 20 + i * bw, y = h - 20 - v * (h - 56), gr = g.createLinearGradient(0, y, 0, h - 20); gr.addColorStop(0, AC2); gr.addColorStop(1, `rgba(${ARGB},.12)`); g.fillStyle = gr; rr(g, x + 5, y, bw - 10, h - 20 - y, 2); g.fill(); g.fillStyle = "rgba(200,215,240,.6)"; g.font = "9px ui-monospace,Menlo,monospace"; g.textAlign = "center"; g.fillText(i + 1, x + bw / 2, h - 7); }
    if (rd) rd.textContent = live ? "partials, measured" : "play a note"; return;
  }
  if (live) { g.beginPath(); g.moveTo(0, h); for (let x = 0; x <= w; x += 2) { const f = 40 * Math.pow(400, x / w), j = clamp(Math.round(f / hz), 1, 2047); g.lineTo(x, h - clamp((spec8[j] + 100) / 80, 0, 1) * (h - 34)); } g.lineTo(w, h); g.closePath(); const gr = g.createLinearGradient(0, 30, 0, h); gr.addColorStop(0, `rgba(${ARGB},.34)`); gr.addColorStop(1, `rgba(${ARGB},.02)`); g.fillStyle = gr; g.fill(); }
  g.beginPath(); if (live) { let s = 0; for (let i = 1; i < 2000; i++) if (wave[i - 1] <= 0 && wave[i] > 0) { s = i; break; } const span = Math.round(clamp(audioCtx.sampleRate / f0 * 5, 300, 2000)); let pk = .02; for (let i = s; i < s + span; i++) pk = Math.max(pk, Math.abs(wave[i])); const A = (h / 2 - 22) * Math.min(1, .35 + pk * 1.6) / pk; for (let x = 0; x <= w; x++) g.lineTo(x, h * .54 - (wave[s + Math.floor(x / w * span)] || 0) * A); } else { g.moveTo(0, h * .54); g.lineTo(w, h * .54); }
  g.strokeStyle = AC2; g.lineWidth = 1.8; g.shadowColor = AC; g.shadowBlur = 12; g.stroke(); g.shadowBlur = 0; if (rd) rd.textContent = live ? `${f0.toFixed(1)} Hz · ${(20 * Math.log10(level + 1e-6)).toFixed(0)} dB` : "ready";
};

// ───────────────────────── per-instrument memory
const KEY = "pms-studio-plus-1", store = (() => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } })(); let saveT = 0, loading = false;
function save() { if (loading) return; clearTimeout(saveT); saveT = setTimeout(() => { const L = {}; for (const l of lanes.values()) if (shaped(l) || Math.abs(l.base - uncurve(l, defaultOf(l.id))) > .002) L[l.id] = { b: +l.base.toFixed(4), lo: l.min, hi: l.max, c: l.bend, s: l.smooth, m: l.mode, x: l.mods, lp: l.loop ? l.loop.map(v => +v.toFixed(3)) : undefined }; store[state.inst.id] = { lanes: L, strips: strips.map(s => s.id), rack: structuredClone(rack), pad: state.articIdx }; try { localStorage.setItem(KEY, JSON.stringify(store)); } catch {} }, 250); }
function load() {
  const m = store[state.inst.id]; lanes = new Map(); rack = RACK0(); const b = bankFor(), ids = m && m.strips && m.strips.length === strips.length && m.strips.every(i => i === "pitch" || i === "velocity" || i === "cc11" || has(i)) ? m.strips : null;
  if (m) { Object.assign(rack, structuredClone(m.rack || {})); state.articIdx = m.pad || 0; for (const [id, v] of Object.entries(m.lanes || {})) { if (!has(id) && !["pitch", "velocity", "cc11"].includes(id)) continue; const L = lane(id); Object.assign(L, { base: id === "pitch" ? .5 : v.b ?? defaultOf(id), min: v.lo, max: v.hi, bend: v.c, smooth: v.s, mode: v.m, mods: { ...v.x }, loop: v.lp || null }); L.out = curve(L, L.base); L.sent = -1; } }
  const want = [...b.left, ...b.bank, ...b.right]; while (want.length < strips.length) want.splice(want.length - 2, 0, state.inst.pro.find(p => !want.includes(p.id)).id); strips.forEach((s, i) => assign(s, ids ? ids[i] : want[i])); selected = null; I.for = null; select(strips[2].id); TILES.forEach(t => t.paint());
}
initParamsForInstrument = inst => {
  state.params = {}; inst.pro.forEach(p => state.params[p.id] = defaultOf(p.id));
  const fm = metaOf(inst.family); state.harmonics = [...fm.harmonics]; state.env = { ...fm.env }; state.articIdx = 0; state.mic.x = state.params.angle ?? .5; state.mic.y = 1 - (state.params.room ?? state.params.reverb ?? .5) * .78; readTheme(); loading = true; load(); loading = false;
};
$("resetBtn").addEventListener("click", () => { delete store[state.inst.id]; }, true);

// ───────────────────────── put it together
(function assemble() {
  const n = SCHEMA.length, swap = e => { if (e) for (const t of [...e.childNodes]) if (t.nodeType === 3) t.data = t.data.replace(/61/g, n); }; document.querySelectorAll("#sidebarToggleBtn span, .modal-title span").forEach(swap); for (const i of ["sidebarSearch", "instSearch"]) $(i).placeholder = $(i).placeholder.replace("61", n);
  document.body.classList.add("sp"); const [lc, rc] = document.querySelectorAll(".meter-col"); lc.innerHTML = rc.innerHTML = "";
  const view = document.querySelector(".physics-viewport"), top = el("section", "sp-top"); view.before(top); const mods = el("div", "sp-rack"); top.append(view, mods); buildRack(mods); const wt = document.querySelector('[data-vp="wave"]'); if (wt) wt.textContent = "Scope"; const ht = document.querySelector('[data-vp="harmonics"]'); if (ht) ht.textContent = "Partials"; const et = document.querySelector('[data-vp="eq"]'); if (et) et.textContent = "EQ"; const pr = $("vpPresets"); if (pr) pr.style.display = "none";
  const deck = document.querySelector(".lower-deck"), pads = $("articPads"), bank = el("div", "sp-bank"), ins = el("div", "sp-insp"); $("easyKnobsGrid").style.display = "none"; pads.className = "sp-pads"; deck.before(pads); deck.className = "sp-deck"; deck.append(bank, ins);
  const b = bankFor(), hosts = [...b.left.map(i => [i, lc, 1]), ...b.bank.map(i => [i, bank, 0]), ...b.right.map(i => [i, rc, 1])]; strips = hosts.map(([i, h, big]) => { const s = makeStrip(i, !!big); h.appendChild(s.el); return s; }); buildInspector(ins);
  const c = sv("svg", { id: "spCable" }, document.body); sv("path", { fill: "none", "stroke-width": 3, "stroke-linecap": "round" }, c);
})();

{ const d = el("div"); d.innerHTML = `<svg width="0" height="0" style="position:absolute"><filter id="spAge" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB"><feColorMatrix in="SourceGraphic" type="saturate" values=".8" id="spAgeS" result="g"/><feTurbulence type="fractalNoise" baseFrequency=".05 .07" numOctaves="5" seed="11"/><feColorMatrix id="spAgeM" values="0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0 0"/><feComposite operator="in" in2="SourceAlpha" result="d"/><feBlend mode="multiply" in="d" in2="g"/></filter></svg>`; document.body.appendChild(d.firstChild); }
new ResizeObserver(() => { const t = document.body.classList.contains("sp-tall"); fitStage(); if (t !== document.body.classList.contains("sp-tall")) renderArticPads(); }).observe(document.querySelector(".center-col"));
let last = performance.now();
function frame(now) {
  requestAnimationFrame(frame); const dt = clamp((now - last) / 1000, 0, .05); last = now; tick(dt, now); state.vuLevel = scope ? clamp(level * 3.2, .02, 1) : state.vuLevel;
  if (micDirty) { micDirty = false; drawMicPad(); }
  if (state.mode !== "ensemble") { for (const s of strips) drawStrip(s, now); drawInspector(); drawRack(); if (G) for (const u of G.upd) u(now, dt); if (state.mode === "pro") for (const [id] of knobs) { const L = lanes.get(id); if (dirtyPro.has(id) || (L && modded(L))) paintKnob(id); } dirtyPro.clear(); }
  if (wasmWorkletReady) { const n = midiToName(state.activeNote), T = $("scopeNoteTag"), A = $("audioStatus"); if (T.textContent !== n) T.textContent = n; if (!/^● Live/.test(A.textContent)) { A.textContent = "● Live engine"; A.title = "Rust engine running in the browser at " + audioCtx.sampleRate + " Hz"; } }
  agePlate(); const a = state.wear.age; if (wearSent !== a && wearSent !== null) sendWasmMsg({ type: "cc", cc: 102, value: Math.round(a * 127) }); wearSent = a;
}
let wearSent = null;
// a hidden tab stops animation frames; keep modulation breathing there
setInterval(() => { const n = performance.now(); if (document.hidden && n - last > 60) { const dt = Math.min(.1, (n - last) / 1000); last = n; tick(dt, n); } }, 50);
G = null; selectInstrument(state.inst); requestAnimationFrame(frame);
window.STUDIO_PLUS.debug = { lane, setBase, setMod, select, src, strips: () => strips, level: () => level };
})();
