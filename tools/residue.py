#!/usr/bin/env python3
"""What is left when the notes are taken out. Splits a solo recording into its notes (every partial that
holds a frequency for longer than a noise peak can) and everything else: breath, bow hair, tonguing, key
and pad clicks, hammer and damper, body knock and the room. Then measures the rest the way PMS models it.

  residue.py split WAV ... [--out DIR] [--min-ms 90] [--f0 HZ]   stems + report.json per file, one line each
  residue.py report WAV ... [--json F]                   the measurements only
  residue.py compare SOFT.wav LOUD.wav                   how the non-note part grows with dynamics
  residue.py selftest                                    a tone with known air and a click; checks the split

Stems (mono mid, input rate; harmonic + residual == input to rounding):
  harmonic   tracked partials only            residual   everything else
  transient  bursts inside the residual       noise      residual minus the bursts (steady air, bow, room)
  residual_x the residual raised to -3 dBFS, for listening

Measurements (all against the harmonic level in the sustain, so they survive any recording gain):
  hnr      harmonic over residual energy in the sustain, dB
  bands    residual level per octave band 63 Hz-16 kHz, dB re the harmonic total, studio floor taken off
  clear    how far the residual stands over the recording's floor (quietest 250 ms with no note, 45 dB under
           the loudest) per band, dB: under ~6 dB the band describes the studio, not the instrument
  half     frequency below which half the residual power lies, Hz (PMS: air_fc, noise_lp, noise_bp)
  slope    tilt of the residual 500 Hz-8 kHz (clear bands only), dB per octave
  pulse    how strongly the noise comes in bursts locked to the cycle, 0..1, with its chance level
           (PMS: noise_sync; anatomy.py calls it pulse too)
  kurt     4th moment of the 1-10 kHz residual: 3 is plain turbulence, much higher means clicks or scrape
  follow   within the note: dB of noise per dB of harmonics, and how closely they move (r)
  pre      ms of residual before the harmonics speak, and its level
  bursts   each transient: start against the nearest note onset (ms, minus = before), peak dB, length,
           centroid, share below 300 Hz (knock, thump) and above 4 kHz (click, chiff)
  release  residual in the first 100 ms after the note stops, dB, and its centroid
compare adds gamma: dB of residual per dB of harmonics between two dynamics (PMS: noise_exp, noise_q), and how
much louder the attack burst got.

Partials are found as spectral peaks that keep their frequency for --min-ms; a noise peak cannot, because a
frame forgets its noise after about one window. The frame (Blackman-Harris, 16 harmonic spacings long) keeps side
lobes 92 dB down, so only +-5 bins around each partial are touched. There each partial is fitted as a sinusoid
(amplitude, phase, frequency) and subtracted, so breath, bow noise and clicks under it keep their own phase and
stay where they happened; what a fast glide leaves over is held to 6 dB above the free bins nearby.
Numpy only, like the rest of tools/.
"""
import json, os, sys, wave
import numpy as np

OCT = [63, 125, 250, 500, 1000, 2000, 4000, 8000, 16000]


# ---- audio ---------------------------------------------------------------------------------------
def load(p):
    """Any PCM or float WAV -> (mono mid, rate). Unlike bench.load it keeps the file's rate."""
    with open(p, "rb") as f:
        b = f.read()
    i, fmt, data = 12, None, b""
    while i + 8 <= len(b):
        cid, n = b[i:i + 4], int.from_bytes(b[i + 4:i + 8], "little")
        if cid == b"fmt ": fmt = b[i + 8:i + 8 + n]
        if cid == b"data": data = b[i + 8:i + 8 + n]; break
        i += 8 + n + (n & 1)
    tag, ch, sr, bits = (int.from_bytes(fmt[a:c], "little") for a, c in ((0, 2), (2, 4), (4, 8), (14, 16)))
    if tag == 0xFFFE: tag = int.from_bytes(fmt[24:26], "little")
    w = bits // 8; n = len(data) // (ch * w) * (ch * w)
    if tag == 3: a = np.frombuffer(data[:n], "<f4" if bits == 32 else "<f8").astype(float)
    elif bits == 16: a = np.frombuffer(data[:n], "<i2") / 32768.0
    elif bits == 24:
        q = np.frombuffer(data[:n], np.uint8).reshape(-1, 3).astype(np.int32); a = (((q[:, 0] | q[:, 1] << 8 | q[:, 2] << 16) ^ 0x800000) - 0x800000) / 8388608.0
    elif bits == 8: a = (np.frombuffer(data[:n], np.uint8) - 128) / 128.0
    else: a = np.frombuffer(data[:n], "<i4") / 2147483648.0
    return a.reshape(-1, ch).mean(1), sr


