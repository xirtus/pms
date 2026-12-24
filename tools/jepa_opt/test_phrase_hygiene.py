"""Unit tests for `tools.jepa_opt.phrase_hygiene`."""
from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from tools.jepa_opt.phrase_hygiene import (
    Event,
    clean_events_script,
    clean_pitch_bend,
    main as cli_main,
    match_wav_rms_stereo,
    measure_max_intranote_pb_jump,
    parse_events_text,
    prune_micro_stutters,
    smooth_embouchure_controls,
)


class TestPitchBendHygiene(unittest.TestCase):
    def test_despikes_12s_sawtooth_spike_and_clamps_slew(self) -> None:
        """Fail-before / pass-after: `5534 -> 7031 -> 5624` 10 ms spike is eliminated."""
        raw_script = "\n".join(
            [
                "clip bb_flugelhorn 15.0000 out.wav 2026",
                "12.3680 pb 5704",
                "12.3680 on 72 110",
                "12.3840 pb 6149",
                "12.3940 pb 6752",
                "12.4040 pb 7242",
                "12.4140 pb 7912",
                "12.4240 pb 8287",
                "12.4340 pb 8049",
                "12.4440 pb 5922",
                "12.4540 pb 5534",
                "12.4640 pb 7031",
                "12.4740 pb 5624",
                "12.4840 pb 5611",
                "12.5580 pb 4915",
                "12.5580 on 70 116",
                "12.5740 pb 8149",
                "12.5780 off 72",
                "12.5840 pb 8827",
                "12.8000 off 70",
            ]
        )
        raw_events = parse_events_text(raw_script)[0].events

        # Fail-before check: raw script has massive intra-note PB jumps (> 380).
        raw_max_jump = measure_max_intranote_pb_jump(raw_events, boundary_grace_ms=25.0)
        self.assertGreaterEqual(raw_max_jump, 1497)

        cleaned_events, stats = clean_pitch_bend(
            raw_events,
            spike_thresh=350,
            max_slew_per_10ms=380.0,
            boundary_grace_ms=25.0,
        )

        # Pass-after check: spike despiked and every 10 ms intra-note jump <= 380.
        self.assertGreaterEqual(stats["pb_spikes_despiked"], 1)
        clean_max_jump = measure_max_intranote_pb_jump(cleaned_events, boundary_grace_ms=25.0)
        self.assertLessEqual(clean_max_jump, 380)

        # Verify the 12.4640 spike value (7031) is completely gone.
        pb_by_t = {round(e.time_s, 4): int(e.args[0]) for e in cleaned_events if e.kind == "pb"}
        self.assertLess(abs(pb_by_t[12.4640] - pb_by_t[12.4540]), 381)
        self.assertLess(abs(pb_by_t[12.4740] - pb_by_t[12.4640]), 381)

        # Verify deliberate note-boundary legato glide (12.5580 -> 12.5740) is preserved.
        self.assertEqual(pb_by_t[12.5580], 4915)
        self.assertEqual(pb_by_t[12.5740], 8149)

    def test_pure_isolated_sawtooth_median3(self) -> None:
        """Exact synthetic 5534 -> 7031 -> 5624 single-frame outlier."""
        evs = [
            Event(0.000, "on", ("72", "100")),
            Event(0.100, "pb", ("5534",)),
            Event(0.110, "pb", ("7031",)),
            Event(0.120, "pb", ("5624",)),
            Event(0.130, "pb", ("5611",)),
            Event(0.200, "off", ("72",)),
        ]
        self.assertEqual(measure_max_intranote_pb_jump(evs), 1497)
        cleaned, stats = clean_pitch_bend(evs)
        self.assertEqual(stats["pb_spikes_despiked"], 1)
        self.assertLessEqual(measure_max_intranote_pb_jump(cleaned), 380)
        pb_vals = [int(e.args[0]) for e in cleaned if e.kind == "pb"]
        self.assertEqual(pb_vals, [5534, 5624, 5624, 5611])


