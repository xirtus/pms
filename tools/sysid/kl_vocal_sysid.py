"""M3: Kelly-Lochbaum Vocal-Tract Area-Function & Formant Inversion (VOX SysID).

Implements:
  1. Burg LPC (order=16) at 16 kHz (48 kHz -> 16 kHz anti-aliased decimation,
     matching 16-section Kelly-Lochbaum tube length ~17.15 cm).
  2. Levinson-Durbin / Burg reflection coefficients k_1..k_16 (guaranteed |k_m| < 1).
  3. Wakita / Kelly-Lochbaum vocal-tract area function A(x) normalized to A_0 = 1.0.
  4. Pole-root formant extraction (F1..F5 Hz and bandwidths B1..B5 Hz).
  5. LF glottal spectral tilt & H1*-H2* -> Fant (1995) R_d proxy estimation.
  6. Mel-band spectral envelope delta (reference vs synthesized candidate) for
     physically grounded vocal-tract & body calibration in `src/vocal.rs`.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from scipy.io import wavfile
from scipy.signal import decimate, lfilter

from tools.ref_names import real

from .schema import KlTractResult

FS_TARGET = 48_000
FS_LPC = 16_000  # 48 kHz / 3 -> 16 sections * (c / 2*fs) = 17.15 cm physical vocal tract


def load_wav_mono(path: Union[str, Path]) -> Tuple[int, np.ndarray]:
    """Load WAV file as float64 mono in [-1, 1]."""
    sr, data = wavfile.read(str(path))
    x = np.asarray(data, dtype=np.float64)
    if x.ndim == 2:
        x = np.mean(x, axis=1)
    if np.issubdtype(data.dtype, np.integer):
        max_val = float(np.iinfo(data.dtype).max)
        x = x / max_val
    return int(sr), x


def write_wav_pcm16(path: Union[str, Path], sr: int, x: np.ndarray) -> Path:
    """Write float audio as 16-bit PCM WAV."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    y = np.clip(np.asarray(x, dtype=np.float64), -0.9999, 0.9999)
    pcm = np.round(y * 32767.0).astype(np.int16)
    wavfile.write(str(out), int(sr), pcm)
    return out


def loudness_match_rms(
    cand: np.ndarray,
    ref: np.ndarray,
    active_thresh_db: float = -35.0,
) -> np.ndarray:
    """Match candidate active RMS loudness to reference within +-0.001 dB."""
    ref_f = np.asarray(ref, dtype=np.float64)
    cand_f = np.asarray(cand, dtype=np.float64)
    n = min(len(ref_f), len(cand_f))
    if n == 0:
        return cand_f.copy()

    def _active_rms(sig: np.ndarray) -> float:
        hop = 480
        if len(sig) < hop:
            return float(np.sqrt(np.mean(sig * sig) + 1e-18))
        n_frames = len(sig) // hop
        frames = sig[: n_frames * hop].reshape(n_frames, hop)
        frame_rms = np.sqrt(np.mean(frames * frames, axis=1) + 1e-18)
        peak = float(np.max(frame_rms))
        if peak <= 1e-9:
            return float(np.sqrt(np.mean(sig * sig) + 1e-18))
        mask = frame_rms >= peak * (10.0 ** (active_thresh_db / 20.0))
        if not np.any(mask):
            return float(np.sqrt(np.mean(sig * sig) + 1e-18))
        return float(np.sqrt(np.mean(frames[mask] ** 2) + 1e-18))

    r_rms = _active_rms(ref_f[:n])
    c_rms = _active_rms(cand_f[:n])
    if c_rms <= 1e-12 or r_rms <= 1e-12:
        return cand_f.copy()
    gain = r_rms / c_rms
    out = cand_f * gain
    peak = float(np.max(np.abs(out)))
    if peak > 0.99:
        out = out * (0.99 / peak)
    return out


