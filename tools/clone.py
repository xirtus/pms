#!/usr/bin/env python3
"""Reference in, physical model out: measures what separates an engine from its reference recordings
and corrects it, stage by stage, keeping a change only if the sound gets closer.

  clone.py report ID|FAMILY ...           what is different, in plain numbers (anatomy + balance)
  clone.py harm   ID|FAMILY ... [--hold]  level of every single harmonic, per note and dynamic
  clone.py onset  ID|FAMILY ...           how fast each part of the spectrum speaks
  clone.py stop   ID|FAMILY ...           how fast a note ends
  clone.py player ID|FAMILY ...           evolution search (CMA-ES) over air, sway, room, attack, slur
  clone.py prune  ID|FAMILY ...           drop every setting that does not earn its place
  clone.py strings ID ...                 plucked: overtones, stereo paths, room, strings hidden in phrases
  clone.py phrase ID|FAMILY ...           whole phrases: distance, octave balance, waver, width (judge only)
  clone.py peaks  ID|FAMILY ...           7-band Studio EQ diff, formant peaks (Hz, dB, Q), HNR & inharmonicity B
  clone.py onboard WAV_DIR [--name ID]    zero-guesswork acoustic blueprint + Rust BodyMode scaffold for new instruments
  clone.py auto   ID|FAMILY ...           everything in order, with before/after scores and rollback

The engine itself is the thing being optimised: no differentiable copy of it exists, so nothing can
drift between the fitted model and the shipped one, and recursion cannot blow up a gradient.
--hold keeps a quarter of the notes out of the fit, to check that the correction generalises.
"""
import copy, json, os, subprocess, sys, time
import numpy as np
from multiprocessing import Pool
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..")); sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))
import bench as B, voice as V, anatomy as A
KH = 32; FAM = B.family
# controls the player search may move: id -> (low, high)
MOVES = {"reeds": dict(room=(.2, 1), room_size=(.4, 1), tongue=(.1, 1), portamento=(0, .6), pad_noise=(0, 1)),
         "brass": dict(room=(.2, 1), room_size=(.4, 1), tongue=(.1, 1), legato=(0, 1), brassiness=(.2, .8)),
         "strings": dict(room=(.2, 1), room_size=(.2, 1), attack=(.1, 1), portamento_time=(0, .8), bow_unsteady=(0, .6)),
         "flutes": dict(room=(.2, 1), room_size=(.3, 1))}
AIR = {"v.air": (0, .6), "v.sway": (0, .4), "v.reach": (.02, .5), "v.rate": (2.5, 9)}


def build():
    r = subprocess.run(["cargo", "build", "--release"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-1500:])


def render(i, c, sets=()):
    o = f"/tmp/cl_{os.getpid()}.wav"; su = V.man[i].get("_setup", {}).get("events", [])
    L = [f"clip {i} {c['dur']} {o} 2026"] + [f"0 set {k} {v}" for k, v in sets] + ["0 " + " ".join(map(str, e)) for e in su] + [" ".join(map(str, e)) for e in c["events"]]
    subprocess.run([V.exe()], input="\n".join(L), text=True, check=True, capture_output=True); y = B.load(o); os.unlink(o); return y


def ref(i, c): return B.load(os.path.join(B.REF, c["ref"]))
def notes_of(i, hold=False):
    cs = {k: c for k, c in V.man[i].items() if k != "_setup" and c["events"]}; ho = B.held_out(i, cs) if hold else set()
    return [(i, k, c) for k, c in cs.items() if c["kind"] == "note" and c.get("note") and k not in ho]


# ---- single harmonics --------------------------------------------------------------------------
def _levels(j):
    i, k, c = j; f0 = 440 * 2 ** ((c["note"] - 69) / 12); out = []
    for a in (ref(i, c), render(i, c)):
        try:
            ev = c["events"]; on = next(e[0] for e in ev if e[1] == "on"); off = next((e[0] for e in ev if e[1] == "off"), c["dur"] - .3); s, e = int((on + .3) * B.FS), int((off - .05) * B.FS); P = 0
            for ch in range(a.shape[1]): _, z, L = A.track(a[s:e, ch].astype(float), f0); P = P + (np.abs(z) ** 2).mean(1)
            out.append(10 * np.log10(P + 1e-14))
        except Exception: return i, k, None, None
    return i, k, *out


