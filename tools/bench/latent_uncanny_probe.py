#!/usr/bin/env python3
"""DeFormer Moonshot 14: Clean-Room Timbre-Confusion Probe & Fréchet Timbre Distance (FTD).

Strictly MIT/Apache-2.0 clean-room Python + NumPy/SciPy (zero CC BY-NC weights/code,
zero network downloads). Extracts a rich 205-dim multi-resolution acoustic timbre
embedding per active analysis window:
  - 48-band loudness-normalized log-mel (mean + |delta| mean)
  - 20 MFCCs (mean, std) + 13 |delta MFCC|
  - Pitch-normalized H1..H12 relative harmonic ratios (mean, std)
  - Odd / even harmonic balance (overall & upper partials, mean, std)
  - 3-band spectral flatness (200-1k, 1k-4k, 4k-12k Hz; mean, std)
  - Spectral centroid, bandwidth, rolloff (85%/95%), spectral flux (mean, std)
  - Inter-harmonic valley-to-peak ratio (all, H1-H4, H5-H12; mean, std)
  - Attack-slope & envelope micro-stats (onset slope p90/max, crest, kurtosis, rising flux, ZCR)

Trains a class-balanced L2-regularized multinomial logistic probe (and optional
1-hidden-layer L2-regularized MLP) strictly on the clean CC0/Iowa/VSCO-2-CE corpus
in ref/cc0_solos/ (7 classes: trumpet, alto_sax, tenor_sax, violin, cello, flute,
clarinet), validates via temporal-block stratified 5-fold CV, then evaluates all
Wave 3 out/pms_demos/*/02_pms_duplicate.wav renders (or user-specified WAVs) to
produce an Automated Uncanny Confusion Matrix + Fréchet Timbre Distance (FTD).

Usage:
  uv run --with numpy --with scipy python3 tools/bench/latent_uncanny_probe.py
  uv run --with numpy --with scipy python3 tools/bench/latent_uncanny_probe.py [demo_or_wav ...] [--model logreg|mlp] [--json OUT.json] [-v]
"""
import argparse
import json
import math
import os
import sys
import numpy as np
from scipy.fft import dct
from scipy.linalg import sqrtm
from scipy.optimize import minimize

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B
import duplicate_cc0_solo as D

FS = B.FS  # 48000
NM = B.NM  # 48 mel bands

CLASSES = (
    "trumpet",
    "alto_sax",
    "tenor_sax",
    "violin",
    "cello",
    "flute",
    "clarinet",
)
CLASS_TO_IDX = {c: i for i, c in enumerate(CLASSES)}

DEMO_TRUE_CLASS = {
    "trumpet_iowa_a4": "trumpet",
    "trumpet_jazz": "trumpet",
    "trumpet_taps": "trumpet",
    "tenor_sax_jazz": "tenor_sax",
    "alto_sax_iowa_a4": "alto_sax",
    "violin_bach": "violin",
}

FLAGSHIP_DEMOS = (
    "trumpet_iowa_a4",
    "trumpet_jazz",
    "trumpet_taps",
    "tenor_sax_jazz",
    "alto_sax_iowa_a4",
    "violin_bach",
)

# Pitch bounds per class for fast harmonic tracking (Hz)
CLASS_F0_BOUNDS = {
    "trumpet": (150.0, 1200.0),
    "alto_sax": (125.0, 1000.0),
    "tenor_sax": (95.0, 800.0),
    "violin": (185.0, 2600.0),
    "cello": (60.0, 850.0),
    "flute": (240.0, 2400.0),
    "clarinet": (110.0, 1800.0),
}

# Precomputed FFT/mel helpers
_WIN = 2048
_NFFT = 4096
_HOP = 960  # 20 ms hop at 48 kHz for fast rich extraction
_HANN = np.hanning(_WIN).astype(np.float64)
_FREQS = np.fft.rfftfreq(_NFFT, 1.0 / FS)
_DF = FS / float(_NFFT)

_BAND_LO = (_FREQS >= 200.0) & (_FREQS < 1000.0)
_BAND_MID = (_FREQS >= 1000.0) & (_FREQS < 4000.0)
_BAND_HI = (_FREQS >= 4000.0) & (_FREQS < 12000.0)
_SPEC_MASK = (_FREQS >= 50.0) & (_FREQS <= 16000.0)
_SPEC_FREQS = _FREQS[_SPEC_MASK]


def build_feature_names():
    names = []
    names.extend([f"mel_mean_{i:02d}" for i in range(NM)])
    names.extend([f"mel_dabs_{i:02d}" for i in range(NM)])
    names.extend([f"mfcc_mean_{i:02d}" for i in range(1, 21)])
    names.extend([f"mfcc_std_{i:02d}" for i in range(1, 21)])
    names.extend([f"mfcc_dabs_{i:02d}" for i in range(1, 14)])
    names.extend([f"harm_rel_mean_H{h}" for h in range(1, 13)])
    names.extend([f"harm_rel_std_H{h}" for h in range(1, 13)])
    names.extend([
        "odd_even_all_mean", "odd_even_all_std",
        "odd_even_upper_mean", "odd_even_upper_std",
        "sfm_lo_mean", "sfm_lo_std",
        "sfm_mid_mean", "sfm_mid_std",
        "sfm_hi_mean", "sfm_hi_std",
        "log_centroid_mean", "log_centroid_std",
        "log_bw_mean", "log_bw_std",
        "log_rolloff85_mean", "log_rolloff85_std",
        "log_rolloff95_mean", "log_rolloff95_std",
        "spec_flux_mean", "spec_flux_std",
        "valley_all_mean", "valley_all_std",
        "valley_lo_mean", "valley_lo_std",
        "valley_hi_mean", "valley_hi_std",
        "atk_slope_p90", "atk_slope_max",
        "crest_db", "kurtosis",
        "rise_hi_flux_ratio", "zcr_mean",
    ])
    return names


FEATURE_NAMES = build_feature_names()


