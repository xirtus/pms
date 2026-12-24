"""Self-supervised JEPA Inverse-Dynamics Performance Extractor (WB5).

Maps acoustic/latent frame transitions `(z_t, z_{t+1}) -> u_t` to physically smooth
PMS/VOX performance control curves:
  - `f0_hz` (dereverberated YIN/CMNDF + Viterbi octave-jump guard)
  - `cc11_expr` (with legato-slur / connected-bow floor guard)
  - `brassiness`, `bow_pressure`, `breath_noise`, `formant` (strictly low-pass
    smoothed & slew-limited to human anatomical bandwidth <= 4-6 Hz)

Trains directly from real `pms_bench` self-supervised rollouts, serializes cleanly
as `.npz`, and exports ready-to-render `.events` scripts.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from scipy.signal import butter, filtfilt, medfilt

from .dereverb import RoomProfile, load_wav_mono, wpe_dereverb

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INV_CACHE_DIR = REPO_ROOT / "docs" / "amok" / "soma-audio-jepa-pms-vox"

CONTROL_NAMES: Tuple[str, ...] = (
    "cc11_expr",
    "brassiness",
    "bow_pressure",
    "breath_noise",
    "formant",
)

# Per-control anatomical bandwidth (Hz) and hard slew-rate ceilings (units / second)
CONTROL_SMOOTH_CFG: Dict[str, Tuple[float, float]] = {
    "cc11_expr": (5.5, 6.0),
    "brassiness": (4.0, 4.5),
    "bow_pressure": (4.0, 4.5),
    "breath_noise": (4.0, 4.5),
    "formant": (3.8, 4.2),  # Strictly <= 5.0 / s (zero 10/s synth knob-twist)
}


def instrument_family(instrument: str) -> str:
    """Classify PMS instrument ID into acoustic family for control mapping."""
    inst = instrument.lower()
    if any(k in inst for k in ("soprano", "alto", "tenor_rock", "choir", "opera", "vocal", "diva")):
        return "vocals"
    if any(k in inst for k in ("cello", "violin", "viola", "double_bass", "solo_bass", "erhu")):
        return "strings"
    if any(k in inst for k in ("flute", "piccolo", "recorder")):
        return "flutes"
    if any(k in inst for k in ("sax", "clarinet", "oboe", "bassoon")):
        return "reeds"
    return "brass"


def instrument_pitch_range_midi(instrument: str) -> Tuple[int, int]:
    """Return playable MIDI pitch range for pitch tracking and rollout generation."""
    inst = instrument.lower()
    if "soprano" in inst:
        return (60, 84)
    if "alto" in inst:
        return (53, 77)
    if "tenor_rock" in inst:
        return (48, 72)
    if "opera" in inst or "diva" in inst:
        return (57, 86)
    if "choir" in inst:
        return (48, 79)
    if "cello" in inst:
        return (36, 76)
    if "violin" in inst:
        return (55, 93)
    if "viola" in inst:
        return (48, 84)
    if "flugelhorn" in inst or "trumpet" in inst:
        return (52, 82)
    if "horn" in inst:
        return (41, 77)
    if "trombone" in inst:
        return (40, 72)
    if "tuba" in inst:
        return (28, 60)
    if "flute" in inst:
        return (60, 96)
    return (40, 84)


def instrument_pms_controls(instrument: str) -> Dict[str, str]:
    """Map canonical inverse-dynamics control names to real `pms_bench` `set` IDs."""
    fam = instrument_family(instrument)
    if fam == "vocals":
        return {
            "breath_noise": "breathiness",
            "formant": "mouth_opening",
        }
    if fam == "strings":
        return {
            "bow_pressure": "bow_pressure",
            "breath_noise": "bow_noise",
            "formant": "brightness",
        }
    if fam == "flutes":
        return {
            "breath_noise": "breath_noise",
            "formant": "formant",
        }
    if fam == "reeds":
        return {
            "breath_noise": "breath_noise",
            "formant": "brightness",
        }
    # Brass (bb_flugelhorn, trumpets, horns, trombones, tuba)
    return {
        "brassiness": "brassiness",
        "breath_noise": "breath_noise",
        "formant": "formant",
    }


def _hz_to_mel(hz: np.ndarray) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + hz / 700.0)


def _mel_to_hz(mel: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (mel / 2595.0) - 1.0)


def _mel_filterbank(sr: int, n_fft: int, n_mels: int = 16, fmin: float = 60.0, fmax: float = 14000.0) -> np.ndarray:
    fmax = min(fmax, 0.48 * sr)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    mels = np.linspace(_hz_to_mel(np.array([fmin]))[0], _hz_to_mel(np.array([fmax]))[0], n_mels + 2)
    pts = _mel_to_hz(mels)
    fb = np.zeros((n_mels, len(freqs)), dtype=np.float64)
    for m in range(n_mels):
        left, center, right = pts[m], pts[m + 1], pts[m + 2]
        up = (freqs - left) / max(center - left, 1e-9)
        down = (right - freqs) / max(right - center, 1e-9)
        fb[m] = np.maximum(0.0, np.minimum(up, down))
        s = np.sum(fb[m])
        if s > 0:
            fb[m] /= s
    return fb


def extract_frame_features(
    x: np.ndarray,
    sr: int = 48000,
    hop_ms: float = 20.0,
    win_ms: float = 42.6667,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Extract lightweight, deterministic multi-physics frame features `[T, 32]`.

    Returns `(times_s, Z, rms_db)`.
    """
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1)
    hop = max(1, int(round(sr * hop_ms * 1e-3)))
    win = max(hop, 1 << int(np.ceil(np.log2(max(256, int(round(sr * win_ms * 1e-3)))))))
    if len(arr) < win:
        arr = np.pad(arr, (0, win - len(arr)))

    n_frames = 1 + (len(arr) - win) // hop
    idx = np.arange(win)[None, :] + (np.arange(n_frames) * hop)[:, None]
    frames = arr[idx]  # (T, W)
    times_s = (np.arange(n_frames) * hop + 0.5 * win) / float(sr)

    # Time-domain physics: RMS, skewness, kurtosis, ZCR
    mean_f = np.mean(frames, axis=1, keepdims=True)
    centered = frames - mean_f
    rms = np.sqrt(np.mean(centered * centered, axis=1) + 1e-12)
    rms_db = 20.0 * np.log10(np.maximum(rms, 1e-6))
    norm_f = centered / (rms[:, None] + 1e-9)
    skew = np.clip(np.mean(norm_f ** 3, axis=1), -6.0, 6.0)
    kurt = np.clip(np.mean(norm_f ** 4, axis=1) - 3.0, -3.0, 15.0)
    zcr = np.mean(np.abs(np.diff(np.signbit(centered), axis=1)), axis=1)

    # Spectral physics
    hann = np.hanning(win)[None, :]
    spec = np.abs(np.fft.rfft(centered * hann, n=win, axis=1)) + 1e-12
    power = spec * spec
    freqs = np.fft.rfftfreq(win, d=1.0 / sr)
    p_sum = np.sum(power, axis=1) + 1e-12

    # 16 log-mel bands
    fb = _mel_filterbank(sr, win, n_mels=16)
    mel_e = np.log10(np.maximum(power @ fb.T, 1e-12))

    # Spectral moments & flux
    centroid = np.sum(power * freqs[None, :], axis=1) / p_sum
    log_centroid = np.log2(np.maximum(centroid, 40.0) / 440.0)
    bw = np.sqrt(np.sum(power * (freqs[None, :] - centroid[:, None]) ** 2, axis=1) / p_sum)
    log_bw = np.log2(np.maximum(bw, 20.0) / 440.0)

    csum = np.cumsum(power, axis=1)
    roll_idx = np.argmax(csum >= 0.85 * p_sum[:, None], axis=1)
    log_rolloff = np.log2(np.maximum(freqs[roll_idx], 40.0) / 440.0)

    # Spectral flatness (geometric / arithmetic mean)
    flatness = np.exp(np.mean(np.log(power + 1e-12), axis=1)) / (np.mean(power, axis=1) + 1e-12)
    flatness = np.clip(flatness, 0.0, 1.0)

    # Spectral flux
    spec_norm = spec / (np.linalg.norm(spec, axis=1, keepdims=True) + 1e-9)
    flux = np.zeros(n_frames, dtype=np.float64)
    if n_frames > 1:
        flux[1:] = np.linalg.norm(np.maximum(spec_norm[1:] - spec_norm[:-1], 0.0), axis=1)

    # Subband energy ratios (breath/bow noise, brassiness, formant balance)
    def _band_e(f0: float, f1: float) -> np.ndarray:
        m = (freqs >= f0) & (freqs < f1)
        if not np.any(m):
            return np.full(n_frames, 1e-12)
        return np.sum(power[:, m], axis=1) + 1e-12

    e_low = _band_e(80.0, 500.0)
    e_mid = _band_e(500.0, 2000.0)
    e_hi = _band_e(4000.0, min(14000.0, 0.48 * sr))
    e_brass = _band_e(1800.0, 6000.0)
    e_f1 = _band_e(350.0, 950.0)
    e_f2 = _band_e(950.0, 2400.0)
    e_f3 = _band_e(2400.0, 5500.0)

    hf_noise_ratio = np.log10(e_hi / p_sum)
    mid_low_tilt = np.log10(e_mid / e_low)
    brass_ratio = np.log10(e_brass / (e_low + e_mid))
    f1_ratio = np.log10(e_f1 / p_sum)
    f2_ratio = np.log10(e_f2 / p_sum)
    f3_ratio = np.log10(e_f3 / p_sum)

    # Periodicity proxy via normalized autocorrelation peak in [2ms..20ms]
    n_fft_ac = 2 * win
    F_ac = np.fft.rfft(centered, n=n_fft_ac, axis=1)
    ac = np.fft.irfft(F_ac * np.conj(F_ac), n=n_fft_ac, axis=1)[:, : win // 2]
    ac0 = np.maximum(ac[:, 0], 1e-12)
    lag_lo = max(2, int(sr / 1400.0))
    lag_hi = min(win // 2 - 1, int(sr / 55.0))
    if lag_hi > lag_lo:
        periodicity = np.clip(np.max(ac[:, lag_lo:lag_hi], axis=1) / ac0, 0.0, 1.0)
    else:
        periodicity = np.zeros(n_frames, dtype=np.float64)

    scalars = np.column_stack(
        [
            rms_db / 60.0,
            log_centroid,
            log_bw,
            log_rolloff,
            flatness,
            flux,
            hf_noise_ratio,
            mid_low_tilt,
            brass_ratio,
            f1_ratio,
            f2_ratio,
            f3_ratio,
            skew,
            kurt / 5.0,
            zcr,
            periodicity,
        ]
    )
    Z = np.concatenate([mel_e, scalars], axis=1).astype(np.float64)
    return times_s, Z, rms_db


def track_f0_viterbi(
    x: np.ndarray,
    sr: int = 48000,
    hop_ms: float = 20.0,
    fmin: float = 55.0,
    fmax: float = 1200.0,
    unvoiced_thresh: float = 0.28,
    silence_db: float = -48.0,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Track fundamental frequency with YIN CMNDF + Viterbi octave-jump guard.

    Returns `(times_s, f0_hz, voiced_mask)`. Unvoiced frames have `f0_hz == 0.0`.
    """
    arr = np.asarray(x, dtype=np.float64)
    if arr.ndim == 2:
        arr = np.mean(arr, axis=1)

    hop = max(1, int(round(sr * hop_ms * 1e-3)))
    tau_max = int(np.ceil(sr / max(fmin, 30.0)))
    tau_min = max(2, int(np.floor(sr / max(fmax, fmin + 10.0))))
    half_w = max(tau_max + 4, 1024)
    win = 2 * half_w
    if len(arr) < win:
        arr = np.pad(arr, (0, win - len(arr)))

    n_frames = 1 + (len(arr) - win) // hop
    times_s = (np.arange(n_frames) * hop + 0.5 * win) / float(sr)

    peak_rms = np.sqrt(np.mean(arr * arr) + 1e-12)
    silence_rms = max(1e-5, peak_rms * 10.0 ** (silence_db / 20.0))

    n_fft = 1 << int(np.ceil(np.log2(win + half_w)))
    max_k = 6  # top-K voiced candidates per frame + 1 unvoiced state

    cand_f0 = np.zeros((n_frames, max_k + 1), dtype=np.float64)
    cand_midi = np.zeros((n_frames, max_k + 1), dtype=np.float64)
    cand_cost = np.full((n_frames, max_k + 1), 10.0, dtype=np.float64)

    for t in range(n_frames):
        s = t * hop
        frame = arr[s : s + win]
        frame = frame - np.mean(frame)
        rms = float(np.sqrt(np.mean(frame * frame) + 1e-12))

        if rms < silence_rms:
            cand_cost[t, max_k] = 0.01  # unvoiced
            continue

        # Fast FFT-based YIN difference function d(tau) for tau in [0, half_w)
        w1 = frame[:half_w]
        sq = frame * frame
        cs = np.concatenate([[0.0], np.cumsum(sq)])
        e1 = cs[half_w]
        e2 = cs[half_w : 2 * half_w] - cs[:half_w]

        F1 = np.fft.rfft(w1, n=n_fft)
        F2 = np.fft.rfft(frame, n=n_fft)
        xcorr = np.fft.irfft(np.conj(F1) * F2, n=n_fft)[:half_w]
        d = np.maximum(0.0, e1 + e2 - 2.0 * xcorr)

        # Cumulative mean normalized difference function (CMNDF)
        cmndf = np.ones(half_w, dtype=np.float64)
        running = np.cumsum(d[1:])
        lags = np.arange(1, half_w, dtype=np.float64)
        cmndf[1:] = np.where(running > 1e-12, d[1:] * lags / np.maximum(running, 1e-12), 1.0)

        # Find local minima in [tau_min, tau_max]
        lo = max(2, tau_min)
        hi = min(half_w - 2, tau_max)
        seg = cmndf[lo:hi]
        if len(seg) < 3:
            cand_cost[t, max_k] = 0.05
            continue

        is_min = (seg[1:-1] <= seg[:-2]) & (seg[1:-1] <= seg[2:])
        min_idxs = np.where(is_min)[0] + lo + 1
        if len(min_idxs) == 0:
            min_idxs = np.array([lo + int(np.argmin(seg))])

        # Sort minima by CMNDF value and keep top max_k
        order = np.argsort(cmndf[min_idxs])[:max_k]
        chosen = min_idxs[order]

        for j, tau in enumerate(chosen):
            val = float(cmndf[tau])
            # Parabolic interpolation around tau for sub-sample precision
            y0, y1, y2 = cmndf[tau - 1], cmndf[tau], cmndf[tau + 1]
            denom = y0 - 2.0 * y1 + y2
            delta = 0.5 * (y0 - y2) / denom if abs(denom) > 1e-12 else 0.0
            delta = float(np.clip(delta, -0.5, 0.5))
            tau_ref = max(1.0, float(tau) + delta)
            hz = float(sr) / tau_ref
            cand_f0[t, j] = hz
            cand_midi[t, j] = 69.0 + 12.0 * np.log2(max(hz, 1.0) / 440.0)
            cand_cost[t, j] = val

        cand_cost[t, max_k] = unvoiced_thresh

    # Viterbi dynamic programming with explicit octave-jump penalty
    n_states = max_k + 1
    dp = np.full((n_frames, n_states), 1e9, dtype=np.float64)
    back = np.zeros((n_frames, n_states), dtype=np.int32)
    dp[0] = cand_cost[0]

    for t in range(1, n_frames):
        prev_dp = dp[t - 1]
        for s_cur in range(n_states):
            c_cur = cand_cost[t, s_cur]
            if c_cur >= 9.0:
                continue
            best_val = 1e9
            best_prev = max_k
            cur_voiced = s_cur < max_k
            m_cur = cand_midi[t, s_cur]

            for s_prev in range(n_states):
                if prev_dp[s_prev] >= 1e8:
                    continue
                prev_voiced = s_prev < max_k
                if cur_voiced and prev_voiced:
                    dm = abs(m_cur - cand_midi[t - 1, s_prev])
                    trans = 0.035 * dm
                    # Strong octave-jump guard (~12 semitones or >= 10.5 semitones in 20 ms)
                    if abs(dm - 12.0) < 1.6 or abs(dm - 24.0) < 2.0:
                        trans += 0.70
                    elif dm > 9.0:
                        trans += 0.35
                elif cur_voiced != prev_voiced:
                    trans = 0.16
                else:
                    trans = 0.0

                tot = prev_dp[s_prev] + trans + c_cur
                if tot < best_val:
                    best_val = tot
                    best_prev = s_prev

            dp[t, s_cur] = best_val
            back[t, s_cur] = best_prev

    states = np.zeros(n_frames, dtype=np.int32)
    states[-1] = int(np.argmin(dp[-1]))
    for t in range(n_frames - 2, -1, -1):
        states[t] = back[t + 1, states[t + 1]]

    f0_hz = np.zeros(n_frames, dtype=np.float64)
    voiced = np.zeros(n_frames, dtype=bool)
    for t in range(n_frames):
        st = states[t]
        if st < max_k and cand_f0[t, st] > 0.0:
            f0_hz[t] = cand_f0[t, st]
            voiced[t] = True

    # 3-frame median smoothing on contiguous voiced runs to eliminate isolated glitches
    if n_frames >= 5:
        i = 0
        while i < n_frames:
            if voiced[i]:
                j = i
                while j < n_frames and voiced[j]:
                    j += 1
                if j - i >= 3:
                    f0_hz[i:j] = medfilt(f0_hz[i:j], kernel_size=3)
                i = j
            else:
                i += 1

    return times_s, f0_hz, voiced


def f0_stability_metrics(f0_hz: np.ndarray, voiced: np.ndarray) -> Dict[str, float]:
    """Compute pitch-tracking stability diagnostics (octave-jump rate, median jitter)."""
    v_idx = np.where(voiced & (f0_hz > 0.0))[0]
    if len(v_idx) < 3:
        return {
            "voiced_ratio": float(np.mean(voiced)) if len(voiced) else 0.0,
            "octave_jump_rate": 1.0,
            "median_step_cents": 1200.0,
        }
    midi = 69.0 + 12.0 * np.log2(f0_hz[v_idx] / 440.0)
    # Only compare adjacent frames (t, t+1) that are both voiced
    adj = np.diff(v_idx) == 1
    if not np.any(adj):
        return {
            "voiced_ratio": float(np.mean(voiced)),
            "octave_jump_rate": 0.0,
            "median_step_cents": 0.0,
        }
    dm = np.abs(np.diff(midi)[adj])
    octave_jumps = np.sum((dm >= 10.5) & (dm <= 13.5)) + np.sum(dm >= 22.0)
    return {
        "voiced_ratio": float(np.mean(voiced)),
        "octave_jump_rate": float(octave_jumps / max(1, len(dm))),
        "median_step_cents": float(np.median(dm) * 100.0),
    }


def smooth_anatomical_curve(
    curve: np.ndarray,
    fps: float,
    cutoff_hz: float = 4.0,
    max_slew_per_s: float = 4.5,
    lo: float = 0.0,
    hi: float = 1.0,
) -> np.ndarray:
    """Zero-phase low-pass filter + hard slew-rate limiter for human-realistic curves."""
    y = np.clip(np.asarray(curve, dtype=np.float64), lo, hi)
    if len(y) < 2:
        return y

    nyq = 0.5 * fps
    if len(y) >= 12 and 0.1 < cutoff_hz < 0.85 * nyq:
        b, a = butter(2, cutoff_hz / nyq, btype="low")
        padlen = min(len(y) - 1, 3 * max(len(a), len(b)))
        y = filtfilt(b, a, y, padlen=padlen)
        y = np.clip(y, lo, hi)

    # Hard slew-rate guard: |du/dt| <= max_slew_per_s everywhere
    max_step = float(max_slew_per_s) / max(float(fps), 1e-6)
    out = y.copy()
    for t in range(1, len(out)):
        diff = out[t] - out[t - 1]
        if diff > max_step:
            out[t] = out[t - 1] + max_step
        elif diff < -max_step:
            out[t] = out[t - 1] - max_step
    return np.clip(out, lo, hi)


def apply_legato_cc11_guard(
    cc11: np.ndarray,
    voiced: np.ndarray,
    rms_db: np.ndarray,
    floor: float = 0.22,
    bridge_gap_frames: int = 2,
) -> np.ndarray:
    """Prevent CC11 expression from dropping to 0 mid-slur or during connected bowing."""
    out = np.asarray(cc11, dtype=np.float64).copy()
    n = len(out)
    if n == 0:
        return out

    # Bridge tiny 1-2 frame voicing dropouts inside legato phrases
    slur_mask = voiced.astype(bool).copy()
    i = 0
    while i < n:
        if not slur_mask[i]:
            j = i
            while j < n and not slur_mask[j]:
                j += 1
            if i > 0 and j < n and (j - i) <= bridge_gap_frames:
                slur_mask[i:j] = True
            i = j
        else:
            i += 1

    peak_db = float(np.max(rms_db)) if n else -60.0
    active_energy = rms_db > (peak_db - 36.0)
    guard = slur_mask & active_energy
    out[guard] = np.maximum(out[guard], floor)
    return np.clip(out, 0.0, 1.0)


def max_slew_rate(curve: np.ndarray, fps: float) -> float:
    """Compute maximum absolute slew rate |du/dt| in units per second."""
    arr = np.asarray(curve, dtype=np.float64)
    if len(arr) < 2:
        return 0.0
    return float(np.max(np.abs(np.diff(arr))) * fps)


def _build_transition_matrix(Z: np.ndarray) -> np.ndarray:
    """Construct `(z_t, z_{t+1}, z_{t+1} - z_t)` transition features for each frame `t`."""
    T, D = Z.shape
    if T == 0:
        return np.zeros((0, 3 * D), dtype=np.float64)
    if T == 1:
        z0 = Z[0:1]
        return np.concatenate([z0, z0, np.zeros_like(z0)], axis=1)
    Z_next = np.vstack([Z[1:], Z[-1:]])
    return np.concatenate([Z, Z_next, Z_next - Z], axis=1)


def _generate_rollout_trajectories(
    instrument: str,
    n_rollouts: int,
    dur_s: float,
    fps: float,
    seed: int = 42,
) -> List[Dict[str, Any]]:
    """Generate smooth, physically realistic ground-truth control rollouts."""
    rng = np.random.default_rng(seed)
    midi_lo, midi_hi = instrument_pitch_range_midi(instrument)
    sweet_lo = min(midi_hi - 4, midi_lo + 4)
    sweet_hi = max(sweet_lo + 4, midi_hi - 8)
    n_frames = max(10, int(round(dur_s * fps)))
    t_grid = np.arange(n_frames, dtype=np.float64) / fps

    rollouts: List[Dict[str, Any]] = []
    for r in range(n_rollouts):
        # 2 to 3 connected notes per rollout to cover legato + phrasing
        n_notes = int(rng.integers(2, 4))
        base_midi = int(rng.integers(sweet_lo, sweet_hi + 1))
        notes = []
        note_dur = (dur_s - 0.12) / n_notes
        cur_t = 0.04
        cur_m = base_midi
        for k in range(n_notes):
            if k > 0:
                step = int(rng.choice([-5, -3, -2, -1, 1, 2, 3, 5, 7]))
                cur_m = int(np.clip(cur_m + step, sweet_lo, sweet_hi))
            notes.append((cur_t, min(dur_s - 0.05, cur_t + note_dur * 0.96), cur_m))
            cur_t += note_dur

        def _smooth_curve(lo: float, hi: float, max_freq: float) -> np.ndarray:
            c0 = rng.uniform(lo + 0.15 * (hi - lo), hi - 0.15 * (hi - lo))
            a1 = rng.uniform(-0.35, 0.35) * (hi - lo)
            a2 = rng.uniform(-0.20, 0.20) * (hi - lo)
            f1 = rng.uniform(0.25, max_freq * 0.65)
            f2 = rng.uniform(0.50, max_freq)
            p1 = rng.uniform(0.0, 2.0 * np.pi)
            p2 = rng.uniform(0.0, 2.0 * np.pi)
            raw = c0 + a1 * np.sin(2.0 * np.pi * f1 * t_grid + p1) + a2 * np.sin(2.0 * np.pi * f2 * t_grid + p2)
            return np.clip(raw, lo, hi)

        controls = {
            "cc11_expr": _smooth_curve(0.32, 0.96, 1.4),
            "brassiness": _smooth_curve(0.15, 0.90, 1.2),
            "bow_pressure": _smooth_curve(0.20, 0.85, 1.2),
            "breath_noise": _smooth_curve(0.08, 0.75, 1.1),
            "formant": _smooth_curve(0.18, 0.85, 1.0),
        }
        rollouts.append(
            {
                "rollout_id": r,
                "seed": int(seed + 100 + r),
                "dur_s": float(dur_s),
                "times_s": t_grid,
                "notes": notes,
                "controls": controls,
            }
        )
    return rollouts


def _write_pms_clip_lines(
    lines: List[str],
    instrument: str,
    dur_s: float,
    out_wav: Union[str, Path],
    seed: int,
    notes: Sequence[Tuple[float, float, int]],
    times_s: np.ndarray,
    controls: Dict[str, np.ndarray],
    room_amount: float = 0.0,
) -> None:
    """Append a single `pms_bench` clip block to `lines`."""
    lines.append(f"clip {instrument} {dur_s:.4f} {out_wav} {seed}")
    lines.append(f"0.0000 set room {room_amount:.4f}")

    ctl_map = instrument_pms_controls(instrument)
    # Emit initial control states at t=0
    cc11_arr = controls["cc11_expr"]
    lines.append(f"0.0000 cc 11 {int(round(np.clip(cc11_arr[0], 0.0, 1.0) * 127))}")
    for canon_name, pms_id in ctl_map.items():
        if canon_name in controls:
            lines.append(f"0.0000 set {pms_id} {float(np.clip(controls[canon_name][0], 0.0, 1.0)):.4f}")

    # Emit notes
    for t_on, t_off, midi_note in notes:
        vel = int(np.clip(round(65 + 45 * cc11_arr[min(len(cc11_arr) - 1, int(t_on * 50))]), 45, 120))
        lines.append(f"{t_on:.4f} on {midi_note} {vel}")
        lines.append(f"{t_off:.4f} off {midi_note}")

    # Emit smooth control automation (~25 Hz for CC11, ~12.5 Hz for timbre controls)
    for i, t in enumerate(times_s):
        if i == 0:
            continue
        if i % 2 == 0:
            v11 = int(round(np.clip(cc11_arr[i], 0.0, 1.0) * 127))
            lines.append(f"{t:.4f} cc 11 {v11}")
        if i % 4 == 0:
            for canon_name, pms_id in ctl_map.items():
                if canon_name in controls:
                    val = float(np.clip(controls[canon_name][i], 0.0, 1.0))
                    lines.append(f"{t:.4f} set {pms_id} {val:.4f}")


class JepaInverseDynamics:
    """Self-supervised Inverse-Dynamics Performance Extractor `(z_t, z_{t+1}) -> u_t`."""

    def __init__(
        self,
        instrument: str = "bb_flugelhorn",
        sr: int = 48000,
        hop_ms: float = 20.0,
        n_hidden: int = 192,
        alpha: float = 12.0,
        seed: int = 1337,
    ) -> None:
        self.instrument = instrument
        self.sr = int(sr)
        self.hop_ms = float(hop_ms)
        self.fps = 1000.0 / self.hop_ms
        self.n_hidden = int(n_hidden)
        self.alpha = float(alpha)
        self.seed = int(seed)
        self.control_names: Tuple[str, ...] = CONTROL_NAMES

        # Learned parameters
        self.x_mean: Optional[np.ndarray] = None
        self.x_std: Optional[np.ndarray] = None
        self.W_in: Optional[np.ndarray] = None
        self.b_in: Optional[np.ndarray] = None
        self.W_out: Optional[np.ndarray] = None
        self.feature_dim: int = 0
        self.is_fitted: bool = False

    def _design_matrix(self, X: np.ndarray) -> np.ndarray:
        assert self.x_mean is not None and self.x_std is not None
        assert self.W_in is not None and self.b_in is not None
        X_std = (X - self.x_mean) / self.x_std
        H = np.tanh(X_std @ self.W_in + self.b_in)
        ones = np.ones((X_std.shape[0], 1), dtype=np.float64)
        return np.concatenate([X_std, H, ones], axis=1)

    def fit(
        self,
        Z_list: Sequence[np.ndarray],
        U_list: Sequence[np.ndarray],
        masks: Optional[Sequence[np.ndarray]] = None,
    ) -> Dict[str, float]:
        """Fit regularized Random-Feature MLP + Ridge inverse-dynamics map `(z_t, z_{t+1}) -> u_t`."""
        X_chunks = []
        U_chunks = []
        for idx, (Z, U) in enumerate(zip(Z_list, U_list)):
            T = min(len(Z), len(U))
            if T < 3:
                continue
            X = _build_transition_matrix(Z[:T])
            u = U[:T]
            if masks is not None and masks[idx] is not None:
                m = masks[idx][:T].astype(bool)
                if np.any(m):
                    X = X[m]
                    u = u[m]
            X_chunks.append(X)
            U_chunks.append(u)

        if not X_chunks:
            raise ValueError("No valid training frames provided to JepaInverseDynamics.fit")

        X_all = np.vstack(X_chunks)
        U_all = np.vstack(U_chunks)
        self.feature_dim = X_all.shape[1] // 3

        self.x_mean = np.mean(X_all, axis=0)
        self.x_std = np.std(X_all, axis=0)
        self.x_std = np.where(self.x_std < 1e-6, 1.0, self.x_std)

        rng = np.random.default_rng(self.seed)
        in_dim = X_all.shape[1]
        scale = 1.0 / np.sqrt(float(in_dim))
        self.W_in = rng.normal(0.0, scale, size=(in_dim, self.n_hidden))
        self.b_in = rng.uniform(-0.5, 0.5, size=(self.n_hidden,))

        Phi = self._design_matrix(X_all)
        P = Phi.shape[1]
        reg = self.alpha * np.eye(P, dtype=np.float64)
        reg[-1, -1] = 1e-6  # do not heavily penalize bias term
        A = Phi.T @ Phi + reg
        B = Phi.T @ U_all
        self.W_out = np.linalg.solve(A, B)
        self.is_fitted = True

        pred = np.clip(Phi @ self.W_out, 0.0, 1.0)
        mae = float(np.mean(np.abs(pred - U_all)))
        return {"train_mae": mae, "n_train_frames": int(len(X_all))}

    def predict_raw_controls(self, Z: np.ndarray) -> np.ndarray:
        """Predict raw `[T, 5]` control matrix from frame features `Z`."""
        if not self.is_fitted or self.W_out is None:
            raise RuntimeError("JepaInverseDynamics must be fitted or loaded before prediction.")
        X = _build_transition_matrix(Z)
        Phi = self._design_matrix(X)
        return np.clip(Phi @ self.W_out, 0.0, 1.0)

    def predict(
        self,
        x: np.ndarray,
        sr: Optional[int] = None,
        dereverb: bool = True,
    ) -> Dict[str, Any]:
        """Extract dereverberated F0 and anatomically smooth PMS/VOX control curves."""
        sr_eff = int(sr or self.sr)
        arr = np.asarray(x, dtype=np.float64)
        if arr.ndim == 2:
            arr = np.mean(arr, axis=1)

        room_profile: Optional[RoomProfile] = None
        if dereverb:
            arr_proc, room_profile = wpe_dereverb(arr, sr=sr_eff)
        else:
            arr_proc = arr

        times_s, Z, rms_db = extract_frame_features(arr_proc, sr=sr_eff, hop_ms=self.hop_ms)
        midi_lo, midi_hi = instrument_pitch_range_midi(self.instrument)
        fmin = max(45.0, 440.0 * 2.0 ** ((midi_lo - 69 - 3) / 12.0))
        fmax = min(1800.0, 440.0 * 2.0 ** ((midi_hi - 69 + 3) / 12.0))
        _, f0_hz, voiced = track_f0_viterbi(arr_proc, sr=sr_eff, hop_ms=self.hop_ms, fmin=fmin, fmax=fmax)

        # Align lengths (extract_frame_features and track_f0_viterbi use same hop_ms)
        T = min(len(times_s), len(Z), len(f0_hz))
        times_s = times_s[:T]
        Z = Z[:T]
        rms_db = rms_db[:T]
        f0_hz = f0_hz[:T]
        voiced = voiced[:T]

        raw_u = self.predict_raw_controls(Z)

        # Physical operating-envelope bounds per control so ridge extrapolation
        # can never choke a bowed string (bow_pressure=1.0 -> pure rosin scrub)
        # or drown a sax/wind in breath hiss (breath_noise=0.84).
        inst_l = self.instrument.lower()
        is_str = any(k in inst_l for k in ("violin", "viola", "cello", "bass", "erhu"))
        is_reed = any(k in inst_l for k in ("sax", "clarinet", "oboe", "bassoon", "english_horn"))
        safe_bounds: Dict[str, Tuple[float, float]] = {
            "cc11_expr": (0.0, 1.0),
            "brassiness": (0.32, 0.72) if (is_str or is_reed) else (0.18, 0.78),
            "bow_pressure": (0.26, 0.56) if is_str else (0.20, 0.75),
            "breath_noise": (0.08, 0.34) if (is_str or is_reed) else (0.08, 0.38),
            "formant": (0.25, 0.75),
        }

        curves: Dict[str, np.ndarray] = {}
        slew_rates: Dict[str, float] = {}
        for idx, name in enumerate(self.control_names):
            cutoff_hz, max_slew = CONTROL_SMOOTH_CFG[name]
            lo_b, hi_b = safe_bounds.get(name, (0.0, 1.0))
            c = smooth_anatomical_curve(
                raw_u[:, idx],
                fps=self.fps,
                cutoff_hz=cutoff_hz,
                max_slew_per_s=max_slew,
                lo=lo_b,
                hi=hi_b,
            )
            if name == "cc11_expr":
                c = apply_legato_cc11_guard(c, voiced, rms_db, floor=0.22)
                c = smooth_anatomical_curve(c, fps=self.fps, cutoff_hz=cutoff_hz, max_slew_per_s=max_slew)
            curves[name] = c
            slew_rates[name] = max_slew_rate(c, fps=self.fps)

        return {
            "instrument": self.instrument,
            "times_s": times_s,
            "f0_hz": f0_hz,
            "voiced": voiced,
            "rms_db": rms_db,
            "cc11_expr": curves["cc11_expr"],
            "brassiness": curves["brassiness"],
            "bow_pressure": curves["bow_pressure"],
            "breath_noise": curves["breath_noise"],
            "formant": curves["formant"],
            "slew_rates": slew_rates,
            "room_profile": room_profile,
        }

    def train_from_rollouts(
        self,
        pms_bench_bin: Union[str, Path],
        instrument: Optional[str] = None,
        n_rollouts: int = 8,
        dur_s: float = 3.0,
        seed: int = 42,
        room_amount: float = 0.0,
    ) -> Dict[str, Any]:
        """Render real self-supervised rollouts via `pms_bench` and fit inverse dynamics.

        Holds out `max(1, n_rollouts // 4)` rollouts for honest out-of-sample MAE
        evaluation (when `n_rollouts >= 4`).
        """
        if instrument is not None:
            self.instrument = instrument
        bench_path = Path(pms_bench_bin)
        if not bench_path.exists():
            raise FileNotFoundError(f"pms_bench binary not found: {bench_path}")

        rollouts = _generate_rollout_trajectories(
            self.instrument, n_rollouts=max(2, int(n_rollouts)), dur_s=dur_s, fps=self.fps, seed=seed
        )

        with tempfile.TemporaryDirectory(prefix="jepa_invdyn_") as tmpdir:
            tmp = Path(tmpdir)
            script_lines: List[str] = []
            wav_paths: List[Path] = []
            for r in rollouts:
                wav_p = tmp / f"rollout_{r['rollout_id']:03d}.wav"
                wav_paths.append(wav_p)
                _write_pms_clip_lines(
                    script_lines,
                    instrument=self.instrument,
                    dur_s=r["dur_s"],
                    out_wav=wav_p,
                    seed=r["seed"],
                    notes=r["notes"],
                    times_s=r["times_s"],
                    controls=r["controls"],
                    room_amount=room_amount,
                )

            script_path = tmp / "rollouts.events"
            script_path.write_text("\n".join(script_lines) + "\n", encoding="utf-8")

            proc = subprocess.run(
                [str(bench_path), str(script_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            if proc.returncode != 0:
                raise RuntimeError(f"pms_bench failed ({proc.returncode}): {proc.stderr.strip()}")

            Z_list: List[np.ndarray] = []
            U_list: List[np.ndarray] = []
            mask_list: List[np.ndarray] = []

            for r, wav_p in zip(rollouts, wav_paths):
                x, sr = load_wav_mono(wav_p, sr_target=self.sr)
                times_s, Z, rms_db = extract_frame_features(x, sr=sr, hop_ms=self.hop_ms)
                # Interpolate ground-truth controls to exact feature frame timestamps
                U = np.column_stack(
                    [
                        np.interp(times_s, r["times_s"], r["controls"][name])
                        for name in self.control_names
                    ]
                )
                # Active sounding mask (ignore initial silence / release tail < -38 dB below peak)
                peak_db = float(np.max(rms_db)) if len(rms_db) else -60.0
                active = rms_db > (peak_db - 36.0)
                Z_list.append(Z)
                U_list.append(U)
                mask_list.append(active)

        n_val = max(1, len(Z_list) // 4) if len(Z_list) >= 4 else 0
        n_train = len(Z_list) - n_val

        fit_stats = self.fit(Z_list[:n_train], U_list[:n_train], masks=mask_list[:n_train])

        # Evaluate on held-out rollouts using anatomically smoothed predictions
        active_controls = ["cc11_expr"] + list(instrument_pms_controls(self.instrument).keys())
        val_errs: Dict[str, List[float]] = {name: [] for name in self.control_names}
        val_slew_max: Dict[str, float] = {name: 0.0 for name in self.control_names}
        n_val_frames = 0

        for idx in range(n_train, len(Z_list)):
            Z_v = Z_list[idx]
            U_v = U_list[idx]
            m_v = mask_list[idx]
            raw_p = self.predict_raw_controls(Z_v)
            n_val_frames += int(np.sum(m_v))
            for c_i, name in enumerate(self.control_names):
                cutoff_hz, max_slew = CONTROL_SMOOTH_CFG[name]
                sm = smooth_anatomical_curve(raw_p[:, c_i], fps=self.fps, cutoff_hz=cutoff_hz, max_slew_per_s=max_slew)
                val_slew_max[name] = max(val_slew_max[name], max_slew_rate(sm, fps=self.fps))
                if np.any(m_v):
                    val_errs[name].append(float(np.mean(np.abs(sm[m_v] - U_v[m_v, c_i]))))

        per_ctl_mae = {
            name: (float(np.mean(errs)) if errs else fit_stats["train_mae"])
            for name, errs in val_errs.items()
        }
        active_val_mae = float(np.mean([per_ctl_mae[k] for k in active_controls]))
        overall_val_mae = float(np.mean(list(per_ctl_mae.values())))

        return {
            "instrument": self.instrument,
            "n_train_rollouts": n_train,
            "n_val_rollouts": n_val,
            "n_train_frames": fit_stats["n_train_frames"],
            "n_val_frames": n_val_frames,
            "train_mae": round(fit_stats["train_mae"], 4),
            "val_mae": round(overall_val_mae, 4),
            "active_val_mae": round(active_val_mae, 4),
            "per_control_val_mae": {k: round(v, 4) for k, v in per_ctl_mae.items()},
            "val_max_slew_per_s": {k: round(v, 4) for k, v in val_slew_max.items()},
        }

    def save(self, path: Union[str, Path]) -> Path:
        """Save fitted inverse-dynamics model cleanly as `.npz`."""
        if not self.is_fitted:
            raise RuntimeError("Cannot save unfitted JepaInverseDynamics model.")
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        np.savez(
            out,
            instrument=np.array([self.instrument]),
            sr=np.array([self.sr], dtype=np.int64),
            hop_ms=np.array([self.hop_ms], dtype=np.float64),
            n_hidden=np.array([self.n_hidden], dtype=np.int64),
            alpha=np.array([self.alpha], dtype=np.float64),
            seed=np.array([self.seed], dtype=np.int64),
            feature_dim=np.array([self.feature_dim], dtype=np.int64),
            control_names=np.array(self.control_names),
            x_mean=self.x_mean,
            x_std=self.x_std,
            W_in=self.W_in,
            b_in=self.b_in,
            W_out=self.W_out,
        )
        return out

    @classmethod
    def load(cls, path: Union[str, Path]) -> "JepaInverseDynamics":
        """Load a saved `.npz` inverse-dynamics model."""
        data = np.load(str(path), allow_pickle=False)
        model = cls(
            instrument=str(data["instrument"][0]),
            sr=int(data["sr"][0]),
            hop_ms=float(data["hop_ms"][0]),
            n_hidden=int(data["n_hidden"][0]),
            alpha=float(data["alpha"][0]),
            seed=int(data["seed"][0]),
        )
        model.feature_dim = int(data["feature_dim"][0])
        model.control_names = tuple(str(x) for x in data["control_names"])
        model.x_mean = np.asarray(data["x_mean"], dtype=np.float64)
        model.x_std = np.asarray(data["x_std"], dtype=np.float64)
        model.W_in = np.asarray(data["W_in"], dtype=np.float64)
        model.b_in = np.asarray(data["b_in"], dtype=np.float64)
        model.W_out = np.asarray(data["W_out"], dtype=np.float64)
        model.is_fitted = True
        return model

    @classmethod
    def default_cache_path(
        cls,
        instrument: str,
        cache_dir: Optional[Union[str, Path]] = None,
    ) -> Path:
        """Return per-instrument cached checkpoint path `inv_<instrument>.npz`."""
        safe_inst = "".join(
            c if (c.isalnum() or c in ("-", "_")) else "_"
            for c in instrument.strip().lower()
        )
        base = Path(cache_dir) if cache_dir is not None else DEFAULT_INV_CACHE_DIR
        return base / f"inv_{safe_inst}.npz"

    @classmethod
    def load_or_train(
        cls,
        instrument: str,
        cache_dir: Optional[Union[str, Path]] = None,
        pms_bench_bin: Optional[Union[str, Path]] = None,
        n_rollouts: int = 6,
        dur_s: float = 2.0,
        seed: int = 42,
    ) -> "JepaInverseDynamics":
        """Load cached `inv_<instrument>.npz` or auto-train once on `pms_bench` rollouts."""
        ckpt = cls.default_cache_path(instrument, cache_dir=cache_dir)
        if ckpt.is_file():
            return cls.load(ckpt)

        bench_candidates: List[Path] = []
        if pms_bench_bin is not None:
            bench_candidates.append(Path(pms_bench_bin))
        bench_candidates.extend(
            [
                REPO_ROOT / "target" / "release" / "pms_bench",
                REPO_ROOT / "target" / "debug" / "pms_bench",
            ]
        )
        bench_path = next((p for p in bench_candidates if p.is_file()), None)
        if bench_path is None:
            raise FileNotFoundError(
                f"Cannot auto-train JepaInverseDynamics for {instrument!r}: "
                f"pms_bench binary not found in {[str(p) for p in bench_candidates]}"
            )

        model = cls(instrument=instrument, seed=seed)
        model.train_from_rollouts(
            pms_bench_bin=bench_path,
            instrument=instrument,
            n_rollouts=n_rollouts,
            dur_s=dur_s,
            seed=seed,
        )
        model.save(ckpt)
        return model

    def export_events(
        self,
        ref_wav: Union[str, Path],
        instrument: Optional[str],
        out_events_path: Union[str, Path],
        dereverb: bool = True,
        out_wav_path: Optional[Union[str, Path]] = None,
        seed: int = 2026,
        max_dur_s: Optional[float] = None,
    ) -> Dict[str, Any]:
        """Extract performance controls from `ref_wav` and write a `pms_bench` `.events` script."""
        inst = instrument or self.instrument
        x, sr = load_wav_mono(ref_wav, sr_target=self.sr, max_dur_s=max_dur_s)
        dur_s = len(x) / float(sr)

        pred = self.predict(x, sr=sr, dereverb=dereverb)
        times_s = pred["times_s"]
        f0_hz = pred["f0_hz"]
        voiced = pred["voiced"]
        room_profile: Optional[RoomProfile] = pred["room_profile"]

        out_ev = Path(out_events_path)
        out_ev.parent.mkdir(parents=True, exist_ok=True)
        wav_target = Path(out_wav_path) if out_wav_path is not None else out_ev.with_suffix(".wav")

        lines: List[str] = [
            f"# Generated by JepaInverseDynamics (instrument={inst}, dereverb={dereverb})",
            f"clip {inst} {dur_s:.4f} {wav_target} {int(seed)}",
        ]

        # Set room amount matching estimated AcousticStagePreset when dereverb is enabled
        preset_room_map = {
            "StudioBooth": 0.24,
            "RecitalWood": 0.44,
            "StoneChapel": 0.68,
            "ScoringStage": 0.56,
        }
        if room_profile is not None:
            room_amt = preset_room_map.get(room_profile.recommended_stage_preset, 0.35)
            lines.append(
                f"# RoomProfile: preset={room_profile.recommended_stage_preset} "
                f"rt60_mid={room_profile.rt60_mid_s:.2f}s wet_to_dry={room_profile.wet_to_dry_db:.2f}dB"
            )
            lines.append(f"0.0000 set room {room_amt:.4f}")

        # Convert voiced F0 trajectory into clean MIDI on/off + pitch-bend events
        active_note: Optional[int] = None
        n_notes = 0
        last_pb = 8192
        midi_lo, midi_hi = instrument_pitch_range_midi(inst)

        for t_i, t in enumerate(times_s):
            if voiced[t_i] and f0_hz[t_i] > 0.0:
                midi_f = 69.0 + 12.0 * np.log2(f0_hz[t_i] / 440.0)
                midi_f = float(np.clip(midi_f, midi_lo, midi_hi))
                target_note = int(round(midi_f))

                if active_note is None:
                    vel = int(np.clip(round(50 + 70 * pred["cc11_expr"][t_i]), 40, 124))
                    lines.append(f"{t:.4f} on {target_note} {vel}")
                    active_note = target_note
                    n_notes += 1
                    last_pb = 8192
                elif abs(midi_f - active_note) > 0.65:
                    # Legato note transition: note-on new note slightly before note-off old note
                    vel = int(np.clip(round(50 + 70 * pred["cc11_expr"][t_i]), 40, 124))
                    lines.append(f"{t:.4f} on {target_note} {vel}")
                    lines.append(f"{t + 0.005:.4f} off {active_note}")
                    active_note = target_note
                    n_notes += 1
                    last_pb = 8192

                bend_st = float(np.clip(midi_f - active_note, -2.0, 2.0))
                pb = int(np.clip(round(8192.0 + bend_st * 4096.0), 0, 16383))
                if abs(pb - last_pb) >= 48:
                    lines.append(f"{t:.4f} pb {pb}")
                    last_pb = pb
            else:
                if active_note is not None:
                    lines.append(f"{t:.4f} off {active_note}")
                    active_note = None
                    last_pb = 8192

        if active_note is not None and len(times_s) > 0:
            lines.append(f"{max(times_s[-1], dur_s - 0.02):.4f} off {active_note}")

        # Emit smooth CC11 and instrument-specific PMS controls
        ctl_map = instrument_pms_controls(inst)
        last_cc11 = -1
        last_ctl: Dict[str, float] = {}
        for t_i, t in enumerate(times_s):
            cc11_v = int(round(np.clip(pred["cc11_expr"][t_i], 0.0, 1.0) * 127))
            if t_i == 0 or (t_i % 2 == 0 and abs(cc11_v - last_cc11) >= 1):
                lines.append(f"{t:.4f} cc 11 {cc11_v}")
                last_cc11 = cc11_v

            if t_i == 0 or t_i % 4 == 0:
                for canon_name, pms_id in ctl_map.items():
                    v = float(np.clip(pred[canon_name][t_i], 0.0, 1.0))
                    if canon_name not in last_ctl or abs(v - last_ctl[canon_name]) >= 0.005:
                        lines.append(f"{t:.4f} set {pms_id} {v:.4f}")
                        last_ctl[canon_name] = v

        out_ev.write_text("\n".join(lines) + "\n", encoding="utf-8")

        return {
            "out_events_path": str(out_ev),
            "out_wav_path": str(wav_target),
            "instrument": inst,
            "duration_s": round(dur_s, 4),
            "n_notes": n_notes,
            "n_lines": len(lines),
            "slew_rates": pred["slew_rates"],
            "room_profile": room_profile.to_dict() if room_profile is not None else None,
        }
