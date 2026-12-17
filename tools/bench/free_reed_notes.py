"""Measure local free-reed takes separately from the organ proxy manifests."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import bench
from field_fit import sources
from tone_distance import profile


def active_profile(samples):
    level = np.max(np.abs(samples))
    start = np.argmax(np.abs(samples).max(axis=1) > 0.03 * level)
    return profile(samples[start:start + 48000])


def measure(previous, current):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['id', 'file', 'midi', 'before', 'after'])
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / 'note.wav'
        for program in ('accordion', 'harmonica', 'reed_organ', 'bandoneon'):
            for file, notes, seek in sources(program):
                raw = subprocess.check_output([
                    'ffmpeg', '-v', 'error', '-ss', str(seek), '-i', str(file),
                    '-t', '4', '-ac', '2', '-ar', '48000', '-f', 'f32le', '-',
                ])
                ref = active_profile(np.frombuffer(raw, '<f4').reshape(-1, 2))
                note, = notes
                script = (f'clip {program} 1.1 {wav} 2026\n'
                          f'0.02 on {note} 90\n0.9 off {note}\n')
                values = []
                for binary in (previous, current):
                    subprocess.run([binary], input=script, text=True,
                                   stdout=subprocess.DEVNULL, check=True)
                    actual = active_profile(bench.load(str(wav)))
                    values.append(round(float(abs(actual - ref).sum() / 2), 6))
                writer.writerow([program, file.name, note, *values])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('previous')
    parser.add_argument('current')
    args = parser.parse_args()
    measure(args.previous, args.current)
