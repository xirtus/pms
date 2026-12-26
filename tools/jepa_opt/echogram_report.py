"""Automated All-Family ECHOGRAM Research Article & Plate Generator.

Runs 4-channel ECHOGRAM negative-space analysis (`E_ih`, `E_cp`, `E_gap`, `E_res`),
reference quarantine checks, and Living Emptiness `void_score` across every
flagship PMS instrument family (Brass, Reeds, Bowed Strings, Plucked, and real
Ref B VOX), renders pure-stdlib 4-channel PNG plates for every Real + PMS clip,
and emits a publication-ready, zero-CDN interactive HTML research article plus
machine-readable JSON for researchers and content-creator agents.

Usage:
    uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli echogram-report
"""
from __future__ import annotations

import html
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from tools.ref_names import neutral, real

from .echogram import analyze_with_void_score, quarantine_check

REPO_ROOT = Path(__file__).resolve().parents[2]
REFB_RENDERS = Path("/Users/xmacbookm5/Projects/ursula/studio/renders")


def _load_proto_module():
    proto_path = REPO_ROOT / "docs" / "moonshots" / "echogram" / "echogram_proto.py"
    if not proto_path.exists():
        raise FileNotFoundError(f"Missing echogram_proto.py at {proto_path}")
    spec = importlib.util.spec_from_file_location("echogram_proto", str(proto_path))
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _ref_href(ref_wav: str, out_dir: Path) -> str:
    """Link for the page. A recording with a neutral name is played through a local link of that name."""
    target = Path(real(ref_wav))
    if target.name == Path(ref_wav).name:
        return _rel_href(target, out_dir)
    link = out_dir / "refs" / Path(ref_wav).name
    link.parent.mkdir(parents=True, exist_ok=True)
    link.unlink(missing_ok=True)
    link.symlink_to(target)
    return f"refs/{link.name}"


def _rel_href(target: Path, from_dir: Path) -> str:
    try:
        return os.path.relpath(str(target.resolve()), str(from_dir.resolve())).replace("\\", "/")
    except ValueError:
        return target.resolve().as_uri()


def _pick_existing(directory: Path, candidates: Sequence[str]) -> Optional[Path]:
    for name in candidates:
        p = directory / name
        if p.exists():
            return p
    wavs = sorted(directory.glob("*.wav"))
    return wavs[0] if wavs else None


