#!/usr/bin/env python3
"""Phrase-level fault scan for every PMS instrument, no reference needed.

Plays one fixed phrase per instrument through pms_bench and checks what a listener hears between notes:
  wrong     a note whose held pitch sits more than 60 cents from the written one (wrong register, octave)
  settle    ms after a note starts until the pitch stays within 30 cents for 50 ms (legato notes)
  scoop     largest pitch excursion in the first 150 ms of a legato note, cents
  dip       deepest level drop across a legato join against the quieter neighbour, dB (a choke)
  bump      highest level rise across a join over the louder neighbour, dB
  same      dB difference between consecutive repeated notes' first 60 ms (0 = machine gun)
  swell     correlation of level with the CC11 swell (1 = follows the breath / bow)
  drift     pitch range during the swell, cents
  clicks    6.8 kHz / 15 kHz local-crest clicks (uncanny_gate.detect_attack_clicks), audio at -6 dBFS peak
  mute      notes that never sounded (more than 45 dB under the phrase's loudest note)
  dc        mean of the output against its RMS, dB

Phrase (time in s, b = a comfortable note in the instrument's range):
  legato run b b+2 b+4 b+5 b+7 (0.35 s, 25 ms overlap), legato leaps to b+12, b, b+9 (0.5 s),
  four detached b+4 (0.18 on / 0.12 off), a 2 s swell on b+5 with CC11 30 -> 120 -> 30,
  staccato b b+4 b+7 (0.08 on). Percussive families (pianos, plucked, mallets, historic keys, basses,
  world plucked) get the same notes without the overlap.

Usage:
  phrase_faults.py [id ...] [--bin DIR] [--out DIR] [--json OUT] [--keep-wav]
"""
import argparse, json, os, subprocess, sys, tempfile
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B
from uncanny_gate import detect_attack_clicks

FS = 48000
PERC = {"pianos", "plucked", "mallets", "historic_keys", "world_plucked", "basses", "drums"}


def catalog(bindir):
    out = subprocess.run([bindir + "/pms-edu", "list"], capture_output=True, text=True, check=True).stdout
    for l in out.splitlines():
        w = l.split()
        lo, hi = map(int, w[-1].split("-"))
        yield w[1], w[-3], lo, hi


def phrase(inst, fam, lo, hi, path):
    b = int(round(lo + 0.35 * (hi - lo)))
    b = max(lo, min(b, hi - 12))
    leg = 0.0 if fam in PERC else 0.025
    ev, notes = [], []                       # notes: (kind, midi, t_on, t_off)
    t = 0.3
    ev.append((0.0, "cc 11 90"))
    for n in (b, b + 2, b + 4, b + 5, b + 7):
        notes.append(("leg", n, t, t + 0.35 + leg)); t += 0.35
    for n in (b + 12, b, b + 9):
        notes.append(("leg", n, t, t + 0.5 + leg)); t += 0.5
    notes[-1] = ("leg", notes[-1][1], notes[-1][2], notes[-1][2] + 0.5)
    t += 0.4
    for _ in range(4):
        notes.append(("rep", b + 4, t, t + 0.18)); t += 0.30
    t += 0.3
    sw0 = t
    ev.append((t - 0.05, "cc 11 30"))
    notes.append(("swell", b + 5, t, t + 2.0))
    for k in range(1, 40):
        u = k / 40
        ev.append((t + 2.0 * u, f"cc 11 {int(round(30 + 90 * np.sin(np.pi * u)))}"))
    t += 2.3
    ev.append((t - 0.05, "cc 11 100"))
    for n in (b, b + 4, b + 7):
        notes.append(("stac", n, t, t + 0.08)); t += 0.25
    dur = t + 1.5
    for kind, n, a, z in notes:
        ev.append((a, f"on {n} {90 if kind != 'stac' else 100}"))
        ev.append((z, f"off {n}"))
    ev.sort(key=lambda e: (e[0], 0 if e[1].startswith("off") else 1))
    lines = [f"clip {inst} {dur:.2f} {path}"] + [f"{a:.4f} {s}" for a, s in ev]
    return "\n".join(lines), notes, (sw0, sw0 + 2.0)


