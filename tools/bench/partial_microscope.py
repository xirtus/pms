#!/usr/bin/env python3
"""Partial-Level, Phase, Attack-Stagger & Physical Identifiability Microscope for xirtus/pms.

Dissects any (real_wav, pms_wav) pair — and by default all 6 Wave 3 flagship demos in
out/pms_demos/ — exposing fine acoustic, phase, nonlinear-excitation, and transient defects
that 48-band frame-averaged mel_autopsy.py conceals:

  1. Per-Partial Harmonic Error Matrix (H1..H16):
       - Mean signed bias (PMS - Real, dB) & MAE (dB) per harmonic H1..H16
       - Odd/Even conical balance & formant centroid shift
       - Dynamic-Slope Elasticity d(H_k)/d(L_RMS) (dB/dB) in Real vs. PMS
  2. Waveform & Phase Forensics:
       - Crest factor (dB), skewness, excess kurtosis, pos/neg peak asymmetry
       - Inter-partial Phase-Locking Value PLV(H2..H10) on sustained notes
       - Unwrapped harmonic group-delay spread & phase-dispersion error
  3. 0-60 ms Attack Harmonic-Stagger Microscope (2 ms step):
       - Exact t_50% (-6 dB vs local sustain) and t_peak for H1, H2, H3, H5, H8
       - Harmonic stagger deltas & 0-20 ms transient spectral flatness (SFM_0_20ms)
  4. Physical Identifiability Ceiling Analysis (0.20 dB vs 0.02 dB):
       - Monte-Carlo same-distribution independent-noise-seed floor (exact stochastic ceiling)
       - Sub-frame timing jitter floor (0.5 ms / 2.0 ms) & >9 Hz stochastic variance floor
       - Direct comparison against tools/bench/floor.json human repeat-take variance
  5. Dedicated Human-Ear Forensic Probes (auto-run on matching flagship demos):
       - Probe A (alto_sax_iowa_a4): Why 1.88 dB mel still sounds like a different tone
       - Probe B (tenor_sax_jazz): Comb-notched non-harmonic narrowband "synth flute" whistle detector
       - Probe C (trumpet_taps): Sample/5ms/event forensics of the t = 3.5..4.6 s glitch

Usage:
  uv run --with numpy --with scipy python3 tools/bench/partial_microscope.py
  uv run --with numpy --with scipy python3 tools/bench/partial_microscope.py --demo alto_sax_iowa_a4
  uv run --with numpy --with scipy python3 tools/bench/partial_microscope.py \\
      --real path/to/real.wav --pms path/to/pms.wav --midi-lo 48 --midi-hi 88
  uv run --with numpy --with scipy python3 tools/bench/partial_microscope.py --json /tmp/microscope.json
"""

import argparse
import json
import math
import os
import sys
from pathlib import Path

import numpy as np
from scipy.ndimage import median_filter
from scipy.signal import butter, sosfiltfilt

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
sys.path.insert(0, SCRIPT_DIR)

import bench as B  # noqa: E402
import duplicate_cc0_solo as D  # noqa: E402
from uncanny_gate import detect_attack_clicks  # noqa: E402

FS = B.FS  # 48000
MAX_H = 16
ATK_HARMONICS = (1, 2, 3, 5, 8)
FLAGSHIP_DEMOS = (
    "trumpet_iowa_a4",
    "trumpet_jazz",
    "trumpet_taps",
    "tenor_sax_jazz",
    "alto_sax_iowa_a4",
    "violin_bach",
)


def to_mono_safe(audio: np.ndarray) -> tuple[np.ndarray, float, float]:
    """Return (mono_for_analysis, lr_corr, ms_ratio_db).

    If L/R are anti-correlated (lr_corr < 0.2, e.g. outdoor stereo trumpet_taps),
    select the higher-energy single channel to prevent artificial comb cancellation
    during mono partial/phase inspection.
    """
    if audio.ndim == 1 or audio.shape[1] == 1:
        x = audio.reshape(-1).astype(np.float64)
        return x, 1.0, 200.0
    l = audio[:, 0].astype(np.float64)
    r = audio[:, 1].astype(np.float64)
    nl = float(np.linalg.norm(l))
    nr = float(np.linalg.norm(r))
    lr_corr = float(np.dot(l, r) / max(nl * nr, 1e-18))
    mid = 0.5 * (l + r)
    side = 0.5 * (l - r)
    ms_db = 20.0 * math.log10(max(float(np.linalg.norm(mid)), 1e-12) / max(float(np.linalg.norm(side)), 1e-12))
    if lr_corr < 0.2:
        mono = l if nl >= nr else r
    else:
        mono = mid
    return mono, lr_corr, ms_db


def zero_phase_rfft(frames: np.ndarray, win: np.ndarray, n_fft: int) -> np.ndarray:
    """Compute window-centered (zero linear phase at frame center) rfft of frames."""
    n_frames, n_win = frames.shape
    xw = frames * win[None, :]
    buf = np.zeros((n_frames, n_fft), dtype=np.float64)
    half = n_win // 2
    buf[:, : n_win - half] = xw[:, half:]
    buf[:, n_fft - half :] = xw[:, :half]
    scale = 2.0 / max(float(np.sum(win)), 1e-12)
    return np.fft.rfft(buf, axis=1) * scale