def default_all_family_suite() -> List[Dict[str, Any]]:
    """Canonical all-family Real vs PMS suite.

    NOTE: VOX references point EXCLUSIVELY to real Ref B renders in
    `/Users/xmacbookm5/Projects/ursula/studio/renders/` — never `ref/vocal_synth/wavs/`.
    """
    alto_ref = _pick_existing(REPO_ROOT / "ref/woodwinds/alto_sax", ["g4.wav", "f4.wav", "c4.wav", "f5.wav"])
    clar_ref = _pick_existing(REPO_ROOT / "ref/woodwinds/clarinet", ["c4.wav", "g4.wav", "f4.wav"])

    suite: List[Dict[str, Any]] = [
        {
            "slug": "flugelhorn_feels_so_good_15s",
            "title": "Bb Flugelhorn — Feels So Good (15 s Phrase)",
            "family": "Brass",
            "instrument": "bb_flugelhorn",
            "rust_file": "src/trumpet.rs",
            "ref_wav": REPO_ROOT / "out/pms_demos/flugelhorn_feels_so_good/01_real_ref_15s.wav",
            "pms_wav": REPO_ROOT / "out/pms_demos/flugelhorn_feels_so_good/02_pms_duplicate.wav",
            "midi": None,
            "ref_label": "Real Chuck Mangione (15 s)",
            "prescription": (
                "Harmonics are already near-exact (2.09 dB Mel, -0.10 dB bias), but E_ih exposes a "
                "-12 to -19 dB air tomb above 6 kHz (tilt -11.8 vs -7.8 dB/oct), E_cp shows 3x softer "
                "lip closure (dx_kurtosis 1.6 vs 4.8), and E_gap room tails drop -11.6 dB in phrase gaps. "
                "Fix: add -7.8 dB/oct cycle-synchronous mouthpiece air silk, sharpen lip-closure shock, "
                "and lift studio room tail in src/trumpet.rs."
            ),
        },
        {
            "slug": "bb_flugelhorn_f4",
            "title": "Bb Flugelhorn — Sustained F4",
            "family": "Brass",
            "instrument": "bb_flugelhorn",
            "rust_file": "src/trumpet.rs",
            "ref_wav": REPO_ROOT / "ref/trumpet/flugelhorn/f4.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/bb_flugelhorn_pms.wav",
            "midi": 65,
            "ref_label": "Real Flugelhorn F4",
            "prescription": (
                "VACUUM_VOID (flatness 0.0007 vs 0.1426). Inject shaped -8.5 dB/oct mouthpiece "
                "turbulence and subtle embouchure micro-jitter in src/trumpet.rs."
            ),
        },
        {
            "slug": "bb_trumpet_f4",
            "title": "Bb Trumpet — Sustained F4",
            "family": "Brass",
            "instrument": "bb_trumpet",
            "rust_file": "src/trumpet_classic.rs",
            "ref_wav": REPO_ROOT / "ref/trumpet/bb/f4.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/bb_trumpet_pms.wav",
            "midi": 65,
            "ref_label": "Real Bb Trumpet F4",
            "prescription": (
                "VACUUM_VOID above 6 kHz (-15.4 dB HF air tomb). Shape bore-exit turbulence and "
                "nonlinear wave-steepening shock in src/trumpet_classic.rs."
            ),
        },
        {
            "slug": "tenor_trombone_f3",
            "title": "Tenor Trombone — Sustained F3",
            "family": "Brass",
            "instrument": "tenor_trombone",
            "rust_file": "src/trumpet_classic.rs",
            "ref_wav": REPO_ROOT / "ref/trombone/tenor_bass/f3.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/tenor_trombone_pms.wav",
            "midi": 53,
            "ref_label": "Real Tenor Trombone F3",
            "prescription": (
                "Already CLEAN (86.9/100)! Minor +4.1 dB/oct void tilt warming in src/trumpet_classic.rs "
                "will push it past 92+."
            ),
        },
        {
            "slug": "tenor_sax_c4",
            "title": "Tenor Saxophone — Sustained C4",
            "family": "Reeds",
            "instrument": "tenor_sax",
            "rust_file": "src/reed.rs",
            "ref_wav": REPO_ROOT / "ref/woodwinds/tenor_sax/c4.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/tenor_sax_pms.wav",
            "midi": 60,
            "ref_label": "Real Tenor Sax C4",
            "prescription": (
                "Highest score on the board (CLEAN 88.2/100) after S3 conical-polarity SysID fix. "
                "Trim 6-12 kHz breath shelf slightly (-6 dB) to match real reed air silk."
            ),
        },
        {
            "slug": "alto_sax_g4",
            "title": "Alto Saxophone — Sustained G4",
            "family": "Reeds",
            "instrument": "alto_sax",
            "rust_file": "src/reed.rs",
            "ref_wav": alto_ref if alto_ref else REPO_ROOT / "ref/woodwinds/alto_sax/g4.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/alto_sax_pms.wav",
            "midi": 67,
            "ref_label": "Real Alto Sax G4",
            "prescription": (
                "VACUUM_VOID + overly rounded reed closure (dx_kurtosis 0.5 vs 4.8). Add -4.5 dB/oct "
                "reed-tip air turbulence, crisper reed-lay beating, and pre-note breath onset in src/reed.rs."
            ),
        },
        {
            "slug": "bb_clarinet_c4",
            "title": "Bb Clarinet — Sustained C4",
            "family": "Reeds",
            "instrument": "bb_clarinet",
            "rust_file": "src/reed.rs",
            "ref_wav": clar_ref if clar_ref else REPO_ROOT / "ref/woodwinds/clarinet/c4.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/bb_clarinet_pms.wav",
            "midi": 60,
            "ref_label": "Real Bb Clarinet C4",
            "prescription": (
                "VACUUM_VOID (flatness 0.022 vs 0.052). Lift subtle cylindrical-bore reed air "
                "at -3.7 dB/oct in src/reed.rs without disturbing odd-harmonic balance."
            ),
        },
        {
            "slug": "solo_violin_g4",
            "title": "Solo Violin — Sustained G4",
            "family": "Strings",
            "instrument": "solo_violin",
            "rust_file": "src/violin.rs",
            "ref_wav": REPO_ROOT / "ref/violin/g4.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/solo_violin_pms.wav",
            "midi": 67,
            "ref_label": "Real Solo Violin G4",
            "prescription": (
                "Rosin void tilted +5.9 dB/oct too bright (-2.1 vs -8.0 dB/oct) — directly explains "
                "perceived scratchiness — plus E_res MAE = 14.4 dB. Low-pass bow-hair rosin noise to "
                "-8.0 dB/oct and sharpen Helmholtz stick-slip corner in src/violin.rs."
            ),
        },
        {
            "slug": "solo_cello_a3",
            "title": "Solo Cello — Sustained A2 (110 Hz ref/cello/a3.wav)",
            "family": "Strings",
            "instrument": "solo_cello",
            "rust_file": "src/bowed_string.rs",
            "ref_wav": REPO_ROOT / "ref/cello/a3.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/solo_cello_pms.wav",
            "midi": 45,
            "ref_label": "Real Solo Cello A2 (110 Hz)",
            "prescription": (
                "CLEAN (76.4/100) after M1 multi-pitch body deconvolution. Next gain: lower E_res MAE "
                "(15.2 dB) via subtle bow-pressure micro-variation & sympathetic body decay in src/bowed_string.rs."
            ),
        },
        {
            "slug": "classical_guitar_g3",
            "title": "Classical Guitar — Plucked G3",
            "family": "Plucked",
            "instrument": "classical_guitar",
            "rust_file": "src/plucked.rs",
            "ref_wav": REPO_ROOT / "ref/piano/guitar_arpeggios/03_note_G3_m55_v90.wav",
            "pms_wav": REPO_ROOT / "out/echogram_audit/classical_guitar_pms.wav",
            "midi": 55,
            "ref_label": "Real Classical Guitar G3",
            "prescription": (
                "VACUUM_VOID + noise floor +3.6 dB/oct too bright. Warm nylon-nail release air to "
                "-9.4 dB/oct and sustain sympathetic open-string tail in src/plucked.rs."
            ),
        },
        {
            "slug": "vox_opera_diva_refb_v08",
            "title": "VOX Opera Diva vs Real Ref B voice 8 (G4)",
            "family": "VOX",
            "instrument": "opera_diva",
            "rust_file": "src/vocal.rs",
            "ref_wav": Path(real(REFB_RENDERS / "note_refb_v08_m67_3803863043efea49.wav")),
            "pms_wav": REPO_ROOT / "out/echogram_audit/opera_diva_pms.wav",
            "midi": 67,
            "ref_label": "Real Ref B voice 8 (G4)",
            "prescription": (
                "WHITE_HISS_OVERSHOOT! Aspiration noise is inverted at +6.2 dB/oct (flatness 0.403 "
                "vs voice 8's silky -4.4 dB/oct, flatness 0.042). Filter post-tract aspiration through "
                "a -4.5 dB/oct glottal silk shelf in src/vocal.rs."
            ),
        },
        {
            "slug": "vox_soprano_pop_refb_v01",
            "title": "VOX Soprano Pop vs Real Ref B voice 1 (F4)",
            "family": "VOX",
            "instrument": "soprano_pop",
            "rust_file": "src/vocal.rs",
            "ref_wav": Path(real(REFB_RENDERS / "note_refb_v01_m65_dba46802f756b012.wav")),
            "pms_wav": REPO_ROOT / "out/echogram_audit/soprano_pop_pms.wav",
            "midi": 65,
            "ref_label": "Real Ref B voice 1 (F4)",
            "prescription": (
                "WHITE_HISS_OVERSHOOT! Tilt +3.2 vs -4.2 dB/oct (+7.4 dB/oct static fizz, flatness "
                "0.472 vs 0.044). Replace flat white aspiration with formant-shaped -4.2 dB/oct silk "
                "air in src/vocal.rs."
            ),
        },
    ]
    return suite


def _ensure_pms_render(case: Dict[str, Any], pms_bin: Path, audit_dir: Path, force_render: bool = False) -> Path:
    pms_wav = Path(case["pms_wav"])
    if case["midi"] is None:
        if not pms_wav.exists():
            raise FileNotFoundError(f"Pre-rendered phrase WAV missing: {pms_wav}")
        return pms_wav
    if pms_wav.exists() and not force_render:
        return pms_wav
    audit_dir.mkdir(parents=True, exist_ok=True)
    ev_p = audit_dir / f"{case['instrument']}.events"
    ev_p.write_text(f"clip {case['instrument']} 2.2 {pms_wav} 42\n0.05 on {case['midi']} 100\n1.85 off {case['midi']}\n")
    res = subprocess.run([str(pms_bin), str(ev_p)], capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"pms_bench failed for {case['instrument']}: {res.stderr.strip()}")
    return pms_wav