def harm(ids, hold=False, rate=.8):
    T = json.load(open(V.STORE)); J = [j for i in ids for j in notes_of(i, hold)]
    with Pool(4) as p: R = p.map(_levels, J, 2)
    for i in ids:
        v = T.setdefault(i, {"gain": [0.0] * 13}); D = []; mid = v.get("mid", 96.0)
        for (q, k, c), (_, _, a, b) in zip(J, R):
            if q != i or a is None: continue
            n = min(len(a), len(b), KH); a, b = a[:n], b[:n]; w = (a > a.max() - 50) | (b > a.max() - 45); off = np.median((b - a)[a > a.max() - 20]); d = np.where(w, np.clip(b - a - off, -15, 15), np.nan); D.append((c["note"], V.xpr(c) if V.xpr(c) is not None else mid, np.concatenate([d, np.full(KH - n, np.nan)])))
        if not D: continue
        tab = {int(n): np.array(g) for n, g in v.get("harm", [])}; near = lambda x: abs(x - mid) < 12
        for n in sorted({n for n, x, _ in D if near(x)}):
            d = np.nanmean([q for m, x, q in D if m == n and near(x)], 0); g = tab.get(n, np.zeros(KH)); g = np.where(np.isfinite(d), np.clip(g - rate * np.nan_to_num(d), -18, 15), g)
            last = np.where(np.isfinite(d))[0]; last = last[-1] if len(last) else 0; g[last + 1:] = np.clip(g[last], -18, 0) if last + 1 < KH else g[last + 1:]; tab[n] = g
        for side, test in (("harm_soft", lambda x: x <= mid - 12), ("harm_loud", lambda x: x >= mid + 12)):
            num = np.zeros(KH); den = np.zeros(KH); g = np.array(v.get(side, [0.0] * KH))
            for n, x, q in D:
                if not test(x) or n not in tab: continue
                w = (mid - x) / max(mid - 30, 10) if side == "harm_soft" else (x - mid) / max(127 - mid, 10); k = np.isfinite(q); num[k] += (w * q)[k]; den[k] += w * w
            v[side] = [round(float(np.clip(x - rate * a / (b + .15), -14, 14)), 2) if b > 0 else 0.0 for x, a, b in zip(g, num, den)]
        v["harm"] = [[n, [round(float(x), 2) for x in g]] for n, g in sorted(tab.items())]
        print("%-20s single harmonics off by %.1f dB before this step" % (i, np.nanmean(np.abs([d for n, x, d in D]))))
    V.emit(T)


# ---- onset -------------------------------------------------------------------------------------
T_K = (0.0, .025, .055, .11)
def _onset(j):
    """Both takes are lined up at the instant they speak (-10 dB), so breath before the tongue does not shift them."""
    i, k, c = j; on = next(e[0] for e in c["events"] if e[1] == "on"); off = next((e[0] for e in c["events"] if e[1] == "off"), c["dur"]); E = []; lag = 0
    if off - on < .6: return i, None, None
    for a in (ref(i, c), render(i, c)):
        x = a[max(0, int((on - .03) * B.FS)):int((on + .75) * B.FS)].T.astype(float); X = np.fft.rfft(x); f = np.fft.rfftfreq(x.shape[1], 1 / B.FS); e = []; w = max(384, int(1.5 * B.FS / (440 * 2 ** ((c["note"] - 69) / 12))))
        for lo, hi in ((50, 700), (700, 2600), (2600, 14000)): y = np.fft.irfft(X * ((f >= lo) & (f < hi)), x.shape[1]); e.append(np.convolve((y ** 2).sum(0), np.ones(w) / w, "same")[::48])
        e = np.array(e); t = e.sum(0); m = np.median(t[350:]); s = int(np.argmax(t > .1 * m)); lag = s / 1000 - .03; e = 10 * np.log10(e + 1e-13) - 10 * np.log10(np.median(e[:, 350:], 1) + 1e-13)[:, None]; E.append(np.array([[np.mean(e[b, s + int(q * 1000):s + int(q * 1000) + 12]) for q in T_K] for b in range(3)]))
    return i, np.clip(E[0] - E[1], -14, 14), lag


