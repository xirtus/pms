#!/usr/bin/env python3
"""
pms_harness.py — Zero-External-Dependency Physical Modeling Synthesis (PMS)
Black-Box Capture, Quality-Gate Verification, Acoustic A/B Scoring & Atlas CLI.

Part of `pms-education` (clean-room physical modeling for SYMP / Moan).

Subcommands:
  probe         Probe a running SWAM / AU instrument via CoreAudio HAL + CoreMIDI:
                checks audio peak (> -50 dBFS), detects MIDI transposition offset
                (0, -12, transposing horn, etc.), and discovers active CC 20-30
                parameters including bipolar (neutral=64) vs unipolar (neutral=0).
  verify        Run the full 0-click quality gate + acoustic extractor on a
                directory of WAVs and emit a structured JSON report.
  compare       Acoustic A/B scorecard between a reference WAV and a synth WAV
                (H1..H12 & H1..H16 MAE dB, F0 cents, centroid Hz, RMS, stereo S/M).
  rebuild-atlas Regenerate docs/pms-atlas/index.html from live ref/ JSONs & WAVs.
"""

import argparse
import cmath
import glob
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

TWO_PI = 2.0 * math.pi
EPS = 1e-12
REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Pure-Python Audio I/O & Fast Radix-2 FFT / Acoustic Analysis
# ---------------------------------------------------------------------------

def read_wav_stereo(path: str):
    """Read 16-bit or 24-bit PCM WAV into (fs, left_list, right_list) in [-1, 1]."""
    with wave.open(str(path), "rb") as wf:
        nch = wf.getnchannels()
        sw = wf.getsampwidth()
        fs = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)

    if sw == 2:
        total = nframes * nch
        ints = struct.unpack(f"<{total}h", raw)
        scale = 1.0 / 32768.0
        if nch == 1:
            mono = [x * scale for x in ints]
            return fs, mono, list(mono)
        left = [ints[i] * scale for i in range(0, total, nch)]
        right = [ints[i + 1] * scale for i in range(0, total, nch)]
        return fs, left, right
    elif sw == 3:
        scale = 1.0 / 8388608.0
        left, right = [], []
        step = 3 * nch
        for i in range(0, len(raw), step):
            b0, b1, b2 = raw[i], raw[i + 1], raw[i + 2]
            v = b0 | (b1 << 8) | (b2 << 16)
            if v & 0x800000:
                v -= 0x1000000
            lv = v * scale
            left.append(lv)
            if nch > 1:
                c0, c1, c2 = raw[i + 3], raw[i + 4], raw[i + 5]
                rv = c0 | (c1 << 8) | (c2 << 16)
                if rv & 0x800000:
                    rv -= 0x1000000
                right.append(rv * scale)
            else:
                right.append(lv)
        return fs, left, right
    else:
        raise ValueError(f"Unsupported sample width {sw} bytes in {path}")


def db20(x: float) -> float:
    return 20.0 * math.log10(max(abs(x), 1e-12))


def rms(samples) -> float:
    if not samples:
        return 0.0
    s = sum(x * x for x in samples)
    return math.sqrt(s / len(samples))


def fft_radix2(x):
    """Iterative Cooley-Tukey radix-2 FFT on a power-of-two complex list."""
    n = len(x)
    a = list(x)
    j = 0
    for i in range(1, n):
        bit = n >> 1
        while j & bit:
            j ^= bit
            bit >>= 1
        j ^= bit
        if i < j:
            a[i], a[j] = a[j], a[i]
    length = 2
    while length <= n:
        ang = -TWO_PI / length
        wlen = complex(math.cos(ang), math.sin(ang))
        half = length >> 1
        for i in range(0, n, length):
            w = 1.0 + 0.0j
            for k in range(half):
                u = a[i + k]
                v = a[i + k + half] * w
                a[i + k] = u + v
                a[i + k + half] = u - v
                w *= wlen
        length <<= 1
    return a


def find_active_region(mono, fs):
    """Locate (start_idx, end_idx, steady_start, steady_end) of the note."""
    n = len(mono)
    if n == 0:
        return 0, 0, 0, 0
    peak = max((abs(x) for x in mono), default=0.0)
    if peak < 1e-6:
        return 0, n, 0, n
    win = max(1, int(fs * 0.01))
    thresh = peak * 0.05
    start = 0
    for i in range(0, n - win, win):
        if rms(mono[i:i + win]) >= thresh:
            start = i
            break
    end = n
    for i in range(n - win, start, -win):
        if rms(mono[i:i + win]) >= thresh:
            end = min(n, i + win)
            break
    dur = max(1, end - start)
    ss_start = start + int(dur * 0.25)
    ss_end = start + int(dur * 0.78)
    if ss_end - ss_start < int(fs * 0.12):
        ss_start = start
        ss_end = end
    return start, end, ss_start, ss_end


