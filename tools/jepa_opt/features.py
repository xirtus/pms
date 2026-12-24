"""48-dim Multi-Physics Acoustic Frame Feature Extractor for Soma-Audio-JEPA.

Pure NumPy + SciPy, strictly deterministic, vectorized (< 80 ms for a 15 s 48 kHz clip).
Closes Mel-L1 blind spots by combining:
  - 24-dim Log-Mel spectrum (40-14000 Hz, fixed dB affine normalization)
  -  6-dim Time-Domain Waveform Physics (active RMS, skewness, kurtosis, crest, ZCR, HF/LF)
  -  6-dim Harmonic Phase Coherence & Inter-Harmonic Physics (H2/H1..H4/H1, H2-H4 phase-lock,
           odd/even harmonic balance, inter-harmonic noise/residual ratio)
  - 12-dim Temporal Modulation / Scattering (JTFS-lite) & First-Order Deltas
           (spectral flux, centroid velocity |dc/dt|, 6-band 4-24 Hz modulation, 4-band delta RMS)
"""
from __future__ import annotations

from functools import lru_cache
from math import gcd
from pathlib import Path
from typing import Tuple, Union
import warnings

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.io import wavfile
from scipy.io.wavfile import WavFileWarning
from scipy.ndimage import uniform_filter1d
from scipy.signal import butter, resample_poly, sosfiltfilt

from .schema import AudioFrameFeatures

CANONICAL_SR = 48000
HOP_MS = 20.0
WIN_MS = 40.0
NFFT = 2048
N_MELS = 24
MEL_FMIN = 40.0
MEL_FMAX = 14000.0
MEL_DB_OFFSET = -60.0
MEL_DB_SCALE = 20.0
ACTIVE_RMS_DB_THRESH = -45.0

# Slice & index constants for downstream JEPA / microscope physics attribution
MEL_SLICE = slice(0, 24)
TIME_SLICE = slice(24, 30)
HARMONIC_SLICE = slice(30, 36)
MOD_SLICE = slice(36, 48)

IDX_RMS_DB = 24
IDX_SKEWNESS = 25
IDX_KURTOSIS = 26
IDX_CREST = 27
IDX_ZCR = 28
IDX_HF_LF_RATIO = 29

IDX_H2_H1 = 30
IDX_H3_H1 = 31
IDX_H4_H1 = 32
IDX_PHASE_COHERENCE = 33
IDX_ODD_EVEN = 34
IDX_INTERHARM_NOISE = 35

IDX_SPECTRAL_FLUX = 36
IDX_CENTROID_VEL = 37
MOD_BANDS_SLICE = slice(38, 44)
DELTA_RMS_SLICE = slice(44, 48)

FEATURE_NAMES = (
    [f"mel_{i:02d}" for i in range(N_MELS)]
    + [
        "rms_db",
        "waveform_skewness",
        "waveform_kurtosis",
        "crest_factor",
        "zero_crossing_rate",
        "hf_lf_energy_ratio",
        "h2_h1_ratio",
        "h3_h1_ratio",
        "h4_h1_ratio",
        "h24_phase_coherence",
        "odd_even_balance",
        "interharmonic_noise_ratio",
        "spectral_flux",
        "centroid_velocity",
    ]
    + [f"mod_energy_{i}" for i in range(6)]
    + [f"delta_rms_band_{i}" for i in range(4)]
)

assert len(FEATURE_NAMES) == 48


def _hz_to_mel(hz: np.ndarray) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


@lru_cache(maxsize=16)
def _mel_filterbank(sr: int, nfft: int, n_mels: int, fmin: float, fmax: float) -> np.ndarray:
    """Slaney-area-normalized triangular mel filterbank of shape (nfft//2 + 1, n_mels)."""
    n_bins = nfft // 2 + 1
    freqs = np.linspace(0.0, sr * 0.5, n_bins, dtype=np.float64)
    mel_pts = np.linspace(_hz_to_mel(np.array(fmin)), _hz_to_mel(np.array(fmax)), n_mels + 2)
    hz_pts = _mel_to_hz(mel_pts)

    fb = np.zeros((n_bins, n_mels), dtype=np.float64)
    for m in range(n_mels):
        f_left, f_center, f_right = hz_pts[m], hz_pts[m + 1], hz_pts[m + 2]
        up = (freqs - f_left) / max(f_center - f_left, 1e-9)
        down = (f_right - freqs) / max(f_right - f_center, 1e-9)
        w = np.maximum(0.0, np.minimum(up, down))
        s = w.sum()
        if s > 0.0:
            w /= s
        fb[:, m] = w
    return fb.astype(np.float32)


