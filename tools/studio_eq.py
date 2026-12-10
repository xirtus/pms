#!/usr/bin/env python3
"""Studio EQ, Spectral Peak/Formant, Single-Cycle Wavetable & New-Instrument Onboarding Analyzer.

Usage:
  studio_eq.py peaks   ID|FAMILY ...      Compare ref vs PMS across 7 Studio EQ bands, top resonant
                                          formant peaks (Hz, dB, Q), inharmonicity B, HNR, and
                                          single-cycle wavetable phase/harmonic fingerprint.
  studio_eq.py onboard WAV_DIR [--name ID] [--out JSON]
                                          Profile any brand-new folder of reference WAVs (e.g.
                                          accordions, bongos, congas, marimba) into a complete
                                          zero-guesswork acoustic blueprint + Rust BodyMode/EQ scaffold.
"""
import glob
import json
import os
import sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "bench"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

FS = 48_000

# Standard studio mixing/mastering EQ bands
STUDIO_BANDS = [
    ("Sub",        20.0,    60.0),
    ("Warmth",     60.0,   200.0),
    ("Mud/LowMid", 200.0,  500.0),
    ("Body/Mid",   500.0, 1500.0),
    ("Presence",  1500.0, 4000.0),
    ("Brilliance", 4000.0, 8000.0),
    ("Air",       8000.0, 16000.0),
]


def load_wav_stereo(path):
    """Load 16/24/32-bit PCM or float WAV to (N, 2) float64 in [-1, 1]."""
    import wave, struct
    with wave.open(path, "rb") as w:
        ch = w.getnchannels()
        sw = w.getsampwidth()
        sr = w.getframerate()
        n = w.getnframes()
        raw = w.readframes(n)
    if sw == 2:
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    elif sw == 4:
        x = np.frombuffer(raw, dtype=np.int32).astype(np.float64) / 2147483648.0
    elif sw == 3:
        b = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 3)
        v = (b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16))
        v = np.where(v >= 0x800000, v - 0x1000000, v)
        x = v.astype(np.float64) / 8388608.0
    else:
        raise ValueError(f"Unsupported sample width {sw} in {path}")
    x = x.reshape(-1, ch)
    if ch == 1:
        x = np.column_stack([x[:, 0], x[:, 0]])
    elif ch > 2:
        x = x[:, :2]
    return x, sr


def studio_eq_profile(x, sr=FS):
    """Return relative energy (dB vs total) in the 7 studio EQ bands."""
    mono = 0.5 * (x[:, 0] + x[:, 1])
    n = len(mono)
    if n < 1024:
        return {name: -120.0 for name, _, _ in STUDIO_BANDS}
    win = np.hanning(n)
    spec = np.abs(np.fft.rfft(mono * win)) ** 2
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    tot = spec[(freqs >= 20.0) & (freqs <= 18000.0)].sum() + 1e-18
    out = {}
    for name, lo, hi in STUDIO_BANDS:
        e = spec[(freqs >= lo) & (freqs < hi)].sum()
        out[name] = round(float(10.0 * np.log10(e / tot + 1e-12)), 2)
    return out


