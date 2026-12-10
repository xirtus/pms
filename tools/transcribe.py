#!/usr/bin/env python3
"""Finds the notes of a plucked or struck phrase by explaining its spectrum with the instrument's own strings.

  transcribe.py ID [CLIP regex] [--write]     prints notes found, and how they differ from the manifest

Every note of the instrument is rendered once by the engine (already matched to the reference, so its
overtones are the right ones). Onsets come from spectral flux; at each onset the new energy, after
subtracting what earlier notes still contribute, is split over all strings by non-negative least squares.
Notes that are only overtones of others stay out because their strings explain nothing extra.
"""
import json, os, re, subprocess, sys
import numpy as np
from scipy.optimize import nnls
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench"))
import bench as B, voice as V
FS = 48000; N = 8192; H = 480; f = np.fft.rfftfreq(N, 1 / FS); LO, HI, BPO = 60.0, 5000.0, 48
ED = LO * 2 ** (np.arange(int(np.log2(HI / LO) * BPO) + 1) / BPO); NN = "C C# D Eb E F F# G Ab A Bb B".split(); nm = lambda n: NN[n % 12] + str(n // 12 - 1)
IX = np.searchsorted(ED, f) - 1


def spec(x, n=N):
    """Power per 1/48 octave, frames centred every 10 ms; low bins narrower than the FFT share their bin."""
    P = 0; w = np.hanning(n); x = np.pad(x, ((0, 0), (n // 2, n)))
    for c in x: P = P + np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(c, n)[::H] * w, axis=1)) ** 2
    out = np.zeros((len(ED) - 1, P.shape[0])); c = np.sqrt(ED[1:] * ED[:-1]); j = np.clip(np.searchsorted(f, c), 1, len(f) - 1); a = ((c - f[j - 1]) / (f[j] - f[j - 1]))[:, None]
    return P.T[j - 1] * (1 - a) + P.T[j] * a


def onsets(x):
    n = 1024; h = 96; w = np.hanning(n); y = np.pad(x, ((0, 0), (n // 2, n))); P = sum(np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(c, n)[::h] * w, axis=1)) for c in y).T; g = np.fft.rfftfreq(n, 1 / FS); P = P[(g > 150) & (g < 9000)]
    L = np.log1p(P / P.max() * 3000); d = np.maximum(L[:, 4:] - L[:, :-4], 0).sum(0); d = np.r_[np.zeros(4), d]; d /= np.sort(d)[-5]; out = []
    for i in range(8, len(d) - 8):
        if d[i] == d[max(0, i - 12):i + 13].max() and d[i] > .12 and d[i] > 2.2 * np.median(d[max(0, i - 150):i + 150]): out.append(((i - 2) * h / FS, float(d[i])))
    return out


def library(i, lo, hi, dur=3.0):
    L = []
    for n in range(lo, hi + 1): L += [f"clip {i} {dur} /tmp/tr_{n}.wav 7", "0 set humanize 0", f"0.0 on {n} 90"]
    subprocess.run([V.exe()], input="\n".join(L), text=True, check=True, capture_output=True); D = {}
    for n in range(lo, hi + 1):
        a = B.load(f"/tmp/tr_{n}.wav").T.astype(float); os.unlink(f"/tmp/tr_{n}.wav"); D[n] = spec(a)
    return D


def transcribe(i, c, D, verbose=False):
    x = B.load(os.path.join(B.REF, c["ref"])).T.astype(float); G = spec(x); fl = G.max() * 1e-6; E = np.zeros_like(G); out = []; on = onsets(x); notes = sorted(D); t_ = [t for t, _ in on]
    for q, (t, s) in enumerate(on):
        # window well after the attack but before the next one when there is room
        nx = t_[q + 1] if q + 1 < len(t_) else t + .5; a = int((t + .085) / .01); b = max(a + 1, int(min(nx + .05, t + .2) / .01)); w = slice(a, min(b, G.shape[1])); g = G[:, w].mean(1); e = E[:, w].mean(1); y = np.sqrt(np.maximum(g - e, 0)); W = 1 / np.sqrt(g + e + fl) ** .7
        k = slice(9, 9 + max(1, w.stop - w.start)); A = np.array([np.sqrt(D[n][:, k].mean(1)) for n in notes]).T; r, _ = nnls(A * W[:, None], y * W); keep = []
        # greedy: strongest explanation first, each note must pay for itself
        R0 = np.linalg.norm(y * W); cur = R0
        for _ in range(7):
            best = None
            for j in np.argsort(-r * np.linalg.norm(A * W[:, None], axis=0))[:14]:
                if j in keep: continue
                z, rr = nnls((A * W[:, None])[:, keep + [j]], y * W)
                if best is None or rr < best[0]: best = (rr, j, z)
            if best is None or best[0] > cur * (.93 if keep else .97): break
            keep.append(best[1]); cur = best[0]; amp = best[2]
        for j, v in zip(keep, amp if keep else []):
            if v < .04: continue
            n = notes[j]; m = min(D[n].shape[1], G.shape[1] - int(t / .01)); E[:, int(t / .01):int(t / .01) + m] += v * v * D[n][:, :m]; out.append((round(t, 3), n, float(v)))
        if verbose: print("%.3f s%.2f" % (t, s), " ".join(f"{nm(notes[j])}:{20*np.log10(v+1e-9):.0f}" for j, v in zip(keep, amp if keep else [])), "left %.2f" % (cur / R0))
    return out


if __name__ == "__main__":
    i = sys.argv[1]; pat = sys.argv[2] if len(sys.argv) > 2 and not sys.argv[2].startswith("--") else "."; cs = {k: c for k, c in V.man[i].items() if k != "_setup" and c["kind"] != "note" and c["events"] and re.search(pat, k)}
    used = [e[2] for c in cs.values() for e in c["events"] if e[1] == "on"]; D = library(i, max(min(used) - 5, 24), min(max(used) + 13, 100))
    for k, c in cs.items(): print("==", k); transcribe(i, c, D, True); print("   manifest:", " ".join("%.2f:%s" % (e[0], nm(e[2])) for e in c["events"] if e[1] == "on"))
