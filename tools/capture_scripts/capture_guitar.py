#!/usr/bin/env python3
import math
import os
import struct
import subprocess
import time
import wave

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/piano/classical_guitar"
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


def record_clip(filename, total_dur, midi_args, post_sleep=0.4):
    path = os.path.join(OUT_DIR, filename)
    subprocess.run(["/tmp/iac_guitar", "reset"], check=True)
    time.sleep(0.25)
    p = subprocess.Popen(["/tmp/rec_blackhole", f"{total_dur:.2f}", path])
    time.sleep(0.05)
    subprocess.run(["/tmp/iac_guitar"] + midi_args, check=True)
    p.wait()
    subprocess.run(["/tmp/iac_guitar", "reset"], check=True)
    time.sleep(post_sleep)
    pk, r, t100, dur = quick_check(path)
    st = "OK" if (-45.0 < pk < -0.5 and t100 < -55.0) else "WARN"
    print(f"[{st}] {filename:40s} dur={dur:4.1f}s peak={pk:6.2f}dB rms={r:6.2f}dB tail={t100:6.2f}dB", flush=True)


CLIPS = [
    # 1. 6-String Open & Upper Range (vel=90, hold 2.0s, tail >= 2.8s)
    ("01_grid_E2_m40_v90.wav", 5.2, ["note", "40", "90", "2.0"]),
    ("02_grid_A2_m45_v90.wav", 5.0, ["note", "45", "90", "2.0"]),
    ("03_grid_D3_m50_v90.wav", 5.0, ["note", "50", "90", "2.0"]),
    ("04_grid_G3_m55_v90.wav", 5.0, ["note", "55", "90", "2.0"]),
    ("05_grid_B3_m59_v90.wav", 5.0, ["note", "59", "90", "2.0"]),
    ("06_grid_E4_m64_v90.wav", 5.0, ["note", "64", "90", "2.0"]),
    ("07_grid_B4_m71_v90.wav", 4.8, ["note", "71", "90", "2.0"]),
    ("08_grid_E5_m76_v90.wav", 4.8, ["note", "76", "90", "2.0"]),

    # 2. Velocity Bloom (G3 & E2)
    ("09_vel_G3_v35_pp.wav", 5.0, ["note", "55", "35", "2.0"]),
    ("10_vel_G3_v65_mp.wav", 5.0, ["note", "55", "65", "2.0"]),
    ("11_vel_G3_v95_mf.wav", 5.0, ["note", "55", "95", "2.0"]),
    ("12_vel_G3_v125_ff.wav", 5.0, ["note", "55", "125", "2.0"]),
    ("13_vel_E2_v38_pp.wav", 5.2, ["note", "40", "38", "2.0"]),
    ("14_vel_E2_v125_ff.wav", 5.2, ["note", "40", "125", "2.0"]),

    # 3. Articulation / Timbre controls (G3, vel=90)
    ("15_ctrl_G3_cc64_127.wav", 6.5, ["cc_note", "64", "127", "55", "90", "1.0", "2.0"]),
    ("16_ctrl_G3_cc64_0.wav", 5.0, ["cc_note", "64", "0", "55", "90", "1.0"]),
    ("17_ctrl_G3_cc67_127.wav", 5.0, ["cc_note", "67", "127", "55", "90", "2.0"]),

    # 4. Expressive Classical Guitar Phrases (before CC70 sweep!)
    ("18_phrase_strum_Em_Am9_down_up.wav", 8.5, ["strum_em_am9"]),
    ("19_phrase_arpeggio_Em_fingerpicking.wav", 8.0, ["arpeggio_em"]),
    ("20_phrase_melodic_bass_melody.wav", 9.2, ["melodic_bass_melody"]),

    # 5. Voicing / Nail-Brightness sweep (CC70: 0 vs 127, then restore 64!)
    ("21_voicing_G3_cc70_0.wav", 5.0, ["cc_note", "70", "0", "55", "90", "2.0"]),
    ("22_voicing_G3_cc70_127.wav", 5.0, ["cc_note", "70", "127", "55", "90", "2.0"]),
]

if __name__ == "__main__":
    print("=== Capturing 22 Classical Guitar Reference Clips ===", flush=True)
    for fn, dur, args in CLIPS:
        record_clip(fn, dur, args)
    subprocess.run(["/tmp/iac_guitar", "reset", "70", "64"], check=True)
    print("=== ALL 22 CLASSICAL GUITAR CLIPS CAPTURED ===", flush=True)
