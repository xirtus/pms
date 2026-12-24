"""Unit tests for the cleanroom Visco-Thermal Bore-Impedance & OpenWInD probe."""
from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

import numpy as np

from tools.sysid.openwind_probe import (
    CANONICAL_BORES,
    BoreSegment,
    compute_input_impedance,
    main as probe_main,
    probe_bore,
    segment_transfer_matrix,
)


class TestOpenWindProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.results = {name: probe_bore(bore) for name, bore in CANONICAL_BORES.items()}

    def test_all_five_canonical_bores_present(self) -> None:
        expected = {"bb_flugelhorn", "bb_trumpet", "bb_clarinet", "alto_sax", "tenor_sax"}
        self.assertEqual(set(CANONICAL_BORES.keys()), expected)

    def test_passivity_and_finiteness_all_instruments(self) -> None:
        freqs = np.linspace(50.0, 3500.0, 3451)
        for name, bore in CANONICAL_BORES.items():
            with self.subTest(instrument=name):
                z_in = compute_input_impedance(bore, freqs)
                self.assertTrue(np.all(np.isfinite(z_in)), f"{name}: found NaN/Inf in Z_in")
                min_re = float(np.min(np.real(z_in)))
                self.assertGreaterEqual(
                    min_re,
                    0.0,
                    f"{name}: passivity violation min Re(Z_in) = {min_re:.6e} Ohm",
                )
                res = self.results[name]
                self.assertTrue(res.passive)
                self.assertFalse(res.has_nan_or_inf)
                self.assertEqual(len(res.top_peaks), 8)

    def test_transfer_matrix_unimodular(self) -> None:
        freqs = np.linspace(50.0, 3500.0, 200)
        segs = [
            BoreSegment(0.50, 0.0073, 0.0073, "cyl"),
            BoreSegment(0.35, 0.0060, 0.0250, "cone_expand"),
            BoreSegment(0.04, 0.0085, 0.0021, "cone_contract"),
        ]
        for seg in segs:
            with self.subTest(segment=seg.label):
                a, b, c, d = segment_transfer_matrix(freqs, seg)
                det = a * d - b * c
                self.assertTrue(np.allclose(det, 1.0, atol=1e-9), f"{seg.label}: max |det-1|={np.max(np.abs(det-1))}")

    def test_bb_clarinet_odd_harmonic_series(self) -> None:
        res = self.results["bb_clarinet"]
        ratios = res.harmonicity.ratios
        self.assertGreaterEqual(len(ratios), 3)
        for target, measured in zip([1, 3, 5], ratios[:3]):
            rel_err = abs(measured - target) / target
            self.assertLessEqual(
                rel_err,
                0.05,
                f"bb_clarinet ratio {measured:.4f} deviates >5% from odd harmonic {target}",
            )

    def test_alto_sax_full_harmonic_series(self) -> None:
        res = self.results["alto_sax"]
        ratios = res.harmonicity.ratios
        self.assertGreaterEqual(len(ratios), 4)
        for target, measured in zip([1, 2, 3, 4], ratios[:4]):
            rel_err = abs(measured - target) / target
            self.assertLessEqual(
                rel_err,
                0.05,
                f"alto_sax ratio {measured:.4f} deviates >5% from harmonic {target}",
            )

    def test_tenor_sax_lower_than_alto_sax(self) -> None:
        alto = self.results["alto_sax"]
        tenor = self.results["tenor_sax"]
        self.assertLess(
            tenor.harmonicity.fundamental_hz,
            alto.harmonicity.fundamental_hz,
            "tenor_sax should have lower fundamental resonance than alto_sax",
        )

    def test_flugelhorn_warmer_and_softer_than_trumpet(self) -> None:
        flugel = self.results["bb_flugelhorn"]
        trumpet = self.results["bb_trumpet"]

        # Warmer (lower) radiation & Webster horn cutoff frequencies
        self.assertLess(
            flugel.f_cutoff_hz,
            trumpet.f_cutoff_hz,
            f"flugelhorn cutoff ({flugel.f_cutoff_hz}) should be lower than trumpet ({trumpet.f_cutoff_hz})",
        )
        self.assertLess(
            flugel.f_horn_cutoff_hz,
            trumpet.f_horn_cutoff_hz,
            f"flugelhorn horn cutoff ({flugel.f_horn_cutoff_hz}) should be lower than trumpet ({trumpet.f_horn_cutoff_hz})",
        )

        # Softer / lower-Q upper peaks (top 4 highest-frequency peaks)
        flugel_upper_q = float(np.mean([p.q_factor for p in flugel.top_peaks[4:]]))
        trumpet_upper_q = float(np.mean([p.q_factor for p in trumpet.top_peaks[4:]]))
        self.assertLess(
            flugel_upper_q,
            trumpet_upper_q,
            f"flugelhorn upper Q ({flugel_upper_q:.2f}) should be lower than trumpet ({trumpet_upper_q:.2f})",
        )

    def test_cli_all_writes_valid_json(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            out_path = Path(tmp) / "probe.json"
            rc = probe_main(["--all", "--out-json", str(out_path)])
            self.assertEqual(rc, 0)
            self.assertTrue(out_path.exists())
            data = json.loads(out_path.read_text(encoding="utf-8"))
            self.assertEqual(set(data["results"].keys()), set(CANONICAL_BORES.keys()))


if __name__ == "__main__":
    unittest.main()
