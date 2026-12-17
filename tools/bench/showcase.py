"""Render original four-bar arrangements with the suite and export editable MIDI."""

from pathlib import Path
import base64, io, json, sys, wave, tempfile, shutil
import numpy as np
import mido
from listen import render

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/showcase"
STUDIO = ROOT / "docs/pms-studio"
BPM = 104
SEC = 60 / BPM
FS = 48000
CHORDS = [(0, 3, 7, 10, 14), (-4, 0, 3, 7, 12), (-9, -5, -2, 2, 5), (-2, 2, 5, 8, 12)]


def gesture(seq, controller, points):
    """Interpolate player motion in beat time, sending only changed MIDI values."""
    last = None
    for (a, start), (b, end) in zip(points, points[1:]):
        count = max(1, round((b - a) * 36))
        for j in range(count + 1):
            x = j / count
            v = round(start + (end - start) * x * x * (3 - 2 * x))
            if v != last:
                t = round(a + (b - a) * x, 5)
                seq.append(
                    [t, "pb", v] if controller is None else [t, "cc", controller, v]
                )
                last = v


def lead(seq, add, inst, family, lo, hi):
    """A pickup and three answers. Slurs cross the next onset, breaths leave space."""
    bow = family == "strings"
    section = inst.startswith("sec_")
    sax = inst.endswith("_sax")
    brass = family == "brass"
    # Keep the complete interval contour within the instrument's playing range.
    roots = [n for n in range(26, 99, 12) if lo + 2 <= n <= hi - 12]
    root = min(roots, key=lambda n: abs(n - (lo + 0.31 * (hi - lo))))
    if bow:
        root = {"violin": 62, "viola": 62, "cello": 50, "bass": 38}[inst.split("_")[1]]
    if inst == "sec_violin":
        root = 74
    if inst == "tenor_sax":
        root = 50
    if inst == "bass_flute":
        root = 62
    line = [
        (0, 0, 70),
        (0.77, 3, 77),
        (1.02, 7, 92),
        (2.55, 5, 69),
        (2.82, 3, 78),
        (4.02, 0, 67),
        (4.52, 3, 78),
        (5.02, 7, 86),
        (5.56, 10, 93),
        (7.99, 12, 97),
        (8.78, 10, 84),
        (9.03, 7, 76),
        (10.03, 5, 73),
        (10.29, 3, 68),
        (12.04, 2, 81),
        (12.78, 5, 73),
        (13.04, 2, 68),
        (13.58, -2, 63),
        (14.04, 0, 74),
    ]
    # Bow changes are shorter than inhalations. The last note carries a diminuendo.
    ends = {
        4: 3.83 if bow else 3.56,
        8: 7.78 if bow else 7.42,
        13: 11.78 if bow else 11.47,
        18: 15.89 if bow else 15.69,
    }
    for j, (t, interval, v) in enumerate(line):
        if j in ends:
            end = ends[j]
        else:
            overlap = (
                (0.062, 0.039, 0.052, 0.047)[j % 4]
                if bow
                else (0.032, 0.021, 0.044, 0.025)[j % 4]
            )
            if not bow and j in (2, 11, 16):
                overlap = -0.11
            end = line[j + 1][0] + overlap
        add(t, root + interval, end - t, v)
    if bow:
        seq.extend([[0, "cc", 31, 0], [0, "cc", 23, 45 if section else 54]])
    elif brass:
        seq.extend([[0, "cc", 5, 3], [0, "cc", 27, 71]])
        gesture(
            seq,
            29,
            [
                (0, 60),
                (1.43, 82),
                (3.7, 56),
                (6.72, 85),
                (8.17, 93),
                (11.5, 55),
                (13, 73),
                (15.67, 50),
            ],
        )
    elif sax:
        gesture(
            seq,
            22,
            [
                (0, 80),
                (0.45, 64),
                (3.5, 82),
                (5, 63),
                (7.37, 78),
                (8.4, 62),
                (11.3, 79),
                (13, 65),
                (15.6, 84),
            ],
        )
        gesture(
            seq,
            23,
            [
                (0, 19),
                (1.22, 7),
                (3.6, 21),
                (5.5, 8),
                (8.1, 4),
                (11.4, 19),
                (13, 11),
                (15.7, 26),
            ],
        )
    elif family == "flutes":
        seq.append([0, "cc", 23, 30])
    # CC11 models speed on strings and pressure on winds. Do not trigger a
    # second attack on a tied key. The next swell starts in the rest.
    points = [
        (0, 57),
        (0.38, 79),
        (0.85, 84),
        (1.49, 99),
        (2.43, 83),
        (2.93, 87),
        (ends[4] - 0.04, 54),
        (4, 66),
        (4.6, 78),
        (5.27, 82),
        (6.24, 106),
        (6.84, 94),
        (ends[8] - 0.04, 61),
        (7.97, 92),
        (8.21, 108),
        (9.45, 87),
        (10.24, 80),
        (ends[13] - 0.03, 51),
        (12, 72),
        (12.55, 89),
        (13.47, 69),
        (14.34, 85),
        (14.97, 74),
        (ends[18] - 0.03, 39),
    ]
    if section:
        # Keep the full desk speaking through bow changes. Ride the desk
        # down together at the cutoff instead of starving all bows at once.
        gesture(
            seq,
            7,
            [
                (0, 114),
                (0.5, 123),
                (3.37, 120),
                (3.85, 111),
                (4.4, 122),
                (7.22, 124),
                (7.8, 110),
                (8.22, 122),
                (11.1, 120),
                (11.8, 109),
                (12.34, 120),
                (14.75, 121),
                (15.6, 102),
                (16.20, 77),
            ],
        )
        points = [(t, round(78 + (v - 39) * 21 / 69)) for t, v in points]
    elif sax or brass:
        points = [(t, round(64 + (v - 39) * 36 / 69)) for t, v in points]
        points[-1] = (points[-1][0], 43)
    gesture(seq, 11, points)
    depth = 31 if section else 45 if bow else 51 if sax else 28
    gesture(
        seq,
        1,
        [
            (0, 4),
            (1.25, 8),
            (1.9, depth),
            (2.52, 9),
            (4, 6),
            (5.8, 10),
            (6.7, depth),
            (7.56, 12),
            (8.65, 18),
            (9.1, 7),
            (11, depth * 0.75),
            (11.7, 4),
            (14.25, 6),
            (15, depth),
            (15.82, 9),
        ],
    )
    # Mild scoops into the line, easing down at the release. The configured
    # bend range is +/- two semitones.
    bend = 390 if bow else 890 if sax else 440
    gesture(
        seq,
        None,
        [
            (0, 8192 - bend),
            (0.15, 8192),
            (3.22, 8192),
            (ends[4], 8192 - bend * 0.56),
            (3.98, 8192),
            (7.82, 8192),
            (7.97, 8192 - bend * 0.4),
            (8.14, 8192),
            (13.48, 8192),
            (13.61, 8192 - bend * 0.56),
            (14.1, 8192),
            (15.28, 8192),
            (ends[18], 8192 - bend),
            (16.35, 8192),
        ],
    )
    return "Changing bows" if bow else "Breath & response"


