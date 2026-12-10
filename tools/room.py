#!/usr/bin/env python3
"""Hears the room in a set of recordings and sets ours to match.

  room.py ID [ID ...] [--write]

When a string, key or breath stops, what is left is the room. For every note that ends inside its recording
this reads, per octave, how far the sound has dropped 60 to 900 ms later and how alike left and right are;
for notes whose strings ring on, the octaves below the note do the same job. Then it searches the room's six
settings (level, decay, decay of lows and highs, brightness, drift) on the real engine.
"""
import os, sys, json, subprocess, re
import numpy as np
from multiprocessing import Pool
sys.path[:0] = [os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"), os.path.dirname(os.path.abspath(__file__))]
import bench as B, voice as V
FS = 48000; OCT = [125, 250, 500, 1000, 2000, 4000, 8000]; AT = [.04, .08, .14, .22, .32, .45, .6, .8]
LO, HI = np.array([0, .15, .5, .25, -6, .05]), np.array([.6, 3.5, 2.0, 1.2, 6, .9])


def tails(x, on, off, f0, rings):
    """dB per octave band and time after the stop, against the level the note had at its start; left/right likeness."""
    n = x.shape[1]; X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / FS); D = np.full((len(OCT), len(AT)), np.nan); L = np.full(len(OCT), np.nan); t0 = on if rings else off
    tot = 10 * np.log10((x[:, int(on * FS):int((on + .3) * FS)] ** 2).sum(0).mean() + 1e-12)
    for b, c in enumerate(OCT):
        if rings and c * 1.5 > f0: break
        y = np.fft.irfft(X * ((f > c / 1.414) & (f < c * 1.414)), n); e = (y ** 2).sum(0)
        for q, a in enumerate(AT):
            i = int((t0 + a) * FS); m = e[i - 480:i + 480]
            if len(m) == 960: v = 10 * np.log10(m.mean() + 1e-13); D[b, q] = v - tot if v > -103 else np.nan
        s = slice(int((t0 + .12) * FS), int((t0 + .5) * FS)); L[b] = np.corrcoef(y[0, s], y[1, s])[0, 1] if e[s].mean() > 1e-10 else np.nan
    return D, L


def ending(x, t):
    """How a phrase dies away: per octave, 0.6 to 3.4 s after its last stroke, against the phrase's own level."""
    n = x.shape[1]; X = np.fft.rfft(x); f = np.fft.rfftfreq(n, 1 / FS); D = np.full((len(OCT), len(AT)), np.nan); tot = 10 * np.log10((x[:, :int(t * FS)] ** 2).sum(0).mean() + 1e-12)
    for b, c in enumerate(OCT):
        e = (np.fft.irfft(X * ((f > c / 1.414) & (f < c * 1.414)), n) ** 2).sum(0)
        for q in range(len(AT)): i = int((t + .6 + .4 * q) * FS); m = e[i - 2400:i + 2400]; v = 10 * np.log10(m.mean() + 1e-13) if len(m) == 4800 else -200; D[b, q] = v - tot if v > -100 else np.nan
    return D, np.full(len(OCT), np.nan)


def jobs(i):
    J = []
    for k, c in V.man[i].items():
        if k == "_setup" or c["kind"] != "note" or not re.search("grid|_note_|_vel_", k): continue
        on, off = [next(e[0] for e in c["events"] if e[1] == w) for w in ("on", "off")]; m = c["note"]; rings = "harp" in i
        if off + .5 < c["dur"] and (not rings or m >= 72): J.append((i, k, c, on, off, 440 * 2 ** ((m - 69) / 12), rings))
    if "harp" in i: J += [(i, k, c, None, max(e[0] for e in c["events"] if e[1] == "on"), 0, 0) for k, c in V.man[i].items() if k != "_setup" and c["kind"] != "note" and c["events"]]
    return J


def render(i, c, p):
    o = f"/tmp/rm_{os.getpid()}.wav"; L = [f"clip {i} {c['dur']} {o} 2026", "0 set humanize 0"] + ["0 set v.room%d %f" % q for q in enumerate(p)] * (p is not None) + [" ".join(map(str, e)) for e in c["events"]]; subprocess.run([V.exe()], input="\n".join(L), text=True, check=True, capture_output=True); x = B.load(o).T.astype(float); os.unlink(o); return x


def hear(x, j): return ending(x, j[4]) if j[3] is None else tails(x, *j[3:])
def ref(j): return hear(B.load(os.path.join(B.REF, j[2]["ref"])).T.astype(float), j)
def one(a): j, p = a; return hear(render(j[0], j[2], p), j)


def cost(R, O):
    e = []
    for (D, L), (d, l) in zip(R, O): q = np.abs(np.clip(d, -70, 20) - np.clip(D, -70, 20)); e += [np.nanmean(np.minimum(q, 25)), 4 * np.nanmean(np.abs(l - L))]
    return float(np.nanmean(e) * 2)


def main():
    S = json.load(open(V.STORE))
    with Pool(4) as p:
        for i in [a for a in sys.argv[1:] if not a.startswith("--")]:
            J = jobs(i); R = p.map(ref, J); run = lambda X: (lambda O: [cost(R, O[q * len(J):(q + 1) * len(J)]) for q in range(len(X))])(p.map(one, [(j, x) for x in X for j in J], 2))
            dry = p.map(one, [(j, [0, 1, 1, 1, 0, .3]) for j in J]); c0 = cost(R, dry); rng = np.random.default_rng(3); mu = np.array([.12, 1.0, 1.0, .6, 0, .35]); sg = (HI - LO) * .28; best = (c0, np.array([0, 1, 1, 1, 0, .3]))
            for g in range(9):
                X = np.clip(mu + sg * rng.standard_normal((14, 6)), LO, HI); X[0] = mu; f = run(X); o = np.argsort(f); mu = X[o[:4]].mean(0); sg = .75 * np.maximum(X[o[:4]].std(0), .25 * sg)
                if f[o[0]] < best[0]: best = (f[o[0]], X[o[0]])
            print("%-18s %d notes   dry %.2f -> room %.2f   level %.3f, decay %.2f s, lows x%.2f, highs x%.2f, tone %.1f dB, drift %.2f ms" % (i, len(J), c0, best[0], *best[1]), flush=True)
            W = p.map(one, [(j, best[1]) for j in J]); md = lambda Q: np.nanmedian(np.array([q[0] for q in Q]), 0)
            for b, c in enumerate(OCT): print("   %5d Hz  ref %s | dry %s | room %s" % (c, *(" ".join("%4.0f" % v for v in md(Q)[b]) for Q in (R, dry, W))))
            print("   left/right likeness  ref", np.round(np.nanmedian([r[1] for r in R], 0), 2), "ours", np.round(np.nanmedian([r[1] for r in W], 0), 2))
            if "--write" in sys.argv: S.setdefault(i, {})["room"] = [round(float(v), 3) for v in best[1]]
    if "--write" in sys.argv: json.dump(S, open(V.STORE, "w")); V.emit(S)


if __name__ == "__main__": main()
