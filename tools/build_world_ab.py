#!/usr/bin/env python3
"""Build the loudness-matched (-3 dBFS, cache-busted) A/B Listening Room for all 22
World & Historic instruments — including idiomatic arpeggio / strum / roll / chord
phrases for all 8 World & Folk Plucked Strings."""
import glob
import os
import struct
import subprocess
import sys
import tempfile
import time
import wave
import numpy as np

ROOT = "/Users/xmacbookm5/Projects/pms-education"
PMS_BENCH = os.path.join(ROOT, "target", "release", "pms_bench")
sys.path.insert(0, os.path.join(ROOT, "tools"))
from pms_studio_server import render_rust_wav, float32_wav_to_pcm16

VER = int(time.time())
OUT_CLIPS = os.path.join(ROOT, "docs", "pms-studio", "world_ab_clips")
HTML_OUT = os.path.join(ROOT, "docs", "pms-studio", "world_instruments_ab.html")
os.makedirs(OUT_CLIPS, exist_ok=True)


def pick_wav(folder, prefer=None):
    wavs = sorted(glob.glob(os.path.join(ROOT, folder, "*.wav")))
    if not wavs:
        return None
    if prefer:
        for kw in prefer:
            for w in wavs:
                if kw.lower() in os.path.basename(w).lower():
                    return w
    return wavs[0]


def norm_ref(src, dst, max_sec=3.8):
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
    pk = np.max(np.abs(x)) if len(x) else 1.0
    if pk > 1e-6:
        x *= 0.7079 / pk
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(dst, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())