@lru_cache(maxsize=16)
def _hann_window(win_samples: int) -> np.ndarray:
    return np.hanning(win_samples).astype(np.float32)


@lru_cache(maxsize=8)
def _mod_bandpass_sos(frame_rate: float) -> np.ndarray:
    nyq = 0.5 * frame_rate
    low = min(4.0 / nyq, 0.45)
    high = min(24.0 / nyq, 0.95)
    if high <= low:
        high = min(low + 0.2, 0.95)
    return butter(2, [low, high], btype="bandpass", output="sos")


def load_audio(
    wav_path_or_array: Union[str, Path, np.ndarray],
    sr: int = CANONICAL_SR,
    normalize_active_rms: bool = True,
) -> Tuple[np.ndarray, int]:
    """Load mono float32 waveform at canonical sample rate."""
    if isinstance(wav_path_or_array, (str, Path)):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", WavFileWarning)
            src_sr, data = wavfile.read(str(wav_path_or_array))
        if data.dtype == np.int16:
            y = data.astype(np.float32) / 32768.0
        elif data.dtype == np.int32:
            y = data.astype(np.float32) / 2147483648.0
        elif data.dtype == np.uint8:
            y = (data.astype(np.float32) - 128.0) / 128.0
        else:
            y = data.astype(np.float32)
    else:
        y = np.asarray(wav_path_or_array, dtype=np.float32)
        src_sr = sr

    if y.ndim == 2:
        y = np.mean(y, axis=1, dtype=np.float32)
    elif y.ndim > 2:
        y = y.reshape(y.shape[0], -1).mean(axis=1, dtype=np.float32)

    y = np.nan_to_num(y, nan=0.0, posinf=0.0, neginf=0.0)

    if src_sr != sr and y.size > 0:
        g = gcd(int(sr), int(src_sr))
        y = resample_poly(y, int(sr) // g, int(src_sr) // g).astype(np.float32)

    if normalize_active_rms and y.size > 0:
        # Normalize overall recording gain using active frames (> -45 dB of peak)
        peak = float(np.max(np.abs(y)))
        if peak > 1e-6:
            thresh = peak * 0.03
            active = y[np.abs(y) > thresh]
            if active.size > 64:
                rms = float(np.sqrt(np.mean(active * active)))
            else:
                rms = float(np.sqrt(np.mean(y * y)))
            if rms > 1e-6:
                y = y * (0.1 / rms)

    return y, sr


def compute_active_rms(
    x: np.ndarray,
    sr: int = CANONICAL_SR,
    frame_ms: float = 20.0,
    gate_rel: float = 0.05,
) -> float:
    """Compute active-frame RMS safely for any clip length (including < 20 ms, 1 sample, or silence)."""
    arr = np.asarray(x, dtype=np.float64)
    if arr.size == 0:
        return 0.0
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1)
    elif arr.ndim > 2:
        arr = arr.reshape(arr.shape[0], -1).mean(axis=1)
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

    win = max(1, int(round(sr * (frame_ms / 1000.0))))
    if arr.size < win:
        return float(np.sqrt(np.mean(arr * arr)))

    n_frames = arr.size // win
    frames = arr[: n_frames * win].reshape(n_frames, win)
    frms = np.sqrt(np.mean(frames * frames, axis=1))
    peak = float(np.max(frms))
    if peak <= 1e-12:
        return 0.0
    active = frms[frms >= gate_rel * peak]
    if active.size == 0:
        return float(np.sqrt(np.mean(arr * arr)))
    return float(np.sqrt(np.mean(active * active)))


def active_frame_mask(features: AudioFrameFeatures, rms_db_thresh: float = ACTIVE_RMS_DB_THRESH) -> np.ndarray:
    """Boolean mask of frames with acoustic activity above rms_db_thresh."""
    mat = np.asarray(features.matrix, dtype=np.float32)
    rms_db = mat[:, IDX_RMS_DB] * MEL_DB_SCALE + MEL_DB_OFFSET
    mask = rms_db > rms_db_thresh
    if not np.any(mask):
        mask = np.ones(mat.shape[0], dtype=bool)
    return mask


