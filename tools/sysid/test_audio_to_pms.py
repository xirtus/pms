"""Unit tests for tools.sysid.audio_to_pms (Audio-to-PMS Inverse-Physics Compiler v1)."""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from tools.ref_names import real
from tools.sysid.audio_to_pms import (
    BODY_EQ_MAX_ABS_GAIN_DB,
    MAX_NYQUIST_FRAC,
    analyze_wav_to_profile,
    compile_audio_to_pms,
)


def _find_ref_wav(rel_path: str) -> Path:
    """Resolve ref WAV from absolute path, worktree, or main repo checkout."""
    direct = Path(rel_path)
    if direct.is_absolute() and direct.is_file():
        return direct
    here = Path(__file__).resolve()
    for parent in here.parents:
        cand = parent / rel_path
        if cand.is_file():
            return cand
    raise FileNotFoundError(f"Could not find reference WAV: {rel_path}")


class TestAudioToPmsCompiler(unittest.TestCase):
    def _verify_real_wav(self, rel_path: str, name: str) -> None:
        wav_path = _find_ref_wav(rel_path)
        with tempfile.TemporaryDirectory(prefix="pms-sysid-") as td:
            out_rs = Path(td) / f"{name}.rs"
            out_json = Path(td) / f"{name}.json"
            out_bin = Path(td) / f"{name}_test"

            report, rust_src = compile_audio_to_pms(
                wav_path,
                name=name,
                out_rs=out_rs,
                out_json=out_json,
            )

            self.assertTrue(out_rs.is_file())
            self.assertTrue(out_json.is_file())
            loaded = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(loaded["schema"], "audio_to_pms.v1")
            self.assertEqual(loaded["name"], name.upper())

            sr = loaded["source"]["sr"]
            nyq_safe = MAX_NYQUIST_FRAC * sr
            self.assertGreater(sr, 0)
            self.assertGreater(loaded["physics"]["f0_median_hz"], 20.0)
            self.assertIn(loaded["family_hint"], ("brass", "reed", "bowed_string", "plucked", "vocal"))

            # Verify modal poles & body EQ invariants
            self.assertGreaterEqual(len(loaded["modal_poles"]), 1)
            self.assertEqual(len(loaded["modal_poles"]), len(loaded["body_eq"]))
            for pole in loaded["modal_poles"] + loaded["body_eq"]:
                self.assertTrue(math.isfinite(pole["freq_hz"]))
                self.assertGreater(pole["freq_hz"], 0.0)
                self.assertLess(pole["freq_hz"], nyq_safe)
                self.assertTrue(math.isfinite(pole["q_factor"]))
                self.assertGreater(pole["q_factor"], 0.0)
                self.assertTrue(math.isfinite(pole["gain_db"]))
                self.assertLessEqual(abs(pole["gain_db"]), BODY_EQ_MAX_ABS_GAIN_DB)

            # Verify air-silk fields present & finite
            air = loaded["air_silk"]
            for key in (
                "lp_cutoff_hz",
                "gain",
                "void_tilt_db_per_oct",
                "void_flatness_1_12k",
                "void_6_12k_dbfs",
                "piriform_dip_4p3_5p2k_db",
                "cycle_void_var_ratio",
            ):
                self.assertIn(key, air)
                self.assertTrue(math.isfinite(air[key]))
            self.assertLess(air["lp_cutoff_hz"], nyq_safe)

            # Verify emitted Rust compiles and passes its embedded #[cfg(test)] checks
            self.assertIn(f"pub const {name.upper()}_PROFILE: CompiledPmsProfile", rust_src)
            compile_res = subprocess.run(
                ["rustc", "--test", "--edition", "2021", str(out_rs), "-o", str(out_bin)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(
                compile_res.returncode,
                0,
                f"rustc failed for {name}:\n{compile_res.stderr}",
            )
            run_res = subprocess.run([str(out_bin)], capture_output=True, text=True)
            self.assertEqual(
                run_res.returncode,
                0,
                f"Rust test binary failed for {name}:\n{run_res.stdout}\n{run_res.stderr}",
            )

    def test_compile_flugelhorn_f4(self) -> None:
        self._verify_real_wav("ref/trumpet/flugelhorn/f4.wav", "flugelhorn_f4")

    def test_compile_cello_a3(self) -> None:
        self._verify_real_wav("ref/cello/a3.wav", "cello_a3")

    def test_compile_guitar_g3(self) -> None:
        self._verify_real_wav("ref/piano/guitar_arpeggios/03_note_G3_m55_v90.wav", "guitar_g3")

    def test_classify_family_real_refs(self) -> None:
        expected = [
            ("ref/trumpet/flugelhorn/f4.wav", "brass"),
            ("ref/cello/a3.wav", "bowed_string"),
            ("ref/piano/guitar_arpeggios/03_note_G3_m55_v90.wav", "plucked"),
            ("ref/woodwinds/clarinet/c4.wav", "reed"),
            (
                real("/Users/xmacbookm5/Projects/ursula/studio/renders/note_refb_v08_m67_3803863043efea49.wav"),
                "vocal",
            ),
        ]
        for ref_path, expected_family in expected:
            with self.subTest(ref=ref_path, expected=expected_family):
                wav_path = _find_ref_wav(ref_path)
                report = analyze_wav_to_profile(wav_path)
                self.assertEqual(
                    report["family_hint"],
                    expected_family,
                    f"{ref_path}: got {report['family_hint']} scores={report['family_scores']}",
                )

    def test_cli_entrypoint(self) -> None:
        wav_path = _find_ref_wav("ref/trumpet/flugelhorn/f4.wav")
        with tempfile.TemporaryDirectory(prefix="pms-sysid-cli-") as td:
            out_rs = Path(td) / "cli_flugel.rs"
            out_json = Path(td) / "cli_flugel.json"
            res = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.sysid.audio_to_pms",
                    "compile",
                    str(wav_path),
                    "--name",
                    "cli_flugel",
                    "--out-rs",
                    str(out_rs),
                    "--out-json",
                    str(out_json),
                ],
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, f"CLI failed:\n{res.stderr}")
            self.assertTrue(out_rs.is_file())
            self.assertTrue(out_json.is_file())
            data = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(data["name"], "CLI_FLUGEL")

    def test_clipped_wav_triggers_quarantine(self) -> None:
        sr = 48000
        t = np.arange(sr, dtype=np.float64) / sr
        sig = 1.6 * np.sin(2.0 * math.pi * 220.0 * t)
        sig = np.clip(sig, -1.0, 1.0)
        pcm = (sig * 32767.0).astype(np.int16)

        with tempfile.TemporaryDirectory(prefix="pms-sysid-clip-") as td:
            wav_path = Path(td) / "clipped.wav"
            out_rs = Path(td) / "clipped.rs"
            out_json = Path(td) / "clipped.json"
            wavfile.write(str(wav_path), sr, pcm)

            report, _ = compile_audio_to_pms(
                wav_path,
                name="clipped_test",
                out_rs=out_rs,
                out_json=out_json,
            )
            loaded = json.loads(out_json.read_text(encoding="utf-8"))
            self.assertEqual(loaded["quarantine"]["verdict"], "QUARANTINE")
            self.assertIn("CLIPPED", loaded["quarantine"]["reasons"])
            self.assertIn("quarantine_clean: false", out_rs.read_text(encoding="utf-8"))
            self.assertEqual(report["quarantine"]["verdict"], "QUARANTINE")


if __name__ == "__main__":
    unittest.main()
