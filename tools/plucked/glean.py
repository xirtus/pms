#!/usr/bin/env python3
"""Learns strings from phrases: every note of every phrase is a measurement of the string that played it.

  glean.py [ID ...] [--rounds N] [--hold REGEX] [--check]

Single-note recordings cover a few pitches; between them a string's overtones do not interpolate, because
each pluck point and each string has its own. In a phrase a partial counts as measured when it rises clearly
at the note's onset and no other note struck near it has a partial within reach. The same window is taken
from our render of the same phrase, so level, ring and playing strength cancel, and what is left is the
correction for that string: level, loss and pitch of each partial. --hold keeps clips out of the fit;
the report then shows how strings learned elsewhere do there.
"""
import json, os, re, subprocess, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import partials as P
B, FS, KINDS = P.B, P.FS, P.KINDS
KT, WIN, Z = 16, .2, 32768


def phrases(i): return [(i, k, c) for k, c in P.man[i].items() if k != "_setup" and c["events"] and (c["kind"] != "note" or re.search("grid|_note_", k))]


solo = lambda k: bool(re.search("grid|_note_", k))


def look(x, t, f0, gone):
    """Per partial: new level, level 0.3 s later (dB), frequency; nan where another note covers it."""
    n = int(WIN * FS); w = np.hanning(n); r = np.full((KT, 4), np.nan)
    def S(t0):
        a = int(t0 * FS); s = x[:, max(a, 0):max(a, 0) + n]; s = np.pad(s, ((0, 0), (0, n - s.shape[1]))); return (np.abs(np.fft.rfft(s * w, Z, axis=1)) ** 2).sum(0) / n
    a, b, c = S(t + .02), S(t - .006 - WIN) if t > WIN else None, S(t + .32)
    for k in range(1, KT + 1):
        f = f0 * k
        if f > 8000: break
        q = slice(int(f * .985 * Z / FS), int(f * (1.012 + 6e-5 * k * k) * Z / FS) + 2); j = q.start + int(np.argmax(a[q])); fr = j * FS / Z
        if 0 < j < len(a) - 1:
            u, v, z = np.log(a[j - 1:j + 2] + 1e-20); fr += .5 * (u - z) / (u - 2 * v + z - 1e-12) * FS / Z
        was = b[max(j - 2, 0):j + 3].max() if b is not None else 0.0
        if min(abs(g - fr) for g in gone[0] + [1e9]) < 4.5 / WIN: continue
        late = np.nan if min(abs(g - fr) for g in gone[1] + [1e9]) < 4.5 / WIN else 10 * np.log10(c[j - 2:j + 3].max() + 1e-12)
        r[k - 1] = 10 * np.log10(max(a[j] - .8 * was, .1 * a[j]) + 1e-12), late, fr, 10 * np.log10(a[j] / (was + 1e-12))
    return r


def hit(x, t):
    """Attack strength, 1 to 6 kHz: what a stroke adds in its first 35 ms, even under ringing strings."""
    a = int(t * FS); w = np.hanning(1680); S = lambda q: (np.abs(np.fft.rfft(x[:, max(q, 0):max(q, 0) + 1680] * w, axis=1)) ** 2).sum(0)[35:210].sum(); u, v = S(a), S(a - 1900); return 10 * np.log10(u + 1e-12) if u > 2 * v else np.nan


EDGES = 1100 * 2 ** (np.arange(0, 7.01, 1) / 2)  # half octaves, 1.1 to 12.4 kHz


