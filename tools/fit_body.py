#!/usr/bin/env python3
"""
Clean-room black-box least-squares / coordinate-descent modal body fitter.
Measures the exact harmonic transfer difference between our raw physical
stick-slip waveguide bridge force and the captured SWAM reference WAVs,
then optimizes our 28-mode biquad bank gains per instrument.
"""

import cmath
import math
import re
import subprocess
import sys

FS = 48000.0
TWO_PI = 2.0 * math.pi

# Base 28 mode frequencies & Qs (scaled by instrument body_scale)
BASE_MODES = [
    (272.0, 14.0, +1.0),
    (405.0, 14.0, -1.0),
    (462.0, 13.0, +1.0),
    (495.0, 13.0, -1.0),
    (524.0, 16.0, +1.0),
    (665.0, 8.5, +1.0),
    (755.0, 8.0, -1.0),
    (865.0, 7.5, +1.0),
    (985.0, 7.5, -1.0),
    (1140.0, 8.0, +1.0),
    (1280.0, 7.5, -1.0),
    (1440.0, 7.5, +1.0),
    (1630.0, 7.5, -1.0),
    (1820.0, 7.5, +1.0),
    (2040.0, 8.0, +1.0),
    (2280.0, 7.5, -1.0),
    (2540.0, 7.5, +1.0),
    (2820.0, 7.0, -1.0),
    (3120.0, 7.0, +1.0),
    (3450.0, 6.5, -1.0),
    (3850.0, 6.0, +1.0),
    (4320.0, 5.5, -1.0),
    (4860.0, 5.2, +1.0),
    (5500.0, 4.8, -1.0),
    (6250.0, 4.5, +1.0),
    (7120.0, 4.2, -1.0),
    (8100.0, 3.8, +1.0),
    (9250.0, 3.5, -1.0),
]

INSTRUMENTS = {
    "violin": {
        "scale": 1.00,
        "air_hp": 235.0,
        "base_lp": 5800.0,
        "players": 8,
        "tune_hz": 432.0,
        "notes": [
            (55, "ref/violin/g3.wav"),
            (60, "ref/violin/c4.wav"),
            (67, "ref/violin/g4.wav"),
            (74, "ref/violin/d5.wav"),
            (81, "ref/violin/a5.wav"),
        ],
    },
    "viola": {
        "scale": 0.84,
        "air_hp": 175.0,
        "base_lp": 4400.0,
        "players": 6,
        "tune_hz": 440.0,
        "notes": [
            (48, "ref/viola/c3.wav"),
            (55, "ref/viola/g3.wav"),
            (62, "ref/viola/d4.wav"),
            (69, "ref/viola/a4.wav"),
            (74, "ref/viola/d5.wav"),
        ],
    },
    "cello": {
        "scale": 0.38,
        "air_hp": 68.0,
        "base_lp": 2800.0,
        "players": 5,
        "tune_hz": 440.0,
        "notes": [
            (38, "ref/cello/d3.wav"),
            (45, "ref/cello/a3.wav"),
            (50, "ref/cello/d4.wav"),
        ],
    },
    "bass": {
        "scale": 0.24,
        "air_hp": 40.0,
        "base_lp": 1900.0,
        "players": 4,
        "tune_hz": 440.0,
        "notes": [
            (28, "ref/bass/e1.wav"),
            (33, "ref/bass/a1.wav"),
            (43, "ref/bass/g2.wav"),
            (48, "ref/bass/c3.wav"),
        ],
    },
}


def biquad_resp(b0, b1, b2, a1, a2, f):
    w = TWO_PI * f / FS
    z1 = cmath.exp(-1j * w)
    z2 = z1 * z1
    return (b0 + b1 * z1 + b2 * z2) / (1.0 + a1 * z1 + a2 * z2)


def bp_peak_resp(f0, q, f):
    f0 = max(32.0, min(FS * 0.45, f0))
    w0 = TWO_PI * f0 / FS
    alpha = math.sin(w0) / (2.0 * q)
    a0 = 1.0 + alpha
    return biquad_resp(alpha / a0, 0.0, -alpha / a0, -2.0 * math.cos(w0) / a0, (1.0 - alpha) / a0, f)


def hp_resp(f0, q, f):
    w0 = TWO_PI * f0 / FS
    c = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    a0 = 1.0 + alpha
    return biquad_resp((1.0 + c) * 0.5 / a0, -(1.0 + c) / a0, (1.0 + c) * 0.5 / a0, -2.0 * c / a0, (1.0 - alpha) / a0, f)


def lp_resp(f0, q, f):
    w0 = TWO_PI * f0 / FS
    c = math.cos(w0)
    alpha = math.sin(w0) / (2.0 * q)
    a0 = 1.0 + alpha
    return biquad_resp((1.0 - c) * 0.5 / a0, (1.0 - c) / a0, (1.0 - c) * 0.5 / a0, -2.0 * c / a0, (1.0 - alpha) / a0, f)


