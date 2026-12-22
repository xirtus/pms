#!/usr/bin/env python3
"""Frequency profile and recorded-sound check against open single-note recordings (VSCO-2-CE).

For each reference note: detect its pitch, render PMS on the same note (CC11 100, velocity 100, 4 s), and
compare over the held part:
  bands     long-term spectrum in octave bands 63 Hz-16 kHz, dB re the 250 Hz-4 kHz total (so gain drops out)
  regions   body (63-250), low-mid (250-800), mid (0.8-2.5k), presence (2.5-6k), air (6-16k): PMS minus reference
  width     correlation of left and right (1 = mono), and side over mid in dB
  crest     peak over RMS of the held part, dB
  flux      how much the spectrum moves frame to frame (dB), a stand-in for the life inside a held note
  room      level 150-400 ms after the note stops against the held level, dB (how much room it carries)

  profile_check.py VSCO_ROOT [--bin DIR] [--json OUT]
"""
import argparse, glob, json, os, subprocess, sys, tempfile
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B

PAIRS = [  # (pms id, glob under VSCO root, max files)
    ("solo_violin", "Strings/Solo Violin/Arco Vib/*_f*.wav", 3),
    ("sec_violin", "Strings/Violin Section/susVib/VlnEns_susVib_*_v2.wav", 3),
    ("sec_viola", "Strings/Viola Section/susvib/ViolaEns_susvib_*_v2_1.wav", 3),
    ("sec_cello", "Strings/Cello Section/susvib/susvib_*_v3_1.wav", 3),
    ("solo_bass", "Strings/Solo Contrabass/SusVib/BKCtbss_SusVib_*_v3_rr1.wav", 3),
    ("flute", "Woodwinds/Flute/susvib/LDFlute_susvib_*_v1_1.wav", 3),
    ("piccolo", "Woodwinds/Piccolo/Sus/piccolo_*_sustain1.wav", 3),
    ("oboe", "Woodwinds/Oboe/Vib/Oboe_Vib_*_v3_Main.wav", 3),
    ("bb_clarinet", "Woodwinds/Clarinet/susLong/*_v3_*.wav", 3),
    ("bassoon", "Woodwinds/Bassoon/vib/PSBassoon_*_v2_1.wav", 3),
    ("french_horn_f", "Brass/F Horn/sus/MOHorn_sus_*_v3_1.wav", 3),
    ("tenor_trombone", "Brass/Tenor Trombone/sus/tenortbn_sus_*_v3_1.wav", 3),
    ("bass_tuba", "Brass/Tuba/sus/Tuba3_sus_*_v3_rr1_Mid.wav", 3),
    ("bb_trumpet", "Brass/Trumpet/susvib/*_v2_rr1.wav", 3),
]
EDGES = [44, 88, 177, 354, 707, 1414, 2828, 5657, 11314, 22000]
NAMES = ["63", "125", "250", "500", "1k", "2k", "4k", "8k", "16k"]
REG = {"body": ("63", "125"), "low-mid": ("250", "500"), "mid": ("1k", "2k"), "presence": ("4k",), "air": ("8k", "16k")}


def load(p):
    x = B.load(p) if p.endswith(".wav") else None
    return x


def held(x, sr=B.FS):
    m = x.mean(1)
    e = np.array([np.mean(m[i:i + 2400] ** 2) for i in range(0, len(m) - 2400, 1200)]) + 1e-14
    ed = 10 * np.log10(e)
    on = np.flatnonzero(ed > ed.max() - 20)
    if len(on) < 6:
        return None, None
    a, z = on[0] + 8, on[-1] - 2          # skip the attack (~0.2 s) and the release
    if z - a < 10:
        return None, None
    return a * 1200, z * 1200 + 2400


