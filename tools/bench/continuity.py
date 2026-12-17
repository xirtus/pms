"""Compare two engines on a fresh, note-only score and the old showcase MIDI."""

import csv, json, sys, tempfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from phrase_compare import read, jump, OLD, FIXED
from showcase import FS, ROOT, SEC, save, midi
from listen import render

OUT = ROOT / "out/continuity"
FAMILIES = ("strings", "reeds", "brass", "flutes")
# Concert pitch. The first two bars expose the horn before the other players enter.
BRASS = [
    (
        "french_horn_f",
        "French Horn in F",
        -0.12,
        1,
        [
            [(57, 1.5), (60, 0.5), (62, 1), (65, 1)],
            [(64, 1), (62, 1.5), (57, 0.5), (60, 1)],
            [(62, 2), (57, 2)],
            [(58, 2), (62, 2)],
            [(60, 1), (62, 1), (65, 2)],
            [(64, 2), (61, 1), (57, 1)],
            [(58, 1), (60, 1), (62, 1), (64, 1)],
            [(65, 2), (62, 2)],
        ],
    ),
    (
        "bb_trumpet",
        "B-flat Trumpet",
        -0.53,
        0.72,
        [
            [],
            [],
            [(69, 1.5), (72, 0.5), (74, 1), (77, 1)],
            [(76, 1), (74, 1.5), (69, 0.5), (70, 1)],
            [(69, 2), (72, 1), (74, 1)],
            [(76, 1), (74, 0.5), (73, 0.5), (69, 2)],
            [(70, 1), (72, 1), (74, 1), (76, 1)],
            [(77, 1), (76, 1), (74, 2)],
        ],
    ),
    (
        "c_trumpet",
        "C Trumpet",
        0.49,
        0.6,
        [
            [],
            [],
            [(65, 2), (69, 2)],
            [(67, 1), (65, 1), (62, 1), (65, 1)],
            [(65, 1), (67, 1), (69, 2)],
            [(69, 2), (64, 2)],
            [(62, 1), (64, 1), (65, 1), (69, 1)],
            [(69, 2), (65, 2)],
        ],
    ),
    (
        "tenor_trombone",
        "Tenor Trombone",
        0.21,
        0.73,
        [
            [],
            [(None, 2), (52, 1), (55, 1)],
            [(53, 2), (50, 2)],
            [(55, 2), (53, 2)],
            [(57, 2), (53, 2)],
            [(52, 1), (53, 1), (52, 2)],
            [(55, 2), (57, 2)],
            [(53, 2), (50, 2)],
        ],
    ),
    (
        "bass_tuba",
        "Bass Tuba",
        0.05,
        0.68,
        [
            [],
            [],
            [(38, 3), (45, 1)],
            [(43, 2), (34, 2)],
            [(41, 2), (38, 2)],
            [(33, 3), (40, 1)],
            [(43, 2), (45, 2)],
            [(38, 4)],
        ],
    ),
]


def part(inst, name, family, bars):
    ev = []
    for bar, notes in enumerate(bars):
        t = bar * 4
        for j, (n, d) in enumerate(notes):
            if n is not None:
                end = j == len(notes) - 1
                # Leave room for a breath every other bar. Only key timings and velocity.
                extra = -0.18 if end and bar % 2 else 0.032
                if not end and n == notes[j + 1][0]:
                    extra = -0.06
                if (
                    end
                    and bar + 1 < len(bars)
                    and bars[bar + 1]
                    and n == bars[bar + 1][0][0]
                ):
                    extra = -0.06
                v = [72, 85, 92, 77, 81, 70, 93, 67][bar] + [0, 6, -2, 4, 2][j]
                ev.extend([[t, "on", n, v], [t + d + extra, "off", n]])
            t += d
    return dict(id=inst, name=name, family=family, events=sorted(ev))


def melody(r):
    lo, mid, hi = map(int, r["notes"].split("/"))
    root = min(
        range(26, 100, 12),
        key=lambda n: abs(n + 4 - mid) if lo + 2 <= n and n + 10 <= hi else 200,
    )
    bars = [
        [(0, 1), (3, 0.5), (5, 0.5), (7, 1.5), (10, 0.5)],
        [(9, 1), (7, 1), (5, 1), (3, 1)],
        [(2, 1), (2, 0.5), (3, 0.5), (5, 1), (2, 1)],
        [(0, 1.5), (-2, 0.5), (0, 2)],
    ]
    return part(
        r["id"],
        names[r["id"]],
        r["family"],
        [[(n + root, d) for n, d in b] for b in bars],
    )


