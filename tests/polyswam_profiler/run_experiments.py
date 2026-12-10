#!/usr/bin/env python3
"""
PolySWAM Black-Box Behavioral Profiler
Strictly clean-room black-box stimulus-response experiments using public AU
parameter automation, MIDI events, and offline 48 kHz audio analysis.
Zero external Python packages required (pure stdlib).
"""

import json
import math
import os
import struct
import subprocess
import statistics
import time

HOST_BIN = "/tmp/polyswam_host"
OUT_DIR = "/tmp/polyswam_exp_wavs"
RESULTS_PATH = "/Users/xmacbookm5/Projects/pms-education/tests/polyswam_profiler/results.json"
SR = 48000

# Public AU parameter addresses (from polyswam_params.json)
P_MASTER_TUNE = 108338554
P_TRANSPOSE_MODE = 799133081   # 0=Smart, 1=Traditional
P_GLOBAL_TRANSPOSE = 2105703126 # 0..96 (-48..+48, def 48)
P_SENSITIVITY = 26880329       # 0..1 (0%..100%)
P_LOW_EXPRESSION = 444647654   # 0=OFF, 1=ON
P_ATTACK_1 = 574622528         # 500..1500 ms
P_VELOCITY_MODE = 1309094944   # 0=SWAM Classic, 1=Hybrid, 2=Velocity
P_ATTACK_2 = 1905557902        # 500..1500 ms
P_HUMAN_TIME = 3560141         # 0..1 (0.00..0.75)
P_HUMAN_PITCH = 106677056      # 0..1 (0.00..1.00)
P_POLYPHONY_LOCK = 978080641   # 0=OFF, 1=ON
P_POLY_ANALYSIS = 1849532936   # 0..1
P_EXPRESSION = 352031384       # 0..1
P_MACRO_1 = 1065737701         # Vibrato Depth
P_MACRO_2 = 1065737702         # Vibrato Rate
P_AMBIENCE = 345785969         # -9..0 dB
P_SOURCE_DELAY = 655530384     # 0=No Delay, 1=Real Delay, 2=Nearest
P_ABSORPTION = 766704962       # 0=HIGH, 0.5=MEDIUM, 1.0=LOW
P_ROOM_SIZE = 1068695671       # 0..1
P_MICS_SPREAD = 1425861412     # 10..150 cm
P_REVERB_MOD = 1445856409      # 0=OFF, 1=ON
P_MIC_POS = 1578007800         # 3.0..8.5 m

BASE_DRY_PARAMS = [
    {"address": P_HUMAN_TIME, "value": 0.0},
    {"address": P_HUMAN_PITCH, "value": 0.0},
    {"address": P_POLYPHONY_LOCK, "value": 0.0},
    {"address": P_POLY_ANALYSIS, "value": 0.5},
    {"address": P_VELOCITY_MODE, "value": 2.0},
    {"address": P_EXPRESSION, "value": 0.85},
    {"address": P_AMBIENCE, "value": 0.0},
    {"address": P_SOURCE_DELAY, "value": 0.0},
    {"address": P_ABSORPTION, "value": 0.5},
    {"address": P_ROOM_SIZE, "value": 0.45454547},
    {"address": P_MICS_SPREAD, "value": 0.06746415},
    {"address": P_MIC_POS, "value": 0.25454548},
    {"address": P_TRANSPOSE_MODE, "value": 0.0},
    {"address": P_GLOBAL_TRANSPOSE, "value": 48.0},
    {"address": P_MACRO_1, "value": 0.0},
    {"address": P_MACRO_2, "value": 0.0},
    {"address": P_SENSITIVITY, "value": 0.5},
    {"address": P_LOW_EXPRESSION, "value": 0.0},
]


def merge_params(overrides):
    d = {p["address"]: p["value"] for p in BASE_DRY_PARAMS}
    for k, v in overrides.items():
        d[k] = float(v)
    return [{"address": k, "value": v} for k, v in d.items()]


def note_on(t, note, vel=100, ch=0):
    return {"timeSec": float(t), "bytes": [0x90 | ch, int(note), int(vel)]}


def note_off(t, note, ch=0):
    return {"timeSec": float(t), "bytes": [0x80 | ch, int(note), 0]}


def cc(t, num, val, ch=0):
    return {"timeSec": float(t), "bytes": [0xB0 | ch, int(num), int(val)]}


def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69.0) / 12.0))


def read_wav_stereo(path):
    with open(path, "rb") as f:
        raw = f.read()[44:]
    n = len(raw) // 4
    s = struct.unpack(f"<{n}f", raw)
    return s[0::2], s[1::2]


