"""Stress radiation changes across note overlaps with non-calibration velocities."""

import csv
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import bench as b
import numpy as np


def run(before, after, dest):
    with open("docs/measurements/pms-collection.csv") as source:
        definitions = list(csv.DictReader(source))
    bank = Path("src/phrase_curves.rs").read_text()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        script, ids = [], []
        for row in definitions:
            inst = row["id"]
            if f'"{inst}"' not in bank:
                continue
            ids.append(inst)
            low, middle, high = map(int, row["notes"].split("/"))
            script.append(f"clip {inst} 3.6 {root}/{inst}.wav 3571")
            events = []
            for k, (offset, velo, dur) in enumerate(
                zip(
                    [0, 4, 7, 3, -4, -7, -2, 0],
                    [58, 113, 86, 46, 121, 72, 97, 106],
                    [0.26, 0.44, 0.40, 0.29, 0.31, 0.26, 0.5, 0.57],
                )
            ):
                n = min(max(middle + offset, low), high)
                t = 0.36 * k
                if row["family"] in [
                    "reeds",
                    "brass",
                    "freereeds",
                    "flutes",
                    "world_winds",
                    "strings",
                ]:
                    events.append((t, "cc", 11, velo))
                events.extend([(t, "on", n, velo), (t + dur, "off", n)])
            script.extend(" ".join(map(str, e)) for e in sorted(events))

        def stats(exe):
            subprocess.run(
                [exe],
                input="\n".join(script),
                text=True,
                check=True,
                env={**os.environ, "PMS_THREADS": "2"},
                stdout=subprocess.DEVNULL,
            )
            result = {}
            for inst in ids:
                x = b.load(root / (inst + ".wav"))
                if not np.isfinite(x).all() or np.max(abs(x)) < 1.0e-6:
                    raise ValueError(inst)
                result[inst] = [
                    np.max(abs(x)),
                    np.mean(x * x) ** 0.5,
                    np.max(abs(np.diff(x, axis=0))),
                ]
            return result

        a, z = stats(before), stats(after)
    with open(dest, "w") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            [
                "id",
                "old_peak",
                "old_rms",
                "old_max_step",
                "peak",
                "rms",
                "max_step",
                "rms_change_db",
            ]
        )
        for inst in ids:
            vals = [*a[inst], *z[inst], 20 * np.log10(z[inst][1] / a[inst][1])]
            w.writerow([inst, *[round(float(v), 6) for v in vals]])


if __name__ == "__main__":
    run(*sys.argv[1:])
