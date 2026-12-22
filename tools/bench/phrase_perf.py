#!/usr/bin/env python3
"""Play a recorded phrase on PMS the way the recorded player played it, then compare the two.

The phrase is transcribed from the recording (notes from its pitch track), and the player's breath and
pitch are taken from it every 10 ms: expression (breath pressure) follows the recording's loudness and
pitch bend follows its pitch inside each note. PMS is rendered, measured and the two curves corrected a
few times until PMS follows the recording, as perf_match.py does for single notes. What is left between
the two takes is the instrument: tone, breath, attacks, slurs and releases.

  spec_db   log spectrogram (60 bands, 20 ms), mean abs difference over the phrase, dB
  env_db    loudness curve, mean abs difference while notes sound, dB
  cents     pitch, mean abs difference while notes sound

Usage:
  phrase_perf.py <instrument> <ref.wav> --lo MIDI --hi MIDI [--binary PATH] [--out DIR] [--iters N]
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
import perf_match as P  # noqa: E402

FS, HOP = P.FS, P.HOP


def track(m, lo, hi, n):
    """midi (float) and strength every 10 ms, centred on the frame time."""
    hz = lambda k: 440 * 2 ** ((k - 69) / 12)
    tr, win = B.f0_track(m, hz(lo - 1), hz(hi + 1), hop=HOP)
    off = int(round(win / 2 / HOP))
    mid = np.full(n, np.nan)
    st = np.zeros(n)
    for j in range(len(tr)):
        i = j + off
        if 0 <= i < n and tr[j, 0] > 0:
            mid[i] = 69 + 12 * math.log2(tr[j, 0] / 440)
            st[i] = tr[j, 1]
    return mid, st


def transcribe(mid, st, L, lo, hi, min_frames=8):
    """Notes as (start frame, end frame, midi): voiced, steady stretches of one rounded pitch."""
    voiced = (st > 0.55) & (L > L.max() - 38) & ~np.isnan(mid)
    r = np.where(voiced, np.round(np.nan_to_num(mid, nan=0)), 0).astype(int)
    # a median over 70 ms takes out single-frame octave slips and grace flickers
    k = 3
    rm = r.copy()
    for i in range(len(r)):
        w = r[max(0, i - k):i + k + 1]
        w = w[w > 0]
        rm[i] = int(np.median(w)) if len(w) > k else 0
    notes = []
    i = 0
    while i < len(rm):
        if rm[i] <= 0:
            i += 1
            continue
        j = i
        while j + 1 < len(rm) and rm[j + 1] == rm[i]:
            j += 1
        if lo - 1 <= rm[i] <= hi + 1:
            notes.append([i, j, int(rm[i])])
        i = j + 1
    # a note ends where its sound has fallen 12 dB under its own body (what follows is the room)
    for nt in notes:
        a, b = nt[0], nt[1]
        body = np.median(L[a:b + 1])
        while b > a and L[b] < body - 12:
            b -= 1
        nt[1] = b
    # a stretch too short to be a note (a slur's passing flicker) joins the note after it
    out = []
    for nt in notes:
        if nt[1] - nt[0] + 1 < min_frames:
            continue
        out.append(nt)
    return out


def render_events(binary, inst, total, events, expr, bend, sets, out):
    lines = [f"clip {inst} {total:.3f} {out}", "0.0 set room 0"]
    for k, v in sets.items():
        lines.append(f"0.0 set {k} {v}")
    ev = list(events)
    ons = [t for t, kind, _, _ in events if kind == "on"]
    last_e, last_b = None, None
    for i in range(len(expr)):
        t = i * HOP / FS
        e = float(np.clip(expr[i], 0.0, 1.0))
        b = int(np.clip(round(bend[i]), 0, 16383))
        just_on = any(0 < t - o <= 0.03 for o in ons)
        if last_e is None or abs(e - last_e) > 0.0015 or just_on:
            ev.append((t + 1e-4, "set", e, None))
            last_e = e
        if b != last_b:
            ev.append((t, "pb", b, None))
            last_b = b
    ev.sort(key=lambda x: (x[0], {"off": 0, "pb": 1, "on": 2, "set": 3}[x[1]]))
    for t, kind, a, b in ev:
        if kind == "on":
            lines.append(f"{t:.4f} on {a} {b}")
        elif kind == "off":
            lines.append(f"{t:.4f} off {a}")
        elif kind == "set":
            lines.append(f"{t:.4f} set expression {a:.4f}")
        else:
            lines.append(f"{t:.4f} pb {a}")
    with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
        f.write("\n".join(lines) + "\n")
        sp = f.name
    subprocess.run([binary, sp], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    os.unlink(sp)
    return B.load(out).mean(axis=1)


def phrase(args, ref_path, sets=None):
    sets = dict(args.sets if sets is None else sets)
    for k in ("vibrato_depth", "vibrato_random"):
        sets.setdefault(k, "0")
    m = B.load(ref_path).mean(axis=1)
    lead = int(P.LEAD * FS)
    m = np.concatenate([np.zeros(lead), m])
    total = len(m) / FS + 0.8
    n = int(total * FS / HOP)
    L_ref = P.env(m)
    L_ref = np.pad(L_ref, (0, max(0, n - len(L_ref))), constant_values=-140)[:n]
    mid, st = track(m, args.lo, args.hi, n)
    notes = transcribe(mid, st, L_ref, args.lo, args.hi)
    name = os.path.splitext(os.path.basename(ref_path))[0]
    if not notes:
        return {"name": name, "error": "no notes found"}
    os.makedirs(args.out, exist_ok=True)
    tmp = os.path.join(args.out, f"{name}_tmp.wav")

    # breath -> level, and bend range, on the phrase's middle note
    mref = int(np.median([k for _, _, k in notes]))
    cal = []
    for e in args.levels:
        x = P.steady(args.binary, args.instrument, mref, e, 1.2, sets, tmp)
        p = NM.analyse(x)
        if p.get("f0", 0) > 0:
            cal.append((e, p["held_db"]))
    cal = np.array(cal)
    cal[:, 1] = np.maximum.accumulate(cal[:, 1]) + np.arange(len(cal)) * 1e-6
    e_of_db = lambda d: np.interp(d, cal[:, 1], cal[:, 0])
    nb = int(2.0 * FS / HOP)
    f_nom = 440 * 2 ** ((mref - 69) / 12)
    xb = P.render(args.binary, args.instrument, mref, 90, P.LEAD, P.LEAD + 1.5, 2.0, np.full(nb, 0.6),
                  np.full(nb, 8192 + 2048), sets, tmp)
    x0 = P.render(args.binary, args.instrument, mref, 90, P.LEAD, P.LEAD + 1.5, 2.0, np.full(nb, 0.6),
                  np.full(nb, 8192), sets, tmp)
    cb, _ = P.cents_curve(xb, f_nom, P.LEAD + 0.5, P.LEAD + 1.4, nb)
    c0, _ = P.cents_curve(x0, f_nom, P.LEAD + 0.5, P.LEAD + 1.4, nb)
    sel = slice(int((P.LEAD + 0.6) * FS / HOP), int((P.LEAD + 1.3) * FS / HOP))
    per_unit = (np.median(cb[sel]) - np.median(c0[sel])) / 2048.0
    if not np.isfinite(per_unit) or abs(per_unit) < 1e-3:
        per_unit = 200.0 / 8192

    # events: a note starts on its first frame and ends after its last; a note that follows another
    # within 60 ms is slurred (its key goes down before the last one comes up)
    lat = 0.03
    events = []
    cur = np.zeros(n, int)
    for idx, (a, b, k) in enumerate(notes):
        t_on = max(0.005, a * HOP / FS - lat)
        t_off = (b + 1) * HOP / FS
        nxt = notes[idx + 1] if idx + 1 < len(notes) else None
        slur = nxt is not None and (nxt[0] - b) * HOP / FS < 0.06
        if slur:
            t_off = max(t_off, nxt[0] * HOP / FS - lat + 0.01)
        db_l = L_ref[a:b + 1]
        vel = int(np.clip(30 + 97 * float(e_of_db(np.percentile(db_l, 90) - L_ref.max() + cal[-1, 1])), 1, 127))
        events.append((t_on, "on", k, vel))
        events.append((t_off, "off", k, None))
        cur[a:(nxt[0] if slur else b + 1)] = k
    sounding = cur > 0
    # the target level: the phrase's loudness against its loudest moment, placed on PMS's scale
    top = cal[-1, 1] - args.headroom
    L_tgt = P.smooth(L_ref, 7)          # the breath moves slowly; faster flicker is the recording's own noise
    tgt = top + (L_tgt - np.percentile(L_ref[sounding], 98))
    d_cmd = np.where(sounding, tgt, cal[0, 1])
    f_cur = np.where(cur > 0, 440 * 2 ** ((cur - 69) / 12), 1.0)
    c_ref = np.where(sounding & ~np.isnan(mid), 100 * (np.nan_to_num(mid) - cur), 0.0)
    ok_ref = sounding & (st > 0.55) & ~np.isnan(mid)
    # bend holds through each note; outside notes it stays where it was
    c_cmd = P.smooth(c_ref, 5)
    fit_zone = sounding.copy()
    for a, b, k in notes:
        fit_zone[a:min(n, a + 4)] = False                  # the first 40 ms are the attack's
    starts, glide = [], []
    for idx, (a, b, k) in enumerate(notes):
        prev = notes[idx - 1] if idx else None
        if prev is not None and (a - prev[1]) * HOP / FS < 0.06:
            glide.append((prev[1] - 2, a + 4))        # slurred into: the breath carries across
        else:
            starts.append(a)
    hist = []
    for it in range(args.iters + 1):
        d_cmd = P.hold_attacks(d_cmd, starts, glide=glide)
        expr = e_of_db(d_cmd)
        bend = 8192 + np.clip(c_cmd, -150, 150) / per_unit
        x = render_events(args.binary, args.instrument, total, events, expr, bend, sets, tmp)
        L = P.env(x)
        L = np.pad(L, (0, max(0, n - len(L))), constant_values=-140)[:n]
        g = np.median((L_ref - L)[fit_zone]) if fit_zone.any() else 0.0
        mp, stp = track(x, args.lo, args.hi, n)
        okp = ok_ref & (stp > 0.55) & ~np.isnan(mp)
        c_p = np.where(okp, 100 * (np.nan_to_num(mp) - cur), 0.0)
        e_err = float(np.mean(np.abs((L + g - L_ref)[fit_zone])))
        c_err = float(np.mean(np.abs((c_p - c_ref)[okp]))) if okp.any() else None
        hist.append((round(e_err, 2), None if c_err is None else round(c_err, 1)))
        if it == args.iters:
            break
        if it == 0:
            a_ = np.diff(np.where(fit_zone, d_cmd, 0.0)); b_ = np.diff(np.where(fit_zone, L, 0.0))
            lag = int(np.argmax([np.dot(a_[:len(a_) - k], b_[k:]) for k in range(12)]))
        de = P.smooth(np.where(fit_zone, (L_tgt - g) - P.smooth(L, 7), 0.0), 7)
        de = np.concatenate([de[lag:], np.zeros(lag)])
        d_cmd = np.clip(d_cmd + 0.6 * np.clip(de, -6, 6), cal[0, 1] - 6, cal[-1, 1])
        dc = P.smooth(np.where(okp & fit_zone, c_ref - c_p, 0.0), 7)
        c_cmd = c_cmd + 0.7 * np.clip(dc, -50, 50)
    if os.path.exists(tmp):
        os.unlink(tmp)
    xp = x * 10 ** (g / 20)
    k = min(len(xp), len(m))
    S_r, S_p = P.melspec(m[:k]), P.melspec(xp[:k])
    floor = S_r.max() - 70
    S_r, S_p = np.maximum(S_r, floor), np.maximum(S_p, floor)
    fr = np.arange(len(S_r)) * 960 / FS
    act = np.interp(fr, np.arange(n) * HOP / FS, sounding.astype(float)) > 0.5
    spec = float(np.mean(np.abs(S_r[act] - S_p[act]))) if act.any() else None
    NM.write_wav(os.path.join(args.out, f"{name}_ref.wav"), m[lead:k])
    NM.write_wav(os.path.join(args.out, f"{name}_pms.wav"), xp[lead:k])
    return {"name": name, "notes": len(notes), "spec_db": spec, "env_db": hist[-1][0], "cents": hist[-1][1],
            "iters": hist, "gain_db": round(float(g), 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instrument")
    ap.add_argument("refs", nargs="+")
    ap.add_argument("--lo", type=int, required=True)
    ap.add_argument("--hi", type=int, required=True)
    ap.add_argument("--binary", default="target/release/pms_bench")
    ap.add_argument("--out", default="out/phrase_perf")
    ap.add_argument("--iters", type=int, default=4)
    ap.add_argument("--headroom", type=float, default=3.0)
    ap.add_argument("--levels", type=float, nargs="+", default=[0.1, 0.25, 0.4, 0.55, 0.7, 0.85, 1.0])
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--json")
    args = ap.parse_args()
    args.sets = dict(s.split("=", 1) for s in args.set)
    rows = []
    for r in args.refs:
        res = phrase(args, r)
        rows.append(res)
        print(json.dumps({k: v for k, v in res.items() if k != "iters"}), "fit", res.get("iters"), flush=True)
    if args.json:
        with open(args.json, "w") as fh:
            json.dump(rows, fh, indent=1)


if __name__ == "__main__":
    main()
