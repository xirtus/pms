"""Unit & integration tests for Unified PMS + VOX Forge CLI & Optimizer (Slice S4).

Run:
    uv run --with numpy --with scipy python3 tools/jepa_opt/test_forge_cli.py
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import unittest
import warnings
from pathlib import Path
from unittest import mock

import numpy as np

# Ensure repo root is on sys.path when invoked directly as a script
REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from tools.jepa_opt.cli import (  # noqa: E402
    DEFAULT_CHECKPOINT as CLI_DEFAULT_CHECKPOINT,
    DEFAULT_ORACLE_MANIFEST,
    _discover_training_wavs,
)
from tools.jepa_opt.forge import (  # noqa: E402
    DEFAULT_CHECKPOINT as FORGE_DEFAULT_CHECKPOINT,
    JepaForge,
    compute_active_rms,
    detect_crackles,
    format_pms_events_with_controls,
    load_wav_mono,
    match_active_rms,
    write_wav_float32,
)
from tools.jepa_opt.schema import ForgeVerdict, JepaScore, TimestampAnomaly  # noqa: E402
from tools.jepa_opt.vox_adapter import (  # noqa: E402
    FS,
    NATIVE_VOCAL_IDS,
    MoanVoxAssetsMissingError,
    detect_moan_vox,
    list_controls,
    list_vocal_voices,
    pms_bench_bin,
    render_candidate,
    resolve_vocal_id,
)


class TestVoxAdapter(unittest.TestCase):
    def test_catalog_discovery_and_aliases(self) -> None:
        voices = list_vocal_voices()
        ids = {v["id"] for v in voices}
        for expected in NATIVE_VOCAL_IDS:
            self.assertIn(expected, ids, f"Missing native vocal ID: {expected}")
        self.assertEqual(resolve_vocal_id("soprano"), "soprano_pop")
        self.assertEqual(resolve_vocal_id("alto"), "alto_soul")
        self.assertEqual(resolve_vocal_id("tenor"), "tenor_rock")
        self.assertEqual(resolve_vocal_id("choir"), "choir_ensemble")

        ctrls = list_controls("soprano_pop")
        self.assertIn("vibrato_env", ctrls)
        self.assertIn("breathiness", ctrls)

    def test_moan_vox_missing_assets_graceful(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            status = detect_moan_vox(site_dir=Path(tmp) / "nonexistent_site")
            self.assertFalse(status.available)
            self.assertIn("singer.wasm", status.reason)
            with self.assertRaises(MoanVoxAssetsMissingError):
                render_candidate(
                    engine="vox",
                    instrument_or_voice="moan:alice",
                    events_or_params={},
                    out_wav=Path(tmp) / "out.wav",
                    site_dir=Path(tmp) / "nonexistent_site",
                )

    def test_native_vocal_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_wav = Path(tmp) / "soprano.wav"
            rendered = render_candidate(
                engine="vox",
                instrument_or_voice="soprano_pop",
                events_or_params={
                    "note": 67,
                    "velocity": 100,
                    "note_start_s": 0.05,
                    "note_duration_s": 0.85,
                    "duration_s": 1.3,
                    "controls": {"vibrato_env": 0.35, "breathiness": 0.16},
                },
                out_wav=out_wav,
                seed=2026,
            )
            self.assertTrue(rendered.is_file())
            audio, sr = load_wav_mono(rendered, target_sr=FS)
            self.assertEqual(sr, FS)
            self.assertGreater(audio.size, FS)
            self.assertGreater(compute_active_rms(audio, sr=sr), 1e-4)
            crk = detect_crackles(audio, sr=sr, d2_threshold=0.25)
            self.assertTrue(crk["passed"], f"Unexpected crackle in native vocal render: {crk}")


class TestCliHelpAndSmoke(unittest.TestCase):
    def test_cli_help_all_subcommands(self) -> None:
        subcmds = ("train", "score", "microscope", "invert", "optimize", "oracle", "voices")
        proc = subprocess.run(
            [sys.executable, "-m", "tools.jepa_opt.cli", "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=True,
        )
        for cmd in subcmds:
            self.assertIn(cmd, proc.stdout)
            sub_proc = subprocess.run(
                [sys.executable, "-m", "tools.jepa_opt.cli", cmd, "--help"],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=True,
            )
            self.assertEqual(sub_proc.returncode, 0)
            self.assertIn("usage:", sub_proc.stdout.lower())

    def test_cli_score_and_microscope_smoke(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            ref_wav = render_candidate(
                engine="vox",
                instrument_or_voice="soprano_pop",
                events_or_params={"note": 67, "note_duration_s": 0.7, "duration_s": 1.1},
                out_wav=tdir / "ref.wav",
                seed=2026,
            )
            cand_wav = render_candidate(
                engine="vox",
                instrument_or_voice="soprano_pop",
                events_or_params={
                    "note": 67,
                    "note_duration_s": 0.7,
                    "duration_s": 1.1,
                    "controls": {"breathiness": 0.65, "tone_shift": 0.8},
                },
                out_wav=tdir / "cand.wav",
                seed=2026,
            )
            p_score = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.jepa_opt.cli",
                    "score",
                    str(ref_wav),
                    str(cand_wav),
                    "--engine",
                    "vox",
                    "--instrument",
                    "soprano_pop",
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=True,
            )
            data = json.loads(p_score.stdout)
            self.assertEqual(data["engine"], "vox")
            self.assertGreater(data["composite_energy"], 0.0)

            p_mic = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.jepa_opt.cli",
                    "microscope",
                    str(ref_wav),
                    str(cand_wav),
                    "--top-k",
                    "3",
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=True,
            )
            anoms = json.loads(p_mic.stdout)
            self.assertLessEqual(len(anoms), 3)
            self.assertGreaterEqual(len(anoms), 1)


class TestJepaForgeKeepKillAndSpsa(unittest.TestCase):
    def _make_clean_tone(self, path: Path, amp: float = 0.2, freq: float = 440.0) -> Path:
        t = np.arange(FS, dtype=np.float64) / FS
        env = np.minimum(1.0, t / 0.05) * np.minimum(1.0, (1.0 - t) / 0.05)
        x = amp * env * np.sin(2.0 * math.pi * freq * t)
        return write_wav_float32(path, x, sr=FS)

    def _dummy_score(
        self,
        energy: float,
        mel_db: float = 2.0,
        severe_count: int = 0,
    ) -> JepaScore:
        anoms = [
            TimestampAnomaly(
                time_s=0.2 + 0.15 * i,
                window_s=0.04,
                surprise_z=3.8,
                latent_dist=1.2,
                skew_err=0.9,
                phase_err=0.45,
                mel_err_db=6.5,
                severity="breaks_the_illusion",
                likely_mechanism="test_severe",
            )
            for i in range(severe_count)
        ]
        return JepaScore(
            engine="vox",
            instrument="soprano_pop",
            ref_path="ref.wav",
            cand_path="cand.wav",
            latent_l2=energy * 0.5,
            transition_surprise_mean=energy * 0.3,
            transition_surprise_p95=energy * 0.4,
            phase_coherence_err=0.05,
            waveform_skew_err=0.05,
            mel_l1_db=mel_db,
            composite_energy=energy,
            elapsed_ms=5.0,
            top_anomalies=anoms,
        )

    def test_active_rms_matching_within_0_001_db(self) -> None:
        t = np.arange(FS, dtype=np.float64) / FS
        ref = 0.25 * np.sin(2.0 * math.pi * 330.0 * t)
        cand = 0.04 * np.sin(2.0 * math.pi * 330.0 * t)
        matched, err_db = match_active_rms(cand, ref, sr=FS, tol_db=0.001)
        self.assertLessEqual(abs(err_db), 0.001)
        r_ref = compute_active_rms(ref, sr=FS)
        r_mat = compute_active_rms(matched, sr=FS)
        self.assertLessEqual(abs(20.0 * math.log10(r_mat / r_ref)), 0.001)

    def test_keep_and_kill_with_baseline_restore(self) -> None:
        forge = JepaForge()
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            clean_wav = self._make_clean_tone(tdir / "clean.wav")
            baseline_file = tdir / "baseline.events"
            target_file = tdir / "active.events"
            baseline_text = "0.000 set breathiness 0.14\n0.05 on 67 100\n0.9 off 67\n"
            mutated_text = "0.000 set breathiness 0.99\n0.05 on 67 100\n0.9 off 67\n"
            baseline_file.write_text(baseline_text, encoding="utf-8")
            target_file.write_text(mutated_text, encoding="utf-8")

            # 1. KEEP when energy strictly improves, 0 crackles, no severe regression
            v_keep = forge.evaluate_keep_kill(
                before_score=self._dummy_score(1.20),
                after_score=self._dummy_score(0.85),
                cand_wav=clean_wav,
                engine="vox",
                instrument="soprano_pop",
                baseline_backup=baseline_file,
                target_path=target_file,
            )
            self.assertIsInstance(v_keep, ForgeVerdict)
            self.assertEqual(v_keep.verdict, "KEEP")
            self.assertTrue(v_keep.gate_passed)
            self.assertEqual(target_file.read_text(encoding="utf-8"), mutated_text)

            # 2. KILL on degraded energy -> MUST restore baseline verbatim!
            target_file.write_text(mutated_text, encoding="utf-8")
            v_kill_deg = forge.evaluate_keep_kill(
                before_score=self._dummy_score(0.85),
                after_score=self._dummy_score(1.15),
                cand_wav=clean_wav,
                engine="vox",
                instrument="soprano_pop",
                baseline_backup=baseline_file,
                target_path=target_file,
            )
            self.assertEqual(v_kill_deg.verdict, "KILL")
            self.assertFalse(v_kill_deg.gate_passed)
            self.assertEqual(target_file.read_text(encoding="utf-8"), baseline_text)

            # 3. KILL on crackle spike (d2 > 0.25) even if energy improved -> MUST restore baseline!
            crackle_x, _ = load_wav_mono(clean_wav, target_sr=FS)
            crackle_x[FS // 2] += 0.65  # sharp single-sample click => d2 > 1.2 >> 0.25
            crackle_wav = write_wav_float32(tdir / "crackle.wav", crackle_x, sr=FS)
            target_file.write_text(mutated_text, encoding="utf-8")
            v_kill_crk = forge.evaluate_keep_kill(
                before_score=self._dummy_score(1.20),
                after_score=self._dummy_score(0.60),
                cand_wav=crackle_wav,
                engine="vox",
                instrument="soprano_pop",
                baseline_backup=baseline_file,
                target_path=target_file,
            )
            self.assertEqual(v_kill_crk.verdict, "KILL")
            self.assertIn("crackle", v_kill_crk.reason.lower())
            self.assertEqual(target_file.read_text(encoding="utf-8"), baseline_text)

            # 4. KILL on severe anomaly regression -> MUST restore baseline!
            target_file.write_text(mutated_text, encoding="utf-8")
            v_kill_sev = forge.evaluate_keep_kill(
                before_score=self._dummy_score(1.20, severe_count=0),
                after_score=self._dummy_score(0.70, severe_count=1),
                cand_wav=clean_wav,
                engine="vox",
                instrument="soprano_pop",
                baseline_backup=baseline_file,
                target_path=target_file,
            )
            self.assertEqual(v_kill_sev.verdict, "KILL")
            self.assertIn("severe anomaly regression", v_kill_sev.reason.lower())
            self.assertEqual(target_file.read_text(encoding="utf-8"), baseline_text)

    def test_spsa_mini_optimization_loop(self) -> None:
        forge = JepaForge()
        with tempfile.TemporaryDirectory() as tmp:
            tdir = Path(tmp)
            events_path = tdir / "phrase.events"
            events_path.write_text(
                "0.000 cc 11 96\n0.050 on 67 100\n0.750 off 67\n",
                encoding="utf-8",
            )
            # Target reference rendered with shifted controls
            ref_wav = render_candidate(
                engine="vox",
                instrument_or_voice="soprano_pop",
                events_or_params=events_path,
                out_wav=tdir / "target_ref.wav",
                seed=2026,
                duration_s=1.2,
                controls={"breathiness": 0.48, "vibrato_env": 0.55},
            )
            report = forge.optimize_controls_spsa(
                ref_wav=ref_wav,
                events_path=events_path,
                engine="vox",
                instrument="soprano_pop",
                iters=2,
                controls=["breathiness", "vibrato_env"],
                seed=2026,
                out_dir=tdir / "opt_out",
            )
            self.assertIn(report["verdict"]["verdict"], ("KEEP", "KILL"))
            self.assertEqual(len(report["history"]), 3)  # iter 0 + 2 iters
            for entry in report["history"]:
                self.assertLessEqual(abs(entry["active_rms_residual_db"]), 0.001)
            report_path = tdir / "opt_out" / "forge_report.json"
            self.assertTrue(report_path.is_file())
            # G-11: report_json must be recorded inside the serialized forge_report.json
            saved_report = json.loads(report_path.read_text(encoding="utf-8"))
            self.assertEqual(
                saved_report["verdict"]["artifacts"].get("report_json"),
                str(report_path),
            )
            # G-09: best.events must start with a valid clip header runnable by pms_bench
            best_events = tdir / "opt_out" / "best.events"
            self.assertTrue(best_events.is_file())
            ev_lines = [
                ln.strip()
                for ln in best_events.read_text(encoding="utf-8").splitlines()
                if ln.strip() and not ln.strip().startswith("#")
            ]
            self.assertTrue(ev_lines[0].startswith("clip "), f"Missing clip header: {ev_lines[:3]}")
            proc = subprocess.run(
                [str(pms_bench_bin()), str(best_events)],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(proc.returncode, 0, f"pms_bench failed on best.events: {proc.stderr}")


class TestKintsugiGoldClosures(unittest.TestCase):
    def test_g05_short_clip_active_rms(self) -> None:
        """G-05: compute_active_rms must not crash on clips shorter than 20 ms."""
        short = np.ones(240, dtype=np.float64) * 0.25
        rms = compute_active_rms(short, sr=FS)
        self.assertAlmostEqual(rms, 0.25, places=5)
        self.assertEqual(compute_active_rms(np.zeros(10, dtype=np.float64), sr=FS), 0.0)

    def test_g07_unified_default_checkpoint_and_warning(self) -> None:
        """G-07: DEFAULT_CHECKPOINT unified across cli.py & forge.py; warn if missing."""
        expected = REPO_ROOT / "docs" / "amok" / "soma-audio-jepa-pms-vox" / "soma_audio_jepa.npz"
        self.assertEqual(CLI_DEFAULT_CHECKPOINT, expected)
        self.assertEqual(FORGE_DEFAULT_CHECKPOINT, expected)
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "nonexistent_checkpoint.npz"
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                forge = JepaForge(checkpoint=missing)
            self.assertEqual(forge.checkpoint, missing)
            self.assertTrue(
                any("checkpoint not found" in str(w.message).lower() for w in caught),
                f"Expected missing-checkpoint warning, got: {[str(w.message) for w in caught]}",
            )

    def test_g09_clip_header_preservation(self) -> None:
        """G-09: format_pms_events_with_controls places `0.000 set ...` AFTER `clip ...`."""
        orig = [
            "# header comment",
            "clip solo_cello 2.0000 /tmp/old.wav 42",
            "0.000 cc 11 96",
            "0.050 on 55 100",
            "1.500 off 55",
        ]
        formatted = format_pms_events_with_controls(
            orig_lines=orig,
            controls={"bow_pressure": 0.42},
            instrument="solo_cello",
            dur_s=2.0,
            out_wav="/tmp/new_out.wav",
            seed=2026,
        )
        non_comment = [ln for ln in formatted if ln.strip() and not ln.strip().startswith("#")]
        self.assertTrue(non_comment[0].startswith("clip solo_cello 2.0000 /tmp/new_out.wav 42"))
        self.assertEqual(non_comment[1], "0.000 set bow_pressure 0.420000")
        self.assertEqual(non_comment[2], "0.000 cc 11 96")

    def test_g06_train_excludes_oracle_wavs(self) -> None:
        """G-06: _discover_training_wavs excludes oracle source/better/worse WAV stems."""
        default_dirs = [REPO_ROOT / "ref" / "cc0_solos", REPO_ROOT / "ref" / "flugelhorn"]
        all_wavs, zero_ex = _discover_training_wavs(default_dirs, exclude_oracle_manifest=None)
        clean_wavs, ex_count = _discover_training_wavs(
            default_dirs, exclude_oracle_manifest=DEFAULT_ORACLE_MANIFEST
        )
        self.assertEqual(zero_ex, 0)
        self.assertGreaterEqual(ex_count, 8, f"Expected >= 8 oracle source WAVs excluded, got {ex_count}")
        self.assertEqual(len(all_wavs) - len(clean_wavs), ex_count)
        clean_names = {p.name for p in clean_wavs}
        self.assertNotIn("feels_so_good_95s.wav", clean_names)
        self.assertNotIn("bach_suite1_bwv1007_prelude.wav", clean_names)

    def test_g03_cli_invert_multinote_and_single_wpe(self) -> None:
        """G-03: cli.py invert produces genuine multi-note .events & runs WPE at most once."""
        bach_wav = REPO_ROOT / "ref/cc0_solos/continuous/cello/bach_suite1_bwv1007_prelude.wav"
        self.assertTrue(bach_wav.is_file())
        with tempfile.TemporaryDirectory() as tmp:
            out_ev = Path(tmp) / "cello_inv.events"
            # Verify single-WPE invocation via in-process spy
            import tools.jepa_opt.inverse_dynamics as inv_mod

            wpe_calls = []
            real_wpe = inv_mod.wpe_dereverb

            def _counting_wpe(*args, **kwargs):
                wpe_calls.append(1)
                return real_wpe(*args, **kwargs)

            forge = JepaForge()
            with mock.patch.object(inv_mod, "wpe_dereverb", side_effect=_counting_wpe):
                forge.invert_reference(
                    ref_wav=bach_wav,
                    instrument="solo_cello",
                    out_events=out_ev,
                    dereverb=True,
                    max_dur_s=4.0,
                )
            self.assertEqual(len(wpe_calls), 1, f"Expected WPE to run once, ran {len(wpe_calls)} times")
            text = out_ev.read_text(encoding="utf-8")
            self.assertNotIn("JepaForge fallback", text)
            on_lines = [ln for ln in text.splitlines() if " on " in ln]
            self.assertGreaterEqual(len(on_lines), 3, f"Expected multi-note .events, got {len(on_lines)} notes")
            # Verify cached checkpoint exists
            cached_ckpt = REPO_ROOT / "docs/amok/soma-audio-jepa-pms-vox/inv_solo_cello.npz"
            self.assertTrue(cached_ckpt.is_file(), f"Missing cached inverse checkpoint: {cached_ckpt}")

            # Verify CLI end-to-end works cleanly using cached checkpoint
            cli_out = Path(tmp) / "cello_cli.events"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "tools.jepa_opt.cli",
                    "invert",
                    str(bach_wav),
                    "--instrument",
                    "solo_cello",
                    "--dereverb",
                    "--max-dur",
                    "3.0",
                    "--out",
                    str(cli_out),
                    "--json",
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                check=True,
            )
            payload = json.loads(proc.stdout)
            self.assertEqual(payload["instrument"], "solo_cello")
            cli_on_lines = [ln for ln in cli_out.read_text(encoding="utf-8").splitlines() if " on " in ln]
            self.assertGreaterEqual(len(cli_on_lines), 3)

    def test_g01_cli_oracle_checkpoint_and_json(self) -> None:
        """G-01: cli.py oracle accepts --checkpoint, --j0-controls, --baseline, and bare --json."""
        proc = subprocess.run(
            [
                sys.executable,
                "-m",
                "tools.jepa_opt.cli",
                "oracle",
                "--checkpoint",
                str(CLI_DEFAULT_CHECKPOINT),
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"cli.py oracle failed: {proc.stderr}")
        data = json.loads(proc.stdout)
        self.assertIn("scorers", data)
        self.assertGreaterEqual(len(data["scorers"]), 1)
        self.assertEqual(data["scorers"][0]["num_pairs"], 15)


if __name__ == "__main__":
    unittest.main(verbosity=2)
