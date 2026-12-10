#!/usr/bin/env python3
"""Fits the drum piece tables (src/drums_kits.rs) to the reference kits.

  fit.py init            measure modes / field / velocity law from the fit clips
  fit.py iter [N]        closed loop: render with the engine, correct, re-emit, rebuild
  fit.py emit            params.json -> src/drums_kits.rs
  --production           (init/iter) also use a held-out clip where it is a piece's only recording
Held-out clips (bench.held_out) are never read. Pieces without a fit clip are derived
from sibling pieces and from the same piece in the other kits (see derive())."""
import sys, os, json, math, subprocess, tempfile, copy
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(HERE + "/../..")
sys.path.insert(0, ROOT + "/tools/bench")
import bench as B
DROP = 2.6
PRODUCTION = "--production" in sys.argv
FS = 48000; NB = 24; OUT_DB = 20 * math.log10(2.8)
_mel = lambda h: 2595 * np.log10(1 + h / 700); _inv = lambda m: 700 * (10 ** (m / 2595) - 1)
def mel_hz(i): return _inv(_mel(35) + np.asarray(i, float) * (_mel(16000) - _mel(35)) / 49)
FB = mel_hz(2 * np.arange(NB) + 1.5)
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
    ho = B.held_out(kit, cs); out = []; held = []
    for f, c in cs.items():
        if c["kind"] != "note": continue
        n = c["hit"]; cc4 = [e[3] for e in c["events"] if e[1] == "cc" and e[2] == 4]
        if n == 42: pt = ("hat", "alt")
        elif n == 44: pt = ("hat", "alt2")
        elif n == 46: pt = ("hat", "field" if (cc4 and cc4[0] > 100) else "half")
        elif n == 38: pt = ("snare", "alt")
        else: pt = (NOTE_PIECE[n], "field")
        (held if f in ho else out).append((f, c, *pt))
    if not fit_only: return out + held
    if PRODUCTION:      # validation is over: a piece whose only recording was held out may now use it
        have = {(p, tb) for _, _, p, tb in out}; out += [x for x in held if (x[2], x[3]) not in have]
    return out

def onset(c): return next(e[0] for e in c["events"] if e[1] == "on")
def uvel(c): return (c["vel"] - 1) / 126.0

# ------------------------------------------------------------------ analysis
EDGE = mel_hz(2 * np.arange(NB + 1) + 0.5); EDGE[0] = 20.0; EDGE[-1] = 24000.0
NBIN = (mel_hz(np.arange(48) + 2) - mel_hz(np.arange(48))) / 2 / (FS / 2048)

def bands(m):
    """Band mean-square tracks (frames x NB) from the bench melgram: two mel bands per field band."""
    P = 10 ** (B.melgram(m) / 10) * NBIN[None] / 3.0
    return P[:, 0::2] + P[:, 1::2]

def dB(x): return 10 * np.log10(np.maximum(x, 1e-20))

def lvl_law(v, u): return v[1] * (1 - u) / 0.333 if u >= 0.667 else v[1] + (v[0] - v[1]) * (0.667 - u) / 0.397

def find_modes(m, on, fmin, fmax, nmax, n, rel=-45.0, prom=8.0, span=0.5, glide=1):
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
            tr = P[:, max(1, k - glide):k + glide + 1].max(1); t = (np.arange(nf) * hop + n / 2) / FS + 0.004
            ok = np.flatnonzero((tr < tr[:3].max() - 25) | (tr < floor + 6)); j = max(3, ok[0] if len(ok) else nf)
            sl, c0 = np.polyfit(t[:j], tr[:j], 1)
            x20 = np.flatnonzero(tr < tr[:2].max() - 20)       # robust: time to fall 20 dB
            if len(x20): sl = min(sl, -20 / max(t[x20[0]] - t[0], 0.02) * 0.8)
            if sl >= -5: sl = -5.0
            out.append([(k + o) * df, min(-60 / sl, 12.0), min(tr[0] - sl * t[0], tr[:3].max() + 12)])
    out.sort(key=lambda x: -x[2])
    return sorted(out[:nmax])