def extract_resonant_peaks(x, sr=FS, max_peaks=10, min_freq=65.0, max_freq=10000.0):
    """Extract stationary spectral envelope peaks (formants / body / shell modes) with Hz, dB, Q."""
    mono = 0.5 * (x[:, 0] + x[:, 1])
    nfft = 8192
    hop = 2048
    if len(mono) < nfft:
        mono = np.pad(mono, (0, nfft - len(mono)))
    frames = np.lib.stride_tricks.sliding_window_view(mono, nfft)[::hop]
    win = np.hanning(nfft)
    psd = np.mean(np.abs(np.fft.rfft(frames * win, axis=1)) ** 2, axis=0)
    freqs = np.fft.rfftfreq(nfft, 1.0 / sr)
    db = 10.0 * np.log10(psd + 1e-18)

    # Smooth on a log-frequency grid (1/12-octave Gaussian) to separate resonant formants from comb ripple
    log_f = np.log2(np.maximum(freqs, 1.0))
    grid = np.linspace(np.log2(min_freq), np.log2(max_freq), 900)
    db_grid = np.interp(grid, log_f[1:], db[1:])
    sigma_bins = 2.5  # ~1/30 octave smoothing
    k = np.arange(-12, 13)
    kern = np.exp(-0.5 * (k / sigma_bins) ** 2)
    kern /= kern.sum()
    env = np.convolve(db_grid, kern, mode="same")

    # Local prominence vs wide trend (~1 octave)
    k_wide = np.arange(-60, 61)
    kern_wide = np.exp(-0.5 * (k_wide / 24.0) ** 2)
    kern_wide /= kern_wide.sum()
    trend = np.convolve(env, kern_wide, mode="same")
    prom = env - trend

    # Pick peaks
    peaks = []
    for idx in range(2, len(env) - 2):
        if env[idx] > env[idx - 1] and env[idx] >= env[idx + 1] and prom[idx] > 1.8:
            # Parabolic refinement
            a, b, c = env[idx - 1], env[idx], env[idx + 1]
            denom = a - 2.0 * b + c
            delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
            f_pk = 2.0 ** (grid[idx] + delta * (grid[1] - grid[0]))
            # Estimate -3 dB bandwidth for Q
            target = b - 3.0
            lo_i = idx
            while lo_i > 0 and env[lo_i] > target:
                lo_i -= 1
            hi_i = idx
            while hi_i < len(env) - 1 and env[hi_i] > target:
                hi_i += 1
            bw = max(2.0 ** grid[hi_i] - 2.0 ** grid[lo_i], f_pk * 0.02)
            q = float(np.clip(f_pk / bw, 0.7, 45.0))
            peaks.append({
                "freq_hz": round(float(f_pk), 1),
                "prominence_db": round(float(prom[idx]), 2),
                "level_db": round(float(b - env.max()), 2),
                "q": round(q, 2),
            })

    # De-duplicate peaks within 8% frequency spacing, keeping strongest prominence
    peaks.sort(key=lambda p: p["prominence_db"], reverse=True)
    kept = []
    for p in peaks:
        if all(abs(p["freq_hz"] - q["freq_hz"]) / max(p["freq_hz"], 1.0) > 0.08 for q in kept):
            kept.append(p)
        if len(kept) >= max_peaks:
            break
    kept.sort(key=lambda p: p["freq_hz"])
    return kept


def estimate_f0_autocorr(mono, sr=FS, fmin=30.0, fmax=2200.0):
    """Estimate fundamental pitch (Hz) and periodicity clarity (0..1)."""
    n = min(len(mono), int(0.35 * sr))
    if n < 2048:
        return None, 0.0
    seg = mono[:n] - np.mean(mono[:n])
    rms = np.sqrt(np.mean(seg ** 2))
    if rms < 1e-4:
        return None, 0.0
    fft_n = 1 << (2 * n - 1).bit_length()
    F = np.fft.rfft(seg, fft_n)
    ac = np.fft.irfft(F * np.conj(F), fft_n)[:n]
    ac /= (ac[0] + 1e-18)
    lo = max(1, int(sr / fmax))
    hi = min(n - 2, int(sr / fmin))
    if hi <= lo:
        return None, 0.0
    sub = ac[lo:hi]
    idx = int(np.argmax(sub)) + lo
    clarity = float(ac[idx])
    if clarity < 0.35:
        return None, clarity
    # Parabolic interpolation
    a, b, c = ac[idx - 1], ac[idx], ac[idx + 1]
    denom = a - 2.0 * b + c
    delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
    f0 = sr / (idx + delta)
    return float(f0), clarity


