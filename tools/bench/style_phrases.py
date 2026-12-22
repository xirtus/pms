#!/usr/bin/env python3
"""Original test tunes in four styles, played on any PMS instrument.

The tunes are written for these tests (not transcriptions): a slow 12-bar shuffle blues, a bebop line over a
ii-V-I, a big-band swing riff and a cantabile classical melody. Each note carries the player's gestures as MIDI:

  bend     starts on the written note and bends up a semitone in the first quarter (blue-note bends)
  scoop    starts a semitone flat and slides up in 90 ms
  fall     bends down two semitones and fades over the last third (jazz fall-off)
  doit     bends up two semitones and fades over the last quarter
  shake    a lip shake: a 6 Hz pitch wobble of about a semitone over the last half
  vib      vibrato depth (CC1) grows in after the first third of the note
  acc      accent: louder attack and a short CC11 push
  ghost    half-voiced note under the line
  stac     short; legato notes overlap the next note-on by 15 ms (slur)

Where the instrument has its own control for a gesture, the tune uses it instead of the MIDI stand-in: scoop,
shake and fall/doit (brass), staccato, growl on blues and swing accents, subtone or air tone on ghost notes
(reeds, flutes), bow pressure on accents and a sul tasto first phrase (bowed strings), hand wah on held blues
notes (harmonica), vibrato_depth for vibrato. manifest.json lists the controls each take moved.

Phrase dynamics ride on CC11 (expression): blues and jazz lean on accents, swing on hits, classical on long
crescendo-diminuendo arcs. Timing and velocity get a small seeded human scatter. Pitch bend assumes the
instruments' default range of two semitones.

Usage:
  style_phrases.py script <style> <instrument> <out.wav>          print a pms_bench script
  style_phrases.py render <out_dir> <instrument>:<style> ...       render with target/release/pms_bench
"""
import os
import random
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# (beat, beats, semitone above C4, articulations) ; dynamics are set per tune
S, E3, T3 = 0.667, 0.333, 0.333


def blues():
    n = []
    a = n.append
    # bars 1-2
    a((0.0, 1.0, 3, "bend acc"))
    a((1.0, S, 0, ""))
    a((1.667, E3, -2, "ghost"))
    a((2.0, 2.0, 0, "vib"))
    a((4.0, S, 7, ""))
    a((4.667, E3, 10, ""))
    a((5.0, 1.0, 12, "scoop acc"))
    a((6.0, S, 10, ""))
    a((6.667, E3, 7, ""))
    a((7.0, 1.0, 3, "bend"))
    # bars 3-4
    a((8.667, E3, 7, "ghost"))
    a((9.0, S, 10, ""))
    a((9.667, E3, 12, ""))
    a((10.0, 1.5, 15, "bend acc"))
    a((11.667, E3, 12, ""))
    a((12.0, 3.0, 10, "vib fall"))
    # bars 5-6 (IV)
    a((16.0, 1.0, 5, "scoop acc"))
    a((17.0, S, 8, "bend"))
    a((17.667, E3, 5, ""))
    a((18.0, 1.0, 3, ""))
    a((19.0, 1.0, 0, ""))
    a((20.0, S, -2, ""))
    a((20.667, E3, 0, ""))
    a((21.0, 3.0, 3, "bend vib"))
    # bars 7-8
    a((24.667, E3, 7, ""))
    a((25.0, S, 6, ""))
    a((25.667, E3, 5, ""))
    a((26.0, S, 3, "bend"))
    a((26.667, E3, 0, ""))
    a((27.0, 1.0, -2, "acc"))
    a((28.0, 4.0, 0, "vib fall"))
    return {"bpm": 80, "notes": n, "dyn": 0.72, "arc": 0.10, "legato": True}


