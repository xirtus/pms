#!/usr/bin/env python3
"""What a spectrum does not show. Compares a reference with the engine on the parts of a sustained
tone that decide whether it sounds alive, and prints reference | ours.

  anatomy.py [ID|FAMILY ...] [--json F]

  harm    error of each single harmonic, dB (1-6, 7-12, 13-24): regions can be right while neighbours are wrong
  flut    flutter: how much harmonics waver at 2-6, 6-15, 15-40 Hz, dB rms; common = all together
  slow    waver below 2 Hz, dB: too much of it is dizzying
  pitch   the same for pitch, cents
  crest   peak of one averaged cycle against its rms, dB: the phase relations that make "punch"
  pulse   breath and bow noise inside the cycle: how strongly it comes in bursts, 0..1
  tail    the room: decay time (s) after the note, and its level 60 ms after the stop, dB
  rise    how long harmonics 1-3 | 4-8 | 9+ take to reach -6 dB of their level, ms
  slur    in legato phrases: depth of the dip between notes, dB, and the time pitch takes to move, ms
"""
import json, os, subprocess, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B, voice as V
FS = 48000


def track(x, f0):
    """Pitch track every 5 ms by the phase of the first strong harmonic, and complex harmonic amplitudes."""
    n = np.arange(len(x)); S = np.abs(np.fft.rfft(x * np.hanning(len(x)), 1 << 18)); g = np.fft.rfftfreq(1 << 18, 1 / FS); w = (g > f0 * .95) & (g < f0 * 1.05); f0 = g[w][np.argmax(S[w])]
    L = int(round(FS / f0 * max(2, round(.008 * f0)))); hop = 240; z = []
    for k in range(1, int(min(40, 16000 / f0)) + 1):
        y = x * np.exp(-2j * np.pi * k * f0 / FS * n); c = np.concatenate([[0], np.cumsum(y)]); z.append((c[L:] - c[:-L])[::hop] * 2 / L)
    return f0, np.array(z), L


def bandrms(a, lo, hi, fr=200.):
    """rms of rows of a (frames on the last axis) inside a modulation band."""
    a = a - a.mean(-1, keepdims=True); n = a.shape[-1]; A = np.fft.rfft(a * np.hanning(n)) ; f = np.fft.rfftfreq(n, 1 / fr); return np.sqrt(2 * (np.abs(A[..., (f >= lo) & (f < hi)]) ** 2).sum(-1) / (n * n * .375))


def anatomy(a, c, f0):
    m = a[:, int(np.argmax((a ** 2).sum(0)))].astype(float); ev = c["events"]; on = next(e[0] for e in ev if e[1] == "on"); off = next((e[0] for e in ev if e[1] == "off"), c["dur"] - .3); s, e = int((on + .3) * FS), int((off - .05) * FS); r = {}
    if e - s < .5 * FS or np.abs(m[s:e]).max() < 1e-5: return None
    x = m[s:e]; f0, z, L = track(x, f0); A = 20 * np.log10(np.abs(z) + 1e-9); lv = np.median(A, 1); good = lv > lv.max() - 45
    r["lev"] = lv - 10 * np.log10((10 ** (lv / 10)).sum()); gd = np.where(good)[0][:20]; com = np.average(A[gd], axis=0, weights=10 ** (lv[gd] / 20)); ind = A[gd] - com
    B3 = ((2, 6), (6, 15), (15, 40)); r["flut"] = [float(np.median(bandrms(ind, *b))) for b in B3]; r["common"] = [float(bandrms(com, *b)) for b in B3]
    t = np.arange(A.shape[1]); slow = A[gd] - np.array([np.polyval(np.polyfit(t, q, 1), t) for q in A[gd]]); r["slow"] = float(np.median(bandrms(slow, .3, 2)))
    ph = np.unwrap(np.angle(z[int(np.argmax(lv[:4]))])); k0 = int(np.argmax(lv[:4])) + 1; fi = np.diff(ph) * 200 / 2 / np.pi / k0; r["pitch"] = [float(1731 * bandrms(fi[None], *b)[0] / f0) for b in B3]
    th = np.angle(z * np.exp(-1j * np.arange(1, len(z) + 1)[:, None] * np.angle(z[0]))); amp = 10 ** (lv / 20); t = np.arange(512) / 512; mid = np.angle(np.exp(1j * th).mean(1)); cyc = (amp[:, None] * np.cos(2 * np.pi * np.arange(1, len(z) + 1)[:, None] * t + mid[:, None])).sum(0)
    r["crest"] = float(20 * np.log10(np.abs(cyc).max() / np.sqrt((cyc ** 2).mean()))); r["skew"] = float((cyc ** 3).mean() / (cyc ** 2).mean() ** 1.5)
    # harmonics removed -> noise; its energy folded onto the cycle
    n = np.arange(len(x)); X = np.fft.rfft(x); g = np.fft.rfftfreq(len(x), 1 / FS); keep = np.abs(g / f0 - np.round(g / f0)) > .18; keep &= (g > 1500) & (g < 12000); q = np.fft.irfft(X * keep, len(x)); phi = (n * f0 / FS + np.interp(n / 240, np.arange(len(ph)), (ph - ph[0]) / 2 / np.pi / k0)) % 1; p = q * q
    r["pulse"] = float(min(1, 2 * np.abs((p * np.exp(-2j * np.pi * phi)).sum()) / p.sum()))
    y = m[int(off * FS):]; en = np.convolve(y ** 2, np.ones(960) / 960, "same")[::240]
    if len(en) > 60:
        d = 10 * np.log10(en + 1e-13); ref = 10 * np.log10((x ** 2).mean() + 1e-13); d = d - ref; r["t60ms"] = float(d[min(len(d) - 1, 12 + 8)]); i = np.where(d < -12)[0]; j = np.where(d < -42)[0]
        if len(i) and len(j) and j[0] > i[0] + 4: r["rt"] = float(60 / (30 / ((j[0] - i[0]) * .005)))
    h = m[int((on - .02) * FS):int((on + .5) * FS)]
    if len(h) > 12000 and on > .03:
        n = np.arange(len(h)); rr = []
        for ks in ((1, 4), (4, 9), (9, 20)):
            v = []
            for k in range(*ks):
                if k * f0 > 12000 or k > len(lv) or not good[k - 1]: continue
                LL = int(max(FS / f0 * 2, 384)); u = np.concatenate([[0], np.cumsum(h * np.exp(-2j * np.pi * k * f0 / FS * n))]); u = np.abs(u[LL:] - u[:-LL])[::48] * 2 / LL; v.append(np.argmax(u > .5 * 10 ** (lv[k - 1] / 20)) + LL / 2 / 48 - 20)
            rr.append(float(np.median(v)) if v else np.nan)
        r["rise"] = rr
    return r