def detect_clicks_and_dropouts(mono, fs, active_start, active_end):
    """
    Quality-gate click & zero-dropout detector.
    - clicks: sample discontinuities |dx| > max(25 * mean(|dx|), 0.025) AND
      second-difference impulse spike > 20 * mean(|d2x|).
    - zero_dropouts: runs of >= 16 consecutive exact-zero samples inside active note.
    """
    n = len(mono)
    if n < 64:
        return 0, 0

    # Compute mean |dx| on active region
    seg = mono[active_start:active_end] if active_end - active_start > 64 else mono
    if len(seg) < 16:
        return 0, 0

    diffs = [abs(seg[i] - seg[i - 1]) for i in range(1, len(seg))]
    mean_d1 = sum(diffs) / len(diffs)
    d1_thresh = max(25.0 * mean_d1, 0.025)

    clicks = 0
    cooldown = 0
    for i in range(1, len(seg) - 1):
        if cooldown > 0:
            cooldown -= 1
            continue
        d1 = abs(seg[i] - seg[i - 1])
        if d1 > d1_thresh:
            d2 = abs(seg[i + 1] - 2.0 * seg[i] + seg[i - 1])
            if d2 > max(18.0 * mean_d1, 0.020):
                clicks += 1
                cooldown = int(fs * 0.005)  # 5ms refractory window

    # Zero-dropout detection inside middle 80% of active audio
    z_start = active_start + int((active_end - active_start) * 0.10)
    z_end = active_start + int((active_end - active_start) * 0.90)
    zero_dropouts = 0
    run = 0
    for i in range(z_start, z_end):
        if mono[i] == 0.0:
            run += 1
        else:
            if run >= 16:
                zero_dropouts += 1
            run = 0
    if run >= 16:
        zero_dropouts += 1

    return clicks, zero_dropouts


