import os, sys, time, subprocess
sys.path.insert(0, "/Users/xmacbookm5/Projects/pms-education/tools")
import pms_harness as ph
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ref_names import real

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/bass/studio_upright"
os.makedirs(OUT_DIR, exist_ok=True)

CLIPS = [
    # 1. Range Notes (Finger KS 25, vel=95)
    ("01_upright_E1_v95.wav",                 4.8, ["note", "25", "0", "40", "95",  "2.4", "64", "0", "0"]),
    ("02_upright_A1_v95.wav",                 4.8, ["note", "25", "0", "45", "95",  "2.4", "64", "0", "0"]),
    ("03_upright_D2_v95.wav",                 4.8, ["note", "25", "0", "50", "95",  "2.4", "64", "0", "0"]),
    ("04_upright_G2_v95.wav",                 4.8, ["note", "25", "0", "55", "95",  "2.4", "64", "0", "0"]),
    ("05_upright_C3_v95.wav",                 4.6, ["note", "25", "0", "60", "95",  "2.2", "64", "0", "0"]),
    ("06_upright_G3_v95.wav",                 4.6, ["note", "25", "0", "67", "95",  "2.2", "64", "0", "0"]),

    # 2. Velocity Dynamics (E1)
    ("07_upright_E1_v35_soft.wav",            4.6, ["note", "25", "0", "40", "35",  "2.2", "64", "0", "0"]),
    ("08_upright_E1_v80_med.wav",             4.6, ["note", "25", "0", "40", "80",  "2.2", "64", "0", "0"]),
    ("09_upright_E1_v125_hard.wav",           4.8, ["note", "25", "0", "40", "125", "2.4", "64", "0", "0"]),

    # 3. Pluck Position (CC 3 on E1)
    ("10_upright_pluck_E1_cc3_010_bridge.wav",4.6, ["note", "25", "0", "40", "95",  "2.2", "10",  "0", "0"]),
    ("11_upright_pluck_E1_cc3_064_mid.wav",   4.6, ["note", "25", "0", "40", "95",  "2.2", "64",  "0", "0"]),
    ("12_upright_pluck_E1_cc3_122_neck.wav",  4.6, ["note", "25", "0", "40", "95",  "2.2", "122", "0", "0"]),

    # 4. Upright Slap & DB Percussion
    ("13_upright_slap_E1_v115.wav",           4.6, ["note", "30", "0", "40", "115", "2.1", "64", "0", "0"]),
    ("14_upright_slap_A1_v115.wav",           4.6, ["note", "30", "0", "45", "115", "2.1", "64", "0", "0"]),
    ("15_upright_db_slap_noise_ks37.wav",     3.2, ["note", "25", "0", "37", "115", "0.6", "64", "0", "0"]),
    ("16_upright_db_stop_strings_ks39.wav",   3.6, ["db_stop"]),

    # 5. Muting, Harmonics & Ghost/Dead Notes
    ("17_upright_mute_E1_cc9_090.wav",        4.4, ["note", "25", "0", "40", "95",  "2.0", "64", "0", "90"]),
    ("18_upright_harm_A1_ks29.wav",           4.8, ["note", "29", "1", "45", "100", "2.4", "64", "0", "0"]),
    ("19_upright_harm_D2_ks29.wav",           4.8, ["note", "29", "1", "50", "100", "2.4", "64", "0", "0"]),
    ("20_upright_ghost_E1_A1_groove.wav",     5.4, ["ghost_groove"]),

    # 6. Expressive & Jazz Walking Bass
    ("21_upright_vibrato_A1_cc1_100.wav",     5.2, ["upright_vib"]),
    ("22_upright_legato_slide_cc65_E1_A1_D2.wav", 5.6, ["upright_slide"]),
    ("23_upright_jazz_walking_phrase.wav",    7.2, ["jazz_walking"]),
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
        print(f"[{idx:02d}/{len(CLIPS)}] {fname:42s} {tag:8s} peak={peak_db:6.2f} tail={tail_db:7.2f} clicks={clicks} drop={dropouts}", flush=True)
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
