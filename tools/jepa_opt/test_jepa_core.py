"""Comprehensive self-test for Soma-Audio-JEPA core (features, jepa_model, microscope)."""
from __future__ import annotations

import glob
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

# Ensure repo root is importable when invoked as `python3 tools/jepa_opt/test_jepa_core.py`
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.jepa_opt.dereverb import wpe_dereverb
from tools.jepa_opt.features import (
    CANONICAL_SR,
    IDX_PHASE_COHERENCE,
    IDX_SKEWNESS,
    compute_active_rms,
    extract_features,
)
from tools.jepa_opt.jepa_model import SomaAudioJepa, score_pair
from tools.jepa_opt.microscope import find_anomalies


def _synth_brass_phrase(
    duration_s: float = 8.0,
    sr: int = CANONICAL_SR,
    base_f0: float = 220.0,
    phase_scramble: bool = False,
    seed: int = 42,
) -> np.ndarray:
    """Asymmetric phase-locked brass-like harmonic pulse train with gentle vibrato & envelope."""
    n = int(round(duration_s * sr))
    t = np.arange(n, dtype=np.float64) / sr
    # Gentle vibrato + musical melody step
    f0 = base_f0 * (1.0 + 0.008 * np.sin(2.0 * np.pi * 5.2 * t))
    f0 *= np.where(t > duration_s * 0.5, 1.12246, 1.0)  # +2 semitones halfway
    phase = 2.0 * np.pi * np.cumsum(f0) / sr

    rng = np.random.default_rng(seed)
    n_harms = 10
    y = np.zeros(n, dtype=np.float64)
    for h in range(1, n_harms + 1):
        amp = 1.0 / (h ** 1.15)
        # Coherent cosine pulse (all phi_h = 0 -> strong positive skewness & phase lock)
        phi = rng.uniform(0.0, 2.0 * np.pi) if (phase_scramble and h >= 2) else 0.0
        y += amp * np.cos(h * phase + phi)

    # Smooth musical attack/release envelope
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (duration_s - t) / 0.12)
    y = y * env
    y = y / (np.max(np.abs(y)) + 1e-8) * 0.5
    return y.astype(np.float32)


def _inject_knob_twist(y: np.ndarray, t_twist_s: float = 4.0, dur_s: float = 0.45, sr: int = CANONICAL_SR) -> np.ndarray:
    """Inject a brief, jarring 0:36-style filter knob-twist (abrupt LP->HP sweep)."""
    out = y.copy()
    i0 = int(round(t_twist_s * sr))
    n_seg = int(round(dur_s * sr))
    i1 = min(len(out), i0 + n_seg)
    seg = out[i0:i1]
    # Abruptly highpass-brighten the middle of the burst to create a sharp centroid jump
    sos_hp = butter(4, 2400.0 / (0.5 * sr), btype="highpass", output="sos")
    hp_seg = sosfilt(sos_hp, seg).astype(np.float32) * 3.5
    win = np.hanning(len(seg)).astype(np.float32)
    out[i0:i1] = (1.0 - win) * seg + win * hp_seg
    return out


def _inject_guitar_amp_eq(y: np.ndarray, sr: int = CANONICAL_SR) -> np.ndarray:
    """Apply heavy guitar-amp EQ imbalance (muddy low-end boost + harsh HF cut)."""
    sos_lp = butter(4, 900.0 / (0.5 * sr), btype="lowpass", output="sos")
    return (sosfilt(sos_lp, y) * 1.4).astype(np.float32)


def _gather_corpus_clips(max_clips: int = 8) -> list:
    """Prefer real CC0/PD audio in ref/cc0_solos/ or ref/flugelhorn/; supplement with synthetic if scarce."""
    patterns = [
        str(REPO_ROOT / "ref" / "cc0_solos" / "**" / "*.wav"),
        str(REPO_ROOT / "ref" / "trumpet" / "*.wav"),
        str(REPO_ROOT / "ref" / "violin" / "*.wav"),
    ]
    found = []
    for pat in patterns:
        for p in sorted(glob.glob(pat, recursive=True)):
            found.append(p)
            if len(found) >= max_clips:
                break
        if len(found) >= max_clips:
            break

    if len(found) < 4:
        # Synthetic harmonic fallback if workspace lacks ref audio
        found.extend([_synth_brass_phrase(4.0, base_f0=f) for f in (180.0, 220.0, 293.66, 349.23)])
    return found


