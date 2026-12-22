#!/usr/bin/env python3
"""Writes the SWAM phrase set: the same short phrases for every wind and brass instrument, as MIDI
with every control written down, so SWAM and PMS can be played exactly the same way.

The phrases are original, made to test what is hard to get right: slurs, tongued and staccato
attacks, register leaps, fast runs, swells, vibrato coming in, a scoop and a fall, very soft and
very loud playing, and a bend probe that measures the bend range from the recording itself.

Notes are written at SOUNDING pitch. capture_swam_phrases.py shifts them by each SWAM app's own
MIDI offset (found by probing) before playing.

    python3 tools/swam_phrases/make_phrases.py            # writes tools/swam_phrases/out/<inst>/
"""
import json
import math
import os
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
CTRL_DT = 0.01            # controller curves are written every 10 ms
TAIL = 1.8                # seconds recorded after the last note-off (release and room)

# pms id, SWAM app, sounding range used for the phrases (comfortable part of the instrument's range)
INSTRUMENTS = [
    ("flute", "SWAM Flute 3", 62, 93),
    ("piccolo", "SWAM Piccolo 3", 76, 103),
    ("alto_flute", "SWAM Alto Flute 3", 57, 86),
    ("bass_flute", "SWAM Bass Flute 3", 50, 79),
    ("bb_clarinet", "SWAM Clarinet 3", 52, 88),
    ("bass_clarinet", "SWAM Bass Clarinet 3", 38, 72),
    ("oboe", "SWAM Oboe 3", 60, 88),
    ("english_horn", "SWAM English Horn 3", 54, 81),
    ("bassoon", "SWAM Bassoon 3", 36, 70),
    ("contrabassoon", "SWAM Contrabassoon 3", 24, 52),
    ("soprano_sax", "SWAM Soprano Sax 3", 58, 85),
    ("alto_sax", "SWAM Alto Sax 3", 51, 79),
    ("tenor_sax", "SWAM Tenor Sax 3", 46, 74),
    ("baritone_sax", "SWAM Baritone Sax 3", 38, 66),
    ("french_horn_f", "SWAM French Horn F", 41, 74),
    ("french_horn_bb", "SWAM French Horn Bb", 43, 76),
    ("euphonium", "SWAM Euphonium", 38, 70),
    ("bass_tuba", "SWAM Tuba Eb", 29, 58),
    ("contrabass_tuba", "SWAM Bass Tuba", 26, 55),
    ("alto_trombone", "SWAM Alto Trombone", 48, 74),
    ("tenor_trombone", "SWAM Tenor Trombone", 40, 70),
    ("tenor_bass_trombone", "SWAM Tenor Bass Trombone", 38, 68),
    ("bass_trombone", "SWAM Bass Trombone", 33, 63),
    ("double_bass_trombone", "SWAM Double Bass Trombone", 28, 58),
    ("bb_trumpet", "SWAM Trumpet Bb", 55, 82),
    ("c_trumpet", "SWAM Trumpet C", 57, 84),
    ("piccolo_trumpet", "SWAM Piccolo Trumpet", 65, 90),
    ("bb_flugelhorn", "SWAM Flugelhorn Bb", 55, 80),
    ("eb_flugelhorn", "SWAM Flugelhorn Eb", 58, 84),
]

MAJOR = [0, 2, 4, 5, 7, 9, 11]


def deg(tonic, d):
    """Scale degree d (0 = tonic, may be negative or above 6) in the major key of tonic."""
    o, i = divmod(d, 7)
    return tonic + 12 * o + MAJOR[i]