def perform(exe, row, bars):
    ev = [[round(t * SEC, 7), *e] for t, *e in row["events"]]
    with tempfile.TemporaryDirectory() as tmp:
        x = render(
            exe,
            row["id"],
            dict(dur=bars * 4 * SEC + 1.3, events=ev),
            [],
            tmp + "/line.wav",
        )
    assert np.isfinite(x).all() and np.max(abs(x)) < 1 and np.mean(x * x) > 1e-9, row[
        "id"
    ]
    return x


def voice(row):
    x = perform(exe, row, 4)
    i = row["id"]
    save(i, x, folder=dest)
    if tag == "before":
        midi([row], dest / (i + ".mid"))
        return

    def stats(z):
        held = set()
        joined = []
        for event in row["events"]:
            _, op, n, *_ = event
            if op == "off":
                held.discard(n)
            else:
                if held:
                    joined.append(event)
                held.add(n)
        return jump(z, joined)

    events = original[i]["events"]
    return [
        i,
        row["family"],
        jump(read(OUT / "before", i), events),
        jump(read(FIXED, i), events),
        stats(read(OUT / "plain-before", i)),
        stats(read(dest, i)),
    ]


def brass():
    parts = [part(i, n, "brass", b) for i, n, _, _, b in BRASS]
    midi(parts, OUT / "brass-five.mid")
    mixture = 0
    with ThreadPoolExecutor(4) as pool:
        for (inst, _, pan, g, _), x in zip(
            BRASS, pool.map(lambda r: perform(exe, r, 8), parts)
        ):
            # Use identical gain on each stem in both builds.
            f = OUT / ("gain-" + inst)
            if tag == "before":
                f.write_text(str(0.055 / np.sqrt(np.mean(x * x))))
            mixture += x * float(f.read_text()) * g * np.sqrt([1 - pan, 1 + pan])
    save("brass-five", mixture, folder=dest)


def window_data(r):
    active = {}
    notes = []
    for t, op, n, *rest in r["events"]:
        if op == "on":
            active[n] = (t, rest[0])
        elif op == "off" and n in active:
            start, v = active.pop(n)
            notes.append([round(start * SEC, 4), round(t * SEC, 4), n, v])
    return [r["name"], notes]


def page(rows):
    data = [[r["id"], r["name"], r["family"]] for r in rows]
    scores = {
        "plain": {r["id"]: [window_data(r)] for r in rows},
        "original": {r["id"]: [window_data(original[r["id"]])] for r in rows},
    }
    scores["plain"]["brass-five"] = [
        window_data(part(i, n, "brass", bars)) for i, n, _, _, bars in BRASS
    ]
    (OUT / "index.html").write_text(
        Path(__file__)
        .with_suffix(".html")
        .read_text()
        .replace("/*PROGRAMS*/", json.dumps(data))
        .replace("/*SCORES*/", json.dumps(scores))
    )


if __name__ == "__main__":
    exe, tag = sys.argv[1:]
    dest = OUT / ("plain-" + tag)
    dest.mkdir(parents=True, exist_ok=True)
    original = {r["id"]: r for r in json.loads((OLD / "set.js").read_text()[13:-1])}
    names = {k: v["name"] for k, v in original.items()}
    rows = [
        melody(r)
        for r in csv.DictReader((ROOT / "docs/measurements/pms-collection.csv").open())
        if r["family"] in FAMILIES
    ]
    if tag == "page":
        page(rows)
        sys.exit()
    brass()
    with ThreadPoolExecutor(5) as pool:
        results = list(pool.map(voice, rows))
    if tag == "after":
        with (ROOT / "docs/measurements/continuity.csv").open("w") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(
                [
                    "id",
                    "family",
                    "showcase_before_db",
                    "showcase_after_db",
                    "plain_slur_before_db",
                    "plain_slur_after_db",
                ]
            )
            w.writerows(results)
        page(rows)