def test_feature_speed_and_shape() -> float:
    clip_15s = _synth_brass_phrase(duration_s=15.0, base_f0=220.0)
    # Warm up caches once
    _ = extract_features(clip_15s[: CANONICAL_SR])
    t0 = time.perf_counter()
    feats = extract_features(clip_15s, sr=CANONICAL_SR)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    mat = feats.matrix
    assert feats.feature_dim == 48, f"Expected 48 dims, got {feats.feature_dim}"
    assert mat.shape[1] == 48
    assert 700 <= mat.shape[0] <= 760, f"Unexpected frame count for 15s clip: {mat.shape[0]}"
    assert np.all(np.isfinite(mat)), "Non-finite values in extracted features"
    assert elapsed_ms < 150.0, f"Feature extraction too slow: {elapsed_ms:.1f} ms (>= 150 ms)"
    print(f"[PASS] Feature extraction 15s@48kHz: {elapsed_ms:.1f} ms, shape={mat.shape}")
    return elapsed_ms


def test_jepa_training_vicreg_and_roundtrip() -> SomaAudioJepa:
    corpus = _gather_corpus_clips(max_clips=6)
    jepa = SomaAudioJepa(seed=2026)
    t0 = time.perf_counter()
    hist = jepa.fit_on_corpus(corpus, epochs=20, batch_size=128, lr=3e-3, seed=2026)
    train_s = time.perf_counter() - t0

    final_std = hist["latent_std"][-1]
    assert final_std > 0.3, f"VICReg collapse detected! latent_std={final_std:.4f} <= 0.3"

    # Save / load round-trip determinism & size check
    ref_wav = _synth_brass_phrase(duration_s=4.0, base_f0=220.0)
    cand_wav = _synth_brass_phrase(duration_s=4.0, base_f0=220.0, phase_scramble=True)

    with tempfile.TemporaryDirectory() as td:
        ckpt = Path(td) / "soma_jepa.npz"
        jepa.save(ckpt)
        size_kb = ckpt.stat().st_size / 1024.0
        assert size_kb < 500.0, f"Checkpoint too large: {size_kb:.1f} KB (>= 500 KB)"

        jepa2 = SomaAudioJepa.load(ckpt)
        s1 = jepa.score_pair(ref_wav, cand_wav, include_anomalies=False)
        s2 = jepa2.score_pair(ref_wav, cand_wav, include_anomalies=False)
        assert abs(s1.composite_energy - s2.composite_energy) < 1e-6, "Round-trip mismatch!"
        assert abs(s1.latent_l2 - s2.latent_l2) < 1e-6
        assert abs(s1.transition_surprise_p95 - s2.transition_surprise_p95) < 1e-6

    print(
        f"[PASS] JEPA fit ({len(corpus)} clips, {train_s:.2f}s): "
        f"latent_std={final_std:.3f} (>0.3), ckpt={size_kb:.1f} KB (<500 KB), round-trip exact"
    )
    return jepa


