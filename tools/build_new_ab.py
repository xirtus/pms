#!/usr/bin/env python3
"""Build a loudness-matched side-by-side Reference vs PMS A/B listening page
for all 16 newly calibrated instruments + fixed Bb Trumpet / Bb Flugelhorn."""
import os
import subprocess
import sys
import time
import wave
import numpy as np

CACHE_VER = int(time.time())

ROOT = "/Users/xmacbookm5/Projects/pms-education"
OUT_DIR = os.path.join(ROOT, "docs", "pms-studio", "ab_clips")
HTML_OUT = os.path.join(ROOT, "docs", "pms-studio", "new_instruments_ab.html")
os.makedirs(OUT_DIR, exist_ok=True)

sys.path.insert(0, os.path.join(ROOT, "tools"))
from pms_studio_server import render_rust_wav


def normalize_and_save_wav(src_path, dst_path, max_sec=4.2):
    """Decode any WAV/FLAC via ffmpeg to 48kHz stereo PCM16, trim, and peak-normalize to -3 dBFS."""
    tmp = dst_path + ".tmp.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-i", src_path, "-t", f"{max_sec:.2f}",
         "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", tmp],
        check=True,
    )
    with wave.open(tmp, "rb") as w:
        raw = w.readframes(w.getnframes())
    os.remove(tmp)
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    peak = np.max(np.abs(x)) if len(x) else 1.0
    if peak > 1e-6:
        x = x * (0.7079 / peak)  # -3 dBFS
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(dst_path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())


def save_pms_wav(inst_id, notes, dur, hold, vel, dst_path, controls=None):
    raw_wav = render_rust_wav(inst_id, notes, dur=dur, hold=hold, vel=vel, controls=controls or {})
    x = np.frombuffer(raw_wav[44:], dtype=np.int16).astype(np.float64) / 32768.0
    peak = np.max(np.abs(x)) if len(x) else 1.0
    if peak > 1e-6:
        x = x * (0.7079 / peak)
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(dst_path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())


