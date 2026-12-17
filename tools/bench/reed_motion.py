"""Compare modulation of the first eight reed or brass partials against note captures.

Run with uv run --with numpy python tools/bench/reed_motion.py OLD_BENCH NEW_BENCH
from the PMS root. Add --brass for brass captures. Print CSV with one row per note, values in cents and dB.
"""
import argparse
import csv
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import bench

REEDS = (
    "bb_clarinet", "eb_clarinet", "bass_clarinet", "soprano_sax", "alto_sax",
    "tenor_sax", "baritone_sax", "oboe", "english_horn", "bassoon", "contrabassoon",
)


BRASS = (
    "bb_trumpet", "c_trumpet", "piccolo_trumpet", "bb_flugelhorn", "eb_flugelhorn",
    "alto_trombone", "tenor_trombone", "tenor_bass_trombone", "bass_trombone",
    "double_bass_trombone", "french_horn_f", "french_horn_bb", "euphonium",
    "bass_tuba", "contrabass_tuba",
)


def motion(audio, clip, brass):
    """Measure sustained modulation over 840 ms for reeds or 720 ms for brass."""
    fs = bench.FS
    onset = next(ev[0] for ev in clip["events"] if ev[1] == "on")
    start = int(fs * (onset + (0.32 if brass else 0.4)))
    length, window, hop = (round(fs * t) for t in (0.72 if brass else 0.84, 0.08, 0.02))
    signal = audio[start:start + length].mean(axis=1)
    if len(signal) < length or not np.isfinite(signal).all():
        raise ValueError(f'Invalid sustain in {clip["ref"]}')
    harmonics = 440 * 2 ** ((clip["note"] - 69) / 12) * np.arange(1, 9)[:, None]
    baseband = np.exp(-2j * np.pi * harmonics * np.arange(length) / fs) * signal
    frames = np.lib.stride_tricks.sliding_window_view(baseband, window, axis=1)[:, ::hop]
    partials = frames @ np.hanning(window)
    # Convert each partial's residual phase increment to local cents using
    # the small-offset approximation. Weight jitter by mean partial power.
    phase = np.angle(partials[:, 1:] * partials[:, :-1].conj())
    cents = phase * (fs / hop) * 1200 / (np.log(2) * 2 * np.pi * harmonics)
    power = np.abs(partials) ** 2
    pitch = np.average(cents.std(axis=1), weights=power.mean(axis=1))
    level = (10 * np.log10(power.sum(axis=0) + 1e-20)).std()
    return round(float(pitch), 4), round(float(level), 4)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--brass", action="store_true")
    args = parser.parse_args()
    manifests = bench.manifests()
    rows, batch = [], []
    with tempfile.TemporaryDirectory() as folder:
        for instrument, clips in bench.select(manifests, BRASS if args.brass else REEDS, None).items():
            held = bench.held_out(instrument, clips)
            for name, clip in clips.items():
                if clip["kind"] != "note":
                    continue
                path = Path(folder) / f"{len(rows)}.wav"
                batch.append(f'clip {instrument} {clip["dur"]} {path} {args.seed}')
                setup = manifests[instrument].get("_setup", {}).get("events", [])
                batch.extend("0 " + " ".join(map(str, event)) for event in setup)
                batch.extend(" ".join(map(str, event)) for event in clip["events"])
                ref = bench.load(str(Path(bench.REF) / clip["ref"]))
                rows.append((path, clip, [instrument, name, int(name in held), *motion(ref, clip, args.brass)]))
        for binary in (args.before, args.after):
            subprocess.run([binary], input="\n".join(batch), text=True, check=True,
                           stdout=subprocess.DEVNULL, env={**os.environ, "PMS_THREADS": "3"})
            for path, clip, values in rows:
                values.extend(motion(bench.load(str(path)), clip, args.brass))
                path.unlink()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["instrument", "clip", "held_out", "ref_cents", "ref_db",
                     "old_cents", "old_db", "new_cents", "new_db"])
    writer.writerows(values for _, _, values in rows)


if __name__ == "__main__":
    main()
