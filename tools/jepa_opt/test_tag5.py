"""Unit tests for Tag5 5-Axis Orthogonal Acoustic Stem Tagger."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.ref_names import real
from tools.jepa_opt.tag5 import build_manifest, tag_wav

REPO_ROOT = Path(__file__).resolve().parents[2]
REFB_NOTE = Path(real("/Users/xmacbookm5/Projects/ursula/studio/renders/note_refb_v08_m67_3803863043efea49.wav"))


class TestTag5(unittest.TestCase):
    def test_tags_real_brass_string_plucked_reed_and_refb(self) -> None:
        cases = [
            (REPO_ROOT / "ref/trumpet/flugelhorn/f4.wav", "brass"),
            (REPO_ROOT / "ref/cello/a3.wav", "bowed_string"),
            (REPO_ROOT / "ref/piano/guitar_arpeggios/03_note_G3_m55_v90.wav", "plucked"),
            (REPO_ROOT / "ref/woodwinds/clarinet/c4.wav", "reed"),
        ]
        if REFB_NOTE.exists():
            cases.append((REFB_NOTE, "vocal"))
        for wav, expected_fam in cases:
            rec = tag_wav(wav)
            self.assertEqual(rec.instrument_family, expected_fam, wav.name)
            self.assertIn(rec.articulation_state, ("sustain", "staccato", "legato_phrase", "onset_transient", "silence"))
            self.assertIn(rec.intensity_band, ("pp", "mp", "mf", "ff"))
            self.assertIn(rec.pitch_register, ("low", "mid", "high", "unpitched"))
            self.assertIn(rec.dry_room_state, ("dry_anechoic", "close_mic_room", "wet_reverberant", "mixed_bleed", "quarantined"))

    def test_rejects_legacy_synthetic_vocal_synth_path(self) -> None:
        fake = REPO_ROOT / "ref/vocal_synth/wavs/voice_refb_v08_opera_diva_G4.wav"
        with self.assertRaises(ValueError):
            tag_wav(fake)

    def test_build_manifest_writes_valid_json(self) -> None:
        wavs = [
            REPO_ROOT / "ref/trumpet/flugelhorn/f4.wav",
            REPO_ROOT / "ref/trumpet/bb/f4.wav",
        ]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "manifest.json"
            m = build_manifest(wavs, out_json=out)
            self.assertEqual(m["schema"], "pms.tag5_manifest/1.0")
            self.assertEqual(m["n_stems"], 2)
            loaded = json.loads(out.read_text(encoding="utf-8"))
            self.assertEqual(len(loaded["records"]), 2)
            self.assertEqual(len(loaded["axes"]), 5)


if __name__ == "__main__":
    unittest.main()