def discover_corpus(corpus_root):
    """Map every WAV under ref/cc0_solos/ strictly to one of the 7 real instrument classes."""
    entries = []
    for root, _, files in sorted(os.walk(corpus_root)):
        for fn in sorted(files):
            if not fn.lower().endswith(".wav"):
                continue
            path = os.path.join(root, fn)
            rel = os.path.relpath(path, corpus_root).replace("\\", "/")
            low = rel.lower()
            label = None
            if "/trumpet/" in f"/{low}":
                label = "trumpet"
            elif "/alto_sax/" in f"/{low}":
                label = "alto_sax"
            elif "tenor_sax" in low:
                label = "tenor_sax"
            elif low == "continuous/sax/sax_solo_dry.wav":
                # Verified Db3-Ab5 concert range (MIDI 49-80): dry solo alto sax
                label = "alto_sax"
            elif "/violin/" in f"/{low}":
                label = "violin"
            elif "/cello/" in f"/{low}":
                label = "cello"
            elif "/flute/" in f"/{low}":
                label = "flute"
            elif "/clarinet/" in f"/{low}":
                label = "clarinet"
            if label is not None:
                entries.append((label, path, rel))
    return entries


def _fast_f0_autocorr(frames, fmin=60.0, fmax=2200.0):
    """Vectorized normalized autocorrelation f0 estimator per 2048-sample frame."""
    n_f, W = frames.shape
    nf = 4096
    x = frames - frames.mean(axis=1, keepdims=True)
    energy = np.sum(x * x, axis=1)
    X = np.fft.rfft(x, n=nf, axis=1)
    acf = np.fft.irfft(X.real * X.real + X.imag * X.imag, n=nf, axis=1)
    lag_lo = max(4, int(math.floor(FS / fmax)))
    lag_hi = min(W - 4, int(math.ceil(FS / fmin)) + 1)
    lags = np.arange(lag_lo, lag_hi, dtype=np.float64)
    norm_scale = W / (W - lags)

    f0s = np.zeros(n_f, dtype=np.float64)
    strengths = np.zeros(n_f, dtype=np.float64)

    for i in range(n_f):
        e0 = float(energy[i])
        if e0 < 1e-8:
            continue
        r = (acf[i, lag_lo:lag_hi] / e0) * norm_scale
        if len(r) < 3:
            continue
        rmax = float(np.max(r))
        if rmax < 0.35:
            continue
        # First strong local peak (>= 0.88 * rmax) avoids octave-down errors
        mid = r[1:-1]
        is_pk = (mid >= r[:-2]) & (mid >= r[2:]) & (mid >= 0.88 * rmax)
        pks = np.flatnonzero(is_pk)
        if len(pks) > 0:
            k_rel = int(pks[0]) + 1
        else:
            k_rel = int(np.argmax(r))
        # Parabolic lag refinement
        if 1 <= k_rel < len(r) - 1:
            y0, y1, y2 = float(r[k_rel - 1]), float(r[k_rel]), float(r[k_rel + 1])
            den = y0 - 2.0 * y1 + y2
            delta = float(np.clip(0.5 * (y0 - y2) / den, -0.5, 0.5)) if abs(den) > 1e-12 else 0.0
        else:
            delta = 0.0
        lag = lag_lo + k_rel + delta
        f0s[i] = FS / max(lag, 1.0)
        strengths[i] = float(r[k_rel])
    return f0s, strengths


