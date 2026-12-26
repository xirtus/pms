#!/usr/bin/env python3
"""Build the 15-pair Ground-Truth Human-Ear Pairwise Ranking Oracle Suite
for Soma-Audio-JEPA (PMS + VOX).

Generates loudness-matched (±0.01 dB active RMS) 48 kHz mono float32 WAVs under
`docs/amok/soma-audio-jepa-pms-vox/oracle_suite/wavs/` and writes
`oracle_manifest.json` using the frozen `OraclePair` schema from
`tools/jepa_opt/schema.py`.

All 5 real uncanny-valley failure modes are covered (3 pairs each = 15 pairs):
  1. phase_collapse      (Flugelhorn 0:03 H3-H5 phase scrambling -> hollow flute)
  2. knob_twist_sweep    (Flugelhorn 0:36 rapid 10 Hz resonant bandpass sweep)
  3. guitar_amp_eq       (Solo Cello 754fa12 ±10 dB 185 Hz scoop / 1.45+3 kHz boost)
  4. timid_dip           (Flugelhorn 0:17 / Violin mid-note V-dip / slur drop)
  5. vox_formant_defect  (VOX formant-snap / glottal phase / breathy buzz on real
                          vocal_synth refs + real pms_bench vocal render)
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from scipy import signal
from scipy.io import wavfile

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from tools.jepa_opt.schema import OraclePair  # noqa: E402
from tools.ref_names import real  # noqa: E402

SUITE_DIR = Path(__file__).resolve().parent
WAV_DIR = SUITE_DIR / "wavs"
MANIFEST_PATH = SUITE_DIR / "oracle_manifest.json"
SR = 48_000
TARGET_ACTIVE_RMS = 0.125  # ~ -18 dBFS active RMS, ample headroom against clipping


def read_mono_48k(path: Path) -> np.ndarray:
    sr, data = wavfile.read(str(path))
    if data.dtype.kind in ("i", "u"):
        max_val = float(np.iinfo(data.dtype).max)
        x = data.astype(np.float64) / max_val
    else:
        x = data.astype(np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    if sr != SR:
        g = np.gcd(sr, SR)
        x = signal.resample_poly(x, SR // g, sr // g)
    return x


def write_wav_f32(path: Path, x: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    x = np.asarray(x, dtype=np.float64)
    if not np.all(np.isfinite(x)):
        raise ValueError(f"Non-finite samples in {path}")
    peak = float(np.max(np.abs(x)))
    if peak > 0.99:
        x = x * (0.98 / peak)
    wavfile.write(str(path), SR, x.astype(np.float32))


def active_rms(x: np.ndarray, sr: int = SR) -> float:
    """Compute active RMS over 20 ms frames within 26 dB of peak frame RMS."""
    win = int(0.020 * sr)
    hop = int(0.010 * sr)
    n = max(1, (len(x) - win) // hop + 1)
    if len(x) < win:
        return float(np.sqrt(np.mean(x ** 2) + 1e-18))
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    frames = x[idx]
    frms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-18)
    thresh = 0.05 * float(np.max(frms))
    mask = frms >= thresh
    if not np.any(mask):
        return float(np.sqrt(np.mean(x ** 2) + 1e-18))
    return float(np.sqrt(np.mean(frms[mask] ** 2)))


def match_active_rms(x: np.ndarray, target_rms: float) -> np.ndarray:
    cur = active_rms(x)
    if cur < 1e-12:
        return x.copy()
    return x * (target_rms / cur)


def slice_active(x: np.ndarray, start_s: float, dur_s: float) -> np.ndarray:
    i0 = int(round(start_s * SR))
    n = int(round(dur_s * SR))
    seg = x[i0 : i0 + n].copy()
    if len(seg) < n:
        seg = np.pad(seg, (0, n - len(seg)))
    # Gentle 15 ms edge fade to avoid clicks
    fade = int(0.015 * SR)
    ramp = 0.5 * (1.0 - np.cos(np.linspace(0.0, np.pi, fade)))
    seg[:fade] *= ramp
    seg[-fade:] *= ramp[::-1]
    return match_active_rms(seg, TARGET_ACTIVE_RMS)


def biquad_peaking(fc: float, gain_db: float, q: float, sr: int = SR) -> Tuple[np.ndarray, np.ndarray]:
    a = 10.0 ** (gain_db / 40.0)
    w0 = 2.0 * np.pi * fc / sr
    alpha = np.sin(w0) / (2.0 * q)
    c = np.cos(w0)
    b = np.array([1.0 + alpha * a, -2.0 * c, 1.0 - alpha * a], dtype=np.float64)
    a_coef = np.array([1.0 + alpha / a, -2.0 * c, 1.0 - alpha / a], dtype=np.float64)
    return b / a_coef[0], a_coef / a_coef[0]


def apply_benign_mic_tilt(x: np.ndarray, tilt_db: float = 1.6) -> np.ndarray:
    """Natural, phase-coherent broad microphone tilt (human-natural reference variant).

    Uses linear-phase FFT smooth spectral tilt so harmonic phase alignment and
    lip-closure / glottal waveform skewness are 100% preserved.
    """
    n = len(x)
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    # Smooth log-frequency shelf centered at 1 kHz
    logf = np.log2(np.maximum(freqs, 40.0) / 1000.0)
    gain_db = tilt_db * np.tanh(logf / 2.2)
    gain = 10.0 ** (gain_db / 20.0)
    y = np.fft.irfft(spec * gain, n=n)
    return match_active_rms(y, TARGET_ACTIVE_RMS)


def raised_cosine_mask(n: int, centers_s: List[float], half_width_s: float) -> np.ndarray:
    t = np.arange(n, dtype=np.float64) / SR
    mask = np.zeros(n, dtype=np.float64)
    for c in centers_s:
        dist = np.abs(t - c) / half_width_s
        w = np.where(dist < 1.0, 0.5 * (1.0 + np.cos(np.pi * dist)), 0.0)
        mask = np.maximum(mask, w)
    return mask


# ---------------------------------------------------------------------------
# 5 Uncanny-Valley Failure Mode Perturbations
# ---------------------------------------------------------------------------

def _allpass_2nd_order(fc: float, r: float = 0.91, sr: int = SR) -> Tuple[np.ndarray, np.ndarray]:
    """True unity-magnitude 2nd-order all-pass filter (|H(e^jw)| == 1 everywhere)."""
    w0 = 2.0 * np.pi * fc / sr
    c = np.cos(w0)
    a = np.array([1.0, -2.0 * r * c, r * r], dtype=np.float64)
    b = np.array([r * r, -2.0 * r * c, 1.0], dtype=np.float64)
    return b, a


def perturb_phase_collapse(
    x: np.ndarray, defect_times_s: List[float], seed: int
) -> np.ndarray:
    """Mode 1: Flugelhorn 0:03 H3-H5 phase-scrambled flute collapse.

    Applies a cascade of true unity-magnitude 2nd-order all-pass filters across
    650-3400 Hz (H3-H5 region), shifting harmonic phases by ~90-180 deg while
    preserving the exact magnitude spectrum (so Mel-L1 is nearly blind!).
    Stronger all-pass dispersion is localized at `defect_times_s`.
    """
    rng = np.random.default_rng(seed)
    # Base all-pass cascade (6 stages) across H3-H5
    y_base = x.copy()
    for fc in (720.0, 1080.0, 1480.0, 1980.0, 2600.0, 3300.0):
        b, a = _allpass_2nd_order(fc * float(rng.uniform(0.96, 1.04)), r=0.91)
        y_base = signal.lfilter(b, a, y_base)

    # Extra deep dispersion (12 more stages) localized at defect_times_s
    y_deep = y_base.copy()
    for fc in np.geomspace(650.0, 3500.0, 12):
        b, a = _allpass_2nd_order(float(fc), r=0.93)
        y_deep = signal.lfilter(b, a, y_deep)

    mask = raised_cosine_mask(len(x), defect_times_s, half_width_s=0.30)
    # Crossfade in phase-dispersed domain (keeps magnitude nearly identical)
    y = (1.0 - mask) * y_base + mask * y_deep
    return match_active_rms(y, TARGET_ACTIVE_RMS)


def perturb_knob_twist_sweep(
    x: np.ndarray, defect_times_s: List[float], seed: int
) -> np.ndarray:
    """Mode 2: Flugelhorn 0:36 rapid 10 Hz resonant bandpass / formant knob-twist sweep.

    Localized to `defect_times_s` (±0.28 s) so clip-averaged Mel-L1 stays small,
    while human ears immediately hear the unnatural 10 Hz synth filter wobble.
    """
    n = len(x)
    t = np.arange(n, dtype=np.float64) / SR
    mask = raised_cosine_mask(n, defect_times_s, half_width_s=0.28)

    # Bank of 12 resonant bandpass-peaked versions from 750 Hz to 2800 Hz,
    # crossfaded smoothly at 10 Hz modulation rate!
    n_taps = 12
    tap_freqs = np.geomspace(750.0, 2800.0, n_taps)
    y_swept = np.zeros(n, dtype=np.float64)
    lfo = 0.5 * (1.0 + np.sin(2.0 * np.pi * 10.0 * t + (seed % 7) * 0.4))  # 0..1 at 10 Hz
    pos = lfo * (n_taps - 1)

    for k, fc in enumerate(tap_freqs):
        w = np.maximum(0.0, 1.0 - np.abs(pos - k))
        if np.max(w * mask) < 1e-4:
            continue
        b, a = biquad_peaking(fc, gain_db=11.0, q=5.5)
        yk = signal.lfilter(b, a, x)
        y_swept += (w * mask) * yk

    y = (1.0 - mask) * x + y_swept
    return match_active_rms(y, TARGET_ACTIVE_RMS)


def perturb_guitar_amp_eq(
    x: np.ndarray, defect_times_s: List[float], seed: int
) -> np.ndarray:
    """Mode 3: Solo Cello 754fa12 extreme ±10 dB guitar-amp EQ cheat.

    Scoops 185 Hz by -10 dB, boosts 1.45 kHz by +10 dB and 3.0 kHz by +9.5 dB,
    plus localized resonant honk + subtle asymmetric saturation at defect timestamps.
    """
    y = x.copy()
    for fc, gdb, q in [(185.0, -10.0, 2.0), (1450.0, +10.0, 2.4), (3000.0, +9.5, 2.6)]:
        b, a = biquad_peaking(fc, gain_db=gdb, q=q)
        y = signal.lfilter(b, a, y)
    # Localized extra resonant surge + slight nonlinear amp grit at defect_times_s
    mask = raised_cosine_mask(len(x), defect_times_s, half_width_s=0.30)
    b_honk, a_honk = biquad_peaking(1650.0, gain_db=6.0, q=4.0)
    y_honk = np.tanh(2.2 * signal.lfilter(b_honk, a_honk, y)) / 2.2
    y = (1.0 - 0.65 * mask) * y + (0.65 * mask) * y_honk
    return match_active_rms(y, TARGET_ACTIVE_RMS)


def perturb_timid_dip(
    x: np.ndarray, defect_times_s: List[float], seed: int
) -> np.ndarray:
    """Mode 4: Flugelhorn 0:17 / Violin mid-note timid V-dip / slur drop.

    Carves sharp -13 dB V-shaped mid-note amplitude drops (width 0.22 s) with
    simultaneous low-pass dulling at `defect_times_s`.
    """
    n = len(x)
    t = np.arange(n, dtype=np.float64) / SR
    dip_depth = np.zeros(n, dtype=np.float64)
    for tc in defect_times_s:
        dist = np.abs(t - tc) / 0.14  # sharp V-dip (~280 ms total width)
        v = np.maximum(0.0, 1.0 - dist) ** 1.35
        dip_depth = np.maximum(dip_depth, v)

    # -13 dB gain drop at V-tip
    gain = 10.0 ** (-13.0 * dip_depth / 20.0)
    b_lp, a_lp = signal.butter(2, 1300.0 / (0.5 * SR), btype="low")
    x_dull = signal.lfilter(b_lp, a_lp, x)
    y = gain * ((1.0 - dip_depth) * x + dip_depth * x_dull)
    return match_active_rms(y, TARGET_ACTIVE_RMS)


def perturb_vox_formant_defect(
    x: np.ndarray, defect_times_s: List[float], mode: str, seed: int
) -> np.ndarray:
    """Mode 5: VOX formant-snap / glottal-phase / breathy-buzz defects."""
    rng = np.random.default_rng(seed)
    n = len(x)
    t = np.arange(n, dtype=np.float64) / SR
    mask = raised_cosine_mask(n, defect_times_s, half_width_s=0.22)

    if mode == "formant_snap_buzz":
        # Abrupt formant jump (1050 Hz -> 2550 Hz) + AM breathy buzz in 3.5-7.5 kHz
        b1, a1 = biquad_peaking(2550.0, gain_db=13.0, q=6.5)
        b2, a2 = biquad_peaking(950.0, gain_db=-9.0, q=3.5)
        y_snap = signal.lfilter(b2, a2, signal.lfilter(b1, a1, x))
        # Breathy synthetic buzz (bandpassed noise AM-modulated at 180 Hz)
        noise = rng.standard_normal(n)
        bn, an = signal.butter(3, [3500.0 / (0.5 * SR), 7500.0 / (0.5 * SR)], btype="band")
        buzz = signal.lfilter(bn, an, noise)
        buzz *= 0.5 * (1.0 + np.sin(2.0 * np.pi * 180.0 * t))
        buzz = buzz * (0.22 * active_rms(x) / (active_rms(buzz) + 1e-12))
        y = (1.0 - mask) * x + mask * (y_snap + buzz)
        return match_active_rms(y, TARGET_ACTIVE_RMS)

    if mode == "glottal_phase_buzz":
        # Scramble glottal harmonic phases (destroys glottal-closure skewness) + subtle buzz
        y = perturb_phase_collapse(x, defect_times_s, seed=seed)
        noise = rng.standard_normal(n)
        bn, an = signal.butter(3, [3800.0 / (0.5 * SR), 7800.0 / (0.5 * SR)], btype="band")
        buzz = signal.lfilter(bn, an, noise)
        buzz *= 0.5 * (1.0 + np.sin(2.0 * np.pi * 165.0 * t))
        buzz = buzz * (0.025 * active_rms(x) / (active_rms(buzz) + 1e-12))
        y = y + mask * buzz
        return match_active_rms(y, TARGET_ACTIVE_RMS)

    if mode == "formant_snap_dip":
        # Abrupt formant snap + mid-note timid V-dip on real pms_bench vocal render
        y = perturb_timid_dip(x, defect_times_s, seed=seed)
        b1, a1 = biquad_peaking(2400.0, gain_db=12.0, q=6.0)
        y_snap = signal.lfilter(b1, a1, y)
        y = (1.0 - mask) * y + mask * y_snap
        return match_active_rms(y, TARGET_ACTIVE_RMS)

    raise ValueError(f"Unknown vox mode: {mode}")


# ---------------------------------------------------------------------------
# Real pms_bench renderer helper
# ---------------------------------------------------------------------------

def render_pms_bench_clips(out_dir: Path) -> Dict[str, Path]:
    """Render real PMS instrument & vocal clips via `target/release/pms_bench`."""
    out_dir.mkdir(parents=True, exist_ok=True)
    cello_raw = out_dir / "_raw_pms_solo_cello.wav"
    opera_raw = out_dir / "_raw_pms_opera_diva.wav"

    script = f"""
