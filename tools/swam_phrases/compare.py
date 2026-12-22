#!/usr/bin/env python3
"""Plays PMS from exactly the MIDI that SWAM was recorded with, and measures how far apart they are.

No fitting and no guessing of breath from loudness: both instruments get the same notes,
velocities, expression, vibrato and bend, at the same times. What differs is the instrument.

    python3 tools/swam_phrases/compare.py flute --swam ref/swam_phrases --out out/swam_phrases
    python3 tools/swam_phrases/compare.py flute --render-only        # PMS takes only, no SWAM needed

Per phrase it reports: spec (log spectrogram distance, dB), the same within notes and at note
starts/slurs/ends separately, the long-term spectrum difference, and level flicker faster than
~25 Hz in held parts and in transitions (PMS and SWAM). With --pairs, writes <phrase>_swam.wav and
<phrase>_pms.wav level-matched for listening.
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PHR = os.path.join(HERE, "out")
FS = 48000


def load(path):
    try:
        return _load_pcm(path)
    except wave.Error:
        sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))
        import bench as B                     # float WAVs (PMS's own renders)
        x = B.load(path)
        return x.mean(axis=1) if x.ndim > 1 else x


def _load_pcm(path):
    with wave.open(path, "rb") as w:
        sr, ch, sw, raw = w.getframerate(), w.getnchannels(), w.getsampwidth(), w.readframes(w.getnframes())
    if sw == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sw == 4:
        x = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2 ** 31
    else:
        x = (np.frombuffer(raw, dtype=np.uint8).astype(np.float64) - 128) / 128
    x = x.reshape(-1, ch).mean(axis=1)
    if sr != FS:
        n = int(len(x) * FS / sr)
        x = np.interp(np.arange(n) * sr / FS, np.arange(len(x)), x)
    return x


def write(path, x):
    y = np.clip(x, -1, 1)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(FS)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


def render(binary, pid, phrase, sets, out):
    lines, last = [], 0.0
    for line in open(os.path.join(PHR, pid, phrase + ".play.txt")):
        f = line.split()
        t, st, b = float(f[0]), int(f[1]), [int(v) for v in f[2:]]
        last = max(last, t)
        kind = st & 0xF0
        if kind == 0xB0:
            lines.append(f"{t:.4f} cc {b[0]} {b[1]}")
        elif kind == 0xE0:
            lines.append(f"{t:.4f} pb {b[0] | (b[1] << 7)}")
        elif kind == 0x90:
            lines.append(f"{t:.4f} on {b[0]} {b[1]}")
        elif kind == 0x80:
            lines.append(f"{t:.4f} off {b[0]}")
    meta = json.load(open(os.path.join(PHR, "index.json")))
    secs = next(p["seconds"] for i in meta if i["pms"] == pid for p in i["phrases"] if p["phrase"] == phrase)
    head = [f"clip {pid} {secs:.3f} {out}"] + [f"0.0 set {k} {v}" for k, v in sets.items()]
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as fh:
        fh.write("\n".join(head + lines) + "\n")
        sp = fh.name
    subprocess.run([binary, sp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.unlink(sp)
    return load(out)


def bands(x, hop=240, n=1024, edges=(100, 300, 700, 1500, 3000, 6000, 12000)):
    w = np.hanning(n)
    fr = np.fft.rfftfreq(n, 1 / FS)
    E = []
    for s in range(0, len(x) - n, hop):
        S = np.abs(np.fft.rfft(x[s:s + n] * w)) ** 2
        E.append([10 * np.log10(S[(fr >= a) & (fr < b)].sum() + 1e-12) for a, b in zip(edges[:-1], edges[1:])])
    return np.array(E)


def melspec(x, n_fft=2048, hop=960, nb=60):
    w = np.hanning(n_fft)
    S = np.array([np.abs(np.fft.rfft(x[s:s + n_fft] * w)) ** 2 for s in range(0, len(x) - n_fft, hop)])
    f = np.fft.rfftfreq(n_fft, 1 / FS)
    e = np.geomspace(60, 16000, nb + 1)
    return 10 * np.log10(np.stack([S[:, (f >= a) & (f < b)].sum(1) for a, b in zip(e[:-1], e[1:])], 1) + 1e-12)


def align(ref, x):
    """Shift x so its level envelope lines up with ref's (the app's MIDI and audio latency)."""
    h = 240
    er = np.array([np.sqrt(np.mean(ref[i:i + h] ** 2)) for i in range(0, len(ref) - h, h)])
    ex = np.array([np.sqrt(np.mean(x[i:i + h] ** 2)) for i in range(0, len(x) - h, h)])
    a, b = np.log10(er + 1e-6), np.log10(ex + 1e-6)
    best, lag = -1e9, 0
    for k in range(-40, 120):                # -200 ms .. +600 ms
        if k >= 0:
            c = np.dot(a[k:k + len(b)] - a.mean(), b[:len(a) - k] - b.mean()) if k < len(a) else -1e9
        else:
            c = np.dot(a[:len(b) + k] - a.mean(), b[-k:len(a) - k] - b.mean())
        if c > best:
            best, lag = c, k
    s = lag * h
    y = np.concatenate([np.zeros(s), x])[:len(ref)] if s >= 0 else x[-s:][:len(ref)]
    return np.pad(y, (0, len(ref) - len(y))), s / FS


def flicker(E, mask):
    k = 8
    ker = np.ones(k) / k
    out = []
    mb = E[mask].mean(0) if mask.any() else E.mean(0)
    for j in range(E.shape[1]):
        if mb[j] < mb.max() - 35 or mask.sum() < 10:
            out.append(None)
            continue
        e = E[:, j]
        sm = np.convolve(np.pad(e, (k // 2, k - 1 - k // 2), mode="edge"), ker, "valid")
        out.append(round(float(np.std((e - sm)[mask])), 2))
    return out


def zones(pid, phrase, n_frames, hop_s, lat=0.0):
    """held / transition frames from the MIDI itself: 60 ms after each note start and 80 ms around each
    note end count as transitions."""
    notes = []
    for line in open(os.path.join(PHR, pid, phrase + ".play.txt")):
        f = line.split()
        st = int(f[1]) & 0xF0
        if st in (0x80, 0x90):
            notes.append((float(f[0]), st, int(f[2])))
    t = np.arange(n_frames) * hop_s - lat         # recording time back to MIDI time
    sounding = np.zeros(n_frames, bool)
    trans = np.zeros(n_frames, bool)
    on = {}
    for tt, st, m in notes:
        if st == 0x90:
            on[m] = tt
            trans |= (t >= tt - 0.01) & (t < tt + 0.06)
        elif m in on:
            sounding |= (t >= on.pop(m)) & (t < tt)
            trans |= (t >= tt - 0.04) & (t < tt + 0.08)
    return sounding & ~trans, trans


def compare(ref, x, pid, phrase, lat=0.0):
    S_r, S_p = melspec(ref), melspec(x)
    floor = S_r.max() - 70
    S_r, S_p = np.maximum(S_r, floor), np.maximum(S_p, floor)
    act = S_r.max(1) > S_r.max() - 50
    held, trans = zones(pid, phrase, len(S_r), 960 / FS, lat)
    d = np.abs(S_r - S_p).mean(1)
    E_r, E_p = bands(ref), bands(x)
    h2, t2 = zones(pid, phrase, len(E_r), 240 / FS, lat)
    a2 = E_r.max(1) > E_r.max() - 30
    lt_r = 10 * np.log10(np.mean(10 ** (S_r[act] / 10), 0))
    lt_p = 10 * np.log10(np.mean(10 ** (S_p[act] / 10), 0))
    m = lambda z: round(float(d[z & act].mean()), 2) if (z & act).any() else None
    return {"spec_db": m(np.ones_like(act)), "held_db": m(held), "transitions_db": m(trans),
            "long_term_db": round(float(np.mean(np.abs(lt_r - lt_p))), 2),
            "flicker_held": {"swam": flicker(E_r, h2 & a2), "pms": flicker(E_p, h2 & a2)},
            "flicker_transitions": {"swam": flicker(E_r, t2 & a2), "pms": flicker(E_p, t2 & a2)}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instrument")
    ap.add_argument("--swam", default=os.path.join(ROOT, "ref", "swam_phrases"))
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "swam_phrases"))
    ap.add_argument("--binary", default=os.path.join(ROOT, "target", "release", "pms_bench"))
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--phrases", nargs="*")
    ap.add_argument("--render-only", action="store_true")
    ap.add_argument("--pairs", action="store_true")
    ap.add_argument("--json")
    a = ap.parse_args()
    sets = dict(s.split("=", 1) for s in a.set)
    pid = a.instrument
    od = os.path.join(a.out, pid)
    os.makedirs(od, exist_ok=True)
    meta = next(i for i in json.load(open(os.path.join(PHR, "index.json"))) if i["pms"] == pid)
    rows = []
    for ph in meta["phrases"]:
        name = ph["phrase"]
        if a.phrases and name not in a.phrases:
            continue
        x = render(a.binary, pid, name, sets, os.path.join(od, name + "_pms_raw.wav"))
        sw = os.path.join(a.swam, pid, name + ".wav")
        if a.render_only or not os.path.exists(sw):
            rows.append({"phrase": name, "pms_peak_db": round(20 * np.log10(np.max(np.abs(x)) + 1e-12), 1),
                         "swam": os.path.exists(sw)})
            print(json.dumps(rows[-1]), flush=True)
            continue
        ref = load(sw)
        y, lat = align(ref, x)
        # one gain for the whole phrase: SWAM's and PMS's output levels are on different scales
        Er, Ep = bands(ref).max(1), bands(y).max(1)
        live = Er > Er.max() - 30
        g = float(np.median(Er[live] - Ep[live]))
        y = y * 10 ** (g / 20)
        r = {"phrase": name, "latency_s": round(lat, 3), "gain_db": round(g, 1), **compare(ref, y, pid, name, lat)}
        rows.append(r)
        print(json.dumps(r), flush=True)
        if a.pairs:
            pk = max(np.max(np.abs(ref)), np.max(np.abs(y))) / 0.7
            write(os.path.join(od, name + "_swam.wav"), ref / pk)
            write(os.path.join(od, name + "_pms.wav"), y / pk)
    if a.json:
        json.dump(rows, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