def save(p, x, sr):
    y = (np.clip(x, -1, 1) * 32767).round().astype("<i2")
    with wave.open(p, "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(sr); f.writeframes(y.tobytes())


def db(x): return 10 * np.log10(np.maximum(x, 1e-20))


# ---- pitch (YIN) ---------------------------------------------------------------------------------
def yin(x, sr, fmin=40., fmax=4200., hop_s=.005):
    W = int(sr * .03); tmax = int(sr / fmin); tmin = max(2, int(sr / fmax)); hop = int(sr * hop_s); nf = max(0, (len(x) - W - tmax) // hop)
    f0 = np.zeros(nf); conf = np.ones(nf); L = 1 << int(np.ceil(np.log2(W + tmax)))
    c2 = np.concatenate([[0], np.cumsum(x * x)])
    for t in range(nf):
        s = t * hop; a = x[s:s + W]; b = x[s:s + W + tmax]
        if c2[s + W] - c2[s] < 1e-9 * W: continue
        r = np.fft.irfft(np.conj(np.fft.rfft(a, L)) * np.fft.rfft(b, L), L)[:tmax + 1]
        e0 = c2[s + W] - c2[s]; et = c2[s + np.arange(tmax + 1) + W] - c2[s + np.arange(tmax + 1)]; d = e0 + et - 2 * r; d[0] = 0
        cm = d[1:] * np.arange(1, tmax + 1) / np.maximum(np.cumsum(d[1:]), 1e-20); cm = np.concatenate([[1], cm])
        ok = np.where(cm[tmin:] < .15)[0]
        k = tmin + (ok[0] if len(ok) else int(np.argmin(cm[tmin:])))
        while k + 1 <= tmax and cm[k + 1] < cm[k]: k += 1
        if 1 <= k < tmax:
            p, q, u = cm[k - 1], cm[k], cm[k + 1]; den = p - 2 * q + u; k = k + (.5 * (p - u) / den if abs(den) > 1e-12 else 0)
        f0[t] = sr / k; conf[t] = q if 1 <= k < tmax else cm[int(k)]
    v = conf < .3
    return f0, v, hop, W // 2


# ---- the split -----------------------------------------------------------------------------------
def bands_of(nb, sr, N):
    """Floor bands: 1/6 octave, never under 8 bins."""
    e = [1]
    while e[-1] < nb - 1: e.append(min(nb - 1, max(e[-1] + 8, int(e[-1] * 2 ** (1 / 6)) + 1)))
    return np.array(e)


def floor_est(S, mask, edges):
    """Noise level per bin: median of the unmasked bins in its band (power), interpolated in dB. S: frames x bins, power."""
    F = np.empty_like(S); ctr = (edges[:-1] + edges[1:]) / 2; lv = np.empty((S.shape[0], len(ctr)))
    for j, (a, b) in enumerate(zip(edges[:-1], edges[1:])):
        blk = S[:, a:b]
        if mask is None: lv[:, j] = np.percentile(blk, 30, axis=1) / np.log(2) * .6   # peaks still in: lower percentile
        else:
            m = np.where(mask[:, a:b], np.nan, blk); good = (~mask[:, a:b]).sum(1) >= 3
            with np.errstate(all="ignore"), __import__('warnings').catch_warnings(): __import__('warnings').simplefilter('ignore'); med = np.nanmedian(m, 1)
            lv[:, j] = np.where(good, med / np.log(2), np.nan)                        # median of exp. power -> mean
    for t in range(S.shape[0]):                                                        # fill bands with too few free bins
        r = lv[t]; ok = np.isfinite(r)
        if not ok.any(): r[:] = 1e-20
        elif not ok.all(): r[~ok] = 10 ** np.interp(ctr[~ok], ctr[ok], np.log10(r[ok]))
    k = np.arange(S.shape[1])
    for t in range(S.shape[0]): F[t] = 10 ** np.interp(k, ctr, np.log10(np.maximum(lv[t], 1e-20)))
    return F


def split(x, sr, min_ms=90., prom_db=10., f0hint=None):
    """-> residual (same length as x), info dict. harmonic = x - residual."""
    f0, voiced, f0hop, f0off = yin(x, sr)
    ef, _, _ = env(x, sr, .03, f0hop / sr); ef = np.pad(ef, (0, max(0, len(f0) - len(ef))), constant_values=-200)[:len(f0)]
    loud = voiced & (ef > ef.max() - 20)                                                       # pitch where the note is loud
    fm = f0hint or (float(np.median(f0[loud])) if loud.sum() > 5 else float(np.median(f0[voiced])) if voiced.any() else 220.)
    N = int(np.clip(1 << int(np.ceil(np.log2(sr * 16 / fm))), 1024, 16384)); hop = N // 8; nb = N // 2 + 1
    n_ = np.arange(N) / N; w = .35875 - .48829 * np.cos(2 * np.pi * n_) + .14128 * np.cos(4 * np.pi * n_) - .01168 * np.cos(6 * np.pi * n_)  # Blackman-Harris: side lobes -92 dB
    pad = np.concatenate([np.zeros(N), x, np.zeros(N)]); nf = (len(pad) - N) // hop + 1
    X = np.stack([np.fft.rfft(pad[t * hop:t * hop + N] * w) for t in range(nf)]); P = np.abs(X) ** 2
    edges = bands_of(nb, sr, N); F0 = floor_est(P, None, edges); Sdb = db(P); Fdb = db(F0); gmax = Sdb.max()
    # peaks
    pk = (Sdb[:, 1:-1] > Sdb[:, :-2]) & (Sdb[:, 1:-1] >= Sdb[:, 2:]) & (Sdb[:, 1:-1] - Fdb[:, 1:-1] > prom_db) & (Sdb[:, 1:-1] > gmax - 100)
    pk = np.pad(pk, ((0, 0), (1, 1))); pk[:, :max(2, int(25 * N / sr))] = False
    # tracks: a peak continues the nearest peak of the previous frame within 2 % or 1.5 bins
    tid = -np.ones(P.shape, int); nxt = 0; prev_b = np.array([]); prev_id = np.array([], int); fr = []
    for t in range(nf):
        b = np.where(pk[t])[0]
        if len(b):
            a, c, e = Sdb[t, b - 1], Sdb[t, b], Sdb[t, b + 1]; den = a - 2 * c + e; bf = b + np.where(np.abs(den) > 1e-9, .5 * (a - e) / den, 0)
        else: bf = b.astype(float)
        ids = -np.ones(len(b), int)
        if len(prev_b) and len(b):
            j = np.clip(np.searchsorted(prev_b, bf), 1, len(prev_b) - 1); j = np.where(np.abs(prev_b[j - 1] - bf) < np.abs(prev_b[j] - bf), j - 1, j)
            d = np.abs(prev_b[j] - bf); ok = d < np.maximum(1.5, .02 * bf)
            order = np.argsort(d); used = set()
            for q in order:
                if ok[q] and j[q] not in used: ids[q] = prev_id[j[q]]; used.add(j[q])
        for q in np.where(ids < 0)[0]: ids[q] = nxt; nxt += 1
        tid[t, b] = ids; fr.append(bf); prev_b, prev_id = bf, ids
    cnt = np.bincount(tid[tid >= 0], minlength=nxt) if nxt else np.zeros(0, int); minlen = max(4, int(round(min_ms / 1000 * sr / hop)))
    keep = cnt >= minlen
    # mask: the Blackman-Harris main lobe (+-4 bins; its side lobes stay 92 dB down) and the glide within the frame
    mask = np.zeros(P.shape, bool); lastf = {}; parts = []
    for t in range(nf):
        b = np.where(tid[t] >= 0)[0]
        for k, bf in zip(b, fr[t]):
            i = tid[t, k]
            if not keep[i]: continue
            glide = abs(bf - lastf.get(i, bf)) * N / hop / 2; lastf[i] = bf
            hw = int(np.ceil(min(24, 4 + glide))) + 1; mask[t, max(0, k - hw):k + hw + 1] = True; parts.append((t, k, bf, hw, i))
    F1 = floor_est(P, mask, edges)
    # take each partial out as a sinusoid: least-squares amplitude, phase and frequency (+-.12 bin) against the
    # window's own spectrum, so noise and clicks under the partial keep their phase and stay where they happened.
    # What a fast glide or swell leaves over is held at 6 dB above the free bins' level.
    OS = 64; KW = np.fft.fft(np.concatenate([w, np.zeros(N * (OS - 1))])); kern = lambda d: KW[np.round(np.asarray(d) * OS).astype(int) % (N * OS)]
    R = X.copy(); dd = np.arange(-12, 13) / 100; fit = []
    for t, k, bf, hw, i in parts:
        lo, hi = max(0, k - hw), min(nb, k + hw + 1); c0 = max(lo, k - 2); c1 = min(hi, k + 3); y = X[t, c0:c1]
        G = kern(np.arange(c0, c1)[None, :] - (bf + dd)[:, None]); c = (G.conj() * y).sum(1) / (np.abs(G) ** 2).sum(1); e = (np.abs(y[None] - c[:, None] * G) ** 2).sum(1); j = int(np.argmin(e))
        fit.append((c[j], bf + dd[j]))
    for (t, k, bf, hw, i), (c, f) in zip(parts, fit):
        lo, hi = max(0, k - hw), min(nb, k + hw + 1); R[t, lo:hi] -= c * kern(np.arange(lo, hi) - f)
    cap = 2 * np.sqrt(F1); a = np.abs(R); R = np.where(mask & (a > cap), R / np.maximum(a, 1e-30) * cap, R)
    # weighted overlap-add with the same window
    out = np.zeros(len(pad)); nrm = np.zeros(len(pad)); w2 = w * w
    for t in range(nf): out[t * hop:t * hop + N] += np.fft.irfft(R[t], N) * w; nrm[t * hop:t * hop + N] += w2
    r = (out / np.maximum(nrm, 1e-3 * nrm.max()))[N:N + len(x)]
    info = dict(N=N, hop=hop, f0=f0, voiced=voiced, f0hop=f0hop, f0off=f0off, f0_med=fm, tracks=int(keep.sum()), R=R, X=X, mask=mask)
    return r, info


# ---- events and measurements ---------------------------------------------------------------------
def env(y, sr, win_s=.02, hop_s=.005):
    W = int(sr * win_s); H = int(sr * hop_s); c = np.concatenate([[0], np.cumsum(y * y)]); s = np.arange(0, max(1, len(y) - W), H)
    return db((c[s + W] - c[s]) / W), H, W // 2


def runs(b):
    d = np.diff(np.concatenate([[0], b.astype(int), [0]])); return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def notes(h, sr, f0info):
    """Note on/off times from the harmonic stem: crossings of -25 dB under the loudest point, plus pitch steps in legato."""
    e, H, o = env(h, sr); top = e.max(); on = e > top - 25; segs = [(a, b) for a, b in runs(on) if (b - a) * H / sr > .06]
    f0, v, fh, fo = f0info; ons = [a for a, b in segs]
    if len(f0):  # legato: semitone steps that hold 50 ms inside a sounding segment
        st = 12 * np.log2(np.maximum(f0, 1) / 440); k = int(.05 / (fh / sr))
        for t in range(k, len(st) - k):
            if v[t - k:t + k].all() and abs(np.median(st[t:t + k]) - np.median(st[t - k:t])) > .7 and abs(st[t] - st[t - 1]) > .35:
                ti = int((t * fh + fo) / H)
                if 0 <= ti < len(on) and on[ti] and all(abs(ti - q) > int(.08 * sr / H) for q in ons): ons.append(ti)
    return sorted(ons), [b for a, b in segs], e, H, o


def bursts(r, sr, h_ref_db, onsets_s, tonal=None):
    """Bursts: residual that stands 5 dB over the loud moments (90th percentile of a 1 ms envelope) of both what came
    before (150 ms) and what comes after (60-260 ms), so a rumble's own flicker does not count.
    A burst whose energy sits mostly on the partials (tonal(s0, s1) > .7) is what a beating or gliding partial left
    over, not an event, and is dropped."""
    e, H, o = env(r, sr, .004, .001); n = len(e); fl = np.percentile(e, 10); K = int(.15 / .001)
    from numpy.lib.stride_tricks import sliding_window_view as swv
    pe = np.concatenate([np.full(K, fl), e, np.full(260, fl)]); win = swv(pe, K)
    before = np.percentile(win[np.arange(n)], 90, 1); after = np.percentile(swv(pe[K + 60:], 200)[np.arange(n)], 90, 1)
    over = e - np.maximum(before, after); top = e.max(); hot = (over > 1) & (e > top - 50)
    out = []; msk = np.zeros(len(r))
    for a, b in runs(hot):
        if not (over[a:b] > 5).any() or (b - a) < 2: continue
        lv = np.where(e[a:b] > e[a:b].max() - 20)[0]; a, b = a + lv[0], a + lv[-1] + 1             # its own -20 dB width
        s0, s1 = a * H, min(len(r), b * H + 2 * o); seg = r[s0:s1]; ms = (b - a) * H / sr * 1000
        if len(seg) < 32 or (tonal and tonal(s0, s1) > .7): continue
        S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)), 4096)) ** 2; f = np.fft.rfftfreq(4096, 1 / sr); tot = S.sum() + 1e-20
        t0 = s0 / sr; lead = min(((t0 - q) * 1000 for q in onsets_s), key=abs) if onsets_s else None
        out.append(dict(t=round(float(t0), 3), lead_ms=None if lead is None else round(float(lead), 1), peak_db=round(float(e[a:b].max() - h_ref_db), 1),
                        ms=round(float(ms), 1), centroid=int((f * S).sum() / tot), low=round(float(S[f < 300].sum() / tot), 2), high=round(float(S[f > 4000].sum() / tot), 2)))
        tp = int(.003 * sr); m = np.ones(s1 - s0)
        if len(m) > 2 * tp: ramp = .5 - .5 * np.cos(np.pi * np.arange(tp) / tp); m[:tp] = ramp; m[-tp:] = ramp[::-1]
        msk[s0:s1] = np.maximum(msk[s0:s1], m)
    return out, msk


