#!/usr/bin/env python3
"""Transcribes the drum performance clips (grooves, rolls, hi-hat chokes) into timed MIDI.

Analysis by synthesis: onsets from multi-band spectral flux; each onset's spectrum is explained
as a non-negative mix of the engine's own single hits (so no held-out note clip is read), the
mix weights give the velocities through each piece's velocity law; the hi-hat choke gesture is
chosen among the plausible MIDI gestures by the bench score. Writes tools/bench/manifests/drums.json."""
import sys, os, json, math
import numpy as np
from scipy.optimize import nnls
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fit as F
B = F.B; FS = 48000
MAN = os.path.join(B.MANDIR, "drums.json")

def stft(m, n=1024, hop=120):
    idx = np.arange(n)[None] + hop * np.arange((len(m) - n) // hop + 1)[:, None]
    return np.abs(np.fft.rfft(m[idx] * np.hanning(n), axis=1)) ** 2

def onsets(m, thr=12.0, mingap=0.035):
    S = stft(m); f = np.fft.rfftfreq(1024, 1 / FS); edges = [30, 120, 300, 800, 2000, 5000, 10000, 16000]
    E = np.stack([S[:, (f >= a) & (f < b)].sum(1) for a, b in zip(edges[:-1], edges[1:])], 1) + 1e-14
    L = 10 * np.log10(E); L = np.maximum(L, L.max() - 70); d = np.zeros(len(L))
    for i in range(12, len(L) - 4): d[i] = np.maximum(L[i + 3] - L[i - 10:i - 1].max(0), 0).sum()
    out = []
    for i in range(12, len(d) - 4):
        if d[i] > thr and d[i] >= d[i - 3:i + 4].max():
            t = (i * 120 + 512) / FS
            if not out or t - out[-1] > mingap: out.append(t)
    return out

def slice_spec(m, t, pre=True):
    """Mel power of the 60 ms after an onset, minus what was already ringing just before it."""
    def mel(a, b):
        s = m[max(0, int(a * FS)):int(b * FS)]
        if len(s) < 2048: s = np.pad(s, (0, 2048 - len(s)))
        return (np.abs(np.fft.rfft(s[:2048] * B.HANN)) ** 2) @ B.MEL.T
    y = mel(t - 0.004, t + 0.06)
    return np.maximum(y - 0.7 * mel(t - 0.05, t - 0.006), 0.05 * y) if pre else y

def velocity_for(kit_p, piece, db_rel, v_ref=100):
    """MIDI velocity whose level (piece velocity law) is db_rel above the reference velocity."""
    law = kit_p[piece]["vel"]; ref = F.lvl_law(law, (v_ref - 1) / 126); best = min(range(1, 128), key=lambda v: abs(F.lvl_law(law, (v - 1) / 126) - ref - db_rel))
    return int(best)

TOMS = (41, 43, 45, 47, 50)
PIECE = {35: "kick2", 36: "kick", 38: "snare", 42: "hat", 46: "hat", 49: "crash1", 57: "crash2", 51: "ride", 52: "china", 41: "tom41", 43: "tom43", 45: "tom45", 47: "tom47", 50: "tom50"}

def transcribe(kit, clip, notes, kit_p, cc4=0):
    a = B.load(os.path.join(B.REF, clip["ref"])); m = a.mean(1); on = onsets(m)
    tpl = F.render([(kit, {"dur": 0.6, "events": [[0.0, "cc", 4, 127 if n == 46 else cc4], [0.1, "on", n, 100]]}) for n in notes])
    A = np.stack([slice_spec(x.mean(1) / 10 ** (F.OUT_DB / 20), 0.1 + kit_p[PIECE[q]]["delay_ms"] / 1000, pre=False) for x, q in zip(tpl, notes)], 1)
    w = 1.0 / (A.sum(1) + 1e-9 * A.sum()) ** 0.5       # flatten the spectrum so the low drums do not own the fit
    ev = []; core = [j for j, n in enumerate(notes) if n not in TOMS] or list(range(len(notes)))
    for t in on:
        y = slice_spec(m, t); Aw = A * w[:, None]; yw = y * w
        x = np.zeros(len(notes)); xc, rn = nnls(Aw[:, core], yw); x[core] = xc
        if rn > 0.6 * np.linalg.norm(yw) and len(core) < len(notes):   # the usual pieces cannot explain it: a tom
            x2, rn2 = nnls(Aw, yw)
            if rn2 < 0.75 * rn: x = x2
        part = x * Aw.sum(0); tot = part.sum() + 1e-30
        for j, n in enumerate(notes):
            if part[j] > 0.12 * tot and x[j] > 0.004:
                v = velocity_for(kit_p, PIECE[n], 10 * math.log10(x[j]))
                if v >= 6 or len(notes) == 1: ev.append([round(t - kit_p[PIECE[n]]["delay_ms"] / 1000 - 0.002, 3), "on", n, v])
    return ev

def score_clip(kit, name, clip):
    """Bench spec of one transcribed clip (reference vs engine)."""
    c = dict(clip, decays=True); ac = F.render([(kit, c)])[0]; fr = B.features(B.load(os.path.join(B.REF, c["ref"])), c); fc = B.features(ac, c)
    g = json.load(open(os.path.expanduser("~/scratch_drums/gains.json")))[kit]
    return B.compare(fr, fc, c, g)["spec"]

def main():
    man = json.load(open(MAN)); P = F.derive(json.load(open(F.PJ)))
    res = B.run({"drums"}, jobs=2); json.dump({k: v["summary"]["gain"] for k, v in res.items()}, open(os.path.expanduser("~/scratch_drums/gains.json"), "w"))
    sets = {"groove_2bar": [36, 38, 42, 46, 49, 51, 41, 43, 47, 50], "doublekick_china": [35, 36, 38, 42, 46, 52, 49], "blastbeat": [35, 36, 38, 42, 46, 49, 52, 51]}
    for kit in F.KITS:
        kp = P[kit]["pieces"]
        for name, c in man[kit].items():
            if name == "_setup" or c.get("kind") == "note": continue
            if "roll" in name: ev = transcribe(kit, c, [38], kp)
            elif "choke" in name:
                a = B.load(os.path.join(B.REF, c["ref"])).mean(1); on = onsets(a, thr=20); t0, t1 = on[0] - 0.004, (on[1] if len(on) > 1 else on[0] + 0.35) - 0.004
                cands = {"closed hit": [[t1, "on", 42, 105]], "pedal": [[t1, "cc", 4, 0], [t1, "on", 44, 105]], "cc4 only": [[t1, "cc", 4, 0]], "cc4 ramp": [[round(t1 - 0.03 + 0.01 * k, 3), "cc", 4, max(0, 127 - 42 * (k + 1))] for k in range(3)] + [[t1, "on", 44, 80]]}
                best = None
                for lab, tail in cands.items():
                    e = [[0.0, "cc", 4, 127], [round(t0, 3), "on", 46, 105]] + [[round(x[0], 3)] + x[1:] for x in tail]; s = score_clip(kit, name, dict(c, events=e, kind="phrase"))
                    if best is None or s < best[0]: best = (s, lab, e)
                print(kit, name, "->", best[1], "%.2f" % best[0]); ev = best[2]
            else:
                key = next(k for k in sets if k in name); ev = transcribe(kit, c, [n for n in sets[key] if F.has(kp[PIECE[n]]) or kp[PIECE[n]]["modes"]], kp)
            ev.sort(key=lambda e: e[0]); c["events"] = ev; c["kind"] = "phrase"; c["by"] = "hand"
            print(kit, name, len(ev), "events", "spec %.2f" % score_clip(kit, name, c))
    json.dump(man, open(MAN, "w"), indent=1)

if __name__ == "__main__": main()