def slur(a, c):
    """Legato phrases: level dip and pitch travel at each slurred change."""
    m = a.sum(1); ons = [(e[0], e[2]) for e in c["events"] if e[1] == "on"]; offs = {}; D = []; T = []
    e = 10 * np.log10(np.convolve(m ** 2, np.ones(480) / 480, "same")[::48] + 1e-12)
    for (t0, n0), (t1, n1) in zip(ons, ons[1:]):
        i = int(t1 * 1000)
        if i + 160 > len(e) or i < 120: continue
        a0, b0 = np.median(e[i - 100:i - 30]), np.median(e[i + 90:i + 150]); D.append(min(a0, b0) - e[i - 15:i + 90].min())
        f = [440 * 2 ** ((q - 69) / 12) for q in (n0, n1)]; k = np.arange(len(m)); w = 480; lv = []
        s = slice(int((t1 - .06) * FS), int((t1 + .14) * FS))
        for q in f:
            u = 0
            for h in (1, 2, 3): v = np.concatenate([[0], np.cumsum(m[s] * np.exp(-2j * np.pi * h * q / FS * k[s]))]); L = int(max(960, 2 * FS / q)); u = u + np.abs(v[L:] - v[:-L])[::48] ** 2
            lv.append(u)
        n = min(map(len, lv)); lv = [z[:n] for z in lv]; r = lv[1] / (lv[0] + lv[1] + 1e-20); p, q = np.argmax(r > .25), np.argmax(r > .75); T.append(q - p if q > p else 0)
    return dict(dip=float(np.median(D)), travel=float(np.median(T))) if D else None


def job(j):
    i, k, c = j; o = f"/tmp/an_{os.getpid()}.wav"; L = [f"clip {i} {c['dur']} {o} 2026"] + ["0 " + " ".join(map(str, e)) for e in V.man[i].get("_setup", {}).get("events", [])] + [" ".join(map(str, e)) for e in c["events"]]
    subprocess.run([V.exe()], input="\n".join(L), text=True, check=True, capture_output=True); y = B.load(o); os.unlink(o); x = B.load(os.path.join(B.REF, c["ref"]))
    try: return i, k, (slur(x, c), slur(y, c)) if c["kind"] != "note" else tuple(anatomy(q, c, 440 * 2 ** ((c["note"] - 69) / 12)) for q in (x, y))
    except Exception as e: return i, k, (None, None)


def collect(ids):
    J = [(i, k, c) for i in ids for k, c in V.man[i].items() if k != "_setup" and c["events"] and ((c["kind"] == "note" and c.get("note")) or "legato" in k or "phrase" in k) and "cc2" not in k]
    with Pool(4) as p: R = p.map(job, J, 2)
    return {i: [(k, a, b) for q, k, (a, b) in R if q == i and a and b] for i in ids}


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--") and not x.endswith(".json")]; ids = [i for i in V.man if not a or i in a or B.family(i) in a]; R = collect(ids); md = lambda v: np.round(np.nanmedian(np.array(v, float), 0), 1); out = {}
    for i in ids:
        N = [(p, q) for k, p, q in R[i] if "lev" in p]; P = [(p, q) for k, p, q in R[i] if "dip" in p]; o = out[i] = {}
        if N:
            E = []
            for p, q in N: n = min(len(p["lev"]), len(q["lev"])); w = p["lev"][:n] > -45; e = np.where(w, np.abs(p["lev"][:n] - q["lev"][:n]), np.nan); E.append([np.nanmean(e[u:v]) if np.isfinite(e[u:v]).any() else np.nan for u, v in ((0, 6), (6, 12), (12, 24))])
            o["harm"] = md(E).tolist()
            for m in ("flut", "common", "slow", "pitch", "crest", "pulse", "t60ms", "rt", "rise"): o[m] = [md([p[m] for p, q in N if m in p and m in q]).tolist(), md([q[m] for p, q in N if m in p and m in q]).tolist()]
        if P: o["slur"] = [md([[p["dip"], p["travel"]] for p, q in P]).tolist(), md([[q["dip"], q["travel"]] for p, q in P]).tolist()]
        s = "%-16s harm %s" % (i, o.get("harm"))
        for m in ("flut", "common", "slow", "pitch", "crest", "pulse", "rt", "t60ms", "rise", "slur"):
            if m in o: s += f" | {m} {o[m][0]}~{o[m][1]}"
        print(s.replace(", ", " "))
    if "--json" in sys.argv: json.dump(out, open(sys.argv[-1], "w"))


if __name__ == "__main__": main()