def estimate_f0_autocorr(seg, fs, fmin=28.0, fmax=2200.0):
    """
    YIN-inspired normalized difference / autocorrelation F0 estimator with
    parabolic interpolation. Works reliably from Bass Tuba C1 (32.7 Hz) to
    Piccolo/Violin altissimo (~2100 Hz).
    """
    # Downsample by 2 for speed (24 kHz is plenty for F0 up to 2.2 kHz)
    ds = 2 if fs >= 44100 else 1
    fs_d = fs / ds
    x = seg[::ds]
    n = min(len(x), int(fs_d * 0.14))
    if n < 256:
        return 0.0
    x = x[:n]
    mean_x = sum(x) / n
    x = [v - mean_x for v in x]

    min_lag = max(2, int(fs_d / fmax))
    max_lag = min(n // 2 - 2, int(fs_d / fmin))
    if max_lag <= min_lag + 2:
        return 0.0

    # FFT-based autocorrelation for O(N log N) speed
    nfft = 1
    while nfft < 2 * n:
        nfft <<= 1
    buf = [complex(x[i], 0.0) if i < n else 0.0j for i in range(nfft)]
    X = fft_radix2(buf)
    P = [v * v.conjugate() for v in X]
    # Inverse FFT via conjugate trick
    P_conj = [v.conjugate() for v in P]
    ac_full = fft_radix2(P_conj)
    ac = [ac_full[i].real / nfft for i in range(max_lag + 2)]

    # Cumulative energy for YIN difference function d(tau)
    sq = [v * v for v in x]
    # Prefix sums of squared signal
    pref = [0.0] * (n + 1)
    for i in range(n):
        pref[i + 1] = pref[i] + sq[i]

    # Exact difference function d(tau) = sum_{j=0}^{W-1} (x[j] - x[j+tau])^2
    # Approximate with full-window autocorrelation + energy terms
    W = n - max_lag - 1
    if W < 64:
        return 0.0

    cmnd = [1.0] * (max_lag + 2)
    running_sum = 0.0
    for tau in range(1, max_lag + 1):
        # Use standard normalized autocorrelation difference approximation
        e0 = pref[n - tau]
        e1 = pref[n] - pref[tau]
        d_val = max(0.0, e0 + e1 - 2.0 * ac[tau])
        running_sum += d_val
        cmnd[tau] = (d_val * tau / running_sum) if running_sum > EPS else 1.0

    # Pick first dip below threshold 0.18, else global minimum
    best_tau = min_lag
    best_val = 1e9
    for tau in range(min_lag, max_lag):
        if cmnd[tau] < 0.18 and cmnd[tau] <= cmnd[tau - 1] and cmnd[tau] <= cmnd[tau + 1]:
            best_tau = tau
            best_val = cmnd[tau]
            break
    if best_val > 0.18:
        for tau in range(min_lag, max_lag):
            if cmnd[tau] < best_val:
                best_val = cmnd[tau]
                best_tau = tau

    # Parabolic interpolation around best_tau
    if min_lag < best_tau < max_lag:
        y0, y1, y2 = cmnd[best_tau - 1], cmnd[best_tau], cmnd[best_tau + 1]
        denom = (y0 - 2.0 * y1 + y2)
        if abs(denom) > EPS:
            delta = 0.5 * (y0 - y2) / denom
            best_tau = best_tau + max(-0.5, min(0.5, delta))

    return fs_d / best_tau if best_tau > 0 else 0.0


def hz_to_midi(hz: float) -> float:
    if hz <= 0.0:
        return 0.0
    return 69.0 + 12.0 * math.log2(hz / 440.0)


def extract_harmonics_and_spectrum(seg, fs, f0_hz, n_harm=16):
    """
    Compute Hann-windowed FFT spectral centroid, HNR (dB), and exact
    harmonic amplitudes H1..H16 (relative to H1 in dB) by peak-picking
    around k * f0_hz.
    """
    nfft = 8192
    if len(seg) < nfft:
        nfft = 1
        while nfft * 2 <= len(seg):
            nfft <<= 1
        nfft = max(1024, nfft)

    start = max(0, (len(seg) - nfft) // 2)
    chunk = seg[start:start + nfft]
    if len(chunk) < nfft:
        chunk = chunk + [0.0] * (nfft - len(chunk))

    # Hann window
    buf = [
        complex(chunk[i] * (0.5 - 0.5 * math.cos(TWO_PI * i / (nfft - 1))), 0.0)
        for i in range(nfft)
    ]
    spec = fft_radix2(buf)
    half = nfft // 2
    mags = [abs(spec[i]) / (nfft * 0.25) for i in range(half)]
    pows = [m * m for m in mags]
    df = fs / nfft

    # Spectral centroid (ignore DC < 20 Hz)
    min_bin = max(1, int(20.0 / df))
    num = sum((i * df) * mags[i] for i in range(min_bin, half))
    den = sum(mags[i] for i in range(min_bin, half))
    centroid_hz = num / den if den > EPS else 0.0

    # Exact harmonic peak picking H1..H16 + HNR
    h_db_abs = []
    harm_pow = 0.0
    used_bins = set()
    if f0_hz > 20.0:
        for k in range(1, n_harm + 1):
            fk = k * f0_hz
            if fk >= fs * 0.48:
                h_db_abs.append(-120.0)
                continue
            center = int(round(fk / df))
            radius = max(2, int(round(max(fk * 0.025, 1.5 * df) / df)))
            lo = max(1, center - radius)
            hi = min(half - 1, center + radius)
            pk_bin = max(range(lo, hi + 1), key=lambda b: mags[b])
            h_db_abs.append(db20(mags[pk_bin]))
            # Sum power in +/- 2 bins around harmonic peak
            for b in range(max(1, pk_bin - 2), min(half, pk_bin + 3)):
                if b not in used_bins:
                    used_bins.add(b)
                    harm_pow += pows[b]
    else:
        h_db_abs = [-120.0] * n_harm

    total_pow = sum(pows[min_bin:half])
    noise_pow = max(EPS, total_pow - harm_pow)
    hnr_db = 10.0 * math.log10(max(EPS, harm_pow) / noise_pow) if harm_pow > EPS else 0.0

    h1 = h_db_abs[0] if h_db_abs else -120.0
    h_rel = [round(v - h1, 2) for v in h_db_abs]
    return {
        "centroid_hz": round(centroid_hz, 1),
        "hnr_db": round(hnr_db, 2),
        "h1_db": round(h1, 2),
        "h_rel_db": h_rel,
    }


def stereo_metrics(left, right, ss_start, ss_end):
    """Compute Pearson stereo correlation and Side/Mid width (dB)."""
    l_seg = left[ss_start:ss_end]
    r_seg = right[ss_start:ss_end]
    if len(l_seg) < 16:
        return 1.0, -90.0
    dot = sum(l * r for l, r in zip(l_seg, r_seg))
    el = sum(l * l for l in l_seg)
    er = sum(r * r for r in r_seg)
    corr = dot / math.sqrt(max(EPS, el * er))
    mid_e = sum(((l + r) * 0.5) ** 2 for l, r in zip(l_seg, r_seg))
    side_e = sum(((l - r) * 0.5) ** 2 for l, r in zip(l_seg, r_seg))
    sm_db = 10.0 * math.log10(max(EPS, side_e) / max(EPS, mid_e))
    return round(corr, 4), round(sm_db, 2)


def analyze_wav(path: str) -> dict:
    """Full quality-gate and acoustic analysis for one WAV file."""
    fs, left, right = read_wav_stereo(path)
    mono = [(l + r) * 0.5 for l, r in zip(left, right)]
    n = len(mono)
    dur_s = n / float(fs) if fs > 0 else 0.0

    peak = max((abs(x) for x in mono), default=0.0)
    peak_dbfs = round(db20(peak), 2)

    active_start, active_end, ss_start, ss_end = find_active_region(mono, fs)
    ss_seg = mono[ss_start:ss_end]
    ss_rms_dbfs = round(db20(rms(ss_seg)), 2)

    tail_len = min(n, int(fs * 0.10))
    tail_rms_dbfs = round(db20(rms(mono[-tail_len:])), 2) if tail_len > 0 else -120.0

    clicks, zero_dropouts = detect_clicks_and_dropouts(mono, fs, active_start, active_end)
    f0_hz = estimate_f0_autocorr(ss_seg, fs)
    f0_midi_f = hz_to_midi(f0_hz) if f0_hz > 0 else 0.0
    nearest_midi = int(round(f0_midi_f)) if f0_hz > 0 else 0
    f0_cents = round((f0_midi_f - nearest_midi) * 100.0, 2) if f0_hz > 0 else 0.0

    spec = extract_harmonics_and_spectrum(ss_seg, fs, f0_hz, n_harm=16)
    corr, sm_db = stereo_metrics(left, right, ss_start, ss_end)

    gate_pass = (
        clicks == 0
        and zero_dropouts == 0
        and tail_rms_dbfs < -55.0
        and -45.0 < peak_dbfs < -0.5
    )

    return {
        "file": os.path.basename(path),
        "path": str(path),
        "sample_rate": fs,
        "duration_s": round(dur_s, 3),
        "gate_pass": gate_pass,
        "clicks": clicks,
        "zero_dropouts": zero_dropouts,
        "peak_dbfs": peak_dbfs,
        "ss_rms_dbfs": ss_rms_dbfs,
        "tail_rms_dbfs": tail_rms_dbfs,
        "f0_hz": round(f0_hz, 2),
        "nearest_midi": nearest_midi,
        "f0_cents": f0_cents,
        "centroid_hz": spec["centroid_hz"],
        "hnr_db": spec["hnr_db"],
        "h1_db": spec["h1_db"],
        "h1_h16_rel_db": spec["h_rel_db"],
        "stereo_corr": corr,
        "sm_width_db": sm_db,
    }


# ---------------------------------------------------------------------------
# Subcommand: verify
# ---------------------------------------------------------------------------

def cmd_verify(args):
    target = Path(args.dir)
    if not target.exists():
        print(f"Error: directory not found: {target}", file=sys.stderr)
        return 1

    if target.is_file() and target.suffix.lower() == ".wav":
        wavs = [target]
    else:
        pattern = "**/*.wav" if args.recursive else "*.wav"
        wavs = sorted(target.glob(pattern))

    if not wavs:
        print(f"No WAV files found in {target}", file=sys.stderr)
        return 1

    results = []
    for w in wavs:
        try:
            results.append(analyze_wav(str(w)))
        except Exception as exc:
            results.append({"file": w.name, "path": str(w), "error": str(exc), "gate_pass": False})

    passed = sum(1 for r in results if r.get("gate_pass"))
    total_clicks = sum(r.get("clicks", 0) for r in results)
    total_drops = sum(r.get("zero_dropouts", 0) for r in results)
    tails_ok = all(r.get("tail_rms_dbfs", 0.0) < -55.0 for r in results if "tail_rms_dbfs" in r)

    report = {
        "directory": str(target),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "summary": {
            "total_wavs": len(results),
            "passed_gate": passed,
            "failed_gate": len(results) - passed,
            "total_clicks": total_clicks,
            "total_zero_dropouts": total_drops,
            "all_tails_below_minus_55_dbfs": tails_ok,
        },
        "files": results,
    }

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(report, indent=2))

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"\nPMS Quality-Gate Verification: {target}")
        print("=" * 98)
        print(f"{'File':<28} {'Pass':<5} {'Clk':>3} {'Drp':>3} {'Peak':>7} {'Tail':>7} {'F0 Hz':>8} {'Cent':>6} {'Ctrd':>7} {'Corr':>6} {'S/M':>6}")
        print("-" * 98)
        for r in results:
            if "error" in r:
                print(f"{r['file']:<28} ERR   {r['error']}")
                continue
            status = "PASS" if r["gate_pass"] else "FAIL"
            print(
                f"{r['file'][:27]:<28} {status:<5} {r['clicks']:>3} {r['zero_dropouts']:>3} "
                f"{r['peak_dbfs']:>7.1f} {r['tail_rms_dbfs']:>7.1f} {r['f0_hz']:>8.2f} "
                f"{r['f0_cents']:>+6.1f} {r['centroid_hz']:>7.0f} {r['stereo_corr']:>6.3f} {r['sm_width_db']:>6.1f}"
            )
        print("-" * 98)
        print(
            f"Summary: {passed}/{len(results)} passed | clicks={total_clicks} | "
            f"zero_dropouts={total_drops} | all_tails<-55dBFS={tails_ok}"
        )
        if args.out:
            print(f"JSON report written to: {args.out}")

    return 0 if passed == len(results) else 2


