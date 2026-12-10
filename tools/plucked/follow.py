#!/usr/bin/env python3
"""Follows each overtone of the single-note recordings through time and fits the string to the curve.

  follow.py [ID ...] [--rounds N]     fit the strings
  follow.py [ID ...] --levels         only correct levels, e.g. after --width or a new room
  follow.py [ID ...] --width          then give each overtone its own way to the two microphones

One overtone is isolated by a window of four periods and turned down to 0 Hz. What is left is a slow curve,
and a string with two planes of vibration can only make one kind: two decays with a small pitch difference.
Fitting that curve directly (amplitudes solved exactly, decays and difference searched) does not get lost in
neighbours or noise the way a broadband pole search does. Level and pitch are then corrected on the engine's
own render. Strings without a recording are left to glean.py.
"""
import json, os, subprocess, sys
import numpy as np
from multiprocessing import Pool
from scipy.optimize import least_squares
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import partials as P
B, FS, HOP = P.B, P.FS, 120


def begin(x, note):
    """Onset from the string itself: a nail or a fingertip may click well before the string is let go."""
    s = P.start(x, note); X = np.fft.rfft(x); f = np.fft.rfftfreq(x.shape[1], 1 / FS); f0 = 440 * 2 ** ((note - 69) / 12); e = (np.fft.irfft(X * ((f > .7 * f0) & (f < max(6.5 * f0, 900))), x.shape[1]) ** 2).sum(0); m = int(max(.006, 1.5 / f0) * FS); e = np.convolve(e, np.ones(m) / m, "full")[m - 1:]
    if e[s:s + 480].max() > .03 * e[s:s + 9600].max(): return s
    return s + int(np.argmax(e[s:s + 9600] > .2 * e[s:s + 9600].max()))


def stiff(x, s, f0):
    """Pitch and stiffness from the peaks: f_k = k f (1 + b k^2 / 2), robust to missing ones."""
    n = min(x.shape[1] - s - 480, 24000 if f0 > 60 else 60000); F = (np.abs(np.fft.rfft(x[:, s + 480:s + 480 + n] * np.hanning(n), 1 << 18, axis=1)) ** 2).sum(0); fr = FS / (1 << 18); b = 0.0; f = f0; K, V = [], []
    for k in range(1, 97):
        g = k * f * (1 + b * k * k / 2)
        if g > 10500: break
        w = max(.004 * g, min(.3 * f0, 1.5 / (n / FS) + .002 * g)); a, c = int((g - w) / fr), int((g + w) / fr) + 2; j = a + int(np.argmax(F[a:c])); L = F[j] / (np.median(F[max(0, int((g - .5 * f0) / fr)):int((g + .5 * f0) / fr)]) + 1e-20)
        if a < j < c - 1 and L > 60: K.append(k); V.append(j * fr)
        if len(K) > 2: A = np.array([np.array(K) * 1.0, np.array(K) ** 3 / 2.0]).T; W = 1 / np.array(K); z = np.linalg.lstsq(A * W[:, None], np.array(V) * W, rcond=None)[0]; f, b = z[0], float(np.clip(z[1] / z[0], 0, 4e-3))
    return f, b, dict(zip(K, V))