def analyze_wav(path):
    out = subprocess.check_output(["./target/release/pms-edu", "analyze", path], text=True)
    m_f0 = re.search(r"f0=([0-9.]+)", out)
    f0 = float(m_f0.group(1)) if m_f0 else 0.0
    m_h = re.findall(r"H(\d+):([+-]?[0-9.]+)", out)
    harms = [float(v) for _, v in sorted(m_h, key=lambda x: int(x[0]))]
    return f0, harms


def fit_instrument(name, cfg):
    scale = cfg["scale"]
    air_hp = cfg["air_hp"]
    # Match body.rs default brightness=0.55 -> mute_fc = base_lp * (0.75 + 0.55*0.55)
    lp_fc = cfg["base_lp"] * (0.75 + 0.55 * 0.55)

    # Collect (note_idx, f_hz, ref_h_db, raw_h_db)
    note_data = []
    for midi, ref_path in cfg["notes"]:
        raw_path = f"/tmp/raw_{name}_{midi}.wav"
        subprocess.check_call(
            [
                "./target/release/pms-edu", "render",
                "--inst", name,
                "--note", str(midi),
                "--dur", "1.4",
                "--players", str(cfg["players"]),
                "--vib", "0",
                "--tune-hz", str(cfg["tune_hz"]),
                "--raw-bridge",
                "--out", raw_path,
            ],
            stdout=subprocess.DEVNULL,
        )
        f0_ref, h_ref = analyze_wav(ref_path)
        f0_raw, h_raw = analyze_wav(raw_path)
        if f0_ref < 25.0 or len(h_ref) < 8 or len(h_raw) < 8:
            continue
        freqs = [f0_ref * (h + 1) for h in range(8)]
        note_data.append((midi, f0_ref, freqs, h_ref, h_raw))

    # Precompute complex basis matrix B[note][h][mode] including air_hp * lp * direct
    n_modes = len(BASE_MODES)
    basis = []
    direct_vec = []
    for _, _, freqs, _, _ in note_data:
        b_note = []
        d_note = []
        for f in freqs:
            pre = hp_resp(air_hp, 0.707, f) * lp_resp(lp_fc, 0.707, f)
            d_note.append(pre * 0.06)
            row = [pre * bp_peak_resp(hz * scale, q, f) for (hz, q, _) in BASE_MODES]
            b_note.append(row)
        basis.append(b_note)
        direct_vec.append(d_note)

    # Initialize gains with alternating signs
    gains = [sgn * 0.6 for (_, _, sgn) in BASE_MODES]

    def eval_loss(g):
        total_mae = 0.0
        count = 0
        for ni, (_, _, _, h_ref, h_raw) in enumerate(note_data):
            pred = []
            for h in range(8):
                val = direct_vec[ni][h]
                row = basis[ni][h]
                for m in range(n_modes):
                    val += g[m] * row[m]
                mag_db = 20.0 * math.log10(max(abs(val), 1e-6))
                pred.append(h_raw[h] + mag_db)
            mx = max(pred)
            pred_norm = [p - mx for p in pred]
            for h in range(8):
                # Weight H1-H6 slightly higher than H7-H8
                w = 1.0 if h < 6 else 0.5
                total_mae += w * abs(pred_norm[h] - h_ref[h])
                count += w
        # Mild L2 + smoothness regularization to prevent wild modal spikes
        reg = 0.08 * sum(x * x for x in g) / n_modes
        return total_mae / max(count, 1.0) + reg, total_mae / max(count, 1.0)

    init_loss, init_mae = eval_loss(gains)

    # Coordinate descent with shrinking step sizes
    for step in [0.40, 0.20, 0.10, 0.05, 0.025, 0.01]:
        for _ in range(4):
            improved = False
            cur_loss, _ = eval_loss(gains)
            for m in range(n_modes):
                orig = gains[m]
                best_g = orig
                best_l = cur_loss
                for delta in (-step, step):
                    cand = max(-3.5, min(3.5, orig + delta))
                    gains[m] = cand
                    l, _ = eval_loss(gains)
                    if l < best_l - 1e-5:
                        best_l = l
                        best_g = cand
                        improved = True
                gains[m] = best_g
                cur_loss = best_l
            if not improved:
                break

    _, final_mae = eval_loss(gains)
    print(f"// === {name.upper()} fitted: weighted H1..H8 MAE {init_mae:.2f} dB -> {final_mae:.2f} dB ===")
    print(f"const {name.upper()}_MODES: [(f64, f64, f64, f64); NUM_MODES] = [")
    for (hz, q, _), g in zip(BASE_MODES, gains):
        # Subtle +/- 4% stereo radiation asymmetry L vs R
        gl = g * 1.03
        gr = g * 0.97
        print(f"    ({hz:6.1f}, {q:4.1f}, {gl:+6.3f}, {gr:+6.3f}),")
    print("];\n")


if __name__ == "__main__":
    for inst_name, cfg in INSTRUMENTS.items():
        fit_instrument(inst_name, cfg)
