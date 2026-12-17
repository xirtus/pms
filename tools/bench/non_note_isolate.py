#!/usr/bin/env python3
"""Three-pass non-note, resonator, and transition analyzer.

Pass 1 — Harmonic-Plus-Residual (HPR) separation & interstitial metrics:
  Separates pitched harmonic content from non-note acoustic artifacts (bow noise,
  breath, key/valve clicks, room air, release taper) using STFT soft harmonic
  masking around tracked f0(t), including residual-vs-loudness slope.
Pass 2 — Pitch-Normalized Cepstral Spectral Envelope (`spectral_envelope.json`):
  Low-time liftered real cepstrum per voiced frame to isolate the pitch-independent
  resonator transfer function, formant peaks, and loudness brightness bloom.
Pass 3 — Delta-f0 Transition Slicing (`transitions.wav`, `transitions.json`):
  Detects >= 0.6 semitone pitch boundaries (>= 120 ms spacing), measures glide
  time, amplitude dip, and residual spike, and slices 160 ms listening windows.

Zero heavy dependencies beyond numpy and stdlib.

Usage:
  non_note_isolate.py isolate <input.wav> --out-dir <DIR>
  non_note_isolate.py compare <real.wav> <pms.wav> --out-dir <DIR>
"""
import argparse
import json
import math
import os
import sys
import wave

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

N_FFT = 2048
HOP = 256
MAX_HARMONICS = 32
MIN_BW_HZ = 25.0
REL_BW = 0.025
F0_MIN = 55.0
F0_MAX = 2200.0


# ------------------------------------------------------------------ audio I/O
def load_wav(path):
    """Load mono or stereo WAV (PCM 16/24/32 or float32) -> (float64[N, ch], sr)."""
    with open(path, "rb") as f:
        b = f.read()
    i, fmt, data = 12, None, b""
    while i + 8 <= len(b):
        cid = b[i:i + 4]
        n = int.from_bytes(b[i + 4:i + 8], "little")
        if cid == b"fmt ":
            fmt = b[i + 8:i + 8 + n]
        elif cid == b"data":
            data = b[i + 8:i + 8 + n]
            break
        i += 8 + n + (n & 1)
    if fmt is None:
        raise ValueError(f"Missing fmt chunk in {path}")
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
    return a.reshape(-1, ch), sr


def save_wav(path, audio, sr):
    """Write float array (N,) or (N, ch) as 16-bit PCM WAV."""
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    arr = np.asarray(audio, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr[:, None]
    ch = arr.shape[1]
    pcm = (np.clip(arr, -1.0, 1.0) * 32767.0).astype("<i2")
    with wave.open(path, "wb") as wf:
        wf.setnchannels(ch)
        wf.setsampwidth(2)
        wf.setframerate(int(sr))
        wf.writeframes(pcm.tobytes())


# --------------------------------------------------------------- STFT / iSTFT
def hann_window(n_fft):
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n_fft, dtype=np.float64) / n_fft)


def stft_1d(x, n_fft=N_FFT, hop=HOP):
    """Centered STFT returning complex array (F, T) and original length N."""
    n_orig = len(x)
    pad = n_fft // 2
    x_pad = np.pad(x, (pad, pad + n_fft), mode="constant")
    w = hann_window(n_fft)
    n_frames = 1 + (n_orig + n_fft - 1) // hop
    frames = np.lib.stride_tricks.as_strided(
        x_pad,
        shape=(n_frames, n_fft),
        strides=(x_pad.strides[0] * hop, x_pad.strides[0]),
    )
    spec = np.fft.rfft(frames * w[None, :], axis=1).T  # (F, T)
    return spec, n_orig


def istft_1d(spec, n_orig, n_fft=N_FFT, hop=HOP):
    """Overlap-add iSTFT matching stft_1d (exact COLA reconstruction)."""
    n_frames = spec.shape[1]
    pad = n_fft // 2
    out_len = (n_frames - 1) * hop + n_fft
    w = hann_window(n_fft)
    w2 = w * w
    y = np.zeros(out_len, dtype=np.float64)
    norm = np.zeros(out_len, dtype=np.float64)
    frames = np.fft.irfft(spec.T, n=n_fft, axis=1)
    for t in range(n_frames):
        i = t * hop
        y[i:i + n_fft] += frames[t] * w
        norm[i:i + n_fft] += w2
    y /= np.maximum(norm, 1e-12)
    return y[pad:pad + n_orig]