def curve(x, s, f, f0, hold):
    n = int(min(max(4 / f0, .014), .12) * FS); w = np.hanning(n); w /= w.sum(); m = int((min(hold, 5.0) * FS - n) / HOP); t = np.arange(x.shape[1] - s) / FS
    y = x[:, s:] * np.exp(-2j * np.pi * f * t); m = min(m, (y.shape[1] - n) // HOP); ix = np.arange(m) * HOP; c = np.concatenate([np.zeros((len(y), 1)), np.cumsum(y, 1)], 1) if False else None
    Y = np.fft.fft(y, 1 << 18, axis=1) * np.conj(np.fft.fft(w, 1 << 18)); return (np.fft.ifft(Y, axis=1)[:, ix]) * 2, ix / FS + n / 2 / FS, n


def two(z, t, f, n, quiet):
    """z(t) = A1 exp(-s1 t) + A2 exp((-s2 + i d) t): returns s1, s2, d and the amplitudes at t = 0."""
    z = z[np.argmax((np.abs(z) ** 2).sum(1))]; e = np.abs(z); keep = (t > n / 2 / FS + .004) & (e > 2.5 * quiet[:len(e)]); last = np.argmin(keep[8:]) + 8 if not keep[8:].all() else len(keep); keep[max(last, 24):] = False; keep &= e > 0
    if keep.sum() < 12: return None
    z, t, e = z[keep], t[keep], e[keep]; st = max(1, len(z) // 220); z, t = z[::st], t[::st]; sm = np.convolve(np.pad(np.abs(z), 4, mode="edge"), np.ones(9) / 9, "valid"); w = 1 / (sm + .004 * sm.max()) ** .75; lo, hi = np.log(.22 + 2e-4 * f), np.log(12 + .012 * f); slope = np.clip(-np.polyfit(t, np.log(sm), 1)[0], np.exp(lo) * 1.1, np.exp(hi) * .9); best = None
    def basis(p): return np.array([np.exp((-np.exp(p[0]) + 1j * p[3]) * t), np.exp((-np.exp(p[1]) + 1j * (p[3] + p[2])) * t)]).T
    def amp(p): G = basis(p) * w[:, None]; H = G.conj().T @ G; H += np.eye(2) * 2e-3 * np.trace(H).real / 2; return np.linalg.solve(H, G.conj().T @ (z * w))
    def res(p): A = amp(p); r = (basis(p) @ A - z) * w; return np.r_[r.real, r.imag]
    md = 2 * np.pi * float(np.clip(.008 * f, 1.0, 25)); mf = 2 * np.pi * max(.25, .0015 * f)
    for a, c in ((1, 2.5), (.6, 1.6), (1, 1), (.35, 2), (.3, 6)):
        for d in (0.05, 1, -1, 3, -3):
            p0 = [np.clip(np.log(slope * a), lo + .01, hi - .01), np.clip(np.log(slope * c), lo + .01, hi - .01), np.clip(d * 2 * np.pi, -md * .9, md * .9), 0.0]
            try: r = least_squares(res, p0, bounds=([lo, lo, -md, -mf], [hi, hi, md, mf]), max_nfev=40)
            except Exception: continue
            if best is None or r.cost < best[0]: best = (r.cost, r.x)
    p = best[1]; A = amp(p); err = np.sqrt(2 * best[0] / np.sum(np.abs(z * w) ** 2)); s = np.exp(p[:2]); f1 = p[3] / 2 / np.pi; f2 = f1 + p[2] / 2 / np.pi
    if abs(A[1]) > abs(A[0]): A, s, f1, f2 = A[::-1], s[::-1], f2, f1
    return s[0], s[1], f1, f2, A[0], A[1], err


def measure(x, note, hold, fit=True, at=None):
    s = begin(x, note); f0 = 440 * 2 ** ((note - 69) / 12); f, b, V = stiff(x, s, f0); R = {}
    for k in range(1, 97):
        g = at[k] if at else V.get(k, k * f * (1 + b * k * k / 2))
        if g > 10500 or (at and k + 1 not in at): break
        z, t, n = curve(x, s, g, f0, hold); e = (np.abs(z) ** 2).sum(0); q = (t > n / 2 / FS + .004) & (t < n / 2 / FS + .22); 
        if fit:  # what sits halfway to the next overtones is not this one: below it nothing can be trusted
            u = sum(np.abs(curve(x, s, g + d * f0, f0, hold)[0]).max(0) for d in (-.5, .5)) / 2; u = np.convolve(np.pad(u, 20, mode='edge'), np.ones(41) / 41, 'valid')
        R[k] = [g, 10 * np.log10(e[q].mean() + 1e-13), two(z, t, g, n, u) if fit else None, k in V]
    return R, f, b


def ref(j, fit=True):
    i, note, k, c = j[:4]; fit = fit and len(j) == 4; x = B.load(os.path.join(B.REF, c["ref"])).T.astype(float); on, off = [e[0] for e in c["events"] if e[1] in ("on", "off")][:2]; hold = (c["dur"] - on - .1) if "harp" in i and off - on < .7 else off - on; return (i, note), measure(x, note, hold, fit) + (hold,)


def render(i, m, c):
    o = f"/tmp/fr_{os.getpid()}.wav"; L = [f"clip {i} {c['dur']} {o} 2026", "0 set humanize 0"] + [" ".join(map(str, e)) for e in c["events"]]; subprocess.run([P.exe()], input="\n".join(L), text=True, check=True, capture_output=True); x = B.load(o).T.astype(float); os.unlink(o); return x


def ours(j):
    i, note, k, c, hold, at = j; o = f"/tmp/fo_{os.getpid()}.wav"; L = [f"clip {i} {c['dur']} {o} 2026", "0 set humanize 0"] + [" ".join(map(str, e)) for e in c["events"]]; subprocess.run([P.exe()], input="\n".join(L), text=True, check=True, capture_output=True); x = B.load(o).T.astype(float); os.unlink(o); return (i, note), measure(x, note, hold, False, at)


def sides(j):
    """Left-minus-right over left-plus-right for every overtone, as a complex number."""
    i, note, k, c, hold, at, src = j; x = B.load(os.path.join(B.REF, c["ref"])).T.astype(float) if src else render(i, note, c); s = begin(x, note); f0 = 440 * 2 ** ((note - 69) / 12); R = {}
    for q, g in at.items():
        z, t, n = curve(x, s, g, f0, min(hold, .7)); w = t > n / 2 / FS + .006; m, d = (z[0, w] + z[1, w]) / 2, (z[0, w] - z[1, w]) / 2; R[q] = complex((d * m.conj()).sum() / ((np.abs(m) ** 2).sum() + .02 * (np.abs(d) ** 2).sum() + 1e-18))
    return (i, note), R


def width(p, J, R, T, build):
    """Gives each overtone its own way to the two microphones. The engine's response is found by a small push."""
    at = {q: {k: v[0] for k, v in R[q][0].items()} for q in R}; go = lambda src: dict(p.map(sides, [(*j, R[(j[0], j[1])][3], at[(j[0], j[1])], src) for j in J], 1)); want = go(True)
    def put(f):
        for q in R:
            for k in R[q][0]: T[q[0]][str(q[1])][k - 1][8:] = f(q, k)
        build()
    put(lambda q, k: [0.0, 0.0]); a = go(False); put(lambda q, k: [.1, 0.0]); b = go(False); C = {}
    for q in R:
        for k in R[q][0]:
            h = (b[q][k] - a[q][k]) / .1; c = (want[q][k] - a[q][k]) / h if abs(h) > 1e-4 and R[q][0][k][3] else 0.0; C[q, k] = c / max(1.0, abs(c) * abs(h) / 2.5)
    put(lambda q, k: [round(C[q, k].real, 4), round(C[q, k].imag, 4)] if C[q, k] else [0.0, 0.0]); z = go(False); e = lambda o: np.mean([min(abs(o[q][k] - want[q][k]), 2) for q in R for k in list(R[q][0])[:12]]); print("left/right paths: off by %.2f before, %.2f after" % (e(a), e(z)), flush=True)


def main():
    a = sys.argv[1:]; ids = [i for i in a if i in P.KINDS] or P.KINDS; J = [j for j in P.clips() if j[0] in ids]; n = int(a[a.index("--rounds") + 1]) if "--rounds" in a else 4; keep = "--levels" in a; T = {i: {n: v for n, v in t.items() if keep or any(q[0] == i and q[1] == int(n) for q in P.clips())} if i in ids else t for i, t in json.load(open(P.STORE)).items()}; SURE = {}; SHIFT = {}
    build = lambda: (P.tables(T), json.dump(T, open(P.STORE, "w"), separators=(",", ":")), subprocess.run(["cargo", "build", "--release", "--quiet", "--bin", "pms_bench"], cwd=P.ROOT, check=True))
    with Pool(4) as p:
        if "--width" in a: T = json.load(open(P.STORE)); return width(p, J, dict(p.map(ref, [(*j, 0) for j in J], 1)), T, build)
        only = "--levels" in a; R = dict(p.map(ref, [(*j, 0) for j in J] if only else J, 1)); law = lambda r: 8.686 * r
        for (i, m), (Q, f, b, hold) in R.items() if not only else []:
            old = T[i].get(str(m), []); rows = []; er = []
            cents = lambda g: round(1200 * np.log2(g / (k * 440 * 2 ** ((m - 69) / 12))) - SHIFT.get((i, m), 0.0), 2)
            for k in sorted(Q):
                g, lv, w, sure = Q[k]; o = (old[k - 1] + [0.0] * 8)[:8] if k <= len(old) else [old[-1][0] if old else 0.0, 0, 0, 1.0, 0, 0, 0, 0]
                if w is None: rows.append([o[0], 3 + 12e-3 * g, 0.0, 1.0, 0.0, o[5], 0.0, cents(g)]); continue
                s1, s2, f1, f2, A1, A2, e = w; er.append(e); rows.append([round(o[0], 2), round(law(s1), 3), round(float(min(abs(A2) / abs(A1), 1.0)), 3), round(float(s2 / s1), 3), round(float((f2 - f1) / g * 1e4), 2), o[5] if o[5] else round(float(np.angle(A1)), 3), round(float(np.angle(A2 / A1)), 3), cents(g + f1)])
            if m < 60: rows[0][7] = float(np.clip(rows[0][7], -8, 8)); rows[0][4] = float(np.clip(rows[0][4], -45, 45))  # two slow planes of a low string must not pull its pitch
            rows.append([min(r[0] for r in rows[-6:]) - 25.0, 400.0, 0.0, 1.0, 0.0, 0.0, 0.0, rows[-1][7]]); SURE.setdefault(i, {})[str(m)] = {str(k - 1): 1 for k in Q if Q[k][3] and Q[k][2] is not None}
            T[i][str(m)] = rows; print("%-17s %d  stiffness %.1fe-5, %d overtones, curve error %.0f%%" % (i, m, b * 1e5, len(rows), 100 * np.median(er)), flush=True)
        SG = os.path.join(P.ROOT, "tools", "plucked", "gleaned.json"); G = json.load(open(SG)) if os.path.exists(SG) else {}
        for i in ids if not only else []: G[i] = []; [G.setdefault(q, {}).update({i: v}) for q, v in (("seen", SURE.get(i, {})), ("above", {n: len(T[i][n]) for n in SURE.get(i, {})}), ("base", {}))]
        json.dump(G, open(SG, "w"))  # strings learned from phrases start again from these neighbours
        if only:  # whole-note pitch of the short strings, where the fundamental is what is heard
            def tone(x, s, f0): z = x[:, s + 2400:s + 26400]; S = (np.abs(np.fft.rfft(z * np.hanning(z.shape[1]), 1 << 19, axis=1)) ** 2).sum(0); f = np.fft.rfftfreq(1 << 19, 1 / FS); w = (f > f0 * .96) & (f < f0 * 1.04); return f[w][np.argmax(S[w])]
            for i, m, k, c in J:
                f0 = 440 * 2 ** ((m - 69) / 12); a, b = [tone(x, begin(x, m), f0) for x in (B.load(os.path.join(B.REF, c["ref"])).T.astype(float), render(i, m, c))]; d = 1200 * np.log2(a / b)
                if m >= 70 and abs(d) > .7:
                    print("%s %d pitch %+.1f cents" % (i, m, d))
                    for w in T[i][str(m)]: w[7] = round(w[7] + float(d), 2)
            build()
        for r in range(n + 1):
            O = dict(p.map(ours, [(*j, R[(j[0], j[1])][3], {k: q[0] for k, q in R[(j[0], j[1])][0].items()}) for j in J], 1)); P.tables(T) if r == 0 else None
            if r == 0: subprocess.run(["cargo", "build", "--release", "--quiet", "--bin", "pms_bench"], cwd=P.ROOT, check=True); O = dict(p.map(ours, [(*j, R[(j[0], j[1])][3], {k: q[0] for k, q in R[(j[0], j[1])][0].items()}) for j in J], 1))
            if r == 0 and not only:
                for (i, m), (Q, f, b, _) in R.items():
                    x = render(i, m, next(j[3] for j in J if j[:2] == (i, m))); s = begin(x, m); V = stiff(x, s, 440 * 2 ** ((m - 69) / 12))[2]; d = [1200 * np.log2(V[k] / Q[k][0]) for k in range(1, 9) if k in V and Q[k][3]]; d = float(np.median(d)) if d else 0.0
                    for w in T[i][str(m)]: w[7] = round(w[7] - d, 2)
                    SHIFT[(i, m)] = d
                print("engine tuning taken out, cents:", {k[0][:3] + str(k[1]): round(v, 1) for k, v in SHIFT.items()})
            for i in ids:
                N = [m for q, m in R if q == i]; off = np.median([R[(i, m)][0][k][1] - O[(i, m)][0][k][1] for m in N for k in range(1, 7) if k in R[(i, m)][0] and k in O[(i, m)][0]]); g, c = [], []
                for m in N:
                    for k in R[(i, m)][0]:
                        q, o = R[(i, m)][0][k], O[(i, m)][0].get(k)
                        if not o: continue
                        if not q[3]: continue
                        d = q[1] - o[1]; ct = 0.0; row = T[i][str(m)][k - 1]; g.append(abs(d)); c.append(abs(ct))
                        if r < n: row[0] = round(float(np.clip(row[0] + .8 * np.clip(d, -20, 20), -110, 60)), 2)
                print("round %d %-17s level off %.1f dB, makeup %.1f" % (r, i, np.mean(g), off), flush=True)
            for i in ids if not only else []:  # an overtone too faint to follow takes after the ones around it
                for m in [m for q, m in R if q == i]:
                    L = T[i][str(m)]; ok = [k - 1 for k in R[(i, m)][0] if R[(i, m)][0][k][3] and R[(i, m)][0][k][2] is not None]
                    for k in range(len(L) - 1):
                        near = [L[q][0] for q in ok if abs(q - k) <= 5]
                        if k not in ok: L[k][0] = round((float(np.median(near)) if near else L[max([q for q in ok if q < k] or [0])][0] - 1.0 * (k - max([q for q in ok if q < k] or [0]))) - 4.0, 2)
                    L[-1][0] = round(min(L[-2][0], 0) - 25.0, 2)
            if r < n: P.tables(T); json.dump(T, open(P.STORE, "w"), separators=(",", ":")); subprocess.run(["cargo", "build", "--release", "--quiet", "--bin", "pms_bench"], cwd=P.ROOT, check=True)


if __name__ == "__main__": main()