# D minor 9, Bb major 7, F major 7, C9. Offsets relative to D.
def score(r):
    i, f = r["id"], r["family"]
    lo, hi = r["range"]
    root = min(range(26, 99, 12), key=lambda n: abs(n - (lo + hi) / 2 + 2))
    seq = []

    def add(t, n, d, v):
        while n < lo:
            n += 12
        while n > hi:
            n -= 12
        seq.append([round(t, 4), "on", n, v])
        seq.append([round(t + d, 4), "off", n])

    setup = []
    if f == "didgeridoo":
        title = "Answering calls"
        setup = [
            ["set", "recorded", 1],
            ["set", "breath_pattern", 0],
            ["set", "falsetto_pitch", 0.5],
        ]
        n = {"didgeridoo": 37, "mago_didgeridoo": 42, "acid_didgeridoo": 38}[i]
        seq = [[0, "pb", 9175], [0, "on", n, 100], [16, "off", n]]
        for t, k, v in [
            (0.5, 60, 77),
            (1, 62, 89),
            (2, 84 if n == 37 else 91, 95),
            (12, 60, 93),
            (12.75, 65, 85),
            (13.5, 74, 85),
        ]:
            seq.extend([[t, "on", k, v], [t + 0.25, "off", k]])
    elif f == "drums" or i in ("bongos", "congas", "tabla", "djembe"):
        title = "Ghost notes"
        for b in range(4):
            for j in range(8):
                t = b * 4 + j * 0.5 + 0.045 * (j % 2)
                if f == "drums":
                    add(
                        t, 46 if j == 7 and b % 2 else 42, 0.22, 77 if not j % 2 else 48
                    )
                    if j in (0, 3, 5):
                        add(t, 36, 0.28, 108 if not j else 83)
                    if j in (2, 6):
                        add(t + 0.018, 38, 0.22, 106)
                    if j == 4:
                        add(t + 0.26, 38, 0.09, 38)
                else:
                    add(
                        t,
                        [lo, hi, lo + 3, hi, lo, lo + 4, hi, lo + 2][j],
                        0.24,
                        [110, 60, 91, 72, 100, 68, 95, 54][j],
                    )
            if b == 3:
                for j in range(3):
                    add(
                        14.77 + j * 0.5,
                        [50, 47, 43][j] if f == "drums" else hi - 1,
                        0.15,
                        76 + 12 * j,
                    )
    elif f in ("strings", "brass", "reeds", "flutes"):
        title = lead(seq, add, i, f, lo, hi)
    elif f == "basses" or i == "timpani":
        title = "Pocket & pickup"
        for b, c in enumerate(CHORDS):
            for t, p, d, v in [
                (0, 0, 1.18, 107),
                (1.55, 7, 0.33, 69),
                (2, 12, 0.44, 93),
                (2.76, 7, 0.21, 62),
                (3.5, 0, 0.39, 83),
            ]:
                add(b * 4 + t, 38 + c[0] + p, d, v)
    elif f in ("plucked", "world_plucked", "mallets") or i in (
        "harpsichord",
        "xylophone",
        "glockenspiel",
        "kalimba",
        "handpan",
    ):
        title = "Broken light"
        for b, c in enumerate(CHORDS):
            for j, k in enumerate(
                ([0, 2, 1, 3, 4, 2, 3, 1] if b % 2 == 0 else [0, 2, 4, 3, 1, 2, 3, 2])
            ):
                add(
                    b * 4 + j * 0.5 + (j % 2) * 0.024,
                    root + c[k],
                    0.72 if j % 2 else 0.88,
                    [96, 61, 73, 81, 93, 65, 79, 55][j],
                )
    elif f in ("pianos", "organs") or i in (
        "pianet_t",
        "clavinet",
        "reed_organ",
        "accordion",
        "bandoneon",
    ):
        title = "Late changes"
        for b, c in enumerate(CHORDS):
            if f == "pianos":
                seq.extend([[b * 4 + 0.12, "cc", 64, 100], [b * 4 + 3.84, "cc", 64, 0]])
            add(4 * b, 50 + c[0], 1.9, 76)
            for t, d, v in [(0.05, 1.29, 79), (1.55, 0.35, 57), (2.55, 1.06, 89)]:
                for j, p in enumerate(c[1:4]):
                    add(b * 4 + t + j * 0.019, 62 + p, d, v + 5 * j)
            add(4 * b + 2, 62 + c[4], 0.44, 101)
    else:
        title = "Breath & bow"
        line = [
            (0, 0, 0.77, 74),
            (0.75, 3, 0.28, 81),
            (1, 7, 1.36, 99),
            (2.52, 5, 0.29, 76),
            (2.8, 3, 0.82, 88),
            (4, 0, 0.52, 70),
            (4.51, 3, 0.49, 81),
            (5, 7, 0.55, 90),
            (5.52, 10, 1.87, 102),
            (8, 12, 0.76, 106),
            (8.75, 10, 0.28, 85),
            (9, 7, 0.85, 90),
            (10, 5, 0.28, 76),
            (10.26, 3, 1.23, 72),
            (12, 2, 0.7, 87),
            (12.75, 5, 0.28, 73),
            (13, 2, 0.48, 77),
            (13.55, -2, 0.47, 63),
            (14, 0, 1.75, 78),
        ]
        for t, p, d, v in line:
            add(t, root + p, d, v)
        if f in ("brass", "reeds", "flutes", "freereeds"):
            for b in range(4):
                for j in range(16):
                    seq.append(
                        [
                            b * 4 + j * 0.25,
                            "cc",
                            11,
                            round(73 + 38 * np.sin(j * np.pi / 16)),
                        ]
                    )
        for t, v in [
            (5.5, 8192),
            (5.8, 8500),
            (6.3, 8192),
            (13.52, 7850),
            (14.1, 8192),
        ]:
            seq.append([t, "pb", v])
    seq.sort(key=lambda x: (x[0], x[1] != "off"))
    return title, seq, setup