# -------------------------------------------------------- f0 tracking & HPR
def track_f0_aligned(mono, sr, n_frames, hop=HOP, fmin=F0_MIN, fmax=F0_MAX):
    """Normalized autocorrelation f0(t) aligned to STFT frame centers.

    Uses the same autocorrelation criterion as bench.f0_track with parabolic
    peak interpolation for sub-bin harmonic accuracy up to k=32.
    Returns (f0_hz[T], voicing[T]).
    """
    n_ac = int(max(1536, min(4096, 3.2 * sr / fmin)))
    half = n_ac // 2
    nf = 1 << int(math.ceil(math.log2(2 * n_ac)))
    lo = max(2, int(sr / fmax))
    hi = min(int(sr / fmin) + 1, n_ac - 3)
    lags = np.arange(hi + 3, dtype=np.float64)
    unbiased = n_ac / (n_ac - lags)

    # Pad mono so frame t is centered at sample t * hop
    x_pad = np.pad(mono, (half, half + n_ac + hop * 2), mode="constant")
    f0 = np.zeros(n_frames, dtype=np.float64)
    strength = np.zeros(n_frames, dtype=np.float64)
    rms_db = np.full(n_frames, -120.0, dtype=np.float64)

    for t in range(n_frames):
        c = t * hop + half
        seg = x_pad[c - half:c - half + n_ac]
        seg = seg - seg.mean()
        p = float(np.mean(seg * seg))
        rms_db[t] = float(B.db(p))
        if p < 1e-10:
            continue
        r = np.fft.irfft(np.abs(np.fft.rfft(seg, nf)) ** 2)[:hi + 3]
        if r[0] < 1e-10:
            continue
        r = (r / r[0]) * unbiased
        s = r[lo:hi]
        if len(s) < 3:
            continue
        smax = float(s.max())
        if smax <= 0.0:
            continue
        good = np.flatnonzero(
            (s > 0.9 * smax) & (s >= np.roll(s, 1)) & (s >= np.roll(s, -1))
        )
        k = lo + (int(good[0]) if len(good) else int(np.argmax(s)))
        # Parabolic interpolation around lag k
        if 1 <= k < len(r) - 1:
            a, b, c_val = r[k - 1], r[k], r[k + 1]
            denom = a - 2.0 * b + c_val
            delta = 0.5 * (a - c_val) / denom if abs(denom) > 1e-12 else 0.0
            delta = float(np.clip(delta, -0.5, 0.5))
        else:
            delta = 0.0
        lag = k + delta
        if lag > 0:
            f0[t] = sr / lag
            strength[t] = float(np.clip(r[k], 0.0, 1.0))

    # Gate voicing by energy floor & autocorrelation strength
    peak_db = float(np.percentile(rms_db, 98)) if n_frames else -120.0
    energy_ok = (rms_db > max(peak_db - 55.0, -78.0))
    voiced_raw = energy_ok & (strength >= 0.40) & (f0 >= fmin) & (f0 <= fmax)

    # 3-frame median smoothing of f0 over voiced frames to suppress octave glitches
    f0_smooth = f0.copy()
    for t in range(1, n_frames - 1):
        if voiced_raw[t]:
            neigh = [f0[j] for j in (t - 1, t, t + 1) if voiced_raw[j]]
            if len(neigh) == 3:
                f0_smooth[t] = float(np.median(neigh))

    # Soft voicing weight in [0, 1] (0 on unvoiced frames, smooth ramp 0.38..0.55)
    voicing = np.where(
        energy_ok & (f0_smooth >= fmin) & (f0_smooth <= fmax),
        np.clip((strength - 0.38) / 0.17, 0.0, 1.0),
        0.0,
    )
    return f0_smooth, voicing


def build_harmonic_mask(freqs, f0_hz, voicing, sr):
    """Build smooth soft harmonic mask (F, T) around k*f0(t), k=1..32."""
    n_bins = len(freqs)
    n_frames = len(f0_hz)
    mask = np.zeros((n_bins, n_frames), dtype=np.float64)
    nyq = 0.5 * sr
    ln2 = math.log(2.0)

    for t in range(n_frames):
        v = voicing[t]
        f0 = f0_hz[t]
        if v <= 0.0 or f0 <= 0.0:
            continue
        m_col = np.zeros(n_bins, dtype=np.float64)
        for k in range(1, MAX_HARMONICS + 1):
            fk = k * f0
            if fk >= nyq:
                break
            bw = max(MIN_BW_HZ, REL_BW * fk)
            # Smooth Gaussian lobe with HWHM = bw (+/- bw at 0.5 gain)
            lo_hz = fk - 3.0 * bw
            hi_hz = fk + 3.0 * bw
            i0 = max(0, int(np.searchsorted(freqs, lo_hz)))
            i1 = min(n_bins, int(np.searchsorted(freqs, hi_hz)) + 1)
            if i1 <= i0:
                continue
            d = (freqs[i0:i1] - fk) / bw
            lobe = np.exp(-ln2 * (d * d))
            m_col[i0:i1] = np.maximum(m_col[i0:i1], lobe)
        mask[:, t] = v * m_col
    return mask


def hpr_separate(audio, sr):
    """Harmonic-Plus-Residual separation on (N, ch) audio.

    Returns (harmonic[N, ch], residual[N, ch], meta_dict).
    """
    n_orig, ch = audio.shape
    mono = audio.mean(axis=1)
    spec0, _ = stft_1d(audio[:, 0], N_FFT, HOP)
    n_bins, n_frames = spec0.shape
    freqs = np.fft.rfftfreq(N_FFT, 1.0 / sr)

    f0_hz, voicing = track_f0_aligned(mono, sr, n_frames, HOP, F0_MIN, F0_MAX)
    mask = build_harmonic_mask(freqs, f0_hz, voicing, sr)

    harm_chs = []
    res_chs = []
    spec_mag_acc = np.zeros((n_bins, n_frames), dtype=np.float64)
    res_mag_acc = np.zeros((n_bins, n_frames), dtype=np.float64)

    for c in range(ch):
        spec = spec0 if c == 0 else stft_1d(audio[:, c], N_FFT, HOP)[0]
        h_spec = spec * mask
        r_spec = spec * (1.0 - mask)
        harm_chs.append(istft_1d(h_spec, n_orig, N_FFT, HOP))
        res_chs.append(istft_1d(r_spec, n_orig, N_FFT, HOP))
        spec_mag_acc += np.abs(spec)
        res_mag_acc += np.abs(r_spec)

    harmonic = np.stack(harm_chs, axis=1)
    residual = np.stack(res_chs, axis=1)
    spec_mag = spec_mag_acc / ch
    res_mag = res_mag_acc / ch

    return harmonic, residual, {
        "freqs": freqs,
        "f0_hz": f0_hz,
        "voicing": voicing,
        "spec_mag": spec_mag,
        "res_mag": res_mag,
    }


