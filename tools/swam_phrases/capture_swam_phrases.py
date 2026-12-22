#!/usr/bin/env python3
"""Records the SWAM phrase set on the Mac, one SWAM app at a time, the same way as the earlier
SWAM captures: MIDI through IAC Bus 1 (tools/midi_play.swift) and audio from BlackHole 2ch through
the CoreAudio HAL recorder (tools/rec_blackhole.swift, 48 kHz 16-bit, no dropped packets).

Each SWAM app's MIDI offset is probed first (a note is played and its pitch measured), so the
phrases sound at the pitch they were written at. Every take passes the click, dropout, level and
tail checks or is recorded again (3 tries).

    python3 tools/swam_phrases/make_phrases.py
    python3 tools/swam_phrases/capture_swam_phrases.py                 # every instrument found
    python3 tools/swam_phrases/capture_swam_phrases.py flute tenor_sax # some of them
    python3 tools/swam_phrases/capture_swam_phrases.py --list          # which SWAM apps are found

Takes go to ref/swam_phrases/<pms id>/<phrase>.wav (ignored by git here; they belong in the
private references repo, not in xirtus/pms). A report goes to ref/swam_phrases/capture_report.json.
"""
import argparse
import glob
import json
import math
import os
import subprocess
import sys
import time
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
PHR = os.path.join(HERE, "out")
REC, PLAY = "/tmp/rec_blackhole", "/tmp/midi_play"
APP_DIRS = ["/Applications/Audio Modeling", "/Applications"]
# earlier captures found these offsets (sounding = sent + offset); the probe checks them
KNOWN_OFFSET = {"flute": -12, "alto_flute": -12, "bass_flute": -12, "piccolo": 12, "oboe": -12,
                "english_horn": -12, "bassoon": -12, "contrabassoon": -12, "soprano_sax": -12, "alto_sax": -12,
                "tenor_sax": -12, "baritone_sax": -12, "bb_clarinet": 0, "french_horn_f": 12,
                "french_horn_bb": 12, "euphonium": 12, "bass_tuba": 12, "contrabass_tuba": 12,
                "alto_trombone": 0, "tenor_trombone": 12, "bass_trombone": 12, "tenor_bass_trombone": 12,
                "double_bass_trombone": 12}


def build_tools():
    cache = os.path.join(ROOT, ".tmp-swift-cache")
    os.makedirs(cache, exist_ok=True)
    env = dict(os.environ, TMPDIR=cache, CLANG_MODULE_CACHE_PATH=cache)
    if not os.path.exists(PLAY):
        subprocess.run(["swiftc", "-O", "-module-cache-path", cache, os.path.join(ROOT, "tools/midi_play.swift"),
                        "-o", PLAY, "-framework", "CoreMIDI"], check=True, env=env)
    if not os.path.exists(REC):
        subprocess.run(["swiftc", "-O", "-module-cache-path", cache, os.path.join(ROOT, "tools/rec_blackhole.swift"),
                        "-o", REC], check=True, env=env)


def find_app(name):
    for base in APP_DIRS:
        hits = glob.glob(os.path.join(base, "**", name + ".app"), recursive=True)
        if hits:
            return hits[0]
    # SWAM names vary a little between versions ("Trumpet Bb" / "Bb Trumpet"): match on the words
    words = [w.lower() for w in name.replace("SWAM", "").split()]
    for base in APP_DIRS:
        for h in glob.glob(os.path.join(base, "**", "SWAM*.app"), recursive=True):
            b = os.path.basename(h).lower()
            if all(w in b for w in words):
                return h
    return None


def quit_swam():
    out = subprocess.run(["pgrep", "-fl", "SWAM"], capture_output=True, text=True).stdout
    for line in out.splitlines():
        if ".app/" in line:
            app = line.split(".app/")[0].split("/")[-1]
            subprocess.run(["osascript", "-e", f'tell application "{app}" to quit'], capture_output=True)
    for _ in range(20):
        if not subprocess.run(["pgrep", "-f", "SWAM"], capture_output=True, text=True).stdout.strip():
            break
        time.sleep(0.3)
    time.sleep(1.5)


def read_wav(path):
    with wave.open(path, "rb") as w:
        sr, ch, raw = w.getframerate(), w.getnchannels(), w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    return sr, (x.reshape(-1, ch).mean(axis=1) if ch > 1 else x)


def f0_of(seg, sr):
    seg = seg - seg.mean()
    n = 1 << (2 * len(seg) - 1).bit_length()
    s = np.fft.rfft(seg, n)
    a = np.fft.irfft(s * np.conj(s), n)[:len(seg)]
    a /= a[0] + 1e-12
    lo, hi = int(sr / 2000), int(sr / 25)
    best = float(np.max(a[lo:hi]))
    if best < 0.5:
        return 0.0
    # the first lag that is nearly as strong as the best one is the period (not a multiple of it)
    r = a[lo:hi]
    peaks = [i for i in range(1, len(r) - 1) if r[i] >= r[i - 1] and r[i] >= r[i + 1] and r[i] > 0.85 * best]
    k = (peaks[0] if peaks else int(np.argmax(r))) + lo
    if 1 <= k < len(a) - 1:
        y0, y1, y2 = a[k - 1], a[k], a[k + 1]
        den = y0 - 2 * y1 + y2
        k = k + (0.5 * (y0 - y2) / den if abs(den) > 1e-12 else 0.0)
    return sr / k


