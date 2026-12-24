"""M2b + M4: Reed Skewness, Harmonic Phase/Balance, Onset & Cycle-Synchronous Breath Residual SysID.

Measures and compares real acoustic reed references against synthesized candidates:
  - H1..H8 harmonic amplitudes (dB rel. H1), odd/even balance, and H2-H1 quadratic phase coupling
  - Signed waveform skewness, excess kurtosis, and polarity-inversion diagnostic
  - Onset attack envelope (0-80 ms after detected onset, 5 ms resolution) and slur/onset dip
  - SMS-subtracted stochastic breath residual spectrum (8 bands, 100 Hz - 14 kHz) and RHR (dB)
  - Crackle detector (abrupt HF transient / derivative spikes)
  - SomaAudioJepa composite energy, Skew, Phase, Mel-L1, and top anomalies

Usage:
    uv run --with numpy --with scipy python3 -m tools.sysid.reed_residual_sysid \\
        --ref ref/woodwinds/tenor_sax/legato-phrase.wav \\
        --cand out/jepa_wave1/winds/tenor_sax_legato_phrase/01_claude_e788369.wav \\
        --onset-s 0.306
"""
from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.signal import butter, sosfiltfilt

from tools.jepa_opt.features import (
    CANONICAL_SR,
    IDX_H2_H1,
    IDX_INTERHARM_NOISE,
    IDX_KURTOSIS,
    IDX_ODD_EVEN,
    IDX_PHASE_COHERENCE,
    IDX_RMS_DB,
    IDX_SKEWNESS,
    MEL_DB_OFFSET,
    MEL_DB_SCALE,
    MEL_SLICE,
    active_frame_mask,
    extract_features,
    load_audio,
)
from tools.jepa_opt.jepa_model import DEFAULT_CHECKPOINT, SomaAudioJepa


RESIDUAL_BANDS_HZ: List[Tuple[float, float]] = [
    (100.0, 300.0),
    (300.0, 700.0),
    (700.0, 1400.0),
    (1400.0, 2800.0),
    (2800.0, 5000.0),
    (5000.0, 8000.0),
    (8000.0, 11000.0),
    (11000.0, 14000.0),
]


@dataclass
class ReedClipMetrics:
    wav_path: str
    active_frames: int
    skewness_mean: float
    skewness_std: float
    kurtosis_mean: float
    phase_coherence_mean: float
    odd_even_db: float
    h_rel_db: List[float]  # H1..H8 dB relative to H1
    h2_phase_coupling_cos: float  # mean cos(phi_2 - 2*phi_1)
    residual_to_harmonic_db: float
    residual_band_db: List[float]  # 8-band SMS-subtracted stochastic residual (dB rel. total power)
    onset_env_db: List[float]  # 0..80 ms in 5 ms bins (16 bins)
    onset_time_s: float
    crackles: int


@dataclass
class ReedSysIdComparison:
    ref_path: str
    cand_path: str
    jepa_energy: float
    mel_l1_db: float
    skew_err: float
    skew_err_inverted: float
    skew_corr: float
    phase_err: float
    h_rel_diff_db: List[float]  # cand - ref for H1..H8
    odd_even_diff_db: float
    residual_rhr_diff_db: float
    residual_band_diff_db: List[float]
    onset_dip_db_0_80ms: float
    onset_env_diff_db: List[float]
    crackles_ref: int
    crackles_cand: int
    ref_metrics: Dict[str, object] = field(default_factory=dict)
    cand_metrics: Dict[str, object] = field(default_factory=dict)
    top_anomalies: List[Dict[str, object]] = field(default_factory=list)