def esprit_modes(m, on, nmax=14, fmax=1500.0, t0=0.035, dur=0.42, order=44):
    """Damped-sinusoid (ESPRIT) fit of a drum's low modes: [Hz, T60, onset level dB]."""
    D = 12; fsd = FS / D; i = int((on - 0.01) * FS); seg = m[i:i + int((dur + t0 + 0.05) * FS)]
    X = np.fft.rfft(seg); f = np.fft.rfftfreq(len(seg), 1 / FS); X[f > 0.9 * fsd / 2] = 0; y = np.fft.irfft(X, len(seg))[::D]
    k0 = int((0.01 + t0) * fsd); y = y[k0:k0 + int(dur * fsd)]; N = len(y); L = N // 2
    H = np.lib.stride_tricks.sliding_window_view(y, L).T
    U = np.linalg.svd(H, full_matrices=False)[0][:, :order]
    z = np.linalg.eigvals(np.linalg.pinv(U[:-1]) @ U[1:]); fr = np.angle(z) * fsd / (2 * np.pi); dmp = -np.log(np.abs(z) + 1e-12) * fsd
    V = z[None, :] ** np.arange(N)[:, None]; a = np.linalg.lstsq(V, y.astype(complex), rcond=None)[0]
    out = []
    for fq, d, am in zip(fr, dmp, a):
        if not (25 < fq < fmax) or d <= 0.8: continue
        t60 = 6.908 / d
        if t60 < 0.05 or t60 > 8: continue
        out.append([float(fq), float(t60), float(20 * np.log10(2 * abs(am) + 1e-12) + min(8.686 * d * t0, 14.0))])
    if not out: return []
    top = max(x[2] for x in out); out = [x for x in out if x[2] > top - 48]; out.sort(key=lambda x: -x[2]); keep = []
    for x in out:
        if all(abs(x[0] - k[0]) > 4 for k in keep): keep.append(x)
    return sorted(keep[:nmax])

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
    tau = float(np.clip(tau, 0.02, 0.2)); return float(min(st[0] * math.exp(t[0] / tau), 2 * st[0], 8.0)), tau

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
    return dict(modes=[], glide=[0.0, 0.1, 0.06], field_db=[-200.0] * NB, field_t60=[0.3] * NB, casc=[0.0, 0.01, 0.05], vel=[-20.4, -9.3, 0.0],
                contact_ms=0.4, pan_db=0.0, width=0.3, mwidth=0.0, room_db=-200.0, delay_ms=0.0, alt_db=[-200.0] * NB, alt_t60=[0.1] * NB, alt2_db=[-200.0] * NB, aux=[0.0] * 8)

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
            E = [(uvel(c), bands(B.load(os.path.join(B.REF, c["ref"]))), c) for _, c in v]; E.sort(key=lambda x: x[0])
            lv = [dB(e[int(onset(c) * 100):int(onset(c) * 100) + 12].max(0)) for _, e, c in E]; tot = [dB((10 ** (l / 10)).sum()) for l in lv]
            u = np.array([x[0] for x in E]); d = np.array(tot) - tot[-1]
            lm = float(np.interp(0.667, u, d)) if u[0] <= 0.667 else float(d[0] * 0.333 / (1 - u[0]))
            ls = float(np.interp(0.27, u, d)) if u[0] <= 0.3 else 2.2 * lm
            ok = (lv[0] > lv[0].max() - 35) & (FB > 150); oct_ = np.log2(FB / 500)
            rel = (lv[0] - lv[-1])[ok] / min(d[0], -1); beta = float(np.clip(np.polyfit(oct_[ok], rel, 1)[0], -0.05, 0.25)) if ok.sum() > 3 else 0.0
            laws[p] = [min(ls, -2.0), min(lm, -1.0), beta]
        dflt = laws.get("snare", laws.get("kick", [30.0, 0.0, 0.05]))
        for (p, tb), v in by.items():
            if tb == "half": continue
            f, c = max(v, key=lambda x: x[1]["vel"]); a = B.load(os.path.join(B.REF, c["ref"])); m = a.mean(1); on = onset(c); u = uvel(c)
            S = K["pieces"][p]; S["vel"] = list(laws.get(p, laws.get("kick" if p == "kick2" else "snare" if p in ("rim", "stick") else None, [-20.4, -9.3, 0.02])))
            L = lvl_law(S["vel"], u); tilt = np.clip(1 + S["vel"][2] * np.log2(FB / 500), .3, 2.5)
            lev, t60 = band_init(bands(a), c); lev = [float(x - L * t) for x, t in zip(lev, tilt)]
            if tb == "field" or p == "snare":
                if isdrum(p): md = find_modes(m, on, 25, 1500, 14, 8192, glide=3)
                else: md = find_modes(m, on, 150, 9000, 56, 4096, rel=-40, prom=8, span=1.0)
                f0 = max(md, key=lambda x: x[2] - (20 if x[0] > 400 else 0))[0] if md else 100
                if isdrum(p) and md:
                    md.sort(key=lambda x: abs(x[0] - f0)); g, tau = glide_of(m, on, f0) if p not in ("rim", "stick") else (0.0, 0.05)
                    S["glide"] = [g / max((10 ** (L / 20)) ** 0.1, 1e-3), 0.1, tau]
                S["modes"] = []
                for x in md:
                    bb = int(np.argmax(EDGE > x[0])) - 1
                    if isdrum(p): x[1] = float(min(x[1], 2.0 * max(t60[max(0, min(bb, NB - 1))], 0.15)))
                for fq, t6, g0 in md:
                    sh = 255
                    if isdrum(p) and p not in ("rim", "stick"):
                        k = int(np.argmin(abs(SHAPES - fq / f0))); sh = k if abs(SHAPES[k] - fq / f0) < 0.07 * SHAPES[k] else 255
                    S["modes"].append([float(fq), float(t6), float(g0 - L * np.clip(1 + S["vel"][2] * math.log2(fq / 500), .3, 2.5)), sh])
            if S["modes"] and (tb == "field" or p == "snare"):
                Mb = mode_bands(S["modes"], u, S["vel"], c["dur"], on, S["glide"]); i0 = int(on * 100); mp = Mb[i0:i0 + 30].max(0); Eb = bands(a)[max(0, i0 - 3):i0 + 30].max(0)
                if isdrum(p):        # low drum bands are modal: trust the band level over the smeared peak estimate
                    for b in range(6):
                        mm = [x for x in S["modes"] if EDGE[b] <= x[0] < EDGE[b + 1]]
                        if mm and mp[b] > 0.03 * Eb[b]:
                            dlt = float(np.clip(dB(Eb[b]) - dB(mp[b]), -6, 14))
                            for x in mm: x[2] += dlt
                            mp[b] = Eb[b] * 0.98
                own = mp > 0.5 * Eb; res = dB(np.maximum(Eb - mp, 0.02 * Eb)); ok = ~own; S["own"] = [bool(x) for x in own]
                for b in range(NB):
                    if own[b]:
                        lev[b] = float(res[b] - L * tilt[b]); nb = [t60[j] for j in range(NB) if ok[j] and abs(j - b) <= 3]; t60[b] = float(np.median(nb)) if nb else 0.15
            if tb == "field": S["field_db"], S["field_t60"] = lev, t60
            elif tb == "alt":
                S["alt_db"] = lev if p == "hat" else [x - 7 for x in lev]; S["alt_t60"] = t60
                if p == "snare":
                    cap = float(np.mean(S["alt_db"][4:8]))
                    for b in range(4): S["alt_db"][b] = min(S["alt_db"][b], cap)
            elif tb == "alt2": S["alt2_db"] = lev
            l, r = a[:, 0], a[:, 1]; i = int(on * FS); l, r = l[i:i + 36000], r[i:i + 36000]
            if tb != "alt2":
                S["pan_db"] = float(dB(np.sum(l * l)) - dB(np.sum(r * r))); S["width"] = float(np.sqrt(np.mean((l - r) ** 2) / np.mean((l + r) ** 2)))
                S["mwidth"] = S["width"] if not isdrum(p) else 0.0
            S["room_db"] = -14.0 if isdrum(p) else -24.0
            S["contact_ms"] = 3.0 if p.startswith("kick") else 0.35
            if not isdrum(p) and tb == "field": S["casc"] = casc_of(m, on)
        K["pieces"]["snare"]["aux"] = [2.5, 420.0, 0.0008, 0.0, 0, 0, 0, 0]; K["pieces"]["rim"]["aux"] = [-3.0] + [0] * 7; K["pieces"]["stick"]["aux"] = [-30.0] + [0] * 7
        K["pieces"]["hat"]["aux"] = [0.6, -12.0, 0.04, 0.3, 0.1, 1.0, 0.0, 3.0]
    json.dump(P, open(PJ, "w"), indent=0)

