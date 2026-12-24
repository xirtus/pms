"""Pure NumPy/SciPy Weighted Prediction Error (WPE) blind dereverberation & room profiler.

Implements single- and multi-channel WPE (Nakatani et al., 2010) in the STFT domain
(n_fft=1024, hop=256) using iterative reweighted ridge regression with zero external
dependencies beyond NumPy and SciPy. Simultaneously estimates band-wise RT60,
wet-to-dry ratio, and the closest SexOS/PMS `AcousticStagePreset`.
"""
from __future__ import annotations

import warnings
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Dict, Optional, Tuple, Union

import numpy as np
from scipy.io import wavfile
from scipy.io.wavfile import WavFileWarning
from scipy.signal import istft, resample_poly, stft

STAGE_PRESETS = ("StudioBooth", "RecitalWood", "StoneChapel", "ScoringStage")


@dataclass
class RoomProfile:
    """Estimated acoustic room parameters matching `src/reverb.rs` `AcousticStagePreset`."""

    rt60_low_s: float
    rt60_mid_s: float
    rt60_high_s: float
    wet_to_dry_db: float
    recommended_stage_preset: str
    drr_db: float = 0.0
    env_mod_depth_before: float = 0.0
    env_mod_depth_after: float = 0.0

    def to_dict(self) -> Dict[str, object]:
        return asdict(self)


