#!/usr/bin/env python3
import math
import os
import struct
import subprocess
import time
import wave
import sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ref_names import real

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/piano/steinway_d"
FXP_PATH = real("/Users/xmacbookm5/Library/Application Support/ref_a/Presets/My Presets/ref_a_grand.fxp")
os.makedirs(OUT_DIR, exist_ok=True)


def quality_check(wav_path):
    with wave.open(wav_path, "rb") as w:
        sr = w.getframerate()
        nch = w.getnchannels()
        nframes = w.getnframes()
        raw = w.readframes(nframes)
    s = struct.unpack("<" + "h" * (len(raw) // 2), raw)
    L = [s[i] / 32768.0 for i in range(0, len(s), 2)]
    R = [s[i + 1] / 32768.0 for i in range(0, len(s), 2)]
    mono = [(L[i] + R[i]) * 0.5 for i in range(len(L))]

    peak = max(max(abs(x) for x in L), max(abs(x) for x in R))
    rms = math.sqrt(sum(x * x for x in mono) / max(1, len(mono)))
    tail_n = min(len(mono), int(0.1 * sr))
    tail_rms = math.sqrt(sum(x * x for x in mono[-tail_n:]) / max(1, tail_n))

    # Click detection: count sample discontinuities > 25x mean |dx| in active regions
    # Wait: piano hammer attacks have sharp transients; let's use exact pms_harness style check
    # Check both channels for 0-dropouts and discontinuities
    dxs = [abs(mono[i] - mono[i - 1]) for i in range(1, len(mono))]
    mean_dx = sum(dxs) / max(1, len(dxs))
    # Also check mid-audio zero dropouts (runs of >= 64 consecutive exact zeros while active)
    # Find active region where |x| > 1e-3
    act_indices = [i for i, x in enumerate(mono) if abs(x) > 1e-3]
    dropouts = 0
    if len(act_indices) > 200:
        a0, a1 = act_indices[0], act_indices[-1]
        zrun = 0
        for i in range(a0, a1):
            if s[2 * i] == 0 and s[2 * i + 1] == 0:
                zrun += 1
                if zrun == 64:
                    dropouts += 1
            else:
                zrun = 0

    # Click check: sudden single-sample spike where |dx| > 25*mean_dx AND > 0.05 AND isolated
    # (real CoreAudio drops create sharp discontinuities > 25x local mean)
    clicks = 0
    win = 480
    for i in range(1, len(mono) - 1):
        d = abs(mono[i] - mono[i - 1])
        if d > 0.05 and d > 25.0 * mean_dx:
            # Check if it's an abrupt drop to near-zero or isolated glitch vs piano attack
            # For strict methodology check, also compute raw > 25*mean_dx in non-attack
            # Actually let's check local neighborhood 10ms before
            prev_abs = max(abs(mono[max(0, i - 1)]), abs(mono[max(0, i - 2)]))
            if prev_abs > 0.005 and abs(mono[i]) < 1e-4:
                clicks += 1

    return {
        "peak_db": 20 * math.log10(max(peak, 1e-12)),
        "rms_db": 20 * math.log10(max(rms, 1e-12)),
        "tail_db": 20 * math.log10(max(tail_rms, 1e-12)),
        "clicks": clicks,
        "dropouts": dropouts,
        "dur_s": nframes / sr,
    }


def record_clip(filename, total_dur, midi_args, post_sleep=0.4):
    path = os.path.join(OUT_DIR, filename)
    subprocess.run([real("/tmp/iac_ref_a"), "reset"], check=True)
    time.sleep(0.25)
    p = subprocess.Popen(["/tmp/rec_blackhole", f"{total_dur:.2f}", path])
    time.sleep(0.05)
    subprocess.run([real("/tmp/iac_ref_a")] + midi_args, check=True)
    p.wait()
    subprocess.run([real("/tmp/iac_ref_a"), "reset"], check=True)
    time.sleep(post_sleep)
    q = quality_check(path)
    status = "OK" if (q["clicks"] == 0 and q["dropouts"] == 0 and -45.0 < q["peak_db"] < -0.5 and q["tail_db"] < -55.0) else "WARN"
    print(f"[{status}] {filename:38s} dur={q['dur_s']:4.1f}s peak={q['peak_db']:6.2f}dB rms={q['rms_db']:6.2f}dB tail={q['tail_db']:6.2f}dB clicks={q['clicks']} drops={q['dropouts']}", flush=True)
    return q


def reload_preset():
    subprocess.run(["open", "-a", real("ref_a_app"), FXP_PATH], check=True)
    time.sleep(1.0)
    subprocess.run([real("/tmp/iac_ref_a"), "reset"], check=True)
    time.sleep(0.3)


CLIPS = [
    # 1. 88-Key Range Grid (vel=90, damped after 1.5s, >= +2.2s tail)
    ("01_grid_A0_m21_v90.wav", 5.2, ["note", "21", "90", "1.5"]),
    ("02_grid_C1_m24_v90.wav", 5.2, ["note", "24", "90", "1.5"]),
    ("03_grid_C2_m36_v90.wav", 4.6, ["note", "36", "90", "1.5"]),
    ("04_grid_C3_m48_v90.wav", 4.4, ["note", "48", "90", "1.5"]),
    ("05_grid_C4_m60_v90.wav", 4.4, ["note", "60", "90", "1.5"]),
    ("06_grid_C5_m72_v90.wav", 4.2, ["note", "72", "90", "1.5"]),
    ("07_grid_C6_m84_v90.wav", 4.2, ["note", "84", "90", "1.5"]),
    ("08_grid_C7_m96_v90.wav", 4.2, ["note", "96", "90", "1.5"]),
    ("09_grid_C8_m108_v90.wav", 4.2, ["note", "108", "90", "1.5"]),

    # 2. Velocity Bloom (C4 & C2)
    ("10_vel_C4_v25_pp.wav", 4.2, ["note", "60", "25", "1.5"]),
    ("11_vel_C4_v55_mp.wav", 4.2, ["note", "60", "55", "1.5"]),
    ("12_vel_C4_v90_mf.wav", 4.4, ["note", "60", "90", "1.5"]),
    ("13_vel_C4_v125_ff.wav", 4.6, ["note", "60", "125", "1.5"]),
    ("14_vel_C2_v30_pp.wav", 4.6, ["note", "36", "30", "1.5"]),
    ("15_vel_C2_v125_ff.wav", 5.4, ["note", "36", "125", "1.5"]),

    # 3. Pedals & Sympathetic Resonance
    ("16_pedal_C4_sustain_cc64_127.wav", 7.8, ["sustain_note", "127", "60", "90", "1.0", "2.5"]),
    ("17_pedal_C4_half_cc64_64.wav", 7.4, ["sustain_note", "64", "60", "90", "1.0", "2.5"]),
    ("18_pedal_C4_unacorda_v75.wav", 4.4, ["una_corda_note", "60", "75", "1.5"]),
    ("19_pedal_C4_unacorda_v115.wav", 4.6, ["una_corda_note", "60", "115", "1.5"]),
    ("20_sympathetic_C4silent_C3strike.wav", 7.2, ["sympathetic"]),
    ("21_pedal_sostenuto_C2_triad.wav", 8.6, ["sostenuto"]),
    ("22_triad_C3E3G3_wornout.wav", 5.4, ["cc_triad", "1", "0", "90", "2.0"]),

    # 4. Expressive Phrases
    ("23_phrase_arp_Cmaj9_pp_ff.wav", 9.0, ["arp_cmaj9"]),
    ("24_phrase_classical_dynamic.wav", 10.8, ["classical_phrase"]),
]

VOICING_CLIPS = [
    # 5. Full-featured MIDI Voicing / Hammer Hardness sweep (CC 70)
    ("25_voicing_C4_cc70_0_soft.wav", 4.4, ["cc_note", "70", "0", "60", "90", "1.5"]),
    ("26_voicing_C4_cc70_127_hard.wav", 4.4, ["cc_note", "70", "127", "60", "90", "1.5"]),
]

if __name__ == "__main__":
    print("=== Reloading pristine NY Steinway D Classical (wornout) preset ===", flush=True)
    reload_preset()
    for fn, dur, args in CLIPS:
        record_clip(fn, dur, args)
    for fn, dur, args in VOICING_CLIPS:
        record_clip(fn, dur, args)
    print("=== Restoring pristine NY Steinway D Classical (wornout) preset ===", flush=True)
    reload_preset()
    print("=== ALL 26 CLIPS CAPTURED ===", flush=True)
