"""Unit tests for Rapid Cached ECHOGRAM Iteration Loop (echogram_loop.py)."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from tools.jepa_opt.echogram_loop import (
    CachedEchogramRef,
    RapidEchogramLoop,
    _max_numeric_diff,
    classify_gate,
    void_score,
)


def _write_test_wav(path: Path, f0: float, sr: int = 48_000, dur_s: float = 1.6, noise_amp: float = 0.012, seed: int = 0) -> Path:
    rng = np.random.default_rng(seed)
    n = int(sr * dur_s)
    t = np.arange(n, dtype=np.float64) / sr
    env = np.minimum(1.0, t / 0.015) * np.exp(-1.4 * t)
    sig = np.zeros(n, dtype=np.float64)
    for k in range(1, 14):
        sig += (0.55 / (k ** 1.15)) * np.sin(2.0 * np.pi * k * f0 * t + 0.17 * k)
    # Pink-ish warm noise floor via 1-pole lowpass on white noise
    w = rng.standard_normal(n)
    lp = np.zeros(n, dtype=np.float64)
    a = 0.12
    acc = 0.0
    for i in range(n):
        acc += a * (w[i] - acc)
        lp[i] = acc
    x = 0.45 * env * sig + noise_amp * (0.25 + 0.75 * env) * lp
    x = np.clip(x, -0.95, 0.95)
    wavfile.write(str(path), sr, (x * 32767.0).astype(np.int16))
    return path


class TestEchogramLoop(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        self.ref_wav = _write_test_wav(self.tmp_dir / "ref_g3.wav", f0=196.0, dur_s=2.0, noise_amp=0.018, seed=11)
        self.cand_wav = _write_test_wav(self.tmp_dir / "cand_g3.wav", f0=196.0, dur_s=1.8, noise_amp=0.010, seed=29)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_cached_score_matches_void_score_within_1e6(self) -> None:
        cached = CachedEchogramRef(self.ref_wav)
        self.assertEqual(cached.ref_verdict, "CLEAN")
        self.assertEqual(cached.ref_reasons, [])

        got = cached.score_candidate(self.cand_wav)
        expected = void_score(self.cand_wav, self.ref_wav)
        max_diff = _max_numeric_diff(got, expected)
        self.assertLessEqual(max_diff, 1e-6, f"Cached score drifted by {max_diff}")
        self.assertEqual(got["verdict"], expected["verdict"])
        self.assertEqual(got["reasons"], expected["reasons"])

        # Self-reference path must also match void_score(ref, ref)
        got_self = cached.score_candidate(self.ref_wav)
        exp_self = void_score(self.ref_wav, self.ref_wav)
        self.assertLessEqual(_max_numeric_diff(got_self, exp_self), 1e-6)

    def test_cached_loop_real_speedup(self) -> None:
        loop = RapidEchogramLoop(
            instrument="classical_guitar",
            ref_wav=self.ref_wav,
            midi=55,
            baseline_score=66.75,
            baseline_reasons=["VACUUM_VOID"],
        )
        dec = loop.evaluate_wav(self.cand_wav)
        self.assertIn(dec.gate, ("KEEP", "REPAIR", "KILL"))
        self.assertIn("E_ih:", loop.format_summary(dec))

        bench = loop.benchmark(self.cand_wav, repeats=4)
        self.assertLessEqual(bench["max_abs_diff"], 1e-6)
        self.assertGreaterEqual(
            bench["speedup"],
            1.6,
            f"Expected real speedup >= 1.6x, got {bench['speedup']}x "
            f"(uncached={bench['uncached_ms']}ms, cached={bench['cached_ms']}ms)",
        )

    def test_classify_gate_decisions(self) -> None:
        self.assertEqual(
            classify_gate({"score": 84.0, "verdict": "CLEAN", "reasons": []}, 66.75, ["VACUUM_VOID"]),
            "KEEP",
        )
        self.assertEqual(
            classify_gate({"score": 71.0, "verdict": "QUARANTINE", "reasons": ["VACUUM_VOID"]}, 66.75, ["VACUUM_VOID"]),
            "REPAIR",
        )
        self.assertEqual(
            classify_gate({"score": 60.0, "verdict": "QUARANTINE", "reasons": ["VACUUM_VOID"]}, 66.75, ["VACUUM_VOID"]),
            "KILL",
        )
        self.assertEqual(
            classify_gate({"score": 85.0, "verdict": "QUARANTINE", "reasons": ["CLIPPED"]}, 66.75, ["VACUUM_VOID"]),
            "KILL",
        )


if __name__ == "__main__":
    unittest.main()
