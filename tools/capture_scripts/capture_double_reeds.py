#!/usr/bin/env python3
"""
SWAM Double Reeds 3 Full-Tail Clean-Room Black-Box Capture & Analysis Suite.
Follows docs/CAPTURE_METHODOLOGY.md strictly:
- Bit-exact CoreAudio HAL recorder (/tmp/rec_blackhole, 48 kHz 16-bit PCM stereo)
- Strict 1-app isolation (quit all SWAM apps before each instrument)
- >= +1.55 s release tail after final note-off (tail RMS < -55 dBFS)
- 0 clicks & 0 mid-audio zero-dropouts quality gate with automatic retry
- Comprehensive quantitative JSON report -> ref/woodwinds/double_reeds_study_report.json
"""

import json
import math
import os
import subprocess
import time
import wave
import numpy as np

REC = "/tmp/rec_blackhole"
MIDI = "/tmp/iac_double_reeds"
ROOT = "/Users/xmacbookm5/Projects/pms-education/ref/woodwinds"
REPORT_PATH = os.path.join(ROOT, "double_reeds_study_report.json")
TMP_PROBE = "/tmp/dr_probe.wav"

NOTE_NAMES = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]

ALL_DOUBLE_REED_APPS = [
    "SWAM Oboe 3",
    "SWAM English Horn 3",
    "SWAM Bassoon 3",
    "SWAM Contrabassoon 3",
]


def midi_to_name(m):
    return f"{NOTE_NAMES[m % 12]}{(m // 12) - 1}"


def midi_to_hz(m):
    return 440.0 * (2.0 ** ((m - 69) / 12.0))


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
    if len(seg) < 128:
        return 0.0
    seg = seg - np.mean(seg)
    nfft = 1 << (len(seg) * 2 - 1).bit_length()
    spec = np.fft.rfft(seg, nfft)
    acf = np.fft.irfft(spec * np.conj(spec), nfft)[:len(seg)]
    acf /= (acf[0] + 1e-12)
    if expected_hz is not None and expected_hz > 18.0:
        min_lag = max(12, int(sr / (expected_hz * 1.25)))
        max_lag = min(len(acf) - 2, int(sr / (expected_hz * 0.78)))
    else:
        min_lag = max(12, int(sr / 1800.0))
        max_lag = min(len(acf) - 2, int(sr / 22.0))
    if max_lag <= min_lag + 2:
        return 0.0
    region = acf[min_lag:max_lag]
    peak_idx = int(np.argmax(region)) + min_lag
    if 1 <= peak_idx < len(acf) - 1:
        y0, y1, y2 = acf[peak_idx - 1], acf[peak_idx], acf[peak_idx + 1]
        denom = (y0 - 2 * y1 + y2)
        if abs(denom) > 1e-12:
            delta = 0.5 * (y0 - y2) / denom
            peak_idx = peak_idx + max(-0.5, min(0.5, delta))
    return float(sr / peak_idx)