def extract_window_embedding(mono_seg, fmin=60.0, fmax=2200.0):
    """Extract the 205-dim multi-resolution acoustic timbre embedding from a mono segment."""
    if len(mono_seg) < _WIN + 2 * _HOP:
        return None
    rms_seg = float(np.sqrt(np.mean(mono_seg * mono_seg) + 1e-16))
    if rms_seg < 1e-4:
        return None
    # Normalize window to -18 dBFS so embedding is strictly loudness-invariant
    target_rms = 10.0 ** (-18.0 / 20.0)
    x = mono_seg * (target_rms / rms_seg)

    # Frame matrix (T, 2048) at 20 ms hop
    n_frames = (len(x) - _WIN) // _HOP + 1
    if n_frames < 5:
        return None
    idx = np.arange(_WIN)[None, :] + _HOP * np.arange(n_frames)[:, None]
    frames = x[idx]
    frame_rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-16)
    frame_db = 20.0 * np.log10(frame_rms)
    active = frame_db > (float(np.max(frame_db)) - 30.0)
    if int(np.sum(active)) < 4:
        return None

    # 1. Exact 48-band log-mel (using bench.MEL on 2048-pt FFT, then loudness-normalized)
    w_frames = frames * _HANN[None, :]
    spec2048 = np.abs(np.fft.rfft(w_frames, axis=1)) ** 2
    mel_lin = spec2048 @ B.MEL.T / (_WIN * _WIN / 16.0)
    mel_db = B.db(mel_lin)
    mel_act = mel_db[active]
    # Remove per-window mean mel level (retains full spectral shape & formant contour)
    mel_norm = mel_act - float(np.mean(mel_act))
    mel_mean = np.mean(mel_norm, axis=0)  # (48,)
    if len(mel_act) >= 2:
        mel_dabs = np.mean(np.abs(np.diff(mel_act, axis=0)), axis=0)  # (48,)
    else:
        mel_dabs = np.zeros(NM, dtype=np.float64)

    # 2. MFCCs (DCT-II of active log-mel, c1..c20)
    mfcc_all = dct(mel_act, type=2, axis=1, norm="ortho")[:, 1:21]  # (T_act, 20)
    mfcc_mean = np.mean(mfcc_all, axis=0)
    mfcc_std = np.std(mfcc_all, axis=0)
    if len(mfcc_all) >= 2:
        mfcc_dabs = np.mean(np.abs(np.diff(mfcc_all[:, :13], axis=0)), axis=0)
    else:
        mfcc_dabs = np.zeros(13, dtype=np.float64)

    # 3. High-res 4096-pt power spectrum for harmonics, flatness, centroid/rolloff/flux, valleys
    act_frames = frames[active]
    act_w = w_frames[active]
    mag4k = np.abs(np.fft.rfft(act_w, n=_NFFT, axis=1))
    P4k = mag4k * mag4k

    # Pitch tracking on active frames
    f0s, strg = _fast_f0_autocorr(act_frames, fmin=fmin, fmax=fmax)
    voiced_idx = np.flatnonzero((f0s >= fmin) & (strg >= 0.45))

    harm_rows = []
    odd_even_all = []
    odd_even_up = []
    val_all, val_lo, val_hi = [], [], []

    for fi in voiced_idx:
        f0 = float(f0s[fi])
        P = P4k[fi]
        bw = max(1, int(round(min(0.22 * f0, max(16.0, 0.14 * f0)) / _DF)))
        h_pow = np.full(12, 1e-14, dtype=np.float64)
        v_pow = np.full(11, 1e-14, dtype=np.float64)
        max_h = min(12, int((0.46 * FS) / f0))
        if max_h < 4:
            continue
        for h in range(1, max_h + 1):
            kc = int(round(h * f0 / _DF))
            lo, hi = max(1, kc - bw), min(len(P), kc + bw + 1)
            h_pow[h - 1] = max(float(P[lo:hi].sum()), 1e-14)
        for h in range(1, min(12, max_h)):
            kv = int(round((h + 0.5) * f0 / _DF))
            vbw = max(1, int(round(min(0.18 * f0, max(12.0, 0.12 * f0)) / _DF)))
            lo, hi = max(1, kv - vbw), min(len(P), kv + vbw + 1)
            v_pow[h - 1] = max(float(P[lo:hi].sum()), 1e-14)

        h_tot = float(np.sum(h_pow[:max_h]))
        h_rel = 10.0 * np.log10(np.maximum(h_pow, 1e-14) / max(h_tot, 1e-14))
        harm_rows.append(h_rel)

        odd_p = float(np.sum(h_pow[0:max_h:2]))
        even_p = float(np.sum(h_pow[1:max_h:2]))
        odd_even_all.append(10.0 * math.log10(max(odd_p, 1e-14) / max(even_p, 1e-14)))
        odd_up = float(np.sum(h_pow[2:min(max_h, 10):2]))
        even_up = float(np.sum(h_pow[1:min(max_h, 10):2]))
        odd_even_up.append(10.0 * math.log10(max(odd_up, 1e-14) / max(even_up, 1e-14)))

        n_v = max(1, min(11, max_h - 1))
        val_all.append(10.0 * math.log10(max(float(np.sum(v_pow[:n_v])), 1e-14) / max(h_tot, 1e-14)))
        n_vlo = min(4, n_v)
        val_lo.append(10.0 * math.log10(max(float(np.sum(v_pow[:n_vlo])), 1e-14) / max(float(np.sum(h_pow[:min(4, max_h)])), 1e-14)))
        if max_h >= 6 and n_v >= 5:
            val_hi.append(10.0 * math.log10(max(float(np.sum(v_pow[4:n_v])), 1e-14) / max(float(np.sum(h_pow[4:max_h])), 1e-14)))

    if len(harm_rows) < 2:
        return None
    H_mat = np.asarray(harm_rows, dtype=np.float64)
    harm_mean = np.mean(H_mat, axis=0)
    harm_std = np.std(H_mat, axis=0)

    def ms(arr):
        if not arr:
            return 0.0, 0.0
        a = np.asarray(arr, dtype=np.float64)
        return float(np.mean(a)), float(np.std(a))

    oe_all_m, oe_all_s = ms(odd_even_all)
    oe_up_m, oe_up_s = ms(odd_even_up)
    v_all_m, v_all_s = ms(val_all)
    v_lo_m, v_lo_s = ms(val_lo)
    v_hi_m, v_hi_s = ms(val_hi)

    # 4. Spectral flatness (log-SFM in dB for nicer Gaussian geometry) across 3 bands
    def band_sfm(mask):
        Pb = np.maximum(P4k[:, mask], 1e-16)
        geo = np.exp(np.mean(np.log(Pb), axis=1))
        ari = np.mean(Pb, axis=1)
        sfm_db = 10.0 * np.log10(np.maximum(geo / np.maximum(ari, 1e-16), 1e-8))
        return float(np.mean(sfm_db)), float(np.std(sfm_db))

    sfm_lo_m, sfm_lo_s = band_sfm(_BAND_LO)
    sfm_mid_m, sfm_mid_s = band_sfm(_BAND_MID)
    sfm_hi_m, sfm_hi_s = band_sfm(_BAND_HI)

    # 5. Spectral centroid, bandwidth, rolloff 85/95, spectral flux
    Ps = np.maximum(P4k[:, _SPEC_MASK], 1e-16)
    Ps_sum = np.sum(Ps, axis=1, keepdims=True)
    Ps_norm = Ps / Ps_sum
    cent = np.sum(Ps_norm * _SPEC_FREQS[None, :], axis=1)
    bw = np.sqrt(np.maximum(np.sum(Ps_norm * ((_SPEC_FREQS[None, :] - cent[:, None]) ** 2), axis=1), 1.0))
    cdf = np.cumsum(Ps_norm, axis=1)
    r85_idx = np.argmax(cdf >= 0.85, axis=1)
    r95_idx = np.argmax(cdf >= 0.95, axis=1)
    r85 = _SPEC_FREQS[r85_idx]
    r95 = _SPEC_FREQS[r95_idx]

    log_cent = np.log2(np.maximum(cent, 30.0))
    log_bw = np.log2(np.maximum(bw, 10.0))
    log_r85 = np.log2(np.maximum(r85, 30.0))
    log_r95 = np.log2(np.maximum(r95, 30.0))

    # Normalized spectral flux across all frames in window (using full sequence for temporal continuity)
    mag_all = np.abs(np.fft.rfft(w_frames, n=_NFFT, axis=1))[:, _SPEC_MASK]
    mag_l2 = np.sqrt(np.sum(mag_all * mag_all, axis=1, keepdims=True)) + 1e-12
    mag_u = mag_all / mag_l2
    flux_seq = np.sqrt(np.sum(np.maximum(0.0, mag_u[1:] - mag_u[:-1]) ** 2, axis=1))
    act_pair = active[1:] | active[:-1]
    flux_act = flux_seq[act_pair] if np.any(act_pair) else flux_seq

    # 6. Attack-slope & envelope micro-stats (10 ms hop RMS inside window)
    hop10 = 480
    n10 = (len(x) - 960) // hop10 + 1
    if n10 >= 4:
        cs = np.concatenate([[0.0], np.cumsum(x * x, dtype=np.float64)])
        s10 = np.arange(n10) * hop10
        r10 = 10.0 * np.log10(np.maximum((cs[s10 + 960] - cs[s10]) / 960.0, 1e-12))
        dr10 = np.diff(r10)
        pos_dr = dr10[dr10 > 0.0]
        atk_slope_p90 = float(np.percentile(pos_dr, 90)) if len(pos_dr) else 0.0
        atk_slope_max = float(np.max(pos_dr)) if len(pos_dr) else 0.0
    else:
        atk_slope_p90 = 0.0
        atk_slope_max = 0.0

    # Crest factor & kurtosis on active waveform
    act_cat = act_frames.reshape(-1)
    rms_act = float(np.sqrt(np.mean(act_cat * act_cat) + 1e-16))
    pk_act = float(np.max(np.abs(act_cat)))
    crest_db = 20.0 * math.log10(max(pk_act, 1e-8) / max(rms_act, 1e-8))
    std_act = float(np.std(act_cat)) + 1e-12
    kurt = float(np.mean(((act_cat - np.mean(act_cat)) / std_act) ** 4) - 3.0)
    kurt = float(np.clip(kurt, -3.0, 20.0))

    # High-to-low spectral flux ratio during rising frames
    d_fdb = np.diff(frame_db)
    rise = d_fdb > 1.0
    hi_mask_s = _SPEC_FREQS >= 2000.0
    if np.any(rise):
        df_pos = np.maximum(0.0, mag_u[1:] - mag_u[:-1])[rise]
        hi_e = float(np.mean(np.sum(df_pos[:, hi_mask_s] ** 2, axis=1)))
        lo_e = float(np.mean(np.sum(df_pos[:, ~hi_mask_s] ** 2, axis=1)))
        rise_hi_ratio = 10.0 * math.log10(max(hi_e, 1e-12) / max(lo_e, 1e-12))
    else:
        rise_hi_ratio = 0.0

    zcr = float(np.mean(act_frames[:, 1:] * act_frames[:, :-1] < 0.0))

    feat = np.concatenate([
        mel_mean,
        mel_dabs,
        mfcc_mean,
        mfcc_std,
        mfcc_dabs,
        harm_mean,
        harm_std,
        np.array([
            oe_all_m, oe_all_s,
            oe_up_m, oe_up_s,
            sfm_lo_m, sfm_lo_s,
            sfm_mid_m, sfm_mid_s,
            sfm_hi_m, sfm_hi_s,
            float(np.mean(log_cent)), float(np.std(log_cent)),
            float(np.mean(log_bw)), float(np.std(log_bw)),
            float(np.mean(log_r85)), float(np.std(log_r85)),
            float(np.mean(log_r95)), float(np.std(log_r95)),
            float(np.mean(flux_act)), float(np.std(flux_act)),
            v_all_m, v_all_s,
            v_lo_m, v_lo_s,
            v_hi_m, v_hi_s,
            atk_slope_p90, atk_slope_max,
            crest_db, kurt,
            rise_hi_ratio, zcr,
        ], dtype=np.float64),
    ])
    if not np.all(np.isfinite(feat)):
        return None
    return feat