def load(p):
    return B.load(p)


def rms_db(x, hop=240, win=480):
    c = np.concatenate([[0], np.cumsum(x * x)])
    i = np.arange(0, len(x) - win, hop)
    return 10 * np.log10((c[i + win] - c[i]) / win + 1e-14)


def cents_track(m, midi):
    hz = 440 * 2 ** ((midi - 69) / 12)
    tr, n = B.f0_track(m, hz / 1.6, hz * 1.6, hop=240)
    t = (np.arange(len(tr)) * 240 + n / 2) / FS
    c = 1200 * np.log2(np.maximum(tr[:, 0], 1) / hz)
    return t, c, tr[:, 1]


def analyse(x, notes, sw):
    m = x.mean(1)
    peak = np.max(np.abs(m)) + 1e-12
    res = {"dc": float(20 * np.log10(abs(m.mean()) / (np.sqrt(np.mean(m ** 2)) + 1e-12) + 1e-12))}
    e = rms_db(m)
    te = (np.arange(len(e)) * 240 + 240) / FS
    lev = lambda a, z: float(np.median(e[(te >= a) & (te < z)])) if np.any((te >= a) & (te < z)) else -140.0
    loud = max(lev(a + 0.05, z) for _, _, a, z in notes)
    res["mute"] = [int(n) for k, n, a, z in notes if lev(a + 0.03, max(a + 0.06, z)) < loud - 45]
    wrong, settle, scoop, dips, bumps = [], [], [], [], []
    for i, (k, n, a, z) in enumerate(notes):
        if k == "stac":
            continue
        seg = m[int(a * FS):int(min(z, a + 0.6) * FS) + 4096]
        if len(seg) < 4096 or lev(a + 0.05, z) < loud - 40:
            continue
        t, c, s = cents_track(seg, n)
        ok = (s > 0.5) & (t < z - a)
        hold = ok & (t > min(0.15, 0.5 * (z - a)))
        if np.sum(hold) >= 3:
            med = float(np.median(c[hold]))
            if abs(med) > 60:
                wrong.append((int(n), round(med)))
        if k == "leg" and i > 0:
            good = ok & (np.abs(c) < 30)
            st = None
            for j in range(len(t)):
                if good[j] and np.all(good[j:j + 10]) and j + 10 <= len(t):
                    st = t[j]; break
            if st is not None:
                settle.append(st * 1000)
            early = ok & (t < 0.15)
            if np.any(early):
                scoop.append(float(np.max(np.abs(c[early]))))
            pa, pz = notes[i - 1][2], notes[i - 1][3]
            l0, l1 = lev(pa + 0.1, a - 0.03), lev(a + 0.1, z - 0.03)
            w = (te > a - 0.04) & (te < a + 0.08)
            if np.any(w):
                dips.append(float(e[w].min() - min(l0, l1)))
                bumps.append(float(e[w].max() - max(l0, l1)))
    res["wrong"] = wrong
    res["settle_ms"] = float(np.median(settle)) if settle else None
    res["settle_max_ms"] = float(np.max(settle)) if settle else None
    res["scoop_c"] = float(np.median(scoop)) if scoop else None
    res["dip_db"] = float(min(dips)) if dips else None
    res["bump_db"] = float(max(bumps)) if bumps else None
    reps = [a for k, n, a, z in notes if k == "rep"]
    spec = []
    for a in reps:
        s = m[int(a * FS):int((a + 0.06) * FS)]
        S = np.abs(np.fft.rfft(s * np.hanning(len(s)), 4096))
        bands = np.add.reduceat(S ** 2, np.unique(np.geomspace(4, 2000, 24).astype(int)))
        spec.append(10 * np.log10(bands + 1e-14))
    res["same_db"] = float(np.mean([np.mean(np.abs(spec[j] - spec[j - 1])) for j in range(1, len(spec))])) if len(spec) > 1 else None
    w = (te >= sw[0] + 0.05) & (te < sw[1])
    if np.sum(w) > 10:
        u = (te[w] - sw[0]) / (sw[1] - sw[0])
        res["swell_r"] = float(np.corrcoef(np.sin(np.pi * np.clip(u, 0, 1)), e[w])[0, 1])
        swn = [n for k, n, a, z in notes if k == "swell"][0]
        t, c, s = cents_track(m[int(sw[0] * FS):int(sw[1] * FS)], swn)
        okc = c[(s > 0.6) & (t > 0.2)]
        res["drift_c"] = float(np.percentile(okc, 95) - np.percentile(okc, 5)) if len(okc) > 5 else None
    y = m / peak * 0.5
    ons = [a for _, _, a, _ in notes]
    clk = detect_attack_clicks(y, fs=FS, onset_times_s=ons)
    res["clk68"], res["clk15"] = int(clk["clk68"]), int(clk["clk15"])
    return res


