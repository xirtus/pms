"""Recover a monophonic score from CC0 recordings, keeping performance and model separate."""

import csv, json, subprocess, tempfile, wave, sys
from pathlib import Path
import numpy as np
from scipy import ndimage
import parselmouth as pm
import mido
from listen import render
from showcase import save

BASE = Path(__file__).resolve().parents[2] / "out/players"
FS = 48000
# Freesound CC0 high quality previews. See players.html for author and source links.
SOURCES = {
    "conn": "388055_5233408",
    "swing": "447843_4716066",
    "baroque": "401899_5442183",
    "trumpet": "417964_6803295",
}


def write_score(name, inst, events):
    score = mido.MidiFile(type=0, ticks_per_beat=1000)
    tr = score.add_track(inst)
    tr.append(mido.MetaMessage("set_tempo", tempo=1000000))
    tr.append(
        mido.Message(
            "program_change",
            program={"tenor_sax": 66, "solo_violin": 40, "bb_trumpet": 56}[inst],
        )
    )
    last = 0
    for t, op, v, *rest in events:
        ms = round(t * 1000)
        if op == "pb":
            msg = mido.Message("pitchwheel", pitch=v - 8192)
        elif op == "cc":
            msg = mido.Message("control_change", control=v, value=rest[0])
        else:
            msg = mido.Message("note_" + op, note=v, velocity=rest[0] if rest else 0)
        tr.append(msg.copy(time=ms - last))
        last = ms
    score.save(BASE / (name + ".mid"))


TAKES = {
    "conn": ("tenor_sax", 90, 800),
    "swing": ("tenor_sax", 90, 800),
    "baroque": ("solo_violin", 180, 1700),
    "trumpet": ("bb_trumpet", 140, 1300),
}


def load(name):
    src = BASE / "raw" / f"{name}.ogg"
    if not src.exists():
        src.parent.mkdir(parents=True, exist_ok=True)
        token = SOURCES[name]
        subprocess.run(
            [
                "curl",
                "-fsSL",
                f"https://cdn.freesound.org/previews/{token[:3]}/{token}-hq.ogg",
                "-o",
                str(src),
            ],
            check=True,
        )

    return np.frombuffer(
        subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-i",
                str(BASE / "raw" / f"{name}.ogg"),
                "-ar",
                "48000",
                "-ac",
                "1",
                "-f",
                "f32le",
                "-",
            ]
        ),
        "<f4",
    ).astype(float)


def track(x, floor, ceil):
    pitch = pm.Sound(x, sampling_frequency=FS).to_pitch_ac(
        time_step=0.005, pitch_floor=floor, pitch_ceiling=ceil, silence_threshold=0.07
    )
    t = np.arange(0, len(x) / FS, 0.005)
    f = np.interp(t, pitch.xs(), pitch.selected_array["frequency"], left=0, right=0)
    x2 = ndimage.uniform_filter1d(x * x, 1440)[::240]
    db = 10 * np.log10(x2.clip(min=1e-14))
    db -= np.percentile(db, 95)
    m = 69 + 12 * np.log2(f.clip(min=1) / 440)
    m[(f < floor) | (db < -32)] = 0
    return t, m, db


def segments(m):
    notes = np.rint(ndimage.median_filter(m, size=9)).astype(int)
    for _ in range(3):
        edges = np.r_[0, np.where(np.diff(notes) != 0)[0] + 1, len(m)]
        for a, b in zip(edges, edges[1:]):
            if 0 < a and b < len(m) and b - a < (8 if notes[a] == 0 else 12):
                notes[a:b] = (
                    notes[a - 1]
                    if notes[a - 1] == notes[b]
                    or abs(notes[a] - notes[a - 1]) <= abs(notes[a] - notes[b])
                    else notes[b]
                )
    edges = np.r_[0, np.where(np.diff(notes) != 0)[0] + 1, len(m)]
    return [
        (int(a), int(b), int(notes[a]))
        for a, b in zip(edges, edges[1:])
        if notes[a] and b - a >= 10
    ]