def midi(rows, path):
    m = mido.MidiFile(ticks_per_beat=480)
    for ix, r in enumerate(rows):
        track = m.add_track(r["name"])
        channel = 9 if r["family"] == "drums" else ix
        if not ix:
            track.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM)))
        tick = 0
        for t, op, n, *rest in r["events"]:
            now = round(t * 480)
            kw = dict(time=now - tick, channel=channel)
            if op == "cc":
                msg = mido.Message("control_change", control=n, value=rest[0], **kw)
            elif op == "pb":
                msg = mido.Message("pitchwheel", pitch=n - 8192, **kw)
            else:
                msg = mido.Message(
                    "note_" + op, note=n, velocity=rest[0] if rest else 0, **kw
                )
            track.append(msg)
            tick = now
    m.save(path)
    mido.MidiFile(path)


def save(stem, x, target=0.085, folder=OUT):
    assert np.isfinite(x).all() and abs(x).max() > 1e-6, stem
    x = x.copy()
    x[-4800:] *= np.linspace(1, 0, 4800)[:, None]
    gain = min(0.87 / abs(x).max(), target / np.mean(x * x) ** 0.5)
    with wave.open(str(folder / (stem + ".wav")), "wb") as w:
        w.setparams((2, 2, FS, 0, "NONE", ""))
        w.writeframes((x * gain * 32767).astype("<i2").tobytes())
    return x * gain