def _svg_leaderboard(records: List[Dict[str, Any]]) -> str:
    ordered = sorted(records, key=lambda r: r["void_score"])
    row_h = 26
    pad_top = 34
    h = pad_top + len(ordered) * row_h + 24
    w = 720
    left = 230
    bar_w = 400
    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="Master Living Emptiness Leaderboard">',
        f'<text x="12" y="20" fill="#f4cc6c" font-size="12" font-family="ui-monospace,monospace" font-weight="700">'
        f'MASTER LIVING-EMPTINESS SCORE (0-100, HIGHER = CLOSER TO REAL INSTRUMENT)</text>',
        f'<line x1="{left + bar_w * 0.75:.1f}" y1="{pad_top - 6}" x2="{left + bar_w * 0.75:.1f}" y2="{h - 18}" '
        f'stroke="#3a4c4e" stroke-dasharray="3,3" stroke-width="1"/>',
        f'<text x="{left + bar_w * 0.75 + 4:.1f}" y="{pad_top - 8}" fill="#7ce6c4" font-size="9" font-family="ui-monospace,monospace">CLEAN >= 75</text>',
    ]
    for i, r in enumerate(ordered):
        y = pad_top + i * row_h
        score = max(0.0, min(100.0, float(r["void_score"])))
        bw = bar_w * (score / 100.0)
        verdict = r["verdict"]
        reasons = r.get("reasons", [])
        if verdict == "CLEAN":
            col = "#5ce0f0"
        elif "WHITE_HISS_OVERSHOOT" in reasons:
            col = "#ff4d64"
        else:
            col = "#f4a24c"
        label = f"{r['family'][:3].upper()} · {r['title'][:28]}"
        tag = "CLEAN" if verdict == "CLEAN" else (reasons[0] if reasons else verdict)
        parts.append(f'<text x="12" y="{y + 14}" fill="#dcd6ec" font-size="10.5" font-family="ui-monospace,monospace">{html.escape(label)}</text>')
        parts.append(f'<rect x="{left}" y="{y + 3}" width="{bar_w}" height="15" rx="3" fill="#131124"/>')
        parts.append(f'<rect x="{left}" y="{y + 3}" width="{bw:.1f}" height="15" rx="3" fill="{col}"/>')
        parts.append(f'<text x="{left + bar_w + 8}" y="{y + 14}" fill="#f5f2fc" font-size="10.5" font-family="ui-monospace,monospace">{score:5.1f}  {html.escape(tag[:16])}</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def _svg_phase_diagram(records: List[Dict[str, Any]]) -> str:
    """Negative-space Phase Diagram: Void Tilt (dB/oct) vs log10(Void Flatness)."""
    w, h = 720, 380
    ml, mr, mt, mb = 64, 24, 34, 48
    pw, ph = w - ml - mr, h - mt - mb

    # Axes: x = log10(flatness) in [-3.5, 0.0], y = tilt in [-14, +8] dB/oct
    x_min, x_max = -3.5, 0.0
    y_min, y_max = -14.0, 8.0

    def sx(flat: float) -> float:
        lx = math.log10(max(flat, 10.0 ** x_min))
        lx = max(x_min, min(x_max, lx))
        return ml + (lx - x_min) / (x_max - x_min) * pw

    def sy(tilt: float) -> float:
        t = max(y_min, min(y_max, tilt))
        return mt + (1.0 - (t - y_min) / (y_max - y_min)) * ph

    # Shaded diagnostic zones
    vac_x2 = sx(0.015)
    hiss_x1 = sx(0.30)
    hiss_y2 = sy(1.0)
    sweet_x1, sweet_x2 = sx(0.015), sx(0.20)
    sweet_y1, sweet_y2 = sy(-3.0), sy(-11.5)

    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="Negative Space Phase Diagram: Tilt vs Flatness">',
        f'<text x="12" y="20" fill="#f4cc6c" font-size="12" font-family="ui-monospace,monospace" font-weight="700">'
        f'NEGATIVE-SPACE PHASE DIAGRAM: REAL (CYAN) -> PMS (GOLD/RED) ACROSS ALL FAMILIES</text>',
        # Background
        f'<rect x="{ml}" y="{mt}" width="{pw}" height="{ph}" fill="#0c0b18" stroke="#2c2644"/>',
        # Vacuum Tomb zone
        f'<rect x="{ml}" y="{mt}" width="{vac_x2 - ml:.1f}" height="{ph}" fill="rgba(244,162,76,0.10)"/>',
        f'<text x="{ml + 6}" y="{mt + 16}" fill="#f4a24c" font-size="9.5" font-family="ui-monospace,monospace" font-weight="700">VACUUM_VOID TOMB</text>',
        f'<text x="{ml + 6}" y="{mt + 28}" fill="#b3885c" font-size="8.5" font-family="ui-monospace,monospace">(flat &lt; 0.015)</text>',
        # White Hiss Overshoot zone
        f'<rect x="{hiss_x1:.1f}" y="{mt}" width="{ml + pw - hiss_x1:.1f}" height="{hiss_y2 - mt:.1f}" fill="rgba(255,77,100,0.16)"/>',
        f'<text x="{hiss_x1 + 5:.1f}" y="{mt + 16}" fill="#ff4d64" font-size="9.5" font-family="ui-monospace,monospace" font-weight="700">WHITE_HISS</text>',
        f'<text x="{hiss_x1 + 5:.1f}" y="{mt + 28}" fill="#ff8a99" font-size="8.5" font-family="ui-monospace,monospace">OVERSHOOT</text>',
        # Living Acoustic Sweet Spot
        f'<rect x="{sweet_x1:.1f}" y="{sweet_y1:.1f}" width="{sweet_x2 - sweet_x1:.1f}" height="{sweet_y2 - sweet_y1:.1f}" '
        f'fill="rgba(92,224,240,0.08)" stroke="rgba(92,224,240,0.35)" stroke-dasharray="4,3"/>',
        f'<text x="{sweet_x1 + 8:.1f}" y="{sweet_y2 - 8:.1f}" fill="#5ce0f0" font-size="9.5" font-family="ui-monospace,monospace" font-weight="700">'
        f'LIVING ACOUSTIC SWEET SPOT (REAL INSTRUMENTS)</text>',
    ]

    # Grid lines
    for tv in [-12, -8, -4, 0, 4]:
        yy = sy(tv)
        parts.append(f'<line x1="{ml}" y1="{yy:.1f}" x2="{ml + pw}" y2="{yy:.1f}" stroke="#1c1930" stroke-width="1"/>')
        parts.append(f'<text x="{ml - 8}" y="{yy + 3:.1f}" text-anchor="end" fill="#9a93b3" font-size="9.5" font-family="ui-monospace,monospace">{tv:+d}</text>')
    for fv, lbl in [(0.001, "0.001"), (0.01, "0.01"), (0.05, "0.05"), (0.1, "0.1"), (0.3, "0.3"), (1.0, "1.0")]:
        xx = sx(fv)
        parts.append(f'<line x1="{xx:.1f}" y1="{mt}" x2="{xx:.1f}" y2="{mt + ph}" stroke="#1c1930" stroke-width="1"/>')
        parts.append(f'<text x="{xx:.1f}" y="{mt + ph + 16}" text-anchor="middle" fill="#9a93b3" font-size="9.5" font-family="ui-monospace,monospace">{lbl}</text>')

    parts.append(f'<text x="{ml + pw / 2:.1f}" y="{h - 10}" text-anchor="middle" fill="#cbc4dc" font-size="10" font-family="ui-monospace,monospace">Inter-Harmonic Void Flatness (1-12 kHz, log scale)</text>')
    parts.append(f'<text x="16" y="{mt + ph / 2:.1f}" text-anchor="middle" fill="#cbc4dc" font-size="10" font-family="ui-monospace,monospace" transform="rotate(-90 16 {mt + ph / 2:.1f})">Void Spectral Tilt (dB/oct)</text>')

    # Vectors from Real -> PMS
    for r in records:
        rx, ry = sx(r["ref_eih"]["void_flatness_1_12k"]), sy(r["ref_eih"]["void_tilt_db_per_oct"])
        px, py = sx(r["pms_eih"]["void_flatness_1_12k"]), sy(r["pms_eih"]["void_tilt_db_per_oct"])
        col = "#5ce0f0" if r["verdict"] == "CLEAN" else ("#ff4d64" if "WHITE_HISS_OVERSHOOT" in r["reasons"] else "#f4a24c")
        parts.append(f'<line x1="{rx:.1f}" y1="{ry:.1f}" x2="{px:.1f}" y2="{py:.1f}" stroke="{col}" stroke-opacity="0.55" stroke-width="1.5"/>')
        parts.append(f'<circle cx="{rx:.1f}" cy="{ry:.1f}" r="4.2" fill="#5ce0f0" stroke="#05050b" stroke-width="1"/>')
        parts.append(f'<rect x="{px - 4:.1f}" y="{py - 4:.1f}" width="8" height="8" rx="1.5" fill="{col}" stroke="#05050b" stroke-width="1"/>')
        short = r["slug"].replace("_feels_so_good_15s", "_FSG").replace("vox_", "")[:13]
        parts.append(f'<text x="{px + 6:.1f}" y="{py + 3:.1f}" fill="#ece7f5" font-size="8.5" font-family="ui-monospace,monospace">{html.escape(short)}</text>')

    parts.append("</svg>")
    return "\n".join(parts)