clip solo_cello 3.6 {cello_raw} 2026
0.05 cc 11 98
0.05 on 48 92
0.85 off 48
0.85 on 55 96
1.70 off 55
1.70 on 60 100
2.60 off 60
2.60 on 55 92
3.45 off 55

clip opera_diva 3.2 {opera_raw} 2026
0.05 cc 11 104
0.05 on 67 96
1.10 off 67
1.10 on 69 100
2.10 off 69
2.10 on 67 92
3.05 off 67
"""
    pms_bin = ROOT / "target" / "release" / "pms_bench"
    res = subprocess.run(
        [str(pms_bin), "-"],
        input=script.encode("utf-8"),
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    _ = res
    return {"solo_cello": cello_raw, "opera_diva": opera_raw}


def main() -> None:
    WAV_DIR.mkdir(parents=True, exist_ok=True)
    pms_clips = render_pms_bench_clips(WAV_DIR)

    # Specification of 15 ground-truth pairs (3 per uncanny-valley failure mode)
    # Format: (pair_id, engine, instrument, source_rel_or_pms_key, start_s, dur_s,
    #          defect_category, defect_times_s, tilt_db, mode_extra, notes)
    specs = [
        # --- 1. Phase-scrambled flute collapse (3 pairs) ---
        (
            "pms_flugelhorn_phase_collapse_01",
            "pms",
            "bb_flugelhorn",
            "ref/flugelhorn/feels_so_good_95s.wav",
            1.50,
            4.00,
            "phase_collapse",
            [1.40, 2.85],
            1.5,
            None,
            "Flugelhorn 0:03 H3-H5 phase-scrambled flute collapse probe (exact STFT mag, scrambled harmonic phase vs natural benign mic tilt).",
        ),
        (
            "pms_trumpet_phase_collapse_02",
            "pms",
            "bb_trumpet",
            "ref/cc0_solos/continuous/trumpet/usaf_taps_solo.wav",
            2.00,
            4.00,
            "phase_collapse",
            [1.25, 2.90],
            -1.4,
            None,
            "Trumpet lip-closure pulse skewness collapse via H3-H5 phase scrambling vs phase-coherent acoustic reference variant.",
        ),
        (
            "pms_sax_phase_collapse_03",
            "pms",
            "tenor_sax",
            "ref/cc0_solos/continuous/sax/sax_solo_dry.wav",
            1.00,
            4.00,
            "phase_collapse",
            [1.10, 2.75],
            1.6,
            None,
            "Tenor Sax reed pulse phase dispersion probe (preserves log-mel magnitude while collapsing waveform asymmetry).",
        ),
        # --- 2. Filter/formant knob-twist sweep (3 pairs) ---
        (
            "pms_flugelhorn_knob_twist_04",
            "pms",
            "bb_flugelhorn",
            "ref/flugelhorn/feels_so_good_95s.wav",
            34.00,
            4.00,
            "knob_twist_sweep",
            [1.20, 2.70],
            -1.6,
            None,
            "Flugelhorn 0:36 rapid 10 Hz resonant bandpass knob-twist sweep at 1.20s & 2.70s vs steady natural acoustic tilt.",
        ),
        (
            "pms_violin_knob_twist_05",
            "pms",
            "solo_violin",
            "ref/cc0_solos/continuous/violin/bach_partita2_allemande_u87.wav",
            2.00,
            4.00,
            "knob_twist_sweep",
            [1.30, 2.80],
            1.7,
            None,
            "Solo Violin localized 10 Hz resonant filter wobble at 1.30s & 2.80s vs natural U87 mic warmth tilt.",
        ),
        (
            "pms_flute_knob_twist_06",
            "pms",
            "flute",
            "ref/cc0_solos/continuous/flute/taffanel_gaubert_ex05.wav",
            1.50,
            4.00,
            "knob_twist_sweep",
            [1.15, 2.65],
            -1.5,
            None,
            "Concert Flute rapid 10 Hz resonant formant sweep at 1.15s & 2.65s vs clean steady flute.",
        ),
        # --- 3. Extreme ±10 dB guitar-amp EQ cheat (3 pairs) ---
        (
            "pms_cello_guitar_amp_eq_07",
            "pms",
            "solo_cello",
            "ref/cc0_solos/continuous/cello/bach_suite1_bwv1007_prelude.wav",
            1.00,
            4.00,
            "guitar_amp_eq",
            [1.40, 2.90],
            1.4,
            None,
            "Solo Cello 754fa12 extreme ±10 dB guitar-amp EQ cheat (-10 dB @ 185 Hz, +10 dB @ 1.45 kHz, +9.5 dB @ 3 kHz) vs natural cello.",
        ),
        (
            "pms_violin_guitar_amp_eq_08",
            "pms",
            "solo_violin",
            "ref/cc0_solos/varied/violin/qmul_bach_sonata1_adagio_cantabile_cc0.wav",
            1.50,
            4.00,
            "guitar_amp_eq",
            [1.20, 2.75],
            -1.3,
            None,
            "Solo Violin extreme ±10 dB guitar-amp EQ cheat with nasal 1.65 kHz resonant honk vs natural violin.",
        ),
        (
            "pms_bench_cello_guitar_amp_eq_09",
            "pms",
            "solo_cello",
            "PMS:solo_cello",
            0.05,
            3.50,
            "guitar_amp_eq",
            [1.15, 2.40],
            1.2,
            None,
            "Real pms_bench solo_cello render: clean render (benign tilt) vs controlled synthetic-defect ±10 dB guitar-amp EQ cheat.",
        ),
        # --- 4. Mid-note timid dip / slur drop (3 pairs) ---
        (
            "pms_flugelhorn_timid_dip_10",
            "pms",
            "bb_flugelhorn",
            "ref/flugelhorn/feels_so_good_95s.wav",
            15.50,
            4.00,
            "timid_dip",
            [1.35, 2.75],
            1.6,
            None,
            "Flugelhorn 0:17 mid-note timid -13 dB V-dip / slur drop at 1.35s & 2.75s vs smooth natural sustain.",
        ),
        (
            "pms_violin_timid_dip_11",
            "pms",
            "solo_violin",
            "ref/violin/phrase-legato.wav",
            0.30,
            4.00,
            "timid_dip",
            [1.10, 2.60],
            -1.5,
            None,
            "Solo Violin legato timid mid-note bow V-dip at 1.10s & 2.60s vs continuous legato phrase.",
        ),
        (
            "pms_trumpet_timid_dip_12",
            "pms",
            "bb_trumpet",
            "ref/cc0_solos/varied/trumpet/emirdemirel_trumpet_solo_cc0.wav",
            1.50,
            4.00,
            "timid_dip",
            [1.25, 2.85],
            1.5,
            None,
            "Trumpet mid-note breath hesitation V-dip at 1.25s & 2.85s vs steady natural sustain.",
        ),
        # --- 5. VOX formant-snap / breathy buzz defects (3 pairs) ---
        (
            "vox_soprano_pop_formant_snap_13",
            "vox",
            "soprano_pop",
            "ref/vocal_synth/wavs/voice_refb_v01_soprano_pop_G4.wav",
            0.00,
            2.00,
            "vox_formant_defect",
            [0.65, 1.35],
            1.5,
            "formant_snap_buzz",
            "VOX Soprano Pop controlled synthetic-defect probe: abrupt formant-snap (+13 dB @ 2.55 kHz) + 180 Hz AM breathy buzz vs clean vocal.",
        ),
        (
            "vox_alto_soul_glottal_phase_14",
            "vox",
            "alto_soul",
            "ref/vocal_synth/wavs/voice_refb_v05_alto_soul_E4.wav",
            0.00,
            2.00,
            "vox_formant_defect",
            [0.60, 1.35],
            -1.4,
            "glottal_phase_buzz",
            "VOX Alto Soul controlled synthetic-defect probe: glottal-pulse phase scrambling + high-band breathy buzz vs clean vocal.",
        ),
        (
            "vox_pms_opera_diva_formant_dip_15",
            "vox",
            "opera_diva",
            "PMS:opera_diva",
            0.05,
            3.10,
            "vox_formant_defect",
            [0.85, 2.15],
            1.5,
            "formant_snap_dip",
            "Real pms_bench opera_diva vocal render: clean vocal (benign tilt) vs controlled synthetic-defect formant-snap + timid mid-note dip.",
        ),
    ]

    pairs: List[OraclePair] = []
    max_rms_err_db = 0.0

    for idx, (
        pair_id,
        engine,
        inst,
        src,
        start_s,
        dur_s,
        cat,
        defect_ts,
        tilt_db,
        extra,
        notes,
    ) in enumerate(specs, start=1):
        if src.startswith("PMS:"):
            src_path = pms_clips[src.split(":", 1)[1]]
        else:
            src_path = Path(real(ROOT / src))

        raw = read_mono_48k(src_path)
        ref = slice_active(raw, start_s, dur_s)
        better = apply_benign_mic_tilt(ref, tilt_db=tilt_db)

        if cat == "phase_collapse":
            worse = perturb_phase_collapse(ref, defect_ts, seed=100 + idx)
            b_lbl, w_lbl = "natural_phase_coherent", "phase_scrambled_flute_collapse"
        elif cat == "knob_twist_sweep":
            worse = perturb_knob_twist_sweep(ref, defect_ts, seed=200 + idx)
            b_lbl, w_lbl = "natural_steady_timbre", "resonant_10hz_knob_twist_sweep"
        elif cat == "guitar_amp_eq":
            worse = perturb_guitar_amp_eq(ref, defect_ts, seed=300 + idx)
            b_lbl, w_lbl = "natural_balanced_body", "extreme_10db_guitar_amp_eq_cheat"
        elif cat == "timid_dip":
            worse = perturb_timid_dip(ref, defect_ts, seed=400 + idx)
            b_lbl, w_lbl = "natural_continuous_sustain", "mid_note_timid_v_dip"
        elif cat == "vox_formant_defect":
            worse = perturb_vox_formant_defect(ref, defect_ts, mode=extra, seed=500 + idx)
            b_lbl, w_lbl = "clean_vocal_natural", f"vox_defect_{extra}"
        else:
            raise ValueError(cat)

        # Final exact active RMS match verification (±0.01 dB mandate)
        ref_rms = active_rms(ref)
        better = match_active_rms(better, ref_rms)
        worse = match_active_rms(worse, ref_rms)

        err_b = abs(20.0 * np.log10(active_rms(better) / ref_rms))
        err_w = abs(20.0 * np.log10(active_rms(worse) / ref_rms))
        max_rms_err_db = max(max_rms_err_db, err_b, err_w)
        assert err_b <= 0.01 and err_w <= 0.01, (
            f"Loudness mismatch on {pair_id}: better={err_b:.4f} dB, worse={err_w:.4f} dB"
        )

        ref_out = WAV_DIR / f"{pair_id}__ref.wav"
        better_out = WAV_DIR / f"{pair_id}__better.wav"
        worse_out = WAV_DIR / f"{pair_id}__worse.wav"
        write_wav_f32(ref_out, ref)
        write_wav_f32(better_out, better)
        write_wav_f32(worse_out, worse)

        pairs.append(
            OraclePair(
                pair_id=pair_id,
                engine=engine,
                instrument=inst,
                ref_path=str(ref_out.relative_to(ROOT)),
                better_path=str(better_out.relative_to(ROOT)),
                worse_path=str(worse_out.relative_to(ROOT)),
                better_label=b_lbl,
                worse_label=w_lbl,
                known_defect_timestamps_s=defect_ts,
                defect_category=cat,
                notes=notes,
            )
        )

    # Clean up intermediate raw pms_bench renders
    for tmp_p in pms_clips.values():
        if tmp_p.exists():
            tmp_p.unlink()

    manifest = {
        "schema_version": 1,
        "sample_rate": SR,
        "target_active_rms_dbfs": round(20.0 * np.log10(TARGET_ACTIVE_RMS), 2),
        "max_loudness_mismatch_db": round(max_rms_err_db, 6),
        "num_pairs": len(pairs),
        "pairs": [asdict(p) for p in pairs],
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"Built {len(pairs)} oracle pairs -> {MANIFEST_PATH} "
        f"(max active RMS mismatch: {max_rms_err_db:.6f} dB)"
    )


if __name__ == "__main__":
    main()
