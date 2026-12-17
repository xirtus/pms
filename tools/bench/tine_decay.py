"""Compare held tine piano decay at fixed distances from the strike.

Run with uv run --with numpy python tools/bench/tine_decay.py OLD_BENCH NEW_BENCH.
"""
import argparse
import csv
from pathlib import Path
import re
import subprocess
import sys
import tempfile

import numpy as np

import bench


def decay(audio):
    """20 ms mono RMS frames, relative to the loudest of the first four."""
    size = bench.FS // 50
    signal = audio.mean(axis=1)
    frames = signal[:len(signal) // size * size].reshape(-1, size)
    db = 10 * np.log10(np.mean(frames * frames, axis=1) + 1e-14)
    onset = np.argmax(db > db.max() - 20)
    if db.max() < -90 or len(db) < onset + 59:
        raise ValueError("Missing sustained tone")
    peak = db[onset:onset + 4].max()
    return [round(float(db[onset + offset:onset + offset + 4].mean() - peak), 3)
            for offset in (10, 25, 40, 55)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before")
    parser.add_argument("after")
    args = parser.parse_args()
    root = Path(bench.REF) / "piano" / "mkiii"
    rows = []
    with tempfile.TemporaryDirectory() as folder:
        batch = []
        for index in range(1, 11):
            path, = root.glob(f"{index:02d}_*.wav")
            note = re.search(r"_m(\d+)", path.name)
            midi = int(note[1]) if note else 60  # C4 velocity series
            vel = int(re.search(r"_v(\d+)", path.name)[1])
            output = Path(folder) / f"{index}.wav"
            batch.extend([f"clip rhodes 2 {output} 2026", f"0.1 on {midi} {vel}", f"1.8 off {midi}"])
            rows.append((output, [path.name, midi, vel, *decay(bench.load(str(path)))]))
        for binary in (args.before, args.after):
            subprocess.run([binary], input="\n".join(batch), text=True,
                           stdout=subprocess.DEVNULL, check=True)
            for output, data in rows:
                data.extend(decay(bench.load(str(output))))
                output.unlink()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["file", "midi", "velocity"] +
                    [f"{group}_{ms}ms_db" for group in ("ref", "before", "after")
                     for ms in (200, 500, 800, 1100)])
    writer.writerows(row for _, row in rows)


if __name__ == "__main__":
    main()
