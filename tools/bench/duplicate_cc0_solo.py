#!/usr/bin/env python3
"""Extract an exact monophonic performance from a real CC0 / Public Domain solo
WAV and render a direct PMS duplicate via target/release/pms_bench alongside an
RMS-matched A/B demo and controls_used.json.

Usage:
  duplicate_cc0_solo.py <instrument_id> <real_wav> --out-dir <DIR>
                        [--start SEC] [--dur SEC] [--set key=val ...]
                        [--fit-controls] [--no-ab]
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import wave
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

FS = B.FS  # 48000
BIN = os.path.join(os.environ.get("CARGO_TARGET_DIR", B.ROOT + "/target"), "release")
TARGET_RMS_DBFS = -18.0
SILENCE_FLOOR_DB = -48.0
HOP_SAMPLES = 480  # 10 ms at 48 kHz (YIN / Viterbi / note-event grid)
HOP_SEC = HOP_SAMPLES / FS
ENV_HOP_SAMPLES = 240  # 5 ms at 48 kHz (high-resolution CC11 envelope grid)
ENV_HOP_SEC = ENV_HOP_SAMPLES / FS
ENV_ATTACK_SEC = 0.002   # 2 ms fast attack
ENV_RELEASE_SEC = 0.018  # 18 ms smooth release
BEND_RANGE_SEMI = 2.0
MAX_BEND_SEMI = 1.85
PITCH_BEND_EMA_SEC = 0.015
PB_CMNDF_MAX = 0.28
PB_ATTACK_HOLD_SEC = 0.0
DYN_HOP_SAMPLES = 960    # 20 ms at 48 kHz (dynamic gesture modulation grid)
DYN_HOP_SEC = DYN_HOP_SAMPLES / FS
DYN_SMOOTH_SEC = 0.040   # 40 ms FWHM zero-phase Gaussian smoothing
DYN_SINGLE_NOTE_SMOOTH_SEC = 0.100  # 100 ms smoothing for single sustained notes
DYN_CHANGE_THRESH = 0.015
DYN_SINGLE_NOTE_CHANGE_THRESH = 0.030
BOW_CHANGE_DIP_DB = 3.5  # unsmoothed RMS dip around note boundary indicating bow change
BOW_CHANGE_GAP_SEC = 0.012  # 12 ms detached bow-change gap for strings
DEFAULT_DYN_DEPTH = 0.35
RENDER_SEED = 2026

# Smart per-instrument acoustic onset latency pre-compensation defaults (ms)
DEFAULT_LATENCY_MS = {
    "bb_trumpet": 24.0,
    "c_trumpet": 24.0,
    "piccolo_trumpet": 22.0,
    "cornet": 24.0,
    "flugelhorn": 26.0,
    "french_horn": 28.0,
    "trombone": 26.0,
    "bass_trombone": 28.0,
    "euphonium": 28.0,
    "tuba": 30.0,
    "tenor_sax": 22.0,
    "alto_sax": 32.0,
    "soprano_sax": 24.0,
    "baritone_sax": 30.0,
    "clarinet": 24.0,
    "oboe": 26.0,
    "bassoon": 28.0,
    "solo_violin": 36.0,
    "violin": 36.0,
    "viola": 36.0,
    "cello": 38.0,
    "double_bass": 40.0,
}
FAMILY_LATENCY_MS = {
    "brass": 24.0,
    "reeds": 26.0,
    "strings": 36.0,
    "flutes": 22.0,
}


def default_latency_ms(instrument_id, family=None):
    """Return smart per-instrument latency pre-compensation default in ms."""
    if instrument_id in DEFAULT_LATENCY_MS:
        return float(DEFAULT_LATENCY_MS[instrument_id])
    fam = (family or "").lower()
    return float(FAMILY_LATENCY_MS.get(fam, 24.0))


def trim_pms_audio(pms_raw, target_len, lead_in_s=0.0):
    """Trim exact lead-in sample offset and pad/slice to target_len stereo frames."""
    trim = max(0, int(round(float(lead_in_s) * FS)))
    if trim > 0:
        if trim < len(pms_raw):
            pms_raw = pms_raw[trim:]
        else:
            pms_raw = np.zeros((0, pms_raw.shape[1]), dtype=np.float64)
    if len(pms_raw) < target_len:
        pms_raw = np.pad(pms_raw, ((0, target_len - len(pms_raw)), (0, 0)))
    else:
        pms_raw = pms_raw[:target_len]
    return pms_raw

TONE_FIT_CONTROLS = (
    "brightness",
    "brassiness",
    "reed_stiffness",
    "reed_strength",
    "bow_position",
    "subtone",
    "lip_tension",
    "breath_noise",
    "bow_noise",
    "fullness",
    "embouchure",
    "bow_pressure",
    "formant",
    "formant_shift",
    "jet_angle",
)
SPACE_FIT_CONTROLS = (
    "room",
    "angle",
    "mic_angle",
    "distance",
)


def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def hz_to_midi(f):
    return 69.0 + 12.0 * np.log2(np.maximum(f, 1e-6) / 440.0)


def load_wav_48k(path):
    """Load WAV as stereo float64 at 48 kHz, resampling linearly if needed."""
    with open(path, "rb") as f:
        b = f.read()
    i, fmt, data = 12, None, b""
    while i + 8 <= len(b):
        cid, n = b[i:i + 4], int.from_bytes(b[i + 4:i + 8], "little")
        if cid == b"fmt ":
            fmt = b[i + 8:i + 8 + n]
        elif cid == b"data":
            data = b[i + 8:i + 8 + n]
            break
        i += 8 + n + (n & 1)
    if fmt is None:
        raise ValueError(f"Invalid WAV (missing fmt chunk): {path}")
    tag, ch, sr, bits = (
        int.from_bytes(fmt[a:c], "little")
        for a, c in ((0, 2), (2, 4), (4, 8), (14, 16))
    )
    if tag == 0xFFFE:
        tag = int.from_bytes(fmt[24:26], "little")
    frame_bytes = ch * (bits // 8)
    n = (len(data) // frame_bytes) * frame_bytes
    if tag == 3:
        a = np.frombuffer(data[:n], "<f4").astype(np.float64)
    elif bits == 16:
        a = np.frombuffer(data[:n], "<i2").astype(np.float64) / 32768.0
    elif bits == 24:
        q = np.frombuffer(data[:n], np.uint8).reshape(-1, 3).astype(np.int32)
        a = (((q[:, 0] | (q[:, 1] << 8) | (q[:, 2] << 16)) ^ 0x800000) - 0x800000) / 8388608.0
    else:
        a = np.frombuffer(data[:n], "<i4").astype(np.float64) / 2147483648.0
    a = a.reshape(-1, ch)
    if ch == 1:
        a = np.repeat(a, 2, axis=1)
    else:
        a = a[:, :2]
    if sr != FS:
        new_len = int(round(len(a) * FS / sr))
        t_old = np.linspace(0.0, 1.0, len(a), endpoint=False)
        t_new = np.linspace(0.0, 1.0, new_len, endpoint=False)
        a = np.column_stack([np.interp(t_new, t_old, a[:, c]) for c in range(2)])
    return a


def write_wav_pcm16(path, audio):
    """Write 48 kHz stereo 16-bit PCM WAV."""
    a = np.asarray(audio, dtype=np.float64)
    if a.ndim == 1:
        a = np.repeat(a[:, None], 2, axis=1)
    pcm = np.clip(np.round(a * 32767.0), -32768, 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes(pcm.tobytes())


def rms_db(audio):
    return float(10.0 * np.log10(max(float(np.mean(audio * audio)), 1e-12)))


def active_rms_db(audio, active_mask, hop_samples=HOP_SAMPLES):
    """Compute RMS dBFS strictly over active 10 ms frames (fallback to whole-clip RMS)."""
    a = np.asarray(audio, dtype=np.float64)
    if len(a) == 0:
        return -120.0
    if active_mask is None:
        return rms_db(a)
    idx = np.flatnonzero(np.asarray(active_mask, dtype=bool))
    if len(idx) == 0:
        return rms_db(a)
    energies = []
    n = len(a)
    for k in idx:
        s0 = int(k) * hop_samples
        s1 = min(n, s0 + hop_samples)
        if s1 > s0:
            energies.append(float(np.mean(a[s0:s1] * a[s0:s1])))
    if not energies:
        return rms_db(a)
    return float(10.0 * np.log10(max(float(np.mean(energies)), 1e-12)))


def normalize_rms(audio, target_dbfs=TARGET_RMS_DBFS):
    cur = rms_db(audio)
    gain = 10.0 ** ((target_dbfs - cur) / 20.0)
    out = audio * gain
    peak = float(np.max(np.abs(out)))
    if peak > 0.99:
        out = out * (0.99 / peak)
    return out


def catalog_range(instrument_id):
    """Return (family, midi_lo, midi_hi) from `pms-edu list`."""
    res = subprocess.run(
        [os.path.join(BIN, "pms-edu"), "list"],
        capture_output=True,
        text=True,
        check=True,
    )
    for line in res.stdout.splitlines():
        w = line.split()
        if len(w) >= 4 and w[1] == instrument_id:
            fam = w[-3]
            lo, hi = map(int, w[-1].split("-"))
            return fam, lo, hi
    raise ValueError(f"Unknown instrument_id in pms-edu list: {instrument_id}")


def instrument_controls(instrument_id):
    """Return list of control dicts from `pms-edu controls <id>`."""
    res = subprocess.run(
        [os.path.join(BIN, "pms-edu"), "controls", instrument_id],
        capture_output=True,
        text=True,
        check=True,
    )
    out = []
    for line in res.stdout.splitlines()[1:]:
        w = line.split(None, 5)
        if len(w) < 5:
            continue
        out.append({
            "nrpn": int(w[0]),
            "cc": None if w[1] == "-" else int(w[1]),
            "id": w[2],
            "group": w[3],
            "default": float(w[4]),
            "value": float(w[4]),
            "name": w[5] if len(w) > 5 else "",
        })
    return out


def median_filter_1d(x, k):
    """Pure-numpy 1D median filter with edge padding (odd k)."""
    if len(x) == 0 or k <= 1:
        return x.copy()
    pad = k // 2
    xp = np.pad(x, (pad, pad), mode="edge")
    win = np.lib.stride_tricks.sliding_window_view(xp, k)
    return np.median(win, axis=1)


def parabolic_min(arr, idx):
    """Parabolic interpolation around a local minimum of arr[idx]."""
    if 1 <= idx < len(arr) - 1:
        y0, y1, y2 = float(arr[idx - 1]), float(arr[idx]), float(arr[idx + 1])
        denom = y0 - 2.0 * y1 + y2
        if denom > 1e-12:
            delta = float(np.clip(0.5 * (y0 - y2) / denom, -0.5, 0.5))
            val = max(0.0, y1 - 0.25 * (y0 - y2) * delta)
            return idx + delta, val
    return float(idx), float(arr[idx])


def yin_cmndf_candidates(mono, midi_lo, midi_hi):
    """Frame-wise YIN difference function d(tau) and CMNDF d'(tau) via FFT.

    Extracts per-frame minimum CMNDF and top pitch candidates (top-4 local
    minima plus harmonic/subharmonic candidates tau, 2*tau, tau/2 in range)
    with YIN subharmonic disambiguation in the emission cost.
    """
    fmin = midi_to_hz(midi_lo - 0.75)
    fmax = midi_to_hz(midi_hi + 0.75)
    lag_min = max(2, int(math.floor(FS / fmax)))
    lag_max = int(math.ceil(FS / fmin)) + 2
    win_len = max(1200, int(1.5 * lag_max))
    frame_len = win_len + lag_max + 2
    nf = 1 << int(math.ceil(math.log2(frame_len)))

    n_frames = max(1, len(mono) // HOP_SAMPLES)
    pad_l = frame_len // 2
    padded = np.pad(mono, (pad_l, frame_len - pad_l + frame_len), mode="constant")
    taus = np.arange(1, lag_max + 1, dtype=np.float64)

    min_cmndf = np.ones(n_frames, dtype=np.float64)
    frame_cands = [[] for _ in range(n_frames)]

    for k in range(n_frames):
        i = k * HOP_SAMPLES
        x = padded[i:i + frame_len]
        x = x - x.mean()
        cs = np.concatenate([[0.0], np.cumsum(x * x)])
        e0 = cs[win_len]
        if e0 < 1e-10:
            continue

        # Exact linear cross-correlation r[tau] = sum_{j=0}^{W-1} x[j] * x[j+tau]
        A = np.fft.rfft(x[:win_len], nf)
        B_fft = np.fft.rfft(x, nf)
        r = np.fft.irfft(np.conj(A) * B_fft, nf)[:lag_max + 1]
        et = cs[win_len:win_len + lag_max + 1] - cs[:lag_max + 1]
        d = np.maximum(0.0, e0 + et - 2.0 * r)
        d[0] = 0.0

        cd = np.cumsum(d[1:])
        cmndf = np.ones(lag_max + 1, dtype=np.float64)
        nz = cd > 1e-12
        cmndf[1:][nz] = d[1:][nz] * taus[nz] / cd[nz]

        sl = cmndf[lag_min:lag_max + 1]
        best_rel = int(np.argmin(sl))
        c_min = float(sl[best_rel])
        min_cmndf[k] = c_min
        if c_min >= 0.42:
            continue

        # Interior local minima of cmndf in [lag_min, lag_max - 1]
        mid = cmndf[lag_min:lag_max]
        left = cmndf[lag_min - 1:lag_max - 1]
        right = cmndf[lag_min + 1:lag_max + 1]
        mins = np.flatnonzero((mid <= left) & (mid < right)) + lag_min
        if len(mins) == 0:
            top_lags = [lag_min + best_rel]
        else:
            order = mins[np.argsort(cmndf[mins])[:4]]
            top_lags = [int(t) for t in order]
            if (lag_min + best_rel) not in top_lags:
                top_lags.append(lag_min + best_rel)

        # Expand top-4 local minima with exact harmonic/subharmonic candidates (tau, 2*tau, tau/2)
        raw_lags = []
        for tau in top_lags:
            raw_lags.append(tau)
            for mult in (2.0, 0.5):
                t_alt = int(round(tau * mult))
                if lag_min <= t_alt <= lag_max:
                    lo_w = max(lag_min, t_alt - 2)
                    hi_w = min(lag_max, t_alt + 2)
                    t_ref_idx = lo_w + int(np.argmin(cmndf[lo_w:hi_w + 1]))
                    raw_lags.append(t_ref_idx)

        # Parabolic refinement and deduplication within 0.30 semitones
        refined = []
        for tau in set(raw_lags):
            tau_ref, c_val = parabolic_min(cmndf, tau)
            if tau_ref < lag_min - 0.5 or tau_ref > lag_max + 0.5:
                continue
            midi = float(hz_to_midi(FS / tau_ref))
            refined.append((midi, tau_ref, c_val))

        refined.sort(key=lambda item: item[2])
        dedup = []
        for midi, tau_ref, c_val in refined:
            if any(abs(midi - m0) < 0.30 for m0, _, _ in dedup):
                continue
            # Emission cost: YIN CMNDF + subharmonic penalty when tau/2 or tau/3 is already periodic
            emit = 2.5 * c_val
            for div, pen in ((2.0, 0.90), (3.0, 1.00)):
                t_sub = int(round(tau_ref / div))
                if lag_min <= t_sub <= lag_max:
                    lo_h = max(lag_min, t_sub - 2)
                    hi_h = min(lag_max, t_sub + 2)
                    c_sub = float(np.min(cmndf[lo_h:hi_h + 1]))
                    if c_sub < max(0.08, c_val + 0.04):
                        emit += pen
                        break
            dedup.append((midi, c_val, emit))

        dedup.sort(key=lambda item: item[2])
        frame_cands[k] = dedup[:8]

    return min_cmndf, frame_cands


def track_rms_envelope(mono, n_frames, return_5ms_db=False):
    """Asymmetric fast-attack / smooth-release RMS envelope.

    Computes a short 4 ms centered RMS on a 1 ms micro-grid, applies an
    asymmetric 1-pole envelope follower (2 ms attack, 18 ms release), and
    samples CC11 at 5 ms hop throughout (ENV_HOP_SAMPLES = 240) while
    returning 10 ms-grid rms_dbfs / rms_raw_db / rel_db aligned with YIN.

    Returns (rms_dbfs, rms_raw_db, rel_db, cc11, peak_db) or with rms_env_5ms_db if return_5ms_db=True.
    """
    n_samples = len(mono)
    if n_frames <= 0 or n_samples == 0:
        empty = np.zeros(max(0, n_frames), dtype=np.float64)
        if return_5ms_db:
            return empty, empty, empty, np.ones(1, dtype=int), -18.0, np.full(1, -120.0, dtype=np.float64)
        return empty, empty, empty, np.ones(1, dtype=int), -18.0

    # 1. Short 4 ms centered RMS on a 1 ms micro-grid (48 samples at 48 kHz)
    micro_hop = max(1, int(round(0.001 * FS)))
    micro_dt = micro_hop / FS
    short_win = max(1, int(round(0.004 * FS)))
    short_half = short_win // 2

    n_env_frames = max(1, int(math.ceil(n_samples / ENV_HOP_SAMPLES)))
    max_center = max((n_frames - 1) * HOP_SAMPLES, (n_env_frames - 1) * ENV_HOP_SAMPLES)
    n_micro = max(1, (max_center // micro_hop) + 1)

    pad_end = max(0, max_center + short_win - n_samples) + short_win
    padded_s = np.pad(mono, (short_half, pad_end), mode="constant")
    cs_s = np.concatenate([[0.0], np.cumsum(padded_s * padded_s)])
    m_starts = np.arange(n_micro) * micro_hop
    rms_micro = np.sqrt(np.maximum((cs_s[m_starts + short_win] - cs_s[m_starts]) / short_win, 1e-12))

    # 2. Asymmetric 1-pole envelope follower: 2 ms attack, 18 ms release
    a_atk = 1.0 - math.exp(-micro_dt / ENV_ATTACK_SEC)
    a_rel = 1.0 - math.exp(-micro_dt / ENV_RELEASE_SEC)
    env_micro = np.empty(n_micro, dtype=np.float64)
    cur = float(rms_micro[0])
    env_micro[0] = cur
    for i in range(1, n_micro):
        x = float(rms_micro[i])
        if x > cur:
            cur += a_atk * (x - cur)
        else:
            cur += a_rel * (x - cur)
        env_micro[i] = cur

    env_step_5ms = max(1, int(round(ENV_HOP_SAMPLES / micro_hop)))
    env_step_10ms = max(1, int(round(HOP_SAMPLES / micro_hop)))
    idx_5ms = np.minimum(np.arange(n_env_frames) * env_step_5ms, n_micro - 1)
    idx_10ms = np.minimum(np.arange(n_frames) * env_step_10ms, n_micro - 1)

    rms_env_5ms_db = 20.0 * np.log10(np.maximum(env_micro[idx_5ms], 1e-6))
    rms_dbfs = 20.0 * np.log10(np.maximum(env_micro[idx_10ms], 1e-6))

    # Unsmoothed 10 ms RMS on the 10 ms YIN grid for Viterbi dip/onset detection
    raw_win = max(1, int(round(0.010 * FS)))
    raw_half = raw_win // 2
    raw_pad_end = max(0, (n_frames - 1) * HOP_SAMPLES + raw_win - n_samples) + raw_win
    padded_r = np.pad(mono, (raw_half, raw_pad_end), mode="constant")
    cs_r = np.concatenate([[0.0], np.cumsum(padded_r * padded_r)])
    r_starts = np.arange(n_frames) * HOP_SAMPLES
    rms_raw_lin = np.sqrt(np.maximum((cs_r[r_starts + raw_win] - cs_r[r_starts]) / raw_win, 1e-12))
    rms_raw_db = 20.0 * np.log10(np.maximum(rms_raw_lin, 1e-6))

    peak_db = float(np.percentile(rms_env_5ms_db, 99.5)) if len(rms_env_5ms_db) else -18.0
    rel_db = rms_dbfs - peak_db
    rel_5ms_db = rms_env_5ms_db - peak_db
    # Map [-48 dB, 0 dB] -> CC11 [1, 127] at 5 ms resolution
    cc11_f = 1.0 + 126.0 * np.clip((rel_5ms_db - SILENCE_FLOOR_DB) / (-SILENCE_FLOOR_DB), 0.0, 1.0)
    cc11 = np.clip(np.rint(cc11_f), 1, 127).astype(int)
    if return_5ms_db:
        return rms_dbfs, rms_raw_db, rel_db, cc11, peak_db, rms_env_5ms_db
    return rms_dbfs, rms_raw_db, rel_db, cc11, peak_db


def viterbi_track_midi(voiced, frame_cands, rms_raw_db, gate_db):
    """Viterbi DP across voiced frames enforcing pitch & octave continuity."""
    n_frames = len(voiced)
    raw_midi = np.full(n_frames, np.nan, dtype=np.float64)
    v_idx = [k for k in range(n_frames) if voiced[k] and len(frame_cands[k]) > 0]
    if not v_idx:
        return raw_midi

    n_v = len(v_idx)
    dp = []
    back = []

    cands0 = frame_cands[v_idx[0]]
    dp.append(np.array([emit for _, _, emit in cands0], dtype=np.float64))
    back.append(np.full(len(cands0), -1, dtype=int))

    for t in range(1, n_v):
        k_prev = v_idx[t - 1]
        k_curr = v_idx[t]
        df = k_curr - k_prev
        prev_cands = frame_cands[k_prev]
        curr_cands = frame_cands[k_curr]
        prev_dp = dp[t - 1]

        # Detect a genuine RMS onset dip or silent rest between k_prev and k_curr
        # (do NOT treat a loud continuous slur with brief CMNDF rise as an onset dip)
        min_between = float(np.min(rms_raw_db[k_prev:k_curr + 1]))
        silent_gap = min_between <= gate_db + 2.0
        local_dip = min_between < min(float(rms_raw_db[k_prev]), float(rms_raw_db[k_curr])) - 6.0
        win_min = float(np.min(rms_raw_db[max(0, k_curr - 3):k_curr + 1]))
        sharp_rise = (float(rms_raw_db[k_curr]) - win_min) >= 7.0
        unvoiced_gap = df >= 2
        has_onset_dip = silent_gap or local_dip or sharp_rise

        cur_dp = np.empty(len(curr_cands), dtype=np.float64)
        cur_bp = np.empty(len(curr_cands), dtype=int)

        for j, (m_curr, _c_curr, emit_curr) in enumerate(curr_cands):
            best_cost = 1e18
            best_i = 0
            for i, (m_prev, _c_prev, _emit_prev) in enumerate(prev_cands):
                ds = abs(m_curr - m_prev)
                if df > 15 and silent_gap:
                    # Across long rests (>= 150 ms), apply only a mild register prior
                    trans = min(0.8, 0.04 * ds)
                else:
                    if ds <= 2.5:
                        trans = 0.08 * ds
                    elif ds <= 5.5:
                        trans = 0.20 + 0.12 * (ds - 2.5)
                    else:
                        trans = 1.80 + 0.45 * (ds - 5.5)
                    if abs(ds - 12.0) < 1.5 or abs(ds - 24.0) < 1.5:
                        trans += 3.5
                    if has_onset_dip:
                        trans *= 0.35
                    elif unvoiced_gap and not (abs(ds - 12.0) < 1.5 or abs(ds - 24.0) < 1.5):
                        trans *= 0.60
                cost = float(prev_dp[i]) + trans + emit_curr
                if cost < best_cost:
                    best_cost = cost
                    best_i = i
            cur_dp[j] = best_cost
            cur_bp[j] = best_i

        dp.append(cur_dp)
        back.append(cur_bp)

    state = int(np.argmin(dp[-1]))
    for t in range(n_v - 1, -1, -1):
        k = v_idx[t]
        raw_midi[k] = frame_cands[k][state][0]
        state = int(back[t][state])

    return raw_midi


def refine_f0_harmonic_comb(mono, raw_midi, voiced, min_cmndf=None):
    """Sub-cent harmonic-comb peak refinement around Viterbi YIN candidates.

    Uses a 2048-sample centered Hann STFT zero-padded to 4096 bins (11.72 Hz/bin)
    with parabolic log-magnitude peak interpolation across harmonics h=1..8.
    Only refines frames where >= 2 harmonics confirm within +-35 cents of YIN f0.
    """
    n_frames = len(raw_midi)
    refined = raw_midi.copy()
    if n_frames == 0 or len(mono) == 0:
        return refined

    win_len = 2048
    n_fft = 4096
    half_w = win_len // 2
    df = FS / n_fft
    n_bins = n_fft // 2 + 1

    last_center = (n_frames - 1) * HOP_SAMPLES
    pad_right = max(0, last_center + win_len - half_w - len(mono)) + win_len
    padded = np.pad(mono, (half_w, pad_right), mode="constant")
    win = np.hanning(win_len)

    v_frames = np.flatnonzero(voiced & np.isfinite(raw_midi))
    if len(v_frames) == 0:
        return refined

    centers = v_frames * HOP_SAMPLES
    idx = centers[:, None] + np.arange(win_len)[None, :]
    frames = padded[idx] * win[None, :]
    spec = np.fft.rfft(frames, n=n_fft, axis=1)
    mag = np.abs(spec)
    log_mag = np.log(mag + 1e-12)

    for row, k in enumerate(v_frames):
        f0_yin = float(midi_to_hz(float(raw_midi[k])))
        if f0_yin < 35.0 or f0_yin > 4200.0:
            continue
        lm = log_mag[row]
        mg = mag[row]
        max_h = min(8, int(6500.0 / f0_yin))
        if max_h < 2:
            continue

        ests = []
        weights = []
        for h in range(1, max_h + 1):
            fh_nom = h * f0_yin
            b_nom = fh_nom / df
            # Search +-3.2% (+-55 cents) around nominal harmonic
            rad = max(2, int(math.ceil(0.032 * fh_nom / df)))
            lo = max(1, int(math.floor(b_nom)) - rad)
            hi = min(n_bins - 2, int(math.ceil(b_nom)) + rad)
            if hi <= lo:
                continue
            seg = lm[lo:hi + 1]
            rel_p = int(np.argmax(seg))
            p_bin = lo + rel_p
            if p_bin <= 0 or p_bin >= n_bins - 1:
                continue
            # Require genuine spectral peak above local median floor (~6 dB = 0.69 ln)
            if float(lm[p_bin]) < float(np.median(seg)) + 0.65:
                continue
            # Parabolic interpolation on log-magnitude around peak
            y0, y1, y2 = float(lm[p_bin - 1]), float(lm[p_bin]), float(lm[p_bin + 1])
            denom = y0 - 2.0 * y1 + y2
            delta = float(np.clip(0.5 * (y0 - y2) / denom, -0.5, 0.5)) if denom < -1e-12 else 0.0
            f_peak = (p_bin + delta) * df
            f0_h = f_peak / h
            cents_err = abs(1200.0 * math.log2(max(f0_h, 1e-6) / f0_yin))
            if cents_err <= 35.0:
                # Higher harmonics give h-times finer Hz resolution; cap weighting at h=6
                w_h = float(mg[p_bin] * mg[p_bin]) * (min(h, 6) ** 1.5)
                ests.append(f0_h)
                weights.append(w_h)

        if len(ests) >= 2:
            e_arr = np.asarray(ests, dtype=np.float64)
            w_arr = np.asarray(weights, dtype=np.float64)
            # Weighted median outlier rejection (+-20 cents)
            order = np.argsort(e_arr)
            cw = np.cumsum(w_arr[order])
            med_idx = int(np.searchsorted(cw, 0.5 * cw[-1]))
            f_med = float(e_arr[order[min(med_idx, len(order) - 1)]])
            inliers = np.abs(1200.0 * np.log2(np.maximum(e_arr, 1e-6) / f_med)) <= 20.0
            if int(np.sum(inliers)) >= 2:
                w_in = w_arr[inliers]
                f_ref = float(np.sum(e_arr[inliers] * w_in) / max(float(np.sum(w_in)), 1e-12))
                if abs(1200.0 * math.log2(f_ref / f0_yin)) <= 32.0:
                    refined[k] = float(hz_to_midi(f_ref))

    return refined


def compute_tonal_harmonicity(mono, raw_midi, voiced):
    """Per-frame spectral flatness and harmonic-comb energy ratio in [0.8*f0 .. 4.5*f0].

    Distinguishes true pitched voicing (strong harmonic comb peaks, low flatness)
    from unvoiced breath intakes / broadband air noise (high flatness, weak comb).
    Returns (flatness, hnr_comb) arrays of length len(voiced).
    """
    n_frames = len(voiced)
    flatness = np.ones(n_frames, dtype=np.float64)
    hnr_comb = np.zeros(n_frames, dtype=np.float64)
    if n_frames == 0 or len(mono) == 0:
        return flatness, hnr_comb

    win_len = 2048
    n_fft = 2048
    half_w = win_len // 2
    freqs = np.fft.rfftfreq(n_fft, 1.0 / FS)
    win = np.hanning(win_len)

    v_frames = np.flatnonzero(voiced & np.isfinite(raw_midi))
    if len(v_frames) == 0:
        return flatness, hnr_comb

    last_center = int(v_frames[-1]) * HOP_SAMPLES
    pad_right = max(0, last_center + win_len - half_w - len(mono)) + win_len
    padded = np.pad(mono, (half_w, pad_right), mode="constant")

    centers = v_frames * HOP_SAMPLES
    idx = centers[:, None] + np.arange(win_len)[None, :]
    frames = padded[idx] * win[None, :]
    pwr = np.abs(np.fft.rfft(frames, n=n_fft, axis=1)) ** 2

    for row, k in enumerate(v_frames):
        f0 = float(midi_to_hz(float(raw_midi[k])))
        if f0 < 35.0 or f0 > 4200.0:
            continue
        f_lo = max(50.0, 0.80 * f0)
        f_hi = min(6000.0, max(1200.0, 4.50 * f0))
        bm = (freqs >= f_lo) & (freqs <= f_hi)
        if not np.any(bm):
            continue
        p_b = pwr[row, bm] + 1e-18
        p_mean = float(np.mean(p_b))
        flatness[k] = float(np.exp(np.mean(np.log(p_b))) / p_mean)

        harm_m = np.zeros_like(bm)
        max_h = min(4, int(f_hi / max(f0, 35.0)))
        for h in range(1, max(1, max_h) + 1):
            fh = h * f0
            harm_m |= (freqs >= fh * 0.93) & (freqs <= fh * 1.07)
        e_tot = float(np.sum(pwr[row, bm])) + 1e-18
        e_harm = float(np.sum(pwr[row, bm & harm_m]))
        hnr_comb[k] = float(e_harm / e_tot)

    return flatness, hnr_comb


def extend_reverberant_tails(notes, rms_dbfs, rms_raw_db, peak_rms_db, floor_db, n_frames, min_cmndf=None):
    """Extend note end frames smoothly through decaying reverberant tails so PMS
    does not choke off ringing acoustic tails (e.g. outdoor Taps echoes) before
    the real audio decays into the noise floor.
    """
    if not notes or n_frames == 0:
        return notes
    tail_floor_db = max(peak_rms_db - 43.0, floor_db + 1.5)
    max_ext_frames = int(round(2.0 / HOP_SEC))  # up to 2.0 s reverberant tail
    out = [dict(n) for n in notes]
    for i, cur in enumerate(out):
        nxt_limit = (out[i + 1]["start_f"] - 2) if (i + 1 < len(out)) else n_frames
        end_f = cur["end_f"]
        if nxt_limit <= end_f + 2:
            continue
        lim = min(nxt_limit, end_f + max_ext_frames)
        # Only extend if audio is still actively ringing right after note end
        if end_f >= n_frames or float(rms_dbfs[end_f]) <= tail_floor_db:
            continue
        ext = end_f
        prev_lvl = float(rms_dbfs[max(0, end_f - 1)])
        for f in range(end_f, lim):
            lvl = float(rms_dbfs[f])
            if lvl <= tail_floor_db:
                break
            # Stop immediately if a new sharp transient/attack or unvoiced breath intake occurs
            win_lo = max(0, f - 2)
            rise = float(rms_raw_db[f]) - float(np.min(rms_raw_db[win_lo:f + 1]))
            if rise >= 5.5 and lvl > prev_lvl + 3.0:
                break
            if min_cmndf is not None and f < len(min_cmndf) and float(min_cmndf[f]) >= 0.42 and lvl > prev_lvl + 1.5:
                break
            ext = f + 1
            prev_lvl = min(prev_lvl, lvl) + 0.5
        if ext > end_f:
            cur["voiced_end_f"] = end_f
            cur["end_f"] = ext
    return out


def filter_flicker_notes(notes, rms_raw_db):
    """Merge/discard any isolated note < 60 ms that leaps >= 9 semitones
    and returns within 3 semitones of the previous note, and stitch tiny
    (<= 30 ms) same-pitch splits that have no RMS articulation dip.
    """
    notes = [dict(n) for n in notes]
    changed = True
    while changed and len(notes) >= 2:
        changed = False
        # 1. Remove isolated < 60 ms octave/wide-leap flickers
        for i in range(1, len(notes) - 1):
            cur = notes[i]
            dur_ms = (cur["end_f"] - cur["start_f"]) * HOP_SEC * 1000.0
            if dur_ms >= 60.0:
                continue
            prev = notes[i - 1]
            nxt = notes[i + 1]
            if abs(cur["midi"] - prev["midi"]) >= 9 and abs(nxt["midi"] - prev["midi"]) <= 3:
                if prev["midi"] == nxt["midi"] and (nxt["start_f"] - cur["end_f"]) <= 4:
                    prev["end_f"] = nxt["end_f"]
                    del notes[i:i + 2]
                else:
                    if cur["start_f"] - prev["end_f"] <= 3:
                        prev["end_f"] = max(prev["end_f"], cur["end_f"])
                    del notes[i]
                changed = True
                break
        if changed:
            continue
        # 2. Stitch tiny (<= 30 ms) same-pitch dropouts with no RMS articulation dip
        for i in range(len(notes) - 1):
            a, b = notes[i], notes[i + 1]
            gap_f = b["start_f"] - a["end_f"]
            if a["midi"] == b["midi"] and 0 <= gap_f <= 3:
                g0 = max(0, a["end_f"] - 1)
                g1 = min(len(rms_raw_db), b["start_f"] + 1)
                a_lvl = float(np.median(rms_raw_db[max(a["start_f"], a["end_f"] - 4):a["end_f"]]))
                b_lvl = float(np.median(rms_raw_db[b["start_f"]:min(b["end_f"], b["start_f"] + 4)]))
                gap_min = float(np.min(rms_raw_db[g0:g1])) if g1 > g0 else min(a_lvl, b_lvl)
                if gap_min >= min(a_lvl, b_lvl) - 5.0:
                    a["end_f"] = b["end_f"]
                    del notes[i + 1]
                    changed = True
                    break
    return notes


def _note_autocorr_hnr_db(mono, sf, ef, midi):
    """Median autocorrelation HNR in dB across frames [sf, ef) at fundamental lag."""
    f0 = float(midi_to_hz(float(midi)))
    tau = int(round(FS / max(f0, 40.0)))
    win = max(2 * tau, 960)
    hnrs = []
    n_mono = len(mono)
    for k in range(sf, ef):
        c = k * HOP_SAMPLES
        s0 = max(0, c - win // 2)
        s1 = min(n_mono, s0 + win)
        x = mono[s0:s1]
        if len(x) <= tau + 16:
            continue
        x = x - np.mean(x)
        a, b = x[:-tau], x[tau:]
        den = float(np.sqrt(np.sum(a * a) * np.sum(b * b))) + 1e-12
        r = float(np.clip(np.sum(a * b) / den, 1e-6, 0.9999))
        hnrs.append(10.0 * math.log10(r / (1.0 - r)))
    return float(np.median(hnrs)) if hnrs else -20.0


def extract_performance(mono, midi_lo, midi_hi):
    """Extract discrete notes, legato flags, CC11 curve, and continuous pitch bend."""
    min_cmndf, frame_cands = yin_cmndf_candidates(mono, midi_lo, midi_hi)
    n_frames = len(min_cmndf)
    rms_dbfs, rms_raw_db, rel_db, cc11, peak_rms_db, rms_env_5ms_db = track_rms_envelope(
        mono, n_frames, return_5ms_db=True
    )

    # Adaptive noise-floor gate:
    # Estimate noise floor from the 10th percentile of frame RMS dB, guarded by
    # aperiodic frames so continuous sustained notes without 10% rests do not
    # mistake soft playing for the noise floor.
    p10_db = float(np.percentile(rms_dbfs, 10)) if n_frames else -80.0
    aper_mask = min_cmndf >= 0.35
    if int(np.sum(aper_mask)) >= 5:
        floor_db = min(p10_db, float(np.percentile(rms_dbfs[aper_mask], 50)))
    else:
        floor_db = min(p10_db, peak_rms_db - 45.0)
    gate_db = max(peak_rms_db - 34.0, floor_db + 11.0)

    voiced = (rms_dbfs > gate_db) & (min_cmndf < 0.28)
    for k in range(n_frames):
        if voiced[k] and len(frame_cands[k]) == 0:
            voiced[k] = False

    # Fill isolated 1-frame (10 ms) unvoiced dropouts strictly inside sustained phrases
    for k in range(1, n_frames - 1):
        if (
            not voiced[k]
            and voiced[k - 1]
            and voiced[k + 1]
            and rms_dbfs[k] > gate_db - 2.0
            and min_cmndf[k] < 0.36
            and len(frame_cands[k]) > 0
        ):
            voiced[k] = True

    # Viterbi dynamic programming across voiced frames for octave-continuous f0
    raw_midi = viterbi_track_midi(voiced, frame_cands, rms_raw_db, gate_db)
    # Sub-cent harmonic-comb peak refinement around Viterbi YIN candidates
    raw_midi = refine_f0_harmonic_comb(mono, raw_midi, voiced, min_cmndf=min_cmndf)

    # Unvoiced Breath / Non-Note Gate (frame-level):
    # Reject broadband breath intakes & non-tonal air noise that lack clear harmonic comb peaks
    # in [f0 .. 4*f0] so unvoiced breaths stay silent/rest until true pitched voicing begins.
    flatness, hnr_comb = compute_tonal_harmonicity(mono, raw_midi, voiced)
    breath_reject = voiced & (
        ((flatness > 0.22) & (hnr_comb < 0.42))
        | ((min_cmndf > 0.20) & (hnr_comb < 0.32) & (flatness > 0.12))
    )
    if np.any(breath_reject):
        voiced = voiced & ~breath_reject
        raw_midi = np.where(voiced, raw_midi, np.nan)

    # Median outlier filter within contiguous voiced islands
    midi_bend = raw_midi.copy()   # 3-frame (30 ms) median: kills spikes, keeps vibrato
    midi_seg = raw_midi.copy()    # 3-frame (30 ms) median: crisp ornament/slur boundaries
    k = 0
    while k < n_frames:
        if not voiced[k]:
            k += 1
            continue
        j = k
        while j < n_frames and voiced[j]:
            j += 1
        seg = raw_midi[k:j]
        midi_bend[k:j] = median_filter_1d(seg, 3)
        midi_seg[k:j] = median_filter_1d(seg, 3)
        k = j

    # Hysteresis note segmentation: require >= 30 ms (3 frames) hold on a new semitone
    MIN_HOLD_FRAMES = 3
    HYST_SEMI = 0.52  # prevents vibrato around half-semitone boundary from retriggering
    notes = []  # list of dicts: {midi, start_f, end_f, vel}

    cur_note = None
    cur_start = None
    cand_note = None
    cand_start = None
    cand_count = 0

    def close_note(end_f):
        nonlocal cur_note, cur_start, cand_note, cand_start, cand_count
        if cur_note is not None and end_f - cur_start >= MIN_HOLD_FRAMES:
            seg_rel = rel_db[cur_start:end_f]
            # Map note peak/attack level to MIDI velocity [40..120]
            atk_db = float(np.percentile(seg_rel[:min(len(seg_rel), 10)], 85))
            vel = int(np.clip(round(40.0 + 80.0 * np.clip((atk_db - SILENCE_FLOOR_DB) / (-SILENCE_FLOOR_DB), 0.0, 1.0)), 32, 124))
            notes.append({
                "midi": int(np.clip(cur_note, midi_lo, midi_hi)),
                "start_f": cur_start,
                "end_f": end_f,
                "vel": vel,
            })
        cur_note = None
        cur_start = None
        cand_note = None
        cand_start = None
        cand_count = 0

    for f in range(n_frames):
        if not voiced[f] or not np.isfinite(midi_seg[f]):
            close_note(f)
            continue

        m_val = float(midi_seg[f])
        m_round = int(np.clip(round(m_val), midi_lo, midi_hi))

        if cur_note is None:
            if cand_note == m_round:
                cand_count += 1
            else:
                cand_note = m_round
                cand_start = f
                cand_count = 1
            if cand_count >= MIN_HOLD_FRAMES:
                cur_note = cand_note
                cur_start = cand_start
                cand_note = None
                cand_start = None
                cand_count = 0
        else:
            # Stay on current note if within hysteresis band
            if abs(m_val - cur_note) <= HYST_SEMI or m_round == cur_note:
                cand_note = None
                cand_start = None
                cand_count = 0
            else:
                if cand_note == m_round:
                    cand_count += 1
                else:
                    cand_note = m_round
                    cand_start = f
                    cand_count = 1
                if cand_count >= MIN_HOLD_FRAMES:
                    new_note = cand_note
                    new_start = cand_start
                    close_note(new_start)
                    cur_note = new_note
                    cur_start = new_start

    close_note(n_frames)
    notes = filter_flicker_notes(notes, rms_raw_db)

    # Unvoiced Breath / Non-Note Gate (note-level):
    # Require minimum tonal duration (>= 3 frames with clean periodicity & harmonic comb peaks)
    # and reject broadband noise notes masquerading as sustained pitched notes.
    tonal_notes = []
    for nt in notes:
        sf, ef = int(nt["start_f"]), int(nt["end_f"])
        if ef <= sf:
            continue
        cm_seg = min_cmndf[sf:ef]
        fl_seg = flatness[sf:ef]
        hc_seg = hnr_comb[sf:ef]
        med_cm = float(np.median(cm_seg))
        med_fl = float(np.median(fl_seg))
        med_hc = float(np.median(hc_seg))
        tonal_cnt = int(np.sum((cm_seg < 0.25) & (hc_seg >= 0.35)))
        if med_cm > 0.26:
            continue
        if med_fl > 0.20 and med_hc < 0.45:
            continue
        if tonal_cnt < MIN_HOLD_FRAMES:
            continue
        tonal_notes.append(nt)
    notes = tonal_notes

    notes = extend_reverberant_tails(
        notes, rms_dbfs, rms_raw_db, peak_rms_db, floor_db, n_frames, min_cmndf=min_cmndf
    )

    # Phantom Low-HNR Backing-Bleed Rejection (post tail-extension):
    # Reject notes whose full span is > 16 dB below peak_rms_db AND median autocorrelation
    # HNR < 5.5 dB (especially > 10-semitone downward jumps into backing/room bleed).
    clean_notes = []
    for ni, nt in enumerate(notes):
        sf, ef = int(nt["start_f"]), int(nt["end_f"])
        if ef <= sf:
            continue
        med_rms_db = float(np.median(rms_raw_db[sf:ef]))
        rms_drop_db = peak_rms_db - med_rms_db
        if rms_drop_db > 16.0:
            med_hnr_db = _note_autocorr_hnr_db(mono, sf, ef, int(nt["midi"]))
            if med_hnr_db < 5.5:
                med_hc = float(np.median(hnr_comb[sf:ef]))
                prev_m = int(notes[ni - 1]["midi"]) if ni > 0 else int(nt["midi"])
                down_jump = prev_m - int(nt["midi"])
                if down_jump > 10 or (med_hc < 0.25 and med_hnr_db < 4.5) or med_hnr_db < 1.0:
                    continue
        clean_notes.append(nt)
    notes = clean_notes
    dynamic_gestures = extract_dynamic_gestures(
        mono, voiced, min_cmndf, raw_midi, notes, n_frames
    )

    return {
        "n_frames": n_frames,
        "voiced": voiced,
        "min_cmndf": min_cmndf,
        "flatness": flatness,
        "hnr_comb": hnr_comb,
        "rms_raw_db": rms_raw_db,
        "rms_env_5ms_db": rms_env_5ms_db,
        "rel_db": rel_db,
        "cc11": cc11,
        "cc11_hop_sec": ENV_HOP_SEC,
        "midi_f0": raw_midi,
        "midi_bend": midi_bend,
        "notes": notes,
        "dynamic_gestures": dynamic_gestures,
        "gate_db": round(gate_db, 2),
        "floor_db": round(floor_db, 2),
        "peak_rms_db": round(peak_rms_db, 2),
    }


def _robust_z(x, mask):
    """Standardize array x using active-mask median and std (safe on constant inputs)."""
    vals = x[mask] if int(np.sum(mask)) >= 3 else x
    if len(vals) == 0:
        return np.zeros_like(x, dtype=np.float64)
    med = float(np.median(vals))
    std = float(np.std(vals))
    if not np.isfinite(std) or std < 1e-8:
        return np.zeros_like(x, dtype=np.float64)
    return (x - med) / std


def _masked_smooth_and_normalize(raw, active_mask, hop_sec=DYN_HOP_SEC, smooth_sec=DYN_SMOOTH_SEC):
    """Apply 40 ms masked Gaussian smoothing over active voiced frames and normalize to [0, 1]."""
    n = len(raw)
    if n == 0:
        return np.zeros(0, dtype=np.float64)
    mask = np.asarray(active_mask, dtype=bool)
    use_mask = mask if int(np.sum(mask)) >= 3 else np.ones(n, dtype=bool)

    sigma = max(1e-4, smooth_sec / 2.354820045)
    rad = max(1, int(round(2.5 * sigma / hop_sec)))
    offs = np.arange(-rad, rad + 1, dtype=np.float64) * hop_sec
    kern = np.exp(-0.5 * (offs / sigma) ** 2)
    kern /= np.sum(kern)

    w = use_mask.astype(np.float64)
    x_clean = np.where(np.isfinite(raw) & use_mask, raw, 0.0)
    num = np.convolve(np.pad(x_clean, (rad, rad), mode="edge"), kern, mode="valid")
    den = np.convolve(np.pad(w, (rad, rad), mode="edge"), kern, mode="valid")

    active_vals_raw = raw[use_mask & np.isfinite(raw)]
    fill_val = float(np.median(active_vals_raw)) if len(active_vals_raw) else 0.0
    smoothed = np.where(den > 1e-6, num / np.maximum(den, 1e-6), fill_val)

    vals = smoothed[use_mask & np.isfinite(smoothed)]
    if len(vals) < 2:
        return np.full(n, 0.5, dtype=np.float64)
    lo = float(np.percentile(vals, 5))
    hi = float(np.percentile(vals, 95))
    if not np.isfinite(lo) or not np.isfinite(hi) or hi - lo < 1e-8:
        return np.full(n, 0.5, dtype=np.float64)
    norm = np.clip((smoothed - lo) / (hi - lo), 0.0, 1.0)
    # Keep far-from-voiced silence strictly neutral (0.5)
    norm = np.where(den > 1e-6, norm, 0.5)
    return norm


def extract_dynamic_gestures(mono, voiced, min_cmndf, midi_f0, notes, n_frames):
    """Extract 4 physical performance gesture curves at 20 ms hop (smoothed 40 ms, [0, 1]):
      - dyn_bright: frame spectral centroid + HF-to-LF spectral tilt
      - dyn_noise: frame aperiodicity (min_cmndf) + between-harmonics HF residual ratio
      - dyn_formant: cepstral low-to-mid formant centroid shift
      - note_attack: per-note first-30ms RMS slope + positive spectral flux
    """
    n_dyn = max(1, (n_frames + 1) // 2)
    if len(mono) == 0 or n_frames == 0:
        half = np.full(n_dyn, 0.5, dtype=np.float64)
        return {
            "hop_sec": DYN_HOP_SEC,
            "voiced": np.zeros(n_dyn, dtype=bool),
            "dyn_bright": half.copy(),
            "dyn_noise": half.copy(),
            "dyn_formant": half.copy(),
            "note_attack": np.full(len(notes), 0.5, dtype=np.float64),
        }

    # Map 10 ms voicing / CMNDF / f0 onto the 20 ms dynamic grid
    dyn_voiced = np.zeros(n_dyn, dtype=bool)
    cmndf_20ms = np.ones(n_dyn, dtype=np.float64)
    f0_20ms = np.zeros(n_dyn, dtype=np.float64)
    for j in range(n_dyn):
        k0 = min(2 * j, n_frames - 1)
        k1 = min(2 * j + 1, n_frames - 1)
        dyn_voiced[j] = bool(voiced[k0] or voiced[k1])
        cmndf_20ms[j] = 0.5 * (float(min_cmndf[k0]) + float(min_cmndf[k1]))
        m0 = float(midi_f0[k0]) if np.isfinite(midi_f0[k0]) else np.nan
        m1 = float(midi_f0[k1]) if np.isfinite(midi_f0[k1]) else np.nan
        if np.isfinite(m0) and np.isfinite(m1):
            f0_20ms[j] = midi_to_hz(0.5 * (m0 + m1))
        elif np.isfinite(m0):
            f0_20ms[j] = midi_to_hz(m0)
        elif np.isfinite(m1):
            f0_20ms[j] = midi_to_hz(m1)

    # Centered 2048-sample Hann STFT on the 20 ms grid
    win_len = 2048
    half_w = win_len // 2
    last_center = (n_dyn - 1) * DYN_HOP_SAMPLES
    pad_right = max(0, last_center + win_len - half_w - len(mono)) + win_len
    padded = np.pad(mono, (half_w, pad_right), mode="constant")
    centers = np.arange(n_dyn) * DYN_HOP_SAMPLES
    idx = centers[:, None] + np.arange(win_len)[None, :]
    win = np.hanning(win_len)
    frames = padded[idx] * win[None, :]
    spec = np.fft.rfft(frames, axis=1)
    mag = np.abs(spec)
    pwr = mag * mag
    freqs = np.fft.rfftfreq(win_len, 1.0 / FS)
    n_bins = len(freqs)
    df = FS / win_len

    smooth_sec = DYN_SINGLE_NOTE_SMOOTH_SEC if len(notes) == 1 else DYN_SMOOTH_SEC

    # 1. dyn_bright: log2 spectral centroid + HF-to-LF spectral tilt (dB)
    band_all = (freqs >= 50.0) & (freqs <= 12000.0)
    band_lf = (freqs >= 80.0) & (freqs < 1500.0)
    band_hf = (freqs >= 1500.0) & (freqs <= 10000.0)
    log2_all = np.log2(freqs[band_all])
    p_all = pwr[:, band_all]
    cent_log = (p_all @ log2_all) / (np.sum(p_all, axis=1) + 1e-12)
    e_lf = np.sum(pwr[:, band_lf], axis=1) + 1e-12
    e_hf = np.sum(pwr[:, band_hf], axis=1) + 1e-12
    tilt_db = 10.0 * np.log10(e_hf / e_lf)
    raw_bright = 0.5 * _robust_z(cent_log, dyn_voiced) + 0.5 * _robust_z(tilt_db, dyn_voiced)
    dyn_bright = _masked_smooth_and_normalize(raw_bright, dyn_voiced, smooth_sec=smooth_sec)

    # 2. dyn_noise: frame aperiodicity (min_cmndf) + between-harmonics HF residual ratio
    band_res = (freqs >= 1200.0) & (freqs <= 12000.0)
    band_tot = (freqs >= 50.0) & (freqs <= 12000.0)
    hf_res_db = np.full(n_dyn, -60.0, dtype=np.float64)
    for j in range(n_dyn):
        p_tot = float(np.sum(pwr[j, band_tot])) + 1e-12
        f0 = float(f0_20ms[j])
        if f0 >= 40.0:
            harm_mask = np.zeros(n_bins, dtype=bool)
            hw = max(2, int(round(min(0.28 * f0, 90.0) / df)))
            max_k = int(12000.0 / f0) + 1
            for k in range(1, max_k + 1):
                c_bin = int(round((k * f0) / df))
                lo_b = max(0, c_bin - hw)
                hi_b = min(n_bins, c_bin + hw + 1)
                harm_mask[lo_b:hi_b] = True
            res_bins = band_res & ~harm_mask
            if np.any(res_bins):
                res_ratio = float(np.sum(pwr[j, res_bins])) / p_tot
            else:
                res_ratio = float(np.sum(pwr[j, band_res])) / p_tot
        else:
            p_hf = pwr[j, band_res] + 1e-12
            flat = float(np.exp(np.mean(np.log(p_hf))) / np.mean(p_hf))
            res_ratio = flat * (float(np.sum(p_hf)) / p_tot)
        hf_res_db[j] = 10.0 * math.log10(max(res_ratio, 1e-8))
    raw_noise = 0.5 * _robust_z(cmndf_20ms, dyn_voiced) + 0.5 * _robust_z(hf_res_db, dyn_voiced)
    dyn_noise = _masked_smooth_and_normalize(raw_noise, dyn_voiced, smooth_sec=smooth_sec)

    # 3. dyn_formant: cepstral low-to-mid formant centroid shift ([250 Hz, 3500 Hz])
    voiced_f0 = f0_20ms[dyn_voiced & (f0_20ms > 40.0)]
    if len(voiced_f0) > 0:
        f0_hi = float(np.percentile(voiced_f0, 90))
        q_cut = int(np.clip(round(0.45 * FS / f0_hi), 18, 44))
    else:
        q_cut = 32
    lifter = np.zeros(win_len, dtype=np.float64)
    lifter[0] = 1.0
    q_flat = max(4, q_cut // 2)
    lifter[1:q_flat + 1] = 1.0
    if q_cut > q_flat:
        taper = 0.5 * (1.0 + np.cos(np.pi * np.arange(1, q_cut - q_flat + 1) / (q_cut - q_flat + 1)))
        lifter[q_flat + 1:q_cut + 1] = taper
    lifter[win_len - q_cut:] = lifter[1:q_cut + 1][::-1]

    ceps = np.fft.irfft(np.log(mag + 1e-8), n=win_len, axis=1)
    env_log = np.fft.rfft(ceps * lifter[None, :], axis=1).real
    band_fm = (freqs >= 250.0) & (freqs <= 3500.0)
    fm_log2 = np.log2(freqs[band_fm])
    env_fm = env_log[:, band_fm]
    env_w = np.exp(env_fm - np.max(env_fm, axis=1, keepdims=True))
    formant_cent = (env_w @ fm_log2) / (np.sum(env_w, axis=1) + 1e-12)
    dyn_formant = _masked_smooth_and_normalize(formant_cent, dyn_voiced, smooth_sec=smooth_sec)

    # 4. note_attack: per-note first-30ms RMS slope + positive spectral flux
    atk_abs = np.full(len(notes), 0.5, dtype=np.float64)
    if notes:
        atk_win = 512
        atk_half = atk_win // 2
        atk_step = 240  # 5 ms micro-steps covering [-5 ms .. +30 ms]
        atk_hann = np.hanning(atk_win)
        n_steps = 8  # -5, 0, +5, +10, +15, +20, +25, +30 ms
        mono_atk_pad = np.pad(mono, (atk_half + atk_step, atk_half + n_steps * atk_step), mode="constant")
        base_off = atk_half + atk_step

        for ni, n in enumerate(notes):
            s0 = int(n["start_f"] * HOP_SAMPLES)
            step_centers = base_off + s0 + (np.arange(n_steps) - 1) * atk_step
            starts = step_centers - atk_half
            s_idx = starts[:, None] + np.arange(atk_win)[None, :]
            seg = mono_atk_pad[s_idx]
            rms_steps = np.sqrt(np.maximum(np.mean(seg * seg, axis=1), 1e-12))
            rms_steps_db = 20.0 * np.log10(rms_steps)
            max_slope_db = float(np.max(np.diff(rms_steps_db))) if len(rms_steps_db) > 1 else 0.0

            mag_steps = np.abs(np.fft.rfft(seg * atk_hann[None, :], axis=1))
            diff_pos = np.maximum(0.0, mag_steps[1:] - mag_steps[:-1])
            flux_steps = np.sum(diff_pos, axis=1) / (np.sum(mag_steps[1:], axis=1) + 1e-12)
            peak_flux = float(np.max(flux_steps)) if len(flux_steps) else 0.0

            slope_s = float(np.clip(math.log1p(max(0.0, max_slope_db)) / math.log1p(18.0), 0.0, 1.0))
            flux_s = float(np.clip((peak_flux - 0.08) / 0.72, 0.0, 1.0))
            atk_abs[ni] = float(np.clip(0.55 * slope_s + 0.45 * flux_s, 0.0, 1.0))

        if len(notes) >= 3:
            lo_a = float(np.percentile(atk_abs, 10))
            hi_a = float(np.percentile(atk_abs, 90))
            if hi_a - lo_a > 1e-4:
                atk_rel = np.clip((atk_abs - lo_a) / (hi_a - lo_a), 0.0, 1.0)
                note_attack = np.clip(0.5 * atk_abs + 0.5 * atk_rel, 0.0, 1.0)
            else:
                note_attack = atk_abs
        else:
            note_attack = atk_abs
    else:
        note_attack = atk_abs

    return {
        "hop_sec": DYN_HOP_SEC,
        "voiced": dyn_voiced,
        "dyn_bright": dyn_bright,
        "dyn_noise": dyn_noise,
        "dyn_formant": dyn_formant,
        "note_attack": note_attack,
    }


def dynamic_control_mapping(family, avail_controls=None):
    """Return (cont_map, attack_target) mapping gesture curves to PMS physical controls.

    cont_map: list of (curve_key, ctrl_id, span)
    attack_target: (ctrl_id, span) or None
    """
    fam = (family or "").lower()
    if fam == "brass":
        cont = [
            ("dyn_bright", "brassiness", 1.0),
            ("dyn_noise", "breath_noise", 0.8),
            ("dyn_formant", "formant", 0.8),
        ]
        atk = ("tongue", 1.0)
    elif fam == "reeds":
        cont = [
            ("dyn_bright", "embouchure", 0.9),
            ("dyn_bright", "subtone", -0.8),
            ("dyn_noise", "breath_noise", 0.8),
            ("dyn_formant", "throat", 0.8),
        ]
        atk = ("tongue", 1.0)
    elif fam == "strings":
        cont = [
            ("dyn_bright", "bow_position", 0.8),
            ("dyn_bright", "brightness", 0.8),
            ("dyn_noise", "bow_noise", 0.8),
            ("dyn_formant", "fullness", 0.8),
        ]
        atk = ("bow_catch", 1.0)
    elif fam == "flutes":
        cont = [
            ("dyn_bright", "brightness", 0.8),
            ("dyn_noise", "breath_noise", 0.8),
            ("dyn_formant", "formant", 0.8),
        ]
        atk = ("tongue", 1.0)
    else:
        cont = []
        atk = None
        if avail_controls is not None:
            for cid in ("brassiness", "brightness", "bow_position", "embouchure"):
                if cid in avail_controls:
                    cont.append(("dyn_bright", cid, 0.8))
                    break
            for cid in ("breath_noise", "bow_noise"):
                if cid in avail_controls:
                    cont.append(("dyn_noise", cid, 0.8))
                    break
            for cid in ("formant", "throat", "fullness"):
                if cid in avail_controls:
                    cont.append(("dyn_formant", cid, 0.8))
                    break
            for cid in ("tongue", "bow_catch", "attack"):
                if cid in avail_controls:
                    atk = (cid, 1.0)
                    break

    if avail_controls is not None:
        cont = [item for item in cont if item[1] in avail_controls]
        if atk is not None and atk[0] not in avail_controls:
            atk = None
    return cont, atk


def smooth_note_bend(
    midi_f0,
    voiced,
    start_f,
    end_f,
    active_midi,
    min_cmndf=None,
    pb_offset_semi=None,
    prev_legato=False,
    next_legato=False,
):
    """Compute zero-phase sub-cent per-note pitch bend in semitones.

    Seeds initial bend from the earliest confident frame (zero attack-hold lag),
    gates updates on voicing confidence (cmndf < PB_CMNDF_MAX, tightened to 0.22
    inside sustained note interiors), rejects 1-2 frame mid-note YIN outlier spikes
    (|d_bend| > 35 c/10 ms), applies a 3-frame median + 2-pass zero-phase smoother,
    clamps legato transition edges (+-80 c within +-30 ms) and rapid-run short notes
    (+-45 c for < 120 ms), and optionally adds closed-loop pb_offset_semi(t).
    """
    length = max(1, end_f - start_f)
    note_dur_s = length * HOP_SEC
    hold_frames = max(0, int(round(PB_ATTACK_HOLD_SEC / HOP_SEC)))
    raw = np.full(length, np.nan, dtype=np.float64)
    for i in range(hold_frames, length):
        f = start_f + i
        if 0 <= f < len(midi_f0) and voiced[f] and np.isfinite(midi_f0[f]):
            is_interior = (length > 12) and (6 <= i < length - 6)
            cm_lim = 0.22 if is_interior else PB_CMNDF_MAX
            if min_cmndf is not None and (f >= len(min_cmndf) or float(min_cmndf[f]) >= cm_lim):
                continue
            d = float(midi_f0[f] - active_midi)
            if abs(d) <= 2.3:
                raw[i] = d

    valid = np.flatnonzero(np.isfinite(raw))
    if len(valid) == 0:
        curve = np.zeros(length, dtype=np.float64)
    else:
        vals = raw[valid].copy()
        # Reject 1-2 frame mid-note YIN outlier spikes (|Δbend| > 35 c / 10 ms vs 5-frame local median)
        if len(vals) >= 5:
            ref5 = median_filter_1d(vals, 5)
            keep = np.ones(len(vals), dtype=bool)
            for vi in range(len(vals)):
                pos_i = int(valid[vi])
                is_interior = (length > 12) and (6 <= pos_i < length - 6)
                if is_interior and abs(vals[vi] - ref5[vi]) > 0.35:
                    keep[vi] = False
                elif is_interior and 0 < vi < len(vals) - 1:
                    d_prev = abs(vals[vi] - vals[vi - 1]) / max(1, int(valid[vi] - valid[vi - 1]))
                    d_next = abs(vals[vi + 1] - vals[vi]) / max(1, int(valid[vi + 1] - valid[vi]))
                    if d_prev > 0.35 and d_next > 0.35:
                        keep[vi] = False
            if int(np.sum(keep)) >= 2:
                valid = valid[keep]
                vals = vals[keep]

        # Median-filter strictly across confident frames so transient spikes never leak
        med_v = median_filter_1d(vals, 3)
        # Zero-phase [0.25, 0.50, 0.25] smoothing (2 passes -> ~14 ms FWHM, zero lag)
        if len(med_v) >= 3:
            sm_v = med_v.copy()
            for _ in range(2):
                p = np.pad(sm_v, (1, 1), mode="edge")
                sm_v = 0.25 * p[:-2] + 0.50 * p[1:-1] + 0.25 * p[2:]
        else:
            sm_v = med_v
        # Interpolate across brief interior dropouts, hold edge values across onset/tail
        curve = np.interp(np.arange(length, dtype=np.float64), valid.astype(np.float64), sm_v)

    if pb_offset_semi is not None and len(pb_offset_semi) > 0:
        f_idx = np.clip(start_f + np.arange(length), 0, len(pb_offset_semi) - 1)
        curve = curve + np.asarray(pb_offset_semi, dtype=np.float64)[f_idx]

    # Rapid-run short note sanitizer (< 120 ms): clamp PB to +-45 c & slew <= 35 c/10 ms
    if note_dur_s < 0.120:
        curve = np.clip(curve, -0.45, 0.45)
        for i in range(1, length):
            d = curve[i] - curve[i - 1]
            if d > 0.35:
                curve[i] = curve[i - 1] + 0.35
            elif d < -0.35:
                curve[i] = curve[i - 1] - 0.35
    else:
        # Legato transition edge clamp: +-80 c within +-30 ms (3 frames) of legato boundary
        edge_f = min(3, length)
        if prev_legato:
            curve[:edge_f] = np.clip(curve[:edge_f], -0.80, 0.80)
        if next_legato:
            curve[length - edge_f :] = np.clip(curve[length - edge_f :], -0.80, 0.80)

    return np.clip(curve, -MAX_BEND_SEMI, MAX_BEND_SEMI)


def semi_to_pb(delta_semi):
    clamped = float(np.clip(delta_semi, -MAX_BEND_SEMI, MAX_BEND_SEMI))
    return int(np.clip(round(8192.0 + (clamped / BEND_RANGE_SEMI) * 8192.0), 0, 16383))


def build_events(
    instrument_id,
    dur_s,
    out_wav,
    perf,
    overrides,
    seed=None,
    family=None,
    ctrl_defaults=None,
    dynamic_controls=False,
    dyn_depth=DEFAULT_DYN_DEPTH,
    latency_ms=0.0,
    lead_in_s=None,
    cc11_override=None,
    pb_offset_semi=None,
    traj_controls=None,
):
    """Build pms_bench event lines and return (script_text, stats).

    latency_ms > 0 shifts all timed performance events (`on`, `off`, `cc`, `pb`,
    time-varying `set`) earlier by latency_ms so PMS's acoustic onset aligns
    within +-2 ms of the real recording. When the first note begins earlier than
    latency_ms, an automatic lead_in_s is prepended to render_dur_s (and reported
    in stats['lead_in_s']) so trim_pms_audio() trims exact lead-in samples.
    """
    notes = perf["notes"]
    cc11 = perf["cc11"] if cc11_override is None else np.clip(np.rint(cc11_override), 0, 127).astype(int)
    cc11_hop_sec = float(perf.get("cc11_hop_sec", HOP_SEC))
    midi_f0 = perf.get("midi_f0", perf["midi_bend"])
    voiced = perf["voiced"]
    min_cmndf = perf.get("min_cmndf")
    rms_raw_db = perf.get("rms_raw_db")
    n_frames = perf["n_frames"]
    is_strings = (family or "").lower() == "strings"
    is_brass = (family or "").lower() == "brass"
    is_pre_breath_family = (family or "").lower() in ("reeds", "flutes")
    dyn_change_thresh = DYN_SINGLE_NOTE_CHANGE_THRESH if len(notes) == 1 else DYN_CHANGE_THRESH

    lat_s = max(0.0, float(latency_ms) / 1000.0)
    first_note_t = (notes[0]["start_f"] * HOP_SEC) if notes else 0.0
    if lead_in_s is None:
        if lat_s > 0.0 and notes and first_note_t < lat_s:
            lead_in_s = float(lat_s - first_note_t)
        else:
            lead_in_s = 0.0
    else:
        lead_in_s = max(0.0, float(lead_in_s))
    time_shift = lead_in_s - lat_s
    render_dur_s = float(dur_s) + lead_in_s

    def shift_t(t):
        return max(0.0, float(t) + time_shift)

    # Pre-phonation breath contour for reeds/flutes:
    # When measurable air energy (-68..-40 dBFS) precedes the first note_on by >= 100 ms,
    # arm pre_breath_armed via `0.0000 cc 11 1` and map the tracked pre-note breath to [4..55].
    pre_breath_active = False
    if is_pre_breath_family and notes and first_note_t >= 0.100:
        rms_5ms = perf.get("rms_env_5ms_db")
        if rms_5ms is not None and len(rms_5ms) > 0:
            pre_hi = min(len(cc11), len(rms_5ms), max(1, int(round((first_note_t - 0.015) / cc11_hop_sec))))
            pre_lo = min(pre_hi, int(round(0.020 / cc11_hop_sec)))
            if pre_hi > pre_lo:
                max_pre_db = float(np.max(rms_5ms[pre_lo:pre_hi]))
                floor_db = float(perf.get("floor_db", -80.0))
                if -68.0 <= max_pre_db <= -35.0 and max_pre_db >= floor_db + 10.0:
                    pre_breath_active = True
                    cc11 = np.array(cc11, dtype=int, copy=True)
                    cc11[0] = 1
                    air_thr = max(-68.0, floor_db + 8.0)
                    if cc11_override is None:
                        for fi in range(1, pre_hi):
                            db_v = float(rms_5ms[fi])
                            if db_v >= air_thr:
                                norm_b = float(np.clip((db_v - (-68.0)) / 28.0, 0.0, 1.0))
                                cc11[fi] = int(np.clip(round(4.0 + 51.0 * norm_b), 4, 55))
                            else:
                                cc11[fi] = 1
                    else:
                        for fi in range(1, pre_hi):
                            db_v = float(rms_5ms[fi])
                            if db_v >= air_thr:
                                cc11[fi] = int(np.clip(cc11[fi], 4, 55))
                            else:
                                cc11[fi] = 1

    events = []  # (time_s, priority, cmd_str)

    # Initial setup at t = 0
    for k, v in overrides.items():
        events.append((0.0, 0, f"set {k} {v:.6g}"))
    init_cc11 = int(cc11[0]) if len(cc11) else 1
    events.append((0.0, 1, f"cc 11 {init_cc11}"))
    events.append((0.0, 2, "pb 8192"))

    # Continuous CC11 curve (5 ms resolution, emitted on value change)
    last_cc = init_cc11
    for f in range(1, len(cc11)):
        t_orig = f * cc11_hop_sec
        if t_orig >= dur_s:
            break
        v = int(cc11[f])
        if v != last_cc:
            t_ev = shift_t(t_orig)
            if t_ev < render_dur_s:
                events.append((t_ev, 1, f"cc 11 {v}"))
            last_cc = v

    # Optional closed-loop time-varying control trajectories (Moonshot 2)
    traj_event_count = 0
    traj_keys = set()
    if traj_controls:
        for cid, (t_arr, v_arr) in traj_controls.items():
            traj_keys.add(cid)
            if len(t_arr) == 0:
                continue
            v0 = float(np.clip(v_arr[0], 0.0, 1.0))
            events.append((0.0, 0, f"set {cid} {v0:.4f}"))
            last_v = v0
            for t_orig, v_raw in zip(t_arr, v_arr):
                if float(t_orig) >= dur_s:
                    break
                val = float(np.clip(v_raw, 0.0, 1.0))
                if abs(val - last_v) >= 0.004:
                    t_ev = shift_t(float(t_orig))
                    if t_ev < render_dur_s:
                        events.append((t_ev, 1, f"set {cid} {val:.4f}"))
                        last_v = val
                        traj_event_count += 1

    # Optional continuous multi-control dynamic gesture modulation (20 ms hop)
    dyn_event_count = 0
    dyn_targets = []
    atk_target = None
    atk_base = 0.5
    last_atk_val = 0.5
    note_attack = None
    dyn_depth_clamped = float(np.clip(dyn_depth, 0.0, 1.0)) if dynamic_controls else 0.0

    if dynamic_controls and dyn_depth_clamped > 1e-4 and "dynamic_gestures" in perf:
        dyn = perf["dynamic_gestures"]
        avail = set(ctrl_defaults.keys()) if ctrl_defaults is not None else None
        cont_map, atk_target = dynamic_control_mapping(family, avail_controls=avail)
        cont_map = [item for item in cont_map if item[1] not in traj_keys]
        if atk_target is not None and atk_target[0] in traj_keys:
            atk_target = None
        dyn_targets = [cid for _, cid, _ in cont_map] + ([atk_target[0]] if atk_target else [])

        dyn_hop_sec = float(dyn.get("hop_sec", DYN_HOP_SEC))
        dyn_voiced = dyn["voiced"]
        n_dyn = len(dyn_voiced)

        for curve_key, cid, span in cont_map:
            curve = dyn.get(curve_key)
            if curve is None or len(curve) == 0:
                continue
            base = float(
                overrides.get(
                    cid,
                    ctrl_defaults.get(cid, 0.5) if ctrl_defaults is not None else 0.5,
                )
            )
            last_val = base
            for j in range(n_dyn):
                t_orig = j * dyn_hop_sec
                if t_orig >= dur_s:
                    break
                if not dyn_voiced[j]:
                    continue
                val = float(
                    np.clip(
                        base + dyn_depth_clamped * (float(curve[j]) - 0.5) * span,
                        0.0,
                        1.0,
                    )
                )
                if abs(val - last_val) >= dyn_change_thresh:
                    t_ev = shift_t(t_orig)
                    if t_ev < render_dur_s:
                        events.append((t_ev, 1, f"set {cid} {val:.4f}"))
                        last_val = val
                        dyn_event_count += 1

        if atk_target is not None:
            atk_cid, _atk_span = atk_target
            atk_base = float(
                overrides.get(
                    atk_cid,
                    ctrl_defaults.get(atk_cid, 0.5) if ctrl_defaults is not None else 0.5,
                )
            )
            last_atk_val = atk_base
            note_attack = dyn.get("note_attack")

    # Notes with legato detection (< 25 ms silence -> 20 ms overlap, except string
    # bow-change re-articulations where unsmoothed RMS dips >= 3.5 dB around the boundary)
    # + transition-aware latency compensation (legato finger/key changes on an already
    # oscillating resonator switch pitch faster than detached attacks from silence)
    # + clean zero-phase per-note pitch bend.
    legato_count = 0
    detached_count = 0
    bow_change_count = 0
    last_pb = 8192

    # Pass 1: classify each inter-note transition & compute per-note acoustic pitch latency
    n_notes = len(notes)
    trans_types = ["end"] * n_notes
    for idx, n in enumerate(notes):
        if idx + 1 >= n_notes:
            break
        nxt = notes[idx + 1]
        gap_s = (nxt["start_f"] - n["end_f"]) * HOP_SEC
        if gap_s < 0.025:
            if nxt["midi"] != n["midi"]:
                bow_change = False
                if is_strings and rms_raw_db is not None and len(rms_raw_db) > 0:
                    b_lo = max(n["start_f"] + 1, n["end_f"] - 2)
                    b_hi = min(
                        len(rms_raw_db),
                        max(b_lo + 1, min(nxt["end_f"] - 1, nxt["start_f"] + 3)),
                    )
                    p_lo = max(n["start_f"], n["end_f"] - 8)
                    p_hi = max(p_lo + 1, n["end_f"] - 1)
                    prev_body = rms_raw_db[p_lo:min(len(rms_raw_db), p_hi)]
                    n_lo = min(nxt["end_f"] - 1, nxt["start_f"] + 1)
                    n_hi = min(len(rms_raw_db), min(nxt["end_f"], nxt["start_f"] + 8))
                    next_body = rms_raw_db[n_lo:max(n_lo + 1, n_hi)]
                    prev_lvl = (
                        float(np.percentile(prev_body, 75))
                        if len(prev_body) > 0
                        else float(rms_raw_db[min(n["start_f"], len(rms_raw_db) - 1)])
                    )
                    next_lvl = (
                        float(np.percentile(next_body, 75))
                        if len(next_body) > 0
                        else float(rms_raw_db[min(nxt["start_f"], len(rms_raw_db) - 1)])
                    )
                    if b_hi > b_lo:
                        dip_db = float(np.min(rms_raw_db[b_lo:b_hi]))
                        if (min(prev_lvl, next_lvl) - dip_db) >= BOW_CHANGE_DIP_DB:
                            bow_change = True
                brass_retongue = False
                d_midi = nxt["midi"] - n["midi"]
                note_dur_s = (n["end_f"] - n["start_f"]) * HOP_SEC
                if is_brass and d_midi >= 2:
                    dip_max_db = 0.0
                    dip_min_db = 0.0
                    if rms_raw_db is not None and len(rms_raw_db) > 0:
                        b_lo = max(n["start_f"], n["end_f"] - 4)
                        b_hi = min(len(rms_raw_db), max(b_lo + 1, nxt["start_f"] + 2))
                        p_lo = max(n["start_f"], n["end_f"] - 8)
                        p_hi = max(p_lo + 1, n["end_f"] - 1)
                        prev_body = rms_raw_db[p_lo:min(len(rms_raw_db), p_hi)]
                        n_lo = min(nxt["end_f"] - 1, nxt["start_f"] + 1)
                        n_hi = min(len(rms_raw_db), min(nxt["end_f"], nxt["start_f"] + 8))
                        next_body = rms_raw_db[n_lo:max(n_lo + 1, n_hi)]
                        prev_lvl = (
                            float(np.percentile(prev_body, 75))
                            if len(prev_body) > 0
                            else float(rms_raw_db[min(n["start_f"], len(rms_raw_db) - 1)])
                        )
                        next_lvl = (
                            float(np.percentile(next_body, 75))
                            if len(next_body) > 0
                            else float(rms_raw_db[min(nxt["start_f"], len(rms_raw_db) - 1)])
                        )
                        if b_hi > b_lo:
                            dip_val = float(np.min(rms_raw_db[b_lo:b_hi]))
                            dip_max_db = max(prev_lvl, next_lvl) - dip_val
                            dip_min_db = min(prev_lvl, next_lvl) - dip_val
                    cm_spike = 0.0
                    if min_cmndf is not None and len(min_cmndf) > 0:
                        c_lo = max(n["start_f"], n["end_f"] - 3)
                        c_hi = min(len(min_cmndf), max(c_lo + 1, nxt["start_f"] + 3))
                        cp_lo = max(n["start_f"], n["end_f"] - 10)
                        cp_hi = max(cp_lo + 1, n["end_f"] - 2)
                        cn_lo = min(nxt["end_f"] - 1, nxt["start_f"] + 2)
                        cn_hi = min(len(min_cmndf), min(nxt["end_f"], nxt["start_f"] + 10))
                        if c_hi > c_lo:
                            cm_peak = float(np.max(min_cmndf[c_lo:c_hi]))
                            cm_prev = float(np.median(min_cmndf[cp_lo:min(len(min_cmndf), cp_hi)]))
                            cm_next = float(np.median(min_cmndf[cn_lo:max(cn_lo + 1, cn_hi)]))
                            cm_spike = cm_peak - max(cm_prev, cm_next)
                    if (d_midi >= 7 and dip_max_db >= 6.0) or (
                        note_dur_s >= 0.45 and (dip_min_db >= 2.5 or cm_spike > 0.06)
                    ):
                        brass_retongue = True
                if bow_change:
                    trans_types[idx] = "bow_change"
                elif brass_retongue:
                    trans_types[idx] = "brass_retongue"
                else:
                    trans_types[idx] = "legato"
            else:
                trans_types[idx] = "repeated"
        else:
            trans_types[idx] = "detached"

    def _string_index(m):
        if instrument_id in ("solo_violin", "violin"):
            return 0 if m < 62 else (1 if m < 69 else (2 if m < 76 else 3))
        if instrument_id == "viola":
            return 0 if m < 55 else (1 if m < 62 else (2 if m < 69 else 3))
        if instrument_id == "cello":
            return 0 if m < 43 else (1 if m < 50 else (2 if m < 57 else 3))
        return 0

    note_lat_s = []
    note_on_ev = []
    for idx, n in enumerate(notes):
        if idx == 0:
            n_lat = lat_s
        else:
            prev_t = trans_types[idx - 1]
            if prev_t == "legato":
                if is_strings:
                    same_str = _string_index(notes[idx - 1]["midi"]) == _string_index(n["midi"])
                    # Same-string finger stop switches in ~26 ms; string crossing starts a fresh string (~32 ms)
                    n_lat = min(lat_s, 0.026 if same_str else 0.032)
                else:
                    n_lat = min(lat_s, 0.022)
            elif prev_t == "bow_change":
                n_lat = min(lat_s, 0.034)
            elif prev_t == "brass_retongue":
                n_lat = min(lat_s, 0.022)
            elif prev_t == "repeated":
                n_lat = min(lat_s, 0.034 if is_strings else lat_s)
            else:
                n_lat = lat_s
        note_lat_s.append(n_lat)
        on_t = n["start_f"] * HOP_SEC
        note_on_ev.append(max(0.0, lead_in_s + on_t - n_lat))

    # Pass 2: emit note on/off, per-note articulation, and synchronized pitch bends
    for idx, n in enumerate(notes):
        on_t = n["start_f"] * HOP_SEC
        off_t = n["end_f"] * HOP_SEC
        midi = n["midi"]
        vel = n["vel"]
        on_ev = note_on_ev[idx]
        nxt_on_ev = note_on_ev[idx + 1] if (idx + 1 < n_notes) else None
        t_kind = trans_types[idx]

        if t_kind == "bow_change":
            off_ev = max(on_ev + 0.020, nxt_on_ev - BOW_CHANGE_GAP_SEC)
            detached_count += 1
            bow_change_count += 1
        elif t_kind == "brass_retongue":
            off_ev = max(on_ev + 0.020, nxt_on_ev - 0.014)
            detached_count += 1
        elif t_kind == "legato":
            if is_strings:
                # Avoid accidental 20 ms double-stop polyphony on bowed strings:
                # release old note cleanly right at the transition so violin.rs rejoins mono!
                off_ev = max(on_ev + 0.020, nxt_on_ev - 0.0005)
            else:
                off_ev = min(render_dur_s - 0.005, nxt_on_ev + 0.020)
            legato_count += 1
        elif t_kind == "repeated":
            off_ev = max(on_ev + 0.020, nxt_on_ev - 0.015)
            detached_count += 1
        else:
            if idx + 1 < n_notes:
                detached_count += 1
            off_ev = max(on_ev + 0.020, shift_t(min(dur_s - 0.002, max(on_t + 0.020, off_t))))

        off_ev = min(render_dur_s - 0.002, max(on_ev + 0.020, off_ev))

        # Per-note attack articulation (tongue / bow_catch) right before `on`
        if atk_target is not None and note_attack is not None and idx < len(note_attack):
            atk_cid, atk_span = atk_target
            atk_val = float(
                np.clip(
                    atk_base + dyn_depth_clamped * (float(note_attack[idx]) - 0.5) * atk_span,
                    0.0,
                    1.0,
                )
            )
            if abs(atk_val - last_atk_val) >= dyn_change_thresh:
                events.append((on_ev, 1, f"set {atk_cid} {atk_val:.4f}"))
                last_atk_val = atk_val
                dyn_event_count += 1

        # Per-note zero-phase smoothed pitch bend
        prev_leg = (idx > 0 and trans_types[idx - 1] in ("legato", "brass_retongue"))
        next_leg = (t_kind in ("legato", "brass_retongue"))
        bend_curve = smooth_note_bend(
            midi_f0,
            voiced,
            n["start_f"],
            n["end_f"],
            midi,
            min_cmndf=min_cmndf,
            pb_offset_semi=pb_offset_semi,
            prev_legato=prev_leg,
            next_legato=next_leg,
        )
        pb0 = semi_to_pb(bend_curve[0])
        events.append((on_ev, 2, f"pb {pb0}"))
        events.append((on_ev, 3, f"on {midi} {vel}"))
        events.append((off_ev, 4, f"off {midi}"))
        last_pb = pb0

        # Continuous 14-bit pitch bend every 10 ms strictly while this note owns pitch
        bend_end_ev = off_ev
        if nxt_on_ev is not None and nxt_on_ev < bend_end_ev:
            bend_end_ev = nxt_on_ev - 0.001

        # Continuous pitch bend responds in ~10-18 ms across all physical models
        # (much faster than full detached onset/envelope latency of 30-50 ms).
        pb_lat_s = min(lat_s, 0.016)
        hold_frames = max(0, int(round(PB_ATTACK_HOLD_SEC / HOP_SEC)))
        for rel_f in range(max(1, hold_frames), len(bend_curve)):
            t_orig = (n["start_f"] + rel_f) * HOP_SEC
            t_ev = max(0.0, lead_in_s + t_orig - pb_lat_s)
            if t_ev >= bend_end_ev:
                break
            pb = semi_to_pb(bend_curve[rel_f])
            if abs(pb - last_pb) >= 4:
                if on_ev < t_ev < render_dur_s:
                    events.append((t_ev, 5, f"pb {pb}"))
                    last_pb = pb

    events.sort(key=lambda e: (round(e[0], 6), e[1]))

    clip_hdr = f"clip {instrument_id} {render_dur_s:.4f} {out_wav}"
    if seed is not None:
        clip_hdr += f" {seed}"
    lines = [clip_hdr]
    for t, _prio, cmd in events:
        lines.append(f"{t:.4f} {cmd}")

    stats = {
        "note_count": len(notes),
        "legato_transitions": legato_count,
        "detached_transitions": detached_count,
        "bow_change_rearticulations": bow_change_count,
        "voiced_ratio": round(float(np.mean(voiced)), 4) if n_frames else 0.0,
        "latency_ms": round(float(latency_ms), 2),
        "lead_in_s": round(float(lead_in_s), 6),
        "dynamic_controls": bool(dynamic_controls),
        "dyn_depth": round(dyn_depth_clamped, 4),
        "dynamic_events": dyn_event_count,
        "dynamic_targets": dyn_targets,
        "traj_events": traj_event_count,
        "traj_targets": sorted(traj_keys),
    }
    return "\n".join(lines) + "\n", stats


def log_mel_distance_from_melgrams(M, N):
    """Log-mel spectrogram L1 distance in dB given precomputed melgrams M (real) and N (pms)."""
    n = min(len(M), len(N))
    if n == 0:
        return float("nan")
    M, N = M[:n], N[:n]
    pk = float(M.max())
    fl = pk - 65.0
    d = np.abs(np.maximum(M, fl) - np.maximum(N, fl))
    on = M.max(axis=1) > pk - 45.0
    bands = np.maximum(M, N).max(axis=0) > fl + 6.0
    if not np.any(on) or not np.any(bands):
        return float(d.mean())
    return float(d[on][:, bands].mean())


def log_mel_distance_db(real_audio, pms_audio):
    """Log-mel spectrogram L1 distance in dB (matching bench.py compare().spec)."""
    return log_mel_distance_from_melgrams(B.melgram(real_audio), B.melgram(pms_audio))


def active_mel_frame_mask(audio, threshold_db=-40.0):
    """Boolean mask aligned to bench.melgram(audio) frames where frame RMS > max_rms + threshold_db."""
    a = np.asarray(audio, dtype=np.float64)
    if a.ndim == 1:
        pwr_samp = a * a
    else:
        pwr_samp = np.mean(a * a, axis=1)
    n_mel = max(0, (len(pwr_samp) - 2048) // 480 + 1)
    if n_mel == 0:
        return np.zeros(0, dtype=bool)
    cs = np.concatenate([[0.0], np.cumsum(pwr_samp)])
    starts = 480 * np.arange(n_mel)
    frame_pwr = np.maximum((cs[starts + 2048] - cs[starts]) / 2048.0, 1e-12)
    frame_rms_db = 10.0 * np.log10(frame_pwr)
    max_rms_db = float(np.max(frame_rms_db))
    return frame_rms_db > (max_rms_db + threshold_db)


def active_log_mel_distance_from_melgrams(M, N, active_mask):
    """Log-mel spectrogram L1 distance in dB strictly over active reference frames (> max_rms - 40 dB)."""
    n = min(len(M), len(N), len(active_mask))
    if n == 0:
        return float("nan")
    M, N = M[:n], N[:n]
    mask = np.asarray(active_mask[:n], dtype=bool)
    if not np.any(mask):
        return log_mel_distance_from_melgrams(M, N)
    M_act = M[mask]
    N_act = N[mask]
    pk = float(M_act.max())
    fl = pk - 65.0
    d = np.abs(np.maximum(M_act, fl) - np.maximum(N_act, fl))
    bands = np.maximum(M_act, N_act).max(axis=0) > fl + 6.0
    if not np.any(bands):
        return float(d.mean())
    return float(d[:, bands].mean())


def active_log_mel_distance_db(real_audio, pms_audio, threshold_db=-40.0):
    """Log-mel spectrogram L1 distance in dB strictly over active reference frames (> max_rms - 40 dB)."""
    mask = active_mel_frame_mask(real_audio, threshold_db=threshold_db)
    return active_log_mel_distance_from_melgrams(B.melgram(real_audio), B.melgram(pms_audio), mask)


def select_fit_controls(controls, locked_keys):
    """Select 5-6 key physical controls available on this instrument for --fit-controls."""
    avail = {c["id"] for c in controls}
    selected = []
    for cid in TONE_FIT_CONTROLS:
        if cid in avail and cid not in locked_keys and cid not in selected:
            selected.append(cid)
            if len(selected) >= 4:
                break
    for cid in SPACE_FIT_CONTROLS:
        if cid in avail and cid not in locked_keys and cid not in selected:
            selected.append(cid)
            if len(selected) >= 6:
                break
    # Top up to 6 if fewer than 2 space controls exist
    if len(selected) < 6:
        for cid in TONE_FIT_CONTROLS:
            if cid in avail and cid not in locked_keys and cid not in selected:
                selected.append(cid)
                if len(selected) >= 6:
                    break
    return selected


def eval_control_batch(
    instrument_id,
    dur_s,
    base_event_lines,
    cand_overrides_list,
    real_len,
    real_rms_final,
    M_real,
    perf=None,
    family=None,
    ctrl_defaults=None,
    dynamic_controls=False,
    dyn_depth=DEFAULT_DYN_DEPTH,
    latency_ms=0.0,
    lead_in_s=0.0,
):
    """Render a batch of control override dicts in parallel via pms_bench and return log_mel_db list."""
    render_dur_s = float(dur_s) + max(0.0, float(lead_in_s))
    with tempfile.TemporaryDirectory(prefix="pms_fit_") as td:
        script_lines = []
        wav_paths = []
        for idx, ov in enumerate(cand_overrides_list):
            wpath = os.path.join(td, f"{idx}.wav")
            wav_paths.append(wpath)
            if dynamic_controls and perf is not None:
                cand_script, _ = build_events(
                    instrument_id,
                    dur_s,
                    wpath,
                    perf,
                    ov,
                    seed=RENDER_SEED,
                    family=family,
                    ctrl_defaults=ctrl_defaults,
                    dynamic_controls=True,
                    dyn_depth=dyn_depth,
                    latency_ms=latency_ms,
                    lead_in_s=lead_in_s,
                )
                script_lines.extend(cand_script.splitlines())
            else:
                script_lines.append(f"clip {instrument_id} {render_dur_s:.4f} {wpath} {RENDER_SEED}")
                for k, v in ov.items():
                    script_lines.append(f"0.0000 set {k} {v:.6g}")
                script_lines.extend(base_event_lines)

        env = {**os.environ, "PMS_THREADS": os.environ.get("PMS_THREADS", "8")}
        res = subprocess.run(
            [os.path.join(BIN, "pms_bench")],
            input="\n".join(script_lines) + "\n",
            text=True,
            capture_output=True,
            env=env,
        )
        if res.returncode != 0:
            raise RuntimeError(f"pms_bench batch failed:\n{res.stderr}\n{res.stdout}")

        scores = []
        for wpath in wav_paths:
            pms_raw = trim_pms_audio(load_wav_48k(wpath), real_len, lead_in_s=lead_in_s)
            pms_norm = normalize_rms(pms_raw, real_rms_final)
            scores.append(log_mel_distance_from_melgrams(M_real, B.melgram(pms_norm)))
        return scores


def fit_physical_controls(
    instrument_id,
    dur_s,
    perf,
    controls,
    initial_overrides,
    real_norm,
    real_rms_final,
    family=None,
    dynamic_controls=False,
    dyn_depth=DEFAULT_DYN_DEPTH,
    latency_ms=0.0,
):
    """2-round batched coordinate descent over 5-6 key physical controls to minimize log_mel_db."""
    ctrl_defaults = {c["id"]: c["default"] for c in controls}
    fit_keys = select_fit_controls(controls, locked_keys=set(initial_overrides.keys()))
    if not fit_keys:
        return dict(initial_overrides), {"fitted_keys": [], "baseline_log_mel_db": None, "best_log_mel_db": None}

    # Build override-free performance event body once (used in static mode)
    base_script, base_stats = build_events(
        instrument_id, dur_s, "/dev/null", perf, {}, family=family, latency_ms=latency_ms
    )
    lead_in_s = float(base_stats.get("lead_in_s", 0.0))
    base_event_lines = base_script.splitlines()[1:]

    M_real = B.melgram(real_norm)
    real_len = len(real_norm)

    best_ov = dict(initial_overrides)
    baseline_score = eval_control_batch(
        instrument_id,
        dur_s,
        base_event_lines,
        [best_ov],
        real_len,
        real_rms_final,
        M_real,
        perf=perf,
        family=family,
        ctrl_defaults=ctrl_defaults,
        dynamic_controls=dynamic_controls,
        dyn_depth=dyn_depth,
        latency_ms=latency_ms,
        lead_in_s=lead_in_s,
    )[0]
    best_score = baseline_score

    for rnd in range(2):
        for key in fit_keys:
            cur_val = best_ov.get(key, ctrl_defaults[key])
            if rnd == 0:
                raw_grid = [0.0, 0.25, 0.5, 0.75, 1.0, round(cur_val, 3)]
            else:
                raw_grid = [
                    round(float(np.clip(cur_val + d, 0.0, 1.0)), 3)
                    for d in (-0.16, -0.08, 0.0, 0.08, 0.16)
                ]
            # Deduplicate while preserving order
            grid = []
            for v in raw_grid:
                if not any(abs(v - g) < 1e-4 for g in grid):
                    grid.append(v)

            cands = []
            for v in grid:
                ov = dict(best_ov)
                ov[key] = v
                cands.append(ov)

            scores = eval_control_batch(
                instrument_id,
                dur_s,
                base_event_lines,
                cands,
                real_len,
                real_rms_final,
                M_real,
                perf=perf,
                family=family,
                ctrl_defaults=ctrl_defaults,
                dynamic_controls=dynamic_controls,
                dyn_depth=dyn_depth,
                latency_ms=latency_ms,
                lead_in_s=lead_in_s,
            )
            best_i = int(np.argmin(scores))
            if scores[best_i] < best_score - 1e-4:
                best_score = scores[best_i]
                best_ov[key] = grid[best_i]

    fit_info = {
        "fitted_keys": fit_keys,
        "baseline_log_mel_db": round(baseline_score, 3),
        "best_log_mel_db": round(best_score, 3),
        "winning_values": {k: round(best_ov.get(k, ctrl_defaults[k]), 3) for k in fit_keys},
    }
    return best_ov, fit_info


def parse_set_args(items):
    overrides = {}
    for item in items:
        if "=" not in item:
            raise ValueError(f"--set expects key=val, got: {item}")
        k, v = item.split("=", 1)
        overrides[k.strip()] = float(v.strip())
    return overrides


def main():
    p = argparse.ArgumentParser(
        description="Extract a monophonic CC0 solo performance and render a PMS duplicate."
    )
    p.add_argument("instrument_id", help="PMS instrument id from `pms-edu list`")
    p.add_argument("real_wav", help="Path to real CC0 solo WAV")
    p.add_argument("--out-dir", required=True, help="Output directory")
    p.add_argument("--start", type=float, default=0.0, help="Start time in seconds (default: 0.0)")
    p.add_argument("--dur", type=float, default=15.0, help="Duration in seconds (default: 15.0)")
    p.add_argument(
        "--set",
        dest="sets",
        nargs="+",
        action="extend",
        default=[],
        metavar="key=val",
        help="Control override(s), e.g. --set room=0.25 brassiness=0.6",
    )
    p.add_argument(
        "--fit-controls",
        action="store_true",
        help="Optimize 5-6 key physical controls via 2-round coordinate descent to minimize log_mel_db",
    )
    p.add_argument(
        "--dynamic-controls",
        action="store_true",
        help="Emit continuous 20 ms multi-control physical gesture modulation (brightness/noise/formant/attack)",
    )
    p.add_argument(
        "--dyn-depth",
        type=float,
        default=DEFAULT_DYN_DEPTH,
        help=f"Dynamic gesture modulation depth in [0.0, 1.0] (default: {DEFAULT_DYN_DEPTH})",
    )
    p.add_argument(
        "--latency-ms",
        type=float,
        default=None,
        help="Latency pre-compensation in ms (default: smart per-instrument value; 0 disables)",
    )
    p.add_argument(
        "--no-ab",
        action="store_true",
        help="Skip writing 01_real_cc0.wav and 03_ab_back_to_back.wav (save disk space)",
    )
    args = p.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    overrides = parse_set_args(args.sets)

    fam, midi_lo, midi_hi = catalog_range(args.instrument_id)
    latency_ms = (
        default_latency_ms(args.instrument_id, fam)
        if args.latency_ms is None
        else max(0.0, float(args.latency_ms))
    )
    controls = instrument_controls(args.instrument_id)
    ctrl_defaults = {c["id"]: c["default"] for c in controls}
    ctrl_by_id = {c["id"]: c for c in controls}
    for k, v in overrides.items():
        if k in ctrl_by_id:
            ctrl_by_id[k]["value"] = v
        else:
            print(f"warning: --set key '{k}' not found in `pms-edu controls {args.instrument_id}`", file=sys.stderr)

    # 1. Load and slice real WAV
    full_audio = load_wav_48k(args.real_wav)
    i0 = max(0, int(round(args.start * FS)))
    i1 = min(len(full_audio), int(round((args.start + args.dur) * FS)))
    if i1 <= i0:
        raise ValueError(f"Empty slice [{args.start}, {args.start + args.dur}] for {args.real_wav}")
    real_slice = full_audio[i0:i1]
    dur_s = len(real_slice) / FS
    mono = real_slice.mean(axis=1)

    # Normalize real excerpt upfront so --fit-controls matches the exact final reference target
    real_norm = normalize_rms(real_slice, TARGET_RMS_DBFS)
    real_rms_final = rms_db(real_norm)

    # 2. Extract monophonic performance (YIN CMNDF + adaptive noise gate + Viterbi DP + gestures)
    perf = extract_performance(mono, midi_lo, midi_hi)

    # 2b. Optional coordinate-descent physical control fitting
    fit_info = None
    if args.fit_controls:
        overrides, fit_info = fit_physical_controls(
            args.instrument_id,
            dur_s,
            perf,
            controls,
            overrides,
            real_norm,
            real_rms_final,
            family=fam,
            dynamic_controls=args.dynamic_controls,
            dyn_depth=args.dyn_depth,
            latency_ms=latency_ms,
        )
        for k, v in overrides.items():
            if k in ctrl_by_id:
                ctrl_by_id[k]["value"] = v

    # 3. Build pms_bench script and render
    real_out = os.path.join(args.out_dir, "01_real_cc0.wav")
    pms_out = os.path.join(args.out_dir, "02_pms_duplicate.wav")
    ab_out = os.path.join(args.out_dir, "03_ab_back_to_back.wav")
    events_out = os.path.join(args.out_dir, "performance.events")
    controls_out = os.path.join(args.out_dir, "controls_used.json")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        raw_pms_wav = tf.name

    try:
        # Script saved in performance.events points to 02_pms_duplicate.wav for portability,
        # while the render invocation writes to raw_pms_wav before RMS-matching to PCM16.
        script_saved, stats = build_events(
            args.instrument_id,
            dur_s,
            pms_out,
            perf,
            overrides,
            seed=RENDER_SEED,
            family=fam,
            ctrl_defaults=ctrl_defaults,
            dynamic_controls=args.dynamic_controls,
            dyn_depth=args.dyn_depth,
            latency_ms=latency_ms,
        )
        lead_in_s = float(stats.get("lead_in_s", 0.0))
        render_dur_s = dur_s + lead_in_s
        with open(events_out, "w", encoding="utf-8") as f:
            f.write(script_saved)

        script_render = script_saved.replace(
            f"clip {args.instrument_id} {render_dur_s:.4f} {pms_out}",
            f"clip {args.instrument_id} {render_dur_s:.4f} {raw_pms_wav}",
            1,
        )
        res = subprocess.run(
            [os.path.join(BIN, "pms_bench")],
            input=script_render,
            text=True,
            capture_output=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"pms_bench failed:\n{res.stderr}\n{res.stdout}")

        pms_raw = trim_pms_audio(load_wav_48k(raw_pms_wav), len(real_slice), lead_in_s=lead_in_s)
    finally:
        if os.path.exists(raw_pms_wav):
            os.unlink(raw_pms_wav)

    # 4. RMS-match PMS duplicate to normalized real excerpt
    pms_norm = normalize_rms(pms_raw, real_rms_final)
    pms_rms_final = rms_db(pms_norm)

    write_wav_pcm16(pms_out, pms_norm)
    if not args.no_ab:
        write_wav_pcm16(real_out, real_norm)
        gap = np.zeros((int(round(0.8 * FS)), 2), dtype=np.float64)
        ab_audio = np.concatenate([real_norm, gap, pms_norm], axis=0)
        write_wav_pcm16(ab_out, ab_audio)

    # 5. Score log_mel_db and active_log_mel_db distances
    M_real = B.melgram(real_norm)
    M_pms = B.melgram(pms_norm)
    mel_db = log_mel_distance_from_melgrams(M_real, M_pms)
    active_mask = active_mel_frame_mask(real_norm, threshold_db=-40.0)
    active_mel_db = active_log_mel_distance_from_melgrams(M_real, M_pms, active_mask)

    # 6. Write controls_used.json
    payload = {
        "instrument_id": args.instrument_id,
        "family": fam,
        "midi_range": [midi_lo, midi_hi],
        "real_wav": os.path.abspath(args.real_wav),
        "start_s": args.start,
        "dur_s": round(dur_s, 4),
        "latency_ms": round(latency_ms, 2),
        "lead_in_s": round(lead_in_s, 6),
        "target_rms_dbfs": TARGET_RMS_DBFS,
        "real_rms_dbfs": round(real_rms_final, 3),
        "pms_rms_dbfs": round(pms_rms_final, 3),
        "log_mel_db": round(mel_db, 3),
        "active_log_mel_db": round(active_mel_db, 3),
        "dynamic_controls": bool(args.dynamic_controls),
        "dyn_depth": round(float(np.clip(args.dyn_depth, 0.0, 1.0)), 4) if args.dynamic_controls else 0.0,
        "stats": stats,
        "tracking": {
            "gate_db": perf["gate_db"],
            "floor_db": perf["floor_db"],
            "peak_rms_db": perf["peak_rms_db"],
        },
        "overrides": overrides,
        "fit_controls": fit_info,
        "controls": {c["id"]: c["value"] for c in controls},
        "control_details": controls,
        "outputs": {
            "real_cc0": None if args.no_ab else os.path.abspath(real_out),
            "pms_duplicate": os.path.abspath(pms_out),
            "ab_back_to_back": None if args.no_ab else os.path.abspath(ab_out),
            "performance_events": os.path.abspath(events_out),
        },
    }
    with open(controls_out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")

    fit_str = ""
    if fit_info is not None:
        win_pairs = ", ".join(f"{k}={v:g}" for k, v in fit_info["winning_values"].items())
        fit_str = f" fit({fit_info['baseline_log_mel_db']:.3f}->{mel_db:.3f} dB: {win_pairs})"
    dyn_str = f" dyn(depth={stats['dyn_depth']:g}, ev={stats['dynamic_events']})" if args.dynamic_controls else ""
    print(
        f"[{args.instrument_id}] dur={dur_s:.2f}s lat={latency_ms:.1f}ms notes={stats['note_count']} "
        f"(legato={stats['legato_transitions']}, detached={stats['detached_transitions']}) "
        f"log_mel_db={mel_db:.3f} dB active_log_mel_db={active_mel_db:.3f} dB"
        f"{dyn_str}{fit_str} ref={os.path.abspath(args.real_wav)} -> {args.out_dir}"
    )


if __name__ == "__main__":
    main()
