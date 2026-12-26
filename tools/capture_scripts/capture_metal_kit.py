import os
import subprocess
import sys
import time

sys.path.insert(0, "/Users/xmacbookm5/Projects/pms-education/tools")
import pms_harness as ph
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ref_names import real

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/drums/metal_kit"
os.makedirs(OUT_DIR, exist_ok=True)

# 30-clip comprehensive Metal 8-Piece Kit matrix
CLIPS = [
    # 1. Kick 1 (MIDI 36) + Kick 2 (MIDI 35)
    ("01_kick1_m36_v040_soft.wav",             2.4, ["hit", "36", "40",  "0", "0"], "kick"),
    ("02_kick1_m36_v085_med.wav",              2.4, ["hit", "36", "85",  "0", "0"], "kick"),
    ("03_kick1_m36_v125_hard.wav",             2.4, ["hit", "36", "125", "0", "0"], "kick"),
    ("04_kick2_m35_v125_hard.wav",             2.4, ["hit", "35", "125", "0", "0"], "kick"),

    # 2. Snare (MIDI 38)
    ("05_snare_v035_soft.wav",                 2.4, ["hit", "38", "35",  "0", "0"], "snare"),
    ("06_snare_v085_med.wav",                  2.4, ["hit", "38", "85",  "0", "0"], "snare"),
    ("07_snare_v125_hard.wav",                 2.4, ["hit", "38", "125", "0", "0"], "snare"),

    # 3. Snare Radial Position (CC 1 center -> edge on MIDI 38, vel=105)
    ("08_snare_radial_cc1_000_center.wav",     2.4, ["hit", "38", "105", "0",   "0"], "snare_radial"),
    ("09_snare_radial_cc1_064_mid.wav",        2.4, ["hit", "38", "105", "64",  "0"], "snare_radial"),
    ("10_snare_radial_cc1_127_edge.wav",       2.4, ["hit", "38", "105", "127", "0"], "snare_radial"),

    # 4. Snare Articulations
    ("11_snare_rimshot_m40_v115.wav",          2.4, ["hit", "40", "115", "0", "0"], "snare_artic"),
    ("12_snare_sidestick_m37_v105.wav",        2.4, ["hit", "37", "105", "0", "0"], "snare_artic"),
    ("13_snare_roll_ghost_to_accent.wav",      3.8, ["roll"],                        "snare_artic"),

    # 5. All 5 Metal Toms (vel=110)
    ("14_tom1_high_m50_v110.wav",              2.8, ["hit", "50", "110", "0", "0"], "toms"),
    ("15_tom2_himid_m47_v110.wav",             2.8, ["hit", "47", "110", "0", "0"], "toms"),
    ("16_tom3_lomid_m45_v110.wav",             2.8, ["hit", "45", "110", "0", "0"], "toms"),
    ("17_tom4_floor1_m43_v110.wav",            3.0, ["hit", "43", "110", "0", "0"], "toms"),
    ("18_tom5_floor2_m41_v110.wav",            3.0, ["hit", "41", "110", "0", "0"], "toms"),

    # 6. Hi-Hat
    ("19_hihat_closed_m42_v105.wav",           2.4, ["hit", "42", "105", "0", "0"],   "hihat"),
    ("20_hihat_pedal_chick_m44_v105.wav",      2.4, ["hit", "44", "105", "0", "0"],   "hihat"),
    ("21_hihat_half_open_cc4_064_m46_v105.wav", 4.2, ["hit", "46", "105", "0", "64"], "hihat"),
    ("22_hihat_wide_open_cc4_127_m46_v105.wav", 5.0, ["hit", "46", "105", "0", "127"], "hihat"),
    ("23_hihat_open_to_closed_choke.wav",      2.8, ["choke"],                         "hihat"),

    # 7. Cymbals (vel=110)
    ("24_cymbal_crash1_m49_v110.wav",          6.0, ["hit", "49", "110", "0", "0"], "cymbals"),
    ("25_cymbal_crash2_m57_v110.wav",          6.0, ["hit", "57", "110", "0", "0"], "cymbals"),
    ("26_cymbal_ride_bow_m51_v110.wav",        6.0, ["hit", "51", "110", "0", "0"], "cymbals"),
    ("27_cymbal_ride_bell_m53_v110.wav",       6.0, ["hit", "53", "110", "0", "0"], "cymbals"),
    ("28_cymbal_splash_m55_v110.wav",          4.5, ["hit", "55", "110", "0", "0"], "cymbals"),
    ("29_cymbal_china_m52_v110.wav",           6.0, ["hit", "52", "110", "0", "0"], "cymbals"),

    # 8. Full 2-bar Metal Double-Kick & China Groove
    ("30_metal_doublekick_china_groove.wav",   9.5, ["metal_groove"],               "groove"),
]


def check_qg(path):
    fs, left, right = ph.read_wav_stereo(path)
    mono = [0.5 * (l + r) for l, r in zip(left, right)]
    peak_db = ph.db20(max((abs(x) for x in mono), default=0.0))
    tail_n = max(1, int(fs * 0.1))
    tail_db = ph.db20(ph.rms(mono[-tail_n:]))
    a_start, a_end, _, _ = ph.find_active_region(mono, fs)
    clicks, dropouts = ph.detect_clicks_and_dropouts(mono, fs, a_start, a_end)
    ok = (clicks == 0 and dropouts == 0 and peak_db > -55.0 and peak_db < -0.5 and tail_db < -55.0)
    return ok, peak_db, tail_db, clicks, dropouts


subprocess.run([real("/tmp/iac_ref_c_drum"), "reset"], check=True)
time.sleep(0.2)

passed = 0
failed = []

for idx, (fname, base_sec, args, cat) in enumerate(CLIPS, 1):
    out_path = os.path.join(OUT_DIR, fname)
    rec_sec = base_sec
    ok = False
    for attempt in range(1, 4):
        rec = subprocess.Popen(["/tmp/rec_blackhole", f"{rec_sec:.2f}", out_path])
        subprocess.run([real("/tmp/iac_ref_c_drum")] + args, check=True)
        rec.wait()
        subprocess.run([real("/tmp/iac_ref_c_drum"), "reset"], check=True)
        ok, peak_db, tail_db, clicks, dropouts = check_qg(out_path)
        tag = "PASS" if ok else f"RETRY({attempt})"
        print(
            f"[{idx:02d}/{len(CLIPS)}] {fname:42s} {tag:8s} dur={rec_sec:4.1f}s "
            f"peak={peak_db:6.2f} tail={tail_db:7.2f} clicks={clicks} drop={dropouts}",
            flush=True,
        )
        if ok:
            break
        if tail_db >= -55.0:
            rec_sec += 2.0
        time.sleep(0.5)
    if ok:
        passed += 1
    else:
        failed.append((fname, peak_db, tail_db, clicks, dropouts))
    time.sleep(0.35 if cat not in ("cymbals", "hihat", "groove") else 0.75)

print(f"\nMETAL CAPTURE SUMMARY: {passed}/{len(CLIPS)} passed quality gate.", flush=True)
if failed:
    print("FAILED:", failed, flush=True)
