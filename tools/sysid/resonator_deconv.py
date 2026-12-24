#!/usr/bin/env python3
"""M1: Multi-Pitch Body Deconvolution for Acoustic SysID (Solo Cello & Bowed Strings).

Extracts pitch-normalized spectral envelopes (removing the 1/f Helmholtz sawtooth
bow-exciter slope) across multi-note reference recordings and WPE-dereverbed
continuous recordings (e.g. Bach Cello Suite No. 1 Prelude), mathematically isolating
the fixed wooden body transfer function H_body(w) vs current PMS synthesis.

Fits 3-4 gentle, physically valid minimum-phase biquad stages (STRICT GAIN CAP:
every stage within [-4.0 dB, +4.0 dB]) and emits exact Rust `Biquad::*` snippets
using `tools.sysid.schema.BiquadStage`.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
from scipy.optimize import least_squares
from scipy.signal import stft

from tools.jepa_opt.dereverb import load_wav_mono, wpe_dereverb
from tools.sysid.schema import BiquadStage

REPO_ROOT = Path(__file__).resolve().parents[2]
CANONICAL_SR = 48000

NOTE_NAME_TO_MIDI: Dict[str, int] = {
    "C2": 36,
    "F2": 41,
    "G2": 43,
    "C3": 48,
    "D3": 50,
    "G3": 55,
    "A3": 57,
    "D4": 62,
    "A4": 69,
}


def midi_to_hz(midi: float) -> float:
    return 440.0 * (2.0 ** ((midi - 69.0) / 12.0))


def biquad_mag_db(stage: BiquadStage, freqs_hz: np.ndarray, fs: float = CANONICAL_SR) -> np.ndarray:
    """Exact RBJ digital biquad magnitude response (dB) matching `src/dsp.rs`."""
    f0 = float(np.clip(stage.freq_hz, 20.0, fs * 0.48))
    q = max(float(stage.q), 0.25)
    w0 = 2.0 * math.pi * f0 / fs
    cos_w0 = math.cos(w0)
    sin_w0 = math.sin(w0)

    if stage.kind == "peaking":
        a = 10.0 ** (stage.gain_db / 40.0)
        alpha = sin_w0 / (2.0 * q)
        a0 = 1.0 + alpha / a
        b0 = (1.0 + alpha * a) / a0
        b1 = (-2.0 * cos_w0) / a0
        b2 = (1.0 - alpha * a) / a0
        a1 = (-2.0 * cos_w0) / a0
        a2 = (1.0 - alpha / a) / a0
    elif stage.kind == "high_shelf":
        a = 10.0 ** (stage.gain_db / 40.0)
        slope = max(float(stage.q), 0.1)
        alpha = sin_w0 * 0.5 * math.sqrt(max(0.01, (a + 1.0 / a) * (1.0 / slope - 1.0) + 2.0))
        two_sqrt_a_alpha = 2.0 * math.sqrt(a) * alpha
        a0 = (a + 1.0) - (a - 1.0) * cos_w0 + two_sqrt_a_alpha
        b0 = (a * ((a + 1.0) + (a - 1.0) * cos_w0 + two_sqrt_a_alpha)) / a0
        b1 = (-2.0 * a * ((a - 1.0) + (a + 1.0) * cos_w0)) / a0
        b2 = (a * ((a + 1.0) + (a - 1.0) * cos_w0 - two_sqrt_a_alpha)) / a0
        a1 = (2.0 * ((a - 1.0) - (a + 1.0) * cos_w0)) / a0
        a2 = ((a + 1.0) - (a - 1.0) * cos_w0 - two_sqrt_a_alpha) / a0
    elif stage.kind == "lowpass":
        alpha = sin_w0 / (2.0 * q)
        a0 = 1.0 + alpha
        b0 = ((1.0 - cos_w0) * 0.5) / a0
        b1 = (1.0 - cos_w0) / a0
        b2 = b0
        a1 = (-2.0 * cos_w0) / a0
        a2 = (1.0 - alpha) / a0
    elif stage.kind == "highpass":
        alpha = sin_w0 / (2.0 * q)
        a0 = 1.0 + alpha
        b0 = ((1.0 + cos_w0) * 0.5) / a0
        b1 = -(1.0 + cos_w0) / a0
        b2 = b0
        a1 = (-2.0 * cos_w0) / a0
        a2 = (1.0 - alpha) / a0
    else:
        raise ValueError(f"Unsupported biquad kind: {stage.kind}")

    w = 2.0 * np.pi * freqs_hz / fs
    z1 = np.exp(-1j * w)
    z2 = z1 * z1
    num = b0 + b1 * z1 + b2 * z2
    den = 1.0 + a1 * z1 + a2 * z2
    mag = np.abs(num / np.maximum(np.abs(den), 1e-12))
    return 20.0 * np.log10(np.maximum(mag, 1e-9))


def cascade_mag_db(stages: Sequence[BiquadStage], freqs_hz: np.ndarray, fs: float = CANONICAL_SR) -> np.ndarray:
    total = np.zeros_like(freqs_hz, dtype=np.float64)
    for st in stages:
        total += biquad_mag_db(st, freqs_hz, fs=fs)
    return total


def _estimate_frame_f0_hz(mag_frame: np.ndarray, bin_hz: float, f_min: float = 60.0, f_max: float = 650.0) -> float:
    """Estimate F0 of a single cello frame via harmonic sum spectrum."""
    k_lo = max(2, int(round(f_min / bin_hz)))
    k_hi = min(int(round(f_max / bin_hz)), (len(mag_frame) - 2) // 5)
    if k_hi <= k_lo:
        return f_min
    ks = np.arange(k_lo, k_hi + 1, dtype=np.int32)
    score = (
        mag_frame[ks]
        + 0.85 * mag_frame[2 * ks]
        + 0.70 * mag_frame[3 * ks]
        + 0.55 * mag_frame[4 * ks]
        + 0.40 * mag_frame[5 * ks]
    )
    k_best = int(ks[int(np.argmax(score))])
    return float(k_best * bin_hz)


def extract_pitch_normalized_envelope(
    x: np.ndarray,
    sr: int = CANONICAL_SR,
    f0_hint_hz: Optional[float] = None,
    freq_grid: Optional[np.ndarray] = None,
    n_fft: int = 4096,
    hop: int = 512,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Extract pitch-normalized body transfer envelope H_body(f) in dB.

    Removes the ideal Helmholtz sawtooth bow-exciter slope (1/k => +20 log10(k) dB)
    at every harmonic k * f0 and aggregates onto `freq_grid` (log-spaced Hz).

    Returns:
        (freq_grid, env_db, counts) where counts[i] is the number of harmonic observations
        accumulated near freq_grid[i].
    """
    if freq_grid is None:
        freq_grid = np.geomspace(65.0, 12000.0, 96)

    x = np.asarray(x, dtype=np.float64)
    if x.ndim == 2:
        x = np.mean(x, axis=1)
    if len(x) < n_fft:
        return freq_grid, np.full_like(freq_grid, np.nan), np.zeros_like(freq_grid)

    freqs, _, Z = stft(x, fs=sr, window="hann", nperseg=n_fft, noverlap=n_fft - hop, boundary=None)
    mag = np.abs(Z)  # (F, T)
    bin_hz = sr / float(n_fft)
    frame_rms = np.sqrt(np.mean(mag * mag, axis=0) + 1e-18)
    peak_rms = float(np.max(frame_rms))
    if peak_rms <= 1e-10:
        return freq_grid, np.full_like(freq_grid, np.nan), np.zeros_like(freq_grid)

    # Steady active frames (exclude onset/release tails below -24 dB of peak)
    active_idx = np.where(frame_rms >= peak_rms * (10.0 ** (-24.0 / 20.0)))[0]
    if len(active_idx) == 0:
        return freq_grid, np.full_like(freq_grid, np.nan), np.zeros_like(freq_grid)
    # Trim first/last 15% of active frames on single-note captures to focus on steady sustain
    if f0_hint_hz is not None and len(active_idx) > 10:
        trim = max(2, len(active_idx) // 7)
        active_idx = active_idx[trim:-trim]

    log_grid = np.log2(freq_grid)
    bw_oct = 0.14  # smooth Gaussian kernel width in octaves for binning harmonics
    num_acc = np.zeros_like(freq_grid, dtype=np.float64)
    den_acc = np.zeros_like(freq_grid, dtype=np.float64)

    n_bins = mag.shape[0]
    f_max_harm = min(12500.0, 0.45 * sr)

    for t in active_idx:
        m = mag[:, t]
        if f0_hint_hz is not None:
            k_lo = max(2, int(round(f0_hint_hz * 0.94 / bin_hz)))
            k_hi = min(n_bins - 2, int(round(f0_hint_hz * 1.06 / bin_hz)))
            k1 = k_lo + int(np.argmax(m[k_lo : k_hi + 1])) if k_hi > k_lo else int(round(f0_hint_hz / bin_hz))
            f0 = float(k1 * bin_hz)
        else:
            f0 = _estimate_frame_f0_hz(m, bin_hz)
        if f0 < 55.0 or f0 > 700.0:
            continue

        max_k = min(48, int(f_max_harm // f0))
        h_freqs = []
        h_vals = []
        for k in range(1, max_k + 1):
            fk = k * f0
            kc = int(round(fk / bin_hz))
            if kc < 1 or kc >= n_bins - 1:
                break
            lo = max(1, kc - 1)
            hi = min(n_bins - 1, kc + 2)
            pk = float(np.max(m[lo:hi]))
            # Remove ideal 1/k Helmholtz sawtooth slope => +20 log10(k)
            val_db = 20.0 * math.log10(max(pk, 1e-10)) + 20.0 * math.log10(float(k))
            h_freqs.append(fk)
            h_vals.append(val_db)

        if len(h_freqs) < 4:
            continue
        hf_arr = np.asarray(h_freqs, dtype=np.float64)
        hv_arr = np.asarray(h_vals, dtype=np.float64)

        # Normalize frame loudness by midband median (150 - 2500 Hz)
        mid = (hf_arr >= 150.0) & (hf_arr <= 2500.0)
        ref_lvl = float(np.median(hv_arr[mid])) if np.any(mid) else float(np.median(hv_arr))
        hv_arr = hv_arr - ref_lvl

        # Soft-bin harmonics onto log-frequency grid
        log_hf = np.log2(hf_arr)
        diff = log_grid[:, None] - log_hf[None, :]
        w = np.exp(-0.5 * (diff / bw_oct) ** 2)
        w[np.abs(diff) > 3.0 * bw_oct] = 0.0
        num_acc += w @ hv_arr
        den_acc += np.sum(w, axis=1)

    valid = den_acc > 1e-6
    env_db = np.full_like(freq_grid, np.nan, dtype=np.float64)
    env_db[valid] = num_acc[valid] / den_acc[valid]
    return freq_grid, env_db, den_acc


def render_manifest_clips(
    pms_bench_bin: Path,
    manifest_path: Path,
    instrument: str,
    clip_names: Sequence[str],
    out_dir: Path,
) -> Dict[str, Path]:
    """Render selected manifest clips through `pms_bench`."""
    manifest = json.loads(manifest_path.read_text())
    inst_clips = manifest[instrument]
    out_dir.mkdir(parents=True, exist_ok=True)
    lines: List[str] = []
    paths: Dict[str, Path] = {}

    for name in clip_names:
        spec = inst_clips[name]
        wav_path = out_dir / f"{name}.wav"
        paths[name] = wav_path
        lines.append(f"clip {instrument} {spec['dur']} {wav_path}")
        for ev in spec["events"]:
            lines.append(" ".join(str(x) for x in ev))

    proc = subprocess.run(
        [str(pms_bench_bin)],
        input="\n".join(lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr)
    return paths


def fit_body_biquads(
    freqs_hz: np.ndarray,
    delta_db: np.ndarray,
    weights: Optional[np.ndarray] = None,
    max_gain_db: float = 4.0,
    fs: float = CANONICAL_SR,
) -> Tuple[List[BiquadStage], np.ndarray, float]:
    """Fit 4 gentle minimum-phase biquad stages (3 peaking + 1 high_shelf) to delta_db.

    Strictly caps every stage gain within [-max_gain_db, +max_gain_db] (default +-4.0 dB).
    """
    valid = np.isfinite(delta_db)
    f = freqs_hz[valid]
    target = delta_db[valid].copy()
    if weights is None:
        w = np.ones_like(f)
    else:
        w = np.asarray(weights[valid], dtype=np.float64)

    # Emphasize perceptually dominant cello body region (80 Hz - 6000 Hz)
    w = w * np.where((f >= 80.0) & (f <= 6000.0), 1.35, 0.70)
    # Zero-mean target in midband so gain offset is absorbed cleanly
    mid = (f >= 120.0) & (f <= 3000.0)
    if np.any(mid):
        target -= float(np.mean(target[mid]))

    # 4 stages:
    #   0: peaking  (A0 / low-body 80..220 Hz)
    #   1: peaking  (B1 / low-mid  240..850 Hz)
    #   2: peaking  (Bridge hill   900..2800 Hz)
    #   3: high_shelf (Air / rosin 2600..7000 Hz)
    # Plus a scalar DC offset nuisance parameter (not emitted, since loudness is matched).
    x0 = np.array([
        115.0, 1.4, 0.0,   # stage 0: peaking
        460.0, 1.3, 0.0,   # stage 1: peaking
        1500.0, 1.2, 0.0,  # stage 2: peaking
        4000.0, 0.72, 0.0, # stage 3: high_shelf
        0.0,               # global offset dB
    ], dtype=np.float64)

    lb = np.array([
        75.0, 0.70, -max_gain_db,
        240.0, 0.70, -max_gain_db,
        850.0, 0.70, -max_gain_db,
        2500.0, 0.55, -max_gain_db,
        -6.0,
    ], dtype=np.float64)

    ub = np.array([
        220.0, 2.40, +max_gain_db,
        850.0, 2.40, +max_gain_db,
        2800.0, 2.40, +max_gain_db,
        7500.0, 0.95, +max_gain_db,
        +6.0,
    ], dtype=np.float64)

    def unpack(x: np.ndarray) -> Tuple[List[BiquadStage], float]:
        stages = [
            BiquadStage("peaking", float(x[0]), float(x[1]), float(x[2])),
            BiquadStage("peaking", float(x[3]), float(x[4]), float(x[5])),
            BiquadStage("peaking", float(x[6]), float(x[7]), float(x[8])),
            BiquadStage("high_shelf", float(x[9]), float(x[10]), float(x[11])),
        ]
        return stages, float(x[12])

    def residuals(x: np.ndarray) -> np.ndarray:
        stages, off = unpack(x)
        pred = cascade_mag_db(stages, f, fs=fs) + off
        # Mild L2 regularization on gains to keep stages gentle and physical
        reg = np.array([x[2], x[5], x[8], x[11]]) * 0.15
        return np.concatenate([(pred - target) * np.sqrt(w), reg])

    res = least_squares(residuals, x0, bounds=(lb, ub), method="trf", max_nfev=2000)
    stages, off = unpack(res.x)
    # Clamp strictly to [-max_gain_db, +max_gain_db]
    for st in stages:
        st.gain_db = float(np.clip(st.gain_db, -max_gain_db, max_gain_db))

    fitted_full = cascade_mag_db(stages, freqs_hz, fs=fs) + off
    rmse_db = float(np.sqrt(np.mean((fitted_full[valid] - target) ** 2)))
    return stages, fitted_full, rmse_db


def run_cello_deconvolution(
    pms_bench_bin: Path,
    ref_dir: Path = REPO_ROOT / "ref/strings_clean/solo_cello",
    bach_wav: Path = REPO_ROOT / "ref/cc0_solos/continuous/cello/bach_suite1_bwv1007_prelude.wav",
    manifest_path: Path = REPO_ROOT / "tools/bench/manifests/strings.json",
    max_gain_db: float = 4.0,
) -> Dict[str, object]:
    """Run full multi-pitch body deconvolution for solo_cello."""
    freq_grid = np.geomspace(65.0, 12000.0, 96)
    note_clips = [f"note-{n}" for n in NOTE_NAME_TO_MIDI.keys()]
    all_clips = note_clips + ["vibrato-pb"]

    with tempfile.TemporaryDirectory(prefix="sysid_cello_deconv_") as tmp_s:
        tmp_dir = Path(tmp_s)
        pms_paths = render_manifest_clips(pms_bench_bin, manifest_path, "solo_cello", all_clips, tmp_dir)

        ref_envs: List[np.ndarray] = []
        pms_envs: List[np.ndarray] = []
        clip_weights: List[float] = []

        for clip in all_clips:
            ref_wav = ref_dir / f"{clip}.wav"
            if not ref_wav.is_file():
                continue
            f0_hint = None
            if clip.startswith("note-"):
                note_lbl = clip.split("-", 1)[1]
                if note_lbl in NOTE_NAME_TO_MIDI:
                    f0_hint = midi_to_hz(NOTE_NAME_TO_MIDI[note_lbl])

            xr, sr = load_wav_mono(ref_wav, sr_target=CANONICAL_SR)
            xp, _ = load_wav_mono(pms_paths[clip], sr_target=CANONICAL_SR)
            _, er, _ = extract_pitch_normalized_envelope(xr, sr=sr, f0_hint_hz=f0_hint, freq_grid=freq_grid)
            _, ep, _ = extract_pitch_normalized_envelope(xp, sr=sr, f0_hint_hz=f0_hint, freq_grid=freq_grid)
            ref_envs.append(er)
            pms_envs.append(ep)
            clip_weights.append(1.5 if clip == "vibrato-pb" else 1.0)

        # Also extract WPE-dereverbed Bach Cello Suite No. 1 Prelude (0-14 s) body envelope
        bach_env = None
        bach_room = None
        if bach_wav.is_file():
            xb_wet, sr_b = load_wav_mono(bach_wav, sr_target=CANONICAL_SR, max_dur_s=14.0)
            xb_dry, room_prof = wpe_dereverb(xb_wet, sr=sr_b)
            _, bach_env, _ = extract_pitch_normalized_envelope(xb_dry, sr=sr_b, f0_hint_hz=None, freq_grid=freq_grid)
            bach_room = room_prof.to_dict()

        ref_stack = np.vstack(ref_envs)
        pms_stack = np.vstack(pms_envs)
        w_arr = np.asarray(clip_weights, dtype=np.float64)[:, None]

        def w_nanmean(stack: np.ndarray, w: np.ndarray) -> np.ndarray:
            mask = np.isfinite(stack)
            num = np.sum(np.where(mask, stack * w, 0.0), axis=0)
            den = np.sum(np.where(mask, w, 0.0), axis=0)
            out = np.full(stack.shape[1], np.nan, dtype=np.float64)
            ok = den > 0
            out[ok] = num[ok] / den[ok]
            return out

        h_ref_clean = w_nanmean(ref_stack, w_arr)
        h_pms = w_nanmean(pms_stack, w_arr)

        # Blend 80% clean multi-pitch studio cello + 20% WPE-dereverbed Bach acoustic cello
        if bach_env is not None:
            both = np.isfinite(h_ref_clean) & np.isfinite(bach_env)
            h_ref = h_ref_clean.copy()
            h_ref[both] = 0.80 * h_ref_clean[both] + 0.20 * bach_env[both]
        else:
            h_ref = h_ref_clean

        delta_db = h_ref - h_pms
        valid = np.isfinite(delta_db)
        mid = valid & (freq_grid >= 120.0) & (freq_grid <= 3000.0)
        if np.any(mid):
            delta_db = delta_db - float(np.mean(delta_db[mid]))

        stages, fitted_db, rmse_db = fit_body_biquads(freq_grid, delta_db, max_gain_db=max_gain_db)

    # Summarize octave-band delta before vs after fit
    bands = [
        ("65-125 Hz (C2/A0)", 65.0, 125.0),
        ("125-250 Hz (B1-/B1+)", 125.0, 250.0),
        ("250-500 Hz (Body mid)", 250.0, 500.0),
        ("500-1000 Hz (Upper body)", 500.0, 1000.0),
        ("1000-2000 Hz (Bridge hill)", 1000.0, 2000.0),
        ("2000-4000 Hz (Presence)", 2000.0, 4000.0),
        ("4000-8000 Hz (Bow air)", 4000.0, 8000.0),
        ("8000-12000 Hz (HF hiss)", 8000.0, 12000.0),
    ]
    band_summary = []
    for label, flo, fhi in bands:
        m = valid & (freq_grid >= flo) & (freq_grid < fhi)
        if np.any(m):
            d_before = float(np.mean(delta_db[m]))
            d_after = float(np.mean(delta_db[m] - fitted_db[m]))
            band_summary.append({"band": label, "delta_before_db": round(d_before, 2), "resid_after_db": round(d_after, 2)})

    return {
        "freq_grid_hz": [round(float(x), 2) for x in freq_grid],
        "h_ref_db": [None if not np.isfinite(x) else round(float(x), 3) for x in h_ref],
        "h_pms_db": [None if not np.isfinite(x) else round(float(x), 3) for x in h_pms],
        "delta_db": [None if not np.isfinite(x) else round(float(x), 3) for x in delta_db],
        "fitted_db": [round(float(x), 3) for x in fitted_db],
        "rmse_db": round(rmse_db, 3),
        "max_gain_cap_db": max_gain_db,
        "stages": [
            {
                "kind": s.kind,
                "freq_hz": round(s.freq_hz, 2),
                "q": round(s.q, 4),
                "gain_db": round(s.gain_db, 3),
                "rust": s.to_rust_snippet(),
            }
            for s in stages
        ],
        "band_summary": band_summary,
        "bach_room_profile": bach_room,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="M1 Multi-Pitch Cello Body Deconvolution")
    parser.add_argument(
        "--pms-bench",
        type=Path,
        default=Path(os.environ.get("CARGO_TARGET_DIR", str(REPO_ROOT / "target"))) / "release" / "pms_bench",
        help="Path to pms_bench binary",
    )
    parser.add_argument("--max-gain-db", type=float, default=4.0, help="Strict per-biquad gain cap (dB)")
    parser.add_argument("--out-json", type=Path, default=None, help="Optional JSON output path")
    args = parser.parse_args()

    result = run_cello_deconvolution(args.pms_bench, max_gain_db=args.max_gain_db)

    print("=== M1 Multi-Pitch Cello Body Deconvolution (Ref - PMS) ===")
    print(f"Fit RMSE: {result['rmse_db']:.2f} dB (strict cap: +-{result['max_gain_cap_db']:.1f} dB)")
    print("\nBand-by-Band Transfer Function Error (Ref - PMS):")
    for b in result["band_summary"]:
        print(f"  {b['band']:28s}  before={b['delta_before_db']:+6.2f} dB   after_fit={b['resid_after_db']:+6.2f} dB")
    print("\nEmitted Rust Biquad Stages:")
    for st in result["stages"]:
        print(f"  {st['rust']}")

    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(result, indent=2) + "\n")
        print(f"\nSaved deconvolution report to {args.out_json}")


if __name__ == "__main__":
    main()