def _estimate_f0_autocorr(frame: np.ndarray, sr: int, fmin: float = 80.0, fmax: float = 900.0) -> float:
    """Estimate frame F0 via normalized autocorrelation with parabolic peak interpolation."""
    x = frame - np.mean(frame)
    energy = float(np.dot(x, x))
    if energy < 1e-10:
        return 0.0
    n = x.size
    nfft = 1 << int(np.ceil(np.log2(2 * n)))
    spec = np.fft.rfft(x, n=nfft)
    ac = np.fft.irfft(spec * np.conj(spec), n=nfft)[:n]
    ac /= max(ac[0], 1e-12)

    lag_min = max(2, int(sr / fmax))
    lag_max = min(n - 2, int(sr / fmin))
    if lag_max <= lag_min + 2:
        return 0.0

    seg = ac[lag_min:lag_max]
    idx = int(np.argmax(seg))
    peak_val = float(seg[idx])
    if peak_val < 0.25:
        return 0.0

    lag = lag_min + idx
    if 0 < idx < seg.size - 1:
        y0, y1, y2 = float(seg[idx - 1]), float(seg[idx]), float(seg[idx + 1])
        denom = y0 - 2.0 * y1 + y2
        if abs(denom) > 1e-12:
            lag = lag + 0.5 * (y0 - y2) / denom
    return float(sr / lag) if lag > 0 else 0.0


def count_crackles(y: np.ndarray, sr: int = CANONICAL_SR) -> int:
    """Count audible HF crackle / discontinuity clicks (isolated high-pass derivative spikes)."""
    if y.size < 256:
        return 0
    sos = butter(4, 6000.0 / (0.5 * sr), btype="highpass", output="sos")
    hf = sosfiltfilt(sos, y.astype(np.float64))
    diff = np.abs(np.diff(hf))
    # Local RMS over 10 ms window
    win = max(16, int(0.010 * sr))
    kernel = np.ones(win, dtype=np.float64) / float(win)
    local_rms = np.sqrt(np.convolve(diff * diff, kernel, mode="same") + 1e-12)
    global_rms = float(np.sqrt(np.mean(y.astype(np.float64) ** 2)) + 1e-12)
    # A crackle is a sharp isolated impulse > 14x local HF RMS and > 0.02 * global RMS
    thresh = np.maximum(14.0 * local_rms, 0.02 * global_rms)
    hits = np.where(diff > thresh)[0]
    if hits.size == 0:
        return 0
    # Merge hits within 5 ms
    min_gap = int(0.005 * sr)
    count = 1
    last = int(hits[0])
    for h in hits[1:]:
        if int(h) - last >= min_gap:
            count += 1
            last = int(h)
    return count


def detect_onset_s(y: np.ndarray, sr: int = CANONICAL_SR, thresh_db: float = -30.0) -> float:
    """Detect first onset where 5 ms RMS exceeds peak + thresh_db."""
    win = max(1, int(0.005 * sr))
    n = y.size // win
    if n == 0:
        return 0.0
    frames = y[: n * win].reshape(n, win)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-12)
    peak = float(np.max(rms))
    if peak < 1e-6:
        return 0.0
    gate = peak * (10.0 ** (thresh_db / 20.0))
    idx = np.where(rms >= gate)[0]
    return float(idx[0] * win / sr) if idx.size > 0 else 0.0