# ---------------------------------------------------------------------------
# Subcommand: compare
# ---------------------------------------------------------------------------

def cmd_compare(args):
    ref = analyze_wav(args.ref_wav)
    syn = analyze_wav(args.synth_wav)

    n_cmp = min(args.harmonics, len(ref["h1_h16_rel_db"]), len(syn["h1_h16_rel_db"]))
    diffs_db = []
    per_h = []
    for k in range(n_cmp):
        rv = ref["h1_h16_rel_db"][k]
        sv = syn["h1_h16_rel_db"][k]
        # Skip harmonics below noise floor in both
        if rv < -75.0 and sv < -75.0:
            continue
        d = sv - rv
        diffs_db.append(abs(d))
        per_h.append({"h": k + 1, "ref_db": rv, "synth_db": sv, "delta_db": round(d, 2)})

    mae_db = round(sum(diffs_db) / len(diffs_db), 2) if diffs_db else 0.0
    f0_err_cents = (
        round(1200.0 * math.log2(syn["f0_hz"] / ref["f0_hz"]), 2)
        if ref["f0_hz"] > 10.0 and syn["f0_hz"] > 10.0
        else 0.0
    )
    centroid_delta = round(syn["centroid_hz"] - ref["centroid_hz"], 1)
    rms_delta = round(syn["ss_rms_dbfs"] - ref["ss_rms_dbfs"], 2)
    corr_delta = round(syn["stereo_corr"] - ref["stereo_corr"], 4)
    sm_delta = round(syn["sm_width_db"] - ref["sm_width_db"], 2)

    scorecard = {
        "ref_wav": args.ref_wav,
        "synth_wav": args.synth_wav,
        "harmonic_mae_db": mae_db,
        "harmonics_compared": len(per_h),
        "f0_ref_hz": ref["f0_hz"],
        "f0_synth_hz": syn["f0_hz"],
        "f0_error_cents": f0_err_cents,
        "centroid_ref_hz": ref["centroid_hz"],
        "centroid_synth_hz": syn["centroid_hz"],
        "centroid_delta_hz": centroid_delta,
        "ss_rms_delta_db": rms_delta,
        "stereo_corr_delta": corr_delta,
        "sm_width_delta_db": sm_delta,
        "per_harmonic": per_h,
    }

    if args.json:
        print(json.dumps(scorecard, indent=2))
        return 0

    print("\nPMS Acoustic A/B Scorecard")
    print("=" * 68)
    print(f"  Reference : {args.ref_wav}")
    print(f"  Synth     : {args.synth_wav}")
    print("-" * 68)
    print(f"  Harmonic MAE (H1..H{n_cmp:<2}) : {mae_db:>7.2f} dB")
    print(f"  F0 Pitch Error        : {f0_err_cents:>+7.2f} cents  ({ref['f0_hz']:.2f} vs {syn['f0_hz']:.2f} Hz)")
    print(f"  Spectral Centroid     : {centroid_delta:>+7.1f} Hz     ({ref['centroid_hz']:.0f} vs {syn['centroid_hz']:.0f} Hz)")
    print(f"  Steady-State RMS      : {rms_delta:>+7.2f} dB     ({ref['ss_rms_dbfs']:.1f} vs {syn['ss_rms_dbfs']:.1f} dBFS)")
    print(f"  Stereo Correlation    : {corr_delta:>+7.4f}        ({ref['stereo_corr']:.3f} vs {syn['stereo_corr']:.3f})")
    print(f"  Stereo S/M Width      : {sm_delta:>+7.2f} dB     ({ref['sm_width_db']:.1f} vs {syn['sm_width_db']:.1f} dB)")
    print("-" * 68)
    print(f"  {'Harm':<6} {'Ref (dB)':>10} {'Synth (dB)':>12} {'Delta (dB)':>12}")
    for row in per_h:
        print(f"  H{row['h']:<5} {row['ref_db']:>10.2f} {row['synth_db']:>12.2f} {row['delta_db']:>+12.2f}")
    print("=" * 68)
    return 0


