import os, sys, time, subprocess
sys.path.insert(0, "/Users/xmacbookm5/Projects/pms-education/tools")
import pms_harness as ph
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ref_names import real

OUT_DIR = real("/Users/xmacbookm5/Projects/pms-education/ref/bass/ref_c_bass")
os.makedirs(OUT_DIR, exist_ok=True)

# (filename, rec_sec, driver_args)
CLIPS = [
    # 1. Pitch & Velocity Grid (Finger KS 25)
    ("01_finger_E1_v95.wav",            4.8, ["note", "25", "0", "40", "95",  "2.4", "64", "0", "0"]),
    ("02_finger_A1_v95.wav",            4.8, ["note", "25", "0", "45", "95",  "2.4", "64", "0", "0"]),
    ("03_finger_D2_v95.wav",            4.8, ["note", "25", "0", "50", "95",  "2.4", "64", "0", "0"]),
    ("04_finger_G2_v95.wav",            4.8, ["note", "25", "0", "55", "95",  "2.4", "64", "0", "0"]),
    ("05_finger_C3_v95.wav",            4.6, ["note", "25", "0", "60", "95",  "2.2", "64", "0", "0"]),
    ("06_finger_G3_v95.wav",            4.6, ["note", "25", "0", "67", "95",  "2.2", "64", "0", "0"]),
    ("07_finger_E1_v35_soft.wav",       4.6, ["note", "25", "0", "40", "35",  "2.2", "64", "0", "0"]),
    ("08_finger_E1_v80_med.wav",        4.6, ["note", "25", "0", "40", "80",  "2.2", "64", "0", "0"]),
    ("09_finger_E1_v125_hard.wav",      4.8, ["note", "25", "0", "40", "125", "2.4", "64", "0", "0"]),

    # 2. Pluck Position (CC 3)
    ("10_pluck_E1_cc3_010_bridge.wav",  4.6, ["note", "25", "0", "40", "95",  "2.2", "10",  "0", "0"]),
    ("11_pluck_E1_cc3_064_mid.wav",     4.6, ["note", "25", "0", "40", "95",  "2.2", "64",  "0", "0"]),
    ("12_pluck_E1_cc3_122_neck.wav",    4.6, ["note", "25", "0", "40", "95",  "2.2", "122", "0", "0"]),
    ("13_pluck_A1_cc3_010_bridge.wav",  4.6, ["note", "25", "0", "45", "95",  "2.2", "10",  "0", "0"]),
    ("14_pluck_A1_cc3_064_mid.wav",     4.6, ["note", "25", "0", "45", "95",  "2.2", "64",  "0", "0"]),
    ("15_pluck_A1_cc3_122_neck.wav",    4.6, ["note", "25", "0", "45", "95",  "2.2", "122", "0", "0"]),

    # 3. Left Hand Position (CC 4)
    ("16_lhpos_A2_cc4_000_lowfret.wav", 4.6, ["note", "25", "0", "57", "95",  "2.2", "64", "0",   "0"]),
    ("17_lhpos_A2_cc4_110_highfret.wav",4.6, ["note", "25", "0", "57", "95",  "2.2", "64", "110", "0"]),

    # 4. Pick (KS D#0 = 27)
    ("18_pick_E1_v60_soft.wav",         4.6, ["note", "27", "0", "40", "60",  "2.2", "64", "0", "0"]),
    ("19_pick_E1_v122_hard.wav",        4.8, ["note", "27", "0", "40", "122", "2.4", "64", "0", "0"]),
    ("20_pick_groove_phrase.wav",       6.2, ["pick_groove"]),

    # 5. Slap & Pop (KS F#0 = 30)
    ("21_slap_E1_v95_thumb.wav",        4.5, ["note", "30", "0", "40", "95",  "2.0", "64", "0", "0"]),
    ("22_slap_E1_v125_hard.wav",        4.5, ["note", "30", "0", "40", "125", "2.0", "64", "0", "0"]),
    ("23_pop_G2_v125.wav",              4.5, ["note", "30", "0", "55", "125", "2.0", "64", "0", "0"]),
    ("24_slap_pop_funk_phrase.wav",     6.0, ["slap_pop_phrase"]),

    # 6. Palm Muting (CC 9)
    ("25_mute_E1_cc9_055_half.wav",     4.4, ["note", "25", "0", "40", "95",  "2.0", "64", "0", "55"]),
    ("26_mute_E1_cc9_120_heavy.wav",    4.4, ["note", "25", "0", "40", "95",  "2.0", "64", "0", "120"]),

    # 7. Natural Harmonics (KS F0 = 29 held)
    ("27_harm_E1.wav",                  4.8, ["note", "29", "1", "40", "100", "2.4", "64", "0", "0"]),
    ("28_harm_A1.wav",                  4.8, ["note", "29", "1", "45", "100", "2.4", "64", "0", "0"]),
    ("29_harm_D2.wav",                  4.8, ["note", "29", "1", "50", "100", "2.4", "64", "0", "0"]),
    ("30_harm_G2.wav",                  4.8, ["note", "29", "1", "55", "100", "2.4", "64", "0", "0"]),

    # 8. Ghost / Dead Notes (KS A#-1 = 22 held)
    ("31_ghost_E1_A1_groove.wav",       5.8, ["ghost_groove"]),

    # 9. Vibrato, Bend, Slides, HO/PO & Musical Phrase
    ("32_vibrato_A1_cc1_110.wav",       5.2, ["vibrato"]),
    ("33_bend_A1_cc5_ramp.wav",         5.2, ["bend"]),
    ("34_pw_slide_A1_up_down.wav",      5.4, ["pw_slide"]),
    ("35_legato_slide_cc65_E1_A1_B1_E1.wav", 6.0, ["legato_slide"]),
    ("36_hopo_ks24_E1_G1_A1.wav",       5.8, ["hopo"]),
    ("37_finger_walking_funk_phrase.wav", 6.8, ["finger_phrase"]),
]