# ------------------------------------------------------------------ emit
def fnum(v):
    t = f"{float(v):.4f}".rstrip("0"); return t + "0" if t.endswith(".") else t
def fa(x): return "[" + ", ".join(fnum(v) for v in x) + "]"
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

def has(S, key="field_db"): return S[key][8] > -150
def f0_of(S): return S["modes"][0][0] if S["modes"] else 100.0
def avg(xs): return [float(np.mean(v)) for v in zip(*xs)]
def gavg(xs): return [float(np.exp(np.mean(np.log(np.maximum(v, 1e-3))))) for v in zip(*xs)]

def retune(S, ratio, t60=1.0, db=0.0, tables=False):
    """Scale a piece: mode frequencies x ratio, decays x t60, level + db (optionally move the field with it)."""
    S = copy.deepcopy(S)
    for m in S["modes"]: m[0] *= ratio; m[1] *= t60; m[2] += db
    for k in ("field_db", "alt_db", "alt2_db"):
        if tables and has(S, k): S[k] = [float(x) for x in np.interp(np.log(FB / ratio), np.log(FB), S[k])]
        S[k] = [x + db if x > -150 else x for x in S[k]]
    for k in ("field_t60", "alt_t60"):
        if tables: S[k] = [float(x) for x in np.interp(np.log(FB / ratio), np.log(FB), S[k])]
        S[k] = [x * t60 for x in S[k]]
    return S

def relate(base, pairs, key="field_db", bkey=None, tkey="field_t60", btkey=None):
    """base piece + the average (a - b) relation seen in other kits: returns (db table, t60 table)."""
    bkey = bkey or key; btkey = btkey or tkey
    d = avg([[x - y for x, y in zip(a[key], b[bkey])] for a, b in pairs]); r = gavg([[x / y for x, y in zip(a[tkey], b[btkey])] for a, b in pairs])
    return [x + y for x, y in zip(base[bkey], d)], [float(np.clip(x * y, 0.012, 14)) for x, y in zip(base[btkey], r)]