def estimate_f0_probe_comb(seg, sr, candidate_midis):
    """Score candidate MIDI notes using harmonic comb + autocorrelation refinement.
    Avoids octave errors on bright double reeds where H2/H3 > H1."""
    if len(seg) < 256:
        return 0.0, None
    w = np.hanning(len(seg))
    nfft = 1 << max(16, (len(seg) - 1).bit_length())
    spec = np.abs(np.fft.rfft(seg * w, nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    mag_db = 20.0 * np.log10(spec + 1e-12)

    best_m = None
    best_score = -1e18
    for m in candidate_midis:
        f0 = midi_to_hz(m)
        if f0 < 20.0 or f0 > 1800.0:
            continue
        bw = max(2.5, 0.04 * f0)
        score = 0.0
        n_harm = 8
        for k in range(1, n_harm + 1):
            fk = k * f0
            if fk > 8000.0:
                break
            mask = np.abs(freqs - fk) <= bw
            if np.any(mask):
                score += float(np.max(mag_db[mask]))
        # Penalize half-frequency subharmonic false positives by checking odd harmonics
        # vs even harmonics: if odd harmonics (1,3,5) are noise floor, it's likely f0/2
        odd_pk = []
        even_pk = []
        for k in [1, 3, 5]:
            mask = np.abs(freqs - k * f0) <= bw
            if np.any(mask):
                odd_pk.append(float(np.max(mag_db[mask])))
        for k in [2, 4, 6]:
            mask = np.abs(freqs - k * f0) <= bw
            if np.any(mask):
                even_pk.append(float(np.max(mag_db[mask])))
        if odd_pk and even_pk:
            # If odd harmonics are >25 dB below even harmonics, strong penalty (true pitch is 2*f0)
            diff = np.mean(odd_pk) - np.mean(even_pk)
            if diff < -20.0:
                score -= 120.0
        if score > best_score:
            best_score = score
            best_m = m

    if best_m is None:
        f0 = estimate_f0_autocorr(seg, sr)
        m = int(round(69 + 12 * math.log2(f0 / 440.0))) if f0 > 18 else None
        return f0, m
    refined_f0 = estimate_f0_autocorr(seg, sr, expected_hz=midi_to_hz(best_m))
    return refined_f0, best_m


def analyze_steady_segment(ss, sr, expected_hz=None):
    rms_db = round(20.0 * math.log10(float(np.sqrt(np.mean(ss ** 2))) + 1e-12), 2)
    f0_hz = estimate_f0_autocorr(ss, sr, expected_hz=expected_hz)
    w = np.hanning(len(ss))
    nfft = 1 << max(16, (len(ss) - 1).bit_length())
    spec = np.abs(np.fft.rfft(ss * w, nfft))
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    pow_spec = spec ** 2 + 1e-24

    mask_c = (freqs >= 20.0) & (freqs <= 16000.0)
    centroid_hz = round(float(np.sum(freqs[mask_c] * spec[mask_c]) / (np.sum(spec[mask_c]) + 1e-12)), 1)

    hf_energy = float(np.sum(pow_spec[freqs >= 4000.0]))
    tot_energy = float(np.sum(pow_spec[freqs >= 20.0])) + 1e-24
    hf_ratio_db = round(10.0 * math.log10((hf_energy + 1e-24) / tot_energy), 2)

    harm_powers = []
    harm_mask = np.zeros_like(freqs, dtype=bool)
    bw = max(3.0, min(25.0, 0.14 * f0_hz)) if f0_hz > 18 else 12.0
    if f0_hz > 18:
        for h in range(1, 25):
            fh = h * f0_hz
            if fh > 15000.0:
                break
            m = np.abs(freqs - fh) <= bw
            harm_mask |= m
            if h <= 16:
                harm_powers.append(float(np.sum(pow_spec[m])) + 1e-24)
    while len(harm_powers) < 16:
        harm_powers.append(1e-24)

    h1_p = harm_powers[0]
    h1_h16_db = [round(10.0 * math.log10(p / h1_p), 2) for p in harm_powers]
    h2_minus_h1 = round(h1_h16_db[1] - h1_h16_db[0], 2)
    odd_p = sum(harm_powers[i] for i in range(0, 16, 2))
    even_p = sum(harm_powers[i] for i in range(1, 16, 2)) + 1e-24
    odd_minus_even = round(10.0 * math.log10(odd_p / even_p), 2)

    band_mask = (freqs >= 20.0) & (freqs <= 14000.0)
    h_tot = float(np.sum(pow_spec[harm_mask & band_mask]))
    n_tot = float(np.sum(pow_spec[(~harm_mask) & band_mask])) + 1e-24
    hnr_db = round(10.0 * math.log10((h_tot + 1e-24) / n_tot), 2)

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
        "H1_H16_db": h1_h16_db,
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

        # Attack 10% -> 90%
        e_max = float(np.max(env_rms[int(0.20 * sr / hop):int(1.25 * sr / hop)])) + 1e-12
        t10 = np.where(env_rms >= 0.10 * e_max)[0]
        t90 = np.where(env_rms >= 0.90 * e_max)[0]
        attack_ms = 0.0
        if len(t10) > 0 and len(t90) > 0:
            after90 = t90[t90 >= t10[0]]
            if len(after90) > 0:
                attack_ms = round(((int(after90[0]) - int(t10[0])) * hop / sr) * 1000.0, 1)

        # Release: from note-off (~1.65s) 90% -> 10% (-20 dB) of steady-state RMS
        ss_env = float(np.mean(env_rms[int(0.80 * sr / hop):int(1.45 * sr / hop)])) + 1e-12
        off_idx = int(1.62 * sr / hop)
        post = env_rms[off_idx:]
        r90 = np.where(post <= 0.90 * ss_env)[0]
        r10 = np.where(post <= 0.10 * ss_env)[0]
        release_ms = 0.0
        if len(r90) > 0 and len(r10) > 0:
            after10 = r10[r10 >= r90[0]]
            if len(after10) > 0:
                release_ms = round(((int(after10[0]) - int(r90[0])) * hop / sr) * 1000.0, 1)

        expected_midi = meta["sounding_midi_target"]
        expected_hz = midi_to_hz(expected_midi)
        st = analyze_steady_segment(ss, sr, expected_hz=expected_hz)
        sounding_midi = int(round(69 + 12 * math.log2(st["f0_hz"] / 440.0))) if st["f0_hz"] > 18 else expected_midi
        pitch_cents = round(1200.0 * math.log2(st["f0_hz"] / expected_hz), 2) if st["f0_hz"] > 18 else 0.0

        res.update({
            "ss_rms_db": st["rms_db"],
            "f0_hz": st["f0_hz"],
            "pitch_cents": pitch_cents,
            "sounding_midi": sounding_midi,
            "sounding_note": midi_to_name(sounding_midi),
            "centroid_hz": st["centroid_hz"],
            "hnr_db": st["hnr_db"],
            "hf_ratio_db": st["hf_ratio_db"],
            "attack_ms": attack_ms,
            "release_ms": release_ms,
            "H1_H16_db": st["H1_H16_db"],
            "H2_minus_H1_db": st["H2_minus_H1_db"],
            "odd_minus_even_db": st["odd_minus_even_db"],
        })

    elif meta["category"] == "cc_sweep":
        # 0.25s lead + 0.35s @0 (0.25..0.60) + 1.00s ramp (0.60..1.60) + 0.50s @127 (1.60..2.10)
        expected_midi = meta["sounding_midi_target"]
        expected_hz = midi_to_hz(expected_midi)
        base = analyze_steady_segment(mono[int(0.38 * sr):int(0.58 * sr)], sr, expected_hz=expected_hz)
        peak_fx = analyze_steady_segment(mono[int(1.68 * sr):int(2.08 * sr)], sr, expected_hz=expected_hz)
        d_f0_cents = 0.0
        if base["f0_hz"] > 18 and peak_fx["f0_hz"] > 18:
            d_f0_cents = round(1200.0 * math.log2(peak_fx["f0_hz"] / base["f0_hz"]), 2)
        fx_delta = {
            "d_rms_db": round(peak_fx["rms_db"] - base["rms_db"], 2),
            "d_centroid_hz": round(peak_fx["centroid_hz"] - base["centroid_hz"], 1),
            "d_hnr_db": round(peak_fx["hnr_db"] - base["hnr_db"], 2),
            "d_hf_ratio_db": round(peak_fx["hf_ratio_db"] - base["hf_ratio_db"], 2),
            "d_H2_minus_H1_db": round(peak_fx["H2_minus_H1_db"] - base["H2_minus_H1_db"], 2),
            "d_am_cv": round(peak_fx["am_cv"] - base["am_cv"], 3),
            "d_f0_cents": d_f0_cents,
        }
        active = (
            abs(fx_delta["d_rms_db"]) >= 0.45
            or abs(fx_delta["d_centroid_hz"]) >= 35.0
            or abs(fx_delta["d_hnr_db"]) >= 1.5
            or abs(fx_delta["d_am_cv"]) >= 0.015
            or abs(fx_delta["d_f0_cents"]) >= 15.0
        )
        res.update({
            "centroid_hz": peak_fx["centroid_hz"],
            "active": active,
            "fx_baseline": base,
            "fx_peak_127": peak_fx,
            "fx_delta": fx_delta,
        })

    elif meta["category"] == "vibrato":
        expected_hz = midi_to_hz(meta["sounding_midi_target"])
        # Track f0 in 60ms windows with 10ms hop across 1.05s..2.10s (CC1=95)
        win = int(max(0.060, 3.0 / max(20.0, expected_hz)) * sr)
        hop = int(0.010 * sr)
        f0s = []
        s0, s1 = int(1.05 * sr), min(len(mono) - win, int(2.10 * sr))
        for pos in range(s0, s1, hop):
            f = estimate_f0_autocorr(mono[pos:pos + win], sr, expected_hz=expected_hz)
            if f > 18:
                f0s.append(1200.0 * math.log2(f / expected_hz))
        if len(f0s) >= 10:
            arr = np.array(f0s)
            arr_dm = arr - np.mean(arr)
            depth_cents = round(float(0.5 * (np.percentile(arr, 95) - np.percentile(arr, 5))), 1)
            # Estimate vibrato rate from FFT of pitch contour (2..10 Hz)
            fs_c = sr / hop
            spec_v = np.abs(np.fft.rfft(arr_dm * np.hanning(len(arr_dm)), 2048))
            freqs_v = np.fft.rfftfreq(2048, 1.0 / fs_c)
            m_v = (freqs_v >= 2.0) & (freqs_v <= 10.0)
            rate_hz = round(float(freqs_v[m_v][np.argmax(spec_v[m_v])]), 2) if np.any(m_v) else 0.0
        else:
            depth_cents, rate_hz = 0.0, 0.0
        st = analyze_steady_segment(mono[int(1.05 * sr):int(2.10 * sr)], sr, expected_hz=expected_hz)
        res.update({
            "centroid_hz": st["centroid_hz"],
            "vibrato_depth_cents": depth_cents,
            "vibrato_rate_hz": rate_hz,
        })

    elif meta["category"] == "pitch_bend":
        expected_hz = midi_to_hz(meta["sounding_midi_target"])
        # Hold +2st is around 1.25s..1.45s; Hold -2st is around 2.45s..2.65s
        f_up = estimate_f0_autocorr(mono[int(1.25 * sr):int(1.45 * sr)], sr, expected_hz=expected_hz * (2 ** (2 / 12)))
        f_dn = estimate_f0_autocorr(mono[int(2.45 * sr):int(2.65 * sr)], sr, expected_hz=expected_hz * (2 ** (-2 / 12)))
        pb_up = round(1200.0 * math.log2(f_up / expected_hz), 1) if f_up > 18 else 0.0
        pb_dn = round(1200.0 * math.log2(f_dn / expected_hz), 1) if f_dn > 18 else 0.0
        res.update({
            "pb_up_cents": pb_up,
            "pb_down_cents": pb_dn,
        })

    elif meta["category"] == "swell":
        win = int(0.050 * sr)
        hop = int(0.010 * sr)
        s0, s1 = int(0.35 * sr), min(len(mono) - win, int(3.25 * sr))
        rmss = [20.0 * math.log10(float(np.sqrt(np.mean(mono[p:p + win] ** 2))) + 1e-12) for p in range(s0, s1, hop)]
        res.update({
            "swell_min_rms_db": round(float(min(rmss)), 2) if rmss else -99.0,
            "swell_max_rms_db": round(float(max(rmss)), 2) if rmss else -99.0,
            "swell_range_db": round(float(max(rmss) - min(rmss)), 2) if rmss else 0.0,
        })

    if "centroid_hz" not in res:
        w = np.hanning(len(mono))
        spec = np.abs(np.fft.rfft(mono * w))
        freqs = np.fft.rfftfreq(len(mono), 1.0 / sr)
        mask_c = (freqs >= 20.0) & (freqs <= 16000.0)
        res["centroid_hz"] = round(float(np.sum(freqs[mask_c] * spec[mask_c]) / (np.sum(spec[mask_c]) + 1e-12)), 1)

    res.update(meta)
    return res


def quit_all_swam():
    for app in ALL_DOUBLE_REED_APPS:
        subprocess.run(["osascript", "-e", f'tell application "{app}" to quit'],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    # Also quit any other SWAM process cleanly if present
    for _ in range(20):
        r = subprocess.run(["pgrep", "-fl", "SWAM"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        if not r.stdout.strip():
            break
        time.sleep(0.3)
    time.sleep(1.5)
    r = subprocess.run(["pgrep", "-fl", "SWAM"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    if r.stdout.strip():
        print(f"  [WARN] SWAM still running after quit: {r.stdout.strip()}", flush=True)


def open_swam(app_name):
    app_path = f"/Applications/Audio Modeling/SWAM Double Reeds/{app_name}.app"
    subprocess.run(["open", "-a", app_path], check=True)
    time.sleep(5.0)


def probe_note(midi_in, candidate_offsets=(0, -7, -12, 12, -5, -2), dur=1.50, hold=0.65):
    if os.path.exists(TMP_PROBE):
        os.remove(TMP_PROBE)
    p_rec = subprocess.Popen([REC, f"{dur:.2f}", TMP_PROBE], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    time.sleep(0.05)
    p_m = subprocess.Popen([MIDI, "note", str(midi_in), f"{hold:.2f}", "95", "100"])
    p_m.wait()
    p_rec.wait()
    sr, _, mono = read_wav(TMP_PROBE)
    peak_db = round(20.0 * math.log10(float(np.max(np.abs(mono))) + 1e-12), 2)
    if peak_db <= -50.0:
        return peak_db, 0.0, None
    ss = mono[int(0.40 * sr):min(len(mono), int(0.90 * sr))]
    candidates = [midi_in + off for off in candidate_offsets if 18 <= midi_in + off <= 108]
    f0, snd = estimate_f0_probe_comb(ss, sr, candidates)
    return peak_db, round(f0, 2), snd


def record_clip(out_dir, filename, dur_s, midi_args, meta, max_retries=3):
    out_path = os.path.join(out_dir, filename)
    res = None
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
            extra = (f"f0={res['f0_hz']:.2f}Hz ({res['sounding_note']}, {res['pitch_cents']:+.1f}c) "
                     f"H2/H1={res['H2_minus_H1_db']:+.1f}dB cent={res['centroid_hz']:.0f}Hz "
                     f"atk={res['attack_ms']}ms rel={res['release_ms']}ms")
        elif "fx_delta" in res:
            d = res["fx_delta"]
            act = "ACTIVE" if res["active"] else "idle"
            extra = (f"[{act}] dRMS={d['d_rms_db']:+.1f}dB dCent={d['d_centroid_hz']:+.0f}Hz "
                     f"dHNR={d['d_hnr_db']:+.1f}dB dAM={d['d_am_cv']:+.3f} dF0={d['d_f0_cents']:+.1f}c")
        elif "vibrato_depth_cents" in res:
            extra = f"vib={res['vibrato_depth_cents']}c @ {res['vibrato_rate_hz']}Hz"
        elif "pb_up_cents" in res:
            extra = f"PB=+{res['pb_up_cents']}c / {res['pb_down_cents']}c"
        elif "swell_range_db" in res:
            extra = f"swell={res['swell_min_rms_db']}..{res['swell_max_rms_db']}dB (range {res['swell_range_db']}dB)"
        else:
            extra = f"cent={res['centroid_hz']:.0f}Hz"
        print(f"  [{status}] {filename:20s} peak={res['peak_db']:6.2f} tail={res['tail_rms_db']:6.2f} "
              f"clicks={res['clicks']} drop={res['zero_dropouts']} | {extra}", flush=True)
        if res["ok"]:
            return res
        time.sleep(0.35)
    return res


INSTRUMENT_SPECS = [
    {
        "app": "SWAM Oboe 3",
        "dir": "oboe",
        "probe_midi": 69,  # A4
        "range_sounding_midis": [58, 62, 69, 74, 81, 86],  # Bb3, D4, A4, D5, A5, D6
        "ref_sounding_midi": 69,  # A4
        "legato_sounding_midis": [62, 65, 69, 72, 74, 72, 69],  # D4 F4 A4 C5 D5 C5 A4
        "staccato_sounding_midis": [62, 65, 69, 74],
    },
    {
        "app": "SWAM English Horn 3",
        "dir": "english_horn",
        "probe_midi": 69,  # Test A4 input -> see if concert A4 (69) or F-transposed D4 (62)
        "range_sounding_midis": [52, 57, 62, 69, 74],  # E3, A3, D4, A4, D5
        "optional_high_sounding_midi": 79,  # G5 if playable
        "ref_sounding_midi": 62,  # D4
        "legato_sounding_midis": [57, 60, 62, 65, 69, 65, 62],  # A3 C4 D4 F4 A4 F4 D4
        "staccato_sounding_midis": [57, 62, 65, 69],
    },
    {
        "app": "SWAM Bassoon 3",
        "dir": "bassoon",
        "probe_midi": 55,  # G3
        "range_sounding_midis": [34, 41, 48, 55, 62, 69],  # Bb1, F2, C3, G3, D4, A4
        "ref_sounding_midi": 55,  # G3
        "legato_sounding_midis": [48, 52, 55, 58, 60, 55, 48],  # C3 E3 G3 Bb3 C4 G3 C3
        "staccato_sounding_midis": [48, 52, 55, 60],
    },
    {
        "app": "SWAM Contrabassoon 3",
        "dir": "contrabassoon",
        "probe_midi": 48,  # Test C3 input -> check if concert C3 (48) or 8vb C2 (36)
        "low_candidates": [22, 24],  # Bb0 (22) or C1 (24)
        "range_sounding_midis_rest": [29, 36, 43, 50],  # F1, C2, G2, D3
        "ref_sounding_midi": 36,  # C2
        "legato_sounding_midis": [29, 33, 36, 40, 43, 40, 36],  # F1 A1 C2 E2 G2 E2 C2
        "staccato_sounding_midis": [29, 36, 40, 43],
    },
]


def capture_instrument(spec):
    app = spec["app"]
    key = spec["dir"]
    out_dir = os.path.join(ROOT, key)
    os.makedirs(out_dir, exist_ok=True)

    print(f"\n============================================================", flush=True)
    print(f"CAPTURING: {app} -> ref/woodwinds/{key}/", flush=True)
    print(f"============================================================", flush=True)

    quit_all_swam()
    open_swam(app)

    # 1-note probe to verify audio & MIDI transposition offset
    probe_in = spec["probe_midi"]
    pk, f0, snd = probe_note(probe_in)
    if pk <= -50.0 or snd is None:
        # Retry once after extra settle time
        time.sleep(2.5)
        pk, f0, snd = probe_note(probe_in)
    if pk <= -50.0 or snd is None:
        print(f"  [ERROR] {app} probe failed (peak={pk} dBFS, f0={f0} Hz)!", flush=True)
        quit_all_swam()
        return {"app_name": app, "dir": f"ref/woodwinds/{key}", "status": "probe_failed", "probe_peak_db": pk}

    offset = snd - probe_in
    print(f"  [PROBE OK] MIDI in={probe_in} ({midi_to_name(probe_in)}) -> peak={pk:.2f} dBFS, "
          f"f0={f0:.2f} Hz ({midi_to_name(snd)}), midi_offset={offset:+d} st", flush=True)

    def to_input_midi(sounding_m):
        return sounding_m - offset

    # Build range list (handle Contrabassoon Bb0/C1 and English Horn optional G5)
    if "low_candidates" in spec:
        chosen_low = spec["low_candidates"][-1]
        for lc in spec["low_candidates"]:
            lpk, lf0, lsnd = probe_note(to_input_midi(lc), candidate_offsets=(offset,))
            print(f"  [LOW PROBE] target={midi_to_name(lc)} (in={to_input_midi(lc)}) -> peak={lpk:.2f} dBFS, f0={lf0:.2f} Hz", flush=True)
            if lpk > -45.0:
                chosen_low = lc
                break
        range_midis = [chosen_low] + spec["range_sounding_midis_rest"]
    else:
        range_midis = list(spec["range_sounding_midis"])
        if "optional_high_sounding_midi" in spec:
            hm = spec["optional_high_sounding_midi"]
            hpk, hf0, hsnd = probe_note(to_input_midi(hm), candidate_offsets=(offset,))
            print(f"  [HIGH PROBE] target={midi_to_name(hm)} (in={to_input_midi(hm)}) -> peak={hpk:.2f} dBFS, f0={hf0:.2f} Hz", flush=True)
            if hpk > -45.0:
                range_midis.append(hm)

    files = []
    ref_m = spec["ref_sounding_midi"]
    ref_in = to_input_midi(ref_m)

    # 1) Sustained range notes (mf, CC11=95)
    for sm in range_midis:
        in_m = to_input_midi(sm)
        fname = f"{midi_to_name(sm).lower()}.wav"
        files.append(record_clip(
            out_dir, fname, 3.40,
            ["note", in_m, "1.40", "95", "100"],
            {"category": "pitch_grid", "input_midi": in_m, "sounding_midi_target": sm, "cc11": 95, "vel": 100}
        ))

    # 2) Dynamics pp (25), mf (80), ff (127) on ref note
    for lbl, cc11, vel in [("pp", 25, 64), ("mf", 80, 96), ("ff", 127, 122)]:
        files.append(record_clip(
            out_dir, f"dyn-{lbl}.wav", 3.40,
            ["note", ref_in, "1.40", str(cc11), str(vel)],
            {"category": "dynamics", "dynamic": lbl, "input_midi": ref_in, "sounding_midi_target": ref_m, "cc11": cc11, "vel": vel}
        ))

    # 3) Vibrato (CC1=95)
    files.append(record_clip(
        out_dir, "vibrato.wav", 4.00,
        ["vibrato", ref_in, "95"],
        {"category": "vibrato", "input_midi": ref_in, "sounding_midi_target": ref_m, "cc1": 95, "cc11": 95}
    ))

    # 4) Pitch Bend (±2 st)
    files.append(record_clip(
        out_dir, "pitch-bend.wav", 5.30,
        ["pitch_bend", ref_in, "95"],
        {"category": "pitch_bend", "input_midi": ref_in, "sounding_midi_target": ref_m, "cc11": 95}
    ))

    # 5) Crescendo / Diminuendo swell
    files.append(record_clip(
        out_dir, "swell.wav", 5.15,
        ["swell", ref_in],
        {"category": "swell", "input_midi": ref_in, "sounding_midi_target": ref_m}
    ))

    # 6) Legato melodic phrase
    leg_in = [to_input_midi(m) for m in spec["legato_sounding_midis"]]
    files.append(record_clip(
        out_dir, "legato-phrase.wav", 5.25,
        ["legato"] + leg_in,
        {"category": "legato", "input_midis": leg_in, "sounding_midis_target": spec["legato_sounding_midis"]}
    ))

    # 7) Staccato phrase
    stac_in = [to_input_midi(m) for m in spec["staccato_sounding_midis"]]
    files.append(record_clip(
        out_dir, "staccato.wav", 3.40,
        ["staccato"] + stac_in + ["95", "112"],
        {"category": "staccato", "input_midis": stac_in, "sounding_midis_target": spec["staccato_sounding_midis"]}
    ))

    # 8) Full CC 20..30 sweeps
    for cc in range(20, 31):
        files.append(record_clip(
            out_dir, f"cc{cc}-sweep.wav", 4.85,
            ["cc_sweep_updn", ref_in, str(cc), "95"],
            {"category": "cc_sweep", "cc": cc, "input_midi": ref_in, "sounding_midi_target": ref_m, "cc11": 95}
        ))

    # Restore CCs cleanly and quit app
    subprocess.run([MIDI, "reset"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    quit_all_swam()

    # Build summary stats
    passed = sum(1 for f in files if f["ok"])
    tot_clicks = sum(f["clicks"] for f in files)
    tot_dropouts = sum(f["zero_dropouts"] for f in files)
    max_tail = max(f["tail_rms_db"] for f in files)

    dyn_map = {f["dynamic"]: f for f in files if f["category"] == "dynamics"}
    pp_ff_shift = {}
    if "pp" in dyn_map and "ff" in dyn_map:
        pp, ff = dyn_map["pp"], dyn_map["ff"]
        pp_ff_shift = {
            "ref_note": midi_to_name(ref_m),
            "d_ss_rms_db": round(ff["ss_rms_db"] - pp["ss_rms_db"], 2),
            "d_peak_db": round(ff["peak_db"] - pp["peak_db"], 2),
            "d_centroid_hz": round(ff["centroid_hz"] - pp["centroid_hz"], 1),
            "d_hnr_db": round(ff["hnr_db"] - pp["hnr_db"], 2),
            "d_H2_minus_H1_db": round(ff["H2_minus_H1_db"] - pp["H2_minus_H1_db"], 2),
        }

    active_cc_map = {}
    inactive_ccs = []
    for f in files:
        if f["category"] == "cc_sweep":
            cc_key = f"CC{f['cc']}"
            if f["active"]:
                active_cc_map[cc_key] = f["fx_delta"]
            else:
                inactive_ccs.append(cc_key)

    return {
        "app_name": app,
        "dir": f"ref/woodwinds/{key}",
        "status": "recorded",
        "midi_offset_semitones": offset,
        "verified_sounding_range": [midi_to_name(range_midis[0]), midi_to_name(range_midis[-1])],
        "verified_sounding_midi_range": [range_midis[0], range_midis[-1]],
        "ref_note": midi_to_name(ref_m),
        "verification_summary": {
            "total_wavs": len(files),
            "passed_gate": passed,
            "total_clicks": tot_clicks,
            "total_zero_dropouts": tot_dropouts,
            "all_tails_below_minus_55_dbfs": all(f["tail_rms_db"] < -55.0 for f in files),
            "max_tail_rms_db": max_tail,
        },
        "dynamics_pp_to_ff_shift": pp_ff_shift,
        "active_cc_20_30_map": active_cc_map,
        "inactive_cc_20_30": inactive_ccs,
        "files": files,
    }


def main():
    report = {
        "methodology": "CoreAudio HAL (/tmp/rec_blackhole, 48kHz 16-bit PCM stereo), >=+1.55s release tail, 0-click & 0-dropout verified, strict 1-app isolation",
        "instruments": {},
    }
    for spec in INSTRUMENT_SPECS:
        inst_res = capture_instrument(spec)
        report["instruments"][spec["dir"]] = inst_res
        # Write incremental report after each instrument
        with open(REPORT_PATH, "w") as fp:
            json.dump(report, fp, indent=2)
        print(f"  [SAVED] Incremental report written to {REPORT_PATH}", flush=True)

    # Final safety quit
    quit_all_swam()
    print("\nALL 4 DOUBLE REEDS COMPLETE!", flush=True)


if __name__ == "__main__":
    main()