# (group, title, ref_path_or_None, pms_id, notes, dur, hold, vel, controls, note_label)
CASES = [
    # Mallets & Idiophones
    ("Mallets & Idiophones", "Rosewood Marimba — C5",
     f"{ROOT}/ref/mallets/marimba/06_grid_C5_m72_v90.wav",
     "marimba", [72], 2.8, 0.6, 90, None, "C5 (mf) · Pianoteq Marimba Original"),
    ("Mallets & Idiophones", "Rosewood Marimba — G4",
     f"{ROOT}/ref/mallets/marimba/05_grid_G4_m67_v90.wav",
     "marimba", [67], 2.9, 0.6, 90, None, "G4 (mf) · Pianoteq Marimba Original"),
    ("Mallets & Idiophones", "Motor Vibraphone — C4",
     f"{ROOT}/ref/mallets/vibraphone/02_grid_C4_m60_v90.wav",
     "vibraphone", [60], 4.2, 1.8, 90, None, "C4 (mf) · Pianoteq Vibraphone"),
    ("Mallets & Idiophones", "Motor Vibraphone — G4",
     f"{ROOT}/ref/mallets/vibraphone/03_grid_G4_m67_v90.wav",
     "vibraphone", [67], 4.2, 1.8, 90, None, "G4 (mf) · Pianoteq Vibraphone"),
    ("Mallets & Idiophones", "Concert Celesta — C5",
     f"{ROOT}/ref/mallets/celesta/03_grid_C5_m72_v90.wav",
     "celesta", [72], 3.8, 1.2, 90, None, "C5 (mf) · Pianoteq Celesta"),
    ("Mallets & Idiophones", "Steelpan Drums — C5",
     f"{ROOT}/ref/mallets/steelpan/04_grid_C5_m72_v90.wav",
     "steelpan", [72], 3.6, 0.8, 90, None, "C5 (mf) · Pianoteq Steelpan"),
    ("Mallets & Idiophones", "Steelpan Drums — G4",
     f"{ROOT}/ref/mallets/steelpan/03_grid_G4_m67_v90.wav",
     "steelpan", [67], 3.8, 0.8, 90, None, "G4 (mf) · Pianoteq Steelpan"),
    ("Mallets & Idiophones", "Tubular Bells — C4 (Timoshenko + Hertzian)",
     "/Users/xmacbookm5/Downloads/TubularBells SFZ+FLAC-20241130/samples/C4_f_01.flac",
     "tubular_bells", [60], 4.2, 2.2, 105, None, "C4 (f) · Studio Tubular Bells FLAC"),
    ("Mallets & Idiophones", "Tubular Bells — C5 (Timoshenko + Hertzian)",
     "/Users/xmacbookm5/Downloads/TubularBells SFZ+FLAC-20241130/samples/C5_ff_01.flac",
     "tubular_bells", [72], 4.2, 2.2, 118, None, "C5 (ff) · Studio Tubular Bells FLAC"),
    ("Mallets & Idiophones", "Acoustic Bongos — High Open (Macho)",
     f"{ROOT}/ref/hand_perc/bongos/BongoH_Hit1_v2_rr1_Mid.wav",
     "bongos", [62], 1.6, 0.3, 100, None, "Macho (MIDI 62) · VCSL CC0"),
    ("Mallets & Idiophones", "Acoustic Congas — Open Conga",
     f"{ROOT}/ref/hand_perc/congas/Conga_HitN_v2_rr1_Sum.wav",
     "congas", [52], 1.8, 0.3, 100, None, "Open Conga (MIDI 52) · VCSL CC0"),

    # Free-Reeds
    ("Free-Reeds", "Chromatic Harmonica — C4",
     f"{ROOT}/ref/freereeds/harmonica/Hohner-Super64_Normal_C4.wav",
     "harmonica", [60], 2.8, 2.0, 95, None, "C4 · VCSL Hohner Super 64 CC0"),
    ("Free-Reeds", "Concert Accordion — C5",
     f"{ROOT}/ref/freereeds/accordion/button_accordion_hn_C5.wav",
     "accordion", [72], 2.8, 2.0, 95, None, "C5 · FreePats Accordion CC0"),
    ("Free-Reeds", "Tango Bandoneon — C4",
     f"{ROOT}/ref/freereeds/bandoneon/vienna_button_reed_C.wav",
     "bandoneon", [60], 2.8, 2.0, 95, None, "C4 · Freesound CC0"),
    ("Free-Reeds", "Pump Reed Organ (Harmonium) — C3",
     f"{ROOT}/ref/freereeds/reed_organ/harmonium_C3.wav",
     "reed_organ", [48], 3.0, 2.2, 95, None, "C3 · Freesound Harmonium CC0"),

    # Organs
    ("Organs", "Cathedral Pipe Organ — C4",
     f"{ROOT}/ref/organs/pipe_organ/Rode_Man3Open_C4.wav",
     "pipe_organ", [60], 3.6, 2.2, 100, None, "C4 Plenum · VCSL Rode_Man3Open CC0"),
    ("Organs", "Tonewheel Organ — C4",
     f"{ROOT}/ref/organs/tonewheel_organ/Drawbar_C4.wav",
     "tonewheel_organ", [60], 3.2, 2.2, 100, None, "C4 Drawbar · FreePats CC0"),

    # Didgeridoo
    ("Didgeridoo", "Yidaki Didgeridoo — User Reference (A1 / 55 Hz)",
     f"{ROOT}/ref/didgeridoo/user_didge_ref.wav",
     "didgeridoo", [33], 4.2, 3.6, 100, {"rhythm_depth": 0.25}, "A1 (55 Hz) · Your Reference Sample (85780_14771-lq.ogg)"),
    ("Didgeridoo", "Yidaki Didgeridoo — Low Drone (~50 Hz / G#1)",
     f"{ROOT}/ref/didgeridoo/yidaki_172m_a.wav",
     "didgeridoo", [32], 4.0, 3.4, 100, {"rhythm_depth": 0.35}, "G#1 · 1.72m Eucalyptus Yidaki CC0"),
    ("Didgeridoo", "Flared Mago Didgeridoo — Rhythmic Drone (D#2)",
     f"{ROOT}/ref/didgeridoo/yogis_trip_rhythm.wav",
     "mago_didgeridoo", [39], 4.0, 3.4, 104, {"rhythm_depth": 0.65, "tongue_slap": 0.5}, "D#2 · Flared Rhythmic Didgeridoo CC0"),
    ("Didgeridoo", "Acid Resonant Didgeridoo — Aphex-Style Drone (D2)",
     None,
     "acid_didgeridoo", [38], 4.0, 3.5, 110, {"rhythm_depth": 0.72, "acid_drive": 0.7, "acid_reso": 0.65}, "D2 · PMS Acid Drone Mode (No Ref)"),

    # Fixed High-Brass Check (vs Alto Trombone Benchmark)
    ("Fixed High-Brass (vs Alto Trombone)", "Alto Trombone — F4 (Benchmark Reference)",
     None,
     "alto_trombone", [65], 2.2, 1.5, 100, {"expression": 0.78}, "F4 · Flagship Brass Benchmark"),
    ("Fixed High-Brass (vs Alto Trombone)", "Bb Trumpet — F4 (Overhauled)",
     None,
     "bb_trumpet", [65], 2.2, 1.5, 100, {"expression": 0.78}, "F4 · Overhauled Lip/Shockwave/Bell"),
    ("Fixed High-Brass (vs Alto Trombone)", "C Trumpet — G4 (Overhauled)",
     None,
     "c_trumpet", [67], 2.2, 1.5, 100, {"expression": 0.78}, "G4 · Overhauled Lip/Shockwave/Bell"),
    ("Fixed High-Brass (vs Alto Trombone)", "Piccolo Trumpet — G5 (Overhauled)",
     None,
     "piccolo_trumpet", [79], 2.2, 1.5, 100, {"expression": 0.78}, "G5 · Overhauled Lip/Shockwave/Bell"),
    ("Fixed High-Brass (vs Alto Trombone)", "Bb Flugelhorn — F4 (Overhauled)",
     None,
     "bb_flugelhorn", [65], 2.2, 1.5, 100, {"expression": 0.78}, "F4 · Warm Velvet Flugelhorn"),
    ("Fixed High-Brass (vs Alto Trombone)", "Eb Flugelhorn — Bb4 (Overhauled)",
     None,
     "eb_flugelhorn", [70], 2.2, 1.5, 100, {"expression": 0.78}, "Bb4 · Warm Velvet Flugelhorn"),

    # Piano Overhaul & Preserved Dream Electric Piano
    ("Concert Grand & New Dream EP", "Concert Grand — C4 (Recalibrated Steinway D)",
     f"{ROOT}/ref/piano/steinway_d/05_grid_C4_m60_v90.wav",
     "concert_grand", [60], 3.8, 2.0, 90, None, "C4 (mf) · NY Steinway D Classical Ref"),
    ("Concert Grand & New Dream EP", "Concert Grand — C5 (Recalibrated Steinway D)",
     f"{ROOT}/ref/piano/steinway_d/06_grid_C5_m72_v90.wav",
     "concert_grand", [72], 3.8, 2.0, 90, None, "C5 (mf) · NY Steinway D Classical Ref"),
    ("Concert Grand & New Dream EP", "Dream Electric Piano — C4 (Saved Original Voice)",
     None,
     "dream_ep", [60], 3.8, 2.0, 90, None, "C4 (mf) · 100th PMS Instrument (Exact Original Voice)"),
]

