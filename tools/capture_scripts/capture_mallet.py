#!/usr/bin/env python3
"""Automated Pianoteq Mallet / Idiophone capture via IAC + BlackHole 2ch.

Usage:
    python3 tools/capture_scripts/capture_mallet.py celesta
    python3 tools/capture_scripts/capture_mallet.py vibraphone
    python3 tools/capture_scripts/capture_mallet.py marimba
    python3 tools/capture_scripts/capture_mallet.py tubular_bells
"""
import math
import os
import struct
import subprocess
import sys
import time
import wave

BASE_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/mallets"

PROFILES = {
    "celesta": [
        ("01_grid_C4_m60_v90.wav", 4.5, ["note", "60", "90", "0.8"]),
        ("02_grid_G4_m67_v90.wav", 4.2, ["note", "67", "90", "0.8"]),
        ("03_grid_C5_m72_v90.wav", 4.0, ["note", "72", "90", "0.8"]),
        ("04_grid_G5_m79_v90.wav", 3.6, ["note", "79", "90", "0.8"]),
        ("05_grid_C6_m84_v90.wav", 3.4, ["note", "84", "90", "0.8"]),
        ("06_grid_C7_m96_v90.wav", 3.0, ["note", "96", "90", "0.8"]),
        ("07_vel_C5_v30_pp.wav", 3.6, ["note", "72", "30", "0.8"]),
        ("08_vel_C5_v75_mf.wav", 4.0, ["note", "72", "75", "0.8"]),
        ("09_vel_C5_v122_ff.wav", 4.4, ["note", "72", "122", "0.8"]),
        ("10_pedal_C5_cc64_127.wav", 4.8, ["cc_note", "64", "127", "72", "90", "0.6", "2.2"]),
        ("11_phrase_arp_Cmaj9.wav", 7.8, ["arp_open"]),
        ("12_phrase_melodic.wav", 7.2, ["melodic_phrase"]),
    ],
    "vibraphone": [
        ("01_grid_F3_m53_v90.wav", 6.2, ["note", "53", "90", "1.2"]),
        ("02_grid_C4_m60_v90.wav", 5.8, ["note", "60", "90", "1.2"]),
        ("03_grid_G4_m67_v90.wav", 5.4, ["note", "67", "90", "1.2"]),
        ("04_grid_C5_m72_v90.wav", 5.0, ["note", "72", "90", "1.2"]),
        ("05_grid_G5_m79_v90.wav", 4.6, ["note", "79", "90", "1.2"]),
        ("06_grid_F6_m89_v90.wav", 4.2, ["note", "89", "90", "1.2"]),
        ("07_vel_C4_v30_pp.wav", 5.0, ["note", "60", "30", "1.2"]),
        ("08_vel_C4_v75_mf.wav", 5.6, ["note", "60", "75", "1.2"]),
        ("09_vel_C4_v122_ff.wav", 6.2, ["note", "60", "122", "1.2"]),
        ("10_pedal_C4_cc64_127.wav", 6.5, ["cc_note", "64", "127", "60", "90", "0.6", "3.0"]),
        ("11_phrase_arp_Cmaj9.wav", 8.2, ["arp_open"]),
        ("12_phrase_melodic.wav", 7.6, ["melodic_phrase"]),
    ],
    "marimba": [
        ("01_grid_C3_m48_v90.wav", 3.6, ["note", "48", "90", "0.6"]),
        ("02_grid_E3_m52_v90.wav", 3.4, ["note", "52", "90", "0.6"]),
        ("03_grid_G3_m55_v90.wav", 3.2, ["note", "55", "90", "0.6"]),
        ("04_grid_C4_m60_v90.wav", 3.0, ["note", "60", "90", "0.6"]),
        ("05_grid_G4_m67_v90.wav", 2.9, ["note", "67", "90", "0.6"]),
        ("06_grid_C5_m72_v90.wav", 2.8, ["note", "72", "90", "0.6"]),
        ("07_grid_C6_m84_v90.wav", 2.6, ["note", "84", "90", "0.6"]),
        ("08_grid_C7_m96_v90.wav", 2.4, ["note", "96", "90", "0.6"]),
        ("09_vel_C5_v30_pp.wav", 2.8, ["note", "72", "30", "0.6"]),
        ("10_vel_C5_v75_mf.wav", 3.0, ["note", "72", "75", "0.6"]),
        ("11_vel_C5_v122_ff.wav", 3.4, ["note", "72", "122", "0.6"]),
        ("12_phrase_arp_Cmaj9.wav", 7.4, ["arp_open"]),
        ("13_phrase_melodic.wav", 7.0, ["melodic_phrase"]),
    ],
    "steelpan": [
        ("01_grid_C4_m60_v90.wav", 4.0, ["note", "60", "90", "0.7"]),
        ("02_grid_E4_m64_v90.wav", 3.8, ["note", "64", "90", "0.7"]),
        ("03_grid_G4_m67_v90.wav", 3.8, ["note", "67", "90", "0.7"]),
        ("04_grid_C5_m72_v90.wav", 3.6, ["note", "72", "90", "0.7"]),
        ("05_grid_G5_m79_v90.wav", 3.4, ["note", "79", "90", "0.7"]),
        ("06_grid_C6_m84_v90.wav", 3.2, ["note", "84", "90", "0.7"]),
        ("07_vel_C5_v30_pp.wav", 3.4, ["note", "72", "30", "0.7"]),
        ("08_vel_C5_v75_mf.wav", 3.6, ["note", "72", "75", "0.7"]),
        ("09_vel_C5_v122_ff.wav", 4.0, ["note", "72", "122", "0.7"]),
        ("10_phrase_arp_Cmaj9.wav", 7.6, ["arp_open"]),
        ("11_phrase_melodic.wav", 7.2, ["melodic_phrase"]),
    ],
    "tubular_bells": [
        ("01_grid_C4_m60_v95.wav", 7.5, ["note", "60", "95", "1.5"]),
        ("02_grid_E4_m64_v95.wav", 7.2, ["note", "64", "95", "1.5"]),
        ("03_grid_G4_m67_v95.wav", 7.0, ["note", "67", "95", "1.5"]),
        ("04_grid_C5_m72_v95.wav", 6.8, ["note", "72", "95", "1.5"]),
        ("05_grid_G5_m79_v95.wav", 6.4, ["note", "79", "95", "1.5"]),
        ("06_vel_C4_v35_pp.wav", 6.0, ["note", "60", "35", "1.5"]),
        ("07_vel_C4_v85_mf.wav", 7.0, ["note", "60", "85", "1.5"]),
        ("08_vel_C4_v124_ff.wav", 8.0, ["note", "60", "124", "1.5"]),
        ("09_pedal_C4_cc64_127.wav", 8.0, ["cc_note", "64", "127", "60", "95", "0.6", "4.0"]),
        ("10_phrase_melodic.wav", 8.4, ["melodic_phrase"]),
    ],
}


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
    print(f"[{st}] {filename:34s} dur={dur:4.1f}s peak={pk:6.2f}dB rms={r:6.2f}dB tail={t100:6.2f}dB", flush=True)