def test_defects_and_j0_controls(jepa: SomaAudioJepa) -> None:
    ref = _synth_brass_phrase(duration_s=8.0, base_f0=220.0, phase_scramble=False)
    ref_feats = extract_features(ref)

    # Identical clip -> zero energy, zero anomalies
    s_id = jepa.score_pair(ref, ref)
    assert s_id.composite_energy < 1e-5, f"Identical clip non-zero energy: {s_id.composite_energy}"
    assert len(s_id.top_anomalies) == 0, f"Identical clip produced anomalies: {s_id.top_anomalies}"

    # 1. Phase-scramble ("flute collapse"): Mel-L1 is blind, JEPA catches it!
    cand_phase = _synth_brass_phrase(duration_s=8.0, base_f0=220.0, phase_scramble=True, seed=7)
    s_phase = jepa.score_pair(ref, cand_phase, engine="pms", instrument="brass")
    assert s_phase.mel_l1_db < 1.0, f"Expected Mel-L1 blind spot (<1 dB), got {s_phase.mel_l1_db:.2f} dB"
    assert s_phase.phase_coherence_err > 0.20, f"Missed phase coherence drop: {s_phase.phase_coherence_err:.3f}"
    assert s_phase.waveform_skew_err > 0.30, f"Missed waveform skew drop: {s_phase.waveform_skew_err:.3f}"
    assert s_phase.composite_energy > 0.80, f"JEPA composite energy too low: {s_phase.composite_energy:.3f}"
    assert len(s_phase.top_anomalies) > 0
    assert s_phase.top_anomalies[0].likely_mechanism == "phase_flute_collapse", (
        f"Expected phase_flute_collapse, got {s_phase.top_anomalies[0].likely_mechanism}"
    )

    # 2. Knob-twist at t=4.0 s: small average Mel-L1, sharp surprise spike & timestamp catch!
    cand_twist = _inject_knob_twist(ref, t_twist_s=4.0, dur_s=0.45)
    s_twist = jepa.score_pair(ref, cand_twist, engine="pms", instrument="flugelhorn")
    assert s_twist.transition_surprise_p95 > 0.3, (
        f"Expected transition_surprise_p95 spike, got {s_twist.transition_surprise_p95:.3f}"
    )
    anoms_twist = find_anomalies(jepa, ref, cand_twist, top_k=3)
    assert len(anoms_twist) >= 1
    assert abs(anoms_twist[0].time_s - 4.22) < 0.55, (
        f"Microscope missed knob-twist timestamp (~4.2s): got {anoms_twist[0].time_s:.2f}s"
    )
    assert anoms_twist[0].likely_mechanism == "filter_knob_twist", (
        f"Expected filter_knob_twist, got {anoms_twist[0].likely_mechanism}"
    )

    # 3. Guitar-amp EQ imbalance
    cand_eq = _inject_guitar_amp_eq(ref)
    s_eq = jepa.score_pair(ref, cand_eq, engine="pms", instrument="guitar")
    assert s_eq.composite_energy > 0.8, f"Missed guitar-amp EQ imbalance: {s_eq.composite_energy:.3f}"
    assert len(s_eq.top_anomalies) >= 1
    assert s_eq.top_anomalies[0].likely_mechanism == "guitar_amp_eq_imbalance", (
        f"Expected guitar_amp_eq_imbalance, got {s_eq.top_anomalies[0].likely_mechanism}"
    )

    # 4. Built-in J0-Audio controls
    c_full = jepa.score_with_j0_controls(ref, cand_phase, mode="full")
    c_mel = jepa.score_with_j0_controls(ref, cand_phase, mode="mel_only")
    c_shuf = jepa.score_with_j0_controls(ref, ref, mode="shuffled_correspondence")
    c_rand = jepa.score_with_j0_controls(ref, cand_phase, mode="untrained_random")
    assert c_full.meta["j0_mode"] == "full"
    assert c_mel.meta["j0_mode"] == "mel_only" and c_mel.composite_energy < 1.0
    assert c_shuf.meta["j0_mode"] == "shuffled_correspondence" and c_shuf.composite_energy > 0.1
    assert c_rand.meta["j0_mode"] == "untrained_random"
    # Verify untrained_random uses the exact same composite_energy formula as full
    expected_rand_energy = float(
        0.30 * c_rand.latent_l2
        + 0.25 * c_rand.transition_surprise_mean
        + 0.20 * c_rand.transition_surprise_p95
        + 1.50 * c_rand.phase_coherence_err
        + 0.60 * c_rand.waveform_skew_err
        + 0.05 * c_rand.mel_l1_db
    )
    assert abs(c_rand.composite_energy - expected_rand_energy) < 1e-5, (
        f"untrained_random formula mismatch: {c_rand.composite_energy} vs {expected_rand_energy}"
    )
    assert abs(c_rand.phase_coherence_err - c_full.phase_coherence_err) < 1e-6
    assert abs(c_rand.waveform_skew_err - c_full.waveform_skew_err) < 1e-6
    assert abs(c_rand.mel_l1_db - c_full.mel_l1_db) < 1e-6
    assert c_full.composite_energy > c_mel.composite_energy * 2.0, (
        f"Full JEPA ({c_full.composite_energy:.2f}) should strongly beat Mel-only ({c_mel.composite_energy:.2f}) on phase scramble"
    )

    # Verify raw feature sensitivity
    p_feats = extract_features(cand_phase)
    assert np.mean(ref_feats.matrix[:, IDX_PHASE_COHERENCE]) > np.mean(p_feats.matrix[:, IDX_PHASE_COHERENCE]) + 0.20
    assert abs(np.mean(ref_feats.matrix[:, IDX_SKEWNESS])) > abs(np.mean(p_feats.matrix[:, IDX_SKEWNESS])) + 0.3

    print(
        f"[PASS] Phase-scramble: mel={s_phase.mel_l1_db:.2f} dB (blind!), "
        f"JEPA={s_phase.composite_energy:.2f}, phase_err={s_phase.phase_coherence_err:.2f}, "
        f"skew_err={s_phase.waveform_skew_err:.2f}, mech={s_phase.top_anomalies[0].likely_mechanism}"
    )
    print(
        f"[PASS] Knob-twist @4.2s: p95_surprise={s_twist.transition_surprise_p95:.2f}, "
        f"microscope_t={anoms_twist[0].time_s:.2f}s, mech={anoms_twist[0].likely_mechanism}, "
        f"sev={anoms_twist[0].severity}"
    )
    print(
        f"[PASS] Guitar-amp EQ: JEPA={s_eq.composite_energy:.2f}, mel={s_eq.mel_l1_db:.2f} dB, "
        f"mech={s_eq.top_anomalies[0].likely_mechanism}"
    )
    print(
        f"[PASS] J0-Audio Controls: full={c_full.composite_energy:.2f} vs mel_only={c_mel.composite_energy:.2f}, "
        f"shuf(self)={c_shuf.composite_energy:.2f}, rand={c_rand.composite_energy:.2f}"
    )