def track_f0_yin(x_mono: np.ndarray, midi_lo: int, midi_hi: int, hop: int = 480, win: int = 2048) -> tuple[np.ndarray, np.ndarray]:
    """Track per-frame f0 (Hz) and YIN CMNDF minimum aligned with bench.melgram frames."""
    n_frames = max(0, (len(x_mono) - win) // hop + 1)
    f0 = np.zeros(n_frames, dtype=np.float64)
    cmndf = np.ones(n_frames, dtype=np.float64)
    f_lo = D.midi_to_hz(midi_lo - 2)
    f_hi = D.midi_to_hz(midi_hi + 2)
    tau_min = max(16, int(FS / f_hi))
    tau_max = min(win // 2 - 2, int(FS / f_lo))
    if tau_max <= tau_min + 2:
        return f0, cmndf

    # Vectorized autocorrelation via FFT per frame for speed and accuracy
    n_fft = 1 << int(math.ceil(math.log2(2 * win)))
    for i in range(n_frames):
        seg = x_mono[i * hop : i * hop + win]
        if float(np.sqrt(np.mean(seg * seg))) < 1e-4:
            continue
        seg = seg - np.mean(seg)
        # YIN difference function d(tau) = sum_{j=0}^{W-1} (x[j] - x[j+tau])^2
        w_half = win // 2
        x0 = seg[:w_half]
        csum = np.concatenate(([0.0], np.cumsum(seg * seg)))
        e0 = float(csum[w_half])
        et = csum[w_half : w_half + tau_max + 1] - csum[: tau_max + 1]
        # Cross-correlation via rfft
        X_full = np.fft.rfft(seg, n=n_fft)
        X_half = np.fft.rfft(x0, n=n_fft)
        r_tau = np.fft.irfft(X_full * np.conj(X_half), n=n_fft)[: tau_max + 1]
        d = np.maximum(e0 + et - 2.0 * r_tau, 0.0)
        d[0] = 0.0
        # Cumulative mean normalized difference
        cm = np.ones(tau_max + 1, dtype=np.float64)
        running = np.cumsum(d[1:])
        idx = np.arange(1, tau_max + 1, dtype=np.float64)
        cm[1:] = np.where(running > 1e-18, d[1:] * idx / np.maximum(running, 1e-18), 1.0)
        sl = cm[tau_min : tau_max + 1]
        # Prefer first local dip below 0.15, else global min
        best_rel = None
        for j in range(1, len(sl) - 1):
            if sl[j] < 0.15 and sl[j] <= sl[j - 1] and sl[j] <= sl[j + 1]:
                best_rel = j
                break
        if best_rel is None:
            best_rel = int(np.argmin(sl))
        tau = tau_min + best_rel
        # Parabolic refinement
        if 1 <= tau < tau_max:
            y0, y1, y2 = cm[tau - 1], cm[tau], cm[tau + 1]
            denom = y0 - 2.0 * y1 + y2
            delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
            delta = float(np.clip(delta, -0.5, 0.5))
            tau_ref = tau + delta
        else:
            tau_ref = float(tau)
        f0[i] = FS / tau_ref
        cmndf[i] = float(cm[tau])
    return f0, cmndf


def extract_harmonics_matrix(
    x_mono: np.ndarray,
    f0_arr: np.ndarray,
    hop: int = 480,
    n_win: int = 2048,
    n_fft: int = 8192,
    max_h: int = MAX_H,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Extract per-frame complex harmonic phasors (amp_db, phase_rad, spec_mag) for H1..Hmax."""
    n_frames = min(len(f0_arr), max(0, (len(x_mono) - n_win) // hop + 1))
    idx = np.arange(n_win)[None, :] + hop * np.arange(n_frames)[:, None]
    frames = x_mono[idx]
    win = np.hanning(n_win)
    X = zero_phase_rfft(frames, win, n_fft)
    mag = np.abs(X)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / FS)
    df = FS / n_fft

    h_db = np.full((n_frames, max_h), np.nan, dtype=np.float64)
    h_phi = np.full((n_frames, max_h), np.nan, dtype=np.float64)
    frame_rms_db = 20.0 * np.log10(np.maximum(np.sqrt(np.mean(frames * frames, axis=1)), 1e-12))

    for t in range(n_frames):
        f0 = f0_arr[t]
        if f0 <= 25.0:
            continue
        for k in range(1, max_h + 1):
            fk = k * f0
            if fk >= 0.45 * FS:
                break
            bw = max(0.03 * fk, 16.0)
            b0 = max(1, int(math.floor((fk - bw) / df)))
            b1 = min(mag.shape[1] - 2, int(math.ceil((fk + bw) / df)))
            if b1 <= b0:
                continue
            loc = b0 + int(np.argmax(mag[t, b0 : b1 + 1]))
            # Parabolic magnitude refinement in log-amplitude
            y0 = math.log(max(mag[t, loc - 1], 1e-15))
            y1 = math.log(max(mag[t, loc], 1e-15))
            y2 = math.log(max(mag[t, loc + 1], 1e-15))
            denom = y0 - 2.0 * y1 + y2
            if abs(denom) > 1e-12 and denom < 0.0:
                delta = float(np.clip(0.5 * (y0 - y2) / denom, -0.5, 0.5))
                peak_log = y1 - 0.25 * (y0 - y2) * delta
                amp = math.exp(peak_log)
            else:
                amp = float(mag[t, loc])
            h_db[t, k - 1] = 20.0 * math.log10(max(amp, 1e-12))
            h_phi[t, k - 1] = float(np.angle(X[t, loc]))
    return h_db, h_phi, frame_rms_db


def find_sustained_segments(active_mask: np.ndarray, f0: np.ndarray, cmndf: np.ndarray, min_frames: int = 20) -> list[tuple[int, int]]:
    """Find contiguous pitch-stable voiced segments (>= min_frames * 10 ms)."""
    n = len(f0)
    voiced = active_mask[:n] & (f0 > 30.0) & (cmndf < 0.22)
    segs = []
    i = 0
    while i < n:
        if not voiced[i]:
            i += 1
            continue
        j = i + 1
        while j < n and voiced[j]:
            # Break segment on note pitch jump > 80 cents
            if abs(1200.0 * math.log2(max(f0[j], 1.0) / max(f0[j - 1], 1.0))) > 80.0:
                break
            j += 1
        if j - i >= min_frames:
            segs.append((i, j))
        i = j
    return segs


def compute_plv_and_group_delay(
    h_phi_real: np.ndarray,
    h_phi_pms: np.ndarray,
    f0_real: np.ndarray,
    segs: list[tuple[int, int]],
    max_k: int = 10,
) -> dict:
    """Compute PLV(H2..H10) and unwrapped inter-harmonic group-delay spread/error on longest steady note."""
    if not segs:
        return {"longest_note_s": 0.0, "plv_real": [], "plv_pms": [], "gd_spread_real_ms": float("nan"), "gd_spread_pms_ms": float("nan"), "gd_mae_ms": float("nan"), "phase_disp_err_rad": float("nan")}

    # Pick longest segment and trim 60 ms onset / 40 ms release
    s0, s1 = max(segs, key=lambda ab: ab[1] - ab[0])
    t0 = min(s0 + 6, s1 - 5)
    t1 = max(s1 - 4, t0 + 5)
    f0_med = float(np.median(f0_real[t0:t1]))

    def _stats(h_phi):
        plv = []
        mean_psi = []
        for k in range(2, max_k + 1):
            p1 = h_phi[t0:t1, 0]
            pk = h_phi[t0:t1, k - 1]
            ok = np.isfinite(p1) & np.isfinite(pk)
            if np.sum(ok) < 5:
                plv.append(float("nan"))
                mean_psi.append(float("nan"))
                continue
            psi = pk[ok] - k * p1[ok]
            z = np.mean(np.exp(1j * psi))
            plv.append(float(np.abs(z)))
            mean_psi.append(float(np.angle(z)))
        # Group delay tau_g(k) = -wrap(psi_{k+1} - psi_k) / (2*pi*f0) for k=1..max_k-1 (psi_1 = 0)
        psi_full = [0.0] + mean_psi
        gds = []
        for k in range(len(psi_full) - 1):
            if np.isfinite(psi_full[k]) and np.isfinite(psi_full[k + 1]):
                dpsi = math.atan2(math.sin(psi_full[k + 1] - psi_full[k]), math.cos(psi_full[k + 1] - psi_full[k]))
                gds.append(-dpsi / (2.0 * math.pi * f0_med) * 1000.0)
            else:
                gds.append(float("nan"))
        valid_gds = [g for g in gds if np.isfinite(g)]
        gd_spread = float(np.std(valid_gds)) if len(valid_gds) >= 2 else float("nan")
        return plv, mean_psi, gds, gd_spread

    plv_r, psi_r, gd_r, gds_r = _stats(h_phi_real)
    plv_p, psi_p, gd_p, gds_p = _stats(h_phi_pms)

    gd_errs = [abs(a - b) for a, b in zip(gd_r, gd_p) if np.isfinite(a) and np.isfinite(b)]
    phi_errs = [
        abs(math.atan2(math.sin(b - a), math.cos(b - a)))
        for a, b in zip(psi_r, psi_p)
        if np.isfinite(a) and np.isfinite(b)
    ]
    return {
        "longest_note_s": round((s1 - s0) * 0.01, 2),
        "longest_note_f0_hz": round(f0_med, 1),
        "plv_real": [round(x, 3) if np.isfinite(x) else None for x in plv_r],
        "plv_pms": [round(x, 3) if np.isfinite(x) else None for x in plv_p],
        "plv_h2_5_real": round(float(np.nanmean(plv_r[:4])), 3),
        "plv_h2_5_pms": round(float(np.nanmean(plv_p[:4])), 3),
        "plv_h6_10_real": round(float(np.nanmean(plv_r[4:9])), 3),
        "plv_h6_10_pms": round(float(np.nanmean(plv_p[4:9])), 3),
        "gd_spread_real_ms": round(gds_r, 3) if np.isfinite(gds_r) else None,
        "gd_spread_pms_ms": round(gds_p, 3) if np.isfinite(gds_p) else None,
        "gd_mae_ms": round(float(np.mean(gd_errs)), 3) if gd_errs else None,
        "phase_disp_err_rad": round(float(np.mean(phi_errs)), 3) if phi_errs else None,
    }


def waveform_stats(x: np.ndarray, active_mask: np.ndarray, hop: int = 480) -> dict:
    """Compute crest factor (dB), skewness, excess kurtosis, and pos/neg peak ratio on active frames."""
    chunks = []
    crests = []
    for i in range(len(active_mask)):
        if not active_mask[i]:
            continue
        s0 = i * hop
        s1 = min(len(x), s0 + 2048)
        if s1 - s0 < 1024:
            continue
        seg = x[s0:s1]
        rms = float(np.sqrt(np.mean(seg * seg)))
        if rms < 1e-4:
            continue
        pk = float(np.max(np.abs(seg)))
        crests.append(20.0 * math.log10(pk / rms))
        chunks.append(seg / rms)
    if not chunks:
        return {"crest_db": float("nan"), "skew": float("nan"), "kurt": float("nan"), "peak_asym_db": float("nan")}
    y = np.concatenate(chunks)
    y = y - np.mean(y)
    std = float(np.std(y))
    skew = float(np.mean((y / std) ** 3)) if std > 1e-12 else 0.0
    kurt = float(np.mean((y / std) ** 4) - 3.0) if std > 1e-12 else 0.0
    p_pos = float(np.percentile(y, 99.5))
    p_neg = float(abs(np.percentile(y, 0.5)))
    asym = 20.0 * math.log10(max(p_pos, 1e-9) / max(p_neg, 1e-9))
    return {
        "crest_db": round(float(np.median(crests)), 2),
        "skew": round(skew, 3),
        "kurt": round(kurt, 3),
        "peak_asym_db": round(asym, 2),
    }


def parse_detached_onsets(events_path: str | None, real_mono: np.ndarray, active_mask: np.ndarray, f0_real: np.ndarray) -> list[tuple[float, float]]:
    """Return list of (note_on_sec, f0_hz) for detached note starts."""
    onsets = []
    if events_path and os.path.isfile(events_path):
        last_off = -1.0
        note_active = False
        with open(events_path, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.strip().split()
                if len(parts) < 3:
                    continue
                try:
                    t = float(parts[0])
                except ValueError:
                    continue
                cmd = parts[1]
                if cmd == "on":
                    midi = int(float(parts[2]))
                    if (not note_active) and (last_off < 0 or (t - last_off) >= 0.03):
                        onsets.append((t, D.midi_to_hz(midi)))
                    note_active = True
                elif cmd == "off":
                    note_active = False
                    last_off = t
    if not onsets:
        # Energy onset fallback from active_mask transitions
        for i in range(len(active_mask)):
            if active_mask[i] and (i == 0 or not np.any(active_mask[max(0, i - 5) : i])):
                f_loc = f0_real[i : min(len(f0_real), i + 12)]
                f_pos = f_loc[f_loc > 30.0]
                if len(f_pos) > 0:
                    onsets.append((i * 0.01, float(np.median(f_pos))))
    return onsets


def attack_stagger_microscope(
    real_mono: np.ndarray,
    pms_mono: np.ndarray,
    onsets: list[tuple[float, float]],
) -> dict:
    """2 ms-step 0-60 ms harmonic-stagger microscope for H1, H2, H3, H5, H8 and SFM_0_20ms."""
    hop = 96   # 2.0 ms at 48 kHz
    win = 512  # 10.67 ms Hann
    n_fft = 4096
    df = FS / n_fft
    w = np.hanning(win)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / FS)
    sfm_band = (freqs >= 1000.0) & (freqs <= 8000.0)

    def _trace_signal(sig: np.ndarray, t_anchor: float, f0: float):
        # Find local sustain RMS in [t_anchor + 50ms, t_anchor + 150ms]
        s_sus0 = int(round((t_anchor + 0.050) * FS))
        s_sus1 = min(len(sig), int(round((t_anchor + 0.150) * FS)))
        if s_sus1 <= s_sus0 + 512:
            return None
        sus_rms = float(np.sqrt(np.mean(sig[s_sus0:s_sus1] ** 2)))
        if sus_rms < 1e-4:
            return None

        # Refine acoustic onset t0: first 2 ms frame in [t_anchor - 15ms, t_anchor + 60ms] crossing 12% of sus_rms
        t_start = max(0.0, t_anchor - 0.015)
        t_end = min(len(sig) / FS - 0.08, t_anchor + 0.060)
        t0 = t_anchor
        found = False
        for k in range(int((t_end - t_start) / 0.002)):
            tc = t_start + k * 0.002
            i0 = int(round(tc * FS))
            seg = sig[i0 : i0 + 240]
            if len(seg) == 240 and float(np.sqrt(np.mean(seg * seg))) >= 0.12 * sus_rms:
                t0 = tc
                found = True
                break
        if not found:
            t0 = t_anchor

        # Sample 31 steps from 0..60 ms + sustain anchor at 60..120 ms (30 steps)
        n_steps = 61  # 0..120 ms at 2 ms step
        i_base = int(round(t0 * FS))
        if i_base + (n_steps - 1) * hop + win > len(sig):
            return None
        frames = np.stack([sig[i_base + k * hop : i_base + k * hop + win] for k in range(n_steps)], axis=0)
        X = np.abs(np.fft.rfft(frames * w[None, :], n=n_fft, axis=1)) * (2.0 / np.sum(w))
        pwr = X * X

        # SFM in 0..20 ms (first 10 steps) over 1..8 kHz
        p_atk = np.maximum(pwr[:10, sfm_band], 1e-18)
        sfm_0_20 = float(np.mean(np.exp(np.mean(np.log(p_atk), axis=1)) / np.mean(p_atk, axis=1)))
        cent_0_20 = float(np.mean(np.sum(pwr[:10] * freqs[None, :], axis=1) / np.maximum(np.sum(pwr[:10], axis=1), 1e-18)))

        t50 = {}
        tpeak = {}
        for h in ATK_HARMONICS:
            fk = h * f0
            if fk >= 0.45 * FS:
                continue
            bw = max(0.045 * fk, 35.0)
            b0 = max(1, int((fk - bw) / df))
            b1 = min(X.shape[1] - 1, int((fk + bw) / df))
            env = np.max(X[:, b0 : b1 + 1], axis=1)
            env_db = 20.0 * np.log10(np.maximum(env, 1e-12))
            sus_ref = float(np.median(env_db[25:55]))  # 50..110 ms sustain
            # t_50% (-6 dB below sustain) within 0..60 ms (steps 0..30)
            atk_db = env_db[:31]
            cross = np.flatnonzero(atk_db >= sus_ref - 6.0)
            t50[h] = float(cross[0] * 2.0) if len(cross) > 0 else 60.0
            tpeak[h] = float(int(np.argmax(atk_db)) * 2.0)

        # Dead lag at note_on: RMS in [t_anchor, t_anchor + 20ms]
        ia0 = max(0, int(round(t_anchor * FS)))
        ia1 = min(len(sig), ia0 + int(round(0.020 * FS)))
        dead_rms_db = 20.0 * math.log10(max(float(np.sqrt(np.mean(sig[ia0:ia1] ** 2))), 1e-12))
        return {"t0": t0, "t50": t50, "tpeak": tpeak, "sfm_0_20": sfm_0_20, "cent_0_20": cent_0_20, "dead_rms_db": dead_rms_db}

    recs_r, recs_p, lags = [], [], []
    for t_on, f0 in onsets[:20]:
        rr = _trace_signal(real_mono, t_on, f0)
        pp = _trace_signal(pms_mono, t_on, f0)
        if rr is not None and pp is not None:
            recs_r.append(rr)
            recs_p.append(pp)
            lags.append((pp["t0"] - rr["t0"]) * 1000.0)

    if not recs_r:
        return {"n_notes": 0}

    def _agg(recs):
        out_t50 = {}
        out_tpk = {}
        for h in ATK_HARMONICS:
            v50 = [r["t50"][h] for r in recs if h in r["t50"]]
            vpk = [r["tpeak"][h] for r in recs if h in r["tpeak"]]
            out_t50[f"H{h}"] = round(float(np.median(v50)), 1) if v50 else None
            out_tpk[f"H{h}"] = round(float(np.median(vpk)), 1) if vpk else None
        return {
            "t50_ms": out_t50,
            "tpeak_ms": out_tpk,
            "sfm_0_20ms": round(float(np.median([r["sfm_0_20"] for r in recs])), 4),
            "cent_0_20ms_hz": round(float(np.median([r["cent_0_20"] for r in recs])), 1),
            "dead_0_20ms_dbfs": round(float(np.median([r["dead_rms_db"] for r in recs])), 1),
        }

    ar = _agg(recs_r)
    ap = _agg(recs_p)
    return {
        "n_notes": len(recs_r),
        "onset_lag_med_ms": round(float(np.median(lags)), 1),
        "real": ar,
        "pms": ap,
        "stagger_h2_minus_h1_real_ms": round((ar["t50_ms"]["H2"] or 0) - (ar["t50_ms"]["H1"] or 0), 1),
        "stagger_h2_minus_h1_pms_ms": round((ap["t50_ms"]["H2"] or 0) - (ap["t50_ms"]["H1"] or 0), 1),
        "stagger_h8_minus_h1_real_ms": round((ar["t50_ms"]["H8"] or 0) - (ar["t50_ms"]["H1"] or 0), 1),
        "stagger_h8_minus_h1_pms_ms": round((ap["t50_ms"]["H8"] or 0) - (ap["t50_ms"]["H1"] or 0), 1),
    }


def identifiability_ceiling_analysis(
    real_norm: np.ndarray,
    real_mono: np.ndarray,
    f0_real: np.ndarray,
    active_mask: np.ndarray,
    n_mc: int = 6,
) -> dict:
    """Quantify the exact irreducible stochastic & framing identifiability ceiling in active_log_mel_db.

    1. Same-Distribution Stochastic Turbulence Seed Floor:
       Splits each 2048-sample Hann STFT frame of Real into deterministic harmonic bins
       (|f - k*f0| <= max(0.32*f0, 22 Hz)) and stochastic residual bins. Randomizes ONLY the
       phases of the stochastic residual bins across K=6 independent seeds (preserving the EXACT
       real time-varying noise PSD and EXACT deterministic harmonics), ISTFTs back to audio, and
       computes active_log_mel_db(real, real_new_noise_seed).
    2. Sub-Frame Alignment Sensitivity Floor: 0.5 ms and 2.0 ms pure shifts of Real vs Real.
    3. >9 Hz Fast-Modulation Temporal Ceiling: 9 Hz lowpass-filtered Real melgram vs Real.
    """
    M = B.melgram(real_norm)
    n = min(len(M), len(active_mask), len(f0_real))
    M = M[:n]
    am = np.asarray(active_mask[:n], dtype=bool)
    f0 = f0_real[:n]
    M_act = M[am]
    pk = float(M_act.max())
    fl = pk - 65.0
    bands = M_act.max(axis=0) > fl + 6.0
    M_c = np.maximum(M_act, fl)[:, bands]

    # 1. Same-distribution independent-noise-seed floor via overlap-add STFT phase randomization
    win_len = 2048
    hop = 512  # 75% COLA overlap for clean Hann ISTFT
    win = np.hanning(win_len)
    n_sig = len(real_mono)
    n_stft = max(1, (n_sig - win_len) // hop + 1)
    idx = np.arange(win_len)[None, :] + hop * np.arange(n_stft)[:, None]
    frames = real_mono[idx] * win[None, :]
    X = np.fft.rfft(frames, axis=1)
    freqs = np.fft.rfftfreq(win_len, 1.0 / FS)
    # Build harmonic mask per STFT frame (interpolated from 10 ms f0)
    t_stft = (np.arange(n_stft) * hop + win_len // 2) / FS
    t_f0 = (np.arange(len(f0)) * 480 + 1024) / FS
    f0_stft = np.interp(t_stft, t_f0, f0, left=0.0, right=0.0)
    harm_mask = np.zeros_like(X, dtype=bool)
    for i in range(n_stft):
        fi = f0_stft[i]
        if fi < 30.0:
            continue
        kmax = int(0.48 * FS / fi)
        bw = max(0.28 * fi, 24.0)
        for k in range(1, min(kmax, 36) + 1):
            fk = k * fi
            b0 = max(0, int((fk - bw) / (FS / win_len)))
            b1 = min(X.shape[1] - 1, int((fk + bw) / (FS / win_len)))
            harm_mask[i, b0 : b1 + 1] = True

    X_harm = np.where(harm_mask, X, 0.0)
    X_noise_mag = np.where(harm_mask, 0.0, np.abs(X))
    # Energy share of stochastic residual
    e_tot = float(np.sum(np.abs(X) ** 2))
    e_noise = float(np.sum(X_noise_mag ** 2))
    noise_energy_pct = 100.0 * e_noise / max(e_tot, 1e-18)

    # Synthesize real-reference mono baseline and K independent noise-seed realizations
    def _istft(S):
        y = np.zeros(n_sig, dtype=np.float64)
        wsum = np.zeros(n_sig, dtype=np.float64)
        x_f = np.fft.irfft(S, n=win_len, axis=1) * win[None, :]
        w2 = win * win
        for i in range(n_stft):
            s0 = i * hop
            y[s0 : s0 + win_len] += x_f[i]
            wsum[s0 : s0 + win_len] += w2
        return np.where(wsum > 1e-8, y / np.maximum(wsum, 1e-8), 0.0)

    y_ref = _istft(X)
    M_ref = B.melgram(y_ref)[:n]
    M_ref_c = np.maximum(M_ref[am], fl)[:, bands]
    rng = np.random.default_rng(2026)
    mc_scores = []
    for _ in range(n_mc):
        rand_phi = np.exp(1j * rng.uniform(-math.pi, math.pi, size=X.shape))
        y_mc = _istft(X_harm + X_noise_mag * rand_phi)
        M_mc = B.melgram(y_mc)[:n]
        M_mc_c = np.maximum(M_mc[am], fl)[:, bands]
        mc_scores.append(float(np.mean(np.abs(M_ref_c - M_mc_c))))
    stoch_seed_floor_db = float(np.mean(mc_scores))

    # 2. Sub-frame timing shift sensitivity floor
    def _shift_db(ms: float) -> float:
        s = int(round(ms * FS / 1000.0))
        sh = np.zeros_like(real_norm)
        if s > 0:
            sh[s:] = real_norm[:-s]
        else:
            sh[:] = real_norm
        M_s = B.melgram(sh)[:n]
        return float(np.mean(np.abs(M_c - np.maximum(M_s[am], fl)[:, bands])))

    jitter_0_5ms_db = _shift_db(0.5)
    jitter_2_0ms_db = _shift_db(2.0)

    # 3. >9 Hz temporal smoothing ceiling on real melgram (smooth trajectory oracle)
    if len(M) >= 30:
        sos = butter(3, 9.0 / 50.0, btype="low", output="sos")  # 100 Hz mel frame rate
        M_lp9 = sosfiltfilt(sos, np.maximum(M, fl), axis=0)
        gt9hz_floor_db = float(np.mean(np.abs(M_c - np.maximum(M_lp9[am], fl)[:, bands])))
    else:
        gt9hz_floor_db = float("nan")

    # 4. Deterministic harmonic-only ceiling (if harmonics exact, noise zeroed)
    y_harm_only = _istft(X_harm)
    M_honly = B.melgram(y_harm_only)[:n]
    harm_only_err_db = float(np.mean(np.abs(M_ref_c - np.maximum(M_honly[am], fl)[:, bands])))

    return {
        "noise_energy_pct": round(noise_energy_pct, 2),
        "stoch_seed_floor_db": round(stoch_seed_floor_db, 3),
        "jitter_0_5ms_db": round(jitter_0_5ms_db, 3),
        "jitter_2_0ms_db": round(jitter_2_0ms_db, 3),
        "gt9hz_temporal_floor_db": round(gt9hz_floor_db, 3) if np.isfinite(gt9hz_floor_db) else None,
        "harm_only_no_noise_err_db": round(harm_only_err_db, 3),
    }


def probe_alto_sax_timbre(
    real_mono: np.ndarray,
    pms_mono: np.ndarray,
    f0_real: np.ndarray,
    active_mask: np.ndarray,
    h_db_r: np.ndarray,
    h_db_p: np.ndarray,
) -> dict:
    """Dedicated Probe A: Why alto_sax_iowa_a4 at 1.88 dB mel still sounds like a very different tone."""
    n = min(len(active_mask), len(f0_real), len(h_db_r), len(h_db_p))
    v = active_mask[:n] & (f0_real[:n] > 30.0)
    # Per-harmonic median levels relative to H1
    hr = np.nanmedian(h_db_r[v], axis=0)
    hp = np.nanmedian(h_db_p[v], axis=0)
    hr_rel = hr - hr[0]
    hp_rel = hp - hp[0]
    diff = hp - hr

    # Odd vs even conical balance (H1..H12)
    odd_idx = [0, 2, 4, 6, 8, 10]
    even_idx = [1, 3, 5, 7, 9, 11]
    even_minus_odd_r = float(np.nanmean(hr[even_idx]) - np.nanmean(hr[odd_idx]))
    even_minus_odd_p = float(np.nanmean(hp[even_idx]) - np.nanmean(hp[odd_idx]))

    # Spectral centroid & vibrato-centroid lock (correlation between f0(t) and spectral centroid(t))
    def _vib_cent_corr(sig):
        n_f = n
        idx = np.arange(2048)[None, :] + 480 * np.arange(n_f)[:, None]
        X = np.abs(np.fft.rfft(sig[idx] * np.hanning(2048)[None, :], axis=1)) ** 2
        freqs = np.fft.rfftfreq(2048, 1.0 / FS)
        cent = np.sum(X * freqs[None, :], axis=1) / np.maximum(np.sum(X, axis=1), 1e-18)
        # Bandpass 3-9 Hz on steady middle [0.6s..3.2s]
        s0, s1 = min(60, n_f // 4), min(320, n_f - 20)
        if s1 - s0 < 40:
            return float("nan"), float("nan"), float("nan")
        sos = butter(2, [3.0 / 50.0, 9.0 / 50.0], btype="bandpass", output="sos")
        f_bp = sosfiltfilt(sos, f0_real[s0:s1])
        c_bp = sosfiltfilt(sos, cent[s0:s1])
        r = float(np.corrcoef(f_bp, c_bp)[0, 1]) if np.std(f_bp) > 1e-6 and np.std(c_bp) > 1e-6 else float("nan")
        return float(np.median(cent[s0:s1])), float(np.std(c_bp)), r

    c_r, cstd_r, vcorr_r = _vib_cent_corr(real_mono)
    c_p, cstd_p, vcorr_p = _vib_cent_corr(pms_mono)

    # High-resolution 250 Hz band formant diff (0.25..8 kHz)
    idx = np.arange(2048)[None, :] + 480 * np.flatnonzero(v)[:, None]
    Pr = np.mean(np.abs(np.fft.rfft(real_mono[idx] * np.hanning(2048)[None, :], axis=1)) ** 2, axis=0)
    Pp = np.mean(np.abs(np.fft.rfft(pms_mono[idx] * np.hanning(2048)[None, :], axis=1)) ** 2, axis=0)
    freqs = np.fft.rfftfreq(2048, 1.0 / FS)
    band_diffs = []
    for fc in range(300, 8000, 300):
        m = (freqs >= fc - 150) & (freqs < fc + 150)
        dr = 10.0 * math.log10(max(float(np.mean(Pr[m])), 1e-18))
        dp = 10.0 * math.log10(max(float(np.mean(Pp[m])), 1e-18))
        band_diffs.append((fc, round(dp - dr, 2)))
    worst_bands = sorted(band_diffs, key=lambda x: abs(x[1]), reverse=True)[:8]

    return {
        "h1_h16_rel_real_db": [round(float(x), 2) if np.isfinite(x) else None for x in hr_rel],
        "h1_h16_rel_pms_db": [round(float(x), 2) if np.isfinite(x) else None for x in hp_rel],
        "h1_h16_diff_pms_minus_real_db": [round(float(x), 2) if np.isfinite(x) else None for x in diff],
        "even_minus_odd_real_db": round(even_minus_odd_r, 2),
        "even_minus_odd_pms_db": round(even_minus_odd_p, 2),
        "centroid_real_hz": round(c_r, 1),
        "centroid_pms_hz": round(c_p, 1),
        "vib_cent_std_real_hz": round(cstd_r, 1),
        "vib_cent_std_pms_hz": round(cstd_p, 1),
        "vib_f0_centroid_corr_real": round(vcorr_r, 3) if np.isfinite(vcorr_r) else None,
        "vib_f0_centroid_corr_pms": round(vcorr_p, 3) if np.isfinite(vcorr_p) else None,
        "worst_300hz_bands_db": worst_bands,
    }


def probe_tenor_sax_whistle(
    real_mono: np.ndarray,
    pms_mono: np.ndarray,
    f0_real: np.ndarray,
    f0_pms: np.ndarray,
    active_mask: np.ndarray,
) -> dict:
    """Dedicated Probe B: Comb-notch out all k*f0 harmonics to catch the 'synth flute' background tone."""
    n_win = 2048
    n_fft = 4096
    hop = 480
    n = min(len(active_mask), len(f0_real), len(f0_pms), (len(real_mono) - n_win) // hop + 1)
    idx = np.arange(n_win)[None, :] + hop * np.arange(n)[:, None]
    win = np.hanning(n_win)
    Pr = np.abs(np.fft.rfft(real_mono[idx] * win[None, :], n=n_fft, axis=1)) ** 2
    Pp = np.abs(np.fft.rfft(pms_mono[idx] * win[None, :], n=n_fft, axis=1)) ** 2
    freqs = np.fft.rfftfreq(n_fft, 1.0 / FS)
    df = FS / n_fft

    # Mask out harmonics +-0.26*f0 (or +-22 Hz) on every frame so ONLY non-harmonic background remains
    def _comb_notched_db(P, f0_arr):
        P_nh = np.copy(P)
        valid_mask = np.ones_like(P, dtype=bool)
        for t in range(n):
            f0 = f0_arr[t]
            if f0 < 30.0:
                continue
            bw = max(0.26 * f0, 22.0)
            kmax = int(12000.0 / f0)
            for k in range(1, min(kmax, 60) + 1):
                fk = k * f0
                b0 = max(0, int((fk - bw) / df))
                b1 = min(P.shape[1] - 1, int((fk + bw) / df))
                valid_mask[t, b0 : b1 + 1] = False
        # Replace notched bins with NaN, compute mean non-harmonic PSD over active frames
        act = active_mask[:n]
        P_act = np.where(valid_mask[act], P_nh[act], np.nan)
        with np.errstate(all="ignore"):
            mean_psd = np.nanmedian(P_act, axis=0)
            p90_psd = np.nanpercentile(P_act, 90, axis=0)
        db_med = 10.0 * np.log10(np.maximum(np.nan_to_num(mean_psd, nan=1e-18), 1e-18))
        db_p90 = 10.0 * np.log10(np.maximum(np.nan_to_num(p90_psd, nan=1e-18), 1e-18))
        return db_med, db_p90, valid_mask

    r_med, r_p90, vr = _comb_notched_db(Pr, f0_real)
    p_med, p_p90, vp = _comb_notched_db(Pp, f0_pms)

    # Local prominence above ±300 Hz spectral median (catches narrowband whistle/flute resonances!)
    k_med = int(round(600.0 / df)) | 1
    p_prom = p_med - median_filter(p_med, size=k_med)
    r_prom = r_med - median_filter(r_med, size=k_med)
    excess_prom = p_prom - r_prom
    excess_lvl = p_med - r_med

    # Restrict to 150..8000 Hz (audible flute/whistle range)
    band = (freqs >= 150.0) & (freqs <= 8000.0)
    b_idx = np.flatnonzero(band)

    # Find top distinct narrowband excess peaks (separated by >= 120 Hz)
    score = excess_prom[b_idx] + 0.5 * np.maximum(excess_lvl[b_idx], 0.0)
    order = np.argsort(score)[::-1]
    peaks = []
    for o in order:
        bi = int(b_idx[o])
        fc = float(freqs[bi])
        if any(abs(fc - pk["freq_hz"]) < 140.0 for pk in peaks):
            continue
        # Estimate 3 dB bandwidth around peak on p_med
        pk_val = float(p_med[bi])
        lo = bi
        while lo > 1 and p_med[lo] > pk_val - 3.0 and (bi - lo) * df < 500.0:
            lo -= 1
        hi = bi
        while hi < len(p_med) - 2 and p_med[hi] > pk_val - 3.0 and (hi - bi) * df < 500.0:
            hi += 1
        bw_hz = max((hi - lo) * df, df)
        q_est = fc / bw_hz
        # Time windows where this non-harmonic frequency is strong in PMS vs Real
        p_t = 10.0 * np.log10(np.maximum(Pp[:, bi], 1e-18))
        r_t = 10.0 * np.log10(np.maximum(Pr[:, bi], 1e-18))
        nh_active = active_mask[:n] & vp[:, bi] & vr[:, bi]
        duty_gt6 = 100.0 * float(np.mean((p_t[nh_active] - r_t[nh_active]) > 6.0)) if np.any(nh_active) else 0.0
        peaks.append({
            "freq_hz": round(fc, 1),
            "bw_3db_hz": round(bw_hz, 1),
            "q_est": round(q_est, 2),
            "pms_prominence_db": round(float(p_prom[bi]), 2),
            "real_prominence_db": round(float(r_prom[bi]), 2),
            "excess_level_db": round(float(excess_lvl[bi]), 2),
            "p90_excess_db": round(float(p_p90[bi] - r_p90[bi]), 2),
            "duty_gt6db_pct": round(duty_gt6, 1),
        })
        if len(peaks) >= 8:
            break

    # Also compute wide-band non-harmonic excess in octave bands (0.2-0.5, 0.5-1, 1-2, 2-4, 4-8 kHz)
    oct_excess = {}
    for lo_hz, hi_hz in [(200, 500), (500, 1000), (1000, 2000), (2000, 4000), (4000, 8000)]:
        m = (freqs >= lo_hz) & (freqs < hi_hz)
        oct_excess[f"{lo_hz}-{hi_hz}Hz"] = round(float(np.median(p_med[m] - r_med[m])), 2)

    return {
        "top_narrowband_whistle_peaks": peaks,
        "non_harmonic_octave_excess_db": oct_excess,
    }


def probe_trumpet_taps_glitch(
    real_mono: np.ndarray,
    pms_mono: np.ndarray,
    real_norm: np.ndarray,
    pms_norm: np.ndarray,
    events_path: str | None,
    t_lo: float = 3.4,
    t_hi: float = 4.7,
) -> dict:
    """Dedicated Probe C: High-resolution 10 ms + sample-level forensics of the 4s glitch in trumpet_taps."""
    M = B.melgram(real_norm)
    N = B.melgram(pms_norm)
    pk = float(M.max())
    fl = pk - 65.0
    f0_r, cm_r = track_f0_yin(real_mono, 52, 86, hop=480, win=2048)
    f0_p, cm_p = track_f0_yin(pms_mono, 52, 86, hop=480, win=2048)

    # 20 ms binned timeline across [t_lo, t_hi]
    rows = []
    i0 = max(0, int(round(t_lo * 100)))
    i1 = min(min(len(M), len(N), len(f0_r), len(f0_p)), int(round(t_hi * 100)))
    worst_mel = (-1.0, 0.0)
    worst_d2 = (-1.0, 0.0)
    worst_cents = (0.0, 0.0)
    dropout_times = []

    for f in range(i0, i1, 2):  # 20 ms step for compact table
        t = f * 0.01
        s0 = f * 480
        s1 = min(len(pms_mono), s0 + 960)
        seg_r = real_mono[s0:s1]
        seg_p = pms_mono[s0:s1]
        rms_r = 20.0 * math.log10(max(float(np.sqrt(np.mean(seg_r * seg_r))), 1e-12))
        rms_p = 20.0 * math.log10(max(float(np.sqrt(np.mean(seg_p * seg_p))), 1e-12))
        d2_p = float(np.max(np.abs(np.diff(seg_p, n=2)))) if len(seg_p) > 4 else 0.0
        mel_err = float(np.mean(np.abs(np.maximum(M[f], fl) - np.maximum(N[f], fl))))
        cents = 1200.0 * math.log2(max(f0_p[f], 1.0) / max(f0_r[f], 1.0)) if (f0_r[f] > 30 and f0_p[f] > 30) else float("nan")
        if mel_err > worst_mel[0]:
            worst_mel = (mel_err, t)
        if d2_p > worst_d2[0]:
            worst_d2 = (d2_p, t)
        if np.isfinite(cents) and abs(cents) > abs(worst_cents[0]):
            worst_cents = (cents, t)
        if rms_r - rms_p > 8.0 or mel_err > 8.0 or (np.isfinite(cents) and abs(cents) > 35.0) or cm_p[f] > 0.25:
            dropout_times.append(round(t, 2))
        rows.append({
            "t_s": round(t, 2),
            "rms_r_db": round(rms_r, 1),
            "rms_p_db": round(rms_p, 1),
            "f0_r_hz": round(float(f0_r[f]), 1),
            "f0_p_hz": round(float(f0_p[f]), 1),
            "cents": round(cents, 1) if np.isfinite(cents) else None,
            "cmndf_p": round(float(cm_p[f]), 3),
            "mel_err_db": round(mel_err, 2),
            "max_d2": round(d2_p, 4),
        })

    # Extract notable events in [t_lo - 0.15, t_hi + 0.15] (note on/off, extreme cc11, pb jumps, control slams)
    notable_events = []
    if events_path and os.path.isfile(events_path):
        prev_pb = None
        prev_cc = None
        with open(events_path, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split()
                if len(parts) < 3:
                    continue
                try:
                    t = float(parts[0])
                except ValueError:
                    continue
                if t < t_lo - 0.15 or t > t_hi + 0.15:
                    continue
                cmd = parts[1]
                if cmd in ("on", "off"):
                    notable_events.append(line.strip())
                elif cmd == "pb":
                    val = int(float(parts[2]))
                    if prev_pb is not None and abs(val - prev_pb) > 250:
                        notable_events.append(f"{line.strip()}  (JUMP {val - prev_pb:+d})")
                    prev_pb = val
                elif cmd == "cc" and parts[2] == "11":
                    val = int(float(parts[3]))
                    if val <= 20 or (prev_cc is not None and abs(val - prev_cc) >= 18):
                        notable_events.append(f"{line.strip()}  (dCC11={val - (prev_cc or val):+d})")
                    prev_cc = val
                elif cmd == "set":
                    val = float(parts[3])
                    if val <= 0.02 or val >= 0.98:
                        notable_events.append(f"{line.strip()}  (EXTREME)")

    return {
        "window_s": [t_lo, t_hi],
        "worst_mel_err": {"db": round(worst_mel[0], 2), "t_s": round(worst_mel[1], 2)},
        "worst_d2_spike": {"d2": round(worst_d2[0], 4), "t_s": round(worst_d2[1], 2)},
        "worst_pitch_jump": {"cents": round(worst_cents[0], 1), "t_s": round(worst_cents[1], 2)},
        "anomaly_times_s": dropout_times[:30],
        "notable_events": notable_events[:40],
        "timeline_20ms": rows,
    }


def analyze_pair(
    name: str,
    real_wav: str,
    pms_wav: str,
    start_s: float = 0.0,
    dur_s: float | None = None,
    midi_lo: int = 44,
    midi_hi: int = 100,
    events_path: str | None = None,
) -> dict:
    """Run full partial, elasticity, phase, attack-stagger, and identifiability microscope on one pair."""
    full_real = D.load_wav_48k(real_wav)
    i0 = max(0, int(round(start_s * FS)))
    i1 = len(full_real) if dur_s is None else min(len(full_real), int(round((start_s + dur_s) * FS)))
    real_slice = full_real[i0:i1]
    real_norm = D.normalize_rms(real_slice, D.TARGET_RMS_DBFS)
    real_rms_final = D.rms_db(real_norm)

    pms_raw = D.load_wav_48k(pms_wav)
    if len(pms_raw) < len(real_norm):
        pms_raw = np.pad(pms_raw, ((0, len(real_norm) - len(pms_raw)), (0, 0)))
    else:
        pms_raw = pms_raw[: len(real_norm)]
    pms_norm = D.normalize_rms(pms_raw, real_rms_final)

    # Exact active_log_mel_db verification
    M = B.melgram(real_norm)
    N = B.melgram(pms_norm)
    active_mask = np.asarray(D.active_mel_frame_mask(real_norm, threshold_db=-40.0), dtype=bool)
    n = min(len(M), len(N), len(active_mask))
    M, N, active_mask = M[:n], N[:n], active_mask[:n]
    M_act, N_act = M[active_mask], N[active_mask]
    pk = float(M_act.max())
    fl = pk - 65.0
    bands = np.maximum(M_act, N_act).max(axis=0) > fl + 6.0
    active_mel_db = float(np.mean(np.abs(np.maximum(M_act, fl)[:, bands] - np.maximum(N_act, fl)[:, bands])))

    real_mono, lr_r, ms_r = to_mono_safe(real_norm)
    pms_mono, lr_p, ms_p = to_mono_safe(pms_norm)

    f0_r, cm_r = track_f0_yin(real_mono, midi_lo, midi_hi)
    f0_p, cm_p = track_f0_yin(pms_mono, midi_lo, midi_hi)
    f0_r, cm_r = f0_r[:n], cm_r[:n]
    f0_p, cm_p = f0_p[:n], cm_p[:n]

    h_db_r, h_phi_r, rms_r = extract_harmonics_matrix(real_mono, f0_r)
    h_db_p, h_phi_p, rms_p = extract_harmonics_matrix(pms_mono, f0_r)  # aligned to Real harmonic grid
    h_db_p_self, h_phi_p_self, _ = extract_harmonics_matrix(pms_mono, np.where(f0_p > 30, f0_p, f0_r))

    voiced = active_mask & (f0_r > 30.0) & (cm_r < 0.22)

    # 1. Per-partial H1..H16 bias, MAE, and Dynamic-Slope Elasticity d(H_k)/d(L_RMS)
    partials = []
    for k in range(MAX_H):
        hr = h_db_r[voiced, k]
        hp = h_db_p[voiced, k]
        ok = np.isfinite(hr) & np.isfinite(hp) & (hr > -85.0)
        if np.sum(ok) < 10:
            partials.append({"h": k + 1, "bias_db": None, "mae_db": None, "elast_real": None, "elast_pms": None, "elast_diff": None})
            continue
        diff = hp[ok] - hr[ok]
        # Elasticity: OLS slope of H_k(t) vs L_RMS(t)
        lr_v = rms_r[voiced][ok]
        lp_v = rms_p[voiced][ok]
        ok_er = np.std(lr_v) > 0.5
        ok_ep = np.std(lp_v) > 0.5
        er = float(np.cov(lr_v, hr[ok])[0, 1] / np.var(lr_v)) if ok_er else float("nan")
        ep = float(np.cov(lp_v, hp[ok])[0, 1] / np.var(lp_v)) if ok_ep else float("nan")
        partials.append({
            "h": k + 1,
            "real_med_db": round(float(np.median(hr[ok])), 2),
            "pms_med_db": round(float(np.median(hp[ok])), 2),
            "bias_db": round(float(np.mean(diff)), 2),
            "mae_db": round(float(np.mean(np.abs(diff))), 2),
            "elast_real": round(er, 2) if np.isfinite(er) else None,
            "elast_pms": round(ep, 2) if np.isfinite(ep) else None,
            "elast_diff": round(ep - er, 2) if (np.isfinite(er) and np.isfinite(ep)) else None,
        })

    # 2. Waveform & Phase Forensics
    wf_r = waveform_stats(real_mono, voiced)
    wf_p = waveform_stats(pms_mono, voiced)
    segs = find_sustained_segments(active_mask, f0_r, cm_r, min_frames=20)
    phase = compute_plv_and_group_delay(h_phi_r, h_phi_p_self, f0_r, segs, max_k=10)

    # 3. 0-60 ms Attack Harmonic-Stagger Microscope
    onsets = parse_detached_onsets(events_path, real_mono, active_mask, f0_r)
    attack = attack_stagger_microscope(real_mono, pms_mono, onsets)

    # 3b. CHIMERAX Dual-Band 6.8 kHz / 15 kHz Local-Crest Attack-Click Scan
    trans_times = []
    if events_path and os.path.isfile(events_path):
        with open(events_path, "r", encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split()
                if len(parts) >= 2 and parts[1] in ("on", "off"):
                    try:
                        trans_times.append(float(parts[0]))
                    except ValueError:
                        pass
    if not trans_times:
        trans_times = [t for t, _ in onsets]
    clicks_real = detect_attack_clicks(real_mono, fs=FS, onset_times_s=trans_times)
    clicks_pms = detect_attack_clicks(pms_mono, fs=FS, onset_times_s=trans_times)

    # 4. Physical Identifiability Ceiling Analysis
    ceiling = identifiability_ceiling_analysis(real_norm, real_mono, f0_r, active_mask, n_mc=6)

    res = {
        "name": name,
        "active_log_mel_db": round(active_mel_db, 3),
        "stereo": {"lr_corr_real": round(lr_r, 3), "lr_corr_pms": round(lr_p, 3), "ms_db_real": round(ms_r, 1), "ms_db_pms": round(ms_p, 1)},
        "partials_h1_h16": partials,
        "waveform": {"real": wf_r, "pms": wf_p},
        "phase": phase,
        "attack_60ms": attack,
        "attack_clicks": {"real": clicks_real, "pms": clicks_pms},
        "identifiability_ceiling": ceiling,
    }

    # 5. Dedicated Human-Ear Forensic Probes
    if "alto_sax" in name:
        res["probe_a_alto_sax"] = probe_alto_sax_timbre(real_mono, pms_mono, f0_r, active_mask, h_db_r, h_db_p)
    if "tenor_sax" in name:
        res["probe_b_tenor_whistle"] = probe_tenor_sax_whistle(real_mono, pms_mono, f0_r, f0_p, active_mask)
    if "trumpet_taps" in name:
        res["probe_c_taps_glitch"] = probe_trumpet_taps_glitch(real_mono, pms_mono, real_norm, pms_norm, events_path)

    return res


def load_floor_json_summary() -> dict:
    """Summarize human repeat-take variance from tools/bench/floor.json."""
    fp = os.path.join(SCRIPT_DIR, "floor.json")
    if not os.path.isfile(fp):
        return {}
    with open(fp, "r", encoding="utf-8") as f:
        data = json.load(f)
    specs, atks, harms, envs = [], [], [], []
    per_inst = {}
    for inst, obj in data.items():
        s = obj.get("summary", {})
        if "spec" in s:
            specs.append(float(s["spec"]))
            atks.append(float(s.get("atk", 0.0)))
            harms.append(float(s.get("harm", 0.0)))
            envs.append(float(s.get("env", 0.0)))
            per_inst[inst] = {k: round(float(s[k]), 3) for k in ("spec", "atk", "harm", "env", "cents") if k in s}
    return {
        "n_instruments": len(specs),
        "spec_min_db": round(min(specs), 3) if specs else None,
        "spec_max_db": round(max(specs), 3) if specs else None,
        "spec_mean_db": round(float(np.mean(specs)), 3) if specs else None,
        "harm_mean_db": round(float(np.mean(harms)), 3) if harms else None,
        "atk_mean_db": round(float(np.mean(atks)), 3) if atks else None,
        "env_mean_db": round(float(np.mean(envs)), 3) if envs else None,
        "per_instrument": per_inst,
    }


def print_report(results: list[dict], floor_info: dict):
    print("=" * 116)
    print("PMS PARTIAL, PHASE, ATTACK-STAGGER & IDENTIFIABILITY MICROSCOPE (H1..H16 | 2 ms Attack | Stochastic Ceiling)")
    print("=" * 116)

    # [1] Per-Partial H1..H16 Error & Elasticity Summary
    print("\n[1] PER-PARTIAL HARMONIC ERROR MATRIX (H1..H16) & DYNAMIC-SLOPE ELASTICITY d(H_k)/d(L_RMS)")
    for r in results:
        print(f"\n  >> {r['name']}  (active_log_mel_db = {r['active_log_mel_db']:.3f} dB | LR corr Real/PMS = {r['stereo']['lr_corr_real']:.3f}/{r['stereo']['lr_corr_pms']:.3f})")
        print("     H# | Real(dB)  PMS(dB) | Bias(dB)  MAE(dB) | Elast_R  Elast_P  dElast")
        print("     ---+-------------------+-------------------+-------------------------")
        for p in r["partials_h1_h16"]:
            if p["bias_db"] is None:
                continue
            er = f"{p['elast_real']:+6.2f}" if p["elast_real"] is not None else "   n/a"
            ep = f"{p['elast_pms']:+6.2f}" if p["elast_pms"] is not None else "   n/a"
            de = f"{p['elast_diff']:+6.2f}" if p["elast_diff"] is not None else "   n/a"
            print(f"    H{p['h']:<2d} |  {p['real_med_db']:+7.2f}  {p['pms_med_db']:+7.2f} |  {p['bias_db']:+7.2f}  {p['mae_db']:7.2f} |  {er}   {ep}  {de}")

    # [2] Waveform & Phase Forensics
    print("\n[2] WAVEFORM & INTER-PARTIAL PHASE FORENSICS (Longest Sustained Note)")
    print(f"{'demo':<18} | {'Crest R/P(dB)':<14} {'Skew R/P':<15} {'Asym R/P':<13} | {'PLV2-5 R/P':<13} {'PLV6-10 R/P':<13} | {'GD_spd R/P(ms)':<15} {'GD_MAE':<7} {'dPhi'}")
    print("-" * 116)
    for r in results:
        wr, wp = r["waveform"]["real"], r["waveform"]["pms"]
        ph = r["phase"]
        gdr = f"{ph['gd_spread_real_ms']:.3f}" if ph.get("gd_spread_real_ms") is not None else "n/a"
        gdp = f"{ph['gd_spread_pms_ms']:.3f}" if ph.get("gd_spread_pms_ms") is not None else "n/a"
        gdm = f"{ph['gd_mae_ms']:.3f}" if ph.get("gd_mae_ms") is not None else "n/a"
        dph = f"{ph['phase_disp_err_rad']:.2f}r" if ph.get("phase_disp_err_rad") is not None else "n/a"
        print(
            f"{r['name']:<18} | {wr['crest_db']:5.2f}/{wp['crest_db']:<7.2f} "
            f"{wr['skew']:+6.3f}/{wp['skew']:+6.3f}  {wr['peak_asym_db']:+5.2f}/{wp['peak_asym_db']:+5.2f} | "
            f"{ph.get('plv_h2_5_real', 0):.3f}/{ph.get('plv_h2_5_pms', 0):<7.3f} "
            f"{ph.get('plv_h6_10_real', 0):.3f}/{ph.get('plv_h6_10_pms', 0):<7.3f} | "
            f"{gdr}/{gdp:<9} {gdm:<7} {dph}"
        )
        print(f"    PLV(H2..H10) Real: {ph.get('plv_real')}")
        print(f"    PLV(H2..H10) PMS : {ph.get('plv_pms')}")

    # [3] 0-60 ms Attack Harmonic-Stagger Microscope
    print("\n[3] 0-60 ms ATTACK HARMONIC-STAGGER MICROSCOPE (2 ms step: t_50% [t_peak] in ms, Real / PMS)")
    print(f"{'demo':<18} {'n':>2} {'lag':>5} | {'H1 R/P':<10} {'H2 R/P':<10} {'H3 R/P':<10} {'H5 R/P':<10} {'H8 R/P':<10} | {'SFM_0_20 R/P':<15} {'Dead20 R/P(dBFS)'}")
    print("-" * 116)
    for r in results:
        a = r["attack_60ms"]
        if a.get("n_notes", 0) == 0:
            continue
        ar, ap = a["real"], a["pms"]
        def _pair(h):
            vr, vp = ar["t50_ms"].get(f"H{h}"), ap["t50_ms"].get(f"H{h}")
            return f"{vr:.0f}/{vp:.0f}" if (vr is not None and vp is not None) else "n/a"
        print(
            f"{r['name']:<18} {a['n_notes']:>2d} {a['onset_lag_med_ms']:+4.1f} | "
            f"{_pair(1):<10} {_pair(2):<10} {_pair(3):<10} {_pair(5):<10} {_pair(8):<10} | "
            f"{ar['sfm_0_20ms']:.4f}/{ap['sfm_0_20ms']:.4f}  {ar['dead_0_20ms_dbfs']:+5.1f}/{ap['dead_0_20ms_dbfs']:+5.1f}"
        )
        print(
            f"    t_peak(ms) Real={ar['tpeak_ms']} | PMS={ap['tpeak_ms']} | "
            f"Stagger(H2-H1) R/P={a['stagger_h2_minus_h1_real_ms']:+.1f}/{a['stagger_h2_minus_h1_pms_ms']:+.1f}ms, "
            f"Stagger(H8-H1) R/P={a['stagger_h8_minus_h1_real_ms']:+.1f}/{a['stagger_h8_minus_h1_pms_ms']:+.1f}ms"
        )

    # [3b] CHIMERAX Dual-Band 6.8 kHz / 15 kHz Local-Crest Attack-Click Scan
    print("\n[3b] CHIMERAX DUAL-BAND 6.8 kHz / 15 kHz MICRO-CLICK SCAN (5th-order Butter HPF | >18 dB crest vs 1.0-8.75 ms flank)")
    print(f"{'demo':<18} | {'clk68 R/P':<11} {'on68 R/P':<10} {'maxC68 R/P(dB)':<16} | {'clk15 R/P':<11} {'on15 R/P':<10} {'maxC15 R/P(dB)'}")
    print("-" * 116)
    def _fmt_c(v):
        return f"{v:5.1f}" if (v is not None and np.isfinite(v)) else "  n/a"
    for r in results:
        ac = r.get("attack_clicks")
        if not ac:
            continue
        cr, cp = ac["real"], ac["pms"]
        print(
            f"{r['name']:<18} | "
            f"{cr['clk68']:3d}/{cp['clk68']:<7d} {cr['clk68_onset']:3d}/{cp['clk68_onset']:<6d} "
            f"{_fmt_c(cr['max_crest68_db'])}/{_fmt_c(cp['max_crest68_db']):<10} | "
            f"{cr['clk15']:3d}/{cp['clk15']:<7d} {cr['clk15_onset']:3d}/{cp['clk15_onset']:<6d} "
            f"{_fmt_c(cr['max_crest15_db'])}/{_fmt_c(cp['max_crest15_db'])}"
        )
        for label, side in (("PMS", cp), ("Real", cr)):
            for band_lbl, key in (("6.8kHz", "events_6k8"), ("15kHz ", "events_15k")):
                evs = side[key]
                if not evs:
                    continue
                shown = evs[:10]
                items = ", ".join(
                    f"{e['t_s']:.4f}s(pk={e['peak_db']:+.1f}dB,crest=+{e['crest_db']:.1f}dB{'[on]' if e['in_onset'] else ''})"
                    for e in shown
                )
                more = f" ... (+{len(evs) - len(shown)} more)" if len(evs) > len(shown) else ""
                print(f"    {label:4} {band_lbl}: {items}{more}")

    # [4] Physical Identifiability Ceiling Analysis
    print("\n[4] PHYSICAL IDENTIFIABILITY CEILING (Wave 3 vs. Stochastic Seed Floor vs. 0.20 dB vs. 0.02 dB)")
    print(f"{'demo':<18} | {'Wave3_dB':>8} | {'Noise%':>6} {'StochSeedFlr':>12} {'Jitter0.5ms':>11} {'Jitter2ms':>9} {'>9Hz_Flr':>8} {'NoNoiseErr':>10}")
    print("-" * 116)
    for r in results:
        c = r["identifiability_ceiling"]
        g9 = f"{c['gt9hz_temporal_floor_db']:.3f}" if c.get("gt9hz_temporal_floor_db") is not None else "n/a"
        print(
            f"{r['name']:<18} | {r['active_log_mel_db']:8.3f} | "
            f"{c['noise_energy_pct']:5.2f}% {c['stoch_seed_floor_db']:11.3f}dB "
            f"{c['jitter_0_5ms_db']:10.3f}dB {c['jitter_2_0ms_db']:8.3f}dB {g9:>7}dB {c['harm_only_no_noise_err_db']:9.3f}dB"
        )
    if floor_info:
        print(
            f"  Human Repeat-Take Floor (tools/bench/floor.json, n={floor_info['n_instruments']}): "
            f"spec={floor_info['spec_min_db']:.2f}-{floor_info['spec_max_db']:.2f} dB (mean {floor_info['spec_mean_db']:.2f} dB), "
            f"harm={floor_info['harm_mean_db']:.2f} dB, atk={floor_info['atk_mean_db']:.2f} dB, env={floor_info['env_mean_db']:.2f} dB"
        )

    # [5] Dedicated Urgent Human-Ear Forensic Probes
    print("\n[5] DEDICATED HUMAN-EAR FORENSIC PROBES")
    for r in results:
        if "probe_a_alto_sax" in r:
            pa = r["probe_a_alto_sax"]
            print("\n  === PROBE A: alto_sax_iowa_a4 ('still sounds like a very different tone' at 1.877 dB mel!) ===")
            print(f"    Even-minus-Odd H1..H12 (conical balance): Real = {pa['even_minus_odd_real_db']:+.2f} dB | PMS = {pa['even_minus_odd_pms_db']:+.2f} dB")
            print(f"    Spectral Centroid: Real = {pa['centroid_real_hz']:.1f} Hz | PMS = {pa['centroid_pms_hz']:.1f} Hz")
            print(f"    Vibrato 3-9 Hz Centroid Swing & f0-Centroid Lock: Real std={pa['vib_cent_std_real_hz']:.1f}Hz (r={pa['vib_f0_centroid_corr_real']}) | PMS std={pa['vib_cent_std_pms_hz']:.1f}Hz (r={pa['vib_f0_centroid_corr_pms']})")
            print(f"    H1..H16 Relative to H1 (Real dB): {pa['h1_h16_rel_real_db']}")
            print(f"    H1..H16 Relative to H1 (PMS  dB): {pa['h1_h16_rel_pms_db']}")
            print(f"    H1..H16 Diff (PMS - Real, dB)   : {pa['h1_h16_diff_pms_minus_real_db']}")
            print(f"    Worst 300 Hz Formant Bands (Hz, dB): {pa['worst_300hz_bands_db']}")
        if "probe_b_tenor_whistle" in r:
            pb = r["probe_b_tenor_whistle"]
            print("\n  === PROBE B: tenor_sax_jazz ('synth flute in the background' comb-notched whistle hunt!) ===")
            print(f"    Non-Harmonic Octave-Band Excess (PMS - Real, dB): {pb['non_harmonic_octave_excess_db']}")
            print("    Top Narrowband Non-Harmonic Whistle/Resonance Peaks:")
            for pk in pb["top_narrowband_whistle_peaks"]:
                print(
                    f"      f={pk['freq_hz']:6.1f} Hz | BW3dB={pk['bw_3db_hz']:5.1f} Hz (Q={pk['q_est']:4.1f}) | "
                    f"Prom PMS/Real={pk['pms_prominence_db']:+5.2f}/{pk['real_prominence_db']:+5.2f} dB | "
                    f"Excess med={pk['excess_level_db']:+5.2f} dB, p90={pk['p90_excess_db']:+5.2f} dB | duty>6dB={pk['duty_gt6db_pct']:4.1f}%"
                )
        if "probe_c_taps_glitch" in r:
            pc = r["probe_c_taps_glitch"]
            print("\n  === PROBE C: trumpet_taps (t = 3.4..4.7 s 'pretty bad glitch at 4 seconds' forensics!) ===")
            print(f"    Worst Mel Err: {pc['worst_mel_err']} | Worst d2 Spike: {pc['worst_d2_spike']} | Worst Pitch Jump: {pc['worst_pitch_jump']}")
            print(f"    Anomaly timestamps (s): {pc['anomaly_times_s']}")
            print("    Notable performance.events in [3.25..4.85 s]:")
            for ev in pc["notable_events"][:20]:
                print(f"      {ev}")
            print("    20 ms Timeline (t_s | RMS_R / RMS_P | f0_R / f0_P | cents | cmndf_P | mel_err | max_d2):")
            for row in pc["timeline_20ms"]:
                c_str = f"{row['cents']:+6.1f}c" if row["cents"] is not None else "    n/a"
                flag = " <<<" if (row["mel_err_db"] > 7.0 or abs(row["rms_r_db"] - row["rms_p_db"]) > 8.0 or row["cmndf_p"] > 0.25 or (row["cents"] is not None and abs(row["cents"]) > 35.0)) else ""
                print(
                    f"      {row['t_s']:4.2f}s | {row['rms_r_db']:+5.1f}/{row['rms_p_db']:+5.1f} dB | "
                    f"{row['f0_r_hz']:5.1f}/{row['f0_p_hz']:5.1f} Hz | {c_str} | cm={row['cmndf_p']:.3f} | "
                    f"mel={row['mel_err_db']:5.2f} dB | d2={row['max_d2']:.4f}{flag}"
                )


def main():
    ap = argparse.ArgumentParser(description="Partial, Phase, Attack-Stagger & Identifiability Microscope for xirtus/pms")
    ap.add_argument("--demo", nargs="*", help="Demo names inside out/pms_demos/ (default: all 6 flagship demos)")
    ap.add_argument("--real", help="Arbitrary real WAV path (requires --pms)")
    ap.add_argument("--pms", help="Arbitrary PMS WAV path (requires --real)")
    ap.add_argument("--start-s", type=float, default=0.0)
    ap.add_argument("--dur-s", type=float, default=None)
    ap.add_argument("--midi-lo", type=int, default=44)
    ap.add_argument("--midi-hi", type=int, default=100)
    ap.add_argument("--events", help="Optional performance.events path for arbitrary pair")
    ap.add_argument("--json", help="Write full structured JSON results to this path")
    args = ap.parse_args()

    results = []
    if args.real and args.pms:
        name = Path(args.pms).stem
        results.append(analyze_pair(name, args.real, args.pms, args.start_s, args.dur_s, args.midi_lo, args.midi_hi, args.events))
    else:
        demos = args.demo if args.demo else list(FLAGSHIP_DEMOS)
        for name in demos:
            demo_dir = os.path.join(REPO_ROOT, "out", "pms_demos", name)
            meta_path = os.path.join(demo_dir, "controls_used.json")
            if not os.path.isfile(meta_path):
                print(f"[warn] Skipping {name}: missing {meta_path}", file=sys.stderr)
                continue
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            pms_wav = os.path.join(demo_dir, "02_pms_duplicate.wav")
            ev_path = os.path.join(demo_dir, "performance.events")
            results.append(
                analyze_pair(
                    name=name,
                    real_wav=meta["real_wav"],
                    pms_wav=pms_wav,
                    start_s=float(meta.get("start_s", 0.0)),
                    dur_s=float(meta["dur_s"]),
                    midi_lo=int(meta["midi_range"][0]),
                    midi_hi=int(meta["midi_range"][1]),
                    events_path=ev_path if os.path.isfile(ev_path) else None,
                )
            )

    floor_info = load_floor_json_summary()
    print_report(results, floor_info)

    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump({"demos": results, "floor_json": floor_info}, f, indent=2)
        print(f"\nSaved JSON report -> {args.json}")


if __name__ == "__main__":
    main()
