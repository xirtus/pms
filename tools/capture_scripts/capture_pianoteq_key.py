#!/usr/bin/env python3
"""Universal Pianoteq 8 Keyboard / Plucked-Key / Mallet Capture via IAC + BlackHole 2ch.

Usage:
    python3 tools/capture_scripts/capture_pianoteq_key.py pianet_t_orion
    python3 tools/capture_scripts/capture_pianoteq_key.py clavinet
    python3 tools/capture_scripts/capture_pianoteq_key.py harpsichord
    python3 tools/capture_scripts/capture_pianoteq_key.py xylophone
    python3 tools/capture_scripts/capture_pianoteq_key.py glockenspiel
"""
import math
import os
import struct
import subprocess
import sys
import time
import wave

BASE_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/piano"

CLIPS = [
    # 1. Range Grid (vel=90)
    ("01_grid_C2_m36_v90.wav", 4.6, ["note", "36", "90", "1.2"]),
    ("02_grid_C3_m48_v90.wav", 4.4, ["note", "48", "90", "1.2"]),
    ("03_grid_G3_m55_v90.wav", 4.2, ["note", "55", "90", "1.2"]),
    ("04_grid_C4_m60_v90.wav", 4.0, ["note", "60", "90", "1.2"]),
    ("05_grid_G4_m67_v90.wav", 3.8, ["note", "67", "90", "1.2"]),
    ("06_grid_C5_m72_v90.wav", 3.6, ["note", "72", "90", "1.2"]),
    ("07_grid_C6_m84_v90.wav", 3.4, ["note", "84", "90", "1.2"]),
    # 2. Velocity Bloom (C4)
    ("08_vel_C4_v30_pp.wav", 3.8, ["note", "60", "30", "1.2"]),
    ("09_vel_C4_v75_mf.wav", 4.0, ["note", "60", "75", "1.2"]),
    ("10_vel_C4_v122_ff.wav", 4.4, ["note", "60", "122", "1.2"]),
    # 3. Pedals
    ("11_pedal_C4_cc64_127.wav", 5.2, ["cc_note", "64", "127", "60", "90", "0.8", "2.4"]),
    ("12_pedal_C4_cc67_127.wav", 4.0, ["cc_note", "67", "127", "60", "90", "1.2"]),
    # 4. Expressive Phrases
    ("13_phrase_arp_Cmaj9.wav", 8.0, ["arp_open"]),
    ("14_phrase_melodic.wav", 7.4, ["melodic_phrase"]),
    # 5. Full-Featured MIDI CC Sweeps (Hardness, Resonance/Q, Release, Brightness, Condition/Wear, Mod/Wah, Dry)
    ("15_cc70_soft_C4.wav", 4.0, ["cc_note", "70", "0", "60", "95", "1.2"]),
    ("16_cc70_hard_C4.wav", 4.0, ["cc_note", "70", "127", "60", "95", "1.2"]),
    ("17_cc71_res_low_C4.wav", 4.0, ["cc_note", "71", "0", "60", "95", "1.2"]),
    ("18_cc71_res_high_C4.wav", 4.0, ["cc_note", "71", "127", "60", "95", "1.2"]),
    ("19_cc72_rel_short_C4.wav", 4.0, ["cc_note", "72", "0", "60", "95", "1.2"]),
    ("20_cc72_rel_long_C4.wav", 4.0, ["cc_note", "72", "127", "60", "95", "1.2"]),
    ("21_cc74_dark_C4.wav", 4.0, ["cc_note", "74", "0", "60", "95", "1.2"]),
    ("22_cc74_bright_C4.wav", 4.0, ["cc_note", "74", "127", "60", "95", "1.2"]),
    ("23_cc75_wear_mint_C4.wav", 4.0, ["cc_note", "75", "0", "60", "95", "1.2"]),
    ("24_cc75_wear_aged_C4.wav", 4.0, ["cc_note", "75", "127", "60", "95", "1.2"]),
    ("25_cc1_mod_max_C4.wav", 4.2, ["cc_note", "1", "127", "60", "95", "1.4"]),
    ("26_cc91_dry_C4.wav", 4.0, ["cc_note", "91", "0", "60", "95", "1.2"]),
]


def quick_check(wav_path):
    with wave.open(wav_path, "rb") as w:
        sr = w.getframerate()
        nframes = w.getnframes()
        raw = w.readframes(nframes)
    s = struct.unpack("<" + "h" * (len(raw) // 2), raw)
    L = [s[i] / 32768.0 for i in range(0, len(s), 2)]
    R = [s[i + 1] / 32768.0 for i in range(0, len(s), 2)]
    M = [(L[i] + R[i]) * 0.5 for i in range(len(L))]
    peak = max(max(abs(x) for x in L), max(abs(x) for x in R))
    rms = math.sqrt(sum(x * x for x in M) / max(1, len(M)))
    t100 = math.sqrt(sum(x * x for x in M[-int(0.1 * sr) :]) / int(0.1 * sr))
    return (
        20 * math.log10(max(peak, 1e-12)),
        20 * math.log10(max(rms, 1e-12)),
        20 * math.log10(max(t100, 1e-12)),
        nframes / sr,
    )


def reset_all_ccs():
    for cc, val in [
        ("70", "64"), ("71", "64"), ("72", "64"), ("74", "64"), ("75", "0"),
        ("91", "64"), ("67", "0"), ("64", "0"), ("1", "0"),
    ]:
        subprocess.run(["/tmp/iac_harp", "reset", cc, val], check=True)


def record_clip(out_dir, filename, total_dur, midi_args, post_sleep=0.35):
    path = os.path.join(out_dir, filename)
    for attempt in range(2):
        subprocess.run(["/tmp/iac_harp", "reset"], check=True)
        time.sleep(0.25)
        p = subprocess.Popen(["/tmp/rec_blackhole", f"{total_dur:.2f}", path])
        time.sleep(0.30)
        subprocess.run(["/tmp/iac_harp"] + midi_args, check=True)
        p.wait()
        subprocess.run(["/tmp/iac_harp", "reset"], check=True)
        time.sleep(post_sleep)
        pk, r, t100, dur = quick_check(path)
        if pk > -100.0 or attempt == 1:
            break
    st = "OK" if (-45.0 < pk < -0.5) else "WARN"
    print(f"[{st}] {filename:32s} dur={dur:4.1f}s peak={pk:6.2f}dB rms={r:6.2f}dB tail={t100:6.2f}dB", flush=True)


def main():
    name = sys.argv[1] if len(sys.argv) > 1 else "pianet_t_orion"
    out_dir = os.path.join(BASE_DIR, name)
    os.makedirs(out_dir, exist_ok=True)
    print(f"=== Capturing {len(CLIPS)} {name} Reference Clips -> {out_dir} ===", flush=True)
    for fn, dur, args in CLIPS:
        record_clip(out_dir, fn, dur, args)
        if args[0] == "cc_note":
            reset_all_ccs()
    reset_all_ccs()
    print(f"=== ALL {len(CLIPS)} {name.upper()} CLIPS CAPTURED ===", flush=True)


if __name__ == "__main__":
    main()