def load_wav_mono(
    path: Union[str, Path],
    sr_target: int = 48000,
    max_dur_s: Optional[float] = None,
) -> Tuple[np.ndarray, int]:
    """Load a WAV file as float64 mono in [-1, 1], optionally truncated and resampled."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", WavFileWarning)
        sr, data = wavfile.read(str(path))
    if np.issubdtype(data.dtype, np.integer):
        max_val = float(np.iinfo(data.dtype).max)
        x = data.astype(np.float64) / max_val
    else:
        x = data.astype(np.float64)
    if x.ndim == 2:
        x = np.mean(x, axis=1)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    if max_dur_s is not None and max_dur_s > 0.0:
        n_max = int(round(max_dur_s * sr))
        x = x[:n_max]
    if sr != sr_target and len(x) > 0:
        from math import gcd

        g = gcd(int(sr), int(sr_target))
        x = resample_poly(x, int(sr_target) // g, int(sr) // g)
        sr = sr_target
    return np.ascontiguousarray(x, dtype=np.float64), int(sr)


def envelope_modulation_depth(
    x: np.ndarray,
    sr: int = 48000,
    frame_ms: float = 20.0,
) -> float:
    """Compute amplitude envelope modulation depth (higher = crisper, less reverb smearing).

    Measures the normalized dynamic contrast (std / mean) of the active-signal RMS
    envelope in the 1–12 Hz musical articulation band. Reverberation fills in valleys
    between notes and reduces modulation depth; WPE restores articulation contrast.
    """
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1)
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
    hop = max(1, int(round(sr * frame_ms * 1e-3)))
    n_frames = len(arr) // hop
    if n_frames < 8:
        return 0.0
    trimmed = arr[: n_frames * hop].reshape(n_frames, hop)
    rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-12)
    # Focus on active frames above -45 dB relative to peak
    peak = float(np.max(rms))
    if peak <= 1e-9:
        return 0.0
    active = rms[rms > peak * 10.0 ** (-45.0 / 20.0)]
    if len(active) < 8:
        active = rms
    mean_v = float(np.mean(active))
    if mean_v <= 1e-12:
        return 0.0
    # Smooth slightly with 3-frame Hann to suppress single-frame noise
    if len(active) >= 5:
        k = np.array([0.25, 0.5, 0.25], dtype=np.float64)
        active = np.convolve(active, k, mode="same")
    return float(np.std(active) / (np.mean(active) + 1e-12))


def _wpe_single_channel(
    y: np.ndarray,
    sr: int,
    taps: int,
    delay: int,
    iterations: int,
    n_fft: int,
    hop: int,
    eps: float,
    psd_context: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Run single-channel WPE in STFT domain. Returns (x_dry, freqs, Y, X, Z)."""
    y = np.nan_to_num(np.asarray(y, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    n_samples = len(y)
    freqs, _, Y = stft(
        y,
        fs=sr,
        window="hann",
        nperseg=n_fft,
        noverlap=n_fft - hop,
        boundary="zeros",
        padded=True,
    )
    Y = np.asarray(Y, dtype=np.complex128)
    n_freq, n_frames = Y.shape

    if n_frames <= delay + taps + 2 or float(np.max(np.abs(y))) <= 1e-12:
        Z = np.zeros_like(Y)
        return y.copy(), freqs, Y, Y.copy(), Z

    # Build delayed observation tensor Y_tilde: shape (F, L, T)
    Y_tilde = np.zeros((n_freq, taps, n_frames), dtype=np.complex128)
    for k in range(taps):
        shift = delay + k
        if shift < n_frames:
            Y_tilde[:, k, shift:] = Y[:, : n_frames - shift]

    X = Y.copy()
    eye = np.eye(taps, dtype=np.complex128)[None, :, :]
    mean_bin_pow = np.mean(np.abs(Y) ** 2, axis=1, keepdims=True) + eps

    for _ in range(max(1, int(iterations))):
        power = np.nan_to_num(np.abs(X) ** 2, nan=0.0, posinf=1e12, neginf=0.0)  # (F, T)
        if psd_context > 0 and n_frames > 2 * psd_context + 1:
            kernel = np.ones(2 * psd_context + 1, dtype=np.float64) / (2 * psd_context + 1)
            # Fast cumulative-sum moving average along time axis
            pad = psd_context
            p_pad = np.pad(power, ((0, 0), (pad, pad)), mode="edge")
            csum = np.cumsum(p_pad, axis=1)
            csum = np.pad(csum, ((0, 0), (1, 0)), mode="constant")
            power = (csum[:, 2 * pad + 1 :] - csum[:, : -(2 * pad + 1)]) * kernel[0]

        # Floor variance to prevent silent frames from dominating the weighted LS solve
        floor = np.maximum(eps, 1e-4 * mean_bin_pow)
        inv_var = 1.0 / np.maximum(power, floor)  # (F, T)
        inv_var = np.nan_to_num(inv_var, nan=0.0, posinf=1.0 / eps, neginf=0.0)

        # Weighted correlation R (F, L, L) and cross-correlation p (F, L)
        Y_tilde_w = Y_tilde * inv_var[:, None, :]
        R = np.einsum("flt,fmt->flm", Y_tilde_w, Y_tilde.conj(), optimize=True)
        p = np.einsum("flt,ft->fl", Y_tilde_w, Y.conj(), optimize=True)
        R = np.nan_to_num(R, nan=0.0, posinf=0.0, neginf=0.0)
        p = np.nan_to_num(p, nan=0.0, posinf=0.0, neginf=0.0)

        # Adaptive ridge loading for numerical stability across all bins
        trace_mean = np.maximum(0.0, np.real(np.einsum("fll->f", R)) / float(taps))
        reg = np.maximum(1e-8, 1e-3 * trace_mean)[:, None, None] * eye
        R_reg = R + reg

        # Solve R_f g_f = p_f for all frequency bins in one batched call, with safe fallback
        try:
            g = np.linalg.solve(R_reg, p[:, :, None])[:, :, 0]  # (F, L)
        except np.linalg.LinAlgError:
            g = np.zeros((n_freq, taps), dtype=np.complex128)
            for f_idx in range(n_freq):
                try:
                    g[f_idx] = np.linalg.solve(R_reg[f_idx], p[f_idx])
                except np.linalg.LinAlgError:
                    g[f_idx] = np.linalg.lstsq(R_reg[f_idx], p[f_idx], rcond=None)[0]
        if not np.all(np.isfinite(g)):
            g = np.nan_to_num(g, nan=0.0, posinf=0.0, neginf=0.0)

        # Predict late reverberation tail Z_{f,t} = g_f^H y_tilde_{f,t}
        Z = np.einsum("fl,flt->ft", g.conj(), Y_tilde, optimize=True)
        X = np.nan_to_num(Y - Z, nan=0.0, posinf=0.0, neginf=0.0)

    _, x_dry = istft(
        X,
        fs=sr,
        window="hann",
        nperseg=n_fft,
        noverlap=n_fft - hop,
        boundary=True,
    )
    x_dry = np.nan_to_num(np.real(x_dry), nan=0.0, posinf=0.0, neginf=0.0)
    if len(x_dry) >= n_samples:
        x_dry = x_dry[:n_samples]
    else:
        x_dry = np.pad(x_dry, (0, n_samples - len(x_dry)))

    Z = Y - X
    return x_dry, freqs, Y, X, Z


def _estimate_band_rt60(
    mag_sq: np.ndarray,
    rev_sq: np.ndarray,
    dry_sq: np.ndarray,
    frame_dt: float,
) -> Tuple[float, float]:
    """Blindly estimate band RT60 (seconds) and valley-based wet/dry ratio.

    Uses the physical lower-bound theorem of blind reverberation estimation:
    a performer can decay slower than the room (diminuendo), never faster than
    the room's own impulse response. Thus the lower quartile (25th percentile)
    of monotonic free-decay RT60s isolates the room RT60 without being fooled
    by sustained harmonic notes.
    """
    band_e = np.mean(mag_sq, axis=0)
    if len(band_e) < 12 or float(np.max(band_e)) <= 1e-12:
        return 0.32, 0.05

    # Smooth energy envelope (~35 ms window) to reveal clean free-decay slopes
    win = max(3, int(round(0.035 / frame_dt)))
    kernel = np.ones(win, dtype=np.float64) / float(win)
    env = np.convolve(band_e, kernel, mode="same")
    peak = float(np.max(env))
    env_db = 10.0 * np.log10(np.maximum(env, peak * 1e-6))

    # Extract monotonic negative-slope decay segments (at least 75 ms, >= 4 dB drop)
    diff = np.diff(env_db)
    min_seg = max(3, int(round(0.075 / frame_dt)))
    rt60_samples = []
    decay_mask = np.zeros(len(band_e), dtype=bool)
    i = 0
    n = len(diff)
    while i < n:
        if diff[i] < -0.05:
            j = i
            while j < n and diff[j] < -0.01:
                j += 1
            seg_len = j - i
            if seg_len >= min_seg:
                drop_db = env_db[i] - env_db[j]
                dur_s = seg_len * frame_dt
                if drop_db >= 4.0 and dur_s > 0.06:
                    decay_rate = drop_db / dur_s  # dB/s
                    rt = 60.0 / max(decay_rate, 8.0)
                    if 0.12 <= rt <= 5.5:
                        rt60_samples.append(rt)
                        decay_mask[i : j + 1] = True
            i = j + 1
        else:
            i += 1

    # Measure reverberant energy specifically in decay frames vs direct peak frames
    if np.any(decay_mask):
        e_rev_decay = float(np.mean(rev_sq[:, decay_mask]))
        e_dry_all = float(np.mean(dry_sq)) + 1e-12
        valley_ratio = e_rev_decay / e_dry_all
    else:
        valley_ratio = float(np.percentile(env, 20) / (np.percentile(env, 90) + 1e-12))

    if rt60_samples:
        # 25th percentile captures the fastest physical free decays (= true room RT60)
        rt_est = float(np.percentile(rt60_samples, 25))
    else:
        # Fallback for completely flat continuous legato without any 4 dB drops
        rt_est = float(np.clip(0.30 + 1.5 * np.sqrt(max(valley_ratio, 0.0)), 0.25, 3.0))

    return float(np.clip(rt_est, 0.18, 5.0)), float(max(valley_ratio, 1e-6))


def _classify_stage_preset(
    rt60_low_s: float,
    rt60_mid_s: float,
    rt60_high_s: float,
    wet_to_dry_db: float,
) -> str:
    """Map estimated room acoustics to `src/reverb.rs` `AcousticStagePreset`."""
    hf_ratio = rt60_high_s / max(rt60_mid_s, 1e-3)

    if rt60_mid_s < 0.65:
        return "StudioBooth"
    if rt60_mid_s >= 1.40 or (rt60_mid_s >= 1.15 and wet_to_dry_db >= -3.0 and hf_ratio >= 0.72):
        return "StoneChapel"
    if rt60_mid_s >= 0.95 and hf_ratio < 0.76 and wet_to_dry_db < -2.0:
        return "ScoringStage"
    return "RecitalWood"


def wpe_dereverb(
    x: np.ndarray,
    sr: int = 48000,
    taps: int = 10,
    delay: int = 3,
    iterations: int = 3,
    n_fft: int = 1024,
    hop: int = 256,
    eps: float = 1e-6,
    psd_context: int = 1,
) -> Tuple[np.ndarray, RoomProfile]:
    """Blindly dereverberate audio using Weighted Prediction Error (WPE).

    Args:
        x: Mono `(N,)` or multi-channel `(N, C)` float audio array.
        sr: Sample rate in Hz (default 48000).
        taps: Prediction filter length L in STFT frames (default 10).
        delay: Prediction delay Delta in STFT frames (default 3, ~16 ms at 48 kHz/256 hop).
        iterations: Number of iterative reweighted ridge updates (default 3).
        n_fft: STFT FFT size (default 1024).
        hop: STFT hop size in samples (default 256).
        eps: Numerical variance floor.
        psd_context: Temporal context (+/- frames) for PSD variance smoothing.

    Returns:
        `(x_dry, room_profile)` where `x_dry` has the same shape as `x` and
        `room_profile` is a `RoomProfile` with band RT60s, wet-to-dry dB, and
        recommended `AcousticStagePreset`.
    """
    arr = np.nan_to_num(np.asarray(x, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    if arr.size == 0:
        empty_profile = RoomProfile(
            rt60_low_s=0.35,
            rt60_mid_s=0.35,
            rt60_high_s=0.30,
            wet_to_dry_db=-20.0,
            recommended_stage_preset="StudioBooth",
            drr_db=20.0,
        )
        return arr.copy(), empty_profile

    mod_before = envelope_modulation_depth(arr, sr=sr)

    if arr.ndim == 1:
        x_dry, freqs, Y, X, Z = _wpe_single_channel(
            arr, sr, taps, delay, iterations, n_fft, hop, eps, psd_context
        )
        Y_sq = np.abs(Y) ** 2
        X_sq = np.abs(X) ** 2
        Z_sq = np.abs(Z) ** 2
    elif arr.ndim == 2:
        channels = []
        Y_sq_acc = None
        X_sq_acc = None
        Z_sq_acc = None
        freqs = None
        for ch in range(arr.shape[1]):
            c_dry, freqs, Y, X, Z = _wpe_single_channel(
                arr[:, ch], sr, taps, delay, iterations, n_fft, hop, eps, psd_context
            )
            channels.append(c_dry)
            if Y_sq_acc is None:
                Y_sq_acc = np.abs(Y) ** 2
                X_sq_acc = np.abs(X) ** 2
                Z_sq_acc = np.abs(Z) ** 2
            else:
                Y_sq_acc += np.abs(Y) ** 2
                X_sq_acc += np.abs(X) ** 2
                Z_sq_acc += np.abs(Z) ** 2
        x_dry = np.stack(channels, axis=1)
        Y_sq = Y_sq_acc / float(arr.shape[1])
        X_sq = X_sq_acc / float(arr.shape[1])
        Z_sq = Z_sq_acc / float(arr.shape[1])
    else:
        raise ValueError(f"Expected 1D or 2D audio array, got shape {arr.shape}")

    mod_after = envelope_modulation_depth(x_dry, sr=sr)

    # Estimate band-wise RT60 and overall wet-to-dry ratio
    frame_dt = float(hop) / float(sr)
    low_mask = (freqs >= 125.0) & (freqs < 500.0)
    mid_mask = (freqs >= 500.0) & (freqs < 2000.0)
    high_mask = (freqs >= 2000.0) & (freqs <= min(8000.0, 0.48 * sr))

    rt60_low, vr_low = _estimate_band_rt60(Y_sq[low_mask], Z_sq[low_mask], X_sq[low_mask], frame_dt)
    rt60_mid, vr_mid = _estimate_band_rt60(Y_sq[mid_mask], Z_sq[mid_mask], X_sq[mid_mask], frame_dt)
    rt60_high, vr_high = _estimate_band_rt60(Y_sq[high_mask], Z_sq[high_mask], X_sq[high_mask], frame_dt)

    # Valley-weighted wet-to-dry ratio (dB), calibrated against decay-tail energy
    weighted_vr = 0.25 * vr_low + 0.50 * vr_mid + 0.25 * vr_high
    wet_to_dry_db = float(np.clip(10.0 * np.log10(max(weighted_vr, 1e-6)), -24.0, 12.0))
    drr_db = -wet_to_dry_db

    preset = _classify_stage_preset(rt60_low, rt60_mid, rt60_high, wet_to_dry_db)

    profile = RoomProfile(
        rt60_low_s=round(rt60_low, 4),
        rt60_mid_s=round(rt60_mid, 4),
        rt60_high_s=round(rt60_high, 4),
        wet_to_dry_db=round(wet_to_dry_db, 3),
        recommended_stage_preset=preset,
        drr_db=round(drr_db, 3),
        env_mod_depth_before=round(mod_before, 4),
        env_mod_depth_after=round(mod_after, 4),
    )

    if np.asarray(x).dtype == np.float32:
        x_dry = x_dry.astype(np.float32)
    return x_dry, profile