def save_pcm_norm(raw_pcm_wav, dst):
    x = np.frombuffer(raw_pcm_wav[44:], dtype=np.int16).astype(np.float64) / 32768.0
    pk = np.max(np.abs(x)) if len(x) else 1.0
    if pk > 1e-6:
        x *= 0.7079 / pk
    pcm = np.clip(np.round(x * 32767.0), -32768, 32767).astype(np.int16)
    with wave.open(dst, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(48000)
        w.writeframes(pcm.tobytes())


def render_phrase(inst_id, note_events, dur, dst, controls=None):
    """Render a multi-note idiomatic phrase via pms_bench stdin script."""
    with tempfile.TemporaryDirectory(prefix="pms_phr_") as td:
        out_f32 = os.path.join(td, "out.wav")
        lines = [f"clip {inst_id} {dur:.3f} {out_f32} 2026"]
        for k, v in (controls or {}).items():
            lines.append(f"0.0 set {k} {v:.4f}")
        ev = []
        for t_on, note, vel, hold in note_events:
            ev.append((t_on, f"{t_on:.4f} on {int(note)} {int(vel)}"))
            t_off = min(dur - 0.15, t_on + hold)
            if t_off > t_on + 0.04:
                ev.append((t_off, f"{t_off:.4f} off {int(note)}"))
        ev.sort(key=lambda x: x[0])
        lines.extend(cmd for _, cmd in ev)
        subprocess.run(
            [PMS_BENCH],
            input=("\n".join(lines) + "\n").encode("utf-8"),
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        pcm_wav = float32_wav_to_pcm16(open(out_f32, "rb").read())
    save_pcm_norm(pcm_wav, dst)


# Idiomatic phrases (t_on, midi_note, velocity, hold_sec)
def guitar_strum_arp():
    # Em9 -> Cmaj7 -> G -> Dsus4 fingerpicked strum & arpeggio
    chords = [
        (0.00, [40, 47, 52, 55, 59, 66]),
        (1.40, [48, 52, 55, 59, 64]),
        (2.75, [43, 47, 50, 55, 59, 67]),
        (4.10, [50, 57, 62, 66, 69]),
    ]
    ev = []
    for t0, ch in chords:
        for i, n in enumerate(ch):
            ev.append((t0 + i * 0.032, n, 92 + (i % 2) * 8, 1.25))
        # Arpeggio pick-back
        for j, n in enumerate(reversed(ch[-3:])):
            ev.append((t0 + 0.55 + j * 0.22, n, 82, 0.7))
    return ev, 5.8


def banjo_scruggs_roll():
    # Classic G-major Scruggs 3-finger roll (G -> C -> D7 -> G)
    pat = [
        67, 59, 62, 67, 59, 62, 67, 62,
        60, 64, 67, 60, 64, 67, 72, 67,
        62, 66, 69, 72, 69, 66, 62, 69,
        67, 59, 62, 67, 71, 74, 79,
    ]
    return [(i * 0.145, n, 96 + (14 if i % 4 == 0 else 0), 0.38) for i, n in enumerate(pat)], 5.2


def mandolin_folk():
    # Bright bluegrass chop + fast double-stop melody
    notes = [
        (0.00, 62, 102, 0.35), (0.00, 69, 96, 0.35),
        (0.28, 66, 95, 0.28), (0.50, 69, 104, 0.35),
        (0.75, 74, 108, 0.50), (1.15, 73, 96, 0.28),
        (1.38, 71, 98, 0.28), (1.60, 69, 102, 0.45),
        (2.05, 67, 98, 0.28), (2.28, 66, 94, 0.28),
        (2.50, 64, 98, 0.35), (2.80, 62, 106, 1.10), (2.80, 69, 96, 1.10),
    ]
    return notes, 4.4


def sitar_raga():
    # Raga Yaman / Bhairav expressive pluck + sympathetic shimmer
    notes = [
        (0.00, 48, 92, 2.4),  # drone Sa
        (0.15, 60, 100, 0.9), (0.75, 62, 95, 0.6), (1.20, 64, 104, 0.8),
        (1.80, 66, 106, 0.7), (2.30, 67, 110, 1.2), (3.00, 72, 112, 1.4),
        (3.75, 71, 96, 0.5), (4.10, 67, 102, 1.2),
    ]
    return notes, 5.8


def koto_pentatonic():
    # Hirajoshi pentatonic koto phrase + sweep
    notes = [
        (0.00, 62, 102, 1.1), (0.38, 64, 94, 0.9), (0.76, 65, 98, 0.9),
        (1.14, 69, 106, 1.2), (1.65, 70, 96, 0.9), (2.05, 74, 110, 1.4),
        # Classic cascading koto sweep
        (2.75, 62, 85, 1.3), (2.82, 64, 88, 1.3), (2.89, 65, 92, 1.3),
        (2.96, 69, 96, 1.3), (3.03, 70, 100, 1.3), (3.10, 74, 106, 1.6),
    ]
    return notes, 5.2


def guzheng_gliss():
    # D major pentatonic sweeping glissando + plucked melody
    scale = [50, 52, 54, 57, 59, 62, 64, 66, 69, 71, 74, 76, 78, 81]
    ev = [(i * 0.055, n, 82 + i * 2, 1.8) for i, n in enumerate(scale)]
    ev += [
        (1.30, 74, 106, 1.2), (1.85, 71, 96, 0.9), (2.35, 69, 102, 1.1),
        (2.95, 66, 98, 0.9), (3.40, 62, 108, 1.6),
    ]
    return ev, 5.4


def oud_maqam():
    # Hijaz / Arabic Oud phrase
    notes = [
        (0.00, 50, 102, 0.9), (0.45, 51, 94, 0.5), (0.80, 54, 104, 0.7),
        (1.30, 55, 100, 0.6), (1.70, 57, 108, 0.9), (2.30, 58, 96, 0.5),
        (2.65, 62, 110, 1.0), (3.25, 58, 96, 0.45), (3.55, 57, 100, 0.5),
        (3.90, 54, 96, 0.5), (4.25, 50, 106, 1.2),
    ]
    return notes, 5.6


SINGLE_CASES = [
    # World Winds, Bowed & Hand Perc (rebuilt Shakuhachi, Pan Flute, Erhu!)
    ("World Winds, Bowed & Hand Percussion (Pass 2)", "Great Highland Bagpipes", "ref/world_winds/bagpipes", ["A4", "G4"], "bagpipes", [67], 3.2, 2.6, 100, None),
    ("World Winds, Bowed & Hand Percussion (Pass 2)", "Japanese Shakuhachi (Aeroacoustic Jet Waveguide)", "ref/world_winds/shakuhachi", ["blow_11", "blow_10", "blow"], "shakuhachi", [77], 3.2, 2.4, 96, None),
    ("World Winds, Bowed & Hand Percussion (Pass 2)", "Andean Pan Flute (Stopped -z^{-D/2} Jet Waveguide)", "ref/world_winds/pan_flute", ["zanka", "D"], "pan_flute", [62], 3.0, 2.2, 95, None),
    ("World Winds, Bowed & Hand Percussion (Pass 2)", "Chinese Erhu (Helmholtz Stick-Slip Bowed String)", "ref/world_winds/erhu", ["erhu_d5", "D5"], "erhu", [62], 3.2, 2.4, 98, None),
    ("World Winds, Bowed & Hand Percussion (Pass 2)", "Indian Tabla (Dayan + Bayan)", "ref/world_winds/tabla", ["na", "long"], "tabla", [60], 2.0, 0.4, 105, None),
    ("World Winds, Bowed & Hand Percussion (Pass 2)", "West African Djembe", "ref/world_winds/djembe", ["lo", "mid"], "djembe", [52], 1.8, 0.3, 105, None),

    # Historical/Funk Keys & Orchestral Mallets (Pass 2 Pianet T, Clavinet Autowah, Kalimba, Xylophone!)
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "Pianet T (Orion) — C4 (1.05 dB MAE)", "ref/piano/pianet_t_orion", ["04_grid_C4"], "pianet_t", [60], 3.4, 1.4, 90, None),
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "Funk Clavinet D6 Auto-Wah — C4 (1.48 dB MAE)", "ref/piano/clavinet_autowah", ["09_vel_C4", "10_vel_C4"], "clavinet", [60], 3.0, 1.2, 100, None),
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "French Harpsichord — C4", "ref/historic_keys/harpsichord", ["C4", "G3"], "harpsichord", [60], 3.2, 1.8, 95, None),
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "Orchestral Timpani", "ref/historic_keys/timpani", ["Hit", "1"], "timpani", [45], 3.0, 1.2, 105, None),
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "Concert Xylophone — C5 (1.99 dB MAE)", "ref/historic_keys/xylophone", ["C5", "G4"], "xylophone", [72], 2.2, 0.5, 100, None),
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "Orchestral Glockenspiel — C6", "ref/historic_keys/glockenspiel", ["C6", "G5"], "glockenspiel", [84], 3.0, 1.2, 100, None),
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "African Kalimba / Mbira — C#3 (2.08 dB MAE)", "ref/historic_keys/kalimba", ["C#3", "Mbira"], "kalimba", [49], 2.8, 1.2, 95, None),
    ("Historical/Funk Keys & Orchestral Mallets (Pass 2)", "Handpan / Hang Drum — D4", "ref/historic_keys/handpan", ["D4", "D"], "handpan", [62], 3.4, 1.8, 95, None),
]

