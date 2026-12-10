#!/usr/bin/env python3
import math
import os
import struct
import subprocess
import time
import wave

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/piano/guitar_arpeggios"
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
    subprocess.run(["/tmp/iac_guitar_arp", "reset"], check=True)
    time.sleep(0.25)
    p = subprocess.Popen(["/tmp/rec_blackhole", f"{total_dur:.2f}", path])
    time.sleep(0.05)
    subprocess.run(["/tmp/iac_guitar_arp"] + midi_args, check=True)
    p.wait()
    subprocess.run(["/tmp/iac_guitar_arp", "reset"], check=True)
    time.sleep(post_sleep)
    pk, r, t100, dur = quick_check(path)
    st = "OK" if (-45.0 < pk < -0.5 and t100 < -55.0) else "WARN"
    print(f"[{st}] {filename:40s} dur={dur:4.1f}s peak={pk:6.2f}dB rms={r:6.2f}dB tail={t100:6.2f}dB", flush=True)


CLIPS = [
    # 1. Baseline single notes (vel=90)
    ("01_note_E2_m40_v90.wav", 5.2, ["note", "40", "90", "2.0"]),
    ("02_note_D3_m50_v90.wav", 5.0, ["note", "50", "90", "2.0"]),
    ("03_note_G3_m55_v90.wav", 5.0, ["note", "55", "90", "2.0"]),
    ("04_note_E4_m64_v90.wav", 5.0, ["note", "64", "90", "2.0"]),

    # 2. Velocity dynamics (G3)
    ("05_vel_G3_v38_pp.wav", 5.0, ["note", "55", "38", "2.0"]),
    ("06_vel_G3_v125_ff.wav", 5.0, ["note", "55", "125", "2.0"]),

    # 3. 8 Distinct Arpeggio & Pluck Textures
    ("07_arp_slow_intimate_Em_C_G_B7.wav", 10.6, ["slow_intimate"]),
    ("08_arp_fast_spanish_pimami.wav", 8.6, ["fast_spanish"]),
    ("09_arp_tremolo_recuerdos.wav", 9.4, ["tremolo"]),
    ("10_arp_travis_picking.wav", 9.0, ["travis_picking"]),
    ("11_arp_jazz_maj9_min11.wav", 10.4, ["jazz_maj9_min11"]),
    ("12_arp_dynamic_swell_pp_ff_pp.wav", 9.2, ["dynamic_swell"]),
    ("13_arp_damped_vs_open_ring.wav", 9.0, ["damped_vs_open"]),
    ("14_arp_fast_strum_progression.wav", 9.4, ["fast_strum"]),
]

if __name__ == "__main__":
    print("=== Capturing 14 Guitar Arpeggios Reference Clips ===", flush=True)
    for fn, dur, args in CLIPS:
        record_clip(fn, dur, args)
    subprocess.run(["/tmp/iac_guitar_arp", "reset"], check=True)
    print("=== ALL 14 GUITAR ARPEGGIOS CLIPS CAPTURED ===", flush=True)
