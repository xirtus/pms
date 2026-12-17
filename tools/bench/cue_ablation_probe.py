#!/usr/bin/env python3
"""Clean-Room 3-Cue Offline Uncanny Diagnostic & Ablation Probe (Pure NumPy).

Implements Astra MOONSHOTS.md Section 1 across all 7 Wave 7 demos in
`out/pms_demos/*` (or any `(real_wav, pms_wav)` pair), decomposing the remaining
perceptual gap into 4 orthogonal cues:

  1. Mean H1..H8 Harmonic Balance MAE (dB)
  2. 7-30 Hz Moving Grain (H2 & H4 Modulation RMS dB, Real vs PMS)
  3. Relative Harmonic Phase (angle(H2)-2*H1, angle(H4)-4*H1, Real vs PMS)
  4. Phase-Synchronous Critical-Band Residual Noise L1 (dB)

Optionally (`--ablate-dir DIR`), synthesizes the 3 matched offline listening
clips from MOONSHOTS.md #1 (mean H2-H6 magnitude swap, de-meaned H2-H6 motion
graft preserving synth phase, and fresh noise realization fitted to the
critical-band residual envelope) plus a zero-intervention analysis-resynthesis
verification check.

Usage:
  python3 tools/bench/cue_ablation_probe.py
  python3 tools/bench/cue_ablation_probe.py --demo flugelhorn_feels_so_good --json /tmp/cues.json
  python3 tools/bench/cue_ablation_probe.py --demo flugelhorn_feels_so_good \\
      --window 2.5 5.5 --ablate-dir /tmp/ablate_flugel
"""

import argparse
import json
import math
import os
import sys
import time
from pathlib import Path

import numpy as np

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
sys.path.insert(0, SCRIPT_DIR)

import bench as B  # noqa: E402
import duplicate_cc0_solo as D  # noqa: E402

FS = D.FS  # 48000
ALL_DEMOS = (
    "alto_sax_iowa_a4",
    "flugelhorn_feels_so_good",
    "tenor_sax_jazz",
    "trumpet_iowa_a4",
    "trumpet_jazz",
    "trumpet_taps",
    "violin_bach",
)


def to_mono_safe(audio: np.ndarray) -> tuple[np.ndarray, float]:
    """Return (mono_for_analysis, lr_corr), picking louder channel if anti-correlated."""
    if audio.ndim == 1 or audio.shape[1] == 1:
        return audio.reshape(-1).astype(np.float64), 1.0
    l = audio[:, 0].astype(np.float64)
    r = audio[:, 1].astype(np.float64)
    nl = float(np.linalg.norm(l))
    nr = float(np.linalg.norm(r))
    lr_corr = float(np.dot(l, r) / max(nl * nr, 1e-18))
    if lr_corr < 0.2:
        return (l if nl >= nr else r), lr_corr
    return 0.5 * (l + r), lr_corr