PLUCKED_PHRASES = [
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "Steel-String Acoustic Guitar — Em9→Cmaj7→G→Dsus4 Strum & Arp", "ref/world_plucked/steel_guitar", ["steel", "pluck"], "steel_guitar", guitar_strum_arp),
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "12-String Acoustic Guitar — Shimmering Double-Course Progression", "ref/world_plucked/twelve_string", ["12str", "fade"], "twelve_string_guitar", guitar_strum_arp),
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "5-String Bluegrass Banjo — Scruggs 3-Finger Roll", "ref/world_plucked/banjo", ["banjo"], "banjo", banjo_scruggs_roll),
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "Bluegrass Mandolin — Folk Double-Stop Phrase", "ref/world_plucked/mandolin", ["mandolin"], "mandolin", mandolin_folk),
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "Concert Sitar — Raga Phrase + Jawari & Sympathetic Shimmer", "ref/world_plucked/sitar", ["sitar"], "sitar", sitar_raga),
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "Japanese 13-String Koto — Hirajoshi Pentatonic & Sweep", "ref/world_plucked/koto", ["koto"], "koto", koto_pentatonic),
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "Chinese 21-String Guzheng — Pentatonic Glissando & Melody", "ref/world_plucked/guzheng", ["guzheng"], "guzheng", guzheng_gliss),
    ("World & Folk Plucked Strings — Idiomatic Phrases & Chords", "Middle-Eastern Oud — Maqam Hijaz Phrase", "ref/world_plucked/oud", ["oud"], "oud", oud_maqam),
]

groups = {}
for idx, (grp, title, folder, pref, pid, notes, dur, hold, vel, ctrls) in enumerate(SINGLE_CASES):
    ref_p = pick_wav(folder, pref)
    slug = f"s{idx:02d}_{pid}"
    ref_rel, ref_name = None, "None"
    if ref_p:
        norm_ref(ref_p, os.path.join(OUT_CLIPS, f"{slug}_ref.wav"), max_sec=dur)
        ref_rel = f"world_ab_clips/{slug}_ref.wav?v={VER}"
        ref_name = os.path.basename(ref_p)
    raw = render_rust_wav(pid, notes, dur=dur, hold=hold, vel=vel, controls=ctrls or {})
    save_pcm_norm(raw, os.path.join(OUT_CLIPS, f"{slug}_pms.wav"))
    groups.setdefault(grp, []).append((title, ref_name, ref_rel, f"world_ab_clips/{slug}_pms.wav?v={VER}", "PMS Synth (Pass 2)"))
    print(f"[OK] {title}")

