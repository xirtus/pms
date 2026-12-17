"""Compare two pms_bench builds on the same flute score, before playback gain."""
import csv
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np

import bench
import continuity
import players
from listen import render
from showcase import FS, ROOT, midi, save
from tone_distance import profile

OUT = ROOT / "out/flute"
DATA = ROOT / "docs/measurements"


def span(x):
    t, pitch, _ = players.track(x.mean(axis=1), 300, 800)
    held = pitch[(t >= 0.55) & (t < 2.8) & (abs(pitch - 72) < 1)]
    assert len(held) > 400
    return 100 * np.diff(np.percentile(held, [10, 90]))[0]


def mode_db(x, note):
    y = x.mean(axis=1)
    f = 440 * 2 ** ((note - 69) / 12)
    power = abs(np.fft.rfft(y)) ** 2
    band = abs(np.fft.rfftfreq(len(y), 1 / FS) - 1.5 * f) < 65
    return 10 * np.log10(power[band].sum() / power.sum())


def audition(name, clips):
    gap = np.zeros((round(0.45 * FS), 2))
    parts = []
    for label, clip in clips:
        assert np.isfinite(clip).all() and abs(clip).max() <= 1
        parts.extend([save(name + "-" + label, clip, folder=OUT), gap])
    save(name + "-compare", np.concatenate(parts[:-1]), folder=OUT)


def main(before, current):
    OUT.mkdir(parents=True, exist_ok=True)
    players.BASE = OUT
    players.SOURCES["line"] = "159124_2018306"
    acoustic = players.load("line")[:3 * FS]
    clips = bench.manifests()["flute"]
    results = []

    def measure(key, unit, values):
        results.append([key, unit, *[round(float(v), 6) for v in values]])

    continuity.names = {"flute": "Concert flute"}
    with open(DATA / "pms-collection.csv") as source:
        row = continuity.melody(next(r for r in csv.DictReader(source) if r["id"] == "flute"))
    engines = [before, current]
    labels = ["reference", "before", "current"]
    audition("melody", zip(labels[1:], [continuity.perform(e, row, 4) for e in engines]))

    midi([row], OUT / "melody.mid")
    # The same notes with hand-shaped breath, vibrato and small lip bends.
    events = row["events"].copy()
    for number, curve in [
        (1, [(0, 0), (2, 12), (2.6, 54), (3.25, 85), (3.6, 0),
             (5, 20), (5.7, 56), (6, 0), (12, 14), (12.8, 70),
             (13.45, 0), (14.3, 20), (15.1, 93), (15.78, 46)]),
        (11, [(0, 79), (2, 97), (3.5, 102), (4, 95), (7.9, 74),
              (8, 85), (10, 96), (11.8, 80), (12.2, 89), (15, 96), (16, 62)]),
    ]:
        for (t, v), (end, target) in zip(curve, curve[1:]):
            for beat in np.arange(t, end, 1 / 24):
                value = round(v + (target - v) * (beat - t) / (end - t))
                events.append([float(beat), "cc", number, value])
        events.append([curve[-1][0], "cc", number, curve[-1][1]])
    for beat, offset in [(0, -420), (0.08, -160), (0.16, 0), (2.1, 190),
                         (2.22, 0), (7.75, -150), (7.9, -430), (8, 0),
                         (15.6, -70), (15.78, -240), (15.95, -540)]:
        events.append([beat, "pb", 8192 + offset])
    shaped = dict(row, events=sorted(events))
    midi([shaped], OUT / "expressive.mid")
    save("expressive", continuity.perform(current, shaped, 4), folder=OUT)

    with tempfile.TemporaryDirectory() as tmp:
        def perform(c, seed=2026):
            return [render(e, "flute", c, [], tmp + "/test.wav", seed) for e in engines]

        hold = dict(dur=3, events=[[0.21, "on", 72, 85], [2.90, "off", 72]])
        tones = [np.repeat(acoustic[:, None], 2, axis=1), *perform(hold)]
        audition("hold", zip(labels, tones))
        measure("C5 central 80% pitch span", "cents", map(span, tones))
        # An intentional mod-wheel performance alongside the unassisted note.
        control = [[t, "cc", 1, v] for t, v in (
            (0.30, 18), (0.45, 57), (0.65, 94), (1.02, 110), (1.40, 89),
            (1.72, 101), (2.15, 84), (2.52, 108), (2.78, 65),
        )]
        played = perform(dict(dur=3, events=sorted(hold["events"] + control)))
        measure("C5 with CC1 central 80% pitch span", "cents", map(span, [tones[0], *played]))
        save("hold-wheel", played[-1], folder=OUT)
        for key in ("g5", "c6", "legato-phrase", "vibrato", "staccato"):
            c = clips[key]
            ref = bench.load(str(Path(bench.REF) / c["ref"]))
            takes = [ref, *perform(c)]
            p = profile(ref)
            measure(key, "TV", [abs(profile(x) - p).sum() / 2 for x in takes])
            if key in ("g5", "c6"):
                measure(key + " 1.5x power share", "dB", [mode_db(x, c["note"]) for x in takes])
            audition(key, zip(labels, takes))

    with open(DATA / "flute-motion.csv", "w", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(["measurement", "unit", *labels])
        writer.writerows(results)
    shutil.copyfile(Path(__file__).with_suffix(".html"), OUT / "index.html")
    print(*results, sep="\n")


if __name__ == "__main__":
    main(*sys.argv[1:])
