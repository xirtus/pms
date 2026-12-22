#!/usr/bin/env python3
"""Keep PMS on the SWAM frontier references.

The references are licensed audio and live only in the private repo
xirtus/pms-frontier-refs (never commit them here). Point PMS_REF at its ref/
folder, or copy it to ./ref (gitignored).

  python3 tools/bench/swam_guard.py check            # fail if any instrument got worse
  python3 tools/bench/swam_guard.py check tenor_sax  # just some instruments
  python3 tools/bench/swam_guard.py update [ids]     # accept the current scores as the new floor

The floor (tools/bench/swam_baseline.json) holds scores only, no audio. A change
may move a score up by at most the tolerance below; anything worse fails, so a
sound cannot drift away from the references unnoticed. Lower scores are better.
PMS_BENCH_BIN picks another pms_bench binary. Run it before merging any change to an engine, voicing.rs or reverb.rs.
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import bench  # noqa: E402

BASELINE = os.path.join(HERE, "swam_baseline.json")
# dB of allowed drift per metric (seed-stable renders; these cover float/platform noise)
TOL = {"harm": 0.25, "harm_ho": 0.35, "spec": 0.25, "noise": 1.0}


def refs_present():
    return os.path.isdir(bench.REF) and any(os.scandir(bench.REF))


def score(ids):
    res = bench.run(set(ids), binary=os.environ.get("PMS_BENCH_BIN"))
    return {i: {k: round(float(r["summary"][k]), 3) for k in TOL if isinstance(r["summary"].get(k), (int, float))} for i, r in res.items()}


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    base = json.load(open(BASELINE)) if os.path.exists(BASELINE) else {}
    ids = sys.argv[2:] or sorted(base)
    if not refs_present():
        print(f"swam_guard: no references at {bench.REF}; set PMS_REF to the pms-frontier-refs ref/ folder", file=sys.stderr)
        sys.exit(2)
    now = score(ids)
    if cmd == "update":
        base.update(now)
        json.dump(dict(sorted(base.items())), open(BASELINE, "w"), indent=1)
        print(f"swam_guard: floor updated for {len(now)} instruments")
        return
    bad = []
    print(f"{'instrument':18}" + "".join(f"{k:>16}" for k in TOL))
    for i in ids:
        row = f"{i:18}"
        for k, tol in TOL.items():
            b, n = base.get(i, {}).get(k), now.get(i, {}).get(k)
            if b is None or n is None:
                row += f"{'-':>16}"
                continue
            flag = " !" if n > b + tol else "  "
            if flag.strip():
                bad.append(f"{i} {k} {b:.2f} -> {n:.2f}")
            row += f"{b:7.2f} ->{n:5.2f}{flag}"
        print(row)
    if bad:
        print("\nswam_guard: FAILED, these moved away from the SWAM references:\n  " + "\n  ".join(bad))
        sys.exit(1)
    print("\nswam_guard: ok")


if __name__ == "__main__":
    main()