def flags(r, fam):
    f = []
    perc = fam in PERC
    if r["mute"]: f.append(f"mute{r['mute']}")
    if r["wrong"]: f.append("wrong" + "".join(f"[{n}:{c:+d}c]" for n, c in r["wrong"][:3]))
    if r["settle_max_ms"] is not None and r["settle_max_ms"] > 150: f.append(f"slow_settle({r['settle_max_ms']:.0f}ms)")
    if r["dip_db"] is not None and r["dip_db"] < -12: f.append(f"choke({r['dip_db']:.1f}dB)")
    if not perc and r["bump_db"] is not None and r["bump_db"] > 6: f.append(f"bump(+{r['bump_db']:.1f}dB)")
    if r["same_db"] is not None and r["same_db"] < 0.3: f.append(f"machine_gun({r['same_db']:.2f}dB)")
    if not perc and r.get("swell_r") is not None and r["swell_r"] < 0.6: f.append(f"ignores_swell(r={r['swell_r']:.2f})")
    if not perc and r.get("drift_c") is not None and r["drift_c"] > 40: f.append(f"swell_drift({r['drift_c']:.0f}c)")
    if r["clk68"] + r["clk15"] > 0: f.append(f"clicks({r['clk68']}/{r['clk15']})")
    if r["dc"] > -30: f.append(f"dc({r['dc']:.0f}dB)")
    return f


def main():
    P = argparse.ArgumentParser()
    P.add_argument("ids", nargs="*")
    P.add_argument("--bin", default=os.path.join(B.ROOT, "target", "release"))
    P.add_argument("--out", default=None, help="keep phrase WAVs here")
    P.add_argument("--json", default=None)
    a = P.parse_args()
    cat = [c for c in catalog(a.bin) if not a.ids or c[0] in a.ids or c[1] in a.ids]
    out = a.out or tempfile.mkdtemp()
    os.makedirs(out, exist_ok=True)
    scripts, meta = [], {}
    for inst, fam, lo, hi in cat:
        if fam == "drums":
            continue
        p = os.path.join(out, inst + ".wav")
        s, notes, sw = phrase(inst, fam, lo, hi, p)
        scripts.append(s); meta[inst] = (fam, notes, sw, p)
    subprocess.run([a.bin + "/pms_bench"], input="\n".join(scripts), text=True, check=True, capture_output=True)
    results = {}
    print(f"{'instrument':22s} {'settle':>6s} {'scoop':>6s} {'dip':>6s} {'bump':>5s} {'same':>5s} {'swell':>5s} {'drift':>5s}  flags")
    for inst, (fam, notes, sw, p) in meta.items():
        r = analyse(load(p), notes, sw)
        r["family"] = fam
        r["flags"] = flags(r, fam)
        results[inst] = r
        fm = lambda v, f="{:6.0f}": (f.format(v) if v is not None else "     -")
        print(f"{inst:22s} {fm(r['settle_ms'])} {fm(r['scoop_c'])} {fm(r['dip_db'], '{:6.1f}')} {fm(r['bump_db'], '{:5.1f}')}"
              f" {fm(r['same_db'], '{:5.2f}')} {fm(r.get('swell_r'), '{:5.2f}')} {fm(r.get('drift_c'), '{:5.0f}')}  {', '.join(r['flags']) or 'ok'}")
    if a.json:
        json.dump(results, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
