#!/usr/bin/env python3
"""Fit a mix engineer's EQ per instrument from phrase_match.py results.

For each instrument it takes the third-octave tone difference (PMS minus reference, both levelled at
250 Hz-4 kHz) of every reference phrase, takes the median across phrases, and fits:

  - a 12 dB/octave high-pass at 0.75 x the instrument's lowest fundamental (nothing an instrument plays lives
    below it; PMS carried 6-39 dB of rumble there against the references), and
  - eight peaking bands at 125 Hz .. 16 kHz, one octave wide, gains clamped to +-9 dB,

so that PMS's long-term spectrum follows the references. Prints a Rust table for src/recorded.rs.

Usage: fit_mix_eq.py <json>... [--lowest inst=midi ...]
"""
import argparse
import json
import math
from collections import defaultdict

import numpy as np

FS = 48000.0
CENTRES = [125, 250, 500, 1000, 2000, 4000, 8000, 16000]
Q = 1.41
MAX_DB = 6.0
# Below 300 Hz a boost turns warmth into boom, so lows are lifted at most this much.
MAX_LOW_BOOST_DB = 4.0
# Many of the references are band-limited above 12 kHz (lossy sources), so the fit stops there and the
# 16 kHz band stays flat.
TOP_HZ = 12500.0
# Weight on neighbouring bands agreeing: an engineer's EQ is a few broad moves, not a comb.
SMOOTH = 0.6


def peaking_db(f, fc, gain_db, q=Q, fs=FS):
    a = 10 ** (gain_db / 40)
    w0 = 2 * math.pi * fc / fs
    al = math.sin(w0) / (2 * q)
    b = [1 + al * a, -2 * math.cos(w0), 1 - al * a]
    d = [1 + al / a, -2 * math.cos(w0), 1 - al / a]
    z = np.exp(-1j * 2 * np.pi * np.asarray(f) / fs)
    h = (b[0] + b[1] * z + b[2] * z * z) / (d[0] + d[1] * z + d[2] * z * z)
    return 20 * np.log10(np.abs(h))


def fit(bands, target, lo_hz):
    """Gains for CENTRES so the summed peaking responses follow target (dB) above lo_hz."""
    f = np.asarray(bands)
    m = (f >= lo_hz) & (f <= TOP_HZ)
    cen = np.asarray(CENTRES, float)
    free = (cen >= lo_hz * 0.7) & (cen < 16000)
    k = int(free.sum())
    D = np.zeros((max(0, k - 2), k))
    for i in range(k - 2):
        D[i, i:i + 3] = [1, -2, 1]
    g = np.zeros(len(CENTRES))
    for _ in range(12):
        resp = sum(peaking_db(f, c, gi) for c, gi in zip(CENTRES, g))
        err = (target - resp)[m]
        basis = np.stack([peaking_db(f[m], c, 6.0) / 6.0 for c in cen[free]], 1)
        A = np.vstack([basis, SMOOTH * D])
        y = np.concatenate([err, -SMOOTH * (D @ g[free])])
        step, *_ = np.linalg.lstsq(A, y, rcond=None)
        g[free] = g[free] + 0.7 * step
        g = np.clip(g, -MAX_DB, MAX_DB)
        g = np.where(cen < 300, np.minimum(g, MAX_LOW_BOOST_DB), g)
        g[~free] = 0.0
    resp = sum(peaking_db(f, c, gi) for c, gi in zip(CENTRES, g))
    return g, resp


def main():
    P = argparse.ArgumentParser()
    P.add_argument("files", nargs="+")
    P.add_argument("--lowest", nargs="*", default=[])
    a = P.parse_args()
    lowest = {k: int(v) for k, v in (s.split("=") for s in a.lowest)}
    by = defaultdict(list)
    bands = None
    for fn in a.files:
        d = json.load(open(fn))
        if not d.get("ltas"):
            continue
        bands = d["ltas"]["bands_hz"]
        by[d["instrument"]].append(np.asarray(d["ltas"]["pms_db"]) - np.asarray(d["ltas"]["ref_db"]))
    rows = []
    for inst, diffs in sorted(by.items()):
        diff = np.median(np.stack(diffs), 0)
        # smooth over neighbouring third-octaves
        sm = np.convolve(np.pad(diff, 1, mode="edge"), [0.25, 0.5, 0.25], "valid")
        f_low = 440 * 2 ** ((lowest.get(inst, 36) - 69) / 12)
        hp = 0.75 * f_low
        g, resp = fit(bands, -sm, hp)
        after = sm + resp
        f = np.asarray(bands)
        m = (f >= hp) & (f <= TOP_HZ)
        print(f"{inst}: {len(diffs)} phrases, high-pass {hp:.0f} Hz")
        print("  before " + " ".join(f"{b:.0f}:{v:+.0f}" for b, v in zip(bands, sm) if b >= hp))
        print("  after  " + " ".join(f"{b:.0f}:{v:+.0f}" for b, v in zip(bands, after) if b >= hp))
        print(f"  mean |error| high-pass..12 kHz: {np.mean(np.abs(sm[m])):.1f} -> {np.mean(np.abs(after[m])):.1f} dB")
        rows.append((inst, hp, g))
    print()
    for inst, hp, g in rows:
        gs = ", ".join(f"{x:.1f}" for x in g)
        print(f'    ("{inst}", {hp:.0f}.0, [{gs}]),')


if __name__ == "__main__":
    main()
