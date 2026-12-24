"""JepaForge: Unified Reference -> Dereverb/Invert -> Calibrate -> KEEP/KILL Gate -> Generation loop.

Integrates cleanly with:
- `tools.jepa_opt.jepa_model.SomaAudioJepa`
- `tools.jepa_opt.microscope.find_anomalies`
- `tools.jepa_opt.dereverb.wpe_dereverb`
- `tools.jepa_opt.inverse_dynamics.JepaInverseDynamics`
- `tools.jepa_opt.vox_adapter` (`pms_bench` + `moan_vox`)
- `tools/bench/gate.py` (optional playability gate)
"""
from __future__ import annotations

import importlib
import json
import math
import shutil
import subprocess
import sys
import tempfile
import time
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from .schema import ForgeVerdict, JepaScore, TimestampAnomaly
from .vox_adapter import FS, REPO_ROOT, list_controls, pms_bench_bin, render_candidate, resolve_vocal_id

DEFAULT_CHECKPOINT: Path = (
    REPO_ROOT / "docs" / "amok" / "soma-audio-jepa-pms-vox" / "soma_audio_jepa.npz"
)

# Curated continuous physical performance controls for SPSA optimization
DEFAULT_OPTIMIZABLE_CONTROLS: Tuple[str, ...] = (
    "room",
    "room_size",
    "brassiness",
    "lip_tension",
    "breath_noise",
    "bow_pressure",
    "bow_position",
    "vibrato_depth",
    "vibrato_env",
    "vibrato_rate",
    "tension",
    "breathiness",
    "mouth_opening",
    "tone_shift",
    "reverb_dry_wet",
    "tongue",
    "formant",
    "attack",
)


def _optional_import(module_name: str, attr: str) -> Any:
    """Safely import sibling slice symbols when available."""
    try:
        mod = importlib.import_module(module_name)
        return getattr(mod, attr, None)
    except Exception:
        return None


