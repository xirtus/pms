#!/usr/bin/env python3
import math
import os
import struct
import subprocess
import time
import wave

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/piano/concert_harp"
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


def record_clip(filename, total_dur, midi_args, post_sleep=0.5):
    path = os.path.join(OUT_DIR, filename)
    subprocess.run(["/tmp/iac_harp", "reset"], check=True)
    time.sleep(0.25)
    p = subprocess.Popen(["/tmp/rec_blackhole", f"{total_dur:.2f}", path])
    time.sleep(0.05)
    subprocess.run(["/tmp/iac_harp"] + midi_args, check=True)
    p.wait()
    subprocess.run(["/tmp/iac_harp", "reset"], check=True)
    time.sleep(post_sleep)
    pk, r, t100, dur = quick_check(path)
    st = "OK" if (-45.0 < pk < -0.5 and t100 < -55.0) else "WARN"
    print(f"[{st}] {filename:38s} dur={dur:4.1f}s peak={pk:6.2f}dB rms={r:6.2f}dB tail={t100:6.2f}dB", flush=True)


CLIPS = [
    # 1. Range Grid (vel=90)
    ("01_grid_C1_m24_v90.wav", 7.4, ["note", "24", "90", "0.6"]),
    ("02_grid_C2_m36_v90.wav", 7.0, ["note", "36", "90", "0.6"]),
    ("03_grid_C3_m48_v90.wav", 6.2, ["note", "48", "90", "0.6"]),
    ("04_grid_C4_m60_v90.wav", 5.4, ["note", "60", "90", "0.6"]),
    ("05_grid_C5_m72_v90.wav", 4.8, ["note", "72", "90", "0.6"]),
    ("06_grid_C6_m84_v90.wav", 4.4, ["note", "84", "90", "0.6"]),
    ("07_grid_G6_m91_v90.wav", 4.2, ["note", "91", "90", "0.6"]),

    # 2. Velocity Bloom (C4 & C2)
    ("08_vel_C4_v25_pp.wav", 4.8, ["note", "60", "25", "0.6"]),
    ("09_vel_C4_v60_mp.wav", 5.2, ["note", "60", "60", "0.6"]),
    ("10_vel_C4_v90_mf.wav", 5.4, ["note", "60", "90", "0.6"]),
    ("11_vel_C4_v125_ff.wav", 5.8, ["note", "60", "125", "0.6"]),
    ("12_vel_C2_v30_pp.wav", 6.2, ["note", "36", "30", "0.6"]),
    ("13_vel_C2_v125_ff.wav", 8.0, ["note", "36", "125", "0.6"]),

    # 3. Pedal / Damper / Lute-stop checks
    ("14_pedal_C4_cc64_127.wav", 5.8, ["cc_note", "64", "127", "60", "90", "0.6", "2.0"]),
    ("15_pedal_C4_cc64_0.wav", 5.4, ["cc_note", "64", "0", "60", "90", "0.6"]),
    ("16_pedal_C4_cc67_127.wav", 5.4, ["cc_note", "67", "127", "60", "90", "0.6", "2.0"]),

    # 4. Expressive Harp Phrases (captured BEFORE CC70 sweep!)
    ("17_phrase_glissando_C3_C6_up_down.wav", 8.8, ["glissando"]),
    ("18_phrase_arp_open_Cmaj9.wav", 8.8, ["arp_open"]),
    ("19_phrase_melodic_plucked.wav", 8.2, ["melodic_phrase"]),

    # 5. Voicing / Sound Variation sweep (CC70: 0 vs 127, then restore 64!)
    ("20_voicing_C4_cc70_0.wav", 5.4, ["cc_note", "70", "0", "60", "90", "0.6"]),
    ("21_voicing_C4_cc70_127.wav", 5.4, ["cc_note", "70", "127", "60", "90", "0.6"]),
]

if __name__ == "__main__":
    print("=== Capturing 21 Concert Harp Reference Clips ===", flush=True)
    for fn, dur, args in CLIPS:
        record_clip(fn, dur, args)
    # Restore CC70 to neutral 64 + reset all pedals cleanly
    subprocess.run(["/tmp/iac_harp", "reset", "70", "64"], check=True)
    print("=== ALL 21 CONCERT HARP CLIPS CAPTURED ===", flush=True)
