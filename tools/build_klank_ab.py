#!/usr/bin/env python3
"""Build a VRIL-styled side-by-side Acoustic Reference vs. Klank Pure-Rust
A/B Listening Room (loudness-matched to -3 dBFS peak)."""
import os
import subprocess
import time
import wave
import numpy as np

CACHE_VER = int(time.time())
ROOT = "/Users/xmacbookm5/Projects/pms-education"
REF_DIR = os.environ.get("KLANK_REF_DIR", os.path.join(ROOT, "ref", "klank", "wavs"))
OUT_DIR = os.path.join(ROOT, "docs", "pms-studio", "ab_clips")
HTML_OUT = os.path.join(ROOT, "docs", "pms-studio", "klank_ab.html")
os.makedirs(OUT_DIR, exist_ok=True)


def norm_ref(src_name, slug, max_sec):
    src = os.path.join(REF_DIR, src_name)
    if not os.path.exists(src):
        return None
    dst = os.path.join(OUT_DIR, f"{slug}_ref.wav")
    tmp = dst + ".tmp.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-t", f"{max_sec:.2f}",
         "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", tmp],
        check=True,
    )
    with wave.open(tmp, "rb") as w:
        raw = w.readframes(w.getnframes())
    os.remove(tmp)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    peak = np.max(np.abs(x)) if len(x) else 1.0
    if peak > 1e-6:
        x = x * (0.7079 / peak)
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(dst, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())
    return f"ab_clips/{slug}_ref.wav?v={CACHE_VER}"


CASES = [
    ("Drums & Snares", "Maple Snare — Single Hit (C4, v100)", "snare_1_n60_v100.wav", "pd_snare_1", 2.4, "Membrane + Snare Noise + Givens FDN"),
    ("Drums & Snares", "Wire Brush Snare — Wire Sweep (C4, v100)", "snare_1_brush_n60_v100.wav", "pd_snare_brush", 2.8, "Extended HF Brush Wash"),
    ("Drums & Snares", "Sub Kick 808 — C2, v100", "analog_kick_808_n36_v100.wav", "pd_kick_808", 2.4, "Sub-harmonic Pitch Envelope + Resonator"),
    ("Drums & Snares", "Concert Bass Drum — Deep Concert (C3, v100)", "big_drum_2_n48_v100.wav", "pd_big_drum", 2.8, "Deep Membrane + Long Low T60"),
    ("Drums & Snares", "Odaiko Taiko — C3, v100", "mallet_taiko_n48_v100.wav", "pd_mallet_taiko", 2.8, "Felt Mallet + Large Barrel Body"),
    ("Hand Percussion", "High Bongo — C4, v100", "hi_bongo_n60_v100.wav", "pd_hi_bongo", 1.8, "Crisp Bessel Modes + 400 ms Decay"),
    ("Hand Percussion", "Studio Conga — C4, v100", "conga_1_n60_v100.wav", "pd_conga_1", 2.2, "von Kármán Tension Glide + Shell"),
    ("Hand Percussion", "Dayan Tabla — C4, v100", "hi_tabla_n60_v100.wav", "pd_hi_tabla", 2.2, "Harmonic Syahi Modal Ring"),
    ("Hand Percussion", "Mid Tabla — C4, v100", "mid_tabla_n60_v100.wav", "pd_mid_tabla", 2.2, "Harmonic Syahi Modal Ring"),
    ("Hand Percussion", "Goblet Darbuka — C4, v100", "darbuka_1_n60_v100.wav", "pd_darbuka_1", 2.2, "Goblet Resonator + Crisp Doum/Tek"),
    ("Cymbals, Bells & Metals", "Bronze Crash — C4, v100", "crash_n60_v100.wav", "pd_crash", 3.6, "Coprime FDN Diffuser + Extended HF Wash"),
    ("Cymbals, Bells & Metals", "Tight Hi-Hat — C4, v100", "hihat_electroacoustic_n60_v100.wav", "pd_hihat_electro", 1.8, "Metallic Modal + Tight Sizzle"),
    ("Cymbals, Bells & Metals", "Cathedral Bell — C4, v100", "bell_2_n60_v100.wav", "pd_bell_2", 3.6, "Inharmonic Givens Matrix + 3.2s Ring"),
    ("Cymbals, Bells & Metals", "Iron Cowbell — C4, v100", "cowbell_1_n60_v100.wav", "pd_cowbell_1", 2.0, "Dual-Mode Metallic Box"),
    ("Shakers, Claps & Synth", "Studio Clap — C4, v100", "claps_1_n60_v100.wav", "pd_claps_1", 1.8, "Multi-Tap Burst Exciter + Room"),
    ("Shakers, Claps & Synth", "Bead Cabasa — C4, v100", "cabasa_shaker_n60_v100.wav", "pd_cabasa_shaker", 1.4, "Granular High-Density Bead Noise"),
    ("Shakers, Claps & Synth", "Pluck Synth Bass — C3, v100", "synth_bass_90s_n48_v100.wav", "pd_synth_bass_90s", 2.4, "Chromatic Keyboard-Tracked Resonator"),
    ("Continuous Roll Energy Physics", "Bronze Crash — 8-Hit Fast Roll (100 ms spacing)", "crash_roll8.wav", "pd_crash_roll8", 3.8, "Energy-Accumulating Waveguide (+8.6 dB buildup)"),
    ("Continuous Roll Energy Physics", "Maple Snare — 8-Hit Fast Roll (100 ms spacing)", "snare_1_roll8.wav", "pd_snare_roll8", 2.8, "Controlled In-Loop Saturation"),
]

