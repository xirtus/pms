#!/usr/bin/env python3
"""Dynamics against the captured references: plays each manifest's dyn-pp/mp/mf/ff clips through pms_bench
and compares how far each sits under ff with what the reference capture measured (ref/*/*study_report.json).

  dyn_check.py [--bin DIR] [--json OUT]

A level here is the median 100 ms RMS of the held part of the note, mid channel, so recording gain drops out of
the comparison: only the step from one dynamic to the next is compared.
"""
import argparse, glob, json, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

REF = os.path.join(B.ROOT, "ref")


def ref_index():
    idx = {}
    for f in glob.glob(REF + "/*/*study_report.json") + glob.glob(REF + "/*/*_full_report.json"):
        try:
            d = json.load(open(f))
        except Exception:
            continue
        top = os.path.relpath(f, REF).split("/")[0]
        g = d.get("instruments") or d.get("sections") or {}
        if not isinstance(g, dict):
            continue
        for k, v in g.items():
            if not isinstance(v, dict):
                continue
            files = v.get("files") or v.get("clips") or []
            sub = v.get("dir") or k
            for c in files if isinstance(files, list) else []:
                if isinstance(c, dict) and "file" in c:
                    for key in (f"{top}/{sub}/{c['file']}", f"{top}/{k}/{c['file']}"):
                        idx.setdefault(key, c)
    return idx


def level(m, t_on, t_off):
    a, z = int((t_on + 0.35) * B.FS), int((t_off - 0.05) * B.FS)
    seg = m[a:z]
    if len(seg) < 4800:
        return None
    fr = [10 * np.log10(np.mean(seg[i:i + 4800] ** 2) + 1e-14) for i in range(0, len(seg) - 4800, 2400)]
    return float(np.median(fr))


def main():
    P = argparse.ArgumentParser()
    P.add_argument("--bin", default=os.path.join(B.ROOT, "target", "release"))
    P.add_argument("--json", default=None)
    a = P.parse_args()
    idx = ref_index()
    tmp = tempfile.mkdtemp()
    jobs, script = [], []
    for mf in sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "manifests", "*.json"))):
        man = json.load(open(mf))
        for inst, clips in man.items():
            dyn = {k: c for k, c in clips.items() if k in ("dyn-pp", "dyn-mp", "dyn-mf", "dyn-ff")}
            if "dyn-ff" not in dyn or len(dyn) < 2:
                continue
            for k, c in dyn.items():
                r = idx.get(c["ref"].replace("\\", "/"))
                rl = None if r is None else (r.get("ss_rms_db") if r.get("ss_rms_db") is not None else r.get("rms_db"))
                p = os.path.join(tmp, f"{inst}_{k}.wav")
                script.append(f"clip {inst} {c['dur']} {p}")
                on = [e[0] for e in c["events"] if e[1] == "on"]
                off = [e[0] for e in c["events"] if e[1] == "off"]
                for e in c["events"]:
                    script.append(f"{e[0]:.4f} " + " ".join(str(x) for x in e[1:]))
                jobs.append((inst, k, p, on[0] if on else 0.2, off[-1] if off else c["dur"] - 0.3, rl, r is not None and r.get("ss_rms_db") is not None))
    subprocess.run([a.bin + "/pms_bench"], input="\n".join(script), text=True, check=True, capture_output=True)
    res = {}
    for inst, k, p, t_on, t_off, rl, ss in jobs:
        m = B.load(p).mean(1)
        res.setdefault(inst, {})[k] = {"pms": level(m, t_on, t_off), "ref": rl, "ref_is_ss": ss}
    print(f"{'instrument':18s} {'clip':7s} {'ref re ff':>9s} {'pms re ff':>9s} {'error':>6s}")
    worst = []
    for inst, d in res.items():
        ff = d["dyn-ff"]
        for k in ("dyn-pp", "dyn-mp", "dyn-mf"):
            if k not in d or d[k]["pms"] is None or ff["pms"] is None:
                continue
            r = None if d[k]["ref"] is None or ff["ref"] is None else d[k]["ref"] - ff["ref"]
            q = d[k]["pms"] - ff["pms"]
            e = None if r is None else q - r
            d[k]["ref_re_ff"], d[k]["pms_re_ff"], d[k]["error"] = r, q, e
            print(f"{inst:18s} {k:7s} {('%9.1f' % r) if r is not None else '        -'} {q:9.1f} {('%6.1f' % e) if e is not None else '     -'}")
            if e is not None:
                worst.append((abs(e), inst, k, e))
    worst.sort(reverse=True)
    print("\nlargest errors:", ", ".join(f"{i} {k} {e:+.1f} dB" for _, i, k, e in worst[:12]))
    if a.json:
        json.dump(res, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