class Phrase:
    def __init__(self, name, what):
        self.name, self.what = name, what
        self.notes = []      # (t_on, t_off, midi, vel)
        self.cc = {}         # cc number -> list of (t, value 0..1)
        self.bend = []       # (t, semitones) relative; written against an assumed +-2 st range
        self.length = 0.0

    def note(self, t0, t1, m, vel):
        self.notes.append((round(t0, 4), round(t1, 4), int(m), int(vel)))
        self.length = max(self.length, t1)

    def curve(self, cc, pts):
        """pts: (t, v) breakpoints, joined with smooth (cosine) segments, sampled every 10 ms."""
        out = []
        for (ta, va), (tb, vb) in zip(pts[:-1], pts[1:]):
            n = max(1, int(round((tb - ta) / CTRL_DT)))
            for k in range(n):
                u = k / n
                s = 0.5 - 0.5 * math.cos(math.pi * u)
                out.append((round(ta + u * (tb - ta), 4), va + (vb - va) * s))
        out.append((round(pts[-1][0], 4), pts[-1][1]))
        self.cc.setdefault(cc, []).extend(out)

    def bends(self, pts):
        """pts: (t, semitones) breakpoints, joined linearly every 10 ms."""
        for (ta, va), (tb, vb) in zip(pts[:-1], pts[1:]):
            n = max(1, int(round((tb - ta) / CTRL_DT)))
            for k in range(n):
                self.bend.append((round(ta + k / n * (tb - ta), 4), va + (vb - va) * k / n))
        self.bend.append((round(pts[-1][0], 4), pts[-1][1]))

    def events(self, bend_range=2.0):
        """(t, [status, d1, d2]) in time order. Starts from a clean state: controllers, bend and notes reset."""
        ev = [(0.0, [0xB0, 123, 0]), (0.0, [0xB0, 1, 0]), (0.0, [0xE0, 0, 64])]
        for cc, pts in self.cc.items():
            last = None
            for t, v in pts:
                b = max(0, min(127, int(round(v * 127))))
                if b != last:
                    ev.append((t + 0.3, [0xB0, cc, b]))
                    last = b
        last = None
        for t, st in self.bend:
            v = max(0, min(16383, int(round(8192 + st / bend_range * 8192))))
            if v != last:
                ev.append((t + 0.3, [0xE0, v & 0x7F, v >> 7]))
                last = v
        for t0, t1, m, vel in self.notes:
            ev.append((t0 + 0.3, [0x90, m, vel]))
            ev.append((t1 + 0.3, [0x80, m, 0]))
        # at the same moment: controllers first, then note-offs, then note-ons (a slur's new key goes
        # down while the old one is still held, because its note-on time is earlier than the old note-off)
        order = {0xB0: 0, 0xE0: 0, 0x80: 1, 0x90: 2}
        ev.sort(key=lambda e: (round(e[0], 4), order[e[1][0]]))
        return ev

    def duration(self):
        return round(self.length + 0.3 + TAIL, 2)


def slur(p, t, seq, dur, vel=80, overlap=0.02):
    """Slurred notes: each key goes down 20 ms before the last one comes up."""
    for i, m in enumerate(seq):
        t0 = t + i * dur
        t1 = t0 + dur + (overlap if i < len(seq) - 1 else 0.0)
        p.note(t0, t1, m, vel)
    return t + len(seq) * dur


