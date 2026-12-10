#!/usr/bin/env python3
"""Measures every overtone of the harp and guitar reference notes and corrects the string model to it.

  partials.py analyse        subband ESPRIT per partial: level, decay, and the second polarization
                             (its level, decay and detune); body modes of the knock from the rest
  partials.py step           render the engine, compare partial by partial, update the tables

Writes src/plucked_partials.rs and src/plucked_knock.bin. Needs numpy, scipy and PMS_REF.
"""
import json, os, pickle, re, struct, subprocess, sys
import numpy as np
from multiprocessing import Pool
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path[:0] = [os.path.join(ROOT, "tools", "bench"), os.path.join(ROOT, "tools", "drums")]
import bench as B, modal as M
FS = 48000; KINDS = ["concert_harp", "celtic_harp", "classical_guitar", "guitar_arpeggios"]; RUST = ["ConcertHarp", "CelticHarp", "ClassicalGuitar", "GuitarArpeggios"]
STORE = os.path.join(ROOT, "tools", "plucked", "partials.json"); CACHE = os.path.expanduser("~/modal/plucked.pkl"); KM = 24
man = B.manifests(); exe = lambda: os.path.join(os.environ.get("CARGO_TARGET_DIR", ROOT + "/target"), "release", "pms_bench")


def clips(): return [(i, int(c["note"]), k, c) for i in KINDS for k, c in man[i].items() if k != "_setup" and re.search("grid|_note_", k) and not (i == "concert_harp" and c["note"] < 30)]  # the lowest C is too slow to resolve


def start(x, note=48):
    """The instant the string is let go: the finger's touch and push come up to 100 ms earlier and are much quieter."""
    X = np.fft.rfft(x); f = np.fft.rfftfreq(x.shape[1], 1 / FS); y = np.fft.irfft(X * (f > np.clip(3 * 440 * 2 ** ((note - 69) / 12), 800, 3000)) * (f < 12000), x.shape[1]); e = np.sqrt(np.convolve((y ** 2).sum(0), np.ones(48) / 48, "same")); i = int(np.argmax(e > .22 * e.max()))
    while i > 0 and e[i - 1] < e[i]: i -= 1
    return i


def partials(x, note, hold):
    """[(k, f, sigma, energy dB 20-400 ms, pol2 signed level, pol2 sigma, pol2 f)] for one note from its onset."""
    x = x[:, start(x, note):]; n = min(x.shape[1], int(min(hold, 2.6) * FS)); x = x[:, :n]; f0 = 440 * 2 ** ((note - 69) / 12); out = []; prev = f0; inh = 0.0; P = []
    for k in range(1, KM + 1):
        g = (k * f0 * np.sqrt(1 + inh * k * k)) if k > 1 else f0
        if g > 9000: break
        S = np.abs(np.fft.rfft((x[:, 960:960 + min(n - 960, 48000)] * np.hanning(min(n - 960, 48000))), 1 << 17)) ** 2; fr = np.fft.rfftfreq(1 << 17, 1 / FS); w = (fr > g - .3 * f0) & (fr < g + .3 * f0); fp = fr[w][np.argmax(S.sum(0)[w])]
        if k <= 2: f0 = fp / k if abs(1731 * np.log(fp / k / f0)) < 60 else f0
        elif abs(fp / (k * f0) - 1) < .05: inh = max(0, .7 * inh + .3 * ((fp / (k * f0)) ** 2 - 1) / k / k) if k > 3 else max(0, ((fp / (k * f0)) ** 2 - 1) / k / k)
        bw = float(np.clip(.5 * f0, 24, 90)); y = x[:, 720:]; c = M.band_poles(y, fp, bw, min(2.4, y.shape[1] / FS), 8)
        c = [(a, b) for a, b in c if abs(a - fp) < max(5, .012 * fp) and b < 120]
        if not c: out.append(None); continue
        Q = np.array(sorted(c)); A = M.solve(y, Q, ridge=1e-3, early=0.0, late=0.2); e = (np.abs(A) ** 2).sum(0) / (2 * Q[:, 1]) ; o = np.argsort(-e); a = o[0]; t = np.arange(0, 18240) / FS
        z = sum(A[:, [q]] * np.exp((-Q[q, 1] + 2j * np.pi * Q[q, 0]) * t) for q in o[:4]); en = 10 * np.log10((np.abs(z) ** 2).mean() * 2 + 1e-14)
        r = [k, Q[a, 0], Q[a, 1], en, 0.0, 1.0, 0.0]; pp = 0.0
        if len(o) > 1:
            b = o[1]; ch = int(np.argmax(np.abs(A[:, a]))); q = np.sum(A[:, b] * np.conj(A[:, a])) / np.sum(np.abs(A[:, a]) ** 2) * np.exp(((Q[b, 1] - Q[a, 1]) - 2j * np.pi * (Q[b, 0] - Q[a, 0])) * 720 / FS)
            if abs(q) > .03: r[4:] = [float(np.clip(abs(q), 0, 1.2)), float(np.clip(Q[b, 1] / Q[a, 1], .2, 8)), float(np.clip((Q[b, 0] / Q[a, 0] - 1) * 1e4, -150, 150))]; pp = float(np.angle(q))
        r.append(A[:, a] * np.exp(-2j * np.pi * Q[a, 0] * 720 / FS)); r.append(pp); out.append(r)
    return out


