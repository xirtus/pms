#!/usr/bin/env python3
"""Fits the drum piece tables (src/drums_kits.rs) to the reference kits.

  fit.py init            measure modes / field / velocity law from the fit clips
  fit.py iter [N]        closed loop: render with the engine, correct, re-emit, rebuild
  fit.py emit            params.json -> src/drums_kits.rs
Held-out clips (bench.held_out) are never read. Pieces without a fit clip are derived
from sibling pieces and from the same piece in the other kits (see derive())."""
import sys, os, json, math, subprocess, tempfile, copy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(HERE + "/../..")
sys.path.insert(0, ROOT + "/tools/bench")
import bench as B
DROP = 2.6
FS = 48000; NB = 16; OUT_DB = 20 * math.log10(2.8)
FB = 50.0 * 320.0 ** (np.arange(NB) / (NB - 1))
PJ = HERE + "/params.json"
KITS = ["studio_kit", "metal_kit", "extreme_kit"]
PIECES = ["kick", "kick2", "snare", "rim", "stick", "tom41", "tom43", "tom45", "tom47", "tom48", "tom50", "hat", "crash1", "crash2", "ride", "bell", "splash", "china"]
NOTE_PIECE = {36: "kick", 35: "kick2", 38: "snare", 40: "rim", 37: "stick", 41: "tom41", 43: "tom43", 45: "tom45", 47: "tom47", 48: "tom48", 50: "tom50",
              49: "crash1", 57: "crash2", 51: "ride", 53: "bell", 55: "splash", 52: "china"}
SHAPES = np.array([2.404826, 3.831706, 5.135622, 5.520078, 6.380162, 7.015587, 7.588342, 8.417244, 8.653728, 8.771484, 9.761023, 9.936110, 10.173468, 11.064709, 11.086370, 11.619841]) / 2.404826
DRUMS = PIECES[:11]

def isdrum(p): return p in DRUMS

def clips(kit, fit_only=True):
    """[(name, clip, piece, table)] for single-hit clips."""
    man = B.manifests()[kit]; cs = {f: c for f, c in man.items() if f != "_setup" and c["events"]}
    ho = B.held_out(kit, cs); out = []
    for f, c in cs.items():
        if c["kind"] != "note" or (fit_only and f in ho): continue
        n = c["hit"]; cc4 = [e[3] for e in c["events"] if e[1] == "cc" and e[2] == 4]
        if n == 42: pt = ("hat", "alt")
        elif n == 44: pt = ("hat", "alt2")
        elif n == 46: pt = ("hat", "field" if (cc4 and cc4[0] > 100) else "half")
        elif n == 38: pt = ("snare", "alt")
        else: pt = (NOTE_PIECE[n], "field")
        out.append((f, c, *pt))
    return out

def onset(c): return next(e[0] for e in c["events"] if e[1] == "on")
def uvel(c): return (c["vel"] - 1) / 126.0

# ------------------------------------------------------------------ analysis
EDGE = np.concatenate([[FB[0] / 1.21], np.sqrt(FB[1:] * FB[:-1]), [FB[-1] * 1.21]])
BINF = np.fft.rfftfreq(2048, 1 / FS)
MASK = np.array([(BINF >= EDGE[b]) & (BINF < EDGE[b + 1]) for b in range(NB)], float)
for b in range(NB):
    if MASK[b].sum() == 0: MASK[b, np.argmin(abs(BINF - FB[b]))] = 1

