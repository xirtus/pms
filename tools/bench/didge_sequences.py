"""Reperform call sequences on one continuous drone, preserving the recorded gaps."""

from pathlib import Path
import sys, csv, json, tempfile, wave
import mido
import numpy as np
from call_check import SETUP, recording, TAKES, NAMES, KEYS, FS, profile, render

OUT = Path(__file__).resolve().parents[2] / "out/didge-review"
OUT.mkdir(parents=True, exist_ok=True)


def save(name, x):
    assert np.isfinite(x).all()
    x = x.copy()
    x[:480] *= np.linspace(0, 1, 480)
    x[-480:] *= np.linspace(1, 0, 480)
    x *= min(0.87 / max(abs(x)), 0.095 / np.sqrt(np.mean(x * x)))
    with wave.open(str(OUT / (name + ".wav")), "wb") as w:
        w.setparams((1, 2, FS, 0, "NONE", ""))
        w.writeframes((x * 32767).astype("<i2").tobytes())
    return x


def midi(name, events):
    m = mido.MidiFile(type=0, ticks_per_beat=1000)
    tr = m.add_track("Didgeridoo")
    tr.append(mido.MetaMessage("set_tempo", tempo=1000000))
    last = 0
    for t, op, v, *rest in sorted(
        [[0, "cc", 86, 0], [0, "cc", 92, 127], [0, "pb", 9175], *events]
    ):
        ms = round(t * 1000)
        if op == "pb":
            msg = mido.Message("pitchwheel", pitch=v - 8192)
        elif op == "cc":
            msg = mido.Message("control_change", control=v, value=rest[0])
        else:
            msg = mido.Message("note_" + op, note=v, velocity=rest[0] if rest else 0)
        tr.append(msg.copy(time=ms - last))
        last = ms
    m.save(OUT / (name + ".mid"))


def synth(exe, name, events, dur):
    events.sort()
    midi(name, events)
    with tempfile.TemporaryDirectory() as tmp:
        return render(
            exe,
            "didgeridoo",
            dict(dur=dur, events=events),
            SETUP,
            tmp + "/render.wav",
            seed=2026,
        ).mean(1)


def tv(x, y):
    return float(abs(profile(x) - profile(y)).sum() / 2)


def upper(x):
    frames = np.lib.stride_tricks.sliding_window_view(x, 2400)[::480]
    p = abs(np.fft.rfft(frames * np.hanning(2400))) ** 2
    return p[:, 28:600].sum(1)