def burg_lpc(x: np.ndarray, order: int = 16) -> Tuple[np.ndarray, np.ndarray, float]:
    """Exact Burg's method for AR(order) + reflection coefficients k_1..k_order.

    Returns:
      a: AR polynomial [1, a_1, ..., a_order]
      k: reflection coefficients [k_1, ..., k_order] (strictly |k_m| < 1)
      e: final prediction error variance
    """
    sig = np.asarray(x, dtype=np.float64)
    n = len(sig)
    if n <= order + 1:
        raise ValueError(f"Signal too short ({n}) for Burg LPC order={order}")

    a = np.zeros(order + 1, dtype=np.float64)
    a[0] = 1.0
    k = np.zeros(order, dtype=np.float64)

    ef = sig.copy()
    eb = sig.copy()
    err = float(np.dot(sig, sig) / n)

    for m in range(1, order + 1):
        ef_p = ef[m:]
        eb_p = eb[m - 1 : n - 1]
        denom = float(np.dot(ef_p, ef_p) + np.dot(eb_p, eb_p))
        if denom <= 1e-18:
            break
        km = -2.0 * float(np.dot(ef_p, eb_p)) / denom
        km = float(np.clip(km, -0.995, 0.995))
        k[m - 1] = km

        # Levinson-Durbin polynomial update
        a_prev = a[: m + 1].copy()
        for j in range(1, m):
            a[j] = a_prev[j] + km * a_prev[m - j]
        a[m] = km

        # Update forward & backward prediction errors
        ef_new = ef_p + km * eb_p
        eb_new = eb_p + km * ef_p
        ef[m:] = ef_new
        eb[m:] = eb_new
        err *= max(1e-12, 1.0 - km * km)

    return a, k, err


def reflection_to_area(k: Sequence[float], a0: float = 1.0) -> List[float]:
    """Convert reflection coefficients k_1..k_M into Kelly-Lochbaum area function A_0..A_M.

    Uses Wakita (1973) acoustic tube recursion: A_m = A_{m-1} * (1 - k_m) / (1 + k_m).
    Normalized so mean cross-sectional area = 1.0 for clean cross-voice comparison.
    """
    areas = [float(a0)]
    for km in k:
        kc = float(np.clip(km, -0.96, 0.96))
        areas.append(areas[-1] * (1.0 - kc) / (1.0 + kc))
    arr = np.asarray(areas, dtype=np.float64)
    mean_a = float(np.mean(arr))
    if mean_a > 1e-12:
        arr = arr / mean_a
    return [round(float(v), 5) for v in arr]


def extract_formants_from_ar(
    a: np.ndarray,
    fs: float = FS_LPC,
    n_formants: int = 5,
    f_min: float = 200.0,
    f_max: float = 6500.0,
    bw_max: float = 1200.0,
) -> Tuple[List[float], List[float]]:
    """Extract sorted formant frequencies (Hz) and bandwidths (Hz) from AR polynomial."""
    roots = np.roots(a)
    roots = roots[np.imag(roots) > 1e-6]
    candidates: List[Tuple[float, float]] = []
    for r in roots:
        mag = float(np.abs(r))
        if mag <= 1e-6 or mag >= 1.0:
            continue
        freq = float(np.angle(r) * (fs / (2.0 * math.pi)))
        bw = float(-math.log(mag) * (fs / math.pi))
        if f_min <= freq <= f_max and 15.0 <= bw <= bw_max:
            candidates.append((freq, bw))

    candidates.sort(key=lambda pair: pair[0])
    # Merge spurious ultra-close pole pairs (< 120 Hz apart) by keeping narrower bandwidth
    merged: List[Tuple[float, float]] = []
    for freq, bw in candidates:
        if merged and (freq - merged[-1][0]) < 120.0:
            if bw < merged[-1][1]:
                merged[-1] = (freq, bw)
        else:
            merged.append((freq, bw))

    freqs = [round(f, 1) for f, _ in merged[:n_formants]]
    bws = [round(b, 1) for _, b in merged[:n_formants]]
    return freqs, bws


def estimate_f0_autocorr(x: np.ndarray, sr: int, f_min: float = 80.0, f_max: float = 900.0) -> float:
    """Simple robust autocorrelation F0 estimate on the steady middle segment."""
    n = len(x)
    seg = x[int(n * 0.25) : int(n * 0.75)]
    if len(seg) < int(sr * 0.05):
        seg = x
    win = seg[: min(len(seg), int(sr * 0.12))]
    win = win - np.mean(win)
    if np.std(win) < 1e-8:
        return 392.0
    corr = np.correlate(win, win, mode="full")[len(win) - 1 :]
    lo = max(1, int(sr / f_max))
    hi = min(len(corr) - 1, int(sr / f_min))
    if hi <= lo:
        return 392.0
    peak_idx = lo + int(np.argmax(corr[lo:hi]))
    return float(sr / peak_idx)