rows = {}
for grp, title, ref_wav, slug, dur, sub in CASES:
    ref_rel = norm_ref(ref_wav, slug, dur)
    pms_rel = f"ab_clips/{slug}_pms.wav?v={CACHE_VER}"
    rows.setdefault(grp, []).append((title, sub, ref_rel, pms_rel))

html = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>KLANK — Acoustic Reference vs. Pure-Rust A/B Room</title>
<style>
  :root { --bg:#090c12; --card:#111827; --border:rgba(160,185,225,0.16); --text:#e6eefb; --dim:#8a9bb8; --ref:#38bdf8; --pms:#a855f7; }
  * { box-sizing:border-box; }
  body { margin:0; padding:28px 20px 64px; background:radial-gradient(ellipse 80% 50% at 50% 0%, #131c2e 0%, #090c12 65%, #05070b 100%); color:var(--text); font-family:-apple-system,BlinkMacSystemFont,"SF Pro Display","Inter",sans-serif; max-width:1120px; margin-inline:auto; }
  h1 { margin:0 0 6px; font-size:24px; letter-spacing:0.02em; background:linear-gradient(90deg,#fff,#7dd3fc 60%,#c084fc); -webkit-background-clip:text; background-clip:text; color:transparent; }
  .lead { color:var(--dim); margin:0 0 24px; font-size:14px; line-height:1.5; }
  h2 { margin:28px 0 12px; font-size:13px; text-transform:uppercase; letter-spacing:0.12em; color:#7dd3fc; border-bottom:1px solid var(--border); padding-bottom:6px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(480px,1fr)); gap:12px; }
  .card { background:linear-gradient(180deg,rgba(24,34,54,0.72),rgba(9,13,22,0.92)); border:1px solid var(--border); border-radius:12px; padding:14px 16px; }
  .title { font-weight:600; font-size:15px; margin-bottom:2px; }
  .sub { font-size:12px; color:var(--dim); margin-bottom:10px; }
  .pair { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
  .slot { background:#0a0f18; border:1px solid rgba(160,185,225,0.12); border-radius:8px; padding:8px 10px; }
  .slot.ref .lbl { color:var(--ref); }
  .slot.pms .lbl { color:var(--pms); }
  .lbl { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.08em; margin-bottom:6px; }
  audio { width:100%; height:32px; }
  .nav { display:flex; gap:18px; margin-bottom:16px; font-size:13px; }
  .nav a { color:var(--ref); text-decoration:none; font-weight:600; }
</style>
</head>
<body>
<div class="nav">
  <a href="klank.html">✦ Open Klank Studio UI</a>
  <a href="/">← Back to PMS Studio (101 Instruments)</a>
</div>
<h1>KLANK — Acoustic Reference vs. Pure-Rust A/B Room</h1>
<p class="lead">Every pair is loudness-matched to <b>-3 dBFS peak</b> at 48 kHz stereo. Reference clips are offline acoustic benchmarks; Klank clips were synthesized by our zero-dependency pure-Rust <code>KlankEngine</code> modal &amp; waveguide engine.</p>
"""

for grp, items in rows.items():
    html += f"<h2>{grp}</h2><div class='grid'>\n"
    for title, sub, ref_rel, pms_rel in items:
        html += f"<div class='card'><div class='title'>{title}</div><div class='sub'>{sub}</div><div class='pair'>"
        if ref_rel:
            html += f"<div class='slot ref'><div class='lbl'>Acoustic Reference</div><audio controls preload='none' src='{ref_rel}'></audio></div>"
        html += f"<div class='slot pms'><div class='lbl'>Klank Pure-Rust</div><audio controls preload='none' src='{pms_rel}'></audio></div>"
        html += "</div></div>\n"
    html += "</div>\n"

html += """<script>
document.addEventListener('play', e => {
  document.querySelectorAll('audio').forEach(a => { if (a !== e.target) { a.pause(); a.currentTime = 0; } });
}, true);
</script>
</body></html>
"""
with open(HTML_OUT, "w", encoding="utf-8") as f:
    f.write(html)
print(f"Wrote {HTML_OUT} ({sum(len(v) for v in rows.values())} pairs)")