def extract_clip_windows(audio, win_s=1.0, hop_s=0.5, fmin=60.0, fmax=2200.0):
    """Slice audio into overlapping active windows and return (N, D) timbre embeddings."""
    mono = audio.mean(axis=1) if audio.ndim == 2 else np.asarray(audio, dtype=np.float64)
    win_n = int(round(win_s * FS))
    hop_n = int(round(hop_s * FS))
    if len(mono) < win_n:
        emb = extract_window_embedding(mono, fmin=fmin, fmax=fmax)
        return np.array([emb], dtype=np.float64) if emb is not None else np.zeros((0, len(FEATURE_NAMES)))

    embs = []
    # Global RMS threshold so pure-silence windows are skipped
    g_rms = float(np.sqrt(np.mean(mono * mono) + 1e-16))
    min_w_rms = max(1e-4, g_rms * 0.08)
    for start in range(0, len(mono) - win_n + 1, hop_n):
        seg = mono[start:start + win_n]
        if float(np.sqrt(np.mean(seg * seg) + 1e-16)) < min_w_rms:
            continue
        emb = extract_window_embedding(seg, fmin=fmin, fmax=fmax)
        if emb is not None:
            embs.append(emb)
    if not embs:
        emb = extract_window_embedding(mono, fmin=fmin, fmax=fmax)
        if emb is not None:
            embs.append(emb)
    return np.asarray(embs, dtype=np.float64) if embs else np.zeros((0, len(FEATURE_NAMES)))


# ---------------------------------------------------------------------------
# Pure NumPy / SciPy Classifiers: Regularized Multinomial Logistic & Ridge-MLP
# ---------------------------------------------------------------------------
def _softmax(Z):
    Zm = Z - np.max(Z, axis=1, keepdims=True)
    E = np.exp(Zm)
    return E / np.sum(E, axis=1, keepdims=True)


class StandardScaler:
    def fit(self, X):
        self.mean_ = np.mean(X, axis=0)
        self.std_ = np.std(X, axis=0)
        self.std_ = np.where(self.std_ < 1e-6, 1.0, self.std_)
        return self

    def transform(self, X):
        return np.clip((X - self.mean_) / self.std_, -8.0, 8.0)

    def fit_transform(self, X):
        return self.fit(X).transform(X)


class BalancedMultinomialLogReg:
    """Class-balanced L2-regularized multinomial logistic regression via L-BFGS-B."""

    def __init__(self, n_classes, reg=0.05):
        self.n_classes = n_classes
        self.reg = float(reg)
        self.W = None
        self.b = None

    def fit(self, X, y):
        N, D = X.shape
        K = self.n_classes
        # Balanced per-sample weights so every class contributes equally
        counts = np.bincount(y, minlength=K).astype(np.float64)
        cw = np.where(counts > 0, N / (K * np.maximum(counts, 1.0)), 0.0)
        sw = cw[y]
        sw /= float(np.sum(sw))
        Y = np.zeros((N, K), dtype=np.float64)
        Y[np.arange(N), y] = 1.0

        def loss_grad(theta):
            W = theta[:D * K].reshape(D, K)
            b = theta[D * K:]
            P = _softmax(X @ W + b[None, :])
            ce = -np.sum(sw[:, None] * Y * np.log(np.maximum(P, 1e-12)))
            loss = float(ce + 0.5 * self.reg * np.sum(W * W))
            diff = sw[:, None] * (P - Y)
            gW = X.T @ diff + self.reg * W
            gb = np.sum(diff, axis=0)
            return loss, np.concatenate([gW.ravel(), gb])

        theta0 = np.zeros(D * K + K, dtype=np.float64)
        res = minimize(loss_grad, theta0, jac=True, method="L-BFGS-B", options={"maxiter": 400})
        self.W = res.x[:D * K].reshape(D, K)
        self.b = res.x[D * K:]
        return self

    def predict_proba(self, X):
        return _softmax(X @ self.W + self.b[None, :])

    def predict(self, X):
        return np.argmax(self.predict_proba(X), axis=1)