for idx, (grp, title, folder, pref, pid, phrase_fn) in enumerate(PLUCKED_PHRASES):
    ref_p = pick_wav(folder, pref)
    slug = f"p{idx:02d}_{pid}"
    ref_rel, ref_name = None, "None"
    if ref_p:
        norm_ref(ref_p, os.path.join(OUT_CLIPS, f"{slug}_ref.wav"), max_sec=4.5)
        ref_rel = f"world_ab_clips/{slug}_ref.wav?v={VER}"
        ref_name = os.path.basename(ref_p)
    ev, dur = phrase_fn()
    render_phrase(pid, ev, dur, os.path.join(OUT_CLIPS, f"{slug}_pms.wav"))
    groups.setdefault(grp, []).append((title, ref_name, ref_rel, f"world_ab_clips/{slug}_pms.wav?v={VER}", "PMS Phrase / Arpeggio"))
    print(f"[OK] {title}")

html = """<!doctype html><html lang="en"><head><meta charset="utf-8" />
<title>PMS v2.4 Pass 2 — 22 World & Historic Instruments A/B Listening Room</title>
<style>
  :root { --bg:#0d1016; --card:#151a24; --border:#252d3d; --text:#e8edf5; --dim:#8b97ad; --ref:#38bdf8; --pms:#22c55e; }
  body { margin:0; padding:28px 20px 64px; background:var(--bg); color:var(--text); font-family:Inter,-apple-system,sans-serif; max-width:1140px; margin-inline:auto; }
  h1 { margin:0 0 6px; font-size:23px; }
  .lead { color:var(--dim); margin:0 0 22px; font-size:13.5px; line-height:1.5; }
  h2 { margin:28px 0 12px; font-size:14px; text-transform:uppercase; letter-spacing:0.08em; color:#9fb2cc; border-bottom:1px solid var(--border); padding-bottom:6px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill,minmax(490px,1fr)); gap:12px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:13px 15px; }
  .title { font-weight:600; font-size:14.5px; margin-bottom:2px; }
  .sub { font-size:11.5px; color:var(--dim); margin-bottom:9px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
  .pair { display:grid; grid-template-columns:1fr 1fr; gap:10px; }
  .slot { background:#0f131b; border:1px solid #202736; border-radius:8px; padding:8px 10px; }
  .lbl { font-size:11px; font-weight:700; text-transform:uppercase; letter-spacing:0.05em; margin-bottom:6px; }
  .ref .lbl { color:var(--ref); } .pms .lbl { color:var(--pms); }
  audio { width:100%; height:32px; }
  .nav { margin-bottom:14px; font-size:13px; } .nav a { color:var(--ref); text-decoration:none; }
</style></head><body>
<div class="nav"><a href="/">← Back to PMS Studio (99 Instruments + Groove/Arp Deck)</a></div>
<h1>PMS v2.4 Pass 2 — 22 World &amp; Historic Instruments A/B Listening Room</h1>
<p class="lead">Loudness-matched (<b>-3 dBFS</b>, 48 kHz stereo, cache-busted). Includes rebuilt aeroacoustic <b>Shakuhachi &amp; Pan Flute</b>, stick-slip bowed <b>Erhu</b>, Pass-2 <b>Pianet T, Clavinet Auto-Wah, Kalimba &amp; Xylophone</b>, plus full idiomatic <b>arpeggios, strums, rolls &amp; chord progressions</b> for all 8 World Plucked Strings!</p>
"""
for grp, items in groups.items():
    html += f"<h2>{grp}</h2><div class=\"grid\">\n"
    for title, rname, rrel, prel, plbl in items:
        html += f"<div class=\"card\"><div class=\"title\">{title}</div><div class=\"sub\">Ref: {rname}</div><div class=\"pair\">"
        if rrel:
            html += f"<div class=\"slot ref\"><div class=\"lbl\">CC0 / Pianoteq Ref</div><audio controls preload=\"none\" src=\"{rrel}\"></audio></div>"
        html += f"<div class=\"slot pms\"><div class=\"lbl\">{plbl}</div><audio controls preload=\"none\" src=\"{prel}\"></audio></div></div></div>\n"
    html += "</div>\n"
html += "<script>document.addEventListener(\"play\", e => { document.querySelectorAll(\"audio\").forEach(a => { if (a !== e.target) { a.pause(); a.currentTime = 0; } }); }, true);</script></body></html>"
open(HTML_OUT, "w").write(html)
print("Wrote", HTML_OUT)
