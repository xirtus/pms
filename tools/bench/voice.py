#!/usr/bin/env python3
"""Studies how each instrument's tone balance, breath and natural unsteadiness differ from its
reference, and fits `src/voicing_tables.rs` to it.

  voice.py study [ID|FAMILY ...]            print the differences
  voice.py fit [ID|FAMILY ...] [--all]      one correction step (rebuild and repeat); uses the fit
                                            clips only unless --all
  voice.py register [ID|FAMILY ...] [--all] one step on the part that follows note and dynamic
  voice.py drop ID ...                      remove a voicing
"""
import json, os, subprocess, sys
import numpy as np
from multiprocessing import Pool
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

FS = 48000; N = 8192; f = np.fft.rfftfreq(N, 1 / FS)
HZ = np.array([63, 100, 158, 250, 397, 632, 1000, 1581, 2510, 3969, 6325, 10000, 15000.]); ED = np.concatenate([[45], np.sqrt(HZ[1:] * HZ[:-1]), [18500]])
STORE = os.path.join(B.ROOT, "tools", "bench", "voicing.json"); RS = os.path.join(B.ROOT, "src", "voicing_tables.rs"); man = B.manifests()
NB = ((100, 500), (500, 1500), (1500, 4000), (4000, 8000), (8000, 16000))


def exe(): return os.path.join(os.environ.get("CARGO_TARGET_DIR", B.ROOT + "/target"), "release", "pms_bench")


def stft(x,n,h): w=np.hanning(n); return np.abs(np.fft.rfft(np.lib.stride_tricks.sliding_window_view(x,n)[::h]*w,axis=1))**2
def stats(a,c):
    P=sum(stft(a[:,k],N,2048) for k in range(a.shape[1])); e=P.sum(1); P=P[e>e.max()*1e-3].mean(0); L=np.array([P[(f>=lo)&(f<hi)].sum() for lo,hi in zip(ED[:-1],ED[1:])]); r={'bal':10*np.log10(L/L.sum()+1e-9),'lev':10*np.log10(L.sum()+1e-12)}
    ev=[e for e in c['events'] if e[1]=='on']
    if c.get('kind')=='note' and len(ev)==1 and c.get('note'):
        m=a[:,0]; pk=np.abs(m).max(); on=ev[0][0]; off=next((e[0] for e in c['events'] if e[1]=='off'),c['dur']); s,e=int((on+.35)*FS),int((off-.1)*FS)
        if e-s>FS*.6:
            x=m[s:e]; f0=440*2**((c['note']-69)/12); S=np.abs(np.fft.rfft(x*np.hanning(len(x)),1<<18))**2; g=np.fft.rfftfreq(1<<18,1/FS); b=(g>f0*.94)&(g<f0*1.06); f0=g[b][np.argmax(S[b])]
            off_=np.ones(len(g),bool); K=int(min(60,16000/f0))
            for h in range(1,200): 
                if h*f0>18000: break
                off_&=np.abs(g-h*f0)>.22*f0
            r['noi']=np.array([10*np.log10(S[(g>=lo)&(g<hi)&off_].mean()*((g>=lo)&(g<hi)).sum()/S.sum()+1e-12) if ((g>=lo)&(g<hi)&off_).sum()>20 else np.nan for lo,hi in((100,500),(500,1500),(1500,4000),(4000,8000),(8000,16000))])
            t=np.arange(len(x)); am=[[],[],[]]; fm=[]; L_=int(FS/f0*2) if f0>60 else 1600; L_=max(L_,480)
            for h in range(1,min(25,K)):
                if h*f0>9000: break
                z=x*np.exp(-2j*np.pi*h*f0/FS*t); k=np.concatenate([[0],np.cumsum(z)]); y=(k[L_:]-k[:-L_])[::240]/L_; q=20*np.log10(np.abs(y)+1e-9); am[0 if h*f0<500 else 1 if h*f0<2000 else 2].append(np.std(q-np.convolve(np.pad(q,20,'edge'),np.ones(41)/41,'valid')[:len(q)])); 
                if h==1: ph=np.unwrap(np.angle(y)); d=np.diff(ph)*200/2/np.pi; fm.append(1731*np.std(d-np.convolve(np.pad(d,20,'edge'),np.ones(41)/41,'valid')[:len(d)])/f0)
            r['am']=np.array([np.median(q) if q else np.nan for q in am]); r['fm']=np.array(fm)
    return r
