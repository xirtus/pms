"""Render the previous MIDI through the new build, separate from rescoring the arrangement."""

from pathlib import Path
import json, tempfile, wave, csv
import numpy as np
from showcase import OUT, SEC, FS, save
from listen import render

WORK = OUT.parent / "phrasing"
OLD = WORK / "previous"
FIXED = WORK / "same"
FIXED.mkdir(exist_ok=True)


def read(base, name):
    with wave.open(str(base / (name + ".wav"))) as w:
        assert w.getframerate() == FS and w.getnchannels() == 2
        return (
            np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2) / 32768.0
        )


def jump(x, events):
    power = (x * x).mean(1)
    result = []
    for t, op, *rest in events:
        if op != "on" or t == 0:
            continue
        k = round(t * SEC * FS)
        result.append(
            abs(
                10
                * np.log10(
                    (power[k - 2400 : k].mean() + 1e-14)
                    / (power[k : k + 4800].mean() + 1e-14)
                )
            )
        )
    return round(float(np.median(result)), 3)


def main():
    src = (OLD / "set.js").read_text()
    rows = json.loads(src.removeprefix("const pieces=").removesuffix(";"))
    summary = []
    with tempfile.TemporaryDirectory() as tmp:
        for r in rows:
            i = r["id"]
            if r["family"] not in ["strings", "brass", "reeds", "flutes"]:
                continue
            prev = read(OLD, i)
            events = [[round(t * SEC, 6), *rest] for t, *rest in r["events"]]
            x = render(
                str(WORK / "current"),
                i,
                dict(dur=len(prev) / FS, events=events),
                [],
                str(Path(tmp) / "test.wav"),
            )
            save(i, x, folder=FIXED)
            new = read(FIXED, i)
            summary.append(
                [i, r["family"], jump(prev, r["events"]), jump(new, r["events"])]
            )
            print(*summary[-1], flush=True)
    mix = np.zeros_like(prev)
    for i, g, pan in [
        ("studio_kit", 0.92, 0),
        ("p_bass", 0.85, 0),
        ("rhodes", 0.48, -0.36),
        ("classical_guitar", 0.63, 0.4),
        ("tenor_sax", 1, 0.08),
    ]:
        mix += (
            read(FIXED if i == "tenor_sax" else OLD, i)
            * g
            * np.sqrt([1 - pan, 1 + pan])
        )
    save("quintet", mix, 0.12, folder=FIXED)
    with (OUT.parents[1] / "docs/measurements/phrase-transitions.csv").open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            ["program", "family", "before_median_abs_db", "same_midi_median_abs_db"]
        )
        writer.writerows(summary)
    (OUT / "comparison.js").write_text(
        src.replace("const pieces=", "window.previousPieces=", 1)
    )


if __name__ == "__main__":
    main()
