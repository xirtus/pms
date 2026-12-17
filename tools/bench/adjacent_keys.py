"""Quantized MIDI, including key-up before key-down, overlaps, and an audible rest."""

import csv, sys, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from listen import render
from showcase import ROOT, FS
from continuity import FAMILIES


def check(row):
    i = row["id"]
    low, mid, high = map(int, row["notes"].split("/"))
    t = 0
    events = []
    joins = []
    for j, (offset, v, gap) in enumerate(
        [
            (0, 84, 0),
            (2, 85, 0.005),
            (5, 86, -0.018),
            (3, 84, 0),
            (-2, 82, 0.005),
            (0, 84, -0.018),
            (2, 88, 0.185),
            (0, 75, 0.2),
        ]
    ):
        note = mid + offset
        assert low <= note <= high
        if 0 < j < 7:
            joins.append(round(t * FS))
        events.extend(
            [[round(t, 4), "on", note, v], [round(t + 0.32 - gap, 4), "off", note]]
        )
        t += 0.32

    def stats(exe, tmp):
        z = render(
            exe, i, dict(dur=3.05, events=events), [], tmp + "/check.wav", seed=713
        )
        assert np.isfinite(z).all() and 1e-7 < abs(z).max() <= 1, i
        power = (z * z).mean(1)
        jumps = [
            abs(
                10
                * np.log10(
                    (power[j - 2400 : j].mean() + 1e-14)
                    / (power[j : j + 4800].mean() + 1e-14)
                )
            )
            for j in joins
        ]
        # Maximum single-sample change, relative to the clip peak.
        edge = max(
            np.max(np.abs(np.diff(z[j - 64 : j + 96], axis=0))) for j in joins
        ) / np.max(abs(z))
        return [round(np.median(jumps[k::3]), 3) for k in range(3)] + [round(edge, 5)]

    with tempfile.TemporaryDirectory() as tmp:
        return [i, row["family"], *stats(sys.argv[1], tmp), *stats(sys.argv[2], tmp)]


if __name__ == "__main__":
    rows = [
        r
        for r in csv.DictReader((ROOT / "docs/measurements/pms-collection.csv").open())
        if r["family"] in FAMILIES
    ]
    with (
        ThreadPoolExecutor(3) as pool,
        (ROOT / "docs/measurements/adjacent-keys.csv").open("w") as f,
    ):
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["id", "family"]
            + [
                b + "_" + kind
                for b in ("before", "after")
                for kind in ("touch_db", "gap5ms_db", "overlap18ms_db", "step_ratio")
            ]
        )
        w.writerows(pool.map(check, rows))
