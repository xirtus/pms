#!/usr/bin/env python3
"""
build_atlas.py — Generates the self-contained interactive PMS Knowledge Atlas
(`docs/pms-atlas/index.html`) directly from live `ref/` WAV captures, JSON
study reports, and `src/` Rust DSP engines.

Zero external dependencies. Run directly or via:
  python3 tools/pms_harness.py rebuild-atlas
"""

import argparse
import glob
import json
import math
import os
import re
import subprocess
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tools"))

import pms_harness as harness  # noqa: E402


# ---------------------------------------------------------------------------
# Real Acoustic Extraction from ref/ WAVs & JSONs
# ---------------------------------------------------------------------------

def extract_waveform_cycles(wav_path: Path, f0_hz: float, n_cycles: float = 3.0, n_points: int = 240):
    """Extract `n_cycles` of steady-state mono waveform aligned to an upward zero-crossing."""
    fs, left, right = harness.read_wav_stereo(str(wav_path))
    mono = [(l + r) * 0.5 for l, r in zip(left, right)]
    _, _, ss_start, ss_end = harness.find_active_region(mono, fs)
    seg = mono[ss_start:ss_end]
    if not seg or f0_hz <= 20.0:
        return [0.0] * n_points

    period_samples = fs / f0_hz
    span = int(round(period_samples * n_cycles))
    if span < 16 or span >= len(seg):
        span = min(len(seg), max(64, int(fs * 0.015)))

    # Find an upward zero-crossing near the middle of steady-state
    mid = len(seg) // 2
    zc = mid
    search_end = min(len(seg) - span - 2, mid + int(period_samples * 2))
    for i in range(max(1, mid - int(period_samples)), max(2, search_end)):
        if seg[i - 1] <= 0.0 < seg[i]:
            zc = i
            break

    window = seg[zc:zc + span]
    peak = max((abs(v) for v in window), default=1.0)
    if peak < 1e-9:
        peak = 1.0

    # Resample linearly to n_points
    out = []
    wlen = len(window)
    for k in range(n_points):
        pos = k * (wlen - 1) / max(1, n_points - 1)
        i0 = int(pos)
        i1 = min(wlen - 1, i0 + 1)
        frac = pos - i0
        val = (window[i0] * (1.0 - frac) + window[i1] * frac) / peak
        out.append(round(val, 4))
    return out


def safe_load_json(rel_path: str):
    p = REPO_ROOT / rel_path
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text())
    except Exception:
        return None


def extract_cc_impacts():
    """Pull real measured CC 20-30 sweep deltas from JSON study reports."""
    cc_data = {}

    # Solo Violin & Cello Section
    solo_str = safe_load_json("ref/strings_clean/solo_strings_study_report.json")
    if solo_str and "instruments" in solo_str and "solo_violin" in solo_str["instruments"]:
        rows = []
        for cc_name, info in sorted(solo_str["instruments"]["solo_violin"].get("cc_map", {}).items()):
            d = info.get("delta_0_to_115", {})
            rows.append({
                "cc": cc_name,
                "active": bool(info.get("active")),
                "neutral": info.get("inferred_neutral_val", 0),
                "role": info.get("inferred_role", "Active"),
                "d_rms": round(d.get("rms_db", 0.0), 2),
                "d_ctrd": round(d.get("centroid_hz", 0.0), 1),
                "d_hnr": round(d.get("hnr_db", 0.0), 2),
            })
        cc_data["solo_violin"] = rows

    sec_str = safe_load_json("ref/strings_clean/string_sections_study_report.json")
    if sec_str and "sections" in sec_str and "sec_cello" in sec_str["sections"]:
        rows = []
        for cc_name, info in sorted(sec_str["sections"]["sec_cello"].get("cc_map", {}).items()):
            d = info.get("delta_0_to_115", {})
            rows.append({
                "cc": cc_name,
                "active": bool(info.get("active")),
                "neutral": info.get("inferred_neutral_val", 0),
                "role": info.get("inferred_role", "Active"),
                "d_rms": round(d.get("rms_db", 0.0), 2),
                "d_ctrd": round(d.get("centroid_hz", 0.0), 1),
                "d_hnr": round(d.get("hnr_db", 0.0), 2),
            })
        cc_data["sec_cello"] = rows

    # Alto Sax
    asax = safe_load_json("ref/woodwinds/alto_sax/alto_sax_study_report.json")
    if asax and "cc_20_30_probe" in asax:
        rows = []
        for cc_name, info in sorted(asax["cc_20_30_probe"].get("tested", {}).items()):
            mf = info.get("mf", {})
            role = "Active"
            if cc_name == "CC20":
                role = "Flutter Tongue (AM)"
            elif cc_name == "CC21":
                role = "Growl (throat FM/AM)"
            elif cc_name == "CC22":
                role = "Breath / Air Noise"
            elif cc_name == "CC23":
                role = "Subtone / Jazz Soft"
            rows.append({
                "cc": cc_name,
                "active": bool(info.get("active")),
                "neutral": 0,
                "role": role,
                "d_rms": round(mf.get("d_rms_db", 0.0), 2),
                "d_ctrd": round(mf.get("d_centroid_hz", 0.0), 1),
                "d_hnr": round(mf.get("d_hnr_db", 0.0), 2),
            })
        cc_data["alto_sax"] = rows

    # Clarinet & Bass Clarinet
    clar = safe_load_json("ref/woodwinds/clarinets_study_report.json")
    if clar and "instruments" in clar:
        for key in ("clarinet", "bass_clarinet"):
            inst = clar["instruments"].get(key, {})
            probe = inst.get("cc_20_30_probe", {})
            tested = probe.get("tested", probe) if isinstance(probe, dict) else {}
            rows = []
            for cc_name, info in sorted(tested.items()):
                if not cc_name.startswith("CC") or not isinstance(info, dict):
                    continue
                mf = info.get("mf", info)
                rows.append({
                    "cc": cc_name,
                    "active": bool(info.get("active", abs(mf.get("d_centroid_hz", 0)) > 40 or abs(mf.get("d_hnr_db", 0)) > 1.5)),
                    "neutral": info.get("inferred_neutral_val", 0),
                    "role": info.get("role", "Flutter/Growl/Breath/Timbre"),
                    "d_rms": round(mf.get("d_rms_db", mf.get("rms_db", 0.0)), 2),
                    "d_ctrd": round(mf.get("d_centroid_hz", mf.get("centroid_hz", 0.0)), 1),
                    "d_hnr": round(mf.get("d_hnr_db", mf.get("hnr_db", 0.0)), 2),
                })
            if rows:
                cc_data["bb_clarinet" if key == "clarinet" else "bass_clarinet"] = rows

    # Horn F
    ht = safe_load_json("ref/horns_tubas/horns_tubas_study_report.json")
    if ht and "horn_f_cc_20_30_and_ks_24_35_probe" in ht:
        probe = ht["horn_f_cc_20_30_and_ks_24_35_probe"]
        ccs = probe.get("cc_20_30", probe) if isinstance(probe, dict) else {}
        rows = []
        for cc_name, info in sorted(ccs.items()):
            if not cc_name.startswith("CC") or not isinstance(info, dict):
                continue
            rows.append({
                "cc": cc_name,
                "active": bool(info.get("active", True)),
                "neutral": 0,
                "role": info.get("role", info.get("effect", "Horn FX / Bouché")),
                "d_rms": round(info.get("d_rms_db", 0.0), 2),
                "d_ctrd": round(info.get("d_centroid_hz", 0.0), 1),
                "d_hnr": round(info.get("d_hnr_db", 0.0), 2),
            })
        if rows:
            cc_data["horn_f"] = rows

    return cc_data


def build_explorer_dataset():
    """Extract REAL waveform, H1..H16 spectrum, dynamics, and CC data for 9 representative instruments."""
    cc_map = extract_cc_impacts()
    specs = [
        {
            "id": "solo_violin",
            "name": "Solo Violin",
            "family": "Bowed Strings",
            "note": "A4 (440 Hz)",
            "wav": "ref/strings_clean/solo_violin/note-A4.wav",
            "dyn": [
                ("pp", "ref/strings_clean/solo_violin/dyn-pp.wav"),
                ("mp", "ref/strings_clean/solo_violin/dyn-mp.wav"),
                ("mf", "ref/strings_clean/solo_violin/dyn-mf.wav"),
                ("ff", "ref/strings_clean/solo_violin/dyn-ff.wav"),
            ],
            "physics_note": "Helmholtz stick-slip sawtooth filtered by 28-mode spruce/maple body (A0=272 Hz, B1+=524 Hz, bridge hill 2.2-3.4 kHz).",
        },
        {
            "id": "sec_cello",
            "name": "Cello Section",
            "family": "String Sections",
            "note": "A3 (220 Hz)",
            "wav": "ref/strings_clean/sec_cello/note-A3.wav",
            "dyn": [
                ("pp", "ref/strings_clean/sec_cello/dyn-pp.wav"),
                ("mf", "ref/strings_clean/sec_cello/dyn-mf.wav"),
                ("ff", "ref/strings_clean/sec_cello/dyn-ff.wav"),
            ],
            "physics_note": "Multi-player ensemble decorrelation (stereo corr ~0.71-0.79, S/M -7.5 to -8.6 dB) with ±6.5c pitch spread & dual-allpass anti-phasing.",
        },
        {
            "id": "flugelhorn_eb",
            "name": "Eb Flugelhorn",
            "family": "Brass (Conical)",
            "note": "Eb4 (311 Hz)",
            "wav": "ref/trumpet/flugelhorn_eb/clean_study/pitch-eb4.wav",
            "dyn": [
                ("pp", "ref/trumpet/flugelhorn_eb/clean_study/dyn-pp.wav"),
                ("mp", "ref/trumpet/flugelhorn_eb/clean_study/dyn-mp.wav"),
                ("mf", "ref/trumpet/flugelhorn_eb/clean_study/dyn-mf.wav"),
                ("ff", "ref/trumpet/flugelhorn_eb/clean_study/dyn-ff.wav"),
            ],
            "physics_note": "Deep conical bore (bell_fc=1120 Hz) gives warm H2/H3 prominence and mellow Burgers steepening compared to cylindrical Bb Trumpet.",
        },
        {
            "id": "tenor_trombone",
            "name": "Tenor Trombone",
            "family": "Brass (Slide)",
            "note": "Bb2 (116.5 Hz)",
            "wav": "ref/trombone/tenor/bb2.wav",
            "dyn": [
                ("pp", "ref/trombone/tenor/dyn-pp.wav"),
                ("mf", "ref/trombone/tenor/bb2.wav"),
                ("ff", "ref/trombone/tenor/dyn-ff.wav"),
            ],
            "physics_note": "Long cylindrical slide section maximizes nonlinear Burgers wave steepening at ff (cuivré), creating asymmetric N-wave shock fronts.",
        },
        {
            "id": "horn_f",
            "name": "French Horn F",
            "family": "Brass (Horn)",
            "note": "F3 (174.6 Hz)",
            "wav": "ref/horns_tubas/horn_f/f3.wav",
            "dyn": [
                ("pp", "ref/horns_tubas/horn_f/dyn-pp.wav"),
                ("mf", "ref/horns_tubas/horn_f/dyn-mf.wav"),
                ("ff", "ref/horns_tubas/horn_f/dyn-ff.wav"),
            ],
            "physics_note": "3.7 m narrow conical tubing + hand-in-bell radiation rolls off upper partials smoothly at pp while blooming brassy H5-H12 at ff.",
        },
        {
            "id": "bb_clarinet",
            "name": "Bb Clarinet",
            "family": "Woodwinds (Cylindrical)",
            "note": "C4 (261.6 Hz)",
            "wav": "ref/woodwinds/clarinet/c4.wav",
            "dyn": [
                ("pp", "ref/woodwinds/clarinet/dyn-pp.wav"),
                ("mp", "ref/woodwinds/clarinet/dyn-mp.wav"),
                ("mf", "ref/woodwinds/clarinet/dyn-mf.wav"),
                ("ff", "ref/woodwinds/clarinet/dyn-ff.wav"),
            ],
            "physics_note": "Closed-open cylindrical bore suppresses even harmonics in chalumeau (strong H1, H3, H5, H7 — classic hollow square-like waveform!).",
        },
        {
            "id": "bass_clarinet",
            "name": "Bass Clarinet",
            "family": "Woodwinds (Cylindrical)",
            "note": "C3 (130.8 Hz)",
            "wav": "ref/woodwinds/bass_clarinet/c3.wav",
            "dyn": [
                ("pp", "ref/woodwinds/bass_clarinet/dyn-pp.wav"),
                ("mp", "ref/woodwinds/bass_clarinet/dyn-mp.wav"),
                ("mf", "ref/woodwinds/bass_clarinet/dyn-mf.wav"),
                ("ff", "ref/woodwinds/bass_clarinet/dyn-ff.wav"),
            ],
            "physics_note": "Extended low cylindrical bore with upturned metal bell (f1=360 Hz dip, f2=760 Hz resonance) yields rich woody odd-harmonic fundamentals.",
        },
        {
            "id": "alto_sax",
            "name": "Alto Saxophone",
            "family": "Woodwinds (Conical)",
            "note": "D4 (293.7 Hz)",
            "wav": "ref/woodwinds/alto_sax/d4.wav",
            "dyn": [
                ("pp", "ref/woodwinds/alto_sax/dyn-pp.wav"),
                ("mp", "ref/woodwinds/alto_sax/dyn-mp.wav"),
                ("mf", "ref/woodwinds/alto_sax/dyn-mf.wav"),
                ("ff", "ref/woodwinds/alto_sax/dyn-ff.wav"),
            ],
            "physics_note": "Wide parabolic-conical bore supports ALL integer harmonics (H1, H2, H3...) with strong +12.5 dB H2-H1 bloom and +1209 Hz centroid rise pp→ff.",
        },
        {
            "id": "concert_flute",
            "name": "Concert Flute",
            "family": "Flutes (Air-Jet)",
            "note": "C5 (523.3 Hz)",
            "wav": "ref/variflute/c5.wav",
            "dyn": [
                ("pp", "ref/variflute/c5-pp.wav"),
                ("mf", "ref/variflute/c5.wav"),
                ("ff", "ref/variflute/c5-ff.wav"),
            ],
            "physics_note": "Open-open cylindrical air-jet oscillator (Strouhal ~0.22): pure, near-sinusoidal fundamental with gentle H2/H3 and breath-halo chiff.",
        },
    ]

    dataset = []
    for sp in specs:
        wav_path = REPO_ROOT / sp["wav"]
        if not wav_path.exists():
            continue
        info = harness.analyze_wav(str(wav_path))
        wave_pts = extract_waveform_cycles(wav_path, info["f0_hz"], n_cycles=3.0, n_points=240)

        dyn_pts = []
        for label, rel_p in sp["dyn"]:
            dp = REPO_ROOT / rel_p
            if dp.exists():
                di = harness.analyze_wav(str(dp))
                dyn_pts.append({
                    "label": label,
                    "rms_db": di["ss_rms_dbfs"],
                    "centroid_hz": di["centroid_hz"],
                    "hnr_db": di["hnr_db"],
                })

        dataset.append({
            "id": sp["id"],
            "name": sp["name"],
            "family": sp["family"],
            "note": sp["note"],
            "wav_rel": sp["wav"],
            "f0_hz": info["f0_hz"],
            "f0_cents": info["f0_cents"],
            "centroid_hz": info["centroid_hz"],
            "hnr_db": info["hnr_db"],
            "stereo_corr": info["stereo_corr"],
            "sm_width_db": info["sm_width_db"],
            "clicks": info["clicks"],
            "h1_h16_rel_db": info["h1_h16_rel_db"],
            "waveform": wave_pts,
            "dynamics": dyn_pts,
            "cc_impacts": cc_map.get(sp["id"], []),
            "physics_note": sp["physics_note"],
        })
    return dataset


