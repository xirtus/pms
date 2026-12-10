#!/usr/bin/env python3
import math
import os
import struct
import subprocess
import time
import wave

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/piano/celtic_harp"
os.makedirs(OUT_DIR, exist_ok=True)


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


def record_clip(filename, total_dur, midi_args, post_sleep=0.45):
    path = os.path.join(OUT_DIR, filename)
    subprocess.run(["/tmp/iac_celtic_harp", "reset"], check=True)
    time.sleep(0.25)
    p = subprocess.Popen(["/tmp/rec_blackhole", f"{total_dur:.2f}", path])
    time.sleep(0.05)
    subprocess.run(["/tmp/iac_celtic_harp"] + midi_args, check=True)
    p.wait()
    subprocess.run(["/tmp/iac_celtic_harp", "reset"], check=True)
    time.sleep(post_sleep)
    pk, r, t100, dur = quick_check(path)
    st = "OK" if (-45.0 < pk < -0.5 and t100 < -55.0) else "WARN"
    print(f"[{st}] {filename:40s} dur={dur:4.1f}s peak={pk:6.2f}dB rms={r:6.2f}dB tail={t100:6.2f}dB", flush=True)


CLIPS = [
    # 1. Range Grid (vel=90)
    ("01_grid_C2_m36_v90.wav", 7.6, ["note", "36", "90", "0.6"]),
    ("02_grid_C3_m48_v90.wav", 6.6, ["note", "48", "90", "0.6"]),
    ("03_grid_C4_m60_v90.wav", 5.8, ["note", "60", "90", "0.6"]),
    ("04_grid_C5_m72_v90.wav", 5.0, ["note", "72", "90", "0.6"]),
    ("05_grid_C6_m84_v90.wav", 4.4, ["note", "84", "90", "0.6"]),

    # 2. Velocity Bloom (C4)
    ("06_vel_C4_v38_pp.wav", 5.2, ["note", "60", "38", "0.6"]),
    ("07_vel_C4_v90_mf.wav", 5.8, ["note", "60", "90", "0.6"]),
    ("08_vel_C4_v125_ff.wav", 6.4, ["note", "60", "125", "0.6"]),

    # 3. Soft / Lute-stop Control (C4, vel=90)
    ("09_ctrl_C4_cc67_127.wav", 5.8, ["cc_note", "67", "127", "60", "90", "0.6", "2.0"]),

    # 4. Expressive Celtic Harp Phrases (before CC70 sweep!)
    ("10_phrase_celtic_dorian_arpeggio.wav", 9.6, ["celtic_dorian_arp"]),
    ("11_phrase_celtic_pentatonic_gliss.wav", 9.2, ["celtic_pentatonic_gliss"]),
    ("12_phrase_drone_fifth_folk_melody.wav", 10.2, ["drone_folk_melody"]),

    # 5. Voicing Sweep (CC70: 0 vs 127, then restore 64!)
    ("13_voicing_C4_cc70_0.wav", 5.8, ["cc_note", "70", "0", "60", "90", "0.6"]),
    ("14_voicing_C4_cc70_127.wav", 5.8, ["cc_note", "70", "127", "60", "90", "0.6"]),
]

if __name__ == "__main__":
    print("=== Capturing 14 Celtic Harp Reference Clips ===", flush=True)
    for fn, dur, args in CLIPS:
        record_clip(fn, dur, args)
    subprocess.run(["/tmp/iac_celtic_harp", "reset", "70", "64"], check=True)
    print("=== ALL 14 CELTIC HARP CLIPS CAPTURED ===", flush=True)