def phrases(lo, hi):
    span = hi - lo
    tonic = lo + int(round(0.30 * span))
    top = lambda m: min(hi, m)
    ps = []

    p = Phrase("slur_line", "stepwise slurred line up an octave and back, swelling in the middle")
    seq = [deg(tonic, d) for d in [0, 1, 2, 3, 4, 5, 6, 7, 6, 5, 4, 3, 2, 1, 0]]
    end = slur(p, 0.0, [top(m) for m in seq], 0.32)
    p.curve(11, [(0, 0.45), (end / 2, 0.82), (end, 0.45)])
    ps.append(p)

    p = Phrase("tongued", "detached notes, alternating soft and strong attacks")
    t = 0.0
    for i, d in enumerate([0, 2, 4, 2, 4, 5, 7, 4, 2, 0]):
        strong = i % 2 == 1
        p.note(t, t + 0.26, top(deg(tonic, d)), 104 if strong else 58)
        t += 0.38
    p.curve(11, [(0, 0.62), (t, 0.62)])
    ps.append(p)

    p = Phrase("staccato", "short repeated and moving staccato notes")
    t = 0.0
    for d in [0, 0, 0, 2, 4, 4, 4, 2, 0, 4, 7, 7]:
        p.note(t, t + 0.09, top(deg(tonic, d)), 92)
        t += 0.2
    p.curve(11, [(0, 0.66), (t, 0.66)])
    ps.append(p)

    p = Phrase("leaps", "slurred leaps across registers")
    seq = [deg(tonic, d) for d in [0, 4, 7, 2, 9, 0, 11, 4, 7, 0]]
    end = slur(p, 0.0, [top(m) for m in seq], 0.42)
    p.curve(11, [(0, 0.6), (end, 0.6)])
    ps.append(p)

    p = Phrase("fast_run", "fast slurred run up and down")
    seq = [deg(tonic, d) for d in list(range(0, 10)) + list(range(8, -1, -1))]
    end = slur(p, 0.0, [top(m) for m in seq], 0.11, overlap=0.012)
    p.note(end, end + 0.6, top(deg(tonic, 0)), 80)
    p.curve(11, [(0, 0.7), (end + 0.6, 0.7)])
    ps.append(p)

    p = Phrase("long_swell", "one long note from almost nothing to full and back, vibrato coming in")
    m = top(deg(tonic, 4))
    p.note(0.0, 5.0, m, 50)
    p.curve(11, [(0, 0.12), (2.4, 1.0), (5.0, 0.1)])
    p.curve(1, [(0, 0.0), (1.4, 0.0), (2.8, 0.6), (4.2, 0.6), (5.0, 0.2)])
    ps.append(p)

    p = Phrase("melody", "an expressive tune: scoop into the first note, slurs, tongued notes, a fall at the end")
    t = 0.0
    p.note(t, t + 0.7, top(deg(tonic, 4)), 84)
    p.bends([(0.0, -0.4), (0.14, 0.0)])
    t = 0.7
    t = slur(p, t, [top(deg(tonic, d)) for d in [5, 4, 2]], 0.3)
    p.notes[-1] = (p.notes[-1][0], round(p.notes[-1][1] - 0.06, 4), p.notes[-1][2], p.notes[-1][3])
    for d in [4, 4, 7]:
        p.note(t, t + 0.25, top(deg(tonic, d)), 92)
        t += 0.32
    t = slur(p, t, [top(deg(tonic, d)) for d in [9, 7, 5, 4]], 0.34)
    p.note(t, t + 1.4, top(deg(tonic, 2)), 70)
    p.bends([(t + 0.9, 0.0), (t + 1.35, -1.2), (t + 1.45, 0.0)])
    p.curve(11, [(0, 0.55), (1.5, 0.78), (3.5, 0.62), (t, 0.7), (t + 0.9, 0.6), (t + 1.4, 0.25)])
    p.curve(1, [(0, 0.0), (t + 0.2, 0.0), (t + 0.6, 0.45), (t + 1.4, 0.45)])
    ps.append(p)

    for name, e, vel in [("soft", 0.24, 40), ("loud", 0.95, 120)]:
        p = Phrase(name, f"the same short tune {'very soft' if name == 'soft' else 'very loud'}, slurs then tongued notes")
        t = slur(p, 0.0, [top(deg(tonic, d)) for d in [0, 2, 4, 5, 4]], 0.34, vel=vel)
        t += 0.1
        for d in [2, 2, 0]:
            p.note(t, t + 0.3, top(deg(tonic, d)), vel)
            t += 0.42
        p.curve(11, [(0, e), (t, e)])
        ps.append(p)

    p = Phrase("bend_probe", "one held note bent to full up and full down, to measure the bend range")
    m = top(deg(tonic, 4))
    p.note(0.0, 4.2, m, 80)
    p.curve(11, [(0, 0.65), (4.2, 0.65)])
    # written in semitones against a 2-semitone range: +2 = full up, -2 = full down
    p.bends([(0.0, 0.0), (0.8, 0.0), (1.0, 2.0), (1.8, 2.0), (2.0, 0.0), (2.4, 0.0), (2.6, -2.0), (3.4, -2.0),
             (3.6, 0.0), (4.2, 0.0)])
    ps.append(p)
    return ps


def varlen(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def write_mid(path, ev, end):
    ppq = 480                                         # 120 bpm: one tick = 1/960 s
    data = bytearray(b"\x00\xFF\x51\x03" + (500000).to_bytes(3, "big"))
    last = 0
    for t, msg in ev + [(end, None)]:
        tick = int(round(t * 960))
        if msg is None:
            data += varlen(tick - last) + b"\xFF\x2F\x00"
        else:
            data += varlen(tick - last) + bytes(msg)
        last = tick
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 0, 1, ppq))
        f.write(b"MTrk" + struct.pack(">I", len(data)) + data)


def main():
    only = set(sys.argv[1:])
    index = []
    for pid, app, lo, hi in INSTRUMENTS:
        if only and pid not in only:
            continue
        d = os.path.join(OUT, pid)
        os.makedirs(d, exist_ok=True)
        rows = []
        for p in phrases(lo, hi):
            ev = p.events()
            end = p.duration()
            write_mid(os.path.join(d, p.name + ".mid"), ev, end)
            # the same events as a timed byte script (tools/midi_play.swift reads this on stdin)
            with open(os.path.join(d, p.name + ".play.txt"), "w") as f:
                for t, msg in ev:
                    f.write(f"{t:.4f} " + " ".join(str(b) for b in msg) + "\n")
            rows.append({"phrase": p.name, "what": p.what, "seconds": end, "notes": len(p.notes),
                         "pitches": sorted({n[2] for n in p.notes})})
        index.append({"pms": pid, "app": app, "range": [lo, hi], "phrases": rows})
    with open(os.path.join(OUT, "index.json"), "w") as f:
        json.dump(index, f, indent=1)
    n = sum(len(i["phrases"]) for i in index)
    secs = sum(r["seconds"] for i in index for r in i["phrases"])
    print(f"{len(index)} instruments, {n} phrases, {secs / 60:.1f} minutes of recording")


if __name__ == "__main__":
    main()