def wavetable_and_inharmonicity(x, f0, sr=FS, n_harm=20):
    """Extract single-cycle harmonic amplitudes (dB), relative phases (rad), HNR (dB), and B."""
    mono = 0.5 * (x[:, 0] + x[:, 1])
    if len(mono) < 4096 or f0 is None or f0 < 25.0:
        return None
    # Use steady-state middle slice
    s = len(mono) // 4
    e = min(len(mono), s + 16384)
    seg = mono[s:e]
    n = len(seg)
    win = np.hanning(n)
    spec = np.fft.rfft(seg * win)
    mag = np.abs(spec)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    df = freqs[1] - freqs[0]

    harm_db = []
    harm_phase = []
    measured_f = []
    harm_power = 0.0
    for k in range(1, n_harm + 1):
        fk = k * f0
        if fk >= sr * 0.45:
            break
        lo = max(1, int((fk * 0.96) / df))
        hi = min(len(mag) - 2, int((fk * 1.04) / df) + 1)
        if hi <= lo:
            break
        pk = lo + int(np.argmax(mag[lo:hi]))
        a, b, c = mag[pk - 1], mag[pk], mag[pk + 1]
        denom = a - 2.0 * b + c
        delta = 0.5 * (a - c) / denom if abs(denom) > 1e-12 else 0.0
        f_exact = (pk + delta) * df
        harm_power += float(b * b)
        harm_db.append(round(float(20.0 * np.log10(b + 1e-12)), 2))
        harm_phase.append(round(float(np.angle(spec[pk])), 3))
        if k <= 12 and b > mag.max() * 0.01:
            measured_f.append((k, f_exact))

    if not harm_db:
        return None
    ref_db = harm_db[0]
    harm_db = [round(v - ref_db, 2) for v in harm_db]
    # Unwrap relative phase against fundamental phase
    p0 = harm_phase[0]
    harm_phase = [round(float((p - (k + 1) * p0 + np.pi) % (2 * np.pi) - np.pi), 3) for k, p in enumerate(harm_phase)]

    # Fit inharmonicity B from (f_k / (k * f0))^2 = 1 + B * k^2
    B_coeff = 0.0
    if len(measured_f) >= 4:
        ks = np.array([k for k, _ in measured_f], dtype=np.float64)
        ys = np.array([(fk / (k * f0)) ** 2 - 1.0 for k, fk in measured_f], dtype=np.float64)
        denom = float(np.sum(ks ** 4))
        if denom > 0:
            B_coeff = float(max(0.0, np.sum((ks ** 2) * ys) / denom))

    tot_power = float(np.sum(mag ** 2)) + 1e-18
    noise_power = max(tot_power - harm_power * 2.5, 1e-18)
    hnr_db = round(float(10.0 * np.log10(harm_power / noise_power + 1e-12)), 2)

    return {
        "f0_hz": round(f0, 2),
        "inharmonicity_B": round(B_coeff, 8),
        "hnr_db": hnr_db,
        "harm_db": harm_db,
        "harm_phase_rad": harm_phase,
    }


def attack_and_rt60(x, sr=FS):
    """Measure attack rise time (10%->90% in ms), broadband RT60 (s), and stereo correlation."""
    mono = 0.5 * (x[:, 0] + x[:, 1])
    win = max(1, int(0.004 * sr))
    env = np.sqrt(np.convolve(mono ** 2, np.ones(win) / win, mode="same"))
    pk_idx = int(np.argmax(env))
    pk = float(env[pk_idx]) + 1e-12
    pre = env[: pk_idx + 1]
    t10 = int(np.argmax(pre >= 0.10 * pk))
    t90 = int(np.argmax(pre >= 0.90 * pk))
    attack_ms = round(max(0.2, (t90 - t10) * 1000.0 / sr), 2)

    # RT60 from -5 dB to -25 dB after peak
    post = env[pk_idx:]
    db = 20.0 * np.log10(post / pk + 1e-12)
    i5 = int(np.argmax(db <= -5.0))
    i25 = int(np.argmax(db <= -25.0))
    rt60_s = round(float((i25 - i5) * 3.0 / sr), 3) if i25 > i5 else 0.0

    # Stereo correlation
    l, r = x[:, 0], x[:, 1]
    denom = np.sqrt(np.sum(l * l) * np.sum(r * r)) + 1e-18
    corr = round(float(np.sum(l * r) / denom), 3)
    return {"attack_ms": attack_ms, "rt60_s": rt60_s, "stereo_corr": corr}