def extract_features(
    wav_path_or_array: Union[str, Path, np.ndarray],
    sr: int = CANONICAL_SR,
    normalize_active_rms: bool = True,
) -> AudioFrameFeatures:
    """Extract 48-dim multi-physics acoustic frame features (20 ms hop, 40 ms Hann)."""
    y, sr = load_audio(wav_path_or_array, sr=sr, normalize_active_rms=normalize_active_rms)
    hop_samples = int(round(sr * (HOP_MS / 1000.0)))
    win_samples = int(round(sr * (WIN_MS / 1000.0)))
    nfft = NFFT if win_samples <= NFFT else int(2 ** np.ceil(np.log2(win_samples)))

    if y.size < win_samples:
        y = np.pad(y, (0, win_samples - y.size), mode="constant")

    # Zero-copy strided framing: shape (T, win_samples)
    frames = sliding_window_view(y, win_samples)[::hop_samples]
    n_frames = frames.shape[0]
    times_s = ((np.arange(n_frames, dtype=np.float64) * hop_samples + 0.5 * win_samples) / sr).tolist()

    win = _hann_window(win_samples)
    windowed = frames * win[None, :]

    # Zero-phase window centering so phi_h - h * phi_1 is invariant to bin-offset delay
    half = win_samples // 2
    centered = np.empty((n_frames, nfft), dtype=np.float32)
    centered[:, : win_samples - half] = windowed[:, half:]
    centered[:, win_samples - half : nfft - half] = 0.0
    centered[:, nfft - half :] = windowed[:, :half]

    spec = np.fft.rfft(centered, n=nfft, axis=1)
    mag = np.abs(spec).astype(np.float32)
    power = (mag * mag) / float(win_samples)
    phase = np.angle(spec).astype(np.float32)

    eps = 1e-10
    freqs = np.linspace(0.0, sr * 0.5, nfft // 2 + 1, dtype=np.float32)

    # ------------------------------------------------------------------
    # 1. 24-band Log-Mel spectrum (40 - 14000 Hz)
    # ------------------------------------------------------------------
    fb = _mel_filterbank(sr, nfft, N_MELS, MEL_FMIN, min(MEL_FMAX, sr * 0.49))
    mel_power = power @ fb  # (T, 24)
    mel_db = 10.0 * np.log10(mel_power + eps)
    mel_norm = np.clip((mel_db - MEL_DB_OFFSET) / MEL_DB_SCALE, -3.0, 4.0)

    # ------------------------------------------------------------------
    # 2. 6-dim Time-Domain Waveform Physics
    # ------------------------------------------------------------------
    frame_mean = frames.mean(axis=1, keepdims=True)
    xc = frames - frame_mean
    var = np.mean(xc * xc, axis=1)
    rms = np.sqrt(np.mean(frames * frames, axis=1) + eps)
    rms_db = 20.0 * np.log10(rms + 1e-6)
    active = rms_db > ACTIVE_RMS_DB_THRESH

    std = np.sqrt(var + eps)
    inv_std = np.where(active, 1.0 / np.maximum(std, 1e-6), 0.0)
    xn = xc * inv_std[:, None]
    skew = np.mean(xn * xn * xn, axis=1)
    skew = np.where(active, np.clip(skew, -5.0, 5.0), 0.0)

    kurt_excess = np.mean((xn * xn) ** 2, axis=1) - 3.0
    kurt = np.where(active, np.sign(kurt_excess) * np.log1p(np.abs(kurt_excess)), 0.0)
    kurt = np.clip(kurt, -4.0, 4.0)

    peak = np.max(np.abs(frames), axis=1)
    crest = np.where(active, np.log1p(peak / (rms + 1e-6)), 0.0)
    crest = np.clip(crest, 0.0, 4.0)

    # Zero-crossing rate
    signs = frames >= 0.0
    zcr = np.mean(signs[:, 1:] != signs[:, :-1], axis=1).astype(np.float32) * 10.0

    # HF (3-14 kHz) to LF (40-600 Hz) energy ratio
    lf_mask = (freqs >= 40.0) & (freqs <= 600.0)
    hf_mask = (freqs >= 3000.0) & (freqs <= min(14000.0, sr * 0.49))
    lf_e = np.sum(power[:, lf_mask], axis=1) + eps
    hf_e = np.sum(power[:, hf_mask], axis=1) + eps
    hf_lf_ratio = np.where(active, np.clip((10.0 * np.log10(hf_e / lf_e)) / 20.0, -3.5, 3.5), 0.0)

    rms_db_norm = np.clip((rms_db - MEL_DB_OFFSET) / MEL_DB_SCALE, -3.0, 4.0)

    # ------------------------------------------------------------------
    # 3. 6-dim Harmonic Phase Coherence & Inter-Harmonic Physics
    # ------------------------------------------------------------------
    bin_hz = sr / float(nfft)
    k_min = max(2, int(round(65.0 / bin_hz)))
    k_max = min(int(round(1200.0 / bin_hz)), (nfft // 2) // 4 - 2)
    ks = np.arange(k_min, k_max + 1, dtype=np.int32)

    # Vectorized Harmonic Sum F0 estimator
    hps = (
        mag[:, ks]
        + 0.75 * mag[:, 2 * ks]
        + 0.55 * mag[:, 3 * ks]
        + 0.40 * mag[:, 4 * ks]
    )
    k1 = ks[np.argmax(hps, axis=1)]  # (T,)
    row_idx = np.arange(n_frames, dtype=np.int32)
    n_bins = mag.shape[1]

    # For each harmonic h in 1..6, pick local peak in [h*k1 - 1, h*k1, h*k1 + 1]
    h_mags = np.zeros((n_frames, 6), dtype=np.float32)
    h_phases = np.zeros((n_frames, 4), dtype=np.float32)
    for h in range(1, 7):
        center = np.clip(h * k1, 1, n_bins - 2)
        offsets = np.stack([center - 1, center, center + 1], axis=1)  # (T, 3)
        local_m = mag[row_idx[:, None], offsets]
        best_off = np.argmax(local_m, axis=1)
        best_bin = offsets[row_idx, best_off]
        h_mags[:, h - 1] = mag[row_idx, best_bin]
        if h <= 4:
            h_phases[:, h - 1] = phase[row_idx, best_bin]

    m1 = h_mags[:, 0] + 1e-7
    h2_h1 = np.where(active, np.clip(np.log10((h_mags[:, 1] + 1e-7) / m1), -2.5, 2.5), 0.0)
    h3_h1 = np.where(active, np.clip(np.log10((h_mags[:, 2] + 1e-7) / m1), -2.5, 2.5), 0.0)
    h4_h1 = np.where(active, np.clip(np.log10((h_mags[:, 3] + 1e-7) / m1), -2.5, 2.5), 0.0)

    # H2-H4 circular phase-locking coherence: |mean(exp(i*(phi_k - k*phi_1)))|
    phi1 = h_phases[:, 0]
    rel2 = h_phases[:, 1] - 2.0 * phi1
    rel3 = h_phases[:, 2] - 3.0 * phi1
    rel4 = h_phases[:, 3] - 4.0 * phi1
    c_real = (np.cos(rel2) + np.cos(rel3) + np.cos(rel4)) / 3.0
    c_imag = (np.sin(rel2) + np.sin(rel3) + np.sin(rel4)) / 3.0
    phase_coh = np.sqrt(c_real * c_real + c_imag * c_imag)
    # Weight down when higher harmonics are absent (pure sine has no H2-H4 phase lock)
    h24_energy_ratio = (
        h_mags[:, 1] ** 2 + h_mags[:, 2] ** 2 + h_mags[:, 3] ** 2
    ) / (h_mags[:, 0] ** 2 + 1e-8)
    harm_presence = np.clip(h24_energy_ratio / 0.02, 0.0, 1.0)
    phase_coh = np.where(active, phase_coh * harm_presence, 0.0)

    # Odd vs even harmonic balance
    e_odd = h_mags[:, 0] ** 2 + h_mags[:, 2] ** 2 + h_mags[:, 4] ** 2 + eps
    e_even = h_mags[:, 1] ** 2 + h_mags[:, 3] ** 2 + h_mags[:, 5] ** 2 + eps
    odd_even = np.where(active, np.clip(0.5 * np.log10(e_odd / e_even), -2.5, 2.5), 0.0)

    # Inter-harmonic noise / residual ratio (HNR proxy) in [k1 .. 6*k1]
    harm_e_sum = np.zeros(n_frames, dtype=np.float32)
    for h in range(1, 7):
        c = np.clip(h * k1, 1, n_bins - 2)
        harm_e_sum += power[row_idx, c - 1] + power[row_idx, c] + power[row_idx, c + 1]
    # Total energy up to min(6*k1 + 2, n_bins)
    cumsum_p = np.cumsum(power, axis=1)
    lo_idx = np.clip(k1 - 1, 0, n_bins - 1)
    hi_idx = np.clip(6 * k1 + 2, 0, n_bins - 1)
    band_total = np.maximum(cumsum_p[row_idx, hi_idx] - cumsum_p[row_idx, lo_idx], eps)
    interharm_noise = np.where(active, np.clip(1.0 - harm_e_sum / band_total, 0.0, 1.0), 0.0)

    # ------------------------------------------------------------------
    # 4. 12-dim Temporal Modulation / Scattering (JTFS-lite) & Deltas
    # ------------------------------------------------------------------
    # Spectral flux (normalized half-wave rectified)
    mag_norm = mag / (np.linalg.norm(mag, axis=1, keepdims=True) + 1e-6)
    diff_mag = np.zeros_like(mag_norm)
    if n_frames > 1:
        diff_mag[1:] = np.maximum(0.0, mag_norm[1:] - mag_norm[:-1])
    spectral_flux = np.linalg.norm(diff_mag, axis=1) * 5.0

    # Spectral centroid velocity |dc/dt| in octaves/sec (scaled)
    mag_sum = np.sum(mag, axis=1) + 1e-6
    centroid_hz = np.sum(mag * freqs[None, :], axis=1) / mag_sum
    log_centroid = np.log2(np.maximum(centroid_hz, 40.0))
    centroid_vel = np.zeros(n_frames, dtype=np.float32)
    if n_frames > 1:
        dt = hop_samples / float(sr)
        centroid_vel[1:] = np.abs(log_centroid[1:] - log_centroid[:-1]) / dt
    centroid_vel = np.where(active, np.clip(centroid_vel / 5.0, 0.0, 5.0), 0.0)

    # 6-band modulation energy (4-24 Hz moving partial grain at 50 Hz frame rate)
    macro6 = mel_norm.reshape(n_frames, 6, 4).mean(axis=2)  # (T, 6)
    if n_frames >= 12:
        sos = _mod_bandpass_sos(sr / float(hop_samples))
        mod_filt = sosfiltfilt(sos, macro6, axis=0).astype(np.float32)
        mod_energy = np.sqrt(uniform_filter1d(mod_filt * mod_filt, size=5, axis=0) + 1e-8)
    else:
        mod_energy = np.zeros((n_frames, 6), dtype=np.float32)
    mod_energy = np.clip(mod_energy * 2.0, 0.0, 5.0)

    # 4-band sub-band delta RMS (LF, LM, HM, HF)
    sub4 = mel_norm.reshape(n_frames, 4, 6).mean(axis=2)  # (T, 4)
    delta_sub4 = np.zeros_like(sub4)
    if n_frames > 1:
        delta_sub4[1:] = np.clip((sub4[1:] - sub4[:-1]) * 3.0, -5.0, 5.0)

    # Assemble 48-dim matrix
    matrix = np.concatenate(
        [
            mel_norm.astype(np.float32),
            np.stack(
                [
                    rms_db_norm,
                    skew,
                    kurt,
                    crest,
                    zcr,
                    hf_lf_ratio,
                    h2_h1,
                    h3_h1,
                    h4_h1,
                    phase_coh,
                    odd_even,
                    interharm_noise,
                    spectral_flux,
                    centroid_vel,
                ],
                axis=1,
            ).astype(np.float32),
            mod_energy.astype(np.float32),
            delta_sub4.astype(np.float32),
        ],
        axis=1,
    )
    matrix = np.nan_to_num(matrix, nan=0.0, posinf=0.0, neginf=0.0).astype(np.float32)

    return AudioFrameFeatures(
        sample_rate=sr,
        hop_samples=hop_samples,
        times_s=times_s,
        feature_dim=matrix.shape[1],
        feature_names=list(FEATURE_NAMES),
        matrix=matrix,
    )