def onset(ids, rate=.8):
    T = json.load(open(V.STORE)); J = [j for i in ids for j in notes_of(i)]
    with Pool(4) as p: R = p.map(_onset, J, 2)
    for i in ids:
        d = [(x, l) for q, x, l in R if q == i and x is not None]
        if not d: continue
        v = T.setdefault(i, {"gain": [0.0] * 13}); g = np.array(v.get("onset", [[0.0] * 4] * 3)); m = np.median([x for x, _ in d], 0); v["speaks"] = round(float(np.clip(np.median([l for _, l in d]), 0, .2)), 4) if "speaks" not in v else v["speaks"]; v["onset"] = np.round(np.clip(g + rate * m, -8, 9), 2).tolist(); print("%-20s onset off by %.1f dB, speaks after %.0f ms" % (i, np.mean(np.abs(m)), 1000 * v["speaks"]), np.round(m[:, :], 0).tolist())
    V.emit(T)


# ---- release -----------------------------------------------------------------------------------
S_K = (0.0, .015, .03, .05, .08, .12, .18, .26)
def _stop(j):
    i, k, c = j; off = next((e[0] for e in c["events"] if e[1] == "off"), None); on = next(e[0] for e in c["events"] if e[1] == "on"); E = []
    if off is None or off - on < .45 or off + .4 > c["dur"]: return i, None
    for a in (ref(i, c), render(i, c)):
        e = 10 * np.log10(np.convolve((a ** 2).sum(1), np.ones(480) / 480, "same")[::48] + 1e-13); o = int(off * 1000); E.append([np.mean(e[o + int(1000 * t) - 4:o + int(1000 * t) + 5]) - np.median(e[o - 250:o - 60]) for t in S_K])
    return i, np.clip(np.array(E[0]) - np.array(E[1]), -18, 10)


def stop(ids, rate=.85):
    T = json.load(open(V.STORE)); J = [j for i in ids for j in notes_of(i)]
    with Pool(4) as p: R = p.map(_stop, J, 2)
    for i in ids:
        d = [x for q, x in R if q == i and x is not None]
        if not d: continue
        v = T.setdefault(i, {"gain": [0.0] * 13}); m = np.median(d, 0); v["stop"] = np.round(np.clip(np.array(v.get("stop", [0.0] * 8)) + rate * m, -18, 6), 2).tolist(); print("%-20s release off by %.1f dB" % (i, np.mean(np.abs(m))))
    V.emit(T)


# ---- player and room ---------------------------------------------------------------------------
W = dict(flut=2.0, common=2.0, slow=1.5, pitch=.8, crest=.5, rt=1.2, t60ms=.12, rise=.03, slur=.06)
def loss(r):
    """Distance between two anatomies (reference, ours)."""
    s = 0.0
    for p, q in r:
        for m, w in W.items():
            if m == "slur":
                if "dip" in p: s += .12 * abs(p["dip"] - q["dip"]) + .02 * min(40, abs(p["travel"] - q["travel"]))
            elif m in p and m in q:
                a, b = np.nan_to_num(np.array(p[m], float)), np.nan_to_num(np.array(q[m], float)); s += w * np.mean(np.minimum(np.abs(a - b), 40))
    return s / max(1, len(r))


def _eval(j):
    i, c, p, sets = j
    try:
        y = render(i, c, sets); q = A.slur(y, c) if c["kind"] != "note" else A.anatomy(y, c, 440 * 2 ** ((c["note"] - 69) / 12)); return (p, q) if q else None
    except Exception: return None


