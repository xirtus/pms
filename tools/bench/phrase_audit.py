"""Join a rescore of the four edited families to Session 01. Check the unaffected files."""

import csv
import json
from pathlib import Path
import sys
import wave

ROOT = Path(__file__).resolve().parents[2]
DESK = ROOT / "out/showcase"
WORK = ROOT / "out/phrasing"
DATA = ROOT / "docs/measurements"
FAMILIES = {"strings", "brass", "flutes", "reeds"}


def key(row):
    return tuple(row[field] for field in ("id", "family", "clip", "split", "source"))


def check_files():
    rows = json.loads(
        (DESK / "set.js").read_text().removeprefix("const pieces=").removesuffix(";")
    )
    with (DATA / "phrase-transitions.csv").open() as f:
        checks = {r["program"] for r in csv.DictReader(f)}
    assert checks == {r["id"] for r in rows if r["family"] in FAMILIES}
    for r in rows:
        name = r["id"]
        if r["family"] not in FAMILIES and name != "quintet":
            for ext in (".wav", ".mid"):
                file = name + ext
                assert (DESK / file).read_bytes() == (
                    WORK / "previous" / file
                ).read_bytes(), file
            continue
        for base in [DESK, WORK / "previous", WORK / "same"]:
            with wave.open(str(base / (name + ".wav"))) as w:
                assert (w.getframerate(), w.getnchannels(), w.getnframes()) == (
                    48000,
                    2,
                    512676,
                ), name


def listening_pairs():
    """Keep the notes and their timing fixed so only synthesis changes."""
    for name in ("solo_violin", "sec_violin", "tenor_sax", "bb_trumpet", "quintet"):
        with wave.open(str(WORK / (name + "-ab.wav")), "wb") as dest:
            dest.setparams((2, 2, 48000, 0, "NONE", ""))
            for take in ("previous", "same"):
                with wave.open(str(WORK / take / (name + ".wav"))) as source:
                    dest.writeframes(source.readframes(source.getnframes()))


def join(path):
    with (DATA / "phrase-notes.csv").open() as f:
        previous = list(csv.DictReader(f))
    with open(path) as f:
        new = list(csv.DictReader(f))
    scores = {key(r): float(r["distance"]) for r in new}
    expected = {key(r) for r in previous if r["family"] in FAMILIES}
    if (
        expected != set(scores)
        or len(scores) != len(new)
        or not all(0 <= x <= 1 for x in scores.values())
    ):
        raise ValueError(
            "Expected one valid result per original clip of each edited family"
        )
    passes = count = 0
    with (DATA / "legato-notes.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(previous[0].keys())
        for row in previous:
            before = float(row["after"])
            after = scores.get(key(row), before)
            w.writerow([*key(row), before, after, int(after < 0.02)])
            if row["source"] == "catalog match":
                count += 1
                passes += after < 0.02
                if (before < 0.02) != (after < 0.02):
                    print("Threshold crossing", row["id"], row["clip"], before, after)
    print(len(scores), "rescored,", passes, "of", count, "matched notes below 0.02")


if __name__ == "__main__":
    check_files()
    listening_pairs()
    join(sys.argv[1])
