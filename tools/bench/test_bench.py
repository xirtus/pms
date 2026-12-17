"""Run with python3 -m unittest discover -s tools/bench."""
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import bench


class ReferenceBenchTests(unittest.TestCase):
    def test_mallets_use_early_decay_window(self):
        note = {"kind": "note", "events": [[0, "on", 60, 80], [1.5, "off", 60]]}
        names = "marimba vibraphone celesta tubular_bells steelpan bongos congas".split()
        man = {name: {"C4": note} for name in names + ["oboe"]}
        selection = bench.select(man, ["mallets"], None)
        self.assertEqual(set(selection), set(names))
        for clips in selection.values():
            self.assertEqual(bench.window(clips["C4"]), (0.06, 0.75))
        self.assertFalse(bench.select(man, ["oboe"], None)["oboe"]["C4"]["decays"])

    def test_changed_capture_invalidates_features(self):
        with tempfile.TemporaryDirectory() as root, \
             patch.object(bench, "REF", root), patch.object(bench, "CACHE", root), \
             patch.object(bench, "load", side_effect=lambda path: Path(path).read_bytes()), \
             patch.object(bench, "features", side_effect=lambda data, clip: {"data": data}) as extract:
            clip = {"ref": "note.wav"}
            path = Path(root, clip["ref"])
            path.write_bytes(b"first")
            bench._ref(clip)
            bench._ref(clip)
            self.assertEqual(extract.call_count, 1)
            path.write_bytes(b"other")
            os.utime(path, (100, 100))
            self.assertEqual(bench._ref(clip)["data"], b"other")

    def test_held_out_extreme_cannot_shift_training_gain_or_pitch(self):
        # Four clips yield one held-out observation. Make the median differ
        # between the complete set and the three training observations.
        clips = {str(i): {"kind": "note", "dur": 1, "events": [[0, "on", 60, 80]]}
                 for i in range(4)}
        held = bench.held_out("marimba", clips)
        training = iter([1, 2, 8])
        ref = [{"rms": 90 if name in held else next(training), "f0": 440}
               for name in clips]
        cand = [{"rms": 0, "f0": 440 * 2 ** (c["rms"] / 1200)} for c in ref]
        with patch.object(bench, "manifests", return_value={"marimba": clips}), \
             patch.object(bench, "Pool") as pool, patch.object(bench.subprocess, "run") as render, \
             patch.object(bench, "compare", return_value={"clk": 0}):
            pool.return_value.__enter__.return_value.map.side_effect = [ref, cand]
            render.return_value.returncode = 0
            render.return_value.stderr = ""
            def fake_render(*args, **kwargs):
                render.return_value.stdout = "\n".join(
                    line.split()[3] + " 0" for line in kwargs["input"].splitlines() if line.startswith("clip "))
                return render.return_value
            render.side_effect = fake_render
            score = bench.run(strict_holdout=True)["marimba"]["summary"]
            self.assertEqual((score["gain"], score["tune"], score["n"]), (2, 2, 4))