def _svg_hf_air_budget(records: List[Dict[str, Any]]) -> str:
    """Grouped bar chart of 6-12 kHz Void Air (dBFS): Real vs PMS."""
    w = 720
    row_h = 26
    pad_top = 34
    h = pad_top + len(records) * row_h + 26
    left = 220
    bar_w = 420
    lo, hi = -130.0, -60.0

    def bx(db: float) -> float:
        t = (max(lo, min(hi, db)) - lo) / (hi - lo)
        return bar_w * t

    parts = [
        f'<svg viewBox="0 0 {w} {h}" class="chart-svg" role="img" aria-label="6-12 kHz Inter-Harmonic Air Budget">',
        f'<text x="12" y="20" fill="#f4cc6c" font-size="12" font-family="ui-monospace,monospace" font-weight="700">'
        f'6-12 kHz INTER-HARMONIC AIR FLOOR (dBFS): REAL (CYAN) vs PMS (GOLD)</text>',
    ]
    for i, r in enumerate(records):
        y = pad_top + i * row_h
        r_db = float(r["ref_eih"]["void_6_12k_dbfs"])
        p_db = float(r["pms_eih"]["void_6_12k_dbfs"])
        delta = p_db - r_db
        label = r["title"][:28]
        parts.append(f'<text x="12" y="{y + 14}" fill="#dcd6ec" font-size="10" font-family="ui-monospace,monospace">{html.escape(label)}</text>')
        parts.append(f'<rect x="{left}" y="{y + 2}" width="{bar_w}" height="8" rx="2" fill="#131124"/>')
        parts.append(f'<rect x="{left}" y="{y + 2}" width="{bx(r_db):.1f}" height="8" rx="2" fill="#5ce0f0"/>')
        parts.append(f'<rect x="{left}" y="{y + 12}" width="{bar_w}" height="8" rx="2" fill="#131124"/>')
        p_col = "#ff4d64" if delta > 8.0 else ("#f4a24c" if delta < -8.0 else "#f4cc6c")
        parts.append(f'<rect x="{left}" y="{y + 12}" width="{bx(p_db):.1f}" height="8" rx="2" fill="{p_col}"/>')
        parts.append(f'<text x="{left + bar_w + 8}" y="{y + 15}" fill="#ece7f5" font-size="9.5" font-family="ui-monospace,monospace">{delta:+5.1f} dB</text>')
    parts.append("</svg>")
    return "\n".join(parts)