def upper(x, t, alone):
    """Half-octave power around 45 and 200 ms after the stroke, less what was ringing before it (dB)."""
    n = int(.055 * FS); w = np.hanning(n); f = np.fft.rfftfreq(n, 1 / FS); ix = np.searchsorted(EDGES, f) - 1
    S = lambda c: (lambda a: np.bincount(ix[ix >= 0], (np.abs(np.fft.rfft(x[:, max(a, 0):max(a, 0) + n] * w, axis=1)) ** 2).sum(0)[ix >= 0], len(EDGES))[:-1])(int((t + c) * FS) - n // 2)
    a, b, z = S(.045), S(.2), S(-.034) if t > .07 else 0.0; z = z + 1e-9; u = np.where(a > 3 * z, 10 * np.log10(np.maximum(a - z, 1e-12)), np.nan); return u, np.where(b > 2 * z, 10 * np.log10(np.maximum(b - z, 1e-12)), np.nan) if alone else u * np.nan


def job(j):
    i, k, c = j; o = f"/tmp/gl_{os.getpid()}.wav"; L = [f"clip {i} {c['dur']} {o} 2026", "0 set humanize 0"] + [" ".join(map(str, e)) for e in c["events"]]
    subprocess.run([P.exe()], input="\n".join(L), text=True, check=True, capture_output=True); y = B.load(o).T.astype(float); os.unlink(o)
    x = B.load(os.path.join(B.REF, c["ref"])).T.astype(float); on = [e for e in c["events"] if e[1] == "on"]; hz = lambda m: 440 * 2 ** ((m - 69) / 12); R = []
    for e in on:
        t, m = e[0], e[2]
        if t + WIN + .05 > min(x.shape[1], y.shape[1]) / FS: continue
        by = lambda a, b: [hz(q[2]) * h for q in on if q is not e and a < q[0] - t < b for h in range(1, 33)]
        al = not any(0 < abs(q[0] - t) < .26 for q in on if q[0] > t) and sum(abs(q[0] - t) < .03 for q in on) == 1; g = (by(-.05, WIN), by(WIN - .01, .5)); A, O = look(x, t, hz(m), g), look(y, t, hz(m), g); ok = A[:, 3] > 6; ok[1:] &= sum(abs(q[0] - t) < WIN for q in on if abs(q[0] - t) > .03) < 4; A[~ok] = np.nan; R.append([k, m, e[3], A, O, t, hit(x, t) - hit(y, t), [(p - q) * (np.nan if any(0.02 < q_[0] - t < .075 for q_ in on) else 1) for p, q in zip(upper(x, t, al), upper(y, t, al))]])
    return i, R


def gather(p, ids):
    D = {i: [] for i in ids}
    for i, R in p.imap_unordered(job, [j for i in ids for j in phrases(i)]): D[i] += R
    return D


def report(D, hold, T0, tag):
    for i, R in D.items():
        R = [r for r in R if not solo(r[0])]; off = np.nanmedian([r[3][:6, 0] - r[4][:6, 0] for r in R]); s, L = {}, {}
        for k, m, v, A, O, *_ in R:
            key = ("held out" if hold and re.search(hold, k) else "fitted") + (", own recording" if str(m) in T0[i] else ""); w = (A[:8, 0] > np.nanmax(A[:, 0]) - 25) if np.isfinite(A[:, 0]).any() else np.zeros(8, bool); s.setdefault(key, []).append(np.abs((A[:8, 0] - O[:8, 0] - np.nanmedian((A - O)[:6, 0])))[w]); L.setdefault(key, []).append(np.abs(np.nanmedian((A - O)[:6, 0]) - off))
        print("%-8s %-17s" % (tag, i), "  ".join("%s: balance %.1f loudness %.1f dB (%d)" % (k, np.nanmean(np.concatenate(v)), np.nanmean(L[k]), np.isfinite(np.concatenate(v)).sum()) for k, v in sorted(s.items())), " makeup %.1f" % off, flush=True)


SLOPE = .21  # dB per velocity step, middle of the range


def strengths(D, T0, off):
    """Splits each note's loudness error between the string (the same every time it is played) and the
    strength of that one stroke. A player's or a script's strengths move smoothly; strings do not."""
    G = {}
    for i, R in D.items():
        E = [(k, t, m, v, np.nanmedian((A - O)[:6, 0]) - off[i] if np.isfinite((A - O)[:6, 0]).sum() > 1 else np.nan) for (k, m, v, A, O, t, *_) in R]; n = len(E); hf = np.array([r[6] for r in R]); hf = hf - np.nanmedian(hf); ev = sorted(range(n), key=lambda q: (E[q][0], E[q][1])); N = sorted({e[2] for e in E if str(e[2]) not in T0[i]}); ix = {m: n + q for q, m in enumerate(N)}; rows, y = [], []
        def add(c, b, w):
            r = np.zeros(n + len(N))
            for a, z in c: r[a] += z * w
            rows.append(r); y.append(b * w)
        for q, (k, t, m, v, d) in enumerate(E):
            if np.isfinite(d): add([(q, SLOPE)] + ([(ix[m], 1.0)] if m in ix else []), np.clip(d, -15, 15), 1 / 1.2)
            if np.isfinite(hf[q]): add([(q, 1.6 * SLOPE)], np.clip(hf[q], -12, 12), 1 / 5.0)
        for m in N: add([(ix[m], 1.0)], 0.0, 1 / 3.0)
        for a, b in zip(ev[:-1], ev[1:]):
            if E[a][0] == E[b][0]: add([(b, 1.0), (a, -1.0)], E[a][3] - E[b][3], 1 / 6.0)
        for q in range(n): add([(q, 1.0)], 84 - E[q][3], 1 / 40.0)
        z = np.linalg.lstsq(np.array(rows), np.array(y), rcond=None)[0]; G[i] = {m: z[ix[m]] for m in N}
        for q, r in enumerate(R): r[5:] = [r[5], float(np.clip(r[2] + .8 * z[q], 12, 127)), r[7]]
    return G


def restrike(D):
    """Writes the strengths into the manifests; notes struck together keep one strength."""
    for fn in sorted(os.listdir(B.MANDIR)):
        fp = os.path.join(B.MANDIR, fn); M = json.load(open(fp)); hit = False
        for i in D:
            if i not in M: continue
            for k in {r[0] for r in D[i]}:
                W = sorted((r[5], r[6]) for r in D[i] if r[0] == k)
                for e in M[i][k]["events"]:
                    if e[1] == "on": z = [v for t, v in W if abs(t - e[0]) < .012] or [min(W, key=lambda w: abs(w[0] - e[0]))[1]]; e[3] = int(round(np.mean(z))); hit = True
            P.man[i] = M[i]
        if hit: json.dump(M, open(fp, "w"), indent=1)




def settle(r, f):
    """Losses a nylon or gut string can have at f: guards strings nobody recorded alone against freak fits."""
    lo, hi = 2 + 6e-3 * f, 25 + .06 * f; r = list(r); r[1] = float(np.clip(r[1] or lo, lo, hi)); r[3] = float(np.clip(r[3], .15, 6)); return r


def treble(T, R, off, make, seen):
    """Overtones above the ones followed one by one: level and loss per half octave."""
    for m in sorted({q[1] for q in R}):
        n = str(m)
        if n not in T: continue
        Q = [q for q in R if q[1] == m]; st = np.array([SLOPE * 2 * (q[6] - q[2]) / .8 if not solo(q[0]) else 0.0 for q in Q]); U = np.array([[a - off - z, b - a] for (a, b), z in ((q[-1], z) for q, z in zip(Q, st))]); f0 = 440 * 2 ** ((m - 69) / 12); rows = T[n]; top = min(96, int(11500 / f0)); k0 = make.get(n, 24 if len(rows) >= 24 else len(rows)); make[n] = k0
        if len(rows) < top and rows[-1][1] == 400.0: rows.pop()
        while len(rows) < top: rows.append([min(rows[-1][0], float(np.median([r[0] for r in rows[-6:]]))) - .3, round(settle([0, 0, 0, 1.0], (len(rows) + 1) * f0)[1], 2), 0.0, 1.0, 0.0, round(float(np.random.default_rng(len(rows) * 131 + m).uniform(-3.1, 3.1)), 3), 0.0, round(rows[-1][7] * ((len(rows) + 1) / len(rows)) ** 2, 2)])
        if rows[-1][1] != 400.0: rows.append([min(r[0] for r in rows[-6:]) - 25.0, 400.0, 0.0, 1.0, 0.0, 0.0, 0.0, rows[-1][7]])
        # stiffness from the overtones that were followed; the rest lie where it puts them
        good = [k for k in range(4, min(k0, len(rows) - 1)) if not (n in seen and str(k) not in seen[n]) and abs(rows[k][7]) < 400]; b = float(np.clip(np.median([rows[k][7] / (k + 1) ** 2 for k in good]), 0, .25)) if good else .05; top_l = float(np.median([rows[k][0] for k in good])) + 12 if good else 0.0
        for k in range(len(rows) - 1):
            if k >= k0 or (n in seen and str(k) not in seen[n]): rows[k][7] = round(b * (k + 1) ** 2, 2); rows[k][0] = min(rows[k][0], top_l)
        at = lambda k: (k + 1) * f0 * 2 ** (rows[k][7] / 1200)
        while len(rows) > 3 and at(len(rows) - 2) > 12000: rows.pop(-2)
        for h in range(len(EDGES) - 1):
            K = [k for k in range(len(rows) - 1) if (k >= k0 or (n in seen and str(k) not in seen[n])) and EDGES[h] <= at(k) < EDGES[h + 1]]; d = U[:, 0, h]; e = U[:, 1, h]; d, e = d[np.isfinite(d)], e[np.isfinite(e)]
            if not K or not len(d): continue
            for k in K:
                rows[k][0] = round(float(np.clip(rows[k][0] + .7 * np.clip(np.median(d), -12, 12), -110, 60)), 2)
                if len(e): f = at(k); rows[k][1] = round(float(np.clip((rows[k][1] or 60.0) - .5 * np.median(e) / .155, 3 + 9e-3 * f, 60 + .08 * f)), 2)
        # overtones nobody followed stay near their neighbours: energy that will not answer is something else
        w = np.array([r[0] for r in rows[:-1]]); sure = np.array([k < k0 and not (n in seen and str(k) not in seen[n]) for k in range(len(w))])
        for k in range(len(w)):
            if sure[k]: continue
            near = w[max(0, k - 8):k + 9]; rows[k][0] = round(float(np.clip(w[k], np.median(near) - 12, np.median(near) + 6)), 2)
        rows[-1][0] = round(rows[-2][0] - 25.0, 2)


def between(T, hm, k):
    """What the engine uses at a pitch that has no entry: same rule as `measured` in src/plucked.rs."""
    N = sorted(T, key=float); v = [float(n) for n in N]; h = next((q for q, a in enumerate(v) if a >= hm), len(v) - 1); l = max(h - 1, 0) if v[h] >= hm else h; x = min(max((hm - v[l]) / (v[h] - v[l]), 0), 1) if h > l else 0.0
    at = lambda n: (T[n][k] + [0.0] * 10)[:10] if k < len(T[n]) else [T[n][-1][0], 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, T[n][-1][7], 0.0, 0.0]
    a, b = at(N[l]), at(N[h]); r = list(a if x < .5 else b); r[0] = a[0] + (b[0] - a[0]) * x; r[1] = float(np.exp(np.log(a[1]) * (1 - x) + np.log(b[1]) * x)) if a[1] > 0 and b[1] > 0 else max(a[1], b[1]); r[7] = a[7] + (b[7] - a[7]) * x
    return r


def main():
    a = sys.argv[1:]; opt = lambda n, d: a[a.index(n) + 1] if n in a else d; ids = [i for i in a if i in KINDS] or KINDS; hold = opt("--hold", ""); T = json.load(open(P.STORE)); SG = os.path.join(P.ROOT, "tools", "plucked", "gleaned.json"); G = json.load(open(SG)) if os.path.exists(SG) else {i: [] for i in KINDS}
    T0 = {i: {n for n in T[i] if n not in G.get(i, [])} for i in KINDS}; gain = .75
    with Pool(4) as p:
        for r in range(int(opt("--rounds", 4)) + 1):
            D = gather(p, ids); report(D, hold, T0, "round %d" % r)
            if "--check" in a or r == int(opt("--rounds", 4)): break
            offs = {i: 0.0 for i in ids}; F = {i: [q for q in D[i] if not solo(q[0])] for i in ids}; strengths(F, T0, offs); restrike(F)
            for i in ids:
                R = [q for q in F[i] if not (hold and re.search(hold, q[0]))]; new = {}
                for m in sorted({q[1] for q in R}):
                    if str(m) in T0[i]: continue
                    Q = [q for q in R if q[1] == m]; E = np.array([q[3] - q[4] - offs[i] - SLOPE * (q[6] - q[2]) / .8 for q in Q]); f0 = 440 * 2 ** ((m - 69) / 12); B0 = G.setdefault("base", {}).setdefault(i, {}); T1 = {n: T[i][n] for n in T0[i]}
                    # what the neighbours with their own recordings suggest: the string may differ, but only so far
                    base = B0.setdefault(str(m), [settle(between(T1, m, k), (k + 1) * f0) for k in range(KT + 4)]); rows = json.loads(json.dumps(T[i].get(str(m), base)))
                    lev = np.array([np.nanmedian(E[:, k, 0]) if np.isfinite(E[:, k, 0]).any() else np.nan for k in range(KT)]); cnt = np.isfinite(E[:, :, 0]).sum(0)
                    if np.isfinite(lev).sum() < 3: continue
                    for k in range(min(KT, len(rows))):
                        if np.isfinite(lev[k]):
                            rows[k][0] = round(float(np.clip(rows[k][0] + gain * np.clip(lev[k], -14, 14), base[k][0] - 16, base[k][0] + 16)), 2); G.setdefault('seen', {}).setdefault(i, {}).setdefault(str(m), {})[str(k)] = 1
                            # ring: how much further the reference fell in the next 0.3 s
                            drop = np.array([(q[3][k, 1] - q[3][k, 0]) - (q[4][k, 1] - q[4][k, 0]) for q in Q]); drop = drop[np.isfinite(drop)]
                            if len(drop) and rows[k][1] > 0: rows[k][1] = round(float(np.clip(rows[k][1] - .5 * np.median(drop) / .3, .5 * base[k][1], 2.2 * base[k][1])), 3)
                            c = np.array([1200 * np.log2(q[3][k, 2] / q[4][k, 2]) for q in Q]); c = c[np.isfinite(c)]
                            if len(c) and abs(np.median(c)) < 25 and (k + 1) * f0 > 350: rows[k][7] = round(float(np.clip(rows[k][7] + .8 * np.median(c), base[k][7] - 12, base[k][7] + 12)), 2)
                    new[str(m)] = rows
                T[i].update(new); one = [q for q in D[i] if solo(q[0])]; treble(T[i], [q for q in R if str(q[1]) not in T0[i]] + one, offs[i], G.setdefault('above', {}).setdefault(i, {}), G.get('seen', {}).get(i, {})); G[i] = sorted(set(G.get(i, [])) | set(new), key=int)
            P.tables(T); json.dump(T, open(P.STORE, "w"), separators=(",", ":")); json.dump(G, open(SG, "w")); subprocess.run(["cargo", "build", "--release", "--quiet", "--bin", "pms_bench"], cwd=P.ROOT, check=True)
    print({i: len(G[i]) for i in ids}, "strings learned from phrases")


if __name__ == "__main__": main()
