#!/usr/bin/env python3
"""Audio-to-PMS Inverse-Physics Compiler v1.

Compiles any dry 1-10 s acoustic WAV into:
  1. A dependency-free, zero-sample, zero-neural-at-runtime pure-Rust
     ``CompiledPmsProfile`` preset struct (with embedded ``#[cfg(test)]``
     invariant checks enforcing ``|gain_db| <= 4.0 dB`` and Nyquist safety).
  2. A machine-readable JSON diagnostic report including ECHOGRAM quarantine
     results, harmonic balance, modal poles, air-silk profile, and family hint.

Usage:
    uv run --with numpy --with scipy python3 -m tools.sysid.audio_to_pms \\
        compile <wav> --name <ident> --out-rs <path> --out-json <path>
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from scipy.signal import find_peaks

PathLike = Union[str, Path]

BODY_EQ_MAX_ABS_GAIN_DB = 4.0
MAX_NYQUIST_FRAC = 0.45
DEFAULT_MAX_MODES = 6
FAMILIES = ("brass", "reed", "bowed_string", "plucked", "vocal")


def _load_echogram_module():
    """Import sibling tools.jepa_opt.echogram, with worktree fallback if untracked."""
    try:
        from tools.jepa_opt import echogram as mod
        return mod
    except ImportError:
        here = Path(__file__).resolve()
        for parent in here.parents:
            cand = parent / "tools" / "jepa_opt" / "echogram.py"
            if cand.is_file():
                spec = importlib.util.spec_from_file_location("tools.jepa_opt.echogram", str(cand))
                assert spec is not None and spec.loader is not None
                mod = importlib.util.module_from_spec(spec)
                sys.modules.setdefault("tools.jepa_opt.echogram", mod)
                spec.loader.exec_module(mod)
                return mod
        raise ImportError("Could not locate tools/jepa_opt/echogram.py")


_eg = _load_echogram_module()
_analyze_with_model = _eg._analyze_with_model
_quarantine_from_metrics = _eg._quarantine_from_metrics
load_wav_mono = _eg.load_wav_mono
quarantine_check = _eg.quarantine_check


def sanitize_rust_ident(name: str) -> str:
    """Sanitize an arbitrary identifier into a valid uppercase Rust const prefix."""
    cleaned = re.sub(r"[^A-Za-z0-9_]+", "_", name.strip()).strip("_")
    if not cleaned:
        cleaned = "PMS_PRESET"
    if cleaned[0].isdigit():
        cleaned = f"P_{cleaned}"
    return cleaned.upper()


def _active_segment(x: np.ndarray, sr: int, max_seconds: float = 10.0) -> np.ndarray:
    """Return active region (up to ``max_seconds``) for steady-state inverse physics."""
    if x.size == 0:
        return x
    max_len = int(sr * max_seconds)
    seg = x[:max_len] if len(x) > max_len else x
    win = max(64, int(sr * 0.02))
    n = len(seg) // win
    if n < 3:
        return seg
    frames = seg[: n * win].reshape(n, win)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-18)
    peak_rms = float(np.max(rms))
    if peak_rms <= 1e-6:
        return seg
    mask = rms >= 0.15 * peak_rms
    idx = np.flatnonzero(mask)
    if idx.size == 0:
        return seg
    return seg[int(idx[0]) * win : (int(idx[-1]) + 1) * win]


def _envelope_descriptors(x: np.ndarray, sr: int) -> Dict[str, float]:
    """Compute attack, decay, crest, front-loaded energy, and sustain-to-peak ratios."""
    if x.size < 64:
        return {
            "attack_time_ms": 0.0,
            "decay_slope_db_per_s": 0.0,
            "crest_factor_db": 0.0,
            "energy_first_35_frac": 0.0,
            "sustain_to_peak_ratio": 0.0,
        }
    hop = max(32, int(sr * 0.005))
    n = len(x) // hop
    if n < 6:
        rms_all = math.sqrt(float(np.mean(x * x)) + 1e-18)
        crest = 20.0 * math.log10(max(float(np.max(np.abs(x))), 1e-12) / max(rms_all, 1e-12))
        return {
            "attack_time_ms": 0.0,
            "decay_slope_db_per_s": 0.0,
            "crest_factor_db": round(crest, 2),
            "energy_first_35_frac": 0.35,
            "sustain_to_peak_ratio": 0.7,
        }

    rms = np.sqrt(np.mean(x[: n * hop].reshape(n, hop) ** 2, axis=1) + 1e-18)
    peak_idx = int(np.argmax(rms))
    peak_val = float(rms[peak_idx])
    if peak_val <= 1e-7:
        return {
            "attack_time_ms": 0.0,
            "decay_slope_db_per_s": 0.0,
            "crest_factor_db": 0.0,
            "energy_first_35_frac": 0.0,
            "sustain_to_peak_ratio": 0.0,
        }

    # 10% -> 90% attack time
    pre = rms[: peak_idx + 1]
    i10 = np.flatnonzero(pre >= 0.10 * peak_val)
    i90 = np.flatnonzero(pre >= 0.90 * peak_val)
    if i10.size and i90.size and i90[0] >= i10[0]:
        attack_ms = float(i90[0] - i10[0]) * hop * 1000.0 / sr
    else:
        attack_ms = 0.0

    # Post-peak decay slope (dB/s) across active tail
    tail = rms[peak_idx:]
    tail_active = tail >= 0.05 * peak_val
    t_idx = np.flatnonzero(tail_active)
    if t_idx.size >= 4:
        t_s = t_idx * hop / float(sr)
        db = 20.0 * np.log10(np.maximum(tail[t_idx], 1e-9))
        slope, _ = np.polyfit(t_s, db, 1)
        decay_slope = float(slope)
    else:
        decay_slope = 0.0

    # Fraction of active-note energy concentrated in the first 35%
    energy_total = float(np.sum(rms * rms)) + 1e-18
    k35 = max(1, int(0.35 * len(rms)))
    energy_first_35 = float(np.sum(rms[:k35] * rms[:k35])) / energy_total

    # Sustain-to-peak RMS ratio across the middle 30%..75% of the active note
    s_lo = max(0, int(0.30 * len(rms)))
    s_hi = max(s_lo + 1, int(0.75 * len(rms)))
    sustain_to_peak = float(np.mean(rms[s_lo:s_hi])) / max(peak_val, 1e-9)

    rms_all = math.sqrt(float(np.mean(x * x)) + 1e-18)
    crest_db = 20.0 * math.log10(max(float(np.max(np.abs(x))), 1e-12) / max(rms_all, 1e-12))
    return {
        "attack_time_ms": round(max(0.0, attack_ms), 2),
        "decay_slope_db_per_s": round(decay_slope, 2),
        "crest_factor_db": round(crest_db, 2),
        "energy_first_35_frac": round(float(np.clip(energy_first_35, 0.0, 1.0)), 4),
        "sustain_to_peak_ratio": round(float(np.clip(sustain_to_peak, 0.0, 1.0)), 4),
    }


def _estimate_f0_fallback(x: np.ndarray, sr: int, fmin: float = 65.0, fmax: float = 900.0) -> float:
    """Simple autocorrelation f0 fallback if ECHOGRAM YIN returns 0."""
    if x.size < 256:
        return 0.0
    seg = x - np.mean(x)
    win = min(len(seg), int(sr * 0.12))
    mid = max(0, (len(seg) - win) // 2)
    chunk = seg[mid : mid + win]
    if float(np.max(np.abs(chunk))) < 1e-5:
        return 0.0
    fft_n = 1 << int(math.ceil(math.log2(max(4, 2 * len(chunk)))))
    spec = np.fft.rfft(chunk, n=fft_n)
    ac = np.fft.irfft(spec * np.conj(spec), n=fft_n)
    lo = max(2, int(sr / fmax))
    hi = min(len(chunk) // 2, int(sr / fmin))
    if hi <= lo + 1 or ac[0] <= 1e-12:
        return 0.0
    lag = lo + int(np.argmax(ac[lo:hi]))
    return float(sr / lag)


def _harmonic_features(x: np.ndarray, sr: int, f0_hz: float) -> Dict[str, float]:
    """Compute harmonic centroid and even/odd harmonic energy balance."""
    if f0_hz <= 20.0 or x.size < 512:
        return {
            "harmonic_centroid_hz": 0.0,
            "even_odd_ratio": 1.0,
            "even_odd_db": 0.0,
            "harmonic_count": 0,
        }
    n_fft = 1 << int(math.ceil(math.log2(max(4096, min(len(x), 16384)))))
    if len(x) >= n_fft:
        start = (len(x) - n_fft) // 2
        frame = x[start : start + n_fft]
    else:
        frame = np.pad(x, (0, n_fft - len(x)))
    win = np.hanning(n_fft)
    mag = np.abs(np.fft.rfft(frame * win))
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    nyq_safe = MAX_NYQUIST_FRAC * sr
    bw_hz = max(12.0, 0.16 * f0_hz)

    even_e = 0.0
    odd_e = 0.0
    num_c = 0.0
    den_c = 0.0
    h_count = 0
    max_k = min(24, int(nyq_safe / f0_hz))
    for k in range(1, max_k + 1):
        fk = k * f0_hz
        mask = (freqs >= fk - bw_hz) & (freqs <= fk + bw_hz)
        if not np.any(mask):
            continue
        amp = float(np.max(mag[mask]))
        if amp <= 1e-12:
            continue
        pwr = amp * amp
        num_c += fk * pwr
        den_c += pwr
        h_count += 1
        if k <= 12:
            if k % 2 == 0:
                even_e += pwr
            else:
                odd_e += pwr

    centroid = num_c / den_c if den_c > 1e-18 else f0_hz
    even_rms = math.sqrt(even_e + 1e-18)
    odd_rms = math.sqrt(odd_e + 1e-18)
    ratio = even_rms / max(odd_rms, 1e-9)
    ratio_db = 20.0 * math.log10(max(ratio, 1e-6))
    return {
        "harmonic_centroid_hz": round(float(centroid), 2),
        "even_odd_ratio": round(float(np.clip(ratio, 0.01, 20.0)), 4),
        "even_odd_db": round(float(np.clip(ratio_db, -40.0, 40.0)), 2),
        "harmonic_count": int(h_count),
    }


def _levinson_durbin_lpc(r: np.ndarray, order: int) -> np.ndarray:
    """Solve Yule-Walker equations via Levinson-Durbin recursion."""
    a = np.zeros(order + 1, dtype=np.float64)
    a[0] = 1.0
    e = float(r[0])
    if e <= 1e-18 or not math.isfinite(e):
        return a
    for i in range(1, order + 1):
        acc = float(r[i])
        for j in range(1, i):
            acc += a[j] * float(r[i - j])
        k = -acc / max(e, 1e-18)
        k = float(np.clip(k, -0.995, 0.995))
        a_prev = a.copy()
        a[i] = k
        for j in range(1, i):
            a[j] = a_prev[j] + k * a_prev[i - j]
        e *= max(1e-9, 1.0 - k * k)
    return a


def _burg_lpc_coefficients(sig: np.ndarray, order: int) -> np.ndarray:
    """Burg's maximum-entropy LPC estimator (guaranteed minimum-phase poles)."""
    x = sig.astype(np.float64, copy=True)
    n = len(x)
    if n <= order + 2:
        a = np.zeros(order + 1, dtype=np.float64)
        a[0] = 1.0
        return a
    a = np.zeros(order + 1, dtype=np.float64)
    a[0] = 1.0
    ef = x.copy()
    eb = x.copy()
    for m in range(1, order + 1):
        efp = ef[m:]
        ebp = eb[m - 1 : n - 1]
        denom = float(np.dot(efp, efp) + np.dot(ebp, ebp))
        if denom <= 1e-18:
            break
        k = -2.0 * float(np.dot(efp, ebp)) / denom
        k = float(np.clip(k, -0.998, 0.998))
        a_prev = a[:m].copy()
        a[1:m] = a_prev[1:m] + k * a_prev[m - 1 : 0 : -1]
        a[m] = k
        ef_new = efp + k * ebp
        eb_new = ebp + k * efp
        ef[m:] = ef_new
        eb[m:] = eb_new
    return a


