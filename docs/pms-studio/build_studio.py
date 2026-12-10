#!/usr/bin/env python3
"""Build self-contained flagship diegetic VST web-app UI for PMS — Physical Modeling Synth.
Compiles docs/pms-studio/schema.json into zero-dependency docs/pms-studio/index.html.
"""
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_PATH = os.path.join(HERE, "schema.json")
OUT_PATH = os.path.join(HERE, "index.html")

with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
    schema_data = json.load(f)

schema_json = json.dumps(schema_data, separators=(",", ":"))

HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>PMS — Physical Modeling Synth · Flagship Diegetic Studio</title>
<style>
  :root {
    --bg: #080a0f;
    --chassis-top: #1a2130;
    --chassis-bot: #10151f;
    --panel: #131924;
    --panel2: #1a2232;
    --panel-glass: rgba(14, 19, 29, 0.82);
    --border: #2a364d;
    --border-hi: #3b4c6b;
    --text: #eef3fb;
    --muted: #8b9bb6;
    --accent: #f59e0b;
    --accent2: #fbbf24;
    --accent-rgb: 245, 158, 11;
    --accent2-rgb: 251, 191, 36;
    --cheek-1: #3b2416;
    --cheek-2: #5a3721;
    --cheek-grain: rgba(0, 0, 0, 0.25);
    --led-green: #10b981;
    --led-red: #ef4444;
    --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
    --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  }

  /* === 8 ADAPTIVE PER-FAMILY CHASSIS THEMES === */
  body[data-family="strings"] {
    --chassis-top: #1b2434; --chassis-bot: #101622;
    --panel: #141c2a; --panel2: #1b2538; --border: #2c3b55; --border-hi: #42587d;
    --accent: #f59e0b; --accent2: #fbbf24; --accent-rgb: 245,158,11; --accent2-rgb: 251,191,36;
    --cheek-1: #3d2415; --cheek-2: #633b22;
  }
  body[data-family="brass"] {
    --chassis-top: #242029; --chassis-bot: #141218;
    --panel: #1b1821; --panel2: #24202d; --border: #383145; --border-hi: #55486b;
    --accent: #a855f7; --accent2: #38bdf8; --accent-rgb: 168,85,247; --accent2-rgb: 56,189,248;
    --cheek-1: #2a241f; --cheek-2: #463b2f;
  }
  body[data-family="flutes"] {
    --chassis-top: #1a2730; --chassis-bot: #10181f;
    --panel: #141f27; --panel2: #1c2b36; --border: #2a4150; --border-hi: #3f6378;
    --accent: #22d3ee; --accent2: #67e8f9; --accent-rgb: 34,211,238; --accent2-rgb: 103,232,249;
    --cheek-1: #243038; --cheek-2: #3d4f5c;
  }
  body[data-family="reeds"] {
    --chassis-top: #26201c; --chassis-bot: #151210;
    --panel: #1d1815; --panel2: #28211c; --border: #40342b; --border-hi: #5e4c3f;
    --accent: #f59e0b; --accent2: #10b981; --accent-rgb: 245,158,11; --accent2-rgb: 16,185,129;
    --cheek-1: #332014; --cheek-2: #523420;
  }
  body[data-family="pianos"] {
    --chassis-top: #1a191f; --chassis-bot: #0d0d11;
    --panel: #131318; --panel2: #1c1b22; --border: #2d2c36; --border-hi: #484557;
    --accent: #fbbf24; --accent2: #f59e0b; --accent-rgb: 251,191,36; --accent2-rgb: 245,158,11;
    --cheek-1: #3a1816; --cheek-2: #5e2723;
  }
  body[data-family="drums"] {
    --chassis-top: #1e2228; --chassis-bot: #111317;
    --panel: #16191e; --panel2: #20242c; --border: #323842; --border-hi: #4b5463;
    --accent: #f97316; --accent2: #fb923c; --accent-rgb: 249,115,22; --accent2-rgb: 251,146,60;
    --cheek-1: #1c1f24; --cheek-2: #2c313a;
  }
  body[data-family="basses"] {
    --chassis-top: #251d1e; --chassis-bot: #141011;
    --panel: #1c1617; --panel2: #261e20; --border: #3e2f32; --border-hi: #5c454a;
    --accent: #fb923c; --accent2: #38bdf8; --accent-rgb: 251,146,60; --accent2-rgb: 56,189,248;
    --cheek-1: #451e16; --cheek-2: #6e3123;
  }
  body[data-family="plucked"] {
    --chassis-top: #151f26; --chassis-bot: #0c1217;
    --panel: #111920; --panel2: #18242e; --border: #263947; --border-hi: #395569;
    --accent: #38bdf8; --accent2: #10b981; --accent-rgb: 56,189,248; --accent2-rgb: 16,185,129;
    --cheek-1: #2a2018; --cheek-2: #4a3726;
  }

  * { box-sizing: border-box; user-select: none; -webkit-user-select: none; }
  input, select { user-select: text; -webkit-user-select: text; }

  body {
    margin: 0;
    background: radial-gradient(ellipse at 50% 0%, rgba(var(--accent-rgb), 0.12) 0%, var(--bg) 60%);
    color: var(--text);
    font-family: var(--font-sans);
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    transition: background 0.35s ease;
    overflow-x: hidden;
  }

  /* === TOP STUDIO BAR === */
  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 18px;
    background: linear-gradient(180deg, rgba(20,24,34,0.96), rgba(10,12,18,0.98));
    border-bottom: 1px solid var(--border);
    gap: 12px;
    flex-wrap: wrap;
    position: sticky;
    top: 0;
    z-index: 50;
    backdrop-filter: blur(12px);
  }
  .brand { display: flex; align-items: center; gap: 11px; }
  .brand-badge {
    width: 36px; height: 36px; border-radius: 9px;
    background: linear-gradient(135deg, var(--accent), var(--accent2));
    color: #06080d; font-weight: 900; font-size: 13px; letter-spacing: 0.04em;
    display: grid; place-items: center;
    box-shadow: 0 0 18px rgba(var(--accent-rgb), 0.45), inset 0 1px 1px rgba(255,255,255,0.5);
    transition: background 0.3s, box-shadow 0.3s;
  }
  .brand-title { font-size: 14px; font-weight: 800; letter-spacing: 0.06em; line-height: 1.15; }
  .brand-sub { font-size: 10px; color: var(--muted); letter-spacing: 0.08em; text-transform: uppercase; }

  .inst-trigger {
    display: flex; align-items: center; gap: 10px;
    background: linear-gradient(180deg, var(--panel2), var(--panel));
    border: 1px solid var(--border-hi);
    border-radius: 10px;
    padding: 6px 12px;
    cursor: pointer;
    color: var(--text);
    transition: all 0.2s;
    min-width: 240px;
  }
  .inst-trigger:hover { border-color: var(--accent); box-shadow: 0 0 14px rgba(var(--accent-rgb), 0.25); }
  .inst-dot {
    width: 9px; height: 9px; border-radius: 50%;
    background: var(--accent); box-shadow: 0 0 10px var(--accent);
  }
  .inst-trigger-meta { flex: 1; text-align: left; }
  .inst-trigger-name { font-size: 13px; font-weight: 700; display: block; line-height: 1.15; }
  .inst-trigger-fam { font-size: 10px; color: var(--muted); text-transform: uppercase; letter-spacing: 0.08em; }

  .mode-tabs {
    display: flex; background: #0a0d14; border: 1px solid var(--border);
    border-radius: 10px; padding: 3px; gap: 3px;
  }
  .mode-btn {
    border: none; background: transparent; color: var(--muted);
    padding: 6px 13px; border-radius: 7px; font-size: 12px; font-weight: 600;
    cursor: pointer; transition: all 0.18s; letter-spacing: 0.02em;
  }
  .mode-btn:hover { color: var(--text); }
  .mode-btn.active {
    background: linear-gradient(135deg, rgba(var(--accent-rgb), 0.26), rgba(var(--accent2-rgb), 0.18));
    color: #fff;
    box-shadow: inset 0 0 0 1px rgba(var(--accent-rgb), 0.6), 0 0 12px rgba(var(--accent-rgb), 0.2);
  }

  .top-actions { display: flex; align-items: center; gap: 8px; }
  .chip {
    font-size: 11px; padding: 5px 10px; border-radius: 8px;
    background: var(--panel); border: 1px solid var(--border); color: var(--muted);
    display: inline-flex; align-items: center; gap: 6px; font-family: var(--font-mono);
  }
  .chip.live { border-color: rgba(16,185,129,0.5); color: #6ee7b7; }
  .chip-btn {
    cursor: pointer; color: var(--text); transition: all 0.15s;
  }
  .chip-btn:hover { border-color: var(--accent); color: #fff; }

  /* === MAIN VST HARDWARE RACK SHELL === */
  .studio-wrap {
    flex: 1;
    display: flex;
    justify-content: center;
    padding: 14px 16px 18px;
    gap: 14px;
    max-width: 1620px;
    width: 100%;
    margin: 0 auto;
  }

  /* Collapsible Instrument Browser Sidebar */
  .browser-panel {
    width: 264px;
    flex-shrink: 0;
    background: linear-gradient(180deg, var(--panel2), var(--panel));
    border: 1px solid var(--border);
    border-radius: 14px;
    padding: 12px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    max-height: calc(100vh - 96px);
    position: sticky;
    top: 72px;
    transition: all 0.25s ease;
  }
  .browser-panel.collapsed { display: none; }
  .browser-title {
    font-size: 11px; text-transform: uppercase; letter-spacing: 0.1em; color: var(--muted);
    display: flex; justify-content: space-between; align-items: center; font-weight: 700;
  }
  .search-input {
    width: 100%; background: rgba(6,8,13,0.75); border: 1px solid var(--border);
    color: var(--text); padding: 7px 10px; border-radius: 8px; font-size: 12px; outline: none;
  }
  .search-input:focus { border-color: var(--accent); }
  .fam-grid { display: flex; flex-wrap: wrap; gap: 4px; }
  .fam-pill {
    font-size: 10px; padding: 3px 7px; border-radius: 6px;
    background: rgba(6,8,13,0.65); border: 1px solid var(--border); color: var(--muted);
    cursor: pointer; text-transform: capitalize; transition: all 0.15s;
  }
  .fam-pill:hover { color: var(--text); border-color: var(--border-hi); }
  .fam-pill.active {
    background: rgba(var(--accent-rgb), 0.2); border-color: var(--accent); color: #fff;
  }
  .inst-list {
    overflow-y: auto; flex: 1; display: flex; flex-direction: column; gap: 3px;
    padding-right: 3px;
  }
  .inst-list::-webkit-scrollbar { width: 5px; }
  .inst-list::-webkit-scrollbar-thumb { background: var(--border); border-radius: 4px; }
  .inst-row {
    display: flex; justify-content: space-between; align-items: center;
    padding: 7px 9px; border-radius: 8px; cursor: pointer; font-size: 12px;
    border: 1px solid transparent; background: rgba(255,255,255,0.015);
    transition: all 0.14s;
  }
  .inst-row:hover { background: rgba(255,255,255,0.05); }
  .inst-row.active {
    background: linear-gradient(90deg, rgba(var(--accent-rgb), 0.22), rgba(var(--accent2-rgb), 0.08));
    border-color: var(--accent);
    color: #fff;
  }
  .inst-row-fam {
    font-size: 9px; text-transform: uppercase; letter-spacing: 0.06em;
    padding: 2px 5px; border-radius: 4px; background: rgba(0,0,0,0.4); color: var(--muted);
  }

  /* === HARDWARE VST CHASSIS WITH WOOD/METAL SIDE CHEEKS === */
  .vst-chassis {
    flex: 1;
    min-width: 0;
    display: flex;
    border-radius: 16px;
    overflow: hidden;
    border: 1px solid var(--border-hi);
    box-shadow: 0 24px 64px rgba(0,0,0,0.65), 0 0 0 1px rgba(255,255,255,0.04) inset;
    background: linear-gradient(180deg, var(--chassis-top), var(--chassis-bot));
    transition: background 0.35s ease, border-color 0.35s ease;
  }
  .rack-cheek {
    width: 24px;
    flex-shrink: 0;
    background:
      repeating-linear-gradient(90deg, transparent 0px, transparent 3px, var(--cheek-grain) 3px, var(--cheek-grain) 4px),
      linear-gradient(180deg, var(--cheek-2) 0%, var(--cheek-1) 50%, var(--cheek-2) 100%);
    border-right: 1px solid rgba(0,0,0,0.6);
    box-shadow: inset 1px 0 0 rgba(255,255,255,0.12), inset -2px 0 6px rgba(0,0,0,0.45);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    padding: 18px 0;
    transition: background 0.35s ease;
  }
  .rack-cheek.right {
    border-right: none;
    border-left: 1px solid rgba(0,0,0,0.6);
    box-shadow: inset -1px 0 0 rgba(255,255,255,0.12), inset 2px 0 6px rgba(0,0,0,0.45);
  }
  .screw {
    width: 11px; height: 11px; border-radius: 50%;
    background: radial-gradient(circle at 35% 35%, #8a94a6, #2b303a 70%, #111);
    border: 1px solid rgba(0,0,0,0.7);
    box-shadow: 0 1px 2px rgba(0,0,0,0.7);
    position: relative;
  }
  .screw::after {
    content: ""; position: absolute; left: 2px; right: 2px; top: 4px; height: 1.5px;
    background: rgba(0,0,0,0.7); transform: rotate(-28deg);
  }

  .vst-body {
    flex: 1;
    min-width: 0;
    padding: 14px 16px 14px;
    display: flex;
    flex-direction: column;
    gap: 12px;
    /* Subtle brushed aluminum texture */
    background-image:
      repeating-linear-gradient(0deg, rgba(255,255,255,0.012) 0px, rgba(255,255,255,0.012) 1px, transparent 1px, transparent 3px);
  }

  /* === UPPER PHYSICS VIEWPORT (SERUM-INSPIRED SYMBOLIC LAB) === */
  .physics-lab {
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 12px;
    background: linear-gradient(180deg, #090d14, #0d131e);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 12px;
    box-shadow: inset 0 2px 12px rgba(0,0,0,0.75);
  }
  @media (max-width: 1080px) { .physics-lab { grid-template-columns: 1fr; } }

  .scope-pane, .editor-pane {
    display: flex; flex-direction: column; gap: 6px; min-width: 0;
  }
  .pane-head {
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
    font-size: 10px; text-transform: uppercase; letter-spacing: 0.09em; color: var(--muted);
  }
  .pane-tabs { display: flex; gap: 4px; }
  .pane-tab {
    background: rgba(255,255,255,0.03); border: 1px solid var(--border); color: var(--muted);
    font-size: 10px; font-weight: 700; padding: 3px 8px; border-radius: 5px; cursor: pointer;
    letter-spacing: 0.04em; transition: all 0.15s;
  }
  .pane-tab:hover { color: var(--text); }
  .pane-tab.active {
    background: rgba(var(--accent-rgb), 0.22); border-color: var(--accent); color: #fff;
  }
  .mini-btn {
    background: rgba(255,255,255,0.04); border: 1px solid var(--border); color: var(--muted);
    font-size: 9px; padding: 2px 6px; border-radius: 4px; cursor: pointer; font-family: var(--font-mono);
  }
  .mini-btn:hover { border-color: var(--accent); color: #fff; }
  .canvas-box {
    position: relative;
    height: 156px;
    border-radius: 8px;
    overflow: hidden;
    background: #06090f;
    border: 1px solid rgba(255,255,255,0.07);
    box-shadow: inset 0 0 24px rgba(0,0,0,0.85);
  }
  .canvas-box canvas {
    width: 100%; height: 100%; display: block; cursor: crosshair;
  }
  .scope-overlay-badge {
    position: absolute; top: 6px; left: 8px;
    font-size: 10px; font-family: var(--font-mono); color: rgba(255,255,255,0.65);
    pointer-events: none; background: rgba(6,9,15,0.65); padding: 2px 6px; border-radius: 4px;
  }
  .scope-overlay-right {
    position: absolute; top: 6px; right: 8px;
    font-size: 10px; font-family: var(--font-mono); color: var(--accent);
    pointer-events: none; background: rgba(6,9,15,0.65); padding: 2px 6px; border-radius: 4px;
  }

  /* === MAIN DIEGETIC STAGE + FLANKING METERS === */
  .stage-row {
    display: grid;
    grid-template-columns: 72px 1fr 72px;
    gap: 10px;
    align-items: stretch;
  }
  @media (max-width: 820px) { .stage-row { grid-template-columns: 1fr; } }

  .meter-col {
    background: linear-gradient(180deg, rgba(8,11,17,0.9), rgba(14,19,29,0.9));
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 8px 6px;
    display: flex;
    justify-content: space-around;
    align-items: stretch;
    gap: 4px;
  }
  .v-meter {
    display: flex; flex-direction: column; align-items: center; gap: 4px; flex: 1;
  }
  .v-meter-track {
    width: 14px; flex: 1; min-height: 170px;
    background: #070a10; border: 1px solid var(--border); border-radius: 7px;
    position: relative; overflow: hidden; cursor: ns-resize;
    box-shadow: inset 0 2px 6px rgba(0,0,0,0.8);
  }
  .v-meter-fill {
    position: absolute; left: 1px; right: 1px; bottom: 1px;
    border-radius: 5px;
    background: linear-gradient(0deg, rgba(var(--accent-rgb), 0.35), var(--accent), var(--accent2));
    box-shadow: 0 0 10px rgba(var(--accent-rgb), 0.5);
    pointer-events: none;
    transition: height 0.04s linear;
  }
  .v-meter-fill.bipolar {
    background: linear-gradient(180deg, var(--accent2), var(--accent));
  }
  .v-meter-lbl {
    font-size: 8px; text-transform: uppercase; letter-spacing: 0.06em; color: var(--muted);
    text-align: center; line-height: 1.1; font-weight: 700;
  }
  .v-meter-val {
    font-size: 9px; font-family: var(--font-mono); color: var(--text);
  }

  .diegetic-stage {
    position: relative;
    background:
      radial-gradient(ellipse 68% 55% at 50% 8%, rgba(var(--accent-rgb), 0.19) 0%, transparent 62%),
      radial-gradient(ellipse 85% 40% at 50% 96%, rgba(var(--accent2-rgb), 0.08) 0%, transparent 70%),
      linear-gradient(180deg, #0b0f18 0%, #070a10 58%, #05070c 100%);
    border: 1px solid var(--border-hi);
    border-radius: 12px;
    min-height: 278px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    box-shadow:
      inset 0 1px 0 rgba(255,255,255,0.09),
      inset 0 0 48px rgba(0,0,0,0.88),
      0 10px 28px rgba(0,0,0,0.45);
  }
  .diegetic-stage::before {
    content: "";
    position: absolute;
    inset: 0;
    background: radial-gradient(ellipse 52% 28% at 50% 0%, rgba(255,255,255,0.06) 0%, transparent 75%);
    pointer-events: none;
    z-index: 1;
  }
  .stage-hud-top {
    display: flex; justify-content: space-between; align-items: center;
    padding: 8px 12px 0; z-index: 3; pointer-events: none;
  }
  .stage-hud-top > * { pointer-events: auto; }
  .stage-inst-title {
    font-size: 13px; font-weight: 800; letter-spacing: 0.04em;
    display: flex; align-items: center; gap: 8px;
    text-shadow: 0 1px 6px rgba(0,0,0,0.75);
  }
  .stage-tag {
    font-size: 10px; font-family: var(--font-mono); padding: 2px 7px; border-radius: 5px;
    background: rgba(var(--accent-rgb), 0.18); border: 1px solid rgba(var(--accent-rgb), 0.45);
    color: var(--accent);
    backdrop-filter: blur(4px);
  }
  .stage-controls-bar {
    display: flex; gap: 6px; flex-wrap: wrap; align-items: center;
  }
  .diegetic-pill {
    font-size: 10px; font-weight: 700; padding: 4px 9px; border-radius: 6px;
    background: rgba(10,14,22,0.85); border: 1px solid var(--border); color: var(--muted);
    cursor: pointer; transition: all 0.15s; letter-spacing: 0.03em;
  }
  .diegetic-pill:hover { border-color: var(--accent); color: #fff; }
  .diegetic-pill.active {
    background: rgba(var(--accent-rgb), 0.28); border-color: var(--accent); color: #fff;
    box-shadow: 0 0 12px rgba(var(--accent-rgb), 0.35);
  }

  .stage-svg-wrap {
    flex: 1;
    position: relative;
    z-index: 2;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 2px 12px 6px;
  }
  .stage-svg-wrap svg {
    width: 100%;
    max-width: 760px;
    height: 224px;
    overflow: visible;
    filter: drop-shadow(0 14px 26px rgba(0,0,0,0.75));
  }
  .stage-hint {
    position: absolute; bottom: 26px; right: 10px;
    font-size: 9.5px; color: var(--muted); background: rgba(6,9,15,0.78);
    padding: 2px 8px; border-radius: 5px; border: 1px solid rgba(255,255,255,0.06);
    pointer-events: none;
  }
  .stage-spec-strip {
    display: flex; justify-content: space-between; align-items: center; gap: 10px;
    padding: 5px 12px;
    background: rgba(5, 7, 12, 0.85);
    border-top: 1px solid rgba(255,255,255,0.07);
    font-family: var(--font-mono); font-size: 9.5px; color: var(--muted);
    letter-spacing: 0.06em;
  }
  .stage-spec-strip strong { color: var(--accent); font-weight: 700; }

  /* === LOWER CONTROL DECK (EASY KNOBS + 2D MIC PAD + MASTER VU) === */
  .lower-deck {
    display: grid;
    grid-template-columns: 1fr 220px 84px;
    gap: 12px;
    align-items: stretch;
  }
  @media (max-width: 1080px) { .lower-deck { grid-template-columns: 1fr; } }

  .deck-card {
    background: linear-gradient(180deg, var(--panel2), var(--panel));
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 12px;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .deck-head {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 10px; text-transform: uppercase; letter-spacing: 0.09em; color: var(--muted); font-weight: 700;
  }

  .knobs-grid {
    display: grid;
    grid-template-columns: repeat(6, 1fr);
    gap: 8px;
    align-items: center;
    flex: 1;
  }
  @media (max-width: 780px) { .knobs-grid { grid-template-columns: repeat(3, 1fr); } }

  .knob-unit {
    display: flex; flex-direction: column; align-items: center; gap: 4px;
    padding: 6px 4px; border-radius: 9px; background: rgba(6,9,15,0.35);
    border: 1px solid rgba(255,255,255,0.04);
  }
  .knob-svg {
    width: 58px; height: 58px; cursor: ns-resize; overflow: visible;
  }
  .knob-label {
    font-size: 10px; font-weight: 600; color: var(--text); text-align: center;
    line-height: 1.15; max-width: 92px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .knob-val {
    font-size: 10px; font-family: var(--font-mono); color: var(--accent);
  }

  /* 2D Room & Position Stereo Mic Pad */
  .mic-pad-box {
    position: relative;
    height: 122px;
    border-radius: 9px;
    background: radial-gradient(circle at 50% 85%, rgba(var(--accent-rgb), 0.16), #070a10 75%);
    border: 1px solid var(--border);
    cursor: crosshair;
    overflow: hidden;
  }
  .mic-pad-box canvas { width: 100%; height: 100%; display: block; }

  /* Master VU Fader */
  .vu-wrap {
    display: flex; align-items: stretch; justify-content: center; gap: 8px; flex: 1;
    padding-top: 2px;
  }
  .vu-bars {
    display: flex; gap: 3px; height: 118px; align-items: flex-end;
    background: #06090f; padding: 3px; border-radius: 5px; border: 1px solid var(--border);
  }
  .vu-ch {
    width: 7px; height: 100%; background: #101622; border-radius: 2px;
    position: relative; overflow: hidden;
  }
  .vu-lvl {
    position: absolute; left: 0; right: 0; bottom: 0; height: 10%;
    background: linear-gradient(0deg, #10b981 0%, #f59e0b 75%, #ef4444 100%);
    transition: height 0.05s linear;
  }
  .master-fader-track {
    width: 18px; height: 118px; background: #070a10; border: 1px solid var(--border);
    border-radius: 6px; position: relative; cursor: ns-resize;
  }
  .master-fader-thumb {
    position: absolute; left: -2px; right: -2px; height: 14px; border-radius: 3px;
    background: linear-gradient(180deg, #cbd5e1, #64748b);
    border: 1px solid #0f172a;
    box-shadow: 0 2px 6px rgba(0,0,0,0.7);
    pointer-events: none;
  }

  /* === PRO STUDIO EXPANSION === */
  .pro-section { display: none; flex-direction: column; gap: 12px; }
  body[data-mode="pro"] .pro-section { display: flex; }

  .pro-grid {
    display: grid;
    grid-template-columns: 1.55fr 1fr;
    gap: 12px;
  }
  @media (max-width: 1120px) { .pro-grid { grid-template-columns: 1fr; } }

  .pro-group-tabs { display: flex; flex-wrap: wrap; gap: 5px; }
  .pro-param-list {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 8px;
    max-height: 310px;
    overflow-y: auto;
    padding-right: 4px;
  }
  @media (max-width: 760px) { .pro-param-list { grid-template-columns: 1fr; } }
  .pro-param-list::-webkit-scrollbar { width: 5px; }
  .pro-param-list::-webkit-scrollbar-thumb { background: var(--border); border-radius: 4px; }

  .param-row {
    background: rgba(6,9,15,0.55); border: 1px solid var(--border); border-radius: 8px;
    padding: 7px 9px; display: flex; flex-direction: column; gap: 4px;
  }
  .param-top {
    display: flex; justify-content: space-between; align-items: center; gap: 6px;
    font-size: 11px;
  }
  .param-name { font-weight: 600; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .param-badges { display: flex; gap: 4px; flex-shrink: 0; }
  .nrpn-badge {
    font-size: 9px; font-family: var(--font-mono); padding: 1px 4px; border-radius: 4px;
    background: rgba(var(--accent-rgb), 0.14); color: var(--accent); border: 1px solid rgba(var(--accent-rgb), 0.3);
  }
  .cc-badge {
    font-size: 9px; font-family: var(--font-mono); padding: 1px 4px; border-radius: 4px;
    background: rgba(var(--accent2-rgb), 0.14); color: var(--accent2); border: 1px solid rgba(var(--accent2-rgb), 0.3);
  }
  .param-slider-wrap { display: flex; align-items: center; gap: 8px; }
  .param-slider {
    flex: 1; accent-color: var(--accent); cursor: pointer; height: 4px;
  }
  .param-num { font-size: 10px; font-family: var(--font-mono); color: var(--muted); width: 38px; text-align: right; }

  .pro-right-stack { display: flex; flex-direction: column; gap: 12px; }
  .wear-grid { display: flex; flex-direction: column; gap: 7px; }
  .wear-row { display: flex; align-items: center; gap: 8px; font-size: 11px; }
  .wear-row label { width: 112px; color: var(--muted); font-size: 10px; font-weight: 600; }
  .wear-row input { flex: 1; accent-color: var(--accent); }
  .wear-row span { width: 32px; text-align: right; font-family: var(--font-mono); font-size: 10px; color: var(--accent); }

  .morph-pad-wrap {
    position: relative; height: 158px; border-radius: 10px;
    background: radial-gradient(circle at 50% 50%, rgba(var(--accent-rgb), 0.12), #06090f 75%);
    border: 1px solid var(--border); cursor: crosshair; overflow: hidden;
  }
  .morph-pad-wrap canvas { width: 100%; height: 100%; display: block; }
  .morph-corner {
    position: absolute; font-size: 9px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.06em; padding: 2px 6px; border-radius: 4px;
    background: rgba(6,9,15,0.82); border: 1px solid var(--border); color: var(--muted);
    pointer-events: none;
  }
  .mc-tl { top: 6px; left: 6px; }
  .mc-tr { top: 6px; right: 6px; }
  .mc-bl { bottom: 6px; left: 6px; }
  .mc-br { bottom: 6px; right: 6px; }

  /* === POLYSWAM ENSEMBLE & SYMP RACK MODE === */
  .ensemble-section { display: none; flex-direction: column; gap: 12px; }
  body[data-mode="ensemble"] .ensemble-section { display: flex; }
  body[data-mode="ensemble"] .solo-only { display: none !important; }

  .ens-top-grid {
    display: grid;
    grid-template-columns: 1.45fr 1fr;
    gap: 12px;
  }
  @media (max-width: 1120px) { .ens-top-grid { grid-template-columns: 1fr; } }

  .hall-stage-box {
    position: relative; height: 290px; border-radius: 10px;
    background: radial-gradient(ellipse at 50% 80%, rgba(var(--accent-rgb), 0.14), #070a11 75%);
    border: 1px solid var(--border-hi); overflow: hidden;
  }
  .hall-stage-box canvas { width: 100%; height: 100%; display: block; cursor: grab; }
  .hall-stage-box canvas:active { cursor: grabbing; }

  .conductor-grid {
    display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px;
  }
  @media (max-width: 680px) { .conductor-grid { grid-template-columns: repeat(2, 1fr); } }
  .cond-btn {
    background: rgba(6,9,15,0.65); border: 1px solid var(--border); color: var(--text);
    padding: 7px 6px; border-radius: 7px; font-size: 10px; font-weight: 700;
    cursor: pointer; transition: all 0.15s; text-align: center;
  }
  .cond-btn:hover { border-color: var(--accent); background: rgba(var(--accent-rgb), 0.14); }
  .cond-btn.active {
    background: rgba(var(--accent-rgb), 0.28); border-color: var(--accent); color: #fff;
    box-shadow: 0 0 10px rgba(var(--accent-rgb), 0.3);
  }

  .human-dials { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; }

  .overlap-bars {
    display: flex; flex-direction: column; gap: 6px;
    background: #070a10; border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px;
  }
  .overlap-lane {
    display: grid; grid-template-columns: 78px 1fr; align-items: center; gap: 8px; font-size: 10px;
  }
  .overlap-track {
    height: 14px; background: rgba(255,255,255,0.04); border-radius: 4px; position: relative; overflow: hidden;
  }
  .overlap-fill {
    position: absolute; top: 1px; bottom: 1px; border-radius: 3px; opacity: 0.85;
  }
  .overlap-xfade {
    position: absolute; top: 0; bottom: 0;
    background: repeating-linear-gradient(45deg, rgba(255,255,255,0.35) 0 3px, transparent 3px 6px);
    border-left: 1px dashed #fff; border-right: 1px dashed #fff;
  }

  .symp-grid {
    display: grid; grid-template-columns: 1.5fr 1fr; gap: 12px;
  }
  @media (max-width: 1020px) { .symp-grid { grid-template-columns: 1fr; } }

  .symp-slots { display: flex; flex-direction: column; gap: 6px; }
  .symp-slot {
    display: grid; grid-template-columns: 44px 1.2fr 70px 64px 56px 26px;
    align-items: center; gap: 8px;
    background: rgba(6,9,15,0.65); border: 1px solid var(--border); border-radius: 8px;
    padding: 6px 8px; font-size: 11px;
  }
  .symp-ch {
    font-family: var(--font-mono); font-size: 10px; text-align: center;
    padding: 2px 4px; border-radius: 4px; background: rgba(var(--accent-rgb), 0.18); color: var(--accent);
  }
  .symp-btn-sm {
    font-size: 9px; font-weight: 800; padding: 3px 5px; border-radius: 4px;
    border: 1px solid var(--border); background: #0d121c; color: var(--muted); cursor: pointer;
  }
  .symp-btn-sm.on-s { background: rgba(245,158,11,0.3); border-color: #f59e0b; color: #fde68a; }
  .symp-btn-sm.on-m { background: rgba(239,68,68,0.3); border-color: #ef4444; color: #fecaca; }

  .moan-log {
    background: #06090f; border: 1px solid var(--border); border-radius: 8px;
    padding: 8px 10px; font-family: var(--font-mono); font-size: 10px; color: #94a3b8;
    max-height: 132px; overflow-y: auto; line-height: 1.5;
  }
  .moan-log .ok { color: #34d399; }
  .moan-log .warn { color: #fbbf24; }

  /* === 88-KEY PLAYABLE KEYBOARD === */
  .kbd-dock {
    background: linear-gradient(180deg, #0d1119, #07090e);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 8px 10px 8px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .kbd-bar {
    display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap;
    font-size: 10px; color: var(--muted); font-family: var(--font-mono);
  }
  .kbd-scroll {
    overflow-x: auto; padding-bottom: 2px;
  }
  .kbd-scroll::-webkit-scrollbar { height: 5px; }
  .kbd-scroll::-webkit-scrollbar-thumb { background: var(--border); border-radius: 4px; }
  .kbd-keys {
    position: relative;
    height: 68px;
    min-width: 980px;
    display: flex;
  }
  .key-w {
    flex: 1;
    height: 100%;
    background: linear-gradient(180deg, #dce3ee 0%, #f8fafc 82%, #cbd5e1 100%);
    border: 1px solid #1e293b;
    border-radius: 0 0 4px 4px;
    position: relative;
    cursor: pointer;
    transition: background 0.06s;
  }
  .key-w.out { opacity: 0.34; filter: saturate(0.2); }
  .key-w.in-range { border-top: 3px solid rgba(var(--accent-rgb), 0.75); }
  .key-w.active, .key-w:active {
    background: linear-gradient(180deg, var(--accent2), var(--accent));
    box-shadow: 0 0 14px rgba(var(--accent-rgb), 0.65);
  }
  .key-w-lbl {
    position: absolute; bottom: 3px; left: 0; right: 0; text-align: center;
    font-size: 8px; color: #475569; pointer-events: none; font-family: var(--font-mono);
  }
  .key-b {
    position: absolute;
    top: 0;
    width: 1.28%;
    height: 60%;
    background: linear-gradient(180deg, #1e2430, #090c12 85%, #1f2937);
    border: 1px solid #020617;
    border-radius: 0 0 3px 3px;
    z-index: 3;
    cursor: pointer;
    transform: translateX(-50%);
  }
  .key-b.out { opacity: 0.35; }
  .key-b.active, .key-b:active {
    background: linear-gradient(180deg, var(--accent), var(--accent2));
    box-shadow: 0 0 12px var(--accent);
  }
</style>
</head>
<body data-family="strings" data-mode="easy">

<!-- === TOP HARDWARE BAR === -->
<header class="topbar">
  <div class="brand">
    <div class="brand-badge">PMS</div>
    <div>
      <div class="brand-title">PHYSICAL MODELING SYNTH</div>
      <div class="brand-sub">Diegetic Acoustic Studio · 61 Instruments · SYMP / Moan</div>
    </div>
  </div>

  <button class="inst-trigger" id="browserToggle" title="Toggle 61-Instrument Browser">
    <span class="inst-dot"></span>
    <span class="inst-trigger-meta">
      <span class="inst-trigger-name" id="topInstName">Solo Violin</span>
      <span class="inst-trigger-fam" id="topInstFam">STRINGS · G3–G7 · 30 PRO PARAMS</span>
    </span>
    <span style="font-size:11px;color:var(--muted);">☰ 61</span>
  </button>

  <div class="mode-tabs" role="tablist">
    <button class="mode-btn active" data-mode="easy">Easy / Intuitive</button>
    <button class="mode-btn" data-mode="pro">Pro Studio</button>
    <button class="mode-btn" data-mode="ensemble">PolySWAM &amp; SYMP</button>
  </div>

  <div class="top-actions">
    <span class="chip live" id="audioStatus">● Web Audio Ready</span>
    <label class="chip" style="display:inline-flex;align-items:center;gap:6px;cursor:pointer;" title="Note Release Tail (seconds)">
      <span>Rel</span>
      <input type="range" id="releaseSlider" min="0.05" max="2.5" step="0.05" value="0.55" style="width:68px;accent-color:var(--accent);" />
      <span id="releaseVal" style="min-width:34px;text-align:right;">0.55s</span>
    </label>
    <span class="chip" id="shiftSustainBadge" title="Hold Shift while playing to sustain notes (damper pedal)">SHIFT: Sustain</span>
    <button class="chip chip-btn" id="auditionChordBtn" title="Audition current sound">▶ Audition</button>
    <button class="chip chip-btn" id="panicBtn" title="All Notes Off">■ Panic</button>
  </div>
</header>

<div class="studio-wrap">
  <!-- === INSTRUMENT BROWSER DRAWER === -->
  <aside class="browser-panel" id="browserPanel">
    <div class="browser-title">
      <span>Instrument Library</span>
      <span id="instCountBadge">61</span>
    </div>
    <input class="search-input" id="instSearch" type="text" placeholder="Search 61 instruments..." />
    <div class="fam-grid" id="famFilters"></div>
    <div class="inst-list" id="instList"></div>
  </aside>

  <!-- === MAIN VST HARDWARE CHASSIS === -->
  <main class="vst-chassis">
    <div class="rack-cheek left">
      <div class="screw"></div>
      <div class="screw"></div>
      <div class="screw"></div>
    </div>

    <div class="vst-body">
      <!-- === UPPER PHYSICS VIEWPORT (SERUM-STYLE SYMBOLIC LAB) === -->
      <section class="physics-lab solo-only">
        <div class="scope-pane">
          <div class="pane-head">
            <span>Symbolic Acoustic Waveform · Fundamental + H1–H16 Sum</span>
            <span id="scopeReadout" style="font-family:var(--font-mono);color:var(--accent);">f0 = 440.0 Hz · THD 18%</span>
          </div>
          <div class="canvas-box">
            <canvas id="waveCanvas"></canvas>
            <div class="scope-overlay-badge" id="scopeModeTag">LIVE MODAL WAVE</div>
            <div class="scope-overlay-right" id="scopeNoteTag">A4</div>
          </div>
        </div>

        <div class="editor-pane">
          <div class="pane-head">
            <div class="pane-tabs">
              <button class="pane-tab active" data-lab="harmonics">Sine &amp; H1–H16</button>
              <button class="pane-tab" data-lab="eq">7-Band Studio EQ</button>
              <button class="pane-tab" data-lab="env">Bezier Env / Vel</button>
            </div>
            <div style="display:flex;gap:4px;" id="labPresets">
              <button class="mini-btn" data-hpreset="natural">Natural</button>
              <button class="mini-btn" data-hpreset="odd">Odd</button>
              <button class="mini-btn" data-hpreset="bright">Bright</button>
              <button class="mini-btn" data-hpreset="bell">Bell</button>
            </div>
          </div>
          <div class="canvas-box">
            <canvas id="editorCanvas"></canvas>
            <div class="scope-overlay-badge" id="editorHint">Drag H1–H16 partial bars</div>
          </div>
        </div>
      </section>

      <!-- === INTERACTIVE DIEGETIC INSTRUMENT STAGE + FLANKING METERS === -->
      <section class="stage-row solo-only">
        <!-- Left Expressive Meters -->
        <div class="meter-col">
          <div class="v-meter">
            <span class="v-meter-val" id="mValPitch">0.0</span>
            <div class="v-meter-track" data-meter="pitch" data-bipolar="1">
              <div class="v-meter-fill bipolar" id="mFillPitch" style="height:50%"></div>
            </div>
            <span class="v-meter-lbl">Pitch<br>Bend</span>
          </div>
          <div class="v-meter">
            <span class="v-meter-val" id="mValVib">0%</span>
            <div class="v-meter-track" data-meter="vibrato">
              <div class="v-meter-fill" id="mFillVib" style="height:18%"></div>
            </div>
            <span class="v-meter-lbl">Vib<br>Depth</span>
          </div>
        </div>

        <!-- Center Custom High-Detail Diegetic SVG Stage -->
        <div class="diegetic-stage" id="diegeticStage">
          <div class="stage-hud-top">
            <div class="stage-inst-title">
              <span id="stageInstTitle">Solo Violin</span>
              <span class="stage-tag" id="stageFamilyTag">STRINGS</span>
            </div>
            <div class="stage-controls-bar" id="stageQuickControls"></div>
          </div>
          <div class="stage-svg-wrap" id="stageSvgWrap"></div>
          <div class="stage-hint" id="stageHint">Drag directly on instrument to modulate physics</div>
          <div class="stage-spec-strip" id="stageSpecStrip">
            <span><strong>MODEL:</strong> STRADIVARIUS 1715 SOLO VIOLIN</span>
            <span>SPRUCE TOP · FLAMED MAPLE · 4 STRINGS</span>
          </div>
        </div>

        <!-- Right Expressive Meters -->
        <div class="meter-col">
          <div class="v-meter">
            <span class="v-meter-val" id="mValVel">82%</span>
            <div class="v-meter-track" data-meter="velocity">
              <div class="v-meter-fill" id="mFillVel" style="height:82%"></div>
            </div>
            <span class="v-meter-lbl">Vel<br>Curve</span>
          </div>
          <div class="v-meter">
            <span class="v-meter-val" id="mValExpr">75%</span>
            <div class="v-meter-track" data-meter="expression">
              <div class="v-meter-fill" id="mFillExpr" style="height:75%"></div>
            </div>
            <span class="v-meter-lbl">Expr<br>CC11</span>
          </div>
        </div>
      </section>

      <!-- === EASY / INTUITIVE LOWER DECK (6 KNOBS + 2D MIC PAD + MASTER VU) === -->
      <section class="lower-deck solo-only">
        <div class="deck-card">
          <div class="deck-head">
            <span>Family-Adapted Macro Controls</span>
            <span style="font-family:var(--font-mono);font-size:9px;">Drag vertically · Dbl-click reset</span>
          </div>
          <div class="knobs-grid" id="easyKnobsGrid"></div>
        </div>

        <div class="deck-card">
          <div class="deck-head">
            <span>Room &amp; Mic Position</span>
            <span id="micReadout" style="font-family:var(--font-mono);color:var(--accent);">0° · 1.4m</span>
          </div>
          <div class="mic-pad-box">
            <canvas id="micPadCanvas"></canvas>
          </div>
        </div>

        <div class="deck-card" style="padding:10px 8px;">
          <div class="deck-head" style="justify-content:center;"><span>Master</span></div>
          <div class="vu-wrap">
            <div class="vu-bars">
              <div class="vu-ch"><div class="vu-lvl" id="vuL"></div></div>
              <div class="vu-ch"><div class="vu-lvl" id="vuR"></div></div>
            </div>
            <div class="master-fader-track" id="masterFader">
              <div class="master-fader-thumb" id="masterThumb" style="top:22px;"></div>
            </div>
          </div>
        </div>
      </section>

      <!-- === PRO STUDIO EXPANSION === -->
      <section class="pro-section">
        <div class="pro-grid">
          <div class="deck-card">
            <div class="deck-head">
              <span>Pro Physics Parameter Matrix (<span id="proCount">30</span> Params · NRPN / CC)</span>
              <div class="pro-group-tabs" id="proGroupTabs"></div>
            </div>
            <div class="pro-param-list" id="proParamList"></div>
          </div>

          <div class="pro-right-stack">
            <div class="deck-card">
              <div class="deck-head">
                <span>5-Domain Physical Wear Rack</span>
                <div style="display:flex;gap:4px;">
                  <button class="mini-btn" data-wear="mint">Mint</button>
                  <button class="mini-btn" data-wear="vintage">1968</button>
                  <button class="mini-btn" data-wear="worn">Road-Worn</button>
                </div>
              </div>
              <div class="wear-grid" id="wearRack"></div>
            </div>

            <div class="deck-card">
              <div class="deck-head">
                <span>4-Corner X/Y Hybrid Morph Pad</span>
                <span id="morphReadout" style="font-family:var(--font-mono);color:var(--accent);">X 50% · Y 50%</span>
              </div>
              <div class="morph-pad-wrap">
                <canvas id="morphCanvas"></canvas>
                <span class="morph-corner mc-tl">Warm Acoustic</span>
                <span class="morph-corner mc-tr">Harmonic Glass</span>
                <span class="morph-corner mc-bl">Sub-Resonant</span>
                <span class="morph-corner mc-br">Bowed Metal</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- === POLYSWAM ENSEMBLE & SYMP MULTI-INSTANCE RACK === -->
      <section class="ensemble-section">
        <div class="ens-top-grid">
          <div class="deck-card">
            <div class="deck-head">
              <span>PolySWAM Concert Hall Stage · Drag Sections &amp; ORTF Stereo Mics</span>
              <span id="hallReadout" style="font-family:var(--font-mono);color:var(--accent);">ORTF 110° · 17cm · 4 Sections</span>
            </div>
            <div class="hall-stage-box">
              <canvas id="hallCanvas"></canvas>
            </div>
            <div class="overlap-bars" id="overlapBars"></div>
          </div>

          <div style="display:flex;flex-direction:column;gap:12px;">
            <div class="deck-card">
              <div class="deck-head">
                <span>Human Touch &amp; Voice Engine</span>
                <button class="diegetic-pill active" id="polyLockBtn">Polyphony Lock: ON</button>
              </div>
              <div class="human-dials" id="humanDials"></div>
            </div>

            <div class="deck-card">
              <div class="deck-head">
                <span>8 Conductor Actions</span>
                <span id="condStatus" style="font-family:var(--font-mono);color:var(--accent);">Ready</span>
              </div>
              <div class="conductor-grid" id="conductorGrid"></div>
            </div>
          </div>
        </div>

        <div class="symp-grid">
          <div class="deck-card">
            <div class="deck-head">
              <span>SYMP Multi-Instance Rack Dock</span>
              <button class="mini-btn" id="addSympSlotBtn">+ Mount Active Instrument</button>
            </div>
            <div class="symp-slots" id="sympSlots"></div>
          </div>

          <div class="deck-card">
            <div class="deck-head">
              <span>Moan Default Resolver · Routing &amp; Voice-Steal</span>
              <button class="mini-btn" id="resolveMoanBtn">Resolve Now</button>
            </div>
            <div class="moan-log" id="moanLog"></div>
          </div>
        </div>
      </section>

      <!-- === 88-KEY PLAYABLE KEYBOARD === -->
      <section class="kbd-dock">
        <div class="kbd-bar">
          <span>88-KEY AUDITION KEYBOARD · Keys <strong style="color:var(--text);">A W S E D F T G Y H U J K</strong> · Octave <strong id="octReadout" style="color:var(--accent);">C4</strong> (<button class="mini-btn" id="octDown">Z -</button> <button class="mini-btn" id="octUp">X +</button>)</span>
          <span id="activeRangeReadout">Playable Range: G3–G7</span>
        </div>
        <div class="kbd-scroll">
          <div class="kbd-keys" id="pianoKeys"></div>
        </div>
      </section>
    </div>

    <div class="rack-cheek right">
      <div class="screw"></div>
      <div class="screw"></div>
      <div class="screw"></div>
    </div>
  </main>
</div>

<script>
// === EMBEDDED 61-INSTRUMENT SCHEMA ===
const SCHEMA = __SCHEMA_JSON__;

// === FAMILY METADATA & DEFAULT HARMONIC PROFILES ===
const FAMILY_META = {
  strings: {
    label: "Strings", accent: "#f59e0b", accent2: "#fbbf24",
    harmonics: [1.0, 0.72, 0.56, 0.42, 0.34, 0.25, 0.20, 0.16, 0.12, 0.09, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02],
    env: { a: 0.14, d: 0.22, s: 0.78, r: 0.35, curve: 0.55 },
    hint: "Drag Bow Slider (Sul Tasto ↔ Sul Ponticello) · Click Bridge for Sordino"
  },
  brass: {
    label: "Brass", accent: "#a855f7", accent2: "#38bdf8",
    harmonics: [0.95, 0.88, 0.78, 0.65, 0.54, 0.44, 0.35, 0.28, 0.21, 0.16, 0.12, 0.09, 0.07, 0.05, 0.04, 0.03],
    env: { a: 0.08, d: 0.18, s: 0.82, r: 0.22, curve: 0.45 },
    hint: "Drag Mouthpiece Airflow · Click Valves · Select Bell Mute"
  },
  flutes: {
    label: "Flutes", accent: "#22d3ee", accent2: "#67e8f9",
    harmonics: [1.0, 0.46, 0.22, 0.11, 0.06, 0.04, 0.02, 0.015, 0.01, 0.01, 0.008, 0.006, 0.005, 0.004, 0.003, 0.002],
    env: { a: 0.11, d: 0.15, s: 0.80, r: 0.26, curve: 0.60 },
    hint: "Drag Embouchure Jet Angle · Click Tone Holes · Switch Bore Profile"
  },
  reeds: {
    label: "Reeds", accent: "#f59e0b", accent2: "#10b981",
    harmonics: [1.0, 0.32, 0.76, 0.24, 0.52, 0.18, 0.34, 0.12, 0.22, 0.08, 0.14, 0.06, 0.09, 0.04, 0.06, 0.03],
    env: { a: 0.07, d: 0.16, s: 0.80, r: 0.20, curve: 0.50 },
    hint: "Drag Mouthpiece Reed Bite / Subtone · Drag Bell Formant Halo"
  },
  pianos: {
    label: "Pianos", accent: "#fbbf24", accent2: "#f59e0b",
    harmonics: [1.0, 0.64, 0.45, 0.31, 0.22, 0.16, 0.11, 0.08, 0.06, 0.045, 0.035, 0.025, 0.02, 0.015, 0.01, 0.008],
    env: { a: 0.01, d: 0.58, s: 0.18, r: 0.48, curve: 0.35 },
    hint: "Drag Lid Angle (0°–65°) · Click Foot Pedals · Slide Mint ↔ Wornout"
  },
  drums: {
    label: "Drums", accent: "#f97316", accent2: "#fb923c",
    harmonics: [1.0, 0.42, 0.68, 0.36, 0.51, 0.29, 0.44, 0.26, 0.33, 0.22, 0.28, 0.18, 0.21, 0.15, 0.17, 0.12],
    env: { a: 0.005, d: 0.26, s: 0.02, r: 0.18, curve: 0.25 },
    hint: "Click Any Kit Piece to Audition · Drag Snare Center ↔ Rimshot Target"
  },
  basses: {
    label: "Basses", accent: "#fb923c", accent2: "#38bdf8",
    harmonics: [1.0, 0.78, 0.48, 0.28, 0.18, 0.12, 0.08, 0.05, 0.04, 0.03, 0.02, 0.015, 0.012, 0.01, 0.008, 0.006],
    env: { a: 0.012, d: 0.45, s: 0.28, r: 0.26, curve: 0.40 },
    hint: "Drag Pluck Position Wedge · Click Pickup Halos · Switch Play Style"
  },
  plucked: {
    label: "Plucked", accent: "#38bdf8", accent2: "#10b981",
    harmonics: [1.0, 0.68, 0.52, 0.38, 0.26, 0.19, 0.14, 0.10, 0.075, 0.055, 0.04, 0.03, 0.024, 0.018, 0.014, 0.01],
    env: { a: 0.008, d: 0.52, s: 0.12, r: 0.42, curve: 0.38 },
    hint: "Drag Pluck Position Plectrum · Watch Live Standing-Wave Modal Rings"
  }
};

// === GLOBAL APPLICATION STATE ===
const state = {
  inst: SCHEMA[0],
  mode: "easy",
  labTab: "harmonics",
  famFilter: "all",
  search: "",
  proGroup: "All",
  params: {},
  harmonics: [...FAMILY_META.strings.harmonics],
  eqBands: [
    { name: "Sub", hz: "60Hz", gain: 0.5 },
    { name: "Warmth", hz: "180Hz", gain: 1.5 },
    { name: "Mud", hz: "420Hz", gain: -1.0 },
    { name: "Body", hz: "1.0k", gain: 1.2 },
    { name: "Presence", hz: "2.8k", gain: 2.0 },
    { name: "Brilliance", hz: "6.5k", gain: 1.0 },
    { name: "Air", hz: "14k", gain: 0.8 }
  ],
  env: { ...FAMILY_META.strings.env },
  meters: { pitch: 0.5, vibrato: 0.18, velocity: 0.82, expression: 0.75 },
  mic: { x: 0.5, y: 0.42 },
  masterGain: 0.78,
  wear: { age: 0.18, mech: 0.15, humidity: 0.45, fatigue: 0.12, thermal: 0.20 },
  morph: { x: 0.5, y: 0.5 },
  octave: 4,
  activeNote: 69,
  activeNotes: new Set(),
  // Diegetic extra states
  brassValves: [false, false, false],
  brassMute: 0, // 0 Open, 1 Straight, 2 Cup, 3 Harmon Wah
  fluteBore: 0, // 0 Open Cylinder, 1 Closed Panpipe, 2 Conical Traverso
  fluteHoles: [true, true, true, false, true, false],
  pianoLid: 0.68,
  drumSelected: "snare",
  bassPickup: 2, // 0 Neck, 1 Bridge, 2 Both
  // Ensemble / PolySWAM / SYMP
  polyLock: true,
  human: { pitch: 0.28, time: 0.34, window: 0.42 },
  hallSections: [
    { id: "violins", name: "Violins", instId: "sec_violin", x: 0.25, y: 0.58, color: "#f59e0b", range: [55, 100] },
    { id: "violas",  name: "Violas",  instId: "sec_viola",  x: 0.43, y: 0.45, color: "#38bdf8", range: [48, 86] },
    { id: "cellos",  name: "Cellos",  instId: "sec_cello",  x: 0.70, y: 0.58, color: "#10b981", range: [36, 76] },
    { id: "horns",   name: "Horns",   instId: "french_horn_f", x: 0.52, y: 0.24, color: "#a855f7", range: [41, 77] }
  ],
  ortf: { x: 0.5, y: 0.82 },
  sympSlots: [
    { ch: 1, instId: "solo_violin", solo: false, mute: false, vol: 0.82 },
    { ch: 2, instId: "sec_viola",   solo: false, mute: false, vol: 0.76 },
    { ch: 3, instId: "sec_cello",   solo: false, mute: false, vol: 0.80 },
    { ch: 4, instId: "french_horn_f", solo: false, mute: false, vol: 0.74 }
  ],
  vuLevel: 0.08,
  wavePhase: 0,
  stringExcite: 0.0
};

// === UTILITY HELPERS ===
const NOTE_NAMES = ["C","C#","D","D#","E","F","F#","G","G#","A","A#","B"];
function midiToName(m) { return NOTE_NAMES[m % 12] + (Math.floor(m / 12) - 1); }
function midiToFreq(m) { return 440 * Math.pow(2, (m - 69) / 12); }
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

function initParamsForInstrument(inst) {
  const p = {};
  inst.pro.forEach(pr => { p[pr.id] = pr.bipolar ? 0.5 : 0.35; });
  inst.easy.forEach(e => { p[e.id] = e.default; });
  state.params = p;
  const fm = FAMILY_META[inst.family] || FAMILY_META.strings;
  state.harmonics = [...fm.harmonics];
  state.env = { ...fm.env };
  state.meters.vibrato = p.vibrato_depth !== undefined ? p.vibrato_depth : 0.18;
  state.meters.expression = p.expression !== undefined ? p.expression : (p.dynamics !== undefined ? p.dynamics : 0.75);
  state.mic.x = p.angle !== undefined ? p.angle : 0.5;
  state.mic.y = p.room !== undefined ? (1 - p.room * 0.75) : 0.45;
  state.proGroup = "All";
}

// === WEB AUDIO API ADDITIVE HARMONIC & DRUM SYNTH ===
let audioCtx = null;
let masterGainNode = null;
let eqLowNode = null, eqMidNode = null, eqHighNode = null;
let sordinoFilter = null;
let delayNode = null, delayFeedback = null, delayWet = null;
const activeVoices = new Map();
const activeRustVoices = new Map();
let rustBridgeOnline = false;
let wasmWorkletNode = null;
let wasmWorkletReady = false;
let wasmInitStarted = false;
let shiftSustainDown = false;
let releaseSec = 0.55;
const sustainedRustNotes = new Set();

function sendWasmMsg(msg) {
  if (wasmWorkletNode && wasmWorkletReady) {
    wasmWorkletNode.port.postMessage(msg);
    return true;
  }
  return false;
}

function sendWasmControl(id, normVal) {
  if (!wasmWorkletNode || !wasmWorkletReady) return;
  const v = clamp(normVal, 0, 1);
  const spec = (state.inst.pro || []).find(c => c.id === id);
  if (!spec) return;
  if (spec.cc !== null && spec.cc !== undefined) {
    wasmWorkletNode.port.postMessage({ type: "cc", cc: spec.cc, value: Math.round(v * 127) });
  } else if (spec.nrpn !== undefined) {
    const v14 = Math.round(v * 16383);
    wasmWorkletNode.port.postMessage({ type: "cc", cc: 99, value: 0 });
    wasmWorkletNode.port.postMessage({ type: "cc", cc: 98, value: spec.nrpn & 127 });
    wasmWorkletNode.port.postMessage({ type: "cc", cc: 6, value: (v14 >> 7) & 127 });
    wasmWorkletNode.port.postMessage({ type: "cc", cc: 38, value: v14 & 127 });
  }
}

async function initWasmWorklet() {
  if (wasmInitStarted || !audioCtx || !audioCtx.audioWorklet) return;
  wasmInitStarted = true;
  try {
    await audioCtx.audioWorklet.addModule("pms-worklet.js");
    const wasmResp = await fetch("pms_rt.wasm", { cache: "no-store" });
    if (!wasmResp.ok) return;
    const wasmBytes = await wasmResp.arrayBuffer();
    const progIdx = Math.max(0, SCHEMA.findIndex(x => x.id === state.inst.id));
    const node = new AudioWorkletNode(audioCtx, "pms-rt-processor", {
      numberOfInputs: 0,
      numberOfOutputs: 1,
      outputChannelCount: [2],
      processorOptions: { wasmBytes, program: progIdx },
    });
    const outGain = audioCtx.createGain();
    outGain.gain.value = clamp(state.masterGain * 1.15, 0.1, 1.8);
    node.connect(outGain);
    outGain.connect(audioCtx.destination);
    node._outGain = outGain;
    node.port.onmessage = ev => {
      if (ev.data && ev.data.type === "ready") {
        wasmWorkletNode = node;
        wasmWorkletReady = true;
        const badge = document.getElementById("scopeNoteTag");
        if (badge) badge.textContent = "RUST WASM REAL-TIME";
        const st = document.getElementById("audioStatus");
        if (st) st.textContent = "● Rust WASM Real-Time (" + ev.data.sampleRate + " Hz)";
      }
    };
  } catch (err) {
    console.warn("WASM AudioWorklet unavailable, using HTTP/WebAudio fallback:", err);
  }
}

(async function checkRustBridge() {
  try {
    const r = await fetch("/api/health", { cache: "no-store" });
    if (r.ok) {
      const j = await r.json();
      if (j && j.ok) {
        rustBridgeOnline = true;
        const badge = document.getElementById("scopeNoteTag");
        if (badge) badge.textContent = "RUST 48kHz LIVE";
        const st = document.getElementById("audioStatus");
        if (st) st.textContent = "● Rust PMS 48 kHz LIVE";
      }
    }
  } catch (_) {
    rustBridgeOnline = false;
  }
})();

async function playRustNotes(notes, velNorm = 0.82, dur = 3.2, hold = 2.4) {
  ensureAudio();
  if (audioCtx && audioCtx.state === "suspended") {
    try { await audioCtx.resume(); } catch (_) {}
  }
  const primaryMidi = notes[0];
  try {
    const controls = {};
    for (const k of (state.touchedParams || [])) {
      const v = state.params[k];
      if (typeof v === "number" && Number.isFinite(v)) controls[k] = v;
    }
    // Always forward live Expression fader to sustained wind/brass/string engines
    if (["strings", "brass", "reeds", "flutes"].includes(state.inst.family)) {
      controls.expression = clamp(state.meters.expression, 0.08, 1.0);
    }
    const resp = await fetch("/api/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        id: state.inst.id,
        notes,
        dur,
        hold,
        vel: Math.round(clamp(velNorm * 127, 20, 127)),
        controls,
        wear: state.wear ? state.wear.age : 0,
      }),
    });
    if (!resp.ok) return false;
    const arr = await resp.arrayBuffer();
    const buf = await audioCtx.decodeAudioData(arr.slice(0));
    const src = audioCtx.createBufferSource();
    src.buffer = buf;
    const g = audioCtx.createGain();
    const t = audioCtx.currentTime;
    const exprGain = clamp(state.masterGain * (0.35 + 0.85 * state.meters.expression), 0.05, 1.5);
    g.gain.setValueAtTime(exprGain, t);
    src.connect(g);
    g.connect(audioCtx.destination);
    // Stop any previous instance of the same note
    if (activeRustVoices.has(primaryMidi)) {
      const prev = activeRustVoices.get(primaryMidi);
      try { prev.src.stop(); } catch (_) {}
    }
    const entry = { src, gain: g, released: false };
    activeRustVoices.set(primaryMidi, entry);
    src.onended = () => {
      if (activeRustVoices.get(primaryMidi) === entry) activeRustVoices.delete(primaryMidi);
    };
    src.start(0);
    // If key was already released while the ~20ms render was in flight, release cleanly now!
    if (state.inst.family !== "drums" && !state.activeNotes.has(primaryMidi)) {
      releaseRustVoice(primaryMidi);
    }
    return true;
  } catch (err) {
    console.warn("Rust bridge audio error:", err);
    return false;
  }
}

function releaseRustVoice(midi) {
  const v = activeRustVoices.get(midi);
  if (!v || v.released || !audioCtx) return;
  if (shiftSustainDown || (state.params.sustain_pedal || 0) > 0.5) {
    sustainedRustNotes.add(midi);
    return;
  }
  v.released = true;
  sustainedRustNotes.delete(midi);
  const t = audioCtx.currentTime;
  const rel = clamp(releaseSec, 0.04, 2.8);
  v.gain.gain.cancelScheduledValues(t);
  v.gain.gain.setValueAtTime(Math.max(0.0005, v.gain.gain.value), t);
  v.gain.gain.exponentialRampToValueAtTime(0.0001, t + rel);
  try { v.src.stop(t + rel + 0.04); } catch (_) {}
}

function ensureAudio() {
  if (!audioCtx) {
    const AC = window.AudioContext || window.webkitAudioContext;
    audioCtx = new AC();
    masterGainNode = audioCtx.createGain();
    masterGainNode.gain.value = state.masterGain * 0.42;

    eqLowNode = audioCtx.createBiquadFilter(); eqLowNode.type = "lowshelf"; eqLowNode.frequency.value = 180;
    eqMidNode = audioCtx.createBiquadFilter(); eqMidNode.type = "peaking"; eqMidNode.frequency.value = 1200; eqMidNode.Q.value = 0.9;
    eqHighNode = audioCtx.createBiquadFilter(); eqHighNode.type = "highshelf"; eqHighNode.frequency.value = 5200;

    sordinoFilter = audioCtx.createBiquadFilter(); sordinoFilter.type = "lowpass"; sordinoFilter.frequency.value = 14000;

    delayNode = audioCtx.createDelay(1.0); delayNode.delayTime.value = 0.19;
    delayFeedback = audioCtx.createGain(); delayFeedback.gain.value = 0.28;
    delayWet = audioCtx.createGain(); delayWet.gain.value = 0.22;

    eqLowNode.connect(eqMidNode);
    eqMidNode.connect(eqHighNode);
    eqHighNode.connect(sordinoFilter);
    sordinoFilter.connect(masterGainNode);
    sordinoFilter.connect(delayNode);
    delayNode.connect(delayFeedback);
    delayFeedback.connect(delayNode);
    delayNode.connect(delayWet);
    delayWet.connect(masterGainNode);
    masterGainNode.connect(audioCtx.destination);
  }
  if (audioCtx.state === "suspended") audioCtx.resume();
  if (!wasmInitStarted && location.protocol !== "file:") initWasmWorklet();
  updateAudioGlobals();
}

function updateAudioGlobals() {
  if (!audioCtx) return;
  const t = audioCtx.currentTime;
  masterGainNode.gain.setTargetAtTime(state.masterGain * 0.45, t, 0.02);
  const lowG = (state.eqBands[0].gain + state.eqBands[1].gain) * 0.5;
  const midG = (state.eqBands[2].gain + state.eqBands[3].gain + state.eqBands[4].gain) * 0.33;
  const hiG  = (state.eqBands[5].gain + state.eqBands[6].gain) * 0.5;
  eqLowNode.gain.setTargetAtTime(lowG, t, 0.03);
  eqMidNode.gain.setTargetAtTime(midG, t, 0.03);
  eqHighNode.gain.setTargetAtTime(hiG, t, 0.03);

  // Sordino / Mute / Piano lid lowpass shaping
  let cutoff = 16000;
  if (state.inst.family === "strings" && (state.params.sordino || 0) > 0.4) cutoff = 2600;
  if (state.inst.family === "brass" && state.brassMute > 0) cutoff = [16000, 3400, 2100, 4200][state.brassMute];
  if (state.inst.family === "pianos") cutoff = 2200 + state.pianoLid * 13000;
  cutoff *= (1 - state.wear.fatigue * 0.45);
  sordinoFilter.frequency.setTargetAtTime(clamp(cutoff, 700, 18000), t, 0.04);

  const roomAmt = clamp((1 - state.mic.y) * 0.65, 0.04, 0.6);
  delayWet.gain.setTargetAtTime(roomAmt, t, 0.05);
  delayFeedback.gain.setTargetAtTime(clamp(roomAmt * 0.65, 0.08, 0.55), t, 0.05);
}

function buildPeriodicWave() {
  const n = state.harmonics.length;
  const real = new Float32Array(n + 1);
  const imag = new Float32Array(n + 1);
  const brightMod = clamp(0.6 + (state.params.bow_position || state.params.brassiness || state.params.brightness || state.params.pluck_position || 0.5) * 0.8, 0.4, 1.5);
  for (let i = 1; i <= n; i++) {
    const tilt = Math.pow(i, (brightMod - 1) * 0.35);
    imag[i] = clamp(state.harmonics[i - 1] * tilt, 0, 1.2);
  }
  return audioCtx.createPeriodicWave(real, imag, { disableNormalization: false });
}

function triggerDrumPiece(piece) {
  ensureAudio();
  const t = audioCtx.currentTime;
  state.vuLevel = 0.92;
  state.stringExcite = 1.0;
  if (wasmWorkletReady) {
    const gmMap = { kick: 36, snare: 38, hihat: 42, tom1: 48, tom2: 45, floortom: 43, crash: 49, ride: 51 };
    const n = gmMap[piece] || 38;
    sendWasmMsg({ type: "noteOn", note: n, velocity: Math.round(clamp((state.meters.velocity || 0.86) * 127, 20, 127)) });
    return;
  }
  if (rustBridgeOnline) {
    const gmMap = { kick: 36, snare: 38, hihat: 42, tom1: 48, tom2: 45, floortom: 43, crash: 49, ride: 51 };
    playRustNotes([gmMap[piece] || 38], state.meters.velocity || 0.86, 1.6, 0.25);
    return;
  }
  const strikePos = state.params.strike_pos !== undefined ? state.params.strike_pos : 0.25;

  if (piece === "kick") {
    const osc = audioCtx.createOscillator();
    const g = audioCtx.createGain();
    osc.frequency.setValueAtTime(145, t);
    osc.frequency.exponentialRampToValueAtTime(42, t + 0.14);
    g.gain.setValueAtTime(0.95, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.38);
    osc.connect(g); g.connect(eqLowNode);
    osc.start(t); osc.stop(t + 0.4);
  } else if (piece === "snare") {
    const osc = audioCtx.createOscillator();
    const og = audioCtx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(195 + strikePos * 110, t);
    osc.frequency.exponentialRampToValueAtTime(125, t + 0.11);
    og.gain.setValueAtTime(0.6, t);
    og.gain.exponentialRampToValueAtTime(0.001, t + 0.18);
    osc.connect(og); og.connect(eqLowNode);
    osc.start(t); osc.stop(t + 0.2);

    const buf = audioCtx.createBuffer(1, audioCtx.sampleRate * 0.25, audioCtx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1);
    const noise = audioCtx.createBufferSource(); noise.buffer = buf;
    const hp = audioCtx.createBiquadFilter(); hp.type = "bandpass"; hp.frequency.value = 1400 + strikePos * 2600;
    const ng = audioCtx.createGain();
    ng.gain.setValueAtTime(0.65 * (0.3 + (state.params.snare_wires ?? 0.9) * 0.7), t);
    ng.gain.exponentialRampToValueAtTime(0.001, t + 0.22);
    noise.connect(hp); hp.connect(ng); ng.connect(eqLowNode);
    noise.start(t);
  } else if (piece === "hihat" || piece === "crash" || piece === "ride") {
    const dur = piece === "hihat" ? (0.07 + (state.params.hihat_open || 0) * 0.38) : (piece === "ride" ? 1.1 : 1.4);
    const buf = audioCtx.createBuffer(1, Math.floor(audioCtx.sampleRate * dur), audioCtx.sampleRate);
    const d = buf.getChannelData(0);
    for (let i = 0; i < d.length; i++) d[i] = (Math.random() * 2 - 1);
    const noise = audioCtx.createBufferSource(); noise.buffer = buf;
    const hp = audioCtx.createBiquadFilter(); hp.type = "highpass";
    hp.frequency.value = piece === "hihat" ? 6800 : (piece === "ride" ? 4200 : 3200);
    const g = audioCtx.createGain();
    g.gain.setValueAtTime(0.45, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    noise.connect(hp); hp.connect(g); g.connect(eqLowNode);
    noise.start(t);
  } else {
    // Toms
    const baseF = piece === "tom1" ? 165 : (piece === "tom2" ? 128 : 92);
    const osc = audioCtx.createOscillator();
    const g = audioCtx.createGain();
    osc.frequency.setValueAtTime(baseF * 1.35, t);
    osc.frequency.exponentialRampToValueAtTime(baseF, t + 0.16);
    g.gain.setValueAtTime(0.75, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.38);
    osc.connect(g); g.connect(eqLowNode);
    osc.start(t); osc.stop(t + 0.4);
  }
}

function noteOn(midi, vel = state.meters.velocity) {
  ensureAudio();
  state.activeNote = midi;
  state.activeNotes.add(midi);
  state.stringExcite = 1.0;
  state.vuLevel = clamp(0.45 + vel * 0.5, 0.2, 0.98);
  highlightKey(midi, true);
  document.getElementById("scopeNoteTag").textContent = midiToName(midi);

  if (state.inst.family === "drums") {
    const map = ["kick","snare","hihat","tom1","tom2","floortom","crash","ride"];
    const piece = map[midi % map.length];
    state.drumSelected = piece;
    triggerDrumPiece(piece);
    renderDiegeticStage();
    return;
  }

  if (wasmWorkletReady) {
    sendWasmMsg({ type: "noteOn", note: midi, velocity: Math.round(clamp(vel * 127, 16, 127)) });
    return;
  }

  if (rustBridgeOnline) {
    playRustNotes([midi], vel, 2.2, 1.2);
    return;
  }

  if (activeVoices.has(midi)) noteOff(midi);

  const t = audioCtx.currentTime;
  const pitchBendSemi = (state.meters.pitch - 0.5) * 4;
  const detuneCents = (state.wear.age * 14 + state.wear.thermal * 10) * (Math.random() - 0.5);
  const freq = midiToFreq(midi + pitchBendSemi) * Math.pow(2, detuneCents / 1200);

  const osc = audioCtx.createOscillator();
  osc.setPeriodicWave(buildPeriodicWave());
  osc.frequency.setValueAtTime(freq, t);

  // Vibrato LFO
  const lfo = audioCtx.createOscillator();
  const lfoGain = audioCtx.createGain();
  lfo.frequency.value = 5.4;
  lfoGain.gain.value = state.meters.vibrato * freq * 0.018;
  lfo.connect(lfoGain);
  lfoGain.connect(osc.frequency);
  lfo.start(t);

  // Envelope from Bezier Lab
  const envGain = audioCtx.createGain();
  const atk = Math.max(0.005, state.env.a * 0.8);
  const dec = Math.max(0.04, state.env.d * 1.1);
  const sus = clamp(state.env.s, 0.02, 1.0);
  const peak = clamp(vel * (0.45 + state.meters.expression * 0.55), 0.08, 0.95);

  envGain.gain.setValueAtTime(0.0001, t);
  envGain.gain.linearRampToValueAtTime(peak, t + atk);
  envGain.gain.exponentialRampToValueAtTime(Math.max(0.001, peak * sus), t + atk + dec);

  osc.connect(envGain);
  envGain.connect(eqLowNode);
  osc.start(t);

  activeVoices.set(midi, { osc, lfo, envGain, freq });
}

function noteOff(midi) {
  state.activeNotes.delete(midi);
  highlightKey(midi, false);
  if (wasmWorkletReady) {
    sendWasmMsg({ type: "noteOff", note: midi, releaseVelocity: 64 });
    return;
  }
  if (rustBridgeOnline) {
    releaseRustVoice(midi);
  }
  const v = activeVoices.get(midi);
  if (!v || !audioCtx) return;
  const t = audioCtx.currentTime;
  const rel = Math.max(0.04, state.env.r * 1.2 + ((state.params.sustain_pedal || 0) * 1.4));
  v.envGain.gain.cancelScheduledValues(t);
  v.envGain.gain.setValueAtTime(Math.max(0.001, v.envGain.gain.value), t);
  v.envGain.gain.exponentialRampToValueAtTime(0.0001, t + rel);
  v.osc.stop(t + rel + 0.03);
  v.lfo.stop(t + rel + 0.03);
  activeVoices.delete(midi);
}

function panicAll() {
  if (wasmWorkletReady) sendWasmMsg({ type: "panic" });
  [...activeVoices.keys()].forEach(m => noteOff(m));
  activeRustVoices.forEach(v => { try { v.src.stop(); } catch (_) {} });
  activeRustVoices.clear();
  state.activeNotes.clear();
  document.querySelectorAll(".key-w.active, .key-b.active").forEach(k => k.classList.remove("active"));
}

// === SELECT INSTRUMENT & APPLY ADAPTIVE THEME ===
function selectInstrument(inst) {
  state.inst = inst;
  state.touchedParams = new Set();
  if (wasmWorkletReady) {
    const idx = SCHEMA.findIndex(x => x.id === inst.id);
    if (idx >= 0) sendWasmMsg({ type: "program", index: idx });
  }
  document.body.setAttribute("data-family", inst.family);
  initParamsForInstrument(inst);

  const rangeStr = `${midiToName(inst.range[0])}–${midiToName(inst.range[1])}`;
  document.getElementById("topInstName").textContent = inst.name;
  document.getElementById("topInstFam").textContent = `${inst.family.toUpperCase()} · ${rangeStr} · ${inst.pro.length} PRO PARAMS`;
  document.getElementById("stageInstTitle").textContent = inst.name;
  document.getElementById("stageFamilyTag").textContent = inst.family.toUpperCase();
  document.getElementById("stageHint").textContent = (FAMILY_META[inst.family] || FAMILY_META.strings).hint;
  document.getElementById("activeRangeReadout").textContent = `Playable Range: ${rangeStr} (MIDI ${inst.range[0]}–${inst.range[1]})`;

  renderBrowserList();
  renderDiegeticStage();
  renderEasyKnobs();
  renderProMatrix();
  renderKeyboard();
  updateMetersUI();
  updateAudioGlobals();
  drawEditorCanvas();
  drawMicPad();
}

// === INSTRUMENT BROWSER ===
function renderFamilyFilters() {
  const fams = ["all", "strings", "brass", "flutes", "reeds", "pianos", "drums", "basses", "plucked"];
  const wrap = document.getElementById("famFilters");
  wrap.innerHTML = "";
  fams.forEach(f => {
    const b = document.createElement("button");
    b.className = "fam-pill" + (state.famFilter === f ? " active" : "");
    b.textContent = f;
    b.onclick = () => { state.famFilter = f; renderFamilyFilters(); renderBrowserList(); };
    wrap.appendChild(b);
  });
}

function renderBrowserList() {
  const list = document.getElementById("instList");
  const q = state.search.trim().toLowerCase();
  const filtered = SCHEMA.filter(x =>
    (state.famFilter === "all" || x.family === state.famFilter) &&
    (!q || x.name.toLowerCase().includes(q) || x.family.includes(q))
  );
  document.getElementById("instCountBadge").textContent = `${filtered.length}/61`;
  list.innerHTML = "";
  filtered.forEach(inst => {
    const row = document.createElement("div");
    row.className = "inst-row" + (inst.id === state.inst.id ? " active" : "");
    row.innerHTML = `<span>${inst.name}</span><span class="inst-row-fam">${inst.family}</span>`;
    row.onclick = () => selectInstrument(inst);
    list.appendChild(row);
  });
}

// === PARAMETER SYNC HELPER ===
function setParam(id, val, skipStage = false) {
  const v = clamp(val, 0, 1);
  state.params[id] = v;
  if (!state.touchedParams) state.touchedParams = new Set();
  state.touchedParams.add(id);
  if (wasmWorkletReady) sendWasmControl(id, v);
  if (id === "vibrato_depth") state.meters.vibrato = v;
  if (id === "expression" || id === "dynamics") {
    state.meters.expression = v;
    if (audioCtx) {
      const t = audioCtx.currentTime;
      const gVal = clamp(state.masterGain * (0.35 + 0.85 * v), 0.05, 1.5);
      activeRustVoices.forEach(rv => { if (!rv.released) rv.gain.gain.setTargetAtTime(gVal, t, 0.025); });
    }
  }
  if (id === "angle") state.mic.x = v;
  if (id === "room" || id === "room_size") state.mic.y = 1 - v * 0.78;
  state.stringExcite = Math.min(1, state.stringExcite + 0.35);

  // Sync harmonics slightly with brightness/bow_position/brassiness
  if (["bow_position","brassiness","brightness","pluck_position","formant_shift","tone"].includes(id)) {
    const base = (FAMILY_META[state.inst.family] || FAMILY_META.strings).harmonics;
    for (let i = 1; i < 16; i++) {
      const factor = 0.45 + v * 1.1;
      state.harmonics[i] = clamp(base[i] * Math.pow(factor, i * 0.22), 0.005, 1);
    }
  }
  updateMetersUI();
  updateEasyKnobVisuals();
  updateProSliderVisual(id, v);
  updateAudioGlobals();
  drawEditorCanvas();
  drawMicPad();
  if (!skipStage) renderDiegeticStage();
}

// === 61-INSTRUMENT ARCHITECTURAL MODEL SPECS ===
const INST_SPECS = {
  // Strings (8)
  solo_violin: { model: "CREMONA SOLO VIOLIN", arch: "SPRUCE ARCHTOP · EBONY BOARD · 14\" SCALE", players: 1, tone: ["#a1521a","#692d0c","#361405"], stroke: "#d9843b" },
  solo_viola:  { model: "ALTO SOLO VIOLA", arch: "DEEP AMBER MAPLE · 16.5\" BODY · C3–E6", players: 1, tone: ["#873510","#541d07","#290c03"], stroke: "#c96f2d" },
  solo_cello:  { model: "CONCERT SOLO CELLO", arch: "CHESTNUT ARCHED BODY · STEEL ENDPIN · C2–C6", players: 1, tone: ["#7c2d12","#4a1808","#210903"], stroke: "#c26029", endpin: true },
  solo_bass:   { model: "ORCHESTRAL DOUBLE BASS", arch: "SLOPED SHOULDERS · BRASS GEAR TUNERS · E1–G4", players: 1, tone: ["#592614","#36150a","#170804"], stroke: "#9e5936", endpin: true, sloped: true },
  sec_violin:  { model: "FIRST VIOLIN SECTION", arch: "14 PLAYERS · 7 ORCHESTRAL DESKS · DIVISI", players: 14, tone: ["#a1521a","#692d0c","#361405"], stroke: "#d9843b" },
  sec_viola:   { model: "VIOLA SECTION", arch: "10 PLAYERS · 5 ORCHESTRAL DESKS · WARM ALTO", players: 10, tone: ["#873510","#541d07","#290c03"], stroke: "#c96f2d" },
  sec_cello:   { model: "CELLO SECTION", arch: "8 PLAYERS · 4 ORCHESTRAL DESKS · ENDPIN RESONANCE", players: 8, tone: ["#7c2d12","#4a1808","#210903"], stroke: "#c26029", endpin: true },
  sec_bass:    { model: "CONTRABASS SECTION", arch: "6 PLAYERS · 3 DESKS · SLOPED SHOULDERS + ENDPIN", players: 6, tone: ["#592614","#36150a","#170804"], stroke: "#9e5936", endpin: true, sloped: true },
  // Brass (15)
  bb_trumpet:          { model: "Bb CONCERT TRUMPET", arch: "YELLOW BRASS · 3 PISTON VALVES · 4.8\" BELL", shape: "trumpet", finish: "gold", valves: 3 },
  c_trumpet:           { model: "C ORCHESTRAL TRUMPET", arch: "SILVER-PLATED BORE · 3 PISTON VALVES · COMPACT", shape: "trumpet", finish: "silver", valves: 3 },
  piccolo_trumpet:     { model: "Bb/A PICCOLO TRUMPET", arch: "HIGH-REGISTER COMPACT · 4 PISTON VALVES", shape: "piccolo_tpt", finish: "gold", valves: 4 },
  bb_flugelhorn:       { model: "Bb FLUGELHORN", arch: "ROSE BRASS · WIDE 6\" CONICAL BELL · 3 VALVES", shape: "flugel", finish: "rose", valves: 3 },
  eb_flugelhorn:       { model: "Eb SOPRANO FLUGELHORN", arch: "SILVER-GOLD CONICAL WRAP · WIDE BELL", shape: "flugel", finish: "silver", valves: 3 },
  alto_trombone:       { model: "Eb ALTO TROMBONE", arch: "COMPACT TELESCOPIC SLIDE · 7\" BRIGHT BELL", shape: "trombone", finish: "gold", rotors: 0, compact: true },
  tenor_trombone:      { model: "Bb STRAIGHT TENOR TROMBONE", arch: "FULL TELESCOPIC SLIDE · 8.5\" YELLOW BRASS", shape: "trombone", finish: "gold", rotors: 0 },
  tenor_bass_trombone: { model: "TENOR-BASS TROMBONE (F-ROTOR)", arch: "LARGE BORE · F-ATTACHMENT ROTARY TRIGGER", shape: "trombone", finish: "gold", rotors: 1 },
  bass_trombone:       { model: "DUAL-ROTOR BASS TROMBONE", arch: "ROSE BRASS · INDEPENDENT F/Gb ROTORS · 9.5\" BELL", shape: "trombone", finish: "rose", rotors: 2 },
  double_bass_trombone:{ model: "CONTRABASS TROMBONE", arch: "DOUBLE-LOOP WRAP · EXTENDED DOUBLE SLIDE · 10.5\" BELL", shape: "trombone", finish: "dark", rotors: 2, double: true },
  french_horn_f:       { model: "SINGLE F FRENCH HORN", arch: "CIRCULAR COIL · 3 ROTARY PADDLES · HAND-IN-BELL", shape: "horn", finish: "gold", dbl: false },
  french_horn_bb:      { model: "DOUBLE Bb/F FRENCH HORN", arch: "DUAL CONCENTRIC COIL · 4 ROTORS · NICKEL-SILVER", shape: "horn", finish: "silver", dbl: true },
  euphonium:           { model: "COMPENSATING EUPHONIUM", arch: "UPRIGHT CONICAL BORE · 4 VALVES · 12\" UPWARD BELL", shape: "euph", finish: "gold" },
  bass_tuba:           { model: "F/Eb ORCHESTRAL BASS TUBA", arch: "UPRIGHT WIDE COIL · 4 FRONT VALVES · 16\" BELL", shape: "tuba", finish: "gold", mega: false },
  contrabass_tuba:     { model: "BBb/CC CONTRABASS TUBA", arch: "MASSIVE UPRIGHT 6/4 BORE · 5 VALVES · 20\" BELL", shape: "tuba", finish: "rose", mega: true },
  // Reeds (11)
  bb_clarinet:    { model: "Bb BOEHM CLARINET", arch: "AFRICAN GRENADILLA WOOD · 17 SILVER KEYS", shape: "clarinet", compact: false },
  eb_clarinet:    { model: "Eb SOPRANO CLARINET", arch: "COMPACT HIGH-REGISTER GRENADILLA · BRIGHT RING", shape: "clarinet", compact: true },
  bass_clarinet:  { model: "LOW-C BASS CLARINET", arch: "CURVED SILVER NECK · UPTURNED METAL BELL", shape: "bass_clar" },
  soprano_sax:    { model: "STRAIGHT SOPRANO SAX", arch: "LINEAR CONICAL BRASS TUBE · HIGH F# KEY", shape: "sop_sax" },
  alto_sax:       { model: "Eb ALTO SAXOPHONE", arch: "CLASSIC J-CURVE GOLD LACQUER · PEARL TOUCHES", shape: "alto_sax" },
  tenor_sax:      { model: "Bb TENOR SAXOPHONE", arch: "S-SHAPED SWAN NECK · HONEY BRONZE LACQUER", shape: "tenor_sax" },
  baritone_sax:   { model: "LOW-A BARITONE SAXOPHONE", arch: "SIGNATURE UPPER LOOP CROOK · MASSIVE BELL", shape: "bari_sax" },
  oboe:           { model: "CONSERVATORY OBOE", arch: "SLENDER EBONY BORE · EXPOSED DOUBLE-REED STAPLE", shape: "oboe" },
  english_horn:   { model: "ENGLISH HORN (COR ANGLAIS)", arch: "CURVED SILVER BOCAL · BULBOUS PEAR BELL (LIEBESFUSS)", shape: "eng_horn" },
  bassoon:        { model: "HECKEL SYSTEM BASSOON", arch: "FLAMED MAPLE DOUBLE BORE · SILVER S-BOCAL · IVORY RING", shape: "bassoon" },
  contrabassoon:  { model: "FOLDED CONTRABASSOON", arch: "DOUBLE-LOOP MAHOGANY U-TUBES · ARCHED METAL BELL", shape: "contra_bsn" },
  // Flutes (5)
  flute:      { model: "CONCERT C SILVER FLUTE", arch: "STERLING SILVER · OPEN-HOLE BOEHM · B-FOOT", shape: "c_flute" },
  piccolo:    { model: "CONCERT WOOD PICCOLO", arch: "HALF-SIZE GRENADILLA EBONY · CONICAL BORE", shape: "piccolo" },
  alto_flute: { model: "G ALTO FLUTE", arch: "EXTENDED WIDE-BORE SILVER-NICKEL · WARM LOW REGISTER", shape: "alto_flute" },
  bass_flute: { model: "C BASS FLUTE", arch: "J-CURVED U-RETURN HEADJOINT · LARGE ACOUSTIC BORE", shape: "bass_flute" },
  variflute:  { model: "VARIFLUTE ACOUSTIC MORPH", arch: "MORPHING BORE: CYLINDER / PANPIPE / BAROQUE TRAVERSO", shape: "variflute" },
  // Basses (7)
  p_bass:      { model: "PRECISION BASS (P-BASS)", arch: "3-TONE SUNBURST · TORTOISE GUARD · SPLIT-COIL PU", shape: "p_bass" },
  j_bass:      { model: "OFFSET JAZZ BASS (J-BASS)", arch: "OFFSET WAIST · DUAL SINGLE-COILS · CHROME CONTROL PLATE", shape: "j_bass" },
  musicman:    { model: "STINGRAY HUMBUCKER BASS", arch: "OVAL PICKGUARD · MASSIVE BRIDGE HUMBUCKER · 3+1 HEAD", shape: "musicman" },
  fretless:    { model: "UNLINED FRETLESS BASS", arch: "GLOSSY UNLINED EBONY FINGERBOARD · WALNUT + PIEZO", shape: "fretless" },
  upright:     { model: "CARVED ACOUSTIC UPRIGHT BASS", arch: "ARCHED SPRUCE TOP · F-HOLES · GUT/STEEL · ENDPIN", shape: "upright" },
  violin_bass: { model: "HÖFNER VIOLIN HOLLOWBODY", arch: "VIOLIN-SHAPED SUNBURST HOLLOWBODY · 30\" SHORT SCALE", shape: "violin_bass" },
  imperial6:   { model: "IMPERIAL 6-STRING BOUTIQUE", arch: "EXOTIC BURL MAPLE SINGLE-CUT · 6 STRINGS · DUAL SOAPBAR", shape: "imperial6" },
  // Plucked (4)
  concert_harp:     { model: "GILDED 47-STRING PEDAL HARP", arch: "FLUTED GOLD COLUMN · 7 DOUBLE-ACTION BRASS PEDALS", shape: "concert_harp" },
  celtic_harp:      { model: "34-STRING CELTIC LEVER HARP", arch: "CURVED MAHOGANY PILLAR · SILVER SHARPENING LEVERS", shape: "celtic_harp" },
  classical_guitar: { model: "SPRUCE CLASSICAL GUITAR", arch: "SLOTTED HEADSTOCK · MOSAIC ROSETTE · 6 NYLON STRINGS", shape: "classical" },
  guitar_arpeggios: { model: "CEDAR CUTAWAY FINGERSTYLE", arch: "VENETIAN CUTAWAY · WARM CEDAR TOP · STEEL STRINGS", shape: "cutaway" },
  // Pianos (6)
  concert_grand: { model: "9-FT EBONY CONCERT GRAND", arch: "CAST-IRON GILDED HARP · 0°–65° LID · 3 PEDALS", shape: "grand" },
  felt_upright:  { model: "STUDIO FELT UPRIGHT PIANO", arch: "VERTICAL MAHOGANY CASE · VISIBLE MUFFLER FELT RAIL", shape: "felt" },
  honky_tonk:    { model: "SALOON HONKY-TONK UPRIGHT", arch: "WEATHERED OAK · EXPOSED TACK HAMMERS · DETUNED CHORUS", shape: "honky" },
  fortepiano:    { model: "VIENNESE WALNUT FORTEPIANO", arch: "SLENDER WALNUT WING · INVERTED EBONY/IVORY KEYS", shape: "forte" },
  rhodes:        { model: "MARK I RHODES ELECTRIC PIANO", arch: "BLACK TOLEX · SILVER HARP · TUNED METAL TINES", shape: "rhodes" },
  wurlitzer:     { model: "WURLITZER 200A REED EP", arch: "SLANTED CONSOLE · TWIN SPEAKER GRILLES · STEEL REEDS", shape: "wurli" },
  // Drums (5)
  studio_kit:  { model: "WARM MAPLE 6PC STUDIO KIT", arch: "HONEY MAPLE SHELLS · 22\" KICK · BALANCED OVERHEAD", shell: "#b45309", rim: "#fbbf24", dblKick: false, china: false, jazz: false },
  rock_kit:    { model: "CHERRY BIRCH 7PC ROCK KIT", arch: "CHERRY RED BIRCH · 24\" PUNCH KICK · DUAL CRASHES", shell: "#991b1b", rim: "#f87171", dblKick: false, china: false, jazz: false, dualCrash: true },
  metal_kit:   { model: "CHROME 8PC DOUBLE-KICK METAL", arch: "TWIN 22\" CHROME KICKS · 3 RACK TOMS · SPIKED CHINA", shell: "#334155", rim: "#e2e8f0", dblKick: true, china: true, jazz: false },
  jazz_kit:    { model: "4PC VINTAGE SPARKLE BOP KIT", arch: "18\" SPARKLE KICK · 1 RACK + 1 FLOOR · SIZZLE RIVET RIDE", shell: "#a16207", rim: "#fde047", dblKick: false, china: false, jazz: true },
  extreme_kit: { model: "OBSIDIAN BLAST DOUBLE-KICK", arch: "MATTE OBSIDIAN SHELLS · TWIN TRIGGER KICKS · TRASH STACKS", shell: "#111318", rim: "#f97316", dblKick: true, china: true, stacks: true, jazz: false }
};

// === SHARED PHOTOREALISTIC STUDIO <defs> SHADER LIBRARY ===
function studioDefs(accent, accent2, extra = "") {
  return `<defs>
    <!-- Studio Lighting & Depth Filters -->
    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.2" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="stringGlow" x="-20%" y="-80%" width="140%" height="260%">
      <feGaussianBlur stdDeviation="2.6" result="sb"/>
      <feMerge><feMergeNode in="sb"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="softStudioShadow" x="-15%" y="-15%" width="135%" height="145%">
      <feDropShadow dx="0" dy="9" stdDeviation="6.5" flood-color="#000000" flood-opacity="0.72"/>
    </filter>
    <filter id="woodMicroGrain" x="0%" y="0%" width="100%" height="100%">
      <feTurbulence type="fractalNoise" baseFrequency="0.025 0.28" numOctaves="2" seed="7" result="noise"/>
      <feColorMatrix type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 0.14 0" in="noise" result="grain"/>
      <feComposite in="grain" in2="SourceGraphic" operator="atop"/>
    </filter>

    <!-- Overhead Studio Spotlight & Recessed Stage Bezel -->
    <radialGradient id="glassBezel" cx="50%" cy="6%" r="72%">
      <stop offset="0%" stop-color="${accent}" stop-opacity="0.18"/>
      <stop offset="48%" stop-color="${accent2}" stop-opacity="0.05"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>
    <radialGradient id="floorShadow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0.78"/>
      <stop offset="65%" stop-color="#000000" stop-opacity="0.32"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>

    <!-- Wood & Varnish Shaders -->
    <linearGradient id="woodSpruce" x1="0" y1="0" x2="0.9" y2="1">
      <stop offset="0%" stop-color="#f2d19b"/>
      <stop offset="28%" stop-color="#d8a35d"/>
      <stop offset="65%" stop-color="#a86d31"/>
      <stop offset="100%" stop-color="#5c3312"/>
    </linearGradient>
    <linearGradient id="woodViolin" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#d97a2b"/>
      <stop offset="25%" stop-color="#a84915"/>
      <stop offset="58%" stop-color="#782c0a"/>
      <stop offset="85%" stop-color="#4a1805"/>
      <stop offset="100%" stop-color="#270b02"/>
    </linearGradient>
    <linearGradient id="woodCello" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#b8541e"/>
      <stop offset="35%" stop-color="#7c2d12"/>
      <stop offset="72%" stop-color="#4a1808"/>
      <stop offset="100%" stop-color="#1f0802"/>
    </linearGradient>
    <linearGradient id="woodMahogany" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#a64424"/>
      <stop offset="32%" stop-color="#782813"/>
      <stop offset="70%" stop-color="#4a1509"/>
      <stop offset="100%" stop-color="#240903"/>
    </linearGradient>
    <linearGradient id="woodEbony" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#4b525e"/>
      <stop offset="18%" stop-color="#23262e"/>
      <stop offset="52%" stop-color="#111318"/>
      <stop offset="82%" stop-color="#1a1d24"/>
      <stop offset="100%" stop-color="#06070a"/>
    </linearGradient>
    <radialGradient id="woodSunburst" cx="46%" cy="50%" r="58%">
      <stop offset="0%" stop-color="#fbbf24"/>
      <stop offset="34%" stop-color="#d97706"/>
      <stop offset="64%" stop-color="#9a2b12"/>
      <stop offset="88%" stop-color="#3b0f06"/>
      <stop offset="100%" stop-color="#120503"/>
    </radialGradient>
    <linearGradient id="woodWalnut" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#925128"/>
      <stop offset="45%" stop-color="#5e2e14"/>
      <stop offset="100%" stop-color="#271106"/>
    </linearGradient>
    <linearGradient id="woodMaple" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#f6d58e"/>
      <stop offset="35%" stop-color="#cfa052"/>
      <stop offset="72%" stop-color="#986927"/>
      <stop offset="100%" stop-color="#57380f"/>
    </linearGradient>
    <pattern id="woodGrainPattern" width="24" height="6" patternUnits="userSpaceOnUse">
      <line x1="0" y1="1.2" x2="24" y2="1.2" stroke="rgba(255,220,175,0.08)" stroke-width="0.7"/>
      <line x1="0" y1="3.4" x2="24" y2="3.4" stroke="rgba(0,0,0,0.16)" stroke-width="0.9"/>
      <line x1="0" y1="5.2" x2="24" y2="5.2" stroke="rgba(0,0,0,0.09)" stroke-width="0.6"/>
    </pattern>
    <linearGradient id="varnishSheen" x1="0.15" y1="0" x2="0.75" y2="1">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.30"/>
      <stop offset="28%" stop-color="#fff7ed" stop-opacity="0.09"/>
      <stop offset="52%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="85%" stop-color="#000000" stop-opacity="0.18"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0.42"/>
    </linearGradient>

    <!-- Photorealistic Metallic & Hardware Shaders -->
    <linearGradient id="brassPolished" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#8a5a10"/>
      <stop offset="18%" stop-color="#f5c842"/>
      <stop offset="34%" stop-color="#fff8d6"/>
      <stop offset="54%" stop-color="#d4961a"/>
      <stop offset="82%" stop-color="#7c4a08"/>
      <stop offset="100%" stop-color="#3b2003"/>
    </linearGradient>
    <linearGradient id="brassRose" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7c2d12"/>
      <stop offset="20%" stop-color="#fb923c"/>
      <stop offset="36%" stop-color="#ffedd5"/>
      <stop offset="56%" stop-color="#c2410c"/>
      <stop offset="84%" stop-color="#6b210a"/>
      <stop offset="100%" stop-color="#360f04"/>
    </linearGradient>
    <linearGradient id="brassDark" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#451a03"/>
      <stop offset="24%" stop-color="#b45309"/>
      <stop offset="38%" stop-color="#fde68a"/>
      <stop offset="62%" stop-color="#78350f"/>
      <stop offset="100%" stop-color="#1c0a02"/>
    </linearGradient>
    <linearGradient id="silverChrome" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#64748b"/>
      <stop offset="18%" stop-color="#e2e8f0"/>
      <stop offset="34%" stop-color="#ffffff"/>
      <stop offset="52%" stop-color="#94a3b8"/>
      <stop offset="78%" stop-color="#475569"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <linearGradient id="gunmetal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#475569"/>
      <stop offset="30%" stop-color="#1e2430"/>
      <stop offset="75%" stop-color="#0f131a"/>
      <stop offset="100%" stop-color="#05070b"/>
    </linearGradient>
    <radialGradient id="bronzeCymbal" cx="44%" cy="40%" r="58%">
      <stop offset="0%" stop-color="#fef9c3"/>
      <stop offset="16%" stop-color="#eab308"/>
      <stop offset="38%" stop-color="#ca8a04"/>
      <stop offset="62%" stop-color="#a16207"/>
      <stop offset="84%" stop-color="#713f12"/>
      <stop offset="100%" stop-color="#422006"/>
    </radialGradient>
    <radialGradient id="bellThroat" cx="38%" cy="48%" r="60%">
      <stop offset="0%" stop-color="#050301"/>
      <stop offset="58%" stop-color="#1c1104"/>
      <stop offset="88%" stop-color="#5c3a0b"/>
      <stop offset="100%" stop-color="#b47b18"/>
    </radialGradient>
    <radialGradient id="pearlInlay" cx="35%" cy="32%" r="65%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="45%" stop-color="#e2f2f8"/>
      <stop offset="80%" stop-color="#cbd5e1"/>
      <stop offset="100%" stop-color="#94a3b8"/>
    </radialGradient>
    <radialGradient id="drumHead" cx="46%" cy="44%" r="58%">
      <stop offset="0%" stop-color="#f8f6f0"/>
      <stop offset="36%" stop-color="#ebe5d8"/>
      <stop offset="74%" stop-color="#d5ccb8"/>
      <stop offset="93%" stop-color="#a89f8c"/>
      <stop offset="100%" stop-color="#6e675a"/>
    </radialGradient>
    ${extra}
  </defs>`;
}

function studioBackdrop() {
  return `
    <!-- Overhead Studio Spotlight Cone & Grounded Stage Floor -->
    <polygon points="210,-10 550,-10 735,220 25,220" fill="url(#glassBezel)" pointer-events="none"/>
    <ellipse cx="380" cy="198" rx="310" ry="18" fill="url(#floorShadow)" pointer-events="none"/>
    <line x1="65" y1="204" x2="695" y2="204" stroke="rgba(255,255,255,0.05)" stroke-width="1" pointer-events="none"/>
  `;
}

// === DIEGETIC SVG INSTRUMENT STAGE (ALL 61 UNIQUE INSTRUMENT MODELS) ===
function renderDiegeticStage() {
  const wrap = document.getElementById("stageSvgWrap");
  const quick = document.getElementById("stageQuickControls");
  const specStrip = document.getElementById("stageSpecStrip");
  const inst = state.inst;
  const fam = inst.family;
  const spec = INST_SPECS[inst.id] || {};
  const p = state.params;
  const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
  const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";
  quick.innerHTML = "";
  if (specStrip) {
    specStrip.innerHTML = `<span><strong>MODEL:</strong> ${spec.model || inst.name.toUpperCase()}</span><span>${spec.arch || fam.toUpperCase()}</span>`;
  }

  // ==================== 1. STRINGS (8 DISTINCT MODELS) ====================
  if (fam === "strings") {
    const bowPos = p.bow_position !== undefined ? p.bow_position : 0.5;
    const sordino = (p.sordino || 0) > 0.45;
    const bowX = 370 + bowPos * 145;
    const isSec = spec.players > 1;
    const isSloped = !!spec.sloped;
    const hasEndpin = !!spec.endpin;
    const [c1, c2, c3] = spec.tone || ["#a1521a","#692d0c","#361405"];
    const bodyPath = isSloped
      ? "M290,110 C305,64 360,46 418,52 C455,58 465,78 492,78 C525,78 552,26 626,28 C684,30 706,68 706,110 C706,152 684,190 626,192 C552,194 525,142 492,142 C465,142 455,162 418,168 C360,174 305,156 290,110 Z"
      : "M295,110 C295,46 360,24 420,44 C455,56 462,74 490,74 C525,74 548,28 618,32 C682,36 710,72 710,110 C710,148 682,184 618,188 C548,192 525,146 490,146 C462,146 455,164 420,176 C360,196 295,174 295,110 Z";

    quick.innerHTML = `
      ${isSec ? `<span class="stage-tag">${spec.players} PLAYERS</span>` : ""}
      <button class="diegetic-pill ${sordino ? "active" : ""}" id="qSordino">Sordino: ${sordino ? "ON" : "OFF"}</button>
      <span class="stage-tag">${bowPos < 0.35 ? "Sul Tasto" : (bowPos > 0.65 ? "Sul Ponticello" : "Ordinario")} · ${Math.round(bowPos*100)}%</span>
    `;
    document.getElementById("qSordino").onclick = () => setParam("sordino", sordino ? 0 : 1);

    const ghostLayers = isSec ? `
      <g opacity="0.22" transform="translate(-22,-16) scale(0.94)">
        <path d="${bodyPath}" fill="${c2}" stroke="${spec.stroke}" stroke-width="1.4"/>
        <rect x="75" y="99" width="230" height="20" rx="4" fill="#2a160c"/>
      </g>
      <g opacity="0.38" transform="translate(-11,-8) scale(0.97)">
        <path d="${bodyPath}" fill="${c2}" stroke="${spec.stroke}" stroke-width="1.5"/>
        <rect x="75" y="99" width="230" height="20" rx="4" fill="#321b0f"/>
      </g>` : "";

    wrap.innerHTML = `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2, `
          <radialGradient id="vWood" cx="44%" cy="38%" r="68%">
            <stop offset="0%" stop-color="${c1}"/><stop offset="48%" stop-color="${c2}"/><stop offset="88%" stop-color="${c3}"/><stop offset="100%" stop-color="#140602"/>
          </radialGradient>
          <linearGradient id="mapleNeck" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#d49b63"/><stop offset="45%" stop-color="#8f5426"/><stop offset="100%" stop-color="#3d1e0a"/>
          </linearGradient>
        `)}
        ${studioBackdrop()}
        ${ghostLayers}
        <g filter="url(#softStudioShadow)">
          <!-- Endpin (Cello / Double Bass) -->
          ${hasEndpin ? `
            <rect x="702" y="104" width="12" height="12" rx="2" fill="url(#woodEbony)" stroke="#475569" stroke-width="1"/>
            <line x1="712" y1="110" x2="752" y2="110" stroke="url(#silverChrome)" stroke-width="4.2" stroke-linecap="round"/>
            <circle cx="752" cy="110" r="4.2" fill="#1e293b" stroke="#64748b" stroke-width="1"/>
          ` : ""}
          <!-- Sculpted Violin/Viola/Cello/Bass Body + Grain + Varnish Sheen + Double Purfling -->
          <path d="${bodyPath}" fill="url(#vWood)" stroke="${spec.stroke}" stroke-width="2.4"/>
          <path d="${bodyPath}" fill="url(#woodGrainPattern)" opacity="0.85"/>
          <path d="${bodyPath}" fill="url(#varnishSheen)"/>
          <!-- Inlaid Double Purfling Contour -->
          <path d="${bodyPath}" transform="translate(12,3.2) scale(0.972)" fill="none" stroke="rgba(18,6,2,0.72)" stroke-width="1.8"/>
          <path d="${bodyPath}" transform="translate(14.5,4.2) scale(0.966)" fill="none" stroke="rgba(255,224,178,0.28)" stroke-width="0.9"/>
          <!-- Carved Archtop Specular Contour Highlight -->
          <path d="M350,74 C405,54 452,72 490,82 C540,68 618,46 668,72" fill="none" stroke="rgba(255,244,224,0.22)" stroke-width="4" stroke-linecap="round"/>
          <!-- Authentic Carved f-Holes with Recessed Dark Interior & Circular Eyes -->
          <g>
            <path d="M472,66 C488,56 516,58 536,74 C525,79 500,72 478,79 Z" fill="#0c0401" stroke="rgba(255,196,128,0.22)" stroke-width="0.8"/>
            <circle cx="473" cy="72" r="4.2" fill="#090301"/>
            <circle cx="534" cy="73" r="3.4" fill="#090301"/>
            <path d="M472,154 C488,164 516,162 536,146 C525,141 500,148 478,141 Z" fill="#0c0401" stroke="rgba(255,196,128,0.22)" stroke-width="0.8"/>
            <circle cx="473" cy="148" r="4.2" fill="#090301"/>
            <circle cx="534" cy="147" r="3.4" fill="#090301"/>
          </g>
          <!-- Flamed Maple Neck, Pegbox & Carved Scroll -->
          <rect x="75" y="99" width="232" height="22" rx="4" fill="url(#mapleNeck)" stroke="#5a3822" stroke-width="1"/>
          <rect x="74" y="102" width="38" height="16" rx="3" fill="#180b04" stroke="#7c4620" stroke-width="1"/>
          <circle cx="58" cy="110" r="${isSloped ? 18 : 15}" fill="url(#vWood)" stroke="${spec.stroke}" stroke-width="2"/>
          <path d="M58,101 A9,9 0 1,1 51,113 A5,5 0 1,1 58,107" fill="none" stroke="rgba(255,215,165,0.45)" stroke-width="1.6"/>
          <!-- Tuning Pegs or Brass Gear Machine Tuners (Double Bass) -->
          ${isSloped
            ? [86,98,122,134].map((gy,i) => `<line x1="${74+(i%2)*14}" y1="${gy}" x2="${74+(i%2)*14}" y2="110" stroke="url(#brassPolished)" stroke-width="2"/><circle cx="${74 + (i%2)*14}" cy="${gy}" r="4.8" fill="url(#brassPolished)" stroke="#451a03" stroke-width="1"/>`).join("")
            : [88,97,123,132].map((py,i) => `<line x1="${80+(i%2)*15}" y1="${py}" x2="${80+(i%2)*15}" y2="110" stroke="#1c1917" stroke-width="2.4"/><ellipse cx="${80+(i%2)*15}" cy="${py}" rx="5" ry="3.2" fill="url(#woodEbony)" stroke="#52525b" stroke-width="0.8"/>`).join("")}
          <!-- Tapered Ebony Fingerboard + Nut -->
          <polygon points="108,101 414,93 414,127 108,119" fill="url(#woodEbony)" stroke="#2c3340" stroke-width="1"/>
          <line x1="112" y1="103" x2="410" y2="96" stroke="rgba(255,255,255,0.12)" stroke-width="1.2"/>
          <rect x="106" y="100" width="4" height="20" rx="1" fill="#09090b" stroke="#64748b" stroke-width="0.6"/>
          <!-- Ebony Tailpiece with 4 Metallic Fine-Tuners + Saddle -->
          <polygon points="566,97 678,104 678,116 566,123" fill="url(#woodEbony)" stroke="#333a47" stroke-width="1"/>
          ${[102,107,113,118].map(ty => `<circle cx="576" cy="${ty}" r="2.2" fill="url(#brassPolished)" stroke="#1c1917" stroke-width="0.6"/>`).join("")}
          <rect x="678" y="106" width="8" height="8" rx="2" fill="#09090b" stroke="#64748b" stroke-width="0.8"/>
          <!-- Sculpted Ebony Chinrest (Violin / Viola) -->
          ${!hasEndpin ? `<ellipse cx="648" cy="154" rx="29" ry="13.5" fill="url(#woodEbony)" stroke="#475569" stroke-width="1.2"/><ellipse cx="645" cy="152" rx="21" ry="8" fill="none" stroke="rgba(255,255,255,0.12)" stroke-width="1"/>` : ""}
          <!-- Converging Wound Strings -->
          <line x1="108" y1="104" x2="574" y2="102" stroke="#e2e8f0" stroke-width="${isSloped ? 2.4 : 1.1}" opacity="0.82"/>
          <line x1="108" y1="108" x2="574" y2="107" stroke="${accent}" stroke-width="${isSloped ? 3.0 : 2.1}" filter="url(#stringGlow)"/>
          <line x1="108" y1="112" x2="574" y2="113" stroke="${accent2}" stroke-width="${isSloped ? 2.6 : 1.7}" opacity="0.92"/>
          <line x1="108" y1="116" x2="574" y2="118" stroke="#94a3b8" stroke-width="${isSloped ? 2.2 : 1.3}" opacity="0.78"/>
          <!-- Detailed Carved Maple Bridge (Click to toggle Sordino) -->
          <g id="svgBridge" style="cursor:pointer;">
            <rect x="525" y="84" width="13" height="52" rx="3" fill="${sordino ? accent : 'url(#woodMaple)'}" stroke="${sordino ? '#fff' : '#6e4f28'}" stroke-width="1.4" ${sordino ? 'filter="url(#glow)"' : ''}/>
            <circle cx="531.5" cy="99" r="2.2" fill="#291205" opacity="0.65"/>
            <circle cx="531.5" cy="121" r="2.2" fill="#291205" opacity="0.65"/>
            ${sordino ? `<rect x="522" y="92" width="19" height="36" rx="4" fill="#18181b" stroke="${accent}" stroke-width="1.6" opacity="0.92"/>` : ""}
            <text x="532" y="153" text-anchor="middle" fill="${sordino ? accent : '#94a3b8'}" font-size="8.8" font-family="monospace" font-weight="bold">${sordino ? 'SORDINO ON' : 'BRIDGE'}</text>
          </g>
        </g>
        <!-- Bow Track Guide -->
        <line x1="370" y1="22" x2="515" y2="22" stroke="rgba(255,255,255,0.16)" stroke-width="3" stroke-linecap="round"/>
        <text x="366" y="14" text-anchor="middle" fill="#8b9bb6" font-size="8.5" font-family="monospace">SUL TASTO</text>
        <text x="518" y="14" text-anchor="middle" fill="#8b9bb6" font-size="8.5" font-family="monospace">SUL PONTICELLO</text>
        <!-- Pernambuco Bow with White Horsehair Ribbon, Silver Winding & Frog w/ Pearl Eye -->
        <g id="svgBow" style="cursor:ew-resize;">
          <line x1="${bowX}" y1="22" x2="${bowX}" y2="196" stroke="#7c2d12" stroke-width="4.5" stroke-linecap="round"/>
          <line x1="${bowX}" y1="22" x2="${bowX}" y2="196" stroke="${accent}" stroke-width="2.2" filter="url(#glow)" opacity="0.9"/>
          <line x1="${bowX+4.5}" y1="27" x2="${bowX+4.5}" y2="188" stroke="#f8fafc" stroke-width="2.0" opacity="0.9"/>
          <!-- Bow Tip -->
          <polygon points="${bowX-2},20 ${bowX+7},26 ${bowX-1},28" fill="#fef3c7" stroke="#451a03" stroke-width="0.8"/>
          <!-- Silver Winding & Ebony Frog w/ Mother-of-Pearl Eye -->
          <rect x="${bowX-2.5}" y="166" width="5" height="14" rx="1" fill="url(#silverChrome)"/>
          <rect x="${bowX-4}" y="182" width="12" height="18" rx="2.5" fill="url(#woodEbony)" stroke="${accent}" stroke-width="1.3"/>
          <circle cx="${bowX+2}" cy="191" r="2.8" fill="url(#pearlInlay)"/>
          <rect x="${bowX-2.5}" y="200" width="5" height="6" rx="1.5" fill="url(#silverChrome)"/>
          <circle cx="${bowX}" cy="22" r="6.5" fill="${accent}" stroke="#080a0f" stroke-width="1.8"/>
        </g>
      </svg>`;
    document.getElementById("svgBridge").onclick = () => setParam("sordino", sordino ? 0 : 1);
    bindSvgHorizontalDrag("diegeticSvg", "svgBow", 370, 515, v => setParam("bow_position", v));
  }

  // ==================== 2. BRASS (15 DISTINCT MODELS) ====================
  else if (fam === "brass") {
    const expr = p.expression !== undefined ? p.expression : 0.75;
    const mutes = ["Open", "Straight", "Cup", "Harmon Wah"];
    mutes.forEach((m, idx) => {
      const b = document.createElement("button");
      b.className = "diegetic-pill" + (state.brassMute === idx ? " active" : "");
      b.textContent = m;
      b.onclick = () => { state.brassMute = idx; setParam("mute", idx / 3); };
      quick.appendChild(b);
    });

    const ringR = 16 + expr * 22;
    const muteColors = ["rgba(255,255,255,0.12)", "#38bdf8", "#a855f7", "#f59e0b"];
    const fin = spec.finish || "gold";
    const metUrl = fin === "silver" ? "url(#silverChrome)" : (fin === "rose" ? "url(#brassRose)" : (fin === "dark" ? "url(#brassDark)" : "url(#brassPolished)"));
    const strokeCol = fin === "silver" ? "#f1f5f9" : (fin === "rose" ? "#fdba74" : "#fef08a");

    let bodySvg = "";
    let bellX = 662, bellY = 108, airX = 96, airY = 108;

    if (spec.shape === "trombone") {
      const sLen = spec.compact ? 470 : (spec.double ? 655 : 595);
      bellX = 515; bellY = 74; airX = 96; airY = 128;
      bodySvg = `
        <!-- Upper Bell Branch + Specular Highlight -->
        <path d="M180,128 L180,78 C180,68 195,68 215,68 L455,68" fill="none" stroke="${metUrl}" stroke-width="12" stroke-linecap="round"/>
        <path d="M182,74 C188,66 205,65 218,65 L452,65" fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="1.6" stroke-linecap="round"/>
        <!-- Telescopic Slide (Outer Brass + Gleaming Chrome Inner Stockings + Water Key) -->
        <path d="M112,128 L${sLen},128 C${sLen+22},128 ${sLen+22},156 ${sLen},156 L210,156 C188,156 180,145 180,128" fill="none" stroke="${metUrl}" stroke-width="10.5" stroke-linecap="round"/>
        <line x1="120" y1="126" x2="${sLen-10}" y2="126" stroke="url(#silverChrome)" stroke-width="2.4" opacity="0.8"/>
        <line x1="255" y1="124" x2="255" y2="160" stroke="url(#silverChrome)" stroke-width="5.5" stroke-linecap="round"/>
        <line x1="365" y1="125" x2="365" y2="159" stroke="url(#silverChrome)" stroke-width="4.5" stroke-linecap="round"/>
        <!-- Rubber Slide Bumper & Spit Valve -->
        <circle cx="${sLen+19}" cy="142" r="4.5" fill="#18181b" stroke="#64748b"/>
        <line x1="${sLen+8}" y1="160" x2="${sLen+20}" y2="164" stroke="url(#silverChrome)" stroke-width="2"/>
        ${spec.rotors >= 1 ? `<path d="M240,73 C285,32 355,32 370,68" fill="none" stroke="${metUrl}" stroke-width="8.5"/><circle cx="240" cy="88" r="15" fill="url(#gunmetal)" stroke="${accent}" stroke-width="2.4" filter="url(#glow)"/><circle cx="240" cy="88" r="9" fill="url(#brassPolished)" opacity="0.35"/><text x="240" y="91" text-anchor="middle" fill="#fff" font-size="8" font-family="monospace" font-weight="bold">F</text>` : ""}
        ${spec.rotors >= 2 ? `<path d="M282,82 C315,22 405,22 418,68" fill="none" stroke="${metUrl}" stroke-width="7.5"/><circle cx="282" cy="96" r="14" fill="url(#gunmetal)" stroke="${accent2}" stroke-width="2.4" filter="url(#glow)"/><text x="282" y="99" text-anchor="middle" fill="#fff" font-size="7.5" font-family="monospace" font-weight="bold">Gb</text>` : ""}
        <!-- Sculpted 3D Bell Flare + Dark Interior Throat -->
        <path d="M430,62 C468,62 492,44 515,24 L515,122 C492,102 468,76 430,76 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.3"/>
        <path d="M442,66 C474,64 494,48 511,34" fill="none" stroke="rgba(255,255,255,0.5)" stroke-width="2.2" stroke-linecap="round"/>
        <ellipse cx="515" cy="73" rx="12" ry="49" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.2"/>
        <!-- Silver Mouthpiece -->
        <polygon points="80,119 114,124 114,132 80,137" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
      `;
    } else if (spec.shape === "horn") {
      bellX = 568; bellY = 144; airX = 165; airY = 74;
      bodySvg = `
        <!-- Leadpipe & Circular French Horn Double/Single Coil -->
        <path d="M180,74 C225,74 260,82 292,110" fill="none" stroke="${metUrl}" stroke-width="8.5" stroke-linecap="round"/>
        <circle cx="385" cy="112" r="76" fill="none" stroke="${metUrl}" stroke-width="15"/>
        <circle cx="385" cy="112" r="76" fill="none" stroke="rgba(255,255,255,0.3)" stroke-width="2" stroke-dasharray="60 120"/>
        ${spec.dbl
          ? `<circle cx="385" cy="112" r="56" fill="none" stroke="${metUrl}" stroke-width="10"/><circle cx="385" cy="112" r="41" fill="none" stroke="url(#silverChrome)" stroke-width="4" opacity="0.75"/>`
          : `<circle cx="385" cy="112" r="58" fill="none" stroke="${metUrl}" stroke-width="6.5" opacity="0.85"/>`}
        <!-- Cross Braces -->
        <line x1="312" y1="90" x2="458" y2="134" stroke="url(#silverChrome)" stroke-width="2.5" opacity="0.55"/>
        <!-- Rotary Valves -->
        ${[0,1,2].map(i => `<g class="brass-valve" data-v="${i}" style="cursor:pointer;">
          <circle cx="${348 + i*36}" cy="112" r="13.5" fill="${state.brassValves[i] ? accent : 'url(#gunmetal)'}" stroke="${strokeCol}" stroke-width="2" ${state.brassValves[i] ? 'filter="url(#glow)"' : ''}/>
          <circle cx="${348 + i*36}" cy="112" r="8" fill="url(#silverChrome)" opacity="${state.brassValves[i] ? 0.5 : 0.25}"/>
          <text x="${348 + i*36}" y="115" text-anchor="middle" fill="#fff" font-size="8" font-family="monospace" font-weight="bold">R${i+1}</text>
        </g>`).join("")}
        <!-- Flared Horn Bell + Dark Throat -->
        <path d="M448,138 C495,143 532,124 568,92 L568,196 C532,164 495,153 448,153 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.4"/>
        <path d="M460,143 C502,141 536,124 562,102" fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="2.2" stroke-linecap="round"/>
        <ellipse cx="568" cy="144" rx="15" ry="52" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.2"/>
        <text x="385" y="208" text-anchor="middle" fill="${accent2}" font-size="8.8" font-family="monospace">${spec.dbl ? "DOUBLE Bb/F COIL · 4 ROTORS" : "SINGLE F COIL · HAND-STOP READY"}</text>
        <polygon points="152,67 182,71 182,77 152,81" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
      `;
    } else if (spec.shape === "euph" || spec.shape === "tuba") {
      const mega = !!spec.mega;
      const wScale = spec.shape === "euph" ? 0.85 : (mega ? 1.18 : 1.0);
      bellX = 435; bellY = 34; airX = 225; airY = 112;
      bodySvg = `
        <!-- Upright Conical Tuba / Euphonium Outer & Inner Wrap -->
        <ellipse cx="385" cy="128" rx="${Math.round(78*wScale)}" ry="68" fill="none" stroke="${metUrl}" stroke-width="${mega ? 27 : 21}"/>
        <ellipse cx="385" cy="128" rx="${Math.round(46*wScale)}" ry="44" fill="none" stroke="${metUrl}" stroke-width="${mega ? 16 : 12}"/>
        <!-- Massive Upward Bell + Specular Flare + Deep Dark Interior -->
        <path d="M410,92 C410,60 394,40 364,25 L506,25 C476,40 460,60 460,92 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.8"/>
        <path d="M418,86 C418,60 404,42 382,30" fill="none" stroke="rgba(255,255,255,0.45)" stroke-width="2.5" stroke-linecap="round"/>
        <ellipse cx="435" cy="25" rx="${mega ? 74 : 64}" ry="11.5" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.2"/>
        <!-- Leadpipe + Front Valves with Pearl Buttons -->
        <path d="M238,112 C272,112 290,118 320,122" fill="none" stroke="${metUrl}" stroke-width="8.5"/>
        ${[0,1,2].map(i => `<g class="brass-valve" data-v="${i}" style="cursor:pointer;">
          <rect x="${338 + i*26}" y="100" width="19" height="48" rx="4" fill="url(#gunmetal)" stroke="${strokeCol}" stroke-width="1.4"/>
          <rect x="${341 + i*26}" y="102" width="13" height="5" rx="1" fill="url(#silverChrome)"/>
          <circle cx="${347.5 + i*26}" cy="${state.brassValves[i] ? 105 : 96}" r="7.2" fill="${state.brassValves[i] ? accent : 'url(#pearlInlay)'}" stroke="#475569" stroke-width="1" ${state.brassValves[i] ? 'filter="url(#glow)"' : ''}/>
        </g>`).join("")}
        <polygon points="210,104 240,109 240,115 210,120" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
      `;
    } else {
      // Trumpet / Piccolo Trumpet / Flugelhorn
      const isPicc = spec.shape === "piccolo_tpt";
      const isFlug = spec.shape === "flugel";
      const vCount = spec.valves || 3;
      const startX = isPicc ? 185 : 112;
      const bellStart = isPicc ? 485 : 535;
      bellX = isPicc ? 595 : 662;
      airX = startX - 18;
      const bellHalf = isFlug ? 82 : (isPicc ? 52 : 66);
      bodySvg = `
        <!-- Silver Cup Mouthpiece -->
        <polygon points="${startX-32},99 ${startX},104 ${startX},112 ${startX-32},117" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
        <rect x="${startX-6}" y="103" width="8" height="10" rx="1.5" fill="url(#silverChrome)"/>
        <!-- Leadpipe & Main Tuning Slide Bow -->
        <rect x="${startX}" y="102.5" width="${bellStart - startX + 14}" height="${isFlug ? 13.5 : 10.5}" rx="5" fill="${metUrl}" stroke="#4a3508" stroke-width="0.9"/>
        <line x1="${startX+8}" y1="105" x2="${bellStart}" y2="105" stroke="rgba(255,255,255,0.48)" stroke-width="1.6"/>
        <path d="M${startX+90},113 L${startX+90},152 C${startX+90},166 ${startX+110},166 ${startX+125},166 L${bellStart-65},166 C${bellStart-45},166 ${bellStart-35},154 ${bellStart-35},142 L${bellStart-35},113"
          fill="none" stroke="${metUrl}" stroke-width="${isFlug ? 13.5 : 11.5}" stroke-linecap="round"/>
        <!-- Finger Ring & Spit Valve -->
        <circle cx="${bellStart-55}" cy="176" r="8" fill="none" stroke="${metUrl}" stroke-width="3"/>
        <line x1="${bellStart-40}" y1="164" x2="${bellStart-26}" y2="171" stroke="url(#silverChrome)" stroke-width="2"/>
        <!-- Piston Valve Casings with Silver Caps & Mother-of-Pearl Buttons -->
        ${Array.from({length: vCount}, (_, i) => {
          const x = (isPicc ? 285 : 315) + i * 34;
          const down = state.brassValves[i % 3];
          const yOff = down ? 11 : 0;
          return `<g class="brass-valve" data-v="${i % 3}" style="cursor:pointer;">
            <rect x="${x}" y="82" width="22" height="72" rx="4" fill="url(#gunmetal)" stroke="${strokeCol}" stroke-width="1.4"/>
            <rect x="${x-1}" y="80" width="24" height="6" rx="2" fill="url(#silverChrome)"/>
            <rect x="${x-1}" y="150" width="24" height="6" rx="2" fill="url(#silverChrome)"/>
            <rect x="${x+6}" y="${58 + yOff}" width="10" height="22" rx="2" fill="url(#silverChrome)"/>
            <ellipse cx="${x+11}" cy="${56 + yOff}" rx="10" ry="4.2" fill="${down ? accent : 'url(#pearlInlay)'}" stroke="#64748b" stroke-width="0.9" ${down ? 'filter="url(#glow)"' : ''}/>
            <text x="${x+11}" y="172" text-anchor="middle" fill="${down ? accent : '#8b9bb6'}" font-size="8.5" font-family="monospace">V${i+1}</text>
          </g>`;
        }).join("")}
        <!-- Sculpted 3D Bell Flare + Specular Reflection + Dark Interior Throat -->
        <path d="M${bellStart},102.5 C${bellStart+55},102.5 ${bellX-32},${108-bellHalf*0.46} ${bellX},${108-bellHalf} L${bellX},${108+bellHalf} C${bellX-32},${108+bellHalf*0.46} ${bellStart+55},113.5 ${bellStart},113.5 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.4"/>
        <path d="M${bellStart+16},105 C${bellStart+62},103 ${bellX-34},${108-bellHalf*0.38} ${bellX-8},${108-bellHalf*0.78}" fill="none" stroke="rgba(255,255,255,0.52)" stroke-width="2.4" stroke-linecap="round"/>
        <ellipse cx="${bellX}" cy="108" rx="14.5" ry="${bellHalf}" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.2"/>
      `;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g id="svgAirflow" style="cursor:ns-resize;">
          <circle cx="${airX}" cy="${airY}" r="${ringR}" fill="rgba(56,189,248,0.12)" stroke="${accent2}" stroke-width="2.4" stroke-dasharray="6 4" filter="url(#glow)"/>
          <text x="${airX}" y="${airY + 56}" text-anchor="middle" fill="${accent2}" font-size="8.8" font-family="monospace">AIRFLOW ${Math.round(expr*100)}%</text>
        </g>
        <g filter="url(#softStudioShadow)">${bodySvg}</g>
        <g id="svgBellMute" style="cursor:pointer;">
          <circle cx="${bellX+12}" cy="${bellY}" r="36" fill="none" stroke="${muteColors[state.brassMute]}" stroke-width="2.6" stroke-dasharray="9 5" filter="url(#glow)"/>
          ${state.brassMute > 0 ? `<polygon points="${bellX-12},${bellY} ${bellX+26},${bellY-18} ${bellX+26},${bellY+18}" fill="${muteColors[state.brassMute]}" opacity="0.78" stroke="#fff" stroke-width="1.2"/>` : ''}
          <text x="${Math.min(680, bellX+12)}" y="${Math.min(208, bellY + 58)}" text-anchor="middle" fill="${accent}" font-size="9" font-family="monospace" font-weight="bold">MUTE: ${mutes[state.brassMute].toUpperCase()}</text>
        </g>
      </svg>`;

    wrap.querySelectorAll(".brass-valve").forEach(el => {
      el.onclick = () => {
        const idx = +el.dataset.v;
        state.brassValves[idx] = !state.brassValves[idx];
        setParam("half_valve", state.brassValves.filter(Boolean).length / 3);
      };
    });
    document.getElementById("svgBellMute").onclick = () => {
      state.brassMute = (state.brassMute + 1) % 4;
      setParam("mute", state.brassMute / 3);
    };
    bindSvgVerticalDrag("diegeticSvg", "svgAirflow", 35, 175, v => setParam("expression", v));
  }

  // ==================== 3. FLUTES (5 DISTINCT MODELS) ====================
  else if (fam === "flutes") {
    const breath = p.breath_noise !== undefined ? p.breath_noise : 0.35;
    const bores = ["Open Cylinder", "Closed Panpipe", "Conical Traverso"];
    bores.forEach((bName, idx) => {
      const b = document.createElement("button");
      b.className = "diegetic-pill" + (state.fluteBore === idx ? " active" : "");
      b.textContent = bName;
      b.onclick = () => {
        state.fluteBore = idx;
        if (idx === 1) state.harmonics = state.harmonics.map((h, i) => i % 2 === 1 ? h * 0.25 : h);
        else state.harmonics = [...FAMILY_META.flutes.harmonics];
        drawEditorCanvas();
        renderDiegeticStage();
      };
      quick.appendChild(b);
    });
    const jetAngle = -28 + breath * 56;
    const fShape = spec.shape || "c_flute";
    const isPicc = fShape === "piccolo";
    const isBassF = fShape === "bass_flute";
    const isPanpipe = fShape === "variflute" && state.fluteBore === 1;
    const isTraverso = fShape === "variflute" && state.fluteBore === 2;
    const tubeFill = isPicc ? "url(#woodEbony)" : (isTraverso ? "url(#woodMaple)" : "url(#silverChrome)");
    const tubeX = isPicc ? 205 : (fShape === "alto_flute" ? 65 : 95);
    const tubeW = isPicc ? 355 : (fShape === "alto_flute" ? 630 : 580);
    const tubeH = fShape === "alto_flute" || isBassF ? 28 : (isPicc ? 16 : 22);

    wrap.innerHTML = `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g filter="url(#softStudioShadow)">
        ${isPanpipe ? `
          <!-- Closed Panpipe Multi-Tube Bamboo Raft with Specular Sheen & Lashings -->
          ${Array.from({length: 10}, (_, i) => {
            const px = 215 + i * 36;
            const ph = 138 - i * 8;
            return `<rect x="${px}" y="${178-ph}" width="25" height="${ph}" rx="5" fill="url(#woodMaple)" stroke="#fde68a" stroke-width="1.1"/>
              <rect x="${px+4}" y="${180-ph}" width="4" height="${ph-4}" rx="2" fill="rgba(255,255,255,0.28)"/>
              <ellipse cx="${px+12.5}" cy="${178-ph+3}" rx="10" ry="3.2" fill="#1c0f04"/>`;
          }).join("")}
          <rect x="204" y="100" width="378" height="20" rx="4" fill="url(#woodMahogany)" stroke="#d97706" stroke-width="1.4"/>
          ${Array.from({length: 10}, (_, i) => `<line x1="${227 + i*36}" y1="100" x2="${227 + i*36}" y2="120" stroke="#fbbf24" stroke-width="1.5" opacity="0.65"/>`).join("")}
        ` : `
          ${isBassF ? `<path d="M165,68 L225,68 C252,68 252,108 225,108 L185,108" fill="none" stroke="url(#silverChrome)" stroke-width="23" stroke-linecap="round"/>
            <path d="M168,62 L224,62 C243,62 243,102 224,102" fill="none" stroke="rgba(255,255,255,0.55)" stroke-width="2.2" stroke-linecap="round"/>` : ""}
          <!-- Main Cylindrical / Conical Flute Body + Specular Highlight + Keywork Rod Rail -->
          <rect x="${tubeX}" y="${108 - tubeH/2}" width="${tubeW}" height="${tubeH}" rx="${tubeH/2}" fill="${tubeFill}" stroke="${isPicc ? '#52525b' : '#e2e8f0'}" stroke-width="1.2"/>
          <line x1="${tubeX+16}" y1="${108 - tubeH/2 + 4.5}" x2="${tubeX+tubeW-16}" y2="${108 - tubeH/2 + 4.5}" stroke="rgba(255,255,255,0.55)" stroke-width="2.2" stroke-linecap="round"/>
          <!-- Crown Cap + Tenon Ferrule Rings -->
          <rect x="${tubeX-7}" y="${108 - tubeH/2 + 2}" width="9" height="${tubeH-4}" rx="3" fill="url(#silverChrome)" stroke="#64748b"/>
          <rect x="${tubeX+130}" y="${108 - tubeH/2 - 3}" width="11" height="${tubeH+6}" rx="2" fill="url(#silverChrome)" stroke="#475569"/>
          <rect x="${tubeX+tubeW-120}" y="${108 - tubeH/2 - 3}" width="11" height="${tubeH+6}" rx="2" fill="url(#silverChrome)" stroke="#475569"/>
          <!-- Boehm Keywork Rod Rail -->
          <line x1="${tubeX+155}" y1="${108 - tubeH/2 - 6}" x2="${tubeX+tubeW-32}" y2="${108 - tubeH/2 - 6}" stroke="url(#silverChrome)" stroke-width="3" stroke-linecap="round"/>
          <!-- Live Standing-Wave Air Column -->
          <path d="M${tubeX+90},108 Q${tubeX+160},${86 - breath*14} ${tubeX+230},108 T${tubeX+370},108 T${tubeX+tubeW-20},108" fill="none" stroke="${accent}" stroke-width="1.7" opacity="0.68" filter="url(#glow)"/>
        `}
        </g>
        <!-- Embouchure Lip Plate & Jet Angle Ring -->
        <g id="svgEmbouchure" style="cursor:ns-resize;">
          <circle cx="${isBassF ? 165 : tubeX+68}" cy="${isBassF ? 68 : 108}" r="32" fill="rgba(34,211,238,0.10)" stroke="${accent}" stroke-width="2" stroke-dasharray="5 4" filter="url(#glow)"/>
          <ellipse cx="${isBassF ? 165 : tubeX+68}" cy="${isBassF ? 68 : 108}" rx="17" ry="10" fill="url(#silverChrome)" stroke="#475569" stroke-width="1.2"/>
          <ellipse cx="${isBassF ? 165 : tubeX+68}" cy="${isBassF ? 68 : 108}" rx="9" ry="5.5" fill="#05080f" stroke="#e2e8f0" stroke-width="1"/>
          <line x1="${isBassF ? 165 : tubeX+68}" y1="${isBassF ? 68 : 108}" x2="${(isBassF ? 165 : tubeX+68) + Math.cos(jetAngle*Math.PI/180)*42}" y2="${(isBassF ? 68 : 108) + Math.sin(jetAngle*Math.PI/180)*42}" stroke="${accent}" stroke-width="3" filter="url(#glow)"/>
          <text x="${isBassF ? 165 : tubeX+68}" y="${isBassF ? 118 : 162}" text-anchor="middle" fill="${accent}" font-size="8.8" font-family="monospace">JET ${Math.round(jetAngle)}°</text>
        </g>
        <!-- 6 Interactive Tone Holes with Silver Key Cups -->
        ${!isPanpipe ? state.fluteHoles.map((lit, i) => {
          const cx = (isPicc ? 315 : 295) + i * (isPicc ? 34 : 44);
          return `<g class="flute-hole" data-h="${i}" style="cursor:pointer;">
            <line x1="${cx}" y1="${108 - tubeH/2 - 6}" x2="${cx}" y2="${108 - (isPicc ? 9 : 12)}" stroke="#cbd5e1" stroke-width="2"/>
            <circle cx="${cx}" cy="108" r="${isPicc ? 9.5 : 12.5}" fill="${lit ? accent : 'url(#silverChrome)'}" fill-opacity="${lit ? 0.35 : 0.92}" stroke="${lit ? accent : '#f8fafc'}" stroke-width="1.8" ${lit ? 'filter="url(#glow)"' : ''}/>
            <circle cx="${cx}" cy="108" r="${isPicc ? 4.5 : 6}" fill="${lit ? '#ffffff' : '#090d14'}" stroke="#475569" stroke-width="0.8"/>
            <text x="${cx}" y="146" text-anchor="middle" fill="${lit ? accent : '#64748b'}" font-size="8.5" font-family="monospace">H${i+1}</text>
          </g>`;
        }).join("") : ""}
      </svg>`;

    wrap.querySelectorAll(".flute-hole").forEach(el => {
      el.onclick = () => {
        const i = +el.dataset.h;
        state.fluteHoles[i] = !state.fluteHoles[i];
        renderDiegeticStage();
        noteOn(60 + i * 2, 0.72);
        setTimeout(() => noteOff(60 + i * 2), 260);
      };
    });
    bindSvgVerticalDrag("diegeticSvg", "svgEmbouchure", 35, 175, v => setParam("breath_noise", v));
  }

  // ==================== 4. REEDS (11 DISTINCT MODELS) ====================
  else if (fam === "reeds") {
    const subtone = p.growl !== undefined ? p.growl : (p.subtone || 0.3);
    const formant = p.formant_shift !== undefined ? p.formant_shift : 0.5;
    quick.innerHTML = `
      <span class="stage-tag">Reed Bite / Subtone: ${Math.round(subtone*100)}%</span>
      <span class="stage-tag" style="color:${accent2};border-color:${accent2};">Formant Halo: ${Math.round((formant-0.5)*100)}%</span>
    `;
    const haloR = 24 + formant * 26;
    const rShape = spec.shape || "alto_sax";
    let reedBody = "", mX = 115, mY = 108, bX = 645, bY = 108;

    if (rShape === "clarinet") {
      const cLen = spec.compact ? 380 : 510;
      mX = spec.compact ? 185 : 120; bX = mX + cLen + 25;
      reedBody = `
        <rect x="${mX+18}" y="97" width="${cLen}" height="22" rx="4" fill="url(#woodEbony)" stroke="#52525b" stroke-width="1.2"/>
        <line x1="${mX+24}" y1="101" x2="${mX+cLen+10}" y2="101" stroke="rgba(255,255,255,0.22)" stroke-width="1.8"/>
        <!-- Silver Barrel & Joint Rings -->
        <rect x="${mX+54}" y="95" width="7" height="26" rx="1.5" fill="url(#silverChrome)"/>
        <rect x="${mX+cLen*0.52}" y="95" width="7" height="26" rx="1.5" fill="url(#silverChrome)"/>
        <!-- Silver Keywork Rod Rail -->
        <line x1="${mX+72}" y1="92" x2="${mX+cLen-18}" y2="92" stroke="url(#silverChrome)" stroke-width="2.4"/>
        <!-- Flared Grenadilla Bell with Silver Trim Ring -->
        <path d="M${mX+cLen+10},97 L${bX+18},82 L${bX+18},134 L${mX+cLen+10},119 Z" fill="url(#woodEbony)" stroke="#e2e8f0" stroke-width="1.5"/>
        <ellipse cx="${bX+18}" cy="108" rx="6" ry="26" fill="url(#bellThroat)" stroke="url(#silverChrome)" stroke-width="2.4"/>
        ${[0,1,2,3,4,5,6].map(i => `<circle cx="${mX+85 + i*(spec.compact?38:52)}" cy="108" r="7.2" fill="#09090b" stroke="url(#silverChrome)" stroke-width="2.2"/>`).join("")}
      `;
    } else if (rShape === "bass_clar") {
      mX = 110; mY = 66; bX = 640; bY = 58;
      reedBody = `
        <path d="M128,66 C165,66 185,96 225,112 L530,148 C580,152 605,130 638,62" fill="none" stroke="url(#woodEbony)" stroke-width="23" stroke-linecap="round"/>
        <path d="M128,66 C162,66 182,88 210,104" fill="none" stroke="url(#silverChrome)" stroke-width="10" stroke-linecap="round"/>
        <path d="M595,126 C618,108 630,86 642,56" fill="none" stroke="url(#silverChrome)" stroke-width="28" stroke-linecap="round"/>
        <ellipse cx="642" cy="56" rx="23" ry="11.5" transform="rotate(-62 642 56)" fill="url(#bellThroat)" stroke="#f8fafc" stroke-width="2.5"/>
        ${[0,1,2,3,4,5].map(i => `<circle cx="${255 + i*46}" cy="${116 + i*5.5}" r="7.5" fill="#111" stroke="url(#silverChrome)" stroke-width="2"/>`).join("")}
      `;
    } else if (rShape === "sop_sax") {
      mX = 110; mY = 108; bX = 640; bY = 108;
      reedBody = `
        <polygon points="135,101 612,90 648,72 648,144 612,126 135,115" fill="url(#brassPolished)" stroke="#fef08a" stroke-width="1.3"/>
        <line x1="145" y1="104" x2="625" y2="92" stroke="rgba(255,255,255,0.48)" stroke-width="2"/>
        <ellipse cx="648" cy="108" rx="9" ry="36" fill="url(#bellThroat)" stroke="#fef08a" stroke-width="2"/>
        ${[0,1,2,3,4,5,6].map(i => `<circle cx="${220 + i*52}" cy="108" r="7.5" fill="url(#pearlInlay)" stroke="#92400e" stroke-width="1.8"/>`).join("")}
      `;
    } else if (rShape === "alto_sax" || rShape === "tenor_sax" || rShape === "bari_sax") {
      mX = 118; mY = 74; bX = 648; bY = 54;
      const isTenor = rShape === "tenor_sax";
      const isBari = rShape === "bari_sax";
      const saxMet = isTenor ? "url(#brassRose)" : "url(#brassPolished)";
      reedBody = `
        <!-- Cork Neck Joint & Curved Brass Neck -->
        ${isBari ? `<path d="M138,74 C172,36 228,36 228,74 C228,104 185,96 225,118" fill="none" stroke="${saxMet}" stroke-width="17" stroke-linecap="round"/>` : ""}
        ${isTenor ? `<path d="M136,74 C162,56 184,96 225,112" fill="none" stroke="${saxMet}" stroke-width="15.5" stroke-linecap="round"/>` : ""}
        <!-- Main J-Curve Saxophone Body + Specular Highlight + Bow Ring -->
        <path d="M${isBari || isTenor ? 215 : 135},${isBari || isTenor ? 112 : 74} C220,112 240,118 265,124 L495,156 C548,164 588,148 612,108 L645,56"
          fill="none" stroke="${saxMet}" stroke-width="${isBari ? 31 : (isTenor ? 27 : 23)}" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M265,118 L492,149 C542,155 578,140 604,104 L636,56" fill="none" stroke="rgba(255,255,255,0.42)" stroke-width="2.4" stroke-linecap="round"/>
        <!-- Bell Brace & Deep Bell Throat -->
        <line x1="538" y1="148" x2="588" y2="108" stroke="url(#brassPolished)" stroke-width="3.5"/>
        <ellipse cx="648" cy="54" rx="${isBari ? 35 : 27}" ry="14.5" transform="rotate(-55 648 54)" fill="url(#bellThroat)" stroke="#fef08a" stroke-width="3"/>
        <!-- Mother-of-Pearl Key Touches -->
        ${[0,1,2,3,4,5].map(i => `<circle cx="${270 + i*40}" cy="${122 + i*6}" r="7.5" fill="url(#pearlInlay)" stroke="#92400e" stroke-width="1.8"/>`).join("")}
      `;
    } else if (rShape === "oboe" || rShape === "eng_horn") {
      const isEH = rShape === "eng_horn";
      mX = 105; mY = 108; bX = 648; bY = 108;
      reedBody = `
        <!-- Exposed Cane Double Reed Staple / Curved Silver Bocal -->
        ${isEH ? `<path d="M108,96 C135,88 158,108 182,108" fill="none" stroke="url(#silverChrome)" stroke-width="4.8" stroke-linecap="round"/>` : `<polygon points="98,104 148,105 148,111 98,112" fill="url(#woodMaple)" stroke="#78350f"/>`}
        <rect x="${isEH ? 180 : 148}" y="99" width="${isEH ? 430 : 475}" height="18" rx="3" fill="url(#woodEbony)" stroke="#52525b"/>
        <line x1="${isEH ? 190 : 158}" y1="103" x2="${isEH ? 600 : 612}" y2="103" stroke="rgba(255,255,255,0.22)" stroke-width="1.5"/>
        <line x1="196" y1="95" x2="592" y2="95" stroke="url(#silverChrome)" stroke-width="2"/>
        ${isEH ? `<ellipse cx="634" cy="108" rx="27" ry="19" fill="url(#woodEbony)" stroke="url(#brassPolished)" stroke-width="2"/>` : `<path d="M620,99 L654,90 L654,126 L620,117 Z" fill="url(#woodEbony)" stroke="url(#silverChrome)" stroke-width="1.4"/>`}
        ${[0,1,2,3,4,5,6,7].map(i => `<circle cx="${210 + i*46}" cy="108" r="5.5" fill="#09090b" stroke="url(#silverChrome)" stroke-width="1.8"/>`).join("")}
      `;
    } else {
      // Bassoon & Contrabassoon
      const isContra = rShape === "contra_bsn";
      mX = 135; mY = 64; bX = isContra ? 645 : 655; bY = isContra ? 148 : 88;
      reedBody = `
        <!-- Silver S-Bocal -->
        <path d="M138,64 C178,52 195,96 240,102" fill="none" stroke="url(#silverChrome)" stroke-width="5.2" stroke-linecap="round"/>
        <!-- Flamed Maple Double-Bore / Folded Contrabassoon -->
        <rect x="230" y="88" width="420" height="22" rx="8" fill="url(#woodMahogany)" stroke="#b45309" stroke-width="1.4"/>
        <rect x="230" y="88" width="420" height="22" rx="8" fill="url(#woodGrainPattern)" opacity="0.7"/>
        <rect x="255" y="112" width="350" height="20" rx="8" fill="url(#woodMahogany)" stroke="#92400e" stroke-width="1.4"/>
        <!-- Silver Boot U-Cap -->
        <path d="M236,88 C216,88 216,132 256,132" fill="none" stroke="url(#silverChrome)" stroke-width="7" stroke-linecap="round"/>
        ${isContra ? `<rect x="245" y="134" width="380" height="22" rx="9" fill="url(#woodCello)" stroke="#d97706" stroke-width="1.4"/><path d="M620,145 L664,128 L664,168 L620,152 Z" fill="url(#silverChrome)" stroke="#475569"/>` : `<rect x="646" y="86" width="12" height="26" rx="2" fill="#f8fafc" stroke="#94a3b8"/>`}
        ${[0,1,2,3,4,5].map(i => `<circle cx="${290 + i*50}" cy="100" r="6" fill="#09090b" stroke="url(#silverChrome)" stroke-width="1.8"/>`).join("")}
      `;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g filter="url(#softStudioShadow)">${reedBody}</g>
        <g id="svgReedMouth" style="cursor:ns-resize;">
          <rect x="${mX-18}" y="${mY-7}" width="36" height="14" rx="4" fill="url(#woodEbony)" stroke="#94a3b8" stroke-width="1.2"/>
          <rect x="${mX-4}" y="${mY-7}" width="9" height="14" rx="1" fill="url(#brassPolished)" opacity="0.85"/>
          <circle cx="${mX}" cy="${mY}" r="${18 + subtone*20}" fill="rgba(245,158,11,0.14)" stroke="${accent}" stroke-width="2.4" stroke-dasharray="6 4" filter="url(#glow)"/>
          <text x="${mX}" y="${mY + 52}" text-anchor="middle" fill="${accent}" font-size="8.8" font-family="monospace">REED BITE ${Math.round(subtone*100)}%</text>
        </g>
        <g id="svgBellFormant" style="cursor:ns-resize;">
          <circle cx="${bX}" cy="${bY}" r="${haloR}" fill="rgba(16,185,129,0.12)" stroke="${accent2}" stroke-width="2.4" filter="url(#glow)"/>
          <text x="${bX}" y="${Math.min(204, bY + 58)}" text-anchor="middle" fill="${accent2}" font-size="8.8" font-family="monospace">FORMANT ${Math.round(formant*100)}%</text>
        </g>
      </svg>`;
    bindSvgVerticalDrag("diegeticSvg", "svgReedMouth", 25, 160, v => setParam("growl", v));
    bindSvgVerticalDrag("diegeticSvg", "svgBellFormant", 20, 150, v => setParam("formant_shift", v));
  }

  // ==================== 5. PIANOS (6 DISTINCT MODELS) ====================
  else if (fam === "pianos") {
    const lidDeg = Math.round(state.pianoLid * 65);
    const sus = (p.sustain_pedal || 0) > 0.45;
    const sos = (p.sostenuto_pedal || 0) > 0.45;
    const una = (p.una_corda || 0) > 0.45;
    const cond = p.condition !== undefined ? p.condition : 0.15;
    const voicing = p.voicing !== undefined ? p.voicing : 0.75;
    const pShape = spec.shape || "grand";

    quick.innerHTML = `
      <span class="stage-tag">${pShape === "rhodes" || pShape === "wurli" ? "Tine/Reed Bite" : "Lid"}: ${lidDeg}°</span>
      <span class="stage-tag">Action: ${voicing > 0.65 ? "Bright" : (voicing < 0.35 ? "Soft Felt" : "Studio")}</span>
      <label style="font-size:10px;color:var(--muted);display:flex;align-items:center;gap:5px;">
        Mint <input type="range" id="pianoCondSlider" min="0" max="1" step="0.01" value="${cond}" style="width:70px;accent-color:var(--accent);" /> Wornout
      </label>
    `;
    document.getElementById("pianoCondSlider").oninput = e => {
      const v = +e.target.value; state.wear.age = v; setParam("condition", v, true);
    };

    const lidY = 120 - state.pianoLid * 82;
    let pianoBody = "";

    if (pShape === "felt" || pShape === "honky") {
      const isHonky = pShape === "honky";
      pianoBody = `
        <!-- Vertical Upright Piano Cabinet with Grain & Gloss -->
        <rect x="188" y="22" width="384" height="154" rx="7" fill="${isHonky ? 'url(#woodWalnut)' : 'url(#woodMahogany)'}" stroke="${isHonky ? '#b45309' : '#991b1b'}" stroke-width="2.2"/>
        <rect x="188" y="22" width="384" height="154" rx="7" fill="url(#woodGrainPattern)" opacity="0.65"/>
        <rect x="188" y="22" width="384" height="154" rx="7" fill="url(#varnishSheen)"/>
        <!-- Cutaway Cast-Iron Harp & Cross-Strung Copper/Steel Strings -->
        <rect x="208" y="36" width="344" height="104" rx="4" fill="#0d0804" stroke="#92400e" stroke-width="1.4"/>
        <rect x="212" y="40" width="336" height="22" rx="2" fill="url(#brassPolished)" opacity="0.32"/>
        ${Array.from({length: 14}, (_, i) => `<line x1="${224 + i*24}" y1="42" x2="${240 + i*22}" y2="136" stroke="${i<5 ? '#f59e0b' : '#e2e8f0'}" stroke-width="${i<5 ? 1.5 : 1.0}" opacity="0.78"/>`).join("")}
        <!-- Visible Felt Muffler Rail (Felt Upright) OR Exposed Tack Hammers (Honky-Tonk) -->
        ${isHonky
          ? Array.from({length: 14}, (_, i) => `<rect x="${222 + i*23}" y="${82 + (i%2)*4}" width="12" height="18" rx="2" fill="#f5f5f4" stroke="#92400e"/><circle cx="${228 + i*23}" cy="${88 + (i%2)*4}" r="2.6" fill="url(#brassPolished)"/>`).join("")
          : `<rect x="214" y="${46 + (1-state.pianoLid)*42}" width="332" height="22" rx="3" fill="#f5f5f4" opacity="0.92" stroke="${accent}" stroke-width="1.8" filter="url(#glow)"/><text x="380" y="${61 + (1-state.pianoLid)*42}" text-anchor="middle" fill="#1c1917" font-size="8.8" font-family="monospace" font-weight="bold">STUDIO MUFFLER FELT RAIL</text>`}
        <!-- Ivory/Ebony Keybed -->
        <rect x="198" y="144" width="364" height="24" rx="2" fill="#f8fafc" stroke="#18181b" stroke-width="1.2"/>
        ${Array.from({length: 16}, (_, i) => i%7!==2 && i%7!==6 ? `<rect x="${210 + i*21.5}" y="144" width="10" height="14" rx="1" fill="#09090b"/>` : "").join("")}
        <g id="svgPianoLid" style="cursor:ns-resize;">
          <circle cx="580" cy="${lidY}" r="8" fill="${accent}" stroke="#09090b" stroke-width="2" filter="url(#glow)"/>
          <text x="618" y="${lidY+4}" fill="${accent}" font-size="9.2" font-family="monospace">${isHonky ? "TACK" : "FELT"} ${lidDeg}°</text>
        </g>`;
    } else if (pShape === "rhodes" || pShape === "wurli") {
      const isWurli = pShape === "wurli";
      pianoBody = `
        <!-- Electric Piano Chassis (Rhodes Tolex/Silver vs Wurlitzer 200A Speakers) -->
        <rect x="135" y="40" width="490" height="128" rx="12" fill="url(#gunmetal)" stroke="${isWurli ? '#a1a1aa' : '#64748b'}" stroke-width="2.2"/>
        <rect x="138" y="42" width="484" height="12" rx="6" fill="rgba(255,255,255,0.08)"/>
        <rect x="152" y="54" width="456" height="62" rx="6" fill="${isWurli ? '#111318' : 'url(#silverChrome)'}" stroke="#71717a" stroke-width="1.2"/>
        ${isWurli ? `
          <!-- Wurlitzer Twin Perforated Speaker Grilles + Glowing Steel Reeds -->
          <rect x="166" y="64" width="110" height="42" rx="4" fill="#09090b" stroke="#52525b" stroke-dasharray="3 2"/>
          <rect x="484" y="64" width="110" height="42" rx="4" fill="#09090b" stroke="#52525b" stroke-dasharray="3 2"/>
          ${Array.from({length: 10}, (_, i) => `<line x1="${296 + i*18}" y1="68" x2="${296 + i*18}" y2="100" stroke="${accent}" stroke-width="2.5" filter="url(#stringGlow)"/>`).join("")}
          <text x="380" y="112" text-anchor="middle" fill="#fde68a" font-size="8.4" font-family="monospace">VIBRATING STEEL REEDS · 200A</text>
        ` : `
          <!-- Rhodes Tuned Metal Tines & Magnetic Pickups -->
          ${Array.from({length: 16}, (_, i) => `<line x1="${172 + i*27}" y1="64" x2="${172 + i*27}" y2="${104 - i*1.1}" stroke="${accent}" stroke-width="2.2" filter="url(#stringGlow)"/><circle cx="${172 + i*27}" cy="106" r="3.2" fill="url(#gunmetal)" stroke="#f8fafc" stroke-width="0.9"/>`).join("")}
          <text x="380" y="62" text-anchor="middle" fill="#0f172a" font-size="8.4" font-family="monospace" font-weight="bold">RHODES TUNED TINE HARP · MAGNETIC PICKUPS</text>
        `}
        <rect x="160" y="124" width="440" height="34" rx="3" fill="#f8fafc" stroke="#18181b" stroke-width="1.2"/>
        ${Array.from({length: 18}, (_, i) => i%7!==2 && i%7!==6 ? `<rect x="${174 + i*23}" y="124" width="11" height="20" rx="1" fill="#09090b"/>` : "").join("")}
        <g id="svgPianoLid" style="cursor:ns-resize;">
          <circle cx="636" cy="${lidY}" r="8" fill="${accent}" stroke="#09090b" stroke-width="2" filter="url(#glow)"/>
          <text x="670" y="${lidY+4}" fill="${accent}" font-size="9.2" font-family="monospace">BARK ${lidDeg}°</text>
        </g>`;
    } else {
      // Concert Grand OR Viennese Walnut Fortepiano (inverted ebony/ivory keys!)
      const isForte = pShape === "forte";
      pianoBody = `
        <!-- Deep Piano-Black Lacquer (or Figured Walnut) Rim + Specular Reflection -->
        <path d="M135,126 L560,126 C625,126 655,152 630,176 L135,176 Z" fill="${isForte ? 'url(#woodWalnut)' : 'url(#woodEbony)'}" stroke="${isForte ? '#b45309' : '#64748b'}" stroke-width="2"/>
        <path d="M135,126 L560,126 C625,126 655,152 630,176 L135,176 Z" fill="url(#varnishSheen)"/>
        <!-- Gilded Cast-Iron Harp Plate + Soundboard Portholes + Cross-Strung Copper/Steel Strings -->
        <path d="M155,133 L548,133 C594,133 614,151 598,169 L155,169 Z" fill="url(#brassPolished)" opacity="0.24" stroke="#fbbf24" stroke-width="1.3"/>
        <circle cx="556" cy="151" r="9" fill="#18120a" stroke="#d97706" stroke-width="1.2"/>
        <circle cx="520" cy="151" r="7" fill="#18120a" stroke="#d97706" stroke-width="1.1"/>
        ${[0,1,2,3,4,5,6].map(i => `<line x1="168" y1="${137+i*4.8}" x2="${558-i*26}" y2="${137+i*4.8}" stroke="${i<3 ? '#f59e0b' : '#fef3c7'}" stroke-width="${i<3 ? 1.2 : 0.9}" opacity="0.78"/>`).join("")}
        <!-- Inverted Ebony/Ivory Keybed on Fortepiano OR Gloss Keybed Lip -->
        ${isForte
          ? `<rect x="136" y="156" width="146" height="18" fill="#09090b" stroke="#b45309"/>${Array.from({length:12},(_,i)=>`<rect x="${142+i*11}" y="156" width="5" height="10" fill="#f8fafc"/>`).join("")}`
          : `<rect x="136" y="160" width="132" height="14" rx="1" fill="#f8fafc" stroke="#18181b"/>${Array.from({length:11},(_,i)=>i%7!==2&&i%7!==6?`<rect x="${142+i*11}" y="160" width="5.5" height="8.5" fill="#09090b"/>`:"").join("")}`}
        <!-- Brass Lid Prop Stick + Cast Shadow -->
        <line x1="472" y1="126" x2="472" y2="${lidY + 14}" stroke="#000000" stroke-width="6" opacity="0.4"/>
        <line x1="470" y1="126" x2="470" y2="${lidY + 12}" stroke="url(#brassPolished)" stroke-width="3.8" stroke-linecap="round"/>
        <!-- Beveled Concert Lid with Underside Reflection -->
        <g id="svgPianoLid" style="cursor:ns-resize;">
          <line x1="135" y1="126" x2="555" y2="${lidY}" stroke="${isForte ? '#5e2e14' : '#27272a'}" stroke-width="10.5" stroke-linecap="round"/>
          <line x1="135" y1="124" x2="555" y2="${lidY - 2}" stroke="rgba(255,255,255,0.28)" stroke-width="2" stroke-linecap="round"/>
          <line x1="135" y1="126" x2="555" y2="${lidY}" stroke="${accent}" stroke-width="1.8" filter="url(#glow)"/>
          <path d="M555,126 A420,420 0 0,0 555,${lidY}" fill="none" stroke="${accent}" stroke-dasharray="4 4" opacity="0.55"/>
          <circle cx="555" cy="${lidY}" r="9" fill="${accent}" stroke="#09090b" stroke-width="2" filter="url(#glow)"/>
          <text x="590" y="${lidY+4}" fill="${accent}" font-size="10.5" font-family="monospace" font-weight="bold">${lidDeg}° LID</text>
        </g>`;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g filter="url(#softStudioShadow)">${pianoBody}</g>
        <!-- Sculpted Brass Pedals with Floor Reflection -->
        ${[
          { id: "una_corda", lbl: "UNA CORDA", x: 295, on: una },
          { id: "sostenuto_pedal", lbl: "SOSTENUTO", x: 380, on: sos },
          { id: "sustain_pedal", lbl: "SUSTAIN", x: 465, on: sus }
        ].map(pd => `<g class="piano-pedal" data-p="${pd.id}" style="cursor:pointer;">
          <ellipse cx="${pd.x}" cy="206" rx="22" ry="3.5" fill="${pd.on ? accent : '#ca8a04'}" opacity="${pd.on ? 0.35 : 0.14}"/>
          <rect x="${pd.x-28}" y="${pd.on ? 190 : 184}" width="56" height="16" rx="6" fill="${pd.on ? accent : 'url(#brassPolished)'}" stroke="#fef08a" stroke-width="1.3" ${pd.on ? 'filter="url(#glow)"' : ''}/>
          <line x1="${pd.x-20}" y1="${pd.on ? 194 : 188}" x2="${pd.x+20}" y2="${pd.on ? 194 : 188}" stroke="rgba(255,255,255,0.45)" stroke-width="1.4" stroke-linecap="round"/>
          <text x="${pd.x}" y="216" text-anchor="middle" fill="${pd.on ? accent : '#94a3b8'}" font-size="8.4" font-family="monospace" font-weight="bold">${pd.lbl}</text>
        </g>`).join("")}
      </svg>`;

    wrap.querySelectorAll(".piano-pedal").forEach(el => {
      el.onclick = () => { const pid = el.dataset.p; setParam(pid, (state.params[pid] || 0) > 0.45 ? 0 : 1); };
    });
    bindSvgVerticalDrag("diegeticSvg", "svgPianoLid", 38, 120, v => {
      state.pianoLid = v; setParam("brightness", 0.25 + v * 0.75);
    });
  }

  // ==================== 6. DRUMS (5 DISTINCT KIT MODELS) ====================
  else if (fam === "drums") {
    const strikePos = p.strike_pos !== undefined ? p.strike_pos : 0.25;
    const sel = state.drumSelected;
    const shell = spec.shell || "#232933";
    const rim = spec.rim || "#64748b";
    quick.innerHTML = `
      <span class="stage-tag">Selected: ${sel.toUpperCase()}</span>
      <span class="stage-tag">Snare Strike: ${strikePos < 0.35 ? "Center" : (strikePos > 0.7 ? "Rimshot" : "Edge")} (${Math.round(strikePos*100)}%)</span>
    `;
    const snareDotX = 278 + strikePos * 38;
    const pieces = [];
    if (spec.dblKick) {
      pieces.push({ id:"kick", cx:335, cy:84, r:44, lbl:"KICK L", fill:shell });
      pieces.push({ id:"kick", cx:435, cy:84, r:44, lbl:"KICK R", fill:shell });
    } else {
      pieces.push({ id:"kick", cx:380, cy:82, r: spec.jazz ? 38 : 48, lbl: spec.jazz ? "18\" KICK" : "KICK", fill:shell });
    }
    pieces.push({ id:"snare", cx:278, cy:154, r:44, lbl:"SNARE", fill:"#2a2d34" });
    pieces.push({ id:"hihat", cx:168, cy:138, r:36, lbl:"HI-HAT", fill:"#854d0e" });
    pieces.push({ id:"tom1",  cx:328, cy:70,  r:28, lbl:"TOM 1", fill:shell });
    if (!spec.jazz) pieces.push({ id:"tom2", cx:436, cy:70, r:31, lbl:"TOM 2", fill:shell });
    pieces.push({ id:"floortom", cx:502, cy:146, r:42, lbl:"FLOOR TOM", fill:shell });
    pieces.push({ id:"crash", cx:222, cy:56, r:42, lbl:"CRASH", fill:"#a16207" });
    if (spec.dualCrash) pieces.push({ id:"crash", cx:522, cy:48, r:38, lbl:"CRASH 2", fill:"#a16207" });
    pieces.push({ id:"ride", cx:588, cy:88, r:52, lbl: spec.jazz ? "SIZZLE RIDE" : "RIDE", fill:"#92400e" });
    if (spec.china) pieces.push({ id:"crash", cx:668, cy:144, r:36, lbl: spec.stacks ? "TRASH STACK" : "CHINA", fill:"#78350f", china: true });

    wrap.innerHTML = `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <!-- Chrome Hardware Stands & Cymbal Boom Arms -->
        <g stroke="url(#silverChrome)" stroke-width="3.2" stroke-linecap="round" opacity="0.55">
          <line x1="168" y1="138" x2="128" y2="196"/>
          <line x1="222" y1="56" x2="178" y2="122"/>
          <line x1="588" y1="88" x2="646" y2="188"/>
          <line x1="328" y1="70" x2="380" y2="82"/>
          ${!spec.jazz ? `<line x1="436" y1="70" x2="380" y2="82"/>` : ""}
        </g>
        <g filter="url(#softStudioShadow)">
        ${pieces.map(pc => {
          const isCym = ["hihat","crash","ride"].includes(pc.id);
          const active = sel === pc.id;
          const lugs = !isCym ? Array.from({length: 8}, (_, li) => {
            const a = (li * Math.PI * 2) / 8;
            return `<circle cx="${(pc.cx + Math.cos(a)*(pc.r+1.5)).toFixed(1)}" cy="${(pc.cy + Math.sin(a)*(pc.r+1.5)).toFixed(1)}" r="2.2" fill="url(#silverChrome)" stroke="#0f172a" stroke-width="0.6"/>`;
          }).join("") : "";
          return `<g class="drum-piece" data-d="${pc.id}" style="cursor:pointer;">
            ${pc.id === "ride" ? `<circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r + 10}" fill="none" stroke="${accent}" stroke-width="2" stroke-dasharray="6 5" opacity="0.65" filter="url(#glow)"/>` : ''}
            ${isCym ? `
              <!-- Lathed B20 Bronze Cymbal with Concentric Grooves, Specular Wedges & Bell Dome -->
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r}" fill="url(#bronzeCymbal)" stroke="${active ? accent : '#fef08a'}" stroke-width="${active ? 3.2 : 1.6}" ${pc.china ? 'stroke-dasharray="7 3"' : ''} ${active ? 'filter="url(#glow)"' : ''}/>
              <path d="M${pc.cx},${pc.cy} L${pc.cx - pc.r*0.72},${pc.cy - pc.r*0.65} A${pc.r},${pc.r} 0 0,1 ${pc.cx - pc.r*0.22},${pc.cy - pc.r*0.95} Z" fill="rgba(255,255,255,0.24)"/>
              <path d="M${pc.cx},${pc.cy} L${pc.cx + pc.r*0.72},${pc.cy + pc.r*0.65} A${pc.r},${pc.r} 0 0,1 ${pc.cx + pc.r*0.22},${pc.cy + pc.r*0.95} Z" fill="rgba(255,255,255,0.18)"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${(pc.r*0.74).toFixed(1)}" fill="none" stroke="rgba(66,32,6,0.28)" stroke-width="0.8"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${(pc.r*0.50).toFixed(1)}" fill="none" stroke="rgba(255,250,210,0.24)" stroke-width="0.8"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${Math.max(8, pc.r*0.24).toFixed(1)}" fill="url(#brassPolished)" stroke="rgba(255,255,255,0.45)" stroke-width="0.9"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="2.8" fill="url(#silverChrome)" stroke="#1e293b" stroke-width="0.8"/>
            ` : `
              <!-- 3D Shell Outer Rim + Remo Coated Head + Chrome Tension Lugs -->
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r+3}" fill="${pc.fill}" stroke="${active ? accent : rim}" stroke-width="${active ? 3.2 : 2}" ${active ? 'filter="url(#glow)"' : ''}/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r - 2.5}" fill="url(#drumHead)" stroke="url(#silverChrome)" stroke-width="2.2"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${(pc.r*0.36).toFixed(1)}" fill="rgba(120,113,108,0.14)"/>
              ${lugs}
            `}
            ${spec.jazz && pc.id === "ride" ? [0,1,2,3].map(rv => `<circle cx="${pc.cx + Math.cos(rv*1.4)*34}" cy="${pc.cy + Math.sin(rv*1.4)*34}" r="2.6" fill="url(#silverChrome)" stroke="#451a03" stroke-width="0.6"/>`).join("") : ""}
            <text x="${pc.cx}" y="${pc.cy + pc.r + 14}" text-anchor="middle" fill="${active ? accent : '#94a3b8'}" font-size="8.4" font-family="monospace" font-weight="bold">${pc.lbl}</text>
          </g>`;
        }).join("")}
        </g>
        <g id="svgSnareTarget" style="cursor:ew-resize;">
          <line x1="278" y1="154" x2="320" y2="154" stroke="rgba(249,115,22,0.65)" stroke-width="1.6" stroke-dasharray="3 2"/>
          <circle cx="${snareDotX}" cy="154" r="8" fill="${accent}" stroke="#fff" stroke-width="2" filter="url(#glow)"/>
        </g>
      </svg>`;

    wrap.querySelectorAll(".drum-piece").forEach(el => {
      el.onclick = () => { state.drumSelected = el.dataset.d; triggerDrumPiece(state.drumSelected); renderDiegeticStage(); };
    });
    bindSvgHorizontalDrag("diegeticSvg", "svgSnareTarget", 278, 318, v => setParam("strike_pos", v));
  }

  // ==================== 7. BASSES (7 DISTINCT MODELS) ====================
  else if (fam === "basses") {
    const pluck = p.pluck_position !== undefined ? p.pluck_position : 0.5;
    const styles = ["Finger", "Pick", "Slap", "Pop", "Harmonics"];
    const curStyle = Math.round((p.articulation || 0) * 4);
    styles.forEach((st, idx) => {
      const b = document.createElement("button");
      b.className = "diegetic-pill" + (curStyle === idx ? " active" : "");
      b.textContent = st;
      b.onclick = () => setParam("articulation", idx / 4);
      quick.appendChild(b);
    });
    const pluckX = 435 + pluck * 145;
    const bShape = spec.shape || "p_bass";
    const is6 = bShape === "imperial6";
    const isUpright = bShape === "upright";
    const isHofner = bShape === "violin_bass";
    const bodyPath = isUpright
      ? "M310,110 C325,52 385,34 445,48 C478,56 485,78 512,78 C545,78 572,28 638,32 C692,36 710,72 710,110 C710,148 692,184 638,188 C572,192 545,142 512,142 C485,142 478,164 445,172 C385,186 325,168 310,110 Z"
      : isHofner
      ? "M345,110 C345,56 400,38 452,52 C480,60 488,78 514,78 C544,78 566,38 622,42 C676,46 696,76 696,110 C696,144 676,174 622,178 C566,182 544,142 514,142 C488,142 480,160 452,168 C400,182 345,164 345,110 Z"
      : is6
      ? "M355,66 C398,28 485,30 538,44 C600,26 688,42 695,110 C698,178 602,196 525,176 C458,186 392,166 378,136 C415,126 420,80 355,66 Z"
      : bShape === "j_bass"
      ? "M355,60 C395,24 475,24 525,44 C595,28 686,44 692,116 C696,184 585,202 510,174 C448,188 388,164 374,136 C410,126 412,78 355,60 Z"
      : "M365,68 C400,26 475,26 520,42 C580,22 675,38 688,108 C698,176 595,198 518,178 C460,192 395,172 375,142 C412,132 415,82 365,68 Z";

    const fillGrad = bShape === "j_bass" ? "url(#jCream)" : bShape === "musicman" ? "url(#mmBlue)" : bShape === "fretless" ? "url(#woodWalnut)" : is6 ? "url(#impBurl)" : isUpright ? "url(#woodSpruce)" : "url(#woodSunburst)";
    const strCount = is6 ? 6 : 4;

    wrap.innerHTML = `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2, `
          <linearGradient id="jCream" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef9e7"/><stop offset="55%" stop-color="#f5deb3"/><stop offset="100%" stop-color="#a67c52"/></linearGradient>
          <linearGradient id="mmBlue" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#38bdf8"/><stop offset="42%" stop-color="#0369a1"/><stop offset="100%" stop-color="#082f49"/></linearGradient>
          <linearGradient id="impBurl" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#f59e0b"/><stop offset="45%" stop-color="#92400e"/><stop offset="100%" stop-color="#1e1b18"/></linearGradient>
          <linearGradient id="tortoiseGuard" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#7c2d12"/><stop offset="48%" stop-color="#450a0a"/><stop offset="100%" stop-color="#1c0604"/></linearGradient>
        `)}
        ${studioBackdrop()}
        <g filter="url(#softStudioShadow)">
          ${isUpright ? `<line x1="704" y1="110" x2="752" y2="110" stroke="url(#silverChrome)" stroke-width="4.2" stroke-linecap="round"/>` : ""}
          <!-- Sculpted Bass Body + Grain + Glossy Varnish Sheen -->
          <path d="${bodyPath}" fill="${fillGrad}" stroke="${bShape === 'musicman' ? '#7dd3fc' : '#ea580c'}" stroke-width="2"/>
          <path d="${bodyPath}" fill="url(#woodGrainPattern)" opacity="${bShape === 'musicman' ? 0.2 : 0.7}"/>
          <path d="${bodyPath}" fill="url(#varnishSheen)"/>
          <!-- Pickguards & Chrome Control Plates -->
          ${bShape === "p_bass" ? `<path d="M402,76 C446,64 510,72 528,112 C540,148 590,148 618,158 C580,174 472,174 415,146 Z" fill="url(#tortoiseGuard)" stroke="#f5f5f4" stroke-width="1.2" opacity="0.92"/>` : ""}
          ${bShape === "musicman" ? `<ellipse cx="478" cy="116" rx="54" ry="44" fill="url(#woodEbony)" stroke="#94a3b8" stroke-width="1.4"/>` : ""}
          ${bShape === "j_bass" ? `<path d="M510,145 L625,145 C638,145 638,166 625,166 L510,166 Z" fill="url(#silverChrome)" stroke="#475569"/>
            ${[535,568,602].map(kx => `<circle cx="${kx}" cy="155.5" r="6.5" fill="url(#gunmetal)" stroke="#e2e8f0" stroke-width="1.2"/>`).join("")}` : ""}
          ${bShape === "p_bass" ? [542,578].map(kx => `<circle cx="${kx}" cy="154" r="6.5" fill="url(#silverChrome)" stroke="#334155" stroke-width="1.1"/>`).join("") : ""}
          ${isUpright ? `<path d="M485,68 C502,60 526,64 540,76 C530,80 508,74 492,80 Z" fill="#0d0501"/><path d="M485,152 C502,160 526,156 540,144 C530,140 508,146 492,140 Z" fill="#0d0501"/>` : ""}
          <!-- Neck, Fingerboard, Frets & Mother-of-Pearl Dot Inlays -->
          <rect x="85" y="${is6 ? 91 : 95}" width="330" height="${is6 ? 36 : 28}" rx="3" fill="${bShape === 'fretless' || isUpright ? 'url(#woodEbony)' : 'url(#woodMahogany)'}" stroke="#78350f"/>
          ${bShape !== "fretless" && !isUpright ? Array.from({length:12},(_,i)=>`<line x1="${115+i*24}" y1="${is6?92:96}" x2="${115+i*24}" y2="${is6?126:122}" stroke="url(#silverChrome)" stroke-width="1.1" opacity="0.65"/>${[1,3,5,7,10].includes(i)?`<circle cx="${127+i*24}" cy="109" r="2.4" fill="url(#pearlInlay)" opacity="0.85"/>`:""}`).join("") : ""}
          <!-- Headstock & Chrome Cloverleaf Tuning Keys -->
          <path d="M26,88 C55,75 85,84 88,95 L88,123 C75,134 38,137 26,118 Z" fill="url(#woodMaple)" stroke="#78350f" stroke-width="1.3"/>
          ${Array.from({length: Math.min(4, strCount)}, (_, ti) => `<circle cx="${40 + ti*12}" cy="84" r="5" fill="url(#silverChrome)" stroke="#334155" stroke-width="0.9"/>`).join("")}
          <!-- Model-Specific Metallic Pole-Piece Pickups -->
          ${bShape === "p_bass" ? `
            <g class="bass-pu" data-pu="0" style="cursor:pointer;">
              <rect x="462" y="84" width="19" height="24" rx="3" fill="url(#gunmetal)" stroke="${accent2}" stroke-width="2" filter="url(#glow)"/>
              <circle cx="471.5" cy="91" r="2.2" fill="url(#silverChrome)"/><circle cx="471.5" cy="101" r="2.2" fill="url(#silverChrome)"/>
              <rect x="484" y="108" width="19" height="24" rx="3" fill="url(#gunmetal)" stroke="${accent}" stroke-width="2" filter="url(#glow)"/>
              <circle cx="493.5" cy="115" r="2.2" fill="url(#silverChrome)"/><circle cx="493.5" cy="125" r="2.2" fill="url(#silverChrome)"/>
            </g>` : bShape === "musicman" ? `
            <g class="bass-pu" data-pu="1" style="cursor:pointer;">
              <rect x="536" y="78" width="38" height="62" rx="5" fill="url(#gunmetal)" stroke="${accent}" stroke-width="2.4" filter="url(#glow)"/>
              ${[88,101,115,128].map(py => `<circle cx="548" cy="${py}" r="3.2" fill="url(#silverChrome)"/><circle cx="562" cy="${py}" r="3.2" fill="url(#silverChrome)"/>`).join("")}
            </g>` : !isUpright ? `
            <g class="bass-pu" data-pu="0" style="cursor:pointer;">
              <rect x="458" y="80" width="${is6 ? 26 : 20}" height="58" rx="4" fill="url(#gunmetal)" stroke="${state.bassPickup !== 1 ? accent2 : '#475569'}" stroke-width="2.1" ${state.bassPickup !== 1 ? 'filter="url(#glow)"' : ''}/>
              ${[90,102,115,127].map(py => `<circle cx="${458 + (is6?13:10)}" cy="${py}" r="2.1" fill="url(#silverChrome)"/>`).join("")}
            </g>
            <g class="bass-pu" data-pu="1" style="cursor:pointer;">
              <rect x="546" y="80" width="${is6 ? 26 : 20}" height="58" rx="4" fill="url(#gunmetal)" stroke="${state.bassPickup !== 0 ? accent : '#475569'}" stroke-width="2.1" ${state.bassPickup !== 0 ? 'filter="url(#glow)"' : ''}/>
              ${[90,102,115,127].map(py => `<circle cx="${546 + (is6?13:10)}" cy="${py}" r="2.1" fill="url(#silverChrome)"/>`).join("")}
            </g>` : `<rect x="548" y="84" width="13" height="52" rx="3" fill="url(#woodMaple)" stroke="#6e4f28"/>`}
          <!-- High-Mass Chrome Bridge & Saddles -->
          <rect x="606" y="85" width="28" height="48" rx="3.5" fill="${isUpright ? 'url(#woodEbony)' : 'url(#silverChrome)'}" stroke="#334155" stroke-width="1.2"/>
          <!-- Roundwound Bass Strings -->
          ${Array.from({length: strCount}, (_, i) => {
            const sy = (is6 ? 95 : 99) + i * (is6 ? 5.6 : 6.5);
            return `<line x1="72" y1="${sy}" x2="620" y2="${sy}" stroke="${i===1?accent:'#e2e8f0'}" stroke-width="${1.5+i*0.38}" ${i===1?'filter="url(#stringGlow)"':''}/>`;
          }).join("")}
        </g>
        <g id="svgPluckWedge" style="cursor:ew-resize;">
          <polygon points="${pluckX},72 ${pluckX-10},52 ${pluckX+10},52" fill="${accent}" stroke="#fff" stroke-width="1.5" filter="url(#glow)"/>
          <line x1="${pluckX}" y1="72" x2="${pluckX}" y2="136" stroke="${accent}" stroke-width="2" stroke-dasharray="4 3"/>
          <text x="${pluckX}" y="44" text-anchor="middle" fill="${accent}" font-size="8.8" font-family="monospace" font-weight="bold">PLUCK ${Math.round(pluck*100)}%</text>
        </g>
      </svg>`;

    wrap.querySelectorAll(".bass-pu").forEach(el => {
      el.onclick = () => { state.bassPickup = (state.bassPickup + 1) % 3; setParam("tone", [0.35, 0.95, 0.72][state.bassPickup]); };
    });
    bindSvgHorizontalDrag("diegeticSvg", "svgPluckWedge", 435, 580, v => setParam("pluck_position", v));
  }

  // ==================== 8. PLUCKED (4 DISTINCT MODELS) ====================
  else {
    const pShape = spec.shape || "classical";
    const isHarp = pShape === "concert_harp" || pShape === "celtic_harp";
    const isCeltic = pShape === "celtic_harp";
    const isCutaway = pShape === "cutaway";
    const pluck = p.pluck_position !== undefined ? p.pluck_position : 0.5;
    const pluckX = isHarp ? (245 + pluck * 285) : (405 + pluck * 175);
    quick.innerHTML = `<span class="stage-tag">Pluck Pos: ${Math.round(pluck*100)}%</span>`;

    wrap.innerHTML = isHarp ? `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g filter="url(#softStudioShadow)">
        ${isCeltic ? `
          <!-- Celtic Mahogany Lever Harp -->
          <path d="M210,44 C295,22 415,58 545,48" fill="none" stroke="url(#woodMahogany)" stroke-width="14" stroke-linecap="round"/>
          <path d="M215,44 C192,102 192,148 215,192" fill="none" stroke="url(#woodMahogany)" stroke-width="14" stroke-linecap="round"/>
          <line x1="215" y1="192" x2="545" y2="48" stroke="url(#woodSpruce)" stroke-width="17" stroke-linecap="round"/>
          <line x1="215" y1="192" x2="545" y2="48" stroke="#451a03" stroke-width="3" stroke-dasharray="10 8" opacity="0.55"/>
        ` : `
          <!-- Gilded 47-String Concert Pedal Harp with Fluted Column & Pedal Base -->
          <path d="M178,34 C280,14 435,54 584,42" fill="none" stroke="url(#brassPolished)" stroke-width="16" stroke-linecap="round"/>
          <line x1="184" y1="34" x2="184" y2="196" stroke="url(#brassPolished)" stroke-width="18" stroke-linecap="round"/>
          <line x1="181" y1="42" x2="181" y2="188" stroke="rgba(255,255,255,0.45)" stroke-width="2"/>
          <line x1="187" y1="42" x2="187" y2="188" stroke="rgba(90,45,5,0.45)" stroke-width="2"/>
          <!-- Crown Capital & Soundboard with Ribs -->
          <ellipse cx="184" cy="30" rx="14" ry="8" fill="url(#brassPolished)" stroke="#fef08a" stroke-width="1.2"/>
          <line x1="184" y1="196" x2="584" y2="42" stroke="url(#woodSpruce)" stroke-width="20" stroke-linecap="round"/>
          <line x1="188" y1="194" x2="580" y2="44" stroke="#78350f" stroke-width="3" stroke-dasharray="12 8" opacity="0.55"/>
          <rect x="164" y="189" width="48" height="15" rx="4" fill="url(#brassPolished)" stroke="#713f12" stroke-width="1.3"/>
        `}
        ${Array.from({length: isCeltic ? 12 : 16}, (_, i) => {
          const x = (isCeltic ? 242 : 214) + i * (isCeltic ? 25 : 23);
          const yTop = 40 + Math.sin(i * 0.25) * 9;
          const yBot = 180 - i * (isCeltic ? 10.5 : 8.5);
          const sCol = i%7===0 ? "#ef4444" : (i%7===3 ? accent : "#e2e8f0");
          return `<line x1="${x}" y1="${yTop}" x2="${x}" y2="${yBot}" stroke="${sCol}" stroke-width="1.4" opacity="0.88" ${i%7===3?'filter="url(#stringGlow)"':''}/>
            ${isCeltic ? `<circle cx="${x}" cy="${yTop+12}" r="2.8" fill="url(#silverChrome)"/>` : ""}`;
        }).join("")}
        </g>
        <ellipse cx="${pluckX}" cy="108" rx="18" ry="38" fill="none" stroke="${accent}" stroke-width="2" stroke-dasharray="5 4" filter="url(#glow)"/>
        <ellipse cx="${pluckX}" cy="108" rx="34" ry="54" fill="none" stroke="${accent2}" stroke-width="1.2" opacity="0.55"/>
        <g id="svgPlectrum" style="cursor:ew-resize;">
          <circle cx="${pluckX}" cy="108" r="9" fill="${accent}" stroke="#fff" stroke-width="2" filter="url(#glow)"/>
          <text x="${pluckX}" y="198" text-anchor="middle" fill="${accent}" font-size="8.8" font-family="monospace">PLUCK ${Math.round(pluck*100)}%</text>
        </g>
      </svg>` : `
      <svg viewBox="0 0 760 220" id="diegeticSvg">
        ${studioDefs(accent, accent2, `
          <linearGradient id="gTop" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="${isCutaway ? '#d68945' : '#f2d3a2'}"/><stop offset="52%" stop-color="${isCutaway ? '#9a5220' : '#c28b52'}"/><stop offset="100%" stop-color="#4a250a"/>
          </linearGradient>
        `)}
        ${studioBackdrop()}
        <g filter="url(#softStudioShadow)">
          <!-- Classical Spruce vs Venetian Cutaway Cedar Body + Grain + Varnish Sheen -->
          <path d="${isCutaway
            ? 'M315,110 C315,48 380,26 445,48 C475,58 492,70 520,56 C585,22 695,38 695,110 C695,182 585,198 520,164 C492,150 472,158 446,162 C416,166 410,136 378,136 C348,136 330,124 315,110 Z'
            : 'M310,110 C310,48 380,26 445,48 C475,58 492,70 520,56 C585,22 695,38 695,110 C695,182 585,198 520,164 C492,150 475,162 445,172 C380,194 310,172 310,110 Z'}"
            fill="url(#gTop)" stroke="#f5e1c8" stroke-width="2.2"/>
          <path d="${isCutaway
            ? 'M315,110 C315,48 380,26 445,48 C475,58 492,70 520,56 C585,22 695,38 695,110 C695,182 585,198 520,164 C492,150 472,158 446,162 C416,166 410,136 378,136 C348,136 330,124 315,110 Z'
            : 'M310,110 C310,48 380,26 445,48 C475,58 492,70 520,56 C585,22 695,38 695,110 C695,182 585,198 520,164 C492,150 475,162 445,172 C380,194 310,172 310,110 Z'}"
            fill="url(#woodGrainPattern)" opacity="0.72"/>
          <path d="${isCutaway
            ? 'M315,110 C315,48 380,26 445,48 C475,58 492,70 520,56 C585,22 695,38 695,110 C695,182 585,198 520,164 C492,150 472,158 446,162 C416,166 410,136 378,136 C348,136 330,124 315,110 Z'
            : 'M310,110 C310,48 380,26 445,48 C475,58 492,70 520,56 C585,22 695,38 695,110 C695,182 585,198 520,164 C492,150 475,162 445,172 C380,194 310,172 310,110 Z'}"
            fill="url(#varnishSheen)"/>
          <!-- Multi-Ring Mosaic Rosette + Dark Recessed Soundhole -->
          <circle cx="475" cy="110" r="41" fill="none" stroke="${isCutaway ? '#38bdf8' : '#f59e0b'}" stroke-width="2" stroke-dasharray="3 2" opacity="0.8"/>
          <circle cx="475" cy="110" r="37" fill="none" stroke="#fef3c7" stroke-width="1.2" opacity="0.6"/>
          <circle cx="475" cy="110" r="33" fill="url(#bellThroat)" stroke="#291206" stroke-width="2"/>
          ${isCutaway ? `<path d="M475,146 C508,148 532,162 522,174 C495,178 468,166 475,146 Z" fill="#3b1206" stroke="#7c2d12" stroke-width="1" opacity="0.9"/>` : ""}
          <!-- Rosewood Fingerboard + Frets + Nut -->
          <rect x="82" y="95" width="320" height="30" rx="2" fill="url(#woodEbony)" stroke="#5c3d28"/>
          ${Array.from({length:12},(_,i)=>`<line x1="${108+i*24}" y1="96" x2="${108+i*24}" y2="124" stroke="url(#silverChrome)" stroke-width="1" opacity="0.6"/>`).join("")}
          <rect x="80" y="95" width="4" height="30" rx="1" fill="#fef3c7"/>
          <!-- Slotted Classical Headstock vs Steel-String Headstock -->
          <rect x="26" y="91" width="54" height="38" rx="4" fill="url(#woodMahogany)" stroke="#854d27" stroke-width="1.4"/>
          ${!isCutaway
            ? `<rect x="36" y="98" width="34" height="8" rx="3" fill="#09090b"/><rect x="36" y="114" width="34" height="8" rx="3" fill="#09090b"/>${[42,53,64].map(rx=>`<circle cx="${rx}" cy="90" r="3.2" fill="url(#pearlInlay)"/><circle cx="${rx}" cy="130" r="3.2" fill="url(#pearlInlay)"/>`).join("")}`
            : [38,52,66].map(rx=>`<circle cx="${rx}" cy="87" r="3.8" fill="url(#silverChrome)" stroke="#334155"/><circle cx="${rx}" cy="133" r="3.8" fill="url(#silverChrome)" stroke="#334155"/>`).join("")}
          <!-- Carved Rosewood Bridge + Ivory Saddle + Bridge Pins -->
          <rect x="580" y="83" width="21" height="54" rx="3" fill="url(#woodEbony)" stroke="#a88b70" stroke-width="1.2"/>
          <rect x="585" y="88" width="3.5" height="44" rx="1" fill="#fef9c3"/>
          ${[0,1,2,3,4,5].map(i => `<circle cx="595" cy="${97+i*5.2}" r="1.8" fill="#fef3c7"/><line x1="82" y1="${98+i*4.8}" x2="590" y2="${98+i*4.8}" stroke="${i===2?accent:(isCutaway?'#fbbf24':'#f1f5f9')}" stroke-width="${1.0+i*0.18}" ${i===2?'filter="url(#stringGlow)"':''}/>`).join("")}
        </g>
        <circle cx="${pluckX}" cy="110" r="22" fill="none" stroke="${accent}" stroke-width="2" filter="url(#glow)" opacity="0.8"/>
        <circle cx="${pluckX}" cy="110" r="38" fill="none" stroke="${accent2}" stroke-width="1.3" stroke-dasharray="5 4" opacity="0.55"/>
        <g id="svgPlectrum" style="cursor:ew-resize;">
          <polygon points="${pluckX},94 ${pluckX-10},74 ${pluckX+10},74" fill="${accent}" stroke="#fff" stroke-width="1.5" filter="url(#glow)"/>
          <text x="${pluckX}" y="66" text-anchor="middle" fill="${accent}" font-size="8.8" font-family="monospace" font-weight="bold">PLUCK ${Math.round(pluck*100)}%</text>
        </g>
      </svg>`;

    bindSvgHorizontalDrag("diegeticSvg", "svgPlectrum", isHarp ? 245 : 405, isHarp ? 530 : 580, v => setParam("pluck_position", v));
  }
}

function bindSvgHorizontalDrag(svgId, handleId, minX, maxX, onVal) {
  const svg = document.getElementById(svgId);
  const handle = document.getElementById(handleId);
  if (!svg || !handle) return;
  handle.addEventListener("pointerdown", e => {
    e.preventDefault();
    const move = ev => {
      const rect = svg.getBoundingClientRect();
      const xSvg = ((ev.clientX - rect.left) / rect.width) * 760;
      onVal(clamp((xSvg - minX) / (maxX - minX), 0, 1));
    };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
}

function bindSvgVerticalDrag(svgId, handleId, minY, maxY, onVal) {
  const svg = document.getElementById(svgId);
  const handle = document.getElementById(handleId);
  if (!svg || !handle) return;
  handle.addEventListener("pointerdown", e => {
    e.preventDefault();
    const move = ev => {
      const rect = svg.getBoundingClientRect();
      const ySvg = ((ev.clientY - rect.top) / rect.height) * 220;
      onVal(clamp(1 - (ySvg - minY) / (maxY - minY), 0, 1));
    };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
}

// === 6 FAMILY-ADAPTED ROTARY KNOBS ===
function createKnobMarkup(id, label, val) {
  const angle = -135 + val * 270;
  const r = 22, cx = 29, cy = 29;
  const startRad = (-225) * Math.PI / 180;
  const endRad = (-225 + val * 270) * Math.PI / 180;
  const x1 = cx + r * Math.cos(startRad), y1 = cy + r * Math.sin(startRad);
  const x2 = cx + r * Math.cos(endRad), y2 = cy + r * Math.sin(endRad);
  const large = val * 270 > 180 ? 1 : 0;
  const arcD = val > 0.005 ? `M ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}` : "";
  return `
    <svg class="knob-svg" viewBox="0 0 58 58" data-knob-id="${id}">
      <circle cx="29" cy="29" r="22" fill="none" stroke="rgba(255,255,255,0.10)" stroke-width="3.5" stroke-dasharray="104 40" transform="rotate(135 29 29)"/>
      <path class="k-arc" d="${arcD}" fill="none" stroke="var(--accent)" stroke-width="3.5" stroke-linecap="round"/>
      <circle cx="29" cy="29" r="16" fill="url(#knobGrad)" stroke="rgba(255,255,255,0.18)" stroke-width="1"/>
      <defs>
        <radialGradient id="knobGrad" cx="35%" cy="30%" r="70%">
          <stop offset="0%" stop-color="#3a4559"/><stop offset="100%" stop-color="#111622"/>
        </radialGradient>
      </defs>
      <g class="k-ptr" transform="rotate(${angle} 29 29)">
        <line x1="29" y1="29" x2="29" y2="15" stroke="var(--accent)" stroke-width="2.4" stroke-linecap="round"/>
      </g>
    </svg>
    <span class="knob-label" title="${label}">${label}</span>
    <span class="knob-val" data-knob-val="${id}">${Math.round(val * 100)}%</span>`;
}

function renderEasyKnobs() {
  const grid = document.getElementById("easyKnobsGrid");
  grid.innerHTML = "";
  state.inst.easy.forEach(item => {
    const val = state.params[item.id] !== undefined ? state.params[item.id] : item.default;
    const div = document.createElement("div");
    div.className = "knob-unit";
    div.innerHTML = createKnobMarkup(item.id, item.label, val);
    const svg = div.querySelector(".knob-svg");
    svg.addEventListener("pointerdown", e => {
      e.preventDefault();
      const startY = e.clientY;
      const startVal = state.params[item.id] ?? item.default;
      const move = ev => setParam(item.id, clamp(startVal + (startY - ev.clientY) / 130, 0, 1));
      const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    });
    svg.addEventListener("dblclick", () => setParam(item.id, item.default));
    grid.appendChild(div);
  });
}

function updateEasyKnobVisuals() {
  state.inst.easy.forEach(item => {
    const svg = document.querySelector(`.knob-svg[data-knob-id="${item.id}"]`);
    const valEl = document.querySelector(`[data-knob-val="${item.id}"]`);
    if (!svg || !valEl) return;
    const val = state.params[item.id] ?? item.default;
    const angle = -135 + val * 270;
    const r = 22, cx = 29, cy = 29;
    const startRad = (-225) * Math.PI / 180;
    const endRad = (-225 + val * 270) * Math.PI / 180;
    const x1 = cx + r * Math.cos(startRad), y1 = cy + r * Math.sin(startRad);
    const x2 = cx + r * Math.cos(endRad), y2 = cy + r * Math.sin(endRad);
    const large = val * 270 > 180 ? 1 : 0;
    svg.querySelector(".k-arc").setAttribute("d", val > 0.005 ? `M ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}` : "");
    svg.querySelector(".k-ptr").setAttribute("transform", `rotate(${angle} 29 29)`);
    valEl.textContent = `${Math.round(val * 100)}%`;
  });
}

// === FLANKING VERTICAL EXPRESSIVE METERS ===
function updateMetersUI() {
  const m = state.meters;
  document.getElementById("mFillPitch").style.height = `${Math.round(m.pitch * 100)}%`;
  document.getElementById("mValPitch").textContent = `${((m.pitch - 0.5) * 4).toFixed(1)}`;
  document.getElementById("mFillVib").style.height = `${Math.round(m.vibrato * 100)}%`;
  document.getElementById("mValVib").textContent = `${Math.round(m.vibrato * 100)}%`;
  document.getElementById("mFillVel").style.height = `${Math.round(m.velocity * 100)}%`;
  document.getElementById("mValVel").textContent = `${Math.round(m.velocity * 100)}%`;
  document.getElementById("mFillExpr").style.height = `${Math.round(m.expression * 100)}%`;
  document.getElementById("mValExpr").textContent = `${Math.round(m.expression * 100)}%`;
}

document.querySelectorAll(".v-meter-track").forEach(track => {
  const key = track.dataset.meter;
  const setFromEvent = e => {
    const rect = track.getBoundingClientRect();
    const v = clamp(1 - (e.clientY - rect.top) / rect.height, 0, 1);
    state.meters[key] = v;
    if (key === "vibrato") state.params.vibrato_depth = v;
    if (key === "expression") { state.params.expression = v; state.params.dynamics = v; }
    updateMetersUI();
    updateEasyKnobVisuals();
  };
  track.addEventListener("pointerdown", e => {
    e.preventDefault();
    setFromEvent(e);
    const up = () => {
      if (key === "pitch") { state.meters.pitch = 0.5; updateMetersUI(); }
      window.removeEventListener("pointermove", setFromEvent);
      window.removeEventListener("pointerup", up);
    };
    window.addEventListener("pointermove", setFromEvent);
    window.addEventListener("pointerup", up);
  });
});

// === UPPER PHYSICS LAB CANVASES (WAVEFORM + H1-H16 / 7-BAND EQ / BEZIER ENV) ===
function sizeCanvas(c) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = c.clientWidth || 400, h = c.clientHeight || 156;
  if (c.width !== Math.floor(w * dpr) || c.height !== Math.floor(h * dpr)) {
    c.width = Math.floor(w * dpr); c.height = Math.floor(h * dpr);
  }
  const ctx = c.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

function drawWaveLoop() {
  const c = document.getElementById("waveCanvas");
  if (c && state.mode !== "ensemble") {
    const { ctx, w, h } = sizeCanvas(c);
    const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
    const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";

    ctx.clearRect(0, 0, w, h);
    // Subtle oscilloscope grid
    ctx.strokeStyle = "rgba(255,255,255,0.05)";
    ctx.lineWidth = 1;
    for (let x = 0; x < w; x += w / 8) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
    for (let y = 0; y < h; y += h / 4) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }

    const midY = h * 0.5;
    const vibMod = Math.sin(state.wavePhase * 2.2) * state.meters.vibrato * 0.28;
    const ampScale = (h * 0.34) * (0.45 + state.meters.expression * 0.55) * (1 + state.stringExcite * 0.2);

    // Dashed Fundamental Sine
    ctx.beginPath();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = "rgba(255,255,255,0.22)";
    ctx.lineWidth = 1.2;
    for (let x = 0; x <= w; x += 2) {
      const t = (x / w) * Math.PI * 4 + state.wavePhase;
      const y = midY - Math.sin(t + vibMod) * ampScale * 0.85;
      if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.stroke();
    ctx.setLineDash([]);

    // Composite Harmonic Sum H1-H16
    let norm = 0;
    for (let k = 0; k < 16; k++) norm += state.harmonics[k];
    norm = Math.max(norm, 1.0);

    ctx.beginPath();
    for (let x = 0; x <= w; x += 2) {
      const theta = (x / w) * Math.PI * 4 + state.wavePhase;
      let sum = 0;
      for (let k = 0; k < 16; k++) {
        sum += state.harmonics[k] * Math.sin((k + 1) * theta + vibMod * (k + 1) * 0.4);
      }
      const y = midY - (sum / (norm * 0.55)) * ampScale;
      if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = accent;
    ctx.lineWidth = 2.4;
    ctx.shadowColor = accent;
    ctx.shadowBlur = 12;
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Subtle secondary harmonic glow trail
    ctx.strokeStyle = accent2;
    ctx.globalAlpha = 0.28;
    ctx.lineWidth = 5;
    ctx.stroke();
    ctx.globalAlpha = 1;

    const f0 = midiToFreq(state.activeNote);
    let hSum = 0; for (let k = 1; k < 16; k++) hSum += state.harmonics[k] * state.harmonics[k];
    const thd = Math.min(99, Math.round((Math.sqrt(hSum) / Math.max(0.1, state.harmonics[0])) * 100));
    document.getElementById("scopeReadout").textContent = `f0 = ${f0.toFixed(1)} Hz · THD ${thd}%`;
  }

  // Animate phase, string excitation & VU decay
  state.wavePhase += 0.045 + state.stringExcite * 0.04;
  state.stringExcite *= 0.94;
  state.vuLevel = Math.max(0.06, state.vuLevel * 0.93 + (state.activeNotes.size > 0 ? 0.06 : 0));
  const vuL = document.getElementById("vuL"), vuR = document.getElementById("vuR");
  if (vuL && vuR) {
    const jitter = (Math.random() - 0.5) * 0.06;
    vuL.style.height = `${Math.round(clamp(state.vuLevel + jitter, 0.04, 1) * 100)}%`;
    vuR.style.height = `${Math.round(clamp(state.vuLevel - jitter, 0.04, 1) * 100)}%`;
  }
  requestAnimationFrame(drawWaveLoop);
}

function drawEditorCanvas() {
  const c = document.getElementById("editorCanvas");
  if (!c) return;
  const { ctx, w, h } = sizeCanvas(c);
  const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
  const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";
  ctx.clearRect(0, 0, w, h);

  // Grid
  ctx.strokeStyle = "rgba(255,255,255,0.05)";
  ctx.lineWidth = 1;
  for (let y = h * 0.25; y < h; y += h * 0.25) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }

  if (state.labTab === "harmonics") {
    const padX = 14, padB = 20, padT = 22;
    const barW = (w - padX * 2) / 16;
    for (let i = 0; i < 16; i++) {
      const val = state.harmonics[i];
      const x = padX + i * barW + 3;
      const bw = Math.max(6, barW - 6);
      const bh = val * (h - padT - padB);
      const y = h - padB - bh;
      const grad = ctx.createLinearGradient(0, y, 0, h - padB);
      grad.addColorStop(0, i === 0 ? accent2 : accent);
      grad.addColorStop(1, "rgba(255,255,255,0.08)");
      ctx.fillStyle = grad;
      ctx.fillRect(x, y, bw, bh);
      ctx.fillStyle = "rgba(255,255,255,0.75)";
      ctx.fillRect(x, y, bw, 2);
      ctx.fillStyle = "#8b9bb6";
      ctx.font = "9px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`H${i + 1}`, x + bw / 2, h - 6);
    }
  } else if (state.labTab === "eq") {
    const padX = 28, padY = 24;
    const pts = state.eqBands.map((b, i) => ({
      x: padX + (i / (state.eqBands.length - 1)) * (w - padX * 2),
      y: h * 0.5 - (b.gain / 12) * (h * 0.38),
      b
    }));
    // 0dB line
    ctx.strokeStyle = "rgba(255,255,255,0.16)";
    ctx.beginPath(); ctx.moveTo(0, h * 0.5); ctx.lineTo(w, h * 0.5); ctx.stroke();

    // Smooth Catmull-Rom curve
    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
      const cp1x = p1.x + (p2.x - p0.x) / 6, cp1y = p1.y + (p2.y - p0.y) / 6;
      const cp2x = p2.x - (p3.x - p1.x) / 6, cp2y = p2.y - (p3.y - p1.y) / 6;
      ctx.bezierCurveTo(cp1x, cp1y, cp2x, cp2y, p2.x, p2.y);
    }
    ctx.strokeStyle = accent; ctx.lineWidth = 2.5; ctx.shadowColor = accent; ctx.shadowBlur = 10; ctx.stroke();
    ctx.shadowBlur = 0;

    // Nodes & Labels
    pts.forEach(p => {
      ctx.beginPath(); ctx.arc(p.x, p.y, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = accent2; ctx.fill(); ctx.strokeStyle = "#06090f"; ctx.lineWidth = 1.8; ctx.stroke();
      ctx.fillStyle = "#94a3b8"; ctx.font = "9px monospace"; ctx.textAlign = "center";
      ctx.fillText(p.b.name, p.x, h - 6);
    });
  } else {
    // Bezier Envelope ADSR
    const padX = 20, padT = 26, padB = 20;
    const uw = w - padX * 2, uh = h - padT - padB;
    const x0 = padX;
    const xA = x0 + state.env.a * uw * 0.30;
    const xD = xA + state.env.d * uw * 0.30;
    const xS = xD + uw * 0.18;
    const xR = Math.min(w - padX, xS + state.env.r * uw * 0.28);
    const yBot = h - padB, yTop = padT, ySus = yBot - state.env.s * uh;

    ctx.beginPath();
    ctx.moveTo(x0, yBot);
    ctx.quadraticCurveTo(x0 + (xA - x0) * (1 - state.env.curve), yTop, xA, yTop);
    ctx.quadraticCurveTo(xA + (xD - xA) * 0.35, ySus, xD, ySus);
    ctx.lineTo(xS, ySus);
    ctx.quadraticCurveTo(xS + (xR - xS) * 0.35, yBot, xR, yBot);
    ctx.strokeStyle = accent; ctx.lineWidth = 2.6; ctx.shadowColor = accent; ctx.shadowBlur = 10; ctx.stroke();
    ctx.shadowBlur = 0;

    // Fill
    ctx.lineTo(x0, yBot);
    ctx.fillStyle = "rgba(255,255,255,0.06)";
    ctx.fill();

    // Control handles
    [
      { x: xA, y: yTop, lbl: `A ${Math.round(state.env.a*800)}ms` },
      { x: xD, y: ySus, lbl: `D/S ${Math.round(state.env.s*100)}%` },
      { x: xR, y: yBot, lbl: `R ${Math.round(state.env.r*1200)}ms` }
    ].forEach(pt => {
      ctx.beginPath(); ctx.arc(pt.x, pt.y, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = accent2; ctx.fill(); ctx.strokeStyle = "#06090f"; ctx.lineWidth = 1.8; ctx.stroke();
      ctx.fillStyle = "#cbd5e1"; ctx.font = "9px monospace"; ctx.textAlign = "center";
      ctx.fillText(pt.lbl, clamp(pt.x, 36, w - 36), pt.y > h - 30 ? pt.y - 10 : pt.y + 15);
    });
  }
}

// Interactive Editor Canvas Pointer Handler
(function bindEditorCanvas() {
  const c = document.getElementById("editorCanvas");
  let activeDrag = null;

  function handlePointer(e) {
    const rect = c.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    const w = rect.width, h = rect.height;

    if (state.labTab === "harmonics") {
      const padX = 14, padB = 20, padT = 22;
      const idx = Math.floor(((x - padX) / (w - padX * 2)) * 16);
      if (idx >= 0 && idx < 16) {
        state.harmonics[idx] = clamp(1 - (y - padT) / (h - padT - padB), 0.005, 1);
        drawEditorCanvas();
      }
    } else if (state.labTab === "eq") {
      const padX = 28;
      if (activeDrag === null) {
        let best = 0, bestD = 999;
        state.eqBands.forEach((_, i) => {
          const bx = padX + (i / (state.eqBands.length - 1)) * (w - padX * 2);
          if (Math.abs(x - bx) < bestD) { bestD = Math.abs(x - bx); best = i; }
        });
        activeDrag = best;
      }
      state.eqBands[activeDrag].gain = clamp(((h * 0.5 - y) / (h * 0.38)) * 12, -12, 12);
      updateAudioGlobals();
      drawEditorCanvas();
    } else {
      const nx = clamp((x - 20) / (w - 40), 0, 1);
      const ny = clamp(1 - (y - 26) / (h - 46), 0, 1);
      if (activeDrag === null) activeDrag = nx < 0.32 ? "a" : (nx < 0.68 ? "ds" : "r");
      if (activeDrag === "a") { state.env.a = clamp(nx / 0.32, 0.02, 1); state.env.curve = clamp(ny, 0.1, 0.9); }
      else if (activeDrag === "ds") { state.env.d = clamp((nx - 0.25) / 0.4, 0.05, 1); state.env.s = clamp(ny, 0.05, 1); }
      else { state.env.r = clamp((nx - 0.62) / 0.36, 0.05, 1); }
      drawEditorCanvas();
    }
  }

  c.addEventListener("pointerdown", e => {
    e.preventDefault(); activeDrag = null; handlePointer(e);
    const up = () => { activeDrag = null; window.removeEventListener("pointermove", handlePointer); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", handlePointer);
    window.addEventListener("pointerup", up);
  });
})();

// === 2D ROOM & POSITION STEREO MIC PAD ===
function drawMicPad() {
  const c = document.getElementById("micPadCanvas");
  if (!c) return;
  const { ctx, w, h } = sizeCanvas(c);
  const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
  ctx.clearRect(0, 0, w, h);

  // Distance rings
  ctx.strokeStyle = "rgba(255,255,255,0.08)";
  [0.25, 0.5, 0.78].forEach(r => {
    ctx.beginPath(); ctx.arc(w * 0.5, h * 0.88, h * r, Math.PI, 0); ctx.stroke();
  });

  // Stereo ORTF mic pair at bottom center
  const mx = w * 0.5, my = h * 0.86;
  ctx.strokeStyle = "rgba(255,255,255,0.28)";
  ctx.beginPath(); ctx.moveTo(mx - 8, my); ctx.lineTo(mx - 28, my - 32); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(mx + 8, my); ctx.lineTo(mx + 28, my - 32); ctx.stroke();
  ctx.fillStyle = "#94a3b8";
  ctx.beginPath(); ctx.arc(mx - 8, my, 3.5, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(mx + 8, my, 3.5, 0, Math.PI * 2); ctx.fill();

  // Instrument source dot
  const sx = 14 + state.mic.x * (w - 28);
  const sy = 14 + state.mic.y * (h - 34);
  ctx.strokeStyle = accent; ctx.globalAlpha = 0.35;
  ctx.beginPath(); ctx.moveTo(mx, my); ctx.lineTo(sx, sy); ctx.stroke();
  ctx.globalAlpha = 1;
  ctx.beginPath(); ctx.arc(sx, sy, 7, 0, Math.PI * 2);
  ctx.fillStyle = accent; ctx.shadowColor = accent; ctx.shadowBlur = 12; ctx.fill();
  ctx.shadowBlur = 0;

  const deg = Math.round((state.mic.x - 0.5) * 90);
  const dist = (0.6 + (1 - state.mic.y) * 3.8).toFixed(1);
  document.getElementById("micReadout").textContent = `${deg > 0 ? "+" : ""}${deg}° · ${dist}m`;
}

(function bindMicPad() {
  const c = document.getElementById("micPadCanvas");
  const move = e => {
    const r = c.getBoundingClientRect();
    state.mic.x = clamp((e.clientX - r.left) / r.width, 0, 1);
    state.mic.y = clamp((e.clientY - r.top) / r.height, 0, 1);
    state.params.angle = state.mic.x;
    state.params.room = clamp(1 - state.mic.y, 0, 1);
    updateAudioGlobals();
    drawMicPad();
    updateEasyKnobVisuals();
  };
  c.addEventListener("pointerdown", e => {
    e.preventDefault(); move(e);
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
})();

// === MASTER FADER ===
(function bindMasterFader() {
  const tr = document.getElementById("masterFader");
  const th = document.getElementById("masterThumb");
  const update = e => {
    const r = tr.getBoundingClientRect();
    state.masterGain = clamp(1 - (e.clientY - r.top) / r.height, 0, 1);
    th.style.top = `${Math.round((1 - state.masterGain) * (r.height - 14))}px`;
    updateAudioGlobals();
  };
  tr.addEventListener("pointerdown", e => {
    e.preventDefault(); update(e);
    const up = () => { window.removeEventListener("pointermove", update); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", update);
    window.addEventListener("pointerup", up);
  });
})();

// === PRO STUDIO MATRIX, 5-DOMAIN WEAR RACK & 4-CORNER MORPH PAD ===
function renderProMatrix() {
  const inst = state.inst;
  document.getElementById("proCount").textContent = inst.pro.length;
  const groups = ["All", ...Array.from(new Set(inst.pro.map(p => p.group)))];
  const tabs = document.getElementById("proGroupTabs");
  tabs.innerHTML = "";
  groups.forEach(g => {
    const b = document.createElement("button");
    b.className = "pane-tab" + (state.proGroup === g ? " active" : "");
    b.textContent = g;
    b.onclick = () => { state.proGroup = g; renderProMatrix(); };
    tabs.appendChild(b);
  });

  const list = document.getElementById("proParamList");
  list.innerHTML = "";
  const shown = state.proGroup === "All" ? inst.pro : inst.pro.filter(p => p.group === state.proGroup);
  shown.forEach(pr => {
    const val = state.params[pr.id] !== undefined ? state.params[pr.id] : (pr.bipolar ? 0.5 : 0.35);
    const row = document.createElement("div");
    row.className = "param-row";
    row.innerHTML = `
      <div class="param-top">
        <span class="param-name" title="${pr.name}">${pr.name}</span>
        <span class="param-badges">
          <span class="nrpn-badge">NRPN ${pr.nrpn}</span>
          ${pr.cc !== null ? `<span class="cc-badge">CC ${pr.cc}</span>` : ""}
        </span>
      </div>
      <div class="param-slider-wrap">
        <input class="param-slider" type="range" min="0" max="1" step="0.01" value="${val.toFixed(2)}" data-pro-id="${pr.id}" />
        <span class="param-num" data-pro-num="${pr.id}">${pr.bipolar ? ((val - 0.5) * 200).toFixed(0) + "%" : Math.round(val * 100) + "%"}</span>
      </div>`;
    const inp = row.querySelector("input");
    inp.oninput = e => setParam(pr.id, +e.target.value);
    list.appendChild(row);
  });
}

function updateProSliderVisual(id, val) {
  const inp = document.querySelector(`input[data-pro-id="${id}"]`);
  const num = document.querySelector(`[data-pro-num="${id}"]`);
  if (inp) inp.value = val.toFixed(2);
  if (num) num.textContent = `${Math.round(val * 100)}%`;
}

function renderWearRack() {
  const domains = [
    { key: "age", label: "Acoustic Age" },
    { key: "mech", label: "Mechanical Wear" },
    { key: "humidity", label: "Humidity / Wood" },
    { key: "fatigue", label: "String / Reed Fatigue" },
    { key: "thermal", label: "Thermal Drift" }
  ];
  const wrap = document.getElementById("wearRack");
  wrap.innerHTML = "";
  domains.forEach(d => {
    const row = document.createElement("div");
    row.className = "wear-row";
    row.innerHTML = `<label>${d.label}</label><input type="range" min="0" max="1" step="0.01" value="${state.wear[d.key]}" /><span>${Math.round(state.wear[d.key]*100)}%</span>`;
    const inp = row.querySelector("input"), sp = row.querySelector("span");
    inp.oninput = e => {
      state.wear[d.key] = +e.target.value;
      sp.textContent = `${Math.round(state.wear[d.key]*100)}%`;
      updateAudioGlobals();
    };
    wrap.appendChild(row);
  });
}

function drawMorphPad() {
  const c = document.getElementById("morphCanvas");
  if (!c) return;
  const { ctx, w, h } = sizeCanvas(c);
  const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
  const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";
  ctx.clearRect(0, 0, w, h);

  ctx.strokeStyle = "rgba(255,255,255,0.08)";
  ctx.beginPath(); ctx.moveTo(w / 2, 0); ctx.lineTo(w / 2, h); ctx.moveTo(0, h / 2); ctx.lineTo(w, h / 2); ctx.stroke();

  const px = 14 + state.morph.x * (w - 28), py = 14 + state.morph.y * (h - 28);
  ctx.strokeStyle = accent; ctx.globalAlpha = 0.25;
  [[0,0],[w,0],[0,h],[w,h]].forEach(([cx,cy]) => { ctx.beginPath(); ctx.moveTo(cx,cy); ctx.lineTo(px,py); ctx.stroke(); });
  ctx.globalAlpha = 1;

  ctx.beginPath(); ctx.arc(px, py, 10, 0, Math.PI * 2);
  ctx.fillStyle = accent; ctx.shadowColor = accent; ctx.shadowBlur = 14; ctx.fill();
  ctx.shadowBlur = 0;
  ctx.beginPath(); ctx.arc(px, py, 4, 0, Math.PI * 2); ctx.fillStyle = accent2; ctx.fill();
  document.getElementById("morphReadout").textContent = `X ${Math.round(state.morph.x*100)}% · Y ${Math.round(state.morph.y*100)}%`;
}

(function bindMorphPad() {
  const c = document.getElementById("morphCanvas");
  const move = e => {
    const r = c.getBoundingClientRect();
    state.morph.x = clamp((e.clientX - r.left) / r.width, 0, 1);
    state.morph.y = clamp((e.clientY - r.top) / r.height, 0, 1);
    // Blend 4 harmonic archetypes
    for (let i = 0; i < 16; i++) {
      const warm = Math.pow(0.62, i);
      const glass = i % 2 === 0 ? Math.pow(0.78, i) : 0.08;
      const sub = i === 0 ? 1 : Math.pow(0.45, i);
      const metal = Math.pow(0.86, i) * (i % 3 === 0 ? 1.1 : 0.7);
      const top = warm * (1 - state.morph.x) + glass * state.morph.x;
      const bot = sub * (1 - state.morph.x) + metal * state.morph.x;
      state.harmonics[i] = clamp(top * (1 - state.morph.y) + bot * state.morph.y, 0.01, 1);
    }
    drawMorphPad();
    drawEditorCanvas();
  };
  c.addEventListener("pointerdown", e => {
    e.preventDefault(); move(e);
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
})();

// === POLYSWAM CONCERT HALL STAGE + OVERLAP BARS + SYMP RACK ===
function drawHallStage() {
  const c = document.getElementById("hallCanvas");
  if (!c) return;
  const { ctx, w, h } = sizeCanvas(c);
  ctx.clearRect(0, 0, w, h);

  // Isometric Concert Hall Risers
  ctx.strokeStyle = "rgba(255,255,255,0.08)";
  ctx.lineWidth = 1.2;
  [0.24, 0.44, 0.64, 0.84].forEach(ry => {
    ctx.beginPath();
    ctx.ellipse(w * 0.5, h * 0.92, w * (0.2 + (1 - ry) * 0.36), h * (0.14 + (1 - ry) * 0.62), 0, Math.PI, 0);
    ctx.stroke();
  });

  // ORTF Stereo Mics & pickup cones
  const ox = state.ortf.x * w, oy = state.ortf.y * h;
  ctx.fillStyle = "rgba(56,189,248,0.09)";
  ctx.beginPath(); ctx.moveTo(ox, oy); ctx.arc(ox, oy, 110, -Math.PI * 0.82, -Math.PI * 0.18); ctx.closePath(); ctx.fill();
  ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(ox - 10, oy); ctx.lineTo(ox - 24, oy - 18); ctx.moveTo(ox + 10, oy); ctx.lineTo(ox + 24, oy - 18); ctx.stroke();
  ctx.fillStyle = "#e2e8f0"; ctx.font = "9px monospace"; ctx.textAlign = "center";
  ctx.fillText("ORTF STEREO PAIR", ox, oy + 16);

  // Draggable Section Seats
  state.hallSections.forEach(s => {
    const sx = s.x * w, sy = s.y * h;
    ctx.strokeStyle = s.color; ctx.globalAlpha = 0.25;
    ctx.beginPath(); ctx.moveTo(ox, oy); ctx.lineTo(sx, sy); ctx.stroke();
    ctx.globalAlpha = 1;

    ctx.beginPath(); ctx.arc(sx, sy, 22, 0, Math.PI * 2);
    ctx.fillStyle = s.color + "33"; ctx.fill();
    ctx.strokeStyle = s.color; ctx.lineWidth = 2.2; ctx.shadowColor = s.color; ctx.shadowBlur = 12; ctx.stroke();
    ctx.shadowBlur = 0;

    ctx.fillStyle = "#fff"; ctx.font = "bold 10px sans-serif"; ctx.textAlign = "center";
    ctx.fillText(s.name, sx, sy + 3);
  });
}

(function bindHallStage() {
  const c = document.getElementById("hallCanvas");
  let dragged = null;
  const move = e => {
    if (!dragged) return;
    const r = c.getBoundingClientRect();
    dragged.x = clamp((e.clientX - r.left) / r.width, 0.08, 0.92);
    dragged.y = clamp((e.clientY - r.top) / r.height, 0.12, 0.88);
    drawHallStage();
  };
  c.addEventListener("pointerdown", e => {
    const r = c.getBoundingClientRect();
    const mx = (e.clientX - r.left) / r.width, my = (e.clientY - r.top) / r.height;
    dragged = state.hallSections.find(s => Math.hypot(s.x - mx, s.y - my) < 0.08) ||
              (Math.hypot(state.ortf.x - mx, state.ortf.y - my) < 0.08 ? state.ortf : null);
    if (!dragged) return;
    e.preventDefault();
    const up = () => { dragged = null; window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
})();

function renderEnsemblePanels() {
  // 3-Semitone Range-Overlap Keyboard Bars
  const ob = document.getElementById("overlapBars");
  ob.innerHTML = `<div style="font-size:9px;color:var(--muted);text-transform:uppercase;letter-spacing:0.08em;display:flex;justify-content:space-between;">
    <span>Voice Allocation · 3-Semitone Crossfade Overlap Zones</span><span>C1 — C7</span></div>`;
  state.hallSections.forEach(s => {
    const loPct = ((s.range[0] - 24) / 84) * 100;
    const wPct = ((s.range[1] - s.range[0]) / 84) * 100;
    const xfadeW = (3 / 84) * 100;
    const lane = document.createElement("div");
    lane.className = "overlap-lane";
    lane.innerHTML = `<span style="color:${s.color};font-weight:700;">${s.name}</span>
      <div class="overlap-track">
        <div class="overlap-fill" style="left:${loPct}%;width:${wPct}%;background:${s.color};"></div>
        <div class="overlap-xfade" style="left:${loPct}%;width:${xfadeW}%;" title="3-semitone lower overlap"></div>
        <div class="overlap-xfade" style="left:${loPct + wPct - xfadeW}%;width:${xfadeW}%;" title="3-semitone upper overlap"></div>
      </div>`;
    ob.appendChild(lane);
  });

  // Human Touch Dials
  const hd = document.getElementById("humanDials");
  hd.innerHTML = "";
  [
    { k: "pitch", lbl: "Pitch Scatter", unit: "¢", scale: 24 },
    { k: "time", lbl: "Time Scatter", unit: "ms", scale: 45 },
    { k: "window", lbl: "Analysis Win", unit: "ms", scale: 120 }
  ].forEach(d => {
    const unit = document.createElement("div");
    unit.className = "knob-unit";
    unit.innerHTML = createKnobMarkup("h_" + d.k, d.lbl, state.human[d.k]);
    unit.querySelector(".knob-val").textContent = `${Math.round(state.human[d.k] * d.scale)}${d.unit}`;
    const svg = unit.querySelector(".knob-svg");
    svg.addEventListener("pointerdown", e => {
      e.preventDefault();
      const sy = e.clientY, sv = state.human[d.k];
      const mv = ev => { state.human[d.k] = clamp(sv + (sy - ev.clientY) / 120, 0, 1); renderEnsemblePanels(); };
      const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", mv);
      window.addEventListener("pointerup", up);
    });
    hd.appendChild(unit);
  });

  // 8 Conductor Actions
  const actions = ["Tutti Swell", "Divisi Split", "Sordino All", "Pizzicato Cue", "Marcato Accent", "Col Legno", "Tremolo Build", "Reset Stage"];
  const cg = document.getElementById("conductorGrid");
  cg.innerHTML = "";
  actions.forEach(act => {
    const b = document.createElement("button");
    b.className = "cond-btn";
    b.textContent = act;
    b.onclick = () => {
      cg.querySelectorAll(".cond-btn").forEach(x => x.classList.remove("active"));
      b.classList.add("active");
      document.getElementById("condStatus").textContent = `Cue: ${act}`;
      logMoan(`Conductor cue dispatched -> [${act}] across ${state.sympSlots.length} SYMP instances`, "ok");
      if (act === "Reset Stage") {
        state.hallSections[0].x = 0.25; state.hallSections[0].y = 0.58;
        state.hallSections[1].x = 0.43; state.hallSections[1].y = 0.45;
        state.hallSections[2].x = 0.70; state.hallSections[2].y = 0.58;
        state.hallSections[3].x = 0.52; state.hallSections[3].y = 0.24;
        drawHallStage();
      }
    };
    cg.appendChild(b);
  });

  renderSympRack();
}

function renderSympRack() {
  const wrap = document.getElementById("sympSlots");
  wrap.innerHTML = "";
  state.sympSlots.forEach((slot, idx) => {
    const inst = SCHEMA.find(x => x.id === slot.instId) || SCHEMA[0];
    const row = document.createElement("div");
    row.className = "symp-slot";
    row.innerHTML = `
      <span class="symp-ch">CH ${slot.ch}</span>
      <span style="font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;">${inst.name}</span>
      <span class="inst-row-fam" style="text-align:center;">${inst.family}</span>
      <input type="range" min="0" max="1" step="0.01" value="${slot.vol}" style="width:60px;accent-color:var(--accent);" />
      <div style="display:flex;gap:3px;">
        <button class="symp-btn-sm ${slot.solo ? "on-s" : ""}">S</button>
        <button class="symp-btn-sm ${slot.mute ? "on-m" : ""}">M</button>
      </div>
      <button class="symp-btn-sm" title="Remove">×</button>`;
    const btns = row.querySelectorAll("button");
    btns[0].onclick = () => { slot.solo = !slot.solo; renderSympRack(); };
    btns[1].onclick = () => { slot.mute = !slot.mute; renderSympRack(); };
    btns[2].onclick = () => { state.sympSlots.splice(idx, 1); renderSympRack(); };
    row.querySelector("input").oninput = e => { slot.vol = +e.target.value; };
    wrap.appendChild(row);
  });
}

function logMoan(msg, cls = "") {
  const el = document.getElementById("moanLog");
  if (!el) return;
  const ts = new Date().toTimeString().slice(0, 8);
  el.innerHTML = `<div class="${cls}">[${ts}] ${msg}</div>` + el.innerHTML;
}

// === 88-KEY PLAYABLE KEYBOARD ===
const BLACK_SET = new Set([1, 3, 6, 8, 10]);
function renderKeyboard() {
  const wrap = document.getElementById("pianoKeys");
  wrap.innerHTML = "";
  const [lo, hi] = state.inst.range;
  const whites = [];
  for (let m = 21; m <= 108; m++) if (!BLACK_SET.has(m % 12)) whites.push(m);

  let whiteIdx = 0;
  for (let m = 21; m <= 108; m++) {
    const inR = m >= lo && m <= hi;
    if (!BLACK_SET.has(m % 12)) {
      const k = document.createElement("div");
      k.className = `key-w ${inR ? "in-range" : "out"}`;
      k.dataset.midi = m;
      if (m % 12 === 0) k.innerHTML = `<span class="key-w-lbl">C${Math.floor(m/12)-1}</span>`;
      k.addEventListener("pointerdown", e => { e.preventDefault(); noteOn(m); });
      k.addEventListener("pointerup", () => noteOff(m));
      k.addEventListener("pointerleave", () => { if (state.activeNotes.has(m)) noteOff(m); });
      wrap.appendChild(k);
      whiteIdx++;
    } else {
      const k = document.createElement("div");
      k.className = `key-b ${inR ? "in-range" : "out"}`;
      k.dataset.midi = m;
      k.style.left = `${(whiteIdx / whites.length) * 100}%`;
      k.addEventListener("pointerdown", e => { e.preventDefault(); e.stopPropagation(); noteOn(m); });
      k.addEventListener("pointerup", () => noteOff(m));
      k.addEventListener("pointerleave", () => { if (state.activeNotes.has(m)) noteOff(m); });
      wrap.appendChild(k);
    }
  }
}

function highlightKey(midi, on) {
  const el = document.querySelector(`[data-midi="${midi}"]`);
  if (el) el.classList.toggle("active", on);
}

// === COMPUTER KEYBOARD PLAYABILITY (A W S E D F T G Y H U J K) ===
const KEY_MAP = { a:0, w:1, s:2, e:3, d:4, f:5, t:6, g:7, y:8, h:9, u:10, j:11, k:12 };
const heldKeys = new Set();
window.addEventListener("keydown", e => {
  if (e.key === "Shift") {
    shiftSustainDown = true;
    if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc: 64, value: 127 });
    const b = document.getElementById("shiftSustainBadge");
    if (b) { b.style.borderColor = "var(--accent)"; b.style.color = "var(--accent)"; b.textContent = "SHIFT: SUSTAIN ON"; }
    return;
  }
  if (e.target.tagName === "INPUT" || e.repeat) return;
  const k = e.key.toLowerCase();
  if (k === "z") { state.octave = clamp(state.octave - 1, 1, 7); document.getElementById("octReadout").textContent = "C" + state.octave; return; }
  if (k === "x") { state.octave = clamp(state.octave + 1, 1, 7); document.getElementById("octReadout").textContent = "C" + state.octave; return; }
  if (KEY_MAP[k] !== undefined && !heldKeys.has(k)) {
    heldKeys.add(k);
    noteOn((state.octave + 1) * 12 + KEY_MAP[k]);
  }
});
window.addEventListener("keyup", e => {
  if (e.key === "Shift") {
    shiftSustainDown = false;
    if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc: 64, value: 0 });
    const b = document.getElementById("shiftSustainBadge");
    if (b) { b.style.borderColor = ""; b.style.color = ""; b.textContent = "SHIFT: Sustain"; }
    [...sustainedRustNotes].forEach(m => { if (!state.activeNotes.has(m)) releaseRustVoice(m); });
    sustainedRustNotes.clear();
    return;
  }
  const k = e.key.toLowerCase();
  if (KEY_MAP[k] !== undefined) {
    heldKeys.delete(k);
    noteOff((state.octave + 1) * 12 + KEY_MAP[k]);
  }
});
const relSlider = document.getElementById("releaseSlider");
if (relSlider) {
  relSlider.oninput = e => {
    releaseSec = parseFloat(e.target.value) || 0.55;
    state.env.r = clamp(releaseSec / 2.5, 0.02, 1.0);
    document.getElementById("releaseVal").textContent = releaseSec.toFixed(2) + "s";
  };
}

// === UI EVENT WIRING ===
document.getElementById("browserToggle").onclick = () => {
  document.getElementById("browserPanel").classList.toggle("collapsed");
  setTimeout(() => { drawEditorCanvas(); drawMicPad(); drawMorphPad(); drawHallStage(); }, 60);
};
document.getElementById("instSearch").oninput = e => { state.search = e.target.value; renderBrowserList(); };
document.getElementById("octDown").onclick = () => { state.octave = clamp(state.octave - 1, 1, 7); document.getElementById("octReadout").textContent = "C" + state.octave; };
document.getElementById("octUp").onclick = () => { state.octave = clamp(state.octave + 1, 1, 7); document.getElementById("octReadout").textContent = "C" + state.octave; };
document.getElementById("panicBtn").onclick = panicAll;
document.getElementById("auditionChordBtn").onclick = () => {
  const base = clamp(60, state.inst.range[0], state.inst.range[1] - 7);
  [base, base + 4, base + 7].forEach((n, i) => {
    setTimeout(() => noteOn(n, 0.78), i * 110);
    setTimeout(() => noteOff(n), 780 + i * 110);
  });
};

// Mode switcher
document.querySelectorAll(".mode-btn").forEach(btn => {
  btn.onclick = () => {
    state.mode = btn.dataset.mode;
    document.body.setAttribute("data-mode", state.mode);
    document.querySelectorAll(".mode-btn").forEach(b => b.classList.toggle("active", b === btn));
    setTimeout(() => { drawEditorCanvas(); drawMicPad(); drawMorphPad(); drawHallStage(); }, 30);
  };
});

// Physics Lab tab switcher
document.querySelectorAll(".pane-tab[data-lab]").forEach(btn => {
  btn.onclick = () => {
    state.labTab = btn.dataset.lab;
    document.querySelectorAll(".pane-tab[data-lab]").forEach(b => b.classList.toggle("active", b === btn));
    const hints = { harmonics: "Drag H1–H16 partial bars", eq: "Drag 7-band EQ nodes (±12dB)", env: "Drag Attack / Decay-Sustain / Release handles" };
    document.getElementById("editorHint").textContent = hints[state.labTab];
    document.getElementById("labPresets").style.display = state.labTab === "harmonics" ? "flex" : "none";
    drawEditorCanvas();
  };
});

// Harmonic Presets
document.querySelectorAll("[data-hpreset]").forEach(btn => {
  btn.onclick = () => {
    const pr = btn.dataset.hpreset;
    if (pr === "natural") state.harmonics = [...(FAMILY_META[state.inst.family] || FAMILY_META.strings).harmonics];
    else if (pr === "odd") state.harmonics = Array.from({length:16}, (_,i) => i % 2 === 0 ? Math.pow(0.75, i/2) : 0.03);
    else if (pr === "bright") state.harmonics = Array.from({length:16}, (_,i) => Math.pow(0.88, i));
    else if (pr === "bell") state.harmonics = [1, 0.12, 0.65, 0.08, 0.48, 0.34, 0.06, 0.28, 0.04, 0.22, 0.16, 0.03, 0.12, 0.02, 0.09, 0.05];
    drawEditorCanvas();
  };
});

// Wear Presets
document.querySelectorAll("[data-wear]").forEach(btn => {
  btn.onclick = () => {
    const w = btn.dataset.wear;
    if (w === "mint") state.wear = { age: 0.05, mech: 0.05, humidity: 0.45, fatigue: 0.04, thermal: 0.05 };
    else if (w === "vintage") state.wear = { age: 0.58, mech: 0.42, humidity: 0.55, fatigue: 0.35, thermal: 0.44 };
    else state.wear = { age: 0.88, mech: 0.78, humidity: 0.72, fatigue: 0.80, thermal: 0.68 };
    renderWearRack();
    updateAudioGlobals();
  };
});

// PolySWAM / SYMP buttons
document.getElementById("polyLockBtn").onclick = e => {
  state.polyLock = !state.polyLock;
  e.target.classList.toggle("active", state.polyLock);
  e.target.textContent = `Polyphony Lock: ${state.polyLock ? "ON" : "OFF"}`;
  logMoan(`Polyphony Lock set to ${state.polyLock ? "ON (shared voice pool)" : "OFF (independent)"}`, "ok");
};
document.getElementById("addSympSlotBtn").onclick = () => {
  const nextCh = Math.min(16, state.sympSlots.length + 1);
  state.sympSlots.push({ ch: nextCh, instId: state.inst.id, solo: false, mute: false, vol: 0.78 });
  renderSympRack();
  logMoan(`Mounted ${state.inst.name} on SYMP Rack CH ${nextCh}`, "ok");
};
document.getElementById("resolveMoanBtn").onclick = () => {
  logMoan(`Moan Default Resolver: Verified ${state.sympSlots.length} instances · 0 CC conflicts · CC11->Expr bound`, "ok");
};

window.addEventListener("resize", () => { drawEditorCanvas(); drawMicPad(); drawMorphPad(); drawHallStage(); });

// === BOOT ===
renderFamilyFilters();
renderWearRack();
renderEnsemblePanels();
selectInstrument(SCHEMA[0]);
drawMorphPad();
drawHallStage();
logMoan("SYMP Multi-Instance Rack online · 4 concert sections mounted", "ok");
logMoan("Moan Default Resolver: Auto-mapped CC11 Expression, CC1 Vibrato, CC64 Sustain", "warn");
requestAnimationFrame(drawWaveLoop);
</script>
</body>
</html>
"""

final_html = HTML.replace("__SCHEMA_JSON__", schema_json)
with open(OUT_PATH, "w", encoding="utf-8") as f:
    f.write(final_html)

print(f"Built {OUT_PATH} ({len(final_html):,} bytes, {len(schema_data)} instruments)")
