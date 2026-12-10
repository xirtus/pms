#!/usr/bin/env python3
import math
import os
import struct
import subprocess
import time
import wave

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/piano/honky_tonk"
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
    subprocess.run(["/tmp/iac_honky_tonk", "reset"], check=True)
    time.sleep(0.25)
    p = subprocess.Popen(["/tmp/rec_blackhole", f"{total_dur:.2f}", path])
    time.sleep(0.05)
    subprocess.run(["/tmp/iac_honky_tonk"] + midi_args, check=True)
    p.wait()
    subprocess.run(["/tmp/iac_honky_tonk", "reset"], check=True)
    time.sleep(post_sleep)
    pk, r, t100, dur = quick_check(path)
    st = "OK" if (-45.0 < pk < -0.5 and t100 < -55.0) else "WARN"
    print(f"[{st}] {filename:38s} dur={dur:4.1f}s peak={pk:6.2f}dB rms={r:6.2f}dB tail={t100:6.2f}dB", flush=True)


CLIPS = [
    # 1. Range Grid (vel=90, damped after 1.5s)
    ("01_grid_A0_m21_v90.wav", 4.8, ["note", "21", "90", "1.5"]),
    ("02_grid_C1_m24_v90.wav", 4.8, ["note", "24", "90", "1.5"]),
    ("03_grid_C2_m36_v90.wav", 4.6, ["note", "36", "90", "1.5"]),
    ("04_grid_C3_m48_v90.wav", 4.4, ["note", "48", "90", "1.5"]),
    ("05_grid_C4_m60_v90.wav", 4.4, ["note", "60", "90", "1.5"]),
    ("06_grid_C5_m72_v90.wav", 4.4, ["note", "72", "90", "1.5"]),
    ("07_grid_C6_m84_v90.wav", 4.4, ["note", "84", "90", "1.5"]),
    ("08_grid_C7_m96_v90.wav", 4.4, ["note", "96", "90", "1.5"]),

    # 2. Velocity Bloom (C4)
    ("09_vel_C4_v30_pp.wav", 4.4, ["note", "60", "30", "1.5"]),
    ("10_vel_C4_v65_mp.wav", 4.4, ["note", "60", "65", "1.5"]),
    ("11_vel_C4_v95_mf.wav", 4.4, ["note", "60", "95", "1.5"]),
    ("12_vel_C4_v125_ff.wav", 4.6, ["note", "60", "125", "1.5"]),

    # 3. Pedals (C4, vel=95)
    ("13_pedal_C4_sustain_cc64_127.wav", 7.6, ["sustain_note", "127", "60", "95", "1.0", "2.5"]),
    ("14_pedal_C4_half_cc64_64.wav", 7.2, ["sustain_note", "64", "60", "95", "1.0", "2.5"]),
    ("15_pedal_C4_unacorda_cc67_127.wav", 4.6, ["una_corda_note", "60", "95", "1.5"]),

    # 4. Honky-Tonk Signatures
    ("16_triad_C3E3G3_sustained.wav", 5.6, ["triad"]),
    ("17_phrase_ragtime_saloon_stride.wav", 9.6, ["ragtime_stride"]),
]

if __name__ == "__main__":
    print("=== Capturing 17 Honky-Tonk Reference Clips ===", flush=True)
    for fn, dur, args in CLIPS:
        record_clip(fn, dur, args)
    subprocess.run(["/tmp/iac_honky_tonk", "reset"], check=True)
    print("=== ALL 17 HONKY-TONK CLIPS CAPTURED ===", flush=True)