def sequence(exe, k, name):
    takes = [(t, n / 100) for _, j, n, t in TAKES if k == j] if k else [(2.052, 5.5)]
    start = takes[0][0]
    dur = round(takes[-1][0] + takes[-1][1] - start, 3)
    ref = recording(k)[round(start * FS) : round((start + dur) * FS)]
    drone, key = (42, KEYS[k] - 12) if k else (37, 84)
    events = [[0, "on", drone, 100], [1 + dur, "off", drone]]
    if len(takes) > 1:
        # Keep successive articulations clear of the previous room tail.
        events.append([0, "cc", 91, 16])
    for i, (t, d) in enumerate(takes):
        a = round(t - start + 1, 3)
        off = takes[i + 1][0] - start + 1 - 0.001 if i + 1 < len(takes) else a + d
        events.extend([[a, "on", key, 95], [round(off, 3), "off", key]])
    # Freeze the performance when comparing two engines.
    source = sys.argv[2] if len(sys.argv) > 2 else exe
    z = synth(source, name, events, dur + 1.3)[FS : FS + len(ref)]
    # Transcribe relative dynamics as MIDI volume. Each call and its release
    # share a level. All expressive changes are in the exported events.
    if len(takes) > 1:
        cuts = [round((t - start) * FS) for t, d in takes] + [len(ref)]
        # The upper voice follows key velocity. Estimate it from the ratio
        # of voice power to the bore, then transcribe the overall dynamics.
        strikes = [e for e in events if e[1] == "on" and e[2] == key]

        def balance(a):
            p = abs(np.fft.rfft(a)) ** 2
            split = round(550 * len(a) / FS)
            return np.sqrt(p[split:].sum() / p[:split].sum())

        for strike, l, (_, d) in zip(strikes, cuts, takes):
            r = l + round(d * FS)
            scale = balance(ref[l:r]) / balance(z[l:r])
            strike[3] = int(np.clip(round((95 + 18) * (scale**0.85) - 18), 86, 110))
        z = synth(source, name, events, dur + 1.3)[FS : FS + len(ref)]
        gains = np.array(
            [
                np.sqrt(np.mean(ref[l:r] ** 2) / np.mean(z[l:r] ** 2))
                for l, r in zip(cuts, cuts[1:])
            ]
        )
        volumes = np.rint(119 * np.sqrt(gains / max(gains))).astype(int)
        for i, v in enumerate(volumes):
            t = 1 + cuts[i] / FS
            if i == 0:
                events.append([0, "cc", 7, int(v)])
            else:
                for j in range(1, 9):
                    events.append(
                        [
                            round(t - 0.010 + 0.002 * j, 3),
                            "cc",
                            7,
                            round(float(volumes[i - 1] + (v - volumes[i - 1]) * j / 8)),
                        ]
                    )
        z = synth(source, name, events, dur + 1.3)[FS : FS + len(ref)]
    save(name + "-prior", z)
    if source != exe:
        z = synth(exe, name, events, dur + 1.3)[FS : FS + len(ref)]
    a, b = map(upper, [ref, z])

    def envelope(x):
        return 10 * np.log10(np.maximum(x / np.mean(x), 1e-6))

    hot = a > max(a) * 0.001
    err = abs(envelope(a) - envelope(b))
    mask = np.zeros(len(ref), bool)
    distances = []
    windows = []
    for t, d in takes:
        sl = slice(round((t - start) * FS), round((t - start + d) * FS))
        mask[sl] = True
        distances.append(tv(ref[sl], z[sl]))
        windows.append([name, t, d, round(distances[-1], 6)])
    x = save(name + "-player", ref)
    y = save(name + "-pms", z)
    save(name + "-pair", np.r_[x, np.zeros(FS // 2), y])
    row = dict(
        name=name,
        key=key,
        offset=start,
        duration=dur,
        count=len(takes),
        sequence_tv=round(tv(ref, z), 6),
        max_call_tv=round(max(distances), 6),
        passed=sum(d < 0.02 for d in distances),
        gap_tv=round(tv(ref[~mask], z[~mask]), 6) if (~mask).sum() > 2048 else "",
        upper_db=round(float(err[hot].mean()), 2),
    )
    print(row, flush=True)
    return row, windows


def feature(exe):
    events = [
        [0, "on", 37, 100],
        [10, "on", 42, 100],
        [10.02, "off", 37],
        [28, "off", 42],
    ]
    for t, key, v in [
        (0.6, 62, 79),
        (1.03, 60, 104),
        (1.51, 61, 96),
        (2, 84, 95),
        (7.73, 67, 82),
        (8.2, 61, 104),
        (8.77, 63, 84),
        (9.32, 70, 90),
        (10.45, 86, 95),
        (12.12, 76, 100),
        (12.53, 76, 91),
        (13.34, 88, 99),
        (16.1, 65, 96),
        (16.53, 61, 96),
        (17, 89, 98),
        (19, 91, 92),
        (21, 93, 96),
        (23.55, 69, 86),
        (24.28, 79, 80),
        (26.26, 60, 104),
        (26.75, 62, 97),
        (27.25, 60, 80),
    ]:
        events.extend([[t, "on", key, v], [t + 0.12, "off", key]])
    events.extend(
        [
            # The higher drone sustains a strong octave between taps.
            [10.0, "cc", 40, 70],
            [10.0, "cc", 41, 121],
            [10.0, "cc", 42, 38],
            [24.22, "cc", 13, 48],
            [24.71, "cc", 13, 57],
            [25.12, "cc", 13, 70],
            [25.59, "cc", 13, 75],
            [26.22, "cc", 13, 64],
        ]
    )
    save("open-air", synth(exe, "open-air", events, 29))


def bass_check():
    # Monitor copies only. The full-range listening WAVs and scores are untouched.
    results = []
    for n in NAMES:
        root = 70 if n == "warble" else 93
        for tag in ("player", "pms", "prior"):
            with wave.open(str(OUT / (n + "-" + tag + ".wav"))) as w:
                x = (
                    np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float)
                    / 32768
                )
            hz = np.fft.rfftfreq(8192, 1 / FS)
            frames = np.lib.stride_tricks.sliding_window_view(x, 4096)[::480]
            mag = np.abs(np.fft.rfft(frames * np.hanning(4096), 8192))
            steps = []
            energy = np.zeros(len(mag))
            for k in (1, 2):
                bins = np.where(abs(hz - root * k) < root * 0.44)[0]
                peak = bins[mag[:, bins].argmax(axis=1)]
                energy += (mag[:, bins] ** 2).sum(1)
                left, mid, right = np.log(
                    mag[np.arange(len(mag))[:, None], peak[:, None] + [-1, 0, 1]].clip(
                        min=1e-12
                    )
                ).T
                f = hz[peak] + 0.5 * (left - right) / (left + right - 2 * mid) * hz[1]
                steps.append(round(np.percentile(abs(np.diff(f)), 95), 3))
            db = 10 * np.log10(np.maximum(energy, 1e-12))
            db -= db.mean()
            if tag == "player":
                reference = db
            results.append([n, tag, *steps, round(abs(reference - db).mean(), 3)])
            # Linear-phase low-pass with reflected edges and a gentle transition.
            x = np.pad(x, 4096, mode="reflect")
            freq = np.fft.rfftfreq(len(x), 1 / FS)
            gain = 0.5 + 0.5 * np.cos(np.pi * np.clip((freq - 215) / 45, 0, 1))
            y = np.fft.irfft(np.fft.rfft(x) * gain, n=len(x))[4096:-4096]
            save(n + "-" + tag + "-bass", y)
    with (OUT / "bass.csv").open("w") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "name",
                "source",
                "root_step_p95_hz",
                "octave_step_p95_hz",
                "envelope_mae_db",
            ]
        )
        w.writerows(results)


def page(rows):
    def peaks(name):
        with wave.open(str(OUT / (name + ".wav"))) as w:
            x = np.abs(np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float))
        return (
            np.rint(
                255 * np.sqrt([part.max() / x.max() for part in np.array_split(x, 180)])
            )
            .astype(int)
            .tolist()
        )

    waves = {
        n: [
            peaks(n + "-" + tag)
            for tag in (
                "player",
                "pms",
                "prior",
                "player-bass",
                "pms-bass",
                "prior-bass",
            )
        ]
        for n in NAMES
    }
    p = Path(__file__).with_suffix(".html")
    (OUT / "index.html").write_text(
        p.read_text()
        .replace("/*DATA*/", json.dumps(rows))
        .replace("/*WAVES*/", json.dumps(waves))
    )


if __name__ == "__main__":
    rows, segments = zip(*(sequence(sys.argv[1], i, n) for i, n in enumerate(NAMES)))
    with (OUT / "windows.csv").open("w") as f:
        table = csv.writer(f, lineterminator="\n")
        table.writerow(["call", "offset_s", "duration_s", "window_tv"])
        for seg in segments:
            table.writerows(seg)
    with (OUT / "sequences.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    feature(sys.argv[1])
    bass_check()
    page(rows)