def analyse(x):
    a, z = held(x)
    if a is None:
        return None
    seg = x[a:z]
    m = seg.mean(1)
    n = 8192
    fr = [np.abs(np.fft.rfft(m[i:i + n] * np.hanning(n))) ** 2 for i in range(0, len(m) - n, n // 2)]
    if not fr:
        return None
    S = np.mean(fr, 0)
    f = np.fft.rfftfreq(n, 1 / B.FS)
    bands = np.array([S[(f >= EDGES[i]) & (f < EDGES[i + 1])].sum() for i in range(len(NAMES))]) + 1e-20
    ref = bands[2:7].sum()
    bdb = 10 * np.log10(bands / ref)
    L = np.log10(np.array(fr)[:, (f > 100) & (f < 8000)] + 1e-20) * 10
    flux = float(np.mean(np.abs(np.diff(L, axis=0)))) if len(L) > 1 else 0.0
    l, r = seg[:, 0], seg[:, 1]
    corr = float(np.corrcoef(l, r)[0, 1]) if np.std(l) > 0 and np.std(r) > 0 else 1.0
    side = 10 * np.log10(np.mean(((l - r) / 2) ** 2) / (np.mean(((l + r) / 2) ** 2) + 1e-20) + 1e-20)
    crest = 20 * np.log10(np.max(np.abs(m)) / (np.sqrt(np.mean(m ** 2)) + 1e-20))
    mm = x.mean(1)
    held_db = 10 * np.log10(np.mean(m ** 2) + 1e-20)
    t0 = z + int(0.15 * B.FS)
    tail = mm[t0:t0 + int(0.25 * B.FS)]
    room = 10 * np.log10(np.mean(tail ** 2) + 1e-20) - held_db if len(tail) > 1000 else None
    return {"bands": dict(zip(NAMES, map(float, bdb))), "corr": corr, "side_db": float(side), "crest_db": float(crest), "flux_db": flux, "room_db": room}


def f0_of(x):
    m = x.mean(1)
    a, z = held(x)
    tr, _ = B.f0_track(m[a:z], 25, 2500)
    good = tr[tr[:, 1] > 0.6, 0]
    return float(np.median(good)) if len(good) else None


def main():
    P = argparse.ArgumentParser()
    P.add_argument("vsco")
    P.add_argument("--bin", default=os.path.join(B.ROOT, "target", "release"))
    P.add_argument("--json", default=None)
    a = P.parse_args()
    tmp = tempfile.mkdtemp()
    jobs, script = [], []
    for inst, pat, k in PAIRS:
        files = sorted(glob.glob(os.path.join(a.vsco, pat)))
        if not files:
            continue
        pick = [files[int(i)] for i in np.linspace(0, len(files) - 1, min(k, len(files)))]
        for fpath in pick:
            try:
                x = B.load(fpath) if True else None
            except AssertionError:
                x = None
            if x is None:
                import wave
                continue
            f0 = f0_of(x)
            if not f0:
                continue
            note = int(round(69 + 12 * np.log2(f0 / 440)))
            out = os.path.join(tmp, f"{inst}_{note}.wav")
            script += [f"clip {inst} 5.0 {out}", "0.0 cc 11 100", f"0.3 on {note} 100", f"4.3 off {note}"]
            jobs.append((inst, fpath, note, out, analyse(x)))
    subprocess.run([a.bin + "/pms_bench"], input="\n".join(script), text=True, check=True, capture_output=True)
    res = {}
    for inst, fpath, note, out, rm in jobs:
        pm = analyse(B.load(out))
        if rm is None or pm is None:
            continue
        res.setdefault(inst, []).append({"ref": os.path.basename(fpath), "note": note, "ref_m": rm, "pms_m": pm})
    print(f"{'instrument':15s} {'body':>6s} {'lowmid':>6s} {'mid':>6s} {'pres':>6s} {'air':>6s} | {'corr ref/pms':>12s} {'crest':>11s} {'flux':>11s} {'room':>11s}")
    summary = {}
    for inst, L in res.items():
        d = {}
        for rname, bs in REG.items():
            d[rname] = float(np.mean([np.mean([x["pms_m"]["bands"][b] - x["ref_m"]["bands"][b] for b in bs]) for x in L]))
        for key in ("corr", "crest_db", "flux_db", "room_db"):
            rv = [x["ref_m"][key] for x in L if x["ref_m"][key] is not None]
            pv = [x["pms_m"][key] for x in L if x["pms_m"][key] is not None]
            d[key] = (float(np.mean(rv)) if rv else None, float(np.mean(pv)) if pv else None)
        summary[inst] = d
        fmt = lambda t, f="{:.2f}": (f.format(t[0]) if t[0] is not None else "-") + "/" + (f.format(t[1]) if t[1] is not None else "-")
        print(f"{inst:15s} {d['body']:6.1f} {d['low-mid']:6.1f} {d['mid']:6.1f} {d['presence']:6.1f} {d['air']:6.1f} | {fmt(d['corr']):>12s} {fmt(d['crest_db'], '{:.1f}'):>11s} {fmt(d['flux_db'], '{:.2f}'):>11s} {fmt(d['room_db'], '{:.0f}'):>11s}")
    if a.json:
        json.dump({"pairs": res, "summary": summary}, open(a.json, "w"), indent=1)


if __name__ == "__main__":
    main()
