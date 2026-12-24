"""Unit tests for the zero-CDN Randomized Blind ABX Listening Test HTML Generator."""
from __future__ import annotations

import json
import re
import tempfile
import unittest
from pathlib import Path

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

    @staticmethod
    def _write_json(path: Path, data: dict) -> Path:
        path.write_text(json.dumps(data), encoding="utf-8")
        return path


if __name__ == "__main__":
    unittest.main()