def main(exe, only):
    OUT.mkdir(exist_ok=True, parents=True)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for r in json.loads((STUDIO / "schema.json").read_text()):
            i = r["id"]
            title, events, setup = score(r)
            row = dict(
                id=i, name=r["name"], family=r["family"], title=title, events=events
            )
            rows.append(row)
            if only and i not in only:
                continue
            clip = dict(
                dur=round(16 * SEC + 1.45, 5),
                events=[[round(t * SEC, 6), *e] for t, *e in events],
            )
            x = render(exe, i, clip, setup, str(Path(tmp) / "a.wav"))
            save(i, x)
            midi([row], OUT / (i + ".mid"))
            print(i, len(x), flush=True)
    ids = ["studio_kit", "p_bass", "rhodes", "classical_guitar", "tenor_sax"]
    stems = []
    for i in ids:
        with wave.open(str(OUT / (i + ".wav"))) as w:
            stems.append(
                np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, 2)
                / 32768.0
            )
    # Inline mono stems so Web Audio also works from a local file URL.
    embedded = []
    for i, x in zip(ids, stems):
        data = io.BytesIO()
        with wave.open(data, "wb") as w:
            w.setparams((1, 2, FS, 0, "NONE", ""))
            w.writeframes((x.mean(axis=1) * 32768).astype("<i2").tobytes())
        embedded.append([i, base64.b64encode(data.getvalue()).decode()])
    (OUT / "stems.js").write_text("const stems=" + json.dumps(embedded) + ";")
    shutil.copyfile(Path(__file__).with_name("stage.html"), OUT / "stage.html")
    mix = np.zeros_like(stems[0])
    for x, g, pan in zip(stems, [0.92, 0.85, 0.48, 0.63, 1], [0, 0, -0.36, 0.4, 0.08]):
        mix += x * g * np.sqrt([1 - pan, 1 + pan])
    save("quintet", mix, 0.12)
    band = [next(r for r in rows if r["id"] == i) for i in ids]
    midi(band, OUT / "quintet.mid")
    rows.insert(
        0,
        dict(
            id="quintet",
            name="After hours",
            family="ensemble",
            title="Five players",
            events=[e for r in band for e in r["events"]],
        ),
    )
    (OUT / "set.js").write_text(
        "const pieces=" + json.dumps(rows, ensure_ascii=False) + ";"
    )
    shutil.copyfile(Path(__file__).with_suffix(".html"), OUT / "index.html")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