def generate_all_family_report(
    out_dir: Path,
    pms_bin: Optional[Path] = None,
    force_render: bool = False,
) -> Dict[str, Any]:
    """Run full ECHOGRAM audit + plate rendering + research HTML generation."""
    t0 = time.perf_counter()
    proto = _load_proto_module()

    out_dir = Path(out_dir)
    assets_dir = out_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    audit_dir = REPO_ROOT / "out/echogram_audit"
    pms_bin = pms_bin or (REPO_ROOT / "target/release/pms_bench")

    suite = default_all_family_suite()
    records: List[Dict[str, Any]] = []
    hero_results: List[dict] = []

    for case in suite:
        ref_wav = Path(case["ref_wav"])
        if not ref_wav.exists():
            print(f"[echogram-report] SKIP missing ref: {case['slug']} -> {ref_wav}", file=sys.stderr)
            continue
        pms_wav = _ensure_pms_render(case, pms_bin=pms_bin, audit_dir=audit_dir, force_render=force_render)

        # 1. Quarantine check + Living Emptiness void_score (tools/jepa_opt/echogram.py)
        q_ref = quarantine_check(ref_wav)
        m_pms_v1, vs = analyze_with_void_score(pms_wav, ref_wav)

        # 2. Full 4-channel visual plate rendering via echogram_proto.py
        ref_model = proto.build_human_baseline_model(ref_wav)
        res_ref = proto.analyze_clip(
            ref_wav,
            label=f"REAL · {case['title']}",
            provenance=f"real_{case['family'].lower()}",
            external_model=ref_model,
            external_label=case["ref_label"],
            is_external_self=True,
        )
        res_pms = proto.analyze_clip(
            pms_wav,
            label=f"PMS  · {case['title']}",
            provenance=f"pms_{case['instrument']}",
            external_model=ref_model,
            external_label=case["ref_label"],
            is_external_self=False,
        )

        ref_png = assets_dir / f"{case['slug']}_real.png"
        pms_png = assets_dir / f"{case['slug']}_pms.png"
        proto.render_clip_plate(res_ref, ref_png)
        proto.render_clip_plate(res_pms, pms_png)

        # Include flagship pairs in the Hero Rosetta Stone strip
        if case["slug"] in {
            "flugelhorn_feels_so_good_15s",
            "tenor_sax_c4",
            "solo_violin_g4",
            "solo_cello_a3",
            "vox_opera_diva_refb_v08",
        }:
            hero_results.append(res_ref)
            hero_results.append(res_pms)

        m_ref = res_ref["metrics"]
        m_pms = res_pms["metrics"]
        score_val = round(float(vs["score"]), 2)
        verdict_val = str(vs["verdict"])
        reasons_val = list(vs.get("reasons", []))
        tilt_d = round(float(vs.get("tilt_delta_db_per_oct", 0.0)), 2)
        flat_d = round(float(vs.get("flatness_delta", 0.0)), 4)
        eres_mae = round(float(vs.get("e_res_ref_mae_db", 0.0)), 2)
        if verdict_val == "CLEAN":
            live_rx = (
                f"CLEAN ({score_val:.1f}/100) — Zero negative-space quarantine flags in {case['rust_file']}. "
                f"E_ih tilt delta {tilt_d:+.2f} dB/oct, flatness delta {flat_d:+.4f}, E_res MAE {eres_mae:.2f} dB."
            )
        else:
            live_rx = (
                f"QUARANTINE ({', '.join(reasons_val)}) at {score_val:.1f}/100 in {case['rust_file']}: "
                f"tilt delta {tilt_d:+.2f} dB/oct, flatness delta {flat_d:+.4f}, E_res MAE {eres_mae:.2f} dB. "
                f"{case['prescription']}"
            )
        records.append({
            "slug": case["slug"],
            "title": case["title"],
            "family": case["family"],
            "instrument": case["instrument"],
            "rust_file": case["rust_file"],
            "ref_label": case["ref_label"],
            "ref_wav": neutral(ref_wav),
            "pms_wav": str(pms_wav),
            "ref_png": f"assets/{ref_png.name}",
            "pms_png": f"assets/{pms_png.name}",
            "ref_quarantined": bool(q_ref.get("verdict") == "QUARANTINE"),
            "ref_q_reasons": list(q_ref.get("reasons", [])),
            "void_score": score_val,
            "verdict": verdict_val,
            "reasons": reasons_val,
            "penalties": vs.get("penalties", {}),
            "e_res_ref_mae_db": eres_mae,
            "tilt_delta_db_per_oct": tilt_d,
            "flatness_delta": flat_d,
            "ref_eih": m_ref["e_ih"],
            "pms_eih": m_pms["e_ih"],
            "ref_ecp": m_ref["e_cp"],
            "pms_ecp": m_pms["e_cp"],
            "ref_egap": m_ref["e_gap"],
            "pms_egap": m_pms["e_gap"],
            "ref_eres": m_ref["e_res"],
            "pms_eres": m_pms["e_res"],
            "prescription": live_rx,
        })

    hero_name = "echogram_all_families_hero.png"
    if hero_results:
        proto.render_hero_comparison(hero_results, assets_dir / hero_name)

    elapsed_s = round(time.perf_counter() - t0, 2)
    summary = {
        "schema": "pms.echogram_research_report/1.0",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "compute_s": elapsed_s,
        "n_pairs": len(records),
        "n_plates": len(records) * 2 + (1 if hero_results else 0),
        "n_clean": sum(1 for r in records if r["verdict"] == "CLEAN"),
        "n_quarantine": sum(1 for r in records if r["verdict"] != "CLEAN"),
        "mean_void_score": round(sum(r["void_score"] for r in records) / max(1, len(records)), 2),
        "hero_png": f"assets/{hero_name}",
        "records": records,
    }

    data_json = out_dir / "echogram_all_families_data.json"
    data_json.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")

    html_path = out_dir / "echogram_all_families.html"
    _write_research_html(html_path, out_dir, summary)

    return {
        "html_path": str(html_path),
        "json_path": str(data_json),
        "hero_path": str(assets_dir / hero_name),
        "n_pairs": summary["n_pairs"],
        "n_plates": summary["n_plates"],
        "mean_void_score": summary["mean_void_score"],
        "compute_s": elapsed_s,
    }