# ---------------------------------------------------------------------------
# Subcommand: probe (CoreAudio HAL + CoreMIDI live instrument prober)
# ---------------------------------------------------------------------------

SWIFT_MIDI_PROBE = r"""
import CoreMIDI
import Foundation

guard CommandLine.arguments.count >= 5 else { exit(1) }
let note = UInt8(max(0, min(127, Int(CommandLine.arguments[1]) ?? 60)))
let hold = Double(CommandLine.arguments[2]) ?? 1.2
let ccNum = Int(CommandLine.arguments[3]) ?? -1
let ccVal = UInt8(max(0, min(127, Int(CommandLine.arguments[4]) ?? 0)))

guard MIDIGetNumberOfDestinations() > 0 else {
    fputs("No CoreMIDI destination found\n", stderr); exit(1)
}
let dest = MIDIGetDestination(0)
var client = MIDIClientRef()
var outPort = MIDIPortRef()
MIDIClientCreateWithBlock("PMS-Harness" as CFString, &client, nil)
MIDIOutputPortCreate(client, "Out" as CFString, &outPort)

func send(_ bytes: [UInt8]) {
    var pkt = MIDIPacket()
    pkt.timeStamp = 0
    pkt.length = UInt16(bytes.count)
    withUnsafeMutableBytes(of: &pkt.data) { $0.copyBytes(from: bytes) }
    var list = MIDIPacketList(numPackets: 1, packet: pkt)
    MIDISend(outPort, dest, &list)
}

send([0xB0, 123, 0])
send([0xB0, 7, 100])
send([0xB0, 11, 96])
send([0xB0, 1, 0])
send([0xE0, 0x00, 0x40])
if ccNum >= 0 && ccNum <= 127 {
    send([0xB0, UInt8(ccNum), ccVal])
}
Thread.sleep(forTimeInterval: 0.12)
send([0x90, note, 100])
Thread.sleep(forTimeInterval: hold)
send([0x80, note, 0])
Thread.sleep(forTimeInterval: 0.35)
if ccNum >= 0 && ccNum <= 127 {
    send([0xB0, UInt8(ccNum), 0])
}
MIDIPortDispose(outPort)
MIDIClientDispose(client)
"""


