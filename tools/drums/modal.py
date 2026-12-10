#!/usr/bin/env python3
"""Experimental modal analysis of the reference hits -> src/drums_modes.bin.

Each struck piece becomes up to a few hundred damped modes (frequency, decay, complex radiation
to the left and right microphone). Poles come from subband ESPRIT shared by both channels, the
amplitudes from one exact least-squares solve over all modes. What the modes cannot explain is
summarised as a per-band noise share. No audio is stored.

  modal.py                identify what is not cached and write the table
  modal.py calibrate      render the kits and trim the noise bands to what the modes leave over
                          needs numpy and scipy; PMS_REF points at ref/
"""
import json, os, pickle, re, struct, subprocess, sys, time
import numpy as np, scipy.linalg as sl
from multiprocessing import Pool
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")); sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))
import bench
FS = 48000; NB = 24; KITS = ["studio_kit", "metal_kit", "extreme_kit"]
# sound ids shared with src/drums_modes.rs
SND = dict(kick=0, kick2=1, snare=2, rim=3, stick=4, tom41=5, tom43=6, tom45=7, tom47=8, tom48=9, tom50=10, hat_closed=11, hat_chick=12,
           hat_half=13, hat_open=14, crash1=15, crash2=16, ride=17, bell=18, splash=19, china=20)
PAT = [("kick", r"kick1?(_m36)?_v040"), ("kick", r"kick1?(_m36)?_v085"), ("snare", r"snare_v035"), ("snare", r"snare_v085"), ("kick", r"kick1?(_m36)?_v125"), ("kick2", r"kick2"), ("snare", r"snare_v125"), ("rim", "rimshot"), ("stick", "sidestick"),
       ("tom41", "tom.*_m41"), ("tom43", "tom.*_m43"), ("tom45", "tom.*_m45"), ("tom47", "tom.*_m47"), ("tom48", "tom.*_m48"), ("tom50", "tom.*_m50"),
       ("hat_closed", "hihat_closed"), ("hat_chick", "pedal_chick"), ("hat_half", "half_open"), ("hat_open", "wide_open"), ("crash1", "crash1"),
       ("crash2", "crash2"), ("ride", "ride_bow"), ("bell", "ride_bell"), ("splash", "splash"), ("china", "china_m52")]
def budget(s): return 1024 if s in ("crash1", "crash2", "china", "hat_open") else 768 if s in ("hat_half", "splash") else 448 if s == "ride" else 384 if s in ("bell", "snare") else 320 if s.startswith("hat") or s in ("rim", "stick") else 192


