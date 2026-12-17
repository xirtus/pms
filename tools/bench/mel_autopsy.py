#!/usr/bin/env python3
"""Decompose active_log_mel_db across flagship PMS demos into exact mathematical bottlenecks.

Evaluates each demo in out/pms_demos/<demo>/ against its real CC0 reference WAV using the
exact bench.melgram (NM=48 mel bands, 35-16000 Hz, 2048-sample Hann, 10 ms hop) and
phys_fit.py active_log_mel_db definition, then decomposes the error into:
  1. Baseline active_log_mel_db (verified against controls_used.json / phys_fit.py)
  2. Component 1 - Time-Alignment / Lag Bottleneck (global [-40..+40 ms] & local +-20 ms)
  3. Component 2 - Frame Loudness / Envelope Bottleneck (per-10ms total mel energy match)
  4. Component 3 - Harmonic-Band vs. Inter-Harmonic / Sub-f0 Valley Bottleneck
  5. Component 4 - Static Spectral Tilt / EQ Bias vs. Time-Varying Timbre Bottleneck
  6. Component 5 - Attack (0-60 ms) vs. Sustain vs. Release/Gap Regime Share
  7. Component 7 - Oracle Floor Check (Frame Loudness + Static EQ removed, plus +Lag / split)

Usage:
  uv run --with numpy python3 tools/bench/mel_autopsy.py [demo_name ...] [--json OUT.json] [-v]
"""
import argparse
import json
import os
import sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B
import duplicate_cc0_solo as D
import phys_fit as PF

FS = B.FS  # 48000
NM = B.NM  # 48 mel bands in bench.py

FLAGSHIP_DEMOS = (
    "trumpet_iowa_a4",
    "trumpet_jazz",
    "trumpet_taps",
    "tenor_sax_jazz",
    "alto_sax_iowa_a4",
    "violin_bach",
)


def mel_scale(hz):
    return 2595.0 * np.log10(1.0 + np.asarray(hz, dtype=np.float64) / 700.0)


def inv_mel_scale(m):
    return 700.0 * (10.0 ** (np.asarray(m, dtype=np.float64) / 2595.0) - 1.0)


_MEL_EDGES = np.linspace(mel_scale(35.0), mel_scale(16000.0), NM + 2)
MEL_CENTERS = _MEL_EDGES[1:-1]
MEL_STEP = float(_MEL_EDGES[1] - _MEL_EDGES[0])
MEL_HZ_CENTERS = inv_mel_scale(MEL_CENTERS)