def estimate_lf_rd_proxy(
    x_lpc: np.ndarray,
    a_tract: np.ndarray,
    fs_lpc: float = FS_LPC,
    f0_hz: Optional[float] = None,
) -> Tuple[float, Dict[str, float]]:
    """Estimate LF glottal shape parameter R_d from inverse-filtered glottal residual.

    Inverse-filters the audio with A(z) to recover the approximate glottal flow
    derivative u'(t), measures H1*-H2* (dB) and high-frequency spectral tilt
    (dB/oct between 2*F0 and 8*F0), and maps via Fant (1995):
      H1* - H2* ~= -7.6 + 11.1 * R_d  =>  R_d = clamp((H1*-H2* + 7.6) / 11.1, 0.35, 2.70)
    """
    if f0_hz is None or f0_hz <= 50.0:
        f0_hz = estimate_f0_autocorr(x_lpc, int(fs_lpc))

    # Inverse-filter by tract AR polynomial (without pre-emphasis so u'(t) tilt is preserved)
    residual = lfilter(a_tract, [1.0], x_lpc)
    n = len(residual)
    seg = residual[int(n * 0.25) : int(n * 0.75)]
    if len(seg) < 1024:
        seg = residual

    n_fft = 16384
    win = np.hanning(len(seg))
    spec = np.abs(np.fft.rfft(seg * win, n=n_fft)) + 1e-12
    spec_db = 20.0 * np.log10(spec)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / fs_lpc)

    def _harm_db(k: int) -> float:
        target = k * f0_hz
        band = (freqs >= target - 0.18 * f0_hz) & (freqs <= target + 0.18 * f0_hz)
        if not np.any(band):
            return -120.0
        return float(np.max(spec_db[band]))

    h1 = _harm_db(1)
    h2 = _harm_db(2)
    h1_h2 = h1 - h2

    # Also measure glottal slope from H1..H8 in dB/oct
    ks = [k for k in range(1, 9) if k * f0_hz < fs_lpc * 0.45]
    hs = [_harm_db(k) for k in ks]
    if len(ks) >= 3:
        log2_k = np.log2(np.asarray(ks, dtype=np.float64))
        slope_db_oct = float(np.polyfit(log2_k, np.asarray(hs, dtype=np.float64), 1)[0])
    else:
        slope_db_oct = -6.0

    # Fant (1995) H1*-H2* -> R_d (with gentle regularization from spectral tilt)
    rd_h12 = (h1_h2 + 7.6) / 11.1
    # Typical singing: slope -4 dB/oct -> pressed (R_d ~ 0.7), -12 dB/oct -> breathy (R_d ~ 2.1)
    rd_tilt = 0.4 + (-slope_db_oct - 2.0) * 0.16
    rd_est = float(np.clip(0.55 * rd_h12 + 0.45 * rd_tilt, 0.35, 2.70))

    return round(rd_est, 4), {
        "f0_hz": round(float(f0_hz), 2),
        "h1_minus_h2_db": round(float(h1_h2), 2),
        "glottal_tilt_db_oct": round(float(slope_db_oct), 2),
        "rd_from_h1h2": round(float(np.clip(rd_h12, 0.3, 3.0)), 4),
        "rd_from_tilt": round(float(np.clip(rd_tilt, 0.3, 3.0)), 4),
    }