# -------------------------------------------------------------------- metrics
def _linear_slope(x, y):
    """Ordinary least-squares slope dy/dx; returns 0.0 if degenerate."""
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if len(x) < 5:
        return 0.0
    xm = x - np.mean(x)
    denom = float(np.dot(xm, xm))
    if denom < 1e-6:
        return 0.0
    return float(np.dot(xm, y - np.mean(y)) / denom)


def frame_rms_db(audio, win=1024, hop=HOP):
    """Frame-wise stereo-averaged power envelope in dB (floored at -120 dB)."""
    pow_sig = np.mean(audio * audio, axis=1)
    if len(pow_sig) < win:
        return np.array([float(B.db(np.mean(pow_sig)))], dtype=np.float64)
    cs = np.concatenate([[0.0], np.cumsum(pow_sig)])
    idx = np.arange(0, len(pow_sig) - win + 1, hop)
    return B.db((cs[idx + win] - cs[idx]) / win)


def frame_rms_db_aligned(audio, n_frames, win=1024, hop=HOP):
    """Centered frame RMS dB aligned 1:1 to STFT frame centers (t * hop)."""
    pow_sig = np.mean(audio * audio, axis=1)
    half = win // 2
    needed = max(0, (n_frames - 1) * hop + win - half - len(pow_sig))
    padded = np.pad(pow_sig, (half, needed + half), mode="constant")
    cs = np.concatenate([[0.0], np.cumsum(padded)])
    idx = np.arange(n_frames, dtype=np.int64) * hop
    return B.db((cs[idx + win] - cs[idx]) / float(win))