def count_wavs(rel_dir: str) -> int:
    p = REPO_ROOT / rel_dir
    if not p.exists():
        return 0
    return len(list(p.glob("*.wav")))


NOTE_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
ENGINES = {"strings": "bowed_string.rs", "brass": "trumpet.rs", "reeds": "reed.rs", "flutes": "flute.rs",
           "basses": "bass.rs", "plucked": "plucked.rs", "pianos": "piano.rs", "drums": "drums.rs"}


def build_orchestra_scoreboard():
    """One row per catalog instrument, with measured v1 and current scores from tools/bench."""
    def load(name):
        p = REPO_ROOT / "tools" / "bench" / name
        return json.loads(p.read_text()) if p.exists() else {}
    v1, v2, floor = load("v1.json"), load("v2.json"), load("floor.json")
    note = lambda n: f"{NOTE_NAMES[n % 12]}{n // 12 - 1}"
    rows = []
    src = (REPO_ROOT / "src" / "suite.rs").read_text()
    for i, name, fam, lo, hi in re.findall(r'd\("(\w+)", "([^"]+)", "(\w+)", (\d+), (\d+), Make', src):
        s = {k: (d.get(i) or {}).get("summary", {}) for k, d in (("v1", v1), ("v2", v2), ("floor", floor))}
        pair = lambda m: [s["v1"].get(m), s["v2"].get(m)] if m in s["v2"] else None
        rows.append({"id": i, "name": name, "family": fam.capitalize(), "range": f"{note(int(lo))} – {note(int(hi))}",
                     "wavs": len((v2.get(i) or {}).get("clips", {})), "harm": pair("harm"), "spec": pair("spec"), "atk": pair("atk"),
                     "floor": s["floor"].get("harm"), "controls": CONTROL_COUNTS.get(i), "engine": "src/" + ENGINES[fam]})
    return rows


def control_counts():
    """Controls per instrument, from the CLI when it has been built."""
    exe = Path(os.environ.get("CARGO_TARGET_DIR", REPO_ROOT / "target")) / "release" / "pms-edu"
    cache = REPO_ROOT / "docs" / "pms-atlas" / "controls.json"
    try:
        ids = [l.split()[1] for l in subprocess.run([str(exe), "list"], capture_output=True, text=True, check=True).stdout.splitlines()]
        out = {i: len(subprocess.run([str(exe), "controls", i], capture_output=True, text=True, check=True).stdout.splitlines()) - 1 for i in ids}
        cache.write_text(json.dumps(out))
        return out
    except (OSError, subprocess.CalledProcessError):
        return json.loads(cache.read_text()) if cache.exists() else {}


CONTROL_COUNTS = control_counts()


def gather_repo_stats():
    total_wavs = len(list((REPO_ROOT / "ref").rglob("*.wav")))
    total_jsons = len(list((REPO_ROOT / "ref").rglob("*.json")))
    rust_files = list((REPO_ROOT / "src").glob("*.rs"))
    rust_loc = sum(len(f.read_text(errors="ignore").splitlines()) for f in rust_files)
    return {
        "total_wavs": total_wavs,
        "total_jsons": total_jsons,
        "rust_files": len(rust_files),
        "rust_loc": rust_loc,
        "built_at": time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime()),
    }


# ---------------------------------------------------------------------------
# HTML Template Generation (100% Offline, Dark Studio-Acoustics Aesthetic)
# ---------------------------------------------------------------------------

import sys as _sys
_sys.path.insert(0, str(Path(__file__).parent))
import cloning  # chapter 10


def render_html(stats, scoreboard, explorer_data):
    data_json = json.dumps({
        "stats": stats,
        "scoreboard": scoreboard,
        "explorer": explorer_data,
    })

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>PMS Engineering Atlas — Clean-Room Physical Modeling Synthesis</title>
<style>
:root {{
  --bg: #0b0e14;
  --bg-elev: #121722;
  --bg-card: #161c2a;
  --bg-code: #0e131d;
  --border: #252f44;
  --border-hi: #384766;
  --text: #e6ecf5;
  --text-dim: #95a3bc;
  --text-mute: #64748b;
  --amber: #f59e0b;
  --amber-soft: rgba(245, 158, 11, 0.14);
  --cyan: #38bdf8;
  --cyan-soft: rgba(56, 189, 248, 0.13);
  --emerald: #10b981;
  --emerald-soft: rgba(16, 185, 129, 0.14);
  --coral: #fb7185;
  --coral-soft: rgba(251, 113, 133, 0.14);
  --violet: #a78bfa;
  --violet-soft: rgba(167, 139, 250, 0.14);
  --sidebar-w: 270px;
  --radius: 12px;
  --mono: "JetBrains Mono", "SF Mono", ui-monospace, Menlo, Monaco, Consolas, monospace;
  --sans: -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", Roboto, sans-serif;
}}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html {{ scroll-behavior: smooth; background: var(--bg); color: var(--text); font-family: var(--sans); line-height: 1.62; }}
body {{ display: flex; min-height: 100vh; overflow-x: hidden; }}

