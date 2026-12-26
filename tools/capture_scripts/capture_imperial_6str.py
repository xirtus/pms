import os, sys, time, subprocess
sys.path.insert(0, "/Users/xmacbookm5/Projects/pms-education/tools")
import pms_harness as ph
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from ref_names import real

OUT_DIR = "/Users/xmacbookm5/Projects/pms-education/ref/bass/imperial_6str"
os.makedirs(OUT_DIR, exist_ok=True)

# 0. Verify BlackHole 2ch is silent
subprocess.run(["/tmp/rec_blackhole", "0.6", "/tmp/bh_sil_check.wav"], check=True)
fs, l, r = ph.read_wav_stereo("/tmp/bh_sil_check.wav")
sil_rms = ph.db20(ph.rms([0.5*(a+b) for a,b in zip(l,r)]))
print(f"Pre-capture silence check: rms={sil_rms:.2f} dBFS", flush=True)
if sil_rms > -55.0:
    print(f"ABORT: BlackHole 2ch is NOT silent ({sil_rms:.2f} dBFS)!", flush=True)
    sys.exit(2)

CLIPS = [
    # 1. Extended 6-String Range Notes (Finger KS 25, vel=95)
    ("01_imperial6_B0_v95.wav",                     5.0, ["note", "25", "0", "35", "95",  "2.5", "64", "0", "0"]),
    ("02_imperial6_E1_v95.wav",                     4.8, ["note", "25", "0", "40", "95",  "2.4", "64", "0", "0"]),
    ("03_imperial6_A1_v95.wav",                     4.8, ["note", "25", "0", "45", "95",  "2.4", "64", "0", "0"]),
    ("04_imperial6_D2_v95.wav",                     4.8, ["note", "25", "0", "50", "95",  "2.4", "64", "0", "0"]),
    ("05_imperial6_G2_v95.wav",                     4.8, ["note", "25", "0", "55", "95",  "2.4", "64", "0", "0"]),
    ("06_imperial6_C3_v95.wav",                     4.6, ["note", "25", "0", "60", "95",  "2.2", "64", "0", "0"]),
    ("07_imperial6_G3_v95.wav",                     4.6, ["note", "25", "0", "67", "95",  "2.2", "64", "0", "0"]),
    ("08_imperial6_C4_v95.wav",                     4.6, ["note", "25", "0", "72", "95",  "2.2", "64", "0", "0"]),

    # 2. Velocity Dynamics on B0 (35)
    ("09_imperial6_B0_v35_soft.wav",                4.8, ["note", "25", "0", "35", "35",  "2.3", "64", "0", "0"]),
    ("10_imperial6_B0_v80_med.wav",                 4.8, ["note", "25", "0", "35", "80",  "2.3", "64", "0", "0"]),
    ("11_imperial6_B0_v125_hard.wav",               5.0, ["note", "25", "0", "35", "125", "2.5", "64", "0", "0"]),

    # 3. Pluck Position (CC 3 on E1)
    ("12_imperial6_pluck_E1_cc3_010_bridge.wav",    4.6, ["note", "25", "0", "40", "95",  "2.2", "10",  "0", "0"]),
    ("13_imperial6_pluck_E1_cc3_064_mid.wav",       4.6, ["note", "25", "0", "40", "95",  "2.2", "64",  "0", "0"]),
    ("14_imperial6_pluck_E1_cc3_122_neck.wav",      4.6, ["note", "25", "0", "40", "95",  "2.2", "122", "0", "0"]),

    # 4. Pick (KS 27) on B0 & E1
    ("15_imperial6_pick_B0_v122_hard.wav",          4.8, ["note", "27", "0", "35", "122", "2.4", "64", "0", "0"]),
    ("16_imperial6_pick_E1_v122_hard.wav",          4.8, ["note", "27", "0", "40", "122", "2.4", "64", "0", "0"]),

    # 5. Extended-Range Slap & Pop (KS 30)
    ("17_imperial6_slap_B0_v120_thumb.wav",         4.6, ["note", "30", "0", "35", "120", "2.1", "64", "0", "0"]),
    ("18_imperial6_slap_E1_v115_thumb.wav",         4.6, ["note", "30", "0", "40", "115", "2.1", "64", "0", "0"]),
    ("19_imperial6_pop_G2_v125.wav",                4.6, ["note", "30", "0", "55", "125", "2.1", "64", "0", "0"]),
    ("20_imperial6_pop_C3_v125.wav",                4.6, ["note", "30", "0", "60", "125", "2.1", "64", "0", "0"]),
    ("21_imperial6_fusion_slap_pop_phrase.wav",     6.0, ["fusion_slap_6str"]),

    # 6. Mute (B0 & E1), Harmonics (A1 & C3), Ghost, Slide, HO/PO, Bend (C3)
    ("22_imperial6_mute_B0_cc9_090.wav",            3.8, ["note", "25", "0", "35", "95",  "1.1", "64", "0", "90"]),
    ("23_imperial6_mute_E1_cc9_090.wav",            3.8, ["note", "25", "0", "40", "95",  "1.1", "64", "0", "90"]),
    ("24_imperial6_harm_A1_ks29.wav",               4.8, ["note", "29", "1", "45", "100", "2.4", "64", "0", "0"]),
    ("25_imperial6_harm_C3_ks29.wav",               4.8, ["note", "29", "1", "60", "100", "2.4", "64", "0", "0"]),
    ("26_imperial6_ghost_E1_A1_groove.wav",         5.4, ["ghost_groove"]),
    ("27_imperial6_legato_slide_cc65_E1_A1_B1_E1.wav", 6.0, ["legato_slide"]),
    ("28_imperial6_hopo_ks24_E1_G1_A1.wav",         5.8, ["hopo"]),
    ("29_imperial6_bend_C3_cc5_ramp.wav",           5.2, ["bend_c3"]),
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
        print(f"[{idx:02d}/{len(CLIPS)}] {fname:48s} {tag:8s} peak={peak_db:6.2f} tail={tail_db:7.2f} clicks={clicks} drop={dropouts}", flush=True)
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
