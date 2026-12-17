#!/usr/bin/env python3
"""Playability gate, independent of the references. For every instrument:
  range     every 3rd semitone at pp / mf / ff: speaks, in tune, right register, no clicks
  controls  each control at 0 and 1 is audible somewhere, and ramping it mid-note is click-free
  wear      0.3 / 0.6 / 1.0 still speaks without clicks; a live wear ramp is click-free
Usage: gate.py [id|family ...] [--jobs N] [-v]"""
import argparse, os, subprocess, sys
from multiprocessing import Pool
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

BIN = os.path.join(os.environ.get("CARGO_TARGET_DIR", B.ROOT + "/target"), "release")
PITCHED = lambda fam: fam != "drums"


def catalog():
    for l in subprocess.run([BIN + "/pms-edu", "list"], capture_output=True, text=True, check=True).stdout.splitlines():
        w = l.split(); yield w[1], w[-3], *map(int, w[-1].split("-"))


def controls(i):
    out = subprocess.run([BIN + "/pms-edu", "controls", i], capture_output=True, text=True, check=True).stdout.splitlines()[1:]
    return [(w[2], float(w[4])) for w in map(str.split, out)]


def real_clicks(m):
    """Isolated clicks only: loud brass and reeds are *made* of one steep edge per period."""
    n = B.clicks(m); return n if n < 8 * len(m) / B.FS else 0


def judge(job):
    kind, p, note, (_, _, fam) = job; a = B.load(p); os.unlink(p); m = a.mean(1)
    if not np.isfinite(a).all(): return {"nan": 1}
    r = {"rms": float(B.db(np.mean(m[slice(2400, 12000) if fam in ("pianos", "plucked", "drums", "basses", "mallets") else slice(9600, 38400)] ** 2))), "clk": real_clicks(m[2400:]), "pk": float(np.abs(a).max())}
    if kind == "range" and note:
        f = 440 * 2 ** ((note - 69) / 12); s = m[2400:26400] if fam in ("pianos", "plucked", "mallets") else m[14400:43200]
        r["cents"] = 1200 * np.log2(B.partials(s, f)[0] / f)
        P = B.spectrum(s, 16384); k = lambda x: P[max(1, int(x * .965 * 16384 / 48000) - 3):int(x * 1.035 * 16384 / 48000) + 4].max()
        # wrong register: energy between the expected partials rivals the partials themselves
        r["sub"] = float(B.db(max(k(f * 1.5), k(f * 2.5), k(f * .5))) - B.db(max(k(f * h) for h in (1, 2, 3, 4))))
    if kind in ("ctl", "alt"): r["mel"] = B.melgram(a).astype(np.float32)
    return r