def mono_mix(L, R):
    return [0.5 * (l + r) for l, r in zip(L, R)]


def rms(sig, start_s=0.0, end_s=None):
    i0 = max(0, int(start_s * SR))
    i1 = len(sig) if end_s is None else min(len(sig), int(end_s * SR))
    if i1 <= i0:
        return 0.0
    acc = 0.0
    for x in sig[i0:i1]:
        acc += x * x
    return math.sqrt(acc / (i1 - i0))


def db(val, floor=-120.0):
    if val <= 1e-12:
        return floor
    return max(floor, 20.0 * math.log10(val))


def find_onset_ms(sig, search_start_s, search_end_s, thresh_rel=0.05, thresh_abs=1e-4, win_ms=2.0):
    """Find first 2ms RMS window exceeding max(thresh_abs, thresh_rel * peak_rms)."""
    i0 = max(0, int(search_start_s * SR))
    i1 = min(len(sig), int(search_end_s * SR))
    step = max(1, int(0.0005 * SR))  # 0.5 ms hop
    win = max(1, int((win_ms / 1000.0) * SR))
    vals = []
    for i in range(i0, i1 - win, step):
        acc = 0.0
        for x in sig[i:i + win]:
            acc += x * x
        vals.append((i, math.sqrt(acc / win)))
    if not vals:
        return None, 0.0
    peak = max(v for _, v in vals)
    if peak < thresh_abs:
        return None, peak
    thr = max(thresh_abs, peak * thresh_rel)
    for idx, v in vals:
        if v >= thr:
            return (idx / SR) * 1000.0, peak
    return None, peak


def goertzel_mag(sig, freq_hz, start_idx, length):
    if length <= 0 or start_idx < 0 or start_idx + length > len(sig):
        return 0.0
    omega = 2.0 * math.pi * freq_hz / SR
    coeff = 2.0 * math.cos(omega)
    s0 = 0.0
    s1 = 0.0
    s2 = 0.0
    # Hann window
    inv_n = 2.0 * math.pi / max(1, length - 1)
    for n in range(length):
        w = 0.5 * (1.0 - math.cos(inv_n * n))
        s0 = sig[start_idx + n] * w + coeff * s1 - s2
        s2 = s1
        s1 = s0
    power = s1 * s1 + s2 * s2 - coeff * s1 * s2
    return math.sqrt(max(0.0, power)) / (length * 0.25)


def narrowband_onset_ms(sig, freq_hz, search_start_s, search_end_s, win_ms=16.0, hop_ms=1.0, thresh_rel=0.10):
    """Detect onset of a specific frequency component using sliding Goertzel."""
    i0 = max(0, int(search_start_s * SR))
    i1 = min(len(sig), int(search_end_s * SR))
    win = int((win_ms / 1000.0) * SR)
    hop = max(1, int((hop_ms / 1000.0) * SR))
    mags = []
    for i in range(i0, i1 - win, hop):
        m = goertzel_mag(sig, freq_hz, i, win)
        # Center of window minus half-window approximates leading edge
        mags.append((i + win * 0.25, m))
    if not mags:
        return None, 0.0
    peak = max(m for _, m in mags)
    if peak < 1e-4:
        return None, peak
    thr = peak * thresh_rel
    for idx, m in mags:
        if m >= thr:
            return (idx / SR) * 1000.0, peak
    return None, peak


def estimate_pitch_cents(sig, target_hz, start_s, dur_s=0.12):
    """Fine frequency estimation around target_hz via dense Goertzel + parabolic interpolation."""
    i0 = int(start_s * SR)
    n = int(dur_s * SR)
    if i0 + n > len(sig):
        n = len(sig) - i0
    if n < 256:
        return None
    # Search +/- 40 cents in 2-cent steps
    best_c = 0.0
    best_m = -1.0
    grid = [c for c in range(-40, 42, 2)]
    mags = []
    for c in grid:
        f = target_hz * (2.0 ** (c / 1200.0))
        m = goertzel_mag(sig, f, i0, n)
        mags.append(m)
        if m > best_m:
            best_m = m
            best_c = c
    if best_m < 1e-4:
        return None
    k = grid.index(best_c)
    if 0 < k < len(grid) - 1:
        y0, y1, y2 = mags[k - 1], mags[k], mags[k + 1]
        denom = (y0 - 2.0 * y1 + y2)
        if abs(denom) > 1e-12:
            delta = 0.5 * (y0 - y2) / denom
            return best_c + delta * 2.0
    return float(best_c)