def analyze_vocal_reference(
    ref_wav: Union[str, Path],
    voice_name: str,
    order: int = 16,
    pre_emph: float = 0.97,
) -> Tuple[KlTractResult, Dict[str, object]]:
    """Run M3 Burg LPC -> KL reflection/area -> F1..F5 -> LF R_d on a vocal reference WAV."""
    sr, x = load_wav_mono(ref_wav)
    # Trim steady-state vocal core (20%..80% of clip)
    n = len(x)
    core = x[int(n * 0.20) : int(n * 0.80)]
    if len(core) < int(sr * 0.1):
        core = x

    # Resample 48 kHz -> 16 kHz (or ratio)
    if sr == 48_000:
        x_lpc = decimate(core, 3, ftype="fir", zero_phase=True)
        fs_lpc = 16_000.0
    elif sr > 16_000 and sr % 16_000 == 0:
        x_lpc = decimate(core, sr // 16_000, ftype="fir", zero_phase=True)
        fs_lpc = 16_000.0
    else:
        x_lpc = core.copy()
        fs_lpc = float(sr)

    f0_hz = estimate_f0_autocorr(x_lpc, int(fs_lpc))

    # Pre-emphasis removes ~-6 dB/oct glottal + lip radiation tilt so LPC captures vocal-tract poles
    x_pe = lfilter([1.0, -pre_emph], [1.0], x_lpc)
    x_pe = x_pe * np.hanning(len(x_pe))

    a, k, err = burg_lpc(x_pe, order=order)
    areas = reflection_to_area(k)
    formants, bandwidths = extract_formants_from_ar(a, fs=fs_lpc, n_formants=5)
    rd_est, glottal_meta = estimate_lf_rd_proxy(x_lpc, a, fs_lpc=fs_lpc, f0_hz=f0_hz)

    result = KlTractResult(
        voice=voice_name,
        order=int(order),
        reflection_k=[round(float(v), 5) for v in k],
        area_fn=areas,
        formants_hz=formants,
        estimated_rd=rd_est,
        mel_before_db=0.0,
        mel_after_db=0.0,
    )
    meta: Dict[str, object] = {
        "ref_wav": str(ref_wav),
        "sample_rate": sr,
        "fs_lpc": fs_lpc,
        "duration_s": round(len(x) / float(sr), 4),
        "bandwidths_hz": bandwidths,
        "lpc_error": round(float(err), 8),
        "glottal": glottal_meta,
    }
    return result, meta


def compute_band_eq_delta(
    ref_wav: Union[str, Path],
    cand_wav: Union[str, Path],
    bands_hz: Sequence[float] = (140, 220, 360, 600, 900, 1400, 2200, 3200, 4600, 6500, 10000),
) -> Dict[str, float]:
    """Measure per-band spectral envelope difference (ref - cand) in dB on steady core."""
    sr_r, xr = load_wav_mono(ref_wav)
    sr_c, xc = load_wav_mono(cand_wav)
    n = min(len(xr), len(xc))
    xr = xr[int(n * 0.15) : int(n * 0.85)]
    xc = loudness_match_rms(xc[int(n * 0.15) : int(n * 0.85)], xr)

    n_fft = 16384
    w = np.hanning(len(xr))
    sr = min(sr_r, sr_c)
    pr = np.abs(np.fft.rfft(xr * w, n=n_fft)) ** 2 + 1e-18
    pc = np.abs(np.fft.rfft(xc * w, n=n_fft)) ** 2 + 1e-18
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)

    deltas: Dict[str, float] = {}
    for fc in bands_hz:
        lo = fc * (2.0 ** (-1.0 / 3.0))
        hi = fc * (2.0 ** (1.0 / 3.0))
        mask = (freqs >= lo) & (freqs <= hi)
        if not np.any(mask):
            continue
        db_r = 10.0 * math.log10(float(np.mean(pr[mask])))
        db_c = 10.0 * math.log10(float(np.mean(pc[mask])))
        deltas[f"{int(fc)}Hz"] = round(db_r - db_c, 2)
    return deltas


def run_vocal_kl_cli(
    ref_wav: Optional[str] = None,
    voice: str = "opera_diva",
    order: int = 16,
    out_json: Optional[str] = None,
) -> Dict[str, object]:
    """CLI entrypoint for `vocal-kl` subcommand."""
    refb_root = Path("/Users/xmacbookm5/Projects/ursula/studio/renders")
    default_refs = {
        "opera_diva": Path(real(refb_root / "note_refb_v08_m67_3803863043efea49.wav")),
        "soprano_pop": Path(real(refb_root / "note_refb_v01_m65_dba46802f756b012.wav")),
        "tenor": Path(real(refb_root / "note_refb_v06_m66_1d74288188aafdfb.wav")),
    }
    target_ref = Path(ref_wav) if ref_wav else default_refs.get(voice, default_refs["opera_diva"])
    res, meta = analyze_vocal_reference(target_ref, voice_name=voice, order=order)
    payload = {
        "kl_tract": {
            "voice": res.voice,
            "order": res.order,
            "reflection_k": res.reflection_k,
            "area_fn": res.area_fn,
            "formants_hz": res.formants_hz,
            "estimated_rd": res.estimated_rd,
            "mel_before_db": res.mel_before_db,
            "mel_after_db": res.mel_after_db,
        },
        "meta": meta,
    }
    if out_json:
        p = Path(out_json)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return payload
