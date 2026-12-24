"""Unit tests for the zero-CDN Randomized Blind ABX Listening Test HTML Generator."""
from __future__ import annotations

import json
import math
import re
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from tools.jepa_opt.blind_abx import (
    DEFAULT_INPUT,
    assign_blind_pairs,
    build_blind_abx_html,
    generate_blind_abx_file,
    main,
)


def _extract_embedded_json(html_text: str) -> dict:
    match = re.search(
        r'<script id="abx-data" type="application/json">(.*?)</script>',
        html_text,
        flags=re.DOTALL,
    )
    if not match:
        raise AssertionError("Embedded #abx-data JSON block missing from HTML")
    return json.loads(match.group(1).replace("<\\/", "</"))


class TestBlindAbx(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_dir = Path(self._tmp.name)
        with DEFAULT_INPUT.open("r", encoding="utf-8") as fh:
            self.atlas = json.load(fh)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_deterministic_seeded_shuffle_reproducible_and_balanced(self) -> None:
        out_dir = self.tmp_dir / "docs" / "abx_blind_test"
        run1 = assign_blind_pairs(self.atlas["records"], output_dir=out_dir, seed=2026)
        run2 = assign_blind_pairs(self.atlas["records"], output_dir=out_dir, seed=2026)
        run3 = assign_blind_pairs(self.atlas["records"], output_dir=out_dir, seed=9999)

        self.assertEqual(run1, run2, "Same seed must produce identical order and A/B assignments")
        self.assertNotEqual(
            [(t["slug"], t["real_slot"]) for t in run1],
            [(t["slug"], t["real_slot"]) for t in run3],
            "Different seeds must permute order and/or A/B assignment",
        )

        n_a = sum(1 for t in run1 if t["real_slot"] == "A")
        n_b = sum(1 for t in run1 if t["real_slot"] == "B")
        self.assertEqual(n_a + n_b, len(run1))
        self.assertLessEqual(abs(n_a - n_b), 1, f"A/B balance skewed: A={n_a}, B={n_b}")
        for t in run1:
            self.assertNotEqual(t["real_slot"], t["pms_slot"])

    def test_atlas_html_zero_cdn_zero_missing_audio_zero_legacy_vox(self) -> None:
        output_html = self.tmp_dir / "docs" / "abx_blind_test" / "index.html"
        doc, payload = build_blind_abx_html(self.atlas, output_path=output_html, seed=2026)

        # Valid basic HTML structure
        self.assertIn("<!DOCTYPE html>", doc)
        self.assertIn("<html lang=\"en\">", doc)
        self.assertIn("</html>", doc)
        self.assertIn("Sample A", doc)
        self.assertIn("Sample B", doc)
        self.assertIn("Fooled the Ear!", doc)
        self.assertIn("Download JSON Report", doc)

        # Zero CDN URLs
        self.assertNotIn("http://", doc)
        self.assertNotIn("https://", doc)

        # Strict SynthV-only VOX rule
        self.assertNotIn("ref/vocal_synth/wavs/", doc)

        # Embedded JSON parses cleanly and matches payload
        embedded = _extract_embedded_json(doc)
        self.assertEqual(embedded["schema"], "pms.blind_abx_test/1.0")
        self.assertEqual(embedded["n_pairs"], payload["n_pairs"])
        self.assertEqual(embedded["n_pairs"], len(self.atlas["records"]))
        self.assertEqual(embedded["n_pairs"], 12)
        for fam in ("Brass", "Reeds", "Strings", "Plucked", "VOX"):
            self.assertIn(fam, embedded["families"])

        # Every relative audio path resolves to a real existing WAV file
        for trial in embedded["trials"]:
            for key in ("audio_a", "audio_b"):
                rel = trial[key]
                self.assertFalse(Path(rel).is_absolute(), f"Expected relative path, got {rel}")
                resolved = (output_html.parent / rel).resolve()
                self.assertTrue(resolved.is_file(), f"Missing audio target for {trial['slug']} ({key}): {resolved}")

    def test_skip_quarantined_refs_filters_cleanly(self) -> None:
        out_dir = self.tmp_dir / "filtered"
        trials = assign_blind_pairs(
            self.atlas["records"],
            output_dir=out_dir,
            seed=2026,
            skip_quarantined_refs=True,
        )
        self.assertTrue(all(not t["ref_quarantined"] for t in trials))
        self.assertEqual(len(trials), 5)

    def test_cli_generates_output_file(self) -> None:
        output_html = self.tmp_dir / "out" / "index.html"
        rc = main(
            [
                "--input",
                str(DEFAULT_INPUT),
                "--output",
                str(output_html),
                "--seed",
                "42",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(output_html.is_file())
        embedded = _extract_embedded_json(output_html.read_text(encoding="utf-8"))
        self.assertEqual(embedded["seed"], 42)
        self.assertEqual(embedded["n_pairs"], len(embedded["trials"]))

    def test_rejects_forbidden_legacy_vocal_synth_path(self) -> None:
        bad_atlas = {
            "schema": "pms.echogram_research_report/1.0",
            "records": [
                {
                    "slug": "bad_vox",
                    "title": "Forbidden Legacy VOX",
                    "family": "VOX",
                    "ref_wav": "/tmp/ref/vocal_synth/wavs/nope.wav",
                    "pms_wav": "/tmp/pms.wav",
                    "ref_quarantined": False,
                }
            ],
        }
        with self.assertRaises(ValueError):
            build_blind_abx_html(
                bad_atlas,
                output_path=self.tmp_dir / "index.html",
                check_paths=False,
            )

    def test_rejects_missing_wav_path(self) -> None:
        missing_atlas = {
            "schema": "pms.echogram_research_report/1.0",
            "records": [
                {
                    "slug": "missing_pair",
                    "title": "Missing WAV",
                    "family": "Brass",
                    "ref_wav": str(self.tmp_dir / "does_not_exist_ref.wav"),
                    "pms_wav": str(self.tmp_dir / "does_not_exist_pms.wav"),
                    "ref_quarantined": False,
                }
            ],
        }
        with self.assertRaises(FileNotFoundError):
            generate_blind_abx_file(
                input_path=self._write_json(self.tmp_dir / "missing.json", missing_atlas),
                output_path=self.tmp_dir / "index.html",
                check_paths=True,
            )

    def test_normalize_pairs_eliminates_loudness_duration_and_filename_giveaways(self) -> None:
        sr = 48000
        # Real: 0.9 s stereo, quiet (-19 dB relative to PMS)
        t_ref = np.arange(int(round(0.9 * sr)), dtype=np.float64) / sr
        ref_amp = 0.8 * (10.0 ** (-19.0 / 20.0))
        ref_l = ref_amp * np.sin(2.0 * math.pi * 440.0 * t_ref)
        ref_r = ref_amp * np.sin(2.0 * math.pi * 442.0 * t_ref)
        ref_pcm = np.round(np.stack([ref_l, ref_r], axis=1) * 32767.0).astype(np.int16)

        # PMS: 2.2 s stereo, +19 dB louder
        t_pms = np.arange(int(round(2.2 * sr)), dtype=np.float64) / sr
        pms_amp = 0.8
        pms_l = pms_amp * np.sin(2.0 * math.pi * 440.0 * t_pms)
        pms_r = pms_amp * np.sin(2.0 * math.pi * 442.0 * t_pms)
        pms_pcm = np.round(np.stack([pms_l, pms_r], axis=1) * 32767.0).astype(np.int16)

        # Deliberately put giveaway words in source filenames.
        ref_wav = self.tmp_dir / "real_trumpet_source.wav"
        pms_wav = self.tmp_dir / "pms_trumpet_synth.wav"
        wavfile.write(str(ref_wav), sr, ref_pcm)
        wavfile.write(str(pms_wav), sr, pms_pcm)

        atlas = {
            "schema": "pms.echogram_research_report/1.0",
            "records": [
                {
                    "slug": "trumpet_c4",
                    "title": "Trumpet C4",
                    "family": "Brass",
                    "ref_wav": str(ref_wav),
                    "pms_wav": str(pms_wav),
                    "ref_quarantined": False,
                }
            ],
        }
        atlas_path = self._write_json(self.tmp_dir / "atlas.json", atlas)
        output_html = self.tmp_dir / "abx" / "index.html"
        norm_dir = self.tmp_dir / "abx" / "audio"

        rc = main(
            [
                "--input",
                str(atlas_path),
                "--output",
                str(output_html),
                "--normalize-pairs",
                str(norm_dir),
                "--seed",
                "2026",
            ]
        )
        self.assertEqual(rc, 0)
        self.assertTrue(output_html.is_file())

        html_text = output_html.read_text(encoding="utf-8")
        embedded = _extract_embedded_json(html_text)
        self.assertTrue(embedded["normalized_pairs"])
        self.assertEqual(embedded["n_pairs"], 1)

        trial = embedded["trials"][0]
        for key in ("audio_a", "audio_b"):
            rel = trial[key]
            self.assertNotIn("real", rel.lower(), f"Giveaway 'real' leaked into audio src: {rel}")
            self.assertNotIn("pms", rel.lower(), f"Giveaway 'pms' leaked into audio src: {rel}")

        self.assertTrue(trial["audio_a"].endswith("trumpet_c4_a.wav"))
        self.assertTrue(trial["audio_b"].endswith("trumpet_c4_b.wav"))

        path_a = (output_html.parent / trial["audio_a"]).resolve()
        path_b = (output_html.parent / trial["audio_b"]).resolve()
        sr_a, pcm_a = wavfile.read(str(path_a))
        sr_b, pcm_b = wavfile.read(str(path_b))

        self.assertEqual(pcm_a.dtype, np.int16)
        self.assertEqual(pcm_b.dtype, np.int16)
        self.assertEqual(sr_a, sr_b)
        self.assertEqual(pcm_a.shape, pcm_b.shape)
        self.assertEqual(pcm_a.shape[1], 2, "Stereo channels must be preserved")

        dur_a = pcm_a.shape[0] / float(sr_a)
        dur_b = pcm_b.shape[0] / float(sr_b)
        self.assertEqual(abs(dur_a - dur_b), 0.0, f"Duration mismatch: {dur_a} vs {dur_b}")
        self.assertAlmostEqual(dur_a, 0.9, places=6)

        fa = pcm_a.astype(np.float64) / 32768.0
        fb = pcm_b.astype(np.float64) / 32768.0
        rms_a = float(np.sqrt(np.mean(fa ** 2)))
        rms_b = float(np.sqrt(np.mean(fb ** 2)))
        d_rms_db = abs(20.0 * math.log10(rms_a / rms_b))
        self.assertLessEqual(d_rms_db, 0.002, f"RMS mismatch exceeds 0.002 dB: {d_rms_db:.6f} dB")

        # Strict 0 clipped samples >= 0.999
        self.assertEqual(int(np.sum(np.abs(fa) >= 0.999)), 0)
        self.assertEqual(int(np.sum(np.abs(fb) >= 0.999)), 0)

        # Smooth 20 ms cosine fade-out ends cleanly at zero
        self.assertLess(float(np.max(np.abs(fa[-1]))), 1e-3)
        self.assertLess(float(np.max(np.abs(fb[-1]))), 1e-3)

    def test_normalize_pairs_handles_float32_int32_mixed_sr_and_channels(self) -> None:
        sr_r = 44100
        sr_p = 48000
        # Real: float32 mono, 0.5 s
        t_r = np.arange(int(round(0.5 * sr_r)), dtype=np.float32) / sr_r
        ref_f32 = (0.3 * np.sin(2.0 * math.pi * 220.0 * t_r)).astype(np.float32)
        # PMS: int32 (PCM24/32 style) stereo, 0.8 s, louder with cresty transient
        t_p = np.arange(int(round(0.8 * sr_p)), dtype=np.float64) / sr_p
        pms_sig = 0.6 * np.sin(2.0 * math.pi * 220.0 * t_p)
        pms_sig[500] = 0.999
        pms_i32 = np.round(np.stack([pms_sig, pms_sig], axis=1) * 2147483647.0).astype(np.int32)

        ref_wav = self.tmp_dir / "ref_f32.wav"
        pms_wav = self.tmp_dir / "pms_i32.wav"
        wavfile.write(str(ref_wav), sr_r, ref_f32)
        wavfile.write(str(pms_wav), sr_p, pms_i32)

        atlas = {
            "schema": "pms.echogram_research_report/1.0",
            "records": [
                {
                    "slug": "cello_a3",
                    "title": "Cello A3",
                    "family": "Strings",
                    "ref_wav": str(ref_wav),
                    "pms_wav": str(pms_wav),
                    "ref_quarantined": False,
                }
            ],
        }
        output_html = self.tmp_dir / "mix" / "index.html"
        norm_dir = self.tmp_dir / "mix" / "audio"
        payload = generate_blind_abx_file(
            input_path=self._write_json(self.tmp_dir / "mix.json", atlas),
            output_path=output_html,
            normalize_pairs_dir=norm_dir,
        )
        trial = payload["trials"][0]
        sr_a, pcm_a = wavfile.read(str((output_html.parent / trial["audio_a"]).resolve()))
        sr_b, pcm_b = wavfile.read(str((output_html.parent / trial["audio_b"]).resolve()))

        self.assertEqual(sr_a, sr_r)
        self.assertEqual(sr_b, sr_r)
        self.assertEqual(pcm_a.shape, pcm_b.shape)
        self.assertEqual(pcm_a.shape[1], 2)
        fa = pcm_a.astype(np.float64) / 32768.0
        fb = pcm_b.astype(np.float64) / 32768.0
        d_rms_db = abs(20.0 * math.log10(float(np.sqrt(np.mean(fa ** 2))) / float(np.sqrt(np.mean(fb ** 2)))))
        self.assertLessEqual(d_rms_db, 0.002)
        self.assertEqual(int(np.sum(np.abs(fa) >= 0.999)), 0)
        self.assertEqual(int(np.sum(np.abs(fb) >= 0.999)), 0)

    @staticmethod
    def _write_json(path: Path, data: dict) -> Path:
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


if __name__ == "__main__":
    unittest.main()