def cma(f, x0, sigma, gens, pop):
    """Plain CMA-ES on the unit cube; f takes a list of points."""
    n = len(x0); m = np.array(x0, float); C = np.eye(n); pc = np.zeros(n); ps = np.zeros(n); mu = pop // 2; w = np.log(mu + .5) - np.log(np.arange(1, mu + 1)); w /= w.sum(); me = 1 / (w ** 2).sum(); rng = np.random.default_rng(1)
    cs = (me + 2) / (n + me + 5); ds = 1 + cs + 2 * max(0, np.sqrt((me - 1) / (n + 1)) - 1); cc = (4 + me / n) / (n + 4 + 2 * me / n); c1 = 2 / ((n + 1.3) ** 2 + me); cm = min(1 - c1, 2 * (me - 2 + 1 / me) / ((n + 2) ** 2 + me)); chi = np.sqrt(n) * (1 - 1 / (4 * n) + 1 / (21 * n * n)); best = (f([m])[0], m.copy())
    first = best[0]
    for g in range(gens):
        D, Bm = np.linalg.eigh(C); D = np.sqrt(np.maximum(D, 1e-12)); Z = rng.standard_normal((pop, n)); X = np.clip(m + sigma * (Z * D) @ Bm.T, 0, 1); F = f(list(X)); o = np.argsort(F)
        if F[o[0]] < best[0]: best = (F[o[0]], X[o[0]].copy())
        old = m.copy(); m = w @ X[o[:mu]]; y = (m - old) / sigma; ps = (1 - cs) * ps + np.sqrt(cs * (2 - cs) * me) * (Bm @ ((Bm.T @ y) / D)); h = np.linalg.norm(ps) < 1.5 * chi; pc = (1 - cc) * pc + h * np.sqrt(cc * (2 - cc) * me) * y
        Y = (X[o[:mu]] - old) / sigma; C = (1 - c1 - cm) * C + c1 * np.outer(pc, pc) + cm * (Y.T * w) @ Y; sigma *= np.exp(cs / ds * (np.linalg.norm(ps) / chi - 1)); sigma = float(np.clip(sigma, .02, .5))
    return best, first


def player(ids, gens=7, pop=10, budget=140):
    t0 = time.time(); T = json.load(open(V.STORE))
    for i in ids:
        if time.time() - t0 > budget: print("time is up, left:", *ids[ids.index(i):]); break
        N = notes_of(i); N = [N[k] for k in np.linspace(0, len(N) - 1, min(5, len(N))).astype(int)]; P = [(i, k, c) for k, c in V.man[i].items() if "legato" in k and c["kind"] != "note"][:1]; S = []
        for _, k, c in N + P:
            x = ref(i, c); p = A.slur(x, c) if c["kind"] != "note" else A.anatomy(x, c, 440 * 2 ** ((c["note"] - 69) / 12))
            if p: S.append((c, p))
        if not S: continue
        mv = {**AIR, **MOVES.get(FAM(i), {})}; K = list(mv); v = T.setdefault(i, {"gain": [0.0] * 13}); st = v.get("set", {}); sw = v.get("sway", [0, 0, 0]); have = {"v.air": v.get("air", 0) or .2, "v.sway": sw[0] or .15, "v.reach": sw[1] or .3, "v.rate": sw[2] or 3.0}
        ctl = {l.split()[2] if l.split()[1] == "-" or l.split()[1].isdigit() else "": l for l in subprocess.run([os.path.join(os.path.dirname(V.exe()), "pms-edu"), "controls", i], capture_output=True, text=True).stdout.splitlines() if len(l.split()) > 3}
        K = [k for k in K if k in AIR or k in ctl or k[0] == "_"]; x23 = {"oboe": 35, "bassoon": 60, "contrabassoon": 12}.get(i, 95 if "clarinet" in i else 10); cur = lambda k: have[k] if k in AIR else st.get(k, x23) if k[0] == "_" else st.get(k, next(float(z) for z in ctl[k].split() if z.replace(".", "", 1).isdigit() and "." in z))
        x0 = [np.clip((cur(k) - mv[k][0]) / (mv[k][1] - mv[k][0]), 0, 1) for k in K]; un = lambda x: [(k, round(mv[k][0] + float(z) * (mv[k][1] - mv[k][0]), 4)) for k, z in zip(K, x)]
        with Pool(4) as pool:
            def f(X):
                r = pool.map(_eval, [(i, c, p, un(x)) for x in X for c, p in S], 1); n = len(S); return [loss([z for z in r[q * n:q * n + n] if z]) + 5 * sum(z is None for z in r[q * n:q * n + n]) + .15 * float(np.sum((np.array(x)[4:] - np.array(x0)[4:]) ** 2)) for q, x in enumerate(X)]
            (b, x), a = cma(f, x0, .25, gens, pop)
        z = dict(un(x)); v["air"] = z["v.air"]; v["sway"] = [z["v.sway"], z["v.reach"], z["v.rate"]]; v["set"] = {**st, **{k: q for k, q in z.items() if k not in AIR}}; V.emit(T); print("%-20s distance %.2f -> %.2f " % (i, a, b), " ".join(f"{k}={q:.2f}" for k, q in z.items()), flush=True)


