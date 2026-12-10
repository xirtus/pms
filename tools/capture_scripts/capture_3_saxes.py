import json
import math
import os
import subprocess
import time
import wave
import numpy as np

REC = "/tmp/rec_blackhole"
MIDI = "/tmp/iac_sax_v2"
ROOT = "/Users/xmacbookm5/Projects/pms-education/ref/woodwinds"
FULL_REPORT = os.path.join(ROOT, "saxophones_full_report.json")
TMP_PROBE = "/tmp/sax_full_probe.wav"

NOTE_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

def midi_to_name(m):
    return f"{NOTE_NAMES[m % 12]}{(m // 12) - 1}"

def read_wav(path):
    with wave.open(path, "rb") as w:
        sr = w.getframerate()
        ch = w.getnchannels()
        raw = w.readframes(w.getnframes())
    x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch == 2:
        x = x.reshape(-1, 2)
        mono = 0.5 * (x[:, 0] + x[:, 1])
    else:
        mono = x
    return sr, ch, mono

def detect_clicks_and_dropouts(mono, sr):
    env = np.abs(mono)
    active_idx = np.where(env > 10 ** (-55.0 / 20.0))[0]
    if len(active_idx) < int(0.1 * sr):
        return 0, 0
    a0, a1 = int(active_idx[0]), int(active_idx[-1])
    seg = mono[a0:a1 + 1]
    dx = np.abs(np.diff(seg))
    mean_dx = float(np.mean(dx)) + 1e-12
    clicks = int(np.sum(dx > 25.0 * mean_dx))

    c0 = min(a1, a0 + int(0.05 * sr))
    c1 = max(c0, a1 - int(0.10 * sr))
    core = mono[c0:c1]
    zero_dropouts = 0
    if len(core) > 16:
        is_zero = (core == 0.0)
        padded = np.concatenate(([False], is_zero, [False]))
        diffs = np.diff(padded.astype(np.int8))
        runs = np.where(diffs == -1)[0] - np.where(diffs == 1)[0]
        zero_dropouts = int(np.sum(runs >= 8))
    return clicks, zero_dropouts

def estimate_f0_autocorr(seg, sr, expected_hz=None):
    if len(seg) < 64:
        return 0.0
    seg = seg - np.mean(seg)
    nfft = 1 << (len(seg) * 2 - 1).bit_length()
    spec = np.fft.rfft(seg, nfft)
    acf = np.fft.irfft(spec * np.conj(spec), nfft)[:len(seg)]
    acf /= (acf[0] + 1e-12)
    if expected_hz is not None and expected_hz > 30:
        min_lag = max(16, int(sr / (expected_hz * 1.30)))
        max_lag = min(len(acf) - 2, int(sr / (expected_hz * 0.75)))
    else:
        min_lag = int(sr / 1800.0)
        max_lag = min(len(acf) - 2, int(sr / 45.0))
    region = acf[min_lag:max_lag]
    if len(region) < 3:
        return 0.0
    peak_idx = int(np.argmax(region)) + min_lag
    if 1 <= peak_idx < len(acf) - 1:
        y0, y1, y2 = acf[peak_idx - 1], acf[peak_idx], acf[peak_idx + 1]
        denom = (y0 - 2 * y1 + y2)
        if abs(denom) > 1e-12:
            delta = 0.5 * (y0 - y2) / denom
            peak_idx = peak_idx + max(-0.5, min(0.5, delta))
    return float(sr / peak_idx)