/* Sidebar */
.sidebar {{
  position: fixed; top: 0; left: 0; bottom: 0; width: var(--sidebar-w);
  background: linear-gradient(180deg, #0e131d 0%, #0a0d13 100%);
  border-right: 1px solid var(--border);
  display: flex; flex-direction: column; z-index: 40;
  overflow-y: auto;
}}
.brand {{
  padding: 22px 20px 18px;
  border-bottom: 1px solid var(--border);
}}
.brand-badge {{
  display: inline-flex; align-items: center; gap: 6px;
  font-family: var(--mono); font-size: 10.5px; letter-spacing: 0.08em;
  text-transform: uppercase; color: var(--amber);
  background: var(--amber-soft); border: 1px solid rgba(245,158,11,0.3);
  padding: 3px 8px; border-radius: 999px; margin-bottom: 10px;
}}
.brand h1 {{ font-size: 17px; font-weight: 700; letter-spacing: -0.02em; color: #fff; }}
.brand p {{ font-size: 12px; color: var(--text-dim); margin-top: 4px; }}

.nav-list {{ padding: 14px 12px; flex: 1; list-style: none; }}
.nav-item a {{
  display: flex; align-items: center; gap: 10px;
  padding: 9px 12px; border-radius: 8px; margin-bottom: 3px;
  color: var(--text-dim); text-decoration: none; font-size: 13px; font-weight: 500;
  transition: all 0.15s ease;
}}
.nav-item a:hover {{ background: rgba(255,255,255,0.04); color: #fff; }}
.nav-item a.active {{
  background: var(--cyan-soft); color: var(--cyan);
  border: 1px solid rgba(56, 189, 248, 0.25);
}}
.nav-num {{
  font-family: var(--mono); font-size: 11px; color: var(--text-mute);
  width: 20px; text-align: center;
}}
.nav-item a.active .nav-num {{ color: var(--cyan); }}

.sidebar-footer {{
  padding: 14px 18px; border-top: 1px solid var(--border);
  font-family: var(--mono); font-size: 11px; color: var(--text-mute);
}}
.sidebar-footer strong {{ color: var(--emerald); }}

/* Main Content */
.main {{
  margin-left: var(--sidebar-w); flex: 1;
  padding: 36px 48px 96px; max-width: 1380px; width: 100%;
}}
section {{
  margin-bottom: 64px; scroll-margin-top: 24px;
  padding-bottom: 40px; border-bottom: 1px solid var(--border);
}}
section:last-of-type {{ border-bottom: none; }}

.sec-kicker {{
  font-family: var(--mono); font-size: 11.5px; text-transform: uppercase;
  letter-spacing: 0.12em; color: var(--cyan); margin-bottom: 6px;
}}
h2 {{
  font-size: 28px; font-weight: 700; letter-spacing: -0.025em; color: #fff;
  margin-bottom: 12px;
}}
h3 {{
  font-size: 17px; font-weight: 600; color: #f8fafc;
  margin: 24px 0 10px; letter-spacing: -0.01em;
}}
p {{ color: var(--text-dim); margin-bottom: 12px; font-size: 14.5px; }}
p strong {{ color: var(--text); }}

/* Stats Grid */
.stats-grid {{
  display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
  gap: 14px; margin: 22px 0 28px;
}}
.stat-card {{
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 16px 18px;
  position: relative; overflow: hidden;
}}
.stat-card::after {{
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 2px;
  background: linear-gradient(90deg, var(--cyan), var(--amber));
  opacity: 0.7;
}}
.stat-label {{ font-size: 11.5px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-mute); font-family: var(--mono); }}
.stat-val {{ font-size: 28px; font-weight: 700; color: #fff; margin: 4px 0 2px; font-family: var(--mono); }}
.stat-sub {{ font-size: 12px; color: var(--text-dim); }}

/* Cards & Grids */
.grid-2 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(360px, 1fr)); gap: 18px; margin: 16px 0; }}
.grid-3 {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; margin: 16px 0; }}
.card {{
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 20px;
}}
.card h4 {{ font-size: 15px; font-weight: 600; color: #fff; margin-bottom: 8px; display: flex; align-items: center; gap: 8px; }}

/* Badges / Pills */
.pill {{
  display: inline-block; font-family: var(--mono); font-size: 11px;
  padding: 2px 8px; border-radius: 999px; font-weight: 500;
}}
.pill-emerald {{ background: var(--emerald-soft); color: var(--emerald); border: 1px solid rgba(16,185,129,0.3); }}
.pill-cyan {{ background: var(--cyan-soft); color: var(--cyan); border: 1px solid rgba(56,189,248,0.3); }}
.pill-amber {{ background: var(--amber-soft); color: var(--amber); border: 1px solid rgba(245,158,11,0.3); }}
.pill-coral {{ background: var(--coral-soft); color: var(--coral); border: 1px solid rgba(251,113,133,0.3); }}
.pill-violet {{ background: var(--violet-soft); color: var(--violet); border: 1px solid rgba(167,139,250,0.3); }}

/* Equations & Code */
.eq-box {{
  background: linear-gradient(135deg, #101624 0%, #0d121c 100%);
  border: 1px solid var(--border-hi); border-left: 3px solid var(--amber);
  border-radius: 8px; padding: 14px 18px; margin: 12px 0 16px;
  font-family: var(--mono); font-size: 13px; color: #fef3c7;
  overflow-x: auto; line-height: 1.7;
}}
.eq-box .eq-label {{
  display: block; font-size: 10.5px; text-transform: uppercase;
  letter-spacing: 0.1em; color: var(--amber); margin-bottom: 4px;
}}
pre {{
  background: var(--bg-code); border: 1px solid var(--border);
  border-radius: 8px; padding: 14px 16px; overflow-x: auto;
  font-family: var(--mono); font-size: 12.5px; color: #cbd5e1;
  margin: 10px 0 16px; line-height: 1.55;
}}
code {{
  font-family: var(--mono); font-size: 12.5px;
  background: rgba(56, 189, 248, 0.1); color: #bae6fd;
  padding: 1px 5px; border-radius: 4px;
}}
pre code {{ background: none; padding: 0; color: inherit; }}

/* Tables */
.table-wrap {{
  overflow-x: auto; border: 1px solid var(--border);
  border-radius: var(--radius); background: var(--bg-card); margin: 14px 0;
}}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
th {{
  text-align: left; padding: 11px 14px; font-family: var(--mono);
  font-size: 11px; text-transform: uppercase; letter-spacing: 0.06em;
  color: var(--text-mute); background: var(--bg-elev);
  border-bottom: 1px solid var(--border);
}}
td {{ padding: 10px 14px; border-bottom: 1px solid rgba(37,47,68,0.6); color: var(--text-dim); }}
tr:last-child td {{ border-bottom: none; }}
tr:hover td {{ background: rgba(255,255,255,0.02); }}
td.mono {{ font-family: var(--mono); font-size: 12px; }}

/* Filter bar */
.filter-bar {{
  display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 14px 0;
}}
.filter-btn {{
  background: var(--bg-elev); border: 1px solid var(--border);
  color: var(--text-dim); padding: 6px 12px; border-radius: 999px;
  font-size: 12.5px; cursor: pointer; transition: all 0.15s;
}}
.filter-btn:hover {{ border-color: var(--cyan); color: #fff; }}
.filter-btn.active {{ background: var(--cyan-soft); border-color: var(--cyan); color: var(--cyan); }}
.search-input {{
  background: var(--bg-code); border: 1px solid var(--border);
  color: #fff; padding: 6px 12px; border-radius: 8px; font-size: 13px;
  min-width: 220px; margin-left: auto; outline: none;
}}
.search-input:focus {{ border-color: var(--cyan); }}

/* SVG containers */
.diagram-box {{
  background: var(--bg-code); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 18px; margin: 16px 0;
  overflow-x: auto;
}}
.diagram-box svg {{ display: block; margin: 0 auto; max-width: 100%; height: auto; }}

/* Callout */
.callout {{
  border-radius: 10px; padding: 14px 18px; margin: 14px 0;
  border: 1px solid var(--border); font-size: 13.5px;
}}
.callout-warn {{ background: var(--coral-soft); border-color: rgba(251,113,133,0.35); color: #ffe4e6; }}
.callout-tip {{ background: var(--emerald-soft); border-color: rgba(16,185,129,0.35); color: #d1fae5; }}
.callout-info {{ background: var(--cyan-soft); border-color: rgba(56,189,248,0.35); color: #e0f2fe; }}

/* Explorer Charts */
.explorer-controls {{
  display: flex; flex-wrap: wrap; gap: 8px; margin: 16px 0 20px;
}}
.inst-btn {{
  background: var(--bg-elev); border: 1px solid var(--border);
  color: var(--text-dim); padding: 8px 14px; border-radius: 10px;
  font-size: 13px; font-weight: 500; cursor: pointer; transition: all 0.15s;
}}
.inst-btn:hover {{ border-color: var(--amber); color: #fff; }}
.inst-btn.active {{
  background: var(--amber-soft); border-color: var(--amber); color: var(--amber);
}}
.chart-card {{
  background: var(--bg-card); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 18px;
}}
.chart-title {{
  display: flex; justify-content: space-between; align-items: baseline;
  margin-bottom: 10px;
}}
.chart-title h4 {{ font-size: 14px; color: #fff; font-weight: 600; }}
.chart-title span {{ font-family: var(--mono); font-size: 11.5px; color: var(--text-mute); }}
canvas.viz {{ width: 100%; height: 220px; display: block; border-radius: 8px; background: #0a0e16; }}

/* Bug cards */
.bug-card {{
  background: var(--bg-card); border: 1px solid var(--border);
  border-left: 3px solid var(--coral); border-radius: 10px; padding: 16px 18px;
}}
.bug-card .bug-fix {{
  margin-top: 8px; padding-top: 8px; border-top: 1px dashed var(--border);
  color: #a7f3d0; font-size: 13px;
}}

/* Stage cards for Multi-Agent Process */
.stage-card {{
  background: var(--bg-card); border: 1px solid var(--border);
  border-top: 3px solid var(--violet); border-radius: 10px; padding: 16px 18px;
}}
.stage-num {{
  font-family: var(--mono); font-size: 11px; color: var(--violet);
  text-transform: uppercase; letter-spacing: 0.1em; margin-bottom: 4px;
}}

@media (max-width: 960px) {{
  .sidebar {{ position: static; width: 100%; height: auto; border-right: none; border-bottom: 1px solid var(--border); }}
  body {{ flex-direction: column; }}
  .main {{ margin-left: 0; padding: 24px 18px 64px; }}
}}
</style>
</head>
<body>

<aside class="sidebar">
  <div class="brand">
    <div class="brand-badge">● SYMP / PMS-EDUCATION</div>
    <h1>PMS Knowledge Atlas</h1>
    <p>Clean-Room Physical Modeling Synthesis &amp; Black-Box Acoustic Archive</p>
  </div>
  <ul class="nav-list" id="nav-list">
    <li class="nav-item"><a href="#sec-overview" class="active"><span class="nav-num">01</span>Overview &amp; Scoreboard</a></li>
    <li class="nav-item"><a href="#sec-capture"><span class="nav-num">02</span>Capture &amp; Quality Gate</a></li>
    <li class="nav-item"><a href="#sec-strings"><span class="nav-num">03</span>Bowed Strings &amp; Sections</a></li>
    <li class="nav-item"><a href="#sec-brass"><span class="nav-num">04</span>Brass Aeroacoustics</a></li>
    <li class="nav-item"><a href="#sec-reeds"><span class="nav-num">05</span>Single &amp; Double Reeds</a></li>
    <li class="nav-item"><a href="#sec-flutes"><span class="nav-num">06</span>Flutes &amp; Air-Jet Physics</a></li>
    <li class="nav-item"><a href="#sec-explorer"><span class="nav-num">07</span>Live Wave &amp; Spectrum Lab</a></li>
    <li class="nav-item"><a href="#sec-playbook"><span class="nav-num">08</span>Agent Playbook &amp; Harness</a></li>
    <li class="nav-item"><a href="#sec-suite"><span class="nav-num">09</span>Bench, Wear, MIDI &amp; Ensemble</a></li>
    <li class="nav-item"><a href="#sec-clone"><span class="nav-num">10</span>Cloning Field Guide</a></li>
  </ul>
  <div class="sidebar-footer">
    <div>Built: {stats['built_at']}</div>
    <div>Archive: <strong>{stats['total_wavs']} WAVs</strong> · {stats['total_jsons']} JSONs</div>
    <div>Engine: <strong>{stats['rust_loc']:,} LOC</strong> · 0 crates</div>
  </div>
</aside>

<main class="main">

<!-- ===================================================================== -->
<!-- SECTION 1: EXECUTIVE OVERVIEW & ORCHESTRA SCOREBOARD                  -->
<!-- ===================================================================== -->
<section id="sec-overview">
  <div class="sec-kicker">01 · Executive Overview</div>
  <h2>Orchestra Physical Modeling Scoreboard</h2>
  <p style="border-left:3px solid var(--emerald);padding-left:12px">New instrument, or something that sounds synthetic? Start with the <a href="#sec-clone" style="color:var(--cyan)">cloning field guide</a>: what you hear, what to measure, what fixed it.</p>
  <p>
    <strong>pms-education</strong> is our clean-room physical modeling synthesis (PMS) laboratory for <strong>SYMP (for Moan)</strong>.
    Every instrument family is built from first-principles aeroacoustics and waveguide mechanics in zero-dependency Rust DSP,
    calibrated via bit-exact CoreAudio HAL black-box reference captures (<code>0 clicks</code>, <code>0 dropouts</code>, <code>≥ 1.55 s</code> release tails).
  </p>

  <div class="stats-grid">
    <div class="stat-card">
      <div class="stat-label">Instruments Modeled</div>
      <div class="stat-val">{len(scoreboard)}</div>
      <div class="stat-sub">8 families, one shared interface</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Reference Archive</div>
      <div class="stat-val">{stats['total_wavs']}</div>
      <div class="stat-sub">WAV captures · {stats['total_jsons']} JSON reports</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Rust DSP Core</div>
      <div class="stat-val">{stats['rust_loc']:,}</div>
      <div class="stat-sub">{stats['rust_files']} modules · 0 external crates</div>
    </div>
    <div class="stat-card">
      <div class="stat-label">Controls</div>
      <div class="stat-val">{sum(CONTROL_COUNTS.values()):,}</div>
      <div class="stat-sub">across the suite, all by CC or NRPN</div>
    </div>
  </div>

  <h3>Master Signal-Flow Architecture</h3>
  <div class="diagram-box">
    <svg viewBox="0 0 980 250" xmlns="http://www.w3.org/2000/svg" font-family="SF Mono, Menlo, monospace">
      <defs>
        <marker id="arr" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#38bdf8"/>
        </marker>
      </defs>
      <!-- Left: MIDI / Expressive Router -->
      <rect x="14" y="55" width="155" height="140" rx="10" fill="#161c2a" stroke="#38bdf8" stroke-width="1.5"/>
      <text x="91" y="82" fill="#38bdf8" font-size="11" font-weight="bold" text-anchor="middle">MIDI / CC ROUTER</text>
      <text x="91" y="104" fill="#cbd5e1" font-size="10" text-anchor="middle">CC11 Expression</text>
      <text x="91" y="122" fill="#cbd5e1" font-size="10" text-anchor="middle">CC1 Vibrato · PitchBend</text>
      <text x="91" y="140" fill="#cbd5e1" font-size="10" text-anchor="middle">CC20-30 FX &amp; Mutes</text>
      <text x="91" y="158" fill="#cbd5e1" font-size="10" text-anchor="middle">Keyswitches &amp; Microtune</text>
      <text x="91" y="178" fill="#94a3b8" font-size="9.5" text-anchor="middle">Zero-Allocation Control</text>

      <!-- Middle: 4 Physical Families -->
      <rect x="215" y="14" width="235" height="46" rx="8" fill="#161c2a" stroke="#f59e0b" stroke-width="1.4"/>
      <text x="332" y="34" fill="#f59e0b" font-size="11" font-weight="bold" text-anchor="middle">BOWED STRINGS (src/bowed_string.rs)</text>
      <text x="332" y="50" fill="#94a3b8" font-size="9.5" text-anchor="middle">MSW Stick-Slip · Dual-String · 28-Mode Body</text>

      <rect x="215" y="72" width="235" height="46" rx="8" fill="#161c2a" stroke="#fb7185" stroke-width="1.4"/>
      <text x="332" y="92" fill="#fb7185" font-size="11" font-weight="bold" text-anchor="middle">BRASS LIP-REED (src/trumpet.rs)</text>
      <text x="332" y="108" fill="#94a3b8" font-size="9.5" text-anchor="middle">2-Pass Tustin Lip · ZDF Bernoulli · ADAA Cuivré</text>

      <rect x="215" y="130" width="235" height="46" rx="8" fill="#161c2a" stroke="#10b981" stroke-width="1.4"/>
      <text x="332" y="150" fill="#10b981" font-size="11" font-weight="bold" text-anchor="middle">SINGLE/DOUBLE REED (src/reed.rs)</text>
      <text x="332" y="166" fill="#94a3b8" font-size="9.5" text-anchor="middle">Citardauq ZDF · Cyl/Cone Bore · cone_hp</text>

      <rect x="215" y="188" width="235" height="46" rx="8" fill="#161c2a" stroke="#a78bfa" stroke-width="1.4"/>
      <text x="332" y="208" fill="#a78bfa" font-size="11" font-weight="bold" text-anchor="middle">AIR-JET FLUTES (src/flute.rs)</text>
      <text x="332" y="224" fill="#94a3b8" font-size="9.5" text-anchor="middle">Bickley Jet · Pre-tanh Noise · ZDF Vortex Sink</text>

      <!-- Arrows from Router to Engines -->
      <path d="M169 95 L213 37" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>
      <path d="M169 115 L213 95" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>
      <path d="M169 135 L213 153" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>
      <path d="M169 155 L213 211" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>

      <!-- 2x Decimator -->
      <rect x="498" y="65" width="142" height="120" rx="10" fill="#161c2a" stroke="#384766" stroke-width="1.5"/>
      <text x="569" y="96" fill="#e2e8f0" font-size="11" font-weight="bold" text-anchor="middle">2× DECIMATOR</text>
      <text x="569" y="116" fill="#94a3b8" font-size="10" text-anchor="middle">96 kHz → 48 kHz</text>
      <text x="569" y="136" fill="#94a3b8" font-size="9.5" text-anchor="middle">Anti-Alias FIR</text>
      <text x="569" y="156" fill="#94a3b8" font-size="9.5" text-anchor="middle">+ Radiation EQ</text>
      <text x="569" y="172" fill="#94a3b8" font-size="9.5" text-anchor="middle">+ Mute Biquads</text>

      <path d="M450 37 L496 95" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>
      <path d="M450 95 L496 115" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>
      <path d="M450 153 L496 135" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>
      <path d="M450 211 L496 155" stroke="#38bdf8" stroke-width="1.2" fill="none" marker-end="url(#arr)"/>

      <!-- StageAmbience -->
      <rect x="680" y="65" width="145" height="120" rx="10" fill="#161c2a" stroke="#10b981" stroke-width="1.5"/>
      <text x="752" y="94" fill="#10b981" font-size="11" font-weight="bold" text-anchor="middle">STAGE AMBIENCE</text>
      <text x="752" y="114" fill="#cbd5e1" font-size="9.5" text-anchor="middle">8-Tap Early Refl.</text>
      <text x="752" y="132" fill="#cbd5e1" font-size="9.5" text-anchor="middle">8-ch Hadamard FDN</text>
      <text x="752" y="150" fill="#cbd5e1" font-size="9.5" text-anchor="middle">Modulated Delays</text>
      <text x="752" y="168" fill="#94a3b8" font-size="9.5" text-anchor="middle">src/reverb.rs</text>
      <path d="M640 125 L678 125" stroke="#38bdf8" stroke-width="1.4" fill="none" marker-end="url(#arr)"/>

      <!-- Quality Gate -->
      <rect x="860" y="65" width="108" height="120" rx="10" fill="#0f1b18" stroke="#10b981" stroke-width="1.5"/>
      <text x="914" y="96" fill="#10b981" font-size="10.5" font-weight="bold" text-anchor="middle">PMS HARNESS</text>
      <text x="914" y="116" fill="#a7f3d0" font-size="9.5" text-anchor="middle">0-Click Gate</text>
      <text x="914" y="134" fill="#a7f3d0" font-size="9.5" text-anchor="middle">H1-H16 MAE</text>
      <text x="914" y="152" fill="#a7f3d0" font-size="9.5" text-anchor="middle">F0 ±Cents</text>
      <text x="914" y="170" fill="#a7f3d0" font-size="9.5" text-anchor="middle">Stereo S/M</text>
      <path d="M825 125 L858 125" stroke="#38bdf8" stroke-width="1.4" fill="none" marker-end="url(#arr)"/>
    </svg>
  </div>

  <h3>Complete Orchestra Scoreboard</h3>
  <p>Every number comes from <code>tools/bench/bench.py</code>, which plays each engine with the same performance as each capture. Lower is better.
  "Reference vs itself" is how far two takes of the same performance differ in the reference app: below that, a lower score would only be copying one take.
  Rows with no scores have no reference captures.</p>
  <div class="filter-bar" id="sb-filters">
    <button class="filter-btn active" data-fam="ALL">All Families</button>
    <button class="filter-btn" data-fam="Strings">Strings</button>
    <button class="filter-btn" data-fam="Brass">Brass</button>
    <button class="filter-btn" data-fam="Reeds">Reeds</button>
    <button class="filter-btn" data-fam="Flutes">Flutes</button>
    <button class="filter-btn" data-fam="Basses">Basses</button>
    <button class="filter-btn" data-fam="Plucked">Plucked</button>
    <button class="filter-btn" data-fam="Pianos">Pianos</button>
    <button class="filter-btn" data-fam="Drums">Drums</button>
    <input type="text" class="search-input" id="sb-search" placeholder="Filter instrument, range, engine...">
  </div>
  <div class="table-wrap">
    <table>
      <thead>
        <tr>
          <th>Instrument</th>
          <th>Family</th>
          <th>Sounding Range</th>
          <th>Scored clips</th>
          <th>Harmonics, dB<br>v1 → now</th>
          <th>Reference vs itself</th>
          <th>Spectrum, dB<br>v1 → now</th>
          <th>First 80 ms, dB<br>v1 → now</th>
          <th>Controls</th>
          <th>Engine</th>
        </tr>
      </thead>
      <tbody id="sb-tbody"></tbody>
    </table>
  </div>
</section>

<!-- ===================================================================== -->
<!-- SECTION 2: BLACK-BOX CAPTURE & QUALITY-GATE SYSTEM                    -->
<!-- ===================================================================== -->
<section id="sec-capture">
  <div class="sec-kicker">02 · Black-Box Acoustic Capture</div>
  <h2>CoreAudio HAL Capture &amp; 0-Click Quality Gate</h2>
  <p>
    Accurate physical modeling starts with <strong>bit-exact, zero-artifact reference measurements</strong>.
    Early in the project we discovered a critical macOS capture bug that corrupted spectral analysis until we replaced it with a native CoreAudio HAL IOProc.
  </p>

  <div class="callout callout-warn">
    <strong>Post-Mortem — The <code>ffmpeg -f avfoundation</code> 64–75 ms Click Bug:</strong>
    Recording BlackHole 2ch through <code>ffmpeg -f avfoundation</code> drops CoreAudio audio packets every ~64–75 ms, injecting audible transient clicks
    and a fake <strong>~13.7 Hz amplitude-modulation artifact</strong> into every harmonic and envelope measurement.
    <strong>Rule:</strong> NEVER use <code>ffmpeg -f avfoundation</code> for live BlackHole capture.
  </div>

  <div class="grid-2">
    <div class="card">
      <h4><span class="pill pill-emerald">MANDATORY</span> Native CoreAudio HAL IOProc</h4>
      <p>
        We capture exclusively with <code>tools/rec_blackhole.swift</code> (compiled once to <code>/tmp/rec_blackhole</code>).
        It registers a real-time <code>AudioDeviceCreateIOProcIDWithBlock</code> callback directly on the <code>BlackHole 2ch</code> device at <strong>48 kHz, 16-bit stereo PCM</strong>, writing zero-dropout frames via <code>ExtAudioFileWrite</code>.
      </p>
      <pre><code>swiftc -O tools/rec_blackhole.swift -o /tmp/rec_blackhole \
  -framework CoreAudio -framework AudioToolbox
/tmp/rec_blackhole 3.20 /tmp/test.wav</code></pre>
    </div>

    <div class="card">
      <h4><span class="pill pill-amber">PROTOCOL</span> Strict 1-App Isolation &amp; Tail Rule</h4>
      <p>
        <strong>1-App Isolation:</strong> Only ONE standalone SWAM instrument app may run at a time; otherwise IAC Driver Bus 1 triggers multiple instruments simultaneously and mixes their audio into BlackHole 2ch.
      </p>
      <p>
        <strong>≥ +1.55 s Release Tail:</strong> Always keep recording at least <code>+1.55 s</code> after the final MIDI Note Off so the bow/lip/reed decay and hall reverb tail settle naturally below <code>-55 dBFS</code>.
      </p>
      <p>
        <strong>Preset Distribution:</strong> SWAM standalone presets live in <code>~/Library/Audio Modeling/AMData/</code>; always verify the default preset before sweeping.
      </p>
    </div>
  </div>

  <div class="grid-2">
    <div class="card">
      <h4><span class="pill pill-cyan">DISCOVERY</span> Bipolar (neutral=64) vs. Unipolar (neutral=0) CCs</h4>
      <p>
        Not all SWAM CC 20–30 controls rest at <code>0</code>! Parameters like <strong>Bow Position</strong> (Sul Tasto ↔ Sul Ponticello),
        <strong>Bow Pressure</strong>, and <strong>Formant / Pitch / Pan offsets</strong> are <strong>bipolar with neutral = 64</strong>.
        Sending <code>CC=0</code> as a "reset" pushes the bow all the way to the bridge or fingerboard and destroys baseline timbre!
      </p>
      <p>
        Our <code>pms_harness.py probe</code> tests <code>val=0</code>, <code>val=64</code>, and <code>val=115</code> against an untouched baseline note and automatically classifies <code>inferred_neutral = 64</code> whenever <code>val=64</code> is acoustically closer to baseline than <code>val=0</code>.
      </p>
    </div>

    <div class="card">
      <h4><span class="pill pill-emerald">GATE</span> 4-Point Automated Quality Gate</h4>
      <p>Every captured WAV must pass all four checks via <code>tools/pms_harness.py verify</code> before any optimization begins:</p>
      <pre><code>1. clicks == 0              (|Δx| &gt; 25× mean|Δx| &amp; impulse spike)
2. zero_dropouts == 0       (≥ 16 consecutive 0.0 samples mid-note)
3. tail_rms_dbfs &lt; -55.0    (last 100 ms settled into silence)
4. -45.0 &lt; peak_dbfs &lt; -0.5 (healthy SNR, zero digital clipping)</code></pre>
    </div>
  </div>
</section>

<!-- ===================================================================== -->
<!-- SECTION 3: BOWED STRINGS & STRING SECTIONS PHYSICS                    -->
<!-- ===================================================================== -->
<section id="sec-strings">
  <div class="sec-kicker">03 · Bowed Strings &amp; String Sections</div>
  <h2>Helmholtz Stick-Slip, 28-Mode Body &amp; Ensemble Decorrelation</h2>
  <p style="border-left:3px solid var(--amber);padding-left:12px;color:var(--text-dim)">This section documents the v1 engine. v2 rewrote it: the module docs at the top of <code>src/bowed_string.rs</code> and <code>src/violin.rs</code> describe the current physics, and the scoreboard has current scores.</p>
  <p>
    Implemented in <code>src/bowed_string.rs</code>, <code>src/body.rs</code>, and <code>src/violin.rs</code>.
    Each player owns <strong>two physical strings</strong> (<code>strings: [BowedString; 2]</code>) so legato string-crossings (e.g., D4 → A4)
    crossfade organically while the previous string rings out, completely eliminating digital single-delay-line Doppler chirp.
  </p>

  <div class="eq-box">
    <span class="eq-label">McIntyre–Schumacher–Woodhouse (1983) Exact Closed-Form Stick-Slip Solver (96 kHz)</span>
    v_h = v_b⁺ + v_n⁺ &nbsp;&nbsp;(incoming wave sum at bow contact β ∈ [0.05, 0.38])<br>
    F_bow(Δv) = F_N · [ μ_d + (μ_s − μ_d) · v_0 / (v_0 + |Δv|) ] · sgn(Δv), &nbsp;&nbsp;Δv = v_bow − v_str<br>
    Solved analytically per sample via quadratic root (zero delay-free loop, unconditionally stable)
  </div>

  <div class="grid-3">
    <div class="card">
      <h4>28-Mode LSQ Body Fitting</h4>
      <p>
        <code>tools/fit_body.py</code> measures the exact harmonic transfer difference between our raw waveguide bridge force and 5-note SWAM references,
        then optimizes 28 parallel modal biquads via coordinate descent:
      </p>
      <p>
        • <strong>A0 Air Mode:</strong> 272 Hz (Violin) · 175 Hz HP (Viola) · 68 Hz (Cello) · 40 Hz (Bass)<br>
        • <strong>Wood Modes:</strong> CBR (405 Hz), B1− (462 Hz), B1+ (524 Hz)<br>
        • <strong>Bridge Hill:</strong> 2.04 – 3.45 kHz<br>
        • Current scores: see the scoreboard.
      </p>
    </div>

    <div class="card">
      <h4>Expressive Bow Controls</h4>
      <p>
        • <strong>Sul Tasto ↔ Sul Ponticello:</strong> Bow position <code>β</code> sweeps from <code>0.24</code> (warm, suppressed upper partials) to <code>0.07</code> (glassy, rich high harmonics).<br>
        • <strong>Bow Pressure:</strong> Controls normal force <code>F_N</code> &amp; rosin bite.<br>
        • <strong>Sordino:</strong> Attenuates the 2.0–4.5 kHz bridge hill.<br>
        • <strong>Tremolo:</strong> Measured at <strong>12.2 Hz</strong> rapid bow-direction reversal.<br>
        • <strong>Pizzicato / Col Legno / Harmonics:</strong> Plucked excitation + Octave (1/2) &amp; Twelfth (1/3) nodal flageolets.
      </p>
    </div>

    <div class="card">
      <h4>String Section Ensemble Physics</h4>
      <p>
        Measured directly from <code>string_sections_study_report.json</code> across Violin, Viola, Cello, and Bass sections:
      </p>
      <p>
        • <strong>Stereo Correlation:</strong> <code>0.71 – 0.79</code> (vs. ~0.94 solo)<br>
        • <strong>Side/Mid Width:</strong> <code>−7.5 to −8.6 dB</code><br>
        • <strong>Per-Player Humanization:</strong> ±3.2% body mode spread, ±6.5 cents pitch spread, 22 ms onset stagger, independent vibrato phases, and <strong>dual <code>Allpass1</code> divisi anti-phasing</strong> so unison voices never comb-filter.
      </p>
    </div>
  </div>
</section>

<!-- ===================================================================== -->
<!-- SECTION 4: BRASS AEROACOUSTICS & NONLINEAR WAVE STEEPENING            -->
<!-- ===================================================================== -->
<section id="sec-brass">
  <div class="sec-kicker">04 · Brass Aeroacoustics</div>
  <h2>Lip-Reed ODE, ZDF Bernoulli Flow &amp; Burgers Shock Steepening</h2>
  <p style="border-left:3px solid var(--amber);padding-left:12px;color:var(--text-dim)">This section documents the v1 engine. v2 rewrote it: the module docs at the top of <code>src/trumpet.rs</code> describe the current physics, and the scoreboard has current scores.</p>
  <p>
    Implemented in <code>src/trumpet.rs</code> (<code>BrassSynth</code> covering all 15 instruments: 5 Trumpets/Flugelhorns, 5 Trombones, 2 French Horns, Euphonium, and 2 Tubas).
    Runs at 96 kHz internal precision with exact phase-delay compensation for ±1 cent pitch accuracy across the entire brass range (down to Bass Tuba C1 at 32.7 Hz).
  </p>

  <div class="eq-box">
    <span class="eq-label">Outward-Striking Swinging-Door Lip Oscillator &amp; Exact Closed-Form ZDF Bernoulli Solver</span>
    ÿ + (ω_l / Q_l)·ẏ + ω_l²·(y − y_0) = (1/μ_l)·[(P_m − P_p) − β_b·|P_m − P_p|] + f_col(y, ẏ)<br>
    P_ext = P_m − 2·P⁻ − Z_0·S_p·ẏ, &nbsp;&nbsp;G = Z_0·c_d·W·max(0, y)·√(2/ρ)<br>
    |u| = (−G + √(G² + 4·|P_ext|)) / 2, &nbsp;&nbsp;Q_lip = sgn(P_ext)·(G/Z_0)·|u|, &nbsp;&nbsp;P⁺ = P⁻ + Z_0·(Q_lip + S_p·ẏ)
  </div>

  <div class="grid-2">
    <div class="card">
      <h4>Cylindrical vs. Conical Brass &amp; Burgers Steepening</h4>
      <p>
        At <em>ff</em> blowing pressures, high-amplitude acoustic peaks travel slightly faster than troughs (<code>c + β·u</code>), steepening the pressure wave into a brassy <em>cuivré</em> shock front (Hirschberg / Vergez–Rodet):
      </p>
      <p>
        • <strong>In-Loop Steepener:</strong> Energy-preserving pressure-modulated 2nd-order allpass (<code>|H| = 1</code>, unconditionally stable).<br>
        • <strong>Feed-Forward ADAA:</strong> 1st-order antiderivative anti-aliased <code>tanh</code> (<code>F(x) = ln cosh x</code>) for alias-free brassiness.<br>
        • <strong>Bore &amp; Bell Cutoff:</strong> Piccolo 1880 Hz · C Tpt 1540 Hz · Bb Tpt 1420 Hz · Eb Flugel 1120 Hz · Tenor Tbn 680 Hz · Bass Tbn 580 Hz · Horn F / Tuba deep conical rolloff.
      </p>
    </div>

    <div class="card">
      <h4>Brass Articulations, y0 Notch Fix &amp; Zero-Droop FX</h4>
      <p>
        • <strong>Tuba <code>y0</code> Lip-Closure Notch Fix:</strong> Low-brass lip resting opening <code>y0</code> must scale cleanly so the duty-cycle sinc envelope doesn't carve deep notches out of H2–H4.<br>
        • <strong>Trombone Slide &amp; F-Rotor:</strong> Continuous slide glissando with harmonic partial blips + rotary-valve F-attachment impedance shift.<br>
        • <strong>French Horn <em>Bouché</em> &amp; Rip:</strong> Hand-stop nasal formant shift (+1 semitone pitch rise) &amp; fast overtone-series rip.<br>
        • <strong>Zero-Droop Stochastic FX:</strong> Mean-preserving Flutter Tongue (<strong>25–33.4 Hz</strong>) and Growl (<strong>52–78.3 Hz</strong>) + 6 classic Mutes (Straight, Cup, Harmon Stem Out/In Wah, Bucket, Plunger).
      </p>
    </div>
  </div>
</section>

<!-- ===================================================================== -->
<!-- SECTION 5: SINGLE & DOUBLE REED WOODWINDS                             -->
<!-- ===================================================================== -->
<section id="sec-reeds">
  <div class="sec-kicker">05 · Single &amp; Double Reed Woodwinds</div>
  <h2>Cylindrical Clarinets vs. Conical Saxophones &amp; Double Reeds</h2>
  <p style="border-left:3px solid var(--amber);padding-left:12px;color:var(--text-dim)">This section documents the v1 engine. v2 rewrote it: the module docs at the top of <code>src/reed.rs</code> describe the current physics, and the scoreboard has current scores.</p>
  <p>
    Implemented in <code>src/reed.rs</code> (<code>ReedSynth</code> covering 3 Clarinets, 4 Saxophones, and 4 Double Reeds).
    Uses a 2-pass Tustin inward-striking cane reed ODE coupled to a cancellation-free <strong>Citardauq ZDF Bernoulli solver</strong> with double-reed staple vortex resistance <code>R_v</code>.
  </p>

  <div class="eq-box">
    <span class="eq-label">Inward-Striking Cane Reed &amp; Citardauq ZDF Flow (Double-Reed Vortex Loss R_v)</span>
    ẍ + (ω_r / Q_r)·ẋ + ω_r²·(x − 1) = −(P_m − P_b) / P_close + f_lay(x, ẋ)<br>
    Opening h = max(0, x)^γ &nbsp;(γ = 1.00 Single Reed; γ = 1.38 Double Reed slit exponent)<br>
    Cancellation-free quadratic root handles R_v = 0.00 (Clarinet), 0.04 (Sax), 0.52 (Oboe/Bassoon) cleanly.
  </div>

  <div class="grid-2">
    <div class="card">
      <h4><span class="pill pill-cyan">CYLINDRICAL</span> Clarinets (Bb, Eb, Bass)</h4>
      <p>
        A cylindrical bore acts as a <strong>half-period inverting waveguide</strong> (quarter-wave resonator), naturally reinforcing odd harmonics (H1, H3, H5, H7) in the chalumeau register and overblowing at the <strong>twelfth (3f₀)</strong> across the clarion break:
      </p>
      <p>
        • <strong>Lip-Damped <code>reed_q</code> (~1.18–1.25):</strong> Prevents harsh ultrasonic reed squawk.<br>
        • <strong>2nd-Order Reed Phase-Delay <code>d_reed</code>:</strong> Compensates reed compliance lag across registers.<br>
        • <strong>Chalumeau Closed-Tonehole <code>bell_fc</code>:</strong> Shapes the closed-hole register.
      </p>
    </div>

    <div class="card">
      <h4><span class="pill pill-emerald">CONICAL</span> Saxophones &amp; Double Reeds</h4>
      <p>
        Conical bores behave acoustically as <strong>full-period waveguides</strong> supporting all integer harmonics (H1, H2, H3...) and overblowing at the <strong>octave (2f₀)</strong>:
      </p>
      <p>
        • <strong>Pitch-Tracking 2nd-Order Butterworth <code>cone_hp</code>:</strong> Eliminates subsonic Barkhausen motorboating oscillation in conical waveguides!<br>
        • <strong>Spherical-Wave <code>Allpass1</code> Apex Dispersion:</strong> Models truncated-cone mouthpiece phase shift (<code>cone_ap_a ∈ [-0.26, -0.62]</code>).<br>
        • <strong>Inverted Octave-Vent Sign</strong> + expression-tracking <code>expr_lp</code> / <code>f2</code> / <code>f3_shelf</code> formants + warm jazz <strong>Subtone</strong> (CC23).
      </p>
    </div>
  </div>
</section>

<!-- ===================================================================== -->
<!-- SECTION 6: FLUTES & AIR-JET AEROACOUSTICS                             -->
<!-- ===================================================================== -->
<section id="sec-flutes">
  <div class="sec-kicker">06 · Flutes &amp; Air-Jet Aeroacoustics</div>
  <h2>Rayleigh Instability, Labium Vortex Sink &amp; Mode Locking</h2>
  <p style="border-left:3px solid var(--amber);padding-left:12px;color:var(--text-dim)">This section documents the v1 engine. v2 rewrote it: the module docs at the top of <code>src/flute.rs</code> describe the current physics, and the scoreboard has current scores.</p>
  <p>
    Implemented in <code>src/flute.rs</code> (<code>FluteSynth</code>: Concert Flute, Piccolo, Alto, Bass, Panpipe, Traverso across <code>OpenCylinder</code>, <code>ClosedCylinder</code>, and <code>Conical</code> bore geometries; <strong>2.2–4.1 dB MAE</strong>).
  </p>

  <div class="eq-box">
    <span class="eq-label">Bickley Jet, Nonlinear Labium Splitting &amp; Closed-Form ZDF Vortex-Sink Mouth Solver</span>
    U(x, y) = U_j · sech²(y / b(x)), &nbsp;&nbsp;τ_j = W / (0.45 · U_j), &nbsp;&nbsp;St = f · W / U_j ∈ [0.10, 0.28]<br>
    Q_jet(t) = (Q_j / 2) · [ tanh((η(W, t) − y_0) / b) + tanh(y_0 / b) ]<br>
    u_m[n] = sgn(F_rhs) · ( −Z_m,eq + √(Z_m,eq² + 4·c_v·|F_rhs|) ) / (2·c_v)
  </div>

  <div class="grid-3">
    <div class="card">
      <h4>Register Mode-Locking (τ_j / τ_b)</h4>
      <p>
        Active jet conductance peaks at <code>St_opt ≈ 0.20–0.24</code>:<br>
        • <strong>Mode 1 (Fundamental):</strong> <code>τ_j / τ_b ≈ 0.50</code><br>
        • <strong>Mode 2 (Octave):</strong> <code>τ_j / τ_b ≈ 0.25</code><br>
        • <strong>Mode 3 (Twelfth):</strong> <code>τ_j / τ_b ≈ 0.167</code><br>
        Off-optimal jet delay naturally creates breath-pressure <strong>dynamic pitch pulling</strong> (~−13c <em>pp</em> → +0.5c <em>ff</em>).
      </p>
    </div>

    <div class="card">
      <h4>Keefe Tone-Hole Cutoff</h4>
      <p>
        Open tone holes form a high-pass acoustic lattice with woodwind cutoff <code>f_c ≈ 2.0 kHz</code> (Concert Flute),
        paired with Levine–Schwinger open-end reflection <code>|R_L(ω)| ≈ exp(−(ka)²/2)</code> and <code>δ_L ≈ 0.6133·a</code>.
      </p>
    </div>

    <div class="card">
      <h4>Clean G5+ Whistle (No Fuzz)</h4>
      <p>
        Injecting pitch-tracking bandpass turbulence <em>before</em> <code>tanh</code> yields automatic physical noise-gating:
        during attack chiff <code>sech²(0)=1</code> passes full chiff; once the tonal limit cycle locks in, <code>sech²(η/b) ≪ 1</code> suppresses broadband hiss while external embouchure hiss ducks smoothly via <code>env_bore</code>.
      </p>
    </div>
  </div>
</section>

<!-- ===================================================================== -->
<!-- SECTION 7: INTERACTIVE SOUNDWAVE, SPECTRUM & DYNAMICS EXPLORER        -->
<!-- ===================================================================== -->
<section id="sec-explorer">
  <div class="sec-kicker">07 · Real Measured Acoustic Data</div>
  <h2>Interactive Soundwave, Spectrum &amp; Dynamics Explorer</h2>
  <p>
    Every waveform, harmonic bar, dynamic curve, and CC delta below is <strong>extracted directly from real 48 kHz WAV captures and JSON reports in <code>ref/</code></strong> — zero synthetic placeholders.
    Select an instrument to inspect its steady-state waveform shape (3 exact pitch cycles), H1–H16 harmonic spectrum, <em>pp → ff</em> bloom, and CC 20–30 sweep response.
  </p>

  <div class="explorer-controls" id="exp-buttons"></div>

  <div class="callout callout-info" id="exp-meta"></div>

  <div class="grid-2">
    <div class="chart-card">
      <div class="chart-title">
        <h4>Time-Domain Waveform (3 Exact Pitch Cycles)</h4>
        <span id="wave-sub">Zero-crossing aligned · Normalized</span>
      </div>
      <canvas id="cv-wave" class="viz" width="600" height="220"></canvas>
    </div>

    <div class="chart-card">
      <div class="chart-title">
        <h4>Harmonic Spectrum (H1–H16, dB rel. H1)</h4>
        <span>Cyan = Odd · Amber = Even</span>
      </div>
      <canvas id="cv-spec" class="viz" width="600" height="220"></canvas>
    </div>
  </div>

  <div class="grid-2">
    <div class="chart-card">
      <div class="chart-title">
        <h4>Dynamics Curve (pp → mp → mf → ff)</h4>
        <span>RMS dBFS (Emerald) vs. Spectral Centroid Hz (Amber)</span>
      </div>
      <canvas id="cv-dyn" class="viz" width="600" height="220"></canvas>
    </div>

    <div class="chart-card">
      <div class="chart-title">
        <h4>Active CC 20–30 Sweep Impact (0 → 115)</h4>
        <span id="cc-sub">ΔCentroid Hz · Bipolar (neutral=64) tagged</span>
      </div>
      <div id="cc-panel" style="min-height:220px; display:flex; flex-direction:column; justify-content:center;"></div>
    </div>
  </div>
</section>

<!-- ===================================================================== -->
<!-- SECTION 8: DISTILLED MULTI-AGENT PROCESS, HALL OF BUGS & HARNESS      -->
<!-- ===================================================================== -->
<section id="sec-playbook">
  <div class="sec-kicker">08 · Distilled Multi-Agent Engineering Process</div>
  <h2>How Our Agents Work, Hall of Bugs Solved &amp; Reusable Harness</h2>
  <p>
    Building 61 physically modeled instruments against their references requires a disciplined, repeatable <strong>6-stage multi-agent assembly line</strong>.
    Below is the distilled essence of how each agent role operates, the exact order they tackle every instrument family, and the reusable CLI harness that ties it together.
  </p>

  <h3>The 6-Stage Multi-Agent Pipeline (Exact Execution Order)</h3>
  <div class="diagram-box">
    <svg viewBox="0 0 980 210" xmlns="http://www.w3.org/2000/svg" font-family="SF Mono, Menlo, monospace">
      <defs>
        <marker id="arr2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#a78bfa"/>
        </marker>
      </defs>
      <!-- Stage 1 -->
      <rect x="10" y="25" width="146" height="155" rx="10" fill="#161c2a" stroke="#38bdf8" stroke-width="1.5"/>
      <text x="83" y="48" fill="#38bdf8" font-size="10" font-weight="bold" text-anchor="middle">1. CARTOGRAPHER</text>
      <text x="83" y="68" fill="#e2e8f0" font-size="9" text-anchor="middle">1-App Isolation</text>
      <text x="83" y="86" fill="#94a3b8" font-size="8.8" text-anchor="middle">Probe MIDI Offset</text>
      <text x="83" y="102" fill="#94a3b8" font-size="8.8" text-anchor="middle">CC20-30 Bipolar?</text>
      <text x="83" y="118" fill="#94a3b8" font-size="8.8" text-anchor="middle">HAL /tmp/rec_bh</text>
      <text x="83" y="134" fill="#94a3b8" font-size="8.8" text-anchor="middle">≥1.55s Tail Rule</text>
      <text x="83" y="160" fill="#10b981" font-size="8.8" font-weight="bold" text-anchor="middle">OUT: 0-Click WAVs</text>

      <!-- Stage 2 -->
      <rect x="174" y="25" width="146" height="155" rx="10" fill="#161c2a" stroke="#f59e0b" stroke-width="1.5"/>
      <text x="247" y="48" fill="#f59e0b" font-size="10" font-weight="bold" text-anchor="middle">2. PHYSICIST</text>
      <text x="247" y="68" fill="#e2e8f0" font-size="9" text-anchor="middle">First-Principles</text>
      <text x="247" y="86" fill="#94a3b8" font-size="8.8" text-anchor="middle">ODE &amp; Bore Theory</text>
      <text x="247" y="102" fill="#94a3b8" font-size="8.8" text-anchor="middle">ZDF / Tustin Form</text>
      <text x="247" y="118" fill="#94a3b8" font-size="8.8" text-anchor="middle">Dimensionless St/Re</text>
      <text x="247" y="134" fill="#94a3b8" font-size="8.8" text-anchor="middle">Stability Proofs</text>
      <text x="247" y="160" fill="#f59e0b" font-size="8.8" font-weight="bold" text-anchor="middle">OUT: Curriculum MD</text>

      <!-- Stage 3 -->
      <rect x="338" y="25" width="146" height="155" rx="10" fill="#161c2a" stroke="#a78bfa" stroke-width="1.5"/>
      <text x="411" y="48" fill="#a78bfa" font-size="10" font-weight="bold" text-anchor="middle">3. MATHEMATICIANS</text>
      <text x="411" y="68" fill="#e2e8f0" font-size="9" text-anchor="middle">Parallel Subagents</text>
      <text x="411" y="86" fill="#94a3b8" font-size="8.8" text-anchor="middle">Workspace: inherit</text>
      <text x="411" y="102" fill="#94a3b8" font-size="8.8" text-anchor="middle">Pure-Python Sim</text>
      <text x="411" y="118" fill="#94a3b8" font-size="8.8" text-anchor="middle">Bit-Faithful Loop</text>
      <text x="411" y="134" fill="#94a3b8" font-size="8.8" text-anchor="middle">LSQ / Coord-Desc</text>
      <text x="411" y="160" fill="#a78bfa" font-size="8.8" font-weight="bold" text-anchor="middle">OUT: Fitted Tables</text>

      <!-- Stage 4 -->
      <rect x="502" y="25" width="146" height="155" rx="10" fill="#161c2a" stroke="#fb7185" stroke-width="1.5"/>
      <text x="575" y="48" fill="#fb7185" font-size="10" font-weight="bold" text-anchor="middle">4. RUST ENGINE</text>
      <text x="575" y="68" fill="#e2e8f0" font-size="9" text-anchor="middle">Zero-Crate 96 kHz</text>
      <text x="575" y="86" fill="#94a3b8" font-size="8.8" text-anchor="middle">Port Fitted Params</text>
      <text x="575" y="102" fill="#94a3b8" font-size="8.8" text-anchor="middle">Wire CC20-30 &amp; KS</text>
      <text x="575" y="118" fill="#94a3b8" font-size="8.8" text-anchor="middle">Legato &amp; Microtune</text>
      <text x="575" y="134" fill="#94a3b8" font-size="8.8" text-anchor="middle">cargo test --rel</text>
      <text x="575" y="160" fill="#fb7185" font-size="8.8" font-weight="bold" text-anchor="middle">OUT: src/*.rs Pass</text>

      <!-- Stage 5 -->
      <rect x="666" y="25" width="146" height="155" rx="10" fill="#161c2a" stroke="#10b981" stroke-width="1.5"/>
      <text x="739" y="48" fill="#10b981" font-size="10" font-weight="bold" text-anchor="middle">5. VERIFIER</text>
      <text x="739" y="68" fill="#e2e8f0" font-size="9" text-anchor="middle">Acoustic A/B Gate</text>
      <text x="739" y="86" fill="#94a3b8" font-size="8.8" text-anchor="middle">H1-H16 MAE (dB)</text>
      <text x="739" y="102" fill="#94a3b8" font-size="8.8" text-anchor="middle">F0 Error (±1-3c)</text>
      <text x="739" y="118" fill="#94a3b8" font-size="8.8" text-anchor="middle">pp→ff Centroid</text>
      <text x="739" y="134" fill="#94a3b8" font-size="8.8" text-anchor="middle">Stereo Corr &amp; S/M</text>
      <text x="739" y="160" fill="#10b981" font-size="8.8" font-weight="bold" text-anchor="middle">OUT: Scorecard</text>

      <!-- Stage 6 -->
      <rect x="830" y="25" width="140" height="155" rx="10" fill="#161c2a" stroke="#38bdf8" stroke-width="1.5"/>
      <text x="900" y="48" fill="#38bdf8" font-size="10" font-weight="bold" text-anchor="middle">6. ATLAS ARCH</text>
      <text x="900" y="68" fill="#e2e8f0" font-size="9" text-anchor="middle">Knowledge Sync</text>
      <text x="900" y="86" fill="#94a3b8" font-size="8.8" text-anchor="middle">rebuild-atlas</text>
      <text x="900" y="102" fill="#94a3b8" font-size="8.8" text-anchor="middle">Log Bugs Solved</text>
      <text x="900" y="118" fill="#94a3b8" font-size="8.8" text-anchor="middle">Update Scoreboard</text>
      <text x="900" y="134" fill="#94a3b8" font-size="8.8" text-anchor="middle">Zero-Conflict</text>
      <text x="900" y="160" fill="#38bdf8" font-size="8.8" font-weight="bold" text-anchor="middle">OUT: Live Atlas</text>

      <path d="M156 102 L172 102" stroke="#a78bfa" stroke-width="1.6" marker-end="url(#arr2)"/>
      <path d="M320 102 L336 102" stroke="#a78bfa" stroke-width="1.6" marker-end="url(#arr2)"/>
      <path d="M484 102 L500 102" stroke="#a78bfa" stroke-width="1.6" marker-end="url(#arr2)"/>
      <path d="M648 102 L664 102" stroke="#a78bfa" stroke-width="1.6" marker-end="url(#arr2)"/>
      <path d="M812 102 L828 102" stroke="#a78bfa" stroke-width="1.6" marker-end="url(#arr2)"/>
    </svg>
  </div>

  <div class="grid-3">
    <div class="stage-card">
      <div class="stage-num">Stage 1 · Black-Box Cartographer</div>
      <h4>Measure Before Guessing</h4>
      <p>Never tune by ear alone. Isolates 1 SWAM app, runs <code>pms_harness.py probe</code> to lock down MIDI transposition offset and bipolar/unipolar CC 20–30 neutrals, then records pitch grids, <em>pp→ff</em>, legato, and FX sweeps through <code>/tmp/rec_blackhole</code> with <code>≥ 1.55 s</code> tails.</p>
    </div>
    <div class="stage-card">
      <div class="stage-num">Stage 2 · Aeroacoustics Researcher</div>
      <h4>Derive Exact Discrete Physics</h4>
      <p>Translates continuous fluid/string mechanics (Rayleigh jet, swinging-door lip, MSW friction, conical dispersion) into unconditionally stable ZDF/Tustin discrete equations with exact phase-delay compensation.</p>
    </div>
    <div class="stage-card">
      <div class="stage-num">Stage 3 · Parallel Mathematicians</div>
      <h4>Bit-Faithful Python Simulators</h4>
      <p>Multiple subagents run in parallel (<code>Workspace: "inherit"</code>, strict non-overlapping file scopes) writing <strong>pure-Python bit-faithful copies</strong> of the Rust loop to optimize parameters via LSQ / coordinate-descent in seconds without edit conflicts in <code>src/</code>.</p>
    </div>
    <div class="stage-card">
      <div class="stage-num">Stage 4 · Rust Engine Integrator</div>
      <h4>Zero-Crate 96 kHz Integration</h4>
      <p>Ports converged parameter tables into <code>src/*.rs</code>, wires MIDI/CC/keyswitches and stereo <code>StageAmbience</code>, and verifies <code>cargo test --release</code> passes with 0 warnings.</p>
    </div>
    <div class="stage-card">
      <div class="stage-num">Stage 5 · Quality &amp; A/B Verifier</div>
      <h4>Objective Acoustic Closure</h4>
      <p>Runs <code>pms_harness.py verify</code> and <code>compare</code> across pitch registers and dynamics. Rejects any patch with pitch drift &gt; ±3 cents, clicks &gt; 0, or regressed harmonic MAE.</p>
    </div>
    <div class="stage-card">
      <div class="stage-num">Stage 6 · Knowledge Atlas Architect</div>
      <h4>Compound Institutional Memory</h4>
      <p>Runs <code>pms_harness.py rebuild-atlas</code> so every newly captured WAV, JSON report, and bug post-mortem immediately enriches this offline HTML atlas for the next agent or human engineer.</p>
    </div>
  </div>

  <h3>Hall of Bugs We Solved (Never Repeat These!)</h3>
  <div class="grid-2">
    <div class="bug-card">
      <h4>1. <code>ffmpeg -f avfoundation</code> 64–75 ms Dropouts</h4>
      <p>Packet drops every ~64–75 ms injected clicks and a fake 13.7 Hz AM peak into early captures.</p>
      <div class="bug-fix"><strong>Fix:</strong> Native CoreAudio HAL IOProc (<code>tools/rec_blackhole.swift</code>) + automated <code>clicks==0 &amp; zero_dropouts==0</code> gate.</div>
    </div>
    <div class="bug-card">
      <h4>2. 250 ms Reverb Hard-Gate / Clipped Tails</h4>
      <p>Short recording windows truncated natural hall decay and bow/lip ring-out, skewing release analysis.</p>
      <div class="bug-fix"><strong>Fix:</strong> Mandatory <code>≥ +1.55 s</code> post-Note-Off recording tail verified by <code>tail_rms_dbfs &lt; -55.0</code>.</div>
    </div>
    <div class="bug-card">
      <h4>3. Frozen <code>tone_lp</code> Across Expression</h4>
      <p>Static lowpass cutoffs made <em>pp</em> sound overly bright and <em>ff</em> dull, failing dynamic centroid bloom.</p>
      <div class="bug-fix"><strong>Fix:</strong> Expression-tracking <code>expr_lp</code>, <code>f2</code>, and <code>f3_shelf</code> filters that open smoothly from <em>pp</em> to <em>ff</em>.</div>
    </div>
    <div class="bug-card">
      <h4>4. Flutter &amp; Growl Pitch Droop</h4>
      <p>Unipolar downward AM modulation lowered mean mouth pressure <code>P_m</code>, dragging pitch flat during Flutter/Growl.</p>
      <div class="bug-fix"><strong>Fix:</strong> Zero-droop mean-preserving stochastic oscillators (Flutter 25–33.4 Hz, Growl 52–78.3 Hz).</div>
    </div>
    <div class="bug-card">
      <h4>5. Tuba <code>y0</code> Lip-Closure Sinc Notch</h4>
      <p>Excessive lip rest opening <code>y0</code> created a pulse duty-cycle sinc null right across H2–H4 in low brass.</p>
      <div class="bug-fix"><strong>Fix:</strong> Calibrated <code>y0</code> scaling + Kelvin–Voigt closure contact so low brass radiates rich H1–H6.</div>
    </div>
    <div class="bug-card">
      <h4>6. Conical Bore Barkhausen Motorboating</h4>
      <p>DC/subsonic pressure buildup in conical sax/double-reed waveguides caused low-frequency putt-putt instability.</p>
      <div class="bug-fix"><strong>Fix:</strong> Pitch-tracking 2nd-order Butterworth <code>cone_hp</code> inside the conical waveguide loop.</div>
    </div>
    <div class="bug-card">
      <h4>7. Clarinet 12th Overblow &amp; Break Drift</h4>
      <p>Ignoring 2nd-order reed phase lag made clarion notes play flat and unstable across the register break.</p>
      <div class="bug-fix"><strong>Fix:</strong> Exact <code>d_reed</code> phase-delay compensation + lip-damped <code>reed_q</code> (~1.18) + chalumeau <code>bell_fc</code>.</div>
    </div>
    <div class="bug-card">
      <h4>8. Bipolar CC (<code>neutral=64</code>) Baseline Corruption</h4>
      <p>Resetting CC 20–30 to <code>0</code> pushed bipolar controls (e.g., Bow Position) to an extreme instead of center.</p>
      <div class="bug-fix"><strong>Fix:</strong> 3-point probe (<code>0, 64, 115</code> vs. baseline) in <code>pms_harness.py probe</code> auto-detects bipolar neutrals.</div>
    </div>
    <div class="bug-card">
      <h4>9. Fitting to a broken reference</h4>
      <p>The violin and cello section captures sound an octave below their labels (strong partials at half the nominal pitch), which also pushed their lowest notes out of range: four files are digital silence. The Steinway set is Pianoteq's <em>wornout</em> preset, up to 107 cents flat.</p>
      <div class="bug-fix"><strong>Fix:</strong> check pitch, octave and level of every capture before fitting. Condition is now a <code>wear</code> setting, not a piano.</div>
    </div>
    <div class="bug-card">
      <h4>10. Scoring a mono sum</h4>
      <p>Summing wide stereo to mono cancels partials at random, adding about 1 dB of harmonic error that no model change could remove.</p>
      <div class="bug-fix"><strong>Fix:</strong> average the <em>power</em> of both channels.</div>
    </div>
    <div class="bug-card">
      <h4>11. Treble hammer chatter</h4>
      <p>Above C5 felt is so stiff against so light a string that four contact substeps chattered, ringing partials at 12–20 kHz. Squared phantom partials also folded back from above Nyquist.</p>
      <div class="bug-fix"><strong>Fix:</strong> substeps grow with register (4 to 48); phantoms above Nyquist are dropped.</div>
    </div>
    <div class="bug-card">
      <h4>12. The bass is not played on open strings</h4>
      <p>MODO BASS plays around the 5th fret by default, which moves every pluck and pickup comb. Harmonic errors of 8–12 dB came from modelling open strings.</p>
      <div class="bug-fix"><strong>Fix:</strong> identify string and fret from measured inharmonicity before fitting anything else.</div>
    </div>
  </div>

  <h3>Reusable Harness CLI Recipes (<code>tools/pms_harness.py</code>)</h3>
  <pre><code># 1. Probe a newly launched SWAM app (peak, MIDI transposition offset, bipolar/unipolar CC 20-30)
python3 tools/pms_harness.py probe --note 60 --out /tmp/probe_report.json

# 2. Verify a captured WAV directory against the 0-click quality gate + extract H1..H16 &amp; stereo S/M
python3 tools/pms_harness.py verify ref/horns_tubas/horn_f --out /tmp/horn_f_verify.json

# 3. Run an acoustic A/B scorecard between a reference WAV and our Rust synth render
python3 tools/pms_harness.py compare ref/woodwinds/clarinet/c4.wav /tmp/rust_clarinet_c4.wav

# 4. Regenerate this entire HTML Knowledge Atlas after adding new captures or JSON reports
python3 tools/pms_harness.py rebuild-atlas</code></pre>
</section>

<!-- ===================================================================== -->
<!-- SECTION 9: BENCH, WEAR, MIDI, ENSEMBLE                                -->
<!-- ===================================================================== -->
<section id="sec-suite">
  <div class="sec-kicker">09 · Suite</div>
  <h2>Bench, Wear, MIDI &amp; Ensemble</h2>
  <div class="grid-2">
    <div class="card">
      <h4>Reference bench</h4>
      <p><code>tools/bench/manifests/</code> holds the timed performance behind every capture. <code>bench.py score</code> replays it and scores harmonics, log-mel spectrum, the first 80 ms, envelope, noise, pitch and stereo.
      A quarter of every instrument's notes are held out of fitting. <code>gate.py</code> sweeps each instrument's whole range at three dynamics, every control and wear.</p>
    </div>
    <div class="card">
      <h4>The data limit</h4>
      <p>Most instruments have 5 to 10 reference notes. A purely statistical model fitted straight to those spectra still misses unseen notes by 3 to 5 dB, so per-fingering detail cannot be learned from them.
      <code>pms_harness.py capture-grid</code> records every semitone and keeps the exact MIDI.</p>
    </div>
  </div>
  <h3>Wear</h3>
  <p>One control ages any instrument: CC 102. Each engine maps five domains (CC 103–107 trim them) onto its own physics. CC 108 picks which individual instrument you have: the same one always has the same dead fret or leaky pad. At 0 the output is bit-identical to no wear.</p>
  <div class="table-wrap"><table>
    <thead><tr><th>Family</th><th>Tuning</th><th>Exciter</th><th>Loss</th><th>Noise and structure</th></tr></thead>
    <tbody>
      <tr><td>Pianos</td><td>pins slip, unisons wander</td><td>compacted, grooved hammers</td><td>corroded and dead strings, hard or leaking dampers</td><td>knocking action, buzzes, a board that lost its crown</td></tr>
      <tr><td>Strings</td><td>slipping pegs, false strings</td><td>balding bow hair, hiss</td><td>dead strings</td><td>body buzzes, open seams, wolf note</td></tr>
      <tr><td>Harps, guitars</td><td>slipped tuning, drifting pins</td><td>worn nails</td><td>dead and false strings</td><td>buzzing discs and frets, tired soundboard</td></tr>
      <tr><td>Basses</td><td>strings and frets out of true</td><td>worn attack</td><td>dead strings, false beats, dead frets</td><td>fret buzz, crackle, hum, loose bridge, warped neck</td></tr>
      <tr><td>Brass</td><td>slides out of place, per valve combination</td><td>tired lips</td><td>leaking valves, water in the tube</td><td>sticky, clattering valves, dents</td></tr>
      <tr><td>Reeds, flutes</td><td>uneven tone holes, shifted cork</td><td>tired reed, unsteady embouchure</td><td>leaking pads, always the same ones</td><td>key clatter, dents</td></tr>
      <tr><td>Drums</td><td>uneven lugs, split modes</td><td>blunted sticks, hardened beater</td><td>worn heads, stretched snare wires</td><td>rattling hardware, dented heads, cracked cymbals</td></tr>
    </tbody></table></div>
  <h3>MIDI, the same on every instrument</h3>
  <div class="table-wrap"><table>
    <thead><tr><th>Message</th><th>Does</th></tr></thead>
    <tbody>
      <tr><td class="mono">CC 102 · 103–107 · 108</td><td>Wear · tuning, exciter, loss, noise and structure trims · which individual</td></tr>
      <tr><td class="mono">CC 109 · 110 · 111 · 112</td><td>Velocity curve · A4 392–466 Hz · temperament · aftertouch target</td></tr>
      <tr><td class="mono">NRPN 0:n · 1:n</td><td>Control <em>n</em> of the instrument's own table (<code>pms-edu controls &lt;id&gt;</code>) · universal control 102 + <em>n</em>, both 14-bit</td></tr>
      <tr><td class="mono">RPN 0 · 1 · 2 · 6</td><td>Bend range · fine tuning · coarse tuning · MPE zone size</td></tr>
      <tr><td class="mono">Program change</td><td>Loads instrument <em>n</em> (<code>pms-edu list</code>), keeping wear and tuning</td></tr>
      <tr><td class="mono">Everything else</td><td>The engine's own CC map, matched to the measured map of its reference app where there is one</td></tr>
    </tbody></table></div>
  <h3>Ensemble</h3>
  <p><code>src/ensemble_engine/</code> coalesces chords, leads voices, humanizes and seats up to 16 players; <code>src/ensemble.rs</code> plays those parts on real suite instruments in one shared room, each player a slightly different individual. See <code>docs/polyswam_behavioral_spec.md</code>.</p>
  <pre><code>pms-edu list                                      # instruments and program numbers
pms-edu controls oboe                             # its controls, CC and NRPN numbers
pms-edu play song.mid --inst 1:oboe,2:bassoon --wear 0.3 --out duo.wav
pms-edu play song.mid --ensemble ChamberStringsMed --out strings.wav
python3 tools/bench/bench.py score oboe -v        # score against the references
python3 tools/bench/gate.py oboe -v               # playability
python3 tools/bench/listen.py out/listen --v1 &lt;v1 pms_bench&gt;   # A/B listening page</code></pre>
</section>
{cloning.section()}


</main>

<script>
const ATLAS = {data_json};

// ---------------- Sidebar Active Link Highlight ----------------
const navLinks = Array.from(document.querySelectorAll('#nav-list a'));
const sections = navLinks.map(a => document.querySelector(a.getAttribute('href')));
window.addEventListener('scroll', () => {{
  const y = window.scrollY + 120;
  let activeIdx = 0;
  sections.forEach((sec, idx) => {{
    if (sec && sec.offsetTop <= y) activeIdx = idx;
  }});
  navLinks.forEach((a, idx) => a.classList.toggle('active', idx === activeIdx));
}}, {{ passive: true }});

// ---------------- Section 1: Orchestra Scoreboard ----------------
let sbFamily = 'ALL';
let sbQuery = '';
function renderScoreboard() {{
  const tbody = document.getElementById('sb-tbody');
  const q = sbQuery.trim().toLowerCase();
  const rows = ATLAS.scoreboard.filter(r => {{
    if (sbFamily !== 'ALL' && !r.family.startsWith(sbFamily)) return false;
    if (q && !(r.name + ' ' + r.family + ' ' + r.range + ' ' + r.id + ' ' + r.engine).toLowerCase().includes(q)) return false;
    return true;
  }});
  tbody.innerHTML = rows.map(r => {{
    const f = v => v == null ? '–' : v.toFixed(1);
    const pair = p => p ? `<span style="color:var(--text-mute)">${{f(p[0])}} →</span> <strong style="color:#fff">${{f(p[1])}}</strong>` : '–';
    return `<tr>
      <td><strong style="color:#fff">${{r.name}}</strong></td>
      <td>${{r.family}}</td>
      <td class="mono">${{r.range}}</td>
      <td class="mono">${{r.wavs || '–'}}</td>
      <td class="mono">${{pair(r.harm)}}</td>
      <td class="mono">${{f(r.floor)}}</td>
      <td class="mono">${{pair(r.spec)}}</td>
      <td class="mono">${{pair(r.atk)}}</td>
      <td class="mono">${{r.controls || '–'}}</td>
      <td class="mono"><code>${{r.engine}}</code></td>
    </tr>`;
  }}).join('');
}}
document.querySelectorAll('#sb-filters .filter-btn').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('#sb-filters .filter-btn').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    sbFamily = btn.dataset.fam;
    renderScoreboard();
  }});
}});
document.getElementById('sb-search').addEventListener('input', e => {{
  sbQuery = e.target.value;
  renderScoreboard();
}});
renderScoreboard();

// ---------------- Section 7: Interactive Explorer ----------------
let currentInstIdx = 0;

function initExplorer() {{
  const wrap = document.getElementById('exp-buttons');
  wrap.innerHTML = ATLAS.explorer.map((inst, idx) =>
    `<button class="inst-btn ${{idx === 0 ? 'active' : ''}}" data-idx="${{idx}}">${{inst.name}}</button>`
  ).join('');
  wrap.querySelectorAll('.inst-btn').forEach(btn => {{
    btn.addEventListener('click', () => {{
      wrap.querySelectorAll('.inst-btn').forEach(b => b.classList.remove('active'));
      btn.classList.add('active');
      currentInstIdx = Number(btn.dataset.idx);
      renderExplorer();
    }});
  }});
  renderExplorer();
}}

function renderExplorer() {{
  const inst = ATLAS.explorer[currentInstIdx];
  if (!inst) return;
  document.getElementById('exp-meta').innerHTML = `
    <strong>${{inst.name}}</strong> (${{inst.family}}) · Note: <code>${{inst.note}}</code> ·
    Measured F0: <code>${{inst.f0_hz.toFixed(2)}} Hz</code> (${{inst.f0_cents >= 0 ? '+' : ''}}${{inst.f0_cents.toFixed(1)}} c) ·
    Centroid: <code>${{inst.centroid_hz.toFixed(0)}} Hz</code> ·
    HNR: <code>${{inst.hnr_db.toFixed(1)}} dB</code> ·
    Stereo Corr: <code>${{inst.stereo_corr.toFixed(3)}}</code> (S/M <code>${{inst.sm_width_db.toFixed(1)}} dB</code>) ·
    Clicks: <code>${{inst.clicks}}</code><br>
    <span style="color:#cbd5e1">${{inst.physics_note}}</span>
  `;
  document.getElementById('wave-sub').textContent = `${{inst.wav_rel}} · 3 cycles @ ${{inst.f0_hz.toFixed(1)}} Hz`;
  drawWaveform(inst);
  drawSpectrum(inst);
  drawDynamics(inst);
  drawCCPanel(inst);
}}

function drawWaveform(inst) {{
  const cv = document.getElementById('cv-wave');
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  ctx.clearRect(0, 0, W, H);
  // Grid
  ctx.strokeStyle = 'rgba(56,71,102,0.4)';
  ctx.lineWidth = 1;
  ctx.beginPath();
  ctx.moveTo(0, H/2); ctx.lineTo(W, H/2);
  for (let i = 1; i < 3; i++) {{
    const x = (W * i) / 3;
    ctx.moveTo(x, 0); ctx.lineTo(x, H);
  }}
  ctx.stroke();

  const pts = inst.waveform;
  ctx.strokeStyle = '#38bdf8';
  ctx.lineWidth = 2.2;
  ctx.beginPath();
  for (let i = 0; i < pts.length; i++) {{
    const x = (i / (pts.length - 1)) * (W - 24) + 12;
    const y = H / 2 - pts[i] * (H * 0.41);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }}
  ctx.stroke();

  ctx.fillStyle = '#64748b';
  ctx.font = '11px SF Mono, Menlo, monospace';
  ctx.fillText('+1.0', 6, 16);
  ctx.fillText(' 0.0', 6, H/2 - 4);
  ctx.fillText('-1.0', 6, H - 8);
}}

function drawSpectrum(inst) {{
  const cv = document.getElementById('cv-spec');
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  ctx.clearRect(0, 0, W, H);

  const hs = inst.h1_h16_rel_db.slice(0, 16);
  const padL = 38, padR = 14, padT = 18, padB = 26;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const minDb = -65, maxDb = 15;

  // Horizontal dB lines
  ctx.strokeStyle = 'rgba(56,71,102,0.45)';
  ctx.fillStyle = '#64748b';
  ctx.font = '10px SF Mono, Menlo, monospace';
  for (const db of [10, 0, -20, -40, -60]) {{
    const y = padT + ((maxDb - db) / (maxDb - minDb)) * plotH;
    ctx.beginPath(); ctx.moveTo(padL, y); ctx.lineTo(W - padR, y); ctx.stroke();
    ctx.fillText(`${{db}}`, 6, y + 3);
  }}

  const barW = (plotW / hs.length) * 0.66;
  const step = plotW / hs.length;
  hs.forEach((db, idx) => {{
    const clamped = Math.max(minDb, Math.min(maxDb, db));
    const y = padT + ((maxDb - clamped) / (maxDb - minDb)) * plotH;
    const x = padL + idx * step + (step - barW) / 2;
    const isOdd = ((idx + 1) % 2 === 1);
    ctx.fillStyle = isOdd ? '#38bdf8' : '#f59e0b';
    ctx.fillRect(x, y, barW, (padT + plotH) - y);

    ctx.fillStyle = '#94a3b8';
    ctx.font = '10px SF Mono, Menlo, monospace';
    ctx.textAlign = 'center';
    ctx.fillText('H' + (idx + 1), x + barW/2, H - 8);
  }});
  ctx.textAlign = 'left';
}}

function drawDynamics(inst) {{
  const cv = document.getElementById('cv-dyn');
  const ctx = cv.getContext('2d');
  const W = cv.width, H = cv.height;
  ctx.clearRect(0, 0, W, H);
  const pts = inst.dynamics;
  if (!pts || pts.length < 2) {{
    ctx.fillStyle = '#64748b'; ctx.font = '12px SF Mono, monospace';
    ctx.fillText('No pp→ff dynamics files found for this instrument.', 24, H/2);
    return;
  }}

  const padL = 52, padR = 56, padT = 22, padB = 30;
  const plotW = W - padL - padR, plotH = H - padT - padB;
  const rmsVals = pts.map(p => p.rms_db);
  const ctrVals = pts.map(p => p.centroid_hz);
  const rMin = Math.min(...rmsVals) - 4, rMax = Math.max(...rmsVals) + 4;
  const cMin = Math.min(...ctrVals) * 0.85, cMax = Math.max(...ctrVals) * 1.12;

  ctx.strokeStyle = 'rgba(56,71,102,0.45)';
  ctx.strokeRect(padL, padT, plotW, plotH);

  // Plot RMS (Emerald)
  ctx.strokeStyle = '#10b981'; ctx.lineWidth = 2.4; ctx.beginPath();
  pts.forEach((p, i) => {{
    const x = padL + (i / (pts.length - 1)) * plotW;
    const y = padT + (1 - (p.rms_db - rMin) / Math.max(1, rMax - rMin)) * plotH;
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }});
  ctx.stroke();

  // Plot Centroid (Amber)
  ctx.strokeStyle = '#f59e0b'; ctx.lineWidth = 2.4; ctx.beginPath();
  pts.forEach((p, i) => {{
    const x = padL + (i / (pts.length - 1)) * plotW;
    const y = padT + (1 - (p.centroid_hz - cMin) / Math.max(1, cMax - cMin)) * plotH;
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }});
  ctx.stroke();

  // Points & labels
  pts.forEach((p, i) => {{
    const x = padL + (i / (pts.length - 1)) * plotW;
    const yr = padT + (1 - (p.rms_db - rMin) / Math.max(1, rMax - rMin)) * plotH;
    const yc = padT + (1 - (p.centroid_hz - cMin) / Math.max(1, cMax - cMin)) * plotH;
    ctx.fillStyle = '#10b981'; ctx.beginPath(); ctx.arc(x, yr, 4.2, 0, Math.PI*2); ctx.fill();
    ctx.fillStyle = '#f59e0b'; ctx.beginPath(); ctx.arc(x, yc, 4.2, 0, Math.PI*2); ctx.fill();

    ctx.fillStyle = '#e2e8f0'; ctx.font = '11px SF Mono, monospace'; ctx.textAlign = 'center';
    ctx.fillText(p.label, x, H - 10);
    ctx.fillStyle = '#a7f3d0'; ctx.font = '9.5px SF Mono, monospace';
    ctx.fillText(p.rms_db.toFixed(1) + 'dB', x, yr - 8);
    ctx.fillStyle = '#fde68a';
    ctx.fillText(Math.round(p.centroid_hz) + 'Hz', x, yc + 14);
  }});
  ctx.textAlign = 'left';
}}

function drawCCPanel(inst) {{
  const el = document.getElementById('cc-panel');
  const rows = inst.cc_impacts || [];
  if (!rows.length) {{
    el.innerHTML = `<div style="color:#94a3b8;font-size:13px;padding:12px;">
      CC 20–30 sweep data is logged in the family study report. Select <strong>Solo Violin</strong>, <strong>Cello Section</strong>, <strong>Alto Saxophone</strong>, <strong>Bb Clarinet</strong>, or <strong>French Horn F</strong> to inspect per-CC sweep bars.
    </div>`;
    return;
  }}
  const active = rows.filter(r => r.active).slice(0, 8);
  const maxC = Math.max(200, ...active.map(r => Math.abs(r.d_ctrd)));
  el.innerHTML = active.map(r => {{
    const pct = Math.min(100, Math.round((Math.abs(r.d_ctrd) / maxC) * 100));
    const col = r.d_ctrd >= 0 ? '#38bdf8' : '#fb7185';
    const nBadge = r.neutral === 64
      ? '<span class="pill pill-amber" style="font-size:9.5px;padding:1px 5px;">neutral=64</span>'
      : '<span class="pill pill-cyan" style="font-size:9.5px;padding:1px 5px;">neutral=0</span>';
    return `<div style="margin-bottom:9px;">
      <div style="display:flex;justify-content:space-between;font-family:var(--mono);font-size:11.5px;margin-bottom:3px;">
        <span><strong style="color:#fff">${{r.cc}}</strong> ${{nBadge}} <span style="color:#94a3b8">${{r.role}}</span></span>
        <span style="color:${{col}}">ΔCtrd ${{r.d_ctrd >= 0 ? '+' : ''}}${{r.d_ctrd}} Hz · ΔHNR ${{r.d_hnr >= 0 ? '+' : ''}}${{r.d_hnr}} dB</span>
      </div>
      <div style="height:6px;background:#0a0e16;border-radius:4px;overflow:hidden;">
        <div style="width:${{Math.max(4, pct)}}%;height:100%;background:${{col}};border-radius:4px;"></div>
      </div>
    </div>`;
  }}).join('');
}}

initExplorer();
</script>
</body>
</html>
"""


def main():
    parser = argparse.ArgumentParser(description="Build the self-contained PMS Knowledge Atlas HTML.")
    parser.add_argument("--out", default=str(REPO_ROOT / "docs" / "pms-atlas" / "index.html"))
    args = parser.parse_args()

    stats = gather_repo_stats()
    scoreboard = build_orchestra_scoreboard()
    explorer = build_explorer_dataset()

    html = render_html(stats, scoreboard, explorer)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")

    size_kb = out_path.stat().st_size / 1024.0
    print(f"Built PMS Knowledge Atlas: {out_path} ({size_kb:.1f} KB)")
    print(f"  Stats     : {stats['total_wavs']} WAVs, {stats['total_jsons']} JSONs, {stats['rust_loc']} Rust LOC")
    print(f"  Scoreboard: {len(scoreboard)} instrument rows")
    print(f"  Explorer  : {len(explorer)} real measured instruments with waveforms, H1..H16 & dynamics")


if __name__ == "__main__":
    main()
