#!/usr/bin/env python3
"""
SYMP Tone Profiler — Offline Differential-Sweep Amp, Pedal & Compressor Capture & WDF Fitter.

Generates calibrated multi-stage excitation WAVs (log sine sweep + stepped-level harmonic bursts
+ dynamic step bursts) and fits captured (dry, wet) WAV pairs into zero-allocation Rust presets
for `SympToneRig` (WDF diode clipper + triode preamp + power sag + 3-band tone stack + modal
speaker cabinet) and `SympAnalogComp` (feedback FET / dual-stage Opto compressor).

Zero external dependencies (Python 3 standard library only).

Usage:
  python3 tone_profiler.py generate --out sweep_dry.wav --sr 48000
  python3 tone_profiler.py profile --dry sweep_dry.wav --wet sweep_wet.wav --target rig --name "Captured Crunch"
  python3 tone_profiler.py profile --dry sweep_dry.wav --wet sweep_wet.wav --target comp --name "Captured Opto"
  python3 tone_profiler.py self-test
"""

import argparse
import json
import math
import struct
import sys
import wave

TAU = 2.0 * math.pi

# ============================================================================
# WAV I/O (Mono / Stereo 16-bit PCM, zero external dependencies)
# ============================================================================


def write_wav_mono(path: str, samples: list[float], sr: int = 48000) -> None:
    with wave.open(path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        frames = bytearray(len(samples) * 2)
        for i, s in enumerate(samples):
            v = max(-1.0, min(1.0, s))
            struct.pack_into("<h", frames, i * 2, int(round(v * 32767.0)))
        wf.writeframes(frames)


def read_wav_mono(path: str) -> tuple[list[float], int]:
    with wave.open(path, "rb") as wf:
        ch = wf.getnchannels()
        sw = wf.getsampwidth()
        sr = wf.getframerate()
        nframes = wf.getnframes()
        raw = wf.readframes(nframes)
    if sw != 2:
        raise ValueError(f"Only 16-bit PCM WAV supported, got {sw * 8}-bit")
    total = nframes * ch
    ints = struct.unpack(f"<{total}h", raw)
    if ch == 1:
        return [x / 32768.0 for x in ints], sr
    # Mix down to mono
    out = []
    inv = 1.0 / (32768.0 * ch)
    for i in range(0, total, ch):
        out.append(sum(ints[i : i + ch]) * inv)
    return out, sr


# ============================================================================
# Excitation Signal Layout (Sample-Rate Invariant)
# ============================================================================
# Section 0: [0.00s .. 0.10s] Sync click + guard silence
# Section 1: [0.10s .. 1.90s] Multi-tone / stepped log frequencies for EQ & Cab profiling
# Section 2: [1.90s .. 2.90s] 5 stepped-level 220 Hz bursts (-24, -18, -12, -6, -2 dB), 0.20s each
# Section 3: [2.90s .. 4.10s] Dynamic burst (0.50s loud -3 dB -> 0.70s quiet -24 dB) for Sag / Opto

PROBE_FREQS = [68.0, 108.0, 148.0, 420.0, 620.0, 920.0, 2450.0, 4300.0, 6500.0]
DRIVE_LEVELS_DB = [-24.0, -18.0, -12.0, -6.0, -2.0]


def db_to_lin(db: float) -> float:
    return 10.0 ** (db * 0.05)


def lin_to_db(lin: float) -> float:
    return 20.0 * math.log10(max(abs(lin), 1e-7))


def generate_excitation(sr: int = 48000) -> list[float]:
    total_samples = int(4.15 * sr)
    buf = [0.0] * total_samples

    # Section 0: Sync impulse at 10 ms
    buf[int(0.01 * sr)] = 0.8

    # Section 1: 9 stepped pure-tone probes (0.20 s each = 1.80 s) at -14 dB (linear regime)
    probe_amp = db_to_lin(-14.0)
    seg_len = int(0.20 * sr)
    start = int(0.10 * sr)
    for idx, f_hz in enumerate(PROBE_FREQS):
        s0 = start + idx * seg_len
        for k in range(seg_len):
            # 5 ms cosine fade-in/out to prevent clicks
            fade = 1.0
            edge = int(0.005 * sr)
            if k < edge:
                fade = 0.5 * (1.0 - math.cos(math.pi * k / edge))
            elif k > seg_len - edge:
                fade = 0.5 * (1.0 - math.cos(math.pi * (seg_len - k) / edge))
            buf[s0 + k] = probe_amp * fade * math.sin(TAU * f_hz * k / sr)

    # Section 2: 5 stepped-level 220 Hz bursts (0.20 s each = 1.00 s)
    start = int(1.90 * sr)
    for idx, lvl_db in enumerate(DRIVE_LEVELS_DB):
        amp = db_to_lin(lvl_db)
        s0 = start + idx * seg_len
        for k in range(seg_len):
            fade = 1.0
            edge = int(0.005 * sr)
            if k < edge:
                fade = 0.5 * (1.0 - math.cos(math.pi * k / edge))
            elif k > seg_len - edge:
                fade = 0.5 * (1.0 - math.cos(math.pi * (seg_len - k) / edge))
            buf[s0 + k] = amp * fade * math.sin(TAU * 220.0 * k / sr)

    # Section 3: Dynamic step burst (0.50 s loud -3 dB -> 0.70 s quiet -24 dB at 440 Hz)
    start = int(2.90 * sr)
    loud_len = int(0.50 * sr)
    quiet_len = int(0.70 * sr)
    amp_loud = db_to_lin(-3.0)
    amp_quiet = db_to_lin(-24.0)
    for k in range(loud_len + quiet_len):
        amp = amp_loud if k < loud_len else amp_quiet
        buf[start + k] = amp * math.sin(TAU * 440.0 * k / sr)

    return buf


# ============================================================================
# Spectral & Harmonic Analysis (Goertzel DFT)
# ============================================================================


def goertzel_mag(samples: list[float], freq_hz: float, sr: int) -> float:
    n = len(samples)
    if n == 0:
        return 0.0
    w = TAU * freq_hz / sr
    coeff = 2.0 * math.cos(w)
    s1 = 0.0
    s2 = 0.0
    for i, x in enumerate(samples):
        # Hann window for low spectral leakage
        win = 0.5 * (1.0 - math.cos(TAU * i / n))
        s0 = x * win + coeff * s1 - s2
        s2 = s1
        s1 = s0
    power = s1 * s1 + s2 * s2 - coeff * s1 * s2
    return (2.0 * math.sqrt(max(power, 0.0))) / (n * 0.5)


def rms(samples: list[float]) -> float:
    if not samples:
        return 0.0
    return math.sqrt(sum(x * x for x in samples) / len(samples))


# ============================================================================
# Python Mirror of WDF Diode Clipper + Triode Stage (for Coordinate-Descent Fit)
# ============================================================================


def wdf_diode_sample(a: float, topo: int, drive: float) -> float:
    if topo == 0:
        return a
    r_port = 1.0 + 14.0 * drive * drive
    is_cur = 2.52e-4
    v = 0.0
    if topo == 1:
        inv_nvt = 1.0 / 0.14
        for _ in range(6):
            arg = max(-16.0, min(16.0, v * inv_nvt))
            id_c = 2.0 * is_cur * math.sinh(arg)
            did = 2.0 * is_cur * inv_nvt * math.cosh(arg)
            step = max(-0.6, min(0.6, (v + r_port * id_c - a) / (1.0 + r_port * did)))
            v -= step
            if abs(step) < 1e-5:
                break
        return v * (1.35 + 0.45 * drive)
    elif topo == 2:
        inv_f = 1.0 / 0.26
        inv_r = 1.0 / 0.13
        for _ in range(6):
            ef = math.exp(max(-16.0, min(16.0, v * inv_f)))
            er = math.exp(max(-16.0, min(16.0, -v * inv_r)))
            id_c = is_cur * (ef - er)
            did = is_cur * (inv_f * ef + inv_r * er)
            step = max(-0.6, min(0.6, (v + r_port * id_c - a) / (1.0 + r_port * did)))
            v -= step
            if abs(step) < 1e-5:
                break
        return v * (1.35 + 0.45 * drive)
    else:
        r_fuzz = 2.0 + 28.0 * drive * drive
        inv_f = 1.0 / 0.075
        inv_r = 1.0 / 0.11
        for _ in range(6):
            ef = math.exp(max(-16.0, min(16.0, v * inv_f)))
            er = math.exp(max(-16.0, min(16.0, -v * inv_r)))
            id_c = is_cur * (ef - er)
            did = is_cur * (inv_f * ef + inv_r * er)
            step = max(-0.45, min(0.45, (v + r_fuzz * id_c - a) / (1.0 + r_fuzz * did)))
            v -= step
            if abs(step) < 1e-5:
                break
        return v * (1.35 + 0.45 * drive)


def sim_harmonic_signature(topo: int, drive: float, preamp: float) -> tuple[float, float]:
    """Compute steady-state (H2/H1, H3/H1) ratios at -6 dB 220 Hz input."""
    n = 512
    amp = db_to_lin(-6.0)
    gain_p = 1.0 + 18.0 * drive * drive
    g1 = 1.0 + 8.5 * preamp * preamp
    g2 = 1.0 + 4.5 * preamp
    out = []
    for k in range(n):
        x = amp * math.sin(TAU * 4.0 * k / n)
        p = wdf_diode_sample(x * gain_p, topo, drive) if topo > 0 else x
        # Dual triode approximation
        s1 = math.tanh((p * g1 - 0.14)) - math.tanh(-0.14)
        s2 = math.tanh((s1 * g2 + 0.11)) - math.tanh(0.11)
        out.append(s2)
    h1 = max(goertzel_mag(out, 4.0, n), 1e-6)
    h2 = goertzel_mag(out, 8.0, n)
    h3 = goertzel_mag(out, 12.0, n)
    return h2 / h1, h3 / h1


# ============================================================================
# Cabinet Templates (dB response at PROBE_FREQS relative to 620 Hz)
# ============================================================================

CAB_TEMPLATES = {
    0: ("DirectBypass", [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0]),
    1: ("Stack4x12British", [-2.5, 4.2, 1.5, 0.0, 0.0, 0.8, 3.8, -4.5, -14.0]),
    2: ("Combo1x12Tweed", [-4.0, 1.0, 3.6, 0.8, 0.0, 3.0, 0.5, -2.5, -9.0]),
    3: ("Twin2x12JazzClean", [0.5, 2.8, 1.2, -1.8, -2.6, 0.2, 2.2, 0.5, -4.5]),
    4: ("Cab4x10Bass", [4.8, 2.2, 0.8, 2.6, 0.0, -1.0, -3.2, -9.5, -18.0]),
}


def profile_audio(dry: list[float], wet: list[float], sr: int, target: str, name: str) -> dict:
    # 1. Measure frequency response at PROBE_FREQS
    seg_len = int(0.20 * sr)
    start = int(0.10 * sr)
    margin = int(0.02 * sr)
    fr_db = []
    for idx, f_hz in enumerate(PROBE_FREQS):
        s0 = start + idx * seg_len + margin
        s1 = start + (idx + 1) * seg_len - margin
        m_dry = max(goertzel_mag(dry[s0:s1], f_hz, sr), 1e-6)
        m_wet = max(goertzel_mag(wet[s0:s1], f_hz, sr), 1e-6)
        fr_db.append(lin_to_db(m_wet / m_dry))

    ref_mid = fr_db[4]  # 620 Hz reference
    rel_fr = [v - ref_mid for v in fr_db]

    # Classify best CabinetVoicing via minimum L2 spectral error
    best_cab_id = 0
    best_cab_err = 1e9
    for cid, (_, tmpl) in CAB_TEMPLATES.items():
        err = sum((a - b) ** 2 for a, b in zip(rel_fr, tmpl))
        if err < best_cab_err:
            best_cab_err = err
            best_cab_id = cid

    # Residual EQ relative to matched cabinet
    cab_name, cab_tmpl = CAB_TEMPLATES[best_cab_id]
    resid = [a - b for a, b in zip(rel_fr, cab_tmpl)]
    bass = max(-1.0, min(1.0, (resid[1] + resid[2]) * 0.05))
    mid = max(-1.0, min(1.0, resid[4] * 0.10))
    treble = max(-1.0, min(1.0, resid[6] * 0.08))
    presence = max(-1.0, min(1.0, resid[7] * 0.08))

    # 2. Measure harmonic ratios H2/H1 and H3/H1 at -6 dB burst (index 3)
    s0 = int(1.90 * sr) + 3 * seg_len + margin
    s1 = s0 + seg_len - 2 * margin
    burst = wet[s0:s1]
    h1 = max(goertzel_mag(burst, 220.0, sr), 1e-6)
    h2_ratio = goertzel_mag(burst, 440.0, sr) / h1
    h3_ratio = goertzel_mag(burst, 660.0, sr) / h1

    # Grid search + coordinate refinement for (DiodeTopology, PedalDrive, PreampGain)
    best_topo = 0
    best_drive = 0.35
    best_pre = 0.35
    best_nl_err = 1e9
    for topo in range(4):
        for d_step in range(1, 10):
            d = d_step * 0.1
            for p_step in range(1, 10):
                p = p_step * 0.1
                sh2, sh3 = sim_harmonic_signature(topo, d, p)
                err = (sh2 - h2_ratio) ** 2 + (sh3 - h3_ratio) ** 2
                if err < best_nl_err:
                    best_nl_err = err
                    best_topo = topo
                    best_drive = d
                    best_pre = p

    # 3. Dynamic step analysis (Sag / Compressor dual-stage release)
    d_start = int(2.90 * sr)
    loud_start = wet[d_start + int(0.01 * sr) : d_start + int(0.04 * sr)]
    loud_end = wet[d_start + int(0.42 * sr) : d_start + int(0.49 * sr)]
    quiet_early = wet[d_start + int(0.55 * sr) : d_start + int(0.65 * sr)]
    quiet_late = wet[d_start + int(1.05 * sr) : d_start + int(1.18 * sr)]

    r_loud_start = max(rms(loud_start), 1e-6)
    r_loud_end = max(rms(loud_end), 1e-6)
    r_q_early = max(rms(quiet_early), 1e-6)
    r_q_late = max(rms(quiet_late), 1e-6)

    sag_drop_db = max(0.0, lin_to_db(r_loud_start / r_loud_end))
    power_sag = max(0.0, min(1.0, sag_drop_db / 6.0))
    release_recovery_db = max(0.0, lin_to_db(r_q_late / r_q_early))

    if target == "comp":
        # Detect Opto vs FET from slow memory tail recovery between 150 ms and 600 ms
        is_opto = release_recovery_db > 0.8
        topo_idx = 1 if is_opto else 0
        opto_mem = max(1.5, min(4.0, 1.5 + release_recovery_db * 0.45))
        params = [
            float(topo_idx),
            6.0,
            -18.0,
            1.0,
            10.0 if is_opto else 1.0,
            280.0 if is_opto else 120.0,
            max(0.2, min(0.9, 0.35 + sag_drop_db * 0.08)),
            round(opto_mem, 2),
            70.0,
            1.0,
            round(min(1.0, (h2_ratio + h3_ratio) * 2.5), 2),
            3.0,
            1.0,
            1.0,
        ]
        rust_snippet = (
            f'AnalogCompPreset {{\n'
            f'    name: "{name}",\n'
            f'    category: "Profiled",\n'
            f'    author: "SYMP Profiler",\n'
            f'    params: {params},\n'
            f'}}'
        )
        return {
            "target": "SympAnalogComp",
            "name": name,
            "detected_topology": "OptoCell" if is_opto else "FetFeedback",
            "h2_ratio": round(h2_ratio, 4),
            "h3_ratio": round(h3_ratio, 4),
            "release_recovery_db": round(release_recovery_db, 3),
            "params": params,
            "rust_preset": rust_snippet,
        }

    params = [
        float(best_topo),
        round(best_drive, 2),
        0.58,
        round(best_pre, 2),
        round(power_sag, 2),
        round(bass, 2),
        round(mid, 2),
        round(treble, 2),
        round(presence, 2),
        float(best_cab_id),
        0.52,
        0.25,
        -90.0,
        1.0,
        0.85,
        1.0,
    ]
    rust_snippet = (
        f'ToneRigPreset {{\n'
        f'    name: "{name}",\n'
        f'    category: "Profiled",\n'
        f'    author: "SYMP Profiler",\n'
        f'    params: {params},\n'
        f'}}'
    )
    return {
        "target": "SympToneRig",
        "name": name,
        "cabinet_voicing": cab_name,
        "diode_topology": best_topo,
        "h2_ratio": round(h2_ratio, 4),
        "h3_ratio": round(h3_ratio, 4),
        "power_sag_db": round(sag_drop_db, 3),
        "params": params,
        "rust_preset": rust_snippet,
    }


def run_self_test() -> int:
    sr = 48000
    dry = generate_excitation(sr)
    # Synthesize a wet asymmetric overdrive + cabinet roll-off signal
    wet = []
    gain_p = 1.0 + 18.0 * 0.45 * 0.45
    g1 = 1.0 + 8.5 * 0.22 * 0.22
    lp = 0.0
    for x in dry:
        p = wdf_diode_sample(x * gain_p, 2, 0.45)
        s1 = math.tanh(p * g1 - 0.14) - math.tanh(-0.14)
        # Simple 1-pole cabinet roll-off ~4.5 kHz
        lp = 0.55 * lp + 0.45 * s1
        wet.append(lp)

    result = profile_audio(dry, wet, sr, "rig", "SelfTest Overdrive")
    assert result["target"] == "SympToneRig"
    assert result["h2_ratio"] > 0.01, f"Expected measurable H2 from asymmetric clip: {result}"
    assert result["h3_ratio"] > 0.01, f"Expected measurable H3 from overdrive: {result}"
    print("SELF-TEST PASSED:")
    print(json.dumps({k: v for k, v in result.items() if k != "rust_preset"}, indent=2))
    print("\nGenerated Rust Preset:\n" + result["rust_preset"])
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="SYMP Offline Tone Profiler & WDF Parameter Fitter")
    sub = ap.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="Generate differential-sweep dry excitation WAV")
    g.add_argument("--out", required=True, help="Output WAV path")
    g.add_argument("--sr", type=int, default=48000, help="Sample rate (48000 or 96000)")

    p = sub.add_parser("profile", help="Fit captured (dry, wet) WAVs into a SYMP preset")
    p.add_argument("--dry", required=True, help="Dry excitation WAV path")
    p.add_argument("--wet", required=True, help="Wet captured WAV path")
    p.add_argument("--target", choices=["rig", "comp"], default="rig", help="Target SYMP effect")
    p.add_argument("--name", default="Captured Tone", help="Preset display name")
    p.add_argument("--json-out", default="", help="Optional path to write JSON profile")

    sub.add_parser("self-test", help="Run built-in synthetic WDF profiling self-test")

    args = ap.parse_args()
    if args.cmd == "generate":
        sig = generate_excitation(args.sr)
        write_wav_mono(args.out, sig, args.sr)
        print(f"Wrote {len(sig)} samples ({len(sig)/args.sr:.2f}s @ {args.sr} Hz) to {args.out}")
        return 0
    if args.cmd == "profile":
        dry, sr_d = read_wav_mono(args.dry)
        wet, sr_w = read_wav_mono(args.wet)
        if sr_d != sr_w:
            raise ValueError(f"Sample rate mismatch: dry={sr_d} Hz, wet={sr_w} Hz")
        res = profile_audio(dry, wet, sr_d, args.target, args.name)
        if args.json_out:
            with open(args.json_out, "w", encoding="utf-8") as f:
                json.dump(res, f, indent=2)
        print(res["rust_preset"])
        return 0
    return run_self_test()


if __name__ == "__main__":
    sys.exit(main())