def test_edge_cases_and_module_scorer(jepa: SomaAudioJepa) -> None:
    # 1. Ultra-short clips (< 20 ms: 240 samples, 1 sample, empty) & silence
    for arr in (
        np.ones(240, dtype=np.float64),
        np.array([0.25], dtype=np.float32),
        np.zeros(0, dtype=np.float32),
        np.zeros(4800, dtype=np.float32),
    ):
        rms = compute_active_rms(arr, sr=CANONICAL_SR)
        assert np.isfinite(rms) and rms >= 0.0, f"Bad active RMS {rms} for len={arr.size}"
        feats = extract_features(arr, sr=CANONICAL_SR)
        assert feats.matrix.shape[1] == 48 and feats.matrix.shape[0] >= 1
        assert np.all(np.isfinite(feats.matrix)), f"Non-finite features for len={arr.size}"

    # Score two ultra-short/silent clips without crashing or NaN
    short_a = np.ones(240, dtype=np.float32) * 0.2
    short_b = np.zeros(1, dtype=np.float32)
    s_short = jepa.score_pair(short_a, short_b, include_anomalies=False)
    assert np.isfinite(s_short.composite_energy)

    # 2. NaN / Inf corrupted audio & silence in wpe_dereverb (G-08)
    t = np.arange(CANONICAL_SR, dtype=np.float64) / CANONICAL_SR
    x_nan = np.sin(2.0 * np.pi * 440.0 * t)
    x_nan[100] = np.nan
    x_nan[500] = np.inf
    x_nan[900] = -np.inf
    dry_nan, prof_nan = wpe_dereverb(x_nan, sr=CANONICAL_SR)
    assert dry_nan.shape == x_nan.shape and np.all(np.isfinite(dry_nan)), "wpe_dereverb propagated NaN/Inf!"
    assert np.isfinite(prof_nan.rt60_mid_s) and np.isfinite(prof_nan.wet_to_dry_db)

    dry_sil, prof_sil = wpe_dereverb(np.zeros(CANONICAL_SR, dtype=np.float64), sr=CANONICAL_SR)
    assert np.all(np.isfinite(dry_sil)) and np.isfinite(prof_sil.rt60_mid_s)

    # 3. Module-level score_pair (G-02) with shipped checkpoint
    ref = _synth_brass_phrase(duration_s=2.0, base_f0=220.0, phase_scramble=False)
    cand = _synth_brass_phrase(duration_s=2.0, base_f0=220.0, phase_scramble=True, seed=11)
    s_mod = score_pair(ref, cand, engine="pms", instrument="brass")
    assert np.isfinite(s_mod.composite_energy) and s_mod.composite_energy > 0.5
    s_mod_shuf = score_pair(ref, cand, mode="shuffled_correspondence")
    assert s_mod_shuf.meta["j0_mode"] == "shuffled_correspondence"
    assert np.isfinite(s_mod_shuf.composite_energy)

    print("[PASS] Edge cases (<20ms, 1-sample, silence, NaN/Inf WPE) & module-level score_pair")


class TestSomaAudioJepaCore(unittest.TestCase):
    def test_full_core_suite(self) -> None:
        test_feature_speed_and_shape()
        jepa = test_jepa_training_vicreg_and_roundtrip()
        test_defects_and_j0_controls(jepa)
        test_edge_cases_and_module_scorer(jepa)


def main() -> None:
    test_feature_speed_and_shape()
    jepa = test_jepa_training_vicreg_and_roundtrip()
    test_defects_and_j0_controls(jepa)
    test_edge_cases_and_module_scorer(jepa)
    print("ALL SOMA-AUDIO-JEPA CORE TESTS PASSED 100%")


if __name__ == "__main__":
    main()
