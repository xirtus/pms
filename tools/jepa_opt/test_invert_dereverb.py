"""Self-test suite for WB3 (WPE Dereverberation) & WB5 (JEPA Inverse Dynamics)."""
from __future__ import annotations

import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

import numpy as np

# Ensure repo root is on sys.path whether invoked as script or module
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.jepa_opt.dereverb import (  # noqa: E402
    STAGE_PRESETS,
    envelope_modulation_depth,
    load_wav_mono,
    wpe_dereverb,
)
from tools.jepa_opt.inverse_dynamics import (  # noqa: E402
    JepaInverseDynamics,
    f0_stability_metrics,
    track_f0_viterbi,
)

BACH_WAV = REPO_ROOT / "ref/cc0_solos/continuous/cello/bach_suite1_bwv1007_prelude.wav"
PMS_BENCH = REPO_ROOT / "target/release/pms_bench"


def test_wpe_dereverb_bach_prelude() -> dict:
    """Verify WPE dereverberation on real wet cathedral cello recording (0-14 s)."""
    assert BACH_WAV.exists(), f"Missing reference WAV: {BACH_WAV}"
    x_wet, sr = load_wav_mono(BACH_WAV, sr_target=48000, max_dur_s=14.0)
    assert len(x_wet) == 14 * 48000, f"Unexpected length: {len(x_wet)}"

    t0 = time.perf_counter()
    x_dry, profile = wpe_dereverb(x_wet, sr=sr, taps=10, delay=3, iterations=3)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    assert x_dry.shape == x_wet.shape
    assert np.all(np.isfinite(x_dry)), "Non-finite samples in dereverberated output"

    mod_before = envelope_modulation_depth(x_wet, sr=sr)
    mod_after = envelope_modulation_depth(x_dry, sr=sr)
    mod_gain_pct = 100.0 * (mod_after - mod_before) / max(mod_before, 1e-9)

    # Pitch tracking stability before vs after WPE (cello range ~65..520 Hz)
    _, f0_wet, v_wet = track_f0_viterbi(x_wet, sr=sr, hop_ms=20.0, fmin=58.0, fmax=580.0)
    _, f0_dry, v_dry = track_f0_viterbi(x_dry, sr=sr, hop_ms=20.0, fmin=58.0, fmax=580.0)
    stab_wet = f0_stability_metrics(f0_wet, v_wet)
    stab_dry = f0_stability_metrics(f0_dry, v_dry)

    print(
        f"[WB3 Bach 0-14s] elapsed={elapsed_ms:.1f}ms | "
        f"mod_depth: {mod_before:.4f} -> {mod_after:.4f} ({mod_gain_pct:+.1f}%) | "
        f"RT60(L/M/H)={profile.rt60_low_s:.2f}/{profile.rt60_mid_s:.2f}/{profile.rt60_high_s:.2f}s | "
        f"wet/dry={profile.wet_to_dry_db:.2f}dB | preset={profile.recommended_stage_preset}"
    )
    print(
        f"[WB3 Pitch Stab] wet voiced={stab_wet['voiced_ratio']:.3f} oct_jump={stab_wet['octave_jump_rate']:.4f} "
        f"jitter={stab_wet['median_step_cents']:.1f}c | "
        f"dry voiced={stab_dry['voiced_ratio']:.3f} oct_jump={stab_dry['octave_jump_rate']:.4f} "
        f"jitter={stab_dry['median_step_cents']:.1f}c"
    )

    assert mod_after > mod_before, (
        f"Expected WPE to increase envelope modulation depth: before={mod_before:.4f}, after={mod_after:.4f}"
    )
    assert profile.recommended_stage_preset in STAGE_PRESETS
    assert profile.recommended_stage_preset in {"StoneChapel", "RecitalWood"}, (
        f"Expected StoneChapel/RecitalWood for wet Bach cello, got {profile.recommended_stage_preset} ({profile})"
    )
    assert stab_dry["octave_jump_rate"] <= max(0.05, stab_wet["octave_jump_rate"] + 0.01), (
        f"Unexpected pitch instability after WPE: wet={stab_wet}, dry={stab_dry}"
    )
    assert stab_dry["voiced_ratio"] > 0.50, f"Low voiced ratio on Bach cello: {stab_dry['voiced_ratio']}"

    return {
        "elapsed_ms": elapsed_ms,
        "mod_before": mod_before,
        "mod_after": mod_after,
        "mod_gain_pct": mod_gain_pct,
        "profile": profile,
        "stab_wet": stab_wet,
        "stab_dry": stab_dry,
    }