def derive(P):
    """Fill pieces that have no fit clip (siblings + the same piece in the other kits); build rock and jazz."""
    F = copy.deepcopy(P); pcs = {k: F[k]["pieces"] for k in KITS}
    for kit in KITS:
        pc = pcs[kit]; others = [pcs[k] for k in KITS if k != kit]
        # toms: interpolate the missing sizes between their neighbours
        notes = [41, 43, 45, 47, 48, 50]; have = [n for n in notes if has(pc[f"tom{n}"]) or pc[f"tom{n}"]["modes"]]
        for n in notes:
            if n in have or not have: continue
            lo = max([h for h in have if h < n], default=None); hi = min([h for h in have if h > n], default=None)
            if lo is None or hi is None:
                src = pc[f"tom{hi if lo is None else lo}"]; pc[f"tom{n}"] = retune(src, 2 ** ((n - (hi if lo is None else lo)) * 0.7 / 12)); continue
            A, Bq = pc[f"tom{lo}"], pc[f"tom{hi}"]; w = (n - lo) / (hi - lo); f0 = f0_of(A) ** (1 - w) * f0_of(Bq) ** w; src = A if w < 0.5 else Bq
            T = retune(src, f0 / f0_of(src))
            for k in ("field_db",): T[k] = [(1 - w) * x + w * y for x, y in zip(A[k], Bq[k])]
            T["field_t60"] = [float(x ** (1 - w) * y ** w) for x, y in zip(A["field_t60"], Bq["field_t60"])]
            for k in ("pan_db", "room_db", "width", "delay_ms"): T[k] = (1 - w) * A[k] + w * Bq[k]
            pc[f"tom{n}"] = T
        # second kick: the same drum relation as in the kits that have both
        if not has(pc["kick2"]):
            pr = [(o["kick2"], o["kick"]) for o in others if has(P[KITS[[id(x) for x in pcs.values()].index(id(o))]]["pieces"]["kick2"])]
            K2 = retune(pc["kick"], 0.94)
            if pr: K2["field_db"], K2["field_t60"] = relate(pc["kick"], pr)
            pc["kick2"] = K2
        def src_kits(name, key="field_db"): return [o for k, o in pcs.items() if k != kit and has(P[k]["pieces"][name], key)]
        # rimshot / sidestick: hoop excitation relative to the same kit's wire response
        for q in ("rim", "stick"):
            if not has(pc[q]):
                sk = src_kits(q)
                if sk:
                    T = retune(sk[0][q], f0_of(pc["snare"]) / f0_of(sk[0]["snare"]))
                    T["field_db"], T["field_t60"] = relate(pc["snare"], [(o[q], o["snare"]) for o in sk], "field_db", "alt_db", "field_t60", "field_t60")
                    T["field_t60"] = gavg([o[q]["field_t60"] for o in sk]); off = float(np.mean([x - y for x, y in zip(T["field_db"][10:20], sk[0][q]["field_db"][10:20])]))
                    for m in T["modes"]: m[2] += off
                    for k in ("pan_db", "room_db", "width", "delay_ms"): T[k] = pc["snare"][k]
                    T["aux"] = avg([o[q]["aux"] for o in sk]); pc[q] = T
        # hi-hat: open state from the closed one plus the open/closed relation of the kits that have both
        H = pc["hat"]
        if not has(H, "field_db") and has(H, "alt_db"):
            sk = src_kits("hat", "field_db")
            if sk:
                H["field_db"], H["field_t60"] = relate(H, [(o["hat"], o["hat"]) for o in sk], "field_db", "alt_db", "field_t60", "alt_t60")
                off = float(np.mean([x - y for x, y in zip(H["alt_db"][12:], sk[0]["hat"]["alt_db"][12:])]))
                H["modes"] = [[m[0], m[1], m[2] + off, m[3]] for m in sk[0]["hat"]["modes"]]; H["casc"] = list(sk[0]["hat"]["casc"])
                if not P[kit]["pieces"]["hat"].get("half_fit"): H["aux"][0] = sk[0]["hat"]["aux"][0]
        if not has(H, "alt2_db") and has(H, "alt_db"):
            sk = src_kits("hat", "alt2_db")
            if sk: H["alt2_db"] = relate(H, [(o["hat"], o["hat"]) for o in sk], "alt2_db", "alt_db", "alt_t60", "alt_t60")[0]
        # cymbals
        def cym(dst, base, ratio=1.0, use_rel=True):
            if has(pc[dst]) or not has(pc[base]): return
            sk = [o for o in src_kits(dst) if has(o[base])] if use_rel else []
            T = retune(pc[base], ratio)
            if sk:
                T["field_db"], T["field_t60"] = relate(pc[base], [(o[dst], o[base]) for o in sk])
                off = avg([[x - y for x, y in zip(o[dst]["field_db"], o[base]["field_db"])] for o in sk])
                for m in T["modes"]: m[2] += off[max(0, min(NB - 1, int(np.argmax(EDGE > m[0])) - 1))]
                T["casc"] = avg([o[dst]["casc"] for o in sk]); T["width"] = float(np.mean([o[dst]["width"] for o in sk])); T["mwidth"] = min(T["width"], 1.5)
                T["pan_db"] = float(np.mean([o[dst]["pan_db"] for o in sk]))
            pc[dst] = T
        cym("crash1", "crash2", 0.93, False); cym("crash2", "crash1", 1.08, False); cym("china", "crash1", 0.95, False); cym("ride", "bell"); cym("bell", "ride")
        # splash: a 10 inch crash. Bending-wave modes scale as thickness / diameter^2; a small thin plate loses energy faster.
        if not has(pc["splash"]) and has(pc["crash1"]):
            T = retune(pc["crash1"], 1.6, t60=0.45, db=-1.0, tables=True); T["casc"] = [T["casc"][0], T["casc"][1] * 0.6, T["casc"][2] * 0.6]; T["pan_db"] = -T["pan_db"]; pc["splash"] = T
        for p in PIECES:      # anything still empty: nearest sibling
            if not pc[p]["modes"] and not has(pc[p]) and p != "snare":
                src = next((q for q in fallback(p) if pc[q]["modes"] or has(pc[q])), None)
                if src: pc[p] = copy.deepcopy(pc[src])
        if not has(pc["snare"]):
            pc["snare"]["field_db"] = [x - 6 for x in pc["tom50"]["field_db"]]; pc["snare"]["field_t60"] = list(pc["tom50"]["field_t60"])
    # rock: bigger, deeper birch shells tuned low, harder beater, livelier room. jazz: small, high, open, felt beater, thin dark cymbals.
    def variant(src, drum, kick, cymb, room, wires=1.0):
        K = copy.deepcopy(F[src]); pc = K["pieces"]
        for p in PIECES:
            f, t, d = kick if p.startswith("kick") else drum if isdrum(p) else cymb; pc[p] = retune(pc[p], f, t, d)
        pc["snare"]["aux"][0] *= wires; K["room"][:3] = [x * room for x in K["room"][:3]]; return K
    F["rock_kit"] = variant("studio_kit", (0.92, 1.15, 1.0), (0.9, 1.1, 2.0), (0.95, 1.1, 0.5), 1.2)
    F["jazz_kit"] = variant("studio_kit", (1.2, 1.4, -1.0), (1.4, 1.6, -3.0), (0.9, 0.9, -2.0), 0.8, 0.7)
    return {k: F[k] for k in ["studio_kit", "rock_kit", "metal_kit", "jazz_kit", "extreme_kit"]}