def play_and_record(lines, seconds, out):
    if os.path.exists(out):
        os.remove(out)
    rec = subprocess.Popen([REC, f"{seconds:.2f}", out], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.08)
    p = subprocess.Popen([PLAY, "0"], stdin=subprocess.PIPE, text=True)
    p.communicate("\n".join(lines) + "\n")
    rec.wait()


def probe(sounding, guess=0):
    """Plays `sounding` at the likely offset first, then the others; returns the offset whose pitch
    comes out right (sounding = sent + offset)."""
    tmp = "/tmp/swam_phrase_probe.wav"
    for off in [guess] + [o for o in (0, -12, 12, -24, 24) if o != guess]:
        sent = sounding - off
        if not 0 <= sent <= 127:
            continue
        play_and_record(["0.0 176 123 0", "0.05 176 11 90", f"0.10 144 {sent} 96", f"0.90 128 {sent} 0"], 1.5, tmp)
        sr, x = read_wav(tmp)
        if np.max(np.abs(x)) < 10 ** (-45 / 20):
            continue
        f0 = f0_of(x[int(0.45 * sr):int(0.85 * sr)], sr)
        if f0 > 0:
            got = 69 + 12 * math.log2(f0 / 440)
            if abs(got - sounding) < 0.6:
                return off, round(f0, 2)
    return None, None


def check(path, sr, x):
    peak = 20 * math.log10(np.max(np.abs(x)) + 1e-12)
    env = np.abs(x)
    act = np.flatnonzero(env > 10 ** (-55 / 20))
    clicks = drops = 0
    if len(act) > sr // 10:
        seg = x[act[0]:act[-1] + 1]
        dx = np.abs(np.diff(seg))
        clicks = int(np.sum(dx > 25 * (dx.mean() + 1e-12)))
        core = x[act[0] + sr // 20:act[-1] - sr // 10]
        z = np.concatenate([[False], core == 0.0, [False]]).astype(np.int8)
        d = np.diff(z)
        drops = int(np.sum((np.flatnonzero(d == -1) - np.flatnonzero(d == 1)) >= 8))
    tail = 20 * math.log10(np.sqrt(np.mean(x[-sr // 10:] ** 2)) + 1e-12)
    ok = clicks == 0 and drops == 0 and -45 < peak < -0.5 and tail < -55
    return ok, {"peak_db": round(peak, 2), "clicks": clicks, "dropouts": drops, "tail_db": round(tail, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("only", nargs="*")
    ap.add_argument("--out", default=os.path.join(ROOT, "ref", "swam_phrases"))
    ap.add_argument("--list", action="store_true")
    args = ap.parse_args()
    index = json.load(open(os.path.join(PHR, "index.json")))
    if args.only:
        index = [i for i in index if i["pms"] in args.only]
    found = [(i, find_app(i["app"])) for i in index]
    for i, path in found:
        print(f"{i['pms']:22s} {i['app']:28s} {path or 'NOT FOUND'}")
    if args.list:
        return
    build_tools()
    report_path = os.path.join(args.out, "capture_report.json")
    report = json.load(open(report_path)) if os.path.exists(report_path) else {}
    for inst, path in found:
        if not path:
            report[inst["pms"]] = {"app": inst["app"], "error": "app not found"}
            continue
        pid = inst["pms"]
        print(f"\n== {inst['app']} ({pid})", flush=True)
        quit_swam()
        subprocess.run(["open", "-a", path], check=True)
        time.sleep(5.0)
        lo, hi = inst["range"]
        mid = (lo + hi) // 2
        off, f0 = probe(mid, KNOWN_OFFSET.get(pid, 0))
        if off is None:
            print("  no pitch from the app (is its output set to BlackHole 2ch?)", flush=True)
            report[pid] = {"app": inst["app"], "error": "probe found no pitch"}
            continue
        print(f"  offset {off:+d} st (sent {mid - off} -> {f0} Hz)", flush=True)
        d = os.path.join(args.out, pid)
        os.makedirs(d, exist_ok=True)
        rows = []
        for ph in inst["phrases"]:
            lines = []
            for line in open(os.path.join(PHR, pid, ph["phrase"] + ".play.txt")):
                f = line.split()
                st = int(f[1])
                if st & 0xF0 in (0x80, 0x90):
                    f[2] = str(int(f[2]) - off)
                lines.append(" ".join(f))
            out = os.path.join(d, ph["phrase"] + ".wav")
            for attempt in range(1, 4):
                play_and_record(lines, ph["seconds"], out)
                sr, x = read_wav(out)
                ok, q = check(out, sr, x)
                print(f"  [{'PASS' if ok else 'RETRY'}] {ph['phrase']:12s} {q}", flush=True)
                if ok:
                    break
                time.sleep(0.5)
            rows.append({"phrase": ph["phrase"], "ok": ok, **q, "seconds": ph["seconds"]})
        report[pid] = {"app": inst["app"], "app_path": path, "midi_offset": off, "probe_f0": f0, "takes": rows}
        with open(report_path, "w") as fh:
            json.dump(report, fh, indent=1)
    quit_swam()
    good = sum(r["ok"] for v in report.values() for r in v.get("takes", []))
    print(f"\n{good} takes passed. Report: {report_path}")


if __name__ == "__main__":
    main()