def jazz():
    n = []
    line = [
        (0, [7, 9, 10, 12, 14, 17, 16, 15]),
        (4, [14, 13, 12, 10, 9, 7, 6, 7]),
        (8, [9, 12, 16, 19, 17, 16, 14, 13]),
    ]
    for bar, notes in line:
        for k, p in enumerate(notes):
            on = bar + (k // 2) + (0.0 if k % 2 == 0 else 0.667)
            dur = 0.667 if k % 2 == 0 else 0.333
            art = "acc" if (k % 2 == 1 and k in (3, 5)) else ("ghost" if k in (2, 6) else "")
            n.append((on, dur, p, art))
    n.append((12.0, 3.0, 14, "vib fall"))
    second = [(16.667, E3, 7, ""), (17.0, S, 10, ""), (17.667, E3, 14, "acc"), (18.0, S, 17, ""), (18.667, E3, 16, "ghost"),
              (19.0, S, 15, ""), (19.667, E3, 14, "acc"), (20.0, 1.0, 13, "acc scoop"), (21.0, S, 12, ""), (21.667, E3, 10, ""),
              (22.0, S, 9, ""), (22.667, E3, 7, "ghost"), (23.0, S, 6, ""), (23.667, E3, 4, ""), (24.0, 1.0, 5, ""),
              (25.0, 1.0, 9, "acc"), (26.0, S, 12, ""), (26.667, E3, 9, ""), (27.0, 1.0, 7, ""), (28.0, 3.5, 5, "vib doit")]
    n += second
    return {"bpm": 168, "notes": n, "dyn": 0.70, "arc": 0.08, "legato": True}


def swing():
    riff = [(0.0, 0.5, 4, "stac acc"), (0.667, E3, 7, ""), (1.0, S, 9, ""), (1.667, E3, 7, "ghost"),
            (2.0, 1.5, 12, "acc shake"), (3.667, E3, 9, ""), (4.0, 0.5, 7, "stac"), (5.0, 0.5, 4, "stac acc"),
            (6.0, 1.67, 0, "doit")]
    n = []
    for start, shift in ((0, 0), (8, 5), (16, 0)):
        n += [(start + b, d, p + shift, a) for b, d, p, a in riff]
    n += [(24.0, 0.5, 12, "stac acc"), (24.667, E3, 12, ""), (25.0, 0.5, 12, "stac acc"), (26.0, S, 14, ""),
          (26.667, E3, 16, ""), (27.0, 1.0, 19, "acc"), (28.0, 3.0, 19, "acc shake fall")]
    return {"bpm": 144, "notes": n, "dyn": 0.78, "arc": 0.05, "legato": False}


def classical():
    q, h, w, e, dq = 1.0, 2.0, 4.0, 0.5, 1.5
    seq = [(q, 4), (q, 7), (h, 12),
           (dq, 11), (e, 9), (h, 7),
           (q, 5), (q, 9), (q, 14), (e, 12), (e, 11),
           (w, 12),
           (h, 19), (e, 17), (e, 16), (q, 14),
           (q, 12), (q, 9), (h, 5),
           (q, 4), (q, 7), (q, 11), (q, 14),
           (w, 12)]
    n = []
    t = 0.0
    for k, (d, p) in enumerate(seq):
        art = "vib" if d >= 1.5 else ""
        if k in (2, 12):
            art += " acc"
        n.append((t, d, p, art.strip()))
        t += d
    return {"bpm": 76, "notes": n, "dyn": 0.62, "arc": 0.28, "legato": True, "rit": 0.18}


TUNES = {"blues": blues, "jazz": jazz, "swing": swing, "classical": classical}


def instrument_range(inst):
    out = subprocess.run([os.path.join(BIN, "pms-edu"), "list"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        f = line.split()
        if len(f) > 2 and f[1] == inst:
            lo, hi = f[-1].split("-")
            return int(lo), int(hi)
    raise SystemExit(f"unknown instrument {inst}")


_CTL = {}


def controls(inst):
    """Control id -> default value, from `pms-edu controls`."""
    if inst not in _CTL:
        out = subprocess.run([os.path.join(BIN, "pms-edu"), "controls", inst], capture_output=True, text=True).stdout
        d = {}
        for line in out.splitlines()[1:]:
            f = line.split()
            if len(f) >= 5:
                try:
                    d[f[2]] = float(f[4])
                except ValueError:
                    pass
        _CTL[inst] = d
    return _CTL[inst]


BIN = os.path.join(os.environ.get("CARGO_TARGET_DIR", os.path.join(os.path.dirname(__file__), "..", "..", "target")), "release")


def script(style, inst, out_wav, seed=7):
    tune = TUNES[style]()
    lo, hi = instrument_range(inst)
    ps = [p for _, _, p, _ in tune["notes"]]
    span_lo, span_hi = min(ps), max(ps)
    # place the tune so it sits in the middle of the range, with room for a semitone bend either side
    centre = lo + 0.48 * (hi - lo)
    shift = int(round(centre - 0.5 * (span_lo + span_hi)))
    shift = max(lo + 1 - span_lo, min(hi - 2 - span_hi, shift))
    rng = random.Random(seed)
    spb = 60.0 / tune["bpm"]
    notes = sorted(tune["notes"])
    total = max(b + d for b, d, _, _ in notes)
    rit = tune.get("rit", 0.0)

    def t_of(beat):
        # ritardando over the last two bars: beats stretch by up to `rit`
        x = max(0.0, (beat - (total - 8)) / 8)
        return 0.4 + spb * (beat + rit * 8 * x * x / 2)

    ev = []
    cc = []
    ctl = controls(inst)
    used = set()

    def setc(t, cid, v):
        """Move one of the instrument's own expression controls, if it has it."""
        if cid in ctl:
            ev.append((t, f"set {cid} {max(0.0, min(1.0, v)):.3f}"))
            used.add(cid)
            return True
        return False

    def back(t, cid):
        if cid in ctl:
            ev.append((t, f"set {cid} {ctl[cid]:.3f}"))

    def add_cc(t, num, v):
        cc.append((t, f"cc {num} {int(max(0, min(127, round(v))))}"))

    if style == "classical":
        # a soft, sul tasto first phrase, then normal bowing for the answer
        if setc(0.0, "bow_position", 0.3):
            setc(t_of(16), "bow_position", ctl["bow_position"])
    base = tune["dyn"]
    arc = tune["arc"]
    for i, (b, d, p, art) in enumerate(notes):
        a = art.split()
        on = t_of(b) + rng.uniform(-0.008, 0.008)
        end = t_of(b + d)
        nxt = t_of(notes[i + 1][0]) if i + 1 < len(notes) else None
        if "stac" in a:
            off = on + 0.45 * (end - on)
        elif tune["legato"] and nxt is not None and nxt - end < 0.02 and notes[i + 1][2] != p:
            off = nxt + 0.015
        else:
            off = on + 0.9 * (end - on)
        pitch = p + shift
        # phrase arc: a crescendo to the middle of each 8-beat phrase and back
        ph = (b % 8) / 8
        level = base + arc * (1 - abs(2 * ph - 1)) - arc / 2
        vel = 82 + rng.randint(-5, 5)
        if "acc" in a:
            vel += 25
            level += 0.08
        if "ghost" in a:
            vel -= 35
            level -= 0.22
        vel = max(20, min(127, vel))
        cc_v = 127 * max(0.15, min(1.0, level))
        add_cc(on - 0.004, 11, cc_v)
        if "acc" in a:
            add_cc(on + 0.12, 11, cc_v - 12)
        dur = off - on
        # gestures finish before the next note starts, even when the two overlap for a slur
        g_end = min(off, nxt - 0.004) if nxt is not None else off
        # pitch gestures (14-bit, 8192 = centre, range 2 semitones)
        pb = lambda st: 8192 + st * 4096
        native = set()
        if "scoop" in a and setc(on - 0.006, "scoop", 0.75):
            back(on + 0.2, "scoop")
            native.add("scoop")
        if "shake" in a and setc(on + dur / 2, "shake", 0.7):
            back(g_end, "shake")
            native.add("shake")
        if ("fall" in a or "doit" in a) and setc(off - 0.01, "fall", 0.12 if "fall" in a else 0.85):
            back(off + 0.45 if nxt is None or nxt > off + 0.45 else nxt - 0.005, "fall")
            native.add("fall" if "fall" in a else "doit")
        if "stac" in a and setc(on - 0.005, "staccato", 0.7):
            back(off + 0.05, "staccato")
        if "acc" in a and style in ("blues", "swing") and setc(on - 0.005, "growl", 0.35):
            back(off, "growl")
        if "acc" in a and setc(on - 0.005, "bow_pressure", 0.68):
            back(on + 0.18, "bow_pressure")
        if "ghost" in a and (setc(on - 0.005, "subtone", 0.7) or setc(on - 0.005, "air_tone", 0.7)):
            back(off, "subtone")
            back(off, "air_tone")
        if "vib" in a and style == "blues" and setc(on + dur / 3, "hand_wah", 0.8):
            back(off, "hand_wah")
        if "scoop" in a and "scoop" not in native:
            ev.append((on - 0.002, f"pb {pb(-1):.0f}"))
            for k in range(1, 7):
                ev.append((on + 0.015 * k, f"pb {pb(-1 + k / 6):.0f}"))
        if "bend" in a:
            for k in range(0, 9):
                ev.append((on + 0.03 + 0.25 * dur * k / 8, f"pb {pb(k / 8):.0f}"))
        if "vib" in a:
            if "vibrato_depth" in ctl:
                setc(on, "vibrato_depth", 0.0)
                for k in range(1, 7):
                    setc(on + dur / 3 + (dur / 2) * k / 6, "vibrato_depth", 0.12 * k)
            else:
                add_cc(on, 1, 0)
                for k in range(1, 7):
                    add_cc(on + dur / 3 + (dur / 2) * k / 6, 1, 18 * k)
        if "shake" in a and "shake" not in native:
            t = on + dur / 2
            k = 0
            while t < g_end - 0.02:
                ev.append((t, f"pb {pb(0.9 if k % 2 == 0 else 0.0):.0f}"))
                t += 1 / 12
                k += 1
        if ("fall" in a or "doit" in a) and not (native & {"fall", "doit"}):
            st = -2 if "fall" in a else 2
            frac = 1 / 3 if "fall" in a else 1 / 4
            t0 = g_end - frac * dur
            for k in range(1, 11):
                t = t0 + frac * dur * k / 10
                ev.append((t, f"pb {pb(st * (k / 10) ** 1.6):.0f}"))
                add_cc(t, 11, cc_v * (1 - 0.7 * (k / 10)))
        ev.append((on, f"on {pitch} {vel}"))
        ev.append((off, f"off {pitch}"))
        reset = any(x in a for x in ("bend", "scoop", "fall", "doit", "shake"))
        if reset:
            ev.append((g_end + 0.002 if g_end < off else off + 0.003, f"pb {pb(0):.0f}"))
        if "vib" in a:
            if "vibrato_depth" in ctl:
                setc(off + 0.004, "vibrato_depth", 0.0)
            else:
                add_cc(off + 0.004, 1, 0)
    ev += cc
    order = {"cc": 0, "se": 0, "pb": 1, "of": 2, "on": 3}
    ev.sort(key=lambda x: (round(x[0], 4), order[x[1][:2]]))
    dur_s = t_of(total) + 2.0
    lines = [f"clip {inst} {dur_s:.2f} {out_wav}", "0.0 cc 1 0", "0.0 pb 8192"]
    lines += [f"{max(0.0, t):.4f} {s}" for t, s in ev]
    script.used = sorted(used)
    return lines


def main():
    if len(sys.argv) >= 5 and sys.argv[1] == "script":
        print("\n".join(script(sys.argv[2], sys.argv[3], sys.argv[4])))
    elif len(sys.argv) >= 4 and sys.argv[1] == "render":
        out = sys.argv[2]
        os.makedirs(out, exist_ok=True)
        lines = []
        manifest = {}
        for spec in sys.argv[3:]:
            inst, style = spec.split(":")
            lines += script(style, inst, os.path.join(out, f"{style}__{inst}.wav"))
            manifest[f"{style}__{inst}"] = {"instrument": inst, "style": style, "native_controls": script.used,
                                            "midi": ["CC11 expression", "pitch bend", "velocity", "slurs"]}
        import json
        with open(os.path.join(out, "manifest.json"), "w") as f:
            json.dump(manifest, f, indent=1)
        subprocess.run([os.path.join(BIN, "pms_bench")], input="\n".join(lines) + "\n", text=True, check=True, capture_output=True)
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