def job(j):
    i, k, c = j; o = f"/tmp/st_{os.getpid()}.wav"; L = [f"clip {i} {c['dur']} {o} 2026"] + ["0 " + " ".join(map(str, e)) for e in man[i].get("_setup", {}).get("events", [])] + [" ".join(map(str, e)) for e in c["events"]]
    subprocess.run([exe()], input="\n".join(L), text=True, check=True, capture_output=True); y = B.load(o); os.unlink(o); return i, stats(B.load(os.path.join(B.REF, c["ref"])), c), stats(y, c)


def collect(ids, held=False):
    J = []
    for i in ids:
        cs = {k: c for k, c in man[i].items() if k != "_setup" and c["events"]}; ho = B.held_out(i, cs) if not held else set()
        J += [(i, k, c) for k, c in cs.items() if "sweep" not in k and "flutter" not in k and "growl" not in k and k not in ho]
    with Pool(4) as p: R = p.map(job, J, 2)
    out = {}
    for i in ids:
        r = [(a, b) for q, a, b in R if q == i]; o = {}
        for m in ("bal", "noi", "am", "fm"):
            A = [a[m] for a, b in r if m in a and m in b]; Z = [b[m] for a, b in r if m in a and m in b]
            if A:
                A, Z = np.array(A), np.array(Z); D = np.sort(np.clip(Z - A, -25, 25), 0); t = len(D) // 5; o[m] = (np.nanmean(A, 0), np.nanmean(Z, 0), np.nanmean(D[t:len(D) - t], 0))
        out[i] = o
    return out


def xpr(c):
    v = [e[3] for e in c["events"] if e[1] == "cc" and e[2] == 11]; return v[-1] if v else None


def register(ids, T, held, rate=.7):
    """One step on the note- and dynamics-dependent part."""
    J = []
    for i in ids:
        cs = {k: c for k, c in man[i].items() if k != "_setup" and c["events"]}; ho = B.held_out(i, cs) if not held else set()
        J += [(i, k, c) for k, c in cs.items() if c["kind"] == "note" and k not in ho and c.get("note")]
    with Pool(4) as p: R = p.map(job, J, 2)
    for i in ids:
        r = [(c, a, b) for (q, k, c), (_, a, b) in zip(J, R) if q == i]; v = T.setdefault(i, {"gain": [0.0] * 13}); e = [xpr(c) for c, _, _ in r]
        ex = [x for x in e if x is not None]; mid = float(max(set(ex), key=ex.count)) if ex else 96.0; v["mid"] = mid; lv = np.median([b["lev"] - a["lev"] for _, a, b in r])
        notes = {int(n): np.array(g) for n, g in v.get("notes", [])}; D = []
        for (c, a, b), x in zip(r, e):
            d = np.clip(b["bal"] + b["lev"] - a["bal"] - a["lev"] - lv, -15, 15); ok = np.maximum(a["bal"], b["bal"]) > -48; d[~ok] = np.nan; D.append((c["note"], mid if x is None else x, d))
        near = lambda x: abs(x - mid) < 12
        for n in sorted({n for n, x, _ in D if near(x)}):
            d = np.nanmean([q for m, x, q in D if m == n and near(x)], 0); g = notes.get(n, np.zeros(13)); notes[n] = np.where(np.isfinite(d), np.clip(g - rate * np.nan_to_num(d), -14, 12), g)
            fin = np.where(np.isfinite(d))[0]
            for k in np.where(~np.isfinite(d))[0]:
                if len(fin): notes[n][k] = min(0, notes[n][fin[np.argmin(abs(fin - k))]])
        for side, test in (("soft", lambda x: x <= mid - 12), ("loud", lambda x: x >= mid + 12)):
            g = np.array(v.get(side, [0.0] * 13)); num = np.zeros(13); den = np.zeros(13)
            for n, x, q in D:
                if not test(x) or n not in notes: continue
                w = (mid - x) / max(mid - 30, 10) if side == "soft" else (x - mid) / max(127 - mid, 10); base = [z for m, y, z in D if m == n and near(y)]; q = q - (np.nan_to_num(np.nanmean(base, 0)) * (1 - rate) if base else 0); k = np.isfinite(q); num[k] += (w * q)[k]; den[k] += w * w
            v[side] = [round(float(np.clip(x - rate * a / b, -14, 14)), 2) if b > 0 else 0.0 for x, a, b in zip(g, num, den)]
        v["notes"] = [[n, [round(float(x), 2) for x in g]] for n, g in sorted(notes.items())]