def cmd_peaks(args):
    """Compare reference vs current PMS engine across Studio EQ bands & formant peaks."""
    import clone as C
    V = C.V
    ids = [i for i in V.man if i in args or C.FAM(i) in args]
    if not ids:
        sys.exit("No matching instrument IDs or families.")

    for i in ids:
        notes = C.notes_of(i)
        if not notes:
            continue
        # Sample up to 5 representative notes across register
        picks = [notes[k] for k in np.linspace(0, len(notes) - 1, min(5, len(notes))).astype(int)]
        eq_diffs = {name: [] for name, _, _ in STUDIO_BANDS}
        ref_peaks_all = []
        hnr_ref, hnr_our = [], []
        B_ref, B_our = [], []

        for _, k, c in picks:
            xr = C.ref(i, c).astype(np.float64)
            xo = C.render(i, c).astype(np.float64)
            n = min(len(xr), len(xo))
            xr, xo = xr[:n], xo[:n]
            er, eo = studio_eq_profile(xr), studio_eq_profile(xo)
            for name, _, _ in STUDIO_BANDS:
                eq_diffs[name].append(eo[name] - er[name])
            ref_peaks_all.extend(extract_resonant_peaks(xr, max_peaks=6))
            f0 = 440.0 * 2.0 ** ((c["note"] - 69) / 12.0)
            wr = wavetable_and_inharmonicity(xr, f0)
            wo = wavetable_and_inharmonicity(xo, f0)
            if wr and wo:
                hnr_ref.append(wr["hnr_db"])
                hnr_our.append(wo["hnr_db"])
                B_ref.append(wr["inharmonicity_B"])
                B_our.append(wo["inharmonicity_B"])

        med_eq = {name: round(float(np.median(vals)), 1) for name, vals in eq_diffs.items()}
        eq_str = "  ".join(f"{name[:4]}:{med_eq[name]:+5.1f}" for name, _, _ in STUDIO_BANDS)
        print(f"{i:20s} StudioEQ(ours-ref dB): {eq_str}")
        if hnr_ref:
            print(
                f"{'':20s} HNR ref={np.median(hnr_ref):.1f} dB ours={np.median(hnr_our):.1f} dB | "
                f"Inharm B ref={np.median(B_ref):.2e} ours={np.median(B_our):.2e}"
            )
        # Cluster top stationary body peaks across notes
        if ref_peaks_all:
            ref_peaks_all.sort(key=lambda p: p["prominence_db"], reverse=True)
            top = []
            for p in ref_peaks_all:
                if all(abs(p["freq_hz"] - q["freq_hz"]) / max(p["freq_hz"], 1.0) > 0.10 for q in top):
                    top.append(p)
                if len(top) >= 5:
                    break
            top.sort(key=lambda p: p["freq_hz"])
            pk_str = ", ".join(f"{p['freq_hz']:.0f}Hz(+{p['prominence_db']:.1f}dB,Q={p['q']:.1f})" for p in top)
            print(f"{'':20s} Top Ref Formant Peaks: {pk_str}")