def band_poles(x, fc, bw, T, order):
    D = int(FS // (bw * 1.6)); n = np.arange(x.shape[1]); L = 8 * D + 1
    h = np.hanning(L + 2)[1:-1] * np.sinc((np.arange(L) - L // 2) * bw / FS); h /= h.sum(); ys = []; nf = 1 << int(np.ceil(np.log2(x.shape[1] + L)))
    for c in x: ys.append(np.fft.ifft(np.fft.fft(c * np.exp(-2j * np.pi * fc / FS * n), nf) * np.fft.fft(h, nf))[L // 2:L // 2 + len(c)][::D])
    r = FS / D; N = min(len(ys[0]), int(T * r)); K = min(N // 2, 220)
    H = np.concatenate([np.lib.stride_tricks.sliding_window_view(y[:N], K).T for y in ys], 1); U, s, _ = np.linalg.svd(H @ H.conj().T); s = np.sqrt(s)
    p = min(order, int(np.sum(s > s[0] * 1e-3)), K - 1); V = U[:, :p]; w = np.linalg.eigvals(np.linalg.lstsq(V[:-1], V[1:], rcond=None)[0])
    return [(a, b) for a, b in zip(fc + np.angle(w) * r / 2 / np.pi, -np.log(np.abs(w) + 1e-12) * r) if fc - bw / 2 <= a < fc + bw / 2 and b > 0.5]


def poles(x, fmin=30, fmax=18000, bw0=80, order=16, tmax=2.2, smax=900):
    P = []; f = fmin
    while f < fmax:
        bw = max(60, bw0 * (1 + f / 6000)); P += band_poles(x, f + bw / 2, bw, tmax, order); f += bw
    P = np.array(P); P = P[P[:, 1] < smax]; return P[np.argsort(P[:, 0])]


def solve(x, P, ridge=3e-3, early=3.0, lam=80.0, late=1.0):
    """All amplitudes at once: the Gram matrix of damped sinusoids is a geometric sum. The weight
    exp(-2 late t) + early^2 exp(-2 lam t) makes the first milliseconds count."""
    n = min(x.shape[1], int(2.6 * FS)); x = x[:, :n]; M = len(P); p = (-P[:, 1] + 2j * np.pi * P[:, 0]) / FS; q = np.conj(p)
    G1 = np.zeros((M, M), complex); G2 = np.zeros((M, M), complex); b = np.zeros((2, M), complex); geo = lambda z: (1 - np.exp(z * n)) / (1 - np.exp(z))
    for w, l in ((1.0, late), (early ** 2, lam)): G1 += w * geo(q[:, None] + p[None] - 2 * l / FS); G2 += w * geo(p[:, None] + p[None] - 2 * l / FS)
    t = np.arange(n); xw = x * (np.exp(-2 * late * t / FS) + early ** 2 * np.exp(-2 * lam * t / FS)); B = 4096
    for c in range(0, M, 256):
        e = np.exp(q[c:c + 256, None] * np.arange(B))
        for s in range(0, n, B): m = min(B, n - s); b[:, c:c + 256] += (xw[:, s:s + m] @ e[:, :m].T) * np.exp(q[c:c + 256] * s)
    C = -0.5 * (np.imag(G2) + np.imag(G1)); H = np.block([[.5 * np.real(G1 + G2), C], [C.T, .5 * np.real(G1 - G2)]]); d = np.sqrt(np.diag(H))
    H = H / d[:, None] / d[None]; H[np.diag_indices_from(H)] += ridge; v = sl.solve(H, (np.concatenate([b.real, b.imag], 1) / d).T, assume_a="pos").T / d
    return v[:, :M] + 1j * v[:, M:]


def synth(P, A, n):
    t = np.arange(n) / FS; y = np.zeros((2, n))
    for (f, s), a in zip(P, A.T): m = min(n, int(FS * 9 / s) + 1); y[:, :m] += np.real(a[:, None] * np.exp((-s + 2j * np.pi * f) * t[:m]))
    return y


def identify(x, maxm, dense=False):
    # a crash starts 30 dB below its peak: weigh the first milliseconds by how quiet they are, or the fit ignores them
    e0 = (x[:, :480] ** 2).sum() + 1e-20; early = float(np.clip(np.sqrt(.15 * (x[:, :FS] ** 2).sum() / e0), 3, 40))
    P = poles(x, bw0=60, order=20) if dense else poles(x); A = solve(x, P, early=early)
    while len(P) > maxm:
        e = (np.abs(A) ** 2).sum(0) * (.5 / (P[:, 1] + 1) + 4.5 / (P[:, 1] + 80)); c = np.concatenate([[0], np.cumsum(e)])
        lo = np.searchsorted(P[:, 0], P[:, 0] * .89 - 30); hi = np.searchsorted(P[:, 0], P[:, 0] * 1.12 + 30); r = e / ((c[hi] - c[lo]) + 1e-30) ** .6
        k = np.sort(np.argsort(-r)[:max(maxm, int(len(P) * .75))]); P = P[k]; A = solve(x, P, early=early)
    return P, A


def onset(x):
    e = np.abs(x).max(0); return max(0, int(np.argmax(e > max(e.max() * .01, 1e-4))) - 2)


def one(job):
    kit, snd, clip, path, vel = job; a = bench.load(path); a = a if a.shape[0] > 2 else a.T; x = a.T.astype(float); o = onset(x); x = x[:, o:]
    P, A = identify(x, budget(snd), budget(snd) > 700); y = synth(P, A, x.shape[1]); r = x - y; n = min(x.shape[1], FS); f = np.fft.rfftfreq(n, 1 / FS); off = []
    X, Rr = (sum(np.abs(np.fft.rfft(c[:n])) ** 2 for c in z) for z in (x, r)); mel = lambda h: 2595 * np.log10(1 + h / 700); st = (mel(16000) - mel(35)) / 49; m = (mel(f) - mel(35)) / st
    for b in range(NB): k = (m >= 2 * b + .5) & (m < 2 * b + 2.5); off.append(float(np.clip(10 * np.log10((Rr[k].sum() + 1e-20) / (X[k].sum() + 1e-20)), -40, 0)))
    g = lambda z: bench.realism(z.T); qr, qs = g(x), g(y); rd = lambda s, e: 10 * np.log10((r[:, s:e] ** 2).sum() / ((x[:, s:e] ** 2).sum() + 1e-20))
    msg = f"{kit[:7]} {snd:10s} {len(P):3d} resid 5ms {rd(0,240):6.1f} .5s {rd(240,24000):6.1f}  crest {qr['crest']:.1f}/{qs['crest']:.1f} line {np.round(qr['line'],1)} {np.round(qs['line'],1)}"
    return KITS.index(kit), SND[snd], vel, o, off, P, A, msg


def jobs_of(man):
    out = []
    for kit in KITS:
        for s, pat in PAT:
            for c, d in man[kit].items():
                if re.search(pat, c) and "groove" not in c and "roll" not in c: out.append((kit, s, c, os.path.join(bench.REF, d["ref"]), int(re.search(r"_v(\d+)", c)[1]))); break
    return out


CACHE = os.path.expanduser("~/modal/cache"); key = lambda j: f"{CACHE}/{j[0]}_{j[1]}_{j[4]}.pkl"; TRIM = os.path.join(ROOT, "tools", "drums", "modal_trim.json")


def write(jobs):
    trim = json.load(open(TRIM)) if os.path.exists(TRIM) else {}; out = [struct.pack("<I", len(jobs))]
    for j in jobs:
        k, s, vel, o, off, P, A, _ = pickle.load(open(key(j), "rb")); i = np.argsort(-P[:, 1]); P, A = P[i], A[:, i]; off = np.array(off) + trim.get(j[0] + "/" + j[2], 0)
        out.append(struct.pack("<4I", k, s, vel, len(P)) + np.array(off, "<f4").tobytes() + np.column_stack([P, A[0].real, A[0].imag, A[1].real, A[1].imag]).astype("<f4").tobytes())
    b = b"".join(out); open(os.path.join(ROOT, "src", "drums_modes.bin"), "wb").write(b); print(len(jobs), "banks", len(b), "bytes")


def melband(X, f):
    mel = lambda h: 2595 * np.log10(1 + h / 700); st = (mel(16000) - mel(35)) / 49; m = (mel(f) - mel(35)) / st
    return np.array([X[(m >= 2 * b + .5) & (m < 2 * b + 2.5)].sum() for b in range(NB)])


def leftover(a):
    """Band energy of the engine's non-modal layer against what the modes leave of the reference, dB."""
    j, wav, ref = a; k, s, vel, o, off, P, A, _ = pickle.load(open(key(j), "rb")); y, x = ((lambda z: (z if z.shape[0] > 2 else z.T).T)(bench.load(p)) for p in (wav, ref))
    b = synth(P, A, FS); x = x[:, o:o + FS]; m = min(y.shape[1], 3 * FS // 2); nf = 1 << 18; R = np.fft.irfft(sum(np.fft.rfft(y[c, :m], nf) * np.conj(np.fft.rfft(b[c], nf)) for c in (0, 1)), nf); d = int(np.argmax(R[:FS]))
    y = np.pad(y, ((0, 0), (0, FS)))[:, d:d + FS]; g = (y * b).sum() / (b * b).sum(); r = y - g * b; n = min(FS, x.shape[1]); f = np.fft.rfftfreq(n, 1 / FS); e = lambda z: melband(sum(np.abs(np.fft.rfft(c[:n])) ** 2 for c in z), f)
    q = x[:, :n] - b[:, :n]; q = q * (.56 if budget(j[1]) > 700 else 1)  # steady noise under a ringing cymbal is heard as hiss: leave some of the rest out
    return j, d, g, 10 * np.log10((e(q) + 1e-12) / (e(r) + 1e-12)), 10 * np.log10(e(r).sum() / e(x).sum())


def calibrate(jobs, man):
    exe = os.path.join(os.environ.get("CARGO_TARGET_DIR", os.path.join(ROOT, "target")), "release", "pms_bench"); tmp = bench.scratch(); L = []
    for i, j in enumerate(jobs): L += [f"clip {j[0]} {man[j[0]][j[2]]['dur']} {tmp}/{i}.wav 2026", "0 set humanize 0"] + [" ".join(map(str, e)) for e in man[j[0]][j[2]]["events"]]
    subprocess.run([exe], input="\n".join(L), text=True, check=True, capture_output=True); trim = json.load(open(TRIM)) if os.path.exists(TRIM) else {}
    with Pool(4) as p:
        for j, d, g, c, lv in p.imap(leftover, [(j, f"{tmp}/{i}.wav", j[3]) for i, j in enumerate(jobs)]):
            k = j[0] + "/" + j[2]; trim[k] = [round(float(np.clip(a + b, -40, 15)), 2) for a, b in zip(trim.get(k, [0] * NB), np.clip(c, -15, 8))]; print(f"{k:50s} mode gain {20*np.log10(abs(g)+1e-9):5.1f} dB, rest {lv:5.1f} dB, off {np.mean(np.abs(c)):.1f}")
    json.dump(trim, open(TRIM, "w"), separators=(",", ":"))


def main():
    man = bench.manifests(); jobs = jobs_of(man); os.makedirs(CACHE, exist_ok=True)
    if sys.argv[1:] == ["calibrate"]: calibrate(jobs, man); return write(jobs)
    t = time.time(); todo = [j for j in jobs if not os.path.exists(key(j))]
    with Pool(4) as pool:
        for j, r in zip(todo, pool.imap(one, todo)):
            pickle.dump(r, open(key(j), "wb")); print(r[-1], flush=True)
            if time.time() - t > 150: print("more to do"); pool.terminate(); return
    write(jobs)


if __name__ == "__main__": main()
