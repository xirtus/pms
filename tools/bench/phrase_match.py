#!/usr/bin/env python3
"""Play a reference solo phrase on PMS and compare how the notes move.

The reference is transcribed (pitch track -> notes, loudness -> CC11 expression), PMS plays the same notes
with the same loudness contour (two closed-loop passes fit CC11 so PMS's level follows the reference), and
both are measured note by note on the reference's own note timeline:

  vib_rate      vibrato rate, Hz (median over notes of 250 ms or more)
  vib_depth     vibrato depth, cents (half peak-to-peak of the detrended pitch)
  vib_jitter    cycle-to-cycle spread of the vibrato period, % (a player's vibrato wanders; an LFO does not)
  vib_onset     time after the note starts until vibrato reaches half its depth, ms
  intonation    spread of each note's centre pitch about equal temperament, cents
  scoop         largest pitch excursion in the first 40 ms of a note against its centre, cents
  attack        note start to within 3 dB of the note's peak, ms
  shimmer       level wander inside the held part of a note, dB (std after removing the note's own slope)
  glide         pitch change time at a note change, 10-90 %, ms
  dip           level dip at a note change against the mean of both notes, dB

Usage:
  phrase_match.py <ref.wav> <instrument> [--start S] [--dur D] [--out DIR] [--json FILE] [--keep-cc]

Writes DIR/<name>_ref.wav (the excerpt), DIR/<name>_pms.wav and DIR/<name>_script.txt.
Only numpy and stdlib.
"""
import argparse
import json
import math
import os
import subprocess
import sys
import tempfile

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B  # noqa: E402
import non_note_isolate as NN  # noqa: E402

HOP = 256


def mono_of(a):
    return a.mean(axis=1) if a.ndim == 2 else a