def check_qg(path):
    fs, left, right = ph.read_wav_stereo(path)
    mono = [0.5 * (l + r) for l, r in zip(left, right)]
    peak_db = ph.db20(max((abs(x) for x in mono), default=0.0))
    tail_n = max(1, int(fs * 0.1))
    tail_db = ph.db20(ph.rms(mono[-tail_n:]))
    a_start, a_end, _, _ = ph.find_active_region(mono, fs)
    clicks, dropouts = ph.detect_clicks_and_dropouts(mono, fs, a_start, a_end)
    ok = (clicks == 0 and dropouts == 0 and -45.0 < peak_db < -0.5 and tail_db < -55.0)
    return ok, peak_db, tail_db, clicks, dropouts

passed = 0
failed = []
for idx, (fname, rec_sec, args) in enumerate(CLIPS, 1):
    out_path = os.path.join(OUT_DIR, fname)
    ok = False
    for attempt in range(1, 4):
        rec = subprocess.Popen(["/tmp/rec_blackhole", f"{rec_sec:.2f}", out_path])
        subprocess.run([real("/tmp/iac_ref_c_bass")] + args, check=True)
        rec.wait()
        ok, peak_db, tail_db, clicks, dropouts = check_qg(out_path)
        tag = "PASS" if ok else f"RETRY({attempt})"
        print(f"[{idx:02d}/{len(CLIPS)}] {fname:38s} {tag:8s} peak={peak_db:6.2f} tail={tail_db:7.2f} clicks={clicks} drop={dropouts}", flush=True)
        if ok:
            break
        time.sleep(0.3)
    if ok:
        passed += 1
    else:
        failed.append((fname, peak_db, tail_db, clicks, dropouts))

print(f"\nSUMMARY: {passed}/{len(CLIPS)} passed quality gate.", flush=True)
if failed:
    print("FAILED:", failed, flush=True)