class TestMicroStutterPruner(unittest.TestCase):
    def test_prunes_aba_bounce_under_45ms(self) -> None:
        """Exact `8.358 on 77 -> 8.398 on 76` (40 ms) A-B-A bounce is pruned."""
        raw_script = "\n".join(
            [
                "clip bb_flugelhorn 15.0000 out.wav 2026",
                "8.1680 on 76 118",
                "8.1880 off 77",
                "8.3580 on 77 111",
                "8.3780 off 76",
                "8.3980 on 76 117",
                "8.4180 off 77",
                "8.4780 on 77 116",
                "8.4980 off 76",
            ]
        )
        raw_events = parse_events_text(raw_script)[0].events
        self.assertEqual(sum(1 for e in raw_events if e.kind == "on"), 4)

        cleaned, stats = prune_micro_stutters(raw_events, min_note_ms=45.0)
        self.assertEqual(stats["stutters_pruned"], 1)
        self.assertEqual(stats["events_removed"], 4)

        remaining = [(round(e.time_s, 4), e.kind, int(e.args[0])) for e in cleaned]
        self.assertEqual(
            remaining,
            [
                (8.1680, "on", 76),
                (8.1880, "off", 77),
                (8.4780, "on", 77),
                (8.4980, "off", 76),
            ],
        )

    def test_prunes_same_pitch_micro_stutter_and_keeps_valid_notes(self) -> None:
        """Same-pitch `< 45 ms` retrigger is pruned; `>= 45 ms` retrigger is kept."""
        evs = [
            Event(1.000, "on", ("72", "110")),
            Event(1.020, "off", ("72",)),
            Event(1.035, "on", ("72", "105")),  # 35 ms after on / 15 ms after off -> prune
            Event(1.500, "off", ("72",)),
            Event(1.600, "on", ("72", "112")),  # 100 ms gap -> keep
            Event(2.000, "off", ("72",)),
        ]
        cleaned, stats = prune_micro_stutters(evs, min_note_ms=45.0)
        self.assertEqual(stats["stutters_pruned"], 1)
        on_times = [round(e.time_s, 3) for e in cleaned if e.kind == "on"]
        off_times = [round(e.time_s, 3) for e in cleaned if e.kind == "off"]
        self.assertEqual(on_times, [1.0, 1.6])
        self.assertEqual(off_times, [1.5, 2.0])


class TestEmbouchureSmoothing(unittest.TestCase):
    def test_smooths_rail_to_rail_jitter_and_preserves_cc11(self) -> None:
        """Rail-to-rail 16 ms knob jitter is clamped & smoothed while `cc 11` is untouched."""
        evs = []
        for i in range(40):
            t = i * 0.016
            val = 0.0 if (i % 2 == 0) else 1.0
            evs.append(Event(t, "set", ("brassiness", f"{val:.4f}")))
            evs.append(Event(t, "set", ("mouthpiece_depth", f"{1.0 - val:.4f}")))
            evs.append(Event(t, "cc", ("11", "127" if i == 5 else "10")))
        evs.append(Event(0.0, "set", ("room", "0.9600")))

        cleaned, stats = smooth_embouchure_controls(evs, smooth_ms=220.0, max_slew_per_s=4.0)
        self.assertEqual(stats["cc11_events_preserved"], 40)
        self.assertEqual(stats["embouchure_events_smoothed"], 80)

        # Verify cc 11 is bit-for-bit preserved (including sharp attack to 127 at i=5).
        raw_cc11 = [(e.time_s, e.args) for e in evs if e.kind == "cc"]
        clean_cc11 = [(e.time_s, e.args) for e in cleaned if e.kind == "cc"]
        self.assertEqual(clean_cc11, raw_cc11)

        # Verify room control is untouched.
        room_vals = [float(e.args[1]) for e in cleaned if e.kind == "set" and e.args[0] == "room"]
        self.assertEqual(room_vals, [0.96])

        # Verify brassiness jitter amplitude collapsed and stays within bounds.
        br = [float(e.args[1]) for e in cleaned if e.kind == "set" and e.args[0] == "brassiness"]
        self.assertLess(max(br) - min(br), 0.25)
        self.assertGreaterEqual(min(br), 0.05)
        self.assertLessEqual(max(br), 0.95)