def test_wpe_dry_vs_wet_discrimination() -> None:
    """Verify WPE room profiler separates dry close-mic from synthetic reverberant hall."""
    sr = 48000
    dur = 4.0
    n = int(dur * sr)
    t = np.arange(n, dtype=np.float64) / sr
    # Multi-note broadband harmonic phrase with clear inter-note gaps
    notes_hz = [196.0, 293.66, 392.0, 329.63, 246.94, 349.23, 440.0, 220.0]
    dry_sig = np.zeros(n, dtype=np.float64)
    step_s = 0.48
    for idx, f0 in enumerate(notes_hz):
        s0 = int(idx * step_s * sr)
        nd = int(0.24 * sr)
        s1 = min(n, s0 + nd)
        if s1 <= s0:
            break
        lt = np.arange(s1 - s0, dtype=np.float64) / sr
        env = np.sin(np.pi * lt / (lt[-1] + 1e-9)) ** 0.7
        # Realistic vibrato + rich harmonic stack (8 harmonics)
        phase_vib = 0.015 * np.sin(2.0 * np.pi * 5.5 * lt)
        tone = sum((1.0 / h) * np.sin(2.0 * np.pi * f0 * h * (lt + phase_vib / f0)) for h in range(1, 9))
        dry_sig[s0:s1] += 0.25 * env * tone

    rng = np.random.default_rng(7)
    ir_len = int(2.0 * sr)
    ir_t = np.arange(ir_len, dtype=np.float64) / sr
    # Realistic cathedral RIR: direct impulse + 20 ms pre-delay + dense RT60=1.8s tail (DRR ~ 0 dB)
    ir = np.zeros(ir_len, dtype=np.float64)
    ir[0] = 1.0
    pre = int(0.020 * sr)
    tail = rng.normal(0.0, 1.0, size=ir_len - pre) * np.exp(-6.9078 * ir_t[: ir_len - pre] / 1.8)
    ir[pre:] = 0.014 * tail
    wet_sig = np.convolve(dry_sig, ir)[:n]

    _, prof_dry = wpe_dereverb(dry_sig, sr=sr, taps=10, delay=3, iterations=3)
    wet_derev, prof_wet = wpe_dereverb(wet_sig, sr=sr, taps=10, delay=3, iterations=3)

    mod_w = envelope_modulation_depth(wet_sig, sr=sr)
    mod_wd = envelope_modulation_depth(wet_derev, sr=sr)
    print(
        f"[WB3 Synth] dry_rt60={prof_dry.rt60_mid_s:.2f}s ({prof_dry.recommended_stage_preset}) | "
        f"wet_rt60={prof_wet.rt60_mid_s:.2f}s ({prof_wet.recommended_stage_preset}) | "
        f"synth_mod: {mod_w:.4f} -> {mod_wd:.4f}"
    )
    assert prof_dry.recommended_stage_preset == "StudioBooth", (
        f"Expected StudioBooth for dry signal, got {prof_dry.recommended_stage_preset}"
    )
    assert prof_wet.rt60_mid_s > prof_dry.rt60_mid_s * 1.5, (
        f"Wet RT60 ({prof_wet.rt60_mid_s}) should clearly exceed dry RT60 ({prof_dry.rt60_mid_s})"
    )
    assert mod_wd > mod_w, (
        f"WPE should increase modulation depth on synthetic reverberant signal: {mod_w:.4f} -> {mod_wd:.4f}"
    )


