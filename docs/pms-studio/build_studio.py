#!/usr/bin/env python3
"""Build self-contained PMS: Physical Modeling Synth adaptive Studio UI (docs/pms-studio/index.html)."""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(HERE, "schema.json")
OUT_PATH = os.path.join(HERE, "index.html")

with open(SCHEMA_PATH, "r") as f:
    schema_json = f.read().strip()

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>PMS — Physical Modeling Synth · SYMP / Moan Studio</title>
<style>
  :root {
    --bg: #0b0e14;
    --panel: #131824;
    --panel2: #192132;
    --border: #263148;
    --text: #e6edf7;
    --muted: #8b9bb8;
    --accent: #38bdf8;
    --accent2: #a855f7;
    --gold: #f59e0b;
    --green: #10b981;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    background: radial-gradient(circle at top right, #161f33 0%, var(--bg) 55%);
    color: var(--text);
    font-family: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
    min-height: 100vh;
    display: flex;
    flex-direction: column;
  }
  header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 14px 22px;
    border-bottom: 1px solid var(--border);
    background: rgba(11, 14, 20, 0.9);
    backdrop-filter: blur(10px);
    position: sticky;
    top: 0;
    z-index: 20;
    gap: 16px;
    flex-wrap: wrap;
  }
  .brand { display: flex; align-items: center; gap: 12px; }
  .logo {
    width: 36px; height: 36px; border-radius: 10px;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    display: grid; place-items: center; font-weight: 800; font-size: 14px; color: #05070c;
    box-shadow: 0 0 20px rgba(56, 189, 248, 0.35);
  }
  .brand h1 { margin: 0; font-size: 16px; letter-spacing: 0.04em; }
  .brand small { color: var(--muted); font-size: 11px; display: block; }
  .mode-bar { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .pill {
    background: var(--panel2); border: 1px solid var(--border); color: var(--text);
    padding: 7px 14px; border-radius: 999px; cursor: pointer; font-size: 12px; font-weight: 600;
    transition: all .15s;
  }
  .pill:hover { border-color: var(--accent); }
  .pill.active {
    background: linear-gradient(135deg, rgba(56,189,248,.22), rgba(168,85,247,.22));
    border-color: var(--accent); color: #fff;
  }
  .shell {
    display: grid;
    grid-template-columns: 270px 1fr 310px;
    gap: 16px;
    padding: 16px 20px 24px;
    flex: 1;
  }
  @media (max-width: 1180px) { .shell { grid-template-columns: 240px 1fr; } .right-col { grid-column: 1 / -1; } }
  @media (max-width: 780px) { .shell { grid-template-columns: 1fr; } }
  .card {
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 14px; display: flex; flex-direction: column; gap: 12px;
  }
  .card h2 {
    margin: 0; font-size: 12px; text-transform: uppercase; letter-spacing: 0.09em; color: var(--muted);
    display: flex; justify-content: space-between; align-items: center;
  }
  .search {
    width: 100%; background: var(--bg); border: 1px solid var(--border); color: var(--text);
    padding: 8px 10px; border-radius: 8px; font-size: 12px;
  }
  .fam-tabs { display: flex; flex-wrap: wrap; gap: 5px; }
  .fam-btn {
    background: var(--bg); border: 1px solid var(--border); color: var(--muted);
    padding: 4px 8px; border-radius: 6px; font-size: 11px; cursor: pointer; text-transform: capitalize;
  }
  .fam-btn.active { border-color: var(--accent); color: #fff; background: rgba(56,189,248,.14); }
  .inst-list {
    overflow-y: auto; max-height: 540px; display: flex; flex-direction: column; gap: 4px;
  }
  .inst-item {
    display: flex; justify-content: space-between; align-items: center;
    padding: 8px 10px; border-radius: 8px; cursor: pointer; font-size: 12px;
    border: 1px solid transparent; background: rgba(255,255,255,0.015);
  }
  .inst-item:hover { background: var(--panel2); }
  .inst-item.active {
    background: linear-gradient(90deg, rgba(56,189,248,.16), rgba(168,85,247,.10));
    border-color: var(--accent);
  }
  .badge {
    font-size: 10px; padding: 2px 6px; border-radius: 5px; background: var(--bg);
    color: var(--muted); border: 1px solid var(--border);
  }
  .hero {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;
    padding: 16px; border-radius: 12px;
    background: linear-gradient(135deg, rgba(56,189,248,.11), rgba(168,85,247,.09));
    border: 1px solid rgba(56,189,248,.28);
  }
  .hero h3 { margin: 0; font-size: 22px; }
  .hero .meta { color: var(--muted); font-size: 12px; margin-top: 4px; }
  .knob-grid {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: 12px;
  }
  .knob-card {
    background: var(--panel2); border: 1px solid var(--border); border-radius: 12px;
    padding: 12px; display: flex; flex-direction: column; gap: 8px;
  }
  .knob-card .lbl { font-size: 12px; font-weight: 600; display: flex; justify-content: space-between; gap: 6px; }
  .knob-card .sub { font-size: 10px; color: var(--muted); display: flex; justify-content: space-between; }
  input[type=range] {
    width: 100%; accent-color: var(--accent); cursor: pointer;
  }
  .group-block {
    border: 1px solid var(--border); border-radius: 12px; padding: 12px; background: rgba(11,14,20,.45);
  }
  .group-title {
    font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--accent);
    margin: 0 0 10px; font-weight: 700;
  }
  .morph-pad {
    position: relative; width: 100%; aspect-ratio: 1 / 1; max-height: 230px;
    border-radius: 12px; border: 1px solid var(--border);
    background:
      radial-gradient(circle at 0% 0%, rgba(56,189,248,.25), transparent 55%),
      radial-gradient(circle at 100% 0%, rgba(168,85,247,.25), transparent 55%),
      radial-gradient(circle at 0% 100%, rgba(16,185,129,.22), transparent 55%),
      radial-gradient(circle at 100% 100%, rgba(245,158,11,.22), transparent 55%),
      #0a0d14;
    cursor: crosshair; user-select: none; overflow: hidden;
  }
  .morph-corner {
    position: absolute; font-size: 10px; font-weight: 700; padding: 4px 7px;
    border-radius: 6px; background: rgba(11,14,20,.78); border: 1px solid var(--border);
  }
  .mc-a { top: 8px; left: 8px; color: var(--accent); }
  .mc-b { top: 8px; right: 8px; color: #c084fc; }
  .mc-c { bottom: 8px; left: 8px; color: var(--green); }
  .mc-d { bottom: 8px; right: 8px; color: var(--gold); }
  .morph-dot {
    position: absolute; width: 18px; height: 18px; border-radius: 50%;
    background: #fff; border: 3px solid var(--accent);
    transform: translate(-50%, -50%); box-shadow: 0 0 16px rgba(56,189,248,.9);
    pointer-events: none;
  }
  .kbd {
    display: flex; height: 52px; border-radius: 8px; overflow: hidden; border: 1px solid var(--border);
    background: #070a0f;
  }
  .key {
    flex: 1; border-right: 1px solid rgba(255,255,255,0.06); position: relative;
  }
  .key.black { background: #101622; }
  .key.white { background: #1e2738; }
  .key.in-range.white { background: linear-gradient(180deg, #38bdf8 0%, #1d4ed8 100%); }
  .key.in-range.black { background: linear-gradient(180deg, #a855f7 0%, #581c87 100%); }
  .moan-box {
    display: flex; gap: 6px;
  }
  .moan-out {
    font-size: 11px; color: var(--green); background: var(--bg); border: 1px solid var(--border);
    border-radius: 8px; padding: 8px; font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  }
  .wear-row { display: flex; flex-direction: column; gap: 4px; font-size: 11px; }
  .wear-row label { display: flex; justify-content: space-between; color: var(--muted); }
  select {
    width: 100%; background: var(--bg); color: var(--text); border: 1px solid var(--border);
    border-radius: 7px; padding: 6px 8px; font-size: 11px;
  }
</style>
</head>
<body>
<header>
  <div class="brand">
    <div class="logo">PMS</div>
    <div>
      <h1>PMS · Physical Modeling Synth</h1>
      <small>61 Calibrated Acoustic Engines · PolySWAM Ensemble · 4-Layer Morph · SYMP / Moan (Sexos)</small>
    </div>
  </div>
  <div class="mode-bar">
    <button class="pill active" id="btn-easy" onclick="setMode('easy')">Easy / Intuitive</button>
    <button class="pill" id="btn-pro" onclick="setMode('pro')">Pro Studio (All Physics)</button>
    <button class="pill" id="btn-ens" onclick="setMode('ensemble')">PolySWAM Ensemble</button>
    <button class="pill" onclick="copySchema()">Export SYMP JSON</button>
  </div>
</header>

<div class="shell">
  <!-- LEFT: Catalog & Moan Default Resolver -->
  <aside class="card">
    <h2>Instrument Catalog <span class="badge" id="cat-count">61</span></h2>
    <input class="search" id="search" placeholder="Filter 61 instruments or family..." oninput="renderCatalog()" />
    <div class="fam-tabs" id="fam-tabs"></div>
    <div class="inst-list" id="inst-list"></div>
    <div style="border-top:1px solid var(--border);padding-top:10px;display:flex;flex-direction:column;gap:6px;">
      <h2>Moan Default Resolver</h2>
      <div class="moan-box">
        <input class="search" id="moan-q" value="guitar" placeholder='Try "guitar", "drum", "strings"...' oninput="resolveMoan()" />
      </div>
      <div class="moan-out" id="moan-out"></div>
    </div>
  </aside>

  <!-- CENTER: Adaptive Instrument Surface -->
  <main class="card" id="main-surface">
    <div class="hero">
      <div>
        <h3 id="inst-title">Classical Guitar</h3>
        <div class="meta" id="inst-meta"></div>
      </div>
      <div style="display:flex;gap:8px;align-items:center;">
        <span class="badge" id="inst-ctrl-count"></span>
        <span class="badge" style="color:var(--green);border-color:rgba(16,185,129,.4);">Sexos Zero-Dep · 48 kHz</span>
      </div>
    </div>
    <div>
      <h2 style="margin-bottom:6px;">Playable Acoustic Range <span class="badge" id="range-label"></span></h2>
      <div class="kbd" id="kbd"></div>
    </div>
    <div id="controls-host" style="display:flex;flex-direction:column;gap:14px;"></div>
  </main>

  <!-- RIGHT: 4-Corner Preset Blender + 5-Domain Wear Rack -->
  <aside class="card right-col">
    <h2>4-Layer Preset Blender <span class="badge" id="morph-coords">X:50% Y:0%</span></h2>
    <div class="morph-pad" id="morph-pad">
      <div class="morph-corner mc-a" id="mc-a">A: classical_guitar</div>
      <div class="morph-corner mc-b" id="mc-b">B: concert_harp</div>
      <div class="morph-corner mc-c" id="mc-c">C: solo_cello</div>
      <div class="morph-corner mc-d" id="mc-d">D: concert_grand</div>
      <div class="morph-dot" id="morph-dot" style="left:50%;top:0%;"></div>
    </div>
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:6px;">
      <select id="sel-a" onchange="updateCorners()"></select>
      <select id="sel-b" onchange="updateCorners()"></select>
      <select id="sel-c" onchange="updateCorners()"></select>
      <select id="sel-d" onchange="updateCorners()"></select>
    </div>
    <div class="moan-out" id="blend-weights"></div>

    <div style="border-top:1px solid var(--border);padding-top:12px;display:flex;flex-direction:column;gap:8px;">
      <h2>Physical Wear Rack <span class="badge">CC 102–108</span></h2>
      <div class="wear-row">
        <label><span>Master Wear (Mint → Vintage)</span><span id="w-master-v">0%</span></label>
        <input type="range" min="0" max="100" value="0" oninput="document.getElementById('w-master-v').textContent=this.value+'%'" />
      </div>
      <div class="wear-row">
        <label><span>Tuning Drift</span><span id="w-t-v">100%</span></label>
        <input type="range" min="0" max="200" value="100" oninput="document.getElementById('w-t-v').textContent=this.value+'%'" />
      </div>
      <div class="wear-row">
        <label><span>Exciter / Felt / Reed Aging</span><span id="w-e-v">100%</span></label>
        <input type="range" min="0" max="200" value="100" oninput="document.getElementById('w-e-v').textContent=this.value+'%'" />
      </div>
      <div class="wear-row">
        <label><span>Damping / String Loss</span><span id="w-l-v">100%</span></label>
        <input type="range" min="0" max="200" value="100" oninput="document.getElementById('w-l-v').textContent=this.value+'%'" />
      </div>
      <div class="wear-row">
        <label><span>Mechanical / Pad / Action Noise</span><span id="w-n-v">100%</span></label>
        <input type="range" min="0" max="200" value="100" oninput="document.getElementById('w-n-v').textContent=this.value+'%'" />
      </div>
    </div>
  </aside>
</div>

<script>
const CATALOG = __SCHEMA_JSON__;
const FAMILIES = ["all", ...new Set(CATALOG.map(x => x.family))];
const ENSEMBLES = [
  { id: "ChamberStringsMed", name: "Chamber Strings (8 Players)", desc: "4 Violins · 2 Violas · 2 Cellos · Hungarian Voice-Leading · 20 ms Analysis" },
  { id: "OrchestralBrassFull", name: "Orchestral Brass Full (11 Players)", desc: "3 Trumpets · 4 French Horns · 3 Trombones · 1 Tuba · 15 ms Analysis" },
  { id: "CinematicFlutePad", name: "Cinematic Flute Pad (6 Players)", desc: "2 Concert · 2 Alto · 2 Bass Flutes · Hybrid Velocity Mode" },
  { id: "PastoralLead", name: "Pastoral Woodwind Quintet (5 Players)", desc: "Flute · Oboe · Clarinet · Horn · Bassoon · Polyphony Lock" },
  { id: "MidnightBrass", name: "Midnight Muted Brass (6 Players)", desc: "Flugelhorns · Stopped Horns · Bass Trombone · Deep Stage" },
];
const MOAN_MAP = {
  "guitar": "Solo(classical_guitar)", "acoustic guitar": "Solo(classical_guitar)",
  "fingerpicked guitar": "Solo(guitar_arpeggios)", "harp": "Solo(concert_harp)",
  "drum": "Solo(studio_kit)", "drums": "Solo(studio_kit)", "metal drums": "Solo(metal_kit)",
  "piano": "Solo(concert_grand)", "rhodes": "Solo(rhodes)", "honky tonk": "Solo(honky_tonk)",
  "bass": "Solo(p_bass)", "slap bass": "Solo(j_bass)", "upright bass": "Solo(upright)",
  "violin": "Solo(solo_violin)", "cello": "Solo(solo_cello)",
  "strings": "Ensemble(ChamberStringsMed)", "orchestra": "Ensemble(ChamberStringsMed)",
  "brass": "Ensemble(OrchestralBrassFull)", "trumpet": "Solo(bb_trumpet)",
  "trombone": "Solo(tenor_trombone)", "horn": "Solo(french_horn_f)",
  "flute": "Solo(flute)", "clarinet": "Solo(bb_clarinet)", "sax": "Solo(alto_sax)",
  "oboe": "Solo(oboe)", "bassoon": "Solo(bassoon)", "pad": "Ensemble(CinematicFlutePad)",
  "harp guitar": "Blend(classical_guitar + concert_harp)",
  "modern keys": "Blend(concert_grand + rhodes)"
};

let activeFam = "all";
let activeInst = CATALOG.find(x => x.id === "classical_guitar") || CATALOG[0];
let uiMode = "easy";
let morphX = 0.5, morphY = 0.0;

function midiName(m) {
  const names = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"];
  return names[m % 12] + (Math.floor(m / 12) - 1);
}

function setMode(m) {
  uiMode = m;
  ["easy","pro","ens"].forEach(k => document.getElementById("btn-"+k).classList.remove("active"));
  document.getElementById("btn-"+(m==="ensemble"?"ens":m)).classList.add("active");
  renderMain();
}

function renderFamTabs() {
  const el = document.getElementById("fam-tabs");
  el.innerHTML = FAMILIES.map(f =>
    `<button class="fam-btn ${f===activeFam?'active':''}" onclick="activeFam='${f}';renderFamTabs();renderCatalog();">${f}</button>`
  ).join("");
}

function renderCatalog() {
  const q = document.getElementById("search").value.toLowerCase();
  const list = CATALOG.filter(x =>
    (activeFam === "all" || x.family === activeFam) &&
    (x.name.toLowerCase().includes(q) || x.id.toLowerCase().includes(q) || x.family.toLowerCase().includes(q))
  );
  document.getElementById("cat-count").textContent = list.length;
  document.getElementById("inst-list").innerHTML = list.map(x =>
    `<div class="inst-item ${x.id===activeInst.id?'active':''}" onclick="selectInst('${x.id}')">
      <span>${x.name}</span><span class="badge">${x.family}</span>
    </div>`
  ).join("");
}

function selectInst(id) {
  activeInst = CATALOG.find(x => x.id === id) || CATALOG[0];
  renderCatalog();
  renderMain();
}

function renderKeyboard(lo, hi) {
  const el = document.getElementById("kbd");
  let html = "";
  for (let m = 21; m <= 108; m++) {
    const black = [1,3,6,8,10].includes(m % 12);
    const inR = m >= lo && m <= hi;
    html += `<div class="key ${black?'black':'white'} ${inR?'in-range':''}" title="${midiName(m)} (MIDI ${m})"></div>`;
  }
  el.innerHTML = html;
  document.getElementById("range-label").textContent = `${midiName(lo)} (${lo}) — ${midiName(hi)} (${hi})`;
}

function renderMain() {
  const host = document.getElementById("controls-host");
  if (uiMode === "ensemble") {
    document.getElementById("inst-title").textContent = "PolySWAM Ensemble Engine";
    document.getElementById("inst-meta").textContent = "Hungarian Min-Cost Voice Leading · Lookahead Coalescer · 3-Axis Human Touch · Polyphony Lock";
    document.getElementById("inst-ctrl-count").textContent = "5 Orchestral Presets";
    renderKeyboard(28, 103);
    host.innerHTML = `
      <div class="knob-grid">
        <div class="knob-card"><div class="lbl"><span>Analysis Window</span><span id="e-win">20 ms</span></div><input type="range" min="0" max="73" value="20" oninput="document.getElementById('e-win').textContent=this.value+' ms'" /><div class="sub"><span>Legato vs Chord</span><span>0–73 ms</span></div></div>
        <div class="knob-card"><div class="lbl"><span>Human Pitch</span><span id="e-hp">5.5 c</span></div><input type="range" min="0" max="100" value="50" oninput="document.getElementById('e-hp').textContent=(2.2+this.value*0.04).toFixed(1)+' c'" /><div class="sub"><span>Intonation Drift</span><span>±cents</span></div></div>
        <div class="knob-card"><div class="lbl"><span>Human Timing</span><span id="e-ht">10 ms</span></div><input type="range" min="0" max="100" value="50" oninput="document.getElementById('e-ht').textContent=(this.value*0.2).toFixed(0)+' ms'" /><div class="sub"><span>Onset Spread</span><span>0–20 ms</span></div></div>
        <div class="knob-card"><div class="lbl"><span>Dynamic Mode</span><span>Hybrid</span></div><select><option>SWAM Classic (CC11)</option><option selected>Hybrid (Vel + CC11)</option><option>Continuous Velocity</option></select><div class="sub"><span>Keyboard Playability</span><span>3 Modes</span></div></div>
        <div class="knob-card"><div class="lbl"><span>Stage Ambience</span><span id="e-rm">34%</span></div><input type="range" min="0" max="100" value="34" oninput="document.getElementById('e-rm').textContent=this.value+'%'" /><div class="sub"><span>Shared Hall</span><span>CC 91</span></div></div>
        <div class="knob-card"><div class="lbl"><span>Polyphony Lock</span><span>Hold Bed</span></div><button class="pill" onclick="this.classList.toggle('active')">Toggle Chord Lock</button><div class="sub"><span>Solo Above Bed</span><span>Pedal</span></div></div>
      </div>
      <div class="group-block"><div class="group-title">Orchestral Ensemble Presets</div>
        <div style="display:flex;flex-direction:column;gap:8px;">
          ${ENSEMBLES.map(e => `<div class="inst-item"><div><strong>${e.name}</strong><div style="font-size:11px;color:var(--muted)">${e.desc}</div></div><span class="badge">${e.id}</span></div>`).join("")}
        </div>
      </div>`;
    return;
  }

  document.getElementById("inst-title").textContent = activeInst.name;
  document.getElementById("inst-meta").textContent = `ID: ${activeInst.id} · Family: ${activeInst.family} · Adaptive SYMP/Moan Engine`;
  document.getElementById("inst-ctrl-count").textContent = `${activeInst.pro.length} Physics Controls`;
  renderKeyboard(activeInst.range[0], activeInst.range[1]);

  if (uiMode === "easy") {
    host.innerHTML = `
      <div class="group-block">
        <div class="group-title">Easy / Intuitive Macros — Adapted for ${activeInst.name}</div>
        <div class="knob-grid">
          ${activeInst.easy.map((m, idx) => `
            <div class="knob-card">
              <div class="lbl"><span>${m.label}</span><span id="ez-${idx}">${Math.round(m.default*100)}%</span></div>
              <input type="range" min="0" max="100" value="${Math.round(m.default*100)}"
                     oninput="document.getElementById('ez-${idx}').textContent=this.value+'%'" />
              <div class="sub"><span>${m.id}</span><span>Macro ${idx+1}</span></div>
            </div>`).join("")}
        </div>
      </div>`;
  } else {
    const groups = {};
    activeInst.pro.forEach(c => { (groups[c.group] = groups[c.group] || []).push(c); });
    host.innerHTML = Object.entries(groups).map(([g, ctrls]) => `
      <div class="group-block">
        <div class="group-title">${g} (${ctrls.length})</div>
        <div class="knob-grid">
          ${ctrls.map(c => `
            <div class="knob-card">
              <div class="lbl"><span>${c.name}</span><span id="pr-${c.id}">${c.bipolar?'0':'50%'}</span></div>
              <input type="range" min="0" max="100" value="50"
                     oninput="document.getElementById('pr-${c.id}').textContent=${c.bipolar ? '(this.value-50)' : "this.value+'%'"}"/>
              <div class="sub"><span>${c.id}</span><span>NRPN ${c.nrpn}${c.cc!==null?' · CC '+c.cc:''}</span></div>
            </div>`).join("")}
        </div>
      </div>`).join("");
  }
}

function initCorners() {
  const defaults = ["classical_guitar", "concert_harp", "solo_cello", "concert_grand"];
  ["sel-a","sel-b","sel-c","sel-d"].forEach((id, i) => {
    const s = document.getElementById(id);
    s.innerHTML = CATALOG.map(x => `<option value="${x.id}" ${x.id===defaults[i]?'selected':''}>${x.name}</option>`).join("");
  });
  updateCorners();
}

function updateCorners() {
  ["a","b","c","d"].forEach(k => {
    const v = document.getElementById("sel-"+k).value;
    document.getElementById("mc-"+k).textContent = k.toUpperCase() + ": " + v;
  });
  updateMorphWeights();
}

function updateMorphWeights() {
  const x = morphX, y = morphY;
  const wa = Math.sqrt((1 - x) * (1 - y)), wb = Math.sqrt(x * (1 - y));
  const wc = Math.sqrt((1 - x) * y), wd = Math.sqrt(x * y);
  document.getElementById("morph-coords").textContent = `X:${Math.round(x*100)}% Y:${Math.round(y*100)}%`;
  document.getElementById("blend-weights").textContent =
    `Equal-Power Morph Weights\nA:${(wa*100).toFixed(0)}%  B:${(wb*100).toFixed(0)}%  C:${(wc*100).toFixed(0)}%  D:${(wd*100).toFixed(0)}%`;
}

const pad = document.getElementById("morph-pad");
let dragging = false;
function movePad(e) {
  const r = pad.getBoundingClientRect();
  morphX = Math.max(0, Math.min(1, (e.clientX - r.left) / r.width));
  morphY = Math.max(0, Math.min(1, (e.clientY - r.top) / r.height));
  const dot = document.getElementById("morph-dot");
  dot.style.left = (morphX * 100) + "%";
  dot.style.top = (morphY * 100) + "%";
  updateMorphWeights();
}
pad.addEventListener("pointerdown", e => { dragging = true; pad.setPointerCapture(e.pointerId); movePad(e); });
pad.addEventListener("pointermove", e => { if (dragging) movePad(e); });
pad.addEventListener("pointerup", () => { dragging = false; });

function resolveMoan() {
  const q = document.getElementById("moan-q").value.trim().toLowerCase();
  const hit = MOAN_MAP[q] || (CATALOG.find(x => x.id === q || x.name.toLowerCase().includes(q)) ? `Solo(${CATALOG.find(x => x.id === q || x.name.toLowerCase().includes(q)).id})` : "Solo(concert_grand)");
  document.getElementById("moan-out").textContent = `resolve_moan_default("${q}")\n→ ${hit}`;
}

function copySchema() {
  navigator.clipboard?.writeText(JSON.stringify(activeInst, null, 2));
  alert(`Copied SYMP/Moan UI JSON schema for ${activeInst.name} (${activeInst.pro.length} controls) to clipboard!`);
}

renderFamTabs();
renderCatalog();
initCorners();
renderMain();
resolveMoan();
</script>
</body>
</html>
"""

with open(OUT_PATH, "w") as f:
    f.write(HTML.replace("__SCHEMA_JSON__", schema_json))

print(f"Wrote {OUT_PATH} ({os.path.getsize(OUT_PATH) // 1024} KB)")