CC_SWEEPS = {
    "marimba": [
        # Mallet Hardness (CC 70: soft yarn vs hard rubber/acrylic)
        ("14_cc70_mallet_soft_C5.wav", 3.0, ["cc_note", "70", "0", "72", "95", "0.6"]),
        ("15_cc70_mallet_hard_C5.wav", 3.0, ["cc_note", "70", "127", "72", "95", "0.6"]),
        # Strike Point / Brightness (CC 74: center vs edge)
        ("16_cc74_bright_dark_C5.wav", 3.0, ["cc_note", "74", "0", "72", "95", "0.6"]),
        ("17_cc74_bright_edge_C5.wav", 3.0, ["cc_note", "74", "127", "72", "95", "0.6"]),
        # Dry vs Room Reverb (CC 91)
        ("18_cc91_dry_C5.wav", 3.0, ["cc_note", "91", "0", "72", "95", "0.6"]),
        # Damper / Soft Pedal (CC 67)
        ("19_cc67_soft_C5.wav", 3.0, ["cc_note", "67", "127", "72", "95", "0.6"]),
    ],
    "steelpan": [
        ("12_cc70_mallet_soft_C5.wav", 3.6, ["cc_note", "70", "0", "72", "95", "0.7"]),
        ("13_cc70_mallet_hard_C5.wav", 3.6, ["cc_note", "70", "127", "72", "95", "0.7"]),
        ("14_cc74_bright_dark_C5.wav", 3.6, ["cc_note", "74", "0", "72", "95", "0.7"]),
        ("15_cc74_bright_edge_C5.wav", 3.6, ["cc_note", "74", "127", "72", "95", "0.7"]),
        ("16_cc91_dry_C5.wav", 3.6, ["cc_note", "91", "0", "72", "95", "0.7"]),
        ("17_cc67_soft_C5.wav", 3.6, ["cc_note", "67", "127", "72", "95", "0.7"]),
    ],
    "tubular_bells": [
        ("11_cc70_mallet_soft_C4.wav", 6.5, ["cc_note", "70", "0", "60", "95", "1.5"]),
        ("12_cc70_mallet_hard_C4.wav", 6.5, ["cc_note", "70", "127", "60", "95", "1.5"]),
        ("13_cc74_bright_dark_C4.wav", 6.5, ["cc_note", "74", "0", "60", "95", "1.5"]),
        ("14_cc74_bright_edge_C4.wav", 6.5, ["cc_note", "74", "127", "60", "95", "1.5"]),
        ("15_cc91_dry_C4.wav", 6.5, ["cc_note", "91", "0", "60", "95", "1.5"]),
        ("16_cc67_soft_C4.wav", 6.5, ["cc_note", "67", "127", "60", "95", "1.5"]),
    ],
    "celesta": [
        ("13_cc70_hammer_soft_C5.wav", 4.0, ["cc_note", "70", "0", "72", "90", "0.8"]),
        ("14_cc70_hammer_hard_C5.wav", 4.0, ["cc_note", "70", "127", "72", "90", "0.8"]),
        ("15_cc74_bright_dark_C5.wav", 4.0, ["cc_note", "74", "0", "72", "90", "0.8"]),
        ("16_cc74_bright_edge_C5.wav", 4.0, ["cc_note", "74", "127", "72", "90", "0.8"]),
        ("17_cc91_dry_C5.wav", 4.0, ["cc_note", "91", "0", "72", "90", "0.8"]),
        ("18_cc67_unacorda_C5.wav", 4.0, ["cc_note", "67", "127", "72", "90", "0.8"]),
    ],
    "vibraphone": [
        ("13_cc70_mallet_soft_C4.wav", 5.6, ["cc_note", "70", "0", "60", "90", "1.2"]),
        ("14_cc70_mallet_hard_C4.wav", 5.6, ["cc_note", "70", "127", "60", "90", "1.2"]),
        ("15_cc1_motor_off_C4.wav", 5.6, ["cc_note", "1", "0", "60", "90", "1.8"]),
        ("16_cc1_motor_fast_C4.wav", 5.6, ["cc_note", "1", "127", "60", "90", "1.8"]),
        ("17_cc74_bright_edge_C4.wav", 5.6, ["cc_note", "74", "127", "60", "90", "1.2"]),
        ("18_cc91_dry_C4.wav", 5.6, ["cc_note", "91", "0", "60", "90", "1.2"]),
    ],
}