def _write_research_html(html_path: Path, out_dir: Path, summary: Dict[str, Any]) -> None:
    records = summary["records"]
    svg_lb = _svg_leaderboard(records)
    svg_phase = _svg_phase_diagram(records)
    svg_hf = _svg_hf_air_budget(records)

    families = sorted({r["family"] for r in records})
    fam_buttons = ['<button class="flt active" data-fam="ALL">All Families</button>'] + [
        f'<button class="flt" data-fam="{html.escape(f)}">{html.escape(f)}</button>' for f in families
    ]

    table_rows = []
    cards = []
    for r in sorted(records, key=lambda x: x["void_score"]):
        verdict = r["verdict"]
        reasons = r["reasons"]
        badge_cls = "badge-clean" if verdict == "CLEAN" else ("badge-hiss" if "WHITE_HISS_OVERSHOOT" in reasons else "badge-vac")
        badge_txt = "CLEAN" if verdict == "CLEAN" else ", ".join(reasons)
        ref_href = _ref_href(r["ref_wav"], out_dir)
        pms_href = _rel_href(Path(r["pms_wav"]), out_dir)

        table_rows.append(
            f'<tr data-fam="{html.escape(r["family"])}" data-verdict="{html.escape(verdict)}">'
            f'<td><span class="fam-pill">{html.escape(r["family"])}</span></td>'
            f'<td><a href="#{html.escape(r["slug"])}">{html.escape(r["title"])}</a></td>'
            f'<td class="num"><b>{r["void_score"]:.1f}</b></td>'
            f'<td><span class="badge {badge_cls}">{html.escape(badge_txt)}</span></td>'
            f'<td class="num">{r["ref_eih"]["void_tilt_db_per_oct"]:+.1f} &rarr; {r["pms_eih"]["void_tilt_db_per_oct"]:+.1f}</td>'
            f'<td class="num">{r["ref_eih"]["void_flatness_1_12k"]:.4f} &rarr; {r["pms_eih"]["void_flatness_1_12k"]:.4f}</td>'
            f'<td class="num">{r["ref_eih"]["void_6_12k_dbfs"]:.1f} &rarr; {r["pms_eih"]["void_6_12k_dbfs"]:.1f} dB</td>'
            f'<td class="num">{r["ref_egap"]["dx_kurtosis"]:.1f} &rarr; {r["pms_egap"]["dx_kurtosis"]:.1f}</td>'
            f'<td class="num">{r["e_res_ref_mae_db"]:.1f} dB</td>'
            f'<td><code>{html.escape(r["rust_file"])}</code></td>'
            f'</tr>'
        )

        cards.append(f"""
<article class="pair-card" id="{html.escape(r['slug'])}" data-fam="{html.escape(r['family'])}" data-verdict="{html.escape(verdict)}">
  <div class="card-head">
    <div>
      <span class="fam-pill">{html.escape(r['family'])}</span>
      <span class="rust-pill">{html.escape(r['rust_file'])}</span>
      <h3>{html.escape(r['title'])}</h3>
    </div>
    <div class="score-box">
      <div class="score-num">{r['void_score']:.1f}<span>/100</span></div>
      <span class="badge {badge_cls}">{html.escape(badge_txt)}</span>
    </div>
  </div>

  <div class="plates-grid">
    <div class="plate-col">
      <div class="plate-label real">REAL REFERENCE · {html.escape(r['ref_label'])}</div>
      <a href="{html.escape(r['ref_png'])}" target="_blank" title="Open full-resolution Real ECHOGRAM plate">
        <img src="{html.escape(r['ref_png'])}" loading="lazy" alt="Real ECHOGRAM {html.escape(r['title'])}">
      </a>
      <audio controls preload="none" src="{html.escape(ref_href)}"></audio>
    </div>
    <div class="plate-col">
      <div class="plate-label pms">PMS SYNTHESIS · <code>{html.escape(r['instrument'])}</code></div>
      <a href="{html.escape(r['pms_png'])}" target="_blank" title="Open full-resolution PMS ECHOGRAM plate">
        <img src="{html.escape(r['pms_png'])}" loading="lazy" alt="PMS ECHOGRAM {html.escape(r['title'])}">
      </a>
      <audio controls preload="none" src="{html.escape(pms_href)}"></audio>
    </div>
  </div>

  <div class="metrics-strip">
    <div><span>E_ih Tilt</span><b>{r['ref_eih']['void_tilt_db_per_oct']:+.1f} &rarr; {r['pms_eih']['void_tilt_db_per_oct']:+.1f} dB/oct</b></div>
    <div><span>E_ih Flatness</span><b>{r['ref_eih']['void_flatness_1_12k']:.4f} &rarr; {r['pms_eih']['void_flatness_1_12k']:.4f}</b></div>
    <div><span>6-12 kHz Air</span><b>{r['ref_eih']['void_6_12k_dbfs']:.1f} &rarr; {r['pms_eih']['void_6_12k_dbfs']:.1f} dBFS</b></div>
    <div><span>dx Kurtosis</span><b>{r['ref_egap']['dx_kurtosis']:.1f} &rarr; {r['pms_egap']['dx_kurtosis']:.1f}</b></div>
    <div><span>Cycle Var</span><b>{r['ref_ecp']['cycle_void_var_ratio']:.3f} &rarr; {r['pms_ecp']['cycle_void_var_ratio']:.3f}</b></div>
    <div><span>E_res MAE</span><b>{r['e_res_ref_mae_db']:.2f} dB</b></div>
  </div>

  <div class="rx-box">
    <b>DSP Physics Prescription:</b> {html.escape(r['prescription'])}
  </div>
</article>""")

    doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Listening to the Emptiness — All-Family ECHOGRAM Research Atlas (PMS &amp; VOX)</title>
