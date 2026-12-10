#!/usr/bin/env python3
"""Compares whole phrases, where single-note fits can all be right and the music still sounds wrong.

  phrase.py ID|FAMILY ... [REGEX]

Per phrase: distance of the spectrograms (dB, 60 mel bands), balance per octave 63 Hz to 8 kHz (ours minus
reference). Per instrument: how much the last sound wavers as it dies (dB) and how alike left and right are.
Nothing is fitted to these numbers, so they are a fair judge of everything else.
"""
import os, re, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import clone as C
B, V, FS = C.B, C.V, 48000
OCT = [63, 125, 250, 500, 1000, 2000, 4000, 8000]; N = 4096
_f = np.fft.rfftfreq(N, 1 / FS); _mel = lambda v: 2595 * np.log10(1 + v / 700); _ix = np.searchsorted(np.linspace(_mel(60), _mel(12000), 61), _mel(_f)) - 1


def mel(x):
    P = sum(np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(np.pad(c, (0, N)), N)[::960] * np.hanning(N), axis=1)) ** 2 for c in x); return np.array([P[:, _ix == b].sum(1) for b in range(60)])


def job(j):
    i, k, c = j; X = [C.ref(i, c).T.astype(float), C.render(i, c).T.astype(float)]; n = min(x.shape[1] for x in X); X = [x[:, :n] for x in X]; a, b = mel(X[0]), mel(X[1]); b = b * a.sum() / b.sum(); fl = a.max() * 1e-6; far = np.mean(np.abs(10 * np.log10((a + fl) / (b + fl))))
    on = [e[0] for e in c["events"] if e[1] == "on"]; s, m = int(min(on) * FS), int(min(max(on) + 1, n / FS) * FS); f = np.fft.rfftfreq(n, 1 / FS); bal, wob, like = [], [], []
    for x in X:
        F = np.fft.rfft(x); Y = [np.fft.irfft(F * ((f > o / 1.414) & (f < o * 1.414)), n) for o in OCT]; e = np.array([(y[:, s:m] ** 2).sum() for y in Y]); bal.append(10 * np.log10(e / e.sum() + 1e-9)); r, q = [], []
        for y in Y[1:6]:
            z = 10 * np.log10(np.convolve((y ** 2).sum(0), np.ones(2400) / 2400, "same")[int((max(on) + .3) * FS):int(min(max(on) + 3, n / FS - .1) * FS):480] + 1e-13); t = np.arange(len(z)); r.append(np.std(z - np.polyval(np.polyfit(t, z, 3), t)) if len(z) > 50 else np.nan); q.append(np.corrcoef(y[0, s:m], y[1, s:m])[0, 1])
        wob.append(r); like.append(q)
    return i, k, far, bal[1] - bal[0], wob, like


if __name__ == "__main__":
    a = sys.argv[1:]; ids = [i for i in V.man if i in a or C.FAM(i) in a]; pat = next((x for x in a if x not in V.man and x not in {C.FAM(i) for i in V.man}), ".")
    with Pool(4) as p: R = p.map(job, [(i, k, c) for i in ids for k, c in V.man[i].items() if k != "_setup" and c["kind"] != "note" and c["events"] and re.search(pat, k)], 1)
    for i in ids:
        Q = [r for r in R if r[0] == i]
        for r in Q: print("%-18s %-34s far %.1f dB   balance" % (i, r[1][:34], r[2]), " ".join("%5.1f" % v for v in r[3]))
        if Q: w, l = [np.nanmedian(np.array([r[k] for r in Q], float), 0) for k in (4, 5)]; print("%-18s mean far %.2f   waver ref %s ours %s   left/right ref %s ours %s" % (i, np.mean([r[2] for r in Q]), np.round(w[0], 1), np.round(w[1], 1), np.round(l[0], 2), np.round(l[1], 2)))