def fallback(p):
    return {"kick2": ["kick"], "crash2": ["crash1"], "splash": ["crash1", "crash2"], "china": ["crash1", "crash2"], "ride": ["bell"], "bell": ["ride"], "rim": ["stick"], "stick": ["rim"], "crash1": ["crash2"]}.get(p, [])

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

def t_on(m, frac=0.01):
    e = np.convolve(m * m, np.ones(96) / 96, "same"); return int(np.argmax(e > e.max() * frac)) / FS

def stereo(a, on):
    i = int(on * FS); l, r = a[i:i + 36000, 0], a[i:i + 36000, 1]
    return float(dB(np.sum(l * l)) - dB(np.sum(r * r))), float(dB(np.mean((l - r) ** 2)) - dB(np.mean((l + r) ** 2)))

def clampf(x, a, b): return float(min(max(x, a), b))

def iterate(P, verbose=False, gain_k=0.7, do=("band", "room", "stereo", "delay", "vel"), sets=()):
    for kit in KITS:
        K = P[kit]; pcs = K["pieces"]; full = derive(P)[kit]["pieces"]; cl = clips(kit)
        aud = render([(kit, c) for _, c, _, _ in cl], sets); acc = {}; room = {}; rt = [[], [], []]; st = {}; dl = {}; lv = {}; half = []; wire = []; chick = []; chick_dl = []; sdec = []
        cs = [dict(c, decays=True) for _, c, _, _ in cl]; FR = [B._ref(c) for c in cs]; FC = [B.features(a, c) for a, c in zip(aud, cs)]
        g = float(np.median([r["rms"] - c["rms"] for r, c in zip(FR, FC)]))
        for (f, c, p, tb), ac, fr, fc in zip(cl, aud, FR, FC):
            ar = B.load(os.path.join(B.REF, c["ref"])); on = onset(c); u = uvel(c)
            M, N = fr["mel"].astype(float), fc["mel"].astype(float) + g; n = min(len(M), len(N)); M, N = M[:n], N[:n]
            pk = M.max(); fl = pk - 65; D = np.maximum(M, fl) - np.maximum(N, fl); act = M.max(1) > pk - 45; e0 = int(np.argmax(M.max(1) > pk - 35)); valid = np.maximum(M, N) > fl + 3
            S = full[p]; owner = np.zeros(NB)
            if S["modes"] and not (p == "hat" and tb != "field"):
                t = np.arange(int((c["dur"] - on) * FS)) / FS; x = np.zeros(len(t)); L = lvl_law(S["vel"], u)
                for fq, t60, gg, shp in S["modes"]:
                    x += 10 ** ((gg + L * np.clip(1 + S["vel"][2] * math.log2(max(fq, 1) / 500), .3, 2.5)) / 20) * np.exp(-6.9078 * t / t60) * np.sin(2 * np.pi * fq * t)
                Mm = B.melgram(np.concatenate([np.zeros(int(on * FS)), x]))[:n]; k0 = max(0, e0 - 1)
                for b in range(NB):
                    owner[b] = min(1.0, (10 ** (Mm[k0:k0 + 12, 2 * b:2 * b + 2] / 10)).sum() / max((10 ** (M[k0:k0 + 12, 2 * b:2 * b + 2] / 10)).sum(), 1e-30))
            tail = isdrum(p) or (p == "hat" and tb != "field"); fi = np.arange(n); tot = []; late_d = []
            for b in range(NB):
                cols = slice(2 * b, 2 * b + 2); v = act & valid[:, cols].any(1) & (fi >= e0 - 1); mb = M[:, cols].max(1); d = dB((10 ** (np.maximum(M[:, cols], fl) / 10)).sum(1)) - dB((10 ** (np.maximum(N[:, cols], fl) / 10)).sum(1))
                if v.sum() < 2: continue
                ip = max(0, e0 - 1) + int(np.argmax(mb[max(0, e0 - 1):e0 + 40])); bp = mb[ip]
                if tail:
                    k = np.flatnonzero(mb[ip:] < bp - 22); end = ip + (k[0] if len(k) else n)
                else: end = n
                dv = v & (fi < end); lt = v & (fi >= end + 3)
                if dv.sum() >= 1:
                    w = np.where(fi[dv] < e0 + 8, 3.0, 1.0); tt = (fi[dv] - e0) * 0.01; dd = np.clip(d[dv], -25, 25)
                    if dv.sum() >= 6 and tt.max() - tt.min() > 0.05:
                        c1, c0 = np.polyfit(tt, dd, 1, w=w); c0 = c0 + c1 * 0.02
                        if not tail and tt.max() > 0.5:      # long ringers: keep the attack right, then fit the slope
                            c0 = float(np.average(dd[tt < 0.12], weights=w[tt < 0.12])) if (tt < 0.12).sum() else c0
                    else: c0, c1 = float(np.average(dd, weights=w)), None
                    acc.setdefault((p, tb, b), []).append((float(c0), None if c1 is None else float(c1), owner[b])); tot.append((float(c0), bp))
                if tail and lt.sum() >= 3 and b >= 2: late_d.append((b, fi[lt], d[lt]))
            if p == "snare" and tb == "alt":
                hf = [float(np.mean(np.clip(D[act][:, 16:], -25, 25)))] if act.sum() else []
                if hf: wire.append((u, float(np.mean(hf))))
                lo_sl = [acc[(p, tb, b)][-1][1] for b in range(1, 8) if (p, tb, b) in acc and acc[(p, tb, b)][-1][1] is not None]
                if lo_sl: sdec.append((1 - u, float(np.mean(lo_sl))))
            if tb == "alt2":
                sl2 = [acc[(p, tb, b)][-1][1] for b in range(6, NB) if (p, tb, b) in acc and acc[(p, tb, b)][-1][1] is not None]
                if sl2: chick.append(float(np.mean(sl2)))
                chick_dl.append((t_on(ar.mean(1), 0.3) - t_on(ac.mean(1), 0.3)) * 1000)
            if tot:
                wts = 10 ** (np.array([x[1] for x in tot]) / 20)      # half attack residual, half the bench's level residual
                lv.setdefault((p, tb), []).append((u, 0.5 * float(np.sum(wts * [x[0] for x in tot]) / wts.sum()) + 0.5 * float(fr["rms"] - fc["rms"] - g)))
            if late_d:
                room.setdefault(p, []).append(float(np.mean(np.concatenate([np.clip(x[2], -20, 20) for x in late_d]))))
                for gi, (x, y) in enumerate(((2, 5), (5, 15), (15, NB))):
                    q = [(a_, b_) for bb, a_, b_ in late_d if x <= bb < y]
                    if q:
                        tt = np.concatenate([a_ for a_, _ in q]) * 0.01; dd = np.concatenate([np.clip(b_, -20, 20) for _, b_ in q])
                        if len(tt) >= 12 and tt.max() - tt.min() > 0.15: rt[gi].append(float(np.polyfit(tt, dd, 1)[0]))
            if tb == "half": half.append(float(np.mean([x[1] for k, v_ in acc.items() if k[0] == p and k[1] == "half" for x in v_ if x[1] is not None] or [0.0])))
            if tb in ("field", "alt"):
                (pr, sr), (pc_, sc) = stereo(ar, on), stereo(ac, on); st.setdefault(p, []).append((pr - pc_, sr - sc))
                dl.setdefault(p, []).append((t_on(ar.mean(1)) - t_on(ac.mean(1))) * 1000)
        if "band" in do:
            for (p, tb, b), v in acc.items():
                if tb == "half": continue
                S = pcs[p]; gd = float(np.mean([x[0] for x in v])); sl = [x[1] for x in v if x[1] is not None]; own = float(np.mean([x[2] for x in v]))
                key = {"field": "field_db", "alt": "alt_db", "alt2": "alt2_db"}[tb]; tk = {"field": "field_t60", "alt": "alt_t60"}.get(tb)
                owned = S.get("own", [False] * NB)[b] and not (p == "hat" and tb != "field")
                if p == "snare" and tb == "alt" and b < 4: continue
                if not owned:
                    S[key][b] = clampf(S[key][b] + clampf(gain_k * gd, -12, 12), -200, 10 if (p == 'snare' and tb == 'alt') else -12)
                    if tk and sl and not (p == "snare" and tb == "alt"):
                        S[tk][b] = 60 / clampf(60 / S[tk][b] - gain_k * float(np.mean(sl)), 60 / 14, 60 / 0.012)
                else:
                    for md in S["modes"]:
                        if EDGE[b] <= md[0] < EDGE[b + 1]:
                            md[2] = clampf(md[2] + clampf(gain_k * gd, -10, 10), -160, -6)
                            if sl: md[1] = 60 / clampf(60 / md[1] - gain_k * float(np.mean(sl)), 60 / 14, 60 / 0.02)
        if "vel" in do:
            for (p, tb), v in lv.items():
                if tb == "half" or len({round(x[0], 2) for x in v}) < 2: continue
                top = max(x[0] for x in v); rh = float(np.mean([x[1] for x in v if x[0] > top - 0.02])); rows = []; rhs = []
                for u, r in v:
                    if u > top - 0.02: continue
                    ws = max(0.0, (0.667 - u) / 0.397); wm = (1 - u) / 0.333 if u >= 0.667 else 1 - ws; rows.append([wm, ws]); rhs.append(r - rh)
                A = np.array(rows); S = pcs[p]
                if A[:, 1].max() > 0.3:
                    dm, ds = np.linalg.lstsq(A, np.array(rhs), rcond=None)[0]; S["vel"][1] = clampf(S["vel"][1] + 0.7 * dm, -40, -0.5); S["vel"][0] = clampf(S["vel"][0] + 0.7 * ds, -60, S["vel"][1])
                else:
                    dm = float(np.sum(A[:, 0] * rhs) / np.sum(A[:, 0] ** 2)); S["vel"][1] = clampf(S["vel"][1] + 0.7 * dm, -40, -0.5); S["vel"][0] = 2.2 * S["vel"][1]
        if "vel" in do and len({round(x[0], 2) for x in wire}) >= 2:
            # the wires have their own velocity anchors (MIDI 85 -> aux[3], MIDI 35 -> aux[5]), in dB on top of the head's law
            top = max(x[0] for x in wire); rh = float(np.mean([x[1] for x in wire if x[0] > top - 0.02])); rows = []; rhs = []
            for u, r in wire:
                if u > top - 0.02: continue
                ws = max(0.0, (0.667 - u) / 0.397); wm = (1 - u) / 0.333 if u >= 0.667 else 1 - ws; rows.append([wm, ws]); rhs.append(r - rh)
            A = np.array(rows); ax = pcs["snare"]["aux"]
            if A[:, 1].max() > 0.3:
                dm, ds = np.linalg.lstsq(A, np.array(rhs), rcond=None)[0]; ax[3] = clampf(ax[3] + 0.6 * dm, -30, 6); ax[5] = clampf(ax[5] + 0.6 * ds, -50, 6)
            else:
                ax[3] = clampf(ax[3] + 0.6 * float(np.sum(A[:, 0] * rhs) / np.sum(A[:, 0] ** 2)), -30, 6); ax[5] = 2.2 * ax[3]
        if "vel" in do and len({round(x[0], 2) for x in sdec}) >= 2:
            x = np.array([q[0] for q in sdec]); y = np.array([q[1] for q in sdec]); k = float(np.polyfit(x, y, 1)[0])     # dB/s of extra decay per unit (1 - v)
            pcs["snare"]["aux"][4] = clampf(pcs["snare"]["aux"][4] - 0.5 * k / 90.0, 0.0, 3.0)
        if "band" in do and chick: pcs["hat"]["aux"][5] = clampf(pcs["hat"]["aux"][5] * math.exp(clampf(float(np.mean(chick)) / 80, -0.4, 0.4)), 0.2, 30)
        if "delay" in do and chick_dl: pcs["hat"]["aux"][6] = clampf(pcs["hat"]["aux"][6] + 0.8 * float(np.mean(chick_dl)), 0, 60)
        if "room" in do:
            for p, v in room.items(): pcs[p]["room_db"] = clampf(pcs[p]["room_db"] + clampf(0.7 * float(np.mean(v)), -6, 6), -70, 20)
            for q in PIECES[12:]: pcs[q]["room_db"] = pcs["hat"]["room_db"]
            for gi in range(3):
                if len(rt[gi]) >= 3: K["room"][gi] = 60 / clampf(60 / K["room"][gi] - 0.3 * float(np.median(rt[gi])), 60 / 2.5, 60 / 0.3)
        if half and "band" in do: pcs["hat"]["aux"][0] = clampf(pcs["hat"]["aux"][0] * (1 + clampf(float(np.mean(half)) / 60, -0.15, 0.15)), 0.05, 0.95)
        if "stereo" in do:
            for p, v in st.items():
                S = pcs[p]; S["pan_db"] = clampf(S["pan_db"] + 0.8 * float(np.mean([x[0] for x in v])), -12, 12)
                S["width"] = clampf(S["width"] * 10 ** (clampf(float(np.mean([x[1] for x in v])), -8, 8) / 20 * 0.6), 0.005, 4.0)
                if not isdrum(p): S["mwidth"] = min(S["width"], 1.5)
        if "delay" in do:
            for p, v in dl.items(): pcs[p]["delay_ms"] = clampf(pcs[p]["delay_ms"] + 0.8 * float(np.mean(v)), 0, 30)
        if verbose: print(kit, "gain %.1f" % g, "room", [round(x, 2) for x in K["room"]], {p: round(float(np.mean(v)), 1) for p, v in room.items()})
    return P

