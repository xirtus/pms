#!/usr/bin/env python3
"""Play a reference note on PMS the way the recorded player played it, then compare the two sounds.

A recording of a single note carries two things: the instrument, and the player's breath and pitch moving
through the note. note_match.py plays PMS with a steady breath, so even a perfect instrument would sound
frozen next to the recording. This tool takes the player's part out of the recording (loudness and pitch,
every 10 ms) and plays PMS with it, as a player with a breath controller would: expression (breath pressure)
and pitch bend follow the recording, and the engine's own vibrato is turned off. It then renders, measures
what came out, and corrects the breath and bend curves a few times until PMS follows the recording.

Everything that is left between the two takes after that is the instrument: tone, breath noise, the way the
partials move with the breath, the attack and the release. Those are measured separately:

  spec_db     log spectrogram (60 bands, 20 ms), mean abs difference over the note, dB. The overall number.
  partials_db held tone, H1..H20 against the loudest, mean abs difference (as note_match)
  noise_db    breath between the harmonics, three bands (as note_match)
  motion_db   how much each of H1..H8 moves over the held part (std of its level, slow trend removed),
              PMS minus recording, mean over the partials. Negative means PMS is stiller than the recording.
  env_db      loudness curve, mean abs difference over the note after the fit, dB (how well the breath fit)
  cents       pitch curve, mean abs difference over the held part (how well the bend fit)

Usage:
  perf_match.py <instrument> <ref.wav>[:train|:hold] ... [--binary PATH] [--out DIR] [--iters N]
                [--set id=value ...] [--json FILE]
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
import note_match as NM  # noqa: E402

FS = B.FS
HOP = 480            # 10 ms control and analysis grid
LEAD = 0.1           # seconds of silence PMS gets before the note


def env(m):
    """Level every 10 ms, each value centred on its frame time."""
    L = NM.env_db(m, hop=HOP, win=960)
    return np.concatenate([L[:1], L[:-1]])


def cents_curve(m, f_nom, t0, t1, n):
    """Pitch every 10 ms against f_nom between t0 and t1, filled outside and over gaps."""
    a, b = int(t0 * FS), int(t1 * FS)
    tr, win = B.f0_track(m[a:b], f_nom / 1.3, f_nom * 1.3, hop=HOP)
    ok = (tr[:, 1] > 0.5) & (tr[:, 0] > 0)
    c = np.full(n, np.nan)
    i0 = a // HOP + int(round(win / 2 / HOP))      # each frame centred on its own time
    for j in range(len(tr)):
        if ok[j] and 0 <= i0 + j < n:
            c[i0 + j] = 1200 * math.log2(tr[j, 0] / f_nom)
    good = np.flatnonzero(~np.isnan(c))
    if len(good) == 0:
        return np.zeros(n), np.zeros(n, bool)
    mask = ~np.isnan(c)
    return np.interp(np.arange(n), good, c[good]), mask


def smooth(x, k):
    if k <= 1:
        return x
    w = np.hanning(k + 2)[1:-1]
    w /= w.sum()
    return np.convolve(np.pad(x, k // 2, mode="edge"), w, "valid")[:len(x)]


def hold_attacks(d_cmd, starts, frames=8, glide=()):
    """A player's breath is already up when the tongue lets the reed or lips go: the level's rise at a
    note's start is the air column building up its oscillation, not the breath. So through each attack
    the breath holds at the value it has just after, and through a slur it glides straight across
    (the dip between two slurred notes is the bore changing, not the player letting go)."""
    d = d_cmd.copy()
    n = len(d)
    for a in starts:
        b = min(n - 1, a + frames)
        d[a:b] = d[b]
    for a, b in glide:
        a, b = max(0, a), min(n - 1, b)
        if b > a + 1:
            d[a:b + 1] = np.linspace(d[a], d[b], b - a + 1)
    return d


def render(binary, inst, midi, vel, t_on, t_off, total, expr, bend, sets, out):
    lines = [f"clip {inst} {total:.3f} {out}", "0.0 set room 0"]
    for k, v in sets.items():
        lines.append(f"0.0 set {k} {v}")
    last_e, last_b = None, None
    for i in range(len(expr)):
        t = i * HOP / FS
        e = float(np.clip(expr[i], 0.0, 1.0))
        b = int(np.clip(round(bend[i]), 0, 16383))
        # note-on sets the breath from the velocity, so the breath is sent again just after it
        if last_e is None or abs(e - last_e) > 0.0015 or (t_on < t <= t_on + 0.03):
            lines.append(f"{t:.3f} set expression {e:.4f}")
            last_e = e
        if b != last_b:
            lines.append(f"{t:.3f} pb {b}")
            last_b = b
        if abs(t - t_on) < HOP / FS / 2:
            lines.append(f"{t_on:.3f} on {midi} {vel}")
        if abs(t - t_off) < HOP / FS / 2:
            lines.append(f"{t_off:.3f} off {midi}")
    # keep events in time order (the bench reads them in order)
    head, ev = lines[:1], lines[1:]
    ev.sort(key=lambda s: float(s.split()[0]))
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(head + ev) + "\n")
        sp = f.name
    subprocess.run([binary, sp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.unlink(sp)
    return B.load(out).mean(axis=1)


def steady(binary, inst, midi, e, dur, sets, out):
    n = int((dur + 1.0) * FS / HOP)
    x = render(binary, inst, midi, int(np.clip(30 + 97 * e, 1, 127)), LEAD, LEAD + dur, dur + 1.0,
               np.full(n, e), np.full(n, 8192), sets, out)
    return x


def melspec(m, n_fft=2048, hop=960, bands=60):
    w = np.hanning(n_fft)
    frames = [np.abs(np.fft.rfft(m[s:s + n_fft] * w)) ** 2 for s in range(0, len(m) - n_fft, hop)]
    S = np.array(frames)
    f = np.fft.rfftfreq(n_fft, 1 / FS)
    edges = np.geomspace(60, 16000, bands + 1)
    M = np.stack([S[:, (f >= lo) & (f < hi)].sum(axis=1) for lo, hi in zip(edges[:-1], edges[1:])], axis=1)
    return 10 * np.log10(M + 1e-12)


def motion(m, f0, t0, t1):
    win = 1 << int(math.ceil(math.log2(max(2048, 4 * FS / f0))))
    hv, _, _ = NM.harmonics(m, f0, t0, t1, win, HOP)
    out = []
    for k in range(min(8, hv.shape[1])):
        if (k + 1) * f0 > FS / 2 - 200:
            break
        d = 20 * np.log10(hv[:, k] + 1e-9)
        if len(d) < 20:
            break
        out.append(float(np.std(d - smooth(d, 31))))
    return out


def match(args, ref_path, role, expr=None):
    m = B.load(ref_path).mean(axis=1)
    r = NM.analyse(m)
    name = os.path.splitext(os.path.basename(ref_path))[0]
    if r.get("f0", 0) <= 0:
        return {"name": name, "role": role, "error": "no pitch in reference"}
    midi = int(round(r["midi"]))
    f_nom = 440 * 2 ** ((midi - 69) / 12)
    # PMS timeline = reference timeline shifted by LEAD - on
    shift = LEAD - r["on"]
    t_on, t_off = LEAD, r["end"] + shift
    total = t_off + 1.0
    n = int(total * FS / HOP)
    L_ref = env(np.concatenate([np.zeros(max(0, int(shift * FS))), m[max(0, int(-shift * FS)):]]))
    L_ref = np.pad(L_ref, (0, max(0, n - len(L_ref))), constant_values=-140)[:n]
    mref = np.concatenate([np.zeros(max(0, int(shift * FS))), m[max(0, int(-shift * FS)):]])
    hs, he = r["held_start"] + shift, r["held_end"] + shift
    C_ref, C_ok = cents_curve(mref, f_nom, t_on + 0.03, t_off, n)
    sets = dict(args.sets)
    for k in ("vibrato_depth", "vibrato_random"):
        sets.setdefault(k, "0")
    os.makedirs(args.out, exist_ok=True)
    tmp = os.path.join(args.out, f"{name}_tmp.wav")

    # 1. expression -> held level and brightness, steady notes
    dur = max(0.6, min(1.5, r["end"] - r["on"]))
    cal, lat = [], []
    for e in args.levels:
        x = steady(args.binary, args.instrument, midi, e, dur, sets, tmp)
        p = NM.analyse(x)
        if p.get("f0", 0) > 0 and "partials" in p:
            cal.append((e, p["held_db"], NM.tilt(p)))
            Lx = env(x)
            lat.append(np.argmax(Lx > p["held_db"] - 20) * HOP / FS - LEAD)
    if len(cal) < 2:
        return {"name": name, "role": role, "error": "PMS produced no pitch"}
    cal = np.array(cal)
    cal[:, 1] = np.maximum.accumulate(cal[:, 1])
    # breath level for the held part: the one whose brightness matches the recording (as note_match)
    if expr is None:
        i_mid = int(np.argmin(np.abs(cal[:, 2] - NM.tilt(r))))
        e_mid = float(cal[i_mid, 0])
    else:
        # the breath the reference was played with is known (a capture with its CC11 written down)
        i_mid = int(np.argmin(np.abs(cal[:, 0] - expr)))
        e_mid = float(expr)
    # start the note so that PMS rises when the recording rises (20 dB under the held level)
    t_rise = np.argmax(L_ref > r["held_db"] - 20) * HOP / FS
    t_on = max(0.02, t_rise - lat[i_mid])
    C_ref, C_ok = cents_curve(mref, f_nom, t_rise + 0.03, t_off, n)
    db_mid = float(np.interp(e_mid, cal[:, 0], cal[:, 1]))

    def e_of_db(d):
        return np.interp(d, cal[:, 1] + np.arange(len(cal)) * 1e-6, cal[:, 0])

    # 2. bend range, measured
    nb = int(2.0 * FS / HOP)
    xb = render(args.binary, args.instrument, midi, 90, LEAD, LEAD + 1.5, 2.0, np.full(nb, e_mid),
                np.full(nb, 8192 + 2048), sets, tmp)
    cb, okb = cents_curve(xb, f_nom, LEAD + 0.5, LEAD + 1.4, nb)
    x0 = steady(args.binary, args.instrument, midi, e_mid, 1.4, sets, tmp)
    c0, ok0 = cents_curve(x0, f_nom, LEAD + 0.5, LEAD + 1.3, nb)
    sel = slice(int((LEAD + 0.6) * FS / HOP), int((LEAD + 1.3) * FS / HOP))
    per_unit = (np.median(cb[sel]) - np.median(c0[sel])) / 2048.0     # cents per bend unit
    if not np.isfinite(per_unit) or abs(per_unit) < 1e-3:
        per_unit = 200.0 / 8192
    rest_c = float(np.median(c0[sel]))

    # 3. initial curves
    # the player's breath moves the level slowly; what flickers faster than about 12 Hz in the
    # recording is its own noise, not the breath, so the target is the level smoothed over ~70 ms
    L_tgt = smooth(L_ref, 7)
    tgt = db_mid + (L_tgt - r["held_db"])
    note = (np.arange(n) * HOP / FS >= t_on) & (np.arange(n) * HOP / FS <= t_off)
    d_cmd = np.where(note, tgt, db_mid)
    c_cmd = np.where(note, smooth(C_ref, 5) - rest_c, 0.0)
    vel = int(np.clip(30 + 97 * e_mid, 1, 127))
    held = (np.arange(n) * HOP / FS >= hs) & (np.arange(n) * HOP / FS <= he)
    fit_zone = (np.arange(n) * HOP / FS >= t_on + 0.06) & (np.arange(n) * HOP / FS <= t_off - 0.02)
    i_on = int(np.argmax(note))
    hist = []
    for it in range(args.iters + 1):
        d_cmd = hold_attacks(d_cmd, [i_on])
        expr = np.where(note, e_of_db(d_cmd), e_of_db(d_cmd[note][0] if note.any() else db_mid))
        bend = 8192 + c_cmd / per_unit
        x = render(args.binary, args.instrument, midi, vel, t_on, t_off, total, expr, bend, sets, tmp)
        L = env(x)
        L = np.pad(L, (0, max(0, n - len(L))), constant_values=-140)[:n]
        g = np.median((L_ref - L)[held])
        C, okp = cents_curve(x, f_nom, t_on + 0.03, t_off, n)
        e_err = float(np.mean(np.abs((L + g - L_ref)[fit_zone])))
        c_err = float(np.mean(np.abs((C - C_ref)[held & C_ok & okp]))) if (held & C_ok & okp).any() else None
        hist.append((round(e_err, 2), None if c_err is None else round(c_err, 1)))
        if it == args.iters:
            break
        # correct the breath in dB of output level, and the bend in cents
        if it == 0:
            # how long the output level takes to follow the breath command, in frames
            a = np.diff(np.where(fit_zone, d_cmd, 0.0)); b = np.diff(np.where(fit_zone, L, 0.0))
            lag = int(np.argmax([np.dot(a[:len(a) - k], b[k:]) for k in range(12)]))
        de = smooth(np.where(fit_zone, (L_tgt - g) - smooth(L, 7), 0.0), 7)
        de = np.concatenate([de[lag:], np.zeros(lag)])
        d_cmd = d_cmd + 0.6 * np.clip(de, -6, 6)
        d_cmd = np.clip(d_cmd, cal[0, 1] - 6, cal[-1, 1])
        dc = smooth(np.where(fit_zone & C_ok & okp, C_ref - C, 0.0), 7)
        c_cmd = c_cmd + 0.8 * np.clip(dc, -50, 50)
    if os.path.exists(tmp):
        os.unlink(tmp)
    # 4. compare
    gain = 10 ** (g / 20)
    xp = x * gain
    k = min(len(xp), len(mref))
    S_r, S_p = melspec(mref[:k]), melspec(xp[:k])
    # what is 70 dB under the loudest band counts as silence on both sides (a recording's own noise
    # floor against a model's digital silence says nothing about the instrument)
    floor = S_r.max() - 70
    S_r, S_p = np.maximum(S_r, floor), np.maximum(S_p, floor)
    fr = (np.arange(len(S_r)) * 960 / FS)
    zone = (fr >= t_on) & (fr <= t_off + 0.25) & (S_r.max(axis=1) > S_r.max() - 50)
    spec = float(np.mean(np.abs(S_r[zone] - S_p[zone]))) if zone.any() else None
    p = NM.analyse(xp)
    d = NM.distance(r, p) if "partials" in p else {}
    mr, mp = motion(mref, r["f0"], hs, he), motion(xp, r["f0"], hs, he)
    j = min(len(mr), len(mp))
    res = {"name": name, "role": role, "midi": midi, "expr": round(e_mid, 3), "iters": hist, "lag_ms": 10 * lag,
           "spec_db": spec, "partials_db": d.get("partials_db"), "noise_db": d.get("noise_db"),
           "motion_db": float(np.mean(np.array(mp[:j]) - np.array(mr[:j]))) if j else None,
           "motion_ref": [round(v, 2) for v in mr], "motion_pms": [round(v, 2) for v in mp],
           "env_db": hist[-1][0], "cents": hist[-1][1], "release_ms": d.get("release_ms"),
           "attack_ms": d.get("attack_ms")}
    NM.write_wav(os.path.join(args.out, f"{name}_ref.wav"), mref[:k])
    NM.write_wav(os.path.join(args.out, f"{name}_pms.wav"), xp[:k])
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instrument")
    ap.add_argument("refs", nargs="+")
    ap.add_argument("--binary", default="target/release/pms_bench")
    ap.add_argument("--out", default="out/perf_match")
    ap.add_argument("--iters", type=int, default=4)
    ap.add_argument("--levels", type=float, nargs="+", default=[0.15, 0.3, 0.45, 0.6, 0.75, 0.9, 1.0])
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--json")
    args = ap.parse_args()
    args.sets = dict(s.split("=", 1) for s in args.set)
    rows = []
    for spec in args.refs:
        parts = spec.split(":")
        path = parts[0]
        role = parts[1] if len(parts) > 1 else "train"
        expr = float(parts[2]) if len(parts) > 2 else None
        res = match(args, path, role, expr)
        rows.append(res)
        if "error" in res:
            print(f"{role:5s} {res['name']:36s} {res['error']}")
            continue
        f = lambda v, w=5, p=1: f"{v:+{w}.{p}f}" if isinstance(v, (int, float)) else " " * (w - 1) + "-"
        print(f"{role:5s} {res['name']:36s} spec {f(res['spec_db'])}  partials {f(res['partials_db'])}  "
              f"noise {f(res['noise_db'])}  motion {f(res['motion_db'], 5, 2)}  env {f(res['env_db'])}  "
              f"cents {f(res['cents'])}  fit {res['iters']}", flush=True)
    for role in ("train", "hold"):
        rr = [x for x in rows if x.get("role") == role and "error" not in x]
        if rr:
            mean = {k: round(float(np.mean([x[k] for x in rr if x.get(k) is not None])), 2)
                    for k in ("spec_db", "partials_db", "noise_db", "motion_db", "env_db", "cents")
                    if any(x.get(k) is not None for x in rr)}
            print(role, json.dumps(mean))
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(rows, fh, indent=1)


if __name__ == "__main__":
    main()