def track_f0_yin(
    x_mono: np.ndarray,
    midi_lo: int,
    midi_hi: int,
    hop: int = 480,
    win: int = 2048,
) -> tuple[np.ndarray, np.ndarray]:
    """Pure-NumPy vectorized FFT YIN f0 (Hz) & CMNDF tracker on 10 ms hop grid."""
    n_frames = max(0, (len(x_mono) - win) // hop + 1)
    f0 = np.zeros(n_frames, dtype=np.float64)
    cmndf = np.ones(n_frames, dtype=np.float64)
    if n_frames == 0:
        return f0, cmndf

    f_lo = D.midi_to_hz(midi_lo - 2)
    f_hi = D.midi_to_hz(midi_hi + 2)
    tau_min = max(16, int(FS / f_hi))
    tau_max = min(win // 2 - 2, int(FS / f_lo))
    if tau_max <= tau_min + 2:
        return f0, cmndf

    w_half = win // 2
    n_fft = 1 << int(math.ceil(math.log2(2 * win)))
    idx_tau = np.arange(1, tau_max + 1, dtype=np.float64)
    cm = np.ones(tau_max + 1, dtype=np.float64)

    for i in range(n_frames):
        seg = x_mono[i * hop : i * hop + win]
        if float(np.sqrt(np.mean(seg * seg))) < 1e-4:
            continue
        seg = seg - np.mean(seg)
        csum = np.concatenate(([0.0], np.cumsum(seg * seg)))
        e0 = float(csum[w_half])
        et = csum[w_half : w_half + tau_max + 1] - csum[: tau_max + 1]
        X_full = np.fft.rfft(seg, n=n_fft)
        X_half = np.fft.rfft(seg[:w_half], n=n_fft)
        r_tau = np.fft.irfft(X_full * np.conj(X_half), n=n_fft)[: tau_max + 1]
        d = np.maximum(e0 + et - 2.0 * r_tau, 0.0)
        d[0] = 0.0
        running = np.cumsum(d[1:])
        cm[1:] = np.where(running > 1e-18, d[1:] * idx_tau / np.maximum(running, 1e-18), 1.0)
        sl = cm[tau_min : tau_max + 1]
        best_rel = None
        if len(sl) >= 3:
            local_mins = np.flatnonzero((sl[1:-1] < 0.15) & (sl[1:-1] <= sl[:-2]) & (sl[1:-1] <= sl[2:]))
            if len(local_mins) > 0:
                best_rel = int(local_mins[0]) + 1
        if best_rel is None:
            best_rel = int(np.argmin(sl))
        tau = tau_min + best_rel
        if 1 <= tau < tau_max:
            y0, y1, y2 = float(cm[tau - 1]), float(cm[tau]), float(cm[tau + 1])
            denom = y0 - 2.0 * y1 + y2
            delta = float(np.clip(0.5 * (y0 - y2) / denom, -0.5, 0.5)) if abs(denom) > 1e-12 else 0.0
            tau_ref = tau + delta
        else:
            tau_ref = float(tau)
        f0[i] = FS / tau_ref
        cmndf[i] = float(cm[tau])
    return f0, cmndf


def refine_f0_comb_batch(
    frames: np.ndarray,
    f0_init: np.ndarray,
    win: np.ndarray,
    n_fft: int = 8192,
) -> np.ndarray:
    """Parabolic H1..H6 comb f0 refinement around YIN estimates on windowed frames."""
    n_frames = len(frames)
    if n_frames == 0:
        return np.zeros(0, dtype=np.float64)
    df = FS / float(n_fft)
    sp = np.abs(np.fft.rfft(frames * win[None, :], n=n_fft, axis=1))
    n_bins = sp.shape[1]
    f0_out = f0_init.copy()

    for i in range(n_frames):
        fi = float(f0_init[i])
        if fi < 30.0:
            continue
        mag = sp[i]
        ests = []
        wts = []
        max_h = min(6, int(0.45 * FS / fi))
        for h in range(1, max_h + 1):
            b_nom = (h * fi) / df
            rad = max(2, int(math.ceil(0.045 * h * fi / df)))
            lo = max(1, int(math.floor(b_nom)) - rad)
            hi = min(n_bins - 2, int(math.ceil(b_nom)) + rad)
            if hi <= lo:
                continue
            j = lo + int(np.argmax(mag[lo : hi + 1]))
            a = math.log(max(float(mag[j - 1]), 1e-12))
            b = math.log(max(float(mag[j]), 1e-12))
            c = math.log(max(float(mag[j + 1]), 1e-12))
            denom = a - 2.0 * b + c
            delta = float(np.clip(0.5 * (a - c) / denom, -0.5, 0.5)) if denom < -1e-12 else 0.0
            f_h = (j + delta) * df / h
            if abs(f_h - fi) <= 0.04 * fi:
                ests.append(f_h)
                wts.append((float(mag[j]) ** 2) * h)
        if ests:
            f0_out[i] = float(np.average(ests, weights=wts))
    return f0_out


def extract_harmonics_5ms(
    x_mono: np.ndarray,
    f0_10ms: np.ndarray,
    cm_10ms: np.ndarray,
    active_10ms: np.ndarray,
    max_h: int = 8,
    n_win: int = 2048,
    hop: int = 240,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Extract exact fractional-f0 complex phasors H1..H8 at 5 ms hop (200 Hz).

    Uses centered time axis `t_c` (zero linear phase at window center) and
    refines local f0 per frame via H1..H6 parabolic harmonic comb so slight
    tuning differences between Real and PMS never bias H1..H8 amplitudes or
    inter-harmonic phase.
    """
    n_frames = max(0, (len(x_mono) - n_win) // hop + 1)
    h_db = np.full((n_frames, max_h), np.nan, dtype=np.float64)
    h_phi = np.full((n_frames, max_h), np.nan, dtype=np.float64)
    if n_frames == 0 or len(f0_10ms) == 0:
        return h_db, h_phi, np.zeros(n_frames, dtype=bool), np.zeros(n_frames, dtype=np.float64)

    # Align 10 ms (480-sample) trackers onto 5 ms (240-sample) centers
    t_5 = (np.arange(n_frames) * hop + n_win // 2) / float(FS)
    t_10 = (np.arange(len(f0_10ms)) * 480 + 1024) / float(FS)
    f0_5 = np.interp(t_5, t_10, f0_10ms, left=f0_10ms[0], right=f0_10ms[-1])
    cm_5 = np.interp(t_5, t_10, cm_10ms, left=1.0, right=1.0)
    t_act = (np.arange(len(active_10ms)) * 480 + 1024) / float(FS)
    act_5 = np.interp(t_5, t_act, active_10ms.astype(np.float64), left=0.0, right=0.0) >= 0.5
    voiced_5 = act_5 & (f0_5 > 35.0) & (cm_5 < 0.25)

    v_idx = np.flatnonzero(voiced_5)
    if len(v_idx) == 0:
        return h_db, h_phi, voiced_5, f0_5

    win = np.hanning(n_win)
    w_scale = 2.0 / max(float(np.sum(win)), 1e-12)
    t_c = (np.arange(n_win, dtype=np.float64) - 0.5 * (n_win - 1)) / float(FS)
    ks = np.arange(1, max_h + 1, dtype=np.float64)

    # Process voiced frames in memory-bounded batches
    chunk_sz = 256
    f0_ref = f0_5.copy()
    for s in range(0, len(v_idx), chunk_sz):
        sub_idx = v_idx[s : s + chunk_sz]
        starts = sub_idx * hop
        raw_frames = x_mono[starts[:, None] + np.arange(n_win)[None, :]]
        f0_batch = refine_f0_comb_batch(raw_frames, f0_5[sub_idx], win, n_fft=8192)
        f0_ref[sub_idx] = f0_batch
        w_frames = raw_frames * (win[None, :] * w_scale)
        # Exact centered DTFT at k * f0_batch (negative sign matches rfft & Astra convention)
        freqs_hk = f0_batch[:, None] * ks[None, :]  # (B, H)
        ang = (-2.0 * math.pi) * freqs_hk[:, :, None] * t_c[None, None, :]  # (B, H, W)
        # Sum over window samples via real cos/sin matmul (avoids extra complex array allocations)
        re = np.einsum("bhw,bw->bh", np.cos(ang), w_frames)
        im = np.einsum("bhw,bw->bh", np.sin(ang), w_frames)
        c_hk = re + 1j * im
        valid_h = freqs_hk < (0.45 * FS)
        mag = np.where(valid_h, np.maximum(np.abs(c_hk), 1e-12), np.nan)
        phi = np.where(valid_h, np.angle(c_hk), np.nan)
        h_db[sub_idx] = 20.0 * np.log10(mag)
        h_phi[sub_idx] = phi

    return h_db, h_phi, voiced_5, f0_ref


def bandpass_7_30_hz_rms(
    rel_db_5ms: np.ndarray,
    seg_mask: np.ndarray,
    min_seg_frames: int = 50,
    trim_on: int = 8,
    trim_off: int = 6,
) -> float:
    """Pure-NumPy zero-phase 7-30 Hz RMS (dB) over sustained voiced segments at 200 Hz."""
    n = len(rel_db_5ms)
    if n < min_seg_frames:
        return float("nan")
    ok = seg_mask & np.isfinite(rel_db_5ms)
    sq_sum = 0.0
    count = 0
    i = 0
    while i < n:
        if not ok[i]:
            i += 1
            continue
        j = i + 1
        while j < n and ok[j]:
            j += 1
        s0 = i + trim_on
        s1 = j - trim_off
        if s1 - s0 >= min_seg_frames:
            seg = rel_db_5ms[s0:s1]
            seg = seg - np.mean(seg)
            T = len(seg)
            freqs = np.fft.rfftfreq(T, 0.005)
            H = np.zeros_like(freqs)
            H[(freqs >= 7.0) & (freqs <= 30.0)] = 1.0
            m_lo = (freqs >= 5.0) & (freqs < 7.0)
            H[m_lo] = 0.5 * (1.0 - np.cos(math.pi * (freqs[m_lo] - 5.0) / 2.0))
            m_hi = (freqs > 30.0) & (freqs <= 32.0)
            H[m_hi] = 0.5 * (1.0 + np.cos(math.pi * (freqs[m_hi] - 30.0) / 2.0))
            bp = np.fft.irfft(np.fft.rfft(seg) * H, n=T)
            sq_sum += float(np.sum(bp * bp))
            count += T
        i = j
    if count == 0:
        return float("nan")
    return math.sqrt(sq_sum / count)


def build_erb_filterbank(n_fft: int = 1024, n_bands: int = 24, f_lo: float = 50.0, f_hi: float = 16000.0) -> np.ndarray:
    """Build unit-area triangular Glasberg-Moore ERB critical-band filterbank (n_bands, n_bins)."""
    freqs = np.fft.rfftfreq(n_fft, 1.0 / FS)
    erb_lo = 21.4 * math.log10(1.0 + 0.00437 * f_lo)
    erb_hi = 21.4 * math.log10(1.0 + 0.00437 * min(f_hi, 0.45 * FS))
    erb_pts = np.linspace(erb_lo, erb_hi, n_bands + 2)
    hz_pts = (10.0 ** (erb_pts / 21.4) - 1.0) / 0.00437
    fb = np.zeros((n_bands, len(freqs)), dtype=np.float64)
    for b in range(n_bands):
        fl, fc, fh = hz_pts[b], hz_pts[b + 1], hz_pts[b + 2]
        up = (freqs >= fl) & (freqs <= fc)
        dn = (freqs > fc) & (freqs <= fh)
        if fc > fl:
            fb[b, up] = (freqs[up] - fl) / (fc - fl)
        if fh > fc:
            fb[b, dn] = (fh - freqs[dn]) / (fh - fc)
        s = float(np.sum(fb[b]))
        if s > 0.0:
            fb[b] /= s
    return fb


def phase_sync_residual_critband(
    x_mono: np.ndarray,
    f0_10ms: np.ndarray,
    cm_10ms: np.ndarray,
    active_10ms: np.ndarray,
    fb_erb: np.ndarray,
    hop: int = 480,
    n_win: int = 1024,
) -> tuple[np.ndarray, float]:
    """Compute critical-band residual spectrum (dB) via weighted-LS phase-sync harmonic subtraction."""
    n_frames = min(len(active_10ms), len(f0_10ms), max(0, (len(x_mono) - n_win) // hop + 1))
    n_bands = fb_erb.shape[0]
    res_db = np.full((n_frames, n_bands), -120.0, dtype=np.float64)
    if n_frames == 0:
        return res_db, float("nan")

    win = np.hanning(n_win)
    w_norm = max(float(np.sum(win * win)), 1e-12)
    t_c = (np.arange(n_win, dtype=np.float64) - 0.5 * (n_win - 1)) / float(FS)
    act_idx = np.flatnonzero(active_10ms[:n_frames])
    if len(act_idx) == 0:
        return res_db, float("nan")

    raw_frames = x_mono[act_idx[:, None] * hop + np.arange(n_win)[None, :]]
    # Refine f0 on voiced frames via H1..H6 comb on 8192-pt FFT for < -50 dB leakage
    f0_act = f0_10ms[act_idx].copy()
    cm_act = cm_10ms[act_idx]
    v_sub = np.flatnonzero((f0_act > 35.0) & (cm_act < 0.28))
    if len(v_sub) > 0:
        f0_act[v_sub] = refine_f0_comb_batch(raw_frames[v_sub], f0_act[v_sub], win, n_fft=8192)

    tot_sig_e = 0.0
    tot_res_e = 0.0
    res_frames_w = raw_frames * win[None, :]
    for row_i, t_i in enumerate(act_idx):
        seg = raw_frames[row_i]
        tot_sig_e += float(np.sum(win * seg * seg))
        f0 = float(f0_act[row_i])
        if f0 > 35.0 and float(cm_act[row_i]) < 0.28:
            k_max = min(40, int(min(15500.0, 0.45 * FS) / f0))
            if k_max >= 1:
                ks = np.arange(1, k_max + 1, dtype=np.float64)
                ang = (2.0 * math.pi) * (ks[:, None] * f0) * t_c[None, :]
                C = np.cos(ang)
                S = np.sin(ang)
                Cw = C * win[None, :]
                Sw = S * win[None, :]
                reg = 1e-8 * np.eye(k_max)
                c_coef = np.linalg.solve(Cw @ C.T + reg, Cw @ seg)
                s_coef = np.linalg.solve(Sw @ S.T + reg, Sw @ seg)
                res = seg - (c_coef @ C + s_coef @ S)
                res_frames_w[row_i] = res * win
                tot_res_e += float(np.sum(win * res * res))
            else:
                tot_res_e += float(np.sum(win * seg * seg))
        else:
            tot_res_e += float(np.sum(win * seg * seg))

    P_res = (np.abs(np.fft.rfft(res_frames_w, n=n_win, axis=1)) ** 2) / w_norm
    E_band = np.maximum(P_res @ fb_erb.T, 1e-14)
    res_db[act_idx] = 10.0 * np.log10(E_band)
    res_ratio_db = 10.0 * math.log10(max(tot_res_e, 1e-18) / max(tot_sig_e, 1e-18))
    return res_db, res_ratio_db


def _wrap_deg(a_deg: float, b_deg: float) -> float:
    """Smallest signed angular difference a_deg - b_deg in [-180, 180]."""
    d = (a_deg - b_deg + 180.0) % 360.0 - 180.0
    return float(d)


def analyze_pair(
    name: str,
    real_wav: str,
    pms_wav: str,
    start_s: float = 0.0,
    dur_s: float | None = None,
    midi_lo: int = 44,
    midi_hi: int = 100,
) -> dict:
    """Run 4-cue perceptual decomposition on a (real_wav, pms_wav) pair."""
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

    active_mel_db = D.active_log_mel_distance_db(real_norm, pms_norm)
    active_10ms = D.active_mel_frame_mask(real_norm, threshold_db=-40.0)

    real_mono, lr_r = to_mono_safe(real_norm)
    pms_mono, lr_p = to_mono_safe(pms_norm)
    # Match mono RMS cleanly when lr_corr < 0.2 single-channel selection is active
    r_rms = float(np.sqrt(np.mean(real_mono * real_mono)))
    p_rms = float(np.sqrt(np.mean(pms_mono * pms_mono)))
    if r_rms > 1e-12 and p_rms > 1e-12:
        pms_mono = pms_mono * (r_rms / p_rms)

    f0_r, cm_r = track_f0_yin(real_mono, midi_lo, midi_hi, hop=480, win=2048)
    f0_p, cm_p = track_f0_yin(pms_mono, midi_lo, midi_hi, hop=480, win=2048)

    # Extract 5 ms (200 Hz) fractional-f0 complex phasors H1..H8
    h_db_r, h_phi_r, v5_r, f0_5_r = extract_harmonics_5ms(real_mono, f0_r, cm_r, active_10ms, max_h=8)
    h_db_p, h_phi_p, v5_p, f0_5_p = extract_harmonics_5ms(pms_mono, f0_p, cm_p, active_10ms, max_h=8)

    n5 = min(len(h_db_r), len(h_db_p))
    both_v5 = v5_r[:n5] & v5_p[:n5]
    # Keep frames with pitch match <= 80 cents when abundant, else any active voiced real frames
    pitch_ok = np.abs(1200.0 * np.log2(np.maximum(f0_5_p[:n5], 1.0) / np.maximum(f0_5_r[:n5], 1.0))) <= 80.0
    mask_h = both_v5 & pitch_ok
    if int(np.sum(mask_h)) < 10:
        mask_h = v5_r[:n5]

    # Cue 1: Mean H1..H8 Harmonic Balance MAE (dB)
    # Demean across valid harmonics k=1..8 so metric is gain-invariant and treats H1 symmetrically.
    med_r = np.full(8, np.nan, dtype=np.float64)
    med_p = np.full(8, np.nan, dtype=np.float64)
    if int(np.sum(mask_h)) >= 3:
        with np.errstate(all="ignore"):
            med_r = np.nanmedian(h_db_r[:n5][mask_h], axis=0)
            med_p = np.nanmedian(h_db_p[:n5][mask_h], axis=0)
    valid_h = np.isfinite(med_r) & np.isfinite(med_p)
    if np.any(valid_h):
        bal_r = med_r[valid_h] - np.mean(med_r[valid_h])
        bal_p = med_p[valid_h] - np.mean(med_p[valid_h])
        h1_h8_bal_mae_db = float(np.mean(np.abs(bal_p - bal_r)))
    else:
        h1_h8_bal_mae_db = float("nan")

    h2_rel_r = float(med_r[1] - med_r[0]) if (np.isfinite(med_r[0]) and np.isfinite(med_r[1])) else float("nan")
    h2_rel_p = float(med_p[1] - med_p[0]) if (np.isfinite(med_p[0]) and np.isfinite(med_p[1])) else float("nan")
    h4_rel_r = float(med_r[3] - med_r[0]) if (np.isfinite(med_r[0]) and np.isfinite(med_r[3])) else float("nan")
    h4_rel_p = float(med_p[3] - med_p[0]) if (np.isfinite(med_p[0]) and np.isfinite(med_p[3])) else float("nan")

    # Cue 2: 7-30 Hz Moving Grain (H2/H1 & H4/H1 modulation RMS dB, Real vs PMS)
    # Break sustained segments whenever note pitch jumps > 80 cents so note switches don't ring.
    def _steady_seg_mask(v_arr, f0_arr):
        m = v_arr.copy()
        for t in range(1, len(m)):
            if m[t] and m[t - 1]:
                if abs(1200.0 * math.log2(max(f0_arr[t], 1.0) / max(f0_arr[t - 1], 1.0))) > 80.0:
                    m[t] = False
        return m

    seg_r = _steady_seg_mask(v5_r, f0_5_r)
    seg_p = _steady_seg_mask(v5_p, f0_5_p)
    h2_mod_r = bandpass_7_30_hz_rms(h_db_r[:, 1] - h_db_r[:, 0], seg_r)
    h4_mod_r = bandpass_7_30_hz_rms(h_db_r[:, 3] - h_db_r[:, 0], seg_r)
    h2_mod_p = bandpass_7_30_hz_rms(h_db_p[:, 1] - h_db_p[:, 0], seg_p)
    h4_mod_p = bandpass_7_30_hz_rms(h_db_p[:, 3] - h_db_p[:, 0], seg_p)

    # Cue 3: Relative Harmonic Phase (angle(H2)-2*H1, angle(H4)-4*H1, Real vs PMS)
    def _rel_phase_stats(h_phi, mask, k):
        p1 = h_phi[: len(mask), 0]
        pk = h_phi[: len(mask), k - 1]
        ok = mask & np.isfinite(p1) & np.isfinite(pk)
        if int(np.sum(ok)) < 5:
            return float("nan"), 0.0
        z = np.mean(np.exp(1j * (pk[ok] - k * p1[ok])))
        return float(math.degrees(np.angle(z))), float(np.abs(z))

    phi2_r, plv2_r = _rel_phase_stats(h_phi_r, v5_r[:n5] & pitch_ok if np.any(mask_h) else v5_r, 2)
    phi4_r, plv4_r = _rel_phase_stats(h_phi_r, v5_r[:n5] & pitch_ok if np.any(mask_h) else v5_r, 4)
    phi2_p, plv2_p = _rel_phase_stats(h_phi_p, v5_p[:n5] & pitch_ok if np.any(mask_h) else v5_p, 2)
    phi4_p, plv4_p = _rel_phase_stats(h_phi_p, v5_p[:n5] & pitch_ok if np.any(mask_h) else v5_p, 4)

    # Cue 4: Phase-Synchronous Critical-Band Residual Noise L1 (dB)
    fb_erb = build_erb_filterbank(n_fft=1024, n_bands=24, f_lo=50.0, f_hi=16000.0)
    res_r_db, res_ratio_r_db = phase_sync_residual_critband(real_mono, f0_r, cm_r, active_10ms, fb_erb)
    res_p_db, res_ratio_p_db = phase_sync_residual_critband(pms_mono, f0_p, cm_p, active_10ms, fb_erb)
    n10 = min(len(res_r_db), len(res_p_db), len(active_10ms))
    act10 = active_10ms[:n10]
    if np.any(act10):
        Rr = res_r_db[:n10][act10]
        Rp = res_p_db[:n10][act10]
        pk_res = float(np.max(Rr))
        fl_res = pk_res - 55.0
        bands = np.maximum(Rr, Rp).max(axis=0) > fl_res + 3.0
        if np.any(bands):
            crit_res_l1_db = float(np.mean(np.abs(np.maximum(Rp[:, bands], fl_res) - np.maximum(Rr[:, bands], fl_res))))
        else:
            crit_res_l1_db = float(np.mean(np.abs(np.maximum(Rp, fl_res) - np.maximum(Rr, fl_res))))
    else:
        crit_res_l1_db = float("nan")

    return {
        "demo": name,
        "dur_s": round(len(real_norm) / float(FS), 2),
        "active_log_mel_db": round(float(active_mel_db), 3),
        "cue1_h1_h8_balance_mae_db": round(h1_h8_bal_mae_db, 2) if np.isfinite(h1_h8_bal_mae_db) else None,
        "cue1_h2_h1_real_db": round(h2_rel_r, 1) if np.isfinite(h2_rel_r) else None,
        "cue1_h2_h1_pms_db": round(h2_rel_p, 1) if np.isfinite(h2_rel_p) else None,
        "cue1_h4_h1_real_db": round(h4_rel_r, 1) if np.isfinite(h4_rel_r) else None,
        "cue1_h4_h1_pms_db": round(h4_rel_p, 1) if np.isfinite(h4_rel_p) else None,
        "cue2_h2_mod_real_db": round(h2_mod_r, 2) if np.isfinite(h2_mod_r) else None,
        "cue2_h2_mod_pms_db": round(h2_mod_p, 2) if np.isfinite(h2_mod_p) else None,
        "cue2_h4_mod_real_db": round(h4_mod_r, 2) if np.isfinite(h4_mod_r) else None,
        "cue2_h4_mod_pms_db": round(h4_mod_p, 2) if np.isfinite(h4_mod_p) else None,
        "cue3_phi2_real_deg": round(phi2_r, 1) if np.isfinite(phi2_r) else None,
        "cue3_phi2_pms_deg": round(phi2_p, 1) if np.isfinite(phi2_p) else None,
        "cue3_phi4_real_deg": round(phi4_r, 1) if np.isfinite(phi4_r) else None,
        "cue3_phi4_pms_deg": round(phi4_p, 1) if np.isfinite(phi4_p) else None,
        "cue3_phi2_err_deg": round(abs(_wrap_deg(phi2_p, phi2_r)), 1) if (np.isfinite(phi2_r) and np.isfinite(phi2_p)) else None,
        "cue3_phi4_err_deg": round(abs(_wrap_deg(phi4_p, phi4_r)), 1) if (np.isfinite(phi4_r) and np.isfinite(phi4_p)) else None,
        "cue3_plv2_real": round(plv2_r, 2),
        "cue3_plv2_pms": round(plv2_p, 2),
        "cue3_plv4_real": round(plv4_r, 2),
        "cue3_plv4_pms": round(plv4_p, 2),
        "cue4_critband_res_l1_db": round(crit_res_l1_db, 2) if np.isfinite(crit_res_l1_db) else None,
        "cue4_res_ratio_real_db": round(res_ratio_r_db, 1) if np.isfinite(res_ratio_r_db) else None,
        "cue4_res_ratio_pms_db": round(res_ratio_p_db, 1) if np.isfinite(res_ratio_p_db) else None,
    }


def synthesize_ablation_clips(
    real_wav: str,
    pms_wav: str,
    out_dir: str,
    start_s: float = 0.0,
    dur_s: float = 3.0,
    midi_lo: int = 44,
    midi_hi: int = 100,
    mask_width_rel: float = 0.25,
) -> dict:
    """MOONSHOTS.md #1 offline 3-cue listening ablation + zero-intervention check.

    Writes 4 matched clips from the same PMS take:
      - 00_zero_intervention.wav (analysis-resynthesis identity check)
      - 01_cue1_mean_h2_h6.wav   (mean H2..H6 magnitude balance matched to Real)
      - 02_cue2_partial_motion.wav (de-meaned H2..H6 temporal motion grafted from Real, PMS phase kept)
      - 03_cue3_critband_noise.wav (fresh noise shaped to Real critical-band residual envelope)
    """
    os.makedirs(out_dir, exist_ok=True)
    full_real = D.load_wav_48k(real_wav)
    i0 = max(0, int(round(start_s * FS)))
    i1 = min(len(full_real), int(round((start_s + dur_s) * FS)))
    real_sl = D.normalize_rms(full_real[i0:i1], D.TARGET_RMS_DBFS)
    pms_raw = D.load_wav_48k(pms_wav)[i0:i1]
    if len(pms_raw) < len(real_sl):
        pms_raw = np.pad(pms_raw, ((0, len(real_sl) - len(pms_raw)), (0, 0)))
    pms_sl = D.normalize_rms(pms_raw[: len(real_sl)], D.rms_db(real_sl))

    real_m, _ = to_mono_safe(real_sl)
    pms_m, _ = to_mono_safe(pms_sl)
    n_sig = len(pms_m)
    win_len = 2048
    hop = 512  # 75% overlap Hann COLA
    win = np.hanning(win_len)
    n_stft = max(1, (n_sig - win_len) // hop + 1)
    idx = np.arange(win_len)[None, :] + hop * np.arange(n_stft)[:, None]
    frames_r = real_m[idx]
    frames_p = pms_m[idx]

    f0_r, cm_r = track_f0_yin(real_m, midi_lo, midi_hi, hop=480, win=2048)
    f0_p, cm_p = track_f0_yin(pms_m, midi_lo, midi_hi, hop=480, win=2048)
    t_stft = (np.arange(n_stft) * hop + win_len // 2) / float(FS)
    t_10r = (np.arange(len(f0_r)) * 480 + 1024) / float(FS)
    t_10p = (np.arange(len(f0_p)) * 480 + 1024) / float(FS)
    f0_st_r = np.interp(t_stft, t_10r, f0_r, left=0.0, right=0.0) if len(f0_r) else np.zeros(n_stft)
    f0_st_p = np.interp(t_stft, t_10p, f0_p, left=0.0, right=0.0) if len(f0_p) else np.zeros(n_stft)
    f0_st_r = refine_f0_comb_batch(frames_r, f0_st_r, win, n_fft=8192)
    f0_st_p = refine_f0_comb_batch(frames_p, f0_st_p, win, n_fft=8192)

    X_r = np.fft.rfft(frames_r * win[None, :], axis=1)
    X_p = np.fft.rfft(frames_p * win[None, :], axis=1)
    freqs = np.fft.rfftfreq(win_len, 1.0 / FS)
    df = FS / float(win_len)

    def _istft(S: np.ndarray) -> np.ndarray:
        y = np.zeros(n_sig, dtype=np.float64)
        wsum = np.zeros(n_sig, dtype=np.float64)
        xf = np.fft.irfft(S, n=win_len, axis=1) * win[None, :]
        w2 = win * win
        for i in range(n_stft):
            s0 = i * hop
            y[s0 : s0 + win_len] += xf[i]
            wsum[s0 : s0 + win_len] += w2
        return np.where(wsum > 1e-8, y / np.maximum(wsum, 1e-8), pms_m)

    # Zero-intervention analysis-resynthesis check
    y_zero = _istft(X_p)
    err_zero = float(np.sqrt(np.mean((y_zero - pms_m) ** 2)))
    sig_rms = float(np.sqrt(np.mean(pms_m * pms_m)))
    zero_snr_db = 20.0 * math.log10(max(sig_rms, 1e-12) / max(err_zero, 1e-12))
    D.write_wav_pcm16(os.path.join(out_dir, "00_zero_intervention.wav"), D.normalize_rms(y_zero, D.TARGET_RMS_DBFS))

    # Track per-frame H1..H6 gain ratios in dB for Real and PMS
    h_r = np.full((n_stft, 6), np.nan, dtype=np.float64)
    h_p = np.full((n_stft, 6), np.nan, dtype=np.float64)
    harm_bins_p = np.zeros_like(X_p, dtype=bool)
    harm_bins_r = np.zeros_like(X_r, dtype=bool)
    for i in range(n_stft):
        fr, fp = float(f0_st_r[i]), float(f0_st_p[i])
        if fr > 35.0:
            bw_r = max(mask_width_rel * fr, 22.0)
            for k in range(1, min(40, int(0.45 * FS / fr)) + 1):
                b0 = max(1, int((k * fr - bw_r) / df))
                b1 = min(X_r.shape[1] - 1, int((k * fr + bw_r) / df))
                harm_bins_r[i, b0 : b1 + 1] = True
                if k <= 6 and b1 >= b0:
                    h_r[i, k - 1] = 20.0 * math.log10(max(float(np.max(np.abs(X_r[i, b0 : b1 + 1]))), 1e-12))
        if fp > 35.0:
            bw_p = max(mask_width_rel * fp, 22.0)
            for k in range(1, min(40, int(0.45 * FS / fp)) + 1):
                b0 = max(1, int((k * fp - bw_p) / df))
                b1 = min(X_p.shape[1] - 1, int((k * fp + bw_p) / df))
                harm_bins_p[i, b0 : b1 + 1] = True
                if k <= 6 and b1 >= b0:
                    h_p[i, k - 1] = 20.0 * math.log10(max(float(np.max(np.abs(X_p[i, b0 : b1 + 1]))), 1e-12))

    # Cue 1: Mean H2..H6 magnitude balance swap (preserve PMS phase, envelope, motion, residual)
    rel_r = h_r[:, 1:] - h_r[:, :1]
    rel_p = h_p[:, 1:] - h_p[:, :1]
    with np.errstate(all="ignore"):
        delta_mean_db = np.nan_to_num(np.nanmedian(rel_r, axis=0) - np.nanmedian(rel_p, axis=0), nan=0.0)
    delta_mean_db = np.clip(delta_mean_db, -18.0, 18.0)

    X_cue1 = X_p.copy()
    for i in range(n_stft):
        fp = float(f0_st_p[i])
        if fp <= 35.0:
            continue
        bw_p = max(mask_width_rel * fp, 22.0)
        for k in range(2, 7):
            b0 = max(1, int((k * fp - bw_p) / df))
            b1 = min(X_p.shape[1] - 1, int((k * fp + bw_p) / df))
            if b1 >= b0:
                X_cue1[i, b0 : b1 + 1] *= 10.0 ** (delta_mean_db[k - 2] / 20.0)
    y_cue1 = _istft(X_cue1)
    D.write_wav_pcm16(os.path.join(out_dir, "01_cue1_mean_h2_h6.wav"), D.normalize_rms(y_cue1, D.TARGET_RMS_DBFS))

    # Cue 2: De-meaned H2..H6 temporal motion graft (preserve PMS mean level and PMS phase)
    with np.errstate(all="ignore"):
        mot_r = rel_r - np.nanmedian(rel_r, axis=0, keepdims=True)
        mot_p = rel_p - np.nanmedian(rel_p, axis=0, keepdims=True)
    delta_mot_db = np.clip(np.nan_to_num(mot_r - mot_p, nan=0.0), -12.0, 12.0)
    X_cue2 = X_p.copy()
    for i in range(n_stft):
        fp = float(f0_st_p[i])
        if fp <= 35.0:
            continue
        bw_p = max(mask_width_rel * fp, 22.0)
        for k in range(2, 7):
            b0 = max(1, int((k * fp - bw_p) / df))
            b1 = min(X_p.shape[1] - 1, int((k * fp + bw_p) / df))
            if b1 >= b0:
                X_cue2[i, b0 : b1 + 1] *= 10.0 ** (delta_mot_db[i, k - 2] / 20.0)
    y_cue2 = _istft(X_cue2)
    D.write_wav_pcm16(os.path.join(out_dir, "02_cue2_partial_motion.wav"), D.normalize_rms(y_cue2, D.TARGET_RMS_DBFS))

    # Cue 3: Fresh noise realization fitted to Real critical-band residual envelope
    fb_erb = build_erb_filterbank(n_fft=win_len, n_bands=24, f_lo=50.0, f_hi=16000.0)
    R_r_mag = np.where(harm_bins_r, 0.0, np.abs(X_r))
    # Interpolate Real residual magnitude smoothly across notched harmonic gaps via ERB projection
    E_r_erb = (R_r_mag ** 2) @ fb_erb.T  # (T, 24)
    # Reconstruct smooth critical-band spectral envelope per bin
    fb_sum = np.maximum(np.sum(fb_erb, axis=0), 1e-12)
    env_r_psd = (E_r_erb @ fb_erb) / fb_sum[None, :]
    rng = np.random.default_rng(2026)
    noise_time = rng.standard_normal(n_sig)
    X_nz = np.fft.rfft(noise_time[idx] * win[None, :], axis=1)
    nz_mag = np.sqrt(np.maximum(env_r_psd, 0.0)) * (np.abs(X_nz) / np.maximum(np.sqrt(np.mean(np.abs(X_nz) ** 2, axis=1, keepdims=True)), 1e-12))
    X_nz_shaped = nz_mag * np.exp(1j * np.angle(X_nz))
    X_cue3 = np.where(harm_bins_p, X_p, X_nz_shaped)
    y_cue3 = _istft(X_cue3)
    D.write_wav_pcm16(os.path.join(out_dir, "03_cue3_critband_noise.wav"), D.normalize_rms(y_cue3, D.TARGET_RMS_DBFS))

    return {
        "zero_intervention_snr_db": round(zero_snr_db, 2),
        "cue1_delta_h2_h6_db": [round(float(x), 2) for x in delta_mean_db],
        "out_dir": os.path.abspath(out_dir),
    }


def _fmt_pair(a, b, fmt=".2f", suffix=""):
    if a is None or b is None:
        return "n/a"
    return f"{format(a, fmt)}/{format(b, fmt)}{suffix}"


def print_table(rows: list[dict]) -> None:
    print(
        f"\n{'Demo':<24} | {'actMel':>6} | {'H1-8MAE':>7} | {'H2mod(R/P)':>10} | {'H4mod(R/P)':>10} | "
        f"{'phi2(R/P)':>12} | {'phi4(R/P)':>12} | {'ResL1':>6} | {'Res%(R/P)':>11}"
    )
    print("-" * 124)
    for r in rows:
        mel_s = f"{r['active_log_mel_db']:.3f}"
        h_s = f"{r['cue1_h1_h8_balance_mae_db']:.2f}" if r["cue1_h1_h8_balance_mae_db"] is not None else "n/a"
        h2m = _fmt_pair(r["cue2_h2_mod_real_db"], r["cue2_h2_mod_pms_db"], ".2f")
        h4m = _fmt_pair(r["cue2_h4_mod_real_db"], r["cue2_h4_mod_pms_db"], ".2f")
        p2 = _fmt_pair(r["cue3_phi2_real_deg"], r["cue3_phi2_pms_deg"], "+.0f", "°")
        p4 = _fmt_pair(r["cue3_phi4_real_deg"], r["cue3_phi4_pms_deg"], "+.0f", "°")
        rl1 = f"{r['cue4_critband_res_l1_db']:.2f}" if r["cue4_critband_res_l1_db"] is not None else "n/a"
        rr = _fmt_pair(r["cue4_res_ratio_real_db"], r["cue4_res_ratio_pms_db"], ".1f")
        print(
            f"{r['demo']:<24} | {mel_s:>6} | {h_s:>7} | {h2m:>10} | {h4m:>10} | "
            f"{p2:>12} | {p4:>12} | {rl1:>6} | {rr:>11}"
        )


def main() -> None:
    p = argparse.ArgumentParser(description="Pure-NumPy 3-cue offline perceptual gap probe (MOONSHOTS.md #1).")
    p.add_argument("--demos-dir", default=os.path.join(REPO_ROOT, "out", "pms_demos"), help="Root directory of demos")
    p.add_argument("--demo", action="append", default=[], help="Filter to specific demo name(s)")
    p.add_argument("--real", default=None, help="Custom real WAV path")
    p.add_argument("--pms", default=None, help="Custom PMS WAV path")
    p.add_argument("--start", type=float, default=0.0, help="Start time (s) for custom pair")
    p.add_argument("--dur", type=float, default=None, help="Duration (s) for custom pair")
    p.add_argument("--midi-lo", type=int, default=44, help="MIDI lower bound for custom pair")
    p.add_argument("--midi-hi", type=int, default=100, help="MIDI upper bound for custom pair")
    p.add_argument("--ablate-dir", default=None, help="Optional dir to write 3 offline cue-replaced listening clips")
    p.add_argument("--window", type=float, nargs=2, default=None, metavar=("T0", "T1"), help="Window (s) for --ablate-dir")
    p.add_argument("--json", default=None, help="Optional path to save full JSON report")
    args = p.parse_args()

    t_start = time.perf_counter()
    results = []

    if args.real and args.pms:
        name = Path(args.pms).stem
        res = analyze_pair(name, args.real, args.pms, start_s=args.start, dur_s=args.dur, midi_lo=args.midi_lo, midi_hi=args.midi_hi)
        results.append(res)
        if args.ablate_dir:
            w0 = args.window[0] if args.window else args.start
            wd = (args.window[1] - args.window[0]) if args.window else (args.dur or 3.0)
            abl = synthesize_ablation_clips(args.real, args.pms, args.ablate_dir, start_s=w0, dur_s=wd, midi_lo=args.midi_lo, midi_hi=args.midi_hi)
            res["ablation"] = abl
    else:
        demos_root = Path(args.demos_dir)
        targets = args.demo if args.demo else list(ALL_DEMOS)
        for name in targets:
            meta_p = demos_root / name / "controls_used.json"
            pms_p = demos_root / name / "02_pms_duplicate.wav"
            if not meta_p.is_file() or not pms_p.is_file():
                continue
            meta = json.loads(meta_p.read_text(encoding="utf-8"))
            real_p = meta.get("real_wav") or meta.get("ref_wav")
            if not real_p or not os.path.isfile(real_p):
                continue
            mlo, mhi = meta.get("midi_range", [44, 100])
            res = analyze_pair(
                name,
                real_p,
                str(pms_p),
                start_s=float(meta.get("start_s", 0.0)),
                dur_s=float(meta["dur_s"]) if meta.get("dur_s") is not None else None,
                midi_lo=int(mlo),
                midi_hi=int(mhi),
            )
            if args.ablate_dir and len(targets) == 1:
                w0 = args.window[0] if args.window else float(meta.get("start_s", 0.0))
                wd = (args.window[1] - args.window[0]) if args.window else min(4.0, float(meta.get("dur_s", 4.0)))
                res["ablation"] = synthesize_ablation_clips(
                    real_p, str(pms_p), args.ablate_dir, start_s=w0, dur_s=wd, midi_lo=int(mlo), midi_hi=int(mhi)
                )
            results.append(res)

    print_table(results)
    elapsed = time.perf_counter() - t_start
    print(f"\nAnalyzed {len(results)} demo(s) in {elapsed:.2f}s (pure NumPy).")

    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps({"elapsed_s": round(elapsed, 2), "demos": results}, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