def measure(x, sr, r, info):
    h = x - r; f0info = (info["f0"], info["voiced"], info["f0hop"], info["f0off"])
    ons, offs, eh, H, o = notes(h, sr, f0info); ons_s = [(a * H + o) / sr for a in ons]; offs_s = [(b * H + o) / sr for b in offs]
    er, _, _ = env(r, sr)
    # sustain: sounding, 120 ms after an onset, 80 ms before the stop
    sus = np.zeros(len(eh), bool); top = eh.max(); sounding = eh > top - 25
    for a, b in runs(sounding): sus[a:b] = True
    for q in ons: sus[q:q + int(.12 * sr / H)] = False
    for q in offs: sus[max(0, q - int(.08 * sr / H)):q] = False
    if sus.sum() < 4: sus = sounding
    n = min(len(eh), len(er)); sus = sus[:n]
    ph, pr = (10 ** (eh[:n][sus] / 10)).mean(), (10 ** (er[:n][sus] / 10)).mean(); href = db(ph)
    m = dict(dur=round(len(x) / sr, 2), sr=sr, f0=round(info["f0_med"], 1), N=info["N"], tracks=info["tracks"], notes=len(ons), hnr=round(float(db(ph / pr)), 1),
             h_db=round(float(href), 1), r_db=round(float(db(pr)), 1))
    # spectrum of the residual in the sustain, from the STFT the split already made
    N, hop = info["N"], info["hop"]; tf = (np.arange(info["R"].shape[0]) * hop - N + N / 2) / sr; si = np.clip((tf * sr - o) / H, 0, n - 1).astype(int); fs = sus[si]
    if fs.sum() < 2: fs = np.ones(len(tf), bool)
    PR = (np.abs(info["R"][fs]) ** 2).mean(0); PH = (np.abs(info["X"][fs] - info["R"][fs]) ** 2).mean(0); f = np.fft.rfftfreq(N, 1 / sr); Htot = PH.sum()
    # the recording's own floor (mic, preamp, room): the quietest 250 ms of the file. Where the residual does not
    # clear it, that band describes the studio, not the instrument; the floor is taken off before half, slope, centroid.
    ok = np.convolve((eh < top - 45).astype(float), np.ones(50), "valid") >= 50            # 250 ms with no note in it
    if ok.any():
        q0 = int(np.where(ok)[0][np.argmin([er[i:i + 50].mean() for i in np.where(ok)[0]])] * H); fq = (tf * sr >= q0) & (tf * sr + N <= q0 + .25 * sr + N)
        PF = (np.abs(info["R"][fq]) ** 2).mean(0) if fq.sum() else np.zeros_like(PR)
    else: q0 = None; PF = np.zeros_like(PR)
    PC = (np.maximum(PR - PF, 0) + 1e-30) * (f >= 20)                                          # nothing under 20 Hz counts
    ob = lambda P_, c: P_[(f >= c / 2 ** .5) & (f < c * 2 ** .5)].sum(); oc = [c for c in OCT if c * 2 ** .5 < sr / 2]
    m["bands"] = {str(c): round(float(db(ob(PC, c) / Htot)), 1) for c in oc}
    m["clear"] = {str(c): round(float(db(ob(PR, c) / max(ob(PF, c), 1e-30))), 1) for c in oc} if q0 is not None else None   # over the floor, dB
    m["floor_db"] = round(float(db(PF.sum() / Htot)), 1) if q0 is not None else None; m["floor_at"] = round(q0 / sr, 2) if q0 is not None else None
    cs = np.cumsum(PC); m["half"] = int(f[np.searchsorted(cs, cs[-1] / 2)]); m["centroid"] = int((f * PC).sum() / PC.sum())
    bc = [c for c in OCT if 500 <= c <= 8000 and (m["clear"] or {}).get(str(c), 99) > 6]
    m["slope"] = round(float(np.polyfit(np.log2(bc), [m["bands"][str(c)] for c in bc], 1)[0]), 1) if len(bc) >= 3 else None
    # bursts and the steady remainder
    Rp = np.abs(info["R"]) ** 2; mk = info["mask"]; fc = lambda s_: int(np.clip(round((s_ + N / 2) / hop), 0, len(Rp) - 1))
    def tonal(s0, s1):
        a_, b_ = fc(s0), fc(s1) + 1; q_ = Rp[a_:b_]; return float(q_[mk[a_:b_]].sum() / max(q_.sum(), 1e-30))
    bl, bm = bursts(r, sr, href, ons_s, tonal); m["bursts"] = bl; nz = r * (1 - bm)
    at = [b for b in bl if b["lead_ms"] is not None and -80 < b["lead_ms"] < 60]
    if at:
        g = lambda k: float(np.median([b[k] for b in at]))
        m["attack"] = dict(n=len(at), lead_ms=round(g("lead_ms"), 1), peak_db=round(g("peak_db"), 1), ms=round(g("ms"), 1), centroid=int(g("centroid")), low=round(g("low"), 2), high=round(g("high"), 2))
    m["other_bursts"] = len([b for b in bl if b not in at and b["peak_db"] > -35])
    m["burst_share"] = round(float((r * bm) @ (r * bm) / max(r @ r, 1e-20)), 2)
    # kurtosis and pulse of the steady noise in the sustain, 1.5-12 kHz (1-10 kHz for kurtosis)
    ss = np.zeros(len(x), bool)
    for a, b in runs(sus): ss[a * H + o:b * H + o] = True
    Z = np.fft.rfft(nz); fz = np.fft.rfftfreq(len(nz), 1 / sr)
    q = np.fft.irfft(Z * ((fz > 1000) & (fz < 10000)), len(nz))[ss]; m["kurt"] = round(float((q ** 4).mean() / max((q ** 2).mean() ** 2, 1e-30)), 1) if len(q) > 100 else None
    q = np.fft.irfft(Z * ((fz > 1500) & (fz < 12000)), len(nz)); p = q * q
    f0, v, fh, fo = f0info; tt = np.arange(len(x)); fi = np.interp(tt, np.arange(len(f0)) * fh + fo, np.where(v, f0, np.nan)) if len(f0) else np.full(len(x), np.nan)
    good = ss & np.isfinite(fi); phi = 2 * np.pi * np.cumsum(np.nan_to_num(fi)) / sr; B = int(.04 * sr); num = [0., 0.]; den = 0.
    for s in range(0, len(x) - B, B):
        if not good[s:s + B].all(): continue
        pp = p[s:s + B]; den += pp.sum()
        for j, mul in enumerate((1., 1.5)): num[j] += 2 * np.abs((pp * np.exp(-1j * mul * (phi[s:s + B] - phi[s]))).sum())
    m["pulse"] = [round(float(min(1, num[0] / den)), 2), round(float(min(1, num[1] / den)), 2)] if den else None
    # does the noise follow the note? 50 ms envelopes over the sustain
    en, _, _ = env(nz, sr, .05); k = min(len(en), len(eh), len(sus)); a, b = eh[:k][sus[:k]], en[:k][sus[:k]]
    m["follow"] = [round(float(np.polyfit(a, b, 1)[0]), 2), round(float(np.corrcoef(a, b)[0, 1]), 2)] if len(a) > int(.3 * sr / H) and np.ptp(a) > 3 else None
    # before the note speaks, and after it stops
    if ons:
        q = ons[0]; floor = np.percentile(er[:n], 5); a = np.where(er[:q] > floor + 10)[0]
        m["pre"] = [round((q - a[0]) * H / sr * 1000), round(float(np.median(er[a[0]:q]) - href), 1)] if len(a) and q > a[0] else [0, None]
    if offs:
        q = offs[-1]; seg = r[q * H + o:q * H + o + int(.1 * sr)]
        if len(seg) > int(.05 * sr):
            S = np.abs(np.fft.rfft(seg * np.hanning(len(seg)))) ** 2; ff = np.fft.rfftfreq(len(seg), 1 / sr)
            m["release"] = [round(float(db((seg @ seg) / len(seg)) - href), 1), int((ff * S).sum() / S.sum())]
    m["onsets"] = [round(t, 3) for t in ons_s]
    return m, h, nz, r * bm


