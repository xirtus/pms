#!/usr/bin/env python3
"""Smooth the guitar release fit (flesh cutoff `fc`, nail share `r`) without changing what it sounds like.

The release spectrum of a pluck is (1 - r) * flesh(fc) + r * nail(15 kHz). Many (fc, r) pairs give the
same spectrum: a bright flesh with no nail (fc 6 kHz, r -50 dB) sounds like a soft flesh with a full
nail (fc 60 Hz, r -0.4 dB). The per-anchor reference fit picked whichever pair it landed on first, so
neighbouring anchors jump between the two branches (`6153 -> 579 -> 60 Hz`). `plucked.rs` interpolates
fc and r linearly between anchors, so a note between two anchors on different branches gets a release
that is darker than both of them (D#3/E3 were 4-5 dB too dark at 3 kHz, F2 6 dB).

This tool refits every anchor to the same release spectrum (partials up to 8 kHz, at four velocities,
with the run-time velocity laws for fc and r) while holding fc and r close to their neighbours, then
prints (or writes) the new rows. The default (--lam 0.5) keeps every anchor's release within 0.25 dB at every velocity, except
B3 (0.7 dB: leaving the 60 Hz extreme costs that much at pp), and removes the degenerate extremes (fc 60 Hz, r -50 dB). --blend > 0 also asks notes between anchors
to sit between their neighbours' releases; that smooths further but moves the anchors by up to 2 dB
and scored worse on the held-out Pianoteq notes (spec_ho +0.08), so it is off by default.

Usage: smooth_release_fit.py [--lam 0.5] [--blend 0] [--write]
"""
import argparse, os, re
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SRC = os.path.join(ROOT, "src", "plucked.rs")
TABLES = ("FIT_CLASSICAL_GUITAR", "FIT_GUITAR_ARPEGGIOS")
NAIL_HZ = 15_000.0


def release_db(f, fc, r_db):
    """Same formula as `Pluck::plain` in plucked.rs."""
    r = min(10 ** (r_db / 20), 1.0)
    def h(c):
        x = f / c; m = 1 + x * x
        return (1 - x * x) / m ** 2, -2 * x / m ** 2
    a, b = h(fc), h(NAIL_HZ)
    return 20 * np.log10(np.maximum(np.hypot((1 - r) * a[0] + r * b[0], (1 - r) * a[1] + r * b[1]), 1e-3))


def row(text, name, key):
    m = re.search(rf"static {name}: Fit = Fit \{{.*?\b{key}: &\[([^\]]*)\]", text, re.S)
    return [float(v) for v in m.group(1).split(",")]


def refit(an, fc, r, lam, kap, rv, blend=0.0):
    """Match each anchor's release spectrum at every velocity, as `pluck_cfg` plays it: the cutoff is
    fc * vel^kap and the nail share r + rv * (vel - 0.7) dB, so two pairs that agree at one velocity
    must also agree when both move."""
    an, L = np.asarray(an), len(an)
    vels = [(v ** kap, rv * (v - 0.7)) for v in (0.25, 0.45, 0.709, 1.0)]
    curves = []
    for n, c, rd in zip(an, fc, r):
        f0 = 440 * 2 ** ((n - 69) / 12)
        f = f0 * np.arange(1, int(8000 / f0) + 1)
        curves.append((f, [release_db(f, c * k, rd + dr) for k, dr in vels]))
    dn = np.sqrt(np.diff(an))

    def res(p):
        lc, rd = p[:L], p[L:]
        out = [release_db(f, np.exp(lc[i]) * k, rd[i] + dr) - mk for i, (f, m) in enumerate(curves) for (k, dr), mk in zip(vels, m)]
        out.append(2 * lam * np.diff(lc / np.log(2)) / dn)  # octaves per sqrt(semitone)
        out.append(2 * lam * np.diff(rd / 6) / dn)          # 6 dB steps per sqrt(semitone)
        # Notes between two anchors get linearly interpolated fc and r at run time: their release
        # should sit between the two anchors' releases (a dB blend), never darker or brighter than both.
        for i in range(L - 1 if blend > 0 else 0):
            for t in (0.25, 0.5, 0.75):
                n = an[i] + t * (an[i + 1] - an[i]); f0 = 440 * 2 ** ((n - 69) / 12)
                f = f0 * np.arange(1, int(8000 / f0) + 1)
                c = np.exp(lc[i]) + t * (np.exp(lc[i + 1]) - np.exp(lc[i])); r_ = rd[i] + t * (rd[i + 1] - rd[i])
                for k, dr in vels:
                    want = (1 - t) * release_db(f, np.exp(lc[i]) * k, rd[i] + dr) + t * release_db(f, np.exp(lc[i + 1]) * k, rd[i + 1] + dr)
                    out.append(blend * (release_db(f, c * k, r_ + dr) - want) / np.sqrt(len(f)))
        return np.concatenate(out)

    lo = np.r_[np.full(L, np.log(60.0)), np.full(L, -50.0)]
    hi = np.r_[np.full(L, np.log(15_000.0)), np.zeros(L)]
    p = np.clip(np.r_[np.log(fc), r], lo, hi)  # start from the reference fit itself
    mu = 1e-2
    for _ in range(400):  # Levenberg-Marquardt with box clamping
        e = res(p); J = np.empty((len(e), len(p)))
        for j in range(len(p)):
            d = np.zeros_like(p); d[j] = 1e-6; J[:, j] = (res(p + d) - e) / 1e-6
        step = np.linalg.solve(J.T @ J + mu * np.eye(len(p)), -J.T @ e)
        q = np.clip(p + step, lo, hi)
        if (res(q) ** 2).sum() < (e ** 2).sum():
            p, mu = q, mu * 0.5
            if np.abs(step).max() < 1e-7: break
        else:
            mu *= 4
    nfc, nr = np.exp(p[:L]), p[L:]
    dev = [max(np.abs(release_db(f, nfc[i] * k, nr[i] + dr) - mk).max() for (k, dr), mk in zip(vels, m)) for i, (f, m) in enumerate(curves)]
    return nfc, nr, dev


def main():
    P = argparse.ArgumentParser(); P.add_argument("--lam", type=float, default=0.5); P.add_argument("--blend", type=float, default=0.0); P.add_argument("--write", action="store_true"); a = P.parse_args()
    text = open(SRC).read()
    for name in TABLES:
        an, fc, r = row(text, name, "an"), row(text, name, "fc"), row(text, name, "r")
        num = lambda key: float(re.search(rf"static {name}: Fit = Fit \{{.*?\b{key}: ([-0-9.e]+)", text, re.S).group(1))
        nfc, nr, dev = refit(an, fc, r, a.lam, num("kap"), num("rv"), a.blend)
        fc_s = ", ".join(f"{v:.5g}" for v in nfc); r_s = ", ".join(f"{v:.5g}" for v in nr)
        print(f"{name}\n  fc: [{fc_s}]\n  r:  [{r_s}]\n  max release-spectrum change at anchors (dB): {', '.join(f'{d:.2f}' for d in dev)}")
        if a.write:
            m = re.search(rf"static {name}: Fit = Fit \{{.*?\n\}};", text, re.S)
            block = re.sub(r"\bfc: &\[[^\]]*\]", f"fc: &[{fc_s}]", m.group(0), count=1)
            block = re.sub(r"\br: &\[[^\]]*\]", f"r: &[{r_s}]", block, count=1)
            text = text[:m.start()] + block + text[m.end():]
    if a.write:
        open(SRC, "w").write(text)


if __name__ == "__main__":
    main()