GROUPS = [("room", "room_size"), ("tongue", "attack"), ("portamento", "portamento_time", "legato"), ("pad_noise",), ("brassiness",), ("bow_unsteady",)]
def prune(ids):
    """Puts each group of settings back to the engine's own default and keeps the default wherever it scores as well."""
    T = json.load(open(V.STORE)); key = ("spec", "atk", "env", "perf", "level"); tot = lambda R, i: np.mean([R[i]["summary"][m] for m in key if isinstance(R[i]["summary"].get(m), (int, float))]); binp = os.path.join(os.path.dirname(V.exe()), "pms_bench")
    D = {}
    for i in ids:
        for l in subprocess.run([os.path.join(os.path.dirname(V.exe()), "pms-edu"), "controls", i], capture_output=True, text=True).stdout.splitlines():
            for z in l.split()[3:]:
                if z.replace(".", "", 1).isdigit() and "." in z: D[(i, l.split()[2])] = float(z); break
    base = B.run(ids, None, binp)
    for g in GROUPS:
        for fam in {FAM(i) for i in ids}:
            on = [i for i in ids if FAM(i) == fam and any(k in T[i].get("set", {}) for k in g)]
            if not on: continue
            dv = {k: D[(on[0], k)] for k in g if (on[0], k) in D}
            if not dv: continue
            R = B.run(on, None, binp, sets=list(dv.items()))
            for i in on:
                a, b = tot(base, i), tot(R, i)
                if b <= a + .02: [T[i]["set"].pop(k, None) for k in g]; print(f"{i:20s} {'+'.join(g)} back to default: {a:.2f} -> {b:.2f}")
    V.emit(T)


def score(ids):
    R = B.run(ids, None, os.path.join(os.path.dirname(V.exe()), "pms_bench"))
    return {i: {m: R[i]["summary"][m] for m in ("harm", "spec", "atk", "env", "perf") if isinstance(R[i]["summary"].get(m), (int, float))} for i in ids}


def main():
    if len(sys.argv) < 3: sys.exit(__doc__)
    cmd = sys.argv[1]
    run = lambda *q: subprocess.run([sys.executable, *(os.path.join(ROOT, "tools", q[0]), *q[1:])], check=True)
    if cmd == "onboard": return run("studio_eq.py", "onboard", *sys.argv[2:])
    a = [x for x in sys.argv[2:] if not x.startswith("--")]; ids = [i for i in V.man if i in a or FAM(i) in a]
    if not ids: sys.exit(__doc__)
    if cmd == "report": sys.argv = ["anatomy"] + ids; A.main(); print(); sys.argv = ["voice", "study"] + ids; return V.main()
    if cmd == "peaks": return run("studio_eq.py", "peaks", *a)
    if cmd == "phrase": return run("phrase.py", *a)
    if cmd == "strings":
        run("plucked/follow.py", *ids); run("plucked/follow.py", *ids, "--width"); run("room.py", *ids, "--write"); build(); run("plucked/follow.py", *ids, "--levels", "--rounds", "3"); run("plucked/glean.py", *ids, "--rounds", "8"); return run("phrase.py", *ids)
    if cmd == "harm": harm(ids, "--hold" in sys.argv); return build()
    if cmd == "onset": onset(ids); return build()
    if cmd == "stop": stop(ids); return build()
    if cmd == "prune": prune(ids); return build()
    if cmd == "player": player(ids); return build()
    if cmd == "auto":
        build(); s0 = score(ids); keep = json.load(open(V.STORE)); T = json.load(open(V.STORE)); V.register(ids, T, True); V.emit(T); build(); harm(ids); build(); player(ids, budget=1e9); build(); prune(ids); build(); harm(ids); build(); onset(ids); build(); stop(ids); build(); s1 = score(ids); T = json.load(open(V.STORE))
        for i in ids:
            x, y = (np.mean([s[i][m] for m in s[i]]) for s in (s0, s1)); print("%-20s %.2f -> %.2f %s" % (i, x, y, "kept" if y < x + .1 else "rolled back"))
            if y >= x + .1: T[i] = keep.get(i, {"gain": [0.0] * 13})
        V.emit(T); build()


if __name__ == "__main__": main()