def ensure_rec_blackhole():
    bin_path = Path("/tmp/rec_blackhole")
    if bin_path.exists():
        return str(bin_path)
    src = REPO_ROOT / "tools" / "rec_blackhole.swift"
    if not src.exists():
        raise FileNotFoundError(f"Missing {src}")
    subprocess.run(
        ["swiftc", "-O", str(src), "-o", str(bin_path), "-framework", "CoreAudio", "-framework", "AudioToolbox"],
        check=True,
    )
    return str(bin_path)


def capture_probe_note(rec_bin: str, midi_bin: str, note: int, hold: float, cc_num: int, cc_val: int, wav_path: str):
    total_dur = hold + 1.55
    rec_proc = subprocess.Popen([rec_bin, f"{total_dur:.2f}", wav_path])
    time.sleep(0.10)
    subprocess.run([midi_bin, str(note), f"{hold:.2f}", str(cc_num), str(cc_val)], check=True)
    rec_proc.wait()
    return analyze_wav(wav_path)


def cmd_probe(args):
    rec_bin = ensure_rec_blackhole()
    with tempfile.TemporaryDirectory(prefix="pms_probe_") as tmpdir:
        midi_src = Path(tmpdir) / "midi_probe.swift"
        midi_bin = Path(tmpdir) / "midi_probe"
        midi_src.write_text(SWIFT_MIDI_PROBE)
        subprocess.run(
            ["swiftc", "-O", str(midi_src), "-o", str(midi_bin), "-framework", "CoreMIDI"],
            check=True,
        )

        # 1. Baseline note probe (audio peak + MIDI transposition offset)
        base_wav = str(Path(tmpdir) / "baseline.wav")
        base = capture_probe_note(rec_bin, str(midi_bin), args.note, args.hold, -1, 0, base_wav)
        audio_ok = base["peak_dbfs"] > -50.0
        midi_offset = (base["nearest_midi"] - args.note) if base["f0_hz"] > 20.0 else 0

        report = {
            "sent_midi": args.note,
            "audio_detected": audio_ok,
            "peak_dbfs": base["peak_dbfs"],
            "f0_hz": base["f0_hz"],
            "sounding_midi": base["nearest_midi"],
            "midi_offset_semitones": midi_offset,
            "baseline": base,
            "cc_probe": {},
        }

        print(f"\nPMS Instrument Probe (sent MIDI {args.note})")
        print("=" * 72)
        print(f"  Audio detected (> -50 dBFS) : {'YES' if audio_ok else 'NO'} ({base['peak_dbfs']:.2f} dBFS)")
        print(f"  Detected F0 / Sounding MIDI : {base['f0_hz']:.2f} Hz (MIDI {base['nearest_midi']}, offset {midi_offset:+d} st)")

        if audio_ok and not args.skip_cc:
            print("-" * 72)
            print(f"  {'CC':<6} {'Active':<7} {'Neutral':<8} {'dRMS':>7} {'dCtrd':>8} {'dHNR':>7} {'dF0(st)':>8}")
            print("-" * 72)
            for cc in range(args.cc_start, args.cc_end + 1):
                r0 = capture_probe_note(rec_bin, str(midi_bin), args.note, 0.9, cc, 0, str(Path(tmpdir) / f"cc{cc}_0.wav"))
                r64 = capture_probe_note(rec_bin, str(midi_bin), args.note, 0.9, cc, 64, str(Path(tmpdir) / f"cc{cc}_64.wav"))
                r115 = capture_probe_note(rec_bin, str(midi_bin), args.note, 0.9, cc, 115, str(Path(tmpdir) / f"cc{cc}_115.wav"))

                def dist(a, b):
                    return (
                        abs(a["ss_rms_dbfs"] - b["ss_rms_dbfs"]) * 2.0
                        + abs(a["centroid_hz"] - b["centroid_hz"]) / 150.0
                        + abs(a["hnr_db"] - b["hnr_db"]) * 0.6
                    )

                d_0_115 = dist(r0, r115)
                d_base_0 = dist(base, r0)
                d_base_64 = dist(base, r64)
                active = d_0_115 > 1.2 or max(d_base_0, dist(base, r115)) > 1.5
                # Bipolar detection: neutral=64 if val=64 is significantly closer to baseline than val=0
                inferred_neutral = 64 if (active and d_base_64 + 0.8 < d_base_0) else 0

                d_rms = round(r115["ss_rms_dbfs"] - r0["ss_rms_dbfs"], 2)
                d_ctrd = round(r115["centroid_hz"] - r0["centroid_hz"], 1)
                d_hnr = round(r115["hnr_db"] - r0["hnr_db"], 2)
                d_f0_st = (
                    round(12.0 * math.log2(r115["f0_hz"] / r0["f0_hz"]), 2)
                    if r0["f0_hz"] > 20.0 and r115["f0_hz"] > 20.0
                    else 0.0
                )

                report["cc_probe"][f"CC{cc}"] = {
                    "cc": cc,
                    "active": active,
                    "inferred_neutral": inferred_neutral,
                    "delta_0_to_115": {
                        "rms_db": d_rms,
                        "centroid_hz": d_ctrd,
                        "hnr_db": d_hnr,
                        "f0_st": d_f0_st,
                    },
                }
                print(
                    f"  CC{cc:<4} {'YES' if active else 'no':<7} {inferred_neutral:<8} "
                    f"{d_rms:>+7.2f} {d_ctrd:>+8.1f} {d_hnr:>+7.2f} {d_f0_st:>+8.2f}"
                )

        if args.out:
            Path(args.out).write_text(json.dumps(report, indent=2))
            print(f"\nProbe JSON written to: {args.out}")
        return 0 if audio_ok else 1