<style>
  :root {{
    --bg: #05050b;
    --panel: #0b0a16;
    --panel2: #110f22;
    --border: #2a2442;
    --gold: #f4cc6c;
    --amber: #f4a24c;
    --cyan: #5ce0f0;
    --crimson: #ff4d64;
    --mint: #7ce6c4;
    --ink: #ece7f5;
    --muted: #9a93b3;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 32px clamp(16px, 4vw, 48px) 72px;
    background: radial-gradient(circle at 15% 0%, #1a103a 0%, var(--bg) 48%);
    color: var(--ink);
    font: 15px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", system-ui, sans-serif;
  }}
  a {{ color: var(--cyan); text-decoration: none; }}
  a:hover {{ text-decoration: underline; }}
  code {{
    font: 12.5px ui-monospace, SFMono-Regular, Menlo, monospace;
    background: #17142b; padding: 2px 6px; border-radius: 4px; color: var(--gold);
  }}
  header.hero {{
    border-bottom: 1px solid rgba(244,204,108,0.45);
    padding-bottom: 24px; margin-bottom: 28px;
  }}
  .eyebrow {{
    font: 11px ui-monospace, monospace; letter-spacing: 0.14em; text-transform: uppercase;
    color: var(--cyan); margin-bottom: 8px;
  }}
  h1 {{
    margin: 0; font-size: clamp(26px, 3.6vw, 40px); line-height: 1.15;
    letter-spacing: 0.02em; color: var(--gold);
  }}
  .subtitle {{
    max-width: 860px; color: #cbc4dc; font-size: 16px; margin: 12px 0 18px;
  }}
  .kpi-row {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(155px, 1fr)); gap: 12px;
    margin-top: 16px;
  }}
  .kpi {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 12px 14px;
  }}
  .kpi .k-val {{ font: 700 22px ui-monospace, monospace; color: var(--gold); }}
  .kpi .k-lbl {{ font: 11px ui-monospace, monospace; color: var(--muted); text-transform: uppercase; }}
  h2 {{
    color: var(--gold); font-size: 18px; letter-spacing: 0.08em; text-transform: uppercase;
    margin: 38px 0 14px; padding-bottom: 6px; border-bottom: 1px solid #1e1a33;
  }}
  .explainer-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 14px;
  }}
  .ch-card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 16px;
  }}
  .ch-card h4 {{ margin: 0 0 6px; color: var(--cyan); font: 700 14px ui-monospace, monospace; }}
  .ch-card p {{ margin: 0; font-size: 13.5px; color: #cbc4dc; }}
  .hero-strip {{
    border: 1px solid var(--border); border-radius: 10px; overflow: hidden;
    background: #06060c; box-shadow: 0 18px 50px rgba(0,0,0,0.6);
  }}
  .hero-strip img {{ display: block; width: 100%; height: auto; }}
  .charts-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(460px, 1fr)); gap: 16px;
  }}
  .chart-svg {{
    width: 100%; height: auto; background: var(--panel);
    border: 1px solid var(--border); border-radius: 10px; padding: 8px;
  }}
  .filter-bar {{
    display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 18px 0 14px;
  }}
  .flt {{
    cursor: pointer; border: 1px solid var(--border); background: var(--panel);
    color: var(--ink); padding: 6px 12px; border-radius: 999px;
    font: 12px ui-monospace, monospace; transition: all 0.15s ease;
  }}
  .flt:hover {{ border-color: var(--cyan); color: var(--cyan); }}
  .flt.active {{ background: rgba(92,224,240,0.16); border-color: var(--cyan); color: var(--cyan); font-weight: 700; }}
  .table-wrap {{
    overflow-x: auto; border: 1px solid var(--border); border-radius: 10px; background: var(--panel);
  }}
  table {{ width: 100%; border-collapse: collapse; font: 12px ui-monospace, monospace; }}
  th, td {{ padding: 9px 10px; border-bottom: 1px solid #1c1930; text-align: left; white-space: nowrap; }}
  th {{ color: var(--gold); background: #100e20; }}
  td.num {{ text-align: right; }}
  .fam-pill {{
    display: inline-block; font: 700 10px ui-monospace, monospace; text-transform: uppercase;
    padding: 2px 7px; border-radius: 4px; background: rgba(92,224,240,0.14);
    color: var(--cyan); border: 1px solid rgba(92,224,240,0.35); margin-right: 6px;
  }}
  .rust-pill {{
    display: inline-block; font: 10.5px ui-monospace, monospace;
    padding: 2px 7px; border-radius: 4px; background: #18152c; color: var(--muted);
    border: 1px solid var(--border);
  }}
  .badge {{
    display: inline-block; font: 700 10px ui-monospace, monospace; text-transform: uppercase;
    padding: 3px 8px; border-radius: 4px;
  }}
  .badge-clean {{ background: rgba(124,230,196,0.16); color: var(--mint); border: 1px solid rgba(124,230,196,0.45); }}
  .badge-vac {{ background: rgba(244,162,76,0.16); color: var(--amber); border: 1px solid rgba(244,162,76,0.45); }}
  .badge-hiss {{ background: rgba(255,77,100,0.18); color: var(--crimson); border: 1px solid rgba(255,77,100,0.48); }}
  .pair-card {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 12px;
    padding: 18px; margin-bottom: 22px; box-shadow: 0 12px 32px rgba(0,0,0,0.4);
  }}
  .card-head {{
    display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap;
    margin-bottom: 12px;
  }}
  .card-head h3 {{ margin: 6px 0 0; font-size: 18px; color: var(--gold); }}
  .score-box {{ text-align: right; }}
  .score-num {{ font: 700 24px ui-monospace, monospace; color: var(--ink); line-height: 1.1; }}
  .score-num span {{ font-size: 12px; color: var(--muted); }}
  .plates-grid {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(420px, 1fr)); gap: 14px;
  }}
  .plate-col {{
    background: #07070f; border: 1px solid #221d38; border-radius: 8px; padding: 10px;
    display: flex; flex-direction: column; gap: 8px;
  }}
  .plate-label {{
    font: 700 11px ui-monospace, monospace; letter-spacing: 0.06em; text-transform: uppercase;
  }}
  .plate-label.real {{ color: var(--cyan); }}
  .plate-label.pms {{ color: var(--gold); }}
  .plate-col img {{ width: 100%; height: auto; border-radius: 6px; display: block; border: 1px solid #1d1930; }}
  audio {{ width: 100%; height: 34px; filter: invert(0.92) hue-rotate(190deg); }}
  .metrics-strip {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 8px;
    margin-top: 12px; padding: 10px 12px; background: var(--panel2); border-radius: 8px;
    border: 1px solid #221d38; font: 11.5px ui-monospace, monospace;
  }}
  .metrics-strip span {{ display: block; color: var(--muted); font-size: 10px; text-transform: uppercase; }}
  .metrics-strip b {{ color: var(--ink); }}
  .rx-box {{
    margin-top: 12px; padding: 11px 14px; border-left: 3px solid var(--gold);
    background: rgba(244,204,108,0.06); border-radius: 0 8px 8px 0; font-size: 13.5px; color: #e2dcf2;
  }}
  .kit-box {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 18px;
    font-size: 14px;
  }}
  pre {{
    background: #07070f; border: 1px solid #241f3a; border-radius: 8px; padding: 12px 14px;
    overflow-x: auto; font: 12px ui-monospace, monospace; color: var(--mint);
  }}
  footer {{
    margin-top: 40px; padding-top: 16px; border-top: 1px solid var(--border);
    color: var(--muted); font: 11.5px ui-monospace, monospace;
    display: flex; justify-content: space-between; flex-wrap: wrap; gap: 10px;
  }}
  .hidden {{ display: none !important; }}
</style>
</head>
<body>

<header class="hero">
  <div class="eyebrow">PMS × SOMA-AUDIO-JEPA × URSULA ECHOGRAM · OPEN ACOUSTIC RESEARCH ATLAS</div>
  <h1>Listening to the Emptiness: Negative-Space X-Rays Across Every Acoustic Instrument Family</h1>
  <p class="subtitle">
    Standard spectral metrics (Mel-L1, STFT, HNR) are dominated by the loud harmonic skeleton (<code>k·f0</code>).
    Two instruments can score nearly identically on harmonics while one sounds alive and the other sounds hollow,
    scratchy, or synthetic. <b>ECHOGRAM</b> erases the textbook harmonics and reveals the four negative-space
    channels where real acoustic physics lives — turning invisible uncanny-valley gaps into surgical pure-Rust DSP fixes.
  </p>
  <div class="kpi-row">
    <div class="kpi"><div class="k-val">{summary['n_pairs']}</div><div class="k-lbl">Real vs PMS Pairs</div></div>
    <div class="kpi"><div class="k-val">{summary['n_plates']}</div><div class="k-lbl">4-Channel PNG Plates</div></div>
    <div class="kpi"><div class="k-val">{summary['mean_void_score']:.1f}</div><div class="k-lbl">Mean Void Score / 100</div></div>
    <div class="kpi"><div class="k-val">{summary['n_clean']} / {summary['n_pairs']}</div><div class="k-lbl">Currently CLEAN</div></div>
    <div class="kpi"><div class="k-val">{summary['compute_s']:.1f}s</div><div class="k-lbl">Full Auto-Run Time</div></div>
  </div>
</header>

<h2>1. Why Negative-Space Acoustics? (The 4 ECHOGRAM Channels)</h2>
<div class="explainer-grid">
  <div class="ch-card">
    <h4>1. E_ih(t, f) — Inter-Harmonic Void</h4>
    <p>Masks out every harmonic tooth (<code>k·f0 ± 0.18·f0</code>) and measures the dark valleys between partials.
    Separates silky real breath/rosin/mouthpiece air (<code>-4</code> to <code>-9 dB/oct</code>) from both
    <b>VACUUM_VOID</b> tombs (flatness &lt; 0.015) and <b>WHITE_HISS_OVERSHOOT</b> static fizz (tilt &gt; +1 dB/oct, flatness &gt; 0.30).</p>
  </div>
  <div class="ch-card">
    <h4>2. E_cp(τ, f) — Closed-Phase Acoustic X-Ray</h4>
    <p>Stacks pitch-synchronous cycles aligned to the glottal/lip/stick-slip closure impulse (GCI). Exposes
    unmasked bore/body ringing decay, the 4.3–5.2 kHz piriform/cavity shadow, waveform transient sharpness
    (<code>dx_kurtosis</code>), and living cycle-to-cycle micro-variation vs frozen digital loops.</p>
  </div>
  <div class="ch-card">
    <h4>3. E_gap(t) — Silence, Click &amp; Room-Tail Void</h4>
    <p>Tracks 2.67 ms RMS energy and sample-level 0.25 ms flank-cliff ratios to quarantine hard-cut splice pops
    (zero false positives on real consonants), detect dead-black <code>-∞ dB</code> dropouts, and verify whether
    inter-note studio room tails &amp; catch-breaths stay alive.</p>
  </div>
  <div class="ch-card">
    <h4>4. E_res(t, f) — Ein-Sof Predictive Residual</h4>
    <p>Predicts the full 48-band spectrum strictly from the harmonic skeleton (<code>H1..H16, f0, RMS</code>) via
    5-fold CV ridge regression and plots <code>Z_full − P(X_harm)</code>. Exposes living acoustic micro-surprise
    (gold) vs missing body/air energy (cyan) that no harmonic-only loss can see.</p>
  </div>
</div>

<h2>2. Multi-Family Rosetta Stone Strip (Real vs PMS Across 5 Flagship Instruments)</h2>
<div class="hero-strip">
  <a href="{html.escape(summary['hero_png'])}" target="_blank">
    <img src="{html.escape(summary['hero_png'])}" alt="All-Families ECHOGRAM Rosetta Stone Comparison">
  </a>
</div>

<h2>3. Quantitative Atlas: Leaderboard, Phase Diagram &amp; High-Frequency Air Budget</h2>
<div class="charts-grid">
  {svg_lb}
  {svg_phase}
</div>
<div style="margin-top:16px;">
  {svg_hf}
</div>

<h2>4. Master Comparison Table &amp; Interactive Family Filter</h2>
<div class="filter-bar">
  {''.join(fam_buttons)}
  <span style="margin-left:auto;font:11.5px ui-monospace,monospace;color:var(--muted);">
    Click any row to jump directly to its side-by-side ECHOGRAM plates + A/B audio players
  </span>
</div>
<div class="table-wrap">
  <table>
    <thead>
      <tr>
        <th>Family</th><th>Instrument Pair</th><th>Void Score</th><th>Verdict</th>
        <th>E_ih Tilt (R&rarr;P)</th><th>Flatness (R&rarr;P)</th><th>6-12 kHz Air (R&rarr;P)</th>
        <th>dx Kurtosis</th><th>E_res MAE</th><th>Rust DSP File</th>
      </tr>
    </thead>
    <tbody>
      {''.join(table_rows)}
    </tbody>
  </table>
</div>

<h2>5. Side-by-Side ECHOGRAM Plates, A/B Audio &amp; Rust Physics Prescriptions</h2>
<div id="cards-container">
  {''.join(cards)}
</div>

<h2>6. Automated Research &amp; Content-Creator Toolkit</h2>
<div class="kit-box">
  <p>This entire research article — all {summary['n_plates']} PNG plates, inline SVG charts, quarantine checks,
  and machine-readable JSON (<a href="echogram_all_families_data.json"><code>echogram_all_families_data.json</code></a>) —
  is regenerated automatically from live Rust renders in ~{summary['compute_s']:.0f} seconds with zero external web dependencies:</p>
  <pre># Regenerate full all-family ECHOGRAM research article + plates + JSON
uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli echogram-report

# Quarantine-check any new reference WAV directory before calibration
uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli quarantine ref/trumpet/ --strict-exit

# Score a single candidate render against its real reference
uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli echogram cand.wav --ref real.wav --json</pre>
  <p style="margin-bottom:0;color:var(--muted);font-size:13px;">
    For educator/content agents: parse <code>echogram_all_families_data.json</code> for exact verified metrics,
    verdicts, and Rust file prescriptions, and embed any PNG from <code>assets/</code> directly in explainers,
    videos, or regression reports.
  </p>
</div>

<footer>
  <div>Generated {html.escape(summary['generated_at'])} · Schema <code>{html.escape(summary['schema'])}</code></div>
  <div>ZERO CDN · ZERO COPIED WAVS · PURE-STDLIB PNG · REF-B-ONLY VOX REFS</div>
</footer>

<script>
document.querySelectorAll('.flt').forEach(btn => {{
  btn.addEventListener('click', () => {{
    document.querySelectorAll('.flt').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
    const fam = btn.dataset.fam;
    document.querySelectorAll('tbody tr, .pair-card').forEach(el => {{
      const show = fam === 'ALL' || el.dataset.fam === fam;
      el.classList.toggle('hidden', !show);
    }});
  }});
}});
</script>
</body>
</html>
"""
    html_path.write_text(doc, encoding="utf-8")