def knock(x, note, hold, parts):
    """Body modes under the pluck: what rings for less than about a second and is not a partial."""
    x = x[:, start(x, note):][:, :int(FS * .9)]; P = [(p[1], p[2]) for p in parts if p]; Q = M.poles(x, fmax=10000, bw0=80, order=14, tmax=.8, smax=500); near = np.array([min(abs(q[0] - p[0]) for p in P) < max(6, .025 * q[0]) for q in Q]); body = Q[~near & (Q[:, 1] > np.maximum(5, np.pi * Q[:, 0] / 80))]  # wood has Q below about 80: anything sharper is string
    full = np.array(sorted(P + [(p[1] * (1 + p[6] * 1e-4), p[2] * p[5]) for p in parts if p and p[4]] + [tuple(b) for b in body])); tag = np.array([tuple(f) in {tuple(b) for b in body} for f in full])
    A = M.solve(x, full, ridge=3e-3, early=4.0, lam=40.0); e = (np.abs(A) ** 2).sum(0) / (full[:, 1] + 20) * tag; o = np.sort(np.argsort(-e)[:128]); o = o[tag[o]]
    return full[o], A[:, o]


def attack(x):
    X = np.fft.rfft(x, 4096) if x.shape[1] >= 1 else 0; f = np.fft.rfftfreq(4096, 1 / FS); P = (np.abs(X) ** 2).sum(0); return np.array([10 * np.log10(P[(f >= a) & (f < b)].sum() + 1e-12) for a, b in ((100, 400), (400, 1500), (1500, 5000), (5000, 12000))])


def ref(j):
    i, note, k, c = j; x = B.load(os.path.join(B.REF, c["ref"])).T.astype(float); on, off = [e[0] for e in c["events"] if e[1] in ("on", "off")][:2]; hold = (c["dur"] - on - .1) if "harp" in i else off - on; p = partials(x, note, hold); s = start(x, note); return (i, note), (p, knock(x, note, hold, p), hold, x[:, s:s + 1920])


def ours(j):
    i, note, k, c, hold = j; o = f"/tmp/pl_{os.getpid()}.wav"; L = [f"clip {i} {c['dur']} {o} 2026", "0 set humanize 0"] + [" ".join(map(str, e)) for e in c["events"]]
    subprocess.run([exe()], input="\n".join(L), text=True, check=True, capture_output=True); x = B.load(o).T.astype(float); os.unlink(o); s = start(x, note); return (i, note), (partials(x, note, hold), x[:, s:s + 1920])


def tables(T):
    with open(os.path.join(ROOT, "src", "plucked_partials.rs"), "w") as h:
        h.write("// Generated by tools/plucked/partials.py and glean.py. Do not edit by hand.\n// Per partial: level dB, loss dB/s; second polarization: signed level, loss ratio, detune 1e-4; starting phase, phase of the second; pitch against the pure harmonic, cents; left-minus-right share, in step and a quarter turn ahead.\nuse super::{NoteTable, PluckedKind};\n\npub(super) fn table(kind: PluckedKind) -> &'static [NoteTable] {\n    match kind {\n")
        for i, r in zip(KINDS, RUST):
            h.write(f"        PluckedKind::{r} => &[\n"); [h.write(f"            ({n}.0, &[{', '.join('[' + ', '.join('%.3f' % v for v in (q + [0.0] * 3)[:10]) + ']' for q in T[i][n])}]),\n") for n in sorted(T[i], key=int)]; h.write("        ],\n")
        h.write("    }\n}\n")