def melgram_hop(audio, hop=480):
    """Exact bench.melgram generalized to arbitrary hop in samples (hop=480 == bench.melgram)."""
    if audio.ndim == 2:
        m0 = melgram_hop(audio[:, 0], hop=hop)
        m1 = melgram_hop(audio[:, 1], hop=hop)
        return B.db(0.5 * (10.0 ** (m0 / 10.0) + 10.0 ** (m1 / 10.0)))
    n = max(0, (len(audio) - 2048) // hop + 1)
    if n == 0:
        return np.zeros((0, NM), dtype=np.float64)
    idx = np.arange(2048)[None] + hop * np.arange(n)[:, None]
    spec = np.abs(np.fft.rfft(audio[idx] * B.HANN, axis=1)) ** 2
    return B.db(spec @ B.MEL.T / (2048 * 2048 / 16))


def shift_audio_samples(audio, shift_samples):
    """Shift candidate audio by shift_samples.

    Convention matches bench.py:
      shift_samples > 0: candidate arrived late, advance it (out[i] = audio[i + s]).
      shift_samples < 0: candidate arrived early, delay it (pad zeros on left).
    """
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


def optimal_preclamp_band_eq(M_act_b, N_act_b, fl):
    """Find scalar gain shift g_b minimizing mean(|max(M_act_b, fl) - max(N_act_b - g_b, fl)|)."""
    # Candidate shifts: mean/median differences plus grid around them (exact piecewise-linear L1)
    m_cl = np.maximum(M_act_b, fl)
    n_cl = np.maximum(N_act_b, fl)
    # Only frames where either M or N is above floor carry slope
    diffs_unclamped = N_act_b - M_act_b
    valid = (M_act_b > fl) | (N_act_b > fl)
    if not np.any(valid):
        return 0.0
    cands = [0.0, float(np.mean(n_cl - m_cl)), float(np.median(n_cl - m_cl))]
    cands.append(float(np.median(diffs_unclamped[valid])))
    # Exact L1 breakpoints are at N_act_b - M_act_b (when M_act_b > fl) and N_act_b - fl
    q_pts = np.percentile(diffs_unclamped[valid], np.linspace(5, 95, 19))
    cands.extend(q_pts.tolist())
    best_g = 0.0
    best_err = float(np.mean(np.abs(m_cl - n_cl)))
    for g in cands:
        err = float(np.mean(np.abs(m_cl - np.maximum(N_act_b - g, fl))))
        if err < best_err:
            best_err = err
            best_g = float(g)
    # Local 0.1 dB refinement around best_g
    fine = np.linspace(best_g - 2.0, best_g + 2.0, 41)
    errs = np.mean(np.abs(m_cl[:, None] - np.maximum(N_act_b[:, None] - fine[None, :], fl)), axis=0)
    idx = int(np.argmin(errs))
    if float(errs[idx]) < best_err:
        best_g = float(fine[idx])
    return best_g


def analyze_demo(demo_dir):
    meta_path = os.path.join(demo_dir, "controls_used.json")
    if not os.path.isfile(meta_path):
        raise FileNotFoundError(f"Missing controls_used.json in {demo_dir}")
    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)

    name = os.path.basename(os.path.normpath(demo_dir))
    real_wav = meta["real_wav"]
    pms_wav = os.path.join(demo_dir, "02_pms_duplicate.wav")
    if not os.path.isfile(pms_wav):
        pms_wav = meta["outputs"]["pms_duplicate"]
    start_s = float(meta.get("start_s", 0.0))
    dur_s = float(meta["dur_s"])
    midi_lo, midi_hi = int(meta["midi_range"][0]), int(meta["midi_range"][1])

    # 1. Load, slice, and RMS-normalize identically to phys_fit.py
    full_audio = D.load_wav_48k(real_wav)
    i0 = max(0, int(round(start_s * FS)))
    i1 = min(len(full_audio), int(round((start_s + dur_s) * FS)))
    real_slice = full_audio[i0:i1]
    real_norm = D.normalize_rms(real_slice, D.TARGET_RMS_DBFS)
    real_rms_final = D.rms_db(real_norm)

    pms_raw = D.load_wav_48k(pms_wav)
    if len(pms_raw) < len(real_norm):
        pms_raw = np.pad(pms_raw, ((0, len(real_norm) - len(pms_raw)), (0, 0)))
    else:
        pms_raw = pms_raw[: len(real_norm)]
    pms_norm = D.normalize_rms(pms_raw, real_rms_final)

    # Exact melgrams and active mask
    M = B.melgram(real_norm)
    N = B.melgram(pms_norm)
    active_mask = D.active_mel_frame_mask(real_norm, threshold_db=-40.0)
    n = min(len(M), len(N), len(active_mask))
    M = M[:n]
    N = N[:n]
    active_mask = np.asarray(active_mask[:n], dtype=bool)
    active_idx = np.flatnonzero(active_mask)

    M_act = M[active_mask]
    N_act = N[active_mask]
    pk = float(M_act.max())
    fl = pk - 65.0
    bands = np.maximum(M_act, N_act).max(axis=0) > fl + 6.0
    band_indices = np.flatnonzero(bands)
    n_act_frames = len(M_act)
    n_act_bands = int(np.sum(bands))

    M_c = np.maximum(M_act, fl)[:, bands]
    N_c = np.maximum(N_act, fl)[:, bands]
    E_signed = N_c - M_c
    E_abs = np.abs(E_signed)
    baseline_db = float(E_abs.mean())
    stored_active_db = float(meta.get("active_log_mel_db", float("nan")))

    # =========================================================================
    # Component 1: Time-Alignment / Lag Bottleneck
    # =========================================================================
    # 1a. Global optimal lag in [-40..+40 ms] (2 ms coarse -> 1 ms fine)
    def score_lag_ms(lag_ms):
        s = int(round(lag_ms * FS / 1000.0))
        N_sh = B.melgram(shift_audio_samples(pms_norm, s))[:n]
        N_sh_act = N_sh[active_mask]
        return float(np.abs(M_c - np.maximum(N_sh_act, fl)[:, bands]).mean()), N_sh

    best_lag_ms = 0
    best_lag_db = baseline_db
    for lag_ms in range(-40, 41, 2):
        sc, _ = score_lag_ms(lag_ms)
        if sc < best_lag_db:
            best_lag_db = sc
            best_lag_ms = lag_ms
    lo_ref = max(-40, best_lag_ms - 3)
    hi_ref = min(40, best_lag_ms + 3)
    for lag_ms in range(lo_ref, hi_ref + 1):
        sc, _ = score_lag_ms(lag_ms)
        if sc < best_lag_db:
            best_lag_db = sc
            best_lag_ms = lag_ms
    _, N_glag = score_lag_ms(best_lag_ms)
    N_glag_act = N_glag[active_mask]
    N_glag_c = np.maximum(N_glag_act, fl)[:, bands]

    # 1b. Per-frame local alignment +-20 ms (5 ms hop grid: offsets -20..+20 ms step 5 ms)
    N_5ms = melgram_hop(pms_norm, hop=240)
    n5 = len(N_5ms)
    offsets_5ms = np.arange(-4, 5)  # -20, -15, ..., +20 ms
    local_best_err = np.full(n_act_frames, np.inf, dtype=np.float64)
    local_best_off = np.zeros(n_act_frames, dtype=np.int64)
    local_best_N_act = np.empty_like(N_act)

    # Also track envelope-only local +-20 ms alignment (choosing lag by frame total energy only)
    E_real_tot = np.sum(10.0 ** (M_act[:, bands] / 10.0), axis=1)
    E_5ms_tot = np.sum(10.0 ** (N_5ms[:, bands] / 10.0), axis=1)
    env_loc_best_diff = np.full(n_act_frames, np.inf, dtype=np.float64)
    env_loc_best_N_act = np.empty_like(N_act)

    for off in offsets_5ms:
        cand_idx = np.clip(2 * active_idx + off, 0, n5 - 1)
        cand_N_act = N_5ms[cand_idx]
        cand_N_c = np.maximum(cand_N_act, fl)[:, bands]
        frame_err = np.mean(np.abs(cand_N_c - M_c), axis=1)
        better = frame_err < local_best_err
        local_best_err[better] = frame_err[better]
        local_best_off[better] = off
        local_best_N_act[better] = cand_N_act[better]

        cand_e_diff = np.abs(10.0 * np.log10(np.maximum(E_real_tot, 1e-12) / np.maximum(E_5ms_tot[cand_idx], 1e-12)))
        e_better = cand_e_diff < env_loc_best_diff
        env_loc_best_diff[e_better] = cand_e_diff[e_better]
        env_loc_best_N_act[e_better] = cand_N_act[e_better]

    local_20ms_db = float(np.mean(local_best_err))
    local_20ms_env_db = float(np.mean(np.abs(np.maximum(env_loc_best_N_act, fl)[:, bands] - M_c)))
    local_lag_ms_arr = local_best_off * 5.0

    # =========================================================================
    # Component 2: Frame Loudness / Envelope Bottleneck
    # =========================================================================
    E_pms_tot = np.sum(10.0 ** (N_act[:, bands] / 10.0), axis=1)
    g_energy_db = 10.0 * np.log10(np.maximum(E_real_tot, 1e-12) / np.maximum(E_pms_tot, 1e-12))
    N_env_act = N_act + g_energy_db[:, None]
    N_env_c = np.maximum(N_env_act, fl)[:, bands]
    env_norm_db = float(np.mean(np.abs(N_env_c - M_c)))

    # L1-optimal per-frame scalar offset (median dB offset per frame)
    g_med_db = np.median(M_c - N_c, axis=1)
    N_med_c = np.maximum(N_act + g_med_db[:, None], fl)[:, bands]
    env_l1_opt_db = float(np.mean(np.abs(N_med_c - M_c)))

    # =========================================================================
    # Component 3: Harmonic-Band vs. Inter-Harmonic / Sub-f0 Valley Bottleneck
    # =========================================================================
    perf = D.extract_performance(real_norm.mean(axis=1), midi_lo, midi_hi)
    n_perf = perf["n_frames"]
    voiced_perf = perf["voiced"]
    midi_f0_perf = perf["midi_f0"]

    # Cell classes: 0 = unvoiced active, 1 = harmonic, 2 = inter-harmonic valley, 3 = sub-f0 valley
    cell_class = np.zeros((n_act_frames, n_act_bands), dtype=np.int8)
    act_mel_centers = MEL_CENTERS[bands]
    act_hz_centers = MEL_HZ_CENTERS[bands]

    for t, f in enumerate(active_idx):
        # bench.melgram frame f window [480*f, 480*f + 2048) is centered at (f + 2.133) * 10 ms
        k = min(n_perf - 1, int(f) + 2)
        if voiced_perf[k] and np.isfinite(midi_f0_perf[k]):
            f0 = D.midi_to_hz(float(midi_f0_perf[k]))
            if f0 >= 25.0:
                max_h = int(16500.0 / f0) + 1
                h_mels = mel_scale(np.arange(1, max_h + 1, dtype=np.float64) * f0)
                dist_bins = np.min(np.abs(act_mel_centers[:, None] - h_mels[None, :]), axis=1) / MEL_STEP
                sub_f0 = act_hz_centers < (0.85 * f0)
                harm = (~sub_f0) & (dist_bins <= 1.0)
                inter = (~sub_f0) & (~harm)
                cell_class[t, harm] = 1
                cell_class[t, inter] = 2
                cell_class[t, sub_f0] = 3

    total_cells = E_abs.size
    total_abs_sum = float(E_abs.sum())

    def bucket_stats(mask_2d, err_abs=E_abs, err_signed=E_signed):
        cnt = int(np.sum(mask_2d))
        if cnt == 0:
            return {
                "cell_pct": 0.0,
                "mean_db": 0.0,
                "signed_bias_db": 0.0,
                "share_pct": 0.0,
                "contrib_db": 0.0,
            }
        s_abs = float(err_abs[mask_2d].sum())
        return {
            "cell_pct": 100.0 * cnt / total_cells,
            "mean_db": s_abs / cnt,
            "signed_bias_db": float(err_signed[mask_2d].mean()),
            "share_pct": 100.0 * s_abs / max(total_abs_sum, 1e-12),
            "contrib_db": s_abs / total_cells,
        }

    m_harm = cell_class == 1
    m_inter = cell_class == 2
    m_subf0 = cell_class == 3
    m_valley = m_inter | m_subf0
    m_unvoiced = cell_class == 0

    hv_stats = {
        "harmonic": bucket_stats(m_harm),
        "valley_all": bucket_stats(m_valley),
        "valley_inter_harmonic": bucket_stats(m_inter),
        "valley_sub_f0": bucket_stats(m_subf0),
        "unvoiced": bucket_stats(m_unvoiced),
    }

    # =========================================================================
    # Component 4: Static Spectral Tilt / EQ Bias vs. Time-Varying Timbre
    # =========================================================================
    # Exact prompt formula: subtract time-averaged per-mel-band bias mean_t(PMS - Real)
    band_bias_mean = np.mean(N_c - M_c, axis=0)
    E_static_removed_clamped = (N_c - band_bias_mean[None, :]) - M_c
    static_eq_clamped_db = float(np.mean(np.abs(E_static_removed_clamped)))

    # Also compute true pre-clamp linear static EQ (physical resonator transfer function)
    eq_preclamp = np.array(
        [optimal_preclamp_band_eq(M_act[:, b], N_act[:, b], fl) for b in band_indices],
        dtype=np.float64,
    )
    N_preclamp_eq_c = np.maximum(N_act[:, bands] - eq_preclamp[None, :], fl)
    static_eq_preclamp_db = float(np.mean(np.abs(N_preclamp_eq_c - M_c)))

    # Identify worst static-bias frequency bands (top 5 by |band_bias_mean|)
    worst_idx = np.argsort(np.abs(band_bias_mean))[::-1][:5]
    worst_bands = [
        {
            "band": int(band_indices[j]),
            "hz": round(float(act_hz_centers[j]), 1),
            "bias_db": round(float(band_bias_mean[j]), 2),
            "l1_db": round(float(np.mean(E_abs[:, j])), 2),
        }
        for j in worst_idx
    ]

    # =========================================================================
    # Component 5: Attack (0-60 ms) vs. Sustain vs. Release/Gap
    # =========================================================================
    attack_set = set(PF.build_attack_frame_indices(perf, n).tolist())
    in_note = np.zeros(n, dtype=bool)
    for note in perf["notes"]:
        lo = max(0, int(note["start_f"]) - 2)
        hi = min(n, int(note["end_f"]) - 2)
        in_note[lo:hi] = True

    reg_attack = np.array([int(f) in attack_set for f in active_idx], dtype=bool)
    reg_sustain = (~reg_attack) & in_note[active_idx]
    reg_release = (~reg_attack) & (~reg_sustain)

    def regime_stats(mask_1d):
        cnt = int(np.sum(mask_1d))
        if cnt == 0:
            return {"frames": 0, "frame_pct": 0.0, "mean_db": 0.0, "share_pct": 0.0, "contrib_db": 0.0}
        s_abs = float(E_abs[mask_1d].sum())
        return {
            "frames": cnt,
            "frame_pct": 100.0 * cnt / n_act_frames,
            "mean_db": s_abs / (cnt * n_act_bands),
            "share_pct": 100.0 * s_abs / max(total_abs_sum, 1e-12),
            "contrib_db": s_abs / total_cells,
        }

    regime = {
        "attack_60ms": regime_stats(reg_attack),
        "sustain": regime_stats(reg_sustain),
        "release_gap": regime_stats(reg_release),
    }

    # =========================================================================
    # Component 7: Oracle Floor Check (Frame Loudness + Static EQ removed)
    # =========================================================================
    # 7a. Frame loudness (total mel energy) + clamped static per-band bias removed
    bias_after_env = np.mean(N_env_c - M_c, axis=0)
    E_oracle_signed = (N_env_c - bias_after_env[None, :]) - M_c
    E_oracle_abs = np.abs(E_oracle_signed)
    oracle_env_eq_db = float(np.mean(E_oracle_abs))

    # 7b. True pre-clamp linear static EQ after frame loudness normalization
    eq_after_env_pre = np.array(
        [optimal_preclamp_band_eq(M_act[:, b], N_env_act[:, b], fl) for b in band_indices],
        dtype=np.float64,
    )
    N_env_pre_eq_c = np.maximum(N_env_act[:, bands] - eq_after_env_pre[None, :], fl)
    oracle_env_pre_eq_db = float(np.mean(np.abs(N_env_pre_eq_c - M_c)))

    # 7c. Global lag + Frame loudness + Static EQ
    E_glag_tot = np.sum(10.0 ** (N_glag_act[:, bands] / 10.0), axis=1)
    g_glag = 10.0 * np.log10(np.maximum(E_real_tot, 1e-12) / np.maximum(E_glag_tot, 1e-12))
    N_glag_env_c = np.maximum(N_glag_act + g_glag[:, None], fl)[:, bands]
    bias_glag_env = np.mean(N_glag_env_c - M_c, axis=0)
    oracle_glag_env_eq_db = float(np.mean(np.abs((N_glag_env_c - bias_glag_env[None, :]) - M_c)))

    # 7d. Local +-20ms + Frame loudness + Static EQ
    E_loc_tot = np.sum(10.0 ** (local_best_N_act[:, bands] / 10.0), axis=1)
    g_loc = 10.0 * np.log10(np.maximum(E_real_tot, 1e-12) / np.maximum(E_loc_tot, 1e-12))
    N_loc_env_c = np.maximum(local_best_N_act + g_loc[:, None], fl)[:, bands]
    bias_loc_env = np.mean(N_loc_env_c - M_c, axis=0)
    oracle_loc_env_eq_db = float(np.mean(np.abs((N_loc_env_c - bias_loc_env[None, :]) - M_c)))

    # 7e. Decompose the Oracle (Env + Static EQ) floor by Harmonic vs Valley vs Sustain-Harmonic!
    oracle_harm_db = float(E_oracle_abs[m_harm].mean()) if np.any(m_harm) else 0.0
    oracle_valley_db = float(E_oracle_abs[m_valley].mean()) if np.any(m_valley) else 0.0
    m_sustain_harm = m_harm & reg_sustain[:, None]
    oracle_sustain_harm_db = float(E_oracle_abs[m_sustain_harm].mean()) if np.any(m_sustain_harm) else 0.0

    # Also check how much of oracle_env_eq_db is dynamic spectral tilt (1-DOF per frame)
    # vs higher-order timbre shape: fit a 2-param (offset + slope vs mel) per frame on E_oracle_signed
    x_mel = (act_mel_centers - act_mel_centers.mean()) / max(act_mel_centers.std(), 1e-6)
    slopes = (E_oracle_signed @ x_mel) / np.sum(x_mel * x_mel)
    E_after_dyn_tilt = E_oracle_signed - slopes[:, None] * x_mel[None, :]
    oracle_plus_dyn_tilt_db = float(np.mean(np.abs(E_after_dyn_tilt)))

    # 7f. L1-median frame gain + Static EQ (immune to sub-f0 rumble skewing total linear energy)
    bias_after_med = np.mean(N_med_c - M_c, axis=0)
    E_oracle_med = (N_med_c - bias_after_med[None, :]) - M_c
    oracle_l1env_eq_db = float(np.mean(np.abs(E_oracle_med)))

    # 7g. Pitch-tracking fidelity, PMS dropout on active frames, & per-pitch EQ floor
    perf_pms = D.extract_performance(pms_norm.mean(axis=1), midi_lo, midi_hi)
    k_idx = np.minimum(n_perf - 1, active_idx + 2)
    k_idx_p = np.minimum(perf_pms["n_frames"] - 1, active_idx + 2)
    vr = voiced_perf[k_idx]
    vp = perf_pms["voiced"][k_idx_p]
    mr = midi_f0_perf[k_idx]
    mp = perf_pms["midi_f0"][k_idx_p]
    both_v = vr & vp & np.isfinite(mr) & np.isfinite(mp)
    if np.any(both_v):
        dpitch_c = np.abs(mp[both_v] - mr[both_v]) * 100.0
        pitch_med_cents = float(np.median(dpitch_c))
        pitch_gt50c_pct = float(100.0 * np.mean(dpitch_c > 50.0))
    else:
        pitch_med_cents = 0.0
        pitch_gt50c_pct = 0.0
    pms_drop_pct = float(100.0 * np.mean(N_act.max(axis=1) < (pk - 45.0)))

    # Per-quantized-pitch static EQ residual (isolates pitch-dependent harmonic/resonator mismatch)
    per_pitch_chunks = []
    if np.any(both_v):
        for mq in np.unique(np.round(mr[both_v])):
            sel = both_v & (np.round(mr) == mq)
            if int(np.sum(sel)) >= 3:
                sub = N_med_c[sel] - M_c[sel]
                sub = sub - np.mean(sub, axis=0, keepdims=True)
                per_pitch_chunks.append(np.abs(sub))
    oracle_per_pitch_eq_db = (
        float(np.mean(np.concatenate(per_pitch_chunks, axis=0))) if per_pitch_chunks else oracle_l1env_eq_db
    )

    # Temporal modulation frequency decomposition of oracle residual (using L1-env+EQ residual)
    T_act = len(E_oracle_med)
    freqs_t = np.fft.rfftfreq(T_act, 0.01)  # 100 Hz mel frame rate
    Ef = np.fft.rfft(E_oracle_med, axis=0)
    tot_var = float(np.mean(E_oracle_med * E_oracle_med)) + 1e-12

    def temporal_var_pct(lo_hz, hi_hz):
        bm = (freqs_t >= lo_hz) & (freqs_t < hi_hz)
        if not np.any(bm):
            return 0.0
        X = np.zeros_like(Ef)
        X[bm] = Ef[bm]
        x = np.fft.irfft(X, n=T_act, axis=0)
        return float(100.0 * np.mean(x * x) / tot_var)

    mod_slow_pct = temporal_var_pct(0.0, 3.0)
    mod_vib_pct = temporal_var_pct(3.0, 9.0)
    mod_fast_pct = temporal_var_pct(9.0, 50.1)

    return {
        "demo": name,
        "instrument_id": meta["instrument_id"],
        "family": meta.get("family", ""),
        "dur_s": dur_s,
        "notes": len(perf["notes"]),
        "n_frames": n,
        "n_active_frames": n_act_frames,
        "active_frame_ratio": n_act_frames / max(n, 1),
        "n_mel_bands": NM,
        "n_active_bands": n_act_bands,
        "baseline_db": baseline_db,
        "stored_active_log_mel_db": stored_active_db,
        "comp1_lag": {
            "global_lag_ms": best_lag_ms,
            "global_lag_db": best_lag_db,
            "global_saved_db": baseline_db - best_lag_db,
            "local_20ms_db": local_20ms_db,
            "local_20ms_saved_db": baseline_db - local_20ms_db,
            "local_20ms_env_only_db": local_20ms_env_db,
            "local_20ms_env_only_saved_db": baseline_db - local_20ms_env_db,
            "local_lag_mean_ms": float(np.mean(local_lag_ms_arr)),
            "local_lag_std_ms": float(np.std(local_lag_ms_arr)),
        },
        "comp2_env": {
            "env_norm_db": env_norm_db,
            "env_saved_db": baseline_db - env_norm_db,
            "env_l1_opt_db": env_l1_opt_db,
            "env_l1_saved_db": baseline_db - env_l1_opt_db,
            "frame_energy_mae_db": float(np.mean(np.abs(g_energy_db))),
            "frame_energy_p90_db": float(np.percentile(np.abs(g_energy_db), 90)),
            "frame_energy_bias_db": float(np.mean(g_energy_db)),
        },
        "comp3_harm_valley": hv_stats,
        "comp4_static_eq": {
            "static_eq_clamped_db": static_eq_clamped_db,
            "static_bias_saved_db": baseline_db - static_eq_clamped_db,
            "static_eq_preclamp_db": static_eq_preclamp_db,
            "static_preclamp_saved_db": baseline_db - static_eq_preclamp_db,
            "mean_abs_band_bias_db": float(np.mean(np.abs(band_bias_mean))),
            "max_abs_band_bias_db": float(np.max(np.abs(band_bias_mean))),
            "worst_bands": worst_bands,
        },
        "comp5_regimes": regime,
        "comp7_oracle": {
            "oracle_env_eq_db": oracle_env_eq_db,
            "oracle_saved_db": baseline_db - oracle_env_eq_db,
            "oracle_env_pre_eq_db": oracle_env_pre_eq_db,
            "oracle_l1env_eq_db": oracle_l1env_eq_db,
            "oracle_per_pitch_eq_db": oracle_per_pitch_eq_db,
            "oracle_glag_env_eq_db": oracle_glag_env_eq_db,
            "oracle_loc_env_eq_db": oracle_loc_env_eq_db,
            "oracle_harm_db": oracle_harm_db,
            "oracle_valley_db": oracle_valley_db,
            "oracle_sustain_harm_db": oracle_sustain_harm_db,
            "oracle_plus_dyn_tilt_db": oracle_plus_dyn_tilt_db,
            "pitch_med_cents": pitch_med_cents,
            "pitch_gt50c_pct": pitch_gt50c_pct,
            "pms_drop_pct": pms_drop_pct,
            "mod_slow_0_3hz_pct": mod_slow_pct,
            "mod_vib_3_9hz_pct": mod_vib_pct,
            "mod_fast_9_50hz_pct": mod_fast_pct,
        },
    }