def load_wav_mono(path: Union[str, Path], target_sr: int = FS) -> Tuple[np.ndarray, int]:
    """Load WAV as mono float64 in [-1, 1], resampling to `target_sr` if needed."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", wavfile.WavFileWarning)
        sr, data = wavfile.read(str(path))
    arr = np.asarray(data)
    if np.issubdtype(arr.dtype, np.integer):
        info = np.iinfo(arr.dtype)
        scale = float(max(abs(info.min), info.max))
        x = arr.astype(np.float64) / scale
    else:
        x = arr.astype(np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    x = np.nan_to_num(x, nan=0.0, posinf=0.0, neginf=0.0)
    if sr != target_sr and len(x) > 0:
        g = math.gcd(int(sr), int(target_sr))
        x = resample_poly(x, int(target_sr) // g, int(sr) // g)
        sr = target_sr
    return x, int(sr)


def write_wav_float32(path: Union[str, Path], audio: np.ndarray, sr: int = FS) -> Path:
    """Write mono float32 WAV."""
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(str(out), int(sr), np.asarray(audio, dtype=np.float32))
    return out


def compute_active_rms(
    audio: np.ndarray,
    sr: int = FS,
    frame_ms: float = 20.0,
    gate_db: float = -40.0,
) -> float:
    """Compute active-frame RMS (ignoring silent frames >40 dB below peak frame)."""
    x = np.asarray(audio, dtype=np.float64).ravel()
    if x.size == 0:
        return 0.0
    frame_len = max(1, int(round(sr * frame_ms / 1000.0)))
    if x.size < frame_len:
        rms = float(np.sqrt(np.mean(x * x) + 1e-24))
        return 0.0 if rms <= 1e-12 else rms
    n_frames = x.size // frame_len
    trimmed = x[: n_frames * frame_len].reshape(n_frames, frame_len)
    frame_rms = np.sqrt(np.mean(trimmed * trimmed, axis=1) + 1e-24)
    peak_rms = float(np.max(frame_rms))
    if peak_rms <= 1e-12:
        return 0.0
    thresh = peak_rms * (10.0 ** (gate_db / 20.0))
    active = frame_rms[frame_rms >= thresh]
    if active.size == 0:
        return peak_rms
    return float(np.sqrt(np.mean(active * active)))


def match_active_rms(
    cand: np.ndarray,
    ref: np.ndarray,
    sr: int = FS,
    tol_db: float = 0.001,
) -> Tuple[np.ndarray, float]:
    """Scale `cand` so its active RMS matches `ref` within `±0.001 dB`.

    Returns `(matched_audio, residual_db)`.
    """
    ref_rms = compute_active_rms(ref, sr=sr)
    cand_rms = compute_active_rms(cand, sr=sr)
    if ref_rms <= 1e-12 or cand_rms <= 1e-12:
        return np.asarray(cand, dtype=np.float64).copy(), 0.0

    gain = ref_rms / cand_rms
    matched = np.asarray(cand, dtype=np.float64) * gain
    # Refine once in case gate boundary shifted slightly
    for _ in range(3):
        new_rms = compute_active_rms(matched, sr=sr)
        if new_rms <= 1e-12:
            break
        err_db = 20.0 * math.log10(new_rms / ref_rms)
        if abs(err_db) <= tol_db:
            return matched, float(err_db)
        matched = matched * (ref_rms / new_rms)

    final_rms = compute_active_rms(matched, sr=sr)
    residual_db = 20.0 * math.log10(max(final_rms, 1e-24) / ref_rms)
    return matched, float(residual_db)


def detect_crackles(
    audio: np.ndarray,
    sr: int = FS,
    d2_threshold: float = 0.25,
) -> Dict[str, Any]:
    """Check finite samples and second-difference crackle threshold (`d2 <= 0.25`)."""
    x = np.asarray(audio, dtype=np.float64).ravel()
    if x.size < 4:
        return {"passed": True, "finite": True, "max_d2": 0.0, "crackle_count": 0}
    finite = bool(np.isfinite(x).all())
    if not finite:
        return {"passed": False, "finite": False, "max_d2": float("inf"), "crackle_count": 1}

    d2 = np.abs(x[2:] - 2.0 * x[1:-1] + x[:-2])
    max_d2 = float(np.max(d2))
    hits = np.flatnonzero(d2 > d2_threshold)
    if hits.size == 0:
        crackle_count = 0
    else:
        # Group bursts within 5 ms (240 samples @ 48 kHz) into distinct click events
        min_gap = max(1, int(round(sr * 0.005)))
        crackle_count = int((np.diff(hits) > min_gap).sum() + 1)

    return {
        "passed": bool(finite and max_d2 <= d2_threshold and crackle_count == 0),
        "finite": finite,
        "max_d2": max_d2,
        "crackle_count": crackle_count,
    }


def _fallback_physics_features(x: np.ndarray, sr: int = FS, hop_ms: float = 20.0) -> Tuple[np.ndarray, np.ndarray]:
    """Lightweight multi-physics frame features (log-mel + phase coherence + waveform skew).

    Used cleanly if sibling `jepa_model.py` / `features.py` are not yet loaded.
    """
    hop = max(1, int(round(sr * hop_ms / 1000.0)))
    win_len = hop * 2
    if x.size < win_len:
        x = np.pad(x, (0, win_len - x.size))
    n_frames = 1 + (x.size - win_len) // hop
    win = np.hanning(win_len)
    freqs = np.fft.rfftfreq(win_len, d=1.0 / sr)

    # 24 log-spaced mel-like bands (60 Hz .. 14 kHz)
    edges = np.geomspace(60.0, min(14000.0, sr * 0.45), 25)
    band_masks = [
        (freqs >= edges[i]) & (freqs < edges[i + 1]) for i in range(24)
    ]

    feats = np.zeros((n_frames, 26), dtype=np.float64)
    prev_phase: Optional[np.ndarray] = None
    times = np.arange(n_frames, dtype=np.float64) * (hop / sr)

    for i in range(n_frames):
        seg = x[i * hop : i * hop + win_len]
        spec = np.fft.rfft(seg * win)
        mag = np.abs(spec) + 1e-12
        phase = np.angle(spec)

        for b, mask in enumerate(band_masks):
            if np.any(mask):
                feats[i, b] = 20.0 * math.log10(float(np.mean(mag[mask])) + 1e-12)
            else:
                feats[i, b] = -120.0

        # Waveform skewness (lip-closure pulse vs sinusoidal)
        mu = float(np.mean(seg))
        sd = float(np.std(seg)) + 1e-12
        skew = float(np.mean(((seg - mu) / sd) ** 3))
        feats[i, 24] = np.clip(skew, -5.0, 5.0)

        # Harmonic phase coherence across consecutive frames
        if prev_phase is not None:
            dphi = np.angle(np.exp(1j * (phase - prev_phase)))
            weights = mag / (np.sum(mag) + 1e-12)
            coherence = float(np.abs(np.sum(weights * np.exp(1j * dphi))))
        else:
            coherence = 1.0
        feats[i, 25] = coherence
        prev_phase = phase

    return feats, times


def format_pms_events_with_controls(
    orig_lines: Sequence[str],
    controls: Dict[str, float],
    instrument: str,
    dur_s: float,
    out_wav: Union[str, Path],
    seed: int = 2026,
) -> List[str]:
    """Preserve or synthesize a `clip <inst> <dur> <out> <seed>` header before `0.000 set ...` lines.

    Ensures the resulting `.events` script is ALWAYS directly runnable by `target/release/pms_bench`.
    """
    leading_comments: List[str] = []
    clip_header: Optional[str] = None
    body_lines: List[str] = []

    for line in orig_lines:
        stripped = line.strip()
        if clip_header is None:
            if not stripped or stripped.startswith("#"):
                leading_comments.append(line)
                continue
            if stripped.startswith("clip "):
                parts = stripped.split()
                if len(parts) >= 5:
                    clip_header = f"clip {parts[1]} {parts[2]} {out_wav} {parts[4]}"
                elif len(parts) >= 3:
                    clip_header = f"clip {parts[1]} {parts[2]} {out_wav} {int(seed)}"
                else:
                    clip_header = f"clip {instrument} {dur_s:.4f} {out_wav} {int(seed)}"
                continue
            # First non-comment line is already an event; synthesize clip header above it
            clip_header = f"clip {instrument} {dur_s:.4f} {out_wav} {int(seed)}"
            body_lines.append(line)
        else:
            body_lines.append(line)

    if clip_header is None:
        clip_header = f"clip {instrument} {dur_s:.4f} {out_wav} {int(seed)}"

    ctrl_lines = [f"0.000 set {k_name} {val:.6f}" for k_name, val in controls.items()]
    return leading_comments + [clip_header] + ctrl_lines + body_lines


class JepaForge:
    """Unified PMS + VOX JEPA Forge Optimizer & KEEP/KILL Gate."""

    def __init__(
        self,
        checkpoint: Optional[Union[str, Path]] = None,
        d2_threshold: float = 0.25,
    ) -> None:
        self.checkpoint: Path = Path(checkpoint) if checkpoint is not None else DEFAULT_CHECKPOINT
        self.d2_threshold = float(d2_threshold)
        self._model = self._load_jepa_model(self.checkpoint)

    def _load_jepa_model(self, checkpoint: Optional[Path]) -> Any:
        jepa_cls = _optional_import("tools.jepa_opt.jepa_model", "SomaAudioJepa")
        if jepa_cls is None:
            return None
        try:
            if checkpoint is not None and checkpoint.is_file():
                if hasattr(jepa_cls, "load"):
                    return jepa_cls.load(str(checkpoint))
                if hasattr(jepa_cls, "from_checkpoint"):
                    return jepa_cls.from_checkpoint(str(checkpoint))
            if checkpoint is not None and not checkpoint.is_file():
                warnings.warn(
                    f"SomaAudioJepa checkpoint not found at {checkpoint}; "
                    "scoring with untrained random weights. Run `python3 -m tools.jepa_opt.cli train` first.",
                    UserWarning,
                    stacklevel=3,
                )
            return jepa_cls()
        except Exception as exc:
            warnings.warn(
                f"Failed to load SomaAudioJepa checkpoint from {checkpoint}: {exc}",
                UserWarning,
                stacklevel=3,
            )
            return None

    def score_pair(
        self,
        ref_wav: Union[str, Path],
        cand_wav: Union[str, Path],
        engine: str = "pms",
        instrument: str = "unknown",
        top_k: int = 5,
        match_loudness: bool = True,
    ) -> JepaScore:
        """Compute unified `JepaScore` with exact `±0.001 dB` active-RMS loudness matching."""
        t0 = time.perf_counter()
        ref_path = Path(ref_wav)
        cand_path = Path(cand_wav)
        ref_x, sr = load_wav_mono(ref_path, target_sr=FS)
        cand_x, _ = load_wav_mono(cand_path, target_sr=FS)

        rms_residual_db = 0.0
        matched_cand_path = cand_path
        tmp_dir_obj: Optional[tempfile.TemporaryDirectory] = None

        if match_loudness:
            cand_x, rms_residual_db = match_active_rms(cand_x, ref_x, sr=sr, tol_db=0.001)
            tmp_dir_obj = tempfile.TemporaryDirectory(prefix="jepa_rms_")
            matched_cand_path = Path(tmp_dir_obj.name) / "matched.wav"
            write_wav_float32(matched_cand_path, cand_x, sr=sr)

        try:
            # Prefer real SomaAudioJepa if available
            if self._model is not None and hasattr(self._model, "score_pair"):
                try:
                    score = self._model.score_pair(
                        str(ref_path),
                        str(matched_cand_path),
                        engine=engine,
                        instrument=instrument,
                        include_anomalies=True,
                        top_k_anomalies=top_k,
                    )
                    if isinstance(score, JepaScore):
                        score.cand_path = str(cand_path)
                        score.meta["active_rms_residual_db"] = rms_residual_db
                        if not score.top_anomalies:
                            score.top_anomalies = self.find_anomalies(
                                ref_path, matched_cand_path, top_k=top_k
                            )
                        return score
                except Exception:
                    pass

            # Multi-physics fallback scorer aligned with schema.JepaScore
            n = min(ref_x.size, cand_x.size)
            if n == 0:
                raise ValueError("Reference or candidate audio is empty.")
            ref_feat, times = _fallback_physics_features(ref_x[:n], sr=sr)
            cand_feat, _ = _fallback_physics_features(cand_x[:n], sr=sr)
            t_len = min(ref_feat.shape[0], cand_feat.shape[0])
            ref_feat = ref_feat[:t_len]
            cand_feat = cand_feat[:t_len]
            times = times[:t_len]

            mel_err_frames = np.mean(np.abs(ref_feat[:, :24] - cand_feat[:, :24]), axis=1)
            mel_l1_db = float(np.mean(mel_err_frames))
            skew_err_frames = np.abs(ref_feat[:, 24] - cand_feat[:, 24])
            phase_err_frames = np.abs(ref_feat[:, 25] - cand_feat[:, 25])
            waveform_skew_err = float(np.mean(skew_err_frames))
            phase_coherence_err = float(np.mean(phase_err_frames))

            # Standardized latent distance + temporal transition surprise
            mu = np.mean(ref_feat, axis=0, keepdims=True)
            sd = np.std(ref_feat, axis=0, keepdims=True) + 1e-6
            z_ref = (ref_feat - mu) / sd
            z_cand = (cand_feat - mu) / sd
            latent_dist_t = np.linalg.norm(z_ref - z_cand, axis=1) / math.sqrt(z_ref.shape[1])
            latent_l2 = float(np.mean(latent_dist_t))

            if t_len > 1:
                dz_ref = np.diff(z_ref, axis=0)
                dz_cand = np.diff(z_cand, axis=0)
                trans_err = np.linalg.norm(dz_ref - dz_cand, axis=1) / math.sqrt(z_ref.shape[1])
                trans_err = np.concatenate([[trans_err[0]], trans_err])
            else:
                trans_err = latent_dist_t.copy()

            transition_surprise_mean = float(np.mean(trans_err))
            transition_surprise_p95 = float(np.percentile(trans_err, 95))

            composite_energy = float(
                latent_l2
                + 0.65 * transition_surprise_mean
                + 0.35 * transition_surprise_p95
                + 0.50 * phase_coherence_err
                + 0.40 * waveform_skew_err
            )

            anomalies = self._extract_anomalies_from_arrays(
                times=times,
                latent_dist_t=latent_dist_t,
                trans_err=trans_err,
                skew_err_frames=skew_err_frames,
                phase_err_frames=phase_err_frames,
                mel_err_frames=mel_err_frames,
                top_k=top_k,
            )

            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            return JepaScore(
                engine=engine,
                instrument=instrument,
                ref_path=str(ref_path),
                cand_path=str(cand_path),
                latent_l2=latent_l2,
                transition_surprise_mean=transition_surprise_mean,
                transition_surprise_p95=transition_surprise_p95,
                phase_coherence_err=phase_coherence_err,
                waveform_skew_err=waveform_skew_err,
                mel_l1_db=mel_l1_db,
                composite_energy=composite_energy,
                elapsed_ms=elapsed_ms,
                top_anomalies=anomalies,
                meta={
                    "scorer": "fallback_multiphysics" if self._model is None else "soma_audio_jepa",
                    "active_rms_residual_db": rms_residual_db,
                },
            )
        finally:
            if tmp_dir_obj is not None:
                tmp_dir_obj.cleanup()

    def _extract_anomalies_from_arrays(
        self,
        times: np.ndarray,
        latent_dist_t: np.ndarray,
        trans_err: np.ndarray,
        skew_err_frames: np.ndarray,
        phase_err_frames: np.ndarray,
        mel_err_frames: np.ndarray,
        top_k: int = 5,
    ) -> List[TimestampAnomaly]:
        if times.size == 0 or top_k <= 0:
            return []
        mu = float(np.mean(trans_err))
        sd = float(np.std(trans_err)) + 1e-6
        z_scores = (trans_err - mu) / sd
        order = np.argsort(z_scores)[::-1]
        picked: List[int] = []
        min_sep_s = 0.12
        for idx in order:
            t_cur = float(times[idx])
            if all(abs(t_cur - float(times[p])) >= min_sep_s for p in picked):
                picked.append(int(idx))
                if len(picked) >= top_k:
                    break

        anomalies: List[TimestampAnomaly] = []
        for idx in picked:
            z = float(z_scores[idx])
            sk = float(skew_err_frames[idx])
            ph = float(phase_err_frames[idx])
            me = float(mel_err_frames[idx])
            if z >= 3.0 or (z >= 2.2 and (ph > 0.35 or sk > 0.8)):
                severity = "breaks_the_illusion"
            elif z >= 1.5:
                severity = "clear"
            else:
                severity = "barely_audible"

            if sk > 0.6 and sk >= ph * 2.0:
                mech = "waveform_skew_or_reed_lip_pulse_mismatch"
            elif ph > 0.25:
                mech = "harmonic_phase_coherence_drop"
            elif me > 6.0:
                mech = "spectral_envelope_or_formant_drift"
            else:
                mech = "transition_articulation_surprise"

            anomalies.append(
                TimestampAnomaly(
                    time_s=float(times[idx]),
                    window_s=0.04,
                    surprise_z=z,
                    latent_dist=float(latent_dist_t[idx]),
                    skew_err=sk,
                    phase_err=ph,
                    mel_err_db=me,
                    severity=severity,
                    likely_mechanism=mech,
                )
            )
        return anomalies

    def find_anomalies(
        self,
        ref_wav: Union[str, Path],
        cand_wav: Union[str, Path],
        top_k: int = 5,
    ) -> List[TimestampAnomaly]:
        """Run JEPA Timestamp Microscope (`microscope.find_anomalies` if present, else fallback)."""
        fn = _optional_import("tools.jepa_opt.microscope", "find_anomalies")
        if callable(fn) and self._model is not None:
            try:
                res = fn(self._model, str(ref_wav), str(cand_wav), top_k=top_k)
                if isinstance(res, list):
                    return res
            except Exception:
                pass
        score = self.score_pair(ref_wav, cand_wav, top_k=top_k)
        return score.top_anomalies

    def dereverb_reference(
        self,
        ref_wav: Union[str, Path],
        out_wav: Optional[Union[str, Path]] = None,
    ) -> Path:
        """Apply WPE blind dereverberation (`dereverb.wpe_dereverb`) when available."""
        ref_path = Path(ref_wav)
        fn = _optional_import("tools.jepa_opt.dereverb", "wpe_dereverb")
        if callable(fn):
            x, sr = load_wav_mono(ref_path, target_sr=FS)
            try:
                dry = fn(x, sr=sr)
            except TypeError:
                dry = fn(x)
            target = Path(out_wav) if out_wav else ref_path.with_suffix(".dereverb.wav")
            if isinstance(dry, tuple):
                dry = dry[0]
            return write_wav_float32(target, np.asarray(dry, dtype=np.float32), sr=sr)
        if out_wav:
            shutil.copy2(ref_path, out_wav)
            return Path(out_wav)
        return ref_path

    def invert_reference(
        self,
        ref_wav: Union[str, Path],
        instrument: str,
        out_events: Union[str, Path],
        dereverb: bool = False,
        engine: str = "pms",
        max_dur_s: Optional[float] = None,
        inv_cache_dir: Optional[Union[str, Path]] = None,
    ) -> Path:
        """Invert reference audio into a `pms_bench` `.events` control script.

        Uses `JepaInverseDynamics.load_or_train` (caching `inv_<instrument>.npz` under
        `docs/amok/soma-audio-jepa-pms-vox/`) and runs WPE dereverberation AT MOST ONCE.
        """
        ref_path = Path(ref_wav)
        out_path = Path(out_events)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        canonical = resolve_vocal_id(instrument) or instrument

        inv_cls = _optional_import("tools.jepa_opt.inverse_dynamics", "JepaInverseDynamics")
        if inv_cls is None:
            raise RuntimeError(
                "tools.jepa_opt.inverse_dynamics.JepaInverseDynamics is unavailable."
            )

        if hasattr(inv_cls, "load_or_train"):
            inv = inv_cls.load_or_train(
                instrument=canonical,
                cache_dir=inv_cache_dir,
                pms_bench_bin=pms_bench_bin(),
            )
        else:
            inv = inv_cls(instrument=canonical)
            inv.train_from_rollouts(pms_bench_bin=pms_bench_bin(), instrument=canonical)

        inv.export_events(
            str(ref_path),
            canonical,
            str(out_path),
            dereverb=bool(dereverb),
            max_dur_s=max_dur_s,
        )
        if not out_path.is_file():
            raise RuntimeError(f"JepaInverseDynamics.export_events did not create {out_path}")
        return out_path

    @staticmethod
    def _estimate_midi_note(seg: np.ndarray, sr: int = FS) -> int:
        if seg.size < 256:
            return 64
        s = seg - np.mean(seg)
        if np.std(s) < 1e-6:
            return 64
        corr = np.correlate(s, s, mode="full")[s.size - 1 :]
        min_lag = max(1, int(sr / 1200.0))
        max_lag = min(corr.size - 1, int(sr / 65.0))
        if max_lag <= min_lag:
            return 64
        lag = min_lag + int(np.argmax(corr[min_lag:max_lag]))
        f0 = sr / max(lag, 1)
        midi = int(round(69.0 + 12.0 * math.log2(max(f0, 20.0) / 440.0)))
        return int(np.clip(midi, 36, 96))

    def _run_playability_gate(self, instrument: str) -> Tuple[bool, str]:
        gate_script = REPO_ROOT / "tools" / "bench" / "gate.py"
        if not gate_script.is_file():
            return True, "gate.py not found (skipped)"
        canonical = resolve_vocal_id(instrument) or instrument
        proc = subprocess.run(
            [sys.executable, str(gate_script), canonical],
            capture_output=True,
            text=True,
            timeout=180,
        )
        ok = proc.returncode == 0
        summary = (proc.stdout.strip().splitlines() or ["gate completed"])[-1]
        return ok, summary

    def evaluate_keep_kill(
        self,
        before_score: JepaScore,
        after_score: JepaScore,
        cand_wav: Union[str, Path],
        engine: str,
        instrument: str,
        run_gate: bool = False,
        min_improvement: float = 1e-5,
        baseline_backup: Optional[Union[str, Path]] = None,
        target_path: Optional[Union[str, Path]] = None,
        artifacts: Optional[Dict[str, str]] = None,
    ) -> ForgeVerdict:
        """Strict KEEP / KILL gate.

        Returns `KEEP` ONLY if:
        1. `after_score.composite_energy` strictly improves over `before_score.composite_energy`.
        2. Crackle check passes (`d2 <= self.d2_threshold`, 0 crackles, all finite).
        3. No severe (`breaks_the_illusion`) anomaly regression.
        4. Optional `tools/bench/gate.py` passes (when `run_gate=True`).

        Otherwise returns `KILL` and restores `target_path` from `baseline_backup` if provided.
        """
        cand_x, sr = load_wav_mono(cand_wav, target_sr=FS)
        crackle = detect_crackles(cand_x, sr=sr, d2_threshold=self.d2_threshold)

        before_severe = sum(
            1 for a in before_score.top_anomalies if a.severity == "breaks_the_illusion"
        )
        after_severe = sum(
            1 for a in after_score.top_anomalies if a.severity == "breaks_the_illusion"
        )
        severe_regression = after_severe > before_severe

        delta_energy = float(after_score.composite_energy - before_score.composite_energy)
        improved = delta_energy < -abs(min_improvement)

        gate_ok = True
        gate_msg = "skipped"
        if run_gate and engine.strip().lower() in ("pms", "vox"):
            gate_ok, gate_msg = self._run_playability_gate(instrument)

        reasons: List[str] = []
        if not improved:
            reasons.append(
                f"composite_energy did not improve (delta={delta_energy:+.5f}, "
                f"before={before_score.composite_energy:.5f}, after={after_score.composite_energy:.5f})"
            )
        if not crackle["passed"]:
            reasons.append(
                f"crackle gate failed (max_d2={crackle['max_d2']:.4f} > {self.d2_threshold:.2f}, "
                f"count={crackle['crackle_count']})"
            )
        if severe_regression:
            reasons.append(
                f"severe anomaly regression (breaks_the_illusion: {before_severe} -> {after_severe})"
            )
        if not gate_ok:
            reasons.append(f"tools/bench/gate.py failed: {gate_msg}")

        all_passed = bool(improved and crackle["passed"] and not severe_regression and gate_ok)
        verdict_str = "KEEP" if all_passed else "KILL"

        restored = False
        if verdict_str == "KILL" and baseline_backup is not None and target_path is not None:
            bkp = Path(baseline_backup)
            tgt = Path(target_path)
            if bkp.is_file():
                tgt.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(bkp, tgt)
                restored = True

        reason_str = (
            f"KEEP: energy improved by {-delta_energy:.5f} with 0 crackles and no severe regression"
            if all_passed
            else "KILL: " + "; ".join(reasons) + (" [baseline restored]" if restored else "")
        )

        art = dict(artifacts or {})
        art["cand_wav"] = str(cand_wav)
        if restored and target_path is not None:
            art["restored_baseline"] = str(target_path)

        return ForgeVerdict(
            verdict=verdict_str,
            engine=engine,
            instrument=instrument,
            before_energy=float(before_score.composite_energy),
            after_energy=float(after_score.composite_energy),
            delta_energy=delta_energy,
            before_mel_db=float(before_score.mel_l1_db),
            after_mel_db=float(after_score.mel_l1_db),
            gate_passed=all_passed,
            reason=reason_str,
            artifacts=art,
        )

    def optimize_controls_spsa(
        self,
        ref_wav: Union[str, Path],
        events_path: Union[str, Path],
        engine: str,
        instrument: str,
        iters: int = 12,
        controls: Optional[Sequence[str]] = None,
        seed: int = 2026,
        out_dir: Optional[Union[str, Path]] = None,
        run_gate: bool = False,
        a0: float = 0.14,
        c0: float = 0.08,
    ) -> Dict[str, Any]:
        """Optimize continuous physical performance controls via SPSA minimizing JEPA Composite Energy.

        Matches every render to `ref_wav` within `±0.001 dB` active-RMS loudness and enforces
        the strict KEEP/KILL gate (restoring baseline on KILL).
        """
        ref_path = Path(ref_wav)
        ev_path = Path(events_path)
        work_dir = Path(out_dir) if out_dir else Path(tempfile.mkdtemp(prefix="jepa_forge_"))
        work_dir.mkdir(parents=True, exist_ok=True)

        # Discover instrument's real controls
        inst_defaults = list_controls(instrument)
        if controls:
            opt_names = [c for c in controls if (not inst_defaults or c in inst_defaults)]
            if not opt_names:
                opt_names = list(controls)
        else:
            opt_names = [c for c in DEFAULT_OPTIMIZABLE_CONTROLS if c in inst_defaults]
            if not opt_names and inst_defaults:
                opt_names = list(inst_defaults.keys())[:6]
            if not opt_names:
                opt_names = ["room", "vibrato_depth"]

        theta0 = np.array([inst_defaults.get(c, 0.5) for c in opt_names], dtype=np.float64)
        ref_x, sr = load_wav_mono(ref_path, target_sr=FS)

        # Render baseline
        baseline_raw = work_dir / "baseline_raw.wav"
        baseline_wav = work_dir / "baseline.wav"
        baseline_events = work_dir / "baseline.events"
        best_events_wav = work_dir / "best_events_render.wav"
        orig_lines = ev_path.read_text(encoding="utf-8").splitlines()
        canonical_inst = resolve_vocal_id(instrument) or instrument
        dur_s = max(0.5, ref_x.size / float(sr))
        baseline_formatted = format_pms_events_with_controls(
            orig_lines=orig_lines,
            controls={},
            instrument=canonical_inst,
            dur_s=dur_s,
            out_wav=best_events_wav,
            seed=seed,
        )
        baseline_events.write_text("\n".join(baseline_formatted) + "\n", encoding="utf-8")
        render_candidate(engine, instrument, ev_path, baseline_raw, seed=seed)
        base_x, _ = load_wav_mono(baseline_raw, target_sr=FS)
        base_matched, base_rms_err = match_active_rms(base_x, ref_x, sr=sr, tol_db=0.001)
        write_wav_float32(baseline_wav, base_matched, sr=sr)

        before_score = self.score_pair(
            ref_path, baseline_wav, engine=engine, instrument=instrument, match_loudness=False
        )

        best_theta = theta0.copy()
        best_score = before_score
        best_wav = work_dir / "best.wav"
        shutil.copy2(baseline_wav, best_wav)

        rng = np.random.default_rng(int(seed))
        theta = theta0.copy()
        history: List[Dict[str, Any]] = [
            {
                "iter": 0,
                "composite_energy": before_score.composite_energy,
                "mel_l1_db": before_score.mel_l1_db,
                "active_rms_residual_db": base_rms_err,
                "controls": {k: float(v) for k, v in zip(opt_names, theta0)},
            }
        ]

        # Physical operating-envelope bounds per control so SPSA never chokes a
        # bowed string (bow_pressure=1.0 -> pure rosin scrub) or drowns winds/vox in hiss.
        _SAFE_SPSA_BOUNDS: Dict[str, Tuple[float, float]] = {
            "bow_pressure": (0.26, 0.56),
            "bow_position": (0.24, 0.58),
            "bow_noise": (0.08, 0.36),
            "breath_noise": (0.08, 0.36),
            "breathiness": (0.08, 0.36),
            "brightness": (0.30, 0.74),
            "brassiness": (0.18, 0.78),
            "formant": (0.22, 0.78),
            "room": (0.15, 0.78),
            "vibrato_depth": (0.05, 0.65),
        }
        lo_vec = np.array([_SAFE_SPSA_BOUNDS.get(k, (0.0, 1.0))[0] for k in opt_names], dtype=np.float64)
        hi_vec = np.array([_SAFE_SPSA_BOUNDS.get(k, (0.0, 1.0))[1] for k in opt_names], dtype=np.float64)
        theta = np.clip(theta, lo_vec, hi_vec)

        def _median_periodicity(sig: np.ndarray) -> float:
            win = 4096
            if len(sig) < win:
                return 1.0
            vals = []
            lo_l, hi_l = max(8, int(sr / 1200)), min(win // 2, int(sr / 60))
            for idx_s in range(0, len(sig) - win, 2048):
                fr = sig[idx_s : idx_s + win]
                if float(np.sqrt(np.mean(fr * fr))) < 0.01:
                    continue
                ac = np.correlate(fr, fr, mode="full")[win - 1 :]
                vals.append(float(np.max(ac[lo_l:hi_l]) / (ac[0] + 1e-12)))
            return float(np.median(vals)) if vals else 1.0

        base_periodicity = _median_periodicity(base_x)
        min_periodicity = max(0.76, base_periodicity - 0.06) if base_periodicity >= 0.80 else 0.0

        def _eval_theta(vec: np.ndarray, tag: str) -> Tuple[JepaScore, Path, Dict[str, Any], float]:
            vec_c = np.clip(vec, lo_vec, hi_vec)
            ctrl_map = {k: float(v) for k, v in zip(opt_names, vec_c)}
            raw_p = work_dir / f"cand_{tag}_raw.wav"
            mat_p = work_dir / f"cand_{tag}.wav"
            render_candidate(engine, instrument, ev_path, raw_p, seed=seed, controls=ctrl_map)
            cx, _ = load_wav_mono(raw_p, target_sr=FS)
            mx, rms_err = match_active_rms(cx, ref_x, sr=sr, tol_db=0.001)
            write_wav_float32(mat_p, mx, sr=sr)
            crk = detect_crackles(mx, sr=sr, d2_threshold=self.d2_threshold)
            per_r = _median_periodicity(mx)
            if per_r < min_periodicity:
                crk["passed"] = False
                crk["reason"] = f"periodicity_drop({per_r:.3f}<{min_periodicity:.3f})"
            sc = self.score_pair(
                ref_path, mat_p, engine=engine, instrument=instrument, match_loudness=False
            )
            return sc, mat_p, crk, rms_err

        for k in range(1, max(1, int(iters)) + 1):
            ak = a0 / ((k + 1.0) ** 0.602)
            ck = c0 / ((k + 1.0) ** 0.101)
            delta = rng.choice([-1.0, 1.0], size=theta.shape)

            theta_plus = np.clip(theta + ck * delta, lo_vec, hi_vec)
            theta_minus = np.clip(theta - ck * delta, lo_vec, hi_vec)

            sc_p, wav_p, crk_p, rms_p = _eval_theta(theta_plus, f"{k:02d}_p")
            sc_m, wav_m, crk_m, rms_m = _eval_theta(theta_minus, f"{k:02d}_m")

            # Track best valid (0-crackle, tone-preserving) point seen so far
            for vec_c, sc_c, wav_c, crk_c in (
                (theta_plus, sc_p, wav_p, crk_p),
                (theta_minus, sc_m, wav_m, crk_m),
            ):
                if crk_c["passed"] and sc_c.composite_energy < best_score.composite_energy:
                    best_theta = vec_c.copy()
                    best_score = sc_c
                    shutil.copy2(wav_c, best_wav)

            ghat = (sc_p.composite_energy - sc_m.composite_energy) / (2.0 * ck * delta)
            theta_next = np.clip(theta - ak * ghat, lo_vec, hi_vec)
            sc_n, wav_n, crk_n, rms_n = _eval_theta(theta_next, f"{k:02d}_n")
            if crk_n["passed"] and sc_n.composite_energy < best_score.composite_energy:
                best_theta = theta_next.copy()
                best_score = sc_n
                shutil.copy2(wav_n, best_wav)
                theta = theta_next
            else:
                # Damped step toward best known iterate
                theta = 0.5 * theta + 0.5 * best_theta

            history.append(
                {
                    "iter": k,
                    "composite_energy": best_score.composite_energy,
                    "mel_l1_db": best_score.mel_l1_db,
                    "active_rms_residual_db": rms_n,
                    "controls": {k_name: float(v) for k_name, v in zip(opt_names, best_theta)},
                }
            )

        best_controls = {k_name: float(v) for k_name, v in zip(opt_names, best_theta)}
        best_events = work_dir / "best.events"
        formatted_lines = format_pms_events_with_controls(
            orig_lines=orig_lines,
            controls=best_controls,
            instrument=canonical_inst,
            dur_s=dur_s,
            out_wav=best_events_wav,
            seed=seed,
        )
        best_events.write_text("\n".join(formatted_lines) + "\n", encoding="utf-8")

        report_path = work_dir / "forge_report.json"
        verdict = self.evaluate_keep_kill(
            before_score=before_score,
            after_score=best_score,
            cand_wav=best_wav,
            engine=engine,
            instrument=instrument,
            run_gate=run_gate,
            baseline_backup=baseline_events,
            target_path=best_events,
            artifacts={
                "baseline_wav": str(baseline_wav),
                "best_wav": str(best_wav),
                "best_events": str(best_events),
                "out_dir": str(work_dir),
                "report_json": str(report_path),
            },
        )
        if verdict.verdict == "KILL":
            shutil.copy2(baseline_wav, best_wav)

        report = {
            "verdict": verdict.to_dict(),
            "before_score": before_score.to_dict(),
            "after_score": best_score.to_dict(),
            "optimized_controls": best_controls,
            "history": history,
        }
        report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return report