def main():
    P = argparse.ArgumentParser(); P.add_argument("ids", nargs="*"); P.add_argument("--jobs", type=int, default=4); P.add_argument("-v", action="store_true"); a = P.parse_args()
    tmp = B.scratch(); txt, jobs = [], []
    def clip(i, kind, note, tag, ev, dur=1.3):
        p = f"{tmp}/{len(jobs)}.wav"; txt.append(f"clip {i} {dur} {p}"); txt.extend(ev); jobs.append((kind, p, note, (i, tag, fams[i])))
    fams, ctls = {}, {}
    for i, fam, lo, hi in catalog():
        if a.ids and i not in a.ids and fam not in a.ids: continue
        fams[i] = fam; dr = fam == "drums"; mid = 38 if dr else (lo + hi) // 2; ctls[i] = controls(i)
        for n in (range(lo, hi + 1) if dr else sorted({*range(lo, hi + 1, 3), hi})):
            for d, e, v in (("pp", 30, 35), ("mf", 90, 85), ("ff", 127, 122)):
                clip(i, "range", None if dr else n, f"{n} {d}", [f"0 cc 11 {e}", f"0.05 on {n} {v}", f"1.0 off {n}"])
        # held pedals and note releases for pedal, damper and release controls
        perf = lambda n: [f"0 cc 11 96", f"0.05 on {n} 100", f"0.6 on {n + 2} 90", f"0.65 off {n}", f"1.1 off {n + 2}"] if not dr else \
            [f"0.05 on 36 110", "0.15 on 38 100", "0.3 on 46 100", "0.5 on 49 110", "0.7 on 47 100", "0.9 on 51 100"]
        clip(i, "ctl", None, "default", perf(mid), 1.8)
        # second context: effects on and no CC11, for controls that only shape an effect
        fx = [f"0.01 set {c} 0.6" for c, v in ctls[i] if v < .05 and any(k in c for k in ("flutter", "growl", "vibrato", "tremolo", "mute", "harmonic", "sordino", "drive")) and "rate" not in c]
        ped = ["0.3 cc 66 127", "0.35 cc 64 127", "0.7 cc 64 0"] if fam in ("pianos", "plucked") else []
        alt = lambda skip: [e for e in fx if e.split()[2] != skip] + [e for e in perf(mid) if " cc 11 " not in e] + [e for e in ped if not ("sostenuto" in (skip or "") and " 66 " in e)]
        clip(i, "ctl", None, "alt", alt(None), 1.8)
        for c, v in ctls[i]:
            for x in (0, 1):
                clip(i, "ctl", None, f"{c}={x}", [f"0 set {c} {x}"] + perf(mid), 1.8)
                clip(i, "alt", None, f"{c}={x}", [f"0 set {c} {x}"] + alt(c), 1.8)
            clip(i, "ramp", None, c, perf(mid) + [f"{0.2 + 0.02 * k:.3f} set {c} {abs((k / 20) % 2 - 1):.3f}" for k in range(41)], 1.8)
        for w in (.3, .6, 1):
            for n in ({36, 38, 42, 46, 47, 49, 51} if dr else {lo, mid, hi}): clip(i, "wear", None, f"{w} @{n}", [f"0 wear {w} 3", "0 cc 11 96", f"0.05 on {n} 100", f"1.0 off {n}"])
        clip(i, "ramp", None, "wear", perf(mid) + [f"{0.2 + 0.02 * k:.3f} wear {abs((k / 20) % 2 - 1):.3f} 3" for k in range(41)], 1.8)
    r = subprocess.run([BIN + "/pms_bench"], input="\n".join(txt), text=True, capture_output=True, env={**os.environ, "PMS_THREADS": str(a.jobs)})
    if r.returncode: sys.exit(r.stderr)
    with Pool(a.jobs) as po: res = po.map(judge, jobs, 16)
    os.rmdir(tmp); total = 0
    print(f"{'instrument':22}{'notes':>6}{'worst c':>8}{'>10c':>6}{'mute':>6}{'reg?':>6}{'click':>6}{'ctrls':>6}{'inert':>6}{'rampclk':>8}{'wearbad':>8}")
    for i in fams:
        R = [(j[3][1], j[0], x) for j, x in zip(jobs, res) if j[3][0] == i]; rg = [(t, x) for t, k, x in R if k == "range"]
        mute = [t for t, x in rg if "nan" in x or x["rms"] < -75 or x["pk"] > .999] if PITCHED(fams[i]) else [t for t, x in rg if "nan" in x]
        off = [(t, float(round(x["cents"], 1))) for t, x in rg if "cents" in x and t not in mute and abs(x["cents"]) > (45 if fams[i] == "pianos" else 10)]
        reg = [t for t, x in rg if x.get("sub", -99) > -3 and t not in mute]; clk = [t for t, x in rg if x.get("clk")]
        base = {"ctl": next(x["mel"] for t, k, x in R if t == "default"), "alt": next(x["mel"] for t, k, x in R if t == "alt")}; inert = []
        for c, v in ctls[i]:
            dist = lambda y, b: float(np.abs(np.maximum(y, b.max() - 60) - np.maximum(b, b.max() - 60)).mean())
            d = max(dist(x["mel"], base[k]) for t, k, x in R if k in base and t[:-2] == c and "mel" in x)
            if d < .02: inert.append(c)
        ramp = [t for t, k, x in R if k == "ramp" and ("nan" in x or x["clk"])]; wear = [t for t, k, x in R if k == "wear" and ("nan" in x or x["clk"] or x["rms"] < -80)]
        worst = max((abs(x["cents"]) for t, x in rg if "cents" in x and t not in mute), default=0)
        print(f"{i:22}{len(rg):6}{worst:8.1f}{len(off):6}{len(mute):6}{len(reg):6}{len(clk):6}{len(ctls[i]):6}{len(inert):6}{len(ramp):8}{len(wear):8}")
        bad = {"out of tune": off, "mute/clipped": mute, "register": reg, "clicks": clk, "inert controls": inert, "ramp clicks": ramp, "wear": wear}
        total += sum(map(len, bad.values()))
        if a.v:
            for k, v in bad.items():
                if v: print(f"    {k}: {', '.join(map(str, v[:14]))}{' ...' if len(v) > 14 else ''}")
    print("issues:", total); sys.exit(total > 0)


if __name__ == "__main__": main()