def print_report(results, verbose=False):
    print("=" * 116)
    print(f"PMS ACTIVE LOG-MEL AUTOPSY  (bench.melgram: NM={NM} mel bands, 35-16000 Hz, 2048 Hann, 10 ms hop, floor=peak-65 dB)")
    print("=" * 116)

    # Table 1: Baseline + Single-Factor Ablations + Oracle Floor
    print("\n[1] BASELINE, SINGLE-FACTOR BOTTLENECKS & ORACLE FLOOR (all values in dB; Delta = baseline - ablated)")
    hdr = (
        f"{'demo':18} {'base':>6} {'json':>6} | "
        f"{'gLag':>5} {'dLag':>6} {'dLoc20':>6} | "
        f"{'dEnv':>6} {'eMAE':>5} | "
        f"{'dStEQ':>6} {'dLinEQ':>6} | "
        f"{'ORCL':>6} {'+gLag':>6} {'+Loc':>6}"
    )
    print(hdr)
    print("-" * len(hdr))
    for r in results:
        c1, c2, c4, c7 = r["comp1_lag"], r["comp2_env"], r["comp4_static_eq"], r["comp7_oracle"]
        print(
            f"{r['demo']:18} {r['baseline_db']:6.3f} {r['stored_active_log_mel_db']:6.3f} | "
            f"{c1['global_lag_ms']:+4d}ms {c1['global_saved_db']:+6.2f} {c1['local_20ms_saved_db']:+6.2f} | "
            f"{c2['env_saved_db']:+6.2f} {c2['frame_energy_mae_db']:5.2f} | "
            f"{c4['static_bias_saved_db']:+6.2f} {c4['static_preclamp_saved_db']:+6.2f} | "
            f"{c7['oracle_env_eq_db']:6.3f} {c7['oracle_glag_env_eq_db']:6.3f} {c7['oracle_loc_env_eq_db']:6.3f}"
        )
    print("-" * len(hdr))
    avg = lambda fn: float(np.mean([fn(r) for r in results]))
    print(
        f"{'MEAN (6 demos)':18} {avg(lambda r: r['baseline_db']):6.3f} {avg(lambda r: r['stored_active_log_mel_db']):6.3f} | "
        f"{avg(lambda r: r['comp1_lag']['global_lag_ms']):+4.0f}ms {avg(lambda r: r['comp1_lag']['global_saved_db']):+6.2f} {avg(lambda r: r['comp1_lag']['local_20ms_saved_db']):+6.2f} | "
        f"{avg(lambda r: r['comp2_env']['env_saved_db']):+6.2f} {avg(lambda r: r['comp2_env']['frame_energy_mae_db']):5.2f} | "
        f"{avg(lambda r: r['comp4_static_eq']['static_bias_saved_db']):+6.2f} {avg(lambda r: r['comp4_static_eq']['static_preclamp_saved_db']):+6.2f} | "
        f"{avg(lambda r: r['comp7_oracle']['oracle_env_eq_db']):6.3f} {avg(lambda r: r['comp7_oracle']['oracle_glag_env_eq_db']):6.3f} {avg(lambda r: r['comp7_oracle']['oracle_loc_env_eq_db']):6.3f}"
    )
    print(
        "  Legend: base=active_log_mel_db, json=controls_used.json, gLag=opt global lag [-40..+40ms] (+ = PMS late),\n"
        "          dLag=dB saved by global lag, dLoc20=dB saved by local +-20ms (5ms grid), dEnv=dB saved by frame energy match,\n"
        "          eMAE=mean |10ms frame energy error|, dStEQ=dB saved by static per-band mean bias removal,\n"
        "          dLinEQ=dB saved by pre-clamp linear static EQ, ORCL=Env+StaticEQ floor, +gLag/+Loc=ORCL with lag alignment."
    )

    # Table 2: Harmonic-Band vs. Inter-Harmonic / Sub-f0 Valley Decomposition
    print("\n[2] COMPONENT 3 — HARMONIC BANDS vs. INTER-HARMONIC & SUB-f0 VALLEYS (exact partition of 100% of active_log_mel_db)")
    hdr2 = (
        f"{'demo':18} | "
        f"{'Harm dB':>7} {'(bias)':>7} {'Share':>6} {'Cell%':>5} | "
        f"{'Vall dB':>7} {'(bias)':>7} {'Share':>6} {'Cell%':>5} | "
        f"{'Inter%':>6} {'Subf0%':>6} {'Unv%':>5}"
    )
    print(hdr2)
    print("-" * len(hdr2))
    for r in results:
        hv = r["comp3_harm_valley"]
        h, v, vi, vs, u = (
            hv["harmonic"],
            hv["valley_all"],
            hv["valley_inter_harmonic"],
            hv["valley_sub_f0"],
            hv["unvoiced"],
        )
        print(
            f"{r['demo']:18} | "
            f"{h['mean_db']:7.2f} {h['signed_bias_db']:+7.2f} {h['share_pct']:5.1f}% {h['cell_pct']:4.1f}% | "
            f"{v['mean_db']:7.2f} {v['signed_bias_db']:+7.2f} {v['share_pct']:5.1f}% {v['cell_pct']:4.1f}% | "
            f"{vi['share_pct']:5.1f}% {vs['share_pct']:5.1f}% {u['share_pct']:4.1f}%"
        )
    print("-" * len(hdr2))
    print(
        f"{'MEAN (6 demos)':18} | "
        f"{avg(lambda r: r['comp3_harm_valley']['harmonic']['mean_db']):7.2f} "
        f"{avg(lambda r: r['comp3_harm_valley']['harmonic']['signed_bias_db']):+7.2f} "
        f"{avg(lambda r: r['comp3_harm_valley']['harmonic']['share_pct']):5.1f}% "
        f"{avg(lambda r: r['comp3_harm_valley']['harmonic']['cell_pct']):4.1f}% | "
        f"{avg(lambda r: r['comp3_harm_valley']['valley_all']['mean_db']):7.2f} "
        f"{avg(lambda r: r['comp3_harm_valley']['valley_all']['signed_bias_db']):+7.2f} "
        f"{avg(lambda r: r['comp3_harm_valley']['valley_all']['share_pct']):5.1f}% "
        f"{avg(lambda r: r['comp3_harm_valley']['valley_all']['cell_pct']):4.1f}% | "
        f"{avg(lambda r: r['comp3_harm_valley']['valley_inter_harmonic']['share_pct']):5.1f}% "
        f"{avg(lambda r: r['comp3_harm_valley']['valley_sub_f0']['share_pct']):5.1f}% "
        f"{avg(lambda r: r['comp3_harm_valley']['unvoiced']['share_pct']):4.1f}%"
    )
    print(
        "  Note: signed bias = mean(PMS - Real). Negative = PMS quieter than Real; Positive = PMS louder than Real.\n"
        "        Vall = Inter-Harmonic (>1 mel bin from all k*f0) + Sub-f0 (<0.85*f0). Share(Harm)+Share(Vall)+Share(Unv) = 100%."
    )

    # Table 3: Component 5 (Attack / Sustain / Release-Gap) + Component 7 Oracle Interior Breakdown
    print("\n[3] COMPONENT 5 (ATTACK / SUSTAIN / RELEASE-GAP) & COMPONENT 7 (ORACLE FLOOR INTERIOR)")
    hdr3 = (
        f"{'demo':18} {'notes':>5} | "
        f"{'Atk dB':>6} {'Shr%':>5} {'Frm%':>5} | "
        f"{'Sus dB':>6} {'Shr%':>5} {'Frm%':>5} | "
        f"{'Rel dB':>6} {'Shr%':>5} {'Frm%':>5} | "
        f"{'O_Hrm':>5} {'O_Val':>5} {'O_SHm':>5} {'O+Tlt':>5}"
    )
    print(hdr3)
    print("-" * len(hdr3))
    for r in results:
        rg = r["comp5_regimes"]
        a, s, rl = rg["attack_60ms"], rg["sustain"], rg["release_gap"]
        c7 = r["comp7_oracle"]
        print(
            f"{r['demo']:18} {r['notes']:5d} | "
            f"{a['mean_db']:6.2f} {a['share_pct']:4.1f}% {a['frame_pct']:4.1f}% | "
            f"{s['mean_db']:6.2f} {s['share_pct']:4.1f}% {s['frame_pct']:4.1f}% | "
            f"{rl['mean_db']:6.2f} {rl['share_pct']:4.1f}% {rl['frame_pct']:4.1f}% | "
            f"{c7['oracle_harm_db']:5.2f} {c7['oracle_valley_db']:5.2f} "
            f"{c7['oracle_sustain_harm_db']:5.2f} {c7['oracle_plus_dyn_tilt_db']:5.2f}"
        )
    print("-" * len(hdr3))
    print(
        f"{'MEAN (6 demos)':18} {avg(lambda r: r['notes']):5.1f} | "
        f"{avg(lambda r: r['comp5_regimes']['attack_60ms']['mean_db']):6.2f} "
        f"{avg(lambda r: r['comp5_regimes']['attack_60ms']['share_pct']):4.1f}% "
        f"{avg(lambda r: r['comp5_regimes']['attack_60ms']['frame_pct']):4.1f}% | "
        f"{avg(lambda r: r['comp5_regimes']['sustain']['mean_db']):6.2f} "
        f"{avg(lambda r: r['comp5_regimes']['sustain']['share_pct']):4.1f}% "
        f"{avg(lambda r: r['comp5_regimes']['sustain']['frame_pct']):4.1f}% | "
        f"{avg(lambda r: r['comp5_regimes']['release_gap']['mean_db']):6.2f} "
        f"{avg(lambda r: r['comp5_regimes']['release_gap']['share_pct']):4.1f}% "
        f"{avg(lambda r: r['comp5_regimes']['release_gap']['frame_pct']):4.1f}% | "
        f"{avg(lambda r: r['comp7_oracle']['oracle_harm_db']):5.2f} "
        f"{avg(lambda r: r['comp7_oracle']['oracle_valley_db']):5.2f} "
        f"{avg(lambda r: r['comp7_oracle']['oracle_sustain_harm_db']):5.2f} "
        f"{avg(lambda r: r['comp7_oracle']['oracle_plus_dyn_tilt_db']):5.2f}"
    )
    print(
        "  Legend: Atk=0-60ms after note-on, Sus=in-note sustain, Rel=release tail/inter-note gap (Share sums to 100%).\n"
        "          O_Hrm=Oracle(Env+EQ) on harmonic bands, O_Val=Oracle on valley bands, O_SHm=Oracle on sustain harmonics,\n"
        "          O+Tlt=Oracle after also removing 1-DOF per-frame linear spectral tilt."
    )

    # Extra diagnostic table: Detailed Valley sub-buckets & Envelope/EQ/Lag cross-check
    print("\n[4] DIAGNOSTIC DEEP-DIVE — VALLEY SUB-BUCKETS, ENV-ONLY LOCAL LAG, & WORST STATIC EQ BANDS")
    for r in results:
        hv = r["comp3_harm_valley"]
        c1, c2, c4, c7 = r["comp1_lag"], r["comp2_env"], r["comp4_static_eq"], r["comp7_oracle"]
        wb = ", ".join(f"{w['hz']:.0f}Hz({w['bias_db']:+.1f}dB)" for w in c4["worst_bands"][:4])
        print(
            f"  {r['demo']:18} | "
            f"SubF0={hv['valley_sub_f0']['mean_db']:5.2f}dB({hv['valley_sub_f0']['signed_bias_db']:+5.1f}, {hv['valley_sub_f0']['share_pct']:4.1f}%) "
            f"InterH={hv['valley_inter_harmonic']['mean_db']:5.2f}dB({hv['valley_inter_harmonic']['signed_bias_db']:+5.1f}, {hv['valley_inter_harmonic']['share_pct']:4.1f}%) | "
            f"EnvL1={c2['env_l1_opt_db']:.2f}dB | LocEnvLag={c1['local_20ms_env_only_saved_db']:+.2f}dB | "
            f"PreEQ_ORCL={c7['oracle_env_pre_eq_db']:.2f}dB"
        )
        print(f"    {'':18}   worst static bias bands: {wb}")

    # Table 5: What separates the Oracle Floor from <1.0 dB and 0.2 dB
    print("\n[5] ORACLE FLOOR ANATOMY — WHAT SEPARATES ORCL FROM < 1.0 dB (AND 0.2 dB)")
    hdr5 = (
        f"{'demo':18} | "
        f"{'O_EngEQ':>7} {'O_L1EQ':>6} {'O_Pitch':>7} | "
        f"{'f0Med':>5} {'>50c%':>5} {'Drop%':>5} | "
        f"{'0-3Hz':>5} {'3-9Hz':>5} {'>9Hz':>5}"
    )
    print(hdr5)
    print("-" * len(hdr5))
    for r in results:
        c7 = r["comp7_oracle"]
        print(
            f"{r['demo']:18} | "
            f"{c7['oracle_env_eq_db']:7.3f} {c7['oracle_l1env_eq_db']:6.3f} {c7['oracle_per_pitch_eq_db']:7.3f} | "
            f"{c7['pitch_med_cents']:4.1f}c {c7['pitch_gt50c_pct']:4.1f}% {c7['pms_drop_pct']:4.1f}% | "
            f"{c7['mod_slow_0_3hz_pct']:4.1f}% {c7['mod_vib_3_9hz_pct']:4.1f}% {c7['mod_fast_9_50hz_pct']:4.1f}%"
        )
    print("-" * len(hdr5))
    print(
        f"{'MEAN (6 demos)':18} | "
        f"{avg(lambda r: r['comp7_oracle']['oracle_env_eq_db']):7.3f} "
        f"{avg(lambda r: r['comp7_oracle']['oracle_l1env_eq_db']):6.3f} "
        f"{avg(lambda r: r['comp7_oracle']['oracle_per_pitch_eq_db']):7.3f} | "
        f"{avg(lambda r: r['comp7_oracle']['pitch_med_cents']):4.1f}c "
        f"{avg(lambda r: r['comp7_oracle']['pitch_gt50c_pct']):4.1f}% "
        f"{avg(lambda r: r['comp7_oracle']['pms_drop_pct']):4.1f}% | "
        f"{avg(lambda r: r['comp7_oracle']['mod_slow_0_3hz_pct']):4.1f}% "
        f"{avg(lambda r: r['comp7_oracle']['mod_vib_3_9hz_pct']):4.1f}% "
        f"{avg(lambda r: r['comp7_oracle']['mod_fast_9_50hz_pct']):4.1f}%"
    )
    print(
        "  Legend: O_EngEQ=Total-Energy Env+StaticEQ, O_L1EQ=Median-dB Env+StaticEQ (immune to sub-f0 rumble),\n"
        "          O_Pitch=Per-Quantized-Pitch EQ+L1Env (removes register/note-dependent spectral shape),\n"
        "          f0Med/>50c%=Real-vs-PMS YIN pitch error, Drop%=active Real frames where PMS < pk-45dB,\n"
        "          0-3Hz / 3-9Hz / >9Hz = temporal variance share of O_L1EQ residual (macro dyn / vibrato / fast noise)."
    )

    if verbose:
        print("\n[6] PER-DEMO WATERFALL SUMMARY")
        for r in results:
            c1, c2, c4, c7 = r["comp1_lag"], r["comp2_env"], r["comp4_static_eq"], r["comp7_oracle"]
            print(
                f"  {r['demo']}: base={r['baseline_db']:.3f} -> "
                f"global_lag({c1['global_lag_ms']:+d}ms)={c1['global_lag_db']:.3f} | "
                f"env_norm={c2['env_norm_db']:.3f} | "
                f"static_eq={c4['static_eq_clamped_db']:.3f} | "
                f"oracle(env+eq)={c7['oracle_env_eq_db']:.3f} | "
                f"oracle+glag={c7['oracle_glag_env_eq_db']:.3f} | "
                f"oracle+loc20={c7['oracle_loc_env_eq_db']:.3f}"
            )


def main():
    p = argparse.ArgumentParser(
        description="Decompose active_log_mel_db across flagship PMS demos into exact mathematical bottlenecks."
    )
    p.add_argument(
        "demos",
        nargs="*",
        help=f"Demo names or paths (default: all 6 flagship demos: {', '.join(FLAGSHIP_DEMOS)})",
    )
    p.add_argument(
        "--demos-dir",
        default=os.path.join(B.ROOT, "out", "pms_demos"),
        help="Directory containing flagship demo folders (default: out/pms_demos)",
    )
    p.add_argument("--json", dest="json_out", default=None, help="Optional JSON output path")
    p.add_argument("-v", "--verbose", action="store_true", help="Print per-demo waterfall lines")
    args = p.parse_args()

    targets = args.demos if args.demos else list(FLAGSHIP_DEMOS)
    demo_dirs = []
    for t in targets:
        if os.path.isdir(t):
            demo_dirs.append(t)
        else:
            cand = os.path.join(args.demos_dir, t)
            if not os.path.isdir(cand):
                sys.exit(f"Demo directory not found: {cand}")
            demo_dirs.append(cand)

    results = [analyze_demo(d) for d in demo_dirs]
    print_report(results, verbose=args.verbose)

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(results, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    main()