def emit(T):
    fl = lambda g: ", ".join("%.2f" % x for x in g)
    with open(RS, "w") as h:
        h.write("// Generated by tools/bench/voice.py. Do not edit by hand.\nuse super::Voicing;\n\npub(super) static VOICINGS: &[Voicing] = &[\n")
        for i, v in sorted(T.items()):
            g = lambda k, n=13: "[" + fl(v.get(k, [0.0] * n)) + "]"; rows = lambda k: ", ".join(f"({n}, [{fl(x)}])" for n, x in v.get(k, []))
            on = ", ".join("[" + fl(x) + "]" for x in v.get("onset", [[0.0] * 4] * 3)); st = ", ".join('("%s", %.4f)' % z for z in sorted(v.get("set", {}).items()))
            h.write('    Voicing { id: "%s", gain: %s, notes: &[%s], soft: %s, loud: %s, mid: %.1f,\n' % (i, g("gain"), rows("notes"), g("soft"), g("loud"), v.get("mid", 96.0)))
            h.write('        harm: &[%s], harm_soft: %s, harm_loud: %s,\n' % (rows("harm"), g("harm_soft", 32), g("harm_loud", 32)))
            h.write('        onset: [%s], speaks: %.4f, stop: %s, sway: %s, air: %.3f, room: %s, set: &[%s] },\n' % (on, v.get("speaks", 0.0), g("stop", 8), g("sway", 3), v.get("air", 0.0), g("room", 6), st))
        h.write("];\n")
    json.dump(T, open(STORE, "w"), indent=0)


def main():
    cmd, args = sys.argv[1], [a for a in sys.argv[2:] if a != "--all"]; T = json.load(open(STORE)) if os.path.exists(STORE) else {}
    ids = [i for i in man if not args or i in args or B.family(i) in args]
    if cmd == "register": register(ids, T, "--all" in sys.argv); return emit(T)
    if cmd == "drop": [T.pop(i, None) for i in ids]; return emit(T)
    R = collect(ids, "--all" in sys.argv)
    if cmd == "fit":
        for i, o in R.items():
            v = T.setdefault(i, {"gain": [0.0] * 13}); top = 9; ok = o["bal"][0] > -68
            v["gain"] = [round(float(np.clip(g - .8 * d, -12, top)), 2) if k else g for g, d, k in zip(v["gain"], o["bal"][2], ok)]
            g = np.array(v["gain"]); good = [k for k in range(13) if ok[k]]
            for k in range(13):  # regions without sound follow their nearest neighbour down to nothing
                if not ok[k]: g[k] = min(0.0, g[min(good, key=lambda q: abs(q - k))])
            v["gain"] = [round(float(x), 2) for x in g]
        emit(T)
    print("balance, ours minus reference (dB) at", HZ.astype(int))
    for i, o in R.items(): print("%-20s" % i, " ".join("%5.1f" % x if o["bal"][0][k] > -68 else "   . " for k, x in enumerate(o["bal"][2])))
    print("between-partials noise and partial unsteadiness (below .5k, .5-2k, above), reference | ours")
    for i, o in R.items():
        if "noi" in o: print("%-20s" % i, np.round(o["noi"][0]).astype(int), np.round(o["noi"][1]).astype(int), " ", np.round(o["am"][0], 2), np.round(o["am"][1], 2), " fm", np.round(o["fm"][0], 1), np.round(o["fm"][1], 1))


if __name__ == "__main__": main()