# ---------------------------------------------------------------------------
# Subcommand: capture-grid (dense chromatic capture with the exact MIDI kept)
# ---------------------------------------------------------------------------

def ensure_midi_play():
    out = Path("/tmp/midi_play")
    src = REPO_ROOT / "tools" / "midi_play.swift"
    if not out.exists() or out.stat().st_mtime < src.stat().st_mtime:
        subprocess.run(["swiftc", "-O", str(src), "-o", str(out), "-framework", "CoreMIDI"], check=True)
    return str(out)


def grid_jobs(lo, hi, step, dynamics, offset, takes, hold, tail):
    """(clip name, sounding note, seconds, bench events, raw MIDI) for every grid point."""
    for note in range(lo, hi + 1, step):
        for label, cc11, vel in dynamics:
            for take in range(1, takes + 1):
                sent, on, off = note + offset, 0.30, 0.30 + hold
                events = [[0.0, "cc", 7, 100], [0.0, "cc", 11, cc11], [on, "on", note, vel], [off, "off", note]]
                midi = [(0.0, 0xB0, 123, 0), (0.0, 0xE0, 0, 64), (0.0, 0xB0, 1, 0), (0.0, 0xB0, 7, 100),
                        (0.0, 0xB0, 11, cc11), (on, 0x90, sent, vel), (off, 0x80, sent, 64)]
                name = f"n{note:03d}-{label}" + (f"-t{take}" if takes > 1 else "")
                yield name, note, round(off + tail, 3), events, midi


def cmd_capture_grid(args):
    out = Path(args.dir)
    out.mkdir(parents=True, exist_ok=True)
    dyn = [(d.split(":")[0], int(d.split(":")[1]), int(d.split(":")[2])) for d in args.dynamics.split(",")]
    jobs = list(grid_jobs(args.low, args.high, args.step, dyn, args.offset, args.takes, args.hold, args.tail))
    todo = [j for j in jobs if args.redo or not (out / f"{j[0]}.wav").exists()]
    secs = sum(j[2] + 0.5 for j in todo)
    print(f"{len(todo)} of {len(jobs)} clips to record, about {secs / 60:.0f} min. Keep only one instrument app open.")
    if args.dry_run:
        for j in todo[:8]:
            print(" ", j[0], j[2], j[3])
        return 0
    rec, play = args.recorder or ensure_rec_blackhole(), args.player or ensure_midi_play()
    path = out / "grid.json"
    log = json.loads(path.read_text()) if path.exists() else {}
    failed = []
    for i, (name, note, dur, events, midi) in enumerate(todo, 1):
        wav = out / f"{name}.wav"
        for attempt in range(3):
            proc = subprocess.Popen([rec, f"{dur + 0.10:.2f}", str(wav)])
            time.sleep(0.10)
            subprocess.run([play], input="\n".join(" ".join(map(str, m)) for m in midi) + "\n", text=True, check=True)
            proc.wait()
            r = analyze_wav(str(wav))
            cents = 1200 * math.log2(r["f0_hz"] / (440 * 2 ** ((note - 69) / 12))) if r["f0_hz"] > 0 else None
            if r["gate_pass"]:
                break
        else:
            failed.append(name)
        log[name] = {"ref": wav.name, "dur": r["duration_s"], "note": note, "kind": "note", "by": "capture-grid",
                     "cc11": events[1][3], "vel": events[2][3], "events": [[round(e[0] + 0.10, 3) if e[0] else 0.0, *e[1:]] for e in events],
                     "gate_pass": r["gate_pass"], "peak_dbfs": r["peak_dbfs"], "cents": None if cents is None else round(cents, 1)}
        path.write_text(json.dumps(log, indent=1))
        print(f"[{i}/{len(todo)}] {name:14} peak {r['peak_dbfs']:6.1f} dBFS  {'ok' if r['gate_pass'] else 'FAILED GATE'}")
    if failed:
        print("Still failing after 3 tries:", ", ".join(failed))
    return 1 if failed else 0