def compute_metrics(orig, harmonic, residual, sr, meta):
    """Pass 1: Compute interstitial & inflection metrics."""
    # 1. residual_to_harmonic_db
    h_pow = float(np.mean(harmonic * harmonic))
    r_pow = float(np.mean(residual * residual))
    residual_to_harmonic_db = float(B.db(r_pow) - B.db(h_pow))

    # Frame envelopes (~20 ms window, ~5.33 ms hop at 48 kHz)
    win = max(256, int(round(0.020 * sr)))
    hop_s = HOP / float(sr)
    sig_env = frame_rms_db(orig, win=win, hop=HOP)
    h_env = frame_rms_db(harmonic, win=win, hop=HOP)
    r_env = frame_rms_db(residual, win=win, hop=HOP)

    # 2. interstitial_floor_db (silent/gap frames)
    active_ref = float(np.percentile(sig_env, 95)) if len(sig_env) else -120.0
    gap_thr = active_ref - 35.0
    gap_mask = sig_env < gap_thr
    if int(np.sum(gap_mask)) >= 3:
        # Power-mean RMS across gap frames
        gap_lin = 10.0 ** (sig_env[gap_mask] / 10.0)
        interstitial_floor_db = float(B.db(np.mean(gap_lin)))
    else:
        # Legato phrase with no deep silences: fall back to quietest 10%
        k_low = max(1, len(sig_env) // 10)
        low_vals = np.sort(sig_env)[:k_low]
        interstitial_floor_db = float(B.db(np.mean(10.0 ** (low_vals / 10.0))))

    # 3. taper_air_lag_ms (residual linger after harmonic drops on note releases)
    active_mask = sig_env >= (active_ref - 20.0)
    if np.any(active_mask):
        h_ref = float(np.median(h_env[active_mask]))
        r_ref = float(np.median(r_env[active_mask]))
    else:
        h_ref = float(np.percentile(h_env, 95)) if len(h_env) else -120.0
        r_ref = float(np.percentile(r_env, 95)) if len(r_env) else -120.0
    h_thr = max(h_ref - 15.0, -70.0)
    r_thr = max(r_ref - 15.0, interstitial_floor_db + 6.0, -75.0)
    # Cap r_thr so it never exceeds r_ref - 6 dB
    r_thr = min(r_thr, r_ref - 6.0)

    min_hold = max(2, int(round(0.045 / hop_s)))
    min_gap = max(2, int(round(0.025 / hop_s)))
    max_search = max(4, int(round(1.0 / hop_s)))

    above_h = h_env >= h_thr
    lags_ms = []
    n_f = len(h_env)
    t = min_hold
    while t < n_f - min_gap:
        # Detect downward crossing after sustained harmonic activity
        if above_h[t - 1] and not above_h[t]:
            if np.all(above_h[t - min_hold:t]) and not np.any(above_h[t:t + min_gap]):
                # Find next harmonic onset or search cap
                end = min(n_f, t + max_search)
                next_on = np.flatnonzero(above_h[t + min_gap:end])
                if len(next_on):
                    end = t + min_gap + int(next_on[0])
                # Measure how long residual stays above r_thr after t
                if r_env[t] >= r_thr:
                    below_r = np.flatnonzero(r_env[t:end] < r_thr)
                    linger_frames = int(below_r[0]) if len(below_r) else (end - t)
                    lags_ms.append(linger_frames * hop_s * 1000.0)
                else:
                    lags_ms.append(0.0)
                t = end
                continue
        t += 1

    taper_air_lag_ms = float(np.mean(lags_ms)) if lags_ms else 0.0

    # 4. residual_centroid_hz (magnitude-weighted spectral centroid)
    freqs = meta["freqs"]
    res_mag = meta["res_mag"]  # (F, T)
    mean_spec = np.mean(res_mag, axis=1)
    denom = float(np.sum(mean_spec))
    residual_centroid_hz = float(np.sum(freqs * mean_spec) / denom) if denom > 1e-12 else 0.0

    # 5. residual_loudness_slope (linear slope of frame residual dB vs harmonic dB over voiced frames)
    voicing = meta["voicing"]
    n_frames = len(voicing)
    h_al = frame_rms_db_aligned(harmonic, n_frames, win=win, hop=HOP)
    r_al = frame_rms_db_aligned(residual, n_frames, win=win, hop=HOP)
    v_mask = (voicing >= 0.5) & (h_al > max(active_ref - 45.0, -80.0)) & (r_al > -110.0)
    residual_loudness_slope = _linear_slope(h_al[v_mask], r_al[v_mask])

    return {
        "residual_to_harmonic_db": round(residual_to_harmonic_db, 2),
        "taper_air_lag_ms": round(taper_air_lag_ms, 2),
        "interstitial_floor_db": round(interstitial_floor_db, 2),
        "residual_centroid_hz": round(residual_centroid_hz, 1),
        "residual_loudness_slope": round(residual_loudness_slope, 3),
        "voiced_fraction": round(float(np.mean(voicing > 0.0)), 3),
        "release_count": len(lags_ms),
        "dead_digital_gap": bool(interstitial_floor_db <= -100.0),
        "sample_rate": int(sr),
        "duration_s": round(len(orig) / float(sr), 3),
    }


# -------------------------------------------- Pass 2: cepstral spectral env
def _smooth_low_time_lifter(n_fft, q_cut):
    """Symmetric raised-cosine low-time cepstral lifter cutting off at q_cut."""
    lifter = np.zeros(n_fft, dtype=np.float64)
    q_cut = max(2, min(int(q_cut), n_fft // 2 - 1))
    q_flat = max(1, int(0.75 * q_cut))
    lifter[0] = 1.0
    lifter[1:q_flat + 1] = 1.0
    if q_cut > q_flat:
        q = np.arange(q_flat + 1, q_cut, dtype=np.float64)
        taper = 0.5 * (1.0 + np.cos(np.pi * (q - q_flat) / float(q_cut - q_flat)))
        lifter[q_flat + 1:q_cut] = taper
    # Mirror to negative quefrencies to preserve even symmetry of real cepstrum
    lifter[n_fft - q_cut + 1:n_fft] = lifter[1:q_cut][::-1]
    return lifter


def compute_spectral_envelope(orig, sr, meta):
    """Pass 2: Pitch-normalized cepstral resonator transfer function E(f, t)."""
    freqs = meta["freqs"]
    f0_hz = meta["f0_hz"]
    voicing = meta["voicing"]
    spec_mag = meta["spec_mag"]  # (F, T)
    n_bins, n_frames = spec_mag.shape

    hi_max = min(12000.0, 0.49 * sr)
    band_edges = np.geomspace(125.0, hi_max, 17)
    band_centers = np.sqrt(band_edges[:-1] * band_edges[1:])

    norm_mask = (freqs >= 125.0) & (freqs <= hi_max)
    low_mask = (freqs >= 125.0) & (freqs < 800.0)
    high_mask = (freqs > 2500.0) & (freqs <= hi_max)

    win = max(256, int(round(0.020 * sr)))
    loud_db = frame_rms_db_aligned(orig, n_frames, win=win, hop=HOP)
    active_ref = float(np.percentile(loud_db, 95)) if n_frames else -120.0

    voiced_idx = np.flatnonzero((voicing >= 0.5) & (f0_hz >= F0_MIN))
    if len(voiced_idx) == 0:
        return {
            "band_centers_hz": [round(float(x), 1) for x in band_centers],
            "mean_resonator_db": [0.0] * 16,
            "formant_peaks_hz": [],
            "brightness_bloom_db_per_db": 0.0,
            "mean_tilt_db": 0.0,
            "voiced_frames_used": 0,
        }

    scale_db = 20.0 / math.log(10.0)
    lifter_cache = {}
    env_acc = np.zeros(n_bins, dtype=np.float64)
    tilt_vals = np.zeros(len(voiced_idx), dtype=np.float64)
    loud_vals = np.zeros(len(voiced_idx), dtype=np.float64)

    for k, t in enumerate(voiced_idx):
        f0 = float(f0_hz[t])
        q_cut = int(np.clip(int(0.80 * sr / max(f0, 50.0)), 8, N_FFT // 4))
        lifter = lifter_cache.get(q_cut)
        if lifter is None:
            lifter = _smooth_low_time_lifter(N_FFT, q_cut)
            lifter_cache[q_cut] = lifter
        log_mag = np.log(spec_mag[:, t] + 1e-9)
        ceps = np.fft.irfft(log_mag, n=N_FFT)
        env_db = scale_db * np.fft.rfft(ceps * lifter, n=N_FFT).real
        # Mean-center per frame over [125 Hz .. hi_max] so average isolates resonator shape
        env_norm = env_db - float(np.mean(env_db[norm_mask]))
        env_acc += env_norm
        tilt_vals[k] = float(np.mean(env_db[high_mask]) - np.mean(env_db[low_mask]))
        loud_vals[k] = float(loud_db[t])

    mean_env_full = env_acc / float(len(voiced_idx))

    # 16 log-spaced frequency bands (125 Hz .. 12 kHz)
    band_db = np.zeros(16, dtype=np.float64)
    for b in range(16):
        lo_f, hi_f = band_edges[b], band_edges[b + 1]
        in_b = (freqs >= lo_f) & (freqs < hi_f if b < 15 else freqs <= hi_f)
        if np.any(in_b):
            band_db[b] = float(np.mean(mean_env_full[in_b]))
        else:
            band_db[b] = float(np.interp(band_centers[b], freqs, mean_env_full))
    band_db -= float(np.mean(band_db))

    # Top 3 local maxima in mean resonator envelope between 200 Hz and 6000 Hz
    f_lo_i = max(1, int(np.searchsorted(freqs, 200.0)))
    f_hi_i = min(n_bins - 2, int(np.searchsorted(freqs, min(6000.0, hi_max))))
    candidates = []
    for i in range(f_lo_i, f_hi_i + 1):
        v = mean_env_full[i]
        if v > mean_env_full[i - 1] and v >= mean_env_full[i + 1]:
            a, b_val, c = mean_env_full[i - 1], v, mean_env_full[i + 1]
            denom = a - 2.0 * b_val + c
            delta = float(np.clip(0.5 * (a - c) / denom, -0.5, 0.5)) if abs(denom) > 1e-12 else 0.0
            df = freqs[1] - freqs[0]
            peak_hz = float(freqs[i] + delta * df)
            if 200.0 <= peak_hz <= 6000.0:
                candidates.append((float(b_val), peak_hz))
    candidates.sort(key=lambda x: x[0], reverse=True)
    formant_peaks_hz = []
    for _, hz in candidates:
        if all(abs(hz - prev) >= 150.0 for prev in formant_peaks_hz):
            formant_peaks_hz.append(round(hz, 1))
            if len(formant_peaks_hz) == 3:
                break

    # brightness_bloom_db_per_db: slope of (high >2.5kHz - low <800Hz) vs frame loudness dB
    valid_bloom = loud_vals > max(active_ref - 40.0, -80.0)
    brightness_bloom = _linear_slope(loud_vals[valid_bloom], tilt_vals[valid_bloom])

    return {
        "band_centers_hz": [round(float(x), 1) for x in band_centers],
        "mean_resonator_db": [round(float(x), 2) for x in band_db],
        "formant_peaks_hz": formant_peaks_hz,
        "brightness_bloom_db_per_db": round(brightness_bloom, 4),
        "mean_tilt_db": round(float(np.mean(tilt_vals)), 2),
        "voiced_frames_used": int(len(voiced_idx)),
    }


# -------------------------------------------- Pass 3: delta-f0 transitions
def slice_transitions(orig, residual, sr, meta):
    """Pass 3: Detect >= 0.6 st pitch boundaries (>= 120 ms spacing) & slice 160 ms windows."""
    n_orig, ch = orig.shape
    f0_hz = meta["f0_hz"]
    voicing = meta["voicing"]
    n_frames = len(f0_hz)
    hop_s = HOP / float(sr)

    voiced = (voicing >= 0.5) & (f0_hz >= F0_MIN)
    f0_st = np.full(n_frames, np.nan, dtype=np.float64)
    f0_st[voiced] = 12.0 * np.log2(f0_hz[voiced] / 440.0)

    # 5-frame median smoothing over valid voiced frames to suppress single-frame glitches
    f0_smooth = f0_st.copy()
    for t in range(n_frames):
        if not np.isnan(f0_st[t]):
            w = f0_st[max(0, t - 2):min(n_frames, t + 3)]
            valid = w[~np.isnan(w)]
            if len(valid) >= 3:
                f0_smooth[t] = float(np.median(valid))

    # Look-back / look-ahead pitch step across [t-70ms, t-15ms] vs [t+15ms, t+70ms]
    w_inner = max(2, int(round(0.015 / hop_s)))
    w_outer = max(w_inner + 3, int(round(0.070 / hop_s)))
    step_st = np.zeros(n_frames, dtype=np.float64)
    f_pre_arr = np.full(n_frames, np.nan, dtype=np.float64)
    f_post_arr = np.full(n_frames, np.nan, dtype=np.float64)

    for t in range(w_outer, n_frames - w_outer):
        pre = f0_smooth[t - w_outer:t - w_inner + 1]
        post = f0_smooth[t + w_inner:t + w_outer + 1]
        pre_v = pre[~np.isnan(pre)]
        post_v = post[~np.isnan(post)]
        if len(pre_v) >= 3 and len(post_v) >= 3:
            fp = float(np.median(pre_v))
            fq = float(np.median(post_v))
            f_pre_arr[t] = fp
            f_post_arr[t] = fq
            step_st[t] = fq - fp

    # Non-maximum suppression on |step_st| >= 0.6 st with >= 120 ms spacing
    min_sep = max(1, int(round(0.120 / hop_s)))
    cand = np.flatnonzero(np.abs(step_st) >= 0.6)
    order = cand[np.argsort(np.abs(step_st[cand]))[::-1]]
    selected = []
    for t_c in order:
        if all(abs(int(t_c) - prev) >= min_sep for prev in selected):
            selected.append(int(t_c))
    selected.sort()

    # Crisp ~15 ms aligned envelopes for 30 ms dip/spike measurements
    win_tr = max(256, int(round(0.015 * sr)))
    sig_env = frame_rms_db_aligned(orig, n_frames, win=win_tr, hop=HOP)
    res_env = frame_rms_db_aligned(residual, n_frames, win=win_tr, hop=HOP)

    f_refine = max(2, int(round(0.025 / hop_s)))
    f_30 = max(2, int(round(0.030 / hop_s)))
    f_35 = max(f_30 + 1, int(round(0.035 / hop_s)))
    f_80 = max(f_35 + 2, int(round(0.080 / hop_s)))

    half_s = int(round(0.080 * sr))
    slice_len = 2 * half_s
    gap_len = int(round(0.080 * sr))
    fade_n = min(half_s // 4, max(8, int(round(0.003 * sr))))
    fade_in = np.linspace(0.0, 1.0, fade_n, dtype=np.float64)[:, None]
    fade_out = fade_in[::-1]

    transitions = []
    slices = []

    for idx_i, t_peak in enumerate(selected):
        f_pre = float(f_pre_arr[t_peak])
        f_post = float(f_post_arr[t_peak])
        interval_st = f_post - f_pre
        mid_st = 0.5 * (f_pre + f_post)

        # Refine t_i to frame closest to 50% pitch midpoint within +/- 25 ms
        r0 = max(0, t_peak - f_refine)
        r1 = min(n_frames, t_peak + f_refine + 1)
        seg_r = f0_smooth[r0:r1]
        valid_r = np.flatnonzero(~np.isnan(seg_r))
        if len(valid_r):
            best_rel = valid_r[int(np.argmin(np.abs(seg_r[valid_r] - mid_st)))]
            t_i = r0 + int(best_rel)
        else:
            t_i = t_peak

        # glide_ms: time spent between 15% and 85% of the pitch step within +/- 80 ms
        g0 = max(0, t_i - f_80)
        g1 = min(n_frames, t_i + f_80 + 1)
        g_f0 = f0_smooth[g0:g1]
        valid_g = np.flatnonzero(~np.isnan(g_f0))
        glide_ms = 0.0
        if len(valid_g) >= 2 and abs(interval_st) > 1e-6:
            prog = (g_f0[valid_g] - f_pre) / interval_st
            le15 = np.flatnonzero(prog <= 0.15)
            ge85 = np.flatnonzero(prog >= 0.85)
            if len(le15) and len(ge85):
                # Last crossing <= 0.15 before the transition midpoint, first >= 0.85 after
                c_rel = t_i - g0
                le15_pre = le15[valid_g[le15] <= c_rel + f_refine]
                k15 = int(le15_pre[-1]) if len(le15_pre) else int(le15[0])
                ge85_after = ge85[ge85 > k15]
                if len(ge85_after):
                    k85 = int(ge85_after[0])
                    # Linearly interpolate exact fractional crossing frames
                    t15 = float(valid_g[k15])
                    if k15 + 1 < len(valid_g) and prog[k15 + 1] > prog[k15]:
                        frac = np.clip((0.15 - prog[k15]) / (prog[k15 + 1] - prog[k15]), 0.0, 1.0)
                        t15 += float(frac) * float(valid_g[k15 + 1] - valid_g[k15])
                    t85 = float(valid_g[k85])
                    if k85 - 1 >= 0 and prog[k85] > prog[k85 - 1]:
                        frac = np.clip((0.85 - prog[k85 - 1]) / (prog[k85] - prog[k85 - 1]), 0.0, 1.0)
                        t85 = float(valid_g[k85 - 1]) + float(frac) * float(valid_g[k85] - valid_g[k85 - 1])
                    glide_ms = max(0.0, (t85 - t15) * hop_s * 1000.0)

        # amp_dip_db & residual_spike_db inside [t_i - 30ms, t_i + 30ms] vs surrounding sustain
        in0 = max(0, t_i - f_30)
        in1 = min(n_frames, t_i + f_30 + 1)
        pre_s = sig_env[max(0, t_i - f_80):max(0, t_i - f_35)]
        post_s = sig_env[min(n_frames, t_i + f_35):min(n_frames, t_i + f_80)]
        surr_s = np.concatenate([pre_s, post_s])
        sustain_s = float(np.median(surr_s)) if len(surr_s) else float(np.median(sig_env[in0:in1]))
        amp_dip_db = float(np.min(sig_env[in0:in1]) - sustain_s)

        pre_r = res_env[max(0, t_i - f_80):max(0, t_i - f_35)]
        post_r = res_env[min(n_frames, t_i + f_35):min(n_frames, t_i + f_80)]
        surr_r = np.concatenate([pre_r, post_r])
        sustain_r = float(np.median(surr_r)) if len(surr_r) else float(np.median(res_env[in0:in1]))
        residual_spike_db = float(np.max(res_env[in0:in1]) - sustain_r)

        transitions.append({
            "index": idx_i,
            "time_s": round(t_i * hop_s, 3),
            "f0_pre_hz": round(440.0 * (2.0 ** (f_pre / 12.0)), 1),
            "f0_post_hz": round(440.0 * (2.0 ** (f_post / 12.0)), 1),
            "interval_st": round(interval_st, 2),
            "glide_ms": round(glide_ms, 2),
            "amp_dip_db": round(amp_dip_db, 2),
            "residual_spike_db": round(residual_spike_db, 2),
        })

        # Slice 160 ms audio window [t_i - 80ms, t_i + 80ms]
        c_samp = int(round(t_i * HOP))
        s0 = c_samp - half_s
        s1 = s0 + slice_len
        buf = np.zeros((slice_len, ch), dtype=np.float64)
        src0 = max(0, s0)
        src1 = min(n_orig, s1)
        if src1 > src0:
            buf[src0 - s0:src1 - s0] = orig[src0:src1]
        buf[:fade_n] *= fade_in
        buf[-fade_n:] *= fade_out
        slices.append(buf)

    if slices:
        gap = np.zeros((gap_len, ch), dtype=np.float64)
        parts = []
        for idx_i, sl in enumerate(slices):
            if idx_i > 0:
                parts.append(gap)
            parts.append(sl)
        transitions_audio = np.concatenate(parts, axis=0)
        med_abs_int = float(np.median([abs(x["interval_st"]) for x in transitions]))
        med_glide = float(np.median([x["glide_ms"] for x in transitions]))
        med_dip = float(np.median([x["amp_dip_db"] for x in transitions]))
        med_spike = float(np.median([x["residual_spike_db"] for x in transitions]))
    else:
        transitions_audio = np.zeros((max(1, int(round(0.100 * sr))), ch), dtype=np.float64)
        med_abs_int = 0.0
        med_glide = 0.0
        med_dip = 0.0
        med_spike = 0.0

    summary = {
        "transition_count": len(transitions),
        "median_abs_interval_st": round(med_abs_int, 2),
        "median_glide_ms": round(med_glide, 2),
        "median_amp_dip_db": round(med_dip, 2),
        "median_residual_spike_db": round(med_spike, 2),
        "window_ms": 160.0,
        "gap_ms": 80.0,
        "transitions": transitions,
    }
    return transitions_audio, summary


# ------------------------------------------------------------------------ CLI
def cmd_isolate(args):
    audio, sr = load_wav(args.input)
    harmonic, residual, meta = hpr_separate(audio, sr)
    metrics = compute_metrics(audio, harmonic, residual, sr, meta)
    spec_env = compute_spectral_envelope(audio, sr, meta)
    tr_audio, tr_info = slice_transitions(audio, residual, sr, meta)

    os.makedirs(args.out_dir, exist_ok=True)
    save_wav(os.path.join(args.out_dir, "harmonic.wav"), harmonic, sr)
    save_wav(os.path.join(args.out_dir, "non_note_residual.wav"), residual, sr)
    save_wav(os.path.join(args.out_dir, "transitions.wav"), tr_audio, sr)

    with open(os.path.join(args.out_dir, "non_note_metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)
    with open(os.path.join(args.out_dir, "spectral_envelope.json"), "w") as f:
        json.dump(spec_env, f, indent=2)
    with open(os.path.join(args.out_dir, "transitions.json"), "w") as f:
        json.dump(tr_info, f, indent=2)

    gap_note = "  [DEAD DIGITAL GAP]" if metrics["dead_digital_gap"] else ""
    print(f"Input: {args.input} ({metrics['duration_s']:.3f}s @ {sr} Hz, voiced={metrics['voiced_fraction']:.1%})")
    print("Pass 1 — HPR Residual:")
    print(f"  residual_to_harmonic_db    : {metrics['residual_to_harmonic_db']:+7.2f} dB")
    print(f"  taper_air_lag_ms           : {metrics['taper_air_lag_ms']:7.2f} ms  ({metrics['release_count']} releases)")
    print(f"  interstitial_floor_db      : {metrics['interstitial_floor_db']:7.2f} dB{gap_note}")
    print(f"  residual_centroid_hz       : {metrics['residual_centroid_hz']:7.1f} Hz")
    print(f"  residual_loudness_slope    : {metrics['residual_loudness_slope']:+7.3f} dB/dB")
    print("Pass 2 — Cepstral Resonator Envelope:")
    print(f"  formant_peaks_hz           : {spec_env['formant_peaks_hz']}")
    print(f"  brightness_bloom_db_per_db : {spec_env['brightness_bloom_db_per_db']:+7.4f} dB/dB")
    print("Pass 3 — Delta-f0 Transitions:")
    print(f"  transition_count           : {tr_info['transition_count']}")
    print(f"  median_glide_ms            : {tr_info['median_glide_ms']:7.2f} ms")
    print(f"  median_amp_dip_db          : {tr_info['median_amp_dip_db']:+7.2f} dB")
    print(f"  median_residual_spike_db   : {tr_info['median_residual_spike_db']:+7.2f} dB")
    print(
        f"Wrote: {args.out_dir}/{{harmonic.wav,non_note_residual.wav,non_note_metrics.json,"
        "spectral_envelope.json,transitions.wav,transitions.json}"
    )


def cmd_compare(args):
    real_a, real_sr = load_wav(args.real)
    pms_a, pms_sr = load_wav(args.pms)

    real_h, real_r, real_meta = hpr_separate(real_a, real_sr)
    pms_h, pms_r, pms_meta = hpr_separate(pms_a, pms_sr)

    real_m = compute_metrics(real_a, real_h, real_r, real_sr, real_meta)
    pms_m = compute_metrics(pms_a, pms_h, pms_r, pms_sr, pms_meta)

    real_env = compute_spectral_envelope(real_a, real_sr, real_meta)
    pms_env = compute_spectral_envelope(pms_a, pms_sr, pms_meta)
    if real_env["voiced_frames_used"] > 0 and pms_env["voiced_frames_used"] > 0:
        resonator_l1_db = round(
            float(np.mean(np.abs(
                np.asarray(pms_env["mean_resonator_db"], dtype=np.float64)
                - np.asarray(real_env["mean_resonator_db"], dtype=np.float64)
            ))),
            2,
        )
    else:
        resonator_l1_db = 0.0

    real_tr_wav, real_tr = slice_transitions(real_a, real_r, real_sr, real_meta)
    pms_tr_wav, pms_tr = slice_transitions(pms_a, pms_r, pms_sr, pms_meta)

    # Merge Pass 2 & Pass 3 scalar metrics into real_m / pms_m for unified table & JSON
    for m, env, tr in ((real_m, real_env, real_tr), (pms_m, pms_env, pms_tr)):
        m["brightness_bloom_db_per_db"] = env["brightness_bloom_db_per_db"]
        m["formant_peaks_hz"] = env["formant_peaks_hz"]
        m["transition_count"] = tr["transition_count"]
        m["median_glide_ms"] = tr["median_glide_ms"]
        m["median_amp_dip_db"] = tr["median_amp_dip_db"]
        m["median_residual_spike_db"] = tr["median_residual_spike_db"]

    keys = (
        ("residual_to_harmonic_db", "dB", ".2f"),
        ("taper_air_lag_ms", "ms", ".2f"),
        ("interstitial_floor_db", "dB", ".2f"),
        ("residual_centroid_hz", "Hz", ".1f"),
        ("residual_loudness_slope", "dB/dB", ".3f"),
        ("brightness_bloom_db_per_db", "dB/dB", ".4f"),
        ("transition_count", "count", ".0f"),
        ("median_glide_ms", "ms", ".2f"),
        ("median_amp_dip_db", "dB", ".2f"),
        ("median_residual_spike_db", "dB", ".2f"),
    )
    delta = {k: round(pms_m[k] - real_m[k], 4 if fmt == ".4f" else 3 if fmt == ".3f" else 2) for k, _, fmt in keys}
    delta["resonator_l1_db"] = resonator_l1_db

    os.makedirs(args.out_dir, exist_ok=True)
    save_wav(os.path.join(args.out_dir, "real_residual.wav"), real_r, real_sr)
    save_wav(os.path.join(args.out_dir, "pms_residual.wav"), pms_r, pms_sr)
    save_wav(os.path.join(args.out_dir, "real_harmonic.wav"), real_h, real_sr)
    save_wav(os.path.join(args.out_dir, "pms_harmonic.wav"), pms_h, pms_sr)
    save_wav(os.path.join(args.out_dir, "real_transitions.wav"), real_tr_wav, real_sr)
    save_wav(os.path.join(args.out_dir, "pms_transitions.wav"), pms_tr_wav, pms_sr)

    payload = {
        "real_path": args.real,
        "pms_path": args.pms,
        "real": real_m,
        "pms": pms_m,
        "resonator_l1_db": resonator_l1_db,
        "delta_pms_minus_real": delta,
        "spectral_envelope": {
            "real": real_env,
            "pms": pms_env,
            "resonator_l1_db": resonator_l1_db,
        },
        "transitions": {
            "real": real_tr,
            "pms": pms_tr,
        },
    }
    with open(os.path.join(args.out_dir, "non_note_metrics.json"), "w") as f:
        json.dump(payload, f, indent=2)

    print(f"{'metric':28}{'real':>12}{'pms':>12}{'delta':>12}  unit")
    print("-" * 72)
    for k, unit, fmt in keys:
        r_str = format(real_m[k], f"12{fmt}")
        p_str = format(pms_m[k], f"12{fmt}")
        d_str = format(delta[k], f"+12{fmt}")
        print(f"{k:28}{r_str}{p_str}{d_str}  {unit}")
    print(f"{'resonator_l1_db':28}{'':>12}{'':>12}{resonator_l1_db:12.2f}  dB")
    print("-" * 72)
    print(f"  voiced_fraction : real={real_m['voiced_fraction']:.1%}  pms={pms_m['voiced_fraction']:.1%}")
    print(f"  release_count   : real={real_m['release_count']}  pms={pms_m['release_count']}")
    print(f"  formants_hz     : real={real_env['formant_peaks_hz']}  pms={pms_env['formant_peaks_hz']}")
    if pms_m["dead_digital_gap"]:
        print("  FLAG: PMS track has dead digital gaps (interstitial_floor_db <= -100 dB)")
    print(
        f"Wrote: {args.out_dir}/{{real_residual.wav,pms_residual.wav,real_transitions.wav,"
        "pms_transitions.wav,non_note_metrics.json}"
    )


def main():
    p = argparse.ArgumentParser(description="Three-pass HPR non-note, cepstral resonator, and transition analyzer")
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("isolate", help="Run Pass 1/2/3 analysis & isolate tracks from one WAV")
    pi.add_argument("input", help="Input WAV file")
    pi.add_argument("--out-dir", required=True, help="Output directory")
    pi.set_defaults(func=cmd_isolate)

    pc = sub.add_parser("compare", help="Compare Pass 1/2/3 metrics & tracks of real vs PMS WAVs")
    pc.add_argument("real", help="Reference/real WAV file")
    pc.add_argument("pms", help="PMS-rendered WAV file")
    pc.add_argument("--out-dir", required=True, help="Output directory")
    pc.set_defaults(func=cmd_compare)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