def spectral_centroid_approx(sig, start_s, dur_s=0.10):
    """Estimate spectral centroid using 24 log-spaced Goertzel bands (120 Hz .. 8000 Hz)."""
    i0 = int(start_s * SR)
    n = min(int(dur_s * SR), len(sig) - i0)
    if n < 512:
        return 0.0
    freqs = [120.0 * (2.0 ** (k * 0.25)) for k in range(25)]  # 120 Hz to ~7680 Hz
    num = 0.0
    den = 0.0
    for f in freqs:
        m = goertzel_mag(sig, f, i0, n)
        num += f * m
        den += m
    return num / den if den > 1e-9 else 0.0


def stereo_correlation(L, R, start_s, end_s):
    i0 = max(0, int(start_s * SR))
    i1 = min(len(L), int(end_s * SR))
    if i1 <= i0:
        return 0.0
    num = 0.0
    dl = 0.0
    dr = 0.0
    for l, r in zip(L[i0:i1], R[i0:i1]):
        num += l * r
        dl += l * l
        dr += r * r
    denom = math.sqrt(dl * dr)
    return num / denom if denom > 1e-12 else 0.0


def run_batch(scenarios):
    os.makedirs(OUT_DIR, exist_ok=True)
    batch = {
        "sampleRate": SR,
        "blockSize": 512,
        "offline": True,
        "resetBetween": True,
        "scenarios": scenarios,
    }
    batch_path = "/tmp/polyswam_batch.json"
    with open(batch_path, "w") as f:
        json.dump(batch, f)
    t0 = time.time()
    subprocess.check_call([HOST_BIN, "render-batch", batch_path])
    print(f"Batch of {len(scenarios)} scenarios rendered in {time.time() - t0:.2f}s")


