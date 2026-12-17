"""Compare the six world instruments with field recordings using collection.shape.

Usage from the repository root after building the new release benchmark:
    uv run --with numpy python tools/bench/world_wind_comparison.py /path/to/previous/pms_bench
"""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

import bench
from collection import BIN, shape
from listen import render

# Approximate fingerings from measured fundamentals. The source filenames use
# different octave conventions, and some unpitched strikes share a MIDI key.
CASES = {
    'bagpipes': {k + '_31': n for k, n in zip(
        ['G4', 'A4', 'B4', 'C5', 'D5', 'E5', 'Fs5', 'G5'], [67, 69, 71, 72, 74, 76, 78, 79])},
    'djembe': {'djembe_bass_panpiper5': 36, 'djembe_lo_2': 40, 'djembe_lo_3': 40,
               'djembe_hi_rim': 71, 'djembe_mid_1': 61, 'djembe_mid_2': 61,
               'djembe_slap_panpiper5': 66},
    'tabla': {'tabla_da_03': 60, 'tabla_da_04': 60, 'tabla_da_07': 60,
              'tabla_long': 65, 'tabla_na': 65, 'duggi_bayan_8': 47},
    'erhu': {f'erhu_{k}_sus_rr1': n for k, n in zip(
        'a5 a6 c6 d5 d6 e5 f5'.split(), [69, 81, 72, 62, 74, 64, 65])},
    'shakuhachi': {'shakuhachi_blow_10': 58, 'shakuhachi_blow_11': 65, 'shakuhachi_blow_24': 70},
    'pan_flute': {'pan_flute_blukotek': 69, 'panflute_j008b': 72, 'zanka_note_D': 50},
}


def compare(before, after, tmp):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['instrument', 'source', 'midi', 'before_db', 'after_db'])
    scratch = str(tmp / 'comparison.wav')
    for inst, files in CASES.items():
        for take, note in files.items():
            source = Path(bench.REF) / 'world_winds' / inst / (take + '.wav')
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', str(source),
                            '-ar', '48000', '-ac', '2', '-c:a', 'pcm_f32le', scratch], check=True)
            reference = shape(bench.load(scratch))
            events = [[0.02, 'on', note, 90], [0.9, 'off', note]]
            if inst == 'bagpipes':
                events.extend([[0, 'cc', 70, 0], [0, 'cc', 71, 0]])  # Chanter alone
            if take.startswith('tabla_da'):
                events.extend([[0.02, 'on', 42, 87], [0.9, 'off', 42]])  # Both heads
            clip = dict(events=sorted(events), dur=1.6)
            distances = []
            for exe in [before, after]:
                y = render(str(exe), inst, clip, [], scratch)
                distances.append(float(np.abs(shape(y) - reference).mean()))
            writer.writerow([inst, take, note, *(round(d, 4) for d in distances)])


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('before', type=Path)
    ap.add_argument('--after', type=Path, default=BIN / 'pms_bench')
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        compare(args.before, args.after, Path(td))