def analyse(x, sr):
    n_frames = 1 + len(x) // HOP
    f0, voicing = NN.track_f0_aligned(x, sr, n_frames, hop=HOP)
    win = 1024
    pad = np.pad(x, (win // 2, win // 2 + HOP))
    rms = np.array([np.sqrt(np.mean(pad[t * HOP:t * HOP + win] ** 2) + 1e-14) for t in range(n_frames)])
    db = 20 * np.log10(rms)
    midi = np.where(f0 > 0, 69 + 12 * np.log2(np.maximum(f0, 1e-6) / 440.0), np.nan)
    return midi, voicing > 0.5, db


def median5(v):
    out = v.copy()
    for t in range(2, len(v) - 2):
        w = v[t - 2:t + 3]
        w = w[~np.isnan(w)]
        if len(w) >= 3:
            out[t] = np.median(w)
    return out


# Third-octave band centres for the long-term average spectrum, 40 Hz .. 16 kHz.
BANDS = [40 * 2 ** (k / 3) for k in range(27)]


def ltas(x, sr, notes=None):
    """Long-term average spectrum in third-octave bands, dB, over the note frames (power average)."""
    n_fft = 8192
    hop = 2048
    w = np.hanning(n_fft)
    frames = []
    keep = None
    if notes:
        keep = np.zeros(len(x) // HOP + 2, bool)
        for s, e, _ in notes:
            keep[s:e] = True
    for i in range(0, len(x) - n_fft, hop):
        c = (i + n_fft // 2) // HOP
        if keep is not None and not keep[min(c, len(keep) - 1)]:
            continue
        frames.append(np.abs(np.fft.rfft(w * x[i:i + n_fft])) ** 2)
    if not frames:
        return None
    p = np.mean(frames, axis=0)
    f = np.fft.rfftfreq(n_fft, 1 / sr)
    out = []
    for fc in BANDS:
        lo, hi = fc / 2 ** (1 / 6), fc * 2 ** (1 / 6)
        m = (f >= lo) & (f < hi)
        out.append(float(10 * np.log10(p[m].sum() + 1e-20)))
    return out


def transcribe(midi, voiced, db, sr):
    """Notes as (start_frame, end_frame, semitone). Splits on pitch change and on re-articulation."""
    fr = sr / HOP
    m = median5(np.where(voiced, midi, np.nan))
    q = np.where(np.isnan(m), -1, np.round(m)).astype(int)
    min_len = int(0.045 * fr)
    notes = []
    t = 0
    T = len(q)
    while t < T:
        if q[t] < 0:
            t += 1
            continue
        s = t
        while t < T and (q[t] == q[s] or (q[t] < 0 and t + 1 < T and q[min(t + 1, T - 1)] == q[s] and t - s < 3 * min_len)):
            t += 1
        if t - s >= min_len:
            notes.append([s, t, int(q[s])])
    # merge one-frame interruptions of the same pitch
    merged = []
    for n in notes:
        if merged and merged[-1][2] == n[2] and n[0] - merged[-1][1] <= int(0.03 * fr):
            merged[-1][1] = n[1]
        else:
            merged.append(n)
    # split re-articulations (bow change or tongued repeat): level rises 6 dB within 40 ms after a dip
    out = []
    k = int(0.04 * fr)
    for s, e, p in merged:
        cut = [s]
        i = s + int(0.12 * fr)
        while i < e - int(0.1 * fr):
            lo = db[i - k:i].min()
            if db[i:i + k].max() - lo > 6.0 and db[i - k] - lo > 3.0:
                j = i - k + int(np.argmin(db[i - k:i]))
                cut.append(j)
                i = j + int(0.12 * fr)
            else:
                i += 1
        cut.append(e)
        for a, b in zip(cut[:-1], cut[1:]):
            if b - a >= min_len:
                out.append((a, b, p))
    return out


def cc_curve(db, notes, sr, lo_cc=24, gain=None, offset=None):
    """CC11 per 10 ms from the reference level. Returns list of (time_s, cc)."""
    fr = sr / HOP
    step = max(1, int(round(0.01 * fr)))
    voiced = np.zeros(len(db), bool)
    for s, e, _ in notes:
        voiced[s:e] = True
    top = np.percentile(db[voiced], 97) if voiced.any() else db.max()
    out = []
    last = None
    for t in range(0, len(db), step):
        seg = db[max(0, t - step):t + step]
        d = float(np.mean(seg)) - top
        if gain is None:
            cc = 127 + d * (127 - lo_cc) / 30.0
        else:
            cc = gain(t, d)
        cc = int(np.clip(round(cc), lo_cc, 127))
        if cc != last:
            out.append((t / fr, cc))
            last = cc
    return out


def write_script(path_wav, inst, dur, notes, cc, sr, extra=()):
    fr = sr / HOP
    L = [f"clip {inst} {dur:.3f} {path_wav}"]
    L += list(extra)
    ev = []
    for t, c in cc:
        ev.append((t, f"cc 11 {c}"))
    for i, (s, e, p) in enumerate(notes):
        on = s / fr
        nxt = notes[i + 1][0] / fr if i + 1 < len(notes) else None
        off = e / fr
        legato = nxt is not None and nxt - off < 0.03
        if legato:
            off = nxt + 0.012  # overlap: the next note-on arrives while this one still holds
        vel = 90
        ev.append((on, f"on {p} {vel}"))
        ev.append((off, f"off {p}"))
    ev.sort(key=lambda a: (a[0], 0 if a[1].startswith("cc") else 1 if a[1].startswith("on") else 2))
    L += [f"{t:.4f} {s}" for t, s in ev]
    return L


def render(lines, binary):
    subprocess.run([binary], input="\n".join(lines) + "\n", text=True, check=True, capture_output=True)


def note_metrics(midi, db, notes, sr):
    fr = sr / HOP
    res = {k: [] for k in ("vib_rate", "vib_depth", "vib_jitter", "vib_onset", "intonation", "scoop", "attack", "shimmer")}
    for s, e, p in notes:
        seg = midi[s:e]
        if np.isnan(seg).mean() > 0.3:
            continue
        c = 100 * (seg - p)
        good = ~np.isnan(c)
        if good.sum() < 6:
            continue
        hs = s + int(0.06 * fr)
        he = e - int(0.04 * fr)
        body = 100 * (midi[hs:he] - p) if he - hs > 4 else c
        centre = float(np.nanmedian(body))
        res["intonation"].append(centre)
        first = c[: max(2, int(0.04 * fr))]
        first = first[~np.isnan(first)]
        if len(first):
            res["scoop"].append(float(np.max(np.abs(first - centre))))
        nd = db[s:e]
        peak = nd.max()
        a = int(np.argmax(nd >= peak - 3.0))
        res["attack"].append(1000 * a / fr)
        if he - hs > int(0.15 * fr):
            hd = db[hs:he]
            tt = np.arange(len(hd))
            hd = hd - np.polyval(np.polyfit(tt, hd, 1), tt)
            res["shimmer"].append(float(np.std(hd)))
        if e - s < int(0.25 * fr):
            continue
        y = 100 * (midi[s:e] - p)
        if np.isnan(y).any():
            idx = np.arange(len(y))
            ok = ~np.isnan(y)
            y = np.interp(idx, idx[ok], y[ok])
        tt = np.arange(len(y))
        # remove slow drift: 2nd-order fit
        y = y - np.polyval(np.polyfit(tt, y, 2), tt)
        # vibrato: zero crossings of the detrended pitch, 3.5-9 Hz cycles only
        zc = np.flatnonzero((y[:-1] < 0) & (y[1:] >= 0))
        per = np.diff(zc) / fr
        per = per[(per > 1 / 9.0) & (per < 1 / 3.5)]
        depth = float(np.sqrt(2) * np.std(y[int(0.06 * fr):]))
        if len(per) >= 2 and depth > 4.0:
            res["vib_rate"].append(float(1 / np.median(per)))
            res["vib_jitter"].append(float(100 * np.std(per) / np.mean(per)))
            res["vib_depth"].append(depth)
            # running depth, 120 ms windows
            w = int(0.12 * fr)
            run = np.array([np.sqrt(2) * np.std(y[i:i + w]) for i in range(0, len(y) - w, max(1, w // 4))])
            if len(run) and run.max() > 0:
                k = int(np.argmax(run >= 0.5 * run.max()))
                res["vib_onset"].append(1000 * k * max(1, w // 4) / fr)
        else:
            res["vib_depth"].append(depth)
    out = {}
    for k, v in res.items():
        if not v:
            out[k] = None
        elif k == "intonation":
            v = np.array(v)
            out[k] = float(np.std(v - np.median(v)))
        else:
            out[k] = float(np.median(v))
    out["notes"] = len(notes)
    return out


def transitions(midi, db, notes, sr):
    fr = sr / HOP
    glides, dips = [], []
    for (s0, e0, p0), (s1, e1, p1) in zip(notes[:-1], notes[1:]):
        if p0 == p1 or s1 - e0 > int(0.05 * fr):
            continue
        a = max(s0, e0 - int(0.08 * fr))
        b = min(e1, s1 + int(0.08 * fr))
        y = midi[a:b]
        if np.isnan(y).mean() > 0.4:
            continue
        idx = np.arange(len(y))
        ok = ~np.isnan(y)
        y = np.interp(idx, idx[ok], y[ok])
        frac = (y - p0) / (p1 - p0)
        try:
            i10 = int(np.flatnonzero(frac >= 0.1)[0])
            i90 = int(np.flatnonzero(frac >= 0.9)[0])
            glides.append(1000 * max(0, i90 - i10) / fr)
        except IndexError:
            pass
        around = 0.5 * (np.median(db[s0:e0]) + np.median(db[s1:e1]))
        dips.append(float(around - db[e0 - 2:s1 + 3].min()))
    return {"glide": float(np.median(glides)) if glides else None, "dip": float(np.median(dips)) if dips else None, "joins": len(glides)}


def fit_level(ref_db, pms_db, notes, cc, sr):
    """New CC curve: move each CC point by the level error over local slope."""
    fr = sr / HOP
    voiced = np.zeros(len(ref_db), bool)
    for s, e, _ in notes:
        voiced[s:e] = True
    rt = np.percentile(ref_db[voiced], 97)
    pt = np.percentile(pms_db[voiced], 97)
    # slope dB per CC unit from the pass: regress PMS level on CC over voiced frames
    cc_t = np.zeros(len(ref_db))
    j = 0
    for t in range(len(ref_db)):
        while j + 1 < len(cc) and cc[j + 1][0] <= t / fr:
            j += 1
        cc_t[t] = cc[j][1]
    m = voiced & (cc_t > 30)
    slope = np.polyfit(cc_t[m], pms_db[m], 1)[0] if m.sum() > 50 else 0.3
    slope = float(np.clip(slope, 0.08, 1.0))
    err = (ref_db - rt) - (pms_db - pt)

    def gain(t, d):
        seg = err[max(0, t - 2):t + 3]
        return cc_t[t] + float(np.mean(seg)) / slope

    return gain, slope


def main():
    P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    P.add_argument("ref")
    P.add_argument("instrument")
    P.add_argument("--start", type=float, default=0.0)
    P.add_argument("--dur", type=float, default=20.0)
    P.add_argument("--out", default=None)
    P.add_argument("--json", default=None)
    P.add_argument("--bin", default=os.path.join(os.environ.get("CARGO_TARGET_DIR", os.path.join(B.ROOT, "target")), "release"))
    P.add_argument("--passes", type=int, default=2)
    P.add_argument("--range", type=int, nargs=2, default=None, help="lowest and highest MIDI note the instrument can play; notes outside are dropped (chords fool the pitch track)")
    P.add_argument("--set", action="append", default=[], help="extra script line before the notes, e.g. '0 cc 1 64'")
    a = P.parse_args()

    audio, sr = NN.load_wav(a.ref)
    x = mono_of(audio)
    s0 = int(a.start * sr)
    x = x[s0:s0 + int(a.dur * sr)]
    assert sr == 48000, "reference must be 48 kHz"
    name = os.path.splitext(os.path.basename(a.ref))[0] + "__" + a.instrument
    out = a.out or tempfile.mkdtemp()
    os.makedirs(out, exist_ok=True)
    ref_path = os.path.join(out, name + "_ref.wav")
    NN.save_wav(ref_path, x[:, None], sr)

    rm, rv, rdb = analyse(x, sr)
    notes = transcribe(rm, rv, rdb, sr)
    if a.range:
        lo, hi = a.range
        notes = [n for n in notes if lo <= n[2] <= hi]
    cc = cc_curve(rdb, notes, sr)
    pms_path = os.path.join(out, name + "_pms.wav")
    binary = os.path.join(a.bin, "pms_bench")
    dur = len(x) / sr + 0.5
    for it in range(max(1, a.passes)):
        lines = write_script(pms_path, a.instrument, dur, notes, cc, sr, a.set)
        render(lines, binary)
        pa = B.load(pms_path)
        pm, pv, pdb = analyse(mono_of(pa)[: len(x)], sr)
        if it + 1 < a.passes:
            g, slope = fit_level(rdb, pdb[: len(rdb)], notes, cc, sr)
            cc = cc_curve(rdb, notes, sr, gain=g)
    with open(os.path.join(out, name + "_script.txt"), "w") as f:
        f.write("\n".join(lines) + "\n")

    n = min(len(rm), len(pm))
    rmet = note_metrics(rm[:n], rdb[:n], notes, sr)
    pmet = note_metrics(pm[:n], pdb[:n], notes, sr)
    rmet.update(transitions(rm[:n], rdb[:n], notes, sr))
    pmet.update(transitions(pm[:n], pdb[:n], notes, sr))
    # level match quality
    voiced = np.zeros(n, bool)
    for s, e, _ in notes:
        voiced[s:min(e, n)] = True
    rt = np.percentile(rdb[:n][voiced], 97)
    pt = np.percentile(pdb[:n][voiced], 97)
    lvl_err = float(np.median(np.abs((rdb[:n] - rt) - (pdb[:n] - pt))[voiced]))
    keys = ["vib_rate", "vib_depth", "vib_jitter", "vib_onset", "intonation", "scoop", "attack", "shimmer", "glide", "dip"]
    units = ["Hz", "c", "%", "ms", "c", "c", "ms", "dB", "ms", "dB"]
    print(f"{name}: {len(notes)} notes, {rmet['joins']} note changes, level fit {lvl_err:.1f} dB")
    print(f"{'':12s}{'ref':>9s}{'pms':>9s}")
    for k, u in zip(keys, units):
        r, p = rmet.get(k), pmet.get(k)
        fmt = lambda v: "   -    " if v is None else f"{v:8.1f} "
        print(f"{k:10s}{u:>2s}{fmt(r)}{fmt(p)}")
    rl = ltas(x, sr, notes)
    pl = ltas(mono_of(pa)[: len(x)], sr, notes)
    res_ltas = None
    if rl and pl:
        ref_mid = np.mean([v for f, v in zip(BANDS, rl) if 250 <= f <= 4000])
        pms_mid = np.mean([v for f, v in zip(BANDS, pl) if 250 <= f <= 4000])
        res_ltas = {"bands_hz": BANDS, "ref_db": [v - ref_mid for v in rl], "pms_db": [v - pms_mid for v in pl]}
        diff = [p - r for p, r in zip(res_ltas["pms_db"], res_ltas["ref_db"])]
        print("tone, PMS minus reference by octave (dB):", " ".join(f"{BANDS[k]:.0f}:{np.mean(diff[k:k+3]):+.0f}" for k in range(0, 27, 3)))
    res = {"ltas": res_ltas, "ref": a.ref, "instrument": a.instrument, "start": a.start, "dur": a.dur, "notes": len(notes), "level_fit_db": lvl_err, "real": rmet, "pms": pmet}
    if a.json:
        with open(a.json, "w") as f:
            json.dump(res, f, indent=2)


if __name__ == "__main__":
    main()