def perform(name):
    inst, low, high = TAKES[name]
    x = load(name)
    if name == "trumpet":
        x = x[int(1.5 * FS) : int(14.2 * FS)]
    if name == "baroque":
        x = x[: round(5.765 * FS)]
    t, m, db = track(x, low, high)
    ns = segments(m)
    events = []
    smooth = ndimage.gaussian_filter1d(db, 3)
    for j, (a, b, n) in enumerate(ns):
        if n < 44 or n > 103:
            continue
        on = max(0, a * 0.005 - 0.022)
        next_a = ns[j + 1][0] if j + 1 < len(ns) else len(m) + 20
        connected = next_a - b <= 2
        end = min(
            (len(x) - 1) / FS,
            (next_a * 0.005 - 0.008) if connected else b * 0.005 - 0.009,
        )
        velocity = int(np.clip(102 + 1.9 * np.max(db[a:b]), 56, 114))
        events.extend([[on, "on", n, velocity], [end, "off", n]])
        for k in range(a, b, 3):
            t0 = on + (k - a) * 0.005
            expr = int(np.clip(103 + 2.45 * smooth[k], 42, 110))
            offset = np.median(m[max(a, k - 1) : min(b, k + 3)]) - n
            events.append([t0, "pb", int(8192 + 4096 * np.clip(offset, -0.65, 0.65))])
            events.append([t0, "cc", 11, expr])
    events.sort(key=lambda e: (e[0], e[1] == "on"))
    return inst, x, events


def measure(x, y):
    def spec(z):
        frames = np.lib.stride_tricks.sliding_window_view(z, 2400)[::480]
        return np.abs(np.fft.rfft(frames * np.hanning(2400))) ** 2

    a, b = spec(x), spec(y[: len(x)])
    a = a / a.sum()
    b = b / b.sum()
    edges = [60, 250, 500, 1000, 1600, 2400, 3500, 5200, 8500, 12500]

    def bands(m):
        return np.add.reduceat(m, np.array(edges) // 20, axis=1)[:, :-1]

    def db(x):
        return 10 * np.log10(np.maximum(x, 1e-15))

    f, g = bands(a), bands(b)
    active = a.sum(1) > a.sum(1).max() * 1e-3
    err = (db(f) - db(g))[active]
    print(
        "target vs model dB",
        np.round(db(f.sum(0)) - db(g.sum(0)), 1),
        "MAE",
        round(abs(err).mean(), 2),
        "env",
        round(abs((db(a.sum(1)) - db(b.sum(1)))[active]).mean(), 2),
        flush=True,
    )
    return abs(err).mean(), np.mean(abs((db(a.sum(1)) - db(b.sum(1)))[active]))


def run(exe, tag, names):
    with tempfile.TemporaryDirectory() as tmp, (BASE / (tag + ".csv")).open("w") as f:
        table = csv.writer(f, lineterminator="\n")
        table.writerow(
            [
                "take",
                "program",
                "notes",
                "band_mae_db",
                "envelope_mae_db",
                "median_pitch_cents",
                "voiced_recall",
            ]
        )
        for name in names:
            inst, x, events = perform(name)
            y = render(
                exe,
                inst,
                dict(dur=round(len(x) / FS, 7), events=events),
                [],
                tmp + "/model.wav",
            )
            n = min(len(x), len(y))
            print(name, len([e for e in events if e[1] == "on"]), flush=True)
            z = y[:n].mean(1)
            mae, env = measure(x[:n], z)
            m, g = [track(w, *TAKES[name][1:])[1] for w in (x[:n], z)]
            voiced = (m > 0) & (g > 0)
            table.writerow(
                [
                    name,
                    inst,
                    sum(e[1] == "on" for e in events),
                    round(mae, 3),
                    round(env, 3),
                    round(np.median(abs(m[voiced] - g[voiced])) * 100, 2),
                    round(voiced.sum() / (m > 0).sum(), 4),
                ]
            )
            write_score(name, inst, events)
            if tag == "after" and name == "baroque":
                section = render(
                    exe,
                    "sec_violin",
                    dict(dur=round(len(x) / FS, 7), events=events),
                    [],
                    tmp + "/section.wav",
                )
                save(name + "-section", section[:n], folder=BASE)
            save(name + "-" + tag, y[:n], folder=BASE)
            save(name + "-player", np.repeat(x[:n, None], 2, axis=1), folder=BASE)
            if tag == "after":
                with wave.open(str(BASE / (name + "-pair.wav")), "wb") as pair:
                    for suffix in ["player", "after"]:
                        with wave.open(
                            str(BASE / (name + "-" + suffix + ".wav"))
                        ) as clip:
                            if suffix == "player":
                                pair.setparams(clip.getparams())
                            else:
                                pair.writeframes(bytes(4 * round(FS * 0.45)))
                            pair.writeframes(clip.readframes(clip.getnframes()))
            (BASE / (name + ".json")).write_text(json.dumps(events))


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2], sys.argv[3:] or TAKES)