def bands(m):
    """Band mean-square tracks (frames x NB), same STFT as the bench melgram."""
    n = max(0, (len(m) - 2048) // 480 + 1); idx = np.arange(2048)[None] + 480 * np.arange(n)[:, None]
    S = np.abs(np.fft.rfft(m[idx] * B.HANN, axis=1)) ** 2 / (2048 * 2048 / 16)
    return S @ MASK.T / 3.0

def dB(x): return 10 * np.log10(np.maximum(x, 1e-20))

def lvl_law(v, u): return -(v[0] * (1 - u) + v[1] * (1 - u) ** 2)

def find_modes(m, on, fmin, fmax, nmax, n, rel=-45.0, prom=8.0, span=0.5):
    """Persistent spectral lines: peaks of the time-averaged spectrum, then level/T60 from their tracks."""
    i = int((on + 0.004) * FS); seg = m[i:i + int(1.3 * FS)]
    if len(seg) < 2 * n: seg = np.pad(seg, (0, 2 * n - len(seg)))
    hop = n // 8; w = np.hanning(n); nf = min(48, (len(seg) - n) // hop + 1)
    S = np.array([np.abs(np.fft.rfft(seg[k * hop:k * hop + n] * w)) / (w.sum() / 2) for k in range(nf)])
    P = 20 * np.log10(S + 1e-12); df = FS / n; a, b = int(fmin / df), int(fmax / df)
    na = max(2, min(nf, int(span * FS / hop))); A = 10 * np.log10((S[:na] ** 2).mean(0) + 1e-24)
    floor = np.median(P[-1][a:b]); out = []
    for k in range(max(a, 3), b):
        if A[k] > A[k - 1] and A[k] >= A[k + 1] and A[k] > A[a:b].max() + rel:
            nb = np.concatenate([A[max(1, k - 9):k - 2], A[k + 3:k + 10]])
            if A[k] < nb.mean() + prom: continue
            y = A[k - 1:k + 2]; q = y[0] - 2 * y[1] + y[2]; o = 0.5 * (y[0] - y[2]) / q if q < 0 else 0
            tr = P[:, k - 1:k + 2].max(1); t = (np.arange(nf) * hop + n / 2) / FS + 0.004
            ok = np.flatnonzero((tr < tr[:3].max() - 25) | (tr < floor + 6)); j = max(3, ok[0] if len(ok) else nf)
            sl, c0 = np.polyfit(t[:j], tr[:j], 1)
            if sl >= -5: sl = -5.0
            out.append([(k + o) * df, min(-60 / sl, 12.0), min(c0, tr[:3].max() + 12)])
    out.sort(key=lambda x: -x[2])
    return sorted(out[:nmax])

def glide_of(m, on, f0):
    n = 2048; w = np.hanning(n); nf = 16384; fr = []
    for k in range(0, int(0.32 * FS), 240):
        i = int(on * FS) + k; s = m[i:i + n]
        if len(s) < n: break
        X = np.abs(np.fft.rfft(s * w, nf)); a, b = int(0.75 * f0 * nf / FS), int(1.6 * f0 * nf / FS)
        fr.append((a + np.argmax(X[a:b])) * FS / nf)
    fr = np.array(fr); t = np.arange(len(fr)) * 240 / FS + n / 2 / FS
    late = np.median(fr[t > 0.16]); st = 12 * np.log2(np.maximum(fr, 1) / late)
    if st[0] < 0.15: return 0.0, 0.05
    k = np.flatnonzero(st < st[0] * 0.37); tau = (t[k[0]] - t[0]) if len(k) else 0.08
    tau = float(np.clip(tau, 0.02, 0.2)); return float(min(st[0] * math.exp(t[0] / tau), 2 * st[0], 4.0)), tau

def mode_bands(modes, u, vel, dur, on, glide):
    """Band tracks of the modes alone (python twin of the engine's mode bank)."""
    t = np.arange(int((dur - on) * FS)) / FS; x = np.zeros(len(t)); L = lvl_law(vel, u)
    f0 = modes[0][0] if modes else 100
    for f, t60, g, sh in modes:
        a = 10 ** ((g + L * np.clip(1 + vel[2] * math.log2(max(f, 1) / 500), .3, 2.5)) / 20)
        ph = 2 * np.pi * f * t
        if sh != 255 and glide[0]:
            e = (10 ** (L / 20)) ** glide[1] * np.exp(-t / glide[2]); ph = 2 * np.pi * np.cumsum(f * 2 ** (glide[0] * e / 12)) / FS
        x += a * np.exp(-6.9078 * t / t60) * np.sin(ph)
    return bands(np.concatenate([np.zeros(int(on * FS)), x]))

# ------------------------------------------------------------------ init
def casc_of(m, on):
    """Build-up law of a cymbal: late fraction and arrival times of the 300-3k and 3k-16k energy."""
    i = int((on - 0.02) * FS); seg = m[i:i + int(0.4 * FS)]; X = np.fft.rfft(seg); f = np.fft.rfftfreq(len(seg), 1 / FS); tau = []; fr = []
    for lo, hi in ((300, 3000), (3000, 16000)):
        y = np.fft.irfft(X * ((f >= lo) & (f < hi)), len(seg)); e = np.convolve(y * y, np.ones(240) / 240, "same")[int(0.015 * FS):int(0.33 * FS)]
        pk = e.max(); t0 = int(np.argmax(e > pk * 0.01)); t1 = int(np.argmax(e > pk * 0.6)); tau.append(float(np.clip((t1 - t0) / FS, 0.002, 0.2)))
        early = e[t0 + 240:t0 + 480].mean() / pk; fr.append(float(np.clip(1 - early, 0, 0.99)))
    return [float(np.mean(fr)) if tau[1] > 0.008 else 0.0, tau[0], tau[1]]

def blank():
    return dict(modes=[], glide=[0.0, 0.1, 0.06], field_db=[-200.0] * NB, field_t60=[0.3] * NB, casc=[0.0, 0.01, 0.05], vel=[30.0, 0.0, 0.0],
                contact_ms=0.4, pan_db=0.0, width=0.3, mwidth=0.0, room_db=-200.0, delay_ms=0.0, alt_db=[-200.0] * NB, alt_t60=[0.1] * NB, alt2_db=[-200.0] * NB, aux=[0.0] * 4)

def band_init(Er, c):
    """Peak level and decay of every band from reference band tracks."""
    i0 = int(onset(c) * FS / 480); pk = Er[max(0, i0 - 3):i0 + 30].max(0); floor = np.median(Er[-20:], 0) * 6 + 1e-13
    t60 = []
    for b in range(NB):
        tr = dB(Er[:, b]); ip = max(0, i0 - 3) + int(np.argmax(Er[max(0, i0 - 3):i0 + 30, b])); lo = max(dB(pk[b]) - 25, dB(floor[b]))
        k = np.flatnonzero(tr[ip:] < lo); j = ip + (k[0] if len(k) else len(tr) - ip - 1)
        t60.append(float(np.clip(60 * (j - ip) * 0.01 / max(tr[ip] - tr[j], 3), 0.02, 12)) if j > ip else 0.05)
    return [float(x) for x in dB(pk)], t60

def init():
    P = {}
    for kit in KITS:
        K = {"room": [1.4, 1.0, 0.6, -6.0, 12.0], "pieces": {p: blank() for p in PIECES}}; P[kit] = K
        cl = clips(kit); by = {}
        for f, c, p, tb in cl: by.setdefault((p, tb), []).append((f, c))
        # velocity laws from the pieces that have several fit velocities (kick, snare)
        laws = {}
        for (p, tb), v in by.items():
            v = [x for x in v if not any(e[1] == "cc" and e[2] == 1 for e in x[1]["events"])]
            if len({c["vel"] for _, c in v}) < 2: continue
            E = [(uvel(c), bands(B.load(os.path.join(B.REF, c["ref"])).mean(1)), c) for _, c in v]; E.sort(key=lambda x: x[0])
            lv = [dB(e[int(onset(c) * 100):int(onset(c) * 100) + 12].max(0)) for _, e, c in E]; tot = [dB((10 ** (l / 10)).sum()) for l in lv]
            u = np.array([x[0] for x in E]); d = np.array(tot) - tot[-1]
            if len(u) >= 3:
                A = np.stack([-(1 - u) + (1 - u[-1]), -((1 - u) ** 2) + (1 - u[-1]) ** 2], 1); s = np.linalg.lstsq(A[:-1], d[:-1], rcond=None)[0]
            else: s = [d[0] / (-(1 - u[0]) + (1 - u[-1])), 0.0]
            ok = (lv[0] > lv[0].max() - 35) & (FB > 150); oct_ = np.log2(FB / 500)
            rel = (lv[0] - lv[-1])[ok] / min(d[0], -1); beta = float(np.clip(np.polyfit(oct_[ok], rel, 1)[0], -0.05, 0.25)) if ok.sum() > 3 else 0.0
            laws[p] = [float(s[0]), float(s[1]), beta]
        dflt = laws.get("snare", laws.get("kick", [30.0, 0.0, 0.05]))
        for (p, tb), v in by.items():
            if tb == "half": continue
            f, c = max(v, key=lambda x: x[1]["vel"]); a = B.load(os.path.join(B.REF, c["ref"])); m = a.mean(1); on = onset(c); u = uvel(c)
            S = K["pieces"][p]; S["vel"] = laws.get(p, laws.get("kick" if p == "kick2" else "snare" if p in ("rim", "stick") else None, list(dflt) if isdrum(p) else [dflt[0], dflt[1], 0.03]))
            L = lvl_law(S["vel"], u); tilt = np.clip(1 + S["vel"][2] * np.log2(FB / 500), .3, 2.5)
            lev, t60 = band_init(bands(m), c); lev = [float(x - L * t) for x, t in zip(lev, tilt)]
            if tb == "field" or p == "snare":
                if isdrum(p): md = find_modes(m, on, 25, 1500, 14, 8192)
                else: md = find_modes(m, on, 150, 9000, 56, 4096, rel=-40, prom=8, span=1.0)
                f0 = max(md, key=lambda x: x[2] - (20 if x[0] > 400 else 0))[0] if md else 100
                if isdrum(p) and md:
                    md.sort(key=lambda x: abs(x[0] - f0)); g, tau = glide_of(m, on, f0) if p not in ("rim", "stick") else (0.0, 0.05)
                    S["glide"] = [g / max((10 ** (L / 20)) ** 0.1, 1e-3), 0.1, tau]
                S["modes"] = []
                for fq, t6, g0 in md:
                    sh = 255
                    if isdrum(p) and p not in ("rim", "stick"):
                        k = int(np.argmin(abs(SHAPES - fq / f0))); sh = k if abs(SHAPES[k] - fq / f0) < 0.07 * SHAPES[k] else 255
                    S["modes"].append([float(fq), float(t6), float(g0 - L * np.clip(1 + S["vel"][2] * math.log2(fq / 500), .3, 2.5)), sh])
            if S["modes"] and (tb == "field" or p == "snare"):
                Mb = mode_bands(S["modes"], u, S["vel"], c["dur"], on, S["glide"]); i0 = int(on * 100); mp = Mb[i0:i0 + 30].max(0); Eb = bands(m)[max(0, i0 - 3):i0 + 30].max(0)
                own = mp > 0.5 * Eb; res = dB(np.maximum(Eb - mp, 0.02 * Eb)); ok = ~own
                for b in range(NB):
                    if own[b]:
                        lev[b] = float(res[b] - L * tilt[b]); nb = [t60[j] for j in range(NB) if ok[j] and abs(j - b) <= 3]; t60[b] = float(np.median(nb)) if nb else 0.15
            if tb == "field": S["field_db"], S["field_t60"] = lev, t60
            elif tb == "alt":
                S["alt_db"] = lev if p == "hat" else [x + 30 for x in lev]; S["alt_t60"] = t60
            elif tb == "alt2": S["alt2_db"] = lev
            l, r = a[:, 0], a[:, 1]; i = int(on * FS); l, r = l[i:i + 36000], r[i:i + 36000]
            if tb != "alt2":
                S["pan_db"] = float(dB(np.sum(l * l)) - dB(np.sum(r * r))); S["width"] = float(np.sqrt(np.mean((l - r) ** 2) / np.mean((l + r) ** 2)))
                S["mwidth"] = S["width"] if not isdrum(p) else 0.0
            S["room_db"] = -14.0 if isdrum(p) else -24.0
            S["contact_ms"] = 3.0 if p.startswith("kick") else 0.35
            if not isdrum(p) and tb == "field": S["casc"] = casc_of(m, on)
        K["pieces"]["snare"]["aux"] = [0.05, 420.0, 0.003, 0.0]; K["pieces"]["rim"]["aux"] = [-3.0, 0, 0, 0]; K["pieces"]["stick"]["aux"] = [-30.0, 0, 0, 0]
        K["pieces"]["hat"]["aux"] = [0.6, -12.0, 0.04, 0.3]
    json.dump(P, open(PJ, "w"), indent=0)

# ------------------------------------------------------------------ emit
def fa(x): return "[" + ", ".join(f"{float(v):.2f}" if abs(v) < 500 else f"{float(v):.0f}." for v in x) + "]"
def emit(P):
    o = ["// Generated by tools/drums/fit.py from tools/drums/params.json. Do not edit by hand.", "use super::{Kit, Mode, Piece};", ""]
    full = derive(P)
    for kit, K in full.items():
        o.append(f"pub(super) static {kit.split('_')[0].upper()}: Kit = Kit {{\n    room: {fa(K['room'])},\n    p: [")
        for p in PIECES:
            S = K["pieces"][p]; md = ", ".join(f"Mode({f:.2f}, {t:.3f}, {g:.1f}, {int(s)})" for f, t, g, s in S["modes"][:64])
            o.append(f"        // {p}\n        Piece {{\n            modes: &[{md}],\n            glide: {fa(S['glide'])},\n            field_db: {fa(S['field_db'])},\n            field_t60: {fa(S['field_t60'])},\n"
                     f"            casc: {fa(S['casc'])},\n            vel: {fa(S['vel'])},\n            contact_ms: {S['contact_ms']:.3f},\n            pan_db: {S['pan_db']:.2f},\n            width: {S['width']:.3f},\n            mwidth: {S['mwidth']:.3f},\n"
                     f"            room_db: {S['room_db']:.1f},\n            delay_ms: {S['delay_ms']:.2f},\n            alt_db: {fa(S['alt_db'])},\n            alt_t60: {fa(S['alt_t60'])},\n            alt2_db: {fa(S['alt2_db'])},\n            aux: {fa(S['aux'])},\n        }},")
        o.append("    ],\n};\n")
    open(ROOT + "/src/drums_kits.rs", "w").write("\n".join(o))

def derive(P):
    """Fill pieces that have no fit clip; build the rock and jazz kits."""
    F = copy.deepcopy(P)
    for kit in KITS:
        pc = F[kit]["pieces"]
        for p in PIECES:
            if not pc[p]["modes"] and pc[p]["field_db"][8] < -150 and p != "snare":
                src = next((q for q in fallback(p) if pc[q]["modes"] or pc[q]["field_db"][8] > -150), None)
                if src: pc[p] = copy.deepcopy(pc[src])
        if pc["snare"]["field_db"][8] < -150:
            pc["snare"]["field_db"] = [x - 6 for x in pc["tom50"]["field_db"]]; pc["snare"]["field_t60"] = list(pc["tom50"]["field_t60"])
    F["rock_kit"] = copy.deepcopy(F["studio_kit"]); F["jazz_kit"] = copy.deepcopy(F["studio_kit"])
    return {k: F[k] for k in ["studio_kit", "rock_kit", "metal_kit", "jazz_kit", "extreme_kit"]}

def fallback(p):
    return {"kick2": ["kick"], "tom45": ["tom43", "tom47", "tom41"], "tom48": ["tom50", "tom47"], "tom43": ["tom41", "tom45"], "tom41": ["tom43"], "tom47": ["tom45", "tom50"], "tom50": ["tom47"],
            "crash2": ["crash1"], "splash": ["crash1", "crash2"], "china": ["crash1", "crash2"], "ride": ["bell"], "bell": ["ride"], "rim": ["stick"], "stick": ["rim"], "crash1": ["crash2"]}.get(p, [])

# ------------------------------------------------------------------ closed loop
EXE = os.path.join(os.environ.get("CARGO_TARGET_DIR", ROOT + "/target"), "release", "pms_bench")
def render(jobs, sets=()):
    """jobs: [(kit, clip)] -> [stereo audio]."""
    tmp = tempfile.mkdtemp(prefix="dfit_"); lines = []
    for i, (kit, c) in enumerate(jobs):
        lines.append(f"clip {kit} {c['dur']} {tmp}/{i}.wav 2026"); lines += [f"0 set {k} {v}" for k, v in sets]; lines += [" ".join(map(str, e)) for e in c["events"]]
    r = subprocess.run([EXE], input="\n".join(lines), text=True, capture_output=True, env={**os.environ, "PMS_THREADS": "2"})
    if r.returncode: sys.exit(r.stderr)
    out = [B.load(f"{tmp}/{i}.wav") for i in range(len(jobs))]
    for i in range(len(jobs)): os.unlink(f"{tmp}/{i}.wav")
    os.rmdir(tmp); return out

_ref = {}
def ref(c):
    k = c["ref"]
    if k not in _ref: a = B.load(os.path.join(B.REF, k)); _ref[k] = (a, bands(a.mean(1)))
    return _ref[k]

def t_on(m):
    e = np.convolve(m * m, np.ones(96) / 96, "same"); return int(np.argmax(e > e.max() * 0.01)) / FS

def stereo(a, on):
    i = int(on * FS); l, r = a[i:i + 36000, 0], a[i:i + 36000, 1]
    return float(dB(np.sum(l * l)) - dB(np.sum(r * r))), float(dB(np.mean((l - r) ** 2)) - dB(np.mean((l + r) ** 2)))

def clampf(x, a, b): return float(min(max(x, a), b))

def iterate(P, verbose=False, gain_k=0.8, do=("band", "room", "stereo", "delay", "vel"), sets=()):
    for kit in KITS:
        K = P[kit]; pcs = K["pieces"]; full = derive(P)[kit]["pieces"]; cl = clips(kit)
        aud = render([(kit, c) for _, c, _, _ in cl], sets); acc = {}; room = {}; rt = [[], [], []]; st = {}; dl = {}; lv = {}
        for (f, c, p, tb), ac in zip(cl, aud):
            ar, Er = ref(c); mr = ar.mean(1); mc = ac.mean(1) / 10 ** (OUT_DB / 20); on = onset(c); u = uvel(c)
            Ec = bands(mc); n = min(len(Er), len(Ec)); Er_, Ec = Er[:n], np.maximum(Ec[:n], 1e-18)
            S = full[p]; Mb = mode_bands(S["modes"], u, S["vel"], c["dur"], on, S["glide"]) if S["modes"] and not (p == "hat" and tb != "field") else np.zeros((n, NB))
            Mb = np.pad(Mb, ((0, max(0, n - len(Mb))), (0, 0)))[:n]
            ia = int(math.ceil(on * 100)); g0, g1 = max(0, ia - 3), ia + 6; floor = np.median(Er_[-15:], 0) * 4 + 1e-14
            tot = []
            for b in range(NB):
                er, ec = Er_[:, b], Ec[:, b]; pk = er[g0:g0 + 40].max()
                if pk < floor[b] * 3: continue
                if not isdrum(p): g1b = g0 + 9 + int(np.argmax(er[g0:g0 + 40]))
                else: g1b = g1
                gd = dB(er[g0:g1b].sum()) - dB(ec[g0:g1b].sum()); frac = min(1.0, Mb[g0:g1b, b].sum() / er[g0:g1b].sum())
                k = np.flatnonzero(er[ia + 3:] < max(pk * 10 ** -DROP, floor[b])); ie = min(ia + 3 + (k[0] if len(k) else n), ia + 130, n)
                sl = None
                if ie - ia >= 5:
                    t = np.arange(ia, ie) * 0.01; d = dB(er[ia:ie]) - dB(ec[ia:ie]); sl = float(np.polyfit(t, d, 1)[0])
                acc.setdefault((p, tb, b), []).append((gd, sl, frac, u)); tot.append((gd, pk))
            if tot:
                wts = np.array([x[1] for x in tot]) ** 0.5; lv.setdefault((p, tb), []).append((u, float(np.sum(wts * [x[0] for x in tot]) / wts.sum())))
            # late window: room
            if isdrum(p):
                br = Er_[:, 4:13].sum(1); bc = Ec[:, 4:13].sum(1); pk = br.max(); fl = np.median(br[-15:]) * 4
                k = np.flatnonzero(br[ia + 5:] < pk * 10 ** -2.8); 
                if len(k):
                    a0 = ia + 5 + k[0]; k2 = np.flatnonzero(br[a0:] < max(pk * 10 ** -5.5, fl)); a1 = a0 + (k2[0] if len(k2) else len(br) - a0)
                    if a1 - a0 >= 8:
                        room.setdefault(p, []).append(float(dB(br[a0:a1].sum()) - dB(bc[a0:a1].sum())))
                        for gi, (x, y) in enumerate(((1, 5), (5, 11), (11, 16))):
                            er, ec = Er_[a0:a1, x:y].sum(1), Ec[a0:a1, x:y].sum(1); ok = er > np.median(Er_[-15:, x:y].sum(1)) * 4
                            if ok.sum() >= 8: rt[gi].append(float(np.polyfit(np.arange(a0, a1)[ok] * 0.01, (dB(er) - dB(ec))[ok], 1)[0]))
            if tb in ("field", "alt"):
                (pr, sr), (pc_, sc) = stereo(ar, on), stereo(ac, on); st.setdefault(p, []).append((pr - pc_, sr - sc))
                dl.setdefault(p, []).append((t_on(mr) - t_on(mc)) * 1000)
        # ---- apply
        if "band" in do:
            for (p, tb, b), v in acc.items():
                S = pcs[p]; g = float(np.mean([x[0] for x in v])); sl = [x[1] for x in v if x[1] is not None]; frac = float(np.mean([x[2] for x in v]))
                if tb == "half": continue
                if frac < 0.5 or (p == "hat" and tb != "field") or not S["modes"]:
                    key = {"field": "field_db", "alt": "alt_db", "alt2": "alt2_db"}[tb]
                    S[key][b] = clampf(S[key][b] + clampf(gain_k * g, -12, 12), -200, 60)
                    tk = {"field": "field_t60", "alt": "alt_t60"}.get(tb)
                    if tk and sl and not (p == "snare" and tb == "alt"):
                        S[tk][b] = 60 / clampf(60 / S[tk][b] - 0.6 * float(np.mean(sl)), 60 / 14, 60 / 0.012)
                else:
                    if g < 0 and tb in ("field", "alt"):
                        key = {"field": "field_db", "alt": "alt_db"}[tb]; S[key][b] = clampf(S[key][b] + 0.5 * g, -200, 60)
                    for md in S["modes"]:
                        if EDGE[b] <= md[0] < EDGE[b + 1]:
                            md[2] = clampf(md[2] + clampf(gain_k * g, -10, 10), -160, 20)
                            if sl: md[1] = 60 / clampf(60 / md[1] - 0.6 * float(np.mean(sl)), 60 / 14, 60 / 0.02)
        if "vel" in do:
            for (p, tb), v in lv.items():
                us = sorted({round(x[0], 3) for x in v})
                if len(us) < 2 or tb == "half": continue
                u = np.array([x[0] for x in v]); d = np.array([x[1] for x in v])
                if len(us) >= 3: A = np.stack([np.ones(len(u)), -(1 - u), -(1 - u) ** 2], 1)
                else: A = np.stack([np.ones(len(u)), -(1 - u)], 1)
                s = np.linalg.lstsq(A, d, rcond=None)[0]; pcs[p]["vel"][0] += 0.7 * float(s[1])
                if len(us) >= 3: pcs[p]["vel"][1] += 0.7 * float(s[2])
            if "kick" in pcs and pcs["kick2"]["modes"] == [] : pass
        if "room" in do:
            for p, v in room.items(): pcs[p]["room_db"] = clampf(pcs[p]["room_db"] + clampf(0.7 * float(np.mean(v)), -6, 6), -60, 12)
            for gi in range(3):
                if len(rt[gi]) >= 3: K["room"][gi] = 60 / clampf(60 / K["room"][gi] - 0.5 * float(np.median(rt[gi])), 60 / 4, 60 / 0.15)
        if "stereo" in do:
            for p, v in st.items():
                S = pcs[p]; S["pan_db"] = clampf(S["pan_db"] + 0.8 * float(np.mean([x[0] for x in v])), -12, 12)
                S["width"] = clampf(S["width"] * 10 ** (clampf(float(np.mean([x[1] for x in v])), -8, 8) / 20 * 0.6), 0.005, 4.0)
                if not isdrum(p): S["mwidth"] = min(S["width"], 1.5)
        if "delay" in do:
            for p, v in dl.items(): pcs[p]["delay_ms"] = clampf(pcs[p]["delay_ms"] + 0.8 * float(np.mean(v)), 0, 30)
        if verbose: print(kit, "room", [round(x, 2) for x in K["room"]], {p: round(float(np.mean(v)), 1) for p, v in room.items()})
    return P

def build():
    r = subprocess.run(["cargo", "build", "--release", "--jobs", "2"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-3000:])

def score(fit_only=True):
    res = B.run({"drums"}, jobs=2, fit_only=fit_only); return {k: v["summary"] for k, v in res.items()}

def line(sm): return "  ".join(f"{k.split('_')[0][:3]} spec {s['spec']:.2f} atk {s['atk']:.2f} env {s['env']:.2f} lvl {s['level']:.2f} sm {s['sm']:.1f}" for k, s in sm.items())

if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "init": init(); emit(json.load(open(PJ)))
    elif cmd == "emit": emit(json.load(open(PJ)))
    elif cmd == "iter":
        P = json.load(open(PJ)); stage = sys.argv[3] if len(sys.argv) > 3 else "joint"
        for it in range(int(sys.argv[2]) if len(sys.argv) > 2 else 1):
            if stage == "direct": DROP = 1.6; P = iterate(P, do=("band", "delay", "vel"), sets=(("room_level", 0),))
            elif stage == "room": P = iterate(P, verbose=True, do=("room", "stereo"))
            else: DROP = 2.2; P = iterate(P, gain_k=0.5)
            json.dump(P, open(PJ, "w"), indent=0); emit(P); build(); print(it, stage, line(score()), flush=True)
    elif cmd == "show":
        kit = sys.argv[2]; import re
        cl = [x for x in clips(kit, fit_only=True) if re.search(sys.argv[3], x[0])]
        aud = render([(kit, c) for _, c, _, _ in cl])
        for (f, c, p, tb), ac in zip(cl, aud):
            ar, Er = ref(c); mr = ar.mean(1); mc = ac.mean(1) / 10 ** (OUT_DB / 20); on = onset(c)
            sh = B.xalign(B.envelope(mr, 480, 960), B.envelope(mc, 480, 960)); Ec = B.shifted(bands(mc), sh); ia = int(math.ceil(on * 100))
            print(f, p, tb, "shift", sh, "t_on ref/cand %.4f %.4f" % (t_on(mr), t_on(mc)), "stereo", [round(x, 1) for x in stereo(ar, on) + stereo(ac, on)])
            print("   Hz  " + " ".join("%4.0f" % (x if x < 1000 else x / 100) for x in FB))
            for k in (-3, -1, 1, 3, 6, 10, 20, 40, 80, 150):
                i = ia + k
                if i < min(len(Er), len(Ec)):
                    print("%5dms r " % (k * 10) + " ".join("%4.0f" % x for x in dB(Er[i])) + "\n        c " + " ".join("%4.0f" % x for x in dB(Ec[i])))