# ---------------------------------------------------------------------------
# Subcommand: rebuild-atlas
# ---------------------------------------------------------------------------

def cmd_rebuild_atlas(args):
    builder = REPO_ROOT / "docs" / "pms-atlas" / "build_atlas.py"
    if not builder.exists():
        print(f"Error: atlas builder not found at {builder}", file=sys.stderr)
        return 1
    cmd = [sys.executable, str(builder)]
    if args.out:
        cmd.extend(["--out", args.out])
    res = subprocess.run(cmd)
    return res.returncode


# ---------------------------------------------------------------------------
# CLI Entrypoint
# ---------------------------------------------------------------------------

def build_parser():
    p = argparse.ArgumentParser(
        prog="pms_harness.py",
        description="Zero-dependency PMS Black-Box Capture, Quality-Gate & Acoustic A/B Harness",
    )
    sub = p.add_subparsers(dest="command", required=True)

    # probe
    sp_probe = sub.add_parser("probe", help="Probe a live SWAM app via CoreAudio HAL + IAC CoreMIDI")
    sp_probe.add_argument("--note", type=int, default=60, help="MIDI note to send (default: 60 / C4)")
    sp_probe.add_argument("--hold", type=float, default=1.2, help="Note hold seconds (default: 1.2)")
    sp_probe.add_argument("--cc-start", type=int, default=20, help="First CC to probe (default: 20)")
    sp_probe.add_argument("--cc-end", type=int, default=30, help="Last CC to probe (default: 30)")
    sp_probe.add_argument("--skip-cc", action="store_true", help="Only run baseline peak & MIDI offset check")
    sp_probe.add_argument("--out", help="Write probe JSON report to path")
    sp_probe.set_defaults(func=cmd_probe)

    # verify
    sp_ver = sub.add_parser("verify", help="Run 0-click quality gate & acoustic extraction on a WAV directory")
    sp_ver.add_argument("dir", help="Directory (or single WAV file) to verify")
    sp_ver.add_argument("-r", "--recursive", action="store_true", help="Recurse into subdirectories")
    sp_ver.add_argument("--out", help="Write structured JSON report to path")
    sp_ver.add_argument("--json", action="store_true", help="Print JSON report to stdout")
    sp_ver.set_defaults(func=cmd_verify)

    # compare
    sp_cmp = sub.add_parser("compare", help="Compute acoustic A/B scorecard between reference and synth WAV")
    sp_cmp.add_argument("ref_wav", help="Reference WAV file")
    sp_cmp.add_argument("synth_wav", help="Synthesized WAV file")
    sp_cmp.add_argument("--harmonics", type=int, default=12, help="Number of harmonics for MAE (default: 12, max 16)")
    sp_cmp.add_argument("--json", action="store_true", help="Print JSON scorecard to stdout")
    sp_cmp.set_defaults(func=cmd_compare)

    # capture-grid
    sp_cap = sub.add_parser("capture-grid", help="Record every semitone at several dynamics, with the exact MIDI saved (resumable)")
    sp_cap.add_argument("dir", help="Output folder, e.g. ref/dense/oboe")
    sp_cap.add_argument("--low", type=int, required=True, help="Lowest SOUNDING MIDI note")
    sp_cap.add_argument("--high", type=int, required=True, help="Highest sounding MIDI note")
    sp_cap.add_argument("--offset", type=int, default=0, help="Sent note minus sounding note (12 for transposed-octave apps)")
    sp_cap.add_argument("--step", type=int, default=1)
    sp_cap.add_argument("--dynamics", default="pp:30:100,mf:96:100,ff:127:100", help="name:CC11:velocity, comma separated")
    sp_cap.add_argument("--takes", type=int, default=1, help="Repeat each note to measure the reference's own variation")
    sp_cap.add_argument("--hold", type=float, default=1.4)
    sp_cap.add_argument("--tail", type=float, default=1.6)
    sp_cap.add_argument("--redo", action="store_true", help="Re-record clips that already exist")
    sp_cap.add_argument("--dry-run", action="store_true")
    sp_cap.add_argument("--recorder", help=argparse.SUPPRESS)
    sp_cap.add_argument("--player", help=argparse.SUPPRESS)
    sp_cap.set_defaults(func=cmd_capture_grid)

    # rebuild-atlas
    sp_atlas = sub.add_parser("rebuild-atlas", help="Regenerate docs/pms-atlas/index.html from ref/ JSONs & WAVs")
    sp_atlas.add_argument("--out", help="Optional custom output HTML path")
    sp_atlas.set_defaults(func=cmd_rebuild_atlas)

    return p


def main():
    parser = build_parser()
    args = parser.parse_args()
    sys.exit(args.func(args))


if __name__ == "__main__":
    main()