def main():
    scenarios = []
    meta = {}

    def add_sc(key, duration, params, events):
        wav = os.path.join(OUT_DIR, f"{key}.wav")
        scenarios.append({
            "durationSec": duration,
            "params": params,
            "events": events,
            "outWav": wav,
        })
        meta[key] = wav

    # ------------------------------------------------------------------
    # EXP 1A: Poly & Legato Analysis -> Added Latency sweep
    # ------------------------------------------------------------------
    for val in [0.0, 0.25, 0.5, 0.75, 1.0]:
        key = f"exp1a_ana_{int(val*100)}"
        add_sc(key, 1.0, merge_params({P_POLY_ANALYSIS: val}), [
            cc(0.01, 11, 110),
            note_on(0.20, 60, 100),
            note_off(0.70, 60),
        ])

    # ------------------------------------------------------------------
    # EXP 1B: 2-note onset delta sweep (coalescing window)
    # ------------------------------------------------------------------
    for delta_ms in [0, 2, 5, 10, 15, 20, 30, 50]:
        key = f"exp1b_delta_{delta_ms}"
        dt = delta_ms / 1000.0
        add_sc(key, 1.2, merge_params({P_POLY_ANALYSIS: 0.5}), [
            cc(0.01, 11, 110),
            note_on(0.20, 60, 100),
            note_on(0.20 + dt, 67, 100),
            note_off(0.85, 60),
            note_off(0.85, 67),
        ])

    # ------------------------------------------------------------------
    # EXP 1C: Overlap sweep (legato vs re-articulation boundary)
    # ------------------------------------------------------------------
    for ov_ms in [-30, -15, -5, 0, 5, 15, 30]:
        key = f"exp1c_ov_{ov_ms}"
        ov = ov_ms / 1000.0
        add_sc(key, 1.4, merge_params({P_POLY_ANALYSIS: 0.5}), [
            cc(0.01, 11, 110),
            note_on(0.15, 60, 100),
            note_off(0.55 + ov, 60),
            note_on(0.55, 64, 100),
            note_off(1.05, 64),
        ])

    # ------------------------------------------------------------------
    # EXP 2A: Voice-leading I-IV-V-I & A-B-A memory affinity
    # ------------------------------------------------------------------
    add_sc("exp2a_prog", 3.6, merge_params({P_MICS_SPREAD: 1.0, P_POLY_ANALYSIS: 0.5}), [
        cc(0.01, 11, 105),
        # I: C4 E4 G4
        note_on(0.15, 60, 100), note_on(0.15, 64, 100), note_on(0.15, 67, 100),
        note_off(0.90, 60), note_off(0.90, 64), note_off(0.90, 67),
        # IV: C4 F4 A4
        note_on(0.92, 60, 100), note_on(0.92, 65, 100), note_on(0.92, 69, 100),
        note_off(1.70, 60), note_off(1.70, 65), note_off(1.70, 69),
        # V: B3 D4 G4
        note_on(1.72, 59, 100), note_on(1.72, 62, 100), note_on(1.72, 67, 100),
        note_off(2.50, 59), note_off(2.50, 62), note_off(2.50, 67),
        # I: C4 E4 G4
        note_on(2.52, 60, 100), note_on(2.52, 64, 100), note_on(2.52, 67, 100),
        note_off(3.30, 60), note_off(3.30, 64), note_off(3.30, 67),
    ])

    # EXP 2B: Range & Smart vs Traditional Transpose
    for tmode, tname in [(0.0, "smart"), (1.0, "trad")]:
        add_sc(f"exp2b_low_{tname}", 1.0, merge_params({P_TRANSPOSE_MODE: tmode}), [
            cc(0.01, 11, 110), note_on(0.15, 28, 100), note_off(0.75, 28)
        ])
        add_sc(f"exp2b_high_{tname}", 1.0, merge_params({P_TRANSPOSE_MODE: tmode}), [
            cc(0.01, 11, 110), note_on(0.15, 96, 100), note_off(0.75, 96)
        ])

    # ------------------------------------------------------------------
    # EXP 3: Dynamic Translation Modes (Classic / Hybrid / Velocity)
    # ------------------------------------------------------------------
    for mode, mname in [(0.0, "classic"), (1.0, "hybrid"), (2.0, "velocity")]:
        for vel in [16, 32, 64, 96, 112, 127]:
            key = f"exp3_{mname}_v{vel}"
            add_sc(key, 1.3, merge_params({P_VELOCITY_MODE: mode, P_EXPRESSION: 0.65}), [
                cc(0.01, 11, 80),
                note_on(0.15, 64, vel),
                note_off(1.05, 64),
            ])
        # Also test CC11=0 (silence vs velocity-driven) and CC11 ramp
        add_sc(f"exp3_{mname}_cc0", 1.0, merge_params({P_VELOCITY_MODE: mode, P_EXPRESSION: 0.0}), [
            cc(0.01, 11, 0),
            note_on(0.15, 64, 100),
            note_off(0.75, 64),
        ])
        ramp_evs = [cc(0.01, 11, 35), note_on(0.15, 64, 96)]
        for step in range(20):
            t = 0.25 + step * 0.04
            val = int(35 + (120 - 35) * (step / 19.0))
            ramp_evs.append(cc(t, 11, val))
        ramp_evs.append(note_off(1.15, 64))
        add_sc(f"exp3_{mname}_ramp", 1.35, merge_params({P_VELOCITY_MODE: mode}), ramp_evs)

    # ------------------------------------------------------------------
    # EXP 4: Three-Axis Ensemble Humanization ("Human Touch")
    # ------------------------------------------------------------------
    for lvl in [0.0, 0.25, 0.5, 0.75, 1.0]:
        key = f"exp4_ht_{int(lvl*100)}"
        evs = [cc(0.01, 11, 105)]
        for rep in range(12):
            t0 = 0.15 + rep * 0.42
            for n in [60, 64, 67, 72]:
                evs.append(note_on(t0, n, 100))
                evs.append(note_off(t0 + 0.28, n))
        add_sc(key, 5.4, merge_params({
            P_HUMAN_TIME: lvl,
            P_HUMAN_PITCH: lvl,
            P_POLY_ANALYSIS: 0.5,
        }), evs)

    # ------------------------------------------------------------------
    # EXP 5: Macros (Vibrato Depth/Rate) & Polyphony Lock
    # ------------------------------------------------------------------
    for m1 in [0.0, 0.5, 1.0]:
        for m2 in [0.0, 0.5, 1.0]:
            key = f"exp5a_m1_{int(m1*100)}_m2_{int(m2*100)}"
            add_sc(key, 1.6, merge_params({P_MACRO_1: m1, P_MACRO_2: m2}), [
                cc(0.01, 11, 105),
                cc(0.02, 1, int(m1 * 127)),
                cc(0.02, 19, int(m2 * 127)),
                note_on(0.15, 69, 100),  # A4 = 440 Hz
                note_off(1.40, 69),
            ])

    for lock in [0.0, 1.0]:
        key = f"exp5b_lock_{int(lock)}"
        add_sc(key, 2.2, merge_params({P_POLYPHONY_LOCK: lock, P_POLY_ANALYSIS: 0.5}), [
            cc(0.01, 11, 105),
            # 3-note chord
            note_on(0.15, 60, 100), note_on(0.15, 64, 100), note_on(0.15, 67, 100),
            note_off(0.85, 60), note_off(0.85, 64), note_off(0.85, 67),
            # Single note immediately after
            note_on(0.95, 72, 100),
            note_off(1.85, 72),
        ])

    # ------------------------------------------------------------------
    # EXP 6: Articulation & Playing-Technique Inference (Duration & Vel)
    # ------------------------------------------------------------------
    for dur_ms in [40, 80, 150, 300, 500]:
        key = f"exp6a_dur_{dur_ms}"
        add_sc(key, 1.2, merge_params({}), [
            cc(0.01, 11, 110),
            note_on(0.15, 67, 105),
            note_off(0.15 + dur_ms / 1000.0, 67),
        ])
    for vel in [32, 80, 127]:
        key = f"exp6b_vel_{vel}"
        add_sc(key, 1.2, merge_params({}), [
            cc(0.01, 11, 110),
            note_on(0.15, 67, vel),
            note_off(0.45, 67),
        ])

    # ------------------------------------------------------------------
    # EXP 7: Acoustic Stage (Ambiente)
    # ------------------------------------------------------------------
    amb_cases = [
        ("amb_dry", {P_AMBIENCE: 0.0, P_ROOM_SIZE: 0.0, P_ABSORPTION: 0.0, P_MIC_POS: 0.0, P_MICS_SPREAD: 0.0, P_SOURCE_DELAY: 0.0}),
        ("amb_med", {P_AMBIENCE: 0.67, P_ROOM_SIZE: 0.45, P_ABSORPTION: 0.5, P_MIC_POS: 0.25, P_MICS_SPREAD: 0.07, P_SOURCE_DELAY: 0.0}),
        ("amb_large_lowabs", {P_AMBIENCE: 1.0, P_ROOM_SIZE: 1.0, P_ABSORPTION: 1.0, P_MIC_POS: 1.0, P_MICS_SPREAD: 0.5, P_SOURCE_DELAY: 0.0}),
        ("amb_large_highabs", {P_AMBIENCE: 1.0, P_ROOM_SIZE: 1.0, P_ABSORPTION: 0.0, P_MIC_POS: 1.0, P_MICS_SPREAD: 0.5, P_SOURCE_DELAY: 0.0}),
        ("amb_wide_mics", {P_AMBIENCE: 0.8, P_ROOM_SIZE: 0.5, P_ABSORPTION: 0.5, P_MIC_POS: 0.5, P_MICS_SPREAD: 1.0, P_SOURCE_DELAY: 0.0}),
        ("amb_real_delay", {P_AMBIENCE: 0.67, P_ROOM_SIZE: 0.5, P_ABSORPTION: 0.5, P_MIC_POS: 1.0, P_MICS_SPREAD: 0.07, P_SOURCE_DELAY: 1.0}),
        ("amb_nearest_delay", {P_AMBIENCE: 0.67, P_ROOM_SIZE: 0.5, P_ABSORPTION: 0.5, P_MIC_POS: 1.0, P_MICS_SPREAD: 0.07, P_SOURCE_DELAY: 2.0}),
    ]
    for cname, overrides in amb_cases:
        add_sc(f"exp7_{cname}", 2.6, merge_params(overrides), [
            cc(0.01, 11, 115),
            note_on(0.15, 72, 120),
            note_off(0.20, 72),
        ])

    # Run all renders in one batch!
    run_batch(scenarios)

    # ==================================================================
    # ANALYZE ALL WAVS
    # ==================================================================
    results = {}

    # --- EXP 1A ---
    exp1a = []
    for val in [0.0, 0.25, 0.5, 0.75, 1.0]:
        L, R = read_wav_stereo(meta[f"exp1a_ana_{int(val*100)}"])
        m = mono_mix(L, R)
        onset_ms, peak = find_onset_ms(m, 0.19, 0.45, thresh_rel=0.05)
        lat_ms = (onset_ms - 200.0) if onset_ms is not None else None
        exp1a.append({"analysis_param": val, "onset_latency_ms": round(lat_ms, 2) if lat_ms is not None else None, "peak_rms": round(peak, 5)})
    results["exp1a_analysis_latency"] = exp1a

    # --- EXP 1B ---
    exp1b = []
    f_c4 = midi_to_hz(60)
    f_g4 = midi_to_hz(67)
    for delta_ms in [0, 2, 5, 10, 15, 20, 30, 50]:
        L, R = read_wav_stereo(meta[f"exp1b_delta_{delta_ms}"])
        m = mono_mix(L, R)
        on_c, pk_c = narrowband_onset_ms(m, f_c4, 0.19, 0.50)
        on_g, pk_g = narrowband_onset_ms(m, f_g4, 0.19, 0.50)
        diff = (on_g - on_c) if (on_c is not None and on_g is not None) else None
        exp1b.append({
            "input_delta_ms": delta_ms,
            "c4_onset_ms": round(on_c - 200.0, 2) if on_c is not None else None,
            "g4_onset_ms": round(on_g - 200.0, 2) if on_g is not None else None,
            "measured_delta_ms": round(diff, 2) if diff is not None else None,
            "c4_mag": round(pk_c, 5),
            "g4_mag": round(pk_g, 5),
        })
    results["exp1b_coalescing_window"] = exp1b

    # --- EXP 1C ---
    exp1c = []
    for ov_ms in [-30, -15, -5, 0, 5, 15, 30]:
        L, R = read_wav_stereo(meta[f"exp1c_ov_{ov_ms}"])
        m = mono_mix(L, R)
        steady_before = rms(m, 0.35, 0.50)
        steady_after = rms(m, 0.70, 0.90)
        # Measure minimum 5ms RMS in transition window [0.51s, 0.65s]
        min_r = 1e9
        win = int(0.005 * SR)
        for i in range(int(0.51 * SR), int(0.65 * SR), int(0.001 * SR)):
            r = math.sqrt(sum(x * x for x in m[i:i + win]) / win)
            if r < min_r:
                min_r = r
        ref = max(1e-6, min(steady_before, steady_after))
        dip_db = db(min_r / ref)
        exp1c.append({
            "overlap_ms": ov_ms,
            "steady_before_db": round(db(steady_before), 2),
            "steady_after_db": round(db(steady_after), 2),
            "transition_dip_db": round(dip_db, 2),
        })
    results["exp1c_legato_overlap"] = exp1c

    # --- EXP 2A ---
    L, R = read_wav_stereo(meta["exp2a_prog"])
    chords = [
        ("I_1", 0.35, [60, 64, 67]),
        ("IV", 1.15, [60, 65, 69]),
        ("V", 1.95, [59, 62, 67]),
        ("I_2", 2.75, [60, 64, 67]),
    ]
    exp2a = []
    for cname, t_mid, notes in chords:
        i0 = int(t_mid * SR)
        n = int(0.25 * SR)
        note_pans = {}
        for note in notes:
            f = midi_to_hz(note)
            ml = goertzel_mag(L, f, i0, n)
            mr = goertzel_mag(R, f, i0, n)
            pan_db = db(mr / max(1e-9, ml))
            note_pans[str(note)] = {"L_mag": round(ml, 5), "R_mag": round(mr, 5), "R_over_L_db": round(pan_db, 2)}
        exp2a.append({"chord": cname, "note_stereo": note_pans})
    results["exp2a_voice_leading_stereo"] = exp2a

    # --- EXP 2B ---
    exp2b = {}
    for tname in ["smart", "trad"]:
        for label, base_note, check_notes in [("low_E1_28", 28, [28, 40, 52]), ("high_C7_96", 96, [96, 84, 72])]:
            L, R = read_wav_stereo(meta[f"exp2b_{'low' if base_note==28 else 'high'}_{tname}"])
            m = mono_mix(L, R)
            i0, n = int(0.30 * SR), int(0.25 * SR)
            mags = {str(cn): round(goertzel_mag(m, midi_to_hz(cn), i0, n), 5) for cn in check_notes}
            exp2b[f"{label}_{tname}"] = {"total_rms_db": round(db(rms(m, 0.25, 0.70)), 2), "octave_mags": mags}
    results["exp2b_range_transpose"] = exp2b

    # --- EXP 3 ---
    exp3 = {}
    for mname in ["classic", "hybrid", "velocity"]:
        rows = []
        for vel in [16, 32, 64, 96, 112, 127]:
            L, R = read_wav_stereo(meta[f"exp3_{mname}_v{vel}"])
            m = mono_mix(L, R)
            # 10ms RMS envelope from 0.15s to 1.05s
            win = int(0.010 * SR)
            hop = int(0.002 * SR)
            env = []
            for i in range(int(0.15 * SR), int(1.00 * SR) - win, hop):
                r = math.sqrt(sum(x * x for x in m[i:i + win]) / win)
                env.append((i / SR, r))
            pk = max(r for _, r in env) if env else 0.0
            t10 = next((t for t, r in env if r >= 0.10 * pk), None) if pk > 1e-4 else None
            t90 = next((t for t, r in env if r >= 0.90 * pk), None) if pk > 1e-4 else None
            atk_ms = (t90 - t10) * 1000.0 if (t10 is not None and t90 is not None) else None
            sustain = rms(m, 0.75, 1.00)
            rows.append({
                "velocity": vel,
                "peak_db": round(db(pk), 2),
                "sustain_db": round(db(sustain), 2),
                "sustain_minus_peak_db": round(db(sustain) - db(pk), 2),
                "attack_10_90_ms": round(atk_ms, 1) if atk_ms is not None else None,
            })
        # CC0 & ramp
        L0, R0 = read_wav_stereo(meta[f"exp3_{mname}_cc0"])
        m0 = mono_mix(L0, R0)
        Lr, Rr = read_wav_stereo(meta[f"exp3_{mname}_ramp"])
        mr = mono_mix(Lr, Rr)
        exp3[mname] = {
            "velocity_sweep": rows,
            "cc11_zero_rms_db": round(db(rms(m0, 0.25, 0.70)), 2),
            "cc11_ramp_start_db": round(db(rms(mr, 0.25, 0.40)), 2),
            "cc11_ramp_end_db": round(db(rms(mr, 0.90, 1.10)), 2),
            "cc11_ramp_delta_db": round(db(rms(mr, 0.90, 1.10)) - db(rms(mr, 0.25, 0.40)), 2),
        }
    results["exp3_dynamic_modes"] = exp3

    # --- EXP 4 ---
    exp4 = []
    f_c5 = midi_to_hz(72)
    for lvl in [0.0, 0.25, 0.5, 0.75, 1.0]:
        L, R = read_wav_stereo(meta[f"exp4_ht_{int(lvl*100)}"])
        m = mono_mix(L, R)
        onsets = []
        pitches = []
        levels = []
        centroids = []
        for rep in range(12):
            t0 = 0.15 + rep * 0.42
            on_ms, _ = find_onset_ms(m, t0 - 0.005, t0 + 0.12, thresh_rel=0.08)
            if on_ms is not None:
                onsets.append(on_ms - t0 * 1000.0)
            c = estimate_pitch_cents(m, f_c5, t0 + 0.08, dur_s=0.14)
            if c is not None:
                pitches.append(c)
            levels.append(db(rms(m, t0 + 0.06, t0 + 0.24)))
            centroids.append(spectral_centroid_approx(m, t0 + 0.06, dur_s=0.12))
        exp4.append({
            "human_touch": lvl,
            "n_reps": len(onsets),
            "onset_mean_ms": round(statistics.mean(onsets), 2) if onsets else None,
            "onset_std_ms": round(statistics.stdev(onsets), 2) if len(onsets) > 1 else 0.0,
            "onset_range_ms": round(max(onsets) - min(onsets), 2) if onsets else None,
            "pitch_mean_cents": round(statistics.mean(pitches), 2) if pitches else None,
            "pitch_std_cents": round(statistics.stdev(pitches), 2) if len(pitches) > 1 else 0.0,
            "pitch_range_cents": round(max(pitches) - min(pitches), 2) if pitches else None,
            "level_std_db": round(statistics.stdev(levels), 3) if len(levels) > 1 else 0.0,
            "centroid_std_hz": round(statistics.stdev(centroids), 1) if len(centroids) > 1 else 0.0,
        })
    results["exp4_human_touch"] = exp4

    # --- EXP 5A & 5B ---
    exp5a = []
    for m1 in [0.0, 0.5, 1.0]:
        for m2 in [0.0, 0.5, 1.0]:
            L, R = read_wav_stereo(meta[f"exp5a_m1_{int(m1*100)}_m2_{int(m2*100)}"])
            m = mono_mix(L, R)
            # Track pitch every 20ms from 0.40s to 1.20s
            track = []
            t = 0.40
            while t <= 1.20:
                c = estimate_pitch_cents(m, 440.0, t, dur_s=0.05)
                if c is not None:
                    track.append(c)
                t += 0.02
            if len(track) > 4:
                mean_c = statistics.mean(track)
                p2p = max(track) - min(track)
                # Count zero-crossings around mean to estimate vibrato Hz
                zc = 0
                for a, b in zip(track[:-1], track[1:]):
                    if (a - mean_c) * (b - mean_c) < 0:
                        zc += 1
                vib_hz = (zc / 2.0) / ((len(track) - 1) * 0.02)
            else:
                p2p, vib_hz = 0.0, 0.0
            exp5a.append({"macro1_depth": m1, "macro2_rate": m2, "vib_p2p_cents": round(p2p, 1), "vib_rate_hz": round(vib_hz, 2)})
    results["exp5a_macros_vibrato"] = exp5a

    exp5b = {}
    for lock in [0.0, 1.0]:
        L, R = read_wav_stereo(meta[f"exp5b_lock_{int(lock)}"])
        m = mono_mix(L, R)
        chord_db = db(rms(m, 0.30, 0.75))
        solo_db = db(rms(m, 1.15, 1.70))
        exp5b[f"lock_{int(lock)}"] = {
            "chord_rms_db": round(chord_db, 2),
            "single_note_rms_db": round(solo_db, 2),
            "solo_minus_chord_db": round(solo_db - chord_db, 2),
            "stereo_corr_solo": round(stereo_correlation(L, R, 1.15, 1.70), 3),
        }
    results["exp5b_polyphony_lock"] = exp5b

    # --- EXP 6 ---
    exp6a = []
    for dur_ms in [40, 80, 150, 300, 500]:
        L, R = read_wav_stereo(meta[f"exp6a_dur_{dur_ms}"])
        m = mono_mix(L, R)
        pk = max(abs(x) for x in m)
        body = rms(m, 0.16, 0.16 + max(0.03, dur_ms / 1000.0))
        crest = db(pk / max(1e-9, body))
        cent = spectral_centroid_approx(m, 0.16, dur_s=min(0.10, max(0.03, dur_ms / 1000.0)))
        # Release tail: time from note_off until 10ms RMS drops 20 dB below body
        off_t = 0.15 + dur_ms / 1000.0
        thr = body * 0.1  # -20 dB
        rt20 = None
        win = int(0.010 * SR)
        for i in range(int(off_t * SR), len(m) - win, int(0.002 * SR)):
            r = math.sqrt(sum(x * x for x in m[i:i + win]) / win)
            if r <= thr:
                rt20 = (i / SR - off_t) * 1000.0
                break
        exp6a.append({
            "dur_ms": dur_ms,
            "body_rms_db": round(db(body), 2),
            "crest_db": round(crest, 2),
            "centroid_hz": round(cent, 1),
            "release_rt20_ms": round(rt20, 1) if rt20 is not None else None,
        })
    results["exp6a_articulation_duration"] = exp6a

    exp6b = []
    for vel in [32, 80, 127]:
        L, R = read_wav_stereo(meta[f"exp6b_vel_{vel}"])
        m = mono_mix(L, R)
        body = rms(m, 0.22, 0.42)
        cent = spectral_centroid_approx(m, 0.22, dur_s=0.12)
        exp6b.append({"vel": vel, "body_rms_db": round(db(body), 2), "centroid_hz": round(cent, 1)})
    results["exp6b_articulation_velocity"] = exp6b

    # --- EXP 7 ---
    exp7 = []
    for cname, _ in amb_cases:
        L, R = read_wav_stereo(meta[f"exp7_{cname}"])
        m = mono_mix(L, R)
        on_ms, _ = find_onset_ms(m, 0.14, 0.30, thresh_rel=0.05)
        lat_ms = (on_ms - 150.0) if on_ms is not None else None
        direct_db = db(rms(m, 0.16, 0.23))
        early_db = db(rms(m, 0.24, 0.35))
        late_db = db(rms(m, 0.50, 1.20))
        corr_direct = stereo_correlation(L, R, 0.16, 0.23)
        corr_tail = stereo_correlation(L, R, 0.30, 0.90)
        # Tail HF/LF ratio (4kHz vs 500Hz)
        i0, n = int(0.30 * SR), int(0.30 * SR)
        lf = goertzel_mag(m, 500.0, i0, n) + goertzel_mag(m, 700.0, i0, n)
        hf = goertzel_mag(m, 3000.0, i0, n) + goertzel_mag(m, 4500.0, i0, n)
        hf_lf_db = db(hf / max(1e-9, lf))
        # Estimate RT30 after t=0.22s
        ref_r = rms(m, 0.20, 0.24)
        thr30 = ref_r * (10.0 ** (-30.0 / 20.0))
        rt30 = None
        win = int(0.020 * SR)
        for i in range(int(0.24 * SR), len(m) - win, int(0.005 * SR)):
            r = math.sqrt(sum(x * x for x in m[i:i + win]) / win)
            if r <= thr30:
                rt30 = (i / SR - 0.22) * 1000.0
                break
        exp7.append({
            "case": cname,
            "onset_latency_ms": round(lat_ms, 2) if lat_ms is not None else None,
            "direct_db": round(direct_db, 2),
            "early_db": round(early_db, 2),
            "late_db": round(late_db, 2),
            "rt30_ms": round(rt30, 1) if rt30 is not None else None,
            "tail_hf_lf_db": round(hf_lf_db, 2),
            "stereo_corr_direct": round(corr_direct, 3),
            "stereo_corr_tail": round(corr_tail, 3),
        })
    results["exp7_ambiente_stage"] = exp7

    with open(RESULTS_PATH, "w") as f:
        json.dump(results, f, indent=2)
    print(f"Saved quantitative results to {RESULTS_PATH}")


if __name__ == "__main__":
    main()