rows_by_group = {}
for idx, (grp, title, ref_path, pms_id, notes, dur, hold, vel, ctrls, sub) in enumerate(CASES):
    slug = f"{idx:02d}_{pms_id}"
    ref_rel = None
    if ref_path and os.path.exists(ref_path):
        ref_file = f"{slug}_ref.wav"
        normalize_and_save_wav(ref_path, os.path.join(OUT_DIR, ref_file), max_sec=dur)
        ref_rel = f"ab_clips/{ref_file}?v={CACHE_VER}"
    pms_file = f"{slug}_pms.wav"
    save_pms_wav(pms_id, notes, dur, hold, vel, os.path.join(OUT_DIR, pms_file), ctrls)
    pms_rel = f"ab_clips/{pms_file}?v={CACHE_VER}"
    rows_by_group.setdefault(grp, []).append((title, sub, ref_rel, pms_rel))
    print(f"[OK] {title}")

html = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>PMS v2.3 — New Instruments Reference vs Synth A/B Listening Room</title>
<style>
  :root { --bg:#0d1016; --card:#151a24; --border:#252d3d; --text:#e8edf5; --dim:#8b97ad; --ref:#38bdf8; --pms:#f59e0b; }
  * { box-sizing:border-box; }
  body { margin:0; padding:28px 20px 64px; background:var(--bg); color:var(--text); font-family:Inter,-apple-system,BlinkMacSystemFont,sans-serif; max-width:1080px; margin-inline:auto; }
  h1 { margin:0 0 6px; font-size:24px; letter-spacing:-0.02em; }
  .lead { color:var(--dim); margin:0 0 24px; font-size:14px; line-height:1.5; }
  h2 { margin:28px 0 12px; font-size:15px; text-transform:uppercase; letter-spacing:0.08em; color:#9fb2cc; border-bottom:1px solid var(--border); padding-bottom:6px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(460px,1fr)); gap:12px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:14px 16px; }
  .title { font-weight:600; font-size:15px; margin-bottom:2px; }
  .sub { font-size:12px; color:var(--dim); margin-bottom:10px; }
  .pair { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
  .slot { background:#0f131b; border:1px solid #202736; border-radius:8px; padding:8px 10px; }
  .slot.ref .lbl { color:var(--ref); }
  .slot.pms .lbl { color:var(--pms); }
  .lbl { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.06em; margin-bottom:6px; display:flex; justify-content:space-between; }
  audio { width:100%; height:32px; }
  .solo { grid-column:1 / -1; }
  .nav { margin-bottom:16px; font-size:13px; }
  .nav a { color:var(--ref); text-decoration:none; }
</style>
</head>
<body>
<div class="nav"><a href="/">← Back to PMS Studio (100 Instruments)</a></div>
<h1>PMS v2.3 — Reference vs. Synth A/B Listening Room</h1>
<p class="lead">Every clip is loudness-matched to <b>-3 dBFS peak</b> at 48 kHz stereo so you can judge pure tone, attack, modal ringing, and realism without volume bias. Playing any clip automatically pauses others.</p>
"""

for grp, items in rows_by_group.items():
    html += f"<h2>{grp}</h2><div class='grid'>\n"
    for title, sub, ref_rel, pms_rel in items:
        html += f"<div class='card'><div class='title'>{title}</div><div class='sub'>{sub}</div><div class='pair'>"
        if ref_rel:
            html += f"<div class='slot ref'><div class='lbl'>Reference</div><audio controls preload='none' src='{ref_rel}'></audio></div>"
            html += f"<div class='slot pms'><div class='lbl'>PMS Synth</div><audio controls preload='none' src='{pms_rel}'></audio></div>"
        else:
            html += f"<div class='slot pms solo'><div class='lbl'>PMS Synth</div><audio controls preload='none' src='{pms_rel}'></audio></div>"
        html += "</div></div>\n"
    html += "</div>\n"

html += """
<script>
document.addEventListener('play', e => {
  document.querySelectorAll('audio').forEach(a => { if (a !== e.target) { a.pause(); a.currentTime = 0; } });
}, true);
</script>
</body>
</html>
"""

with open(HTML_OUT, "w", encoding="utf-8") as f:
    f.write(html)
print(f"Wrote {HTML_OUT}")