def _lpc_log_envelope_db(a: np.ndarray, freqs_hz: np.ndarray, sr: int) -> np.ndarray:
    """Evaluate 1 / |A(e^{jw})| in dB on ``freqs_hz``."""
    w = 2.0 * np.pi * freqs_hz / float(sr)
    exponents = np.arange(len(a), dtype=np.float64)[:, None]
    denom = np.dot(a, np.exp(-1j * exponents * w[None, :]))
    mag = 1.0 / np.maximum(np.abs(denom), 1e-9)
    return 20.0 * np.log10(np.maximum(mag, 1e-9))


def extract_modal_poles(
    x: np.ndarray,
    sr: int,
    max_modes: int = DEFAULT_MAX_MODES,
) -> List[Dict[str, float]]:
    """Extract top-K resonant modal poles via Burg LPC + log-spectral peak picking.

    Strict invariants enforced:
      - ``40.0 <= freq_hz < 0.45 * sr`` (finite)
      - ``0.5 <= q_factor <= 24.0`` (finite)
      - ``-4.0 <= gain_db <= 4.0`` (body EQ cap)
    """
    nyq_safe = MAX_NYQUIST_FRAC * float(sr)
    if x.size < 256 or float(np.max(np.abs(x))) <= 1e-6:
        return [
            {"freq_hz": round(min(440.0, nyq_safe * 0.5), 2), "q_factor": 2.0, "gain_db": 0.0}
        ]

    # Mild pre-emphasis to expose upper body formants without over-amplifying hiss
    x_pe = np.append(x[0], x[1:] - 0.85 * x[:-1])
    frame_len = min(len(x_pe), max(512, int(sr * 0.08)))
    mid = max(0, (len(x_pe) - frame_len) // 2)
    seg = x_pe[mid : mid + frame_len] * np.hanning(frame_len)

    order = int(np.clip(round(sr / 1000.0 * 0.5) + 8, 12, 24))
    a = _burg_lpc_coefficients(seg, order=order)
    if not np.all(np.isfinite(a)):
        r = np.correlate(seg, seg, mode="full")[len(seg) - 1 : len(seg) + order]
        a = _levinson_durbin_lpc(r, order)

    # Evaluate smooth LPC log-spectral envelope on log-spaced grid up to 0.44 * sr
    grid = np.geomspace(50.0, max(200.0, nyq_safe * 0.96), 512)
    env_db = _lpc_log_envelope_db(a, grid, sr)
    med_db = float(np.median(env_db))
    rel_db = env_db - med_db

    # Candidate poles from Burg polynomial roots
    candidates: List[Dict[str, float]] = []
    roots = np.roots(a)
    for rt in roots:
        if rt.imag <= 0.001:
            continue
        r_mag = float(np.abs(rt))
        if r_mag <= 0.2 or r_mag >= 0.9999:
            continue
        ang = float(np.angle(rt))
        freq = ang * sr / (2.0 * math.pi)
        if not (50.0 <= freq < nyq_safe):
            continue
        bw = -sr / math.pi * math.log(max(r_mag, 1e-6))
        q = freq / max(bw, 1.0)
        q = float(np.clip(q, 0.7, 24.0))
        # Gain relative to median spectral envelope (prominence), strictly capped ±4.0 dB
        idx = int(np.argmin(np.abs(grid - freq)))
        prom_db = float(rel_db[idx])
        gain_db = float(np.clip(prom_db * 0.35, -BODY_EQ_MAX_ABS_GAIN_DB, BODY_EQ_MAX_ABS_GAIN_DB))
        candidates.append(
            {
                "freq_hz": freq,
                "q_factor": q,
                "gain_db": gain_db,
                "score": prom_db + 0.25 * q,
            }
        )

    # Complement with log-spectral envelope peaks if roots yielded fewer than max_modes
    pk_idx, pk_props = find_peaks(rel_db, prominence=1.5, distance=12)
    proms = pk_props.get("prominences", np.zeros(len(pk_idx)))
    for i_pk, prom in zip(pk_idx, proms):
        freq = float(grid[i_pk])
        if not (50.0 <= freq < nyq_safe):
            continue
        if any(abs(c["freq_hz"] - freq) / max(freq, 1.0) < 0.08 for c in candidates):
            continue
        q = float(np.clip(1.5 + 0.35 * float(prom), 0.7, 16.0))
        gain_db = float(np.clip(float(rel_db[i_pk]) * 0.35, -BODY_EQ_MAX_ABS_GAIN_DB, BODY_EQ_MAX_ABS_GAIN_DB))
        candidates.append(
            {
                "freq_hz": freq,
                "q_factor": q,
                "gain_db": gain_db,
                "score": float(prom),
            }
        )

    candidates.sort(key=lambda c: c["score"], reverse=True)
    selected: List[Dict[str, float]] = []
    for c in candidates:
        if any(abs(s["freq_hz"] - c["freq_hz"]) / max(c["freq_hz"], 1.0) < 0.09 for s in selected):
            continue
        selected.append(
            {
                "freq_hz": round(float(np.clip(c["freq_hz"], 40.0, nyq_safe - 1.0)), 2),
                "q_factor": round(float(np.clip(c["q_factor"], 0.5, 24.0)), 3),
                "gain_db": round(float(np.clip(c["gain_db"], -BODY_EQ_MAX_ABS_GAIN_DB, BODY_EQ_MAX_ABS_GAIN_DB)), 3),
            }
        )
        if len(selected) >= max_modes:
            break

    if not selected:
        selected.append(
            {"freq_hz": round(min(440.0, nyq_safe * 0.5), 2), "q_factor": 2.0, "gain_db": 0.0}
        )
    selected.sort(key=lambda m: m["freq_hz"])
    return selected


def classify_family(
    *,
    even_odd_ratio: float,
    attack_time_ms: float,
    decay_slope_db_per_s: float,
    dx_kurtosis: float,
    void_tilt_db_per_oct: float,
    piriform_dip_db: float,
    f0_median_hz: float,
    energy_first_35_frac: float = 0.35,
    sustain_to_peak_ratio: float = 0.70,
    crest_factor_db: float = 9.0,
    harmonic_centroid_hz: float = 0.0,
    modal_poles: Optional[Sequence[Dict[str, float]]] = None,
) -> Tuple[str, float, Dict[str, float]]:
    """Physics-grounded acoustic family classifier.

    Distinguishes:
      - ``plucked``: front-loaded energy (first 35% of active note) + low sustain-to-peak
        + steep exponential decay slope (ignores short sustained-note release tails).
      - ``brass``: sustained high-pressure tone (high sustain, low crest) + fast attack
        + warm ``-7..-11 dB/oct`` ``E_ih`` tilt + lip-closure shock kurtosis.
      - ``reed``: sustained tone + flatter ``-3.5..-5.5 dB/oct`` ``E_ih`` tilt
        (plus odd-harmonic dominance ``e/o < 0.45`` for cylindrical bores like clarinet).
      - ``bowed_string``: sustained/gently-decaying tone + gradual bow onset + warm
        ``-7..-9 dB/oct`` rosin tilt + higher crest / harmonic body richness.
      - ``vocal``: sustained tone + flatter ``-3.5..-5.5 dB/oct`` glottal air tilt
        + smooth excitation + clear F1/F2/F3 vocal formants / piriform shadow cue.

    Returns ``(family, confidence, raw_scores)``.
    """
    scores: Dict[str, float] = {f: 0.0 for f in FAMILIES}
    is_sustained = sustain_to_peak_ratio >= 0.65 and energy_first_35_frac < 0.50
    is_plucked_env = energy_first_35_frac >= 0.55 and sustain_to_peak_ratio < 0.55
    centroid_ratio = harmonic_centroid_hz / max(f0_median_hz, 1.0) if f0_median_hz > 20.0 else 0.0

    # 1. Envelope physics: plucked front-loaded decay vs sustained self-oscillators
    if is_plucked_env:
        scores["plucked"] += 4.2
    elif energy_first_35_frac >= 0.50:
        scores["plucked"] += 1.8

    if sustain_to_peak_ratio < 0.50:
        scores["plucked"] += 2.2
    elif is_sustained:
        scores["brass"] += 1.0
        scores["reed"] += 1.0
        scores["vocal"] += 1.0
        scores["bowed_string"] += 0.6
    elif 0.50 <= sustain_to_peak_ratio < 0.65:
        scores["bowed_string"] += 1.3
        scores["plucked"] += 0.4

    # Only credit decay slope as plucked when the body is not sustained
    if decay_slope_db_per_s < -10.0 and sustain_to_peak_ratio < 0.60:
        scores["plucked"] += 1.8
    elif -8.0 <= decay_slope_db_per_s <= -1.5 and sustain_to_peak_ratio >= 0.50:
        scores["bowed_string"] += 0.7

    # 2. Attack transient & crest factor (lip pressure vs bow onset vs pluck vs voice)
    if attack_time_ms <= 45.0:
        if sustain_to_peak_ratio >= 0.70:
            scores["brass"] += 1.8
        else:
            scores["plucked"] += 1.2
            scores["brass"] += 0.6
    elif 45.0 < attack_time_ms <= 160.0:
        scores["bowed_string"] += 1.4
        scores["reed"] += 0.9
    else:
        scores["vocal"] += 1.4
        scores["bowed_string"] += 0.5

    if crest_factor_db <= 8.2 and sustain_to_peak_ratio >= 0.70:
        scores["brass"] += 1.6
    elif crest_factor_db >= 10.5 and energy_first_35_frac < 0.50:
        scores["bowed_string"] += 1.4

    # 3. E_ih void tilt: warm conical/rosin (-11.5..-6.0) vs flatter reed/glottal (-5.8..-2.2)
    if -11.5 <= void_tilt_db_per_oct <= -6.0:
        scores["brass"] += 1.4
        scores["bowed_string"] += 1.4
    elif -5.8 <= void_tilt_db_per_oct <= -2.2:
        scores["reed"] += 2.2
        scores["vocal"] += 1.6
    elif void_tilt_db_per_oct < -11.5:
        scores["brass"] += 0.6
        scores["vocal"] += 0.4

    # 4. Harmonic balance & bore geometry
    if even_odd_ratio < 0.45 and void_tilt_db_per_oct > -6.0:
        # Cylindrical bore (clarinet) -> strong odd harmonics + flatter reed air tilt
        scores["reed"] += 2.8
    elif even_odd_ratio < 0.60 and void_tilt_db_per_oct > -6.0:
        scores["reed"] += 1.4
    elif even_odd_ratio >= 1.35 and is_sustained and dx_kurtosis < 3.2:
        # Smooth vocal glottal source with strong formant-boosted even harmonics
        scores["vocal"] += 2.2
    elif 0.85 <= even_odd_ratio <= 1.35 and not is_plucked_env:
        scores["bowed_string"] += 1.2
        scores["brass"] += 0.5

    # 5. Harmonic centroid richness (bowed strings & sustained vocal carry bright harmonics)
    if centroid_ratio >= 2.2 and not is_plucked_env:
        scores["bowed_string"] += 1.2
        scores["vocal"] += 0.4
        scores["reed"] += 0.4

    # 6. Exciter shock kurtosis (brass lip buzz & rosin stick-slip vs smooth reed/glottis)
    if dx_kurtosis >= 10.0:
        if crest_factor_db <= 8.5 and sustain_to_peak_ratio >= 0.70:
            scores["brass"] += 2.0
        elif energy_first_35_frac < 0.50 and crest_factor_db >= 9.5:
            scores["bowed_string"] += 1.4
        else:
            scores["plucked"] += 0.9
    elif 3.0 <= dx_kurtosis < 10.0:
        scores["reed"] += 1.2
        scores["brass"] += 0.4
    else:
        scores["vocal"] += 1.2

    # 7. Vocal formant cues (F1 in 300-1200 Hz, F2 in 1200-3200 Hz, or piriform shadow dip)
    if modal_poles and 120.0 <= f0_median_hz <= 700.0:
        pole_freqs = [float(p.get("freq_hz", 0.0)) for p in modal_poles]
        has_f1 = any(300.0 <= f <= 1200.0 for f in pole_freqs)
        has_f2 = any(1200.0 < f <= 3200.0 for f in pole_freqs)
        if has_f1 and has_f2 and dx_kurtosis < 3.5:
            scores["vocal"] += 1.4
    if piriform_dip_db <= -2.5 and 120.0 <= f0_median_hz <= 600.0 and dx_kurtosis < 3.2:
        scores["vocal"] += 1.6

    rounded = {k: round(v, 3) for k, v in scores.items()}
    best_family = max(FAMILIES, key=lambda f: rounded[f])
    total = sum(max(0.0, v) for v in scores.values())
    confidence = round(scores[best_family] / max(total, 1e-6), 3)
    return best_family, confidence, rounded


def _derive_air_silk_params(
    *,
    sr: int,
    void_tilt_db_per_oct: float,
    void_flatness_1_12k: float,
    void_6_12k_dbfs: float,
    piriform_dip_db: float,
    cycle_void_var_ratio: float,
    even_odd_ratio: float,
) -> Dict[str, float]:
    nyq_safe = MAX_NYQUIST_FRAC * float(sr)
    # Steeper negative void tilt -> lower LP cutoff; brighter air -> higher LP cutoff
    lp_hz = 11500.0 + (void_tilt_db_per_oct + 6.0) * 550.0
    lp_hz = float(np.clip(lp_hz, 1800.0, min(14000.0, nyq_safe * 0.92)))

    # Map -100..-35 dBFS void 6-12 kHz energy into safe linear air-silk gain
    gain_db = float(np.clip(void_6_12k_dbfs + 34.0, -54.0, -18.0))
    air_gain = float(np.clip(10.0 ** (gain_db / 20.0), 0.002, 0.12))

    even_flare = float(np.clip(even_odd_ratio * 0.25, 0.0, 0.85))
    pitch_jitter_cents = float(np.clip(cycle_void_var_ratio * 24.0, 0.2, 18.0))

    return {
        "lp_cutoff_hz": round(lp_hz, 2),
        "gain": round(air_gain, 5),
        "void_tilt_db_per_oct": round(float(void_tilt_db_per_oct), 3),
        "void_flatness_1_12k": round(float(void_flatness_1_12k), 5),
        "void_6_12k_dbfs": round(float(void_6_12k_dbfs), 3),
        "piriform_dip_4p3_5p2k_db": round(float(piriform_dip_db), 3),
        "cycle_void_var_ratio": round(float(cycle_void_var_ratio), 5),
        "even_harmonic_flare": round(even_flare, 4),
        "pitch_jitter_cents": round(pitch_jitter_cents, 3),
    }


def analyze_wav_to_profile(
    wav_path: PathLike,
    name: Optional[str] = None,
    max_modes: int = DEFAULT_MAX_MODES,
) -> Dict[str, Any]:
    """Run full inverse-physics analysis on ``wav_path`` and return a JSON-ready report."""
    wp = Path(wav_path).resolve()
    if not wp.is_file():
        raise FileNotFoundError(f"WAV file not found: {wp}")

    preset_name = sanitize_rust_ident(name if name else wp.stem)
    x, sr, ch, dtype_str = load_wav_mono(wp)
    metrics, _ = _analyze_with_model(wp, is_external_self=True)
    quarantine = _quarantine_from_metrics(metrics)

    active = _active_segment(x, sr, max_seconds=10.0)
    env = _envelope_descriptors(active, sr)

    f0_med = float(metrics.get("f0_median_hz", 0.0))
    if f0_med <= 20.0:
        f0_med = round(_estimate_f0_fallback(active, sr), 2)

    harm = _harmonic_features(active, sr, f0_med)
    modal_poles = extract_modal_poles(active, sr, max_modes=max_modes)
    # Body EQ stages strictly enforce |gain_db| <= 4.0 dB and Nyquist safety
    body_eq = [
        {
            "freq_hz": float(p["freq_hz"]),
            "q_factor": float(p["q_factor"]),
            "gain_db": float(np.clip(p["gain_db"], -BODY_EQ_MAX_ABS_GAIN_DB, BODY_EQ_MAX_ABS_GAIN_DB)),
        }
        for p in modal_poles
    ]

    e_ih = metrics["e_ih"]
    e_cp = metrics["e_cp"]
    e_gap = metrics["e_gap"]

    air_silk = _derive_air_silk_params(
        sr=sr,
        void_tilt_db_per_oct=float(e_ih.get("void_tilt_db_per_oct", 0.0)),
        void_flatness_1_12k=float(e_ih.get("void_flatness_1_12k", 0.0)),
        void_6_12k_dbfs=float(e_ih.get("void_6_12k_dbfs", -90.0)),
        piriform_dip_db=float(e_cp.get("piriform_dip_4p3_5p2k_db", 0.0)),
        cycle_void_var_ratio=float(e_cp.get("cycle_void_var_ratio", 0.0)),
        even_odd_ratio=float(harm["even_odd_ratio"]),
    )

    dx_kurtosis = float(e_gap.get("dx_kurtosis", 0.0))
    family_hint, family_conf, family_scores = classify_family(
        even_odd_ratio=float(harm["even_odd_ratio"]),
        attack_time_ms=env["attack_time_ms"],
        decay_slope_db_per_s=env["decay_slope_db_per_s"],
        dx_kurtosis=dx_kurtosis,
        void_tilt_db_per_oct=air_silk["void_tilt_db_per_oct"],
        piriform_dip_db=air_silk["piriform_dip_4p3_5p2k_db"],
        f0_median_hz=f0_med,
        energy_first_35_frac=env["energy_first_35_frac"],
        sustain_to_peak_ratio=env["sustain_to_peak_ratio"],
        crest_factor_db=env["crest_factor_db"],
        harmonic_centroid_hz=float(harm["harmonic_centroid_hz"]),
        modal_poles=modal_poles,
    )

    return {
        "schema": "audio_to_pms.v1",
        "name": preset_name,
        "source": {
            "wav": str(wp),
            "file": wp.name,
            "sr": int(sr),
            "channels": int(ch),
            "dtype": dtype_str,
            "duration_s": float(metrics.get("duration_s", round(len(x) / sr, 3))),
            "peak_dbfs": float(metrics.get("peak_dbfs", -120.0)),
            "rms_dbfs": float(metrics.get("rms_dbfs", -120.0)),
        },
        "quarantine": quarantine,
        "family_hint": family_hint,
        "family_confidence": family_conf,
        "family_scores": family_scores,
        "physics": {
            "f0_median_hz": round(f0_med, 2),
            "harmonic_centroid_hz": harm["harmonic_centroid_hz"],
            "even_odd_ratio": harm["even_odd_ratio"],
            "even_odd_db": harm["even_odd_db"],
            "harmonic_count": harm["harmonic_count"],
            "dx_kurtosis": round(dx_kurtosis, 3),
            "even_harmonic_flare": air_silk["even_harmonic_flare"],
            "pitch_jitter_cents": air_silk["pitch_jitter_cents"],
            "envelope": env,
        },
        "modal_poles": modal_poles,
        "body_eq": body_eq,
        "air_silk": {
            "lp_cutoff_hz": air_silk["lp_cutoff_hz"],
            "gain": air_silk["gain"],
            "void_tilt_db_per_oct": air_silk["void_tilt_db_per_oct"],
            "void_flatness_1_12k": air_silk["void_flatness_1_12k"],
            "void_6_12k_dbfs": air_silk["void_6_12k_dbfs"],
            "piriform_dip_4p3_5p2k_db": air_silk["piriform_dip_4p3_5p2k_db"],
            "cycle_void_var_ratio": air_silk["cycle_void_var_ratio"],
        },
    }


def _fmt_f32(val: float) -> str:
    if not math.isfinite(val):
        val = 0.0
    s = f"{float(val):.5f}".rstrip("0")
    if s.endswith("."):
        s += "0"
    if s == "-0.0":
        s = "0.0"
    return f"{s}_f32"


def _escape_rust_str(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def emit_rust_profile(report: Dict[str, Any]) -> str:
    """Emit dependency-free, compilable Rust source for ``CompiledPmsProfile``."""
    ident = sanitize_rust_ident(str(report["name"]))
    const_name = f"{ident}_PROFILE"
    src = report["source"]
    phys = report["physics"]
    air = report["air_silk"]
    quarantine = report["quarantine"]
    q_clean = "true" if quarantine.get("verdict") == "CLEAN" else "false"

    def _fmt_poles(poles: Sequence[Dict[str, float]]) -> str:
        lines = []
        for p in poles:
            lines.append(
                "    ModalPole { "
                f"freq_hz: {_fmt_f32(p['freq_hz'])}, "
                f"q_factor: {_fmt_f32(p['q_factor'])}, "
                f"gain_db: {_fmt_f32(p['gain_db'])} "
                "},"
            )
        return "\n".join(lines)

    modes_rs = _fmt_poles(report["modal_poles"])
    body_rs = _fmt_poles(report["body_eq"])
    source_name = _escape_rust_str(str(src["file"]))
    family_hint = _escape_rust_str(str(report["family_hint"]))
    lower_ident = _escape_rust_str(ident.lower())

    return f"""// Auto-generated by tools/sysid/audio_to_pms.py (Audio-to-PMS Inverse-Physics Compiler v1).
// Zero-sample, zero-neural-at-runtime pure-Rust PMS physical preset.

#![allow(dead_code)]

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct ModalPole {{
    pub freq_hz: f32,
    pub q_factor: f32,
    pub gain_db: f32,
}}

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct AirSilkProfile {{
    pub lp_cutoff_hz: f32,
    pub gain: f32,
    pub void_tilt_db_per_oct: f32,
    pub void_flatness_1_12k: f32,
    pub void_6_12k_dbfs: f32,
    pub piriform_dip_4p3_5p2k_db: f32,
    pub cycle_void_var_ratio: f32,
}}

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct CompiledPmsProfile {{
    pub name: &'static str,
    pub family_hint: &'static str,
    pub source_wav: &'static str,
    pub sample_rate_hz: u32,
    pub duration_s: f32,
    pub f0_median_hz: f32,
    pub harmonic_centroid_hz: f32,
    pub even_odd_ratio: f32,
    pub dx_kurtosis: f32,
    pub even_harmonic_flare: f32,
    pub pitch_jitter_cents: f32,
    pub quarantine_clean: bool,
    pub air_silk: AirSilkProfile,
    pub modal_poles: &'static [ModalPole],
    pub body_eq: &'static [ModalPole],
}}

static {ident}_MODAL_POLES: [ModalPole; {len(report["modal_poles"])}] = [
{modes_rs}
];

static {ident}_BODY_EQ: [ModalPole; {len(report["body_eq"])}] = [
{body_rs}
];

pub const {const_name}: CompiledPmsProfile = CompiledPmsProfile {{
    name: "{lower_ident}",
    family_hint: "{family_hint}",
    source_wav: "{source_name}",
    sample_rate_hz: {int(src["sr"])}_u32,
    duration_s: {_fmt_f32(float(src["duration_s"]))},
    f0_median_hz: {_fmt_f32(float(phys["f0_median_hz"]))},
    harmonic_centroid_hz: {_fmt_f32(float(phys["harmonic_centroid_hz"]))},
    even_odd_ratio: {_fmt_f32(float(phys["even_odd_ratio"]))},
    dx_kurtosis: {_fmt_f32(float(phys["dx_kurtosis"]))},
    even_harmonic_flare: {_fmt_f32(float(phys["even_harmonic_flare"]))},
    pitch_jitter_cents: {_fmt_f32(float(phys["pitch_jitter_cents"]))},
    quarantine_clean: {q_clean},
    air_silk: AirSilkProfile {{
        lp_cutoff_hz: {_fmt_f32(float(air["lp_cutoff_hz"]))},
        gain: {_fmt_f32(float(air["gain"]))},
        void_tilt_db_per_oct: {_fmt_f32(float(air["void_tilt_db_per_oct"]))},
        void_flatness_1_12k: {_fmt_f32(float(air["void_flatness_1_12k"]))},
        void_6_12k_dbfs: {_fmt_f32(float(air["void_6_12k_dbfs"]))},
        piriform_dip_4p3_5p2k_db: {_fmt_f32(float(air["piriform_dip_4p3_5p2k_db"]))},
        cycle_void_var_ratio: {_fmt_f32(float(air["cycle_void_var_ratio"]))},
    }},
    modal_poles: &{ident}_MODAL_POLES,
    body_eq: &{ident}_BODY_EQ,
}};

#[cfg(test)]
mod tests {{
    use super::*;

    #[test]
    fn profile_invariants_hold() {{
        let p = &{const_name};
        let nyq_safe = 0.45_f32 * p.sample_rate_hz as f32;
        assert!(p.sample_rate_hz > 0);
        assert!(p.f0_median_hz.is_finite() && p.f0_median_hz >= 0.0);
        assert!(p.even_harmonic_flare.is_finite() && p.even_harmonic_flare >= 0.0);
        assert!(p.pitch_jitter_cents.is_finite() && p.pitch_jitter_cents >= 0.0);
        assert!(p.air_silk.lp_cutoff_hz.is_finite() && p.air_silk.lp_cutoff_hz > 0.0 && p.air_silk.lp_cutoff_hz < nyq_safe);
        assert!(p.air_silk.gain.is_finite() && p.air_silk.gain >= 0.0);
        assert!(!p.modal_poles.is_empty());
        assert!(!p.body_eq.is_empty());
        for m in p.modal_poles.iter().chain(p.body_eq.iter()) {{
            assert!(m.freq_hz.is_finite() && m.freq_hz > 0.0 && m.freq_hz < nyq_safe);
            assert!(m.q_factor.is_finite() && m.q_factor > 0.0);
            assert!(m.gain_db.is_finite() && m.gain_db.abs() <= 4.0);
        }}
    }}
}}
"""


def compile_audio_to_pms(
    wav_path: PathLike,
    *,
    name: Optional[str] = None,
    out_rs: Optional[PathLike] = None,
    out_json: Optional[PathLike] = None,
    max_modes: int = DEFAULT_MAX_MODES,
) -> Tuple[Dict[str, Any], str]:
    """Analyze a WAV file and optionally emit Rust source and JSON diagnostics."""
    report = analyze_wav_to_profile(wav_path, name=name, max_modes=max_modes)
    rust_src = emit_rust_profile(report)
    if out_rs is not None:
        rs_path = Path(out_rs)
        rs_path.parent.mkdir(parents=True, exist_ok=True)
        rs_path.write_text(rust_src, encoding="utf-8")
    if out_json is not None:
        json_path = Path(out_json)
        json_path.parent.mkdir(parents=True, exist_ok=True)
        json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report, rust_src


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="audio_to_pms",
        description="Audio-to-PMS Inverse-Physics Compiler v1",
    )
    sub = parser.add_subparsers(dest="command", required=True)
    p_comp = sub.add_parser("compile", help="Compile an acoustic WAV into a pure-Rust PMS profile + JSON report.")
    p_comp.add_argument("wav", type=Path, help="Input dry 1-10 s acoustic WAV file")
    p_comp.add_argument("--name", default=None, help="Preset identifier (defaults to WAV stem)")
    p_comp.add_argument("--out-rs", type=Path, default=None, help="Output Rust source path")
    p_comp.add_argument("--out-json", type=Path, default=None, help="Output JSON diagnostic report path")
    p_comp.add_argument("--max-modes", type=int, default=DEFAULT_MAX_MODES, help="Max resonant modal poles (default: 6)")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _build_parser().parse_args(argv)
    if args.command == "compile":
        report, rust_src = compile_audio_to_pms(
            args.wav,
            name=args.name,
            out_rs=args.out_rs,
            out_json=args.out_json,
            max_modes=max(1, min(12, int(args.max_modes))),
        )
        if args.out_rs is None and args.out_json is None:
            print(rust_src)
        else:
            print(
                f"compiled {report['name']} ({report['family_hint']}) "
                f"f0={report['physics']['f0_median_hz']:.1f}Hz "
                f"modes={len(report['modal_poles'])} "
                f"quarantine={report['quarantine']['verdict']}"
            )
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
