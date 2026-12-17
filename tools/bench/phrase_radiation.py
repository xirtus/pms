"""Fit smooth residual radiation after the physical voice and room.
Run from repository root with the pre-fit executable and an empty scratch directory.
Uses all available catalog captures, including historical holdouts.
"""

import csv
import os
import pathlib
import subprocess
import sys

import bench as b
import numpy as np
from scipy.optimize import least_squares
from tone_distance import profile

N = 8192
bands = np.geomspace(62, 12300, 39)
hz = np.fft.rfftfreq(N, 1 / 48000)
w = 2 * np.pi * hz[:, None] / 48000
wc = 2 * np.pi * bands / 48000
Q = 4.7
# Squared gain at the output of a fixed-pole section is affine in
# the power gain at its center. Fit the full cascade, including overlaps.
p = (np.sin(w) * np.sin(wc) / (2 * Q)) ** 2
basis = p / (p + (np.cos(w) - np.cos(wc)) ** 2)
h = abs(np.fft.fft(b.HANN, N)) ** 2
weights = (
    b.MEL @ h[(np.arange(1025)[:, None] * (N // 2048) - np.arange(N // 2 + 1)) % N]
)
weights /= h.sum()


def fit(x, target):
    blocks = np.lib.stride_tricks.sliding_window_view(x, N, axis=0)[:: N // 2]
    spectrum = np.sum(
        abs(np.fft.rfft(blocks * np.hanning(N), axis=2)) ** 2, axis=(0, 1)
    )
    # Preserve each band's measured baseline at zero gain.
    raw = profile(x)
    mat = weights * spectrum
    mat *= (raw / np.maximum(mat.sum(1), 1e-20))[:, None]
    keep = mat.sum(0) > 1e-7
    mat = mat[:, keep]
    bank = basis[keep]
    unit = np.log(10) / 10

    def model(z):
        g = np.exp(z * unit)
        factors = 1 + bank * (g - 1)
        energy = mat @ factors.prod(axis=1)
        derive = mat @ ((factors.prod(axis=1)[:, None] / factors) * bank) * (unit * g)
        total = energy.sum()
        y = energy / total
        jac = (derive - y[:, None] * derive.sum(0)) / total
        # Approximate Hellinger distance with a noise floor.
        a = np.sqrt(y + 0.0001)
        return (
            np.r_[a - np.sqrt(target + 0.0001), 0.00075 * z, 0.03 * np.log(total)],
            np.vstack(
                [
                    jac / (2 * a[:, None]),
                    0.00075 * np.eye(len(z)),
                    0.03 * derive.sum(0) / total,
                ]
            ),
        )

    out = least_squares(
        lambda z: model(z)[0],
        np.zeros(len(bands)),
        jac=lambda z: model(z)[1],
        bounds=(-7.5, 6),
        max_nfev=15,
    )
    z = np.rint(out.x * 16).astype(int)
    gain = np.prod(1 + basis * np.expm1(unit * z / 16), 1)
    level = -np.log(mat @ gain[keep] @ np.ones(len(target))) / unit
    level = np.clip(level, -3, 3)
    y = mat @ gain[keep]
    return z.tolist() + [round(level * 16)], sum(abs(y / y.sum() - target)) / 2


def records(path):
    with open(path) as source:
        yield from csv.DictReader(source)


def main(exe, tmp, *checks):
    # Discard residuals that failed an actual rendered comparison, including
    # conflicting captures sharing the same controls. Preserve all test rows.
    measured = {
        (r["id"], r["clip"]): float(r["distance"])
        for f in checks
        for r in records(f)
        if r["source"] == "catalog match"
    }

    tmp = pathlib.Path(tmp)
    tmp.mkdir(exist_ok=True, parents=True)
    m = b.manifests()
    rows = [
        r
        for r in records("docs/measurements/calls-notes.csv")
        if r["source"] == "catalog match"
    ]
    ids = list(
        dict.fromkeys(
            r["id"]
            for r in rows
            if float(r["after"]) >= 0.02
            and r["id"]
            not in [
                "xylophone",
                "glockenspiel",
                "studio_kit",
                "metal_kit",
                "extreme_kit",
            ]
        )
    )
    output = []
    for i in sorted(
        ids,
        key=lambda i: (
            i not in ["harmonica", "erhu", "honky_tonk", "pipe_organ", "bb_trumpet"]
        ),
    ):
        script = []
        clips = {}
        for r in rows:
            if r["id"] != i:
                continue
            k = r["clip"]
            c = m[i][k]
            dest = tmp / (i + "_" + k + ".wav")
            clips[k] = (c, dest, float(r["after"]))
            if dest.exists():
                continue
            script.append(f"clip {i} {c['dur']} {dest} 2026")
            script.extend(
                "0 " + " ".join(map(str, e))
                for e in m[i].get("_setup", {}).get("events", [])
            )
            script.extend(" ".join(map(str, e)) for e in c["events"])
        if script:
            subprocess.run(
                [exe],
                input="\n".join(script),
                text=True,
                check=True,
                env={**os.environ, "PMS_THREADS": "4"},
                stdout=subprocess.DEVNULL,
            )
        curves = {}
        rejected = set()
        for k, (c, dest, d) in clips.items():
            cc = {}
            for e in c["events"]:
                if e[1] == "cc":
                    cc[e[2]] = e[3]
                if e[1] == "on":
                    break
            key = (
                round(cc.get(72, 0) * 6 / 127)
                if i
                in [
                    "upright",
                    "fretless",
                    "p_bass",
                    "j_bass",
                    "imperial6",
                    "violin_bass",
                ]
                else 0,
                e[2],
                cc.get(11, e[3]),
            )
            if i == "honky_tonk":
                pedal = 3 if cc.get(67) else round(2 * cc.get(64, 0) / 127)
                key = (pedal, e[2], e[3])
            if measured.get((i, k), d) > d + 0.0005 and i not in ("honky_tonk", "erhu"):
                rejected.add(key)
            if d < 0.019 or d > 0.8:
                z = [0] * (len(bands) + 1)
            else:
                z, err = fit(
                    b.load(dest), profile(b.load(pathlib.Path(b.REF) / c["ref"]))
                )
                if err >= d:
                    z = [0] * (len(bands) + 1)
                print(i, k, round(d, 4), round(err, 4), flush=True)
            curves.setdefault(key, []).append(z)
        lines = []
        for (mode, n, s), values in sorted(curves.items()):
            a = np.rint(np.mean(values, 0)).astype(int).tolist()
            if (mode, n, s) in rejected:
                a = [0] * len(a)
            lines.append(f"            ({mode}, {n}, {s}, {a}),")
        if all(key in rejected or not np.any(values) for key, values in curves.items()):
            continue
        output.append('        "' + i + '" => &[\n' + "\n".join(lines) + "\n        ],")
    pathlib.Path("src/phrase_curves.rs").write_text(
        f"""// Generated by tools/bench/phrase_radiation.py. Sixteenths of a dB.
pub(super) const CENTERS: [f64; {len(bands)}] = {bands.tolist()};
pub(super) const Q: f64 = {Q};
pub(super) type Curve = (u8, u8, u8, [i8; {len(bands) + 1}]);
pub(super) fn rows(id: &str) -> &'static [Curve] {{
    match id {{
"""
        + "\n".join(output)
        + "\n        _ => &[],\n    }\n}\n"
    )


if __name__ == "__main__":
    main(*sys.argv[1:])
