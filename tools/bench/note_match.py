#!/usr/bin/env python3
"""Play the same single note as a reference recording on PMS and compare the whole sound over time.

For each reference note the tool finds its pitch, start and end, renders PMS on the same note for the same
length at several expression levels, keeps the level whose held tone is closest (brass gets brighter as it
gets louder, so this is how the dynamic is matched), level-matches the two and measures them separately:

  partials   held tone: H1..H20 level against the loudest partial, dB, median over the held part
  attack     time from note start for H1, H2, H3, H5, H8 to reach 6 dB below their held level, ms
  noise      breath and turbulence between the harmonics, against the harmonics, dB, in three bands
  vibrato    rate (Hz) and depth (cents) of the held pitch, and pitch wander (cents, below 3 Hz removed)
  shimmer    level wander in the held part, dB
  release    note end to 30 dB down, ms
  tail       level 150 ms after that point against the held level, dB (room)

Usage:
  note_match.py <instrument> <ref.wav>[:train|:hold] ... [--out DIR] [--binary PATH] [--room R]
                [--set id=value ...] [--json FILE]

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

FS = B.FS
H = 20
HOP_S = 480        # 10 ms, held part
HOP_A = 96         # 2 ms, attack
ATT_H = (1, 2, 3, 5, 8)
BANDS = ((0, 2000), (2000, 5000), (5000, 12000))


def env_db(m, hop=HOP_A, win=480):
    c = np.concatenate([[0], np.cumsum(m * m)])
    t = np.arange(0, max(1, len(m) - win), hop)
    return 10 * np.log10(np.maximum((c[t + win] - c[t]) / win, 1e-14))


def segment(m):
    """note start, held start, held end, note end (seconds) and held level (dB) from the energy envelope."""
    e = env_db(m)
    hop = HOP_A / FS
    pk = e.max()
    on = int(np.argmax(e > pk - 40))
    above = np.flatnonzero(e > pk - 20)
    last = above[-1]
    # held level: median of frames within 12 dB of the peak between start and last
    core = e[on:last + 1]
    held = float(np.median(core[core > pk - 12]))
    # note end: last frame within 10 dB of held level
    end = int(np.flatnonzero(e > held - 10)[-1])
    hs = on + int(0.12 / hop)
    he = max(hs + int(0.1 / hop), end - int(0.08 / hop))
    return on * hop, hs * hop, he * hop, end * hop, held


def f0_of(m, t0, t1, lo=50, hi=1600):
    a, b = int(t0 * FS), int(t1 * FS)
    x = m[a:b]
    tr, _ = B.f0_track(x, lo, hi)
    good = tr[:, 1] > 0.6
    return float(np.median(tr[good, 0])) if good.any() else 0.0


def pitch_track(m, f0, t0, t1):
    a, b = int(t0 * FS), int(t1 * FS)
    tr, n = B.f0_track(m[a:b], f0 / 1.4, f0 * 1.4)
    hz = tr[:, 0]
    ok = (tr[:, 1] > 0.5) & (hz > 0)
    cents = np.where(ok, 1200 * np.log2(np.maximum(hz, 1) / f0), np.nan)
    return cents


def interp_peak(mag, k):
    k = int(k)
    if k <= 0 or k >= len(mag) - 1:
        return mag[k] if 0 <= k < len(mag) else 0.0
    a, b, c = np.log(mag[k - 1] + 1e-12), np.log(mag[k] + 1e-12), np.log(mag[k + 1] + 1e-12)
    d = a - 2 * b + c
    p = 0.5 * (a - c) / d if d < 0 else 0.0
    return float(np.exp(b - 0.25 * (a - c) * p))


def harmonics(m, f0, t0, t1, win, hop):
    """Per frame: H1..H amplitude (linear) and inter-harmonic noise per band (linear power density)."""
    w = np.hanning(win)
    a = max(0, int(t0 * FS) - win // 2)
    b = min(len(m) - win, int(t1 * FS) - win // 2)
    hs, ns, ts = [], [], []
    freqs = np.fft.rfftfreq(win, 1 / FS)
    df = FS / win
    for s in range(a, max(a + 1, b), hop):
        x = m[s:s + win] * w
        mag = np.abs(np.fft.rfft(x)) * 2 / w.sum()
        hv = []
        for k in range(1, H + 1):
            fk = k * f0
            if fk > FS / 2 - 200:
                hv.append(0.0); continue
            c = fk / df
            lo, hi = int(max(1, c - 0.25 * f0 / df)), int(c + 0.25 * f0 / df) + 1
            j = lo + int(np.argmax(mag[lo:hi])) if hi > lo else int(round(c))
            hv.append(interp_peak(mag, j))
        # noise: bins between harmonics (0.3..0.7 of spacing)
        rel = (freqs / f0) % 1.0
        between = (rel > 0.3) & (rel < 0.7) & (freqs > 0.5 * f0)
        nb = []
        for f_lo, f_hi in BANDS:
            sel = between & (freqs >= f_lo) & (freqs < f_hi)
            nb.append(float(np.mean(mag[sel] ** 2)) if sel.any() else 1e-14)
        hs.append(hv); ns.append(nb); ts.append((s + win // 2) / FS)
    return np.array(hs), np.array(ns), np.array(ts)


def analyse(m):
    on, hs, he, end, held = segment(m)
    f0 = f0_of(m, hs, he)
    out = {"on": on, "held_start": hs, "held_end": he, "end": end, "held_db": held, "f0": f0,
           "midi": 69 + 12 * math.log2(f0 / 440) if f0 > 0 else 0}
    if f0 <= 0:
        return out
    # held tone
    win = 1 << int(math.ceil(math.log2(max(2048, 6 * FS / f0))))
    hv, nv, _ = harmonics(m, f0, hs, he, win, HOP_S)
    amp_db = 20 * np.log10(np.median(hv, axis=0) + 1e-9)
    out["partials"] = (amp_db - amp_db.max()).tolist()
    hpow_band = []
    hk = np.median(hv, axis=0)
    for f_lo, f_hi in BANDS:
        ks = [k for k in range(1, H + 1) if f_lo <= k * f0 < f_hi]
        hpow_band.append(sum(hk[k - 1] ** 2 for k in ks) / max(1, len(ks)) if ks else 1e-14)
    nmed = np.median(nv, axis=0)
    out["noise"] = [10 * math.log10(max(n, 1e-14) / max(h, 1e-14)) for n, h in zip(nmed, hpow_band)]
    # attack partial timing
    wa = 1 << int(math.ceil(math.log2(max(512, 2.2 * FS / f0))))
    ha, _, ta = harmonics(m, f0, max(0.0, on - 0.03), on + 0.35, wa, HOP_A)
    ref_lvl = 20 * np.log10(np.median(hv, axis=0) + 1e-9)
    att = {}
    for k in ATT_H:
        if k > H or k * f0 > FS / 2 - 200:
            continue
        lv = 20 * np.log10(ha[:, k - 1] + 1e-9)
        hit = np.flatnonzero(lv >= ref_lvl[k - 1] - 6)
        att[f"H{k}"] = round(1000 * (ta[hit[0]] - on), 1) if len(hit) else None
    out["attack"] = att
    # pitch
    c = pitch_track(m, f0, hs, he)
    good = ~np.isnan(c)
    if good.sum() > 30:
        cc = np.interp(np.arange(len(c)), np.flatnonzero(good), c[good])
        k = np.ones(31) / 31
        slow = np.convolve(np.pad(cc, 15, mode="edge"), k, "valid")
        fast = cc - slow
        out["wander_c"] = float(np.std(slow))
        x = fast - fast.mean()
        r = np.correlate(x, x, "full")[len(x) - 1:]
        r = r / (r[0] + 1e-12)
        lo, hi = int(100 / 8), int(100 / 3)       # 3..8 Hz
        if hi < len(r):
            kk = lo + int(np.argmax(r[lo:hi]))
            out["vib_rate"] = 100.0 / kk if r[kk] > 0.3 else 0.0
        out["vib_depth_c"] = float(np.sqrt(2) * np.std(x))
    # shimmer
    e = env_db(m, hop=480, win=960)
    a, b = int(hs * 100), int(he * 100)
    seg = e[a:b]
    if len(seg) > 10:
        t = np.arange(len(seg))
        p = np.polyfit(t, seg, 1)
        out["shimmer_db"] = float(np.std(seg - np.polyval(p, t)))
    # release and tail
    e2 = env_db(m)
    i_end = int(end * FS / HOP_A)
    after = np.flatnonzero(e2[i_end:] < held - 30)
    out["release_ms"] = float(1000 * after[0] * HOP_A / FS) if len(after) else None
    if len(after):
        j = i_end + after[0] + int(0.15 * FS / HOP_A)
        out["tail_db"] = float(e2[j] - held) if j < len(e2) else None
    return out


def distance(r, p):
    """Per-aspect distances; smaller is closer. Each is in its own unit and shown separately."""
    d = {}
    rp, pp = np.array(r["partials"]), np.array(p["partials"])
    n = min(len(rp), len(pp), int((FS / 2 - 200) // max(r["f0"], 1)))
    sel = rp[:n] > -60
    d["partials_db"] = float(np.mean(np.abs(rp[:n][sel] - pp[:n][sel])))
    d["noise_db"] = float(np.mean(np.abs(np.array(r["noise"]) - np.array(p["noise"]))))
    at = [abs(r["attack"][k] - p["attack"][k]) for k in r["attack"]
          if r["attack"].get(k) is not None and p["attack"].get(k) is not None]
    d["attack_ms"] = float(np.mean(at)) if at else None
    for k in ("vib_rate", "vib_depth_c", "wander_c", "shimmer_db", "release_ms", "tail_db"):
        if r.get(k) is not None and p.get(k) is not None:
            d[k] = float(p[k] - r[k])
    return d


def render(binary, inst, midi, vel, expr, dur_on, total, out, sets, room):
    lines = [f"clip {inst} {total:.3f} {out}"]
    lines.append(f"0.0 set room {room}")
    for k, v in sets.items():
        lines.append(f"0.0 set {k} {v}")
    lines.append(f"0.0 cc 11 {int(round(expr * 127))}")
    lines.append(f"0.1 on {midi} {vel}")
    lines.append(f"{0.1 + dur_on:.3f} off {midi}")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(lines) + "\n")
        sp = f.name
    subprocess.run([binary, sp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.unlink(sp)
    return B.load(out).mean(axis=1)


def tilt(p):
    """Brightness of the held tone: partial-number-weighted centroid of the linear partials."""
    a = 10 ** (np.array(p["partials"]) / 20)
    return float((a * np.arange(1, len(a) + 1)).sum() / a.sum())


def match_note(args, ref_path, role):
    m = B.load(ref_path).mean(axis=1)
    r = analyse(m)
    name = os.path.splitext(os.path.basename(ref_path))[0]
    midi = int(round(r["midi"]))
    dur_on = r["end"] - r["on"]
    total = dur_on + 1.2
    best = None
    sets = dict(args.sets)
    if getattr(args, "match_vibrato", False) and r.get("vib_rate", 0) > 0 and r.get("vib_depth_c", 0) > 8:
        sets["vibrato_depth"] = f"{np.clip((r['vib_depth_c'] - 6) / 45, 0, 1):.3f}"
        sets["vibrato_rate"] = f"{np.clip(0.3 + (r['vib_rate'] - 5.0) / 3.5, 0, 1):.3f}"
    for expr in args.levels:
        vel = int(np.clip(30 + 97 * expr, 1, 127))
        tmp = os.path.join(args.out, f"{name}_pms_e{int(expr * 100)}.wav")
        x = render(args.binary, args.instrument, midi, vel, expr, dur_on, total, tmp, sets, args.room)
        p = analyse(x)
        if p.get("f0", 0) <= 0 or "partials" not in p:
            continue
        gap = abs(tilt(p) - tilt(r))
        if best is None or gap < best[0]:
            best = (gap, expr, tmp, x, p)
    if best is None:
        return {"name": name, "role": role, "error": "PMS produced no pitch"}
    _, expr, tmp, x, p = best
    # level match on the held part and write a pair: reference then PMS
    g = 10 ** ((r["held_db"] - p["held_db"]) / 20)
    pair = os.path.join(args.out, f"{name}_pms.wav")
    write_wav(pair, x * g)
    rx = os.path.join(args.out, f"{name}_ref.wav")
    write_wav(rx, m)
    for e in args.levels:
        q = os.path.join(args.out, f"{name}_pms_e{int(e * 100)}.wav")
        if os.path.exists(q):
            os.unlink(q)
    return {"name": name, "role": role, "midi": midi, "expr": expr, "ref": r, "pms": p, "dist": distance(r, p)}


def write_wav(path, x):
    x = np.clip(np.asarray(x, float), -1, 1)
    b = (x * 32767).astype("<i2").tobytes()
    hdr = (b"RIFF" + (36 + len(b)).to_bytes(4, "little") + b"WAVEfmt " + (16).to_bytes(4, "little")
           + (1).to_bytes(2, "little") + (1).to_bytes(2, "little") + FS.to_bytes(4, "little")
           + (FS * 2).to_bytes(4, "little") + (2).to_bytes(2, "little") + (16).to_bytes(2, "little")
           + b"data" + len(b).to_bytes(4, "little"))
    with open(path, "wb") as f:
        f.write(hdr + b)


def summary(rows):
    keys = ["partials_db", "noise_db", "attack_ms", "vib_rate", "vib_depth_c", "wander_c", "shimmer_db",
            "release_ms", "tail_db"]
    out = {}
    for role in ("train", "hold"):
        rs = [r for r in rows if r.get("role") == role and "dist" in r]
        out[role] = {k: round(float(np.mean([abs(r["dist"][k]) for r in rs if r["dist"].get(k) is not None])), 2)
                     for k in keys if any(r["dist"].get(k) is not None for r in rs)}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instrument")
    ap.add_argument("refs", nargs="+")
    ap.add_argument("--out", default="out/note_match")
    ap.add_argument("--binary", default="target/release/pms_bench")
    ap.add_argument("--room", type=float, default=0.0)
    ap.add_argument("--levels", type=float, nargs="+", default=[0.3, 0.45, 0.6, 0.75, 0.9, 1.0])
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--json")
    ap.add_argument("--match-vibrato", action="store_true",
                    help="play the reference's vibrato (brass calibration: depth ~ 6 + 30 x control cents, rate ~ 5 Hz at 0.3)")
    a = ap.parse_args()
    a.sets = dict(s.split("=", 1) for s in a.set)
    os.makedirs(a.out, exist_ok=True)
    rows = []
    for spec in a.refs:
        path, _, role = spec.partition(":")
        rows.append(match_note(a, path, role or "train"))
    for r in rows:
        if "dist" not in r:
            print(r["name"], r.get("error")); continue
        d = r["dist"]
        print(f"{r['role']:5s} {r['name'][:34]:34s} midi {r['midi']:3d} expr {r['expr']:.2f}  "
              + "  ".join(f"{k} {v:+.1f}" if v is not None else f"{k} -" for k, v in d.items()))
    s = summary(rows)
    print(json.dumps(s, indent=1))
    if a.json:
        with open(a.json, "w") as f:
            json.dump({"rows": rows, "summary": s}, f, indent=1, default=float)


if __name__ == "__main__":
    main()