def emit(T, R):
    tables(T)
    out = []
    for (i, n), (p, (Q, A), hold, _) in sorted(R.items(), key=lambda z: (KINDS.index(z[0][0]), z[0][1])):
        o = np.argsort(-Q[:, 1]); Q, A = Q[o], A[:, o]; out.append(struct.pack("<4I", KINDS.index(i), n, 90, len(Q)) + np.zeros(M.NB, "<f4").tobytes() + np.column_stack([Q, A[0].real, A[0].imag, A[1].real, A[1].imag]).astype("<f4").tobytes())
    open(os.path.join(ROOT, "src", "plucked_knock.bin"), "wb").write(struct.pack("<I", len(out)) + b"".join(out)); json.dump(T, open(STORE, "w"), separators=(",", ":"))


def main():
    J = clips()
    if sys.argv[1] == "analyse":
        with Pool(4) as p: R = dict(p.map(ref, J, 1))
        pickle.dump(R, open(CACHE, "wb")); T = {i: {} for i in KINDS}
        for (i, n), (p, kn, *_) in R.items(): T[i][str(n)] = [[0.0, round(8.686 * q[2], 3)] + q[4:7] + [0.0, q[8]] if q else [0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0] for q in p]; print(i, n, len(p), "partials,", len(kn[0]), "body modes; pairs", sum(1 for q in p if q and q[4]))
        return emit(T, R)
    R = pickle.load(open(CACHE, "rb")); T = json.load(open(STORE))
    with Pool(4) as p: O = dict(p.map(ours, [(*j, R[(j[0], j[1])][2]) for j in J], 1))
    O2 = {k: v[1] for k, v in O.items()}; O = {k: v[0] for k, v in O.items()}
    for i in KINDS:
        D = {n: [(q, o) for q, o in zip(R[(i, int(n))][0], O[(i, int(n))])] for n in T[i] if (i, int(n)) in R}; off = np.median([q[3] - o[3] for n in D for q, o in D[n][:6] if q and o]); g = []; s = []
        for n in D:
            for k, (q, o) in enumerate(D[n]):
                if not q or not o: continue
                d = q[3] - o[3] - off; s.append(abs(np.log(q[2] / o[2]))); g.append(abs(d)); T[i][n][k][0] = round(float(np.clip(T[i][n][k][0] + .85 * np.clip(d, -12, 12), -30, 24)), 2)
        print("%-18s level off %.2f dB, decay off %.0f%%, makeup %.1f dB" % (i, np.mean(g), 100 * np.median(s), off))
        for n in D:  # starting phases, up to one common delay
            c = [(k, q[1], np.sum(q[7] * np.conj(o[7]))) for k, (q, o) in enumerate(D[n]) if q and o and abs(q[1] / o[1] - 1) < .004]
            if len(c) < 3: continue
            f = np.array([x[1] for x in c]); z = np.array([x[2] for x in c]); z = z / np.abs(z) * np.abs(z) ** .25; ts = np.arange(-.004, .004, 1e-5); tau = ts[np.argmax(np.abs((z[None] * np.exp(-2j * np.pi * ts[:, None] * f)).sum(1) + 0))]; tau = ts[np.argmax(np.real((z[None] * np.exp(-2j * np.pi * ts[:, None] * f)).sum(1)))]
            for (k, _, _), d in zip(c, np.angle(z * np.exp(-2j * np.pi * tau * f))): T[i][n][k][5] = round(float((T[i][n][k][5] + d + np.pi) % (2 * np.pi) - np.pi), 3)
        E = []
        for n in D:
            a, b = attack(R[(i, int(n))][3]), attack(O2[(i, int(n))]); E.append(a - b - off)
        E = np.median(E, 0); print("   first 40 ms, reference minus ours by band (0.1-0.4, 0.4-1.5, 1.5-5, 5-12 kHz):", np.round(E, 1))
    emit(T, R)


if __name__ == "__main__": main()