def line(name, m):
    s = f"{name[:34]:34s} f0 {m['f0']:7.1f}  hnr {m['hnr']:5.1f}  half {m['half']:5d}  slope {m['slope'] if m['slope'] is not None else '-':>5}  kurt {m['kurt'] or 0:5.1f}  pulse {m['pulse'] or '-'}  follow {m['follow'] or '-'}"
    s += f"  pre {m.get('pre', '-')}  rel {m.get('release', '-')}  other bursts {m['other_bursts']}"
    if m.get("attack"): s += "  attack " + " ".join(f"{k} {v}" for k, v in m["attack"].items())
    return s


def run(p, out=None, min_ms=90., f0=None):
    x, sr = load(p); r, info = split(x, sr, min_ms, f0hint=f0); m, h, nz, tr = measure(x, sr, r, info)
    if out:
        os.makedirs(out, exist_ok=True); pk = max(np.abs(r).max(), 1e-9)
        for k, y in (("harmonic", h), ("residual", r), ("transient", tr), ("noise", nz), ("residual_x", r * .708 / pk)): save(os.path.join(out, k + ".wav"), y, sr)
        json.dump(m, open(os.path.join(out, "report.json"), "w"), indent=1)
    return m


def compare(a, b, f0=None):
    """Two takes of one note at two dynamics, from one session (the layers must not be normalised)."""
    A, B = run(a, f0=f0), run(b, f0=f0); dh, dr = B["h_db"] - A["h_db"], B["r_db"] - A["r_db"]
    sh = lambda k: None if not (A.get(k) and B.get(k)) else round(B[k]["peak_db"] + B["h_db"] - A[k]["peak_db"] - A["h_db"], 1)
    return dict(harm_step_db=round(dh, 1), resid_step_db=round(dr, 1), gamma=round(dr / dh, 2) if abs(dh) > 3 else None,
                half=[A["half"], B["half"]], hnr=[A["hnr"], B["hnr"]], pulse=[A["pulse"], B["pulse"]], attack_step_db=sh("attack"))