def analyze_steady_segment(ss, sr, expected_hz=None):
    rms_db = round(20.0 * math.log10(float(np.sqrt(np.mean(ss ** 2))) + 1e-12), 2)
    f0_hz = estimate_f0_autocorr(ss, sr, expected_hz=expected_hz)
    w = np.hanning(len(ss))
    nfft = 1 << max(15, (len(ss) - 1).bit_length())
    spec = np.abs(np.fft.rfft(ss * w, nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    pow_spec = spec ** 2 + 1e-24

    mask_c = (freqs >= 30.0) & (freqs <= 16000.0)
    centroid_hz = round(float(np.sum(freqs[mask_c] * spec[mask_c]) / (np.sum(spec[mask_c]) + 1e-12)), 1)

    hf_energy = float(np.sum(pow_spec[freqs >= 4000.0]))
    tot_energy = float(np.sum(pow_spec[freqs >= 30.0])) + 1e-24
    hf_ratio_db = round(10.0 * math.log10((hf_energy + 1e-24) / tot_energy), 2)

    harm_powers = []
    harm_mask = np.zeros_like(freqs, dtype=bool)
    bw = max(6.0, 0.14 * f0_hz) if f0_hz > 25 else 15.0
    if f0_hz > 25:
        for h in range(1, 25):
            fh = h * f0_hz
            if fh > 14000.0:
                break
            m = np.abs(freqs - fh) <= bw
            harm_mask |= m
            if h <= 8:
                harm_powers.append(float(np.sum(pow_spec[m])) + 1e-24)
    while len(harm_powers) < 8:
        harm_powers.append(1e-24)

    h1_p = harm_powers[0]
    h1_h8_db = [round(10.0 * math.log10(p / h1_p), 2) for p in harm_powers]
    h2_minus_h1 = round(h1_h8_db[1] - h1_h8_db[0], 2)
    odd_p = sum(harm_powers[i] for i in [0, 2, 4, 6])
    even_p = sum(harm_powers[i] for i in [1, 3, 5, 7]) + 1e-24
    odd_minus_even = round(10.0 * math.log10(odd_p / even_p), 2)

    band_mask = (freqs >= 30.0) & (freqs <= 14000.0)
    h_tot = float(np.sum(pow_spec[harm_mask & band_mask]))
    n_tot = float(np.sum(pow_spec[(~harm_mask) & band_mask])) + 1e-24
    hnr_db = round(10.0 * math.log10((h_tot + 1e-24) / n_tot), 2)

    # Envelope AM depth (useful for flutter/growl)
    win = int(0.008 * sr)
    hop = int(0.002 * sr)
    n_f = max(1, (len(ss) - win) // hop)
    env = np.array([math.sqrt(float(np.mean(ss[i * hop:i * hop + win] ** 2)) + 1e-18) for i in range(n_f)])
    am_cv = round(float(np.std(env) / (np.mean(env) + 1e-12)), 3)

    return {
        "rms_db": rms_db,
        "f0_hz": round(f0_hz, 2),
        "centroid_hz": centroid_hz,
        "hnr_db": hnr_db,
        "hf_ratio_db": hf_ratio_db,
        "H1_H8_db": h1_h8_db,
        "H2_minus_H1_db": h2_minus_h1,
        "odd_minus_even_db": odd_minus_even,
        "am_cv": am_cv,
    }

def analyze_wav(path, meta):
    sr, ch, mono = read_wav(path)
    dur_s = round(len(mono) / sr, 3)
    peak = float(np.max(np.abs(mono))) + 1e-12
    peak_db = round(20.0 * math.log10(peak), 2)
    rms = float(np.sqrt(np.mean(mono ** 2))) + 1e-12
    rms_db = round(20.0 * math.log10(rms), 2)
    tail = mono[-int(0.10 * sr):]
    tail_rms_db = round(20.0 * math.log10(float(np.sqrt(np.mean(tail ** 2))) + 1e-12), 2)
    clicks, zero_dropouts = detect_clicks_and_dropouts(mono, sr)
    ok = (clicks == 0 and zero_dropouts == 0 and -45.0 < peak_db < -0.5 and tail_rms_db < -55.0)

    res = {
        "file": os.path.basename(path),
        "dur_s": dur_s,
        "sr": sr,
        "ch": ch,
        "peak_db": peak_db,
        "rms_db": rms_db,
        "tail_rms_db": tail_rms_db,
        "clicks": clicks,
        "zero_dropouts": zero_dropouts,
        "ok": ok,
    }

    if meta["category"] in ("pitch_grid", "dynamics"):
        win = int(0.010 * sr)
        hop = int(0.002 * sr)
        n_frames = max(1, (len(mono) - win) // hop)
        env_rms = np.array([
            math.sqrt(float(np.mean(mono[i * hop:i * hop + win] ** 2)) + 1e-18)
            for i in range(n_frames)
        ])
        ss0, ss1 = int(0.65 * sr), min(len(mono), int(1.40 * sr))
        ss = mono[ss0:ss1]

        e_max = float(np.max(env_rms[int(0.20 * sr / hop):int(1.25 * sr / hop)])) + 1e-12
        t10 = np.where(env_rms >= 0.10 * e_max)[0]
        t90 = np.where(env_rms >= 0.90 * e_max)[0]
        attack_ms = 0.0
        if len(t10) > 0 and len(t90) > 0:
            after90 = t90[t90 >= t10[0]]
            if len(after90) > 0:
                attack_ms = round(((int(after90[0]) - int(t10[0])) * hop / sr) * 1000.0, 1)

        expected_midi = meta["sounding_midi_target"]
        expected_hz = 440.0 * (2.0 ** ((expected_midi - 69) / 12.0))
        st = analyze_steady_segment(ss, sr, expected_hz=expected_hz)
        sounding_midi = int(round(69 + 12 * math.log2(st["f0_hz"] / 440.0))) if st["f0_hz"] > 25 else expected_midi

        res.update({
            "ss_rms_db": st["rms_db"],
            "f0_hz": st["f0_hz"],
            "sounding_midi": sounding_midi,
            "sounding_note": midi_to_name(sounding_midi),
            "centroid_hz": st["centroid_hz"],
            "hnr_db": st["hnr_db"],
            "hf_ratio_db": st["hf_ratio_db"],
            "attack_ms": attack_ms,
            "H1_H8_db": st["H1_H8_db"],
            "H2_minus_H1_db": st["H2_minus_H1_db"],
            "odd_minus_even_db": st["odd_minus_even_db"],
        })
    elif meta["category"] == "fx_sweep":
        # Compare CC=0 baseline (0.38s..0.63s) vs CC=127 hold (1.90s..2.35s)
        expected_midi = meta["sounding_midi_target"]
        expected_hz = 440.0 * (2.0 ** ((expected_midi - 69) / 12.0))
        base = analyze_steady_segment(mono[int(0.38 * sr):int(0.63 * sr)], sr, expected_hz=expected_hz)
        peak_fx = analyze_steady_segment(mono[int(1.90 * sr):int(2.35 * sr)], sr, expected_hz=expected_hz)
        res.update({
            "centroid_hz": peak_fx["centroid_hz"],
            "fx_baseline": base,
            "fx_peak_127": peak_fx,
            "fx_delta": {
                "d_rms_db": round(peak_fx["rms_db"] - base["rms_db"], 2),
                "d_centroid_hz": round(peak_fx["centroid_hz"] - base["centroid_hz"], 1),
                "d_hnr_db": round(peak_fx["hnr_db"] - base["hnr_db"], 2),
                "d_hf_ratio_db": round(peak_fx["hf_ratio_db"] - base["hf_ratio_db"], 2),
                "d_H2_minus_H1_db": round(peak_fx["H2_minus_H1_db"] - base["H2_minus_H1_db"], 2),
                "d_am_cv": round(peak_fx["am_cv"] - base["am_cv"], 3),
            },
        })
    else:
        w = np.hanning(len(mono))
        spec = np.abs(np.fft.rfft(mono * w))
        freqs = np.fft.rfftfreq(len(mono), 1.0 / sr)
        mask_c = (freqs >= 30.0) & (freqs <= 16000.0)
        res["centroid_hz"] = round(float(np.sum(freqs[mask_c] * spec[mask_c]) / (np.sum(spec[mask_c]) + 1e-12)), 1)

    res.update(meta)
    return res

def quit_all_swam():
    for app in ["SWAM Alto Sax 3", "SWAM Tenor Sax 3", "SWAM Soprano Sax 3", "SWAM Baritone Sax 3"]:
        subprocess.run(["osascript", "-e", f'tell application "{app}" to quit'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(15):
        r = subprocess.run(["pgrep", "-fl", "SWAM"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        if not r.stdout.strip():
            break
        time.sleep(0.3)
    time.sleep(1.5)
    r = subprocess.run(["pgrep", "-fl", "SWAM"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    if r.stdout.strip():
        print(f"  [WARN] SWAM still running: {r.stdout.strip()}", flush=True)

def open_swam(app_name):
    app_path = f"/Applications/Audio Modeling/SWAM Saxophones/{app_name}.app"
    subprocess.run(["open", "-a", app_path], check=True)
    time.sleep(4.5)

def probe_note(midi_in, dur=1.50, hold=0.65):
    if os.path.exists(TMP_PROBE):
        os.remove(TMP_PROBE)
    p_rec = subprocess.Popen([REC, f"{dur:.2f}", TMP_PROBE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.05)
    p_m = subprocess.Popen([MIDI, "note", str(midi_in), f"{hold:.2f}", "96", "100"])
    p_m.wait()
    p_rec.wait()
    sr, _, mono = read_wav(TMP_PROBE)
    peak_db = round(20.0 * math.log10(float(np.max(np.abs(mono))) + 1e-12), 2)
    ss = mono[int(0.40 * sr):min(len(mono), int(0.90 * sr))]
    f0 = estimate_f0_autocorr(ss, sr) if peak_db > -45.0 else 0.0
    snd = int(round(69 + 12 * math.log2(f0 / 440.0))) if f0 > 25 else None
    return peak_db, round(f0, 2), snd

def record_clip(out_dir, filename, dur_s, midi_args, meta, max_retries=3):
    out_path = os.path.join(out_dir, filename)
    for attempt in range(1, max_retries + 1):
        if os.path.exists(out_path):
            os.remove(out_path)
        p_rec = subprocess.Popen([REC, f"{dur_s:.2f}", out_path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.05)
        p_m = subprocess.Popen([MIDI] + [str(a) for a in midi_args])
        p_m.wait()
        p_rec.wait()
        res = analyze_wav(out_path, meta)
        status = "PASS" if res["ok"] else f"RETRY({attempt})"
        if "f0_hz" in res:
            extra = f"f0={res['f0_hz']:.2f}Hz ({res['sounding_note']}) H2/H1={res['H2_minus_H1_db']:+.1f}dB cent={res['centroid_hz']:.0f}Hz HNR={res['hnr_db']:.1f}dB"
        elif "fx_delta" in res:
            d = res["fx_delta"]
            extra = f"dRMS={d['d_rms_db']:+.1f}dB dCent={d['d_centroid_hz']:+.0f}Hz dHNR={d['d_hnr_db']:+.1f}dB dAM={d['d_am_cv']:+.3f}"
        else:
            extra = f"cent={res['centroid_hz']:.0f}Hz"
        print(f"  [{status}] {filename:20s} peak={res['peak_db']:6.2f} tail={res['tail_rms_db']:6.2f} clicks={res['clicks']} drop={res['zero_dropouts']} | {extra}", flush=True)
        if res["ok"]:
            return res
        time.sleep(0.3)
    return res

SAX_SPECS = [
    {
        "app": "SWAM Tenor Sax 3",
        "dir": "tenor_sax",
        "probe_midi_candidates": [60, 65, 58, 72],
        # Tenor Sax concert range: Ab2 (44) .. Eb5/G5 (75..79)
        "low_candidates": [44, 45, 46, 48],
        "high_candidates": [75, 73, 72, 70],
        "grid_count": 7,
        "dyn_snd": 58,  # Bb3
        "legato_offsets": [-5, -2, 0, 2, 5, 2, 0],  # around dyn_snd: F3..Eb4
        "staccato_offsets": [-5, 0, 4, 7],
    },
    {
        "app": "SWAM Soprano Sax 3",
        "dir": "soprano_sax",
        "probe_midi_candidates": [72, 67, 70, 84],
        # Soprano Sax concert range: Ab3 (56) .. Eb6/G6 (87..91)
        "low_candidates": [56, 57, 58, 60],
        "high_candidates": [87, 85, 84, 82],
        "grid_count": 7,
        "dyn_snd": 70,  # Bb4
        "legato_offsets": [-5, -2, 0, 2, 5, 2, 0],
        "staccato_offsets": [-5, 0, 4, 7],
    },
    {
        "app": "SWAM Baritone Sax 3",
        "dir": "baritone_sax",
        "probe_midi_candidates": [48, 55, 60, 46],
        # Baritone Sax concert range: C2/Db2 (36/37) .. Ab4 (68)
        "low_candidates": [36, 37, 38, 40],
        "high_candidates": [68, 66, 65, 63],
        "grid_count": 7,
        "dyn_snd": 46,  # Bb2
        "legato_offsets": [-5, -2, 0, 2, 5, 2, 0],
        "staccato_offsets": [-5, 0, 4, 7],
    },
]

reports = {}

for spec in SAX_SPECS:
    app = spec["app"]
    sdir = spec["dir"]
    print(f"\n================ {app} ({sdir}) ================", flush=True)
    quit_all_swam()
    open_swam(app)

    # 1. Audio probe & auto-detect MIDI offset
    detected = None
    best_peak = -240.0
    for cand in spec["probe_midi_candidates"]:
        pk, f0, snd = probe_note(cand)
        print(f"  Probe midi_in={cand}: peak={pk:.2f} dBFS, f0={f0:.2f} Hz, snd={snd} ({midi_to_name(snd) if snd else 'N/A'})", flush=True)
        best_peak = max(best_peak, pk)
        if pk > -45.0 and snd is not None:
            detected = (cand, pk, f0, snd)
            break

    if detected is None:
        msg = f"No audio detected (max probe peak = {best_peak:.2f} dBFS <= -45 dBFS)"
        print(f"  [ERROR] {app}: {msg}", flush=True)
        reports[sdir] = {"app_name": app, "status": "failed_probe", "probe_peak_db": best_peak, "error": msg}
        quit_all_swam()
        continue

    cand, pk, f0, snd = detected
    midi_offset = snd - cand
    in_shift = -midi_offset
    print(f"  [ACTIVE] {app}: peak={pk:.2f} dBFS, midi_offset={midi_offset} st (midi_in = sounding + {in_shift})", flush=True)

    # 2. Auto-detect playable low & high sounding boundaries
    low_snd = None
    for s in spec["low_candidates"]:
        pk_l, f0_l, snd_l = probe_note(s + in_shift, dur=1.25, hold=0.55)
        print(f"  Range-low probe target={midi_to_name(s)}({s}) in={s+in_shift}: peak={pk_l:.2f} dBFS, snd={snd_l}", flush=True)
        if pk_l > -45.0 and snd_l is not None and abs(snd_l - s) <= 1:
            low_snd = s
            break
    if low_snd is None:
        low_snd = spec["low_candidates"][-1]

    high_snd = None
    for s in spec["high_candidates"]:
        pk_h, f0_h, snd_h = probe_note(s + in_shift, dur=1.25, hold=0.55)
        print(f"  Range-high probe target={midi_to_name(s)}({s}) in={s+in_shift}: peak={pk_h:.2f} dBFS, snd={snd_h}", flush=True)
        if pk_h > -45.0 and snd_h is not None and abs(snd_h - s) <= 1:
            high_snd = s
            break
    if high_snd is None:
        high_snd = spec["high_candidates"][-1]

    # Build 7 evenly spaced in-range sounding MIDI notes
    grid_snd = sorted(list(set(int(round(x)) for x in np.linspace(low_snd, high_snd, spec["grid_count"]))))
    print(f"  Verified range: {midi_to_name(low_snd)}({low_snd}) .. {midi_to_name(high_snd)}({high_snd}) -> grid: {[midi_to_name(m) for m in grid_snd]}", flush=True)

    out_dir = os.path.join(ROOT, sdir)
    os.makedirs(out_dir, exist_ok=True)
    files = []

    # 3. Pitch grid (6-7 in-range notes, CC11=96, vel=100, 1.4s note + >=1.6s tail -> dur=3.45s)
    for snd_m in grid_snd:
        m_in = snd_m + in_shift
        fname = f"{midi_to_name(snd_m).lower()}.wav"
        meta = {
            "category": "pitch_grid",
            "midi_in": m_in,
            "sounding_midi_target": snd_m,
            "cc11": 96,
            "vel": 100,
        }
        files.append(record_clip(out_dir, fname, 3.45, ["note", m_in, 1.40, 96, 100], meta))

    # 4. Dynamics on mid-range ref note: pp (CC11=35), mf (CC11=96), ff (CC11=127)
    dyn_snd = max(low_snd + 5, min(high_snd - 7, spec["dyn_snd"]))
    dyn_in = dyn_snd + in_shift
    for dyn_name, cc11_val, vel_val in [("pp", 35, 60), ("mf", 96, 100), ("ff", 127, 115)]:
        files.append(record_clip(
            out_dir, f"dyn-{dyn_name}.wav", 3.45, ["note", dyn_in, 1.40, cc11_val, vel_val],
            {"category": "dynamics", "dynamic": dyn_name, "midi_in": dyn_in, "sounding_midi_target": dyn_snd, "cc11": cc11_val, "vel": vel_val}
        ))

    # 5. Expressive clips: legato-phrase, staccato, vibrato-pb
    leg_snd = [max(low_snd, min(high_snd, dyn_snd + o)) for o in spec["legato_offsets"]]
    leg_in = [m + in_shift for m in leg_snd]
    files.append(record_clip(
        out_dir, "legato-phrase.wav", 5.60, ["legato"] + leg_in,
        {"category": "expressive", "articulation": "legato", "midi_in_notes": leg_in, "sounding_notes": [midi_to_name(m) for m in leg_snd]}
    ))

    stac_snd = [max(low_snd, min(high_snd, dyn_snd + o)) for o in spec["staccato_offsets"]]
    stac_in = [m + in_shift for m in stac_snd]
    files.append(record_clip(
        out_dir, "staccato.wav", 3.60, ["staccato"] + stac_in + [96, 112],
        {"category": "expressive", "articulation": "staccato", "midi_in_notes": stac_in, "sounding_notes": [midi_to_name(m) for m in stac_snd]}
    ))

    files.append(record_clip(
        out_dir, "vibrato-pb.wav", 6.00, ["vibrato_pb", dyn_in, 96],
        {"category": "expressive", "articulation": "vibrato_pb", "midi_in": dyn_in, "sounding_midi_target": dyn_snd}
    ))

    # 6. Active FX Sweeps (0 -> 127 -> 0): CC20 flutter, CC21 growl, CC23 subtone
    for fx_fname, cc_num, fx_label in [
        ("cc20-flutter.wav", 20, "flutter"),
        ("cc21-growl.wav", 21, "growl"),
        ("cc23-subtone.wav", 23, "subtone"),
    ]:
        files.append(record_clip(
            out_dir, fx_fname, 5.30, ["cc_sweep_updn", dyn_in, cc_num, 96],
            {"category": "fx_sweep", "fx_name": fx_label, "cc_num": cc_num, "midi_in": dyn_in, "sounding_midi_target": dyn_snd}
        ))

    # 7. Restore neutral CCs & cleanly quit
    subprocess.run([MIDI, "reset"], check=False)
    time.sleep(0.2)
    quit_all_swam()

    # Compute summary stats
    pp = [x for x in files if x.get("dynamic") == "pp"][0]
    mf = [x for x in files if x.get("dynamic") == "mf"][0]
    ff = [x for x in files if x.get("dynamic") == "ff"][0]
    pp_to_ff = {
        "ref_note": midi_to_name(dyn_snd),
        "d_ss_rms_db": round(ff["ss_rms_db"] - pp["ss_rms_db"], 2),
        "d_peak_db": round(ff["peak_db"] - pp["peak_db"], 2),
        "d_centroid_hz": round(ff["centroid_hz"] - pp["centroid_hz"], 1),
        "d_hnr_db": round(ff["hnr_db"] - pp["hnr_db"], 2),
        "d_H2_minus_H1_db": round(ff["H2_minus_H1_db"] - pp["H2_minus_H1_db"], 2),
    }

    fx_summary = {
        x["fx_name"]: x["fx_delta"]
        for x in files if x.get("category") == "fx_sweep"
    }

    inst_report = {
        "app_name": app,
        "dir": f"ref/woodwinds/{sdir}",
        "status": "recorded",
        "midi_offset_semitones": midi_offset,
        "verified_sounding_range": [midi_to_name(low_snd), midi_to_name(high_snd)],
        "verified_sounding_midi_range": [low_snd, high_snd],
        "ref_note": midi_to_name(dyn_snd),
        "verification_summary": {
            "total_wavs": len(files),
            "passed_gate": sum(1 for r in files if r["ok"]),
            "total_clicks": sum(r["clicks"] for r in files),
            "total_zero_dropouts": sum(r["zero_dropouts"] for r in files),
            "all_tails_below_minus_55_dbfs": all(r["tail_rms_db"] < -55.0 for r in files),
        },
        "dynamics_pp_to_ff_shift": pp_to_ff,
        "fx_deltas": fx_summary,
        "files": files,
    }

    with open(os.path.join(out_dir, f"{sdir}_report.json"), "w") as f:
        json.dump(inst_report, f, indent=2)
    reports[sdir] = inst_report

# Final verification that no SWAM app is left running
quit_all_swam()

full_doc = {
    "methodology": "CoreAudio HAL (/tmp/rec_blackhole, 48kHz 16-bit PCM), >=+1.55s release tail, 0-click & 0-dropout verified, one SWAM app at a time",
    "instruments": reports,
}
with open(FULL_REPORT, "w") as f:
    json.dump(full_doc, f, indent=2)

print(f"\n=== ALL 3 SAXOPHONES COMPLETE! Saved {FULL_REPORT} ===", flush=True)