def cmd_onboard(wav_dir, name=None, out_json=None):
    """Profile any folder of new reference WAVs (accordion, bongos, congas, etc.)."""
    wavs = sorted(glob.glob(os.path.join(wav_dir, "**", "*.wav"), recursive=True))
    if not wavs:
        sys.exit(f"No WAV files found in {wav_dir}")
    inst_name = name or os.path.basename(os.path.abspath(wav_dir))

    clip_reports = []
    all_eq = {b: [] for b, _, _ in STUDIO_BANDS}
    all_peaks = []
    pitched_count = 0

    for path in wavs:
        x, sr = load_wav_stereo(path)
        eq = studio_eq_profile(x, sr)
        for b in all_eq:
            all_eq[b].append(eq[b])
        peaks = extract_resonant_peaks(x, sr, max_peaks=8)
        all_peaks.extend(peaks)
        mono = 0.5 * (x[:, 0] + x[:, 1])
        f0, clarity = estimate_f0_autocorr(mono, sr)
        if f0 is not None and clarity >= 0.55:
            pitched_count += 1
        wt = wavetable_and_inharmonicity(x, f0, sr) if f0 else None
        env = attack_and_rt60(x, sr)
        clip_reports.append({
            "file": os.path.relpath(path, wav_dir),
            "sr": sr,
            "dur_s": round(len(x) / sr, 3),
            "f0_hz": round(f0, 2) if f0 else None,
            "pitch_clarity": round(clarity, 3),
            "studio_eq_db": eq,
            "envelope": env,
            "top_peaks": peaks[:5],
            "wavetable": wt,
        })

    # Deduplicate dominant stationary body/shell modes across all clips
    all_peaks.sort(key=lambda p: p["prominence_db"], reverse=True)
    body_modes = []
    for p in all_peaks:
        if all(abs(p["freq_hz"] - q["freq_hz"]) / max(p["freq_hz"], 1.0) > 0.09 for q in body_modes):
            body_modes.append(p)
        if len(body_modes) >= 8:
            break
    body_modes.sort(key=lambda p: p["freq_hz"])

    is_pitched = pitched_count >= max(1, len(wavs) // 2)
    summary = {
        "instrument_id": inst_name,
        "clips_analyzed": len(wavs),
        "classification": "pitched_harmonic" if is_pitched else "percussive_modal",
        "suggested_engine_family": "reed_or_free_reed" if is_pitched else "modal_percussion",
        "median_studio_eq_db": {b: round(float(np.median(v)), 2) for b, v in all_eq.items()},
        "median_attack_ms": round(float(np.median([c["envelope"]["attack_ms"] for c in clip_reports])), 2),
        "median_rt60_s": round(float(np.median([c["envelope"]["rt60_s"] for c in clip_reports])), 3),
        "median_stereo_corr": round(float(np.median([c["envelope"]["stereo_corr"] for c in clip_reports])), 3),
        "dominant_body_modes": body_modes,
        "rust_body_modes_snippet": [
            f"({m['freq_hz']:.1f}, {m['q']:.2f}, {10.0 ** (m['prominence_db'] / 20.0):.3f})"
            for m in body_modes
        ],
        "clips": clip_reports,
    }

    print(f"\n=== PMS ONBOARDING PROFILE: {inst_name} ({len(wavs)} WAVs) ===")
    print(f"Classification : {summary['classification']}  (suggested: {summary['suggested_engine_family']})")
    print(f"Attack / RT60  : {summary['median_attack_ms']} ms / {summary['median_rt60_s']} s | Stereo corr: {summary['median_stereo_corr']}")
    eq_line = "  ".join(f"{b[:4]}:{summary['median_studio_eq_db'][b]:+5.1f}dB" for b, _, _ in STUDIO_BANDS)
    print(f"Studio EQ      : {eq_line}")
    print("Dominant Body/Modal Peaks (Hz, Q, Linear Gain):")
    for snip in summary["rust_body_modes_snippet"]:
        print(f"  {snip},")

    if out_json:
        os.makedirs(os.path.dirname(os.path.abspath(out_json)), exist_ok=True)
        with open(out_json, "w") as f:
            json.dump(summary, f, indent=2)
        print(f"Wrote blueprint JSON -> {out_json}")


def main():
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "peaks":
        cmd_peaks(sys.argv[2:])
    elif cmd == "onboard":
        wav_dir = sys.argv[2]
        name = None
        out_json = None
        i = 3
        while i < len(sys.argv):
            if sys.argv[i] == "--name" and i + 1 < len(sys.argv):
                name = sys.argv[i + 1]
                i += 2
            elif sys.argv[i] == "--out" and i + 1 < len(sys.argv):
                out_json = sys.argv[i + 1]
                i += 2
            else:
                i += 1
        cmd_onboard(wav_dir, name=name, out_json=out_json)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