def reset_all_ccs():
    for cc, val in [("70", "64"), ("74", "64"), ("91", "64"), ("67", "0"), ("64", "0"), ("1", "0")]:
        subprocess.run(["/tmp/iac_harp", "reset", cc, val], check=True)


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in PROFILES:
        print(f"Usage: {sys.argv[0]} <{'|'.join(PROFILES.keys())}> [--cc-only]")
        sys.exit(1)
    inst = sys.argv[1]
    cc_only = "--cc-only" in sys.argv[2:]
    extreme = "--extreme" in sys.argv[2:]
    out_dir = os.path.join(BASE_DIR, f"{inst}_extreme" if extreme else inst)
    os.makedirs(out_dir, exist_ok=True)
    if extreme:
        clips = [
            ("01_extreme_C4_m60_v95.wav", 4.0, ["note", "60", "95", "0.8"]),
            ("02_extreme_C5_m72_v95.wav", 4.0, ["note", "72", "95", "0.8"]),
            ("03_extreme_C6_m84_v95.wav", 3.6, ["note", "84", "95", "0.8"]),
            ("04_extreme_phrase.wav", 7.2, ["melodic_phrase"]),
        ]
        label = f"{inst} EXTREME"
    else:
        clips = CC_SWEEPS[inst] if cc_only else (PROFILES[inst] + CC_SWEEPS[inst])
        label = f"{inst} CC sweeps" if cc_only else inst
    print(f"=== Capturing {len(clips)} {label} Reference Clips -> {out_dir} ===", flush=True)
    for fn, dur, args in clips:
        record_clip(out_dir, fn, dur, args)
        if args[0] == "cc_note":
            reset_all_ccs()
    reset_all_ccs()
    print(f"=== ALL {len(clips)} {label.upper()} CLIPS CAPTURED ===", flush=True)


if __name__ == "__main__":
    main()