class BalancedRidgeMLP:
    """Class-balanced 1-hidden-layer tanh MLP with L2 weight decay via L-BFGS-B."""

    def __init__(self, n_classes, hidden=48, reg=0.02, seed=2026):
        self.n_classes = n_classes
        self.hidden = int(hidden)
        self.reg = float(reg)
        self.seed = int(seed)

    def fit(self, X, y):
        N, D = X.shape
        H, K = self.hidden, self.n_classes
        counts = np.bincount(y, minlength=K).astype(np.float64)
        cw = np.where(counts > 0, N / (K * np.maximum(counts, 1.0)), 0.0)
        sw = cw[y]
        sw /= float(np.sum(sw))
        Y = np.zeros((N, K), dtype=np.float64)
        Y[np.arange(N), y] = 1.0

        rng = np.random.default_rng(self.seed)
        W1_0 = rng.normal(0.0, 1.0 / math.sqrt(D), size=(D, H))
        b1_0 = np.zeros(H, dtype=np.float64)
        W2_0 = rng.normal(0.0, 1.0 / math.sqrt(H), size=(H, K))
        b2_0 = np.zeros(K, dtype=np.float64)
        s1 = D * H
        s2 = s1 + H
        s3 = s2 + H * K

        def unpack(theta):
            return (
                theta[:s1].reshape(D, H),
                theta[s1:s2],
                theta[s2:s3].reshape(H, K),
                theta[s3:],
            )

        def loss_grad(theta):
            W1, b1, W2, b2 = unpack(theta)
            A1 = np.tanh(X @ W1 + b1[None, :])
            P = _softmax(A1 @ W2 + b2[None, :])
            ce = -np.sum(sw[:, None] * Y * np.log(np.maximum(P, 1e-12)))
            loss = float(ce + 0.5 * self.reg * (np.sum(W1 * W1) + np.sum(W2 * W2)))
            dZ2 = sw[:, None] * (P - Y)
            gW2 = A1.T @ dZ2 + self.reg * W2
            gb2 = np.sum(dZ2, axis=0)
            dA1 = dZ2 @ W2.T
            dZ1 = dA1 * (1.0 - A1 * A1)
            gW1 = X.T @ dZ1 + self.reg * W1
            gb1 = np.sum(dZ1, axis=0)
            return loss, np.concatenate([gW1.ravel(), gb1, gW2.ravel(), gb2])

        theta0 = np.concatenate([W1_0.ravel(), b1_0, W2_0.ravel(), b2_0])
        res = minimize(loss_grad, theta0, jac=True, method="L-BFGS-B", options={"maxiter": 400})
        self.W1, self.b1, self.W2, self.b2 = unpack(res.x)
        return self

    def predict_proba(self, X):
        A1 = np.tanh(X @ self.W1 + self.b1[None, :])
        return _softmax(A1 @ self.W2 + self.b2[None, :])

    def predict(self, X):
        return np.argmax(self.predict_proba(X), axis=1)


# ---------------------------------------------------------------------------
# Fréchet Timbre Distance (FTD) in PCA-regularized standardized timbre space
# ---------------------------------------------------------------------------
def _shrink_cov(X, shrink=0.10, eps=1e-3):
    """Regularized empirical covariance safe even for short 4 s clips."""
    if len(X) < 2:
        return np.eye(X.shape[1], dtype=np.float64) * eps
    C = np.cov(X, rowvar=False)
    if C.ndim == 0:
        C = np.array([[float(C)]], dtype=np.float64)
    C = (1.0 - shrink) * C + shrink * np.diag(np.diag(C)) + eps * np.eye(C.shape[0])
    return 0.5 * (C + C.T)


def frechet_distance(X1, X2):
    """Compute Fréchet distance between two sets of embeddings X1, X2."""
    mu1 = np.mean(X1, axis=0)
    mu2 = np.mean(X2, axis=0)
    C1 = _shrink_cov(X1)
    C2 = _shrink_cov(X2)
    diff = mu1 - mu2
    mean_sq = float(np.dot(diff, diff))
    # Symmetric matrix geometric mean via sqrtm(C1 @ C2)
    covmean = sqrtm(C1 @ C2)
    if np.iscomplexobj(covmean):
        covmean = covmean.real
    cov_term = float(np.trace(C1 + C2 - 2.0 * covmean))
    return max(0.0, mean_sq + max(0.0, cov_term))


class PCAProjector:
    """Standardized PCA projector for compact, well-conditioned FTD geometry."""

    def __init__(self, n_components=24):
        self.n_components = int(n_components)

    def fit(self, X_std):
        self.mean_ = np.mean(X_std, axis=0)
        Xc = X_std - self.mean_
        _, S, Vt = np.linalg.svd(Xc, full_matrices=False)
        k = min(self.n_components, Vt.shape[0])
        self.components_ = Vt[:k]
        var = (S ** 2) / max(len(X_std) - 1, 1)
        self.explained_var_ratio_ = float(np.sum(var[:k]) / max(np.sum(var), 1e-12))
        return self

    def transform(self, X_std):
        return (X_std - self.mean_) @ self.components_.T