def selftest():
    sr = 48000; t = np.arange(int(2.5 * sr)) / sr; rng = np.random.default_rng(1)
    f = 440 * (1 + .004 * np.sin(2 * np.pi * 5.5 * t)); ph = 2 * np.pi * np.cumsum(f) / sr; env_ = np.clip(t / .05, 0, 1) * np.clip((2.2 - t) / .05, 0, 1)
    tone = sum(.3 / k * np.sin(k * ph + k) for k in range(1, 16)) * env_
    w = np.fft.rfft(rng.standard_normal(len(t))); ff = np.fft.rfftfreq(len(t), 1 / sr); air = np.fft.irfft(w / np.sqrt(np.maximum(ff, 50)) * (ff < 6000), len(t))
    air *= env_ * np.sqrt((tone ** 2).mean() / (air ** 2).mean() / 10 ** 3)                 # 30 dB under the tone
    click = np.zeros(len(t)); c0 = int(1.2 * sr); click[c0:c0 + 96] = rng.standard_normal(96) * .2 * np.hanning(96)
    x = tone + air + click; r, info = split(x, sr); m, h, nz, tr = measure(x, sr, r, info)
    true_hnr = db((tone[int(.3 * sr):int(2 * sr)] ** 2).mean() / (air[int(.3 * sr):int(2 * sr)] ** 2).mean())
    err = db(((h - tone)[int(.3 * sr):int(2 * sr)] ** 2).mean() / (tone[int(.3 * sr):int(2 * sr)] ** 2).mean())
    hit = [b for b in m["bursts"] if abs(b["t"] - 1.2) < .02]
    print(f"true hnr {true_hnr:.1f} dB, measured {m['hnr']} dB; harmonic stem error {err:.1f} dB re tone; click found: {bool(hit)} {hit[:1]}")
    ok = abs(m["hnr"] - true_hnr) < 3 and err < -25 and hit
    print("selftest", "ok" if ok else "FAILED"); return ok


def main():
    a = sys.argv[1:]
    if not a or a[0] not in ("split", "report", "compare", "selftest"): sys.exit(__doc__)
    cmd, a = a[0], a[1:]
    if cmd == "selftest": sys.exit(0 if selftest() else 1)
    if cmd == "compare": print(json.dumps(compare(*[q for q in a if not q.startswith("--")][:2]))); return
    out = a[a.index("--out") + 1] if "--out" in a else None; js = a[a.index("--json") + 1] if "--json" in a else None
    mm = float(a[a.index("--min-ms") + 1]) if "--min-ms" in a else 90.; f0 = float(a[a.index("--f0") + 1]) if "--f0" in a else None
    files = [q for i, q in enumerate(a) if not q.startswith("--") and (i == 0 or a[i - 1] not in ("--out", "--json", "--min-ms", "--f0"))]; res = {}
    for p in files:
        nm = os.path.splitext(os.path.basename(p))[0]; res[nm] = run(p, os.path.join(out, nm) if (out and cmd == "split") else None, mm, f0); print(line(nm, res[nm]), flush=True)
    if js: json.dump(res, open(js, "w"), indent=1)


if __name__ == "__main__":
    main()