def analyze_reed_clip(
    wav_path: str | Path,
    onset_s: Optional[float] = None,
    sr: int = CANONICAL_SR,
) -> ReedClipMetrics:
    """Run M2b (harmonics, skew, phase coupling, onset) + M4 (SMS stochastic residual) analysis."""
    y, sr = load_audio(wav_path, sr=sr, normalize_active_rms=True)
    feat = extract_features(y, sr=sr, normalize_active_rms=False)
    mat = np.asarray(feat.matrix, dtype=np.float64)
    mask = active_frame_mask(feat)

    skew_mean = float(mat[mask, IDX_SKEWNESS].mean())
    skew_std = float(mat[mask, IDX_SKEWNESS].std())
    kurt_mean = float(mat[mask, IDX_KURTOSIS].mean())
    phase_mean = float(mat[mask, IDX_PHASE_COHERENCE].mean())

    # Frame-level harmonic + SMS-subtracted stochastic residual analysis (40 ms Hann, 20 ms hop)
    win_n = int(round(0.040 * sr))
    hop_n = int(round(0.020 * sr))
    nfft = 4096
    win = np.hanning(win_n).astype(np.float64)
    freqs = np.linspace(0.0, 0.5 * sr, nfft // 2 + 1)
    bin_hz = sr / float(nfft)

    if y.size < win_n:
        y = np.pad(y, (0, win_n - y.size))
    frames = sliding_window_view(y.astype(np.float64), win_n)[::hop_n]

    h_rel_list: List[np.ndarray] = []
    odd_even_list: List[float] = []
    qpc_cos_list: List[float] = []
    rhr_list: List[float] = []
    res_band_list: List[np.ndarray] = []

    half = win_n // 2
    band_masks = [(freqs >= lo) & (freqs < hi) for lo, hi in RESIDUAL_BANDS_HZ]

    for fi in range(frames.shape[0]):
        fr = frames[fi]
        rms = float(np.sqrt(np.mean(fr * fr) + 1e-12))
        if rms < 0.015:
            continue
        f0 = _estimate_f0_autocorr(fr, sr, fmin=85.0, fmax=850.0)
        if f0 <= 0.0:
            continue

        # Zero-phase centered FFT for phase-accurate H1..H8
        xw = fr * win
        centered = np.zeros(nfft, dtype=np.float64)
        centered[: win_n - half] = xw[half:]
        centered[nfft - half :] = xw[:half]
        spec = np.fft.rfft(centered)
        mag = np.abs(spec)
        power = mag * mag
        phase = np.angle(spec)

        # Measure H1..H8 peaks within +/- 0.35*f0 (capped at 4 bins)
        h_mags = np.zeros(8, dtype=np.float64)
        h_phases = np.zeros(8, dtype=np.float64)
        harm_mask = np.zeros_like(power, dtype=bool)
        max_harm = int(min(0.48 * sr / f0, 60))
        bw_hz = max(35.0, 0.22 * f0)
        bw_bins = max(2, int(round(bw_hz / bin_hz)))

        for k in range(1, max_harm + 1):
            center = int(round(k * f0 / bin_hz))
            if center >= power.size - 1:
                break
            lo = max(0, center - bw_bins)
            hi = min(power.size, center + bw_bins + 1)
            harm_mask[lo:hi] = True
            if k <= 8:
                local_idx = lo + int(np.argmax(mag[lo:hi]))
                h_mags[k - 1] = mag[local_idx]
                h_phases[k - 1] = phase[local_idx]

        if h_mags[0] > 1e-9:
            h_db = 20.0 * np.log10(np.maximum(h_mags, 1e-12) / h_mags[0])
            h_rel_list.append(h_db)
            odd_p = float(np.sum(h_mags[0::2] ** 2))
            even_p = float(np.sum(h_mags[1::2] ** 2))
            odd_even_list.append(10.0 * np.log10((odd_p + 1e-12) / (even_p + 1e-12)))
            # Quadratic phase coupling: cos(phi_2 - 2*phi_1) directly drives waveform skewness!
            qpc_cos_list.append(float(np.cos(h_phases[1] - 2.0 * h_phases[0])))

        # SMS-subtracted stochastic breath residual (inter-harmonic power)
        tot_p = float(np.sum(power[freqs >= 80.0]) + 1e-12)
        res_power = np.where(harm_mask, 0.0, power)
        # Scale residual estimate to account for masked harmonic bins (linear density correction)
        unmasked_frac = float(np.mean(~harm_mask[(freqs >= 100.0) & (freqs <= 14000.0)]))
        density_corr = 1.0 / max(unmasked_frac, 0.15)
        res_tot = float(np.sum(res_power[(freqs >= 100.0) & (freqs <= 14000.0)]) * density_corr)
        rhr_list.append(10.0 * np.log10((res_tot + 1e-12) / tot_p))

        b_vals = np.zeros(len(RESIDUAL_BANDS_HZ), dtype=np.float64)
        for bi, bmask in enumerate(band_masks):
            b_unmasked = float(np.mean(~harm_mask[bmask])) if np.any(bmask) else 1.0
            bp = float(np.sum(res_power[bmask])) / max(b_unmasked, 0.15)
            b_vals[bi] = 10.0 * np.log10((bp + 1e-12) / tot_p)
        res_band_list.append(b_vals)

    h_rel_mean = np.mean(h_rel_list, axis=0).tolist() if h_rel_list else [0.0] * 8
    odd_even_mean = float(np.mean(odd_even_list)) if odd_even_list else 0.0
    qpc_mean = float(np.mean(qpc_cos_list)) if qpc_cos_list else 0.0
    rhr_mean = float(np.mean(rhr_list)) if rhr_list else -40.0
    res_bands_mean = np.mean(res_band_list, axis=0).tolist() if res_band_list else [-60.0] * len(RESIDUAL_BANDS_HZ)

    # Onset attack envelope (0..80 ms in 5 ms bins)
    t0 = detect_onset_s(y, sr) if onset_s is None else float(onset_s)
    bin_n = max(1, int(round(0.005 * sr)))
    onset_env: List[float] = []
    for k in range(16):
        i0 = int(round(t0 * sr)) + k * bin_n
        i1 = i0 + bin_n
        seg = y[max(0, i0) : min(y.size, i1)]
        rms = float(np.sqrt(np.mean(seg * seg) + 1e-12)) if seg.size > 0 else 1e-6
        onset_env.append(float(20.0 * np.log10(rms + 1e-8)))

    return ReedClipMetrics(
        wav_path=str(wav_path),
        active_frames=int(np.sum(mask)),
        skewness_mean=skew_mean,
        skewness_std=skew_std,
        kurtosis_mean=kurt_mean,
        phase_coherence_mean=phase_mean,
        odd_even_db=odd_even_mean,
        h_rel_db=[round(v, 3) for v in h_rel_mean],
        h2_phase_coupling_cos=qpc_mean,
        residual_to_harmonic_db=rhr_mean,
        residual_band_db=[round(v, 3) for v in res_bands_mean],
        onset_env_db=[round(v, 3) for v in onset_env],
        onset_time_s=t0,
        crackles=count_crackles(y, sr),
    )


def compare_reed_clips(
    ref_path: str | Path,
    cand_path: str | Path,
    onset_s: Optional[float] = None,
    jepa: Optional[SomaAudioJepa] = None,
) -> ReedSysIdComparison:
    """Full M2b + M4 + SomaAudioJepa comparison between reference and candidate."""
    if jepa is None:
        jepa = SomaAudioJepa.load(DEFAULT_CHECKPOINT)

    ref_m = analyze_reed_clip(ref_path, onset_s=onset_s)
    cand_m = analyze_reed_clip(cand_path, onset_s=ref_m.onset_time_s if onset_s is None else onset_s)
    score = jepa.score_pair(str(ref_path), str(cand_path))

    fr = extract_features(ref_path)
    fc = extract_features(cand_path)
    T = min(fr.matrix.shape[0], fc.matrix.shape[0])
    mr, mc = fr.matrix[:T], fc.matrix[:T]
    mask = active_frame_mask(fr)[:T] | active_frame_mask(fc)[:T]
    s_ref = mr[mask, IDX_SKEWNESS]
    s_cnd = mc[mask, IDX_SKEWNESS]
    skew_err_inv = float(np.mean(np.abs(s_ref + s_cnd)))
    skew_corr = float(np.corrcoef(s_ref, s_cnd)[0, 1]) if s_ref.size > 2 and np.std(s_ref) > 1e-6 and np.std(s_cnd) > 1e-6 else 0.0

    h_diff = [round(c - r, 3) for r, c in zip(ref_m.h_rel_db, cand_m.h_rel_db)]
    res_diff = [round(c - r, 3) for r, c in zip(ref_m.residual_band_db, cand_m.residual_band_db)]
    onset_diff = [round(c - r, 3) for r, c in zip(ref_m.onset_env_db, cand_m.onset_env_db)]
    # Most negative dip (cand - ref) in the 0-80 ms onset window
    onset_dip = float(min(onset_diff)) if onset_diff else 0.0

    anoms = [
        {
            "time_s": round(float(a.time_s), 3),
            "severity": str(a.severity),
            "mechanism": str(a.likely_mechanism),
            "skew_err": round(float(a.skew_err), 3),
            "mel_err_db": round(float(a.mel_err_db), 3),
            "surprise_z": round(float(a.surprise_z), 3),
        }
        for a in score.top_anomalies
    ]

    return ReedSysIdComparison(
        ref_path=str(ref_path),
        cand_path=str(cand_path),
        jepa_energy=float(score.composite_energy),
        mel_l1_db=float(score.mel_l1_db),
        skew_err=float(score.waveform_skew_err),
        skew_err_inverted=skew_err_inv,
        skew_corr=skew_corr,
        phase_err=float(score.phase_coherence_err),
        h_rel_diff_db=h_diff,
        odd_even_diff_db=round(cand_m.odd_even_db - ref_m.odd_even_db, 3),
        residual_rhr_diff_db=round(cand_m.residual_to_harmonic_db - ref_m.residual_to_harmonic_db, 3),
        residual_band_diff_db=res_diff,
        onset_dip_db_0_80ms=round(onset_dip, 3),
        onset_env_diff_db=onset_diff,
        crackles_ref=ref_m.crackles,
        crackles_cand=cand_m.crackles,
        ref_metrics=asdict(ref_m),
        cand_metrics=asdict(cand_m),
        top_anomalies=anoms,
    )


def main() -> None:
    ap = argparse.ArgumentParser(description="M2b + M4 Reed Skewness & Residual SysID")
    ap.add_argument("--ref", required=True, help="Reference acoustic WAV")
    ap.add_argument("--cand", required=True, help="Candidate synthesized WAV")
    ap.add_argument("--onset-s", type=float, default=None, help="Known note onset time (s)")
    ap.add_argument("--json-out", type=str, default=None, help="Optional JSON output path")
    args = ap.parse_args()

    res = compare_reed_clips(args.ref, args.cand, onset_s=args.onset_s)
    print(f"=== Reed M2b+M4 SysID: {Path(args.cand).name} vs {Path(args.ref).name} ===")
    print(
        f"JEPA={res.jepa_energy:.4f} | Mel={res.mel_l1_db:.2f} dB | "
        f"Skew={res.skew_err:.4f} (inv={res.skew_err_inverted:.4f}, corr={res.skew_corr:+.3f}) | "
        f"Phase={res.phase_err:.4f} | Crackles={res.crackles_cand} (ref={res.crackles_ref})"
    )
    print(f"H1..H8 diff (dB):     {res.h_rel_diff_db}")
    print(f"Odd/Even diff (dB):   {res.odd_even_diff_db:+.2f} dB")
    print(f"SMS Residual RHR diff:{res.residual_rhr_diff_db:+.2f} dB | bands: {res.residual_band_diff_db}")
    print(f"Onset 0-80ms dip:     {res.onset_dip_db_0_80ms:+.2f} dB")
    if res.top_anomalies:
        print("Top anomalies:")
        for a in res.top_anomalies[:3]:
            print(f"  t={a['time_s']:.2f}s [{a['severity']}] {a['mechanism']} (skew={a['skew_err']}, mel={a['mel_err_db']}dB)")

    if args.json_out:
        out_p = Path(args.json_out)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(asdict(res), indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