def test_inverse_dynamics_rollouts_and_export() -> dict:
    """Verify JepaInverseDynamics rollout training, low held-out MAE, .npz I/O, slew guard & export."""
    assert PMS_BENCH.exists(), f"Missing pms_bench binary: {PMS_BENCH}"

    t0 = time.perf_counter()
    model = JepaInverseDynamics(instrument="bb_flugelhorn", sr=48000, hop_ms=20.0, n_hidden=192, alpha=12.0)
    metrics = model.train_from_rollouts(
        pms_bench_bin=PMS_BENCH,
        instrument="bb_flugelhorn",
        n_rollouts=8,
        dur_s=3.0,
        seed=42,
    )
    train_ms = (time.perf_counter() - t0) * 1000.0

    print(
        f"[WB5 Flugelhorn] train={train_ms:.1f}ms | train_mae={metrics['train_mae']:.4f} | "
        f"val_mae={metrics['val_mae']:.4f} | active_val_mae={metrics['active_val_mae']:.4f} | "
        f"per_ctl={metrics['per_control_val_mae']} | max_slew={metrics['val_max_slew_per_s']}"
    )

    assert metrics["val_mae"] < 0.20, f"Held-out val_mae too high: {metrics['val_mae']}"
    assert metrics["active_val_mae"] < 0.18, f"Held-out active_val_mae too high: {metrics['active_val_mae']}"
    assert metrics["per_control_val_mae"]["cc11_expr"] < 0.14, (
        f"CC11 expression recovery MAE too high: {metrics['per_control_val_mae']['cc11_expr']}"
    )
    assert metrics["val_max_slew_per_s"]["formant"] <= 5.0, (
        f"Formant slew exceeded 5.0/s: {metrics['val_max_slew_per_s']['formant']}"
    )

    with tempfile.TemporaryDirectory(prefix="test_jepa_invdyn_") as tmpdir:
        tmp = Path(tmpdir)
        # 1) Save & load .npz round-trip verification
        ckpt = model.save(tmp / "flugelhorn_invdyn.npz")
        reloaded = JepaInverseDynamics.load(ckpt)

        x_cello, sr = load_wav_mono(BACH_WAV, sr_target=48000, max_dur_s=4.0)
        p1 = model.predict(x_cello, sr=sr, dereverb=False)
        p2 = reloaded.predict(x_cello, sr=sr, dereverb=False)
        for key in ("cc11_expr", "brassiness", "bow_pressure", "breath_noise", "formant"):
            diff = float(np.max(np.abs(p1[key] - p2[key])))
            assert diff < 1e-12, f"Save/load mismatch on {key}: {diff}"

        # 2) Verify legato CC11 floor guard & formant slew <= 5.0/s on real audio
        voiced = p1["voiced"]
        if np.any(voiced):
            min_voiced_cc11 = float(np.min(p1["cc11_expr"][voiced]))
            assert min_voiced_cc11 >= 0.18, f"CC11 dropped mid-slur: min={min_voiced_cc11:.4f}"
        assert p1["slew_rates"]["formant"] <= 5.0, (
            f"Formant slew exceeded 5.0/s on real audio: {p1['slew_rates']['formant']}"
        )

        # 3) Export ready-to-render .events script and verify pms_bench renders it cleanly
        ev_path = tmp / "bach_exported.events"
        out_wav = tmp / "bach_rendered.wav"
        exp = reloaded.export_events(
            ref_wav=BACH_WAV,
            instrument="solo_cello",
            out_events_path=ev_path,
            dereverb=True,
            out_wav_path=out_wav,
            max_dur_s=4.0,
        )
        assert ev_path.exists() and exp["n_notes"] >= 3, f"Export produced too few notes: {exp}"
        assert exp["slew_rates"]["formant"] <= 5.0, f"Export formant slew > 5.0/s: {exp['slew_rates']}"

        proc = subprocess.run([str(PMS_BENCH), str(ev_path)], capture_output=True, text=True, check=False)
        assert proc.returncode == 0, f"pms_bench failed on exported .events: {proc.stderr}"
        assert "unknown control" not in proc.stderr.lower(), f"Unknown control warning: {proc.stderr}"
        assert out_wav.exists() and out_wav.stat().st_size > 10000, "Rendered WAV missing or empty"
        y_ren, _ = load_wav_mono(out_wav, sr_target=48000)
        rms_ren = float(np.sqrt(np.mean(y_ren * y_ren)))
        assert rms_ren > 1e-3, f"Rendered WAV is nearly silent: rms={rms_ren:.6f}"
        print(
            f"[WB5 Export] notes={exp['n_notes']} lines={exp['n_lines']} "
            f"formant_slew={exp['slew_rates']['formant']:.3f}/s rendered_rms={rms_ren:.4f} (pms_bench OK)"
        )

    return metrics


class TestInvertAndDereverb(unittest.TestCase):
    """Unittest discovery wrapper for WB3 WPE Dereverberation & WB5 Inverse Dynamics."""

    def test_wb3_wpe_dereverb_bach_prelude(self) -> None:
        wb3 = test_wpe_dereverb_bach_prelude()
        self.assertGreater(wb3["mod_after"], wb3["mod_before"])

    def test_wb3_wpe_dry_vs_wet_discrimination(self) -> None:
        test_wpe_dry_vs_wet_discrimination()

    def test_wb5_inverse_dynamics_rollouts_and_export(self) -> None:
        wb5 = test_inverse_dynamics_rollouts_and_export()
        self.assertLess(wb5["active_val_mae"], 0.18)


def main() -> None:
    wb3 = test_wpe_dereverb_bach_prelude()
    test_wpe_dry_vs_wet_discrimination()
    wb5 = test_inverse_dynamics_rollouts_and_export()
    print(
        f"ALL TESTS PASSED | WB3 mod_gain={wb3['mod_gain_pct']:+.1f}% preset={wb3['profile'].recommended_stage_preset} | "
        f"WB5 active_val_mae={wb5['active_val_mae']:.4f} formant_slew={wb5['val_max_slew_per_s']['formant']:.3f}/s"
    )


if __name__ == "__main__":
    unittest.main(verbosity=2)
