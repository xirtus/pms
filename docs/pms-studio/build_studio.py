#!/usr/bin/env python3
"""Build self-contained flagship diegetic VST3 web-app UI for PMS — Physical Modeling Synth.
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
<title>PMS — Physical Modeling Synth · Flagship Diegetic VST3 Studio</title>
<style>
  :root {
    --bg: #07090e;
    --chassis-top: #1d2534;
    --chassis-mid: #161d29;
    --chassis-bot: #0f141e;
    --panel: #131925;
    --panel2: #1a2232;
    --panel-dark: #0a0e16;
    --border: #2a364d;
    --border-hi: #3f5275;
    --text: #eef3fb;
    --muted: #8b9bb6;
    --accent: #f59e0b;
    --accent2: #fbbf24;
    --accent-rgb: 245, 158, 11;
    --accent2-rgb: 251, 191, 36;
    --cheek-1: #3b2213;
    --cheek-2: #623b21;
    --cheek-grain: rgba(0, 0, 0, 0.28);
    --led-green: #10b981;
    --led-red: #ef4444;
    --font-mono: ui-monospace, "SF Mono", "JetBrains Mono", Menlo, Consolas, monospace;
    --font-sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
  }

  /* === 8 ADAPTIVE PER-FAMILY CHASSIS THEMES === */
  body[data-family="strings"] {
    --chassis-top: #1d2637; --chassis-mid: #161e2d; --chassis-bot: #0f1521;
    --panel: #141c2b; --panel2: #1c263a; --border: #2c3b55; --border-hi: #455c82;
    --accent: #f59e0b; --accent2: #fbbf24; --accent-rgb: 245,158,11; --accent2-rgb: 251,191,36;
    --cheek-1: #3d2213; --cheek-2: #663c22;
  }
  body[data-family="brass"] {
    --chassis-top: #26222c; --chassis-mid: #1d1923; --chassis-bot: #131117;
    --panel: #1a1721; --panel2: #241f2e; --border: #3a3247; --border-hi: #584b6e;
    --accent: #a855f7; --accent2: #38bdf8; --accent-rgb: 168,85,247; --accent2-rgb: 56,189,248;
    --cheek-1: #2a231e; --cheek-2: #483b30;
  }
  body[data-family="flutes"] {
    --chassis-top: #1c2a34; --chassis-mid: #15212a; --chassis-bot: #0e161d;
    --panel: #131f28; --panel2: #1c2c38; --border: #2a4354; --border-hi: #3f667d;
    --accent: #22d3ee; --accent2: #67e8f9; --accent-rgb: 34,211,238; --accent2-rgb: 103,232,249;
    --cheek-1: #212e36; --cheek-2: #394d5b;
  }
  body[data-family="reeds"] {
    --chassis-top: #28211c; --chassis-mid: #1e1915; --chassis-bot: #14110f;
    --panel: #1c1714; --panel2: #28211b; --border: #42352c; --border-hi: #614e41;
    --accent: #f59e0b; --accent2: #10b981; --accent-rgb: 245,158,11; --accent2-rgb: 16,185,129;
    --cheek-1: #362114; --cheek-2: #573722;
  }
  body[data-family="pianos"] {
    --chassis-top: #1c1b22; --chassis-mid: #141319; --chassis-bot: #0c0c10;
    --panel: #131319; --panel2: #1d1c24; --border: #2f2e3a; --border-hi: #4b485c;
    --accent: #fbbf24; --accent2: #f59e0b; --accent-rgb: 251,191,36; --accent2-rgb: 245,158,11;
    --cheek-1: #3c1816; --cheek-2: #632824;
  }
  body[data-family="drums"] {
    --chassis-top: #20242b; --chassis-mid: #171b21; --chassis-bot: #101217;
    --panel: #16191f; --panel2: #21262f; --border: #343b47; --border-hi: #4f596b;
    --accent: #f97316; --accent2: #fb923c; --accent-rgb: 249,115,22; --accent2-rgb: 251,146,60;
    --cheek-1: #1b1f25; --cheek-2: #2e343e;
  }
  body[data-family="basses"] {
    --chassis-top: #271e1f; --chassis-mid: #1d1617; --chassis-bot: #130e0f;
    --panel: #1b1516; --panel2: #271e20; --border: #403033; --border-hi: #60484d;
    --accent: #fb923c; --accent2: #38bdf8; --accent-rgb: 251,146,60; --accent2-rgb: 56,189,248;
    --cheek-1: #471e16; --cheek-2: #733224;
  }
  body[data-family="plucked"] {
    --chassis-top: #162129; --chassis-mid: #101920; --chassis-bot: #0b1116;
    --panel: #111a21; --panel2: #192630; --border: #283c4a; --border-hi: #3c5a6e;
    --accent: #38bdf8; --accent2: #10b981; --accent-rgb: 56,189,248; --accent2-rgb: 16,185,129;
    --cheek-1: #2d2117; --cheek-2: #4e3927;
  }

  * { box-sizing: border-box; user-select: none; -webkit-user-select: none; }
  input, select { user-select: text; -webkit-user-select: text; }

  body {
    margin: 0;
    background:
      radial-gradient(ellipse 75% 45% at 50% 0%, rgba(var(--accent-rgb), 0.14) 0%, transparent 65%),
      linear-gradient(180deg, #090c12 0%, #05070b 100%);
    color: var(--text);
    font-family: var(--font-sans);
    min-height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    padding: 14px 16px 20px;
    transition: background 0.35s ease;
    overflow-x: hidden;
  }

  /* === MAIN VST3 HARDWARE CHASSIS WITH WALNUT/CARBON SIDE CHEEKS === */
  .vst-chassis {
    width: 100%;
    max-width: 1600px;
    display: flex;
    border-radius: 16px;
    overflow: hidden;
    border: 1px solid var(--border-hi);
    box-shadow:
      0 30px 80px rgba(0,0,0,0.78),
      0 0 0 1px rgba(255,255,255,0.05) inset,
      0 0 48px rgba(var(--accent-rgb), 0.08);
    background: linear-gradient(180deg, var(--chassis-top) 0%, var(--chassis-mid) 50%, var(--chassis-bot) 100%);
    transition: background 0.35s ease, border-color 0.35s ease;
  }

  .rack-cheek {
    width: 24px;
    flex-shrink: 0;
    background:
      repeating-linear-gradient(90deg, transparent 0px, transparent 2px, var(--cheek-grain) 2px, var(--cheek-grain) 3.5px),
      linear-gradient(180deg, var(--cheek-2) 0%, var(--cheek-1) 48%, var(--cheek-2) 100%);
    border-right: 1px solid rgba(0,0,0,0.68);
    box-shadow: inset 1px 0 0 rgba(255,255,255,0.14), inset -3px 0 8px rgba(0,0,0,0.52);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    align-items: center;
    padding: 22px 0;
    transition: background 0.35s ease;
  }
  .rack-cheek.right {
    border-right: none;
    border-left: 1px solid rgba(0,0,0,0.68);
    box-shadow: inset -1px 0 0 rgba(255,255,255,0.14), inset 3px 0 8px rgba(0,0,0,0.52);
  }
  .screw {
    width: 11px; height: 11px; border-radius: 50%;
    background: radial-gradient(circle at 35% 32%, #94a3b8, #2d3440 68%, #0f1218);
    border: 1px solid rgba(0,0,0,0.75);
    box-shadow: 0 1px 2px rgba(0,0,0,0.75);
    position: relative;
  }
  .screw::after {
    content: ""; position: absolute; left: 2px; right: 2px; top: 4px; height: 1.4px;
    background: rgba(0,0,0,0.75); transform: rotate(-28deg);
  }

  .vst-inner {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
    background-image:
      repeating-linear-gradient(0deg, rgba(255,255,255,0.012) 0px, rgba(255,255,255,0.012) 1px, transparent 1px, transparent 3px);
  }

  /* === TOP VST3 HEADER BAR === */
  .topbar {
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 10px 18px;
    background: linear-gradient(180deg, rgba(255,255,255,0.045), rgba(0,0,0,0.22));
    border-bottom: 1px solid var(--border);
    gap: 12px;
    flex-wrap: wrap;
  }

  .brand {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 5px 11px;
    border-radius: 9px;
    background: rgba(7, 10, 16, 0.55);
    border: 1px solid rgba(255,255,255,0.08);
    box-shadow: inset 0 1px 2px rgba(0,0,0,0.6);
  }
  .brand-icon {
    width: 24px; height: 24px;
    display: grid; place-items: center;
    color: var(--accent);
    filter: drop-shadow(0 0 8px rgba(var(--accent-rgb), 0.7));
  }
  .brand-text {
    display: flex; align-items: baseline; gap: 7px;
  }
  .brand-pms {
    font-size: 14px; font-weight: 900; letter-spacing: 0.08em; color: var(--accent);
    text-shadow: 0 0 12px rgba(var(--accent-rgb), 0.45);
  }
  .brand-sub {
    font-size: 11px; font-weight: 600; color: #cbd5e1; letter-spacing: 0.1em;
  }

  /* Center Preset Selector Pill (< Solo Cello · Roma Physical >) */
  .preset-bar {
    display: flex;
    align-items: center;
    background: linear-gradient(180deg, #0b0f17, #111824);
    border: 1px solid var(--border-hi);
    border-radius: 9px;
    overflow: hidden;
    box-shadow: inset 0 2px 6px rgba(0,0,0,0.65), 0 1px 0 rgba(255,255,255,0.05);
  }
  .preset-arrow {
    background: transparent;
    border: none;
    color: var(--muted);
    padding: 7px 11px;
    cursor: pointer;
    font-size: 13px;
    font-weight: 700;
    transition: all 0.15s;
  }
  .preset-arrow:hover {
    color: var(--accent);
    background: rgba(var(--accent-rgb), 0.12);
  }
  .preset-center {
    background: transparent;
    border: none;
    border-left: 1px solid rgba(255,255,255,0.06);
    border-right: 1px solid rgba(255,255,255,0.06);
    color: var(--text);
    padding: 6px 16px;
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 8px;
    min-width: 248px;
    justify-content: center;
    transition: all 0.15s;
  }
  .preset-center:hover {
    background: rgba(var(--accent-rgb), 0.1);
  }
  .preset-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: var(--accent);
    box-shadow: 0 0 8px var(--accent);
    flex-shrink: 0;
  }
  .preset-name {
    font-size: 13px; font-weight: 700; letter-spacing: 0.02em; color: #f8fafc;
  }
  .preset-sep { color: var(--muted); font-size: 11px; }
  .preset-sub {
    font-size: 11px; color: var(--accent2); font-weight: 500; opacity: 0.9;
  }

  /* Mode Switcher Pills */
  .mode-tabs {
    display: flex;
    background: rgba(7, 10, 16, 0.78);
    border: 1px solid var(--border);
    border-radius: 9px;
    padding: 3px;
    gap: 3px;
    box-shadow: inset 0 2px 6px rgba(0,0,0,0.6);
  }
  .mode-btn {
    border: none;
    background: transparent;
    color: var(--muted);
    padding: 5px 14px;
    border-radius: 6px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    transition: all 0.18s;
    letter-spacing: 0.02em;
  }
  .mode-btn:hover { color: var(--text); }
  .mode-btn.active {
    background: linear-gradient(180deg, rgba(var(--accent-rgb), 0.34), rgba(var(--accent-rgb), 0.18));
    color: #fff;
    box-shadow: inset 0 0 0 1px rgba(var(--accent-rgb), 0.65), 0 0 14px rgba(var(--accent-rgb), 0.25);
  }

  .top-actions {
    display: flex;
    align-items: center;
    gap: 7px;
    flex-wrap: wrap;
  }
  .chip {
    font-size: 11px;
    padding: 5px 9px;
    border-radius: 7px;
    background: rgba(9, 13, 21, 0.75);
    border: 1px solid var(--border);
    color: var(--muted);
    display: inline-flex;
    align-items: center;
    gap: 5px;
    font-family: var(--font-mono);
    line-height: 1;
  }
  .chip.live {
    border-color: rgba(16,185,129,0.48);
    color: #6ee7b7;
    background: rgba(6, 30, 24, 0.55);
  }
  .chip-btn {
    cursor: pointer;
    color: #e2e8f0;
    font-family: var(--font-sans);
    font-weight: 600;
    transition: all 0.15s;
  }
  .chip-btn:hover {
    border-color: var(--accent);
    color: #fff;
    background: rgba(var(--accent-rgb), 0.16);
  }
  .chip-btn.panic:hover {
    border-color: #ef4444;
    background: rgba(239, 68, 68, 0.22);
    color: #fecaca;
  }
  .chip-btn.sidebar-btn {
    border-color: rgba(var(--accent-rgb), 0.45);
    background: rgba(var(--accent-rgb), 0.12);
    color: #f8fafc;
  }
  .chip-btn.sidebar-btn.active {
    background: rgba(var(--accent-rgb), 0.26);
    border-color: var(--accent);
    box-shadow: 0 0 12px rgba(var(--accent-rgb), 0.3);
  }
  .chip-btn.midi-btn {
    border-color: rgba(56, 189, 248, 0.35);
    color: #bae6fd;
  }
  .chip-btn.midi-btn .midi-led {
    width: 7px; height: 7px; border-radius: 50%;
    background: #475569; display: inline-block;
    transition: all 0.12s;
  }
  .chip-btn.midi-btn.connected .midi-led {
    background: #10b981; box-shadow: 0 0 8px #10b981;
  }
  .chip-btn.midi-btn.activity .midi-led {
    background: #38bdf8; box-shadow: 0 0 12px #38bdf8;
    transform: scale(1.25);
  }
  .chip-btn.midi-btn.learning {
    border-color: #f59e0b;
    background: rgba(245, 158, 11, 0.24);
    color: #fef3c7;
    animation: midiPulse 1.1s infinite ease-in-out;
  }
  @keyframes midiPulse {
    0%, 100% { box-shadow: 0 0 0 0 rgba(245, 158, 11, 0.45); }
    50% { box-shadow: 0 0 16px 2px rgba(245, 158, 11, 0.65); }
  }
  .rel-knob-chip {
    display: inline-flex; align-items: center; gap: 5px;
    padding: 3px 9px 3px 7px;
    border-radius: 7px;
    background: rgba(9, 13, 21, 0.8);
    border: 1px solid var(--border);
    font-size: 10.5px; font-family: var(--font-mono); color: var(--muted);
  }
  .rel-knob-svg {
    width: 24px; height: 24px; cursor: ns-resize; overflow: visible;
    filter: drop-shadow(0 2px 4px rgba(0,0,0,0.6));
  }

  /* === WORKSPACE SHELL: COLLAPSIBLE 61-INSTRUMENT SIDEBAR + STAGE === */
  .vst-workspace-shell {
    display: flex;
    align-items: stretch;
    min-width: 0;
    flex: 1;
  }
  .inst-sidebar {
    width: 236px;
    flex-shrink: 0;
    background: linear-gradient(180deg, rgba(11,15,24,0.96), rgba(7,10,16,0.98));
    border-right: 1px solid var(--border);
    display: flex;
    flex-direction: column;
    overflow: hidden;
    transition: width 0.24s cubic-bezier(0.22, 1, 0.36, 1), opacity 0.2s ease;
    max-height: 760px;
  }
  .vst-workspace-shell.sidebar-collapsed .inst-sidebar {
    width: 0;
    border-right-color: transparent;
    opacity: 0;
    pointer-events: none;
  }
  @media (max-width: 1120px) {
    .inst-sidebar { width: 208px; }
  }
  .sidebar-head {
    padding: 10px 10px 8px;
    border-bottom: 1px solid rgba(255,255,255,0.06);
    display: flex;
    flex-direction: column;
    gap: 7px;
    background: rgba(6,9,15,0.6);
  }
  .sidebar-search {
    width: 100%;
    background: rgba(5,7,12,0.9);
    border: 1px solid var(--border);
    color: var(--text);
    padding: 6px 9px;
    border-radius: 7px;
    font-size: 11.5px;
    outline: none;
  }
  .sidebar-search:focus { border-color: var(--accent); box-shadow: 0 0 10px rgba(var(--accent-rgb), 0.22); }
  .sidebar-fams {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
  }
  .sfam-pill {
    font-size: 9.5px;
    font-weight: 700;
    padding: 3px 7px;
    border-radius: 5px;
    background: rgba(255,255,255,0.03);
    border: 1px solid var(--border);
    color: var(--muted);
    cursor: pointer;
    text-transform: capitalize;
    transition: all 0.14s;
    display: inline-flex;
    align-items: center;
    gap: 4px;
  }
  .sfam-pill:hover { color: #fff; border-color: var(--border-hi); }
  .sfam-pill.active {
    background: rgba(var(--accent-rgb), 0.22);
    border-color: var(--accent);
    color: #fff;
  }
  .sfam-dot {
    width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0;
  }
  .sidebar-list {
    flex: 1;
    overflow-y: auto;
    padding: 6px 7px 10px;
    display: flex;
    flex-direction: column;
    gap: 3px;
  }
  .sidebar-list::-webkit-scrollbar { width: 5px; }
  .sidebar-list::-webkit-scrollbar-thumb { background: var(--border-hi); border-radius: 4px; }
  .sidebar-fam-hdr {
    font-size: 9px;
    font-weight: 800;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
    padding: 7px 6px 3px;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .sinst-row {
    display: flex;
    align-items: center;
    gap: 8px;
    padding: 6px 8px;
    border-radius: 7px;
    border: 1px solid transparent;
    background: transparent;
    color: #cbd5e1;
    cursor: pointer;
    text-align: left;
    transition: all 0.13s;
    width: 100%;
  }
  .sinst-row:hover {
    background: rgba(255,255,255,0.055);
    border-color: rgba(255,255,255,0.08);
    color: #fff;
  }
  .sinst-row.active {
    background: linear-gradient(90deg, rgba(var(--accent-rgb), 0.24), rgba(var(--accent-rgb), 0.08));
    border-color: rgba(var(--accent-rgb), 0.65);
    color: #fff;
    box-shadow: inset 2.5px 0 0 var(--accent), 0 2px 10px rgba(0,0,0,0.35);
  }
  .sinst-ico {
    width: 22px; height: 22px;
    flex-shrink: 0;
    display: grid; place-items: center;
    border-radius: 5px;
    background: rgba(255,255,255,0.04);
    border: 1px solid rgba(255,255,255,0.06);
  }
  .sinst-row.active .sinst-ico {
    background: rgba(var(--accent-rgb), 0.18);
    border-color: rgba(var(--accent-rgb), 0.5);
  }
  .sinst-info {
    min-width: 0; flex: 1; display: flex; flex-direction: column; gap: 1px;
  }
  .sinst-name {
    font-size: 11.5px; font-weight: 700;
    white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
  }
  .sinst-range {
    font-size: 8.5px; font-family: var(--font-mono); color: var(--muted);
  }
  .sinst-row.active .sinst-range { color: var(--accent2); }

  .vst-stage-shell {
    flex: 1;
    min-width: 0;
    display: flex;
    flex-direction: column;
  }

  /* === MAIN STUDIO BODY (CENTER WORKSPACE + RIGHT ROOM/VU RACK) === */
  .vst-main-grid {
    display: grid;
    grid-template-columns: 1fr 194px;
    gap: 14px;
    padding: 14px 16px 12px;
    align-items: stretch;
  }
  @media (max-width: 1160px) {
    .vst-main-grid { grid-template-columns: 1fr 176px; gap: 10px; }
  }
  @media (max-width: 960px) {
    .vst-main-grid { grid-template-columns: 1fr; }
  }

  /* === MIDI LEARN HIGHLIGHTING === */
  body.midi-learn-active [data-midi-learn] {
    outline: 1.5px dashed rgba(245, 158, 11, 0.65);
    outline-offset: 2px;
    border-radius: 8px;
    cursor: crosshair !important;
  }
  body.midi-learn-active [data-midi-learn].midi-armed {
    outline: 2px solid #fbbf24;
    background: rgba(245, 158, 11, 0.18) !important;
    box-shadow: 0 0 18px rgba(245, 158, 11, 0.45);
  }

  /* === ADDITIVE PRO STUDIO DECK (AUDIO-DAMAGE CONTINUA INSPIRED) === */
  .pro-studio-deck {
    display: none;
    flex-direction: column;
    gap: 12px;
    padding: 0 16px 14px;
    animation: proDeckReveal 0.24s ease-out;
  }
  body[data-mode="pro"] .pro-studio-deck {
    display: flex;
  }
  @keyframes proDeckReveal {
    from { opacity: 0; transform: translateY(-6px); }
    to { opacity: 1; transform: translateY(0); }
  }
  .pro-deck-shell {
    background: linear-gradient(180deg, #121722 0%, #0b0f17 100%);
    border: 1px solid var(--border-hi);
    border-radius: 13px;
    padding: 12px 14px 14px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.06), 0 14px 30px rgba(0,0,0,0.45);
    display: flex;
    flex-direction: column;
    gap: 12px;
  }
  .pro-deck-header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    padding-bottom: 9px;
    border-bottom: 1px solid rgba(255,255,255,0.07);
  }
  .pro-deck-title {
    display: flex; align-items: center; gap: 9px;
    font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.1em; color: #f8fafc;
  }
  .pro-deck-tabs {
    display: flex; gap: 4px; flex-wrap: wrap;
    background: rgba(5,8,13,0.8);
    padding: 3px; border-radius: 8px;
    border: 1px solid var(--border);
  }
  .pro-deck-tab {
    background: transparent; border: none; color: var(--muted);
    font-size: 11px; font-weight: 700; padding: 5px 12px; border-radius: 6px;
    cursor: pointer; transition: all 0.15s; letter-spacing: 0.02em;
  }
  .pro-deck-tab:hover { color: #fff; }
  .pro-deck-tab.active {
    background: rgba(var(--accent-rgb), 0.28);
    color: #fff;
    box-shadow: inset 0 0 0 1px rgba(var(--accent-rgb), 0.6);
  }
  .pro-subview { display: none; flex-direction: column; gap: 10px; }
  .pro-subview.active { display: flex; }

  /* Continua-Style Dark Matte Arc Knob Grid */
  .continua-knob-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(112px, 1fr));
    gap: 10px;
    max-height: 290px;
    overflow-y: auto;
    padding: 2px 4px 4px 2px;
  }
  .continua-knob-grid::-webkit-scrollbar { width: 5px; }
  .continua-knob-grid::-webkit-scrollbar-thumb { background: var(--border-hi); border-radius: 4px; }
  .c-knob-card {
    background: linear-gradient(180deg, rgba(20,26,38,0.85), rgba(11,15,23,0.92));
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 8px 6px 7px;
    display: flex;
    flex-direction: column;
    align-items: center;
    gap: 3px;
    transition: border-color 0.14s, background 0.14s;
  }
  .c-knob-card:hover {
    border-color: rgba(var(--accent-rgb), 0.55);
    background: linear-gradient(180deg, rgba(26,34,50,0.92), rgba(13,18,28,0.96));
  }
  .c-knob-svg {
    width: 50px; height: 50px; cursor: ns-resize; overflow: visible;
    filter: drop-shadow(0 3px 6px rgba(0,0,0,0.65));
  }
  .c-knob-name {
    font-size: 9.8px; font-weight: 700; color: #e2e8f0; text-align: center;
    max-width: 100px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .c-knob-val {
    font-size: 9.5px; font-family: var(--font-mono); color: var(--accent2);
  }
  .c-knob-badges {
    display: flex; gap: 3px; justify-content: center; flex-wrap: wrap; margin-top: 1px;
  }

  /* Interactive Multi-Node ADSR / Filter / LFO Curve Editor */
  .curves-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
  }
  @media (max-width: 960px) { .curves-grid { grid-template-columns: 1fr; } }
  .curve-box {
    background: #070a11;
    border: 1px solid var(--border-hi);
    border-radius: 10px;
    padding: 8px 10px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .curve-head {
    display: flex; justify-content: space-between; align-items: center;
    font-size: 10px; font-weight: 700; letter-spacing: 0.06em; text-transform: uppercase; color: #cbd5e1;
  }
  .curve-head span:last-child {
    font-family: var(--font-mono); font-size: 9px; color: var(--accent2);
  }
  .curve-canvas {
    width: 100%; height: 128px; display: block; cursor: crosshair;
    border-radius: 6px;
    background: radial-gradient(ellipse at 50% 0%, rgba(var(--accent-rgb), 0.1), #05070c 72%);
  }

  /* === CENTER COLUMN: FLUID HERO WORKSPACE === */
  .center-col {
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 12px;
  }

  /* Top Physics Viewport (~155px tall, full-width dark glass) */
  .physics-viewport {
    position: relative;
    height: 158px;
    border-radius: 12px;
    overflow: hidden;
    background:
      radial-gradient(ellipse 70% 60% at 50% 10%, rgba(var(--accent-rgb), 0.12) 0%, transparent 70%),
      linear-gradient(180deg, #070b12 0%, #0b111c 55%, #070a10 100%);
    border: 1px solid var(--border-hi);
    box-shadow:
      inset 0 2px 18px rgba(0,0,0,0.88),
      inset 0 1px 0 rgba(255,255,255,0.08);
  }
  .physics-viewport::after {
    content: "";
    position: absolute;
    inset: 0;
    background: linear-gradient(168deg, rgba(255,255,255,0.045) 0%, rgba(255,255,255,0.01) 36%, transparent 37%);
    pointer-events: none;
  }
  .physics-viewport canvas {
    width: 100%; height: 100%; display: block; cursor: crosshair;
  }
  .vp-hud-top {
    position: absolute;
    top: 7px; left: 10px; right: 10px;
    display: flex; justify-content: space-between; align-items: center;
    pointer-events: none; z-index: 4;
  }
  .vp-hud-top > * { pointer-events: auto; }
  .vp-tabs {
    display: flex; gap: 4px;
    background: rgba(6, 9, 15, 0.72);
    padding: 2px; border-radius: 7px;
    border: 1px solid rgba(255,255,255,0.08);
    backdrop-filter: blur(6px);
  }
  .vp-tab {
    background: transparent; border: none; color: var(--muted);
    font-size: 10px; font-weight: 700; padding: 3px 9px; border-radius: 5px;
    cursor: pointer; letter-spacing: 0.04em; transition: all 0.15s;
  }
  .vp-tab:hover { color: #fff; }
  .vp-tab.active {
    background: rgba(var(--accent-rgb), 0.28);
    color: #fff;
    box-shadow: inset 0 0 0 1px rgba(var(--accent-rgb), 0.55);
  }
  .vp-readout {
    display: flex; align-items: center; gap: 6px;
    font-size: 10px; font-family: var(--font-mono); color: var(--muted);
    background: rgba(6, 9, 15, 0.72);
    padding: 3px 8px; border-radius: 6px;
    border: 1px solid rgba(255,255,255,0.07);
    backdrop-filter: blur(6px);
  }
  .vp-readout strong { color: var(--accent); }
  .vp-presets {
    position: absolute; bottom: 7px; right: 10px; z-index: 4;
    display: none; gap: 4px;
  }
  .mini-btn {
    background: rgba(10, 14, 22, 0.85); border: 1px solid var(--border); color: var(--muted);
    font-size: 9.5px; padding: 3px 7px; border-radius: 5px; cursor: pointer; font-family: var(--font-mono);
    transition: all 0.14s;
  }
  .mini-btn:hover { border-color: var(--accent); color: #fff; }

  /* Center Tab Views */
  .center-view { display: none; flex-direction: column; gap: 12px; flex: 1; }
  .center-view.active { display: flex; }

  /* === MIDDLE HERO STAGE (CHUNKY TACTILE PERFORMANCE FADERS + DEEP STUDIO ALCOVE) === */
  .stage-row {
    display: grid;
    grid-template-columns: 112px 1fr 112px;
    gap: 12px;
    align-items: stretch;
    min-height: 326px;
  }
  @media (max-width: 780px) { .stage-row { grid-template-columns: 1fr; } }

  .meter-col {
    background: linear-gradient(180deg, rgba(14,19,30,0.92), rgba(8,12,19,0.96));
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 6px 9px;
    display: flex;
    justify-content: space-around;
    align-items: stretch;
    gap: 4px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.04);
  }
  .v-meter {
    display: flex; flex-direction: column; align-items: center; gap: 4px; flex: 1;
    padding: 2px 1px;
  }
  .tactile-fader-hit {
    flex: 1;
    width: 38px;
    min-height: 204px;
    display: flex;
    align-items: stretch;
    justify-content: center;
    gap: 3px;
    cursor: ns-resize;
    touch-action: none;
    position: relative;
    padding: 6px 0;
  }
  .v-meter-ticks {
    width: 5px;
    background: repeating-linear-gradient(
      180deg,
      rgba(255,255,255,0.24) 0px, rgba(255,255,255,0.24) 1px,
      transparent 1px, transparent 10px
    );
    opacity: 0.72;
    pointer-events: none;
  }
  .v-meter-track {
    width: 14px;
    background: #04060b;
    border: 1px solid var(--border-hi);
    border-radius: 7px;
    position: relative;
    overflow: visible;
    box-shadow: inset 0 2px 10px rgba(0,0,0,0.95);
    pointer-events: none;
  }
  .v-meter-center-mark {
    position: absolute;
    left: -5px; right: -5px; top: 50%;
    height: 1.5px;
    background: rgba(255,255,255,0.45);
    transform: translateY(-50%);
    pointer-events: none;
  }
  .v-meter-fill {
    position: absolute; left: 1px; right: 1px; bottom: 1px;
    border-radius: 5px;
    background:
      repeating-linear-gradient(0deg, rgba(6,9,15,0.52) 0px, rgba(6,9,15,0.52) 1.5px, transparent 1.5px, transparent 5px),
      linear-gradient(0deg, rgba(var(--accent-rgb), 0.55), var(--accent) 55%, var(--accent2) 100%);
    box-shadow: 0 0 12px rgba(var(--accent-rgb), 0.65);
    pointer-events: none;
  }
  .tactile-fader-cap {
    position: absolute;
    left: 50%;
    width: 30px;
    height: 18px;
    transform: translate(-50%, -50%);
    border-radius: 4px;
    background: linear-gradient(180deg, #e2e8f0 0%, #94a3b8 38%, #334155 52%, #64748b 78%, #cbd5e1 100%);
    border: 1px solid #090d14;
    box-shadow: 0 4px 10px rgba(0,0,0,0.88), inset 0 1px 0 rgba(255,255,255,0.85);
    pointer-events: none;
    z-index: 3;
  }
  .tactile-fader-cap::after {
    content: "";
    position: absolute;
    left: 4px; right: 4px; top: 50%;
    height: 2px;
    transform: translateY(-50%);
    background: var(--accent);
    box-shadow: 0 0 6px var(--accent);
    border-radius: 1px;
  }
  .v-meter-lbl {
    font-size: 9px; color: #cbd5e1;
    text-align: center; line-height: 1.1; font-weight: 700;
    letter-spacing: 0.02em;
  }
  .v-meter-val {
    font-size: 9px; font-family: var(--font-mono); color: var(--accent2);
    font-weight: 700;
  }
  .fader-cc-tag {
    font-size: 8px; font-family: var(--font-mono);
    padding: 1px 4px; border-radius: 3px;
    background: rgba(var(--accent2-rgb), 0.12);
    border: 1px solid rgba(var(--accent2-rgb), 0.28);
    color: var(--accent2);
    line-height: 1.15;
  }

  /* Deep Studio-Lit Center Instrument Alcove */
  .diegetic-stage {
    position: relative;
    background:
      radial-gradient(ellipse 64% 58% at 50% 10%, rgba(var(--accent-rgb), 0.18) 0%, transparent 64%),
      radial-gradient(ellipse 90% 35% at 50% 96%, rgba(var(--accent2-rgb), 0.09) 0%, transparent 72%),
      linear-gradient(180deg, #10151f 0%, #090d14 66%, #130e0a 88%, #0a0806 100%);
    border: 1px solid var(--border-hi);
    border-radius: 12px;
    display: flex;
    flex-direction: column;
    overflow: hidden;
    box-shadow:
      inset 0 1px 0 rgba(255,255,255,0.09),
      inset 0 0 56px rgba(0,0,0,0.92),
      0 12px 28px rgba(0,0,0,0.45);
  }
  .diegetic-stage::before {
    content: "";
    position: absolute;
    inset: 0;
    background:
      linear-gradient(90deg, rgba(0,0,0,0.55) 0%, transparent 14%, transparent 86%, rgba(0,0,0,0.55) 100%),
      radial-gradient(ellipse 56% 24% at 50% 0%, rgba(255,255,255,0.07) 0%, transparent 75%);
    pointer-events: none;
    z-index: 1;
  }
  .stage-hud-top {
    display: flex; justify-content: space-between; align-items: center;
    padding: 8px 12px 0; z-index: 3; pointer-events: none; gap: 8px;
  }
  .stage-hud-top > * { pointer-events: auto; }
  .stage-inst-title {
    font-size: 12px; font-weight: 800; letter-spacing: 0.04em;
    display: flex; align-items: center; gap: 7px;
    text-shadow: 0 1px 8px rgba(0,0,0,0.85);
  }
  .stage-tag {
    font-size: 9.5px; font-family: var(--font-mono); padding: 2px 7px; border-radius: 5px;
    background: rgba(var(--accent-rgb), 0.18); border: 1px solid rgba(var(--accent-rgb), 0.45);
    color: var(--accent2);
    backdrop-filter: blur(4px);
  }
  .stage-controls-bar {
    display: flex; gap: 5px; flex-wrap: wrap; align-items: center;
  }
  .diegetic-pill {
    font-size: 10px; font-weight: 700; padding: 4px 10px; border-radius: 6px;
    background: rgba(10,14,22,0.85); border: 1px solid var(--border-hi); color: var(--muted);
    cursor: pointer; transition: all 0.15s; letter-spacing: 0.03em;
  }
  .diegetic-pill:hover { border-color: var(--accent); color: #fff; }
  .diegetic-pill.active {
    background: rgba(var(--accent-rgb), 0.28); border-color: var(--accent); color: #fff;
    box-shadow: 0 0 14px rgba(var(--accent-rgb), 0.4);
  }

  .stage-svg-wrap {
    flex: 1;
    position: relative;
    z-index: 2;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0 8px;
    overflow: hidden;
  }
  .stage-plate-layer {
    position: absolute;
    inset: 0;
    z-index: 0;
    opacity: 0;
    pointer-events: none;
    transition: opacity 0.25s ease;
  }
  .stage-svg-wrap.has-plate .stage-plate-layer {
    opacity: 1;
  }
  .stage-plate-img {
    width: 100%;
    height: 100%;
    object-fit: cover;
    object-position: center;
    display: block;
    filter: contrast(1.06) saturate(1.08);
  }
  .stage-plate-vignette {
    position: absolute;
    inset: 0;
    background:
      radial-gradient(ellipse 76% 72% at 50% 50%, transparent 44%, rgba(7,10,16,0.72) 84%, rgba(5,7,12,0.96) 100%),
      linear-gradient(180deg, rgba(7,10,16,0.52) 0%, transparent 18%, transparent 82%, rgba(5,7,12,0.75) 100%);
    pointer-events: none;
  }
  .stage-svg-wrap svg {
    position: relative;
    z-index: 2;
    width: 100%;
    max-width: 820px;
    height: 256px;
    overflow: visible;
    filter: drop-shadow(0 18px 28px rgba(0,0,0,0.88));
  }
  .stage-svg-wrap.has-plate svg .vec-instrument-body {
    opacity: 0;
  }
  .stage-svg-wrap.has-plate svg .vec-studio-backdrop {
    opacity: 0;
    pointer-events: none;
  }
  /* SWAM-Style Horizontal Bore / String Pressure Visualizer Bar */
  .pressure-bar-wrap {
    position: relative;
    height: 22px;
    margin: 0 10px 6px;
    border-radius: 6px;
    background: rgba(5, 8, 14, 0.88);
    border: 1px solid rgba(var(--accent-rgb), 0.28);
    box-shadow: inset 0 2px 8px rgba(0,0,0,0.9);
    overflow: hidden;
    z-index: 3;
    display: flex;
    align-items: center;
  }
  .pressure-bar-wrap canvas {
    width: 100%;
    height: 100%;
    display: block;
  }
  .pressure-bar-lbl {
    position: absolute;
    left: 8px;
    font-size: 8.5px;
    font-family: var(--font-mono);
    font-weight: 800;
    letter-spacing: 0.08em;
    color: rgba(255,255,255,0.72);
    text-shadow: 0 1px 4px #000;
    pointer-events: none;
  }
  .pressure-bar-val {
    position: absolute;
    right: 8px;
    font-size: 8.5px;
    font-family: var(--font-mono);
    font-weight: 700;
    color: var(--accent2);
    text-shadow: 0 1px 4px #000;
    pointer-events: none;
  }
  .stage-spec-strip {
    display: flex; justify-content: space-between; align-items: center; gap: 10px;
    padding: 5px 12px;
    background: rgba(5, 7, 12, 0.86);
    border-top: 1px solid rgba(255,255,255,0.07);
    font-family: var(--font-mono); font-size: 9.5px; color: var(--muted);
    letter-spacing: 0.05em; z-index: 3;
  }
  .stage-spec-strip strong { color: var(--accent); font-weight: 700; }

  .knob-cc-badge {
    font-size: 8px;
    font-family: var(--font-mono);
    padding: 1px 5px;
    border-radius: 3px;
    background: rgba(var(--accent2-rgb), 0.12);
    border: 1px solid rgba(var(--accent2-rgb), 0.28);
    color: var(--accent2);
    letter-spacing: 0.03em;
    line-height: 1.2;
  }

  /* === LOWER CONTROL DECK (METALLIC KNOBS + ILLUMINATED ARTICULATION PADS) === */
  .lower-deck {
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 12px;
    background: linear-gradient(180deg, rgba(22,29,43,0.92), rgba(14,19,29,0.96));
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 10px 14px;
    align-items: center;
    min-height: 98px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.05);
  }
  @media (max-width: 820px) { .lower-deck { grid-template-columns: 1fr; } }

  .knobs-row {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    align-items: center;
  }
  .knob-unit {
    display: flex; flex-direction: column; align-items: center; gap: 3px;
  }
  .knob-svg {
    width: 54px; height: 54px; cursor: ns-resize; overflow: visible;
    filter: drop-shadow(0 4px 8px rgba(0,0,0,0.55));
  }
  .knob-label {
    font-size: 10px; font-weight: 600; color: #cbd5e1; text-align: center;
    line-height: 1.1; max-width: 96px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  }
  .knob-val {
    font-size: 9.5px; font-family: var(--font-mono); color: var(--accent2);
  }

  .artic-pads {
    display: flex;
    gap: 7px;
    align-items: stretch;
    justify-content: flex-end;
    border-left: 1px solid rgba(255,255,255,0.07);
    padding-left: 12px;
    height: 100%;
  }
  .artic-pad {
    flex: 1;
    min-width: 62px;
    min-height: 54px;
    border-radius: 9px;
    border: 1px solid var(--border-hi);
    background: linear-gradient(180deg, #212a3b, #141a26);
    color: #94a3b8;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.02em;
    cursor: pointer;
    transition: all 0.16s ease;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.08), 0 3px 8px rgba(0,0,0,0.45);
    display: flex;
    align-items: center;
    justify-content: center;
    text-align: center;
    padding: 4px 6px;
  }
  .artic-pad:hover {
    color: #fff;
    border-color: rgba(var(--accent-rgb), 0.7);
  }
  .artic-pad.active {
    background: linear-gradient(180deg, var(--accent2), var(--accent));
    color: #090c12;
    border-color: #fff3c4;
    box-shadow: 0 0 22px rgba(var(--accent-rgb), 0.55), inset 0 1px 2px rgba(255,255,255,0.75);
  }

  /* === RIGHT COLUMN: 2D ROOM & POSITION PAD + MASTER VOLUME & DUAL LED VU === */
  .right-rack {
    background: linear-gradient(180deg, rgba(16,22,34,0.88), rgba(10,14,22,0.92));
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px 12px;
    display: flex;
    flex-direction: column;
    gap: 14px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.05), 0 8px 20px rgba(0,0,0,0.35);
  }
  .rack-sec-title {
    font-size: 10.5px;
    font-weight: 700;
    color: #cbd5e1;
    text-align: center;
    letter-spacing: 0.04em;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .rack-sec-title span:last-child {
    font-family: var(--font-mono); font-size: 9.5px; color: var(--accent2);
  }
  .mic-pad-box {
    position: relative;
    height: 162px;
    border-radius: 10px;
    background: radial-gradient(circle at 50% 45%, rgba(var(--accent-rgb), 0.14), #06090f 78%);
    border: 1px solid var(--border-hi);
    cursor: crosshair;
    overflow: hidden;
    box-shadow: inset 0 2px 14px rgba(0,0,0,0.88);
  }
  .mic-pad-box canvas { width: 100%; height: 100%; display: block; }

  .master-section {
    flex: 1;
    display: flex;
    flex-direction: column;
    gap: 10px;
    border-top: 1px solid rgba(255,255,255,0.06);
    padding-top: 12px;
  }
  .vu-wrap {
    flex: 1;
    display: flex;
    align-items: stretch;
    justify-content: center;
    gap: 16px;
    min-height: 220px;
    padding: 6px 4px;
  }
  .fader-col {
    display: flex;
    align-items: stretch;
    gap: 5px;
  }
  .fader-scale {
    width: 10px;
    background: repeating-linear-gradient(
      180deg,
      rgba(255,255,255,0.28) 0px, rgba(255,255,255,0.28) 1px,
      transparent 1px, transparent 10px
    );
  }
  .master-fader-track {
    width: 14px;
    background: #05070c;
    border: 1px solid var(--border-hi);
    border-radius: 7px;
    position: relative;
    cursor: ns-resize;
    box-shadow: inset 0 2px 8px rgba(0,0,0,0.95);
  }
  .master-fader-thumb {
    position: absolute;
    left: -9px; right: -9px;
    height: 26px;
    border-radius: 4px;
    background: linear-gradient(180deg, #e2e8f0 0%, #94a3b8 42%, #475569 52%, #cbd5e1 100%);
    border: 1px solid #090d14;
    box-shadow: 0 4px 10px rgba(0,0,0,0.85), inset 0 1px 0 rgba(255,255,255,0.8);
    pointer-events: none;
  }
  .master-fader-thumb::after {
    content: "";
    position: absolute;
    left: 3px; right: 3px; top: 11px; height: 2px;
    background: #0f172a;
  }

  .vu-bars {
    display: flex;
    gap: 6px;
    background: #05070c;
    padding: 5px;
    border-radius: 7px;
    border: 1px solid var(--border-hi);
    box-shadow: inset 0 2px 8px rgba(0,0,0,0.95);
  }
  .vu-ch {
    width: 11px;
    height: 100%;
    background:
      repeating-linear-gradient(0deg, rgba(255,255,255,0.06) 0px, rgba(255,255,255,0.06) 3px, #05070c 3px, #05070c 5px);
    border-radius: 3px;
    position: relative;
    overflow: hidden;
  }
  .vu-lvl {
    position: absolute; left: 0; right: 0; bottom: 0; height: 12%;
    background:
      repeating-linear-gradient(0deg, transparent 0px, transparent 3px, rgba(5,7,12,0.88) 3px, rgba(5,7,12,0.88) 5px),
      linear-gradient(0deg, #10b981 0%, var(--accent) 55%, var(--accent2) 82%, #ef4444 100%);
    box-shadow: 0 0 10px rgba(var(--accent-rgb), 0.55);
    transition: height 0.05s linear;
  }

  /* === DECK CARDS FOR DEEP STUDIO TABS (EXCITER, BODY, WEAR, STAGE & ENSEMBLE) === */
  .deck-card {
    background: linear-gradient(180deg, rgba(22,29,43,0.9), rgba(13,18,28,0.94));
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px 14px;
    display: flex;
    flex-direction: column;
    gap: 10px;
    box-shadow: inset 0 1px 0 rgba(255,255,255,0.04);
  }
  .deck-head {
    display: flex; justify-content: space-between; align-items: center; gap: 8px; flex-wrap: wrap;
    font-size: 10.5px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); font-weight: 700;
  }
  .pro-group-tabs { display: flex; flex-wrap: wrap; gap: 4px; }
  .pane-tab {
    background: rgba(255,255,255,0.03); border: 1px solid var(--border); color: var(--muted);
    font-size: 10px; font-weight: 700; padding: 3px 8px; border-radius: 5px; cursor: pointer;
    letter-spacing: 0.04em; transition: all 0.15s;
  }
  .pane-tab:hover { color: var(--text); }
  .pane-tab.active {
    background: rgba(var(--accent-rgb), 0.24); border-color: var(--accent); color: #fff;
  }

  .pro-param-list {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 9px;
    max-height: 356px;
    overflow-y: auto;
    padding-right: 4px;
  }
  @media (max-width: 780px) { .pro-param-list { grid-template-columns: 1fr; } }
  .pro-param-list::-webkit-scrollbar { width: 5px; }
  .pro-param-list::-webkit-scrollbar-thumb { background: var(--border-hi); border-radius: 4px; }

  .param-row {
    background: rgba(7,10,16,0.62); border: 1px solid var(--border); border-radius: 9px;
    padding: 8px 11px; display: flex; flex-direction: column; gap: 5px;
  }
  .param-top {
    display: flex; justify-content: space-between; align-items: center; gap: 6px; font-size: 11.5px;
  }
  .param-name { font-weight: 600; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .param-badges { display: flex; gap: 4px; flex-shrink: 0; }
  .nrpn-badge {
    font-size: 9px; font-family: var(--font-mono); padding: 1px 5px; border-radius: 4px;
    background: rgba(var(--accent-rgb), 0.14); color: var(--accent2); border: 1px solid rgba(var(--accent-rgb), 0.3);
  }
  .cc-badge {
    font-size: 9px; font-family: var(--font-mono); padding: 1px 5px; border-radius: 4px;
    background: rgba(var(--accent2-rgb), 0.14); color: var(--accent2); border: 1px solid rgba(var(--accent2-rgb), 0.3);
  }
  .param-slider-wrap { display: flex; align-items: center; gap: 8px; }
  .param-slider { flex: 1; accent-color: var(--accent); cursor: pointer; height: 4px; }
  .param-num { font-size: 10px; font-family: var(--font-mono); color: var(--accent2); width: 40px; text-align: right; }

  /* Physical Wear Rack */
  .wear-grid { display: flex; flex-direction: column; gap: 11px; padding: 4px 0; }
  .wear-row {
    display: grid; grid-template-columns: 150px 1fr 44px; align-items: center; gap: 12px;
    background: rgba(7,10,16,0.55); border: 1px solid var(--border); border-radius: 9px;
    padding: 10px 14px;
  }
  .wear-row label { color: #e2e8f0; font-size: 12px; font-weight: 600; }
  .wear-row input { width: 100%; accent-color: var(--accent); cursor: pointer; }
  .wear-row span { text-align: right; font-family: var(--font-mono); font-size: 11px; color: var(--accent2); font-weight: 700; }

  /* 4-Corner Hybrid Morph Pad */
  .morph-grid { display: grid; grid-template-columns: 1.2fr 1fr; gap: 12px; }
  @media (max-width: 820px) { .morph-grid { grid-template-columns: 1fr; } }
  .morph-pad-wrap {
    position: relative; height: 248px; border-radius: 10px;
    background: radial-gradient(circle at 50% 50%, rgba(var(--accent-rgb), 0.14), #06090f 78%);
    border: 1px solid var(--border-hi); cursor: crosshair; overflow: hidden;
  }
  .morph-pad-wrap canvas { width: 100%; height: 100%; display: block; }
  .morph-corner {
    position: absolute; font-size: 9.5px; font-weight: 700; text-transform: uppercase;
    letter-spacing: 0.06em; padding: 3px 7px; border-radius: 5px;
    background: rgba(6,9,15,0.85); border: 1px solid var(--border-hi); color: #cbd5e1;
    pointer-events: none;
  }
  .mc-tl { top: 8px; left: 8px; }
  .mc-tr { top: 8px; right: 8px; }
  .mc-bl { bottom: 8px; left: 8px; }
  .mc-br { bottom: 8px; right: 8px; }

  /* === ENSEMBLE MODE (FULL-WIDTH POLYSWAM & SYMP RACK) === */
  .ensemble-section { display: none; flex-direction: column; gap: 12px; padding: 14px 16px 12px; }
  body[data-mode="ensemble"] .ensemble-section { display: flex; }
  body[data-mode="ensemble"] .vst-main-grid { display: none !important; }
  body[data-mode="ensemble"] .pro-studio-deck { display: none !important; }

  .ens-top-grid { display: grid; grid-template-columns: 1.45fr 1fr; gap: 12px; }
  @media (max-width: 1120px) { .ens-top-grid { grid-template-columns: 1fr; } }
  .hall-stage-box {
    position: relative; height: 280px; border-radius: 10px;
    background: radial-gradient(ellipse at 50% 80%, rgba(var(--accent-rgb), 0.15), #070a11 75%);
    border: 1px solid var(--border-hi); overflow: hidden;
  }
  .hall-stage-box canvas { width: 100%; height: 100%; display: block; cursor: grab; }
  .hall-stage-box canvas:active { cursor: grabbing; }
  .conductor-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 6px; }
  @media (max-width: 680px) { .conductor-grid { grid-template-columns: repeat(2, 1fr); } }
  .cond-btn {
    background: rgba(6,9,15,0.65); border: 1px solid var(--border); color: var(--text);
    padding: 8px 6px; border-radius: 7px; font-size: 10px; font-weight: 700;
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
  .overlap-lane { display: grid; grid-template-columns: 78px 1fr; align-items: center; gap: 8px; font-size: 10px; }
  .overlap-track { height: 14px; background: rgba(255,255,255,0.04); border-radius: 4px; position: relative; overflow: hidden; }
  .overlap-fill { position: absolute; top: 1px; bottom: 1px; border-radius: 3px; opacity: 0.85; }
  .overlap-xfade {
    position: absolute; top: 0; bottom: 0;
    background: repeating-linear-gradient(45deg, rgba(255,255,255,0.35) 0 3px, transparent 3px 6px);
    border-left: 1px dashed #fff; border-right: 1px dashed #fff;
  }
  .symp-grid { display: grid; grid-template-columns: 1.5fr 1fr; gap: 12px; }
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

  /* === FULL-WIDTH BOTTOM 88-KEY KEYBOARD DECK + GLOWING TRANSPOSE 0 PILL === */
  .kbd-dock {
    background: linear-gradient(180deg, #101622, #070a10);
    border-top: 1px solid var(--border);
    padding: 6px 14px 10px;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .kbd-bar {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    align-items: center;
    gap: 10px;
    font-size: 10px;
    color: var(--muted);
    font-family: var(--font-mono);
  }
  .transpose-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    padding: 3px 12px;
    border-radius: 999px;
    background: rgba(var(--accent-rgb), 0.14);
    border: 1px solid rgba(var(--accent-rgb), 0.6);
    color: var(--accent2);
    font-size: 10.5px;
    font-weight: 800;
    letter-spacing: 0.08em;
    box-shadow: 0 0 14px rgba(var(--accent-rgb), 0.25);
  }
  .transpose-pill button {
    background: transparent; border: none; color: var(--accent2); cursor: pointer;
    font-weight: 900; font-size: 12px; padding: 0 3px;
  }
  .transpose-pill button:hover { color: #fff; }
  .kbd-scroll { overflow-x: auto; padding-bottom: 2px; }
  .kbd-scroll::-webkit-scrollbar { height: 5px; }
  .kbd-scroll::-webkit-scrollbar-thumb { background: var(--border); border-radius: 4px; }
  .kbd-keys {
    position: relative;
    height: 76px;
    min-width: 1040px;
    display: flex;
    border-radius: 4px;
    overflow: hidden;
    box-shadow: 0 4px 14px rgba(0,0,0,0.7);
  }
  .key-w {
    flex: 1;
    height: 100%;
    background: linear-gradient(180deg, #e5ebf3 0%, #ffffff 78%, #d2dce8 100%);
    border: 1px solid #1e293b;
    border-radius: 0 0 4px 4px;
    position: relative;
    cursor: pointer;
    transition: background 0.05s, opacity 0.2s;
  }
  .key-w.out {
    background: linear-gradient(180deg, #525b6b 0%, #3b4250 85%, #2a303c 100%);
    opacity: 0.58;
  }
  .key-w.in-range {
    border-top: 2.5px solid rgba(var(--accent-rgb), 0.85);
  }
  .key-w.active, .key-w:active {
    background: linear-gradient(180deg, var(--accent2), var(--accent));
    box-shadow: 0 0 16px rgba(var(--accent-rgb), 0.75);
  }
  .key-w-lbl {
    position: absolute; bottom: 3px; left: 0; right: 0; text-align: center;
    font-size: 8px; color: #475569; pointer-events: none; font-family: var(--font-mono); font-weight: 700;
  }
  .key-w.out .key-w-lbl { color: #94a3b8; }
  .key-b {
    position: absolute;
    top: 0;
    width: 1.28%;
    height: 60%;
    background: linear-gradient(180deg, #272f3d, #090c12 85%, #1d2430);
    border: 1px solid #020617;
    border-radius: 0 0 3px 3px;
    z-index: 3;
    cursor: pointer;
    transform: translateX(-50%);
    box-shadow: 0 2px 5px rgba(0,0,0,0.75);
  }
  .key-b.out { opacity: 0.45; }
  .key-b.active, .key-b:active {
    background: linear-gradient(180deg, var(--accent), var(--accent2));
    box-shadow: 0 0 12px var(--accent);
  }

  /* === 61-INSTRUMENT SEARCHABLE BROWSER POPOVER MODAL === */
  .modal-backdrop {
    position: fixed;
    inset: 0;
    background: rgba(4, 6, 11, 0.76);
    backdrop-filter: blur(8px);
    z-index: 200;
    display: none;
    align-items: center;
    justify-content: center;
    padding: 20px;
  }
  .modal-backdrop.open { display: flex; }
  .browser-modal {
    width: 100%;
    max-width: 960px;
    max-height: 82vh;
    background: linear-gradient(180deg, var(--panel2), var(--panel));
    border: 1px solid var(--border-hi);
    border-radius: 16px;
    box-shadow: 0 28px 80px rgba(0,0,0,0.85), 0 0 0 1px rgba(255,255,255,0.06) inset;
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }
  .modal-head {
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
    padding: 14px 18px;
    border-bottom: 1px solid var(--border);
    background: rgba(7, 10, 16, 0.55);
  }
  .modal-title {
    font-size: 13px; font-weight: 800; letter-spacing: 0.08em; text-transform: uppercase;
    display: flex; align-items: center; gap: 10px;
  }
  .search-input {
    flex: 1; max-width: 340px;
    background: rgba(6,8,13,0.85); border: 1px solid var(--border-hi);
    color: var(--text); padding: 7px 12px; border-radius: 8px; font-size: 12.5px; outline: none;
  }
  .search-input:focus { border-color: var(--accent); box-shadow: 0 0 12px rgba(var(--accent-rgb), 0.25); }
  .fam-grid {
    display: flex; flex-wrap: wrap; gap: 6px; padding: 10px 18px;
    border-bottom: 1px solid rgba(255,255,255,0.05);
    background: rgba(6,8,13,0.35);
  }
  .fam-pill {
    font-size: 11px; font-weight: 600; padding: 4px 11px; border-radius: 7px;
    background: rgba(6,8,13,0.7); border: 1px solid var(--border); color: var(--muted);
    cursor: pointer; text-transform: capitalize; transition: all 0.15s;
  }
  .fam-pill:hover { color: var(--text); border-color: var(--border-hi); }
  .fam-pill.active {
    background: rgba(var(--accent-rgb), 0.24); border-color: var(--accent); color: #fff;
  }
  .modal-body {
    overflow-y: auto;
    padding: 14px 18px 18px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }
  .modal-body::-webkit-scrollbar { width: 6px; }
  .modal-body::-webkit-scrollbar-thumb { background: var(--border-hi); border-radius: 4px; }
  .fam-group-title {
    font-size: 10.5px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.1em;
    color: var(--accent2); margin-bottom: 7px;
    display: flex; align-items: center; gap: 8px;
  }
  .fam-group-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(195px, 1fr));
    gap: 7px;
  }
  .inst-card {
    display: flex; flex-direction: column; gap: 3px;
    padding: 9px 11px; border-radius: 9px; cursor: pointer;
    background: rgba(7, 10, 16, 0.55); border: 1px solid var(--border);
    transition: all 0.14s;
  }
  .inst-card:hover {
    background: rgba(255,255,255,0.06); border-color: var(--border-hi);
  }
  .inst-card.active {
    background: linear-gradient(135deg, rgba(var(--accent-rgb), 0.26), rgba(var(--accent2-rgb), 0.08));
    border-color: var(--accent);
    box-shadow: 0 0 14px rgba(var(--accent-rgb), 0.25);
  }
  .inst-card-name { font-size: 12.5px; font-weight: 700; color: #f8fafc; }
  .inst-card-meta { font-size: 9.5px; font-family: var(--font-mono); color: var(--muted); }
</style>
</head>
<body data-family="strings" data-mode="easy">

<!-- === MAIN FLAGSHIP VST3 HARDWARE CHASSIS === -->
<main class="vst-chassis">
  <div class="rack-cheek left">
    <div class="screw"></div>
    <div class="screw"></div>
    <div class="screw"></div>
  </div>

  <div class="vst-inner">
    <!-- === TOP VST3 HEADER BAR === -->
    <header class="topbar">
      <div style="display:flex;align-items:center;gap:8px;">
        <button class="chip chip-btn sidebar-btn active" id="sidebarToggleBtn" title="Toggle 61-Instrument Library Sidebar">
          <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><line x1="3" y1="6" x2="21" y2="6"/><line x1="3" y1="12" x2="15" y2="12"/><line x1="3" y1="18" x2="18" y2="18"/></svg>
          <span>Library</span>
          <span style="font-family:var(--font-mono);font-size:9.5px;color:var(--accent2);">61</span>
        </button>
        <div class="brand">
          <div class="brand-icon">
            <svg viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M2 12h3l2-6 3 12 3-10 2 7 2-3h5"/>
            </svg>
          </div>
          <div class="brand-text">
            <span class="brand-pms">PMS</span>
            <span class="brand-sub">· PHYSICAL MODELING SYNTH</span>
          </div>
        </div>
      </div>

      <!-- Center Preset Selector Bar (< Solo Violin · Physical >) -->
      <div class="preset-bar">
        <button class="preset-arrow" id="prevInstBtn" title="Previous Instrument">‹</button>
        <button class="preset-center" id="browserToggle" title="Open Full-Screen 61-Instrument Modal">
          <span class="preset-dot"></span>
          <span class="preset-name" id="topInstName">Solo Violin</span>
          <span class="preset-sep">·</span>
          <span class="preset-sub" id="topInstSub">Roma Physical</span>
        </button>
        <button class="preset-arrow" id="nextInstBtn" title="Next Instrument">›</button>
      </div>

      <!-- Mode Pills: Easy | Pro Studio | Ensemble -->
      <div class="mode-tabs" role="tablist">
        <button class="mode-btn active" data-mode="easy">Easy</button>
        <button class="mode-btn" data-mode="pro">Pro Studio</button>
        <button class="mode-btn" data-mode="ensemble">Ensemble</button>
      </div>

      <!-- Right Controls: MIDI Learn, Rel Knob, SHIFT Sustain, Reset, Panic, Live Status -->
      <div class="top-actions">
        <button class="chip chip-btn midi-btn" id="midiLearnBtn" title="Web MIDI Status &amp; Click to toggle MIDI Learn (click any knob/fader then move hardware CC)">
          <span class="midi-led" id="midiLed"></span>
          <span id="midiBtnLabel">MIDI · 0</span>
        </button>
        <div class="rel-knob-chip" title="Note Release Tail (drag vertically, scroll, or double-click to reset)">
          <span>Rel</span>
          <svg class="rel-knob-svg" id="releaseKnobSvg" viewBox="0 0 32 32">
            <defs>
              <radialGradient id="relKnobGrad" cx="35%" cy="28%" r="72%">
                <stop offset="0%" stop-color="#94a3b8"/>
                <stop offset="50%" stop-color="#334155"/>
                <stop offset="100%" stop-color="#0f172a"/>
              </radialGradient>
            </defs>
            <circle cx="16" cy="16" r="12.5" fill="none" stroke="rgba(255,255,255,0.14)" stroke-width="2.4" stroke-dasharray="59 24" transform="rotate(135 16 16)"/>
            <path id="relKnobArc" d="" fill="none" stroke="var(--accent)" stroke-width="2.4" stroke-linecap="round"/>
            <circle cx="16" cy="16" r="9.2" fill="url(#relKnobGrad)" stroke="rgba(255,255,255,0.28)" stroke-width="0.9"/>
            <g id="relKnobPtr" transform="rotate(-76 16 16)">
              <line x1="16" y1="15" x2="16" y2="8.2" stroke="var(--accent2)" stroke-width="1.9" stroke-linecap="round"/>
            </g>
          </svg>
          <span id="releaseVal" style="min-width:30px;text-align:right;color:var(--accent2);">0.55s</span>
        </div>
        <span class="chip" id="shiftSustainBadge" title="Hold Shift while playing to sustain notes (damper pedal)">SHIFT: Sustain</span>
        <button class="chip chip-btn" id="resetBtn" title="Reset Instrument Parameters">Reset</button>
        <button class="chip chip-btn panic" id="panicBtn" title="All Notes Off">Panic</button>
        <span class="chip live" id="audioStatus">● Web Audio Ready</span>
      </div>
    </header>

    <!-- === WORKSPACE SHELL: COLLAPSIBLE 61-INSTRUMENT SIDEBAR + HERO STAGE + ADDITIVE PRO DECK === -->
    <div class="vst-workspace-shell" id="workspaceShell">
      <!-- COLLAPSIBLE SYMBOL-BASED 61-INSTRUMENT SIDEBAR -->
      <aside class="inst-sidebar" id="instSidebar" aria-label="61-Instrument Library">
        <div class="sidebar-head">
          <input class="sidebar-search" id="sidebarSearch" type="text" placeholder="Quick filter 61 instruments..." />
          <div class="sidebar-fams" id="sidebarFamFilters"></div>
        </div>
        <div class="sidebar-list" id="sidebarInstList"></div>
      </aside>

      <div class="vst-stage-shell">
        <!-- === FRONT STAGE (ALWAYS VISIBLE IN EASY & PRO STUDIO) === -->
        <section class="vst-main-grid">
          <!-- CENTER COLUMN: FLUID HERO WORKSPACE -->
          <div class="center-col">
            <!-- TOP FULL-WIDTH DARK-GLASS PHYSICS VIEWPORT (~158px) -->
            <section class="physics-viewport">
              <div class="vp-hud-top">
                <div class="vp-tabs">
                  <button class="vp-tab active" data-vp="wave">Live Wave &amp; Bezier</button>
                  <button class="vp-tab" data-vp="harmonics">H1–H16 Partials</button>
                  <button class="vp-tab" data-vp="eq">7-Band Studio EQ</button>
                </div>
                <div class="vp-readout">
                  <span id="scopeReadout">f0 = 440.0 Hz · THD 18%</span>
                  <span>|</span>
                  <strong id="scopeNoteTag">A4</strong>
                </div>
              </div>
              <canvas id="physicsCanvas"></canvas>
              <div class="vp-presets" id="vpPresets">
                <button class="mini-btn" data-hpreset="natural">Natural</button>
                <button class="mini-btn" data-hpreset="odd">Odd</button>
                <button class="mini-btn" data-hpreset="bright">Bright</button>
                <button class="mini-btn" data-hpreset="bell">Bell</button>
              </div>
            </section>

            <!-- HERO DIEGETIC STAGE + CHUNKY TACTILE PERFORMANCE FADERS -->
            <section class="stage-row">
              <!-- Left Tactile Faders: Spring-Return Pitch Bend & Continuous Vibrato (CC1) -->
              <div class="meter-col">
                <div class="v-meter" data-midi-learn="meter:pitch" title="Pitch Bend (-2..+2 st, springs back to 0.0 on release, double-click to center)">
                  <span class="v-meter-val" id="mValPitch">0.0</span>
                  <div class="tactile-fader-hit" data-meter="pitch" data-bipolar="1" data-default="0.5">
                    <div class="v-meter-ticks"></div>
                    <div class="v-meter-track">
                      <div class="v-meter-center-mark"></div>
                      <div class="v-meter-fill" id="mFillPitch" style="bottom:50%;height:0%"></div>
                      <div class="tactile-fader-cap" id="mCapPitch" style="top:50%"></div>
                    </div>
                    <div class="v-meter-ticks"></div>
                  </div>
                  <span class="v-meter-lbl">Pitch Bend</span>
                  <span class="fader-cc-tag" id="faderTagPitch">PB 14b</span>
                </div>
                <div class="v-meter" data-midi-learn="meter:vibrato" title="Vibrato Depth (CC 1 — drag, scroll, or double-click to reset)">
                  <span class="v-meter-val" id="mValVib">18%</span>
                  <div class="tactile-fader-hit" data-meter="vibrato" data-default="0.18">
                    <div class="v-meter-ticks"></div>
                    <div class="v-meter-track">
                      <div class="v-meter-fill" id="mFillVib" style="height:18%"></div>
                      <div class="tactile-fader-cap" id="mCapVib" style="top:82%"></div>
                    </div>
                    <div class="v-meter-ticks"></div>
                  </div>
                  <span class="v-meter-lbl">Vibrato</span>
                  <span class="fader-cc-tag" id="faderTagVib">CC 1</span>
                </div>
              </div>

              <!-- Center Studio-Lit Photorealistic Instrument Alcove (Studio Plate + Luminous Vector Diegetic HUD) -->
              <div class="diegetic-stage" id="diegeticStage">
                <div class="stage-hud-top">
                  <div class="stage-inst-title">
                    <span id="stageInstTitle">Solo Violin</span>
                    <span class="stage-tag" id="stageFamilyTag">STRINGS</span>
                  </div>
                  <div class="stage-controls-bar" id="stageQuickControls"></div>
                </div>
                <div class="stage-svg-wrap" id="stageSvgWrap">
                  <div class="stage-plate-layer" id="stagePlateLayer">
                    <img class="stage-plate-img" id="stagePlateImg" alt="" />
                    <div class="stage-plate-vignette"></div>
                  </div>
                  <div id="stageSvgContainer" style="position:relative;z-index:2;width:100%;display:flex;justify-content:center;"></div>
                </div>
                <!-- SWAM-Style Horizontal Bore / String Pressure Visualizer Bar -->
                <div class="pressure-bar-wrap" id="pressureBarWrap" title="Live Physical Bore / String Excitation Pressure">
                  <canvas id="pressureCanvas"></canvas>
                  <span class="pressure-bar-lbl" id="pressureBarLbl">BOW ENERGY</span>
                  <span class="pressure-bar-val" id="pressureBarVal">75%</span>
                </div>
                <div class="stage-spec-strip" id="stageSpecStrip">
                  <span><strong>MODEL:</strong> CREMONA SOLO VIOLIN</span>
                  <span>SPRUCE ARCHTOP · FLAMED MAPLE · 4 STRINGS</span>
                </div>
              </div>

              <!-- Right Tactile Faders: Velocity & Continuous Expression (CC11) -->
              <div class="meter-col">
                <div class="v-meter" data-midi-learn="meter:velocity" title="Note Attack Velocity (drag, scroll, or double-click to reset)">
                  <span class="v-meter-val" id="mValVel">82%</span>
                  <div class="tactile-fader-hit" data-meter="velocity" data-default="0.82">
                    <div class="v-meter-ticks"></div>
                    <div class="v-meter-track">
                      <div class="v-meter-fill" id="mFillVel" style="height:82%"></div>
                      <div class="tactile-fader-cap" id="mCapVel" style="top:18%"></div>
                    </div>
                    <div class="v-meter-ticks"></div>
                  </div>
                  <span class="v-meter-lbl">Velocity</span>
                  <span class="fader-cc-tag" id="faderTagVel">VEL</span>
                </div>
                <div class="v-meter" data-midi-learn="meter:expression" title="Continuous Expression / Breath / Bow Pressure (CC 11 — live to Rust WASM)">
                  <span class="v-meter-val" id="mValExpr">75%</span>
                  <div class="tactile-fader-hit" data-meter="expression" data-default="0.75">
                    <div class="v-meter-ticks"></div>
                    <div class="v-meter-track">
                      <div class="v-meter-fill" id="mFillExpr" style="height:75%"></div>
                      <div class="tactile-fader-cap" id="mCapExpr" style="top:25%"></div>
                    </div>
                    <div class="v-meter-ticks"></div>
                  </div>
                  <span class="v-meter-lbl">Expression</span>
                  <span class="fader-cc-tag" id="faderTagExpr">CC 11</span>
                </div>
              </div>
            </section>

            <!-- Lower Control Deck: 4 Metallic Knobs (with CC/NRPN Badges) + Tactile Articulation Pads -->
            <section class="lower-deck">
              <div class="knobs-row" id="easyKnobsGrid"></div>
              <div class="artic-pads" id="articPads"></div>
            </section>
          </div>

          <!-- RIGHT COLUMN (~194px): 2D ROOM & POSITION PAD + MASTER VOLUME & DUAL VU -->
          <aside class="right-rack">
            <div style="display:flex;flex-direction:column;gap:8px;">
              <div class="rack-sec-title">
                <span>Room &amp; Position</span>
                <span id="micReadout">0° · 1.4m</span>
              </div>
              <div class="mic-pad-box">
                <canvas id="micPadCanvas"></canvas>
              </div>
            </div>

            <div class="master-section">
              <div class="rack-sec-title">
                <span>Master Volume</span>
                <span id="masterDbReadout">0.0 dB</span>
              </div>
              <div class="vu-wrap">
                <div class="fader-col">
                  <div class="fader-scale"></div>
                  <div class="master-fader-track" id="masterFader">
                    <div class="master-fader-thumb" id="masterThumb" style="top:36px;"></div>
                  </div>
                  <div class="fader-scale"></div>
                </div>
                <div class="vu-bars">
                  <div class="vu-ch"><div class="vu-lvl" id="vuL"></div></div>
                  <div class="vu-ch"><div class="vu-lvl" id="vuR"></div></div>
                </div>
              </div>
            </div>
          </aside>
        </section>

        <!-- === ADDITIVE PRO STUDIO DECK (EXPANDS BELOW HERO STAGE — NEVER HIDES INSTRUMENT!) === -->
        <section class="pro-studio-deck" id="proStudioDeck">
          <div class="pro-deck-shell">
            <div class="pro-deck-header">
              <div class="pro-deck-title">
                <span class="preset-dot"></span>
                <span>Pro Physics Deck</span>
                <span class="stage-tag" id="proDeckInstTag">30 PARAMS · NRPN / CC</span>
              </div>
              <div class="pro-deck-tabs" role="tablist">
                <button class="pro-deck-tab active" data-protab="matrix">Physics Knobs (<span id="proCount">30</span>)</button>
                <button class="pro-deck-tab" data-protab="curves">ADSR · Filter · LFO Curves</button>
                <button class="pro-deck-tab" data-protab="wear">5-Domain Wear Rack</button>
                <button class="pro-deck-tab" data-protab="morph">4-Corner X/Y Morph</button>
                <button class="pro-deck-tab" data-protab="eq">7-Band Body EQ</button>
              </div>
            </div>

            <!-- SUBVIEW 1: AUDIO-DAMAGE-CONTINUA-STYLE CIRCULAR ARC KNOBS MATRIX -->
            <div class="pro-subview active" id="proview-matrix">
              <div class="deck-head">
                <span id="navExciterTitle">Bow &amp; Exciter · Deep Physical Parameters</span>
                <div class="pro-group-tabs" id="proGroupTabs"></div>
              </div>
              <div class="continua-knob-grid" id="proParamList"></div>
            </div>

            <!-- SUBVIEW 2: INTERACTIVE MULTI-NODE ADSR / FILTER / LFO BEZIER CURVES -->
            <div class="pro-subview" id="proview-curves">
              <div class="curves-grid">
                <div class="curve-box">
                  <div class="curve-head">
                    <span>ADSR Amp Envelope</span>
                    <span id="curveAdsrReadout">A 140ms · D 220ms · S 78%</span>
                  </div>
                  <canvas class="curve-canvas" id="curveAdsrCanvas"></canvas>
                </div>
                <div class="curve-box">
                  <div class="curve-head">
                    <span>Resonant Filter Contour</span>
                    <span id="curveFilterReadout">Cut 74% · Q 38% · Env +45%</span>
                  </div>
                  <canvas class="curve-canvas" id="curveFilterCanvas"></canvas>
                </div>
                <div class="curve-box">
                  <div class="curve-head">
                    <span>Vibrato / Exciter LFO</span>
                    <span id="curveLfoReadout">5.4 Hz · Skew 50% · Depth 18%</span>
                  </div>
                  <canvas class="curve-canvas" id="curveLfoCanvas"></canvas>
                </div>
              </div>
            </div>

            <!-- SUBVIEW 3: 5-DOMAIN PHYSICAL WEAR RACK -->
            <div class="pro-subview" id="proview-wear">
              <div class="deck-head">
                <span>5-Domain Physical Wear &amp; Environmental Aging Rack</span>
                <div style="display:flex;gap:5px;">
                  <button class="mini-btn" data-wear="mint">Mint Factory</button>
                  <button class="mini-btn" data-wear="vintage">1968 Vintage</button>
                  <button class="mini-btn" data-wear="worn">Road-Worn</button>
                </div>
              </div>
              <div class="wear-grid" id="wearRack"></div>
            </div>

            <!-- SUBVIEW 4: 4-CORNER X/Y HYBRID MORPH PAD -->
            <div class="pro-subview" id="proview-morph">
              <div class="deck-head">
                <span>4-Corner X/Y Physical Resonator Morph Pad</span>
                <span id="morphReadout" style="font-family:var(--font-mono);color:var(--accent2);">X 50% · Y 50%</span>
              </div>
              <div class="morph-grid">
                <div class="morph-pad-wrap">
                  <canvas id="morphCanvas"></canvas>
                  <span class="morph-corner mc-tl">Warm Acoustic</span>
                  <span class="morph-corner mc-tr">Harmonic Glass</span>
                  <span class="morph-corner mc-bl">Sub-Resonant</span>
                  <span class="morph-corner mc-br">Bowed Metal</span>
                </div>
                <div style="display:flex;flex-direction:column;justify-content:space-between;gap:10px;">
                  <div style="font-size:12px;color:var(--muted);line-height:1.55;">
                    Drag the glowing resonator node to continuously morph the physical harmonic distribution between four acoustic archetypes in real time.
                  </div>
                  <div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;" id="morphWeights"></div>
                  <button class="diegetic-pill active" id="jumpEnsembleBtn" style="padding:9px 12px;text-align:center;">
                    Open Full PolySWAM Concert Hall &amp; SYMP Rack →
                  </button>
                </div>
              </div>
            </div>

            <!-- SUBVIEW 5: 7-BAND BODY EQ -->
            <div class="pro-subview" id="proview-eq">
              <div class="deck-head">
                <span>Body Resonance · 7-Band Studio EQ &amp; Harmonic Shaping</span>
                <div style="display:flex;gap:5px;">
                  <button class="mini-btn" id="openEqVpBtn">Focus 7-Band EQ</button>
                  <button class="mini-btn" id="openHarmVpBtn">Focus H1–H16</button>
                  <button class="mini-btn" id="flatEqBtn">Flatten EQ</button>
                </div>
              </div>
              <div class="pro-param-list" id="bodyEqSliders"></div>
            </div>
          </div>
        </section>

        <!-- === ENSEMBLE MODE: POLYSWAM CONCERT HALL & SYMP MULTI-INSTANCE RACK === -->
        <section class="ensemble-section">
      <div class="ens-top-grid">
        <div class="deck-card">
          <div class="deck-head">
            <span>PolySWAM Concert Hall Stage · Drag Sections &amp; ORTF Stereo Mics</span>
            <span id="hallReadout" style="font-family:var(--font-mono);color:var(--accent2);">ORTF 110° · 17cm · 4 Sections</span>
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
              <span id="condStatus" style="font-family:var(--font-mono);color:var(--accent2);">Ready</span>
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
      </div><!-- /.vst-stage-shell -->
    </div><!-- /.vst-workspace-shell -->

    <!-- === FULL-WIDTH 88-KEY PLAYABLE KEYBOARD DECK === -->
    <section class="kbd-dock">
      <div class="kbd-bar">
        <span>Keys <strong style="color:var(--text);">A W S E D F T G Y H U J K</strong> · Octave <strong id="octReadout" style="color:var(--accent2);">C4</strong> (<button class="mini-btn" id="octDown">Z -</button> <button class="mini-btn" id="octUp">X +</button>)</span>
        <div class="transpose-pill">
          <button id="transDown" title="Transpose Down">−</button>
          <span>TRANSPOSE <span id="transVal">0</span></span>
          <button id="transUp" title="Transpose Up">+</button>
        </div>
        <div style="text-align:right;display:flex;align-items:center;justify-content:flex-end;gap:8px;">
          <span id="activeRangeReadout">Playable Range: G3–G7</span>
          <button class="mini-btn" id="auditionChordBtn" title="Audition current sound">▶ Audition</button>
        </div>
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

<!-- === 61-INSTRUMENT SEARCHABLE BROWSER POPOVER MODAL === -->
<div class="modal-backdrop" id="browserModal">
  <div class="browser-modal" role="dialog" aria-label="61-Instrument Library">
    <div class="modal-head">
      <div class="modal-title">
        <span>61-Instrument Physical Library</span>
        <span class="stage-tag" id="instCountBadge">61/61</span>
      </div>
      <input class="search-input" id="instSearch" type="text" placeholder="Search 61 instruments (e.g. cello, flugelhorn, flute, rhodes)..." />
      <button class="chip chip-btn" id="closeModalBtn">✕ Close</button>
    </div>
    <div class="fam-grid" id="famFilters"></div>
    <div class="modal-body" id="instList"></div>
  </div>
</div>

<script>
// === EMBEDDED 61-INSTRUMENT SCHEMA ===
const SCHEMA = __SCHEMA_JSON__;

// === FAMILY METADATA, DEFAULT HARMONICS, ARTICULATIONS & EXCITER LABELS ===
const FAMILY_META = {
  strings: {
    label: "Strings", sub: "Roma Physical", exciterTab: "Bow & Exciter",
    accent: "#f59e0b", accent2: "#fbbf24",
    harmonics: [1.0, 0.72, 0.56, 0.42, 0.34, 0.25, 0.20, 0.16, 0.12, 0.09, 0.07, 0.06, 0.05, 0.04, 0.03, 0.02],
    env: { a: 0.14, d: 0.22, s: 0.78, r: 0.35, curve: 0.55 },
    artics: ["Arco", "Spiccato", "Pizzicato", "Tremolo", "Harmonics"]
  },
  brass: {
    label: "Brass", sub: "Bore Physics", exciterTab: "Bore & Lip",
    accent: "#a855f7", accent2: "#38bdf8",
    harmonics: [0.95, 0.88, 0.78, 0.65, 0.54, 0.44, 0.35, 0.28, 0.21, 0.16, 0.12, 0.09, 0.07, 0.05, 0.04, 0.03],
    env: { a: 0.08, d: 0.18, s: 0.82, r: 0.22, curve: 0.45 },
    artics: ["Legato", "Staccato", "Sforzando", "Fall", "Flutter"]
  },
  flutes: {
    label: "Flutes", sub: "Air-Jet Physics", exciterTab: "Air-Jet & Bore",
    accent: "#22d3ee", accent2: "#67e8f9",
    harmonics: [1.0, 0.46, 0.22, 0.11, 0.06, 0.04, 0.02, 0.015, 0.01, 0.01, 0.008, 0.006, 0.005, 0.004, 0.003, 0.002],
    env: { a: 0.11, d: 0.15, s: 0.80, r: 0.26, curve: 0.60 },
    artics: ["Legato", "Staccato", "Jet Whistle", "Key Clicks"]
  },
  reeds: {
    label: "Reeds", sub: "Reed Physics", exciterTab: "Reed & Bore",
    accent: "#f59e0b", accent2: "#10b981",
    harmonics: [1.0, 0.32, 0.76, 0.24, 0.52, 0.18, 0.34, 0.12, 0.22, 0.08, 0.14, 0.06, 0.09, 0.04, 0.06, 0.03],
    env: { a: 0.07, d: 0.16, s: 0.80, r: 0.20, curve: 0.50 },
    artics: ["Legato", "Subtone", "Growl", "Staccato", "Altissimo"]
  },
  pianos: {
    label: "Pianos", sub: "Hammer Physics", exciterTab: "Hammer & Action",
    accent: "#fbbf24", accent2: "#f59e0b",
    harmonics: [1.0, 0.64, 0.45, 0.31, 0.22, 0.16, 0.11, 0.08, 0.06, 0.045, 0.035, 0.025, 0.02, 0.015, 0.01, 0.008],
    env: { a: 0.01, d: 0.58, s: 0.18, r: 0.48, curve: 0.35 },
    artics: ["Concert", "Soft Felt", "Bright", "Una Corda"]
  },
  drums: {
    label: "Drums", sub: "Modal Kit", exciterTab: "Shell & Head",
    accent: "#f97316", accent2: "#fb923c",
    harmonics: [1.0, 0.42, 0.68, 0.36, 0.51, 0.29, 0.44, 0.26, 0.33, 0.22, 0.28, 0.18, 0.21, 0.15, 0.17, 0.12],
    env: { a: 0.005, d: 0.26, s: 0.02, r: 0.18, curve: 0.25 },
    artics: ["Center", "Rimshot", "Cross-Stick", "Open"]
  },
  basses: {
    label: "Basses", sub: "String Physics", exciterTab: "Pickup & String",
    accent: "#fb923c", accent2: "#38bdf8",
    harmonics: [1.0, 0.78, 0.48, 0.28, 0.18, 0.12, 0.08, 0.05, 0.04, 0.03, 0.02, 0.015, 0.012, 0.01, 0.008, 0.006],
    env: { a: 0.012, d: 0.45, s: 0.28, r: 0.26, curve: 0.40 },
    artics: ["Finger", "Pick", "Slap", "Pop", "Harmonics"]
  },
  plucked: {
    label: "Plucked", sub: "WaveLab Physics", exciterTab: "Pluck & Exciter",
    accent: "#38bdf8", accent2: "#10b981",
    harmonics: [1.0, 0.68, 0.52, 0.38, 0.26, 0.19, 0.14, 0.10, 0.075, 0.055, 0.04, 0.03, 0.024, 0.018, 0.014, 0.01],
    env: { a: 0.008, d: 0.52, s: 0.12, r: 0.42, curve: 0.38 },
    artics: ["Finger", "Plectrum", "Harmonics", "Palm Mute"]
  }
};

// === GLOBAL APPLICATION STATE ===
const state = {
  inst: SCHEMA[0],
  mode: "easy",
  proDeckTab: "matrix",
  vpTab: "wave",
  famFilter: "all",
  sidebarFam: "all",
  sidebarSearch: "",
  search: "",
  proGroup: "All",
  articIdx: 0,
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
  filterCurve: { cutoff: 0.74, q: 0.38, envAmt: 0.45 },
  lfoCurve: { rate: 0.42, skew: 0.50, depth: 0.18 },
  meters: { pitch: 0.5, vibrato: 0.18, velocity: 0.82, expression: 0.75 },
  mic: { x: 0.5, y: 0.46 },
  masterGain: 0.78,
  wear: { age: 0.18, mech: 0.15, humidity: 0.45, fatigue: 0.12, thermal: 0.20 },
  morph: { x: 0.5, y: 0.5 },
  octave: 4,
  transpose: 0,
  activeNote: 69,
  activeNotes: new Set(),
  // Web MIDI & MIDI Learn state
  midiLearnMode: false,
  midiLearnTarget: null,
  midiMap: {}, // cc -> "param:<id>" or "meter:<key>"
  midiDevices: 0,
  aftertouch: 0,
  // Diegetic extra states
  brassValves: [false, false, false],
  brassMute: 0,
  fluteBore: 0,
  fluteHoles: [true, true, true, false, true, false],
  pianoLid: 0.68,
  drumSelected: "snare",
  bassPickup: 2,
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
function midiToName(m) { return NOTE_NAMES[((m % 12) + 12) % 12] + (Math.floor(m / 12) - 1); }
function midiToFreq(m) { return 440 * Math.pow(2, (m - 69) / 12); }
function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

function mappedCC(spec) {
  if (state.inst.id !== "variflute" || (state.params.borealis_response ?? 1) > 0) return spec.cc;
  return ({flutter:20, growl:21, breath_noise:23, overblow:26, edge:82})[spec.id] ?? spec.cc;
}

function proDefault(pr) {
  if (state.inst.family === "flutes") {
    const value = window.STUDIO_PLUS?.defaults?.[state.inst.id]?.[pr.id];
    if (value !== undefined) return value;
    if (pr.id === "borealis_response") return 1;
    if (["bore_type", "split", "edge"].includes(pr.id)) return 0;
  }
  return pr.bipolar ? 0.5 : 0.35;
}

function initParamsForInstrument(inst) {
  const p = {};
  inst.pro.forEach(pr => { p[pr.id] = proDefault(pr); });
  inst.easy.forEach(e => { p[e.id] = e.default; });
  state.params = p;
  state.fluteBore = Math.min(2, Math.floor((p.bore_type ?? 0) * 3));
  const fm = FAMILY_META[inst.family] || FAMILY_META.strings;
  state.harmonics = [...fm.harmonics];
  state.env = { ...fm.env };
  state.articIdx = 0;
  state.meters.vibrato = p.vibrato_depth !== undefined ? p.vibrato_depth : 0.18;
  state.meters.expression = p.expression !== undefined ? p.expression : (p.dynamics !== undefined ? p.dynamics : 0.75);
  state.mic.x = p.angle !== undefined ? p.angle : 0.5;
  state.mic.y = p.room !== undefined ? (1 - p.room * 0.75) : 0.46;
  state.proGroup = "All";
}

// === AUDIO ENGINE (REAL-TIME RUST WASM AUDIOWORKLET + HTTP /api/render + WEB AUDIO FALLBACK) ===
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
  if (state.inst.id !== "variflute" && spec.cc !== null && spec.cc !== undefined) {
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
  const dbEl = document.getElementById("masterDbReadout");
  if (dbEl) {
    const db = state.masterGain <= 0.01 ? "-∞ dB" : `${(20 * Math.log10(state.masterGain / 0.78)).toFixed(1)} dB`;
    dbEl.textContent = db;
  }
  if (!audioCtx) return;
  const t = audioCtx.currentTime;
  masterGainNode.gain.setTargetAtTime(state.masterGain * 0.45, t, 0.02);
  if (wasmWorkletNode && wasmWorkletNode._outGain) {
    wasmWorkletNode._outGain.gain.setTargetAtTime(clamp(state.masterGain * 1.15, 0.01, 1.8), t, 0.02);
  }
  const lowG = (state.eqBands[0].gain + state.eqBands[1].gain) * 0.5;
  const midG = (state.eqBands[2].gain + state.eqBands[3].gain + state.eqBands[4].gain) * 0.33;
  const hiG  = (state.eqBands[5].gain + state.eqBands[6].gain) * 0.5;
  eqLowNode.gain.setTargetAtTime(lowG, t, 0.03);
  eqMidNode.gain.setTargetAtTime(midG, t, 0.03);
  eqHighNode.gain.setTargetAtTime(hiG, t, 0.03);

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
    const osc = audioCtx.createOscillator(), g = audioCtx.createGain();
    osc.frequency.setValueAtTime(145, t);
    osc.frequency.exponentialRampToValueAtTime(42, t + 0.14);
    g.gain.setValueAtTime(0.95, t);
    g.gain.exponentialRampToValueAtTime(0.001, t + 0.38);
    osc.connect(g); g.connect(eqLowNode); osc.start(t); osc.stop(t + 0.4);
  } else if (piece === "snare") {
    const osc = audioCtx.createOscillator(), og = audioCtx.createGain();
    osc.type = "triangle";
    osc.frequency.setValueAtTime(195 + strikePos * 110, t);
    osc.frequency.exponentialRampToValueAtTime(125, t + 0.11);
    og.gain.setValueAtTime(0.6, t); og.gain.exponentialRampToValueAtTime(0.001, t + 0.18);
    osc.connect(og); og.connect(eqLowNode); osc.start(t); osc.stop(t + 0.2);
    const buf = audioCtx.createBuffer(1, audioCtx.sampleRate * 0.25, audioCtx.sampleRate);
    const d = buf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const noise = audioCtx.createBufferSource(); noise.buffer = buf;
    const hp = audioCtx.createBiquadFilter(); hp.type = "bandpass"; hp.frequency.value = 1400 + strikePos * 2600;
    const ng = audioCtx.createGain();
    ng.gain.setValueAtTime(0.65 * (0.3 + (state.params.snare_wires ?? 0.9) * 0.7), t);
    ng.gain.exponentialRampToValueAtTime(0.001, t + 0.22);
    noise.connect(hp); hp.connect(ng); ng.connect(eqLowNode); noise.start(t);
  } else if (piece === "hihat" || piece === "crash" || piece === "ride") {
    const dur = piece === "hihat" ? (0.07 + (state.params.hihat_open || 0) * 0.38) : (piece === "ride" ? 1.1 : 1.4);
    const buf = audioCtx.createBuffer(1, Math.floor(audioCtx.sampleRate * dur), audioCtx.sampleRate);
    const d = buf.getChannelData(0); for (let i = 0; i < d.length; i++) d[i] = Math.random() * 2 - 1;
    const noise = audioCtx.createBufferSource(); noise.buffer = buf;
    const hp = audioCtx.createBiquadFilter(); hp.type = "highpass";
    hp.frequency.value = piece === "hihat" ? 6800 : (piece === "ride" ? 4200 : 3200);
    const g = audioCtx.createGain(); g.gain.setValueAtTime(0.45, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
    noise.connect(hp); hp.connect(g); g.connect(eqLowNode); noise.start(t);
  } else {
    const baseF = piece === "tom1" ? 165 : (piece === "tom2" ? 128 : 92);
    const osc = audioCtx.createOscillator(), g = audioCtx.createGain();
    osc.frequency.setValueAtTime(baseF * 1.35, t); osc.frequency.exponentialRampToValueAtTime(baseF, t + 0.16);
    g.gain.setValueAtTime(0.75, t); g.gain.exponentialRampToValueAtTime(0.001, t + 0.38);
    osc.connect(g); g.connect(eqLowNode); osc.start(t); osc.stop(t + 0.4);
  }
}

function noteOn(rawMidi, vel = state.meters.velocity) {
  ensureAudio();
  const midi = clamp(rawMidi + state.transpose, 21, 108);
  state.activeNote = midi;
  state.activeNotes.add(midi);
  state.stringExcite = 1.0;
  state.vuLevel = clamp(0.45 + vel * 0.5, 0.2, 0.98);
  highlightKey(midi, true);
  const tag = document.getElementById("scopeNoteTag");
  if (tag && !wasmWorkletReady) tag.textContent = midiToName(midi);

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
  if (activeVoices.has(midi)) noteOff(rawMidi);

  const t = audioCtx.currentTime;
  const pitchBendSemi = (state.meters.pitch - 0.5) * 4;
  const detuneCents = (state.wear.age * 14 + state.wear.thermal * 10) * (Math.random() - 0.5);
  const freq = midiToFreq(midi + pitchBendSemi) * Math.pow(2, detuneCents / 1200);

  const osc = audioCtx.createOscillator();
  osc.setPeriodicWave(buildPeriodicWave());
  osc.frequency.setValueAtTime(freq, t);

  const lfo = audioCtx.createOscillator(), lfoGain = audioCtx.createGain();
  lfo.frequency.value = 5.4;
  lfoGain.gain.value = state.meters.vibrato * freq * 0.018;
  lfo.connect(lfoGain); lfoGain.connect(osc.frequency); lfo.start(t);

  const envGain = audioCtx.createGain();
  const atk = Math.max(0.005, state.env.a * 0.8);
  const dec = Math.max(0.04, state.env.d * 1.1);
  const sus = clamp(state.env.s, 0.02, 1.0);
  const peak = clamp(vel * (0.45 + state.meters.expression * 0.55), 0.08, 0.95);

  envGain.gain.setValueAtTime(0.0001, t);
  envGain.gain.linearRampToValueAtTime(peak, t + atk);
  envGain.gain.exponentialRampToValueAtTime(Math.max(0.001, peak * sus), t + atk + dec);

  osc.connect(envGain); envGain.connect(eqLowNode); osc.start(t);
  activeVoices.set(midi, { osc, lfo, envGain, freq });
}

function noteOff(rawMidi, relVel = 64) {
  const midi = clamp(rawMidi + state.transpose, 21, 108);
  state.activeNotes.delete(midi);
  highlightKey(midi, false);
  if (wasmWorkletReady) {
    sendWasmMsg({ type: "noteOff", note: midi, releaseVelocity: clamp(relVel | 0, 0, 127) });
    return;
  }
  if (rustBridgeOnline) releaseRustVoice(midi);
  const v = activeVoices.get(midi);
  if (!v || !audioCtx) return;
  const t = audioCtx.currentTime;
  const rel = Math.max(0.04, releaseSec + ((state.params.sustain_pedal || 0) * 1.4));
  v.envGain.gain.cancelScheduledValues(t);
  v.envGain.gain.setValueAtTime(Math.max(0.001, v.envGain.gain.value), t);
  v.envGain.gain.exponentialRampToValueAtTime(0.0001, t + rel);
  v.osc.stop(t + rel + 0.03);
  v.lfo.stop(t + rel + 0.03);
  activeVoices.delete(midi);
}

function panicAll() {
  if (wasmWorkletReady) sendWasmMsg({ type: "panic" });
  [...activeVoices.keys()].forEach(m => noteOff(m - state.transpose));
  activeRustVoices.forEach(v => { try { v.src.stop(); } catch (_) {} });
  activeRustVoices.clear();
  state.activeNotes.clear();
  document.querySelectorAll(".key-w.active, .key-b.active").forEach(k => k.classList.remove("active"));
}

// === STUDIO PLATE PROBE (plates/<id>.jpg -> plates/<family>.jpg -> fallback vector) ===
const plateCache = new Map();
function probeImageUrl(url) {
  if (plateCache.has(url)) return plateCache.get(url);
  const p = new Promise(resolve => {
    const img = new Image();
    img.onload = () => resolve(url);
    img.onerror = () => resolve(null);
    img.src = url;
  });
  plateCache.set(url, p);
  return p;
}

let plateReqToken = 0;
async function updateStagePlate(inst) {
  const wrap = document.getElementById("stageSvgWrap");
  const img = document.getElementById("stagePlateImg");
  if (!wrap || !img) return;
  const tok = ++plateReqToken;
  const svgUrl = `svg_plates/${inst.id}.svg`;
  const idUrl = `plates/${inst.id}.jpg`;
  const famUrl = `plates/${inst.family}.jpg`;
  let hit = await probeImageUrl(svgUrl);
  if (!hit) hit = await probeImageUrl(idUrl);
  if (!hit) hit = await probeImageUrl(famUrl);
  if (tok !== plateReqToken) return;
  if (hit) {
    img.src = hit;
    wrap.classList.add("has-plate");
  } else {
    img.removeAttribute("src");
    wrap.classList.remove("has-plate");
  }
}

// === FAMILY-COLORED MINI INSTRUMENT SILHOUETTE SVG ICONS (FOR ALL 61 INSTRUMENTS) ===
function getMiniInstIcon(inst) {
  const fm = FAMILY_META[inst.family] || FAMILY_META.strings;
  const col = fm.accent;
  const id = inst.id;
  const fam = inst.family;
  let paths = "";

  if (fam === "strings") {
    const isCelloBass = id.includes("cello") || id.includes("bass");
    paths = isCelloBass
      ? `<path d="M12 2v5M10 4h4M12 7c-3 0-4 2.2-3.2 4.2.4 1-.2 1.6-1 2.4-1.3 1.3-1.2 4.2 1.2 4.8h6c2.4-.6 2.5-3.5 1.2-4.8-.8-.8-1.4-1.4-1-2.4C16 9.2 15 7 12 7z" fill="${col}" fill-opacity="0.24" stroke="${col}" stroke-width="1.5" stroke-linejoin="round"/><line x1="12" y1="18.4" x2="12" y2="22.5" stroke="${col}" stroke-width="1.6" stroke-linecap="round"/>`
      : `<path d="M12 2.5v4.8M10.4 4h3.2M12 7.3c-2.6 0-3.4 1.8-2.7 3.6.3.8-.2 1.4-.9 2-1.1 1-1 3.7 1.1 4.3h5c2.1-.6 2.2-3.3 1.1-4.3-.7-.6-1.2-1.2-.9-2 .7-1.8-.1-3.6-2.7-3.6z" fill="${col}" fill-opacity="0.24" stroke="${col}" stroke-width="1.5" stroke-linejoin="round"/><line x1="6" y1="16" x2="18" y2="9.5" stroke="${col}" stroke-width="1.2" stroke-linecap="round"/>`;
  } else if (fam === "brass") {
    if (id.includes("trombone")) {
      paths = `<path d="M3 10h13l4-3v6l-4-3M6 10v5h12c1.5 0 1.5-2.5 0-2.5H8" fill="none" stroke="${col}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/>`;
    } else if (id.includes("horn")) {
      paths = `<circle cx="11.5" cy="12" r="5.5" fill="${col}" fill-opacity="0.18" stroke="${col}" stroke-width="1.7"/><circle cx="11.5" cy="12" r="2.2" fill="none" stroke="${col}" stroke-width="1.2"/><path d="M16 14.5l4.5 2.5v-5z" fill="${col}" stroke="${col}" stroke-width="1.2" stroke-linejoin="round"/><path d="M6.5 9L3.5 7" stroke="${col}" stroke-width="1.6" stroke-linecap="round"/>`;
    } else if (id.includes("tuba") || id.includes("euphonium")) {
      paths = `<ellipse cx="11.5" cy="14" rx="5.5" ry="5.5" fill="${col}" fill-opacity="0.2" stroke="${col}" stroke-width="1.7"/><path d="M10 8.5L7.5 3.5h9L14 8.5" fill="${col}" fill-opacity="0.3" stroke="${col}" stroke-width="1.5" stroke-linejoin="round"/><line x1="10" y1="12" x2="10" y2="16" stroke="${col}" stroke-width="1.5"/>`;
    } else {
      paths = `<path d="M3 11.5h13l4.5-3.5v7L16 11.5M8 11.5v4h6v-4" fill="none" stroke="${col}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/><line x1="10" y1="8.2" x2="10" y2="11.5" stroke="${col}" stroke-width="1.4"/><line x1="12.5" y1="8.2" x2="12.5" y2="11.5" stroke="${col}" stroke-width="1.4"/>`;
    }
  } else if (fam === "flutes") {
    paths = id.includes("piccolo")
      ? `<line x1="5" y1="15" x2="19" y2="9" stroke="${col}" stroke-width="2.4" stroke-linecap="round"/><circle cx="8.5" cy="13.5" r="1.1" fill="#070a10"/><circle cx="12" cy="12" r="1.1" fill="#070a10"/><circle cx="15.5" cy="10.5" r="1.1" fill="#070a10"/>`
      : `<line x1="2.5" y1="14.5" x2="21.5" y2="9.5" stroke="${col}" stroke-width="2.5" stroke-linecap="round"/><circle cx="7" cy="13.3" r="1" fill="#070a10"/><circle cx="11" cy="12.2" r="1" fill="#070a10"/><circle cx="14.5" cy="11.3" r="1" fill="#070a10"/><circle cx="18" cy="10.4" r="1" fill="#070a10"/>`;
  } else if (fam === "reeds") {
    if (id.includes("sax")) {
      paths = `<path d="M6 5c2.5 0 3.5 1.5 4 4l1 8c.3 2 2.2 3 4 2.2 1.6-.7 2.5-2.6 2.5-5.2l1.8-1.5" fill="none" stroke="${col}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/><ellipse cx="18.2" cy="12.5" rx="2.3" ry="1.4" transform="rotate(-35 18.2 12.5)" fill="${col}"/>`;
    } else if (id.includes("bassoon")) {
      paths = `<line x1="9.5" y1="4" x2="9.5" y2="20" stroke="${col}" stroke-width="2.2" stroke-linecap="round"/><line x1="13" y1="6.5" x2="13" y2="19" stroke="${col}" stroke-width="2" stroke-linecap="round"/><path d="M9.5 19.5c0 1.4 3.5 1.4 3.5 0M13 6.5c1.5-2 3.2-2 4-1" fill="none" stroke="${col}" stroke-width="1.4" stroke-linecap="round"/>`;
    } else {
      paths = `<line x1="12" y1="3" x2="12" y2="18.5" stroke="${col}" stroke-width="2.2" stroke-linecap="round"/><path d="M10.5 18.5h3l1.5 3h-6z" fill="${col}"/><circle cx="12" cy="9" r="1" fill="#070a10"/><circle cx="12" cy="12.5" r="1" fill="#070a10"/><circle cx="12" cy="15.5" r="1" fill="#070a10"/>`;
    }
  } else if (fam === "pianos") {
    const isGrand = id === "concert_grand" || id === "fortepiano";
    paths = isGrand
      ? `<path d="M4 15V7c0-2 2-3.5 4.5-3.5 2.8 0 3.5 2.5 6 3.5 2.5 1 5.5 1.5 5.5 4.5V15H4z" fill="${col}" fill-opacity="0.25" stroke="${col}" stroke-width="1.5" stroke-linejoin="round"/><rect x="4" y="15" width="16" height="4" rx="1" fill="${col}" fill-opacity="0.65"/><line x1="7.5" y1="15" x2="7.5" y2="17.5" stroke="#070a10" stroke-width="1.1"/><line x1="11" y1="15" x2="11" y2="17.5" stroke="#070a10" stroke-width="1.1"/><line x1="14.5" y1="15" x2="14.5" y2="17.5" stroke="#070a10" stroke-width="1.1"/>`
      : `<rect x="3.5" y="6" width="17" height="12" rx="2" fill="${col}" fill-opacity="0.22" stroke="${col}" stroke-width="1.5"/><rect x="5" y="12.5" width="14" height="4.2" rx="0.8" fill="${col}" fill-opacity="0.7"/><line x1="8" y1="12.5" x2="8" y2="15" stroke="#070a10" stroke-width="1.2"/><line x1="11.5" y1="12.5" x2="11.5" y2="15" stroke="#070a10" stroke-width="1.2"/><line x1="15" y1="12.5" x2="15" y2="15" stroke="#070a10" stroke-width="1.2"/>`;
  } else if (fam === "drums") {
    paths = `<circle cx="12" cy="14" r="5" fill="${col}" fill-opacity="0.25" stroke="${col}" stroke-width="1.6"/><circle cx="7" cy="8.5" r="2.6" fill="${col}" fill-opacity="0.2" stroke="${col}" stroke-width="1.3"/><circle cx="17" cy="8.5" r="2.6" fill="${col}" fill-opacity="0.2" stroke="${col}" stroke-width="1.3"/><line x1="4" y1="6" x2="9.5" y2="6" stroke="${col}" stroke-width="1.4" stroke-linecap="round"/><line x1="14.5" y1="6" x2="20" y2="6" stroke="${col}" stroke-width="1.4" stroke-linecap="round"/>`;
  } else if (fam === "basses") {
    paths = id === "upright"
      ? `<path d="M12 2v5M12 7c-3.2 0-4.2 2.4-3.3 4.4.4 1-.2 1.7-1.1 2.5-1.3 1.3-1.1 4.2 1.4 4.8h6c2.5-.6 2.7-3.5 1.4-4.8-.9-.8-1.5-1.5-1.1-2.5C16.2 9.4 15.2 7 12 7z" fill="${col}" fill-opacity="0.24" stroke="${col}" stroke-width="1.5"/><line x1="12" y1="18.8" x2="12" y2="22.5" stroke="${col}" stroke-width="1.6"/>`
      : `<path d="M16.5 3.5l-6 6M9 10c-2.5-.5-4.5 1-5 3.5-.5 2.8 1.5 5.5 4.2 5.8 2.8.3 5-1.5 5.2-4 .2-1.5-.8-2.3-.4-3.3.3-.8 1.4-1.3 1.4-2.2 0-.8-.8-1-1.5-.6-.9.5-1.8 1.2-3.9.8z" fill="${col}" fill-opacity="0.24" stroke="${col}" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>`;
  } else {
    paths = id.includes("harp")
      ? `<path d="M6.5 20V5c4.5-1 8 2 11.5 1L6.5 20z" fill="${col}" fill-opacity="0.2" stroke="${col}" stroke-width="1.6" stroke-linejoin="round"/><line x1="9.5" y1="6" x2="9.5" y2="16.5" stroke="${col}" stroke-width="1"/><line x1="12.5" y1="6.5" x2="12.5" y2="13.2" stroke="${col}" stroke-width="1"/>`
      : `<path d="M17.5 3.5l-5.5 5.5M10.5 9.2c-2.2-.8-4.2.5-4.6 2.5-.3 1.2.4 2.1.2 2.8-.2.8-1.5 1.5-1.5 3.2 0 2 1.8 3.5 4.1 3.3 2.5-.2 4.3-2 4.3-4.3 0-1.4-.7-2.2-.5-3 .2-.7 1.3-1.4 1.3-2.7 0-1.4-1.3-2.5-3.3-1.8z" fill="${col}" fill-opacity="0.24" stroke="${col}" stroke-width="1.5" stroke-linecap="round"/><circle cx="9.2" cy="15.2" r="1.4" fill="#070a10"/>`;
  }
  return `<svg viewBox="0 0 24 24" width="16" height="16">${paths}</svg>`;
}

// === COLLAPSIBLE 61-INSTRUMENT SIDEBAR RENDERER ===
function renderSidebarFamFilters() {
  const fams = ["all", "strings", "brass", "flutes", "reeds", "freereeds", "organs", "pianos", "mallets", "drums", "basses", "plucked"];
  const wrap = document.getElementById("sidebarFamFilters");
  if (!wrap) return;
  wrap.innerHTML = "";
  fams.forEach(f => {
    const b = document.createElement("button");
    b.className = "sfam-pill" + (state.sidebarFam === f ? " active" : "");
    const dotCol = f === "all" ? "#e2e8f0" : (FAMILY_META[f]?.accent || "#f59e0b");
    b.innerHTML = `<span class="sfam-dot" style="background:${dotCol}"></span><span>${f === "all" ? "All" : f}</span>`;
    b.onclick = () => { state.sidebarFam = f; renderSidebarFamFilters(); renderSidebarList(); };
    wrap.appendChild(b);
  });
}

function renderSidebarList() {
  const list = document.getElementById("sidebarInstList");
  if (!list) return;
  const q = state.sidebarSearch.trim().toLowerCase();
  const filtered = SCHEMA.filter(x =>
    (state.sidebarFam === "all" || x.family === state.sidebarFam) &&
    (!q || x.name.toLowerCase().includes(q) || x.family.includes(q))
  );
  list.innerHTML = "";
  const famsOrder = ["strings", "brass", "flutes", "reeds", "freereeds", "organs", "pianos", "mallets", "drums", "basses", "plucked"];
  famsOrder.forEach(fam => {
    const items = filtered.filter(x => x.family === fam);
    if (!items.length) return;
    const fm = FAMILY_META[fam] || FAMILY_META.strings;
    const hdr = document.createElement("div");
    hdr.className = "sidebar-fam-hdr";
    hdr.innerHTML = `<span style="color:${fm.accent}">${fm.label}</span><span>${items.length}</span>`;
    list.appendChild(hdr);
    items.forEach(inst => {
      const btn = document.createElement("button");
      btn.className = "sinst-row" + (inst.id === state.inst.id ? " active" : "");
      btn.innerHTML = `
        <span class="sinst-ico">${getMiniInstIcon(inst)}</span>
        <span class="sinst-info">
          <span class="sinst-name">${inst.name}</span>
          <span class="sinst-range">${midiToName(inst.range[0])}–${midiToName(inst.range[1])}</span>
        </span>`;
      btn.onclick = () => selectInstrument(inst);
      list.appendChild(btn);
    });
  });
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

  const fm = FAMILY_META[inst.family] || FAMILY_META.strings;
  const rangeStr = `${midiToName(inst.range[0])}–${midiToName(inst.range[1])}`;
  document.getElementById("topInstName").textContent = inst.name;
  document.getElementById("topInstSub").textContent = fm.sub;
  const navExc = document.getElementById("navExciterTitle");
  if (navExc) navExc.textContent = `${fm.exciterTab} · Deep Physical Parameters`;
  const proTag = document.getElementById("proDeckInstTag");
  if (proTag) proTag.textContent = `${inst.pro.length} PARAMS · NRPN / CC`;
  document.getElementById("stageInstTitle").textContent = inst.name;
  document.getElementById("stageFamilyTag").textContent = inst.family.toUpperCase();
  document.getElementById("activeRangeReadout").textContent = `Playable Range: ${rangeStr}`;

  const pLbl = document.getElementById("pressureBarLbl");
  if (pLbl) {
    const pLabels = {
      strings: "BOW ENERGY · RESONANCE",
      brass: "BORE AIR PRESSURE",
      flutes: "AIR-JET VELOCITY",
      reeds: "REED BORE PRESSURE",
      pianos: "HAMMER IMPULSE",
      drums: "SHELL TRANSIENT ENERGY",
      basses: "STRING MAGNETIC FLUX",
      plucked: "PLUCK WAVE ENERGY"
    };
    pLbl.textContent = pLabels[inst.family] || "PHYSICAL ENERGY";
  }

  renderSidebarList();
  renderBrowserList();
  renderDiegeticStage();
  updateStagePlate(inst);
  renderEasyKnobs();
  renderArticPads();
  renderProMatrix();
  renderBodyEqSliders();
  renderKeyboard();
  updateMetersUI();
  updateAudioGlobals();
  drawMicPad();
  drawMorphPad();
  drawProCurves();
}

// === 61-INSTRUMENT SEARCHABLE BROWSER MODAL ===
function renderFamilyFilters() {
  const fams = ["all", "strings", "brass", "flutes", "reeds", "freereeds", "organs", "pianos", "mallets", "drums", "basses", "plucked"];
  const wrap = document.getElementById("famFilters");
  wrap.innerHTML = "";
  fams.forEach(f => {
    const b = document.createElement("button");
    b.className = "fam-pill" + (state.famFilter === f ? " active" : "");
    b.textContent = f === "all" ? "All (61)" : f;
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

  const famsOrder = ["strings", "brass", "flutes", "reeds", "freereeds", "organs", "pianos", "mallets", "drums", "basses", "plucked"];
  famsOrder.forEach(fam => {
    const items = filtered.filter(x => x.family === fam);
    if (!items.length) return;
    const sec = document.createElement("div");
    sec.innerHTML = `<div class="fam-group-title"><span>${fam}</span><span style="color:var(--muted);font-weight:500;">(${items.length})</span></div>`;
    const grid = document.createElement("div");
    grid.className = "fam-group-grid";
    items.forEach(inst => {
      const card = document.createElement("div");
      card.className = "inst-card" + (inst.id === state.inst.id ? " active" : "");
      card.innerHTML = `
        <span class="inst-card-name">${inst.name}</span>
        <span class="inst-card-meta">${midiToName(inst.range[0])}–${midiToName(inst.range[1])} · ${inst.pro.length} params</span>`;
      card.onclick = () => {
        selectInstrument(inst);
        document.getElementById("browserModal").classList.remove("open");
      };
      grid.appendChild(card);
    });
    sec.appendChild(grid);
    list.appendChild(sec);
  });
}

// === PARAMETER SYNC HELPER ===
function setParam(id, val, skipStage = false) {
  const v = clamp(val, 0, 1);
  state.params[id] = v;
  if (id === "bore_type") state.fluteBore = Math.min(2, Math.floor(v * 3));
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
  drawMicPad();
  if (!skipStage) renderDiegeticStage();
}

// === 61-INSTRUMENT ARCHITECTURAL MODEL SPECS ===
const INST_SPECS = {
  // Strings (8)
  solo_violin: { model: "CREMONA SOLO VIOLIN", arch: "SPRUCE ARCHTOP · EBONY BOARD · 14\" SCALE", players: 1, tone: ["#c46a25","#843a10","#3c1605"], stroke: "#e59a4e" },
  solo_viola:  { model: "ALTO SOLO VIOLA", arch: "DEEP AMBER MAPLE · 16.5\" BODY · C3–E6", players: 1, tone: ["#a64818","#6a260a","#2e0e03"], stroke: "#d67d38" },
  solo_cello:  { model: "CONCERT SOLO CELLO", arch: "CHESTNUT ARCHED BODY · STEEL ENDPIN · C2–C6", players: 1, tone: ["#9b3e17","#5d200a","#260a03"], stroke: "#d47135", endpin: true },
  solo_bass:   { model: "ORCHESTRAL DOUBLE BASS", arch: "SLOPED SHOULDERS · BRASS GEAR TUNERS · E1–G4", players: 1, tone: ["#74341c","#461c0d","#1c0904"], stroke: "#b56a44", endpin: true, sloped: true },
  sec_violin:  { model: "FIRST VIOLIN SECTION", arch: "14 PLAYERS · 7 ORCHESTRAL DESKS · DIVISI", players: 14, tone: ["#c46a25","#843a10","#3c1605"], stroke: "#e59a4e" },
  sec_viola:   { model: "VIOLA SECTION", arch: "10 PLAYERS · 5 ORCHESTRAL DESKS · WARM ALTO", players: 10, tone: ["#a64818","#6a260a","#2e0e03"], stroke: "#d67d38" },
  sec_cello:   { model: "CELLO SECTION", arch: "8 PLAYERS · 4 ORCHESTRAL DESKS · ENDPIN RESONANCE", players: 8, tone: ["#9b3e17","#5d200a","#260a03"], stroke: "#d47135", endpin: true },
  sec_bass:    { model: "CONTRABASS SECTION", arch: "6 PLAYERS · 3 DESKS · SLOPED SHOULDERS + ENDPIN", players: 6, tone: ["#74341c","#461c0d","#1c0904"], stroke: "#b56a44", endpin: true, sloped: true },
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
  variflute:  { model: "BOREALIS FLUTE ACOUSTIC MORPH", arch: "MORPHING BORE: CYLINDER / PANPIPE / BAROQUE TRAVERSO", shape: "variflute" },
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

// === GALLERY-GRADE PHOTOREALISTIC STUDIO <defs> SHADER LIBRARY ===
function studioDefs(accent, accent2, extra = "") {
  return `<defs>
    <!-- Studio Lighting, Softbox Specular & Ambient Occlusion Filters -->
    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="3.4" result="b"/>
      <feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="stringGlow" x="-20%" y="-80%" width="140%" height="260%">
      <feGaussianBlur stdDeviation="2.6" result="sb"/>
      <feMerge><feMergeNode in="sb"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>
    <filter id="softStudioShadow" x="-15%" y="-15%" width="135%" height="145%">
      <feDropShadow dx="0" dy="11" stdDeviation="7.5" flood-color="#000000" flood-opacity="0.82"/>
    </filter>

    <!-- Studio Alcove Spotlight, Warm Hardwood Floor & Grounded Shadow -->
    <radialGradient id="glassBezel" cx="50%" cy="4%" r="74%">
      <stop offset="0%" stop-color="${accent}" stop-opacity="0.22"/>
      <stop offset="46%" stop-color="${accent2}" stop-opacity="0.06"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>
    <linearGradient id="studioFloor" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#1e150e" stop-opacity="0.58"/>
      <stop offset="45%" stop-color="#120c08" stop-opacity="0.85"/>
      <stop offset="100%" stop-color="#060403" stop-opacity="0.96"/>
    </linearGradient>
    <radialGradient id="floorShadow" cx="50%" cy="50%" r="50%">
      <stop offset="0%" stop-color="#000000" stop-opacity="0.88"/>
      <stop offset="62%" stop-color="#000000" stop-opacity="0.42"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0"/>
    </radialGradient>

    <!-- Layered Wood, Varnish & Softbox Specular Reflection Shaders -->
    <linearGradient id="woodSpruce" x1="0" y1="0" x2="0.85" y2="1">
      <stop offset="0%" stop-color="#f7dba8"/>
      <stop offset="28%" stop-color="#dca860"/>
      <stop offset="64%" stop-color="#ac7032"/>
      <stop offset="100%" stop-color="#583010"/>
    </linearGradient>
    <linearGradient id="woodMahogany" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#b84d29"/>
      <stop offset="30%" stop-color="#802b14"/>
      <stop offset="70%" stop-color="#4d1609"/>
      <stop offset="100%" stop-color="#220802"/>
    </linearGradient>
    <linearGradient id="woodEbony" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#565e6d"/>
      <stop offset="16%" stop-color="#252933"/>
      <stop offset="50%" stop-color="#111318"/>
      <stop offset="84%" stop-color="#1c2028"/>
      <stop offset="100%" stop-color="#050609"/>
    </linearGradient>
    <radialGradient id="woodSunburst" cx="45%" cy="46%" r="58%">
      <stop offset="0%" stop-color="#fde047"/>
      <stop offset="30%" stop-color="#d97706"/>
      <stop offset="62%" stop-color="#9a2b12"/>
      <stop offset="86%" stop-color="#3b0f06"/>
      <stop offset="100%" stop-color="#120503"/>
    </radialGradient>
    <linearGradient id="woodWalnut" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#9c582d"/>
      <stop offset="45%" stop-color="#623015"/>
      <stop offset="100%" stop-color="#251005"/>
    </linearGradient>
    <linearGradient id="woodMaple" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#fae09e"/>
      <stop offset="34%" stop-color="#d4a455"/>
      <stop offset="72%" stop-color="#986927"/>
      <stop offset="100%" stop-color="#54350d"/>
    </linearGradient>
    <pattern id="woodGrainPattern" width="28" height="7" patternUnits="userSpaceOnUse">
      <line x1="0" y1="1.3" x2="28" y2="1.3" stroke="rgba(255,228,185,0.10)" stroke-width="0.7"/>
      <line x1="0" y1="3.8" x2="28" y2="3.8" stroke="rgba(0,0,0,0.19)" stroke-width="0.95"/>
      <line x1="0" y1="6.0" x2="28" y2="6.0" stroke="rgba(0,0,0,0.10)" stroke-width="0.6"/>
    </pattern>
    <linearGradient id="varnishSheen" x1="0.12" y1="0" x2="0.78" y2="1">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.44"/>
      <stop offset="20%" stop-color="#fff7ed" stop-opacity="0.16"/>
      <stop offset="46%" stop-color="#ffffff" stop-opacity="0"/>
      <stop offset="80%" stop-color="#000000" stop-opacity="0.28"/>
      <stop offset="100%" stop-color="#000000" stop-opacity="0.58"/>
    </linearGradient>
    <linearGradient id="softboxStreak" x1="0" y1="0" x2="1" y2="0.6">
      <stop offset="0%" stop-color="#ffffff" stop-opacity="0.56"/>
      <stop offset="45%" stop-color="#fffbeb" stop-opacity="0.20"/>
      <stop offset="100%" stop-color="#ffffff" stop-opacity="0"/>
    </linearGradient>

    <!-- Photorealistic Metallic & Hardware Shaders -->
    <linearGradient id="brassPolished" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#8a5a10"/>
      <stop offset="16%" stop-color="#f7ce4b"/>
      <stop offset="30%" stop-color="#fffbe0"/>
      <stop offset="52%" stop-color="#d6971a"/>
      <stop offset="82%" stop-color="#7c4a08"/>
      <stop offset="100%" stop-color="#381e02"/>
    </linearGradient>
    <linearGradient id="brassRose" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#7c2d12"/>
      <stop offset="18%" stop-color="#fb923c"/>
      <stop offset="33%" stop-color="#ffedd5"/>
      <stop offset="56%" stop-color="#c2410c"/>
      <stop offset="84%" stop-color="#6b210a"/>
      <stop offset="100%" stop-color="#330e04"/>
    </linearGradient>
    <linearGradient id="brassDark" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#451a03"/>
      <stop offset="22%" stop-color="#b45309"/>
      <stop offset="36%" stop-color="#fde68a"/>
      <stop offset="62%" stop-color="#78350f"/>
      <stop offset="100%" stop-color="#1c0a02"/>
    </linearGradient>
    <linearGradient id="silverChrome" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#64748b"/>
      <stop offset="16%" stop-color="#e2e8f0"/>
      <stop offset="31%" stop-color="#ffffff"/>
      <stop offset="50%" stop-color="#94a3b8"/>
      <stop offset="78%" stop-color="#475569"/>
      <stop offset="100%" stop-color="#1e293b"/>
    </linearGradient>
    <linearGradient id="gunmetal" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="#4b5563"/>
      <stop offset="28%" stop-color="#1f2532"/>
      <stop offset="74%" stop-color="#0f131a"/>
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
    <radialGradient id="bellThroat" cx="36%" cy="48%" r="62%">
      <stop offset="0%" stop-color="#040201"/>
      <stop offset="56%" stop-color="#1c1104"/>
      <stop offset="86%" stop-color="#613e0b"/>
      <stop offset="100%" stop-color="#c4871b"/>
    </radialGradient>
    <radialGradient id="pearlInlay" cx="34%" cy="30%" r="66%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="45%" stop-color="#e2f2f8"/>
      <stop offset="80%" stop-color="#cbd5e1"/>
      <stop offset="100%" stop-color="#94a3b8"/>
    </radialGradient>
    <radialGradient id="drumHead" cx="45%" cy="42%" r="58%">
      <stop offset="0%" stop-color="#faf8f2"/>
      <stop offset="36%" stop-color="#ede7da"/>
      <stop offset="74%" stop-color="#d5ccb8"/>
      <stop offset="93%" stop-color="#a89f8c"/>
      <stop offset="100%" stop-color="#6e675a"/>
    </radialGradient>
    ${extra}
  </defs>`;
}

function studioBackdrop() {
  return `<g class="vec-studio-backdrop" pointer-events="none">
    <!-- Architectural Studio Alcove Walls, Overhead Softbox Cone & Hardwood Floor -->
    <polygon points="180,-10 580,-10 760,235 0,235" fill="url(#glassBezel)"/>
    <path d="M0,186 L760,186 L760,235 L0,235 Z" fill="url(#studioFloor)"/>
    <line x1="0" y1="186" x2="760" y2="186" stroke="rgba(255,255,255,0.08)" stroke-width="1"/>
    <ellipse cx="380" cy="204" rx="325" ry="18" fill="url(#floorShadow)"/>
  </g>`;
}

// === DIEGETIC SVG INSTRUMENT STAGE (STUDIO PLATE LAYER + 61 PHOTOREALISTIC VECTOR MODELS) ===
function renderDiegeticStage() {
  const wrap = document.getElementById("stageSvgContainer") || document.getElementById("stageSvgWrap");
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
    const bowX = 365 + bowPos * 155;
    const isSec = spec.players > 1;
    const isSloped = !!spec.sloped;
    const hasEndpin = !!spec.endpin;
    const [c1, c2, c3] = spec.tone || ["#c46a25","#843a10","#3c1605"];
    const bodyPath = isSloped
      ? "M282,115 C298,64 358,44 418,52 C455,58 466,80 494,80 C528,80 556,22 632,25 C692,28 714,68 714,115 C714,162 692,202 632,205 C556,208 528,150 494,150 C466,150 455,172 418,178 C358,186 298,166 282,115 Z"
      : "M288,115 C288,46 356,22 420,44 C455,56 462,76 492,76 C528,76 552,26 624,30 C690,34 716,74 716,115 C716,156 690,196 624,200 C552,204 528,154 492,154 C462,154 455,174 420,186 C356,208 288,184 288,115 Z";

    quick.innerHTML = `
      ${isSec ? `<span class="stage-tag">${spec.players} PLAYERS</span>` : ""}
      <button class="diegetic-pill ${sordino ? "active" : ""}" id="qSordino">Sordino ${sordino ? "ON" : "OFF"}</button>
      <span class="stage-tag">${bowPos < 0.35 ? "Sul Tasto" : (bowPos > 0.65 ? "Sul Ponticello" : "Ordinario")} · ${Math.round(bowPos*100)}%</span>
    `;
    document.getElementById("qSordino").onclick = () => setParam("sordino", sordino ? 0 : 1);

    const ghostLayers = isSec ? `
      <g opacity="0.22" transform="translate(-22,-16) scale(0.94)">
        <path d="${bodyPath}" fill="${c2}" stroke="${spec.stroke}" stroke-width="1.4"/>
        <rect x="68" y="104" width="230" height="20" rx="4" fill="#2a160c"/>
      </g>
      <g opacity="0.40" transform="translate(-11,-8) scale(0.97)">
        <path d="${bodyPath}" fill="${c2}" stroke="${spec.stroke}" stroke-width="1.5"/>
        <rect x="68" y="104" width="230" height="20" rx="4" fill="#321b0f"/>
      </g>` : "";

    wrap.innerHTML = `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2, `
          <radialGradient id="vWood" cx="42%" cy="35%" r="68%">
            <stop offset="0%" stop-color="${c1}"/><stop offset="46%" stop-color="${c2}"/><stop offset="86%" stop-color="${c3}"/><stop offset="100%" stop-color="#140602"/>
          </radialGradient>
          <linearGradient id="mapleNeck" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stop-color="#ddb07a"/><stop offset="45%" stop-color="#945828"/><stop offset="100%" stop-color="#3b1d0a"/>
          </linearGradient>
        `)}
        ${studioBackdrop()}
        <g class="vec-instrument-body">${ghostLayers}</g>
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">
          ${hasEndpin ? `
            <rect x="708" y="108" width="12" height="14" rx="2" fill="url(#woodEbony)" stroke="#475569" stroke-width="1"/>
            <line x1="718" y1="115" x2="754" y2="115" stroke="url(#silverChrome)" stroke-width="4.4" stroke-linecap="round"/>
            <circle cx="754" cy="115" r="4.4" fill="#1e293b" stroke="#64748b" stroke-width="1"/>
          ` : ""}
          <!-- Sculpted Body + Flame Grain + Glossy Varnish Sheen + Double Purfling -->
          <path d="${bodyPath}" fill="url(#vWood)" stroke="${spec.stroke}" stroke-width="2.5"/>
          <path d="${bodyPath}" fill="url(#woodGrainPattern)" opacity="0.88"/>
          <path d="${bodyPath}" fill="url(#varnishSheen)"/>
          <path d="${bodyPath}" transform="translate(12,3.4) scale(0.972)" fill="none" stroke="rgba(16,5,1,0.75)" stroke-width="1.9"/>
          <path d="${bodyPath}" transform="translate(14.5,4.4) scale(0.966)" fill="none" stroke="rgba(255,228,185,0.34)" stroke-width="1"/>
          <!-- Softbox Archtop Specular Highlight Streak -->
          <path d="M342,74 C402,52 452,72 492,82 C544,68 624,44 676,72" fill="none" stroke="url(#softboxStreak)" stroke-width="6.5" stroke-linecap="round"/>
          <!-- Recessed Carved f-Holes with Inner Wood Bevel -->
          <g>
            <path d="M472,68 C488,58 518,60 538,76 C527,82 500,74 478,82 Z" fill="#090301" stroke="rgba(255,204,136,0.28)" stroke-width="0.9"/>
            <circle cx="473" cy="75" r="4.5" fill="#070201"/>
            <circle cx="536" cy="76" r="3.6" fill="#070201"/>
            <path d="M472,162 C488,172 518,170 538,154 C527,148 500,156 478,148 Z" fill="#090301" stroke="rgba(255,204,136,0.28)" stroke-width="0.9"/>
            <circle cx="473" cy="155" r="4.5" fill="#070201"/>
            <circle cx="536" cy="154" r="3.6" fill="#070201"/>
          </g>
          <!-- Flamed Maple Neck, Pegbox & Carved Scroll -->
          <rect x="68" y="104" width="234" height="22" rx="4" fill="url(#mapleNeck)" stroke="#5a3822" stroke-width="1"/>
          <rect x="67" y="107" width="38" height="16" rx="3" fill="#180b04" stroke="#7c4620" stroke-width="1"/>
          <circle cx="50" cy="115" r="${isSloped ? 19 : 16}" fill="url(#vWood)" stroke="${spec.stroke}" stroke-width="2.1"/>
          <path d="M50,105 A10,10 0 1,1 42,118 A5.5,5.5 0 1,1 50,112" fill="none" stroke="rgba(255,222,175,0.52)" stroke-width="1.7"/>
          ${isSloped
            ? [90,102,128,140].map((gy,i) => `<line x1="${67+(i%2)*14}" y1="${gy}" x2="${67+(i%2)*14}" y2="115" stroke="url(#brassPolished)" stroke-width="2.2"/><circle cx="${67 + (i%2)*14}" cy="${gy}" r="5" fill="url(#brassPolished)" stroke="#451a03" stroke-width="1"/>`).join("")
            : [92,101,129,138].map((py,i) => `<line x1="${73+(i%2)*15}" y1="${py}" x2="${73+(i%2)*15}" y2="115" stroke="#1c1917" stroke-width="2.5"/><ellipse cx="${73+(i%2)*15}" cy="${py}" rx="5.2" ry="3.4" fill="url(#woodEbony)" stroke="#52525b" stroke-width="0.9"/>`).join("")}
          <!-- Tapered Ebony Fingerboard + Nut -->
          <polygon points="102,106 416,97 416,133 102,124" fill="url(#woodEbony)" stroke="#2c3340" stroke-width="1"/>
          <line x1="106" y1="108" x2="412" y2="100" stroke="rgba(255,255,255,0.16)" stroke-width="1.4"/>
          <rect x="100" y="105" width="4" height="20" rx="1" fill="#09090b" stroke="#64748b" stroke-width="0.6"/>
          <!-- Ebony Tailpiece with 4 Metallic Fine-Tuners + Saddle -->
          <polygon points="568,101 684,108 684,122 568,129" fill="url(#woodEbony)" stroke="#333a47" stroke-width="1"/>
          ${[106,112,118,124].map(ty => `<circle cx="578" cy="${ty}" r="2.4" fill="url(#brassPolished)" stroke="#1c1917" stroke-width="0.6"/>`).join("")}
          <rect x="684" y="111" width="8" height="8" rx="2" fill="#09090b" stroke="#64748b" stroke-width="0.8"/>
          ${!hasEndpin ? `<ellipse cx="652" cy="162" rx="30" ry="14" fill="url(#woodEbony)" stroke="#475569" stroke-width="1.2"/><ellipse cx="649" cy="160" rx="22" ry="8.5" fill="none" stroke="rgba(255,255,255,0.14)" stroke-width="1"/>` : ""}
          <!-- Wound Strings with Live Vibration Glow -->
          <line x1="102" y1="109" x2="576" y2="106" stroke="#e2e8f0" stroke-width="${isSloped ? 2.5 : 1.15}" opacity="0.85"/>
          <line x1="102" y1="113" x2="576" y2="112" stroke="${accent}" stroke-width="${isSloped ? 3.2 : 2.2}" filter="url(#stringGlow)"/>
          <line x1="102" y1="117" x2="576" y2="118" stroke="${accent2}" stroke-width="${isSloped ? 2.7 : 1.8}" opacity="0.94"/>
          <line x1="102" y1="121" x2="576" y2="124" stroke="#94a3b8" stroke-width="${isSloped ? 2.3 : 1.35}" opacity="0.82"/>
          <!-- Carved Maple Bridge (Vector Body Part) -->
          <rect x="526" y="88" width="14" height="54" rx="3" fill="${sordino ? accent : 'url(#woodMaple)'}" stroke="${sordino ? '#fff' : '#6e4f28'}" stroke-width="1.4"/>
          <circle cx="533" cy="103" r="2.3" fill="#291205" opacity="0.65"/>
          <circle cx="533" cy="127" r="2.3" fill="#291205" opacity="0.65"/>
        </g>
        <!-- Diegetic Bridge / Sordino Interactive HUD Overlay (Always Visible Over Plate & Vector) -->
        <g id="svgBridge" style="cursor:pointer;">
          <rect x="522" y="86" width="22" height="58" rx="4" fill="${sordino ? 'rgba(245,158,11,0.28)' : 'transparent'}" stroke="${sordino ? accent : 'rgba(255,255,255,0.28)'}" stroke-width="${sordino ? 2 : 1}" stroke-dasharray="${sordino ? '' : '3 2'}" ${sordino ? 'filter="url(#glow)"' : ''}/>
          <text x="533" y="160" text-anchor="middle" fill="${sordino ? accent2 : '#cbd5e1'}" font-size="8.8" font-family="monospace" font-weight="bold">${sordino ? 'SORDINO ON' : 'SORDINO'}</text>
        </g>
        <!-- Diegetic Bow Track Guide (Sul Tasto ↔ Sul Ponticello) -->
        <rect x="358" y="15" width="170" height="12" rx="6" fill="rgba(7,10,16,0.75)" stroke="rgba(255,255,255,0.14)" stroke-width="1"/>
        <text x="348" y="24" text-anchor="end" fill="#cbd5e1" font-size="9" font-family="sans-serif" font-weight="600">Sul Tasto</text>
        <text x="538" y="24" text-anchor="start" fill="#cbd5e1" font-size="9" font-family="sans-serif" font-weight="600">Sul Ponticello</text>
        <!-- Pernambuco Bow with Horsehair Ribbon, Silver Winding & Frog -->
        <g id="svgBow" style="cursor:ew-resize;">
          <line x1="${bowX}" y1="21" x2="${bowX}" y2="206" stroke="#7c2d12" stroke-width="4.6" stroke-linecap="round"/>
          <line x1="${bowX}" y1="21" x2="${bowX}" y2="206" stroke="${accent}" stroke-width="2.3" filter="url(#glow)" opacity="0.92"/>
          <line x1="${bowX+4.8}" y1="27" x2="${bowX+4.8}" y2="196" stroke="#f8fafc" stroke-width="2.1" opacity="0.92"/>
          <polygon points="${bowX-2},19 ${bowX+7},25 ${bowX-1},27" fill="#fef3c7" stroke="#451a03" stroke-width="0.8"/>
          <rect x="${bowX-2.5}" y="174" width="5" height="14" rx="1" fill="url(#silverChrome)"/>
          <rect x="${bowX-4}" y="190" width="12" height="18" rx="2.5" fill="url(#woodEbony)" stroke="${accent}" stroke-width="1.4"/>
          <circle cx="${bowX+2}" cy="199" r="2.8" fill="url(#pearlInlay)"/>
          <rect x="${bowX-2.5}" y="208" width="5" height="6" rx="1.5" fill="url(#silverChrome)"/>
          <circle cx="${bowX}" cy="21" r="7" fill="${accent2}" stroke="#080a0f" stroke-width="2" filter="url(#glow)"/>
        </g>
      </svg>`;
    document.getElementById("svgBridge").onclick = () => setParam("sordino", sordino ? 0 : 1);
    bindSvgHorizontalDrag("diegeticSvg", "svgBow", 365, 520, v => setParam("bow_position", v));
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

    const ringR = 17 + expr * 22;
    const muteColors = ["rgba(255,255,255,0.16)", "#38bdf8", "#a855f7", "#f59e0b"];
    const fin = spec.finish || "gold";
    const metUrl = fin === "silver" ? "url(#silverChrome)" : (fin === "rose" ? "url(#brassRose)" : (fin === "dark" ? "url(#brassDark)" : "url(#brassPolished)"));
    const strokeCol = fin === "silver" ? "#f1f5f9" : (fin === "rose" ? "#fdba74" : "#fef08a");

    let bodySvg = "";
    let bellX = 656, bellY = 114, airX = 96, airY = 114;

    if (spec.shape === "trombone") {
      const sLen = spec.compact ? 470 : (spec.double ? 655 : 595);
      bellX = 515; bellY = 78; airX = 96; airY = 134;
      bodySvg = `
        <path d="M180,134 L180,82 C180,72 195,72 215,72 L455,72" fill="none" stroke="${metUrl}" stroke-width="13" stroke-linecap="round"/>
        <path d="M182,78 C188,69 205,68 218,68 L452,68" fill="none" stroke="rgba(255,255,255,0.52)" stroke-width="1.8" stroke-linecap="round"/>
        <path d="M112,134 L${sLen},134 C${sLen+22},134 ${sLen+22},162 ${sLen},162 L210,162 C188,162 180,151 180,134" fill="none" stroke="${metUrl}" stroke-width="11" stroke-linecap="round"/>
        <line x1="120" y1="132" x2="${sLen-10}" y2="132" stroke="url(#silverChrome)" stroke-width="2.6" opacity="0.85"/>
        <line x1="255" y1="130" x2="255" y2="166" stroke="url(#silverChrome)" stroke-width="5.5" stroke-linecap="round"/>
        <line x1="365" y1="131" x2="365" y2="165" stroke="url(#silverChrome)" stroke-width="4.5" stroke-linecap="round"/>
        <circle cx="${sLen+19}" cy="148" r="4.5" fill="#18181b" stroke="#64748b"/>
        <line x1="${sLen+8}" y1="166" x2="${sLen+20}" y2="170" stroke="url(#silverChrome)" stroke-width="2"/>
        ${spec.rotors >= 1 ? `<path d="M240,77 C285,34 355,34 370,72" fill="none" stroke="${metUrl}" stroke-width="9"/><circle cx="240" cy="92" r="15.5" fill="url(#gunmetal)" stroke="${accent}" stroke-width="2.4" filter="url(#glow)"/><text x="240" y="95" text-anchor="middle" fill="#fff" font-size="8" font-family="monospace" font-weight="bold">F</text>` : ""}
        ${spec.rotors >= 2 ? `<path d="M282,86 C315,24 405,24 418,72" fill="none" stroke="${metUrl}" stroke-width="8"/><circle cx="282" cy="100" r="14.5" fill="url(#gunmetal)" stroke="${accent2}" stroke-width="2.4" filter="url(#glow)"/><text x="282" y="103" text-anchor="middle" fill="#fff" font-size="7.5" font-family="monospace" font-weight="bold">Gb</text>` : ""}
        <path d="M430,66 C468,66 492,48 515,26 L515,128 C492,106 468,80 430,80 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.4"/>
        <path d="M442,70 C474,68 494,52 511,36" fill="none" stroke="rgba(255,255,255,0.58)" stroke-width="2.5" stroke-linecap="round"/>
        <ellipse cx="515" cy="77" rx="13" ry="51" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.4"/>
        <polygon points="80,125 114,130 114,138 80,143" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
      `;
    } else if (spec.shape === "horn") {
      bellX = 568; bellY = 148; airX = 165; airY = 76;
      bodySvg = `
        <path d="M180,76 C225,76 260,84 292,114" fill="none" stroke="${metUrl}" stroke-width="9" stroke-linecap="round"/>
        <circle cx="385" cy="116" r="78" fill="none" stroke="${metUrl}" stroke-width="16"/>
        <circle cx="385" cy="116" r="78" fill="none" stroke="rgba(255,255,255,0.34)" stroke-width="2.2" stroke-dasharray="60 120"/>
        ${spec.dbl
          ? `<circle cx="385" cy="116" r="57" fill="none" stroke="${metUrl}" stroke-width="10.5"/><circle cx="385" cy="116" r="42" fill="none" stroke="url(#silverChrome)" stroke-width="4.2" opacity="0.78"/>`
          : `<circle cx="385" cy="116" r="59" fill="none" stroke="${metUrl}" stroke-width="7" opacity="0.88"/>`}
        <line x1="312" y1="94" x2="458" y2="138" stroke="url(#silverChrome)" stroke-width="2.6" opacity="0.6"/>
        ${[0,1,2].map(i => `<g class="brass-valve" data-v="${i}" style="cursor:pointer;">
          <circle cx="${348 + i*36}" cy="116" r="14" fill="${state.brassValves[i] ? accent : 'url(#gunmetal)'}" stroke="${strokeCol}" stroke-width="2" ${state.brassValves[i] ? 'filter="url(#glow)"' : ''}/>
          <circle cx="${348 + i*36}" cy="116" r="8.2" fill="url(#silverChrome)" opacity="${state.brassValves[i] ? 0.5 : 0.25}"/>
          <text x="${348 + i*36}" y="119" text-anchor="middle" fill="#fff" font-size="8" font-family="monospace" font-weight="bold">R${i+1}</text>
        </g>`).join("")}
        <path d="M448,142 C495,147 532,128 568,96 L568,200 C532,168 495,157 448,157 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.5"/>
        <path d="M460,147 C502,145 536,128 562,106" fill="none" stroke="rgba(255,255,255,0.52)" stroke-width="2.4" stroke-linecap="round"/>
        <ellipse cx="568" cy="148" rx="15.5" ry="52" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.4"/>
        <polygon points="152,69 182,73 182,79 152,83" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
      `;
    } else if (spec.shape === "euph" || spec.shape === "tuba") {
      const mega = !!spec.mega;
      const wScale = spec.shape === "euph" ? 0.86 : (mega ? 1.18 : 1.02);
      bellX = 435; bellY = 36; airX = 225; airY = 116;
      bodySvg = `
        <ellipse cx="385" cy="132" rx="${Math.round(78*wScale)}" ry="70" fill="none" stroke="${metUrl}" stroke-width="${mega ? 28 : 22}"/>
        <ellipse cx="385" cy="132" rx="${Math.round(46*wScale)}" ry="45" fill="none" stroke="${metUrl}" stroke-width="${mega ? 17 : 13}"/>
        <path d="M410,96 C410,62 394,42 364,26 L506,26 C476,42 460,62 460,96 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.8"/>
        <path d="M418,90 C418,62 404,44 382,32" fill="none" stroke="rgba(255,255,255,0.5)" stroke-width="2.8" stroke-linecap="round"/>
        <ellipse cx="435" cy="26" rx="${mega ? 75 : 65}" ry="12" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.3"/>
        <path d="M238,116 C272,116 290,122 320,126" fill="none" stroke="${metUrl}" stroke-width="9"/>
        ${[0,1,2].map(i => `<g class="brass-valve" data-v="${i}" style="cursor:pointer;">
          <rect x="${338 + i*26}" y="104" width="19" height="48" rx="4" fill="url(#gunmetal)" stroke="${strokeCol}" stroke-width="1.4"/>
          <rect x="${341 + i*26}" y="106" width="13" height="5" rx="1" fill="url(#silverChrome)"/>
          <circle cx="${347.5 + i*26}" cy="${state.brassValves[i] ? 109 : 100}" r="7.4" fill="${state.brassValves[i] ? accent : 'url(#pearlInlay)'}" stroke="#475569" stroke-width="1" ${state.brassValves[i] ? 'filter="url(#glow)"' : ''}/>
        </g>`).join("")}
        <polygon points="210,108 240,113 240,119 210,124" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
      `;
    } else {
      const isPicc = spec.shape === "piccolo_tpt";
      const isFlug = spec.shape === "flugel";
      const vCount = spec.valves || 3;
      const startX = isPicc ? 185 : 112;
      const bellStart = isPicc ? 485 : 530;
      bellX = isPicc ? 595 : 656;
      airX = startX - 18;
      const bellHalf = isFlug ? 84 : (isPicc ? 54 : 68);
      bodySvg = `
        <polygon points="${startX-32},105 ${startX},110 ${startX},118 ${startX-32},123" fill="url(#silverChrome)" stroke="#475569" stroke-width="1"/>
        <rect x="${startX-6}" y="109" width="8" height="10" rx="1.5" fill="url(#silverChrome)"/>
        <rect x="${startX}" y="108" width="${bellStart - startX + 14}" height="${isFlug ? 14 : 11}" rx="5" fill="${metUrl}" stroke="#4a3508" stroke-width="0.9"/>
        <line x1="${startX+8}" y1="111" x2="${bellStart}" y2="111" stroke="rgba(255,255,255,0.55)" stroke-width="1.8"/>
        <path d="M${startX+90},119 L${startX+90},158 C${startX+90},172 ${startX+110},172 ${startX+125},172 L${bellStart-65},172 C${bellStart-45},172 ${bellStart-35},160 ${bellStart-35},148 L${bellStart-35},119"
          fill="none" stroke="${metUrl}" stroke-width="${isFlug ? 14 : 12}" stroke-linecap="round"/>
        <circle cx="${bellStart-55}" cy="182" r="8" fill="none" stroke="${metUrl}" stroke-width="3.2"/>
        <line x1="${bellStart-40}" y1="170" x2="${bellStart-26}" y2="177" stroke="url(#silverChrome)" stroke-width="2"/>
        ${Array.from({length: vCount}, (_, i) => {
          const x = (isPicc ? 285 : 315) + i * 34;
          const down = state.brassValves[i % 3];
          const yOff = down ? 11 : 0;
          return `<g class="brass-valve" data-v="${i % 3}" style="cursor:pointer;">
            <rect x="${x}" y="86" width="22" height="74" rx="4" fill="url(#gunmetal)" stroke="${strokeCol}" stroke-width="1.5"/>
            <rect x="${x-1}" y="84" width="24" height="6" rx="2" fill="url(#silverChrome)"/>
            <rect x="${x-1}" y="156" width="24" height="6" rx="2" fill="url(#silverChrome)"/>
            <rect x="${x+6}" y="${62 + yOff}" width="10" height="22" rx="2" fill="url(#silverChrome)"/>
            <ellipse cx="${x+11}" cy="${60 + yOff}" rx="10" ry="4.4" fill="${down ? accent : 'url(#pearlInlay)'}" stroke="#64748b" stroke-width="0.9" ${down ? 'filter="url(#glow)"' : ''}/>
            <text x="${x+11}" y="178" text-anchor="middle" fill="${down ? accent : '#8b9bb6'}" font-size="8.5" font-family="monospace">V${i+1}</text>
          </g>`;
        }).join("")}
        <path d="M${bellStart},108 C${bellStart+55},108 ${bellX-32},${114-bellHalf*0.46} ${bellX},${114-bellHalf} L${bellX},${114+bellHalf} C${bellX-32},${114+bellHalf*0.46} ${bellStart+55},119 ${bellStart},119 Z" fill="${metUrl}" stroke="${strokeCol}" stroke-width="1.5"/>
        <path d="M${bellStart+16},111 C${bellStart+62},109 ${bellX-34},${114-bellHalf*0.38} ${bellX-8},${114-bellHalf*0.78}" fill="none" stroke="rgba(255,255,255,0.6)" stroke-width="2.8" stroke-linecap="round"/>
        <ellipse cx="${bellX}" cy="114" rx="15" ry="${bellHalf}" fill="url(#bellThroat)" stroke="${strokeCol}" stroke-width="2.4"/>
      `;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g id="svgAirflow" style="cursor:ns-resize;">
          <circle cx="${airX}" cy="${airY}" r="${ringR}" fill="rgba(var(--accent-rgb),0.14)" stroke="${accent}" stroke-width="2.4" stroke-dasharray="6 4" filter="url(#glow)"/>
          <text x="${airX}" y="${airY + 56}" text-anchor="middle" fill="${accent2}" font-size="8.8" font-family="monospace" font-weight="bold">AIRFLOW ${Math.round(expr*100)}%</text>
        </g>
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">${bodySvg}</g>
        <g id="svgBellMute" style="cursor:pointer;">
          <path d="M${bellX+22},${bellY-56} A62,62 0 0,1 ${bellX+22},${bellY+56}" fill="none" stroke="${muteColors[state.brassMute]}" stroke-width="3.2" stroke-linecap="round" filter="url(#glow)"/>
          ${state.brassMute > 0 ? `<polygon points="${bellX-12},${bellY} ${bellX+26},${bellY-18} ${bellX+26},${bellY+18}" fill="${muteColors[state.brassMute]}" opacity="0.78" stroke="#fff" stroke-width="1.2"/>` : ''}
          <text x="${Math.min(684, bellX+12)}" y="${Math.min(218, bellY + 66)}" text-anchor="middle" fill="${accent2}" font-size="9" font-family="monospace" font-weight="bold">MUTE: ${mutes[state.brassMute].toUpperCase()}</text>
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
    bindSvgVerticalDrag("diegeticSvg", "svgAirflow", 35, 185, v => setParam("expression", v));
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
        setParam("bore_type", idx / 2, true);
        if (idx === 1) state.harmonics = state.harmonics.map((h, i) => i % 2 === 1 ? h * 0.25 : h);
        else state.harmonics = [...FAMILY_META.flutes.harmonics];
        renderDiegeticStage();
      };
      quick.appendChild(b);
    });
    const jetAngle = Math.round(24 + breath * 36);
    const fShape = spec.shape || "c_flute";
    const isPicc = fShape === "piccolo";
    const isBassF = fShape === "bass_flute";
    const isPanpipe = fShape === "variflute" && state.fluteBore === 1;
    const isTraverso = fShape === "variflute" && state.fluteBore === 2;
    const tubeFill = isPicc ? "url(#woodEbony)" : (isTraverso ? "url(#woodMaple)" : "url(#silverChrome)");
    const tubeX = isPicc ? 195 : (fShape === "alto_flute" ? 60 : 88);
    const tubeW = isPicc ? 375 : (fShape === "alto_flute" ? 640 : 596);
    const tubeH = fShape === "alto_flute" || isBassF ? 30 : (isPicc ? 18 : 24);

    wrap.innerHTML = `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">
        ${isPanpipe ? `
          ${Array.from({length: 10}, (_, i) => {
            const px = 210 + i * 36;
            const ph = 148 - i * 8;
            return `<rect x="${px}" y="${188-ph}" width="26" height="${ph}" rx="5" fill="url(#woodMaple)" stroke="#fde68a" stroke-width="1.2"/>
              <rect x="${px+4}" y="${190-ph}" width="4.5" height="${ph-4}" rx="2" fill="rgba(255,255,255,0.32)"/>
              <ellipse cx="${px+13}" cy="${188-ph+3}" rx="10" ry="3.4" fill="#1c0f04"/>`;
          }).join("")}
          <rect x="200" y="106" width="382" height="22" rx="4" fill="url(#woodMahogany)" stroke="#d97706" stroke-width="1.5"/>
        ` : `
          ${isBassF ? `<path d="M162,72 L225,72 C254,72 254,114 225,114 L182,114" fill="none" stroke="url(#silverChrome)" stroke-width="25" stroke-linecap="round"/>
            <path d="M166,65 L224,65 C244,65 244,107 224,107" fill="none" stroke="rgba(255,255,255,0.62)" stroke-width="2.4" stroke-linecap="round"/>` : ""}
          <rect x="${tubeX}" y="${114 - tubeH/2}" width="${tubeW}" height="${tubeH}" rx="${tubeH/2}" fill="${tubeFill}" stroke="${isPicc ? '#52525b' : '#f1f5f9'}" stroke-width="1.3"/>
          <line x1="${tubeX+16}" y1="${114 - tubeH/2 + 4.5}" x2="${tubeX+tubeW-16}" y2="${114 - tubeH/2 + 4.5}" stroke="rgba(255,255,255,0.65)" stroke-width="2.6" stroke-linecap="round"/>
          <rect x="${tubeX-8}" y="${114 - tubeH/2 + 2}" width="10" height="${tubeH-4}" rx="3" fill="url(#silverChrome)" stroke="#64748b"/>
          <rect x="${tubeX+134}" y="${114 - tubeH/2 - 3}" width="12" height="${tubeH+6}" rx="2" fill="url(#silverChrome)" stroke="#475569"/>
          <rect x="${tubeX+tubeW-120}" y="${114 - tubeH/2 - 3}" width="12" height="${tubeH+6}" rx="2" fill="url(#silverChrome)" stroke="#475569"/>
          <line x1="${tubeX+158}" y1="${114 - tubeH/2 - 7}" x2="${tubeX+tubeW-32}" y2="${114 - tubeH/2 - 7}" stroke="url(#silverChrome)" stroke-width="3.2" stroke-linecap="round"/>
          <path d="M${tubeX+90},114 Q${tubeX+165},${90 - breath*16} ${tubeX+240},114 T${tubeX+390},114 T${tubeX+tubeW-20},114" fill="none" stroke="${accent}" stroke-width="1.8" opacity="0.7" filter="url(#glow)"/>
        `}
        </g>
        <g id="svgEmbouchure" style="cursor:ns-resize;">
          <circle cx="${isBassF ? 162 : tubeX+68}" cy="${isBassF ? 72 : 114}" r="34" fill="rgba(34,211,238,0.12)" stroke="${accent}" stroke-width="2.2" stroke-dasharray="6 4" filter="url(#glow)"/>
          <ellipse cx="${isBassF ? 162 : tubeX+68}" cy="${isBassF ? 72 : 114}" rx="18" ry="10.5" fill="url(#silverChrome)" stroke="#475569" stroke-width="1.2"/>
          <ellipse cx="${isBassF ? 162 : tubeX+68}" cy="${isBassF ? 72 : 114}" rx="9.5" ry="5.8" fill="#05080f" stroke="#e2e8f0" stroke-width="1"/>
          <text x="${isBassF ? 162 : tubeX+68}" y="${isBassF ? 28 : 66}" text-anchor="middle" fill="${accent2}" font-size="14" font-family="sans-serif" font-weight="800">${jetAngle}°</text>
          <text x="${isBassF ? 162 : tubeX+68}" y="${isBassF ? 124 : 168}" text-anchor="middle" fill="#cbd5e1" font-size="8.5" font-family="monospace">JET ANGLE / OVERBLOW</text>
        </g>
        ${!isPanpipe ? state.fluteHoles.map((lit, i) => {
          const cx = (isPicc ? 310 : 292) + i * (isPicc ? 36 : 46);
          return `<g class="flute-hole" data-h="${i}" style="cursor:pointer;">
            <line x1="${cx}" y1="${114 - tubeH/2 - 7}" x2="${cx}" y2="${114 - (isPicc ? 9 : 13)}" stroke="#cbd5e1" stroke-width="2.2"/>
            <circle cx="${cx}" cy="114" r="${isPicc ? 10 : 13}" fill="${lit ? accent : 'url(#silverChrome)'}" fill-opacity="${lit ? 0.42 : 0.94}" stroke="${lit ? accent2 : '#f8fafc'}" stroke-width="2" ${lit ? 'filter="url(#glow)"' : ''}/>
            <circle cx="${cx}" cy="114" r="${isPicc ? 4.8 : 6.2}" fill="${lit ? '#ffffff' : '#090d14'}" stroke="#475569" stroke-width="0.9"/>
            <text x="${cx}" y="154" text-anchor="middle" fill="${lit ? accent2 : '#64748b'}" font-size="8.5" font-family="monospace">H${i+1}</text>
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
    bindSvgVerticalDrag("diegeticSvg", "svgEmbouchure", 35, 185, v => setParam("breath_noise", v));
  }

  // ==================== 4. REEDS (11 DISTINCT MODELS) ====================
  else if (fam === "reeds") {
    const subtone = p.growl !== undefined ? p.growl : (p.subtone || 0.3);
    const formant = p.formant_shift !== undefined ? p.formant_shift : 0.5;
    quick.innerHTML = `
      <span class="stage-tag">Reed Bite: ${Math.round(subtone*100)}%</span>
      <span class="stage-tag" style="color:${accent2};border-color:${accent2};">Formant Halo: ${Math.round((formant-0.5)*100)}%</span>
    `;
    const haloR = 24 + formant * 26;
    const rShape = spec.shape || "alto_sax";
    let reedBody = "", mX = 115, mY = 114, bX = 645, bY = 114;

    if (rShape === "clarinet") {
      const cLen = spec.compact ? 385 : 515;
      mX = spec.compact ? 182 : 118; bX = mX + cLen + 25;
      reedBody = `
        <rect x="${mX+18}" y="102" width="${cLen}" height="24" rx="4" fill="url(#woodEbony)" stroke="#52525b" stroke-width="1.3"/>
        <line x1="${mX+24}" y1="106" x2="${mX+cLen+10}" y2="106" stroke="rgba(255,255,255,0.26)" stroke-width="2"/>
        <rect x="${mX+54}" y="100" width="8" height="28" rx="1.5" fill="url(#silverChrome)"/>
        <rect x="${mX+cLen*0.52}" y="100" width="8" height="28" rx="1.5" fill="url(#silverChrome)"/>
        <line x1="${mX+72}" y1="96" x2="${mX+cLen-18}" y2="96" stroke="url(#silverChrome)" stroke-width="2.6"/>
        <path d="M${mX+cLen+10},102 L${bX+18},86 L${bX+18},142 L${mX+cLen+10},126 Z" fill="url(#woodEbony)" stroke="#e2e8f0" stroke-width="1.5"/>
        <ellipse cx="${bX+18}" cy="114" rx="6.5" ry="28" fill="url(#bellThroat)" stroke="url(#silverChrome)" stroke-width="2.5"/>
        ${[0,1,2,3,4,5,6].map(i => `<circle cx="${mX+85 + i*(spec.compact?39:52)}" cy="114" r="7.5" fill="#09090b" stroke="url(#silverChrome)" stroke-width="2.3"/>`).join("")}
      `;
    } else if (rShape === "bass_clar") {
      mX = 110; mY = 70; bX = 640; bY = 60;
      reedBody = `
        <path d="M128,70 C165,70 185,100 225,118 L530,154 C580,158 605,134 638,64" fill="none" stroke="url(#woodEbony)" stroke-width="24" stroke-linecap="round"/>
        <path d="M128,70 C162,70 182,92 210,108" fill="none" stroke="url(#silverChrome)" stroke-width="10.5" stroke-linecap="round"/>
        <path d="M595,130 C618,112 630,90 642,58" fill="none" stroke="url(#silverChrome)" stroke-width="29" stroke-linecap="round"/>
        <ellipse cx="642" cy="58" rx="24" ry="12" transform="rotate(-62 642 58)" fill="url(#bellThroat)" stroke="#f8fafc" stroke-width="2.6"/>
        ${[0,1,2,3,4,5].map(i => `<circle cx="${255 + i*46}" cy="${122 + i*5.5}" r="7.8" fill="#111" stroke="url(#silverChrome)" stroke-width="2.2"/>`).join("")}
      `;
    } else if (rShape === "sop_sax") {
      mX = 110; mY = 114; bX = 644; bY = 114;
      reedBody = `
        <polygon points="135,106 612,95 650,76 650,152 612,133 135,122" fill="url(#brassPolished)" stroke="#fef08a" stroke-width="1.4"/>
        <line x1="145" y1="110" x2="625" y2="98" stroke="rgba(255,255,255,0.55)" stroke-width="2.2"/>
        <ellipse cx="650" cy="114" rx="9.5" ry="38" fill="url(#bellThroat)" stroke="#fef08a" stroke-width="2.2"/>
        ${[0,1,2,3,4,5,6].map(i => `<circle cx="${220 + i*52}" cy="114" r="7.8" fill="url(#pearlInlay)" stroke="#92400e" stroke-width="1.9"/>`).join("")}
      `;
    } else if (rShape === "alto_sax" || rShape === "tenor_sax" || rShape === "bari_sax") {
      mX = 118; mY = 78; bX = 648; bY = 58;
      const isTenor = rShape === "tenor_sax";
      const isBari = rShape === "bari_sax";
      const saxMet = isTenor ? "url(#brassRose)" : "url(#brassPolished)";
      reedBody = `
        ${isBari ? `<path d="M138,78 C172,38 228,38 228,78 C228,108 185,100 225,122" fill="none" stroke="${saxMet}" stroke-width="18" stroke-linecap="round"/>` : ""}
        ${isTenor ? `<path d="M136,78 C162,60 184,100 225,116" fill="none" stroke="${saxMet}" stroke-width="16" stroke-linecap="round"/>` : ""}
        <path d="M${isBari || isTenor ? 215 : 135},${isBari || isTenor ? 116 : 78} C220,116 240,122 265,128 L495,162 C548,170 588,154 612,114 L645,60"
          fill="none" stroke="${saxMet}" stroke-width="${isBari ? 32 : (isTenor ? 28 : 24)}" stroke-linecap="round" stroke-linejoin="round"/>
        <path d="M265,122 L492,155 C542,161 578,146 604,110 L636,60" fill="none" stroke="rgba(255,255,255,0.48)" stroke-width="2.6" stroke-linecap="round"/>
        <line x1="538" y1="154" x2="588" y2="114" stroke="url(#brassPolished)" stroke-width="3.6"/>
        <ellipse cx="648" cy="58" rx="${isBari ? 36 : 28}" ry="15" transform="rotate(-55 648 58)" fill="url(#bellThroat)" stroke="#fef08a" stroke-width="3"/>
        ${[0,1,2,3,4,5].map(i => `<circle cx="${270 + i*40}" cy="${128 + i*6}" r="7.8" fill="url(#pearlInlay)" stroke="#92400e" stroke-width="1.9"/>`).join("")}
      `;
    } else if (rShape === "oboe" || rShape === "eng_horn") {
      const isEH = rShape === "eng_horn";
      mX = 105; mY = 114; bX = 648; bY = 114;
      reedBody = `
        ${isEH ? `<path d="M108,102 C135,94 158,114 182,114" fill="none" stroke="url(#silverChrome)" stroke-width="5" stroke-linecap="round"/>` : `<polygon points="98,110 148,111 148,117 98,118" fill="url(#woodMaple)" stroke="#78350f"/>`}
        <rect x="${isEH ? 180 : 148}" y="104" width="${isEH ? 430 : 475}" height="20" rx="3" fill="url(#woodEbony)" stroke="#52525b"/>
        <line x1="${isEH ? 190 : 158}" y1="108" x2="${isEH ? 600 : 612}" y2="108" stroke="rgba(255,255,255,0.26)" stroke-width="1.7"/>
        <line x1="196" y1="100" x2="592" y2="100" stroke="url(#silverChrome)" stroke-width="2.2"/>
        ${isEH ? `<ellipse cx="634" cy="114" rx="28" ry="20" fill="url(#woodEbony)" stroke="url(#brassPolished)" stroke-width="2.2"/>` : `<path d="M620,104 L654,95 L654,133 L620,124 Z" fill="url(#woodEbony)" stroke="url(#silverChrome)" stroke-width="1.5"/>`}
        ${[0,1,2,3,4,5,6,7].map(i => `<circle cx="${210 + i*46}" cy="114" r="5.8" fill="#09090b" stroke="url(#silverChrome)" stroke-width="1.9"/>`).join("")}
      `;
    } else {
      const isContra = rShape === "contra_bsn";
      mX = 135; mY = 68; bX = isContra ? 645 : 655; bY = isContra ? 154 : 94;
      reedBody = `
        <path d="M138,68 C178,56 195,100 240,106" fill="none" stroke="url(#silverChrome)" stroke-width="5.4" stroke-linecap="round"/>
        <rect x="230" y="92" width="420" height="23" rx="8" fill="url(#woodMahogany)" stroke="#b45309" stroke-width="1.5"/>
        <rect x="230" y="92" width="420" height="23" rx="8" fill="url(#woodGrainPattern)" opacity="0.75"/>
        <rect x="255" y="117" width="350" height="21" rx="8" fill="url(#woodMahogany)" stroke="#92400e" stroke-width="1.5"/>
        <path d="M236,92 C216,92 216,138 256,138" fill="none" stroke="url(#silverChrome)" stroke-width="7.5" stroke-linecap="round"/>
        ${isContra ? `<rect x="245" y="140" width="380" height="23" rx="9" fill="url(#woodWalnut)" stroke="#d97706" stroke-width="1.5"/><path d="M620,151 L664,134 L664,174 L620,158 Z" fill="url(#silverChrome)" stroke="#475569"/>` : `<rect x="646" y="90" width="13" height="27" rx="2" fill="#f8fafc" stroke="#94a3b8"/>`}
        ${[0,1,2,3,4,5].map(i => `<circle cx="${290 + i*50}" cy="104" r="6.2" fill="#09090b" stroke="url(#silverChrome)" stroke-width="1.9"/>`).join("")}
      `;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">${reedBody}</g>
        <g id="svgReedMouth" style="cursor:ns-resize;">
          <rect x="${mX-18}" y="${mY-7}" width="36" height="14" rx="4" fill="url(#woodEbony)" stroke="#94a3b8" stroke-width="1.2"/>
          <rect x="${mX-4}" y="${mY-7}" width="9" height="14" rx="1" fill="url(#brassPolished)" opacity="0.88"/>
          <circle cx="${mX}" cy="${mY}" r="${18 + subtone*20}" fill="rgba(245,158,11,0.14)" stroke="${accent}" stroke-width="2.4" stroke-dasharray="6 4" filter="url(#glow)"/>
          <text x="${mX}" y="${mY + 54}" text-anchor="middle" fill="${accent}" font-size="8.8" font-family="monospace" font-weight="bold">REED BITE ${Math.round(subtone*100)}%</text>
        </g>
        <g id="svgBellFormant" style="cursor:ns-resize;">
          <circle cx="${bX}" cy="${bY}" r="${haloR}" fill="rgba(16,185,129,0.12)" stroke="${accent2}" stroke-width="2.4" filter="url(#glow)"/>
          <text x="${bX}" y="${Math.min(216, bY + 60)}" text-anchor="middle" fill="${accent2}" font-size="8.8" font-family="monospace" font-weight="bold">FORMANT ${Math.round(formant*100)}%</text>
        </g>
      </svg>`;
    bindSvgVerticalDrag("diegeticSvg", "svgReedMouth", 25, 170, v => setParam("growl", v));
    bindSvgVerticalDrag("diegeticSvg", "svgBellFormant", 20, 160, v => setParam("formant_shift", v));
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
        Mint <input type="range" id="pianoCondSlider" min="0" max="1" step="0.01" value="${cond}" style="width:66px;accent-color:var(--accent);" /> Worn
      </label>
    `;
    document.getElementById("pianoCondSlider").oninput = e => {
      const v = +e.target.value; state.wear.age = v; setParam("condition", v, true);
    };

    const lidY = 124 - state.pianoLid * 84;
    let pianoBody = "";

    if (pShape === "felt" || pShape === "honky") {
      const isHonky = pShape === "honky";
      pianoBody = `
        <rect x="184" y="22" width="392" height="160" rx="7" fill="${isHonky ? 'url(#woodWalnut)' : 'url(#woodMahogany)'}" stroke="${isHonky ? '#b45309' : '#991b1b'}" stroke-width="2.2"/>
        <rect x="184" y="22" width="392" height="160" rx="7" fill="url(#woodGrainPattern)" opacity="0.7"/>
        <rect x="184" y="22" width="392" height="160" rx="7" fill="url(#varnishSheen)"/>
        <rect x="204" y="36" width="352" height="108" rx="4" fill="#0d0804" stroke="#92400e" stroke-width="1.4"/>
        <rect x="208" y="40" width="344" height="22" rx="2" fill="url(#brassPolished)" opacity="0.34"/>
        ${Array.from({length: 14}, (_, i) => `<line x1="${222 + i*24}" y1="42" x2="${238 + i*22}" y2="140" stroke="${i<5 ? '#f59e0b' : '#e2e8f0'}" stroke-width="${i<5 ? 1.6 : 1.0}" opacity="0.8"/>`).join("")}
        ${isHonky
          ? Array.from({length: 14}, (_, i) => `<rect x="${220 + i*23}" y="${84 + (i%2)*4}" width="12" height="19" rx="2" fill="#f5f5f4" stroke="#92400e"/><circle cx="${226 + i*23}" cy="${90 + (i%2)*4}" r="2.7" fill="url(#brassPolished)"/>`).join("")
          : `<rect x="210" y="${46 + (1-state.pianoLid)*42}" width="340" height="20" rx="3" fill="#f5f5f4" opacity="0.92" stroke="${accent}" stroke-width="1.6" filter="url(#glow)"/>`}
        <rect x="194" y="148" width="372" height="25" rx="2" fill="#f8fafc" stroke="#18181b" stroke-width="1.2"/>
        ${Array.from({length: 16}, (_, i) => i%7!==2 && i%7!==6 ? `<rect x="${206 + i*22}" y="148" width="10" height="14" rx="1" fill="#09090b"/>` : "").join("")}
        <g id="svgPianoLid" style="cursor:ns-resize;">
          <circle cx="586" cy="${lidY}" r="8.5" fill="${accent}" stroke="#09090b" stroke-width="2" filter="url(#glow)"/>
          <text x="626" y="${lidY+4}" fill="${accent2}" font-size="9.5" font-family="monospace" font-weight="bold">${isHonky ? "TACK" : "FELT"} ${lidDeg}°</text>
        </g>`;
    } else if (pShape === "rhodes" || pShape === "wurli") {
      const isWurli = pShape === "wurli";
      pianoBody = `
        <rect x="130" y="40" width="500" height="134" rx="12" fill="url(#gunmetal)" stroke="${isWurli ? '#a1a1aa' : '#64748b'}" stroke-width="2.3"/>
        <rect x="134" y="42" width="492" height="12" rx="6" fill="rgba(255,255,255,0.09)"/>
        <rect x="148" y="55" width="464" height="64" rx="6" fill="${isWurli ? '#111318' : 'url(#silverChrome)'}" stroke="#71717a" stroke-width="1.2"/>
        ${isWurli ? `
          <rect x="162" y="65" width="114" height="44" rx="4" fill="#09090b" stroke="#52525b" stroke-dasharray="3 2"/>
          <rect x="484" y="65" width="114" height="44" rx="4" fill="#09090b" stroke="#52525b" stroke-dasharray="3 2"/>
          ${Array.from({length: 10}, (_, i) => `<line x1="${296 + i*18}" y1="69" x2="${296 + i*18}" y2="103" stroke="${accent}" stroke-width="2.6" filter="url(#stringGlow)"/>`).join("")}
        ` : `
          ${Array.from({length: 16}, (_, i) => `<line x1="${168 + i*27.5}" y1="66" x2="${168 + i*27.5}" y2="${108 - i*1.1}" stroke="${accent}" stroke-width="2.3" filter="url(#stringGlow)"/><circle cx="${168 + i*27.5}" cy="110" r="3.3" fill="url(#gunmetal)" stroke="#f8fafc" stroke-width="0.9"/>`).join("")}
        `}
        <rect x="156" y="128" width="448" height="36" rx="3" fill="#f8fafc" stroke="#18181b" stroke-width="1.2"/>
        ${Array.from({length: 18}, (_, i) => i%7!==2 && i%7!==6 ? `<rect x="${170 + i*23.5}" y="128" width="11" height="21" rx="1" fill="#09090b"/>` : "").join("")}
        <g id="svgPianoLid" style="cursor:ns-resize;">
          <circle cx="642" cy="${lidY}" r="8.5" fill="${accent}" stroke="#09090b" stroke-width="2" filter="url(#glow)"/>
          <text x="676" y="${lidY+4}" fill="${accent2}" font-size="9.5" font-family="monospace" font-weight="bold">BARK ${lidDeg}°</text>
        </g>`;
    } else {
      const isForte = pShape === "forte";
      pianoBody = `
        <path d="M130,130 L565,130 C632,130 662,158 636,182 L130,182 Z" fill="${isForte ? 'url(#woodWalnut)' : 'url(#woodEbony)'}" stroke="${isForte ? '#b45309' : '#64748b'}" stroke-width="2.2"/>
        <path d="M130,130 L565,130 C632,130 662,158 636,182 L130,182 Z" fill="url(#varnishSheen)"/>
        <path d="M150,137 L552,137 C600,137 620,155 604,175 L150,175 Z" fill="url(#brassPolished)" opacity="0.26" stroke="#fbbf24" stroke-width="1.3"/>
        <circle cx="560" cy="156" r="9.5" fill="#18120a" stroke="#d97706" stroke-width="1.2"/>
        <circle cx="524" cy="156" r="7.5" fill="#18120a" stroke="#d97706" stroke-width="1.1"/>
        ${[0,1,2,3,4,5,6].map(i => `<line x1="164" y1="${141+i*5}" x2="${562-i*26}" y2="${141+i*5}" stroke="${i<3 ? '#f59e0b' : '#fef3c7'}" stroke-width="${i<3 ? 1.3 : 0.95}" opacity="0.82"/>`).join("")}
        ${isForte
          ? `<rect x="132" y="160" width="148" height="19" fill="#09090b" stroke="#b45309"/>${Array.from({length:12},(_,i)=>`<rect x="${138+i*11.2}" y="160" width="5" height="10.5" fill="#f8fafc"/>`).join("")}`
          : `<rect x="132" y="165" width="134" height="15" rx="1" fill="#f8fafc" stroke="#18181b"/>${Array.from({length:11},(_,i)=>i%7!==2&&i%7!==6?`<rect x="${138+i*11.2}" y="165" width="5.5" height="9" fill="#09090b"/>`:"").join("")}`}
        <line x1="474" y1="130" x2="474" y2="${lidY + 14}" stroke="#000000" stroke-width="6" opacity="0.4"/>
        <line x1="472" y1="130" x2="472" y2="${lidY + 12}" stroke="url(#brassPolished)" stroke-width="4" stroke-linecap="round"/>
        <g id="svgPianoLid" style="cursor:ns-resize;">
          <line x1="130" y1="130" x2="558" y2="${lidY}" stroke="${isForte ? '#5e2e14' : '#27272a'}" stroke-width="11" stroke-linecap="round"/>
          <line x1="130" y1="128" x2="558" y2="${lidY - 2}" stroke="rgba(255,255,255,0.34)" stroke-width="2.2" stroke-linecap="round"/>
          <line x1="130" y1="130" x2="558" y2="${lidY}" stroke="${accent}" stroke-width="2" filter="url(#glow)"/>
          <path d="M558,130 A425,425 0 0,0 558,${lidY}" fill="none" stroke="${accent}" stroke-dasharray="4 4" opacity="0.58"/>
          <circle cx="558" cy="${lidY}" r="9.5" fill="${accent2}" stroke="#09090b" stroke-width="2" filter="url(#glow)"/>
          <text x="594" y="${lidY+4}" fill="${accent2}" font-size="10.5" font-family="monospace" font-weight="bold">${lidDeg}° LID</text>
        </g>`;
    }

    wrap.innerHTML = `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">${pianoBody}</g>
        ${[
          { id: "una_corda", lbl: "UNA CORDA", x: 292, on: una },
          { id: "sostenuto_pedal", lbl: "SOSTENUTO", x: 380, on: sos },
          { id: "sustain_pedal", lbl: "SUSTAIN", x: 468, on: sus }
        ].map(pd => `<g class="piano-pedal" data-p="${pd.id}" style="cursor:pointer;">
          <ellipse cx="${pd.x}" cy="214" rx="24" ry="3.8" fill="${pd.on ? accent : '#ca8a04'}" opacity="${pd.on ? 0.38 : 0.16}"/>
          <rect x="${pd.x-30}" y="${pd.on ? 196 : 190}" width="60" height="17" rx="6" fill="${pd.on ? accent : 'url(#brassPolished)'}" stroke="#fef08a" stroke-width="1.3" ${pd.on ? 'filter="url(#glow)"' : ''}/>
          <line x1="${pd.x-21}" y1="${pd.on ? 200 : 194}" x2="${pd.x+21}" y2="${pd.on ? 200 : 194}" stroke="rgba(255,255,255,0.5)" stroke-width="1.5" stroke-linecap="round"/>
          <text x="${pd.x}" y="225" text-anchor="middle" fill="${pd.on ? accent2 : '#94a3b8'}" font-size="8.4" font-family="monospace" font-weight="bold">${pd.lbl}</text>
        </g>`).join("")}
      </svg>`;

    wrap.querySelectorAll(".piano-pedal").forEach(el => {
      el.onclick = () => { const pid = el.dataset.p; setParam(pid, (state.params[pid] || 0) > 0.45 ? 0 : 1); };
    });
    bindSvgVerticalDrag("diegeticSvg", "svgPianoLid", 38, 124, v => {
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
      pieces.push({ id:"kick", cx:335, cy:88, r:45, lbl:"KICK L", fill:shell });
      pieces.push({ id:"kick", cx:435, cy:88, r:45, lbl:"KICK R", fill:shell });
    } else {
      pieces.push({ id:"kick", cx:380, cy:86, r: spec.jazz ? 39 : 50, lbl: spec.jazz ? "18\" KICK" : "KICK", fill:shell });
    }
    pieces.push({ id:"snare", cx:278, cy:160, r:45, lbl:"SNARE", fill:"#2a2d34" });
    pieces.push({ id:"hihat", cx:166, cy:144, r:37, lbl:"HI-HAT", fill:"#854d0e" });
    pieces.push({ id:"tom1",  cx:328, cy:72,  r:29, lbl:"TOM 1", fill:shell });
    if (!spec.jazz) pieces.push({ id:"tom2", cx:436, cy:72, r:32, lbl:"TOM 2", fill:shell });
    pieces.push({ id:"floortom", cx:504, cy:152, r:43, lbl:"FLOOR TOM", fill:shell });
    pieces.push({ id:"crash", cx:220, cy:58, r:43, lbl:"CRASH", fill:"#a16207" });
    if (spec.dualCrash) pieces.push({ id:"crash", cx:524, cy:50, r:39, lbl:"CRASH 2", fill:"#a16207" });
    pieces.push({ id:"ride", cx:590, cy:92, r:54, lbl: spec.jazz ? "SIZZLE RIDE" : "RIDE", fill:"#92400e" });
    if (spec.china) pieces.push({ id:"crash", cx:672, cy:150, r:37, lbl: spec.stacks ? "TRASH STACK" : "CHINA", fill:"#78350f", china: true });

    wrap.innerHTML = `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g class="vec-instrument-body" stroke="url(#silverChrome)" stroke-width="3.4" stroke-linecap="round" opacity="0.58">
          <line x1="166" y1="144" x2="124" y2="204"/>
          <line x1="220" y1="58" x2="176" y2="128"/>
          <line x1="590" y1="92" x2="648" y2="196"/>
          <line x1="328" y1="72" x2="380" y2="86"/>
          ${!spec.jazz ? `<line x1="436" y1="72" x2="380" y2="86"/>` : ""}
        </g>
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">
        ${pieces.map(pc => {
          const isCym = ["hihat","crash","ride"].includes(pc.id);
          const active = sel === pc.id;
          const lugs = !isCym ? Array.from({length: 8}, (_, li) => {
            const a = (li * Math.PI * 2) / 8;
            return `<circle cx="${(pc.cx + Math.cos(a)*(pc.r+1.5)).toFixed(1)}" cy="${(pc.cy + Math.sin(a)*(pc.r+1.5)).toFixed(1)}" r="2.3" fill="url(#silverChrome)" stroke="#0f172a" stroke-width="0.6"/>`;
          }).join("") : "";
          return `<g class="drum-piece" data-d="${pc.id}" style="cursor:pointer;">
            ${pc.id === "ride" ? `<circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r + 10}" fill="none" stroke="${accent}" stroke-width="2" stroke-dasharray="6 5" opacity="0.68" filter="url(#glow)"/>` : ''}
            ${isCym ? `
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r}" fill="url(#bronzeCymbal)" stroke="${active ? accent : '#fef08a'}" stroke-width="${active ? 3.4 : 1.7}" ${pc.china ? 'stroke-dasharray="7 3"' : ''} ${active ? 'filter="url(#glow)"' : ''}/>
              <path d="M${pc.cx},${pc.cy} L${pc.cx - pc.r*0.72},${pc.cy - pc.r*0.65} A${pc.r},${pc.r} 0 0,1 ${pc.cx - pc.r*0.22},${pc.cy - pc.r*0.95} Z" fill="rgba(255,255,255,0.28)"/>
              <path d="M${pc.cx},${pc.cy} L${pc.cx + pc.r*0.72},${pc.cy + pc.r*0.65} A${pc.r},${pc.r} 0 0,1 ${pc.cx + pc.r*0.22},${pc.cy + pc.r*0.95} Z" fill="rgba(255,255,255,0.20)"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${(pc.r*0.74).toFixed(1)}" fill="none" stroke="rgba(66,32,6,0.28)" stroke-width="0.8"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${(pc.r*0.50).toFixed(1)}" fill="none" stroke="rgba(255,250,210,0.24)" stroke-width="0.8"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${Math.max(8, pc.r*0.24).toFixed(1)}" fill="url(#brassPolished)" stroke="rgba(255,255,255,0.5)" stroke-width="0.9"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="2.9" fill="url(#silverChrome)" stroke="#1e293b" stroke-width="0.8"/>
            ` : `
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r+3.2}" fill="${pc.fill}" stroke="${active ? accent : rim}" stroke-width="${active ? 3.4 : 2.1}" ${active ? 'filter="url(#glow)"' : ''}/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${pc.r - 2.5}" fill="url(#drumHead)" stroke="url(#silverChrome)" stroke-width="2.3"/>
              <circle cx="${pc.cx}" cy="${pc.cy}" r="${(pc.r*0.36).toFixed(1)}" fill="rgba(120,113,108,0.16)"/>
              ${lugs}
            `}
            ${spec.jazz && pc.id === "ride" ? [0,1,2,3].map(rv => `<circle cx="${pc.cx + Math.cos(rv*1.4)*35}" cy="${pc.cy + Math.sin(rv*1.4)*35}" r="2.7" fill="url(#silverChrome)" stroke="#451a03" stroke-width="0.6"/>`).join("") : ""}
            <text x="${pc.cx}" y="${pc.cy + pc.r + 14}" text-anchor="middle" fill="${active ? accent2 : '#94a3b8'}" font-size="8.4" font-family="monospace" font-weight="bold">${pc.lbl}</text>
          </g>`;
        }).join("")}
        </g>
        <g id="svgSnareTarget" style="cursor:ew-resize;">
          <line x1="278" y1="160" x2="320" y2="160" stroke="rgba(249,115,22,0.7)" stroke-width="1.8" stroke-dasharray="3 2"/>
          <circle cx="${snareDotX}" cy="160" r="8.2" fill="${accent}" stroke="#fff" stroke-width="2" filter="url(#glow)"/>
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
    const pluckX = 435 + pluck * 145;
    const bShape = spec.shape || "p_bass";
    const is6 = bShape === "imperial6";
    const isUpright = bShape === "upright";
    const isHofner = bShape === "violin_bass";
    quick.innerHTML = `<span class="stage-tag">Pickup: ${["Neck","Bridge","Both"][state.bassPickup]}</span><span class="stage-tag">Pluck: ${Math.round(pluck*100)}%</span>`;

    const bodyPath = isUpright
      ? "M304,115 C320,54 382,34 445,48 C478,56 486,80 514,80 C548,80 574,26 642,30 C698,34 716,74 716,115 C716,156 698,196 642,200 C574,204 548,150 514,150 C486,150 478,174 445,182 C382,196 320,176 304,115 Z"
      : isHofner
      ? "M342,115 C342,58 398,38 452,54 C480,62 488,80 514,80 C544,80 568,38 626,42 C682,46 702,78 702,115 C702,152 682,184 626,188 C568,192 544,150 514,150 C488,150 480,168 452,176 C398,192 342,172 342,115 Z"
      : is6
      ? "M352,68 C396,28 485,30 538,44 C602,26 692,42 700,115 C702,186 604,204 526,184 C458,194 390,174 376,142 C414,132 420,82 352,68 Z"
      : bShape === "j_bass"
      ? "M352,62 C394,24 475,24 525,44 C598,28 690,44 698,120 C700,192 586,210 510,182 C448,196 386,172 372,142 C410,132 412,80 352,62 Z"
      : "M362,70 C398,26 475,26 520,42 C582,22 680,38 694,114 C702,184 596,206 518,186 C460,200 394,180 374,148 C412,138 415,84 362,70 Z";

    const fillGrad = bShape === "j_bass" ? "url(#jCream)" : bShape === "musicman" ? "url(#mmBlue)" : bShape === "fretless" ? "url(#woodWalnut)" : is6 ? "url(#impBurl)" : isUpright ? "url(#woodSpruce)" : "url(#woodSunburst)";
    const strCount = is6 ? 6 : 4;

    wrap.innerHTML = `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2, `
          <linearGradient id="jCream" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#fef9e7"/><stop offset="55%" stop-color="#f5deb3"/><stop offset="100%" stop-color="#a67c52"/></linearGradient>
          <linearGradient id="mmBlue" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#38bdf8"/><stop offset="42%" stop-color="#0369a1"/><stop offset="100%" stop-color="#082f49"/></linearGradient>
          <linearGradient id="impBurl" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#f59e0b"/><stop offset="45%" stop-color="#92400e"/><stop offset="100%" stop-color="#1e1b18"/></linearGradient>
          <linearGradient id="tortoiseGuard" x1="0" y1="0" x2="1" y2="1"><stop offset="0%" stop-color="#7c2d12"/><stop offset="48%" stop-color="#450a0a"/><stop offset="100%" stop-color="#1c0604"/></linearGradient>
        `)}
        ${studioBackdrop()}
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">
          ${isUpright ? `<line x1="710" y1="115" x2="754" y2="115" stroke="url(#silverChrome)" stroke-width="4.4" stroke-linecap="round"/>` : ""}
          <path d="${bodyPath}" fill="${fillGrad}" stroke="${bShape === 'musicman' ? '#7dd3fc' : '#ea580c'}" stroke-width="2.2"/>
          <path d="${bodyPath}" fill="url(#woodGrainPattern)" opacity="${bShape === 'musicman' ? 0.2 : 0.72}"/>
          <path d="${bodyPath}" fill="url(#varnishSheen)"/>
          ${bShape === "p_bass" ? `<path d="M402,80 C446,68 510,76 528,118 C540,154 590,154 618,164 C580,180 472,180 415,152 Z" fill="url(#tortoiseGuard)" stroke="#f5f5f4" stroke-width="1.3" opacity="0.94"/>` : ""}
          ${bShape === "musicman" ? `<ellipse cx="478" cy="122" rx="54" ry="45" fill="url(#woodEbony)" stroke="#94a3b8" stroke-width="1.5"/>` : ""}
          ${bShape === "j_bass" ? `<path d="M510,150 L625,150 C638,150 638,172 625,172 L510,172 Z" fill="url(#silverChrome)" stroke="#475569"/>
            ${[535,568,602].map(kx => `<circle cx="${kx}" cy="161" r="6.8" fill="url(#gunmetal)" stroke="#e2e8f0" stroke-width="1.2"/>`).join("")}` : ""}
          ${bShape === "p_bass" ? [542,578].map(kx => `<circle cx="${kx}" cy="160" r="6.8" fill="url(#silverChrome)" stroke="#334155" stroke-width="1.1"/>`).join("") : ""}
          ${isUpright ? `<path d="M485,72 C502,64 526,68 540,80 C530,84 508,78 492,84 Z" fill="#0d0501"/><path d="M485,158 C502,166 526,162 540,150 C530,146 508,152 492,146 Z" fill="#0d0501"/>` : ""}
          <rect x="82" y="${is6 ? 95 : 99}" width="334" height="${is6 ? 38 : 30}" rx="3" fill="${bShape === 'fretless' || isUpright ? 'url(#woodEbony)' : 'url(#woodMahogany)'}" stroke="#78350f"/>
          ${bShape !== "fretless" && !isUpright ? Array.from({length:12},(_,i)=>`<line x1="${112+i*24}" y1="${is6?96:100}" x2="${112+i*24}" y2="${is6?132:128}" stroke="url(#silverChrome)" stroke-width="1.1" opacity="0.68"/>${[1,3,5,7,10].includes(i)?`<circle cx="${124+i*24}" cy="114" r="2.5" fill="url(#pearlInlay)" opacity="0.88"/>`:""}`).join("") : ""}
          <path d="M22,92 C52,78 82,88 86,99 L86,129 C72,140 34,143 22,124 Z" fill="url(#woodMaple)" stroke="#78350f" stroke-width="1.4"/>
          ${Array.from({length: Math.min(4, strCount)}, (_, ti) => `<circle cx="${36 + ti*12.5}" cy="88" r="5.2" fill="url(#silverChrome)" stroke="#334155" stroke-width="0.9"/>`).join("")}
          ${bShape === "p_bass" ? `
            <g class="bass-pu" data-pu="0" style="cursor:pointer;">
              <rect x="462" y="88" width="20" height="25" rx="3" fill="url(#gunmetal)" stroke="${accent2}" stroke-width="2.1" filter="url(#glow)"/>
              <circle cx="472" cy="95" r="2.3" fill="url(#silverChrome)"/><circle cx="472" cy="105" r="2.3" fill="url(#silverChrome)"/>
              <rect x="485" y="113" width="20" height="25" rx="3" fill="url(#gunmetal)" stroke="${accent}" stroke-width="2.1" filter="url(#glow)"/>
              <circle cx="495" cy="120" r="2.3" fill="url(#silverChrome)"/><circle cx="495" cy="130" r="2.3" fill="url(#silverChrome)"/>
            </g>` : bShape === "musicman" ? `
            <g class="bass-pu" data-pu="1" style="cursor:pointer;">
              <rect x="536" y="82" width="40" height="64" rx="5" fill="url(#gunmetal)" stroke="${accent}" stroke-width="2.4" filter="url(#glow)"/>
              ${[92,106,120,134].map(py => `<circle cx="548" cy="${py}" r="3.4" fill="url(#silverChrome)"/><circle cx="564" cy="${py}" r="3.4" fill="url(#silverChrome)"/>`).join("")}
            </g>` : !isUpright ? `
            <g class="bass-pu" data-pu="0" style="cursor:pointer;">
              <rect x="458" y="84" width="${is6 ? 26 : 21}" height="60" rx="4" fill="url(#gunmetal)" stroke="${state.bassPickup !== 1 ? accent2 : '#475569'}" stroke-width="2.1" ${state.bassPickup !== 1 ? 'filter="url(#glow)"' : ''}/>
              ${[94,107,120,133].map(py => `<circle cx="${458 + (is6?13:10.5)}" cy="${py}" r="2.2" fill="url(#silverChrome)"/>`).join("")}
            </g>
            <g class="bass-pu" data-pu="1" style="cursor:pointer;">
              <rect x="546" y="84" width="${is6 ? 26 : 21}" height="60" rx="4" fill="url(#gunmetal)" stroke="${state.bassPickup !== 0 ? accent : '#475569'}" stroke-width="2.1" ${state.bassPickup !== 0 ? 'filter="url(#glow)"' : ''}/>
              ${[94,107,120,133].map(py => `<circle cx="${546 + (is6?13:10.5)}" cy="${py}" r="2.2" fill="url(#silverChrome)"/>`).join("")}
            </g>` : `<rect x="548" y="88" width="14" height="54" rx="3" fill="url(#woodMaple)" stroke="#6e4f28"/>`}
          <rect x="606" y="89" width="29" height="50" rx="3.5" fill="${isUpright ? 'url(#woodEbony)' : 'url(#silverChrome)'}" stroke="#334155" stroke-width="1.2"/>
          ${Array.from({length: strCount}, (_, i) => {
            const sy = (is6 ? 99 : 103) + i * (is6 ? 5.8 : 6.8);
            return `<line x1="68" y1="${sy}" x2="620" y2="${sy}" stroke="${i===1?accent:'#e2e8f0'}" stroke-width="${1.6+i*0.38}" ${i===1?'filter="url(#stringGlow)"':''}/>`;
          }).join("")}
        </g>
        <g id="svgPluckWedge" style="cursor:ew-resize;">
          <polygon points="${pluckX},76 ${pluckX-10},54 ${pluckX+10},54" fill="${accent}" stroke="#fff" stroke-width="1.5" filter="url(#glow)"/>
          <line x1="${pluckX}" y1="76" x2="${pluckX}" y2="142" stroke="${accent}" stroke-width="2.1" stroke-dasharray="4 3"/>
          <text x="${pluckX}" y="46" text-anchor="middle" fill="${accent2}" font-size="9" font-family="monospace" font-weight="bold">PLUCK ${Math.round(pluck*100)}%</text>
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
    quick.innerHTML = `<span class="stage-tag">Pluck Pos: ${(3.2 + pluck * 5.8).toFixed(1)} in (${Math.round(pluck*100)}%)</span>`;

    wrap.innerHTML = isHarp ? `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2)}
        ${studioBackdrop()}
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">
        ${isCeltic ? `
          <path d="M206,44 C295,20 415,58 548,48" fill="none" stroke="url(#woodMahogany)" stroke-width="15" stroke-linecap="round"/>
          <path d="M212,44 C188,106 188,154 212,202" fill="none" stroke="url(#woodMahogany)" stroke-width="15" stroke-linecap="round"/>
          <line x1="212" y1="202" x2="548" y2="48" stroke="url(#woodSpruce)" stroke-width="18" stroke-linecap="round"/>
          <line x1="212" y1="202" x2="548" y2="48" stroke="#451a03" stroke-width="3" stroke-dasharray="10 8" opacity="0.55"/>
        ` : `
          <path d="M174,34 C280,14 435,54 588,42" fill="none" stroke="url(#brassPolished)" stroke-width="17" stroke-linecap="round"/>
          <line x1="180" y1="34" x2="180" y2="206" stroke="url(#brassPolished)" stroke-width="19" stroke-linecap="round"/>
          <line x1="177" y1="42" x2="177" y2="198" stroke="rgba(255,255,255,0.5)" stroke-width="2.2"/>
          <line x1="183" y1="42" x2="183" y2="198" stroke="rgba(90,45,5,0.45)" stroke-width="2"/>
          <ellipse cx="180" cy="30" rx="15" ry="8.5" fill="url(#brassPolished)" stroke="#fef08a" stroke-width="1.3"/>
          <line x1="180" y1="206" x2="588" y2="42" stroke="url(#woodSpruce)" stroke-width="21" stroke-linecap="round"/>
          <line x1="184" y1="204" x2="584" y2="44" stroke="#78350f" stroke-width="3" stroke-dasharray="12 8" opacity="0.55"/>
          <rect x="160" y="198" width="50" height="16" rx="4" fill="url(#brassPolished)" stroke="#713f12" stroke-width="1.3"/>
        `}
        ${Array.from({length: isCeltic ? 12 : 16}, (_, i) => {
          const x = (isCeltic ? 240 : 212) + i * (isCeltic ? 25.5 : 23.5);
          const yTop = 40 + Math.sin(i * 0.25) * 9;
          const yBot = 190 - i * (isCeltic ? 11 : 8.8);
          const sCol = i%7===0 ? "#ef4444" : (i%7===3 ? accent : "#e2e8f0");
          return `<line x1="${x}" y1="${yTop}" x2="${x}" y2="${yBot}" stroke="${sCol}" stroke-width="1.5" opacity="0.9" ${i%7===3?'filter="url(#stringGlow)"':''}/>
            ${isCeltic ? `<circle cx="${x}" cy="${yTop+12}" r="3" fill="url(#silverChrome)"/>` : ""}`;
        }).join("")}
        </g>
        <ellipse cx="${pluckX}" cy="114" rx="19" ry="40" fill="none" stroke="${accent}" stroke-width="2.2" stroke-dasharray="5 4" filter="url(#glow)"/>
        <ellipse cx="${pluckX}" cy="114" rx="36" ry="56" fill="none" stroke="${accent2}" stroke-width="1.3" opacity="0.58"/>
        <g id="svgPlectrum" style="cursor:ew-resize;">
          <circle cx="${pluckX}" cy="114" r="9.5" fill="${accent}" stroke="#fff" stroke-width="2" filter="url(#glow)"/>
          <text x="${pluckX}" y="208" text-anchor="middle" fill="${accent2}" font-size="9" font-family="monospace" font-weight="bold">PLUCK ${Math.round(pluck*100)}%</text>
        </g>
      </svg>` : `
      <svg viewBox="0 0 760 232" id="diegeticSvg">
        ${studioDefs(accent, accent2, `
          <linearGradient id="gTop" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stop-color="${isCutaway ? '#dd9049' : '#f7dbb0'}"/><stop offset="50%" stop-color="${isCutaway ? '#a15622' : '#ca9357'}"/><stop offset="100%" stop-color="#4d260b"/>
          </linearGradient>
        `)}
        ${studioBackdrop()}
        <g class="vec-instrument-body" filter="url(#softStudioShadow)">
          <path d="${isCutaway
            ? 'M310,115 C310,50 378,26 446,48 C476,58 494,72 522,56 C588,20 702,38 702,115 C702,192 588,210 522,174 C494,158 474,166 446,170 C416,174 410,142 378,142 C346,142 326,130 310,115 Z'
            : 'M306,115 C306,50 378,26 446,48 C476,58 494,72 522,56 C588,20 702,38 702,115 C702,192 588,210 522,174 C494,158 476,172 446,182 C378,204 306,180 306,115 Z'}"
            fill="url(#gTop)" stroke="#f8e6ce" stroke-width="2.3"/>
          <path d="${isCutaway
            ? 'M310,115 C310,50 378,26 446,48 C476,58 494,72 522,56 C588,20 702,38 702,115 C702,192 588,210 522,174 C494,158 474,166 446,170 C416,174 410,142 378,142 C346,142 326,130 310,115 Z'
            : 'M306,115 C306,50 378,26 446,48 C476,58 494,72 522,56 C588,20 702,38 702,115 C702,192 588,210 522,174 C494,158 476,172 446,182 C378,204 306,180 306,115 Z'}"
            fill="url(#woodGrainPattern)" opacity="0.78"/>
          <path d="${isCutaway
            ? 'M310,115 C310,50 378,26 446,48 C476,58 494,72 522,56 C588,20 702,38 702,115 C702,192 588,210 522,174 C494,158 474,166 446,170 C416,174 410,142 378,142 C346,142 326,130 310,115 Z'
            : 'M306,115 C306,50 378,26 446,48 C476,58 494,72 522,56 C588,20 702,38 702,115 C702,192 588,210 522,174 C494,158 476,172 446,182 C378,204 306,180 306,115 Z'}"
            fill="url(#varnishSheen)"/>
          <circle cx="476" cy="115" r="43" fill="none" stroke="${isCutaway ? '#38bdf8' : '#f59e0b'}" stroke-width="2.2" stroke-dasharray="3 2" opacity="0.85"/>
          <circle cx="476" cy="115" r="38" fill="none" stroke="#fef3c7" stroke-width="1.3" opacity="0.65"/>
          <circle cx="476" cy="115" r="34" fill="url(#bellThroat)" stroke="#291206" stroke-width="2.2"/>
          ${isCutaway ? `<path d="M476,152 C510,154 534,168 524,182 C496,186 468,174 476,152 Z" fill="#3b1206" stroke="#7c2d12" stroke-width="1" opacity="0.92"/>` : ""}
          <rect x="78" y="99" width="324" height="32" rx="2" fill="url(#woodEbony)" stroke="#5c3d28"/>
          ${Array.from({length:12},(_,i)=>`<line x1="${104+i*24}" y1="100" x2="${104+i*24}" y2="130" stroke="url(#silverChrome)" stroke-width="1.1" opacity="0.65"/>`).join("")}
          <rect x="76" y="99" width="4" height="32" rx="1" fill="#fef3c7"/>
          <rect x="22" y="95" width="54" height="40" rx="4" fill="url(#woodMahogany)" stroke="#854d27" stroke-width="1.5"/>
          ${!isCutaway
            ? `<rect x="32" y="102" width="34" height="8.5" rx="3" fill="#09090b"/><rect x="32" y="119" width="34" height="8.5" rx="3" fill="#09090b"/>${[38,49,60].map(rx=>`<circle cx="${rx}" cy="94" r="3.4" fill="url(#pearlInlay)"/><circle cx="${rx}" cy="136" r="3.4" fill="url(#pearlInlay)"/>`).join("")}`
            : [34,48,62].map(rx=>`<circle cx="${rx}" cy="91" r="4" fill="url(#silverChrome)" stroke="#334155"/><circle cx="${rx}" cy="139" r="4" fill="url(#silverChrome)" stroke="#334155"/>`).join("")}
          <rect x="582" y="87" width="22" height="56" rx="3" fill="url(#woodEbony)" stroke="#a88b70" stroke-width="1.3"/>
          <rect x="587" y="92" width="3.8" height="46" rx="1" fill="#fef9c3"/>
          ${[0,1,2,3,4,5].map(i => `<circle cx="598" cy="${101+i*5.5}" r="1.9" fill="#fef3c7"/><line x1="78" y1="${102+i*5.1}" x2="592" y2="${102+i*5.1}" stroke="${i===2?accent:(isCutaway?'#fbbf24':'#f1f5f9')}" stroke-width="${1.05+i*0.18}" ${i===2?'filter="url(#stringGlow)"':''}/>`).join("")}
        </g>
        <!-- Glowing Standing-Wave Modal Rings & Draggable Plectrum -->
        <circle cx="${pluckX}" cy="115" r="24" fill="none" stroke="${accent}" stroke-width="2.2" filter="url(#glow)" opacity="0.85"/>
        <circle cx="${pluckX}" cy="115" r="40" fill="none" stroke="${accent2}" stroke-width="1.4" stroke-dasharray="5 4" opacity="0.6"/>
        <g id="svgPlectrum" style="cursor:ew-resize;">
          <polygon points="${pluckX},98 ${pluckX-10.5},76 ${pluckX+10.5},76" fill="${accent}" stroke="#fff" stroke-width="1.6" filter="url(#glow)"/>
          <text x="${pluckX}" y="68" text-anchor="middle" fill="${accent2}" font-size="9" font-family="monospace" font-weight="bold">PLUCK ${(3.2 + pluck * 5.8).toFixed(1)} in</text>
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
      const ySvg = ((ev.clientY - rect.top) / rect.height) * 232;
      onVal(clamp(1 - (ySvg - minY) / (maxY - minY), 0, 1));
    };
    const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
  });
}

// === LOWER DECK: 4 BRUSHED METALLIC ROTARY KNOBS (WITH CC/NRPN BADGES) + ARTICULATION PADS ===
const DEFAULT_CC_HINTS = {
  flutter_tongue: "CC 20", breath_noise: "CC 21", growl: "CC 22", mute: "CC 26",
  expression: "CC 11", dynamics: "CC 11", vibrato_depth: "CC 1", sustain_pedal: "CC 64",
  bow_position: "CC 16", bow_pressure: "CC 17", sordino: "CC 26", formant_shift: "CC 23"
};

function getParamMidiBadge(id) {
  for (const [cc, target] of Object.entries(state.midiMap || {})) {
    if (target === "param:" + id) return `CC ${cc} ★`;
  }
  const spec = (state.inst.pro || []).find(p => p.id === id);
  if (spec) {
    if (spec.cc !== null && spec.cc !== undefined) return `CC ${mappedCC(spec)}`;
    if (spec.nrpn !== undefined) return `NRPN ${spec.nrpn}`;
  }
  return DEFAULT_CC_HINTS[id] || "NRPN";
}

function createKnobMarkup(id, label, val, badgeText = "") {
  const angle = -135 + val * 270;
  const r = 22, cx = 29, cy = 29;
  const startRad = (-225) * Math.PI / 180;
  const endRad = (-225 + val * 270) * Math.PI / 180;
  const x1 = cx + r * Math.cos(startRad), y1 = cy + r * Math.sin(startRad);
  const x2 = cx + r * Math.cos(endRad), y2 = cy + r * Math.sin(endRad);
  const large = val * 270 > 180 ? 1 : 0;
  const arcD = val > 0.005 ? `M ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}` : "";
  const gid = "kg_" + id.replace(/[^a-z0-9]/gi, "");
  return `
    <svg class="knob-svg" viewBox="0 0 58 58" data-knob-id="${id}">
      <defs>
        <radialGradient id="${gid}" cx="35%" cy="28%" r="72%">
          <stop offset="0%" stop-color="#64748b"/>
          <stop offset="48%" stop-color="#283142"/>
          <stop offset="100%" stop-color="#0d1119"/>
        </radialGradient>
      </defs>
      <circle cx="29" cy="29" r="22" fill="none" stroke="rgba(255,255,255,0.11)" stroke-width="3.6" stroke-dasharray="104 40" transform="rotate(135 29 29)"/>
      <path class="k-arc" d="${arcD}" fill="none" stroke="var(--accent)" stroke-width="3.6" stroke-linecap="round"/>
      <circle cx="29" cy="29" r="16.5" fill="url(#${gid})" stroke="rgba(255,255,255,0.24)" stroke-width="1.1"/>
      <circle cx="29" cy="29" r="12.5" fill="none" stroke="rgba(0,0,0,0.45)" stroke-width="1"/>
      <g class="k-ptr" transform="rotate(${angle} 29 29)">
        <line x1="29" y1="28" x2="29" y2="14" stroke="var(--accent2)" stroke-width="2.6" stroke-linecap="round"/>
      </g>
    </svg>
    <span class="knob-label" title="${label}">${label}</span>
    <span class="knob-val" data-knob-val="${id}">${Math.round(val * 100)}%</span>
    ${badgeText ? `<span class="knob-cc-badge" data-knob-badge="${id}">${badgeText}</span>` : ""}`;
}

function getDeckKnobs() {
  const fam = state.inst.family;
  if (fam === "brass" || fam === "reeds") {
    return [
      { id: "flutter_tongue", label: "Flutter Tongue", default: 0.15 },
      { id: "growl", label: "Growl", default: 0.22 },
      { id: "breath_noise", label: "Breath Noise", default: 0.30 },
      { id: "mute", label: fam === "brass" ? "Mute Wah" : "Formant", default: 0.0 }
    ];
  }
  return state.inst.easy.slice(0, 4);
}

function renderEasyKnobs() {
  const grid = document.getElementById("easyKnobsGrid");
  grid.innerHTML = "";
  getDeckKnobs().forEach(item => {
    const val = state.params[item.id] !== undefined ? state.params[item.id] : item.default;
    const div = document.createElement("div");
    div.className = "knob-unit";
    div.dataset.midiLearn = "param:" + item.id;
    div.innerHTML = createKnobMarkup(item.id, item.label, val, getParamMidiBadge(item.id));
    const svg = div.querySelector(".knob-svg");
    div.addEventListener("click", e => {
      if (state.midiLearnMode) {
        e.preventDefault(); e.stopPropagation();
        armMidiLearn("param:" + item.id, div);
      }
    });
    svg.addEventListener("pointerdown", e => {
      if (state.midiLearnMode) return;
      e.preventDefault();
      try { svg.setPointerCapture(e.pointerId); } catch (_) {}
      const startY = e.clientY;
      const startVal = state.params[item.id] ?? item.default;
      const move = ev => setParam(item.id, clamp(startVal + (startY - ev.clientY) / 130, 0, 1));
      const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    });
    svg.addEventListener("wheel", e => {
      e.preventDefault();
      const cur = state.params[item.id] ?? item.default;
      setParam(item.id, clamp(cur + (e.deltaY < 0 ? 0.025 : -0.025), 0, 1));
    }, { passive: false });
    svg.addEventListener("dblclick", () => setParam(item.id, item.default));
    grid.appendChild(div);
  });
}

function updateEasyKnobVisuals() {
  getDeckKnobs().forEach(item => {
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

function renderArticPads() {
  const wrap = document.getElementById("articPads");
  wrap.innerHTML = "";
  const fm = FAMILY_META[state.inst.family] || FAMILY_META.strings;
  fm.artics.forEach((lbl, idx) => {
    const b = document.createElement("button");
    b.className = "artic-pad" + (state.articIdx === idx ? " active" : "");
    b.textContent = lbl;
    b.onclick = () => {
      state.articIdx = idx;
      setParam("articulation", idx / Math.max(1, fm.artics.length - 1), true);
      if (lbl === "Pizzicato" || lbl === "Staccato" || lbl === "Spiccato") {
        state.env.a = 0.015; state.env.d = 0.24; state.env.s = 0.14;
      } else if (lbl === "Harmonics") {
        state.harmonics = state.harmonics.map((h, i) => i === 1 || i === 3 ? 0.92 : h * 0.25);
      } else {
        state.env = { ...fm.env };
      }
      renderArticPads();
      drawProCurves();
    };
    wrap.appendChild(b);
  });
}

// === MUSICIAN-GRADE CHUNKY TACTILE PERFORMANCE FADERS (SPRING-RETURN PITCH BEND + LIVE CC1/CC11) ===
let pitchSpringRaf = null;

function sendLivePitchBend(normVal) {
  const v14 = clamp(Math.round(normVal * 16383), 0, 16383);
  if (wasmWorkletReady) sendWasmMsg({ type: "pitchBend", value: v14 });
  if (audioCtx) {
    const semi = (normVal - 0.5) * 4;
    const t = audioCtx.currentTime;
    activeVoices.forEach(v => {
      const targetF = v.freq * Math.pow(2, semi / 12);
      v.osc.frequency.setTargetAtTime(targetF, t, 0.015);
    });
  }
}

function updateMetersUI() {
  const m = state.meters;
  // Bipolar Pitch Bend fill from 50% center detent
  const pFill = document.getElementById("mFillPitch");
  const pCap = document.getElementById("mCapPitch");
  if (pFill) {
    if (m.pitch >= 0.5) {
      pFill.style.bottom = "50%";
      pFill.style.height = `${Math.round((m.pitch - 0.5) * 100)}%`;
    } else {
      pFill.style.bottom = `${Math.round(m.pitch * 100)}%`;
      pFill.style.height = `${Math.round((0.5 - m.pitch) * 100)}%`;
    }
  }
  if (pCap) pCap.style.top = `${Math.round((1 - m.pitch) * 100)}%`;
  const st = (m.pitch - 0.5) * 4;
  document.getElementById("mValPitch").textContent = `${st > 0.05 ? "+" : ""}${st.toFixed(1)}`;

  const syncUni = (fillId, capId, valId, val) => {
    const f = document.getElementById(fillId), c = document.getElementById(capId), v = document.getElementById(valId);
    if (f) f.style.height = `${Math.round(val * 100)}%`;
    if (c) c.style.top = `${Math.round((1 - val) * 100)}%`;
    if (v) v.textContent = `${Math.round(val * 100)}%`;
  };
  syncUni("mFillVib", "mCapVib", "mValVib", m.vibrato);
  syncUni("mFillVel", "mCapVel", "mValVel", m.velocity);
  syncUni("mFillExpr", "mCapExpr", "mValExpr", m.expression);
}

function applyFaderValue(key, v) {
  v = clamp(v, 0, 1);
  state.meters[key] = v;
  if (key === "pitch") {
    sendLivePitchBend(v);
    updateMetersUI();
  } else if (key === "vibrato") {
    if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc: 1, value: Math.round(v * 127) });
    state.lfoCurve.depth = v;
    setParam("vibrato_depth", v, true);
    drawProCurves();
  } else if (key === "expression") {
    if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc: 11, value: Math.round(v * 127) });
    setParam("expression", v, true);
  } else {
    updateMetersUI();
  }
}

document.querySelectorAll(".tactile-fader-hit").forEach(hit => {
  const key = hit.dataset.meter;
  const defVal = parseFloat(hit.dataset.default || "0.5");
  const meterBox = hit.closest(".v-meter");

  if (meterBox) {
    meterBox.addEventListener("click", e => {
      if (state.midiLearnMode) {
        e.preventDefault(); e.stopPropagation();
        armMidiLearn("meter:" + key, meterBox);
      }
    });
  }

  const setFromEvent = e => {
    const rect = hit.getBoundingClientRect();
    const pad = 8;
    const v = clamp(1 - (e.clientY - (rect.top + pad)) / Math.max(20, rect.height - pad * 2), 0, 1);
    applyFaderValue(key, v);
  };

  hit.addEventListener("pointerdown", e => {
    if (state.midiLearnMode) return;
    e.preventDefault();
    if (key === "pitch" && pitchSpringRaf) { cancelAnimationFrame(pitchSpringRaf); pitchSpringRaf = null; }
    try { hit.setPointerCapture(e.pointerId); } catch (_) {}
    setFromEvent(e);
    const up = () => {
      window.removeEventListener("pointermove", setFromEvent);
      window.removeEventListener("pointerup", up);
      if (key === "pitch") {
        // Smooth spring-return back to 0.5 (8192 center)
        const stepSpring = () => {
          const diff = 0.5 - state.meters.pitch;
          if (Math.abs(diff) < 0.004) {
            applyFaderValue("pitch", 0.5);
            pitchSpringRaf = null;
            return;
          }
          applyFaderValue("pitch", state.meters.pitch + diff * 0.28);
          pitchSpringRaf = requestAnimationFrame(stepSpring);
        };
        pitchSpringRaf = requestAnimationFrame(stepSpring);
      }
    };
    window.addEventListener("pointermove", setFromEvent);
    window.addEventListener("pointerup", up);
  });

  hit.addEventListener("wheel", e => {
    e.preventDefault();
    if (key === "pitch" && pitchSpringRaf) { cancelAnimationFrame(pitchSpringRaf); pitchSpringRaf = null; }
    applyFaderValue(key, clamp(state.meters[key] + (e.deltaY < 0 ? 0.025 : -0.025), 0, 1));
  }, { passive: false });

  hit.addEventListener("dblclick", e => {
    e.preventDefault();
    applyFaderValue(key, defVal);
  });
});

// === SWAM-STYLE HORIZONTAL BORE / STRING PRESSURE VISUALIZER ===
function drawPressureBar() {
  const c = document.getElementById("pressureCanvas");
  if (!c || state.mode === "ensemble") return;
  const { ctx, w, h } = sizeCanvas(c);
  const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
  const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";
  ctx.clearRect(0, 0, w, h);

  const activeBoost = state.activeNotes.size > 0 ? 0.24 : 0;
  const energy = clamp(state.meters.expression * 0.72 + state.meters.velocity * 0.16 + state.stringExcite * 0.28 + activeBoost + state.aftertouch * 0.2, 0.04, 1.0);
  const pulse = 1 + Math.sin(state.wavePhase * 2.4) * (0.04 + state.meters.vibrato * 0.06);
  const barW = clamp(w * energy * pulse, 10, w);

  // Dynamic glowing air-column / bow-energy cone
  const grad = ctx.createLinearGradient(0, 0, barW, 0);
  grad.addColorStop(0, "rgba(255,255,255,0.12)");
  grad.addColorStop(0.35, accent);
  grad.addColorStop(0.85, accent2);
  grad.addColorStop(1, "#ffffff");

  const midY = h * 0.5;
  const halfH = Math.max(2.5, (h * 0.42) * (0.38 + energy * 0.62));
  ctx.beginPath();
  ctx.moveTo(0, midY - halfH * 0.45);
  ctx.quadraticCurveTo(barW * 0.55, midY - halfH, barW, midY);
  ctx.quadraticCurveTo(barW * 0.55, midY + halfH, 0, midY + halfH * 0.45);
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.globalAlpha = 0.85;
  ctx.shadowColor = accent;
  ctx.shadowBlur = 12;
  ctx.fill();
  ctx.shadowBlur = 0;
  ctx.globalAlpha = 1;

  // Subtle vertical acoustic pressure ticks
  ctx.strokeStyle = "rgba(5,8,14,0.45)";
  ctx.lineWidth = 1;
  for (let x = 14; x < w; x += 14) {
    ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke();
  }

  const valEl = document.getElementById("pressureBarVal");
  if (valEl) valEl.textContent = `${Math.round(energy * 100)}%`;
}

// === TOP FULL-WIDTH DARK-GLASS PHYSICS VIEWPORT (LIVE WAVE & BEZIER / H1-H16 / 7-BAND EQ) ===
function sizeCanvas(c) {
  const dpr = Math.min(window.devicePixelRatio || 1, 2);
  const w = c.clientWidth || 640, h = c.clientHeight || 158;
  if (c.width !== Math.floor(w * dpr) || c.height !== Math.floor(h * dpr)) {
    c.width = Math.floor(w * dpr); c.height = Math.floor(h * dpr);
  }
  const ctx = c.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return { ctx, w, h };
}

function drawPhysicsViewport() {
  const c = document.getElementById("physicsCanvas");
  if (!c || state.mode === "ensemble") return;
  const { ctx, w, h } = sizeCanvas(c);
  const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
  const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";

  ctx.clearRect(0, 0, w, h);

  // Subtle dark-glass oscilloscope grid
  ctx.strokeStyle = "rgba(255,255,255,0.055)";
  ctx.lineWidth = 1;
  for (let x = w / 10; x < w; x += w / 10) { ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, h); ctx.stroke(); }
  for (let y = h / 4; y < h; y += h / 4) { ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(w, y); ctx.stroke(); }

  if (state.vpTab === "wave") {
    const midY = h * 0.54;
    const vibMod = Math.sin(state.wavePhase * 2.1) * state.meters.vibrato * 0.32;
    const ampScale = (h * 0.32) * (0.48 + state.meters.expression * 0.52) * (1 + state.stringExcite * 0.22);

    // Secondary harmonic ghost ribbon
    ctx.beginPath();
    for (let x = 0; x <= w; x += 2) {
      const t = (x / w) * Math.PI * 6 + state.wavePhase * 0.8;
      const envFade = Math.exp(-Math.pow((x / w - 0.28) * 1.45, 2)) * 0.85 + 0.15;
      const y = midY - Math.sin(t * 1.5 + vibMod) * ampScale * 0.65 * envFade;
      if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = accent2;
    ctx.globalAlpha = 0.28;
    ctx.lineWidth = 1.6;
    ctx.stroke();
    ctx.globalAlpha = 1;

    // Primary Composite Modal Sine Wave (damped across X like Cello/Flute mockups)
    let norm = 0;
    for (let k = 0; k < 16; k++) norm += state.harmonics[k];
    norm = Math.max(norm, 1.0);

    ctx.beginPath();
    for (let x = 0; x <= w; x += 2) {
      const nx = x / w;
      const theta = nx * Math.PI * 6 + state.wavePhase;
      const damp = Math.exp(-nx * 1.45) * 0.92 + 0.12;
      let sum = 0;
      for (let k = 0; k < 8; k++) {
        sum += state.harmonics[k] * Math.sin((k + 1) * theta + vibMod * (k + 1) * 0.35);
      }
      const y = midY - (sum / (norm * 0.52)) * ampScale * damp;
      if (x === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = accent;
    ctx.lineWidth = 2.1;
    ctx.shadowColor = accent;
    ctx.shadowBlur = 11;
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Sweeping Glowing Dynamic Bezier Expression Curve Overlay (just like Cello mockup!)
    const bx0 = 26, by0 = h - 18;
    const bx1 = w * (0.28 + state.env.a * 0.22), by1 = h - 18 - state.env.curve * 18;
    const bx2 = w * (0.58 + state.env.d * 0.14), by2 = 34 + (1 - state.env.s) * 44;
    const bx3 = w - 26, by3 = 32;

    ctx.beginPath();
    ctx.moveTo(bx0, by0);
    ctx.bezierCurveTo(bx1, by1, bx2 - 60, by2, bx2, by2);
    ctx.quadraticCurveTo((bx2 + bx3) * 0.5, by2 - 4, bx3, by3);
    ctx.strokeStyle = accent2;
    ctx.lineWidth = 2.4;
    ctx.shadowColor = accent;
    ctx.shadowBlur = 14;
    ctx.stroke();
    ctx.shadowBlur = 0;

    // Glowing Bezier Nodes
    [[bx0, by0], [bx1, by1], [bx2, by2], [bx3, by3]].forEach(([px, py]) => {
      ctx.beginPath(); ctx.arc(px, py, 4.6, 0, Math.PI * 2);
      ctx.fillStyle = accent2; ctx.shadowColor = accent; ctx.shadowBlur = 10; ctx.fill();
      ctx.shadowBlur = 0;
      ctx.strokeStyle = "#080c14"; ctx.lineWidth = 1.4; ctx.stroke();
    });

    const f0 = midiToFreq(state.activeNote);
    let hSum = 0; for (let k = 1; k < 16; k++) hSum += state.harmonics[k] * state.harmonics[k];
    const thd = Math.min(99, Math.round((Math.sqrt(hSum) / Math.max(0.1, state.harmonics[0])) * 100));
    document.getElementById("scopeReadout").textContent = `f0 = ${f0.toFixed(1)} Hz · THD ${thd}%`;
  } else if (state.vpTab === "harmonics") {
    const padX = 24, padB = 22, padT = 36;
    const barW = (w - padX * 2) / 16;
    for (let i = 0; i < 16; i++) {
      const val = state.harmonics[i];
      const x = padX + i * barW + 4;
      const bw = Math.max(8, barW - 8);
      const bh = val * (h - padT - padB);
      const y = h - padB - bh;
      const grad = ctx.createLinearGradient(0, y, 0, h - padB);
      grad.addColorStop(0, i === 0 ? accent2 : accent);
      grad.addColorStop(1, "rgba(255,255,255,0.06)");
      ctx.fillStyle = grad;
      ctx.fillRect(x, y, bw, bh);
      ctx.fillStyle = "#ffffff";
      ctx.fillRect(x, y, bw, 2);
      ctx.fillStyle = "#8b9bb6";
      ctx.font = "9.5px monospace";
      ctx.textAlign = "center";
      ctx.fillText(`H${i + 1}`, x + bw / 2, h - 7);
    }
  } else {
    // 7-Band Studio EQ Curve
    const padX = 36;
    const pts = state.eqBands.map((b, i) => ({
      x: padX + (i / (state.eqBands.length - 1)) * (w - padX * 2),
      y: h * 0.56 - (b.gain / 12) * (h * 0.34),
      b
    }));
    ctx.strokeStyle = "rgba(255,255,255,0.16)";
    ctx.beginPath(); ctx.moveTo(0, h * 0.56); ctx.lineTo(w, h * 0.56); ctx.stroke();

    ctx.beginPath();
    ctx.moveTo(pts[0].x, pts[0].y);
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[Math.max(0, i - 1)], p1 = pts[i], p2 = pts[i + 1], p3 = pts[Math.min(pts.length - 1, i + 2)];
      ctx.bezierCurveTo(
        p1.x + (p2.x - p0.x) / 6, p1.y + (p2.y - p0.y) / 6,
        p2.x - (p3.x - p1.x) / 6, p2.y - (p3.y - p1.y) / 6,
        p2.x, p2.y
      );
    }
    ctx.strokeStyle = accent; ctx.lineWidth = 2.6; ctx.shadowColor = accent; ctx.shadowBlur = 12; ctx.stroke();
    ctx.shadowBlur = 0;

    pts.forEach(p => {
      ctx.beginPath(); ctx.arc(p.x, p.y, 5.5, 0, Math.PI * 2);
      ctx.fillStyle = accent2; ctx.fill(); ctx.strokeStyle = "#06090f"; ctx.lineWidth = 1.8; ctx.stroke();
      ctx.fillStyle = "#cbd5e1"; ctx.font = "9.5px monospace"; ctx.textAlign = "center";
      ctx.fillText(`${p.b.name} (${p.b.hz})`, p.x, h - 7);
    });
  }
}

function drawWaveLoop() {
  drawPhysicsViewport();
  drawPressureBar();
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

// Interactive Physics Viewport Pointer Handler
(function bindPhysicsCanvas() {
  const c = document.getElementById("physicsCanvas");
  let activeDrag = null;
  function handlePointer(e) {
    const rect = c.getBoundingClientRect();
    const x = e.clientX - rect.left, y = e.clientY - rect.top;
    const w = rect.width, h = rect.height;

    if (state.vpTab === "harmonics") {
      const padX = 24, padB = 22, padT = 36;
      const idx = Math.floor(((x - padX) / (w - padX * 2)) * 16);
      if (idx >= 0 && idx < 16) state.harmonics[idx] = clamp(1 - (y - padT) / (h - padT - padB), 0.005, 1);
    } else if (state.vpTab === "eq") {
      const padX = 36;
      if (activeDrag === null) {
        let best = 0, bestD = 999;
        state.eqBands.forEach((_, i) => {
          const bx = padX + (i / (state.eqBands.length - 1)) * (w - padX * 2);
          if (Math.abs(x - bx) < bestD) { bestD = Math.abs(x - bx); best = i; }
        });
        activeDrag = best;
      }
      state.eqBands[activeDrag].gain = clamp(((h * 0.56 - y) / (h * 0.34)) * 12, -12, 12);
      updateAudioGlobals();
      renderBodyEqSliders();
    } else {
      const nx = clamp((x - 26) / (w - 52), 0, 1);
      const ny = clamp(1 - (y - 32) / (h - 50), 0, 1);
      if (nx < 0.5) { state.env.a = clamp(nx * 1.4, 0.02, 1); state.env.curve = clamp(ny, 0.1, 0.95); }
      else { state.env.s = clamp(ny, 0.05, 1); state.env.d = clamp((nx - 0.4) * 1.5, 0.05, 1); }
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
  const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";
  ctx.clearRect(0, 0, w, h);

  // Subtle radar grid
  ctx.strokeStyle = "rgba(255,255,255,0.06)";
  ctx.lineWidth = 1;
  for (let i = 1; i < 4; i++) {
    ctx.beginPath(); ctx.moveTo((w * i) / 4, 0); ctx.lineTo((w * i) / 4, h); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(0, (h * i) / 4); ctx.lineTo(w, (h * i) / 4); ctx.stroke();
  }

  // ORTF Stereo Condenser Mic Pair at Top Center (matching Cello mockup!)
  const mx = w * 0.5, my = 18;
  ctx.strokeStyle = "#cbd5e1"; ctx.lineWidth = 2.6; ctx.lineCap = "round";
  ctx.beginPath(); ctx.moveTo(mx - 6, my); ctx.lineTo(mx - 15, my + 15); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(mx + 6, my); ctx.lineTo(mx + 15, my + 15); ctx.stroke();
  ctx.fillStyle = accent2;
  ctx.beginPath(); ctx.arc(mx - 15, my + 15, 2.5, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(mx + 15, my + 15, 2.5, 0, Math.PI * 2); ctx.fill();

  // Glowing Player Orb + Concentric Acoustic Ripples
  const sx = 16 + state.mic.x * (w - 32);
  const sy = 34 + state.mic.y * (h - 50);
  [16, 28, 40].forEach((r, idx) => {
    ctx.beginPath(); ctx.arc(sx, sy, r, 0, Math.PI * 2);
    ctx.strokeStyle = accent;
    ctx.globalAlpha = 0.28 - idx * 0.08;
    ctx.lineWidth = 1.3;
    ctx.stroke();
  });
  ctx.globalAlpha = 1;
  ctx.beginPath(); ctx.arc(sx, sy, 8, 0, Math.PI * 2);
  ctx.fillStyle = accent2; ctx.shadowColor = accent; ctx.shadowBlur = 14; ctx.fill();
  ctx.shadowBlur = 0;

  const deg = Math.round((state.mic.x - 0.5) * 90);
  const dist = (0.6 + state.mic.y * 3.8).toFixed(1);
  document.getElementById("micReadout").textContent = `${deg > 0 ? "+" : ""}${deg}° · ${dist}m`;
}

(function bindMicPad() {
  const c = document.getElementById("micPadCanvas");
  const move = e => {
    const r = c.getBoundingClientRect();
    state.mic.x = clamp((e.clientX - r.left) / r.width, 0, 1);
    state.mic.y = clamp((e.clientY - r.top) / r.height, 0, 1);
    state.params.angle = state.mic.x;
    state.params.room = clamp(state.mic.y, 0, 1);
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

// === MASTER VOLUME FADER ===
(function bindMasterFader() {
  const tr = document.getElementById("masterFader");
  const th = document.getElementById("masterThumb");
  const syncThumb = () => {
    const h = tr.clientHeight || 200;
    th.style.top = `${Math.round((1 - state.masterGain) * (h - 26))}px`;
  };
  const update = e => {
    const r = tr.getBoundingClientRect();
    state.masterGain = clamp(1 - (e.clientY - r.top) / r.height, 0, 1);
    syncThumb();
    updateAudioGlobals();
  };
  tr.addEventListener("pointerdown", e => {
    e.preventDefault(); update(e);
    const up = () => { window.removeEventListener("pointermove", update); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", update);
    window.addEventListener("pointerup", up);
  });
  setTimeout(syncThumb, 50);
})();

// === AUDIO-DAMAGE-CONTINUA-STYLE PRO PHYSICS KNOB MATRIX ===
function createContinuaKnobSvg(id, val, bipolar) {
  const angle = -135 + val * 270;
  const r = 20, cx = 26, cy = 26;
  const startDeg = bipolar ? -90 : -225;
  const endDeg = -225 + val * 270;
  const sRad = startDeg * Math.PI / 180;
  const eRad = endDeg * Math.PI / 180;
  const x1 = cx + r * Math.cos(sRad), y1 = cy + r * Math.sin(sRad);
  const x2 = cx + r * Math.cos(eRad), y2 = cy + r * Math.sin(eRad);
  const sweep = endDeg >= startDeg ? 1 : 0;
  const large = Math.abs(endDeg - startDeg) > 180 ? 1 : 0;
  const arcD = Math.abs(endDeg - startDeg) > 1.5
    ? `M ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${large} ${sweep} ${x2.toFixed(1)} ${y2.toFixed(1)}`
    : "";
  return `
    <svg class="c-knob-svg" viewBox="0 0 52 52" data-pro-knob="${id}" data-bipolar="${bipolar ? 1 : 0}">
      <circle cx="26" cy="26" r="20" fill="none" stroke="rgba(255,255,255,0.09)" stroke-width="3.2" stroke-dasharray="94.5 36" transform="rotate(135 26 26)"/>
      <path class="ck-arc" d="${arcD}" fill="none" stroke="var(--accent)" stroke-width="3.2" stroke-linecap="round"/>
      <circle cx="26" cy="26" r="14.5" fill="#111622" stroke="rgba(255,255,255,0.18)" stroke-width="1"/>
      <circle cx="26" cy="26" r="11.5" fill="#0b0f18" stroke="rgba(0,0,0,0.6)" stroke-width="1"/>
      <g class="ck-ptr" transform="rotate(${angle} 26 26)">
        <line x1="26" y1="24" x2="26" y2="13" stroke="var(--accent2)" stroke-width="2.4" stroke-linecap="round"/>
      </g>
    </svg>`;
}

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
    const defVal = proDefault(pr);
    const val = state.params[pr.id] !== undefined ? state.params[pr.id] : defVal;
    const card = document.createElement("div");
    card.className = "c-knob-card";
    card.dataset.midiLearn = "param:" + pr.id;
    let learnedCc = null;
    for (const [cc, tgt] of Object.entries(state.midiMap || {})) {
      if (tgt === "param:" + pr.id) { learnedCc = cc; break; }
    }
    card.innerHTML = `
      ${createContinuaKnobSvg(pr.id, val, pr.bipolar)}
      <span class="c-knob-name" title="${pr.name}">${pr.name}</span>
      <span class="c-knob-val" data-pro-num="${pr.id}">${pr.bipolar ? ((val - 0.5) * 200).toFixed(0) + "%" : Math.round(val * 100) + "%"}</span>
      <div class="c-knob-badges">
        <span class="nrpn-badge">NRPN ${pr.nrpn}</span>
        ${learnedCc !== null ? `<span class="cc-badge">CC ${learnedCc} ★</span>` : (pr.cc !== null ? `<span class="cc-badge">CC ${mappedCC(pr)}</span>` : "")}
      </div>`;
    card.addEventListener("click", e => {
      if (state.midiLearnMode) {
        e.preventDefault(); e.stopPropagation();
        armMidiLearn("param:" + pr.id, card);
      }
    });
    const svg = card.querySelector(".c-knob-svg");
    svg.addEventListener("pointerdown", e => {
      if (state.midiLearnMode) return;
      e.preventDefault();
      try { svg.setPointerCapture(e.pointerId); } catch (_) {}
      const startY = e.clientY;
      const startVal = state.params[pr.id] ?? defVal;
      const move = ev => setParam(pr.id, clamp(startVal + (startY - ev.clientY) / 130, 0, 1));
      const up = () => { window.removeEventListener("pointermove", move); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", move);
      window.addEventListener("pointerup", up);
    });
    svg.addEventListener("wheel", e => {
      e.preventDefault();
      const cur = state.params[pr.id] ?? defVal;
      setParam(pr.id, clamp(cur + (e.deltaY < 0 ? 0.025 : -0.025), 0, 1));
    }, { passive: false });
    svg.addEventListener("dblclick", () => setParam(pr.id, defVal));
    list.appendChild(card);
  });
}

function updateProSliderVisual(id, val) {
  const svg = document.querySelector(`.c-knob-svg[data-pro-knob="${id}"]`);
  const num = document.querySelector(`[data-pro-num="${id}"]`);
  if (svg) {
    const bipolar = svg.dataset.bipolar === "1";
    const angle = -135 + val * 270;
    const r = 20, cx = 26, cy = 26;
    const startDeg = bipolar ? -90 : -225;
    const endDeg = -225 + val * 270;
    const sRad = startDeg * Math.PI / 180;
    const eRad = endDeg * Math.PI / 180;
    const x1 = cx + r * Math.cos(sRad), y1 = cy + r * Math.sin(sRad);
    const x2 = cx + r * Math.cos(eRad), y2 = cy + r * Math.sin(eRad);
    const sweep = endDeg >= startDeg ? 1 : 0;
    const large = Math.abs(endDeg - startDeg) > 180 ? 1 : 0;
    const arcD = Math.abs(endDeg - startDeg) > 1.5
      ? `M ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${large} ${sweep} ${x2.toFixed(1)} ${y2.toFixed(1)}`
      : "";
    svg.querySelector(".ck-arc").setAttribute("d", arcD);
    svg.querySelector(".ck-ptr").setAttribute("transform", `rotate(${angle} 26 26)`);
    if (num) num.textContent = bipolar ? `${((val - 0.5) * 200).toFixed(0)}%` : `${Math.round(val * 100)}%`;
  } else if (num) {
    num.textContent = `${Math.round(val * 100)}%`;
  }
}

// === INTERACTIVE MULTI-NODE ADSR / FILTER / LFO BEZIER CURVES ===
function drawProCurves() {
  const accent = getComputedStyle(document.body).getPropertyValue("--accent").trim() || "#f59e0b";
  const accent2 = getComputedStyle(document.body).getPropertyValue("--accent2").trim() || "#fbbf24";

  // 1. ADSR Envelope Curve
  const c1 = document.getElementById("curveAdsrCanvas");
  if (c1 && c1.clientWidth > 0) {
    const { ctx, w, h } = sizeCanvas(c1);
    ctx.clearRect(0, 0, w, h);
    ctx.strokeStyle = "rgba(255,255,255,0.06)";
    for (let i = 1; i < 4; i++) { ctx.beginPath(); ctx.moveTo(0, (h*i)/4); ctx.lineTo(w, (h*i)/4); ctx.stroke(); }
    const p0 = [12, h - 14];
    const p1 = [12 + state.env.a * (w * 0.28), 18];
    const p2 = [p1[0] + state.env.d * (w * 0.30), 18 + (1 - state.env.s) * (h - 32)];
    const p3 = [Math.min(w - 18, p2[0] + w * 0.16), p2[1]];
    const p4 = [Math.min(w - 10, p3[0] + state.env.r * (w * 0.22)), h - 14];

    ctx.beginPath();
    ctx.moveTo(p0[0], p0[1]);
    ctx.quadraticCurveTo(p0[0] + (p1[0]-p0[0])*0.4, p0[1] - (p0[1]-p1[1])*state.env.curve, p1[0], p1[1]);
    ctx.quadraticCurveTo(p1[0] + (p2[0]-p1[0])*0.35, p2[1], p2[0], p2[1]);
    ctx.lineTo(p3[0], p3[1]);
    ctx.quadraticCurveTo(p3[0] + (p4[0]-p3[0])*0.35, p4[1], p4[0], p4[1]);
    ctx.strokeStyle = accent; ctx.lineWidth = 2.4; ctx.shadowColor = accent; ctx.shadowBlur = 10; ctx.stroke();
    ctx.shadowBlur = 0;

    [p1, p2, p4].forEach(([nx, ny]) => {
      ctx.beginPath(); ctx.arc(nx, ny, 5, 0, Math.PI * 2);
      ctx.fillStyle = accent2; ctx.fill(); ctx.strokeStyle = "#06090f"; ctx.lineWidth = 1.6; ctx.stroke();
    });
    const rEl = document.getElementById("curveAdsrReadout");
    if (rEl) rEl.textContent = `A ${Math.round(state.env.a*800)}ms · D ${Math.round(state.env.d*1100)}ms · S ${Math.round(state.env.s*100)}%`;
  }

  // 2. Resonant Filter Contour
  const c2 = document.getElementById("curveFilterCanvas");
  if (c2 && c2.clientWidth > 0) {
    const { ctx, w, h } = sizeCanvas(c2);
    ctx.clearRect(0, 0, w, h);
    ctx.strokeStyle = "rgba(255,255,255,0.06)";
    for (let i = 1; i < 4; i++) { ctx.beginPath(); ctx.moveTo(0, (h*i)/4); ctx.lineTo(w, (h*i)/4); ctx.stroke(); }
    const fc = state.filterCurve;
    const cutX = 24 + fc.cutoff * (w - 48);
    const peakY = clamp(h * 0.45 - fc.q * (h * 0.34), 14, h * 0.48);

    ctx.beginPath();
    ctx.moveTo(8, h * 0.46);
    ctx.lineTo(Math.max(12, cutX - 38), h * 0.46);
    ctx.quadraticCurveTo(cutX - 12, h * 0.46, cutX, peakY);
    ctx.quadraticCurveTo(cutX + 18, h * 0.56, Math.min(w - 8, cutX + 58), h - 12);
    ctx.lineTo(w - 8, h - 12);
    ctx.strokeStyle = accent2; ctx.lineWidth = 2.4; ctx.shadowColor = accent2; ctx.shadowBlur = 10; ctx.stroke();
    ctx.shadowBlur = 0;

    ctx.beginPath(); ctx.arc(cutX, peakY, 5.5, 0, Math.PI * 2);
    ctx.fillStyle = accent; ctx.fill(); ctx.strokeStyle = "#06090f"; ctx.lineWidth = 1.6; ctx.stroke();
    const fEl = document.getElementById("curveFilterReadout");
    if (fEl) fEl.textContent = `Cut ${Math.round(fc.cutoff*100)}% · Q ${Math.round(fc.q*100)}%`;
  }

  // 3. Vibrato / Exciter LFO Wave
  const c3 = document.getElementById("curveLfoCanvas");
  if (c3 && c3.clientWidth > 0) {
    const { ctx, w, h } = sizeCanvas(c3);
    ctx.clearRect(0, 0, w, h);
    ctx.strokeStyle = "rgba(255,255,255,0.08)";
    ctx.beginPath(); ctx.moveTo(0, h * 0.5); ctx.lineTo(w, h * 0.5); ctx.stroke();
    const lc = state.lfoCurve;
    const cycles = 1.5 + lc.rate * 4.5;
    const amp = (h * 0.36) * (0.25 + lc.depth * 0.75);
    ctx.beginPath();
    for (let x = 8; x <= w - 8; x += 2) {
      const nx = (x - 8) / (w - 16);
      const ph = Math.pow(nx, 0.55 + lc.skew * 0.9) * cycles * Math.PI * 2;
      const y = h * 0.5 - Math.sin(ph) * amp;
      if (x === 8) ctx.moveTo(x, y); else ctx.lineTo(x, y);
    }
    ctx.strokeStyle = accent; ctx.lineWidth = 2.3; ctx.shadowColor = accent; ctx.shadowBlur = 10; ctx.stroke();
    ctx.shadowBlur = 0;
    const nxNode = 16 + lc.rate * (w - 32), nyNode = h * 0.5 - amp;
    ctx.beginPath(); ctx.arc(nxNode, nyNode, 5.2, 0, Math.PI * 2);
    ctx.fillStyle = accent2; ctx.fill(); ctx.strokeStyle = "#06090f"; ctx.lineWidth = 1.6; ctx.stroke();
    const lEl = document.getElementById("curveLfoReadout");
    if (lEl) lEl.textContent = `${(1.8 + lc.rate * 7.2).toFixed(1)} Hz · Depth ${Math.round(lc.depth*100)}%`;
  }
}

(function bindProCurves() {
  const c1 = document.getElementById("curveAdsrCanvas");
  if (c1) {
    const mv = e => {
      const r = c1.getBoundingClientRect();
      const nx = clamp((e.clientX - r.left) / r.width, 0, 1);
      const ny = clamp(1 - (e.clientY - r.top) / r.height, 0, 1);
      if (nx < 0.35) { state.env.a = clamp(nx * 2.4, 0.01, 1); state.env.curve = clamp(ny, 0.15, 0.95); }
      else if (nx < 0.72) { state.env.d = clamp((nx - 0.25) * 1.8, 0.04, 1); state.env.s = clamp(ny, 0.05, 1); }
      else { state.env.r = clamp((nx - 0.65) * 2.5, 0.04, 1); releaseSec = clamp(state.env.r * 2.5, 0.05, 2.5); updateReleaseKnobUI(); }
      drawProCurves();
    };
    c1.addEventListener("pointerdown", e => {
      e.preventDefault(); mv(e);
      const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", up);
    });
  }
  const c2 = document.getElementById("curveFilterCanvas");
  if (c2) {
    const mv = e => {
      const r = c2.getBoundingClientRect();
      state.filterCurve.cutoff = clamp((e.clientX - r.left) / r.width, 0.06, 0.96);
      state.filterCurve.q = clamp(1 - (e.clientY - r.top) / r.height, 0.05, 0.95);
      if (sordinoFilter && audioCtx) {
        sordinoFilter.frequency.setTargetAtTime(600 + state.filterCurve.cutoff * 15400, audioCtx.currentTime, 0.03);
        sordinoFilter.Q.setTargetAtTime(0.6 + state.filterCurve.q * 7.5, audioCtx.currentTime, 0.03);
      }
      drawProCurves();
    };
    c2.addEventListener("pointerdown", e => {
      e.preventDefault(); mv(e);
      const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", up);
    });
  }
  const c3 = document.getElementById("curveLfoCanvas");
  if (c3) {
    const mv = e => {
      const r = c3.getBoundingClientRect();
      state.lfoCurve.rate = clamp((e.clientX - r.left) / r.width, 0.05, 0.98);
      state.lfoCurve.depth = clamp(1 - (e.clientY - r.top) / r.height, 0, 1);
      applyFaderValue("vibrato", state.lfoCurve.depth);
      drawProCurves();
    };
    c3.addEventListener("pointerdown", e => {
      e.preventDefault(); mv(e);
      const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); };
      window.addEventListener("pointermove", mv); window.addEventListener("pointerup", up);
    });
  }
})();

function renderBodyEqSliders() {
  const wrap = document.getElementById("bodyEqSliders");
  if (!wrap) return;
  wrap.innerHTML = "";
  state.eqBands.forEach((b, idx) => {
    const row = document.createElement("div");
    row.className = "param-row";
    row.innerHTML = `
      <div class="param-top">
        <span class="param-name">${b.name} Band</span>
        <span class="nrpn-badge">${b.hz}</span>
      </div>
      <div class="param-slider-wrap">
        <input class="param-slider" type="range" min="-12" max="12" step="0.2" value="${b.gain.toFixed(1)}" />
        <span class="param-num">${b.gain >= 0 ? "+" : ""}${b.gain.toFixed(1)}dB</span>
      </div>`;
    const inp = row.querySelector("input"), num = row.querySelector(".param-num");
    inp.oninput = e => {
      state.eqBands[idx].gain = +e.target.value;
      num.textContent = `${state.eqBands[idx].gain >= 0 ? "+" : ""}${state.eqBands[idx].gain.toFixed(1)}dB`;
      updateAudioGlobals();
    };
    wrap.appendChild(row);
  });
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

  const px = 16 + state.morph.x * (w - 32), py = 16 + state.morph.y * (h - 32);
  ctx.strokeStyle = accent; ctx.globalAlpha = 0.28;
  [[0,0],[w,0],[0,h],[w,h]].forEach(([cx,cy]) => { ctx.beginPath(); ctx.moveTo(cx,cy); ctx.lineTo(px,py); ctx.stroke(); });
  ctx.globalAlpha = 1;

  ctx.beginPath(); ctx.arc(px, py, 11, 0, Math.PI * 2);
  ctx.fillStyle = accent; ctx.shadowColor = accent; ctx.shadowBlur = 15; ctx.fill();
  ctx.shadowBlur = 0;
  ctx.beginPath(); ctx.arc(px, py, 4.5, 0, Math.PI * 2); ctx.fillStyle = accent2; ctx.fill();
  document.getElementById("morphReadout").textContent = `X ${Math.round(state.morph.x*100)}% · Y ${Math.round(state.morph.y*100)}%`;

  const mw = document.getElementById("morphWeights");
  if (mw) {
    const a = Math.round((1 - state.morph.x) * (1 - state.morph.y) * 100);
    const b = Math.round(state.morph.x * (1 - state.morph.y) * 100);
    const cW = Math.round((1 - state.morph.x) * state.morph.y * 100);
    const d = Math.max(0, 100 - a - b - cW);
    mw.innerHTML = `
      <div class="param-row"><span class="param-name">A · Warm Acoustic</span><span class="param-num">${a}%</span></div>
      <div class="param-row"><span class="param-name">B · Harmonic Glass</span><span class="param-num">${b}%</span></div>
      <div class="param-row"><span class="param-name">C · Sub-Resonant</span><span class="param-num">${cW}%</span></div>
      <div class="param-row"><span class="param-name">D · Bowed Metal</span><span class="param-num">${d}%</span></div>`;
  }
}

(function bindMorphPad() {
  const c = document.getElementById("morphCanvas");
  const move = e => {
    const r = c.getBoundingClientRect();
    state.morph.x = clamp((e.clientX - r.left) / r.width, 0, 1);
    state.morph.y = clamp((e.clientY - r.top) / r.height, 0, 1);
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

  ctx.strokeStyle = "rgba(255,255,255,0.08)";
  ctx.lineWidth = 1.2;
  [0.24, 0.44, 0.64, 0.84].forEach(ry => {
    ctx.beginPath();
    ctx.ellipse(w * 0.5, h * 0.92, w * (0.2 + (1 - ry) * 0.36), h * (0.14 + (1 - ry) * 0.62), 0, Math.PI, 0);
    ctx.stroke();
  });

  const ox = state.ortf.x * w, oy = state.ortf.y * h;
  ctx.fillStyle = "rgba(56,189,248,0.09)";
  ctx.beginPath(); ctx.moveTo(ox, oy); ctx.arc(ox, oy, 110, -Math.PI * 0.82, -Math.PI * 0.18); ctx.closePath(); ctx.fill();
  ctx.strokeStyle = "#38bdf8"; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(ox - 10, oy); ctx.lineTo(ox - 24, oy - 18); ctx.moveTo(ox + 10, oy); ctx.lineTo(ox + 24, oy - 18); ctx.stroke();
  ctx.fillStyle = "#e2e8f0"; ctx.font = "9px monospace"; ctx.textAlign = "center";
  ctx.fillText("ORTF STEREO PAIR", ox, oy + 16);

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
      <span class="stage-tag" style="text-align:center;">${inst.family}</span>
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
      k.addEventListener("pointerdown", e => { e.preventDefault(); noteOn(m - state.transpose); });
      k.addEventListener("pointerup", () => noteOff(m - state.transpose));
      k.addEventListener("pointerleave", () => { if (state.activeNotes.has(m)) noteOff(m - state.transpose); });
      wrap.appendChild(k);
      whiteIdx++;
    } else {
      const k = document.createElement("div");
      k.className = `key-b ${inR ? "in-range" : "out"}`;
      k.dataset.midi = m;
      k.style.left = `${(whiteIdx / whites.length) * 100}%`;
      k.addEventListener("pointerdown", e => { e.preventDefault(); e.stopPropagation(); noteOn(m - state.transpose); });
      k.addEventListener("pointerup", () => noteOff(m - state.transpose));
      k.addEventListener("pointerleave", () => { if (state.activeNotes.has(m)) noteOff(m - state.transpose); });
      wrap.appendChild(k);
    }
  }
}

function highlightKey(midi, on) {
  const el = document.querySelector(`[data-midi="${midi}"]`);
  if (el) el.classList.toggle("active", on);
}

// === COMPUTER KEYBOARD PLAYABILITY + SHIFT SUSTAIN PEDAL ===
const KEY_MAP = { a:0, w:1, s:2, e:3, d:4, f:5, t:6, g:7, y:8, h:9, u:10, j:11, k:12 };
const heldKeys = new Set();
window.addEventListener("keydown", e => {
  if (e.key === "Escape") { document.getElementById("browserModal").classList.remove("open"); return; }
  if (e.key === "Shift") {
    shiftSustainDown = true;
    if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc: 64, value: 127 });
    const b = document.getElementById("shiftSustainBadge");
    if (b) { b.style.borderColor = "var(--accent)"; b.style.color = "var(--accent2)"; b.textContent = "SHIFT: SUSTAIN ON"; }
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

// === LIVE WEB MIDI API + MIDI LEARN (DIRECT TO RUST WASM AUDIOWORKLET) ===
let midiAccessObj = null;
let midiFlashTimer = null;

function flashMidiActivity() {
  const btn = document.getElementById("midiLearnBtn");
  if (!btn) return;
  btn.classList.add("activity");
  if (midiFlashTimer) clearTimeout(midiFlashTimer);
  midiFlashTimer = setTimeout(() => btn.classList.remove("activity"), 120);
}

function updateMidiButtonUI() {
  const btn = document.getElementById("midiLearnBtn");
  const lbl = document.getElementById("midiBtnLabel");
  if (!btn || !lbl) return;
  btn.classList.toggle("connected", state.midiDevices > 0);
  btn.classList.toggle("learning", state.midiLearnMode);
  if (state.midiLearnMode) {
    lbl.textContent = state.midiLearnTarget ? "MOVE HW CC..." : "MIDI LEARN";
  } else {
    lbl.textContent = `MIDI · ${state.midiDevices}`;
  }
}

function toggleMidiLearn() {
  state.midiLearnMode = !state.midiLearnMode;
  state.midiLearnTarget = null;
  document.body.classList.toggle("midi-learn-active", state.midiLearnMode);
  document.querySelectorAll(".midi-armed").forEach(el => el.classList.remove("midi-armed"));
  updateMidiButtonUI();
  if (!midiAccessObj) initWebMidi();
}

function armMidiLearn(targetKey, el) {
  document.querySelectorAll(".midi-armed").forEach(x => x.classList.remove("midi-armed"));
  state.midiLearnTarget = targetKey;
  if (el) el.classList.add("midi-armed");
  updateMidiButtonUI();
}

function handleMidiMessage(ev) {
  const data = ev.data;
  if (!data || data.length < 2) return;
  flashMidiActivity();
  const status = data[0] & 0xF0;
  const d1 = data[1] & 0x7F;
  const d2 = data.length > 2 ? (data[2] & 0x7F) : 0;

  if (status === 0x90 && d2 > 0) {
    // Note On
    noteOn(d1, d2 / 127);
  } else if (status === 0x80 || (status === 0x90 && d2 === 0)) {
    // Note Off with real hardware release velocity
    noteOff(d1, d2 || 64);
  } else if (status === 0xE0) {
    // 14-bit Pitch Bend
    const val14 = (d2 << 7) | d1;
    state.meters.pitch = val14 / 16383;
    sendLivePitchBend(state.meters.pitch);
    updateMetersUI();
  } else if (status === 0xD0) {
    // Channel Aftertouch -> live bore/bow pressure & expression
    const norm = d1 / 127;
    state.aftertouch = norm;
    if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc: 11, value: d1 });
    state.meters.expression = clamp(0.25 + norm * 0.75, 0, 1);
    updateMetersUI();
  } else if (status === 0xB0) {
    // Control Change
    const cc = d1, val = d2, norm = val / 127;
    if (state.midiLearnMode && state.midiLearnTarget) {
      state.midiMap[cc] = state.midiLearnTarget;
      const boundTarget = state.midiLearnTarget;
      state.midiLearnTarget = null;
      document.querySelectorAll(".midi-armed").forEach(el => el.classList.remove("midi-armed"));
      if (boundTarget.startsWith("meter:")) {
        const mk = boundTarget.slice(6);
        const tagMap = { pitch: "faderTagPitch", vibrato: "faderTagVib", velocity: "faderTagVel", expression: "faderTagExpr" };
        const tEl = document.getElementById(tagMap[mk]);
        if (tEl) tEl.textContent = `CC ${cc} ★`;
      } else {
        renderEasyKnobs();
        renderProMatrix();
      }
      updateMidiButtonUI();
    }

    // Apply learned CC mapping first
    const mapped = state.midiMap[cc];
    if (mapped) {
      if (mapped.startsWith("meter:")) applyFaderValue(mapped.slice(6), norm);
      else if (mapped.startsWith("param:")) setParam(mapped.slice(6), norm);
    }

    // Standard hardware CC routing
    if (cc === 1) {
      applyFaderValue("vibrato", norm);
    } else if (cc === 11) {
      applyFaderValue("expression", norm);
    } else if (cc === 64) {
      const down = val >= 64;
      shiftSustainDown = down;
      if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc: 64, value: val });
      const b = document.getElementById("shiftSustainBadge");
      if (b) {
        b.style.borderColor = down ? "var(--accent)" : "";
        b.style.color = down ? "var(--accent2)" : "";
        b.textContent = down ? "SUSTAIN: ON" : "SHIFT: Sustain";
      }
      if (!down) {
        [...sustainedRustNotes].forEach(m => { if (!state.activeNotes.has(m)) releaseRustVoice(m); });
        sustainedRustNotes.clear();
      }
    } else if (state.inst.family === "flutes") {
      const spec = state.inst.pro.find(p => mappedCC(p) === cc);
      if (spec) setParam(spec.id, norm);
      else if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc, value: val });
    } else if (cc === 20) {
      setParam("flutter_tongue", norm);
    } else if (cc === 22) {
      setParam("growl", norm);
    } else if (cc === 26) {
      setParam("mute", norm);
    } else {
      const spec = (state.inst.pro || []).find(p => p.cc === cc);
      if (spec) setParam(spec.id, norm);
      else if (wasmWorkletReady) sendWasmMsg({ type: "cc", cc, value: val });
    }
  }
}

async function initWebMidi() {
  if (!navigator.requestMIDIAccess) return;
  try {
    midiAccessObj = await navigator.requestMIDIAccess({ sysex: false });
    const bindInputs = () => {
      let count = 0;
      midiAccessObj.inputs.forEach(inp => {
        inp.onmidimessage = handleMidiMessage;
        count++;
      });
      state.midiDevices = count;
      updateMidiButtonUI();
    };
    bindInputs();
    midiAccessObj.onstatechange = bindInputs;
  } catch (err) {
    console.warn("Web MIDI unavailable:", err);
  }
}

// === CUSTOM BRUSHED-METAL RELEASE MINI ROTARY KNOB ===
function updateReleaseKnobUI() {
  const norm = clamp((releaseSec - 0.05) / 2.45, 0, 1);
  const angle = -135 + norm * 270;
  const r = 12.5, cx = 16, cy = 16;
  const sRad = (-225) * Math.PI / 180;
  const eRad = (-225 + norm * 270) * Math.PI / 180;
  const x1 = cx + r * Math.cos(sRad), y1 = cy + r * Math.sin(sRad);
  const x2 = cx + r * Math.cos(eRad), y2 = cy + r * Math.sin(eRad);
  const large = norm * 270 > 180 ? 1 : 0;
  const arc = document.getElementById("relKnobArc");
  const ptr = document.getElementById("relKnobPtr");
  const valEl = document.getElementById("releaseVal");
  if (arc) arc.setAttribute("d", norm > 0.01 ? `M ${x1.toFixed(1)} ${y1.toFixed(1)} A ${r} ${r} 0 ${large} 1 ${x2.toFixed(1)} ${y2.toFixed(1)}` : "");
  if (ptr) ptr.setAttribute("transform", `rotate(${angle.toFixed(1)} 16 16)`);
  if (valEl) valEl.textContent = releaseSec.toFixed(2) + "s";
}

(function bindReleaseKnob() {
  const svg = document.getElementById("releaseKnobSvg");
  if (!svg) return;
  const setRel = sec => {
    releaseSec = clamp(sec, 0.05, 2.5);
    state.env.r = clamp(releaseSec / 2.5, 0.02, 1.0);
    updateReleaseKnobUI();
    drawProCurves();
  };
  svg.addEventListener("pointerdown", e => {
    e.preventDefault();
    try { svg.setPointerCapture(e.pointerId); } catch (_) {}
    const sy = e.clientY, sRel = releaseSec;
    const mv = ev => setRel(sRel + (sy - ev.clientY) / 70);
    const up = () => { window.removeEventListener("pointermove", mv); window.removeEventListener("pointerup", up); };
    window.addEventListener("pointermove", mv);
    window.addEventListener("pointerup", up);
  });
  svg.addEventListener("wheel", e => {
    e.preventDefault();
    setRel(releaseSec + (e.deltaY < 0 ? 0.06 : -0.06));
  }, { passive: false });
  svg.addEventListener("dblclick", () => setRel(0.55));
  updateReleaseKnobUI();
})();

// === NAVIGATION & UI EVENT WIRING ===
function setProDeckTab(tab) {
  state.proDeckTab = tab;
  document.querySelectorAll(".pro-deck-tab").forEach(b => b.classList.toggle("active", b.dataset.protab === tab));
  document.querySelectorAll(".pro-subview").forEach(v => v.classList.toggle("active", v.id === "proview-" + tab));
  if (tab === "curves") setTimeout(drawProCurves, 20);
  if (tab === "morph") setTimeout(drawMorphPad, 20);
  if (tab === "eq") setVpTab("eq");
}

function setVpTab(vp) {
  state.vpTab = vp;
  document.querySelectorAll(".vp-tab").forEach(b => b.classList.toggle("active", b.dataset.vp === vp));
  document.getElementById("vpPresets").style.display = vp === "harmonics" ? "flex" : "none";
}

function setMode(mode) {
  state.mode = mode;
  document.body.setAttribute("data-mode", mode);
  document.querySelectorAll(".mode-btn").forEach(b => b.classList.toggle("active", b.dataset.mode === mode));
  setTimeout(() => { drawMicPad(); drawMorphPad(); drawHallStage(); drawProCurves(); }, 30);
}

document.querySelectorAll(".pro-deck-tab").forEach(btn => {
  btn.onclick = () => setProDeckTab(btn.dataset.protab);
});

document.querySelectorAll(".vp-tab").forEach(btn => {
  btn.onclick = () => setVpTab(btn.dataset.vp);
});

document.querySelectorAll(".mode-btn").forEach(btn => {
  btn.onclick = () => setMode(btn.dataset.mode);
});

// Collapsible Sidebar Toggle & Quick Search
const sidebarBtn = document.getElementById("sidebarToggleBtn");
const workspaceShell = document.getElementById("workspaceShell");
if (sidebarBtn && workspaceShell) {
  if (window.innerWidth < 1080) {
    workspaceShell.classList.add("sidebar-collapsed");
    sidebarBtn.classList.remove("active");
  }
  sidebarBtn.onclick = () => {
    const collapsed = workspaceShell.classList.toggle("sidebar-collapsed");
    sidebarBtn.classList.toggle("active", !collapsed);
    setTimeout(() => { drawMicPad(); drawMorphPad(); drawProCurves(); }, 260);
  };
}
const sbSearch = document.getElementById("sidebarSearch");
if (sbSearch) {
  sbSearch.oninput = e => { state.sidebarSearch = e.target.value; renderSidebarList(); };
}

// MIDI Learn Button
const midiBtn = document.getElementById("midiLearnBtn");
if (midiBtn) midiBtn.onclick = toggleMidiLearn;

// Preset Bar Prev / Next / Modal Open
document.getElementById("browserToggle").onclick = () => {
  document.getElementById("browserModal").classList.add("open");
  setTimeout(() => document.getElementById("instSearch").focus(), 40);
};
document.getElementById("closeModalBtn").onclick = () => document.getElementById("browserModal").classList.remove("open");
document.getElementById("browserModal").onclick = e => {
  if (e.target.id === "browserModal") e.target.classList.remove("open");
};
document.getElementById("prevInstBtn").onclick = () => {
  const idx = SCHEMA.findIndex(x => x.id === state.inst.id);
  selectInstrument(SCHEMA[(idx - 1 + SCHEMA.length) % SCHEMA.length]);
};
document.getElementById("nextInstBtn").onclick = () => {
  const idx = SCHEMA.findIndex(x => x.id === state.inst.id);
  selectInstrument(SCHEMA[(idx + 1) % SCHEMA.length]);
};
document.getElementById("instSearch").oninput = e => { state.search = e.target.value; renderBrowserList(); };

// Reset, Panic, Transpose, Audition
document.getElementById("resetBtn").onclick = () => {
  state.eqBands.forEach(b => b.gain = 0);
  state.wear = { age: 0.15, mech: 0.12, humidity: 0.45, fatigue: 0.10, thermal: 0.15 };
  state.transpose = 0;
  releaseSec = 0.55;
  updateReleaseKnobUI();
  document.getElementById("transVal").textContent = "0";
  renderWearRack();
  selectInstrument(state.inst);
};
document.getElementById("panicBtn").onclick = panicAll;
document.getElementById("octDown").onclick = () => { state.octave = clamp(state.octave - 1, 1, 7); document.getElementById("octReadout").textContent = "C" + state.octave; };
document.getElementById("octUp").onclick = () => { state.octave = clamp(state.octave + 1, 1, 7); document.getElementById("octReadout").textContent = "C" + state.octave; };
document.getElementById("transDown").onclick = () => { state.transpose = clamp(state.transpose - 1, -12, 12); document.getElementById("transVal").textContent = state.transpose > 0 ? "+" + state.transpose : state.transpose; };
document.getElementById("transUp").onclick = () => { state.transpose = clamp(state.transpose + 1, -12, 12); document.getElementById("transVal").textContent = state.transpose > 0 ? "+" + state.transpose : state.transpose; };
document.getElementById("auditionChordBtn").onclick = () => {
  const base = clamp(60, state.inst.range[0], state.inst.range[1] - 7);
  [base, base + 4, base + 7].forEach((n, i) => {
    setTimeout(() => noteOn(n, 0.78), i * 110);
    setTimeout(() => noteOff(n), 780 + i * 110);
  });
};

// Body & Timbre quick actions
document.getElementById("openEqVpBtn").onclick = () => setVpTab("eq");
document.getElementById("openHarmVpBtn").onclick = () => setVpTab("harmonics");
document.getElementById("flatEqBtn").onclick = () => { state.eqBands.forEach(b => b.gain = 0); renderBodyEqSliders(); updateAudioGlobals(); };
document.getElementById("jumpEnsembleBtn").onclick = () => setMode("ensemble");

// Harmonic Presets
document.querySelectorAll("[data-hpreset]").forEach(btn => {
  btn.onclick = () => {
    const pr = btn.dataset.hpreset;
    if (pr === "natural") state.harmonics = [...(FAMILY_META[state.inst.family] || FAMILY_META.strings).harmonics];
    else if (pr === "odd") state.harmonics = Array.from({length:16}, (_,i) => i % 2 === 0 ? Math.pow(0.75, i/2) : 0.03);
    else if (pr === "bright") state.harmonics = Array.from({length:16}, (_,i) => Math.pow(0.88, i));
    else if (pr === "bell") state.harmonics = [1, 0.12, 0.65, 0.08, 0.48, 0.34, 0.06, 0.28, 0.04, 0.22, 0.16, 0.03, 0.12, 0.02, 0.09, 0.05];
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

window.addEventListener("resize", () => { drawMicPad(); drawMorphPad(); drawHallStage(); drawProCurves(); });

// === BOOT ===
renderSidebarFamFilters();
renderFamilyFilters();
renderWearRack();
renderEnsemblePanels();
selectInstrument(SCHEMA[0]);
drawMorphPad();
drawHallStage();
drawProCurves();
initWebMidi();
logMoan("SYMP Multi-Instance Rack online · 4 concert sections mounted", "ok");
logMoan("Moan Default Resolver: Auto-mapped CC11 Expression, CC1 Vibrato, CC64 Sustain", "warn");
requestAnimationFrame(drawWaveLoop);
</script>
<!-- studio-plus --><link rel="stylesheet" href="studio_plus.css"><script src="studio_plus_data.js"></script><script src="studio_plus.js"></script>
</body>
</html>
"""

final_html = HTML.replace("__SCHEMA_JSON__", schema_json)
with open(OUT_PATH, "w", encoding="utf-8") as f:
    f.write(final_html)

print(f"Built {OUT_PATH} ({len(final_html):,} bytes, {len(schema_data)} instruments)")