def build():
    r = subprocess.run(["cargo", "build", "--release", "--jobs", "2"], cwd=ROOT, capture_output=True, text=True)
    if r.returncode: sys.exit(r.stderr[-3000:])

def score(fit_only=True):
    """Bench summary over exactly the clips the fit may use."""
    res = B.run({"drums"}, jobs=2, fit_only=False); out = {}
    for k, v in res.items():
        names = {f for f, _, _, _ in clips(k)}; cl = [c for f, c in v["clips"].items() if f in names]
        out[k] = {m: float(np.mean([abs(c[m]) for c in cl])) for m in ("spec", "atk", "env", "level", "sm")}
    return out

def line(sm): return "  ".join(f"{k.split('_')[0][:3]} spec {s['spec']:.2f} atk {s['atk']:.2f} env {s['env']:.2f} lvl {s['level']:.2f} sm {s['sm']:.1f}" for k, s in sm.items())

if __name__ == "__main__":
    sys.argv = [x for x in sys.argv if not x.startswith("--")]; cmd = sys.argv[1]
    if cmd == "init": init(); emit(json.load(open(PJ)))
    elif cmd == "emit": emit(json.load(open(PJ)))
    elif cmd == "iter":
        # guarded descent: a stage's update is kept for a kit only if that kit's fit-clip objective improves
        P = json.load(open(PJ)); obj = lambda sm: sm["spec"] + 0.5 * sm["atk"] + 0.15 * sm["env"] + 0.15 * sm["level"]
        stages = [("band", "vel"), ("room",), ("band",), ("stereo", "delay")] if len(sys.argv) < 4 else [tuple(sys.argv[3].split(","))]
        emit(P); build(); best = score(); step = {k: 0.7 for k in KITS}; allk = list(KITS)
        for it in range(int(sys.argv[2]) if len(sys.argv) > 2 else 1):
            st = stages[it % len(stages)]; Q = copy.deepcopy(P)
            for k in allk:
                KITS[:] = [k]; Q = iterate(Q, do=st, gain_k=step[k])
            KITS[:] = allk; emit(Q); build(); sc = score(); msg = []
            for k in allk:
                if obj(sc[k]) < obj(best[k]) - 0.003: P[k] = Q[k]; best[k] = sc[k]; step[k] = min(0.7, step[k] * 1.15); msg.append("+")
                else: step[k] = max(0.15, step[k] * 0.6); msg.append("-")
            json.dump(P, open(PJ, "w"), indent=0); print(it, ",".join(st), "".join(msg), line(best), flush=True)
        emit(P); build()
    elif cmd == "show":
        kit = sys.argv[2]; import re
        cl = [x for x in clips(kit, fit_only=True) if re.search(sys.argv[3], x[0])]
        aud = render([(kit, c) for _, c, _, _ in cl])
        for (f, c, p, tb), ac in zip(cl, aud):
            ar, Er = ref(c); 