class TestStereoRmsMatcher(unittest.TestCase):
    def test_stereo_ch2_preserved_exact_rms_and_zero_clips(self) -> None:
        """Stereo ch=2 WAV preserves ch=2, exact duration, ±0.002 dB RMS parity, 0 clips."""
        sr = 48000
        n = sr * 2  # 2.0 s
        t = np.arange(n, dtype=np.float64) / sr
        # Distinct L and R stereo channels to verify stereo image preservation.
        ref_l = 0.22 * np.sin(2.0 * np.pi * 440.0 * t)
        ref_r = 0.18 * np.sin(2.0 * np.pi * 554.37 * t)
        ref_stereo = np.stack([ref_l, ref_r], axis=1)

        syn_l = 0.05 * np.sin(2.0 * np.pi * 440.0 * t)
        syn_r = 0.04 * np.sin(2.0 * np.pi * 554.37 * t)
        syn_stereo = np.stack([syn_l, syn_r], axis=1).astype(np.float32)

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            ref_path = td_path / "ref.wav"
            syn_path = td_path / "syn.wav"
            out_path = td_path / "out.wav"

            wavfile.write(
                str(ref_path),
                sr,
                np.clip(np.round(ref_stereo * 32768.0), -32768, 32767).astype(np.int16),
            )
            wavfile.write(str(syn_path), sr, syn_stereo)

            rep = match_wav_rms_stereo(syn_path, ref_path, out_wav=out_path, mode="full")
            self.assertEqual(rep.n_channels, 2)
            self.assertEqual(rep.n_frames, n)
            self.assertEqual(rep.sample_rate, sr)
            self.assertEqual(rep.clipped_samples, 0)
            self.assertLess(rep.peak_after, 0.999)
            self.assertLessEqual(abs(rep.rms_error_db), 0.002)

            # Re-read output WAV directly to verify ch=2 header on disk.
            sr_out, out_data = wavfile.read(str(out_path))
            self.assertEqual(sr_out, sr)
            self.assertEqual(out_data.shape, (n, 2))
            # Verify L/R ratio preserved (not collapsed to mono!).
            lr_diff = float(np.max(np.abs(out_data[:, 0] - out_data[:, 1])))
            self.assertGreater(lr_diff, 0.05)

    def test_hot_transient_soft_limits_without_clipping(self) -> None:
        """Hot transient exceeding 0.999 after linear gain still achieves 0 clips & ±0.002 dB."""
        sr = 48000
        n = sr
        t = np.arange(n, dtype=np.float64) / sr
        ref = np.stack([0.25 * np.sin(2.0 * np.pi * 330.0 * t)] * 2, axis=1).astype(np.float32)
        syn = np.stack([0.05 * np.sin(2.0 * np.pi * 330.0 * t)] * 2, axis=1).astype(np.float32)
        # Inject a sharp transient spike that would exceed 1.0 under linear 5x gain.
        syn[10000:10010, :] = 0.45

        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            ref_path = td_path / "ref.wav"
            syn_path = td_path / "syn.wav"
            out_path = td_path / "out.wav"
            wavfile.write(str(ref_path), sr, ref)
            wavfile.write(str(syn_path), sr, syn)

            rep = match_wav_rms_stereo(syn_path, ref_path, out_wav=out_path, mode="active")
            self.assertTrue(rep.soft_limited)
            self.assertEqual(rep.n_channels, 2)
            self.assertEqual(rep.clipped_samples, 0)
            self.assertLess(rep.peak_after, 0.999)
            self.assertLessEqual(abs(rep.rms_error_db), 0.002)

    def test_duration_mismatch_raises(self) -> None:
        sr = 48000
        with tempfile.TemporaryDirectory() as td:
            td_path = Path(td)
            ref_path = td_path / "ref.wav"
            syn_path = td_path / "syn.wav"
            wavfile.write(str(ref_path), sr, np.zeros((sr, 2), dtype=np.float32))
            wavfile.write(str(syn_path), sr, np.zeros((sr // 2, 2), dtype=np.float32))
            with self.assertRaises(ValueError):
                match_wav_rms_stereo(syn_path, ref_path)


class TestEndToEndCLI(unittest.TestCase):
    def test_cli_clean_subcommand(self) -> None:
        raw_script = "\n".join(
            [
                "clip bb_flugelhorn 2.0000 out.wav 2026",
                "0.0000 cc 11 90",
                "0.0000 on 72 110",
                "0.1000 pb 5534",
                "0.1100 pb 7031",
                "0.1200 pb 5624",
                "0.5000 off 72",
            ]
        )
        with tempfile.TemporaryDirectory() as td:
            in_p = Path(td) / "in.events"
            out_p = Path(td) / "out.events"
            in_p.write_text(raw_script, encoding="utf-8")

            rc = cli_main(["clean", str(in_p), "--out", str(out_p), "--json"])
            self.assertEqual(rc, 0)
            self.assertTrue(out_p.is_file())
            cleaned_events = parse_events_text(out_p.read_text(encoding="utf-8"))[0].events
            self.assertLessEqual(measure_max_intranote_pb_jump(cleaned_events), 380)


if __name__ == "__main__":
    unittest.main()