def temporal_block_cv(X, y, file_ids, n_folds=5, model_kind="logreg"):
    """Stratified temporal-block K-fold CV: splits each file into K contiguous blocks
    so overlapping neighboring windows NEVER leak across train/test folds."""
    K = len(CLASSES)
    fold_ids = np.zeros(len(y), dtype=int)
    for fid in np.unique(file_ids):
        idx = np.flatnonzero(file_ids == fid)
        # Assign contiguous blocks within each recording to folds 0..n_folds-1
        n = len(idx)
        for pos, i in enumerate(idx):
            fold_ids[i] = min(n_folds - 1, int(pos * n_folds // max(n, 1)))

    preds = np.zeros(len(y), dtype=int)
    probs = np.zeros((len(y), K), dtype=np.float64)
    for f in range(n_folds):
        te = fold_ids == f
        tr = ~te
        if not np.any(te):
            continue
        sc = StandardScaler()
        X_tr = sc.fit_transform(X[tr])
        X_te = sc.transform(X[te])
        clf = BalancedRidgeMLP(K) if model_kind == "mlp" else BalancedMultinomialLogReg(K)
        clf.fit(X_tr, y[tr])
        probs[te] = clf.predict_proba(X_te)
        preds[te] = np.argmax(probs[te], axis=1)

    overall_acc = float(np.mean(preds == y))
    cm = np.zeros((K, K), dtype=int)
    for yt, yp in zip(y, preds):
        cm[yt, yp] += 1
    per_class_acc = {}
    for c_idx, cname in enumerate(CLASSES):
        tot = int(np.sum(y == c_idx))
        per_class_acc[cname] = float(cm[c_idx, c_idx] / max(tot, 1))
    macro_acc = float(np.mean(list(per_class_acc.values())))
    return overall_acc, macro_acc, per_class_acc, cm


def diagnose_acoustic_pull(pms_std, true_std, confused_std, top_k=6, feat_names=None):
    """Identify acoustic features where PMS drifted away from true_class toward confused_class."""
    names = feat_names if feat_names is not None else FEATURE_NAMES
    mu_p = np.mean(pms_std, axis=0)
    mu_t = np.mean(true_std, axis=0)
    mu_c = np.mean(confused_std, axis=0)
    # Projection of (PMS - True) onto direction (Confused - True)
    d_pt = mu_p - mu_t
    d_ct = mu_c - mu_t
    pull = d_pt * d_ct  # positive when PMS moves from True toward Confused
    order = np.argsort(pull)[::-1][:top_k]
    out = []
    for idx in order:
        if pull[idx] <= 0.0:
            continue
        out.append({
            "feature": names[int(idx)],
            "pull_score": round(float(pull[idx]), 2),
            "pms_z": round(float(mu_p[idx]), 2),
            "true_z": round(float(mu_t[idx]), 2),
            "confused_z": round(float(mu_c[idx]), 2),
        })
    return out


def main():
    P = argparse.ArgumentParser(description="Clean-room timbre confusion probe & Fréchet Timbre Distance (Moonshot 14)")
    P.add_argument("targets", nargs="*", help="Demo names, demo dirs, or WAV files (default: all 6 flagship demos)")
    P.add_argument("--corpus", default=os.path.join(B.ROOT, "ref", "cc0_solos"),
                   help="Clean real instrument corpus directory (default: ref/cc0_solos)")
    P.add_argument("--model", choices=("logreg", "mlp"), default="logreg",
                   help="Probe classifier architecture (default: logreg)")
    P.add_argument("--no-lro", action="store_true",
                   help="Disable Leave-Reference-Out exclusion when a demo's real_wav is in corpus")
    P.add_argument("--timbre-only", action="store_true",
                   help="Use 109-dim pitch-invariant timbre subset (excludes raw mel band positions)")
    P.add_argument("--win-s", type=float, default=1.0, help="Analysis window length in seconds")
    P.add_argument("--hop-s", type=float, default=0.5, help="Corpus window hop in seconds")
    P.add_argument("--json", metavar="OUT.json", default=None, help="Optional JSON output path")
    P.add_argument("-v", action="store_true", help="Verbose per-demo diagnostics & acoustic pull features")
    a = P.parse_args()

    # 1. Load & embed the clean CC0/Iowa/VSCO-2-CE corpus
    corpus_entries = discover_corpus(a.corpus)
    if not corpus_entries:
        sys.exit(f"No WAV files found in corpus {a.corpus}")

    X_list, y_list, fid_list, path_list = [], [], [], []
    file_counts = {c: 0 for c in CLASSES}
    win_counts = {c: 0 for c in CLASSES}

    for fid, (label, path, rel) in enumerate(corpus_entries):
        audio = D.load_wav_48k(path)
        fmin, fmax = CLASS_F0_BOUNDS[label]
        embs = extract_clip_windows(audio, win_s=a.win_s, hop_s=a.hop_s, fmin=fmin, fmax=fmax)
        if len(embs) == 0:
            continue
        X_list.append(embs)
        y_list.append(np.full(len(embs), CLASS_TO_IDX[label], dtype=int))
        fid_list.append(np.full(len(embs), fid, dtype=int))
        path_list.extend([os.path.abspath(path)] * len(embs))
        file_counts[label] += 1
        win_counts[label] += len(embs)

    X_full = np.vstack(X_list)
    y = np.concatenate(y_list)
    fids = np.concatenate(fid_list)
    paths = np.asarray(path_list)

    if a.timbre_only:
        feat_slice = slice(2 * NM, None)
        feat_names_active = FEATURE_NAMES[feat_slice]
        X = X_full[:, feat_slice]
    else:
        feat_slice = slice(None)
        feat_names_active = FEATURE_NAMES
        X = X_full

    # 2. Validate probe via temporal-block 5-fold CV (both logreg and mlp reported)
    cv_acc, cv_macro, per_cls_cv, cv_cm = temporal_block_cv(X, y, fids, n_folds=5, model_kind=a.model)
    alt_kind = "mlp" if a.model == "logreg" else "logreg"
    alt_acc, alt_macro, _, _ = temporal_block_cv(X, y, fids, n_folds=5, model_kind=alt_kind)

    mode_tag = "TIMBRE-ONLY-109" if a.timbre_only else "FULL-205"
    lro_tag = "LRO=off" if a.no_lro else "LRO=on (excludes paired real_wav)"
    print("=" * 124)
    print(f"MOONSHOT 14 — CLEAN-ROOM TIMBRE-CONFUSION PROBE & FRÉCHET TIMBRE DISTANCE ({mode_tag}, {lro_tag})")
    print("=" * 124)
    print(f"Corpus: {a.corpus}  |  {len(corpus_entries)} clean real WAVs  |  {len(X)} active {a.win_s:.1f}s windows  |  D={X.shape[1]} acoustic dims")
    print("Classes: " + ", ".join(f"{c}({file_counts[c]}f/{win_counts[c]}w)" for c in CLASSES))
    print(
        f"5-Fold Temporal-Block CV [{a.model}]: overall={cv_acc*100:.2f}%, macro={cv_macro*100:.2f}%  "
        f"(alt [{alt_kind}]: overall={alt_acc*100:.2f}%, macro={alt_macro*100:.2f}%)"
    )
    print("Per-class CV recall: " + ", ".join(f"{c}={per_cls_cv[c]*100:.1f}%" for c in CLASSES))

    # 3. Fit full-corpus reference scaler/PCA/classifier (used when LRO is off or ref not in corpus)
    scaler = StandardScaler()
    X_std = scaler.fit_transform(X)
    K = len(CLASSES)
    clf_full = BalancedRidgeMLP(K) if a.model == "mlp" else BalancedMultinomialLogReg(K)
    clf_full.fit(X_std, y)

    pca = PCAProjector(n_components=24).fit(X_std)
    X_pca = pca.transform(X_std)

    # Compute real-vs-real within-class FTD floor (half-split of each class)
    real_class_pca = {c: X_pca[y == CLASS_TO_IDX[c]] for c in CLASSES}
    real_class_std = {c: X_std[y == CLASS_TO_IDX[c]] for c in CLASSES}
    real_ftd_floor = {}
    for c in CLASSES:
        arr = real_class_pca[c]
        half = len(arr) // 2
        real_ftd_floor[c] = frechet_distance(arr[:half], arr[half:]) if half >= 4 else 0.0

    # Cache LRO models by excluded absolute path
    lro_cache = {}

    def get_probe_for_ref(ref_abs_path):
        if a.no_lro or not ref_abs_path or not np.any(paths == ref_abs_path):
            return scaler, clf_full, False
        if ref_abs_path in lro_cache:
            return lro_cache[ref_abs_path]
        tr_mask = paths != ref_abs_path
        # Ensure all classes remain represented
        if any(np.sum(y[tr_mask] == i) < 2 for i in range(K)):
            return scaler, clf_full, False
        sc_lro = StandardScaler()
        X_tr = sc_lro.fit_transform(X[tr_mask])
        clf_lro = BalancedRidgeMLP(K) if a.model == "mlp" else BalancedMultinomialLogReg(K)
        clf_lro.fit(X_tr, y[tr_mask])
        lro_cache[ref_abs_path] = (sc_lro, clf_lro, True)
        return lro_cache[ref_abs_path]

    # 4. Evaluate targets (default: all 6 Wave 3 flagship demos)
    demo_root = os.path.join(B.ROOT, "out", "pms_demos")
    targets = a.targets if a.targets else [os.path.join(demo_root, d) for d in FLAGSHIP_DEMOS]

    eval_results = []
    for tgt in targets:
        resolved = tgt
        if not os.path.exists(resolved) and os.path.isdir(os.path.join(demo_root, tgt)):
            resolved = os.path.join(demo_root, tgt)

        ref_audio = None
        ref_abs = None
        true_cls = None
        if os.path.isdir(resolved):
            name = os.path.basename(os.path.normpath(resolved))
            meta_path = os.path.join(resolved, "controls_used.json")
            pms_wav = os.path.join(resolved, "02_pms_duplicate.wav")
            if os.path.isfile(meta_path):
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                true_cls = DEMO_TRUE_CLASS.get(name)
                if true_cls is None:
                    inst = meta.get("instrument_id", "")
                    for c in CLASSES:
                        if c in inst:
                            true_cls = c
                            break
                real_wav = meta.get("real_wav")
                if real_wav and os.path.isfile(real_wav):
                    ref_abs = os.path.abspath(real_wav)
                    full_r = D.load_wav_48k(real_wav)
                    s0 = int(round(float(meta.get("start_s", 0.0)) * FS))
                    s1 = min(len(full_r), int(round((float(meta.get("start_s", 0.0)) + float(meta["dur_s"])) * FS)))
                    ref_audio = full_r[s0:s1]
            cand_audio = D.load_wav_48k(pms_wav)
        elif os.path.isfile(resolved):
            name = os.path.splitext(os.path.basename(resolved))[0]
            cand_audio = D.load_wav_48k(resolved)
            low_n = resolved.lower()
            for c in CLASSES:
                if c in low_n:
                    true_cls = c
                    break
        else:
            sys.exit(f"Target not found: {tgt}")

        fmin, fmax = CLASS_F0_BOUNDS.get(true_cls, (60.0, 2200.0))
        # Use finer 0.25 s hop on evaluation clips so even 4 s Iowa notes get >= 12 windows for stable FTD
        cand_embs_full = extract_clip_windows(cand_audio, win_s=a.win_s, hop_s=0.25, fmin=fmin, fmax=fmax)
        if len(cand_embs_full) == 0:
            sys.exit(f"No voiced active windows extracted from {resolved}")
        cand_embs = cand_embs_full[:, feat_slice]

        sc_eval, clf_eval, used_lro = get_probe_for_ref(ref_abs)
        cand_std_eval = sc_eval.transform(cand_embs)
        cand_probs = clf_eval.predict_proba(cand_std_eval)
        mean_probs = np.mean(cand_probs, axis=0)
        max_probs = np.max(cand_probs, axis=0)
        win_preds = np.argmax(cand_probs, axis=1)
        top_idx = int(np.argmax(mean_probs))
        top_cls = CLASSES[top_idx]

        # FTD in shared full-corpus standardized PCA-24 space (directly comparable across all demos)
        cand_std_pca = scaler.transform(cand_embs)
        cand_pca = pca.transform(cand_std_pca)
        ftd_class = frechet_distance(cand_pca, real_class_pca[true_cls]) if true_cls else float("nan")
        ftd_all_classes = {c: frechet_distance(cand_pca, real_class_pca[c]) for c in CLASSES}
        nearest_ftd_cls = min(ftd_all_classes, key=ftd_all_classes.get)

        ftd_ref = float("nan")
        ref_probs = None
        ref_drifts = []
        if ref_audio is not None:
            ref_embs_full = extract_clip_windows(ref_audio, win_s=a.win_s, hop_s=0.25, fmin=fmin, fmax=fmax)
            if len(ref_embs_full) >= 2:
                ref_embs = ref_embs_full[:, feat_slice]
                ref_std_eval = sc_eval.transform(ref_embs)
                ref_probs = np.mean(clf_eval.predict_proba(ref_std_eval), axis=0)
                ref_std_pca = scaler.transform(ref_embs)
                ref_pca = pca.transform(ref_std_pca)
                ftd_ref = frechet_distance(cand_pca, ref_pca)
                z_diff = np.mean(cand_std_pca, axis=0) - np.mean(ref_std_pca, axis=0)
                top_d = np.argsort(np.abs(z_diff))[::-1][:6]
                ref_drifts = [
                    {
                        "feature": feat_names_active[int(idx)],
                        "diff_z": round(float(z_diff[idx]), 2),
                        "pms_z": round(float(np.mean(cand_std_pca[:, idx])), 2),
                        "ref_z": round(float(np.mean(ref_std_pca[:, idx])), 2),
                    }
                    for idx in top_d
                ]

        # Top acoustic features pulling away from true class toward top confused class
        pull_info = {}
        if true_cls is not None:
            other_order = [i for i in np.argsort(mean_probs)[::-1] if CLASSES[i] != true_cls]
            top_other = CLASSES[other_order[0]]
            pull_info[top_other] = diagnose_acoustic_pull(
                cand_std_pca, real_class_std[true_cls], real_class_std[top_other], feat_names=feat_names_active
            )
            if true_cls == "tenor_sax" and top_other != "flute":
                pull_info["flute"] = diagnose_acoustic_pull(
                    cand_std_pca, real_class_std[true_cls], real_class_std["flute"], feat_names=feat_names_active
                )

        eval_results.append({
            "name": name,
            "true_class": true_cls,
            "used_lro": used_lro,
            "n_windows": int(len(cand_embs)),
            "top_pred": top_cls,
            "p_true": float(mean_probs[CLASS_TO_IDX[true_cls]]) if true_cls else float("nan"),
            "probs": {CLASSES[i]: round(float(mean_probs[i]), 4) for i in range(K)},
            "peak_win_probs": {CLASSES[i]: round(float(max_probs[i]), 4) for i in range(K)},
            "win_votes": {CLASSES[i]: int(np.sum(win_preds == i)) for i in range(K)},
            "ref_probs": ({CLASSES[i]: round(float(ref_probs[i]), 4) for i in range(K)} if ref_probs is not None else None),
            "ftd_to_class": round(float(ftd_class), 2) if np.isfinite(ftd_class) else None,
            "ftd_to_ref": round(float(ftd_ref), 2) if np.isfinite(ftd_ref) else None,
            "real_class_ftd_floor": round(float(real_ftd_floor[true_cls]), 2) if true_cls else None,
            "nearest_ftd_class": nearest_ftd_cls,
            "ftd_by_class": {c: round(float(v), 2) for c, v in ftd_all_classes.items()},
            "acoustic_pull": pull_info,
            "pms_vs_ref_drifts": ref_drifts,
        })

    # 5. Print Automated Uncanny Confusion Matrix + FTD Table
    print(f"\n[1] AUTOMATED UNCANNY CONFUSION MATRIX & FRÉCHET TIMBRE DISTANCE (PCA-24 explains {pca.explained_var_ratio_*100:.1f}% variance)")
    cls_hdr = " ".join(f"{c[:6]:>6}" for c in CLASSES)
    hdr = f"{'demo':18} {'true':9} {'pred':9} | {cls_hdr} | {'FTD_cls':>7} {'FTD_ref':>7} {'nearFTD':>9}"
    print(hdr)
    print("-" * len(hdr))
    for r in eval_results:
        p_str = " ".join(f"{r['probs'][c]*100:5.1f}%" for c in CLASSES)
        fc = f"{r['ftd_to_class']:7.1f}" if r["ftd_to_class"] is not None else "    n/a"
        fr = f"{r['ftd_to_ref']:7.1f}" if r["ftd_to_ref"] is not None else "    n/a"
        mark = "OK" if r["top_pred"] == r["true_class"] else "CONFUSED"
        print(f"{r['name']:18} {(r['true_class'] or '?'):9} {r['top_pred']:9} | {p_str} | {fc} {fr} {r['nearest_ftd_class']:>9}  [{mark}]")
        if r["ref_probs"] is not None:
            rp_str = " ".join(f"{r['ref_probs'][c]*100:5.1f}%" for c in CLASSES)
            flr = f"{r['real_class_ftd_floor']:7.1f}" if r["real_class_ftd_floor"] is not None else "    n/a"
            print(f"{'  (real ref)':18} {'':9} {'':9} | {rp_str} | flr={flr:>3}")

    print("-" * len(hdr))
    print("  Legend: Probabilities = mean soft class probability across active 1.0s windows (0.25s hop).")
    print("          FTD_cls = Fréchet Timbre Distance to real target instrument class (flr = real-vs-real within-class floor).")
    print("          FTD_ref = Fréchet Timbre Distance directly to the paired real reference clip; nearFTD = closest real class in FTD.")

    # 6. Print Acoustic Drift Breakdown (especially for confused / ear-check demos)
    print("\n[2] TOP TIMBRE CONFUSIONS, PEAK-WINDOW ALERTS & ACOUSTIC DRIFT DIAGNOSTICS")
    for r in eval_results:
        if r["true_class"] is None:
            continue
        sorted_p = sorted(r["probs"].items(), key=lambda kv: kv[1], reverse=True)
        top3 = ", ".join(f"{c}:{p*100:.1f}%" for c, p in sorted_p[:3])
        ftd_top3 = sorted(r["ftd_by_class"].items(), key=lambda kv: kv[1])[:3]
        ftd_str = ", ".join(f"{c}={v:.1f}" for c, v in ftd_top3)
        flute_pk = r["peak_win_probs"]["flute"] * 100.0
        print(f"  {r['name']:18} ({r['n_windows']:2d}w, LRO={int(r['used_lro'])}): probs=[{top3}] | peak_flute={flute_pk:.1f}% | nearest_FTD=[{ftd_str}]")
        if a.v or r["top_pred"] != r["true_class"] or r["name"] in ("alto_sax_iowa_a4", "tenor_sax_jazz", "violin_bach"):
            for target_c, feats in r["acoustic_pull"].items():
                if feats:
                    f_summary = ", ".join(f"{f['feature']}(pms={f['pms_z']:+.1f} vs {r['true_class']}={f['true_z']:+.1f}->{target_c}={f['confused_z']:+.1f})" for f in feats[:4])
                    print(f"      pull -> {target_c:9}: {f_summary}")
            if r["pms_vs_ref_drifts"]:
                d_summary = ", ".join(f"{d['feature']}({d['diff_z']:+.2f}σ)" for d in r["pms_vs_ref_drifts"][:5])
                print(f"      vs_ref top drifts: {d_summary}")

    if a.json:
        payload = {
            "corpus": a.corpus,
            "model": a.model,
            "classes": list(CLASSES),
            "n_windows": int(len(X)),
            "n_features": int(X.shape[1]),
            "cv_overall_acc": round(cv_acc, 4),
            "cv_macro_acc": round(cv_macro, 4),
            "cv_per_class_recall": {k: round(v, 4) for k, v in per_cls_cv.items()},
            "cv_confusion_matrix": cv_cm.tolist(),
            "pca_explained_var_ratio": round(pca.explained_var_ratio_, 4),
            "real_class_ftd_floor": {k: round(v, 2) for k, v in real_ftd_floor.items()},
            "evaluations": eval_results,
        }
        os.makedirs(os.path.dirname(os.path.abspath(a.json)), exist_ok=True)
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        print(f"\nWrote probe JSON -> {a.json}")


if __name__ == "__main__":
    main()
