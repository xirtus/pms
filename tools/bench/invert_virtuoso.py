#!/usr/bin/env python3
"""Moonshot 2: Closed-Loop Inverse-Rendering Virtuoso for PMS Instruments.

Takes a real reference solo WAV and a PMS instrument id, then runs a 4-stage
closed-loop feedback pipeline against `target/release/pms_bench`:

  Stage 1: Exact Lag Alignment (+ Closed-Loop Sub-Cent Pitch Feedback)
           Cross-correlates 5 ms envelopes and refines exact active log-mel lag
           to within +-2 ms (shifting event timestamps / trimming lead-in), then
           applies damped closed-loop pitch-bend feedback to crush >50c errors.
  Stage 2: Closed-Loop Iterative CC11 Envelope Inversion (4-6 rounds)
           Measures 10 ms active frame energy error delta_db(t) = real - pms
           and applies smooth damped monotone feedback updates to CC11(t)
           (testing parallel gain/smoothing steps per round) until eMAE < 1 dB.
  Stage 3: Closed-Loop Multi-Control Time-Varying Trajectory Optimization
           Estimates exact per-frame, per-band local spectral Jacobians J[t,b,c]
           for 5 physical expressive controls + CC11 in one parallel pms_bench
           batch, solves L1-IRLS regularized spline updates at 40-100 ms knots,
           and sweeps parallel step/smoothness candidates while enforcing the
           zero-crackle guard (d2 > 0.25 == 0).
  Stage 4: Export 02_pms_duplicate.wav, performance.events, and controls_used.json
           (exact schema expected by tools/bench/mel_autopsy.py).

Usage:
  uv run --with numpy python3 tools/bench/invert_virtuoso.py \
      --ref <wav> --instrument <id> --out-dir <dir> \
      [--controls-json <path>] [--rounds 4] [--workers 8]
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B
import duplicate_cc0_solo as D
import non_note_isolate as NNI
import phys_fit as PF

FS = D.FS
BIN = D.BIN
RENDER_SEED = D.RENDER_SEED
CRACKLE_D2_THRESH = 0.25

# Curated 5-control time-varying expressive palettes (exact pms-edu control IDs)
INSTRUMENT_TRAJ_CONTROLS = {
    "bb_trumpet": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "c_trumpet": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "piccolo_trumpet": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "cornet": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "flugelhorn": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "french_horn": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "trombone": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "alto_sax": ["subtone", "formant_shift", "embouchure", "throat", "breath_noise"],
    "tenor_sax": ["subtone", "formant_shift", "embouchure", "throat", "breath_noise"],
    "soprano_sax": ["subtone", "formant_shift", "embouchure", "throat", "breath_noise"],
    "baritone_sax": ["subtone", "formant_shift", "embouchure", "throat", "breath_noise"],
    "solo_violin": ["bow_position", "bow_pressure", "brightness", "bow_noise", "fullness"],
    "violin": ["bow_position", "bow_pressure", "brightness", "bow_noise", "fullness"],
    "viola": ["bow_position", "bow_pressure", "brightness", "bow_noise", "fullness"],
    "cello": ["bow_position", "bow_pressure", "brightness", "bow_noise", "fullness"],
    "double_bass": ["bow_position", "bow_pressure", "brightness", "bow_noise", "fullness"],
}

FAMILY_TRAJ_CONTROLS = {
    "brass": ["brassiness", "formant", "lip_tension", "breath_noise", "mouthpiece_depth"],
    "reeds": ["subtone", "formant_shift", "embouchure", "throat", "breath_noise"],
    "strings": ["bow_position", "bow_pressure", "brightness", "bow_noise", "fullness"],
    "flutes": ["brightness", "formant", "jet_angle", "breath_noise", "air_tone"],
}

FAMILY_WARMSTART_CONTROLS = {
    # Keep formant / formant_shift neutral in Stage 0 so Stage 3's time-varying solver
    # never gets trapped in a steep formant local minimum (e.g. trumpet_taps 4.552 vs 4.501 dB).
    "brass": ["room", "brassiness", "lip_tension"],
    "reeds": ["room", "subtone", "embouchure"],
    "strings": ["room", "brightness", "fullness", "bow_position"],
    "flutes": ["room", "brightness", "jet_angle"],
}


def select_traj_controls(instrument_id, family, avail_ids, max_controls=5):
    """Select verified continuous expressive controls for time-varying optimization."""
    avail = set(avail_ids)
    preferred = list(INSTRUMENT_TRAJ_CONTROLS.get(instrument_id, []))
    if not preferred:
        preferred = list(FAMILY_TRAJ_CONTROLS.get((family or "").lower(), []))
    selected = [c for c in preferred if c in avail]
    if len(selected) < max_controls:
        for pool in (PF.EXCITATION_CONTROLS, PF.TONE_RADIATION_CONTROLS):
            for cid in pool:
                if cid in avail and cid not in selected and cid not in PF.EXCLUDED_IDS:
                    selected.append(cid)
                    if len(selected) >= max_controls:
                        break
            if len(selected) >= max_controls:
                break
    return selected[:max_controls]


def _pchip_interp_1d(x_eval, x_knots, y_knots):
    """Pure-NumPy Fritsch-Carlson monotone piecewise-cubic Hermite interpolation (PCHIP).

    Zero overshoot, C1 smooth, and when evaluated on a dense 5 ms grid with light
    zero-phase Gaussian smoothing yields a C2-smooth control stream with zero
    18 ms knot-stepping FM sidebands around H2.
    """
    xk = np.asarray(x_knots, dtype=np.float64)
    yk = np.asarray(y_knots, dtype=np.float64)
    xe = np.asarray(x_eval, dtype=np.float64)
    n = len(xk)
    if n == 0:
        return np.zeros_like(xe)
    if n == 1:
        return np.full_like(xe, yk[0])
    if n == 2:
        return np.interp(xe, xk, yk)

    h = np.diff(xk)
    h = np.maximum(h, 1e-9)
    delta = np.diff(yk) / h

    d = np.zeros(n, dtype=np.float64)
    # Interior slopes: weighted harmonic mean where adjacent slopes agree in sign
    same_sign = (delta[:-1] * delta[1:]) > 0.0
    w1 = 2.0 * h[1:] + h[:-1]
    w2 = h[1:] + 2.0 * h[:-1]
    for i in range(n - 2):
        if same_sign[i]:
            d[i + 1] = (w1[i] + w2[i]) / (w1[i] / delta[i] + w2[i] / delta[i + 1])

    # Endpoint slopes (shape-preserving one-sided 3-point formula)
    d0 = ((2.0 * h[0] + h[1]) * delta[0] - h[0] * delta[1]) / (h[0] + h[1])
    if d0 * delta[0] <= 0.0:
        d0 = 0.0
    elif (delta[0] * delta[1] < 0.0) and (abs(d0) > abs(3.0 * delta[0])):
        d0 = 3.0 * delta[0]
    d[0] = d0

    dn = ((2.0 * h[-1] + h[-2]) * delta[-1] - h[-1] * delta[-2]) / (h[-1] + h[-2])
    if dn * delta[-1] <= 0.0:
        dn = 0.0
    elif (delta[-1] * delta[-2] < 0.0) and (abs(dn) > abs(3.0 * delta[-1])):
        dn = 3.0 * delta[-1]
    d[-1] = dn

    # Evaluate cubic Hermite basis on xe
    xe_c = np.clip(xe, xk[0], xk[-1])
    idx = np.clip(np.searchsorted(xk, xe_c, side="right") - 1, 0, n - 2)
    hi = h[idx]
    t = (xe_c - xk[idx]) / hi
    t2 = t * t
    t3 = t2 * t
    h00 = 2.0 * t3 - 3.0 * t2 + 1.0
    h10 = t3 - 2.0 * t2 + t
    h01 = -2.0 * t3 + 3.0 * t2
    h11 = t3 - t2
    return h00 * yk[idx] + h10 * hi * d[idx] + h01 * yk[idx + 1] + h11 * hi * d[idx + 1]


def gaussian_smooth_1d(x, sigma_samples):
    """Zero-phase edge-padded 1D Gaussian smoothing."""
    arr = np.asarray(x, dtype=np.float64)
    if len(arr) < 3 or sigma_samples <= 0.15:
        return arr.copy()
    rad = max(1, int(math.ceil(3.0 * sigma_samples)))
    offs = np.arange(-rad, rad + 1, dtype=np.float64)
    kern = np.exp(-0.5 * (offs / sigma_samples) ** 2)
    kern /= np.sum(kern)
    return np.convolve(np.pad(arr, (rad, rad), mode="edge"), kern, mode="valid")


def crackle_metrics(audio):
    """Return (crackle_count_d2_gt_025, max_abs_d2) on stereo float64 audio."""
    if len(audio) < 3:
        return 0, 0.0
    d2 = np.abs(np.diff(audio, n=2, axis=0))
    return int(np.sum(d2 > CRACKLE_D2_THRESH)), float(np.max(d2))


def shift_audio_samples(audio, shift_samples):
    """Shift candidate audio by shift_samples (+ = advance late audio, - = delay early)."""
    n = len(audio)
    out = np.zeros_like(audio)
    if shift_samples > 0:
        if shift_samples < n:
            out[: n - shift_samples] = audio[shift_samples:]
    elif shift_samples < 0:
        k = -shift_samples
        if k < n:
            out[k:] = audio[: n - k]
    else:
        out[:] = audio
    return out


def env_5ms_db(audio):
    """Centered 5 ms RMS envelope in dB on 1 ms micro-grid for exact lag cross-correlation."""
    mono = audio.mean(axis=1) if audio.ndim == 2 else audio
    win = 240   # 5 ms
    hop = 48    # 1 ms
    half = win // 2
    n_frames = max(1, len(mono) // hop)
    pad_end = max(0, (n_frames - 1) * hop + win - len(mono)) + win
    padded = np.pad(mono, (half, pad_end), mode="constant")
    cs = np.concatenate([[0.0], np.cumsum(padded * padded)])
    starts = np.arange(n_frames) * hop
    rms = np.sqrt(np.maximum((cs[starts + win] - cs[starts]) / win, 1e-12))
    return 20.0 * np.log10(np.maximum(rms, 1e-6))


def estimate_lag_ms(real_norm, pms_norm, M_real, active_mask, bands, fl, max_lag_ms=45):
    """Find exact lag (+ = PMS late) using 5 ms envelope xcorr + exact active log-mel refinement."""
    # 1. Fast 1 ms-grid envelope + onset-slope cross-correlation
    er = np.maximum(env_5ms_db(real_norm), -60.0)
    ep = np.maximum(env_5ms_db(pms_norm), -60.0)
    n_env = min(len(er), len(ep))
    er, ep = er[:n_env], ep[:n_env]
    dr = np.maximum(0.0, np.diff(er, prepend=er[0]))
    dp = np.maximum(0.0, np.diff(ep, prepend=ep[0]))

    best_xcorr_lag = 0
    best_xcorr = -1e18
    for lag in range(-max_lag_ms, max_lag_ms + 1):
        if lag >= 0:
            a_e, b_e = er[: n_env - lag], ep[lag:]
            a_d, b_d = dr[: n_env - lag], dp[lag:]
        else:
            k = -lag
            a_e, b_e = er[k:], ep[: n_env - k]
            a_d, b_d = dr[k:], dp[: n_env - k]
        if len(a_e) < 20:
            continue
        ae = a_e - a_e.mean()
        be = b_e - b_e.mean()
        c_env = float(np.dot(ae, be)) / (math.sqrt(float(np.dot(ae, ae) * np.dot(be, be))) + 1e-12)
        c_ons = float(np.dot(a_d, b_d)) / (math.sqrt(float(np.dot(a_d, a_d) * np.dot(b_d, b_d))) + 1e-12)
        score = 0.65 * c_env + 0.35 * c_ons
        if score > best_xcorr:
            best_xcorr = score
            best_xcorr_lag = lag

    # 2. Exact active log-mel lag search (matches mel_autopsy.py global_lag_ms)
    n = min(len(M_real), len(active_mask))
    M_c = np.maximum(M_real[:n][active_mask[:n]], fl)[:, bands]

    def mel_at_lag(lag_ms):
        s = int(round(lag_ms * FS / 1000.0))
        N_sh = B.melgram(shift_audio_samples(pms_norm, s))[:n]
        N_c = np.maximum(N_sh[active_mask[:n]], fl)[:, bands]
        return float(np.mean(np.abs(M_c - N_c)))

    # Coarse global sweep [-40..+40 ms] step 4 ms + fine sweep around xcorr & coarse min
    cand_lags = set(range(-40, 41, 4))
    cand_lags.update(range(max(-45, best_xcorr_lag - 10), min(45, best_xcorr_lag + 11)))
    best_lag = 0
    best_db = mel_at_lag(0)
    for lag in sorted(cand_lags):
        sc = mel_at_lag(lag)
        if sc < best_db:
            best_db = sc
            best_lag = lag
    # 1 ms polish around best_lag
    for lag in range(max(-45, best_lag - 4), min(45, best_lag + 5)):
        sc = mel_at_lag(lag)
        if sc < best_db:
            best_db = sc
            best_lag = lag
    return int(best_lag), float(best_db), int(best_xcorr_lag)


# Anti-railing physical operating bounds for nonlinear exciter bifurcation controls.
# Prevents IRLS from slamming lip_tension/embouchure/bow_pressure from 0.0 -> 1.0 and shattering lock,
# while allowing linear tone/noise controls (e.g. breath_noise=0.0 on clean ff notes) full [0, 1] range.
EXCITER_ANTI_RAIL_BOUNDS = {
    "lip_tension": (0.12, 0.78),
    "embouchure": (0.04, 0.94),
    "bow_pressure": (0.14, 0.84),
    "bow_position": (0.06, 0.94),
}

# Precomputed 2D Time-Frequency Sinkhorn attack filterbank (512-pt Hann @ 2 ms hop -> 16 mel bands)
_ATK_NFFT = 512
_ATK_HOP = 96       # exact 2.0 ms @ 48 kHz
_ATK_N_TIME = 15    # 15 pooled 4 ms bins spanning 0..60 ms (2 ms hop averaged in pairs for fast exact OT)
_ATK_N_FREQ = 16
_ATK_HANN = np.hanning(_ATK_NFFT).astype(np.float64)


def _build_attack_mel_fb(n_fft=_ATK_NFFT, fs=FS, n_bands=_ATK_N_FREQ, f_lo=90.0, f_hi=10500.0):
    def hz_to_mel(f):
        return 2595.0 * np.log10(1.0 + f / 700.0)

    def mel_to_hz(m):
        return 700.0 * (10.0 ** (m / 2595.0) - 1.0)

    m_pts = np.linspace(hz_to_mel(f_lo), hz_to_mel(f_hi), n_bands + 2)
    f_pts = mel_to_hz(m_pts)
    freqs = np.fft.rfftfreq(n_fft, 1.0 / fs)
    fb = np.zeros((n_bands, len(freqs)), dtype=np.float64)
    for b in range(n_bands):
        f0, f1, f2 = f_pts[b], f_pts[b + 1], f_pts[b + 2]
        up = (freqs - f0) / max(f1 - f0, 1e-6)
        dn = (f2 - freqs) / max(f2 - f1, 1e-6)
        fb[b] = np.maximum(0.0, np.minimum(up, dn))
    row_s = np.sum(fb, axis=1, keepdims=True)
    fb /= np.maximum(row_s, 1e-12)
    return fb


_ATK_MEL_FB = _build_attack_mel_fb()
# Precompute 2D TF quadratic ground cost matrix C[(t,f), (t',f')] on [0,1]^2 (240 x 240)
_atk_t_grid = np.linspace(0.0, 1.0, _ATK_N_TIME, dtype=np.float64)
_atk_f_grid = np.linspace(0.0, 1.0, _ATK_N_FREQ, dtype=np.float64)
_atk_tt, _atk_ff = np.meshgrid(_atk_t_grid, _atk_f_grid, indexing="ij")
_ATK_T_VEC = _atk_tt.reshape(-1)
_ATK_F_VEC = _atk_ff.reshape(-1)
_ATK_COST_2D = (
    1.8 * (_ATK_T_VEC[:, None] - _ATK_T_VEC[None, :]) ** 2
    + 0.35 * (_ATK_F_VEC[:, None] - _ATK_F_VEC[None, :]) ** 2
)


def compute_attack_patch_2ms(audio, t_on_s):
    """Compute a normalized 2D Time-Frequency attack mass distribution on [t_on - 4ms, t_on + 60ms].

    Uses 2 ms hop (96 samples, 512-pt Hann STFT) pooled to (15 x 16) TF cells for fast exact
    log-domain Sinkhorn optimal transport.
    """
    mono = audio.mean(axis=1) if audio.ndim == 2 else np.asarray(audio, dtype=np.float64)
    n_sub = _ATK_N_TIME * 2  # 30 frames at 2 ms hop = 60 ms
    i_start = int(round((float(t_on_s) - 0.004) * FS)) - (_ATK_NFFT // 2)
    need = (n_sub - 1) * _ATK_HOP + _ATK_NFFT
    buf = np.zeros(need, dtype=np.float64)
    src0 = max(0, i_start)
    dst0 = max(0, -i_start)
    copy_len = min(len(mono) - src0, need - dst0)
    if copy_len > 0:
        buf[dst0 : dst0 + copy_len] = mono[src0 : src0 + copy_len]
    starts = np.arange(n_sub, dtype=np.int64) * _ATK_HOP
    frames = buf[starts[:, None] + np.arange(_ATK_NFFT, dtype=np.int64)[None, :]] * _ATK_HANN[None, :]
    pwr = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    mel_pwr = pwr @ _ATK_MEL_FB.T  # (30, 16)
    mel_db = 10.0 * np.log10(np.maximum(mel_pwr, 1e-12))
    # Pool 2ms -> 4ms pairs (preserves exact 2ms edge sensitivity via log-energy mass)
    mel_pool = 0.5 * (mel_db[0::2] + mel_db[1::2])  # (15, 16)
    pk = float(np.max(mel_pool))
    # Convert log-mel excess above (pk - 38 dB) into smooth positive transport mass
    mass = np.maximum(0.0, mel_pool - (pk - 38.0)) ** 1.35 + 1e-6
    mass_flat = mass.reshape(-1)
    mass_flat /= float(np.sum(mass_flat))
    return mass_flat, mel_pool


def _logsumexp_rows(A):
    m = np.max(A, axis=1, keepdims=True)
    return (m[:, 0] + np.log(np.sum(np.exp(A - m), axis=1)))


def _sinkhorn_ot_log(p, q, C, eps=0.06, n_iter=10):
    """Stabilized 10-iteration log-domain entropic Optimal Transport cost + transport plan."""
    log_p = np.log(np.maximum(p, 1e-12))
    log_q = np.log(np.maximum(q, 1e-12))
    K_log = -C / eps
    f = np.zeros_like(log_p)
    g = np.zeros_like(log_q)
    for _ in range(n_iter):
        f = eps * (log_p - _logsumexp_rows(K_log + (g / eps)[None, :]))
        g = eps * (log_q - _logsumexp_rows(K_log.T + (f / eps)[None, :]))
    log_P = (f[:, None] + g[None, :] - C) / eps
    # Stabilize plan
    log_P = np.clip(log_P, -60.0, 10.0)
    plan = np.exp(log_P)
    plan /= max(float(np.sum(plan)), 1e-12)
    ot_cost = float(np.sum(plan * C))
    return ot_cost, plan


def sinkhorn_2d_divergence_and_shift(p_real, q_pms, eps=0.06, n_iter=10):
    """Debiased 2D TF Sinkhorn Divergence S_eps(P, Q) and barycentric time lag dt_ms (+ = PMS late)."""
    ot_pq, plan_pq = _sinkhorn_ot_log(p_real, q_pms, _ATK_COST_2D, eps=eps, n_iter=n_iter)
    ot_pp, _ = _sinkhorn_ot_log(p_real, p_real, _ATK_COST_2D, eps=eps, n_iter=n_iter)
    ot_qq, _ = _sinkhorn_ot_log(q_pms, q_pms, _ATK_COST_2D, eps=eps, n_iter=n_iter)
    s_div = max(0.0, ot_pq - 0.5 * (ot_pp + ot_qq))
    # Expected time-coordinate transport: t_pms - t_real mapped to ms (+ = PMS attack is late)
    dt_norm = float(np.sum(plan_pq * (_ATK_T_VEC[None, :] - _ATK_T_VEC[:, None])))
    dt_ms = float(np.clip(dt_norm * 60.0, -12.0, 12.0))
    return float(s_div), dt_ms


class VirtuosoSession:
    """Closed-loop inverse-rendering session wrapping parallel pms_bench evaluation."""

    def __init__(
        self,
        instrument_id,
        real_wav,
        start_s,
        dur_s,
        overrides,
        workers=8,
        seed=RENDER_SEED,
        verbose=True,
        locked_keys=None,
        pms_bin=None,
    ):
        self.instrument_id = instrument_id
        self.real_wav = os.path.abspath(real_wav)
        self.start_s = float(start_s)
        self.workers = max(1, int(workers))
        self.seed = int(seed)
        self.verbose = bool(verbose)
        self.locked_keys = set(locked_keys or ())
        self.pms_bin = pms_bin or os.environ.get("PMS_BENCH_BIN") or os.path.join(BIN, "pms_bench")

        self.family, self.midi_lo, self.midi_hi = D.catalog_range(instrument_id)
        self.controls = D.instrument_controls(instrument_id)
        self.ctrl_defaults = {c["id"]: c["default"] for c in self.controls}
        self.ctrl_ids = [c["id"] for c in self.controls]
        self.avail_set = set(self.ctrl_ids)

        # Clean static overrides to valid controls
        self.overrides = {}
        for k, v in (overrides or {}).items():
            if k in self.avail_set:
                self.overrides[k] = float(np.clip(v, 0.0, 1.0))

        # Load, slice, and RMS-normalize reference WAV identically to duplicate_cc0_solo / mel_autopsy
        full_audio = D.load_wav_48k(self.real_wav)
        i0 = max(0, int(round(self.start_s * FS)))
        i1 = min(len(full_audio), int(round((self.start_s + float(dur_s)) * FS)))
        if i1 <= i0:
            raise ValueError(f"Empty slice [{self.start_s}, {self.start_s + dur_s}] for {self.real_wav}")
        self.real_slice = full_audio[i0:i1]
        self.real_len = len(self.real_slice)
        self.dur_s = self.real_len / FS
        self.real_norm = D.normalize_rms(self.real_slice, D.TARGET_RMS_DBFS)
        self.real_rms_final = D.rms_db(self.real_norm)
        self.real_mono = self.real_norm.mean(axis=1)

        # Extract upgraded monophonic performance (YIN + harmonic-comb + tail extension)
        self.perf = D.extract_performance(self.real_mono, self.midi_lo, self.midi_hi)
        # Sanitize reverb-masked phantom octave-down YIN hallucinations (e.g. Taps 4.26s F4->Bb4 overlap)
        self.sanitized_phantom_notes = self._sanitize_phantom_octave_notes()

        # Reference melgram & active mask (exact mel_autopsy / phys_fit definitions)
        self.M_real = B.melgram(self.real_norm)
        self.active_mask = D.active_mel_frame_mask(self.real_norm, threshold_db=-40.0)
        self.n_mel = min(len(self.M_real), len(self.active_mask))
        self.M_real = self.M_real[: self.n_mel]
        self.active_mask = np.asarray(self.active_mask[: self.n_mel], dtype=bool)
        self.active_idx = np.flatnonzero(self.active_mask)
        self.M_act = self.M_real[self.active_mask]
        self.pk = float(self.M_act.max())
        self.fl = self.pk - 65.0
        self.M_act_clamped = np.maximum(self.M_act, self.fl)
        self.mel_frame_times = (480.0 * np.arange(self.n_mel) + 1024.0) / FS
        self.active_times = self.mel_frame_times[self.active_idx]
        self.attack_idx = PF.build_attack_frame_indices(self.perf, self.n_mel)

        # 5 ms reference RMS in dB on exact cc11 grid for fine envelope polish
        self.cc11_hop_sec = float(self.perf.get("cc11_hop_sec", D.ENV_HOP_SEC))
        self.n_cc11 = len(self.perf["cc11"])
        self.cc11_times = np.arange(self.n_cc11, dtype=np.float64) * self.cc11_hop_sec
        self.real_rms_5ms_db = self._compute_rms_5ms_db(self.real_norm)

        # Note-active mask, pre-OFF 35 ms release-taper mask, and detached rest spans on 5 ms CC11 grid
        self.cc11_init_5ms = np.asarray(self.perf["cc11"], dtype=np.float64).copy()
        self.in_note_5ms = np.zeros(self.n_cc11, dtype=bool)
        self.pre_off_35ms = np.zeros(self.n_cc11, dtype=bool)
        self.detached_off_ranges = []  # (i_taper_lo, i_off, i_next_on)
        self.legato_slur_ranges = []   # (i_ref_lo, i_w_lo, i_w_hi, i_ref_hi)
        self.bowed_connected_ranges = []  # (i_ref_lo, i_w_lo, i_w_hi, i_ref_hi)
        taper_bins = max(1, int(round(0.035 / self.cc11_hop_sec)))
        slur_pre_bins = max(1, int(round(0.045 / self.cc11_hop_sec)))
        slur_post_bins = max(1, int(round(0.025 / self.cc11_hop_sec)))
        slur_ref_bins = max(1, int(round(0.035 / self.cc11_hop_sec)))
        is_wind_family = (self.family or "").lower() in ("brass", "reeds", "flutes")
        notes_list = self.perf["notes"]
        for ni, nt in enumerate(notes_list):
            i_lo = max(0, int(round(nt["start_f"] * D.HOP_SEC / self.cc11_hop_sec)))
            i_hi = min(self.n_cc11, int(round(nt["end_f"] * D.HOP_SEC / self.cc11_hop_sec)))
            self.in_note_5ms[i_lo:i_hi] = True
            if ni + 1 < len(notes_list):
                nxt_start_f = int(notes_list[ni + 1]["start_f"])
                gap_s = (nxt_start_f - int(nt["end_f"])) * D.HOP_SEC
                i_next_on = min(self.n_cc11, int(round(nxt_start_f * D.HOP_SEC / self.cc11_hop_sec)))
                i_next_hi = min(self.n_cc11, int(round(notes_list[ni + 1]["end_f"] * D.HOP_SEC / self.cc11_hop_sec)))
            else:
                gap_s = 1.0
                i_next_on = self.n_cc11
                i_next_hi = self.n_cc11
            if gap_s >= 0.025 and i_hi > i_lo:
                i_taper_lo = max(i_lo, i_hi - taper_bins)
                self.pre_off_35ms[i_taper_lo:i_hi] = True
                self.detached_off_ranges.append((i_taper_lo, i_hi, i_next_on))
            elif (
                is_wind_family
                and ni + 1 < len(notes_list)
                and int(nt["midi"]) != int(notes_list[ni + 1]["midi"])
                and i_next_hi > i_lo
            ):
                i_w_lo = max(i_lo, i_next_on - slur_pre_bins)
                i_w_hi = min(i_next_hi, i_next_on + slur_post_bins)
                i_ref_lo = max(i_lo, i_w_lo - slur_ref_bins)
                i_ref_hi = min(i_next_hi, i_w_hi + slur_ref_bins)
                if i_w_hi > i_w_lo:
                    self.legato_slur_ranges.append((i_ref_lo, i_w_lo, i_w_hi, i_ref_hi))
            elif (
                (self.family or "").lower() == "strings"
                and ni + 1 < len(notes_list)
                and gap_s < 0.035
                and i_next_hi > i_lo
            ):
                i_w_lo = max(i_lo, i_next_on - slur_pre_bins)
                i_w_hi = min(i_next_hi, i_next_on + slur_post_bins)
                i_ref_lo = max(i_lo, i_w_lo - slur_ref_bins)
                i_ref_hi = min(i_next_hi, i_w_hi + slur_ref_bins)
                if i_w_hi > i_w_lo:
                    self.bowed_connected_ranges.append((i_ref_lo, i_w_lo, i_w_hi, i_ref_hi))

        # Pre-phonation breath mask for reeds/flutes (keep bounded in [1..55], never slam to 127)
        self.pre_breath_5ms = np.zeros(self.n_cc11, dtype=bool)
        if (self.family or "").lower() in ("reeds", "flutes") and notes_list:
            first_t = float(notes_list[0]["start_f"]) * D.HOP_SEC
            rms_5ms = self.perf.get("rms_env_5ms_db")
            if first_t >= 0.100 and rms_5ms is not None and len(rms_5ms) > 0:
                pre_hi = min(self.n_cc11, len(rms_5ms), max(1, int(round((first_t - 0.015) / self.cc11_hop_sec))))
                pre_lo = min(pre_hi, int(round(0.020 / self.cc11_hop_sec)))
                if pre_hi > pre_lo:
                    max_pre_db = float(np.max(rms_5ms[pre_lo:pre_hi]))
                    floor_db = float(self.perf.get("floor_db", -80.0))
                    if -68.0 <= max_pre_db <= -35.0 and max_pre_db >= floor_db + 10.0:
                        self.pre_breath_5ms[:pre_hi] = True

        # M8: Precompute mel-band center frequencies & reference warmth-to-presence tilt / valley floor
        _mel_e = np.linspace(2595.0 * np.log10(1.0 + 35.0 / 700.0), 2595.0 * np.log10(1.0 + 16000.0 / 700.0), B.NM + 2)
        _mel_fc = 700.0 * (10.0 ** (_mel_e[1:-1] / 2595.0) - 1.0)
        self.warm_band_mask = (_mel_fc >= 150.0) & (_mel_fc <= 600.0)
        self.pres_band_mask = (_mel_fc >= 1500.0) & (_mel_fc <= 6000.0)
        self.valley_band_mask = (_mel_fc >= 150.0) & (_mel_fc <= 2000.0)
        self.real_warmth_tilt = (
            np.mean(self.M_act_clamped[:, self.warm_band_mask], axis=1)
            - np.mean(self.M_act_clamped[:, self.pres_band_mask], axis=1)
        )
        self.real_valley_q25 = np.percentile(self.M_act_clamped[:, self.valley_band_mask], 25, axis=1)
        self.m8_warmth_weight = 0.08

        # Select 5 verified physical controls for Stage 3 time-varying optimization
        self.traj_ctrl_ids = select_traj_controls(self.instrument_id, self.family, self.ctrl_ids, max_controls=5)
        self.is_strings = (self.family or "").lower() == "strings"

        # Precompute reference cepstral spectral envelope once for fast resL1 guardrail checks
        self.real_cepstral_meta = PF.build_cepstral_meta(self.real_norm, FS)
        self.real_cepstral_env = NNI.compute_spectral_envelope(self.real_norm, FS, self.real_cepstral_meta)

        # Precompute voiced active reference frames & fundamental periods for fast local HNR/scratch metrics
        k_hnr = np.minimum(self.perf["n_frames"] - 1, self.active_idx + 2)
        v_hnr = (
            self.perf["voiced"][k_hnr]
            & np.isfinite(self.perf["midi_f0"][k_hnr])
            & (self.perf["min_cmndf"][k_hnr] < 0.16)
        )
        hnr_ks = []
        hnr_taus = []
        for pos, k in enumerate(k_hnr):
            if not v_hnr[pos]:
                continue
            f0 = float(D.midi_to_hz(float(self.perf["midi_f0"][k])))
            tau = int(round(FS / max(f0, 50.0)))
            if 8 <= tau <= 500:
                hnr_ks.append(int(k))
                hnr_taus.append(tau)
        self.hnr_ks = np.asarray(hnr_ks, dtype=np.int64)
        self.hnr_taus = np.asarray(hnr_taus, dtype=np.int64)
        self.real_hnr = self.hnr_scratch_metrics(self.real_norm)

        # DeFormer Integration 2: Sparse & Skewed-Regime Supervision frame weights w[t]
        self.regime_weights = self._build_regime_frame_weights()

        # Precompute reference 2 ms-hop 0..60 ms attack patches for 2D TF Sinkhorn optimization
        self.real_attack_patches = {}
        for idx, nt in enumerate(self.perf["notes"]):
            t_on = float(nt["start_f"]) * D.HOP_SEC
            p_mass, p_mel = compute_attack_patch_2ms(self.real_norm, t_on)
            self.real_attack_patches[idx] = (p_mass, p_mel)

        self.total_renders = 0
        self.total_batches = 0

    def _sanitize_phantom_octave_notes(self):
        """Detect & repair reverb-overlap and bass-bleed phantom octave-down / octave-glitch notes.

        Catches 4 classes of YIN octave hallucinations while preserving genuine melodic leaps:
          1. Adjacent octave-down: note is adjacent (<= 6 frames) to midi+12 with E(f0) < E(2*f0) - 12 dB.
          2. Global / multi-note octave-down: E(f0) < E(2*f0) - 12 dB AND midi+12 lies within +-7 semitones
             of the local 2-second duration-weighted median melodic register.
          3. Isolated single-note +-12-semitone excursion (< 350 ms) that immediately returns to the
             previous octave (or sandwiched <= 450 ms exact -12 drop with E(f0) < E(2*f0) - 3 dB, or
             sandwiched < 350 ms -12 excursion with E(f0) < E(2*f0) - 10 dB).
          4. Two-octave (-24 semitone) bass-bleed drop: E(f0) < E(4*f0) - 8 dB AND
             E(2*f0) < E(4*f0) - 18 dB AND midi+24 lies within +-7 semitones of the local 2s median.
        """
        notes = [dict(n) for n in self.perf.get("notes", [])]
        if len(notes) < 2:
            return 0

        midi_f0 = self.perf["midi_f0"].copy()
        midi_bend = self.perf["midi_bend"].copy()
        repaired = 0
        mono = self.real_mono

        def band_peak_db(seg, freq_hz):
            if len(seg) < 256 or freq_hz < 25.0 or freq_hz > 14000.0:
                return -120.0
            nfft = max(4096, 1 << int(math.ceil(math.log2(len(seg)))))
            sp = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), n=nfft))
            freqs = np.fft.rfftfreq(nfft, 1.0 / FS)
            m = (freqs >= freq_hz * 0.94) & (freqs <= freq_hz * 1.06)
            return float(20.0 * np.log10(np.max(sp[m]) + 1e-12)) if np.any(m) else -120.0

        def local_median_midi(note_list, cur_idx, half_win_s=2.0):
            cur_n = note_list[cur_idx]
            t_mid = 0.5 * (cur_n["start_f"] + cur_n["end_f"]) * D.HOP_SEC
            vals = []
            wts = []
            for j, nt in enumerate(note_list):
                if j == cur_idx:
                    continue
                nt_mid = 0.5 * (nt["start_f"] + nt["end_f"]) * D.HOP_SEC
                if abs(nt_mid - t_mid) <= half_win_s:
                    vals.append(float(nt["midi"]))
                    wts.append(max(1.0, float(nt["end_f"] - nt["start_f"])))
            if not vals:
                return float(cur_n["midi"])
            v_arr = np.asarray(vals, dtype=np.float64)
            w_arr = np.asarray(wts, dtype=np.float64)
            order = np.argsort(v_arr)
            cw = np.cumsum(w_arr[order])
            mid_i = int(np.searchsorted(cw, 0.5 * cw[-1]))
            return float(v_arr[order[min(mid_i, len(order) - 1)]])

        changed = True
        while changed and len(notes) >= 2:
            changed = False
            for idx, n in enumerate(notes):
                m_lo = int(n["midi"])
                f_a, f_b = int(n["start_f"]), int(n["end_f"])
                dur_ms = (f_b - f_a) * D.HOP_SEC * 1000.0
                s0 = max(0, int(round(f_a * D.HOP_SEC * FS)))
                s1 = min(len(mono), int(round(f_b * D.HOP_SEC * FS)))
                if s1 - s0 < 512:
                    continue

                f0 = float(D.midi_to_hz(m_lo))
                seg = mono[s0:s1]
                e1 = band_peak_db(seg, f0)
                e2 = band_peak_db(seg, 2.0 * f0)
                e4 = band_peak_db(seg, 4.0 * f0)
                loc_med = local_median_midi(notes, idx, half_win_s=2.0)

                prev_m = int(notes[idx - 1]["midi"]) if idx > 0 else None
                next_m = int(notes[idx + 1]["midi"]) if idx + 1 < len(notes) else None

                shift = 0
                reason = ""
                m_hi = m_lo + 12
                m_dn = m_lo - 12
                m_hi2 = m_lo + 24

                adj_next_hi = (idx + 1 < len(notes)) and (notes[idx + 1]["midi"] == m_hi) and ((notes[idx + 1]["start_f"] - f_b) <= 6)
                adj_prev_hi = (idx > 0) and (notes[idx - 1]["midi"] == m_hi) and ((f_a - notes[idx - 1]["end_f"]) <= 6)

                # Rule 1: Adjacent phantom octave-down (E(f0) < E(2*f0) - 12 dB)
                if m_hi <= self.midi_hi and (adj_next_hi or adj_prev_hi) and (e1 < e2 - 12.0):
                    shift = 12
                    reason = f"adj_oct E(f0)={e1:.1f} vs E(2f0)={e2:.1f} dB"
                # Rule 2: Global / multi-note phantom octave-down inside local 2s melodic register
                elif m_hi <= self.midi_hi and (e1 < e2 - 12.0) and (abs(m_hi - loc_med) <= 7.0):
                    shift = 12
                    reason = f"global_oct E(f0)={e1:.1f} vs E(2f0)={e2:.1f} dB, loc_med={loc_med:.1f}"
                # Rule 3a: Isolated single-note +-12-semitone excursion (< 350 ms) jumping right back
                elif prev_m is not None and next_m is not None and dur_ms < 350.0 and abs(prev_m - next_m) <= 3:
                    if m_hi <= self.midi_hi and abs((m_lo - prev_m) + 12) <= 1 and abs((m_lo - next_m) + 12) <= 1:
                        shift = 12
                        reason = f"iso_-12 dur={dur_ms:.0f}ms ({prev_m}->{m_lo}->{next_m})"
                    elif m_dn >= self.midi_lo and abs((m_lo - prev_m) - 12) <= 1 and abs((m_lo - next_m) - 12) <= 1:
                        shift = -12
                        reason = f"iso_+12 dur={dur_ms:.0f}ms ({prev_m}->{m_lo}->{next_m})"
                    elif m_hi <= self.midi_hi and abs(m_hi - prev_m) <= 3 and abs(m_hi - next_m) <= 3 and (e1 < e2 - 10.0):
                        shift = 12
                        reason = f"sandwiched_-12 dur={dur_ms:.0f}ms E(f0)={e1:.1f} vs E(2f0)={e2:.1f} dB"
                # Rule 3b: Sandwiched exact same-octave drop (<= 450 ms) confirmed by E(f0) < E(2*f0) - 3 dB
                elif (
                    prev_m is not None
                    and next_m is not None
                    and prev_m == m_hi
                    and next_m == m_hi
                    and m_hi <= self.midi_hi
                    and dur_ms <= 450.0
                    and (e1 < e2 - 3.0)
                ):
                    shift = 12
                    reason = f"exact_sandwich_-12 dur={dur_ms:.0f}ms E(f0)={e1:.1f} vs E(2f0)={e2:.1f} dB"
                # Rule 4: Two-octave (-24 semitone) bass-bleed drop confirmed by E(4*f0)
                elif (
                    m_hi2 <= self.midi_hi
                    and (e1 < e4 - 8.0)
                    and (e2 < e4 - 18.0)
                    and (abs(m_hi2 - loc_med) <= 7.0)
                ):
                    shift = 24
                    reason = f"two_oct_-24 E(f0)={e1:.1f} E(2f0)={e2:.1f} E(4f0)={e4:.1f} dB, loc_med={loc_med:.1f}"

                if shift == 0:
                    continue

                m_target = m_lo + shift
                for f in range(max(0, f_a), min(len(midi_f0), f_b)):
                    if np.isfinite(midi_f0[f]) and abs(midi_f0[f] - m_lo) <= 2.8:
                        midi_f0[f] += float(shift)
                    if np.isfinite(midi_bend[f]) and abs(midi_bend[f] - m_lo) <= 2.8:
                        midi_bend[f] += float(shift)

                adj_next = (idx + 1 < len(notes)) and (notes[idx + 1]["midi"] == m_target) and ((notes[idx + 1]["start_f"] - f_b) <= 6)
                adj_prev = (idx > 0) and (notes[idx - 1]["midi"] == m_target) and ((f_a - notes[idx - 1]["end_f"]) <= 6)

                # Tighten reverb-masked transition frame when merging forward into a different preceding pitch
                new_start_f = f_a
                if shift == 12 and adj_next and not adj_prev and idx > 0 and notes[idx - 1]["midi"] != m_target:
                    prev_m_val = int(notes[idx - 1]["midi"])
                    f_prev = float(D.midi_to_hz(prev_m_val))
                    f_new = float(D.midi_to_hz(m_target))
                    base_s0 = max(0, int(round((f_a - 25) * D.HOP_SEC * FS)))
                    base_s1 = max(base_s0 + 1024, int(round((f_a - 15) * D.HOP_SEC * FS)))
                    e_new_floor = band_peak_db(mono[base_s0:min(len(mono), base_s1)], f_new)
                    scan_lo = max(notes[idx - 1]["start_f"] + 4, f_a - 12)
                    for fc in range(scan_lo, f_a):
                        cs0 = max(0, int(round(fc * D.HOP_SEC * FS)) - 512)
                        cs1 = min(len(mono), cs0 + 2048)
                        if cs1 - cs0 < 1024:
                            continue
                        en = band_peak_db(mono[cs0:cs1], f_new)
                        ep = band_peak_db(mono[cs0:cs1], f_prev)
                        if en > e_new_floor + 14.0 and en >= ep - 5.0:
                            new_start_f = fc
                            break
                    if new_start_f < f_a:
                        notes[idx - 1]["end_f"] = max(notes[idx - 1]["start_f"] + 3, new_start_f)
                        for f in range(new_start_f, min(len(midi_f0), f_a)):
                            midi_f0[f] = float(m_target)
                            midi_bend[f] = float(m_target)

                if adj_prev and adj_next:
                    notes[idx - 1]["end_f"] = max(notes[idx - 1]["end_f"], notes[idx + 1]["end_f"])
                    del notes[idx : idx + 2]
                elif adj_next:
                    notes[idx + 1]["start_f"] = new_start_f
                    del notes[idx]
                elif adj_prev:
                    notes[idx - 1]["end_f"] = max(notes[idx - 1]["end_f"], f_b)
                    del notes[idx]
                else:
                    notes[idx]["midi"] = m_target

                repaired += 1
                changed = True
                if self.verbose:
                    print(
                        f"  [sanitize] repaired phantom octave note midi={m_lo}->{m_target} "
                        f"at t={new_start_f * D.HOP_SEC:.3f}s ({reason})"
                    )
                break

        if repaired > 0:
            notes = D.filter_flicker_notes(notes, self.perf["rms_raw_db"])
            self.perf["notes"] = notes
            self.perf["midi_f0"] = midi_f0
            self.perf["midi_bend"] = midi_bend
        return repaired

    def _build_regime_frame_weights(self):
        """DeFormer Integration 2: Sparse & Skewed-Regime Supervision Weighting w[t].

        - 4.0x during [on_t, on_t + 60 ms] note attacks
        - 3.0x during [join_t - 40 ms, join_t + 60 ms] inter-note joins
        - 2.5x on dynamic extremes (< 15th or > 85th percentile active RMS)
        - 1.0x on steady sustain, normalized to exact mean 1.0.
        """
        T_act = len(self.active_times)
        if T_act == 0:
            return np.ones(0, dtype=np.float64)
        w = np.ones(T_act, dtype=np.float64)
        notes = self.perf.get("notes", [])
        for idx, nt in enumerate(notes):
            t_on = float(nt["start_f"]) * D.HOP_SEC
            atk_mask = (self.active_times >= t_on - 0.005) & (self.active_times <= t_on + 0.060)
            w = np.where(atk_mask, np.maximum(w, 4.0), w)
            if idx > 0:
                gap_s = (nt["start_f"] - notes[idx - 1]["end_f"]) * D.HOP_SEC
                if gap_s <= 0.060:
                    join_mask = (self.active_times >= t_on - 0.040) & (self.active_times <= t_on + 0.060)
                    w = np.where(join_mask, np.maximum(w, 3.0), w)
        # Dynamic extremes (< 15th / > 85th percentile active frame energy)
        e_db = 10.0 * np.log10(np.maximum(np.sum(10.0 ** (self.M_act / 10.0), axis=1), 1e-12))
        if len(e_db) >= 10:
            p15, p85 = np.percentile(e_db, [15.0, 85.0])
            ext_mask = (e_db <= p15) | (e_db >= p85)
            w = np.where(ext_mask, np.maximum(w, 2.5), w)
        w /= max(float(np.mean(w)), 1e-12)
        return w

    def fast_res_l1(self, pms_norm):
        """Compute resonator_l1_db reusing precomputed real cepstral meta/envelope."""
        if self.real_cepstral_env.get("voiced_frames_used", 0) <= 0:
            return 0.0
        cand_meta = PF.build_cepstral_meta(
            pms_norm,
            FS,
            ref_f0=self.real_cepstral_meta["f0_hz"],
            ref_voicing=self.real_cepstral_meta["voicing"],
        )
        cand_env = NNI.compute_spectral_envelope(pms_norm, FS, cand_meta)
        return float(
            np.mean(
                np.abs(
                    np.asarray(cand_env["mean_resonator_db"], dtype=np.float64)
                    - np.asarray(self.real_cepstral_env["mean_resonator_db"], dtype=np.float64)
                )
            )
        )

    def hnr_scratch_metrics(self, audio):
        """Fast vectorized local HNR(t) and subharmonic/scratch frame counter on voiced active frames."""
        if len(self.hnr_ks) == 0:
            return {"mean_hnr_db": 20.0, "p10_hnr_db": 20.0, "scratch_count": 0, "subharm_count": 0, "n_frames": 0}
        mono = audio.mean(axis=1) if audio.ndim == 2 else np.asarray(audio, dtype=np.float64)
        win = 960  # 20 ms window
        half = win // 2
        max_end = int(np.max(self.hnr_ks)) * D.HOP_SAMPLES + 2 * int(np.max(self.hnr_taus)) + win + 16
        pad_r = max(0, max_end - len(mono))
        padded = np.pad(mono, (half, pad_r), mode="constant")
        base_starts = self.hnr_ks * D.HOP_SAMPLES
        offs = np.arange(win, dtype=np.int64)[None, :]
        x0 = padded[base_starts[:, None] + offs]
        x1 = padded[(base_starts + self.hnr_taus)[:, None] + offs]
        x2 = padded[(base_starts + 2 * self.hnr_taus)[:, None] + offs]

        e0 = np.sum(x0 * x0, axis=1)
        e1 = np.sum(x1 * x1, axis=1)
        e2 = np.sum(x2 * x2, axis=1)
        r1 = np.sum(x0 * x1, axis=1) / np.sqrt(np.maximum(e0 * e1, 1e-18))
        r2 = np.sum(x0 * x2, axis=1) / np.sqrt(np.maximum(e0 * e2, 1e-18))

        r1_c = np.clip(r1, 0.0, 0.9995)
        hnr_db = 10.0 * np.log10(np.maximum(r1_c, 1e-4) / np.maximum(1.0 - r1_c, 1e-4))
        low_hnr = hnr_db < 5.0
        subharm = (~low_hnr) & (r2 > r1 + 0.14) & (r1 < 0.85)
        scratch_cnt = int(np.sum(low_hnr | subharm))
        subharm_cnt = int(np.sum(subharm))
        return {
            "mean_hnr_db": float(np.mean(hnr_db)),
            "p10_hnr_db": float(np.percentile(hnr_db, 10)),
            "scratch_count": scratch_cnt,
            "subharm_count": subharm_cnt,
            "n_frames": int(len(self.hnr_ks)),
        }

    def vib_band_residual_pct(self, N_mel, bands):
        """Exact mel_autopsy.py 3-9 Hz temporal variance share of L1-env+EQ oracle residual."""
        M_c = self.M_act_clamped[:, bands]
        N_act = N_mel[self.active_mask]
        N_c = np.maximum(N_act, self.fl)[:, bands]
        g_med = np.median(M_c - N_c, axis=1)
        N_med_c = np.maximum(N_act + g_med[:, None], self.fl)[:, bands]
        bias = np.mean(N_med_c - M_c, axis=0)
        E_res = (N_med_c - bias[None, :]) - M_c
        T_act = len(E_res)
        if T_act < 8:
            return 0.0
        freqs_t = np.fft.rfftfreq(T_act, 0.01)
        Ef = np.fft.rfft(E_res, axis=0)
        tot_var = float(np.mean(E_res * E_res)) + 1e-12
        bm = (freqs_t >= 3.0) & (freqs_t < 9.0)
        if not np.any(bm):
            return 0.0
        X = np.zeros_like(Ef)
        X[bm] = Ef[bm]
        x = np.fft.irfft(X, n=T_act, axis=0)
        return float(100.0 * np.mean(x * x) / tot_var)

    def _apply_schelleng_guard(self, U, t_knots, cc11_f):
        """Clamp/regularize string bow_pressure smoothly inside the Schelleng non-scratch wedge.

        Prevents invert_virtuoso from pinning bow_pressure high while CC11 (bow velocity) is low
        or bow_position is sul tasto, eliminating raucous subharmonic bursts and pitch flattening.
        """
        if not self.is_strings or U is None or t_knots is None or "bow_pressure" not in self.traj_ctrl_ids:
            return U
        U_safe = U.copy()
        bp_idx = self.traj_ctrl_ids.index("bow_pressure")
        cc_k = np.interp(t_knots, self.cc11_times, cc11_f)
        cc_norm = np.clip(cc_k / 127.0, 0.0, 1.0)
        if "bow_position" in self.traj_ctrl_ids:
            pos_k = np.clip(U_safe[:, self.traj_ctrl_ids.index("bow_position")], 0.0, 1.0)
        else:
            pos_k = np.full(len(t_knots), float(self.overrides.get("bow_position", 0.5)), dtype=np.float64)
        # Schelleng F_max rises with bow velocity (CC11) and proximity to bridge (higher bow_position)
        bp_max = np.clip(0.42 + 0.42 * cc_norm + 0.10 * (pos_k - 0.5), 0.38, 0.82)
        bp_min = np.clip(0.16 + 0.14 * cc_norm, 0.16, 0.30)
        bp_clamped = np.clip(U_safe[:, bp_idx], bp_min, bp_max)
        # Gentle smoothing on clamped boundary so bow_pressure never steps harshly
        if len(bp_clamped) >= 3:
            bp_clamped = np.clip(gaussian_smooth_1d(bp_clamped, 0.55), bp_min, bp_max)
        U_safe[:, bp_idx] = bp_clamped
        return U_safe

    def _apply_physical_guards(self, U, t_knots, cc11_f, max_slew_per_sec=4.5):
        """Enforce anti-railing bounds, smooth max slew-rate limits, and string Schelleng guard.

        Prevents IRLS from slamming nonlinear exciter controls (lip_tension, embouchure,
        bow_pressure, bow_position) from 0.0 -> 1.0 across adjacent knots and shattering
        physical oscillation lock, while preserving expressive attack dynamics.
        """
        if U is None or t_knots is None or len(t_knots) == 0:
            return U
        U_safe = np.clip(np.asarray(U, dtype=np.float64).copy(), 0.0, 1.0)
        K, C = U_safe.shape

        # 1. Anti-railing physical operating bounds (preserving explicit user --set overrides)
        for ci, cid in enumerate(self.traj_ctrl_ids):
            if cid in EXCITER_ANTI_RAIL_BOUNDS:
                lo, hi = EXCITER_ANTI_RAIL_BOUNDS[cid]
                if cid in self.locked_keys and cid in self.overrides:
                    lo = min(lo, float(self.overrides[cid]))
                    hi = max(hi, float(self.overrides[cid]))
                U_safe[:, ci] = np.clip(U_safe[:, ci], lo, hi)

        # 2. Bidirectional max slew-rate limiter across knot intervals (eliminates violent whip jumps)
        if K >= 2 and max_slew_per_sec > 0.0:
            dt_arr = np.maximum(np.diff(t_knots), 0.005)
            for ci, cid in enumerate(self.traj_ctrl_ids):
                # Tighter slew limit on nonlinear exciter bifurcation controls; roomier on linear tone/noise
                slew_c = float(max_slew_per_sec) if cid in EXCITER_ANTI_RAIL_BOUNDS else float(max_slew_per_sec) * 1.45
                max_du = np.maximum(0.035, slew_c * dt_arr)
                col = U_safe[:, ci].copy()
                # Forward pass
                for k in range(1, K):
                    d = col[k] - col[k - 1]
                    lim = max_du[k - 1]
                    if d > lim:
                        col[k] = col[k - 1] + lim
                    elif d < -lim:
                        col[k] = col[k - 1] - lim
                # Backward pass (symmetric smoothness before sharp note transitions)
                for k in range(K - 2, -1, -1):
                    d = col[k] - col[k + 1]
                    lim = max_du[k]
                    if d > lim:
                        col[k] = col[k + 1] + lim
                    elif d < -lim:
                        col[k] = col[k + 1] - lim
                U_safe[:, ci] = col

        # 3. String Schelleng bow-force wedge guard
        U_safe = self._apply_schelleng_guard(U_safe, t_knots, cc11_f)

        # 4. Per-frame breath-vs-voiced awareness for breath_noise:
        # Prevent IRLS from pinning breath_noise artificially high (> 0.65) across clean
        # sustained voiced notes while still allowing expressive air at phrase starts/breaths.
        if "breath_noise" in self.traj_ctrl_ids and "breath_noise" not in self.locked_keys:
            bn_idx = self.traj_ctrl_ids.index("breath_noise")
            n_f = int(self.perf.get("n_frames", 0))
            if n_f > 0:
                voiced_arr = self.perf["voiced"]
                cmndf_arr = self.perf["min_cmndf"]
                notes_list = self.perf.get("notes", [])
                # Identify phrase-start timestamps (first note or after >= 80 ms rest)
                phrase_starts = []
                for ni, nt in enumerate(notes_list):
                    if ni == 0 or (nt["start_f"] - notes_list[ni - 1]["end_f"]) >= 8:
                        phrase_starts.append(float(nt["start_f"]) * D.HOP_SEC)
                bn_ceil = np.empty(K, dtype=np.float64)
                for k_i, tk in enumerate(t_knots):
                    f_i = int(np.clip(round(float(tk) / D.HOP_SEC), 0, n_f - 1))
                    is_v = bool(voiced_arr[f_i])
                    cm = float(cmndf_arr[f_i])
                    near_phrase_start = any(abs(float(tk) - ps) <= 0.050 for ps in phrase_starts)
                    if (not is_v) or cm >= 0.24 or near_phrase_start:
                        bn_ceil[k_i] = 0.72
                    elif cm <= 0.08:
                        # Clean, strongly periodic sustained note: natural bounded breath ceiling
                        bn_ceil[k_i] = 0.48
                    else:
                        # Smoothly ramp ceiling from 0.48 -> 0.64 as cmndf goes 0.08 -> 0.24
                        frac = (cm - 0.08) / 0.16
                        bn_ceil[k_i] = 0.48 + 0.16 * frac
                if K >= 3:
                    bn_ceil = gaussian_smooth_1d(bn_ceil, 0.55)
                U_safe[:, bn_idx] = np.minimum(U_safe[:, bn_idx], bn_ceil)

        return U_safe

    def _compute_rms_5ms_db(self, audio):
        mono = audio.mean(axis=1) if audio.ndim == 2 else audio
        win = 480  # 10 ms centered window sampled every 5 ms
        half = win // 2
        hop = int(round(self.cc11_hop_sec * FS))
        pad_end = max(0, (self.n_cc11 - 1) * hop + win - len(mono)) + win
        padded = np.pad(mono, (half, pad_end), mode="constant")
        cs = np.concatenate([[0.0], np.cumsum(padded * padded)])
        starts = np.arange(self.n_cc11) * hop
        rms = np.sqrt(np.maximum((cs[starts + win] - cs[starts]) / win, 1e-12))
        return 20.0 * np.log10(np.maximum(rms, 1e-6))

    def _compute_peak_5ms(self, audio):
        """Centered 10 ms max-abs peak sampled on the 5 ms CC11 grid (for transient headroom taming)."""
        abs_max = np.max(np.abs(audio), axis=1) if audio.ndim == 2 else np.abs(audio)
        win = 480
        half = win // 2
        hop = int(round(self.cc11_hop_sec * FS))
        pad_end = max(0, (self.n_cc11 - 1) * hop + win - len(abs_max)) + win
        padded = np.pad(abs_max, (half, pad_end), mode="constant")
        out = np.empty(self.n_cc11, dtype=np.float64)
        for i in range(self.n_cc11):
            s = i * hop
            out[i] = float(np.max(padded[s : s + win]))
        return out

    def _knots_to_traj_dict(self, t_knots, U):
        """M6 C2-smooth PCHIP + Gaussian anti-aliased control-knot interpolation on a dense 5 ms grid.

        Eliminates piecewise-linear 18 ms knot-stepping FM sidebands (+3.3..+4.7 dB H2 skirt)
        while preserving zero-overshoot physical bounds and expressive vibrato/attack contours.
        """
        if t_knots is None or U is None or len(self.traj_ctrl_ids) == 0:
            return None
        # Dense 5 ms (200 Hz) emission grid for C2-smooth control trajectories
        base_hop = 0.005
        t_base = np.arange(0.0, self.dur_s, base_hop, dtype=np.float64)
        t_all = np.sort(np.concatenate([t_base, np.asarray(t_knots, dtype=np.float64)]))
        # Keep every unique knot while deduplicating timestamps closer than 3 ms
        t_keep = [float(t_all[0])]
        for tv in t_all[1:]:
            if tv < self.dur_s and (tv - t_keep[-1]) >= 0.003:
                t_keep.append(float(tv))
        t_emit = np.asarray(t_keep, dtype=np.float64)
        traj = {}
        for ci, cid in enumerate(self.traj_ctrl_ids):
            yk = np.clip(U[:, ci], 0.0, 1.0)
            vals = _pchip_interp_1d(t_emit, t_knots, yk)
            # Light C2/C-inf Gaussian anti-aliasing (sigma=0.85 * 5 ms = 4.25 ms):
            # preserves <=12 Hz vibrato/expression (>95%) while suppressing >=40 Hz stepping skirts
            if len(vals) >= 5:
                vals = gaussian_smooth_1d(vals, 0.85)
            vals = np.clip(vals, 0.0, 1.0)
            traj[cid] = (t_emit, vals)
        return traj

    def _enforce_cc11_release_and_rest_guards(self, cand):
        """Enforce monotonic 35 ms pre-OFF release taper and prevent rest CC11=127 windup."""
        out = np.clip(np.asarray(cand, dtype=np.float64).copy(), 0.0, 127.0)
        for i_taper_lo, i_off, i_next_on in self.detached_off_ranges:
            # 1. Monotonic non-increasing release taper over final 35 ms before detached OFF
            if i_off > i_taper_lo + 1:
                for k in range(i_taper_lo + 1, i_off):
                    if out[k] > out[k - 1]:
                        out[k] = out[k - 1]
            # 2. Rest guard: never stay pinned at 127 (or jump back up on backing bleed) during
            #    detached rests; decay monotonically from edge_cc down toward 1 (leaving 15 ms
            #    = 3 bins before next note_on to ramp into the next attack).
            i_rest_hi = max(i_off, i_next_on - 3)
            if i_rest_hi > i_off:
                edge_cc = float(out[i_off - 1]) if i_off > 0 else 1.0
                for k in range(i_off, i_rest_hi):
                    decay_ceil = max(1.0, edge_cc * math.exp(-0.22 * (k - i_off + 1)))
                    if out[k] > decay_ceil:
                        out[k] = decay_ceil
        # 3. Overlapping legato-slur breath floor (brass/reeds/flutes): keep the air column
        #    pressurized across valve/finger slurs so CC11 never collapses to 0 for 10-25 ms
        #    right before an overlapping note-on (prevents post-slur re-ignition wobble).
        for i_ref_lo, i_w_lo, i_w_hi, i_ref_hi in self.legato_slur_ranges:
            if i_w_hi <= i_w_lo:
                continue
            ref_pre = float(np.max(out[i_ref_lo:i_w_lo])) if i_w_lo > i_ref_lo else 0.0
            ref_post = float(np.max(out[i_w_hi:i_ref_hi])) if i_ref_hi > i_w_hi else 0.0
            local_ref = max(ref_pre, ref_post)
            if local_ref <= 1.0:
                continue
            eff_floor = min(42.0, 0.75 * local_ref)
            out[i_w_lo:i_w_hi] = np.maximum(out[i_w_lo:i_w_hi], eff_floor)
        # 3b. Bowed-string connected bow-change CC11 floor: keep bow velocity confident across
        #     connected bow changes (gap < 35 ms) so bowed strings never flicker timidly.
        for i_ref_lo, i_w_lo, i_w_hi, i_ref_hi in self.bowed_connected_ranges:
            if i_w_hi <= i_w_lo:
                continue
            ref_pre = float(np.max(out[i_ref_lo:i_w_lo])) if i_w_lo > i_ref_lo else 0.0
            ref_post = float(np.max(out[i_w_hi:i_ref_hi])) if i_ref_hi > i_w_hi else 0.0
            shoulder = min(ref_pre, ref_post) if (ref_pre > 1.0 and ref_post > 1.0) else max(ref_pre, ref_post)
            if shoulder <= 1.0:
                continue
            eff_floor = min(58.0, 0.68 * shoulder)
            out[i_w_lo:i_w_hi] = np.maximum(out[i_w_lo:i_w_hi], eff_floor)
        if np.any(self.pre_breath_5ms):
            out[0] = 1.0
            out[self.pre_breath_5ms] = np.clip(out[self.pre_breath_5ms], 1.0, 55.0)
        return np.clip(out, 0.0, 127.0)

    def warmth_valley_loss_db(self, N_mel):
        """M8 lightweight perceptual warmth-to-presence (150-600 Hz vs 1.5-6 kHz) + 150-2k valley L1."""
        N_act_c = np.maximum(N_mel[self.active_mask], self.fl)
        if len(N_act_c) == 0:
            return 0.0
        pms_tilt = (
            np.mean(N_act_c[:, self.warm_band_mask], axis=1)
            - np.mean(N_act_c[:, self.pres_band_mask], axis=1)
        )
        tilt_l1 = float(np.mean(np.abs(pms_tilt - self.real_warmth_tilt)))
        pms_valley_q25 = np.percentile(N_act_c[:, self.valley_band_mask], 25, axis=1)
        valley_l1 = float(np.mean(np.abs(pms_valley_q25 - self.real_valley_q25)))
        return 0.65 * tilt_l1 + 0.35 * valley_l1

    def _apply_note_onset_shifts_to_script(self, script, note_onset_shifts_ms):
        """Apply per-note 1 ms onset micro-timing shifts (+ = shift earlier) cleanly to a pms_bench script."""
        if note_onset_shifts_ms is None:
            return script
        shifts = np.asarray(note_onset_shifts_ms, dtype=np.float64)
        if len(shifts) == 0 or not np.any(np.abs(shifts) >= 0.5):
            return script

        lines = script.splitlines()
        if not lines:
            return script
        hdr = lines[0]
        hdr_parts = hdr.split()
        render_dur_s = float(hdr_parts[2]) if len(hdr_parts) >= 3 else self.dur_s

        # Parse all events with original order to keep exact tie-breaking priorities
        parsed = []
        on_indices = []
        for idx, line in enumerate(lines[1:]):
            sp = line.strip().split(None, 1)
            if len(sp) != 2:
                continue
            t = float(sp[0])
            cmd = sp[1]
            parsed.append([t, idx, cmd])
            if cmd.startswith("on "):
                on_indices.append(len(parsed) - 1)

        # Shift each note's `on` (and any immediately preceding `pb` at identical timestamp, plus
        # adjacent `off` that was tightly coupled to that transition)
        drop_indices = set()
        for n_i, ev_idx in enumerate(on_indices):
            if n_i >= len(shifts):
                break
            dt_s = -float(np.clip(shifts[n_i], -8.0, 8.0)) / 1000.0  # +shift => earlier on_ev
            if abs(dt_s) < 5e-4:
                continue
            old_t = parsed[ev_idx][0]
            new_t = float(np.clip(old_t + dt_s, 0.0, max(0.0, render_dur_s - 0.005)))
            parsed[ev_idx][0] = new_t
            # Shift matching initial `pb` emitted at the exact same timestamp right before `on`
            if ev_idx > 0 and parsed[ev_idx - 1][2].startswith("pb ") and abs(parsed[ev_idx - 1][0] - old_t) < 1e-4:
                parsed[ev_idx - 1][0] = new_t
            # Keep previous note's `off` consistent if it was within 25 ms of this `on` (legato/bow_change/brass_retongue)
            if n_i > 0:
                prev_on_idx = on_indices[n_i - 1]
                prev_midi = parsed[prev_on_idx][2].split()[1]
                for k in range(prev_on_idx + 1, len(parsed)):
                    if parsed[k][2] == f"off {prev_midi}":
                        if abs(parsed[k][0] - old_t) <= 0.025:
                            new_off_t = float(
                                np.clip(parsed[k][0] + dt_s, parsed[prev_on_idx][0] + 0.015, render_dur_s - 0.002)
                            )
                            parsed[k][0] = new_off_t
                            # Drop any stray `pb` that now falls inside the shifted breath-break gap
                            for pb_k in range(prev_on_idx + 1, ev_idx):
                                if parsed[pb_k][2].startswith("pb ") and parsed[pb_k][0] >= new_off_t - 1e-4:
                                    if abs(parsed[pb_k][0] - old_t) >= 1e-4:
                                        drop_indices.add(pb_k)
                        break

        if drop_indices:
            parsed = [item for j, item in enumerate(parsed) if j not in drop_indices]
        parsed.sort(key=lambda e: (round(e[0], 6), e[1]))
        out_lines = [hdr] + [f"{t:.4f} {cmd}" for (t, _ord, cmd) in parsed]
        return "\n".join(out_lines) + "\n"

    def build_script(
        self,
        out_wav,
        latency_ms,
        cc11_f,
        pb_offset_semi=None,
        t_knots=None,
        U=None,
        note_onset_shifts_ms=None,
    ):
        """Build a pms_bench clip script for a candidate state."""
        traj_dict = self._knots_to_traj_dict(t_knots, U)
        script, stats = D.build_events(
            self.instrument_id,
            self.dur_s,
            out_wav,
            self.perf,
            self.overrides,
            seed=self.seed,
            family=self.family,
            ctrl_defaults=self.ctrl_defaults,
            dynamic_controls=False,
            dyn_depth=0.0,
            latency_ms=latency_ms,
            cc11_override=cc11_f,
            pb_offset_semi=pb_offset_semi,
            traj_controls=traj_dict,
        )
        if note_onset_shifts_ms is not None:
            script = self._apply_note_onset_shifts_to_script(script, note_onset_shifts_ms)
        return script, stats

    def render_batch(self, specs):
        """Render a list of candidate specs in ONE parallel pms_bench invocation.

        Each spec is a dict with keys: latency_ms, cc11_f, pb_offset_semi (opt),
        t_knots (opt), U (opt), note_onset_shifts_ms (opt).
        Returns list of (pms_raw_trimmed, stats).
        """
        if not specs:
            return []
        with tempfile.TemporaryDirectory(prefix="pms_virtuoso_") as td:
            script_lines = []
            wav_paths = []
            stats_list = []
            for idx, sp in enumerate(specs):
                wpath = os.path.join(td, f"{idx}.wav")
                wav_paths.append(wpath)
                sc, st = self.build_script(
                    wpath,
                    sp["latency_ms"],
                    sp["cc11_f"],
                    pb_offset_semi=sp.get("pb_offset_semi"),
                    t_knots=sp.get("t_knots"),
                    U=sp.get("U"),
                    note_onset_shifts_ms=sp.get("note_onset_shifts_ms"),
                )
                script_lines.extend(sc.splitlines())
                stats_list.append(st)

            env = {**os.environ, "PMS_THREADS": str(self.workers)}
            res = subprocess.run(
                [self.pms_bin],
                input="\n".join(script_lines) + "\n",
                text=True,
                capture_output=True,
                env=env,
            )
            if res.returncode != 0:
                raise RuntimeError(f"pms_bench batch failed:\n{res.stderr}\n{res.stdout}")

            out = []
            for wpath, st in zip(wav_paths, stats_list):
                raw = D.load_wav_48k(wpath)
                trimmed = D.trim_pms_audio(raw, self.real_len, lead_in_s=st.get("lead_in_s", 0.0))
                out.append((trimmed, st))

        self.total_renders += len(specs)
        self.total_batches += 1
        return out

    def score_audio(self, pms_raw, fixed_gain=None):
        """Score a rendered stereo float64 array using exact mel_autopsy metrics."""
        if not np.all(np.isfinite(pms_raw)) or D.rms_db(pms_raw) < -75.0:
            return {
                "valid": False,
                "active_log_mel_db": 40.0,
                "worst_decile_mel_db": 40.0,
                "log_mel_db": 40.0,
                "attack_60ms_db": 40.0,
                "eMAE_db": 40.0,
                "rms_shortfall_db": 40.0,
                "peak_abs": 0.0,
                "pms_drop_pct": 100.0,
                "crackle_count": 999999,
                "max_d2": 9.9,
                "gain": 1.0,
                "pms_norm": np.zeros_like(self.real_norm),
                "N_mel": np.full((self.n_mel, B.NM), -120.0),
                "bands": np.ones(B.NM, dtype=bool),
                "g_energy_db": np.zeros(len(self.active_idx), dtype=np.float64),
                "g_l1_db": np.zeros(len(self.active_idx), dtype=np.float64),
            }

        if fixed_gain is None:
            cur_rms = D.rms_db(pms_raw)
            gain = 10.0 ** ((self.real_rms_final - cur_rms) / 20.0)
            pms_norm = pms_raw * gain
            peak = float(np.max(np.abs(pms_norm)))
            if peak > 0.99:
                scale = 0.99 / peak
                pms_norm = pms_norm * scale
                gain *= scale
        else:
            gain = float(fixed_gain)
            pms_norm = pms_raw * gain

        peak_abs = float(np.max(np.abs(pms_norm))) if len(pms_norm) else 0.0
        rms_shortfall_db = max(0.0, float(self.real_rms_final - D.rms_db(pms_norm)))
        crackle_cnt, max_d2 = crackle_metrics(pms_norm)
        N_mel = B.melgram(pms_norm)[: self.n_mel]
        N_act = N_mel[self.active_mask]

        bands = np.maximum(self.M_act, N_act).max(axis=0) > self.fl + 6.0
        if not np.any(bands):
            bands = np.ones(B.NM, dtype=bool)
        M_c = self.M_act_clamped[:, bands]
        N_c = np.maximum(N_act, self.fl)[:, bands]
        frame_l1 = np.mean(np.abs(N_c - M_c), axis=1)
        active_mel_db = float(np.mean(frame_l1))
        k_top = max(1, int(math.ceil(0.10 * len(frame_l1))))
        worst_decile_mel_db = float(np.mean(np.sort(frame_l1)[-k_top:]))
        log_mel_db = float(D.log_mel_distance_from_melgrams(self.M_real, N_mel))
        attack_60ms_db = float(PF.attack_60ms_distance_from_melgrams(self.M_real, N_mel, self.attack_idx))

        E_real_tot = np.sum(10.0 ** (self.M_act[:, bands] / 10.0), axis=1)
        E_pms_tot = np.sum(10.0 ** (N_act[:, bands] / 10.0), axis=1)
        g_energy_db = 10.0 * np.log10(np.maximum(E_real_tot, 1e-12) / np.maximum(E_pms_tot, 1e-12))
        g_l1_db = np.median(M_c - N_c, axis=1)
        eMAE_db = float(np.mean(np.abs(g_energy_db)))
        pms_drop_pct = float(100.0 * np.mean(N_act.max(axis=1) < (self.pk - 45.0)))
        warmth_valley_db = self.warmth_valley_loss_db(N_mel)

        return {
            "valid": True,
            "active_log_mel_db": active_mel_db,
            "worst_decile_mel_db": worst_decile_mel_db,
            "log_mel_db": log_mel_db,
            "attack_60ms_db": attack_60ms_db,
            "warmth_valley_db": warmth_valley_db,
            "eMAE_db": eMAE_db,
            "rms_shortfall_db": rms_shortfall_db,
            "peak_abs": peak_abs,
            "pms_drop_pct": pms_drop_pct,
            "crackle_count": crackle_cnt,
            "max_d2": max_d2,
            "gain": gain,
            "pms_norm": pms_norm,
            "N_mel": N_mel,
            "bands": bands,
            "g_energy_db": g_energy_db,
            "g_l1_db": g_l1_db,
        }

    def pitch_metrics(self, pms_norm):
        """Measure exact mel_autopsy pitch metrics (f0Med cents, >50c%, signed bias, per-frame err)."""
        perf_pms = D.extract_performance(pms_norm.mean(axis=1), self.midi_lo, self.midi_hi)
        n_r = self.perf["n_frames"]
        n_p = perf_pms["n_frames"]
        k_idx = np.minimum(n_r - 1, self.active_idx + 2)
        k_idx_p = np.minimum(n_p - 1, self.active_idx + 2)
        vr = self.perf["voiced"][k_idx]
        vp = perf_pms["voiced"][k_idx_p]
        mr = self.perf["midi_f0"][k_idx]
        mp = perf_pms["midi_f0"][k_idx_p]
        both = vr & vp & np.isfinite(mr) & np.isfinite(mp)
        if np.any(both):
            diff_semi = mr[both] - mp[both]
            abs_c = np.abs(diff_semi) * 100.0
            med_c = float(np.median(abs_c))
            gt50_pct = float(100.0 * np.mean(abs_c > 50.0))
            bias_c = float(np.median(diff_semi) * 100.0)
        else:
            med_c, gt50_pct, bias_c = 0.0, 0.0, 0.0
        return med_c, gt50_pct, bias_c, perf_pms

    def stage0_static_warmstart(self, init_latency_ms, cc11_f):
        """Fast 1-batch static coarse warm-start on room + top family tone controls before Stage 1."""
        fam = (self.family or "").lower()
        candidates_ids = [
            cid for cid in FAMILY_WARMSTART_CONTROLS.get(fam, ["room"])
            if cid in self.avail_set and cid not in self.locked_keys
        ][:4]
        if not candidates_ids:
            return None, False

        base_overrides = dict(self.overrides)
        probe_specs = [{"latency_ms": init_latency_ms, "cc11_f": cc11_f, "overrides": base_overrides}]
        probe_meta = [("base", None, None)]
        for cid in candidates_ids:
            cur = float(self.overrides.get(cid, self.ctrl_defaults.get(cid, 0.5)))
            if cid == "room":
                vals = [v for v in (0.04, 0.28, 0.55, 0.78) if abs(v - cur) >= 0.08][:3]
            else:
                vals = []
                if cur > 0.20:
                    vals.append(max(0.05, round(cur - 0.30, 3)))
                if cur < 0.80:
                    vals.append(min(0.95, round(cur + 0.30, 3)))
            for v in vals:
                ov = dict(base_overrides)
                ov[cid] = float(v)
                probe_specs.append({"latency_ms": init_latency_ms, "cc11_f": cc11_f, "overrides": ov})
                probe_meta.append((cid, float(v), ov))

        # Temporarily render probes with per-spec overrides
        def render_with_overrides(spec_list):
            saved = dict(self.overrides)
            with tempfile.TemporaryDirectory(prefix="pms_warm_") as td:
                lines = []
                wpaths = []
                st_list = []
                for idx, sp in enumerate(spec_list):
                    self.overrides = sp["overrides"]
                    wp = os.path.join(td, f"{idx}.wav")
                    wpaths.append(wp)
                    sc, st = self.build_script(wp, sp["latency_ms"], sp["cc11_f"])
                    lines.extend(sc.splitlines())
                    st_list.append(st)
                self.overrides = saved
                env = {**os.environ, "PMS_THREADS": str(self.workers)}
                res = subprocess.run(
                    [self.pms_bin],
                    input="\n".join(lines) + "\n",
                    text=True,
                    capture_output=True,
                    env=env,
                )
                if res.returncode != 0:
                    raise RuntimeError(f"pms_bench stage0 failed:\n{res.stderr}\n{res.stdout}")
                out = []
                for wp, st in zip(wpaths, st_list):
                    raw = D.load_wav_48k(wp)
                    out.append((D.trim_pms_audio(raw, self.real_len, lead_in_s=st.get("lead_in_s", 0.0)), st))
            self.total_renders += len(spec_list)
            self.total_batches += 1
            return out

        renders = render_with_overrides(probe_specs)
        base_sc = self.score_audio(renders[0][0])
        base_res_l1 = self.fast_res_l1(base_sc["pms_norm"]) if base_sc["valid"] else 99.0
        best_sc = base_sc
        best_res_l1 = base_res_l1
        best_ov = dict(base_overrides)

        per_ctrl_best = {}
        for (cid, val, ov), (raw_c, _st_c) in zip(probe_meta[1:], renders[1:]):
            sc_c = self.score_audio(raw_c)
            if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                continue
            mel_gain = base_sc["active_log_mel_db"] - sc_c["active_log_mel_db"]
            if mel_gain <= 0.02:
                continue
            # Guard non-room Stage 0 tone shifts from inflating resL1 before Stage 1/2/3
            res_c = self.fast_res_l1(sc_c["pms_norm"])
            if cid != "room" and (res_c - base_res_l1) > 0.65 and mel_gain < 0.35:
                continue
            if sc_c["active_log_mel_db"] < base_sc["active_log_mel_db"] - 0.03:
                prev = per_ctrl_best.get(cid)
                if prev is None or sc_c["active_log_mel_db"] < prev[0]:
                    per_ctrl_best[cid] = (sc_c["active_log_mel_db"], val, ov, sc_c)
            if sc_c["active_log_mel_db"] < best_sc["active_log_mel_db"] - 0.02:
                best_sc = sc_c
                best_res_l1 = res_c
                best_ov = dict(ov)

        # If >= 2 independent controls improved, verify their joint combination in 1 mini-batch
        if len(per_ctrl_best) >= 2:
            comb_full = dict(base_overrides)
            comb_half = dict(base_overrides)
            for cid, (_m, val, _ov, _sc) in per_ctrl_best.items():
                cur = float(base_overrides.get(cid, self.ctrl_defaults.get(cid, 0.5)))
                comb_full[cid] = val
                comb_half[cid] = round(0.5 * (cur + val), 4)
            joint_renders = render_with_overrides([
                {"latency_ms": init_latency_ms, "cc11_f": cc11_f, "overrides": comb_full},
                {"latency_ms": init_latency_ms, "cc11_f": cc11_f, "overrides": comb_half},
            ])
            for cand_ov, (raw_c, _st_c) in zip((comb_full, comb_half), joint_renders):
                sc_c = self.score_audio(raw_c)
                if sc_c["valid"] and sc_c["crackle_count"] == 0 and sc_c["active_log_mel_db"] < best_sc["active_log_mel_db"] - 0.01:
                    res_c = self.fast_res_l1(sc_c["pms_norm"])
                    if (res_c - best_res_l1) <= 0.65 or (best_sc["active_log_mel_db"] - sc_c["active_log_mel_db"]) >= 0.30:
                        best_sc = sc_c
                        best_res_l1 = res_c
                        best_ov = dict(cand_ov)

        changed = best_ov != base_overrides
        if changed:
            self.overrides = best_ov
        if self.verbose:
            diff_str = ", ".join(
                f"{k}={best_ov[k]:.2f}" for k in candidates_ids
                if k in best_ov and abs(best_ov[k] - base_overrides.get(k, self.ctrl_defaults.get(k, 0.5))) > 1e-4
            ) or "hold"
            print(
                f"  [stage0 warmstart] act_mel={base_sc['active_log_mel_db']:.3f}->{best_sc['active_log_mel_db']:.3f}dB "
                f"atk60={best_sc['attack_60ms_db']:.2f}dB eMAE={best_sc['eMAE_db']:.2f}dB ({diff_str})"
            )
        return best_sc, changed

    def pitch_polish_round(self, latency_ms, cc11_f, pb_offset, best_sc, best_raw, best_st, t_knots=None, U=None, tag="pitch", strict=True, note_onset_shifts_ms=None):
        """Run one closed-loop sub-cent pitch feedback pass with strict non-regression guard.

        Generates both smooth (sustain/vibrato) and tight (rapid ornamental run) per-frame
        pitch-bend refinements in 1 parallel batch, and strictly rejects any update that
        worsens f0Med, >50c%, or active_log_mel_db (when strict=True).
        """
        med_c, gt50_pct, bias_c, perf_pms = self.pitch_metrics(best_sc["pms_norm"])
        n_f = self.perf["n_frames"]
        n_p = perf_pms["n_frames"]
        m_len = min(n_f, n_p)
        vr = self.perf["voiced"][:m_len]
        vp = perf_pms["voiced"][:m_len]
        mr = self.perf["midi_f0"][:m_len]
        mp = perf_pms["midi_f0"][:m_len]
        cm_r = self.perf["min_cmndf"][:m_len]
        cm_p = perf_pms["min_cmndf"][:m_len]
        both = vr & vp & np.isfinite(mr) & np.isfinite(mp)
        if int(np.sum(both)) < 5:
            return pb_offset, best_sc, best_raw, best_st, med_c, gt50_pct, bias_c, False

        err_frame = np.zeros(n_f, dtype=np.float64)
        valid_err = np.zeros(n_f, dtype=bool)
        diff_all = mr - mp
        # Prefer periodic frames so re-tongued/legato transition YIN spikes do not whip PB
        ok = both & (np.abs(diff_all) <= 1.35) & (cm_r < 0.14) & (cm_p < 0.14)
        if int(np.sum(ok)) < 5:
            ok = both & (np.abs(diff_all) <= 1.35)
        err_frame[:m_len][ok] = diff_all[ok]
        valid_err[:m_len][ok] = True

        delta_note = np.zeros(n_f, dtype=np.float64)
        delta_smooth = np.zeros(n_f, dtype=np.float64)
        delta_tight = np.zeros(n_f, dtype=np.float64)
        global_bias_semi = float(np.median(diff_all[ok])) if np.any(ok) else 0.0
        for nt in self.perf["notes"]:
            s0 = max(0, int(nt["start_f"]))
            s1 = min(n_f, int(nt["end_f"]))
            if s1 <= s0:
                continue
            seg_ok = np.flatnonzero(valid_err[s0:s1])
            if len(seg_ok) == 0:
                delta_note[s0:s1] = global_bias_semi
                delta_smooth[s0:s1] = global_bias_semi
                delta_tight[s0:s1] = global_bias_semi
            else:
                raw_vals = err_frame[s0:s1][seg_ok]
                x_all = np.arange(s1 - s0, dtype=np.float64)
                x_ok = seg_ok.astype(np.float64)

                # Per-note constant bias profile: cancels embouchure/lip-tension pitch pull with zero intra-note jitter
                delta_note[s0:s1] = float(np.median(raw_vals))

                # Smooth profile: robust against single-frame YIN jitter on long sustains
                vals_sm = D.median_filter_1d(raw_vals, 3) if len(raw_vals) >= 5 else raw_vals.copy()
                if len(vals_sm) >= 3:
                    vals_sm = gaussian_smooth_1d(vals_sm, 0.80)
                delta_smooth[s0:s1] = np.interp(x_all, x_ok, vals_sm)

                # Tight profile: preserves rapid ornamental runs & note-boundary >50c corrections
                if len(raw_vals) <= 6:
                    vals_tg = gaussian_smooth_1d(raw_vals, 0.35) if len(raw_vals) >= 3 else raw_vals.copy()
                else:
                    vals_tg = gaussian_smooth_1d(raw_vals, 0.45)
                    # Preserve sharp >45c outlier fixes strictly on clean periodic frames (never transition breaks)
                    cm_seg = cm_r[np.minimum(s0 + seg_ok, m_len - 1)]
                    big = (np.abs(raw_vals) > 0.45) & (cm_seg < 0.08)
                    vals_tg = np.where(big, 0.70 * raw_vals + 0.30 * vals_tg, vals_tg)
                delta_tight[s0:s1] = np.interp(x_all, x_ok, vals_tg)

        cands = [
            np.clip(pb_offset + 0.30 * delta_note, -1.25, 1.25),
            np.clip(pb_offset + 0.65 * delta_note, -1.25, 1.25),
            np.clip(pb_offset + 0.95 * delta_note, -1.25, 1.25),
            np.clip(pb_offset + 0.30 * delta_smooth, -1.25, 1.25),
            np.clip(pb_offset + 0.65 * delta_smooth, -1.25, 1.25),
            np.clip(pb_offset + 0.90 * delta_smooth, -1.25, 1.25),
            np.clip(pb_offset + 0.55 * delta_tight, -1.25, 1.25),
            np.clip(pb_offset + 0.90 * delta_tight, -1.25, 1.25),
        ]
        batch = self.render_batch([
            {"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": cand_pb, "t_knots": t_knots, "U": U, "note_onset_shifts_ms": note_onset_shifts_ms}
            for cand_pb in cands
        ])

        improved = False
        base_mel = best_sc["active_log_mel_db"]
        base_med = med_c
        base_gt50 = gt50_pct
        best_score = -1e18

        for cand_pb, (r_c, s_c) in zip(cands, batch):
            sc_c = self.score_audio(r_c)
            if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                continue
            m_c, g50_c, b_c, _ = self.pitch_metrics(sc_c["pms_norm"])
            mel_gain = base_mel - sc_c["active_log_mel_db"]
            med_gain = base_med - m_c
            gt50_gain = base_gt50 - g50_c

            if strict:
                # Strictly reject any update that worsens f0Med, >50c%, or active_log_mel_db
                if m_c > base_med + 1e-6 or g50_c > base_gt50 + 1e-6 or sc_c["active_log_mel_db"] > base_mel + 1e-6:
                    continue
                if not (mel_gain > 1e-4 or med_gain > 0.02 or gt50_gain > 0.02):
                    continue
                cand_score = 4.0 * mel_gain + 0.40 * med_gain + 0.80 * gt50_gain
            else:
                # Stage 1 cold-start mode: still forbids worsening f0Med or >50c%, allows tiny mel slack only for huge pitch win
                if m_c > base_med + 0.05 or g50_c > base_gt50 + 0.05:
                    continue
                pitch_gain = med_gain + 1.0 * gt50_gain
                if not ((pitch_gain > 0.25 and mel_gain >= -0.02) or (mel_gain > 0.005 and pitch_gain >= 0.0)):
                    continue
                cand_score = 4.0 * mel_gain + 0.40 * med_gain + 0.80 * gt50_gain

            if cand_score > best_score:
                best_score = cand_score
                pb_offset = cand_pb
                best_sc = sc_c
                best_raw, best_st = r_c, s_c
                med_c, gt50_pct, bias_c = m_c, g50_c, b_c
                improved = True

        if self.verbose:
            print(
                f"  [{tag}] f0Med={med_c:.1f}c >50c={gt50_pct:.1f}% bias={bias_c:+.1f}c "
                f"act_mel={best_sc['active_log_mel_db']:.3f}dB atk60={best_sc['attack_60ms_db']:.2f}dB"
            )
        return pb_offset, best_sc, best_raw, best_st, med_c, gt50_pct, bias_c, improved

    # =========================================================================
    # Stage 1: Exact Lag Alignment + Closed-Loop Sub-Cent Pitch Feedback
    # =========================================================================
    def stage1_lag_and_pitch(self, init_latency_ms, cc11_f, pitch_rounds=2):
        latency_ms = float(init_latency_ms)
        pb_offset = np.zeros(self.perf["n_frames"], dtype=np.float64)

        raw, st = self.render_batch([{"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": pb_offset}])[0]
        best_sc = self.score_audio(raw)
        best_raw, best_st = raw, st

        # 1a. Exact lag alignment (up to 2 refinement passes to lock within +-2 ms)
        for lag_it in range(2):
            lag_ms, _lag_db, xcorr_ms = estimate_lag_ms(
                self.real_norm, best_sc["pms_norm"], self.M_real, self.active_mask, best_sc["bands"], self.fl
            )
            if self.verbose:
                print(
                    f"  [stage1 lag {lag_it+1}] lat={latency_ms:.1f}ms -> residual gLag={lag_ms:+d}ms "
                    f"(xcorr={xcorr_ms:+d}ms) act_mel={best_sc['active_log_mel_db']:.3f}dB "
                    f"eMAE={best_sc['eMAE_db']:.2f}dB d2>0.25={best_sc['crackle_count']}"
                )
            if abs(lag_ms) <= 1:
                break
            cand_lat = float(np.clip(latency_ms + lag_ms, 0.0, 90.0))
            if abs(cand_lat - latency_ms) < 0.5:
                break
            cand_lats = sorted({
                cand_lat,
                float(np.clip(cand_lat - 2.0, 0.0, 90.0)),
                float(np.clip(cand_lat + 2.0, 0.0, 90.0)),
            })
            batch = self.render_batch([
                {"latency_ms": cl, "cc11_f": cc11_f, "pb_offset_semi": pb_offset}
                for cl in cand_lats
            ])
            picked = False
            best_lag_abs = abs(lag_ms)
            for cl, (r_c, s_c) in zip(cand_lats, batch):
                sc_c = self.score_audio(r_c)
                if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                    continue
                res_lag, _, _ = estimate_lag_ms(
                    self.real_norm, sc_c["pms_norm"], self.M_real, self.active_mask, sc_c["bands"], self.fl
                )
                better_lag = abs(res_lag) < best_lag_abs and sc_c["active_log_mel_db"] <= best_sc["active_log_mel_db"] + 0.08
                better_mel = abs(res_lag) <= 2 and sc_c["active_log_mel_db"] < best_sc["active_log_mel_db"] - 1e-4
                if better_lag or better_mel or (abs(res_lag) <= 2 and abs(lag_ms) > 2):
                    latency_ms = cl
                    best_sc = sc_c
                    best_raw, best_st = r_c, s_c
                    best_lag_abs = abs(res_lag)
                    picked = True
            if not picked or best_lag_abs <= 1:
                break

        # 1b. Closed-loop sub-cent pitch feedback
        med_c, gt50_pct, bias_c, _ = self.pitch_metrics(best_sc["pms_norm"])
        if self.verbose:
            print(
                f"  [stage1 pitch 0] f0Med={med_c:.1f}c >50c={gt50_pct:.1f}% bias={bias_c:+.1f}c "
                f"act_mel={best_sc['active_log_mel_db']:.3f}dB"
            )
        for p_it in range(max(0, int(pitch_rounds))):
            pb_offset, best_sc, best_raw, best_st, med_c, gt50_pct, bias_c, improved = self.pitch_polish_round(
                latency_ms, cc11_f, pb_offset, best_sc, best_raw, best_st, tag=f"stage1 pitch {p_it+1}", strict=False
            )
            if not improved or (med_c < 1.8 and gt50_pct < 0.5):
                break

        final_lag, _, _ = estimate_lag_ms(
            self.real_norm, best_sc["pms_norm"], self.M_real, self.active_mask, best_sc["bands"], self.fl
        )
        return latency_ms, pb_offset, best_sc, best_raw, best_st, final_lag, med_c, gt50_pct

    # =========================================================================
    # Stage 2: Closed-Loop Iterative CC11 Envelope Inversion
    # =========================================================================
    def _build_cc11_candidate(
        self,
        cc11_f,
        sc,
        gain_cc_per_db,
        smooth_ms,
        max_step_cc=26.0,
        local_slope=None,
        l1_blend=0.0,
        tame_peaks=True,
    ):
        """Compute one smooth damped monotone CC11 update from mel-energy + 5ms RMS residuals."""
        # 1. Interpolate 10 ms mel-band energy error onto 5 ms CC11 grid
        g_eng = np.clip(sc["g_energy_db"], -18.0, 18.0)
        if l1_blend > 0.0 and "g_l1_db" in sc and len(sc["g_l1_db"]) == len(g_eng):
            g_l1 = np.clip(sc["g_l1_db"], -18.0, 18.0)
            g_act = (1.0 - l1_blend) * g_eng + l1_blend * g_l1
        else:
            g_act = g_eng
        g_mel_5ms = np.interp(
            self.cc11_times,
            self.active_times,
            g_act,
            left=float(g_act[0]) if len(g_act) else 0.0,
            right=float(g_act[-1]) if len(g_act) else 0.0,
        )
        # Zero out updates far outside active frames so silence stays quiet
        act_5ms = np.interp(
            self.cc11_times,
            self.mel_frame_times,
            self.active_mask.astype(np.float64),
            left=0.0,
            right=0.0,
        ) > 0.25

        # 2. Blend with fine 5 ms centered RMS error for crisp note attacks.
        # Mask strictly by in_note_5ms so rests NEVER integrate CC11 upward to 127,
        # and forbid positive updates in the final 35 ms before any detached note-off.
        pms_rms_5ms_db = self._compute_rms_5ms_db(sc["pms_norm"])
        delta_rms_5ms = np.clip(self.real_rms_5ms_db - pms_rms_5ms_db, -18.0, 18.0)
        raw_delta_db = 0.72 * g_mel_5ms + 0.28 * delta_rms_5ms
        in_note_act = act_5ms & self.in_note_5ms
        delta_db = np.where(in_note_act, raw_delta_db, 0.0)
        if np.any(self.pre_off_35ms):
            delta_db = np.where(self.pre_off_35ms, np.minimum(delta_db, 0.0), delta_db)

        # Peak-headroom spike taming: if a single hot transient hit peak > 0.99 and dragged
        # global RMS down, gently attenuate those hot spikes so global RMS restores to target!
        if tame_peaks and sc.get("rms_shortfall_db", 0.0) > 0.05:
            pk_5ms = self._compute_peak_5ms(sc["pms_norm"])
            hot = pk_5ms > 0.80
            if np.any(hot):
                over_db = 20.0 * np.log10(np.maximum(pk_5ms, 1e-6) / 0.76)
                delta_db = np.where(hot, np.minimum(delta_db, -1.2 * over_db), delta_db)

        # Anti-saturation headroom centering: if active frames are pushing >= 118 while
        # median delta > 0, shift delta slightly downward since RMS normalization is scale-invariant
        if np.any(in_note_act):
            p95_cc = float(np.percentile(cc11_f[in_note_act], 95))
            if p95_cc > 118.0:
                med_d = float(np.median(delta_db[in_note_act]))
                if med_d > 0.0:
                    delta_db = np.where(in_note_act, delta_db - min(med_d, 2.5), 0.0)

        # Adaptive local secant sensitivity if available, else scalar gain
        if local_slope is not None:
            # local_slope is dB / CC_unit, so CC_step = delta_db / local_slope
            step = np.clip(gain_cc_per_db * (delta_db / np.maximum(local_slope, 0.16)), -max_step_cc, max_step_cc)
        else:
            step = np.clip(gain_cc_per_db * delta_db, -max_step_cc, max_step_cc)

        # Smooth delta step (zero-phase Gaussian) so CC11 moves smoothly without clicks,
        # then prevent Gaussian bleed from pushing rests or pre-OFF release windows upward.
        sigma_samp = (smooth_ms / 1000.0) / self.cc11_hop_sec
        step_sm = gaussian_smooth_1d(step, sigma_samp)
        no_up_mask = (~self.in_note_5ms) | self.pre_off_35ms
        step_sm = np.where(no_up_mask, np.minimum(step_sm, 0.0), step_sm)
        cand = cc11_f + step_sm

        # Dropout recovery inside active notes/tails (excluding final 35 ms pre-OFF taper)
        pms_max_mel_5ms = np.interp(
            self.cc11_times,
            self.mel_frame_times,
            sc["N_mel"].max(axis=1),
            left=-120.0,
            right=-120.0,
        )
        dropped = act_5ms & self.in_note_5ms & (~self.pre_off_35ms) & (pms_max_mel_5ms < self.pk - 44.0)
        if np.any(dropped):
            cand = np.where(dropped, np.maximum(cand, 18.0), cand)

        # Enforce monotonic 35 ms pre-OFF release taper & rest anti-windup guard
        cand = self._enforce_cc11_release_and_rest_guards(cand)
        return cand

    def cc11_energy_relock(
        self,
        latency_ms,
        cc11_f,
        pb_offset,
        best_sc,
        best_raw,
        best_st,
        t_knots,
        U,
        relock_rounds=3,
        tag="stage3 relock",
        last_J=None,
        last_bands=None,
        last_knot_ms=50.0,
        note_onset_shifts_ms=None,
    ):
        """Damped CC11 energy re-lock that ONLY accepts updates strictly improving active_log_mel_db.

        Tests both pure damped CC11 updates and Jacobian-compensated (CC11 + U rebalance) updates
        in one parallel batch so eMAE drops toward < 1.0 dB while strictly lowering active_log_mel_db.
        """
        cc_scale = 20.0
        for rnd in range(max(0, int(relock_rounds))):
            decay = 0.85 ** rnd
            max_step = max(10.0, 22.0 * decay)
            cand_pairs = []  # list of (cc_cand, U_cand)

            # 1. Pure damped CC11 candidates (gentle to moderate gains + L1 blend)
            pure_configs = [
                (0.40 * decay, 7.0, 0.0),
                (0.95 * decay, 8.5, 0.0),
                (1.85 * decay, 10.0, 0.0),
                (1.10 * decay, 8.5, 0.45),
            ]
            for gain, sm_ms, l1_b in pure_configs:
                c_cc = self._build_cc11_candidate(
                    cc11_f,
                    best_sc,
                    gain,
                    sm_ms,
                    max_step_cc=max_step,
                    l1_blend=l1_b,
                    tame_peaks=True,
                )
                cand_pairs.append((c_cc, U))

            # 2. Jacobian-compensated CC11 energy re-lock: move CC11 toward energy target
            #    and rebalance U via last_J to cancel spectral side-effects & lower active_log_mel_db!
            if last_J is not None and last_bands is not None and U is not None and t_knots is not None:
                C = U.shape[1]
                if last_J.shape[2] == C + 1:
                    M_c = self.M_act_clamped[:, last_bands]
                    N_cur = np.maximum(best_sc["N_mel"][self.active_mask], self.fl)[:, last_bands]
                    if M_c.shape == last_J[:, :, 0].shape:
                        R_cur = M_c - N_cur
                        for gain, sm_ms in ((0.75 * decay, 8.0), (1.40 * decay, 9.0), (2.30 * decay, 10.0), (3.20 * decay, 11.0)):
                            c_cc = self._build_cc11_candidate(
                                cc11_f,
                                best_sc,
                                gain,
                                sm_ms,
                                max_step_cc=max_step,
                                l1_blend=0.0,
                                tame_peaks=True,
                            )
                            dcc_act = np.interp(self.active_times, self.cc11_times, c_cc - cc11_f) / cc_scale
                            R_comp = R_cur - last_J[:, :, C] * dcc_act[:, None]
                            dU_comp, _ = self._solve_irls_jacobian_step(
                                last_J,
                                R_comp,
                                t_knots,
                                last_knot_ms,
                                ridge_lam=1.8,
                                smooth_knots=0.65,
                                include_cc11=False,
                            )
                            U_comp = np.clip(U + np.clip(0.80 * dU_comp, -0.24, 0.24), 0.0, 1.0)
                            U_comp = self._apply_physical_guards(U_comp, t_knots, c_cc)
                            cand_pairs.append((c_cc, U_comp))

            batch = self.render_batch([
                {
                    "latency_ms": latency_ms,
                    "cc11_f": c_cc,
                    "pb_offset_semi": pb_offset,
                    "t_knots": t_knots,
                    "U": c_U,
                    "note_onset_shifts_ms": note_onset_shifts_ms,
                }
                for (c_cc, c_U) in cand_pairs
            ])

            base_mel = best_sc["active_log_mel_db"]
            base_emae = best_sc["eMAE_db"]
            base_short = best_sc["rms_shortfall_db"]
            improved = False
            best_score = 1e18
            win_c = None
            win_u = None
            win_r = None
            win_s = None
            win_sc = None

            for (cand_cc, cand_U), (r_c, s_c) in zip(cand_pairs, batch):
                sc_c = self.score_audio(r_c)
                if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                    continue
                # STRICT GATE: ONLY accept updates that strictly improve active_log_mel_db
                # AND strictly improve eMAE_db (without introducing RMS headroom shortfall)!
                if sc_c["active_log_mel_db"] >= base_mel - 1e-4:
                    continue
                if sc_c["eMAE_db"] >= base_emae - 1e-3:
                    continue
                if sc_c["rms_shortfall_db"] > base_short + 0.02:
                    continue
                # Among strictly mel+eMAE-improving updates, favor lower eMAE & zero RMS shortfall
                rank_obj = (
                    sc_c["active_log_mel_db"]
                    + 0.16 * sc_c["eMAE_db"]
                    + 0.25 * sc_c["rms_shortfall_db"]
                )
                if rank_obj < best_score:
                    best_score = rank_obj
                    win_c, win_u, win_r, win_s, win_sc = cand_cc, cand_U, r_c, s_c, sc_c
                    improved = True

            if improved:
                cc11_f = win_c
                U = win_u
                best_raw, best_st, best_sc = win_r, win_s, win_sc

            if self.verbose:
                print(
                    f"  [{tag} {rnd+1}/{relock_rounds}] act_mel={best_sc['active_log_mel_db']:.3f}dB "
                    f"atk60={best_sc['attack_60ms_db']:.2f}dB eMAE={best_sc['eMAE_db']:.2f}dB "
                    f"rms_short={best_sc['rms_shortfall_db']:.2f}dB d2>0.25={best_sc['crackle_count']}"
                )
            if not improved or (best_sc["eMAE_db"] < 0.70 and best_sc["rms_shortfall_db"] < 0.02):
                break

        return cc11_f, U, best_sc, best_raw, best_st

    def stage2_cc11_inversion(
        self,
        latency_ms,
        cc11_f,
        pb_offset,
        best_sc,
        best_raw,
        best_st,
        env_rounds=6,
        t_knots=None,
        U=None,
        tag="stage2",
        prioritize_env=True,
    ):
        prev_cc11 = None
        prev_rms_5ms = None
        local_slope = None

        for rnd in range(max(0, int(env_rounds))):
            # Taper step size gently across rounds
            decay = 0.88 ** rnd
            max_step = max(14.0, 38.0 * decay)
            # Test 4 diverse gain/smoothing candidates in parallel (1 pms_bench call!)
            if local_slope is not None:
                configs = [
                    (0.55, 7.0, True),
                    (0.85, 9.0, True),
                    (2.8 * decay, 9.0, False),
                    (5.0 * decay, 12.0, False),
                ]
            else:
                configs = [
                    (1.5 * decay, 7.0, False),
                    (3.0 * decay, 8.0, False),
                    (5.0 * decay, 10.0, False),
                    (7.2 * decay, 12.0, False),
                ]

            cands = [
                self._build_cc11_candidate(
                    cc11_f,
                    best_sc,
                    gain,
                    sm_ms,
                    max_step_cc=max_step,
                    local_slope=(local_slope if use_sec else None),
                )
                for (gain, sm_ms, use_sec) in configs
            ]
            batch = self.render_batch([
                {
                    "latency_ms": latency_ms,
                    "cc11_f": c,
                    "pb_offset_semi": pb_offset,
                    "t_knots": t_knots,
                    "U": U,
                }
                for c in cands
            ])

            if prioritize_env:
                w_mel, w_env = (0.30, 0.70) if best_sc["eMAE_db"] > 1.1 else (0.55, 0.45)
                mel_slack = 0.30 if best_sc["eMAE_db"] > 1.2 else 0.08
            else:
                w_mel, w_env = 0.65, 0.35
                mel_slack = 0.08

            cur_obj = w_mel * best_sc["active_log_mel_db"] + w_env * best_sc["eMAE_db"]
            improved = False
            best_c = None
            best_r = None
            best_s = None
            best_sc_c = None

            for cand_cc, (r_c, s_c) in zip(cands, batch):
                sc_c = self.score_audio(r_c)
                if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                    continue
                obj = w_mel * sc_c["active_log_mel_db"] + w_env * sc_c["eMAE_db"]
                if obj < cur_obj - 1e-4 and sc_c["active_log_mel_db"] <= best_sc["active_log_mel_db"] + mel_slack:
                    cur_obj = obj
                    best_c = cand_cc
                    best_r = r_c
                    best_s = s_c
                    best_sc_c = sc_c
                    improved = True

            if improved:
                # Update empirical local dB/CC secant slope where CC moved >= 2 units
                cur_rms_5ms = self._compute_rms_5ms_db(best_sc_c["pms_norm"])
                if prev_cc11 is not None and prev_rms_5ms is not None:
                    dcc = best_c - prev_cc11
                    dr = cur_rms_5ms - prev_rms_5ms
                    moved = np.abs(dcc) >= 2.0
                    if np.any(moved):
                        emp = np.where(moved, np.clip(dr / np.where(moved, dcc, 1.0), 0.14, 1.8), 0.45)
                        emp_sm = gaussian_smooth_1d(emp, 4.0)
                        local_slope = emp_sm if local_slope is None else (0.5 * local_slope + 0.5 * emp_sm)
                prev_cc11 = cc11_f.copy()
                prev_rms_5ms = self._compute_rms_5ms_db(best_sc["pms_norm"])
                cc11_f = best_c
                best_raw, best_st, best_sc = best_r, best_s, best_sc_c

            if self.verbose:
                print(
                    f"  [{tag} env {rnd+1}/{env_rounds}] act_mel={best_sc['active_log_mel_db']:.3f}dB "
                    f"eMAE={best_sc['eMAE_db']:.2f}dB drop={best_sc['pms_drop_pct']:.1f}% "
                    f"d2>0.25={best_sc['crackle_count']} (max_d2={best_sc['max_d2']:.4f})"
                )
            if not improved or (best_sc["eMAE_db"] < 0.45 and rnd >= 2):
                break

        return cc11_f, best_sc, best_raw, best_st

    # =========================================================================
    # Stage 3: Closed-Loop Multi-Control Time-Varying Trajectory Optimization
    # =========================================================================
    def _build_adaptive_knots(self, sustain_knot_ms, attack_knot_ms=None):
        """Build non-uniform attack-adaptive knot timestamps (Moonshot 10).

        Places dense knots (12-15 ms) in [t_on - 10 ms, t_on + 60 ms] around every
        detected note onset and smooth knots (45-70 ms) on sustains/gaps.
        Falls back to uniform spacing when attack_knot_ms is None or <= 0.
        """
        sustain_s = max(0.018, float(sustain_knot_ms) / 1000.0)
        if attack_knot_ms is None or float(attack_knot_ms) <= 0.0 or not self.perf["notes"]:
            n_knots = max(6, int(round(self.dur_s / sustain_s)) + 1)
            return np.linspace(0.0, self.dur_s, n_knots, dtype=np.float64), 0

        atk_s = max(0.010, float(attack_knot_ms) / 1000.0)
        # Collect & merge [t_on - 10 ms, t_on + 60 ms] attack windows
        raw_wins = []
        for nt in self.perf["notes"]:
            t_on = float(nt["start_f"]) * D.HOP_SEC
            w0 = max(0.0, t_on - 0.010)
            w1 = min(self.dur_s, t_on + 0.060)
            if w1 > w0 + 1e-4:
                raw_wins.append((w0, w1))
        raw_wins.sort()
        wins = []
        for w0, w1 in raw_wins:
            if wins and w0 <= wins[-1][1] + 0.005:
                wins[-1] = (wins[-1][0], max(wins[-1][1], w1))
            else:
                wins.append((w0, w1))

        pts = [0.0, self.dur_s]
        atk_pts = []
        cursor = 0.0
        for w0, w1 in wins:
            # Sustain knots strictly before this attack window
            if w0 - cursor > sustain_s * 0.65:
                n_seg = max(1, int(round((w0 - cursor) / sustain_s)))
                seg = np.linspace(cursor, w0, n_seg + 1, dtype=np.float64)
                pts.extend(seg.tolist())
            # Dense attack knots inside [w0, w1]
            n_atk = max(2, int(round((w1 - w0) / atk_s)))
            seg_a = np.linspace(w0, w1, n_atk + 1, dtype=np.float64)
            pts.extend(seg_a.tolist())
            atk_pts.extend(seg_a.tolist())
            cursor = w1

        # Trailing sustain knots after last attack window
        if self.dur_s - cursor > sustain_s * 0.65:
            n_seg = max(1, int(round((self.dur_s - cursor) / sustain_s)))
            seg = np.linspace(cursor, self.dur_s, n_seg + 1, dtype=np.float64)
            pts.extend(seg.tolist())

        # Sort and deduplicate knots closer than 7 ms while preserving endpoints
        arr = np.sort(np.asarray(pts, dtype=np.float64))
        dedup = [0.0]
        for tv in arr:
            if tv <= 0.0 or tv >= self.dur_s:
                continue
            if tv - dedup[-1] >= 0.007 and (self.dur_s - tv) >= 0.007:
                dedup.append(float(tv))
        dedup.append(float(self.dur_s))
        t_knots = np.asarray(dedup, dtype=np.float64)
        return t_knots, len(wins)

    def _solve_irls_jacobian_step(
        self,
        J,
        R,
        t_knots,
        knot_ms,
        ridge_lam,
        smooth_knots,
        include_cc11=True,
        cc_ridge_mult=1.0,
        U_cur=None,
        u_anchor=None,
        prior_lam=0.0,
        frame_weights=None,
    ):
        """Solve L1-IRLS regularized spline knot updates from exact local Jacobian J[T_act, B_act, P].

        Supports non-uniform attack-adaptive knots via per-knot local Gaussian kernel widths sigma_k,
        an optional mild quadratic control-centroid prior (pulling low-sensitivity controls toward
        physical defaults rather than 0.0/1.0 corners), and optional per-frame temporal emphasis.
        J has P = C + 1 columns (C timbre controls + 1 scaled CC11 column).
        Returns (dU of shape (K, C), dCC_knots of shape (K,)).
        """
        T_act, B_act, P = J.shape
        C = P - 1
        K = len(t_knots)
        n_vars = P if include_cc11 else C
        J_use = J[:, :, :n_vars]

        # Per-knot adaptive Gaussian kernel width matching local knot density (sharp in attacks/vibrato, smooth in sustains)
        if K > 1:
            dt_left = np.empty(K, dtype=np.float64)
            dt_right = np.empty(K, dtype=np.float64)
            dt_left[0] = t_knots[1] - t_knots[0]
            dt_left[1:] = t_knots[1:] - t_knots[:-1]
            dt_right[-1] = t_knots[-1] - t_knots[-2]
            dt_right[:-1] = t_knots[1:] - t_knots[:-1]
            local_dt = 0.5 * (dt_left + dt_right)
            sigma_k = np.clip(0.58 * local_dt, 0.006, max(0.055, 0.55 * (knot_ms / 1000.0)))
        else:
            sigma_k = np.full(K, max(0.012, 0.55 * (knot_ms / 1000.0)), dtype=np.float64)

        dt = self.active_times[:, None] - t_knots[None, :]  # (T_act, K)
        W_tk = np.exp(-0.5 * (dt / sigma_k[None, :]) ** 2)
        # Sparsify far tails to keep updates strictly local
        W_tk[np.abs(dt) > 2.5 * sigma_k[None, :]] = 0.0
        if frame_weights is not None and len(frame_weights) == T_act:
            W_tk = W_tk * np.asarray(frame_weights, dtype=np.float64)[:, None]

        reg_diag = np.full(n_vars, float(ridge_lam), dtype=np.float64)
        if include_cc11 and n_vars > C:
            reg_diag[C] = float(ridge_lam) * max(1.0, float(cc_ridge_mult))

        # Optional sensitivity-gated quadratic control-centroid prior on timbre controls:
        # pulls ONLY low-sensitivity / dead controls toward physical defaults so active controls
        # are never biased while zero-sensitivity controls never drift to 0.0/1.0 corners.
        use_prior = (
            prior_lam > 0.0
            and U_cur is not None
            and u_anchor is not None
            and U_cur.shape == (K, C)
            and len(u_anchor) == C
        )
        reg_mat = np.diag(reg_diag)

        # 2-pass IRLS for exact L1 log-mel minimization
        d_raw = np.zeros((K, n_vars), dtype=np.float64)
        irls_w = np.ones((T_act, B_act), dtype=np.float64)

        for irls_it in range(2):
            for k in range(K):
                wt = W_tk[:, k]
                idx_t = np.flatnonzero(wt > 1e-3)
                if len(idx_t) == 0:
                    continue
                wk = wt[idx_t][:, None] * irls_w[idx_t, :]  # (L, B_act)
                w_sum = float(np.sum(wk))
                if w_sum < 1e-6:
                    continue
                # Normalize local weight sum so ridge_lam is scale-invariant across knot widths
                wk_norm = wk / w_sum
                Jk = J_use[idx_t].reshape(-1, n_vars)   # (L*B, n_vars)
                rk = R[idx_t].reshape(-1)               # (L*B,)
                wv = wk_norm.reshape(-1)

                Jw = Jk * wv[:, None]
                H_data = Jk.T @ Jw
                H = H_data + reg_mat
                g = Jw.T @ rk
                if use_prior:
                    # Gate prior inversely by local Jacobian diagonal sensitivity s_c = H_data[c, c]
                    s_c = np.maximum(np.diag(H_data)[:C], 0.0)
                    p_eff = float(prior_lam) / (1.0 + s_c / 0.25)
                    for ci in range(C):
                        H[ci, ci] += p_eff[ci]
                    g[:C] -= p_eff * (U_cur[k] - u_anchor)
                try:
                    d_raw[k] = np.linalg.solve(H, g)
                except np.linalg.LinAlgError:
                    d_raw[k] = 0.0

            if irls_it == 0:
                # Recompute predicted residuals for IRLS L1 weights
                d_frame = np.column_stack([
                    np.interp(self.active_times, t_knots, d_raw[:, p])
                    for p in range(n_vars)
                ])  # (T_act, n_vars)
                pred = np.einsum("tbp,tp->tb", J_use, d_frame)
                rem = R - pred
                irls_w = 1.0 / np.maximum(np.abs(rem), 0.75)

        # Enforce smoothness / TV regularization across knots via zero-phase Gaussian smoothing
        if smooth_knots > 0.15:
            for p in range(n_vars):
                d_raw[:, p] = gaussian_smooth_1d(d_raw[:, p], smooth_knots)

        dU = d_raw[:, :C]
        dCC = d_raw[:, C] if include_cc11 else np.zeros(K, dtype=np.float64)
        return dU, dCC

    def stage3_trajectory_inversion(
        self,
        latency_ms,
        cc11_f,
        pb_offset,
        best_sc,
        best_raw,
        best_st,
        rounds=4,
        base_knot_ms=60.0,
        attack_knot_ms=12.0,
        relock_rounds=3,
        pitch_rounds=2,
        use_regime_weights=True,
    ):
        C = len(self.traj_ctrl_ids)
        if C == 0 or rounds <= 0:
            return cc11_f, pb_offset, None, None, best_sc, best_raw, best_st, None, None, base_knot_ms

        # Multi-scale sustain knot spacing schedule (smooth 45-70 ms on sustains)
        use_adaptive = attack_knot_ms is not None and float(attack_knot_ms) > 0.0
        if use_adaptive:
            base_atk = float(attack_knot_ms)
            if rounds == 1:
                knot_schedule = [base_knot_ms]
                atk_schedule = [base_atk]
            elif rounds == 2:
                knot_schedule = [max(65.0, base_knot_ms * 1.15), max(45.0, base_knot_ms * 0.78)]
                atk_schedule = [min(15.0, base_atk * 1.25), base_atk]
            elif rounds == 3:
                knot_schedule = [max(70.0, base_knot_ms * 1.2), base_knot_ms, max(45.0, base_knot_ms * 0.75)]
                atk_schedule = [min(15.0, base_atk * 1.25), min(14.0, base_atk * 1.15), base_atk]
            else:
                knot_schedule = [
                    max(70.0, base_knot_ms * 1.2),
                    max(60.0, base_knot_ms * 1.0),
                    max(50.0, base_knot_ms * 0.85),
                    max(45.0, base_knot_ms * 0.75),
                ]
                atk_schedule = [
                    min(15.0, base_atk * 1.25),
                    min(14.0, base_atk * 1.15),
                    base_atk,
                    base_atk,
                ]
                while len(knot_schedule) < rounds:
                    knot_schedule.append(max(45.0, base_knot_ms * 0.75))
                    atk_schedule.append(base_atk)
        else:
            if rounds == 1:
                knot_schedule = [base_knot_ms]
            elif rounds == 2:
                knot_schedule = [max(60.0, base_knot_ms * 1.35), max(40.0, base_knot_ms * 0.75)]
            elif rounds == 3:
                knot_schedule = [max(75.0, base_knot_ms * 1.4), base_knot_ms, max(40.0, base_knot_ms * 0.67)]
            else:
                knot_schedule = [
                    max(80.0, base_knot_ms * 1.5),
                    max(65.0, base_knot_ms * 1.15),
                    max(45.0, base_knot_ms * 0.8),
                    max(40.0, base_knot_ms * 0.67),
                ]
                while len(knot_schedule) < rounds:
                    knot_schedule.append(max(40.0, base_knot_ms * 0.67))
            atk_schedule = [None] * len(knot_schedule)

        # Initialize spline knots U at current static control values
        base_vec = np.array(
            [float(self.overrides.get(cid, self.ctrl_defaults.get(cid, 0.5))) for cid in self.traj_ctrl_ids],
            dtype=np.float64,
        )
        # Physical default anchor for mild control-centroid prior (prevents zero-sensitivity corner slamming)
        anchor_vec = np.array(
            [
                float(self.overrides[cid]) if cid in self.locked_keys
                else float(self.ctrl_defaults.get(cid, 0.5))
                for cid in self.traj_ctrl_ids
            ],
            dtype=np.float64,
        )
        t_knots = None
        U = None
        cc_scale = 20.0  # 1 normalized CC unit = 20 MIDI CC11 steps (keeps Jacobian well-conditioned!)
        mid_rnd = (rounds // 2) - 1 if rounds >= 2 else -1
        real_scratch_ref = int(self.real_hnr["scratch_count"])
        best_res_l1 = self.fast_res_l1(best_sc["pms_norm"])
        best_hnr = self.hnr_scratch_metrics(best_sc["pms_norm"])

        for rnd in range(rounds):
            knot_ms = float(knot_schedule[rnd])
            cur_atk_ms = atk_schedule[rnd]
            new_t_knots, n_atk_wins = self._build_adaptive_knots(knot_ms, cur_atk_ms)
            n_knots = len(new_t_knots)
            if t_knots is None:
                U = np.tile(base_vec[None, :], (n_knots, 1))
            else:
                U = np.column_stack([
                    np.interp(new_t_knots, t_knots, U[:, ci]) for ci in range(C)
                ])
            t_knots = new_t_knots
            U = self._apply_physical_guards(U, t_knots, cc11_f)

            delta_u = 0.14 if rnd < 2 else 0.10
            delta_cc = 8.0 if rnd < 2 else 6.0

            # 1. Build 2*(C + 1) parallel global-perturbation clips for exact local Jacobian J[t, b, c]
            pert_specs = []
            pert_meta = []  # (col_idx, sign)
            for ci in range(C):
                U_p = U.copy()
                U_p[:, ci] = np.clip(U[:, ci] + delta_u, 0.0, 1.0)
                U_m = U.copy()
                U_m[:, ci] = np.clip(U[:, ci] - delta_u, 0.0, 1.0)
                pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": pb_offset, "t_knots": t_knots, "U": U_p})
                pert_meta.append((ci, +1, U_p, cc11_f))
                pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": pb_offset, "t_knots": t_knots, "U": U_m})
                pert_meta.append((ci, -1, U_m, cc11_f))

            cc_p = np.clip(cc11_f + delta_cc, 1.0, 127.0)
            cc_m = np.clip(cc11_f - delta_cc, 1.0, 127.0)
            pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc_p, "pb_offset_semi": pb_offset, "t_knots": t_knots, "U": U})
            pert_meta.append((C, +1, U, cc_p))
            pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc_m, "pb_offset_semi": pb_offset, "t_knots": t_knots, "U": U})
            pert_meta.append((C, -1, U, cc_m))

            pert_renders = self.render_batch(pert_specs)

            # Compute exact local Jacobian J[T_act, B_act, C+1] using baseline scalar RMS gain!
            bands = best_sc["bands"]
            M_c = self.M_act_clamped[:, bands]
            N_base_c = np.maximum(best_sc["N_mel"][self.active_mask], self.fl)[:, bands]
            R = M_c - N_base_c  # (T_act, B_act)
            T_act, B_act = R.shape
            J = np.zeros((T_act, B_act, C + 1), dtype=np.float64)
            base_gain = best_sc["gain"]

            # Also check opportunistically if any global shift already improves best_sc
            N_plus = {}
            N_minus = {}
            for (col, sgn, U_cand, cc_cand), (raw_c, st_c) in zip(pert_meta, pert_renders):
                # Fixed-gain melgram for exact unconfounded local spectral derivative
                sc_fixed = self.score_audio(raw_c, fixed_gain=base_gain)
                Nc_fixed = np.maximum(sc_fixed["N_mel"][self.active_mask], self.fl)[:, bands]
                if sgn > 0:
                    N_plus[col] = Nc_fixed
                else:
                    N_minus[col] = Nc_fixed

                # Opportunistic check with standard RMS normalization
                sc_free = self.score_audio(raw_c)
                if (
                    sc_free["valid"]
                    and sc_free["crackle_count"] == 0
                    and sc_free["active_log_mel_db"] < best_sc["active_log_mel_db"] - 0.01
                    and sc_free["eMAE_db"] <= max(best_sc["eMAE_db"] + 0.25, 1.1)
                ):
                    hnr_free = self.hnr_scratch_metrics(sc_free["pms_norm"])
                    if (
                        hnr_free["scratch_count"] <= best_hnr["scratch_count"] + 2
                        and hnr_free["p10_hnr_db"] >= best_hnr["p10_hnr_db"] - 1.5
                    ):
                        U = self._apply_physical_guards(U_cand.copy(), t_knots, cc_cand)
                        cc11_f = cc_cand.copy()
                        best_sc, best_raw, best_st = sc_free, raw_c, st_c
                        best_res_l1 = self.fast_res_l1(sc_free["pms_norm"])
                        best_hnr = hnr_free

            for ci in range(C):
                u_p_t = np.interp(self.active_times, t_knots, np.clip(U[:, ci] + delta_u, 0.0, 1.0))
                u_m_t = np.interp(self.active_times, t_knots, np.clip(U[:, ci] - delta_u, 0.0, 1.0))
                du_t = np.maximum(u_p_t - u_m_t, 0.02)
                J[:, :, ci] = np.clip((N_plus[ci] - N_minus[ci]) / du_t[:, None], -45.0, 45.0)

            cc_p_t = np.interp(self.active_times, self.cc11_times, cc_p)
            cc_m_t = np.interp(self.active_times, self.cc11_times, cc_m)
            dcc_norm_t = np.maximum((cc_p_t - cc_m_t) / cc_scale, 0.05)
            J[:, :, C] = np.clip((N_plus[C] - N_minus[C]) / dcc_norm_t[:, None], -45.0, 45.0)

            # 2. Generate 8 diverse IRLS step candidates from J (zero extra Jacobian cost!)
            # Keep ALL 6 strongest uniform candidates intact, plus 2 additive DeFormer
            # Integration 2 sparse-regime candidates (4x attack, 3x join, 2.5x dynamic extremes)
            # when enabled — guaranteeing strict non-regression vs uniform-only IRLS.
            rw_on = bool(use_regime_weights) and len(self.regime_weights) == T_act
            cand_configs = [
                # (step_scale, ridge_lam, smooth_knots, include_cc11, max_du, cc_ridge_mult, use_rw)
                (0.45, 2.2, 0.80, False, 0.24, 1.0, False),
                (0.95, 1.2, 0.55, False, 0.38, 1.0, False),
                (0.40, 2.5, 0.85, True, 0.22, 3.0, False),
                (0.70, 1.8, 0.70, True, 0.30, 2.5, False),
                (0.95, 1.2, 0.55, True, 0.38, 1.0, False),
                (1.10, 0.7, 0.40, True, 0.42, 1.0, False),
                (0.75, 1.6, 0.65, True, 0.32, 2.0, rw_on),
                (1.05, 0.9, 0.45, True, 0.40, 1.2, rw_on),
            ]

            # Cache unique IRLS solves by (ridge_lam, smooth_knots, include_cc11, cc_ridge_mult, use_rw)
            solve_cache = {}
            cand_states = []
            cand_specs = []
            for step_s, r_lam, sm_k, inc_cc, max_du, cc_rm, use_rw in cand_configs:
                key = (r_lam, sm_k, inc_cc, cc_rm, use_rw)
                if key not in solve_cache:
                    solve_cache[key] = self._solve_irls_jacobian_step(
                        J,
                        R,
                        t_knots,
                        knot_ms,
                        r_lam,
                        sm_k,
                        include_cc11=inc_cc,
                        cc_ridge_mult=cc_rm,
                        U_cur=U,
                        u_anchor=anchor_vec,
                        prior_lam=0.06,
                        frame_weights=(self.regime_weights if use_rw else None),
                    )
                dU, dCC_k = solve_cache[key]
                U_new = np.clip(U + np.clip(step_s * dU, -max_du, max_du), 0.0, 1.0)
                if inc_cc:
                    dCC_5ms = np.interp(self.cc11_times, t_knots, dCC_k) * cc_scale * step_s
                    dCC_5ms = gaussian_smooth_1d(np.clip(dCC_5ms, -15.0, 15.0), 1.6)
                    no_up_mask = (~self.in_note_5ms) | self.pre_off_35ms
                    dCC_5ms = np.where(no_up_mask, np.minimum(dCC_5ms, 0.0), dCC_5ms)
                    cc_new = self._enforce_cc11_release_and_rest_guards(cc11_f + dCC_5ms)
                else:
                    cc_new = cc11_f.copy()
                U_new = self._apply_physical_guards(U_new, t_knots, cc_new)
                cand_states.append((U_new, cc_new, step_s, r_lam, sm_k, inc_cc, use_rw))
                cand_specs.append({
                    "latency_ms": latency_ms,
                    "cc11_f": cc_new,
                    "pb_offset_semi": pb_offset,
                    "t_knots": t_knots,
                    "U": U_new,
                })

            cand_renders = self.render_batch(cand_specs)
            improved = False
            best_scratch_pen = 0.012 * max(0, best_hnr["scratch_count"] - real_scratch_ref - 3)
            base_wd = best_sc.get("worst_decile_mel_db", best_sc["active_log_mel_db"])
            best_obj = (
                best_sc["active_log_mel_db"]
                + self.m8_warmth_weight * best_sc.get("warmth_valley_db", 0.0)
                + 0.22 * max(0.0, best_sc["eMAE_db"] - 1.0)
                + 0.30 * best_sc["rms_shortfall_db"]
                + best_scratch_pen
            )
            chosen_cfg = None

            for (U_c, cc_c, step_s, r_lam, sm_k, inc_cc, use_rw), (r_c, s_c) in zip(cand_states, cand_renders):
                sc_c = self.score_audio(r_c)
                if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                    continue
                base_c_obj = (
                    sc_c["active_log_mel_db"]
                    + self.m8_warmth_weight * sc_c.get("warmth_valley_db", 0.0)
                    + 0.22 * max(0.0, sc_c["eMAE_db"] - 1.0)
                    + 0.30 * sc_c["rms_shortfall_db"]
                )
                if base_c_obj >= best_obj + 0.25:
                    continue
                # Universal physical pitch-lock guard (prevents lip/reed/bow shattering on ALL families!)
                hnr_c = self.hnr_scratch_metrics(sc_c["pms_norm"])
                if hnr_c["scratch_count"] > best_hnr["scratch_count"] + 4:
                    continue
                if hnr_c["p10_hnr_db"] < best_hnr["p10_hnr_db"] - 2.0 and hnr_c["p10_hnr_db"] < 12.0:
                    continue
                scratch_pen = 0.012 * max(0, hnr_c["scratch_count"] - real_scratch_ref - 3)
                res_c = self.fast_res_l1(sc_c["pms_norm"])
                res_pen = 0.025 * max(0.0, res_c - best_res_l1 - 0.20)
                obj = base_c_obj + scratch_pen + res_pen
                if obj < best_obj - 1e-4:
                    best_obj = obj
                    U = U_c
                    cc11_f = cc_c
                    best_sc, best_raw, best_st = sc_c, r_c, s_c
                    best_res_l1 = res_c
                    best_hnr = hnr_c
                    chosen_cfg = (step_s, r_lam, sm_k, inc_cc, use_rw)
                    improved = True

            if self.verbose:
                cfg_s = (
                    f"step={chosen_cfg[0]:.2f} lam={chosen_cfg[1]:.1f} sm={chosen_cfg[2]:.1f} cc={int(chosen_cfg[3])} rw={int(chosen_cfg[4])}"
                    if chosen_cfg
                    else "hold"
                )
                atk_s = f"/atk={cur_atk_ms:.0f}ms({n_atk_wins}w)" if cur_atk_ms else ""
                scr_s = f" scr={best_hnr['scratch_count']}"
                print(
                    f"  [stage3 traj {rnd+1}/{rounds} knot={knot_ms:.0f}ms{atk_s} ({n_knots}k)] "
                    f"act_mel={best_sc['active_log_mel_db']:.3f}dB resL1={best_res_l1:.2f}dB "
                    f"atk60={best_sc['attack_60ms_db']:.2f}dB eMAE={best_sc['eMAE_db']:.2f}dB{scr_s} "
                    f"d2>0.25={best_sc['crackle_count']} ({cfg_s})"
                )

            # Between coarse and fine rounds: damped CC11 energy re-lock (strictly mel-improving!)
            # + 1-round strict pitch re-check to cancel embouchure/lip-tension pitch pull before fine knots
            if rnd == mid_rnd:
                if relock_rounds > 0 and (best_sc["eMAE_db"] > 0.95 or best_sc["rms_shortfall_db"] > 0.05):
                    cc11_f, U, best_sc, best_raw, best_st = self.cc11_energy_relock(
                        latency_ms,
                        cc11_f,
                        pb_offset,
                        best_sc,
                        best_raw,
                        best_st,
                        t_knots=t_knots,
                        U=U,
                        relock_rounds=min(2, int(relock_rounds)),
                        tag=f"stage3.{rnd+1} relock",
                        last_J=J,
                        last_bands=bands,
                        last_knot_ms=knot_ms,
                    )
                if pitch_rounds > 0:
                    pb_offset, best_sc, best_raw, best_st, _, _, _, _ = self.pitch_polish_round(
                        latency_ms,
                        cc11_f,
                        pb_offset,
                        best_sc,
                        best_raw,
                        best_st,
                        t_knots=t_knots,
                        U=U,
                        tag=f"stage3.{rnd+1} pitch",
                        strict=True,
                    )
                best_res_l1 = self.fast_res_l1(best_sc["pms_norm"])
                best_hnr = self.hnr_scratch_metrics(best_sc["pms_norm"])

            last_J = J
            last_bands = bands
            last_knot_ms = knot_ms

        return cc11_f, pb_offset, t_knots, U, best_sc, best_raw, best_st, last_J, last_bands, last_knot_ms

    # =========================================================================
    # Stage 3b: Fine 24 ms Vibrato-Band Trajectory Pass (10 ms emission)
    # =========================================================================
    def stage3b_vibrato_inversion(
        self,
        latency_ms,
        cc11_f,
        pb_offset,
        t_knots,
        U,
        best_sc,
        best_raw,
        best_st,
        vib_rounds=2,
        vib_knot_ms=24.0,
        attack_knot_ms=12.0,
    ):
        """Fine 24 ms sustain-knot trajectory pass tracking 3-9 Hz vibrato-coupled timbre modulation.

        Runs 1-2 rounds AFTER the 45 ms Stage 3 pass, emitted on a 10 ms grid with gentle
        smoothness regularization, control-centroid prior, and Schelleng anti-scratch guard.
        Strictly accepted ONLY if active_log_mel_db improves, d2>0.25 == 0, and neither
        resL1 nor HNR/scratchiness degrades.
        """
        C = len(self.traj_ctrl_ids)
        if C == 0 or vib_rounds <= 0 or t_knots is None or U is None:
            return cc11_f, t_knots, U, best_sc, best_raw, best_st, None, None, vib_knot_ms

        anchor_vec = np.array(
            [
                float(self.overrides[cid]) if cid in self.locked_keys
                else float(self.ctrl_defaults.get(cid, 0.5))
                for cid in self.traj_ctrl_ids
            ],
            dtype=np.float64,
        )
        cc_scale = 20.0
        best_res_l1 = self.fast_res_l1(best_sc["pms_norm"])
        best_hnr = self.hnr_scratch_metrics(best_sc["pms_norm"])
        last_J = None
        last_bands = best_sc["bands"]
        cur_knot_ms = float(vib_knot_ms)

        for rnd in range(max(0, int(vib_rounds))):
            knot_ms = float(vib_knot_ms) if rnd == 0 else max(20.0, float(vib_knot_ms) - 2.0)
            cur_knot_ms = knot_ms
            cur_atk_ms = float(attack_knot_ms) if (attack_knot_ms is not None and float(attack_knot_ms) > 0.0) else None
            new_t_knots, n_atk_wins = self._build_adaptive_knots(knot_ms, cur_atk_ms)
            n_knots = len(new_t_knots)
            U_fine = np.column_stack([
                np.interp(new_t_knots, t_knots, U[:, ci]) for ci in range(C)
            ])
            U_fine = self._apply_physical_guards(U_fine, new_t_knots, cc11_f)

            delta_u = 0.08
            delta_cc = 4.5
            pert_specs = []
            pert_meta = []
            for ci in range(C):
                U_p = U_fine.copy()
                U_p[:, ci] = np.clip(U_fine[:, ci] + delta_u, 0.0, 1.0)
                U_m = U_fine.copy()
                U_m[:, ci] = np.clip(U_fine[:, ci] - delta_u, 0.0, 1.0)
                pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_p})
                pert_meta.append((ci, +1))
                pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_m})
                pert_meta.append((ci, -1))

            cc_p = np.clip(cc11_f + delta_cc, 1.0, 127.0)
            cc_m = np.clip(cc11_f - delta_cc, 1.0, 127.0)
            pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc_p, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_fine})
            pert_meta.append((C, +1))
            pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc_m, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_fine})
            pert_meta.append((C, -1))

            pert_renders = self.render_batch(pert_specs)

            bands = best_sc["bands"]
            M_c = self.M_act_clamped[:, bands]
            N_base_c = np.maximum(best_sc["N_mel"][self.active_mask], self.fl)[:, bands]
            R = M_c - N_base_c
            T_act, B_act = R.shape
            J = np.zeros((T_act, B_act, C + 1), dtype=np.float64)
            base_gain = best_sc["gain"]

            N_plus = {}
            N_minus = {}
            for (col, sgn), (raw_c, _st_c) in zip(pert_meta, pert_renders):
                sc_fixed = self.score_audio(raw_c, fixed_gain=base_gain)
                Nc_fixed = np.maximum(sc_fixed["N_mel"][self.active_mask], self.fl)[:, bands]
                if sgn > 0:
                    N_plus[col] = Nc_fixed
                else:
                    N_minus[col] = Nc_fixed

            for ci in range(C):
                u_p_t = np.interp(self.active_times, new_t_knots, np.clip(U_fine[:, ci] + delta_u, 0.0, 1.0))
                u_m_t = np.interp(self.active_times, new_t_knots, np.clip(U_fine[:, ci] - delta_u, 0.0, 1.0))
                du_t = np.maximum(u_p_t - u_m_t, 0.02)
                J[:, :, ci] = np.clip((N_plus[ci] - N_minus[ci]) / du_t[:, None], -45.0, 45.0)

            cc_p_t = np.interp(self.active_times, self.cc11_times, cc_p)
            cc_m_t = np.interp(self.active_times, self.cc11_times, cc_m)
            dcc_norm_t = np.maximum((cc_p_t - cc_m_t) / cc_scale, 0.05)
            J[:, :, C] = np.clip((N_plus[C] - N_minus[C]) / dcc_norm_t[:, None], -45.0, 45.0)

            # Build 3-9 Hz vibrato-band residual emphasis weights (so half the candidates focus on vibrato cycles)
            if T_act >= 16:
                freqs_t = np.fft.rfftfreq(T_act, 0.01)
                Rf = np.fft.rfft(R, axis=0)
                bm_vib = (freqs_t >= 3.0) & (freqs_t < 9.0)
                Rf_vib = np.zeros_like(Rf)
                Rf_vib[bm_vib] = Rf[bm_vib]
                R_vib = np.fft.irfft(Rf_vib, n=T_act, axis=0)
                vib_amp = np.mean(np.abs(R_vib), axis=1)
                vib_fw = 0.65 + 0.85 * np.clip(vib_amp / (float(np.mean(vib_amp)) + 1e-6), 0.0, 2.5)
            else:
                vib_fw = None

            # 8 diverse fine 24 ms candidates (conservative 0.25..0.95 steps, gentle smoothness 0.35-0.65)
            cand_configs = [
                # (step_s, ridge_lam, smooth_knots, include_cc11, max_du, cc_rm, use_vib_fw)
                (0.28, 2.8, 0.65, False, 0.12, 1.0, False),
                (0.50, 2.0, 0.50, False, 0.18, 1.0, False),
                (0.80, 1.4, 0.40, False, 0.24, 1.0, False),
                (0.65, 1.6, 0.35, False, 0.20, 1.0, True),
                (0.30, 2.6, 0.60, True, 0.12, 3.0, False),
                (0.55, 1.8, 0.45, True, 0.18, 2.5, False),
                (0.70, 1.5, 0.35, True, 0.22, 2.5, True),
                (0.95, 1.1, 0.35, True, 0.26, 2.0, False),
            ]

            solve_cache = {}
            cand_states = []
            cand_specs = []
            for step_s, r_lam, sm_k, inc_cc, max_du, cc_rm, use_vfw in cand_configs:
                key = (r_lam, sm_k, inc_cc, cc_rm, use_vfw)
                if key not in solve_cache:
                    solve_cache[key] = self._solve_irls_jacobian_step(
                        J,
                        R,
                        new_t_knots,
                        knot_ms,
                        r_lam,
                        sm_k,
                        include_cc11=inc_cc,
                        cc_ridge_mult=cc_rm,
                        U_cur=U_fine,
                        u_anchor=anchor_vec,
                        prior_lam=0.03,
                        frame_weights=(vib_fw if use_vfw else None),
                    )
                dU, dCC_k = solve_cache[key]
                U_new = np.clip(U_fine + np.clip(step_s * dU, -max_du, max_du), 0.0, 1.0)
                if inc_cc:
                    dCC_5ms = np.interp(self.cc11_times, new_t_knots, dCC_k) * cc_scale * step_s
                    dCC_5ms = gaussian_smooth_1d(np.clip(dCC_5ms, -9.0, 9.0), 1.4)
                    no_up_mask = (~self.in_note_5ms) | self.pre_off_35ms
                    dCC_5ms = np.where(no_up_mask, np.minimum(dCC_5ms, 0.0), dCC_5ms)
                    cc_new = self._enforce_cc11_release_and_rest_guards(cc11_f + dCC_5ms)
                else:
                    cc_new = cc11_f.copy()
                U_new = self._apply_physical_guards(U_new, new_t_knots, cc_new)
                cand_states.append((U_new, cc_new, step_s, r_lam, sm_k, inc_cc, use_vfw))
                cand_specs.append({
                    "latency_ms": latency_ms,
                    "cc11_f": cc_new,
                    "pb_offset_semi": pb_offset,
                    "t_knots": new_t_knots,
                    "U": U_new,
                })

            cand_renders = self.render_batch(cand_specs)
            base_mel = best_sc["active_log_mel_db"]
            base_emae = best_sc["eMAE_db"]
            base_short = best_sc["rms_shortfall_db"]
            improved = False
            best_mel_win = base_mel
            win_state = None

            for (U_c, cc_c, step_s, r_lam, sm_k, inc_cc, use_vfw), (r_c, s_c) in zip(cand_states, cand_renders):
                sc_c = self.score_audio(r_c)
                if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                    continue
                # STRICT STAGE 3b GATE:
                # 1. Must strictly improve active_log_mel_db
                if sc_c["active_log_mel_db"] >= best_mel_win - 1e-4:
                    continue
                # 2. Must not degrade eMAE or RMS headroom
                if sc_c["eMAE_db"] > max(base_emae + 0.10, 1.05):
                    continue
                if sc_c["rms_shortfall_db"] > base_short + 0.02:
                    continue
                # 3. Must not degrade resL1
                res_c = self.fast_res_l1(sc_c["pms_norm"])
                if res_c > best_res_l1 + 0.10:
                    continue
                # 4. Must not degrade HNR or add scratch frames (universal pitch-lock guard)
                hnr_c = self.hnr_scratch_metrics(sc_c["pms_norm"])
                if hnr_c["mean_hnr_db"] < best_hnr["mean_hnr_db"] - 0.15:
                    continue
                if hnr_c["scratch_count"] > best_hnr["scratch_count"] + 1:
                    continue

                best_mel_win = sc_c["active_log_mel_db"]
                win_state = (U_c, cc_c, sc_c, r_c, s_c, res_c, hnr_c, (step_s, r_lam, sm_k, inc_cc, use_vfw))
                improved = True

            if improved and win_state is not None:
                U, cc11_f, best_sc, best_raw, best_st, best_res_l1, best_hnr, chosen_cfg = win_state
                t_knots = new_t_knots
                last_J = J
                last_bands = bands
            else:
                chosen_cfg = None

            if self.verbose:
                vib_pct = self.vib_band_residual_pct(best_sc["N_mel"], best_sc["bands"])
                cfg_s = (
                    f"step={chosen_cfg[0]:.2f} lam={chosen_cfg[1]:.1f} sm={chosen_cfg[2]:.2f} cc={int(chosen_cfg[3])} vfw={int(chosen_cfg[4])}"
                    if chosen_cfg
                    else "hold"
                )
                scr_s = f" scr={best_hnr['scratch_count']}" if self.is_strings else ""
                print(
                    f"  [stage3b vib {rnd+1}/{vib_rounds} knot={knot_ms:.0f}ms ({n_knots}k)] "
                    f"act_mel={best_sc['active_log_mel_db']:.3f}dB resL1={best_res_l1:.2f}dB "
                    f"vib3-9Hz={vib_pct:.1f}% HNR={best_hnr['mean_hnr_db']:.1f}dB{scr_s} "
                    f"eMAE={best_sc['eMAE_db']:.2f}dB d2>0.25={best_sc['crackle_count']} ({cfg_s})"
                )
            if not improved:
                break

        return cc11_f, t_knots, U, best_sc, best_raw, best_st, last_J, last_bands, cur_knot_ms

    # =========================================================================
    # Stage 3b+: Wild Bet 3 — Fine 16 ms Vibrato + Per-Note Dynamic Scale Polish
    # =========================================================================
    def stage3b_plus_fine_vibrato_polish(
        self,
        latency_ms,
        cc11_f,
        pb_offset,
        t_knots,
        U,
        best_sc,
        best_raw,
        best_st,
        last_J=None,
        last_bands=None,
        fine_vib_rounds=1,
        fine_knot_ms=16.0,
        attack_knot_ms=12.0,
        note_onset_shifts_ms=None,
    ):
        """Wild Bet 3: Fine 16 ms vibrato-harmonic knot pass + per-note dynamic scale polish.

        Runs on clips with dur <= 6.0 s or sustained expressive notes > 0.6 s.
        Strictly gated on active_log_mel_db, resL1, HNR, scratch_count, and d2 == 0.
        """
        C = len(self.traj_ctrl_ids)
        if C == 0 or fine_vib_rounds <= 0 or t_knots is None or U is None:
            return cc11_f, t_knots, U, best_sc, best_raw, best_st, last_J, last_bands, fine_knot_ms, False

        notes = self.perf.get("notes", [])
        has_long_note = any(((nt["end_f"] - nt["start_f"]) * D.HOP_SEC) > 0.60 for nt in notes)
        if self.dur_s > 6.0 and not has_long_note:
            return cc11_f, t_knots, U, best_sc, best_raw, best_st, last_J, last_bands, fine_knot_ms, False

        anchor_vec = np.array(
            [
                float(self.overrides[cid]) if cid in self.locked_keys
                else float(self.ctrl_defaults.get(cid, 0.5))
                for cid in self.traj_ctrl_ids
            ],
            dtype=np.float64,
        )
        cc_scale = 20.0
        best_res_l1 = self.fast_res_l1(best_sc["pms_norm"])
        best_hnr = self.hnr_scratch_metrics(best_sc["pms_norm"])
        any_improved = False

        # Build fine 16 ms knots across short clips or strictly inside sustained > 0.6 s notes
        if self.dur_s <= 6.0:
            cur_atk_ms = float(attack_knot_ms) if (attack_knot_ms is not None and float(attack_knot_ms) > 0.0) else None
            new_t_knots, _ = self._build_adaptive_knots(float(fine_knot_ms), cur_atk_ms)
        else:
            pts = list(t_knots)
            fk_s = float(fine_knot_ms) / 1000.0
            for nt in notes:
                t0 = float(nt["start_f"]) * D.HOP_SEC
                t1 = float(nt["end_f"]) * D.HOP_SEC
                if (t1 - t0) > 0.60:
                    n_seg = max(4, int(round((t1 - t0) / fk_s)))
                    pts.extend(np.linspace(t0, t1, n_seg + 1, dtype=np.float64).tolist())
            arr = np.sort(np.asarray(pts, dtype=np.float64))
            dedup = [0.0]
            for tv in arr:
                if 0.0 < tv < self.dur_s and (tv - dedup[-1]) >= 0.008 and (self.dur_s - tv) >= 0.008:
                    dedup.append(float(tv))
            dedup.append(float(self.dur_s))
            new_t_knots = np.asarray(dedup, dtype=np.float64)

        for rnd in range(max(0, int(fine_vib_rounds))):
            U_fine = np.column_stack([
                np.interp(new_t_knots, t_knots, U[:, ci]) for ci in range(C)
            ])
            U_fine = self._apply_physical_guards(U_fine, new_t_knots, cc11_f, max_slew_per_sec=3.6)

            delta_u = 0.06
            delta_cc = 3.5
            pert_specs = []
            pert_meta = []
            for ci in range(C):
                U_p = U_fine.copy()
                U_p[:, ci] = np.clip(U_fine[:, ci] + delta_u, 0.0, 1.0)
                U_m = U_fine.copy()
                U_m[:, ci] = np.clip(U_fine[:, ci] - delta_u, 0.0, 1.0)
                pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_p, "note_onset_shifts_ms": note_onset_shifts_ms})
                pert_meta.append((ci, +1))
                pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc11_f, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_m, "note_onset_shifts_ms": note_onset_shifts_ms})
                pert_meta.append((ci, -1))
            cc_p = np.clip(cc11_f + delta_cc, 1.0, 127.0)
            cc_m = np.clip(cc11_f - delta_cc, 1.0, 127.0)
            pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc_p, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_fine, "note_onset_shifts_ms": note_onset_shifts_ms})
            pert_meta.append((C, +1))
            pert_specs.append({"latency_ms": latency_ms, "cc11_f": cc_m, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_fine, "note_onset_shifts_ms": note_onset_shifts_ms})
            pert_meta.append((C, -1))

            pert_renders = self.render_batch(pert_specs)

            bands = best_sc["bands"]
            M_c = self.M_act_clamped[:, bands]
            N_base_c = np.maximum(best_sc["N_mel"][self.active_mask], self.fl)[:, bands]
            R = M_c - N_base_c
            T_act, B_act = R.shape
            J = np.zeros((T_act, B_act, C + 1), dtype=np.float64)
            base_gain = best_sc["gain"]

            N_plus = {}
            N_minus = {}
            for (col, sgn), (raw_c, _st_c) in zip(pert_meta, pert_renders):
                sc_fixed = self.score_audio(raw_c, fixed_gain=base_gain)
                Nc_fixed = np.maximum(sc_fixed["N_mel"][self.active_mask], self.fl)[:, bands]
                if sgn > 0:
                    N_plus[col] = Nc_fixed
                else:
                    N_minus[col] = Nc_fixed

            for ci in range(C):
                u_p_t = np.interp(self.active_times, new_t_knots, np.clip(U_fine[:, ci] + delta_u, 0.0, 1.0))
                u_m_t = np.interp(self.active_times, new_t_knots, np.clip(U_fine[:, ci] - delta_u, 0.0, 1.0))
                du_t = np.maximum(u_p_t - u_m_t, 0.02)
                J[:, :, ci] = np.clip((N_plus[ci] - N_minus[ci]) / du_t[:, None], -45.0, 45.0)
            cc_p_t = np.interp(self.active_times, self.cc11_times, cc_p)
            cc_m_t = np.interp(self.active_times, self.cc11_times, cc_m)
            dcc_norm_t = np.maximum((cc_p_t - cc_m_t) / cc_scale, 0.05)
            J[:, :, C] = np.clip((N_plus[C] - N_minus[C]) / dcc_norm_t[:, None], -45.0, 45.0)

            # 3-9 Hz vibrato emphasis weights
            if T_act >= 16:
                freqs_t = np.fft.rfftfreq(T_act, 0.01)
                Rf = np.fft.rfft(R, axis=0)
                bm_vib = (freqs_t >= 3.0) & (freqs_t < 9.5)
                Rf_vib = np.zeros_like(Rf)
                Rf_vib[bm_vib] = Rf[bm_vib]
                R_vib = np.fft.irfft(Rf_vib, n=T_act, axis=0)
                vib_amp = np.mean(np.abs(R_vib), axis=1)
                vib_fw = 0.60 + 0.95 * np.clip(vib_amp / (float(np.mean(vib_amp)) + 1e-6), 0.0, 2.5)
            else:
                vib_fw = None

            # 6 fine 16 ms vibrato-harmonic candidates + 2 per-note dynamic scale polish candidates
            cand_configs = [
                (0.25, 3.0, 0.55, False, 0.10, 1.0, False),
                (0.45, 2.0, 0.45, False, 0.14, 1.0, False),
                (0.60, 1.6, 0.35, False, 0.18, 1.0, True),
                (0.35, 2.4, 0.50, True, 0.12, 3.0, False),
                (0.55, 1.7, 0.40, True, 0.16, 2.5, True),
                (0.75, 1.3, 0.35, True, 0.20, 2.0, False),
            ]
            solve_cache = {}
            cand_states = []
            cand_specs = []
            for step_s, r_lam, sm_k, inc_cc, max_du, cc_rm, use_vfw in cand_configs:
                key = (r_lam, sm_k, inc_cc, cc_rm, use_vfw)
                if key not in solve_cache:
                    solve_cache[key] = self._solve_irls_jacobian_step(
                        J, R, new_t_knots, float(fine_knot_ms), r_lam, sm_k,
                        include_cc11=inc_cc, cc_ridge_mult=cc_rm,
                        U_cur=U_fine, u_anchor=anchor_vec, prior_lam=0.025,
                        frame_weights=(vib_fw if use_vfw else None),
                    )
                dU, dCC_k = solve_cache[key]
                U_new = np.clip(U_fine + np.clip(step_s * dU, -max_du, max_du), 0.0, 1.0)
                if inc_cc:
                    dCC_5ms = np.interp(self.cc11_times, new_t_knots, dCC_k) * cc_scale * step_s
                    dCC_5ms = gaussian_smooth_1d(np.clip(dCC_5ms, -7.0, 7.0), 1.3)
                    no_up_mask = (~self.in_note_5ms) | self.pre_off_35ms
                    dCC_5ms = np.where(no_up_mask, np.minimum(dCC_5ms, 0.0), dCC_5ms)
                    cc_new = self._enforce_cc11_release_and_rest_guards(cc11_f + dCC_5ms)
                else:
                    cc_new = cc11_f.copy()
                U_new = self._apply_physical_guards(U_new, new_t_knots, cc_new, max_slew_per_sec=3.6)
                cand_states.append((U_new, cc_new, f"16ms_s={step_s:.2f}_cc={int(inc_cc)}_v={int(use_vfw)}"))
                cand_specs.append({"latency_ms": latency_ms, "cc11_f": cc_new, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_new, "note_onset_shifts_ms": note_onset_shifts_ms})

            # Per-note dynamic scale polish (2 candidates): adjust per-note scalar CC11 bias + Jacobian U rebalance
            if len(notes) >= 2:
                note_cc_delta = np.zeros(self.n_cc11, dtype=np.float64)
                for nt in notes:
                    t0 = float(nt["start_f"]) * D.HOP_SEC
                    t1 = float(nt["end_f"]) * D.HOP_SEC
                    m_act = (self.active_times >= t0) & (self.active_times <= t1)
                    if int(np.sum(m_act)) < 3:
                        continue
                    err_med = float(np.median(best_sc["g_l1_db"][m_act]))
                    if abs(err_med) > 0.35:
                        i0 = max(0, int(round(t0 / self.cc11_hop_sec)))
                        i1 = min(self.n_cc11, int(round(t1 / self.cc11_hop_sec)))
                        note_cc_delta[i0:i1] = np.clip(err_med * 1.4, -8.0, 8.0)
                if np.any(np.abs(note_cc_delta) > 0.2):
                    for sc_mult in (0.55, 1.0):
                        cc_nd = self._enforce_cc11_release_and_rest_guards(
                            cc11_f + gaussian_smooth_1d(note_cc_delta * sc_mult, 2.2)
                        )
                        dcc_act = np.interp(self.active_times, self.cc11_times, cc_nd - cc11_f) / cc_scale
                        R_comp = R - J[:, :, C] * dcc_act[:, None]
                        dU_nd, _ = self._solve_irls_jacobian_step(
                            J, R_comp, new_t_knots, float(fine_knot_ms), 2.0, 0.55,
                            include_cc11=False, U_cur=U_fine, u_anchor=anchor_vec, prior_lam=0.03,
                        )
                        U_nd = self._apply_physical_guards(
                            np.clip(U_fine + np.clip(0.55 * dU_nd, -0.14, 0.14), 0.0, 1.0),
                            new_t_knots, cc_nd, max_slew_per_sec=3.6,
                        )
                        cand_states.append((U_nd, cc_nd, f"note_dyn_m={sc_mult:.2f}"))
                        cand_specs.append({"latency_ms": latency_ms, "cc11_f": cc_nd, "pb_offset_semi": pb_offset, "t_knots": new_t_knots, "U": U_nd, "note_onset_shifts_ms": note_onset_shifts_ms})

            cand_renders = self.render_batch(cand_specs)
            base_mel = best_sc["active_log_mel_db"]
            base_emae = best_sc["eMAE_db"]
            base_short = best_sc["rms_shortfall_db"]
            improved = False
            best_mel_win = base_mel
            win_state = None

            for (U_c, cc_c, label), (r_c, s_c) in zip(cand_states, cand_renders):
                sc_c = self.score_audio(r_c)
                if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                    continue
                if sc_c["active_log_mel_db"] >= best_mel_win - 1e-4:
                    continue
                if sc_c["eMAE_db"] > max(base_emae + 0.08, 1.05):
                    continue
                if sc_c["rms_shortfall_db"] > base_short + 0.02:
                    continue
                res_c = self.fast_res_l1(sc_c["pms_norm"])
                if res_c > best_res_l1 + 0.06:
                    continue
                hnr_c = self.hnr_scratch_metrics(sc_c["pms_norm"])
                if hnr_c["mean_hnr_db"] < best_hnr["mean_hnr_db"] - 0.12:
                    continue
                if hnr_c["scratch_count"] > best_hnr["scratch_count"]:
                    continue
                best_mel_win = sc_c["active_log_mel_db"]
                win_state = (U_c, cc_c, sc_c, r_c, s_c, res_c, hnr_c, label)
                improved = True

            if improved and win_state is not None:
                U, cc11_f, best_sc, best_raw, best_st, best_res_l1, best_hnr, chosen_lbl = win_state
                t_knots = new_t_knots
                last_J = J
                last_bands = bands
                any_improved = True
            else:
                chosen_lbl = "hold"

            if self.verbose:
                vib_pct = self.vib_band_residual_pct(best_sc["N_mel"], best_sc["bands"])
                print(
                    f"  [stage3b+ fine16 {rnd+1}/{fine_vib_rounds} ({len(new_t_knots)}k)] "
                    f"act_mel={best_sc['active_log_mel_db']:.3f}dB resL1={best_res_l1:.2f}dB "
                    f"vib3-9Hz={vib_pct:.1f}% HNR={best_hnr['mean_hnr_db']:.1f}dB scr={best_hnr['scratch_count']} "
                    f"d2>0.25={best_sc['crackle_count']} ({chosen_lbl})"
                )
            if not improved:
                break

        return cc11_f, t_knots, U, best_sc, best_raw, best_st, last_J, last_bands, float(fine_knot_ms), any_improved

    # =========================================================================
    # Stage 3c: Wild Bet 2 (Moonshot 10 Full) — 2D TF Sinkhorn Attack Optimization
    # =========================================================================
    def stage3c_sinkhorn_attack_polish(
        self,
        latency_ms,
        cc11_f,
        pb_offset,
        t_knots,
        U,
        best_sc,
        best_raw,
        best_st,
        last_J=None,
        last_bands=None,
        last_knot_ms=24.0,
    ):
        """Moonshot 10 Full: 2D Time-Frequency Sinkhorn Divergence attack-ignition optimizer.

        1. Computes 2D TF Entropic Optimal Transport (10 log-domain Sinkhorn iterations on
           2 ms-hop 0..60 ms attack patches) for every detected note onset.
        2. Extracts optimal-transport barycentric time-shift offsets (+-8 ms, 1 ms res) +
           0..50 ms CC11 initial attack ramp slope corrections + attack-window timbre knot tweaks.
        3. STRICT GATE: ONLY accepts candidates that strictly lower BOTH attack_60ms_db AND
           whole-clip active_log_mel_db with d2 > 0.25 == 0 and zero HNR/scratch regression.
        """
        notes = self.perf.get("notes", [])
        n_notes = len(notes)
        zero_shifts = np.zeros(n_notes, dtype=np.float64)
        if n_notes == 0:
            return cc11_f, U, zero_shifts, best_sc, best_raw, best_st, 0.0, False

        # Measure baseline 2D TF Sinkhorn divergence & barycentric time lag per note onset
        pms_cur = best_sc["pms_norm"]
        dt_est_ms = np.zeros(n_notes, dtype=np.float64)
        s_divs = []
        atk_cc_err = np.zeros(self.n_cc11, dtype=np.float64)
        pms_rms_5ms = self._compute_rms_5ms_db(pms_cur)

        for idx, nt in enumerate(notes):
            t_on = float(nt["start_f"]) * D.HOP_SEC
            p_real, _ = self.real_attack_patches[idx]
            q_pms, _ = compute_attack_patch_2ms(pms_cur, t_on)
            s_div, dt_ms = sinkhorn_2d_divergence_and_shift(p_real, q_pms, eps=0.06, n_iter=10)
            s_divs.append(s_div)
            # Only shift when Sinkhorn shift is clear (> 1.0 ms) and bounded to +-8 ms
            dt_est_ms[idx] = float(np.clip(dt_ms, -8.0, 8.0)) if abs(dt_ms) >= 1.0 else 0.0

            # Measure 0..50 ms attack-window 5 ms RMS shortfall for initial CC11 ramp slope polish
            i0 = max(0, int(round((t_on - 0.005) / self.cc11_hop_sec)))
            i1 = min(self.n_cc11, int(round((t_on + 0.050) / self.cc11_hop_sec)))
            if i1 > i0:
                seg_err = np.clip(self.real_rms_5ms_db[i0:i1] - pms_rms_5ms[i0:i1], -12.0, 12.0)
                # Taper window smoothly across [0..50 ms]
                win = np.hanning(max(3, (i1 - i0) * 2))[: i1 - i0]
                if len(win) < i1 - i0:
                    win = np.ones(i1 - i0, dtype=np.float64)
                atk_cc_err[i0:i1] = np.maximum(atk_cc_err[i0:i1], seg_err * win) if np.mean(seg_err) > 0 else seg_err * win

        mean_sdiv_before = float(np.mean(s_divs)) if s_divs else 0.0
        atk_cc_smooth = gaussian_smooth_1d(atk_cc_err, 1.2)

        # Build attack-window-only timbre nudge from last_J if available
        dU_atk = None
        if last_J is not None and last_bands is not None and U is not None and t_knots is not None:
            C = U.shape[1]
            if last_J.shape[2] == C + 1:
                M_c = self.M_act_clamped[:, last_bands]
                N_cur = np.maximum(best_sc["N_mel"][self.active_mask], self.fl)[:, last_bands]
                if M_c.shape == last_J[:, :, 0].shape:
                    R_cur = M_c - N_cur
                    atk_fw = np.zeros(len(self.active_times), dtype=np.float64)
                    for nt in notes:
                        t_on = float(nt["start_f"]) * D.HOP_SEC
                        m = (self.active_times >= t_on - 0.005) & (self.active_times <= t_on + 0.060)
                        atk_fw = np.where(m, 1.0, atk_fw)
                    if np.any(atk_fw > 0.0):
                        dU_raw, _ = self._solve_irls_jacobian_step(
                            last_J, R_cur, t_knots, last_knot_ms,
                            ridge_lam=2.2, smooth_knots=0.35, include_cc11=False,
                            frame_weights=atk_fw,
                        )
                        # Zero out updates on sustain knots outside [t_on - 15 ms, t_on + 65 ms]
                        k_mask = np.zeros(len(t_knots), dtype=np.float64)
                        for nt in notes:
                            t_on = float(nt["start_f"]) * D.HOP_SEC
                            k_mask = np.where((t_knots >= t_on - 0.015) & (t_knots <= t_on + 0.065), 1.0, k_mask)
                        dU_atk = dU_raw * k_mask[:, None]

        # Build 8 parallel candidates covering onset micro-shifts (all + top-error notes),
        # 0..50 ms CC11 attack slopes, and joint attack timbre knot tweaks
        s_arr = np.asarray(s_divs, dtype=np.float64) if s_divs else np.zeros(n_notes, dtype=np.float64)
        hard_mask = s_arr >= float(np.median(s_arr)) if len(s_arr) >= 4 else np.ones(n_notes, dtype=bool)
        sh_half = np.rint(np.clip(0.55 * dt_est_ms, -8.0, 8.0))
        sh_full = np.rint(np.clip(0.95 * dt_est_ms, -8.0, 8.0))
        sh_hard = np.where(hard_mask, np.rint(np.clip(0.85 * dt_est_ms, -8.0, 8.0)), 0.0)

        cc_atk_lo = np.clip(cc11_f + np.clip(0.65 * atk_cc_smooth, -9.0, 9.0), 0.0, 127.0)
        cc_atk_hi = np.clip(cc11_f + np.clip(1.35 * atk_cc_smooth, -14.0, 14.0), 0.0, 127.0)

        U_atk_lo = (
            self._apply_physical_guards(np.clip(U + np.clip(0.45 * dU_atk, -0.14, 0.14), 0.0, 1.0), t_knots, cc11_f)
            if dU_atk is not None
            else U
        )
        U_atk_hi = (
            self._apply_physical_guards(np.clip(U + np.clip(0.80 * dU_atk, -0.20, 0.20), 0.0, 1.0), t_knots, cc_atk_lo)
            if dU_atk is not None
            else U
        )

        cand_list = [
            (sh_half, cc11_f, U, "shift_0.55"),
            (sh_full, cc11_f, U, "shift_0.95"),
            (sh_hard, cc11_f, U, "shift_hard"),
            (zero_shifts, cc_atk_lo, U, "cc_atk_lo"),
            (zero_shifts, cc_atk_hi, U, "cc_atk_hi"),
            (zero_shifts, cc11_f, U_atk_lo, "U_atk_lo"),
            (sh_hard, cc_atk_lo, U_atk_lo, "hard+cc+U_lo"),
            (sh_half, cc_atk_hi, U_atk_hi, "shift+cc+U_hi"),
        ]

        batch = self.render_batch([
            {
                "latency_ms": latency_ms,
                "cc11_f": c_cc,
                "pb_offset_semi": pb_offset,
                "t_knots": t_knots,
                "U": c_U,
                "note_onset_shifts_ms": c_sh,
            }
            for (c_sh, c_cc, c_U, _lbl) in cand_list
        ])

        base_mel = best_sc["active_log_mel_db"]
        base_atk = best_sc["attack_60ms_db"]
        base_emae = best_sc["eMAE_db"]
        base_hnr = self.hnr_scratch_metrics(pms_cur)
        best_rank = 1e18
        improved = False
        win_state = None

        for (c_sh, c_cc, c_U, lbl), (r_c, s_c) in zip(cand_list, batch):
            sc_c = self.score_audio(r_c)
            if not sc_c["valid"] or sc_c["crackle_count"] > 0:
                continue
            # STRICT GATE: MUST strictly lower BOTH attack_60ms_db AND whole-clip active_log_mel_db!
            if sc_c["attack_60ms_db"] >= base_atk - 1e-3:
                continue
            if sc_c["active_log_mel_db"] >= base_mel - 1e-4:
                continue
            if sc_c["eMAE_db"] > max(base_emae + 0.10, 1.10):
                continue
            hnr_c = self.hnr_scratch_metrics(sc_c["pms_norm"])
            if hnr_c["mean_hnr_db"] < base_hnr["mean_hnr_db"] - 0.15:
                continue
            if hnr_c["scratch_count"] > base_hnr["scratch_count"] + 1:
                continue
            rank = sc_c["active_log_mel_db"] + 0.35 * sc_c["attack_60ms_db"]
            if rank < best_rank:
                best_rank = rank
                win_state = (c_sh, c_cc, c_U, sc_c, r_c, s_c, lbl)
                improved = True

        best_shifts = zero_shifts
        chosen_lbl = "hold"
        if improved and win_state is not None:
            best_shifts, cc11_f, U, best_sc, best_raw, best_st, chosen_lbl = win_state

        # Compute post-optimization Sinkhorn divergence for reporting
        s_divs_after = []
        pms_after = best_sc["pms_norm"]
        for idx, nt in enumerate(notes):
            t_on = float(nt["start_f"]) * D.HOP_SEC
            p_real, _ = self.real_attack_patches[idx]
            q_pms, _ = compute_attack_patch_2ms(pms_after, t_on)
            sd, _ = sinkhorn_2d_divergence_and_shift(p_real, q_pms, eps=0.06, n_iter=10)
            s_divs_after.append(sd)
        mean_sdiv_after = float(np.mean(s_divs_after)) if s_divs_after else 0.0

        if self.verbose:
            max_sh = int(np.max(np.abs(best_shifts))) if len(best_shifts) else 0
            print(
                f"  [stage3c sinkhorn_atk] act_mel={base_mel:.3f}->{best_sc['active_log_mel_db']:.3f}dB "
                f"atk60={base_atk:.3f}->{best_sc['attack_60ms_db']:.3f}dB "
                f"S_eps={mean_sdiv_before:.4f}->{mean_sdiv_after:.4f} max_shift={max_sh}ms "
                f"d2>0.25={best_sc['crackle_count']} ({chosen_lbl})"
            )

        return cc11_f, U, best_shifts, best_sc, best_raw, best_st, mean_sdiv_after, improved

    def full_spectral_report(self, pms_norm):
        """Compute resonator_l1_db, attack_60ms_db, composite_loss_db matching phys_fit.py."""
        M_pms = B.melgram(pms_norm)
        log_mel = float(D.log_mel_distance_from_melgrams(self.M_real, M_pms))
        active_mel = float(D.active_log_mel_distance_from_melgrams(self.M_real, M_pms, self.active_mask))
        attack_idx = PF.build_attack_frame_indices(self.perf, len(self.M_real))
        attack_60ms = float(PF.attack_60ms_distance_from_melgrams(self.M_real, M_pms, attack_idx))

        real_meta = PF.build_cepstral_meta(self.real_norm, FS)
        real_env = NNI.compute_spectral_envelope(self.real_norm, FS, real_meta)
        if real_env["voiced_frames_used"] > 0:
            cand_meta = PF.build_cepstral_meta(
                pms_norm, FS, ref_f0=real_meta["f0_hz"], ref_voicing=real_meta["voicing"]
            )
            cand_env = NNI.compute_spectral_envelope(pms_norm, FS, cand_meta)
            resonator_l1 = float(
                np.mean(
                    np.abs(
                        np.asarray(cand_env["mean_resonator_db"], dtype=np.float64)
                        - np.asarray(real_env["mean_resonator_db"], dtype=np.float64)
                    )
                )
            )
        else:
            resonator_l1 = 0.0
        comp_loss = PF.W_MEL * log_mel + PF.W_RESONATOR * resonator_l1 + PF.W_ATTACK * attack_60ms
        return {
            "composite_loss_db": round(comp_loss, 3),
            "log_mel_db": round(log_mel, 3),
            "active_log_mel_db": round(active_mel, 3),
            "resonator_l1_db": round(resonator_l1, 3),
            "attack_60ms_db": round(attack_60ms, 3),
        }


def run_virtuoso(args):
    t_start = time.time()
    meta_in = {}
    if args.controls_json:
        with open(args.controls_json, "r", encoding="utf-8") as f:
            meta_in = json.load(f)

    ref_wav = args.ref or meta_in.get("real_wav") or meta_in.get("ref_wav")
    instrument_id = args.instrument or meta_in.get("instrument_id")
    if not ref_wav:
        raise ValueError("Missing --ref <wav> (and not found in --controls-json)")
    if not instrument_id:
        raise ValueError("Missing --instrument <name> (and not found in --controls-json)")

    start_s = args.start if args.start is not None else float(meta_in.get("start_s", 0.0))
    dur_s = args.dur if args.dur is not None else float(meta_in.get("dur_s", 15.0))

    overrides = dict(meta_in.get("overrides", {}))
    explicit_sets = D.parse_set_args(args.sets)
    overrides.update(explicit_sets)

    sess = VirtuosoSession(
        instrument_id=instrument_id,
        real_wav=ref_wav,
        start_s=start_s,
        dur_s=dur_s,
        overrides=overrides,
        workers=args.workers,
        seed=args.seed,
        verbose=not args.quiet,
        locked_keys=set(explicit_sets.keys()),
        pms_bin=args.pms_bin,
    )

    init_latency_ms = (
        D.default_latency_ms(instrument_id, sess.family)
        if args.latency_ms is None
        else max(0.0, float(args.latency_ms))
    )
    cc11_f = sess.perf["cc11"].astype(np.float64)

    if not args.quiet:
        print(
            f"=== Virtuoso Inverse Rendering: {instrument_id} ({sess.family}) "
            f"dur={sess.dur_s:.2f}s notes={len(sess.perf['notes'])} "
            f"traj_ctrls={sess.traj_ctrl_ids} atk_knot={args.attack_knot_ms}ms workers={sess.workers} ==="
        )

    stage_history = []

    # Baseline (latency=0, initial CC11, static controls) for exact before/after logging
    base_raw, _ = sess.render_batch([{"latency_ms": 0.0, "cc11_f": cc11_f}])[0]
    base_sc = sess.score_audio(base_raw)
    base_lag, _, _ = estimate_lag_ms(
        sess.real_norm, base_sc["pms_norm"], sess.M_real, sess.active_mask, base_sc["bands"], sess.fl
    )
    base_f0_med, base_gt50, _, _ = sess.pitch_metrics(base_sc["pms_norm"])
    stage_history.append({
        "stage": "baseline_0ms",
        "active_log_mel_db": round(base_sc["active_log_mel_db"], 4),
        "attack_60ms_db": round(base_sc["attack_60ms_db"], 4),
        "eMAE_db": round(base_sc["eMAE_db"], 3),
        "global_lag_ms": int(base_lag),
        "f0_med_cents": round(base_f0_med, 2),
        "pitch_gt50c_pct": round(base_gt50, 2),
        "pms_drop_pct": round(base_sc["pms_drop_pct"], 2),
        "crackle_count": int(base_sc["crackle_count"]),
        "renders": sess.total_renders,
    })
    if not args.quiet:
        print(
            f"  [baseline 0ms] act_mel={base_sc['active_log_mel_db']:.3f}dB "
            f"atk60={base_sc['attack_60ms_db']:.2f}dB gLag={base_lag:+d}ms "
            f"eMAE={base_sc['eMAE_db']:.2f}dB f0Med={base_f0_med:.1f}c >50c={base_gt50:.1f}% "
            f"drop={base_sc['pms_drop_pct']:.1f}%"
        )

    # Optional Stage 0: Fast Static Coarse Warm-Start (room + top family static tone controls)
    if not args.no_warmstart:
        warm_sc, warm_changed = sess.stage0_static_warmstart(init_latency_ms, cc11_f)
        if warm_sc is not None:
            stage_history.append({
                "stage": "stage0_warmstart",
                "changed": bool(warm_changed),
                "active_log_mel_db": round(warm_sc["active_log_mel_db"], 4),
                "attack_60ms_db": round(warm_sc["attack_60ms_db"], 4),
                "eMAE_db": round(warm_sc["eMAE_db"], 3),
                "crackle_count": int(warm_sc["crackle_count"]),
                "renders": sess.total_renders,
            })

    # Stage 1: Exact Lag Alignment + Closed-Loop Pitch Feedback
    latency_ms, pb_offset, best_sc, best_raw, best_st, lag1, f0_med1, gt50_1 = sess.stage1_lag_and_pitch(
        init_latency_ms, cc11_f, pitch_rounds=args.pitch_rounds
    )
    stage_history.append({
        "stage": "stage1_lag_pitch",
        "active_log_mel_db": round(best_sc["active_log_mel_db"], 4),
        "attack_60ms_db": round(best_sc["attack_60ms_db"], 4),
        "eMAE_db": round(best_sc["eMAE_db"], 3),
        "latency_ms": round(latency_ms, 2),
        "global_lag_ms": int(lag1),
        "f0_med_cents": round(f0_med1, 2),
        "pitch_gt50c_pct": round(gt50_1, 2),
        "pms_drop_pct": round(best_sc["pms_drop_pct"], 2),
        "crackle_count": int(best_sc["crackle_count"]),
        "renders": sess.total_renders,
    })

    # Stage 2: Closed-Loop Iterative CC11 Envelope Inversion
    cc11_f, best_sc, best_raw, best_st = sess.stage2_cc11_inversion(
        latency_ms, cc11_f, pb_offset, best_sc, best_raw, best_st, env_rounds=args.env_rounds
    )
    stage_history.append({
        "stage": "stage2_cc11_env",
        "active_log_mel_db": round(best_sc["active_log_mel_db"], 4),
        "attack_60ms_db": round(best_sc["attack_60ms_db"], 4),
        "eMAE_db": round(best_sc["eMAE_db"], 3),
        "pms_drop_pct": round(best_sc["pms_drop_pct"], 2),
        "crackle_count": int(best_sc["crackle_count"]),
        "renders": sess.total_renders,
    })

    # Stage 3: Closed-Loop Multi-Control Time-Varying Trajectory Optimization (with Moonshot 10 attack knots + Integration 2 regime weighting)
    cc11_f, pb_offset, t_knots, U, best_sc, best_raw, best_st, last_J, last_bands, last_knot_ms = sess.stage3_trajectory_inversion(
        latency_ms,
        cc11_f,
        pb_offset,
        best_sc,
        best_raw,
        best_st,
        rounds=args.rounds,
        base_knot_ms=args.knot_ms,
        attack_knot_ms=(args.attack_knot_ms if args.attack_knot_ms > 0 else None),
        relock_rounds=args.relock_rounds,
        pitch_rounds=args.pitch_rounds,
        use_regime_weights=not args.no_regime_weights,
    )

    # Stage 3b: Fine 24 ms Vibrato-Band Trajectory Pass (10 ms emission, strict mel/resL1/HNR gate)
    if args.vib_rounds > 0 and t_knots is not None and U is not None:
        cc11_f, t_knots, U, best_sc, best_raw, best_st, vib_J, vib_bands, vib_knot_ms = sess.stage3b_vibrato_inversion(
            latency_ms,
            cc11_f,
            pb_offset,
            t_knots,
            U,
            best_sc,
            best_raw,
            best_st,
            vib_rounds=args.vib_rounds,
            vib_knot_ms=args.vib_knot_ms,
            attack_knot_ms=(args.attack_knot_ms if args.attack_knot_ms > 0 else None),
        )
        if vib_J is not None:
            last_J = vib_J
            last_bands = vib_bands
            last_knot_ms = vib_knot_ms
        stage_history.append({
            "stage": "stage3b_vibrato",
            "active_log_mel_db": round(best_sc["active_log_mel_db"], 4),
            "attack_60ms_db": round(best_sc["attack_60ms_db"], 4),
            "eMAE_db": round(best_sc["eMAE_db"], 3),
            "vib_3_9hz_pct": round(sess.vib_band_residual_pct(best_sc["N_mel"], best_sc["bands"]), 2),
            "crackle_count": int(best_sc["crackle_count"]),
            "renders": sess.total_renders,
        })

    # Stage 3b+: Wild Bet 3 — Fine 16 ms Vibrato Polish + Per-Note Dynamic Scale Polish
    if args.fine_vib_rounds > 0 and t_knots is not None and U is not None:
        cc11_f, t_knots, U, best_sc, best_raw, best_st, fv_J, fv_bands, fv_knot_ms, fv_imp = sess.stage3b_plus_fine_vibrato_polish(
            latency_ms,
            cc11_f,
            pb_offset,
            t_knots,
            U,
            best_sc,
            best_raw,
            best_st,
            last_J=last_J,
            last_bands=last_bands,
            fine_vib_rounds=args.fine_vib_rounds,
            fine_knot_ms=16.0,
            attack_knot_ms=(args.attack_knot_ms if args.attack_knot_ms > 0 else None),
        )
        if fv_J is not None:
            last_J = fv_J
            last_bands = fv_bands
            last_knot_ms = fv_knot_ms
        stage_history.append({
            "stage": "stage3b_plus_fine16",
            "improved": bool(fv_imp),
            "active_log_mel_db": round(best_sc["active_log_mel_db"], 4),
            "attack_60ms_db": round(best_sc["attack_60ms_db"], 4),
            "eMAE_db": round(best_sc["eMAE_db"], 3),
            "crackle_count": int(best_sc["crackle_count"]),
            "renders": sess.total_renders,
        })

    # Stage 3c: Wild Bet 2 (Moonshot 10 Full) — 2D TF Sinkhorn Attack-Ignition Polish
    note_onset_shifts_ms = None
    sinkhorn_div_final = None
    if not args.no_attack_opt:
        cc11_f, U, note_onset_shifts_ms, best_sc, best_raw, best_st, sinkhorn_div_final, atk_imp = sess.stage3c_sinkhorn_attack_polish(
            latency_ms,
            cc11_f,
            pb_offset,
            t_knots,
            U,
            best_sc,
            best_raw,
            best_st,
            last_J=last_J,
            last_bands=last_bands,
            last_knot_ms=last_knot_ms,
        )
        stage_history.append({
            "stage": "stage3c_sinkhorn_attack",
            "improved": bool(atk_imp),
            "active_log_mel_db": round(best_sc["active_log_mel_db"], 4),
            "attack_60ms_db": round(best_sc["attack_60ms_db"], 4),
            "sinkhorn_2d_div": round(float(sinkhorn_div_final), 5),
            "eMAE_db": round(best_sc["eMAE_db"], 3),
            "crackle_count": int(best_sc["crackle_count"]),
            "renders": sess.total_renders,
        })

    # Post-Stage-3 Damped CC11 Energy Re-Lock (ONLY accepts updates strictly improving active_log_mel_db!)
    if args.relock_rounds > 0 and t_knots is not None and U is not None:
        cc11_f, U, best_sc, best_raw, best_st = sess.cc11_energy_relock(
            latency_ms,
            cc11_f,
            pb_offset,
            best_sc,
            best_raw,
            best_st,
            t_knots=t_knots,
            U=U,
            relock_rounds=args.relock_rounds,
            tag="stage3 final_relock",
            last_J=last_J,
            last_bands=last_bands,
            last_knot_ms=last_knot_ms,
            note_onset_shifts_ms=note_onset_shifts_ms,
        )

    # Post-Stage-3 Strict Multi-Round Sub-Cent Pitch Polish (cancels embouchure/lip_tension pull, never regresses!)
    if args.pitch_rounds > 0:
        for p_it in range(3):
            pb_offset, best_sc, best_raw, best_st, p_med, p_gt50, _, p_imp = sess.pitch_polish_round(
                latency_ms,
                cc11_f,
                pb_offset,
                best_sc,
                best_raw,
                best_st,
                t_knots=t_knots,
                U=U,
                tag=f"stage3 pitch_polish {p_it+1}",
                strict=True,
                note_onset_shifts_ms=note_onset_shifts_ms,
            )
            if not p_imp or (p_med < 1.5 and p_gt50 < 0.3):
                break

    # Final lag lock if trajectory modulation shifted attack speak time beyond +-2 ms
    final_lag, _, _ = estimate_lag_ms(
        sess.real_norm, best_sc["pms_norm"], sess.M_real, sess.active_mask, best_sc["bands"], sess.fl
    )
    if abs(final_lag) > 2:
        cand_lat = float(np.clip(latency_ms + final_lag, 0.0, 90.0))
        r_l, s_l = sess.render_batch([{
            "latency_ms": cand_lat,
            "cc11_f": cc11_f,
            "pb_offset_semi": pb_offset,
            "t_knots": t_knots,
            "U": U,
            "note_onset_shifts_ms": note_onset_shifts_ms,
        }])[0]
        sc_l = sess.score_audio(r_l)
        if sc_l["valid"] and sc_l["crackle_count"] == 0:
            lag_l, _, _ = estimate_lag_ms(
                sess.real_norm, sc_l["pms_norm"], sess.M_real, sess.active_mask, sc_l["bands"], sess.fl
            )
            if abs(lag_l) < abs(final_lag) and sc_l["active_log_mel_db"] <= best_sc["active_log_mel_db"] + 0.005:
                latency_ms = cand_lat
                best_sc, best_raw, best_st = sc_l, r_l, s_l
                final_lag = lag_l
                if not args.quiet:
                    print(
                        f"  [stage3 lag_lock] lat={latency_ms:.1f}ms -> gLag={final_lag:+d}ms "
                        f"act_mel={best_sc['active_log_mel_db']:.3f}dB"
                    )

    # Final pitch + spectral metrics
    final_f0_med, final_gt50, final_bias_c, _ = sess.pitch_metrics(best_sc["pms_norm"])
    stage_history.append({
        "stage": "stage3_traj_final",
        "active_log_mel_db": round(best_sc["active_log_mel_db"], 4),
        "attack_60ms_db": round(best_sc["attack_60ms_db"], 4),
        "eMAE_db": round(best_sc["eMAE_db"], 3),
        "global_lag_ms": int(final_lag),
        "f0_med_cents": round(final_f0_med, 2),
        "pitch_gt50c_pct": round(final_gt50, 2),
        "pms_drop_pct": round(best_sc["pms_drop_pct"], 2),
        "crackle_count": int(best_sc["crackle_count"]),
        "max_d2": round(best_sc["max_d2"], 5),
        "renders": sess.total_renders,
    })

    # Stage 4: Save 02_pms_duplicate.wav, performance.events, and controls_used.json
    os.makedirs(args.out_dir, exist_ok=True)
    pms_out = os.path.join(args.out_dir, "02_pms_duplicate.wav")
    events_out = os.path.join(args.out_dir, "performance.events")
    controls_out = os.path.join(args.out_dir, "controls_used.json")

    script_saved, final_stats = sess.build_script(
        pms_out,
        latency_ms,
        cc11_f,
        pb_offset_semi=pb_offset,
        t_knots=t_knots,
        U=U,
        note_onset_shifts_ms=note_onset_shifts_ms,
    )
    with open(events_out, "w", encoding="utf-8") as f:
        f.write(script_saved)

    # Write exact reference-loudness-matched 16-bit PCM WAV (matching raw ref_wav active RMS dBFS)
    # while keeping all internal metric computation on -18 dBFS loudness-normalized signals.
    pms_norm = best_sc["pms_norm"]
    ref_raw_rms_dbfs = D.rms_db(sess.real_slice)
    ref_raw_active_rms_dbfs = D.active_rms_db(sess.real_slice, sess.active_mask)
    pms_norm_active_rms_dbfs = D.active_rms_db(pms_norm, sess.active_mask)
    export_gain = 10.0 ** ((ref_raw_active_rms_dbfs - pms_norm_active_rms_dbfs) / 20.0)
    pms_export = pms_norm * export_gain
    peak_exp = float(np.max(np.abs(pms_export)))
    if peak_exp > 0.98:
        pms_export = pms_export * (0.98 / peak_exp)
    D.write_wav_pcm16(pms_out, pms_export)

    # Reload exact PCM16 WAV for bit-exact controls_used.json metrics (matching mel_autopsy.py)
    pms_disk_raw = D.load_wav_48k(pms_out)[: sess.real_len]
    export_rms_dbfs = D.rms_db(pms_disk_raw)
    export_active_rms_dbfs = D.active_rms_db(pms_disk_raw, sess.active_mask)
    pms_disk = D.normalize_rms(pms_disk_raw, sess.real_rms_final)
    disk_sc = sess.score_audio(pms_disk, fixed_gain=1.0)
    spec_rep = sess.full_spectral_report(pms_disk)
    disk_lag, _, _ = estimate_lag_ms(
        sess.real_norm, pms_disk, sess.M_real, sess.active_mask, disk_sc["bands"], sess.fl
    )
    disk_f0_med, disk_gt50, disk_bias_c, _ = sess.pitch_metrics(pms_disk)
    disk_crackle, disk_max_d2 = crackle_metrics(pms_disk)
    disk_hnr = sess.hnr_scratch_metrics(pms_disk)
    disk_vib_pct = sess.vib_band_residual_pct(disk_sc["N_mel"], disk_sc["bands"])

    # Build traj_summary
    traj_summary = {
        "controls": list(sess.traj_ctrl_ids),
        "rounds": int(args.rounds),
        "vib_rounds": int(args.vib_rounds),
        "env_rounds": int(args.env_rounds),
        "pitch_rounds": int(args.pitch_rounds),
        "final_knot_count": int(len(t_knots)) if t_knots is not None else 0,
        "final_knot_ms": round(1000.0 * sess.dur_s / max(1, len(t_knots) - 1), 1) if t_knots is not None and len(t_knots) > 1 else 0.0,
        "traj_events": int(final_stats.get("traj_events", 0)),
        "per_control": {},
    }
    ctrl_by_id = {c["id"]: dict(c) for c in sess.controls}
    for k, v in sess.overrides.items():
        if k in ctrl_by_id:
            ctrl_by_id[k]["value"] = round(float(v), 4)
    if U is not None and len(U) > 0:
        for ci, cid in enumerate(sess.traj_ctrl_ids):
            col = U[:, ci]
            mean_v = float(np.mean(col))
            traj_summary["per_control"][cid] = {
                "min": round(float(np.min(col)), 4),
                "mean": round(mean_v, 4),
                "max": round(float(np.max(col)), 4),
                "std": round(float(np.std(col)), 4),
            }
            if cid in ctrl_by_id:
                ctrl_by_id[cid]["value"] = round(mean_v, 4)
    control_details = [ctrl_by_id[c["id"]] for c in sess.controls]

    elapsed_s = time.time() - t_start
    payload = {
        "instrument_id": instrument_id,
        "family": sess.family,
        "midi_range": [sess.midi_lo, sess.midi_hi],
        "real_wav": sess.real_wav,
        "ref_wav": sess.real_wav,
        "start_s": start_s,
        "dur_s": round(sess.dur_s, 4),
        "latency_ms": round(latency_ms, 2),
        "lead_in_s": round(float(final_stats.get("lead_in_s", 0.0)), 6),
        "target_rms_dbfs": D.TARGET_RMS_DBFS,
        "real_rms_dbfs": round(sess.real_rms_final, 3),
        "pms_rms_dbfs": round(D.rms_db(pms_disk), 3),
        "ref_raw_rms_dbfs": round(ref_raw_rms_dbfs, 3),
        "ref_raw_active_rms_dbfs": round(ref_raw_active_rms_dbfs, 3),
        "export_rms_dbfs": round(export_rms_dbfs, 3),
        "export_active_rms_dbfs": round(export_active_rms_dbfs, 3),
        "loss_weights": {
            "log_mel_db": PF.W_MEL,
            "resonator_l1_db": PF.W_RESONATOR,
            "attack_60ms_db": PF.W_ATTACK,
        },
        "composite_loss_db": spec_rep["composite_loss_db"],
        "log_mel_db": spec_rep["log_mel_db"],
        "active_log_mel_db": spec_rep["active_log_mel_db"],
        "active_frame_ratio": round(float(np.mean(sess.active_mask)), 4),
        "resonator_l1_db": spec_rep["resonator_l1_db"],
        "attack_60ms_db": spec_rep["attack_60ms_db"],
        "eMAE_db": round(disk_sc["eMAE_db"], 3),
        "global_lag_ms": int(disk_lag),
        "pitch_med_cents": round(disk_f0_med, 2),
        "pitch_gt50c_pct": round(disk_gt50, 2),
        "pitch_bias_cents": round(disk_bias_c, 2),
        "pms_drop_pct": round(disk_sc["pms_drop_pct"], 2),
        "crackle_d2_gt_025": int(disk_crackle),
        "max_d2": round(disk_max_d2, 5),
        "hnr_mean_db": round(disk_hnr["mean_hnr_db"], 2),
        "hnr_real_mean_db": round(sess.real_hnr["mean_hnr_db"], 2),
        "scratch_frames": int(disk_hnr["scratch_count"]),
        "real_scratch_frames": int(sess.real_hnr["scratch_count"]),
        "vib_3_9hz_pct": round(disk_vib_pct, 2),
        "dynamic_controls": True,
        "dyn_depth": 1.0,
        "stats": final_stats,
        "tracking": {
            "gate_db": sess.perf["gate_db"],
            "floor_db": sess.perf["floor_db"],
            "peak_rms_db": sess.perf["peak_rms_db"],
        },
        "overrides": sess.overrides,
        "controls": {c["id"]: c["value"] for c in control_details},
        "control_details": control_details,
        "traj_summary": traj_summary,
        "virtuoso": {
            "renders": sess.total_renders,
            "batches": sess.total_batches,
            "elapsed_s": round(elapsed_s, 2),
            "stage_history": stage_history,
        },
        "outputs": {
            "real_cc0": None,
            "pms_duplicate": os.path.abspath(pms_out),
            "ab_back_to_back": None,
            "performance_events": os.path.abspath(events_out),
        },
    }
    with open(controls_out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")

    print(
        f"[VIRTUOSO {instrument_id}] active_log_mel_db={spec_rep['active_log_mel_db']:.3f} dB "
        f"(base0={base_sc['active_log_mel_db']:.3f}) | resL1={spec_rep['resonator_l1_db']:.3f} dB | "
        f"atk60={spec_rep['attack_60ms_db']:.3f} dB | vib3-9Hz={disk_vib_pct:.1f}% | "
        f"gLag={disk_lag:+d}ms (lat={latency_ms:.1f}ms) | eMAE={disk_sc['eMAE_db']:.2f}dB | "
        f"f0Med={disk_f0_med:.1f}c >50c={disk_gt50:.1f}% | HNR={disk_hnr['mean_hnr_db']:.1f}dB scr={disk_hnr['scratch_count']} | "
        f"d2>0.25={disk_crackle} (max={disk_max_d2:.4f}) | renders={sess.total_renders} in {elapsed_s:.1f}s -> {args.out_dir}"
    )
    return payload


def main():
    p = argparse.ArgumentParser(
        description="Moonshot 2: Closed-Loop Inverse-Rendering Virtuoso for PMS instruments."
    )
    p.add_argument("--ref", default=None, help="Path to real reference solo WAV (or inferred from --controls-json)")
    p.add_argument("--instrument", default=None, help="PMS instrument id (or inferred from --controls-json)")
    p.add_argument("--out-dir", required=True, help="Output directory for 02_pms_duplicate.wav & controls_used.json")
    p.add_argument("--controls-json", default=None, help="Optional starting controls_used.json (loads overrides/start/dur)")
    p.add_argument("--start", type=float, default=None, help="Start time in seconds")
    p.add_argument("--dur", type=float, default=None, help="Duration in seconds")
    p.add_argument("--rounds", type=int, default=4, help="Stage 3 multi-control trajectory optimization rounds (default: 4)")
    p.add_argument("--vib-rounds", type=int, default=2, help="Stage 3b fine 24 ms vibrato-band trajectory rounds (default: 2, 0=off)")
    p.add_argument("--vib-knot-ms", type=float, default=24.0, help="Stage 3b fine vibrato-band sustain knot spacing in ms (default: 24)")
    p.add_argument("--fine-vib-rounds", type=int, default=1, help="Stage 3b+ fine 16 ms vibrato & per-note dynamic scale polish rounds (default: 1, 0=off)")
    p.add_argument("--no-attack-opt", action="store_true", help="Disable Stage 3c 2D TF Sinkhorn attack-ignition optimization")
    p.add_argument("--no-regime-weights", action="store_true", help="Disable DeFormer Integration 2 sparse-regime frame weighting in Stage 3")
    p.add_argument("--pms-bin", default=None, help="Explicit path to pms_bench binary (overrides target/release/pms_bench)")
    p.add_argument("--env-rounds", type=int, default=6, help="Stage 2 closed-loop CC11 envelope rounds (default: 6)")
    p.add_argument("--relock-rounds", type=int, default=3, help="Post-Stage-3 damped CC11 energy re-lock rounds (default: 3, 0=off)")
    p.add_argument("--pitch-rounds", type=int, default=2, help="Stage 1 closed-loop pitch feedback rounds (default: 2)")
    p.add_argument("--knot-ms", type=float, default=60.0, help="Base sustain trajectory knot spacing in ms (default: 60)")
    p.add_argument("--attack-knot-ms", type=float, default=12.0, help="Moonshot 10 attack-window knot spacing in ms (default: 12, 0=uniform)")
    p.add_argument("--no-warmstart", action="store_true", help="Disable Stage 0 fast static coarse warm-start")
    p.add_argument("--workers", type=int, default=int(os.environ.get("PMS_THREADS", "8")), help="Parallel pms_bench threads (default: 8)")
    p.add_argument("--latency-ms", type=float, default=None, help="Initial latency pre-compensation guess in ms")
    p.add_argument("--seed", type=int, default=RENDER_SEED, help=f"Render RNG seed (default: {RENDER_SEED})")
    p.add_argument("--set", dest="sets", nargs="+", action="extend", default=[], metavar="key=val", help="Static control overrides")
    p.add_argument("-q", "--quiet", action="store_true", help="Suppress per-round progress logs")
    args = p.parse_args()
    run_virtuoso(args)


if __name__ == "__main__":
    main()
