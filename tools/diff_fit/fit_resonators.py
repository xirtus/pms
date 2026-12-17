#!/usr/bin/env python3
"""
Differentiable Frequency-Domain Resonator & Body Modal Bank Fitter (`tools/diff_fit/`).

Pure-numpy analytical-gradient Adam optimizer matching parallel 2-pole modal banks
(for `SOLO_VIOLIN` in `src/body_modes.rs`) and 16-mode pole-residue bell/bore
resonators (for Iowa MIS Trumpet and Alto Sax in `tools/diff_fit/fitted_resonators.json`)
directly against real acoustic recordings (anechoic Iowa MIS + close-mic U87/MK012).

Zero PyTorch / SciPy dependencies — only Python stdlib + NumPy.

Usage:
  uv run --with numpy python3 tools/diff_fit/fit_resonators.py [--export] [--check-grad]
"""

import argparse
import json
import math
import os
import re
import subprocess
import sys
import time
import wave

import numpy as np

FS = 48000.0
T_S = 1.0 / FS
TWO_PI = 2.0 * math.pi
C_T = 2.0 * FS
SCALE_DB = 20.0 / math.log(10.0)

N_FFT = 2048
HOP = 256
F0_MIN = 55.0
F0_MAX = 2200.0

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BODY_MODES_PATH = os.path.join(REPO_ROOT, "src", "body_modes.rs")
TRUMPET_PATH = os.path.join(REPO_ROOT, "src", "trumpet.rs")
REED_PATH = os.path.join(REPO_ROOT, "src", "reed.rs")
OUT_JSON_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fitted_resonators.json")

E2E_TRUMPET_REFS = [
    ("iowa_A4_pp", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_pp.wav", 0.5, 4.5, 0.0, 48, None),
    ("iowa_A4_mf", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_mf.wav", 1.6, 4.5, 0.0, 92, None),
    ("iowa_A4_ff", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_ff.wav", 3.6, 4.5, 0.0, 122, None),
    ("iowa_G4_mf", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_G4_mf.wav", 1.4, 4.5, 0.0, 92, None),
    # Warm jazz CC0 solos (rendered with matched warm brassiness=0.14 so they supply accurate
    # multi-pitch low/mid/high register variation without dragging down the anechoic ff bell HF)
    ("cc0_solo", "ref/cc0_solos/varied/trumpet/emirdemirel_trumpet_solo_cc0.wav", 0.6, 15.0, 0.0, None, {"brassiness": 0.14}),
    ("cc0_natmin", "ref/cc0_solos/varied/trumpet/emirdemirel_trumpet_natmin_cc0.wav", 0.5, 15.0, 0.0, None, {"brassiness": 0.14}),
]

E2E_ALTO_SAX_REFS = [
    ("iowa_A4_pp", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_pp.wav", 0.3, 4.0, 0.0, 52, None),
    ("iowa_A4_mf_def", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_mf.wav", 6.0, 4.0, 0.0, None, None),
    ("iowa_A4_ff", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_ff.wav", 0.3, 4.0, 0.0, 127, {"embouchure": 0.78}),
    ("iowa_G4_mf_def", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_G4_mf.wav", 4.0, 4.0, 0.0, None, None),
    ("cc0_alto_dry", "ref/cc0_solos/continuous/sax/sax_solo_dry.wav", 0.85, 22.0, 0.0, None, None),
]

E2E_TENOR_SAX_REFS = [
    ("cc0_major", "ref/cc0_solos/varied/sax/emirdemirel_tenor_sax_major_cc0.wav", 3.5, 24.0, 0.35, None, None),
    ("cc0_natmin", "ref/cc0_solos/varied/sax/emirdemirel_tenor_sax_natmin_cc0.wav", 2.2, 24.0, 0.35, None, None),
    ("cc0_improv", "ref/cc0_solos/varied/sax/henkonen_tenor_sax_improv_cc0.wav", 0.35, 24.0, 0.35, None, {"embouchure": 0.80, "subtone": 0.35}),
]

ALTO_SAX_ANCHORS_MIDI = [53.0, 58.0, 63.0, 67.0, 69.0, 74.0]
TENOR_SAX_ANCHORS_MIDI = [48.0, 53.0, 58.0, 63.0, 68.0, 73.0]

VIOLIN_REFS = [
    ("iowa_D4_pp", "ref/cc0_solos/iowa_mis/violin/Violin_arco_D4_pp.wav", 0.6),
    ("iowa_D4_mf", "ref/cc0_solos/iowa_mis/violin/Violin_arco_D4_mf.wav", 1.0),
    ("iowa_D4_ff", "ref/cc0_solos/iowa_mis/violin/Violin_arco_D4_ff.wav", 1.0),
    ("iowa_A4_mf", "ref/cc0_solos/iowa_mis/violin/Violin_arco_A4_mf.wav", 1.0),
    ("u87_bach", "ref/cc0_solos/continuous/violin/bach_partita2_allemande_u87.wav", 1.6),
    ("mk012_qmul", "ref/cc0_solos/varied/violin/qmul_bach_sonata1_adagio_cantabile_cc0.wav", 1.4),
]

TRUMPET_REFS = [
    ("trumpet_A4_pp", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_pp.wav", 0.7),
    ("trumpet_A4_mf", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_mf.wav", 1.0),
    ("trumpet_A4_ff", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_ff.wav", 1.3),
    ("trumpet_G4_mf", "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_G4_mf.wav", 1.0),
]

ALTO_SAX_REFS = [
    ("sax_A4_pp", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_pp.wav", 0.7),
    ("sax_A4_mf", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_mf.wav", 1.0),
    ("sax_A4_ff", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_ff.wav", 1.2),
    ("sax_G4_mf", "ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_G4_mf.wav", 1.0),
]


# ---------------------------------------------------------------------- I/O & DSP utils
def load_wav(path):
    """Load mono or stereo WAV (PCM 16/24/32 or float32) -> (float64[N, ch], sr)."""
    with open(path, "rb") as f:
        b = f.read()
    i, fmt, data = 12, None, b""
    while i + 8 <= len(b):
        cid = b[i:i + 4]
        n = int.from_bytes(b[i + 4:i + 8], "little")
        if cid == b"fmt ":
            fmt = b[i + 8:i + 8 + n]
        elif cid == b"data":
            data = b[i + 8:i + 8 + n]
            break
        i += 8 + n + (n & 1)
    if fmt is None:
        raise ValueError(f"Missing fmt chunk in {path}")
    tag, ch, sr, bits = (
        int.from_bytes(fmt[a:c], "little")
        for a, c in ((0, 2), (2, 4), (4, 8), (14, 16))
    )
    if tag == 0xFFFE:
        tag = int.from_bytes(fmt[24:26], "little")
    frame_bytes = ch * (bits // 8)
    n = (len(data) // frame_bytes) * frame_bytes
    if tag == 3:
        a = np.frombuffer(data[:n], "<f4").astype(np.float64)
    elif bits == 16:
        a = np.frombuffer(data[:n], "<i2").astype(np.float64) / 32768.0
    elif bits == 24:
        q = np.frombuffer(data[:n], np.uint8).reshape(-1, 3).astype(np.int32)
        a = (((q[:, 0] | (q[:, 1] << 8) | (q[:, 2] << 16)) ^ 0x800000) - 0x800000) / 8388608.0
    else:
        a = np.frombuffer(data[:n], "<i4").astype(np.float64) / 2147483648.0
    return a.reshape(-1, ch), sr


def hann_window(n_fft):
    return 0.5 - 0.5 * np.cos(TWO_PI * np.arange(n_fft, dtype=np.float64) / n_fft)


def stft_mag_and_mono(audio, n_fft=N_FFT, hop=HOP):
    n_orig, ch = audio.shape
    pad = n_fft // 2
    w = hann_window(n_fft)
    n_frames = 1 + (n_orig + n_fft - 1) // hop
    acc = None
    for c in range(ch):
        x_pad = np.pad(audio[:, c], (pad, pad + n_fft), mode="constant")
        frames = np.lib.stride_tricks.as_strided(
            x_pad,
            shape=(n_frames, n_fft),
            strides=(x_pad.strides[0] * hop, x_pad.strides[0]),
        )
        mag = np.abs(np.fft.rfft(frames * w[None, :], axis=1).T)
        acc = mag if acc is None else (acc + mag)
    return acc / float(ch), audio.mean(axis=1)


def frame_rms_db_aligned(audio, n_frames, win=1024, hop=HOP):
    pow_sig = np.mean(audio * audio, axis=1)
    half = win // 2
    needed = max(0, (n_frames - 1) * hop + win - half - len(pow_sig))
    padded = np.pad(pow_sig, (half, needed + half), mode="constant")
    cs = np.concatenate([[0.0], np.cumsum(padded)])
    idx = np.arange(n_frames, dtype=np.int64) * hop
    pwr = np.maximum((cs[idx + win] - cs[idx]) / float(win), 1e-12)
    return 10.0 * np.log10(pwr)


def track_f0_aligned(mono, sr, n_frames, hop=HOP, fmin=F0_MIN, fmax=F0_MAX):
    n_ac = int(max(1536, min(4096, 3.2 * sr / fmin)))
    half = n_ac // 2
    nf = 1 << int(math.ceil(math.log2(2 * n_ac)))
    lo = max(2, int(sr / fmax))
    hi = min(int(sr / fmin) + 1, n_ac - 3)
    lags = np.arange(hi + 3, dtype=np.float64)
    unbiased = n_ac / (n_ac - lags)

    x_pad = np.pad(mono, (half, half + n_ac + hop * 2), mode="constant")
    f0 = np.zeros(n_frames, dtype=np.float64)
    strength = np.zeros(n_frames, dtype=np.float64)
    rms_db = np.full(n_frames, -120.0, dtype=np.float64)

    for t in range(n_frames):
        c = t * hop + half
        seg = x_pad[c - half:c - half + n_ac]
        seg = seg - seg.mean()
        p = float(np.mean(seg * seg))
        rms_db[t] = 10.0 * math.log10(max(p, 1e-12))
        if p < 1e-10:
            continue
        r = np.fft.irfft(np.abs(np.fft.rfft(seg, nf)) ** 2)[:hi + 3]
        if r[0] < 1e-10:
            continue
        r = (r / r[0]) * unbiased
        s = r[lo:hi]
        if len(s) < 3:
            continue
        smax = float(s.max())
        if smax <= 0.0:
            continue
        good = np.flatnonzero((s > 0.9 * smax) & (s >= np.roll(s, 1)) & (s >= np.roll(s, -1)))
        k = lo + (int(good[0]) if len(good) else int(np.argmax(s)))
        if 1 <= k < len(r) - 1:
            a, b, c_val = r[k - 1], r[k], r[k + 1]
            denom = a - 2.0 * b + c_val
            delta = float(np.clip(0.5 * (a - c_val) / denom, -0.5, 0.5)) if abs(denom) > 1e-12 else 0.0
        else:
            delta = 0.0
        lag = k + delta
        if lag > 0:
            f0[t] = sr / lag
            strength[t] = float(np.clip(r[k], 0.0, 1.0))

    peak_db = float(np.percentile(rms_db, 98)) if n_frames else -120.0
    energy_ok = rms_db > max(peak_db - 55.0, -78.0)
    voiced_raw = energy_ok & (strength >= 0.40) & (f0 >= fmin) & (f0 <= fmax)

    f0_smooth = f0.copy()
    for t in range(1, n_frames - 1):
        if voiced_raw[t]:
            neigh = [f0[j] for j in (t - 1, t, t + 1) if voiced_raw[j]]
            if len(neigh) == 3:
                f0_smooth[t] = float(np.median(neigh))

    voicing = np.where(
        energy_ok & (f0_smooth >= fmin) & (f0_smooth <= fmax),
        np.clip((strength - 0.38) / 0.17, 0.0, 1.0),
        0.0,
    )
    return f0_smooth, voicing


def smooth_low_time_lifter(n_fft, q_cut):
    lifter = np.zeros(n_fft, dtype=np.float64)
    q_cut = max(2, min(int(q_cut), n_fft // 2 - 1))
    q_flat = max(1, int(0.75 * q_cut))
    lifter[0] = 1.0
    lifter[1:q_flat + 1] = 1.0
    if q_cut > q_flat:
        q = np.arange(q_flat + 1, q_cut, dtype=np.float64)
        lifter[q_flat + 1:q_cut] = 0.5 * (1.0 + np.cos(np.pi * (q - q_flat) / float(q_cut - q_flat)))
    lifter[n_fft - q_cut + 1:n_fft] = lifter[1:q_cut][::-1]
    return lifter


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30.0, 30.0)))


def logit(p):
    p = np.clip(p, 1e-6, 1.0 - 1e-6)
    return np.log(p / (1.0 - p))


# ---------------------------------------------------------------------- Bridge excitation library
def find_pms_edu_bin():
    target_dir = os.environ.get("CARGO_TARGET_DIR", os.path.join(REPO_ROOT, "target"))
    cand = os.path.join(target_dir, "release", "pms-edu")
    if os.path.isfile(cand) and os.access(cand, os.X_OK):
        return cand
    return None


def build_raw_bridge_library(cache_dir="/tmp/pms_diff_fit_raw"):
    """Measure position-averaged raw bowed-string bridge force spectra across G3..E6."""
    os.makedirs(cache_dir, exist_ok=True)
    bin_path = find_pms_edu_bin()
    midis = list(range(55, 89, 2))
    df = FS / N_FFT
    raw_harm = {}
    raw_cep = {}

    if bin_path is None:
        # Pure analytical fallback: Helmholtz -6 dB/oct + string HF loss
        freqs = np.fft.rfftfreq(N_FFT, T_S)
        for m in midis:
            f0 = 440.0 * (2.0 ** ((m - 69.0) / 12.0))
            hf = np.array([k * f0 for k in range(1, 55) if k * f0 <= 11500.0])
            hdb = -20.0 * np.log10(hf / f0) - 0.18 * (hf / 1000.0)
            raw_harm[m] = (hf, hdb)
            cep = -20.0 * np.log10(np.maximum(freqs, f0) / f0) - 0.18 * (freqs / 1000.0)
            raw_cep[m] = cep
        return midis, raw_harm, raw_cep

    for m in midis:
        accs_f, accs_db, accs_c = [], [], []
        for pos in (0.25, 0.45, 0.65):
            wav_p = os.path.join(cache_dir, f"raw_vln_{m}_{pos:.2f}.wav")
            if not os.path.exists(wav_p):
                subprocess.check_call(
                    [
                        bin_path, "render",
                        "--inst", "violin",
                        "--note", str(m),
                        "--dur", "1.0",
                        "--players", "1",
                        "--vib", "0",
                        "--pos", f"{pos:.2f}",
                        "--raw-bridge",
                        "--out", wav_p,
                    ],
                    stdout=subprocess.DEVNULL,
                )
            audio, sr = load_wav(wav_p)
            spec_mag, mono = stft_mag_and_mono(audio)
            f0_hz, voicing = track_f0_aligned(mono, sr, spec_mag.shape[1])
            v_idx = np.flatnonzero((voicing >= 0.5) & (f0_hz >= 170.0))
            avg_pwr = np.mean(spec_mag[:, v_idx] ** 2, axis=1)
            f0 = float(np.median(f0_hz[v_idx]))
            hf, hdb = [], []
            for k in range(1, 55):
                fk = k * f0
                if fk > 11500.0:
                    break
                bw = max(25.0, 0.025 * fk)
                i0 = max(1, int(math.floor((fk - bw) / df)))
                i1 = min(len(avg_pwr), int(math.ceil((fk + bw) / df)) + 1)
                hf.append(fk)
                hdb.append(10.0 * math.log10(max(float(np.sum(avg_pwr[i0:i1])), 1e-20)))
            hdb = np.array(hdb)
            h1_ref = hdb[0]
            accs_f = np.array(hf)
            accs_db.append(hdb - h1_ref)
            q_cut = int(np.clip(int(0.80 * sr / max(f0, 50.0)), 8, N_FFT // 4))
            lifter = smooth_low_time_lifter(N_FFT, q_cut)
            ceps_frame = [
                SCALE_DB * np.fft.rfft(np.fft.irfft(np.log(spec_mag[:, t] + 1e-9), n=N_FFT) * lifter, n=N_FFT).real
                for t in v_idx[::2]
            ]
            accs_c.append(np.mean(ceps_frame, axis=0) - h1_ref)
        raw_harm[m] = (accs_f, np.mean(accs_db, axis=0))
        raw_cep[m] = np.mean(accs_c, axis=0)
    return midis, raw_harm, raw_cep


def interp_raw_harm(midis, raw_harm, f0, query_f):
    m = float(np.clip(69.0 + 12.0 * math.log2(max(f0, 55.0) / 440.0), midis[0], midis[-1]))
    idx = np.searchsorted(midis, m)
    if idx <= 0:
        return np.interp(query_f, *raw_harm[midis[0]])
    if idx >= len(midis):
        return np.interp(query_f, *raw_harm[midis[-1]])
    m0, m1 = midis[idx - 1], midis[idx]
    t = (m - m0) / (m1 - m0)
    return (1.0 - t) * np.interp(query_f, *raw_harm[m0]) + t * np.interp(query_f, *raw_harm[m1])


def interp_raw_cep(midis, raw_cep, f0):
    m = float(np.clip(69.0 + 12.0 * math.log2(max(f0, 55.0) / 440.0), midis[0], midis[-1]))
    idx = np.searchsorted(midis, m)
    if idx <= 0:
        return raw_cep[midis[0]]
    if idx >= len(midis):
        return raw_cep[midis[-1]]
    m0, m1 = midis[idx - 1], midis[idx]
    t = (m - m0) / (m1 - m0)
    return (1.0 - t) * raw_cep[m0] + t * raw_cep[m1]


# ---------------------------------------------------------------------- Target extraction
def extract_violin_transfer_function(grid):
    """Extract pitch-normalized bridge-force-to-sound TF across all 6 real violin recordings."""
    midis, raw_harm, raw_cep = build_raw_bridge_library()
    freqs_stft = np.fft.rfftfreq(N_FFT, T_S)
    df = FS / N_FFT

    all_h, all_c, all_w = [], [], []
    per_file_summary = {}

    for name, rel_path, weight in VIOLIN_REFS:
        path = os.path.join(REPO_ROOT, rel_path)
        audio, sr = load_wav(path)
        if sr != int(FS):
            raise ValueError(f"Expected 48 kHz WAV for {path}, got {sr}")
        spec_mag, mono = stft_mag_and_mono(audio)
        f0_hz, voicing = track_f0_aligned(mono, sr, spec_mag.shape[1])
        frame_db = frame_rms_db_aligned(audio, spec_mag.shape[1])
        pk_db = float(np.percentile(frame_db, 95))
        v_idx = np.flatnonzero((voicing >= 0.72) & (f0_hz >= 190.0) & (f0_hz <= 1400.0) & (frame_db >= pk_db - 22.0))

        c_num = np.zeros_like(freqs_stft)
        c_den = np.zeros_like(freqs_stft)
        h_f, h_v = [], []
        lifter_cache = {}

        for t in v_idx:
            f0 = float(f0_hz[t])
            q_cut = int(np.clip(int(0.80 * sr / max(f0, 50.0)), 8, N_FFT // 4))
            lifter = lifter_cache.get(q_cut)
            if lifter is None:
                lifter = smooth_low_time_lifter(N_FFT, q_cut)
                lifter_cache[q_cut] = lifter
            env_db = SCALE_DB * np.fft.rfft(np.fft.irfft(np.log(spec_mag[:, t] + 1e-9), n=N_FFT) * lifter, n=N_FFT).real
            raw_db = interp_raw_cep(midis, raw_cep, f0)
            diff = env_db - raw_db
            align = (freqs_stft >= max(500.0, 1.45 * f0)) & (freqs_stft <= 6000.0)
            off = float(np.mean(diff[align])) if np.any(align) else 0.0
            valid = (freqs_stft >= 1.45 * f0) & (freqs_stft <= 12200.0)
            c_num[valid] += (diff - off)[valid]
            c_den[valid] += 1.0

            pwr_col = spec_mag[:, t] ** 2
            hf, hdb = [], []
            for k in range(1, 55):
                fk = k * f0
                if fk > 12000.0:
                    break
                bw = max(25.0, 0.025 * fk)
                i0 = max(1, int(math.floor((fk - bw) / df)))
                i1 = min(len(pwr_col), int(math.ceil((fk + bw) / df)) + 1)
                pk_i = i0 + int(np.argmax(pwr_col[i0:i1]))
                p_sum = float(np.sum(pwr_col[max(1, pk_i - 1):min(len(pwr_col), pk_i + 2)]))
                hf.append(fk)
                hdb.append(10.0 * math.log10(max(p_sum, 1e-20)))
            if len(hf) >= 4:
                hf_a = np.array(hf)
                hdb_a = np.array(hdb) - interp_raw_harm(midis, raw_harm, f0, hf_a)
                h_f.extend(hf_a.tolist())
                h_v.extend(hdb_a.tolist())

        h_f = np.array(h_f)
        h_v = np.array(h_v)
        hg = np.full(len(grid), np.nan)
        for j in range(len(grid)):
            rel = 0.055 if grid[j] < 700.0 else 0.10
            m = (h_f >= grid[j] * (1.0 - rel)) & (h_f <= grid[j] * (1.0 + rel))
            if np.sum(m) >= 5:
                hg[j] = float(np.median(h_v[m]))
        min_f = float(np.percentile(f0_hz[v_idx], 5))
        cg = np.interp(grid, freqs_stft[c_den > 0], c_num[c_den > 0] / c_den[c_den > 0], left=np.nan, right=np.nan)
        cg[grid < 1.45 * min_f] = np.nan

        m_al = (grid >= 450.0) & (grid <= 5000.0) & ~np.isnan(hg)
        if np.any(m_al):
            hg -= np.mean(hg[m_al])
        m_alc = (grid >= 450.0) & (grid <= 5000.0) & ~np.isnan(cg)
        if np.any(m_alc):
            cg -= np.mean(cg[m_alc])

        all_h.append(hg)
        all_c.append(cg)
        all_w.append(weight)
        per_file_summary[name] = {
            "voiced_frames": int(len(v_idx)),
            "median_f0_hz": round(float(np.median(f0_hz[v_idx])), 2),
        }

    all_h = np.array(all_h)
    all_c = np.array(all_c)
    w_arr = np.array(all_w)[:, None]

    comb_h = np.nansum(all_h * (w_arr * ~np.isnan(all_h)), axis=0) / np.maximum(
        np.sum(w_arr * ~np.isnan(all_h), axis=0), 1e-9
    )
    comb_c = np.nansum(all_c * (w_arr * ~np.isnan(all_c)), axis=0) / np.maximum(
        np.sum(w_arr * ~np.isnan(all_c), axis=0), 1e-9
    )
    has_h = np.sum(w_arr * ~np.isnan(all_h), axis=0) > 0
    has_c = np.sum(w_arr * ~np.isnan(all_c), axis=0) > 0
    comb = np.where((grid >= 580.0) & has_c & has_h, 0.35 * comb_h + 0.65 * comb_c, np.where(has_h, comb_h, comb_c))
    ok = has_h | has_c
    comb = np.interp(grid, grid[ok], comb[ok])

    # Smooth lightly in log-frequency so single-bin gaps become physically continuous
    log_g = np.log2(grid)
    sig_oct = np.where(grid < 350.0, 0.06, np.where(grid < 700.0, 0.08, 0.12))
    W_s = np.exp(-0.5 * ((log_g[:, None] - log_g[None, :]) / sig_oct[:, None]) ** 2)
    W_s /= W_s.sum(axis=1, keepdims=True)
    target_smooth = W_s @ comb
    mask = (grid >= 265.0) & (grid <= 10500.0)
    target_smooth -= np.mean(target_smooth[mask])
    return target_smooth, per_file_summary


def extract_wind_transfer_function(refs, grid):
    """Extract pitch-normalized real acoustic envelope and -6dB/oct source-deconvolved
    bell/bore radiation target from Iowa MIS wind/brass recordings."""
    freqs_stft = np.fft.rfftfreq(N_FFT, T_S)
    df = FS / N_FFT
    all_h, all_c, all_w = [], [], []
    per_file_summary = {}

    for name, rel_path, weight in refs:
        path = os.path.join(REPO_ROOT, rel_path)
        audio, sr = load_wav(path)
        if sr != int(FS):
            raise ValueError(f"Expected 48 kHz WAV for {path}, got {sr}")
        spec_mag, mono = stft_mag_and_mono(audio)
        f0_hz, voicing = track_f0_aligned(mono, sr, spec_mag.shape[1])
        frame_db = frame_rms_db_aligned(audio, spec_mag.shape[1])
        pk_db = float(np.percentile(frame_db, 95))
        v_idx = np.flatnonzero((voicing >= 0.72) & (f0_hz >= 250.0) & (f0_hz <= 1000.0) & (frame_db >= pk_db - 22.0))

        c_num = np.zeros_like(freqs_stft)
        c_den = np.zeros_like(freqs_stft)
        h_f, h_v = [], []
        lifter_cache = {}

        for t in v_idx:
            f0 = float(f0_hz[t])
            q_cut = int(np.clip(int(0.80 * sr / max(f0, 50.0)), 8, N_FFT // 4))
            lifter = lifter_cache.get(q_cut)
            if lifter is None:
                lifter = smooth_low_time_lifter(N_FFT, q_cut)
                lifter_cache[q_cut] = lifter
            env_db = SCALE_DB * np.fft.rfft(np.fft.irfft(np.log(spec_mag[:, t] + 1e-9), n=N_FFT) * lifter, n=N_FFT).real
            align = (freqs_stft >= max(650.0, 1.45 * f0)) & (freqs_stft <= 6000.0)
            off = float(np.mean(env_db[align])) if np.any(align) else 0.0
            valid = (freqs_stft >= 1.45 * f0) & (freqs_stft <= 11500.0)
            c_num[valid] += (env_db - off)[valid]
            c_den[valid] += 1.0

            pwr_col = spec_mag[:, t] ** 2
            hf, hdb = [], []
            for k in range(1, 30):
                fk = k * f0
                if fk > 11000.0:
                    break
                bw = max(25.0, 0.025 * fk)
                i0 = max(1, int(math.floor((fk - bw) / df)))
                i1 = min(len(pwr_col), int(math.ceil((fk + bw) / df)) + 1)
                pk_i = i0 + int(np.argmax(pwr_col[i0:i1]))
                p_sum = float(np.sum(pwr_col[max(1, pk_i - 1):min(len(pwr_col), pk_i + 2)]))
                hf.append(fk)
                hdb.append(10.0 * math.log10(max(p_sum, 1e-20)))
            if len(hf) >= 4:
                hf_a = np.array(hf)
                hdb_a = np.array(hdb)
                m_al = (hf_a >= 650.0) & (hf_a <= 6000.0)
                if np.any(m_al):
                    hdb_a -= float(np.mean(hdb_a[m_al]))
                h_f.extend(hf_a.tolist())
                h_v.extend(hdb_a.tolist())

        h_f = np.array(h_f)
        h_v = np.array(h_v)
        hg = np.full(len(grid), np.nan)
        for j in range(len(grid)):
            m = (h_f >= grid[j] * 0.88) & (h_f <= grid[j] * 1.13)
            if np.sum(m) >= 5:
                hg[j] = float(np.median(h_v[m]))
        min_f = float(np.percentile(f0_hz[v_idx], 5))
        cg = np.interp(grid, freqs_stft[c_den > 0], c_num[c_den > 0] / c_den[c_den > 0], left=np.nan, right=np.nan)
        cg[grid < 1.45 * min_f] = np.nan
        # Interpolate harmonic gaps cleanly across 450..780 Hz (between H1 and H2 of A4/G4)
        ok_h = ~np.isnan(hg)
        if np.any(ok_h):
            hg = np.interp(grid, grid[ok_h], hg[ok_h], left=np.nan, right=np.nan)

        all_h.append(hg)
        all_c.append(cg)
        all_w.append(weight)
        per_file_summary[name] = {
            "voiced_frames": int(len(v_idx)),
            "median_f0_hz": round(float(np.median(f0_hz[v_idx])), 2),
        }

    all_h = np.array(all_h)
    all_c = np.array(all_c)
    w_arr = np.array(all_w)[:, None]
    comb_h = np.nansum(all_h * (w_arr * ~np.isnan(all_h)), axis=0) / np.maximum(
        np.sum(w_arr * ~np.isnan(all_h), axis=0), 1e-9
    )
    comb_c = np.nansum(all_c * (w_arr * ~np.isnan(all_c)), axis=0) / np.maximum(
        np.sum(w_arr * ~np.isnan(all_c), axis=0), 1e-9
    )
    has_h = np.sum(w_arr * ~np.isnan(all_h), axis=0) > 0
    has_c = np.sum(w_arr * ~np.isnan(all_c), axis=0) > 0
    comb = np.where((grid >= 750.0) & has_c & has_h, 0.35 * comb_h + 0.65 * comb_c, np.where(has_h, comb_h, comb_c))
    ok = has_h | has_c
    comb = np.interp(grid, grid[ok], comb[ok])

    log_g = np.log2(grid)
    W_s = np.exp(-0.5 * ((log_g[:, None] - log_g[None, :]) / 0.11) ** 2)
    W_s /= W_s.sum(axis=1, keepdims=True)
    env_db = W_s @ comb
    env_db -= np.mean(env_db)
    # Source-deconvolved bell/bore transfer function removing canonical -6 dB/oct excitation tilt
    rad_db = env_db + 20.0 * np.log10(grid / 1000.0)
    rad_db -= np.mean(rad_db)
    return env_db, rad_db, per_file_summary


# ---------------------------------------------------------------------- Current table parser
def parse_solo_violin_table():
    txt = open(BODY_MODES_PATH, "r", encoding="utf-8").read()
    m_block = re.search(r"pub static SOLO_VIOLIN:.*?direct:\s*\[([^\]]+)\],\s*modes:\s*&\[(.*?)\],\s*\};", txt, re.S)
    if not m_block:
        raise RuntimeError("Could not parse SOLO_VIOLIN from src/body_modes.rs")
    direct = [float(x) for x in m_block.group(1).split(",")]
    modes = []
    for m in re.finditer(
        r"Mode\s*\{\s*f:\s*([^,]+),\s*q:\s*([^,]+),\s*m:\s*\[([^,]+),\s*([^\]]+)\],\s*s:\s*\[([^,]+),\s*([^\]]+)\]\s*\}",
        m_block.group(2),
    ):
        modes.append(tuple(float(m.group(i)) for i in range(1, 7)))
    return direct, modes


def eval_body_table(freqs_hz, modes_list, direct_ms):
    w = TWO_PI * freqs_hz / FS
    z1 = np.exp(-1j * w)
    z2 = z1 * z1
    hm = np.full_like(freqs_hz, direct_ms[0], dtype=np.complex128)
    hs = np.full_like(freqs_hz, direct_ms[1], dtype=np.complex128)
    for f, q, am, cm, as_, cs in modes_list:
        alpha = math.pi * f / q
        wd = math.sqrt(max((TWO_PI * f) ** 2 - alpha * alpha, 1.0))
        r = math.exp(-alpha * T_S)
        c, s = math.cos(wd * T_S), math.sin(wd * T_S)
        den = 1.0 - 2.0 * r * c * z1 + r * r * z2
        hm += (am + r * (-am * c + cm * s) * z1) / den
        hs += (as_ + r * (-as_ * c + cs * s) * z1) / den
    return hm, hs, np.sqrt(np.abs(hm) ** 2 + 0.5 * np.abs(hs) ** 2)


# ---------------------------------------------------------------------- Differentiable 96-mode violin optimizer
def violin_forward_and_grad(f_m, q_m, a_m, c_m, d0, z1, z2, target_db, fit_mask, fit_wt, target_rms, rms_mask):
    alpha = np.pi * f_m / q_m
    wd = np.sqrt(np.maximum((TWO_PI * f_m) ** 2 - alpha * alpha, 1.0))
    r = np.exp(-alpha * T_S)
    cos_w = np.cos(wd * T_S)
    sin_w = np.sin(wd * T_S)
    a1 = -2.0 * r * cos_w
    a2 = r * r
    cm0 = a_m
    cm1 = r * (-a_m * cos_w + c_m * sin_w)

    D = 1.0 + a1[:, None] * z1[None, :] + a2[:, None] * z2[None, :]
    Hm = (cm0[:, None] + cm1[:, None] * z1[None, :]) / D
    H = d0 + np.sum(Hm, axis=0)
    mag = np.abs(H)
    log_mag_db = SCALE_DB * np.log(np.maximum(mag, 1e-12))

    err = log_mag_db - target_db
    err_c = err - np.mean(err[fit_mask])
    delta = 0.20
    abs_e = np.abs(err_c)
    loss_spec = float(np.sum(fit_wt * np.where(abs_e <= delta, 0.5 * err_c ** 2 / delta, abs_e - 0.5 * delta)))

    rms_cur = math.sqrt(float(np.mean(mag[rms_mask] ** 2)))
    loss_rms = 2500.0 * (rms_cur - target_rms) ** 2
    M = len(f_m)
    loss_l2 = 1.2e4 * float(np.mean(a_m ** 2 + c_m ** 2))
    loss_q = 2.0e-4 * float(np.mean(np.where(f_m > 2500.0, np.maximum(q_m - 26.0, 0.0) ** 2, 0.0)))
    # Physical causality: avoid artificial t=0 delta bypass (d0 + sum(a_m)) so impulse energy
    # radiates through resonant wood decay for n >= 1 rather than piling into n = 0.
    h0 = float(d0 + np.sum(a_m))
    w_h0 = 400.0
    loss_h0 = w_h0 * (h0 * h0)
    total_loss = loss_spec + loss_rms + loss_l2 + loss_q + loss_h0

    dloss_derr_c = fit_wt * np.where(abs_e <= delta, err_c / delta, np.sign(err_c))
    dloss_derr = dloss_derr_c - np.sum(dloss_derr_c) * (fit_mask.astype(np.float64) / np.sum(fit_mask))
    dloss_dmag = dloss_derr * SCALE_DB / np.maximum(mag, 1e-12)
    dloss_dmag += np.where(
        rms_mask,
        5000.0 * (rms_cur - target_rms) * (mag / (np.sum(rms_mask) * max(rms_cur, 1e-12))),
        0.0,
    )

    G = dloss_dmag * (H / np.maximum(mag, 1e-12))
    Gc = np.conj(G)[None, :]
    g_h0 = 2.0 * w_h0 * h0
    g_d0 = float(np.sum(np.real(G))) + g_h0
    g_a = np.sum(np.real(Gc * (1.0 - r[:, None] * cos_w[:, None] * z1[None, :]) / D), axis=1) + (2.4e4 / M) * a_m + g_h0
    g_c = np.sum(np.real(Gc * (r[:, None] * sin_w[:, None] * z1[None, :]) / D), axis=1) + (2.4e4 / M) * c_m

    dH_dr = (
        ((-a_m * cos_w + c_m * sin_w)[:, None] * z1[None, :])
        - Hm * (-2.0 * cos_w[:, None] * z1[None, :] + 2.0 * r[:, None] * z2[None, :])
    ) / D
    dH_dwt = (
        (r * (a_m * sin_w + c_m * cos_w))[:, None] * z1[None, :]
        - Hm * (2.0 * r[:, None] * sin_w[:, None] * z1[None, :])
    ) / D
    g_r = np.sum(np.real(Gc * dH_dr), axis=1)
    g_wt = np.sum(np.real(Gc * dH_dwt), axis=1)

    dr_dalpha = -T_S * r
    dwd_dalpha = -alpha / wd
    dalpha_df = np.pi / q_m
    dalpha_dq = -np.pi * f_m / (q_m * q_m)
    dwd_df = (4.0 * np.pi ** 2 * f_m / wd) + dwd_dalpha * dalpha_df
    dwd_dq = dwd_dalpha * dalpha_dq

    g_f = g_r * (dr_dalpha * dalpha_df) + g_wt * (T_S * dwd_df)
    g_q = (
        g_r * (dr_dalpha * dalpha_dq)
        + g_wt * (T_S * dwd_dq)
        + np.where(f_m > 2500.0, (4.0e-4 / M) * np.maximum(q_m - 26.0, 0.0), 0.0)
    )
    return total_loss, log_mag_db, rms_cur, (g_f, g_q, g_a, g_c, g_d0)


def fit_violin_96_modes(grid, target_db, old_rms_lin, old_side_ratio):
    """Differentiable Adam optimization of 96 passive wood/air modes (265 Hz .. 10.5 kHz)."""
    M = 96
    # Dense anchoring around A0 (~275), CBR/B1- (~400..470), B1+ (~530), midrange fill, bridge hill (~2.1-2.8k), smooth HF forest (>2.5k)
    f_low = np.array([
        267.0, 274.5, 282.0, 294.0, 314.0, 340.0, 370.0, 402.0,
        432.0, 456.0, 472.0, 495.0, 522.0, 545.0, 580.0, 625.0,
        675.0, 730.0, 790.0, 855.0, 925.0, 1000.0, 1080.0, 1165.0,
        1255.0, 1350.0, 1450.0, 1555.0, 1665.0, 1780.0, 1900.0, 2025.0,
        2155.0, 2290.0, 2430.0,
    ])
    f_high = np.geomspace(2550.0, 10450.0, M - len(f_low))
    f_init = np.concatenate([f_low, f_high])
    f_lo = np.maximum(265.0, f_init * 0.935)
    f_hi = np.minimum(10500.0, f_init * 1.065)
    q_lo, q_hi = 10.0, 55.0

    # Combine log-grid (dense modal detail) + linear-grid (exact Parseval RMS matching + anti-ripple between HF modes)
    freqs_lin = np.linspace(200.0, 12000.0, 512)
    freqs_all = np.concatenate([grid, freqs_lin])
    tgt_all = np.concatenate([target_db, np.interp(freqs_lin, grid, target_db)])
    w_all = TWO_PI * freqs_all / FS
    z1 = np.exp(-1j * w_all)
    z2 = z1 * z1

    n_log = len(grid)
    is_log = np.arange(len(freqs_all)) < n_log
    fit_mask = (freqs_all >= 215.0) & (freqs_all <= 10800.0)
    fit_wt = np.where(
        is_log,
        np.where((freqs_all >= 265.0) & (freqs_all <= 10500.0), 1.0, 0.35),
        0.25,
    ) * fit_mask
    fit_wt /= np.sum(fit_wt)
    rms_mask = (~is_log) & (freqs_all >= 200.0) & (freqs_all <= 12000.0)

    u_f = np.zeros(M)
    q_init = np.where(f_init < 600.0, 20.0, np.where(f_init < 2500.0, 22.0, 15.5))
    u_q = logit((q_init - q_lo) / (q_hi - q_lo))
    sgn = np.where(np.arange(M) % 2 == 0, 1.0, -1.0)
    a_m = sgn * 1.2e-4 * np.where(f_init < 600.0, 0.6, 1.0)
    c_m = -sgn * 1.2e-4 * np.where(f_init < 600.0, 0.8, 1.0)
    u_d0 = np.array([math.log(9.0e-4)])  # direct path bounded positive ~0.3..1.4e-3

    params = [u_f, u_q, a_m, c_m, u_d0]
    m_ad = [np.zeros_like(p) for p in params]
    v_ad = [np.zeros_like(p) for p in params]
    lrs = [0.022, 0.030, 2.2e-5, 2.2e-5, 0.025]
    steps = 2800

    for step in range(1, steps + 1):
        uf, uq, am, cm, ud = params
        sf = sigmoid(uf)
        sq = sigmoid(uq)
        fm = f_lo + (f_hi - f_lo) * sf
        qm = q_lo + (q_hi - q_lo) * sq
        d0_sig = sigmoid(ud[0])
        d0 = float(3.0e-4 + (1.4e-3 - 3.0e-4) * d0_sig)

        _, log_db, _, (gf, gq, ga, gc, gd0) = violin_forward_and_grad(
            fm, qm, am, cm, d0, z1, z2, tgt_all, fit_mask, fit_wt, old_rms_lin, rms_mask
        )

        g_uf = gf * (f_hi - f_lo) * sf * (1.0 - sf)
        g_uq = gq * (q_hi - q_lo) * sq * (1.0 - sq)
        g_ud = np.array([gd0 * (1.4e-3 - 3.0e-4) * d0_sig * (1.0 - d0_sig)])
        grads = [g_uf, g_uq, ga, gc, g_ud]

        lr_s = 0.08 + 0.92 * 0.5 * (1.0 + math.cos(math.pi * step / steps))
        for i in range(len(params)):
            m_ad[i] = 0.9 * m_ad[i] + 0.1 * grads[i]
            v_ad[i] = 0.999 * v_ad[i] + 0.001 * (grads[i] ** 2)
            mh = m_ad[i] / (1.0 - 0.9 ** step)
            vh = v_ad[i] / (1.0 - 0.999 ** step)
            params[i] = params[i] - (lrs[i] * lr_s) * mh / (np.sqrt(vh) + 1e-8)

    uf, uq, am, cm, ud = params
    fm = f_lo + (f_hi - f_lo) * sigmoid(uf)
    qm = q_lo + (q_hi - q_lo) * sigmoid(uq)
    d0 = float(3.0e-4 + (1.4e-3 - 3.0e-4) * sigmoid(ud[0]))

    # Sort modes strictly ascending by frequency
    order = np.argsort(fm)
    fm, qm, am, cm = fm[order], qm[order], am[order], cm[order]

    # Solve directional side-channel (as_m, cs_m, ds) via closed-form ridge least squares
    # against frequency-modulated multipole radiation pattern (~5.8% RMS side/mid, <=1.1 dB L/R diff everywhere)
    freqs_s = np.concatenate([np.geomspace(120.0, 12000.0, 180), freqs_lin])
    w_s = TWO_PI * freqs_s / FS
    z1_s = np.exp(-1j * w_s)
    z2_s = z1_s * z1_s
    alpha_s = np.pi * fm / qm
    wd_s = np.sqrt(np.maximum((TWO_PI * fm) ** 2 - alpha_s ** 2, 1.0))
    r_s = np.exp(-alpha_s * T_S)
    c_s, s_s = np.cos(wd_s * T_S), np.sin(wd_s * T_S)
    D_s = 1.0 + (-2.0 * r_s * c_s)[:, None] * z1_s[None, :] + (r_s * r_s)[:, None] * z2_s[None, :]
    Hm_s = d0 + np.sum(((am[:, None] + (r_s * (-am * c_s + cm * s_s))[:, None] * z1_s[None, :]) / D_s), axis=0)

    dipole = 1.0 / (1.0 + (360.0 / freqs_s) ** 2)
    target_pan = old_side_ratio * 1.35 * dipole * np.sin(1.9 * np.log2(np.maximum(freqs_s, 120.0) / 520.0))
    target_phase = np.exp(1j * 0.30 * np.cos(1.4 * np.log2(np.maximum(freqs_s, 120.0) / 420.0)))
    Hs_tgt = target_pan * target_phase * Hm_s

    # Basis columns for [ds, as_0..as_{M-1}, cs_0..cs_{M-1}] weighted inversely by |Hm|
    # so L/R balance stays tight even in the sub-A0 rolloff (< 265 Hz).
    row_w = 1.0 / np.maximum(np.abs(Hm_s), 2.5e-3)
    Phi_a = (1.0 - (r_s * c_s)[:, None] * z1_s[None, :]) / D_s  # (M, K)
    Phi_c = ((r_s * s_s)[:, None] * z1_s[None, :]) / D_s        # (M, K)
    Phi_cpx = np.vstack([np.ones((1, len(freqs_s)), dtype=np.complex128), Phi_a, Phi_c]).T  # (K, 1+2M)
    Phi_w = Phi_cpx * row_w[:, None]
    Hs_w = Hs_tgt * row_w
    A_real = np.vstack([np.real(Phi_w), np.imag(Phi_w)])
    b_real = np.concatenate([np.real(Hs_w), np.imag(Hs_w)])
    ata = A_real.T @ A_real
    reg_scale = float(np.mean(np.diag(ata))) * 2.0e-3
    reg = max(reg_scale, 1.0e-3) * np.eye(1 + 2 * M)
    reg[0, 0] = max(reg_scale * 4.0, 1.0e-2)
    theta_s = np.linalg.solve(ata + reg, A_real.T @ b_real)
    ds = float(theta_s[0])
    as_m = theta_s[1:1 + M]
    cs_m = theta_s[1 + M:]

    # Calibrate overall side RMS to match old_side_ratio exactly
    Hs_fit = ds + np.sum(as_m[:, None] * Phi_a + cs_m[:, None] * Phi_c, axis=0)
    cur_side_ratio = math.sqrt(float(np.mean(np.abs(Hs_fit) ** 2))) / max(math.sqrt(float(np.mean(np.abs(Hm_s) ** 2))), 1e-12)
    if cur_side_ratio > 1e-9:
        s_scale = old_side_ratio / cur_side_ratio
        as_m *= s_scale
        cs_m *= s_scale
        ds *= s_scale

    # Exact post-export RMS calibration matching linear [200..12000 Hz] RMS(|H|) of current SOLO_VIOLIN
    modes_list = [(float(fm[i]), float(qm[i]), float(am[i]), float(cm[i]), float(as_m[i]), float(cs_m[i])) for i in range(M)]
    _, _, mag_lin = eval_body_table(freqs_lin, modes_list, [d0, ds])
    rms_lin_cur = math.sqrt(float(np.mean(mag_lin ** 2)))
    gain = old_rms_lin / max(rms_lin_cur, 1e-12)
    am *= gain
    cm *= gain
    as_m *= gain
    cs_m *= gain
    d0 *= gain
    ds *= gain
    modes_list = [(float(fm[i]), float(qm[i]), float(am[i]), float(cm[i]), float(as_m[i]), float(cs_m[i])) for i in range(M)]
    return [d0, ds], modes_list


# ---------------------------------------------------------------------- Differentiable 16-mode pole-residue optimizer
def pole_residue_forward_and_grad(f_m, q_m, A_m, B_m, z0, s_k, target_db):
    alpha = np.pi * f_m / q_m
    omega = TWO_PI * f_m
    D = s_k[None, :] ** 2 + 2.0 * alpha[:, None] * s_k[None, :] + (alpha ** 2 + omega ** 2)[:, None]
    N = 2.0 * (A_m[:, None] * (s_k[None, :] + alpha[:, None]) - (B_m * omega)[:, None])
    Hm = N / D
    H = z0 + np.sum(Hm, axis=0)
    mag = np.abs(H)
    log_db = SCALE_DB * np.log(np.maximum(mag, 1e-12))

    err = log_db - target_db
    err_c = err - np.mean(err)
    delta = 0.25
    abs_e = np.abs(err_c)
    loss_spec = float(np.mean(np.where(abs_e <= delta, 0.5 * err_c ** 2 / delta, abs_e - 0.5 * delta)))
    # Mild residue L2 to keep poles/residues well-conditioned
    loss_l2 = 1.0e-7 * float(np.mean(A_m ** 2 + B_m ** 2))
    loss = loss_spec + loss_l2

    dloss_dc = np.where(abs_e <= delta, err_c / delta, np.sign(err_c)) / len(target_db)
    dloss_de = dloss_dc - np.mean(dloss_dc)
    dloss_dmag = dloss_de * SCALE_DB / np.maximum(mag, 1e-12)
    G = dloss_dmag * (H / np.maximum(mag, 1e-12))
    Gc = np.conj(G)[None, :]

    M = len(f_m)
    g_z0 = float(np.sum(np.real(G)))
    g_A = np.sum(np.real(Gc * (2.0 * (s_k[None, :] + alpha[:, None]) / D)), axis=1) + (2.0e-7 / M) * A_m
    g_B = np.sum(np.real(Gc * (-2.0 * omega[:, None] / D)), axis=1) + (2.0e-7 / M) * B_m
    g_al = np.sum(np.real(Gc * (2.0 * A_m[:, None] - 2.0 * Hm * (s_k[None, :] + alpha[:, None])) / D), axis=1)
    g_om = np.sum(np.real(Gc * (-2.0 * B_m[:, None] - 2.0 * Hm * omega[:, None]) / D), axis=1)

    g_f = g_al * (np.pi / q_m) + g_om * TWO_PI
    g_q = g_al * (-np.pi * f_m / (q_m * q_m))
    return loss, log_db - np.mean(log_db), float(np.mean(np.abs(err_c))), (g_f, g_q, g_A, g_B, g_z0)


def fit_16_pole_residue_target(grid, target_db):
    """Fit 16-mode continuous-to-bilinear pole-residue transfer bank."""
    M = 16
    f_init = np.geomspace(380.0, 9600.0, M)
    f_lo = np.maximum(200.0, f_init * 0.80)
    f_hi = np.minimum(11000.0, f_init * 1.25)
    q_lo, q_hi = 2.0, 45.0

    u_f = np.zeros(M)
    u_q = logit((np.full(M, 8.0) - q_lo) / (q_hi - q_lo))
    A_p = np.where(np.arange(M) % 2 == 0, 120.0, -120.0)
    B_p = np.zeros(M)
    z0_p = np.array([0.4])
    params = [u_f, u_q, A_p, B_p, z0_p]
    lrs = [0.03, 0.04, 25.0, 25.0, 0.04]

    s_k = 1j * C_T * np.tan(np.pi * grid / FS)
    m_ad = [np.zeros_like(p) for p in params]
    v_ad = [np.zeros_like(p) for p in params]
    steps = 2200

    for step in range(1, steps + 1):
        uf, uq, Am, Bm, pz = params
        sf = sigmoid(uf)
        sq = sigmoid(uq)
        fm = f_lo + (f_hi - f_lo) * sf
        qm = q_lo + (q_hi - q_lo) * sq
        z0 = float(pz[0])

        _, _, _, (gf, gq, gA, gB, gz0) = pole_residue_forward_and_grad(fm, qm, Am, Bm, z0, s_k, target_db)
        g_uf = gf * (f_hi - f_lo) * sf * (1.0 - sf)
        g_uq = gq * (q_hi - q_lo) * sq * (1.0 - sq)
        grads = [g_uf, g_uq, gA, gB, np.array([gz0])]

        lr_s = 0.08 + 0.92 * 0.5 * (1.0 + math.cos(math.pi * step / steps))
        for i in range(len(params)):
            m_ad[i] = 0.9 * m_ad[i] + 0.1 * grads[i]
            v_ad[i] = 0.999 * v_ad[i] + 0.001 * (grads[i] ** 2)
            mh = m_ad[i] / (1.0 - 0.9 ** step)
            vh = v_ad[i] / (1.0 - 0.999 ** step)
            params[i] = params[i] - (lrs[i] * lr_s) * mh / (np.sqrt(vh) + 1e-8)

    uf, uq, Am, Bm, pz = params
    fm = f_lo + (f_hi - f_lo) * sigmoid(uf)
    qm = q_lo + (q_hi - q_lo) * sigmoid(uq)
    z0 = float(pz[0])
    order = np.argsort(fm)
    fm, qm, Am, Bm = fm[order], qm[order], Am[order], Bm[order]

    _, fit_db, l1_db, _ = pole_residue_forward_and_grad(fm, qm, Am, Bm, z0, s_k, target_db)

    # Normalize overall DC/passband scale to ~1.0 while exporting exact Bilinear TDF-II coefficients
    modes_out = []
    for i in range(M):
        f_i = float(fm[i])
        q_i = float(qm[i])
        alpha_i = math.pi * f_i / q_i
        omega_i = TWO_PI * f_i
        s2_i = alpha_i * alpha_i + omega_i * omega_i
        Ai = float(Am[i])
        Bi = float(Bm[i])
        gamma_i = Ai * alpha_i - Bi * omega_i
        d0_i = C_T * C_T + 2.0 * alpha_i * C_T + s2_i
        a1_i = 2.0 * (s2_i - C_T * C_T) / d0_i
        a2_i = (C_T * C_T - 2.0 * alpha_i * C_T + s2_i) / d0_i
        b0_i = 2.0 * (Ai * C_T + gamma_i) / d0_i
        b1_i = 4.0 * gamma_i / d0_i
        b2_i = 2.0 * (gamma_i - Ai * C_T) / d0_i
        modes_out.append({
            "f_hz": round(f_i, 3),
            "q": round(q_i, 3),
            "alpha": round(alpha_i, 4),
            "omega": round(omega_i, 4),
            "residue_re": round(Ai, 6),
            "residue_im": round(Bi, 6),
            "b0": round(b0_i, 8),
            "b1": round(b1_i, 8),
            "b2": round(b2_i, 8),
            "a1": round(a1_i, 8),
            "a2": round(a2_i, 8),
        })

    return {
        "z0": round(z0, 6),
        "l1_db": round(l1_db, 4),
        "fitted_db": [round(float(x), 3) for x in fit_db],
        "modes": modes_out,
    }


# ---------------------------------------------------------------------- End-to-End 3-Register Shared-Pole Fitter
def find_pms_bench_bin():
    target_dir = os.environ.get("CARGO_TARGET_DIR", os.path.join(REPO_ROOT, "target"))
    cand = os.path.join(target_dir, "release", "pms_bench")
    if os.path.isfile(cand) and os.access(cand, os.X_OK):
        return cand
    return None


def smoothstep_np(u):
    u = np.clip(u, 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def register_weights_for_midi(midi_val, anchors):
    n = len(anchors)
    w = [0.0] * n
    if midi_val <= anchors[0]:
        w[0] = 1.0
        return tuple(w)
    for k in range(n - 1):
        if midi_val < anchors[k + 1]:
            t = float(smoothstep_np((midi_val - anchors[k]) / max(anchors[k + 1] - anchors[k], 1e-6)))
            w[k] = 1.0 - t
            w[k + 1] = t
            return tuple(w)
    w[-1] = 1.0
    return tuple(w)


def parse_current_trumpet_bank():
    txt = open(TRUMPET_PATH, "r", encoding="utf-8").read()
    m_blk = re.search(r"// E2E-TRUMPET-BELL-BEGIN.*?// E2E-TRUMPET-BELL-END", txt, re.S)
    if not m_blk:
        return None
    blk = m_blk.group(0)
    anchors = [float(x) for x in re.search(r"TRUMPET_BELL_ANCHORS_MIDI:[^=]+=\s*\[([^\]]+)\]", blk).group(1).split(",")]
    poles = [(float(a), float(o)) for a, o in re.findall(r"\(\s*([^,\s]+)\s*,\s*([^)\s]+)\s*\)", re.search(r"TRUMPET_BELL_POLES:[^=]+=\s*\[(.*?)\];", blk, re.S).group(1))]
    z0 = [float(x) for x in re.search(r"TRUMPET_BELL_Z0:[^=]+=\s*\[([^\]]+)\]", blk).group(1).split(",")]
    m_res = re.search(r"TRUMPET_BELL_RESIDUES:[^=]+=\s*(.*?);\s*\n", blk, re.S).group(1).strip()
    if "; 16]; 3" in m_res:
        residues = [[(0.0, 0.0)] * 16 for _ in range(3)]
    else:
        rows = re.findall(r"\[(\s*\([^\]]+)\]", m_res)
        residues = [[(float(a), float(b)) for a, b in re.findall(r"\(\s*([^,\s]+)\s*,\s*([^)\s]+)\s*\)", row)] for row in rows[:3]]
    return {"anchors": anchors, "poles_al_om": poles, "z0": z0, "residues": residues}


def parse_current_sax_bank(const_name):
    txt = open(REED_PATH, "r", encoding="utf-8").read()
    m_blk = re.search(rf"const {const_name}: SaxModalBankData = SaxModalBankData \{{(.*?)\n\}};", txt, re.S)
    if not m_blk:
        return None
    blk = m_blk.group(1)
    anchors = [float(x) for x in re.search(r"anchors_midi:\s*\[([^\]]+)\]", blk).group(1).split(",")]
    n_reg = len(anchors)
    poles_fq = [(float(f), float(q)) for f, q in re.findall(r"\(\s*([^,\s]+)\s*,\s*([^)\s]+)\s*\)", re.search(r"poles:\s*\[(.*?)\],", blk, re.S).group(1))]
    poles_al_om = [(math.pi * f / q, TWO_PI * f) for f, q in poles_fq]
    z0 = [float(x) for x in re.search(r"z0:\s*\[([^\]]+)\]", blk).group(1).split(",")]
    m_res = re.search(r"residues:\s*(.*)", blk, re.S).group(1).strip()
    if "; 16];" in m_res:
        residues = [[(0.0, 0.0)] * 16 for _ in range(n_reg)]
    else:
        rows = re.findall(r"\[(\s*\([^\]]+)\]", m_res)
        residues = [[(float(a), float(b)) for a, b in re.findall(r"\(\s*([^,\s]+)\s*,\s*([^)\s]+)\s*\)", row)] for row in rows[:n_reg]]
    return {"anchors": anchors, "poles_al_om": poles_al_om, "z0": z0, "residues": residues}


def eval_current_bank_db(grid, bank, pb_lo=400.0, pb_hi=4000.0, target_anchors=None):
    """Evaluate exact 0-dB-passband-normalized discrete Bilinear magnitude (dB) at each anchor
    (resampling via smoothstep weights if target_anchors differs from bank['anchors'])."""
    n_out = len(target_anchors) if target_anchors is not None else (len(bank["anchors"]) if bank is not None else 3)
    if bank is None:
        return np.zeros((n_out, len(grid)), dtype=np.float64)
    s_k = 1j * C_T * np.tan(np.pi * grid / FS)
    al = np.array([p[0] for p in bank["poles_al_om"]], dtype=np.float64)
    om = np.array([p[1] for p in bank["poles_al_om"]], dtype=np.float64)
    D = s_k[None, :] ** 2 + 2.0 * al[:, None] * s_k[None, :] + (al ** 2 + om ** 2)[:, None]
    n_in = len(bank["anchors"])
    H_in = np.zeros((n_in, len(grid)), dtype=np.complex128)
    pb_mask = (grid >= pb_lo) & (grid <= pb_hi)
    for r in range(n_in):
        A = np.array([x[0] for x in bank["residues"][r]], dtype=np.float64)
        B = np.array([x[1] for x in bank["residues"][r]], dtype=np.float64)
        N = 2.0 * (A[:, None] * (s_k[None, :] + al[:, None]) - (B * om)[:, None])
        H = bank["z0"][r] + np.sum(N / D, axis=0)
        # Match Rust 0 dB passband RMS normalization before crossfading
        rms_pb = math.sqrt(float(np.mean(np.abs(H[pb_mask]) ** 2)))
        H_in[r] = H / max(rms_pb, 1e-9)
    out = np.zeros((n_out, len(grid)), dtype=np.float64)
    eval_anchors = target_anchors if target_anchors is not None else bank["anchors"]
    for idx_t, m_t in enumerate(eval_anchors):
        rw = register_weights_for_midi(m_t, bank["anchors"])
        H = np.zeros(len(grid), dtype=np.complex128)
        for r in range(n_in):
            if rw[r] != 0.0:
                H += rw[r] * H_in[r]
        db = SCALE_DB * np.log(np.maximum(np.abs(H), 1e-12))
        db -= float(np.mean(db[pb_mask]))
        out[idx_t] = db
    return out


def pole_residue_3reg_forward_and_grad(f_m, q_m, A_rm, B_rm, z0_r, s_k, targets_rk, fit_wt):
    """Analytical forward + backward pass for M shared poles + R register residue vectors,
    including midpoint phase-coherence loss at all R-1 adjacent midpoints 0.5*(H_r + H_{r+1})."""
    R, M = A_rm.shape
    alpha = np.pi * f_m / q_m
    omega = TWO_PI * f_m
    D = s_k[None, :] ** 2 + 2.0 * alpha[:, None] * s_k[None, :] + (alpha ** 2 + omega ** 2)[:, None]  # (M, K)
    Phi_A = 2.0 * (s_k[None, :] + alpha[:, None]) / D  # (M, K)
    Phi_B = (-2.0 * omega[:, None]) / D                # (M, K)

    # Compute the R anchor responses: H_reg shape (R, K)
    H_reg = z0_r[:, None] + A_rm @ Phi_A + B_rm @ Phi_B  # (R, K)

    # Evaluation slices: R anchors (w=1.0) + (R-1) adjacent midpoints (w=0.5) for phase coherence
    slices = []
    for r in range(R):
        slices.append((H_reg[r], targets_rk[r], 1.0, [(r, 1.0)]))
    for r in range(R - 1):
        slices.append((0.5 * (H_reg[r] + H_reg[r + 1]), 0.5 * (targets_rk[r] + targets_rk[r + 1]), 0.5, [(r, 0.5), (r + 1, 0.5)]))

    delta = 0.20
    loss_spec = 0.0
    l1_anchors = []
    fit_db_anchors = []
    G_reg = np.zeros_like(H_reg)  # dloss / dH_reg (complex, shape (R, K))

    for idx_s, (H, tgt, sw, coefs) in enumerate(slices):
        mag = np.abs(H)
        log_db = SCALE_DB * np.log(np.maximum(mag, 1e-12))
        err = log_db - tgt
        err_c = err - float(np.sum(fit_wt * err))
        abs_e = np.abs(err_c)
        loss_spec += sw * float(np.sum(fit_wt * np.where(abs_e <= delta, 0.5 * err_c ** 2 / delta, abs_e - 0.5 * delta)))
        if idx_s < R:
            l1_anchors.append(float(np.sum(fit_wt * abs_e)))
            fit_db_anchors.append(log_db - float(np.sum(fit_wt * log_db)))

        dloss_dc = sw * fit_wt * np.where(abs_e <= delta, err_c / delta, np.sign(err_c))
        dloss_de = dloss_dc - float(np.sum(dloss_dc)) * fit_wt
        dloss_dmag = dloss_de * SCALE_DB / np.maximum(mag, 1e-12)
        G = dloss_dmag * (H / np.maximum(mag, 1e-12))
        for r_idx, c_val in coefs:
            G_reg[r_idx] += c_val * G

    w_l2 = 1.5e-7
    w_diff = 6.0e-7
    loss_l2 = w_l2 * float(np.mean(A_rm ** 2 + B_rm ** 2))
    dA = A_rm[1:] - A_rm[:-1]  # (R-1, M)
    dB = B_rm[1:] - B_rm[:-1]  # (R-1, M)
    loss_diff = w_diff * float(np.sum(dA ** 2 + dB ** 2) / (M * max(R - 1, 1)))
    total_loss = loss_spec + loss_l2 + loss_diff

    g_z0 = np.sum(np.real(G_reg), axis=1)
    Gc_reg = np.conj(G_reg)  # (R, K)
    g_A = np.real(Gc_reg @ Phi_A.T) + (2.0 * w_l2 / (R * M)) * A_rm
    g_B = np.real(Gc_reg @ Phi_B.T) + (2.0 * w_l2 / (R * M)) * B_rm
    c_diff = 2.0 * w_diff / (M * max(R - 1, 1))
    g_A[:-1] -= c_diff * dA
    g_A[1:] += c_diff * dA
    g_B[:-1] -= c_diff * dB
    g_B[1:] += c_diff * dB

    g_al = np.zeros(M, dtype=np.float64)
    g_om = np.zeros(M, dtype=np.float64)
    for r in range(R):
        Hm = (A_rm[r][:, None] * Phi_A + B_rm[r][:, None] * Phi_B)
        Gc = Gc_reg[r][None, :]
        g_al += np.sum(np.real(Gc * (2.0 * A_rm[r][:, None] - 2.0 * Hm * (s_k[None, :] + alpha[:, None])) / D), axis=1)
        g_om += np.sum(np.real(Gc * (-2.0 * B_rm[r][:, None] - 2.0 * Hm * omega[:, None]) / D), axis=1)

    g_f = g_al * (np.pi / q_m) + g_om * TWO_PI
    g_q = g_al * (-np.pi * f_m / (q_m * q_m))
    return total_loss, np.array(fit_db_anchors), l1_anchors, (g_f, g_q, g_A, g_B, g_z0)


def fit_3reg_shared_pole_residue(grid, targets_rk, anchors_midi, f_min_pole=180.0, f_max_pole=10500.0):
    """Differentiable Adam optimization of 16 shared poles + R register anchor residue tables."""
    R = len(anchors_midi)
    M = 16
    f_init = np.geomspace(max(200.0, f_min_pole), min(9800.0, f_max_pole), M)
    f_lo = np.maximum(f_min_pole, f_init * 0.78)
    f_hi = np.minimum(f_max_pole, f_init * 1.28)
    # Physical acoustic modal Q bounds (broad low-freq Q<=3.6 ensures rapid impulse decay <1e-6 even at 96 kHz)
    q_lo = np.full(M, 1.8)
    q_hi = np.where(f_init < 650.0, 3.6, np.where(f_init < 1600.0, 5.8, 8.5))

    u_f = np.zeros(M)
    u_q = logit((np.minimum(3.5, 0.5 * (q_lo + q_hi)) - q_lo) / (q_hi - q_lo))
    sgn = np.where(np.arange(M) % 2 == 0, 80.0, -80.0)
    A_rm = np.tile(sgn[None, :], (R, 1))
    B_rm = np.zeros((R, M), dtype=np.float64)
    z0_r = np.full(R, 0.8, dtype=np.float64)
    params = [u_f, u_q, A_rm, B_rm, z0_r]
    lrs = [0.025, 0.035, 30.0, 30.0, 0.04]

    s_k = 1j * C_T * np.tan(np.pi * grid / FS)
    fit_wt = np.where((grid >= 250.0) & (grid <= 9000.0), 1.0, 0.45)
    fit_wt /= np.sum(fit_wt)

    m_ad = [np.zeros_like(p) for p in params]
    v_ad = [np.zeros_like(p) for p in params]
    steps = 2600 if R >= 5 else 2400

    for step in range(1, steps + 1):
        uf, uq, Am, Bm, pz = params
        sf = sigmoid(uf)
        sq = sigmoid(uq)
        fm = f_lo + (f_hi - f_lo) * sf
        qm = q_lo + (q_hi - q_lo) * sq

        _, _, _, (gf, gq, gA, gB, gz0) = pole_residue_3reg_forward_and_grad(
            fm, qm, Am, Bm, pz, s_k, targets_rk, fit_wt
        )
        g_uf = gf * (f_hi - f_lo) * sf * (1.0 - sf)
        g_uq = gq * (q_hi - q_lo) * sq * (1.0 - sq)
        grads = [g_uf, g_uq, gA, gB, gz0]

        lr_s = 0.06 + 0.94 * 0.5 * (1.0 + math.cos(math.pi * step / steps))
        for i in range(len(params)):
            m_ad[i] = 0.9 * m_ad[i] + 0.1 * grads[i]
            v_ad[i] = 0.999 * v_ad[i] + 0.001 * (grads[i] ** 2)
            mh = m_ad[i] / (1.0 - 0.9 ** step)
            vh = v_ad[i] / (1.0 - 0.999 ** step)
            params[i] = params[i] - (lrs[i] * lr_s) * mh / (np.sqrt(vh) + 1e-8)

    uf, uq, Am, Bm, pz = params
    fm = f_lo + (f_hi - f_lo) * sigmoid(uf)
    qm = q_lo + (q_hi - q_lo) * sigmoid(uq)
    order = np.argsort(fm)
    fm, qm, Am, Bm = fm[order], qm[order], Am[:, order], Bm[:, order]
    _, fit_db_r, l1_r, _ = pole_residue_3reg_forward_and_grad(fm, qm, Am, Bm, pz, s_k, targets_rk, fit_wt)

    # Check all R-1 midpoint L1 errors as well
    alpha = np.pi * fm / qm
    omega = TWO_PI * fm
    D = s_k[None, :] ** 2 + 2.0 * alpha[:, None] * s_k[None, :] + (alpha ** 2 + omega ** 2)[:, None]
    Phi_A = 2.0 * (s_k[None, :] + alpha[:, None]) / D
    Phi_B = (-2.0 * omega[:, None]) / D
    H_reg = pz[:, None] + Am @ Phi_A + Bm @ Phi_B
    mid_l1 = []
    for a in range(R - 1):
        b = a + 1
        hm = 0.5 * (H_reg[a] + H_reg[b])
        dbm = SCALE_DB * np.log(np.maximum(np.abs(hm), 1e-12))
        tm = 0.5 * (targets_rk[a] + targets_rk[b])
        ec = (dbm - tm) - float(np.sum(fit_wt * (dbm - tm)))
        mid_l1.append(round(float(np.sum(fit_wt * np.abs(ec))), 4))

    poles_out = []
    for i in range(M):
        f_i, q_i = float(fm[i]), float(qm[i])
        poles_out.append({
            "f_hz": round(f_i, 3),
            "q": round(q_i, 3),
            "alpha": round(math.pi * f_i / q_i, 4),
            "omega": round(TWO_PI * f_i, 4),
        })
    regs_out = []
    for r in range(R):
        lbl = f"m{int(round(anchors_midi[r]))}" if R != 3 else ("low", "mid", "high")[r]
        regs_out.append({
            "label": lbl,
            "anchor_midi": float(anchors_midi[r]),
            "z0": round(float(pz[r]), 6),
            "l1_db": round(l1_r[r], 4),
            "target_db": [round(float(x), 3) for x in targets_rk[r]],
            "fitted_db": [round(float(x), 3) for x in fit_db_r[r]],
            "residues": [[round(float(Am[r, i]), 6), round(float(Bm[r, i]), 6)] for i in range(M)],
        })
    return {
        "anchors_midi": [float(x) for x in anchors_midi],
        "num_modes": M,
        "num_registers": R,
        "l1_anchors_db": [round(x, 4) for x in l1_r],
        "l1_midpoints_db": mid_l1,
        "poles": poles_out,
        "registers": regs_out,
    }


def measure_e2e_register_targets(inst_id, ref_specs, anchors_midi, grid, cur_bank_db, midi_range, cache_dir="/tmp/pms_diff_fit_e2e", prior_w=0.85, cross_smooth=True):
    """Render actual pms_bench audio on all references, measure comb-free per-file & per-register
    Real - PMS harmonic-envelope discrepancy, and apply closed-loop update on top of cur_bank_db."""
    bench_bin = find_pms_bench_bin()
    if bench_bin is None:
        raise RuntimeError("Missing target/release/pms_bench — build with `cargo build --release --bin pms_bench`")
    os.makedirs(cache_dir, exist_ok=True)
    sys.path.insert(0, os.path.join(REPO_ROOT, "tools", "bench"))
    import duplicate_cc0_solo as D

    R = len(anchors_midi)
    df = FS / N_FFT
    midi_lo, midi_hi = midi_range
    pb_mask = (grid >= 400.0) & (grid <= 4000.0)
    log_g = np.log2(grid)

    # Accumulate continuous, per-file/per-register-slice zero-mean curves (prevents cross-file comb spikes!)
    reg_num = np.zeros((R, len(grid)), dtype=np.float64)
    reg_den = np.zeros((R, len(grid)), dtype=np.float64)
    glob_num = np.zeros(len(grid), dtype=np.float64)
    glob_den = np.zeros(len(grid), dtype=np.float64)
    summary = {}

    def fit_slice_curve(samples):
        """Convert (freq, diff_db, wt) points from ONE recording slice into a continuous curve on grid."""
        if len(samples) < 12:
            return None, None
        arr = np.array(samples, dtype=np.float64)
        fs_a, ds_a, ws_a = arr[:, 0], arr[:, 1], arr[:, 2]
        f_lo_obs = float(np.percentile(fs_a, 2))
        f_hi_obs = float(np.percentile(fs_a, 98))
        raw = np.full(len(grid), np.nan)
        for j, fg in enumerate(grid):
            rel = 0.11 if fg < 700.0 else 0.12
            m = (fs_a >= fg * (1.0 - rel)) & (fs_a <= fg * (1.0 + rel))
            if np.sum(m) >= 5:
                vals, wts = ds_a[m], ws_a[m]
                idx = np.argsort(vals)
                vals, wts = vals[idx], wts[idx]
                cdf = np.cumsum(wts) / np.sum(wts)
                raw[j] = float(np.interp(0.5, cdf, vals))
        ok = ~np.isnan(raw)
        if np.sum(ok) < 6:
            return None, None
        # Smooth continuous interpolation across this slice's observed harmonic span
        curve = np.interp(grid, grid[ok], raw[ok])
        # Zero-mean across passband before blending across files
        curve -= float(np.mean(curve[pb_mask]))
        # Confidence mask: 1.0 inside observed harmonic span, smoothly tapering outside
        conf = np.ones(len(grid), dtype=np.float64)
        conf = np.where(grid < f_lo_obs, np.clip((grid / max(f_lo_obs, 1.0)) ** 3, 0.05, 1.0), conf)
        conf = np.where(grid > f_hi_obs, np.clip((f_hi_obs / np.maximum(grid, 1.0)) ** 2, 0.10, 1.0), conf)
        return curve, conf

    for name, rel_path, weight, dur_cap, room_val, cc11_peak, extra_ctrl in ref_specs:
        full_path = os.path.join(REPO_ROOT, rel_path)
        audio = D.load_wav_48k(full_path)
        n_samp = min(len(audio), int(round(dur_cap * FS)))
        real_norm = D.normalize_rms(audio[:n_samp], D.TARGET_RMS_DBFS)
        dur_s = len(real_norm) / FS

        perf = D.extract_performance(real_norm.mean(axis=1), midi_lo, midi_hi)
        wav_out = os.path.join(cache_dir, f"{inst_id}_{name}.wav")
        ev_out = os.path.join(cache_dir, f"{inst_id}_{name}.events")
        ctrl_overrides = {"room": room_val}
        if extra_ctrl:
            ctrl_overrides.update(extra_ctrl)
        cc11_ov = None
        if cc11_peak is not None:
            raw_cc = np.asarray(perf["cc11"], dtype=np.float64)
            p95 = float(np.percentile(raw_cc, 95)) if len(raw_cc) else 100.0
            scale_cc = float(cc11_peak) / max(p95, 1.0)
            cc11_ov = np.clip(np.rint(raw_cc * scale_cc), 1, 127).astype(int)
        script, _ = D.build_events(inst_id, dur_s, wav_out, perf, ctrl_overrides, cc11_override=cc11_ov)
        with open(ev_out, "w", encoding="utf-8") as f:
            f.write(script)
        subprocess.check_call([bench_bin, ev_out], stdout=subprocess.DEVNULL)

        pms_raw = D.load_wav_48k(wav_out)[:len(real_norm)]
        if len(pms_raw) < len(real_norm):
            pms_raw = np.pad(pms_raw, ((0, len(real_norm) - len(pms_raw)), (0, 0)))
        pms_norm = D.normalize_rms(pms_raw, D.rms_db(real_norm))

        mag_r, mono_r = stft_mag_and_mono(real_norm)
        mag_p, mono_p = stft_mag_and_mono(pms_norm)
        n_fr = min(mag_r.shape[1], mag_p.shape[1])
        mag_r, mag_p = mag_r[:, :n_fr], mag_p[:, :n_fr]

        f0_r, voc_r = track_f0_aligned(mono_r, FS, n_fr)
        f0_p, voc_p = track_f0_aligned(mono_p, FS, n_fr)
        rms_r = frame_rms_db_aligned(real_norm, n_fr)
        rms_p = frame_rms_db_aligned(pms_norm, n_fr)
        pk_r = float(np.percentile(rms_r, 95))

        valid_frames = np.flatnonzero(
            (voc_r >= 0.70)
            & (voc_p >= 0.55)
            & (f0_r >= 80.0)
            & (f0_p >= 80.0)
            & (rms_r >= pk_r - 20.0)
            & (rms_p >= pk_r - 26.0)
        )
        file_reg_samples = [[] for _ in range(R)]
        file_glob_samples = []
        matched = 0
        for t in valid_frames:
            fr = float(f0_r[t])
            fp = float(f0_p[t])
            if abs(12.0 * math.log2(fp / fr)) > 0.75:
                continue
            matched += 1
            midi_t = 69.0 + 12.0 * math.log2(fr / 440.0)
            rw = register_weights_for_midi(midi_t, anchors_midi)

            pr = mag_r[:, t] ** 2
            pp = mag_p[:, t] ** 2
            p_max_r = float(np.max(pr)) + 1e-18
            h_freqs, h_diffs = [], []
            for k in range(1, 30):
                fk = k * fr
                if fk > 10000.0:
                    break
                bw = max(28.0, 0.030 * fk)
                i0 = max(1, int(math.floor((fk - bw) / df)))
                i1 = min(len(pr), int(math.ceil((fk + bw) / df)) + 1)
                er = float(np.sum(pr[i0:i1]))
                ep = float(np.sum(pp[i0:i1]))
                # Require real harmonic to be at least -52 dB re frame peak (avoids fitting HF noise floor!)
                if er < p_max_r * 6e-6 and ep < p_max_r * 6e-6:
                    continue
                h_freqs.append(fk)
                h_diffs.append(10.0 * math.log10((er + 1e-12) / (ep + 1e-12)))

            if len(h_freqs) < 4:
                continue
            hf = np.array(h_freqs, dtype=np.float64)
            hd = np.array(h_diffs, dtype=np.float64)
            pb = (hf >= max(350.0, fr * 0.95)) & (hf <= 4500.0)
            if not np.any(pb):
                pb = np.ones_like(hf, dtype=bool)
            hd -= float(np.mean(hd[pb]))
            hd = np.clip(hd, -18.0, 18.0)

            for fk_val, dk_val in zip(hf, hd):
                file_glob_samples.append((fk_val, dk_val, 1.0))
                for r_idx in range(R):
                    if rw[r_idx] > 0.10:
                        file_reg_samples[r_idx].append((fk_val, dk_val, rw[r_idx]))

        c_glob, cf_glob = fit_slice_curve(file_glob_samples)
        if c_glob is not None:
            glob_num += weight * cf_glob * c_glob
            glob_den += weight * cf_glob
        for r_idx in range(R):
            c_r, cf_r = fit_slice_curve(file_reg_samples[r_idx])
            if c_r is not None:
                # Weight register slice proportionally to its fraction of matched frames
                frac = len(file_reg_samples[r_idx]) / max(len(file_glob_samples), 1)
                w_eff = weight * min(1.0, (0.75 * R) * frac)
                reg_num[r_idx] += w_eff * cf_r * c_r
                reg_den[r_idx] += w_eff * cf_r

        summary[name] = {
            "matched_frames": matched,
            "voiced_real_frames": int(len(valid_frames)),
            "median_midi": round(float(np.median(69.0 + 12.0 * np.log2(f0_r[valid_frames] / 440.0))), 2) if len(valid_frames) else 0.0,
        }

    if np.all(glob_den <= 1e-9):
        raise RuntimeError(f"No matched voiced harmonics for {inst_id}")
    glob_curve = glob_num / np.maximum(glob_den, 1e-9)

    # Smooth physical acoustic kernel on delta ONLY (never double-smooth cur_bank_db!)
    sig_oct = np.where(grid < 1200.0, 0.13, 0.12)
    W_s = np.exp(-0.5 * ((log_g[:, None] - log_g[None, :]) / sig_oct[:, None]) ** 2)
    W_s /= W_s.sum(axis=1, keepdims=True)

    targets_rk = np.zeros((R, len(grid)), dtype=np.float64)
    deltas_rk = np.zeros((R, len(grid)), dtype=np.float64)
    for r in range(R):
        raw_r = (reg_num[r] + prior_w * glob_curve) / (reg_den[r] + prior_w)
        # Taper high-frequency correction smoothly above 9.0 kHz to avoid chasing Nyquist noise
        hf_taper = np.where(grid > 9000.0, np.clip(1.0 - (grid - 9000.0) / 3500.0, 0.25, 1.0), 1.0)
        # Closed-loop step: full 1.0x when starting from unity, damped 0.80x during refinement
        step_alpha = 1.0 if float(np.max(np.abs(cur_bank_db[r]))) < 0.25 else 0.80
        delta_sm = step_alpha * (W_s @ (raw_r * hf_taper))
        delta_sm -= float(np.mean(delta_sm[pb_mask]))
        deltas_rk[r] = delta_sm

        tgt_sm = cur_bank_db[r] + delta_sm
        # Gentle sub-fundamental rolloff well below H1 (< 0.62 * anchor_f0) so H1 is never chopped
        anchor_f0 = 440.0 * (2.0 ** ((anchors_midi[r] - 69.0) / 12.0))
        sub_cut = 0.62 * anchor_f0
        tgt_sm = np.where(
            grid < sub_cut,
            np.minimum(tgt_sm, -5.0 * (1.0 - grid / sub_cut)),
            tgt_sm,
        )
        # Smooth physical bounds across passband & HF (prevents wild >11 dB per-anchor spikes)
        hi_cap = np.where(grid > 8500.0, 4.5 - 0.0012 * (grid - 8500.0), 10.5)
        tgt_sm = np.clip(tgt_sm, -11.5, hi_cap)
        tgt_sm -= float(np.mean(tgt_sm[pb_mask]))
        targets_rk[r] = tgt_sm

    # Gentle cross-register acoustic continuity smoothing for R >= 5 chromatic anchors
    if cross_smooth and R >= 5:
        sm_rk = targets_rk.copy()
        for r in range(R):
            if r == 0:
                sm_rk[r] = 0.82 * targets_rk[0] + 0.18 * targets_rk[1]
            elif r == R - 1:
                sm_rk[r] = 0.18 * targets_rk[R - 2] + 0.82 * targets_rk[R - 1]
            else:
                sm_rk[r] = 0.15 * targets_rk[r - 1] + 0.70 * targets_rk[r] + 0.15 * targets_rk[r + 1]
            sm_rk[r] -= float(np.mean(sm_rk[r, pb_mask]))
        targets_rk = sm_rk

    return targets_rk, deltas_rk, summary


def export_sax_banks_rust(alto_bank, tenor_bank):
    """Export N-register AltoSax + TenorSax banks into src/reed.rs ONLY (never touches src/trumpet.rs)."""
    reed_src = open(REED_PATH, "r", encoding="utf-8").read()
    def fmt_sax_const(const_name, bank):
        a = bank["anchors_midi"]
        z = [r["z0"] for r in bank["registers"]]
        a_str = ", ".join(f"{v:.1f}" for v in a)
        z_str = ", ".join(f"{v:.6f}" for v in z)
        out = [
            f"const {const_name}: SaxModalBankData = SaxModalBankData {{",
            f"    anchors_midi: [{a_str}],",
            "    poles: [",
        ]
        for p in bank["poles"]:
            out.append(f"        ({p['f_hz']:9.3f}, {p['q']:6.3f}),")
        out.append("    ],")
        out.append(f"    z0: [{z_str}],")
        out.append("    residues: [")
        for r in bank["registers"]:
            out.append("        [")
            for re_v, im_v in r["residues"]:
                out.append(f"            ({re_v:12.6f}, {im_v:12.6f}),")
            out.append("        ],")
        out.append("    ],")
        out.append("};")
        return "\n".join(out)

    n_reg = len(alto_bank["anchors_midi"])
    s_lines = [
        f"// E2E-SAX-RESONATORS-BEGIN (generated by tools/diff_fit/fit_resonators.py --sax-only --export-sax, {n_reg}-anchor)",
        fmt_sax_const("ALTO_SAX_E2E_BANK", alto_bank),
        "",
        fmt_sax_const("TENOR_SAX_E2E_BANK", tenor_bank),
        "// E2E-SAX-RESONATORS-END",
    ]
    new_reed, n_reed = re.subn(
        r"// E2E-SAX-RESONATORS-BEGIN.*?// E2E-SAX-RESONATORS-END",
        "\n".join(s_lines),
        reed_src,
        count=1,
        flags=re.S,
    )
    if n_reed != 1:
        raise RuntimeError(f"Expected 1 E2E-SAX-RESONATORS block in {REED_PATH}, got {n_reed}")
    with open(REED_PATH, "w", encoding="utf-8") as f:
        f.write(new_reed)
    print(f"Exported {n_reg}-register AltoSax & TenorSax modal matrices to {REED_PATH}")


def export_wind_banks_rust(trp_bank, alto_bank, tenor_bank):
    """Export 3-register Trumpet + N-register Sax banks into src/trumpet.rs and src/reed.rs."""
    # 1. Export Trumpet bank into src/trumpet.rs
    trp_src = open(TRUMPET_PATH, "r", encoding="utf-8").read()
    anc = trp_bank["anchors_midi"]
    t_lines = [
        "// E2E-TRUMPET-BELL-BEGIN (generated by tools/diff_fit/fit_resonators.py --e2e --export-winds)",
        "/// Shared-pole 3-register (Low/Mid/High) end-to-end calibrated Bb Trumpet bell radiation matrix.",
        f"/// Anchors in MIDI note space: `[{anc[0]:.1f}, {anc[1]:.1f}, {anc[2]:.1f}]`.",
        f"const TRUMPET_BELL_ANCHORS_MIDI: [f64; 3] = [{anc[0]:.1f}, {anc[1]:.1f}, {anc[2]:.1f}];",
        "/// 16 shared continuous-time poles `(alpha, omega)` in rad/s.",
        "const TRUMPET_BELL_POLES: [(f64, f64); 16] = [",
    ]
    for p in trp_bank["poles"]:
        t_lines.append(f"    ({p['alpha']:10.4f}, {p['omega']:10.4f}),")
    t_lines.append("];")
    z0s = [r["z0"] for r in trp_bank["registers"]]
    t_lines.append(f"const TRUMPET_BELL_Z0: [f64; 3] = [{z0s[0]:.6f}, {z0s[1]:.6f}, {z0s[2]:.6f}];")
    t_lines.append("/// Per-register complex residues `(residue_re, residue_im)` for `[Low, Mid, High]`.")
    t_lines.append("const TRUMPET_BELL_RESIDUES: [[(f64, f64); 16]; 3] = [")
    for r in trp_bank["registers"]:
        t_lines.append("    [")
        for re_v, im_v in r["residues"]:
            t_lines.append(f"        ({re_v:12.6f}, {im_v:12.6f}),")
        t_lines.append("    ],")
    t_lines.append("];")
    t_lines.append("// E2E-TRUMPET-BELL-END")
    new_trp, n_trp = re.subn(
        r"// E2E-TRUMPET-BELL-BEGIN.*?// E2E-TRUMPET-BELL-END",
        "\n".join(t_lines),
        trp_src,
        count=1,
        flags=re.S,
    )
    if n_trp != 1:
        raise RuntimeError(f"Expected 1 E2E-TRUMPET-BELL block in {TRUMPET_PATH}, got {n_trp}")
    with open(TRUMPET_PATH, "w", encoding="utf-8") as f:
        f.write(new_trp)
    print(f"Exported 3-register BbTrumpet bell matrix to {TRUMPET_PATH}")

    # 2. Export AltoSax + TenorSax banks into src/reed.rs
    export_sax_banks_rust(alto_bank, tenor_bank)


# ---------------------------------------------------------------------- Gradient finite-diff verification
def verify_analytical_gradients():
    rng = np.random.default_rng(7)
    M = 12
    grid = np.geomspace(265.0, 10500.0, 48)
    w = TWO_PI * grid / FS
    z1 = np.exp(-1j * w)
    z2 = z1 * z1
    fm = np.geomspace(270.0, 9500.0, M)
    qm = rng.uniform(12.0, 45.0, M)
    am = rng.normal(0.0, 2e-4, M)
    cm = rng.normal(0.0, 2e-4, M)
    d0 = 1.0e-3
    tgt = rng.normal(0.0, 3.0, len(grid))
    mask = np.ones(len(grid), dtype=bool)
    wt = np.full(len(grid), 1.0 / len(grid))

    _, _, _, (gf, gq, ga, gc, _) = violin_forward_and_grad(fm, qm, am, cm, d0, z1, z2, tgt, mask, wt, 0.03, mask)
    max_rel = 0.0
    for idx, arr, g_ana, ep in ((0, fm, gf, 1e-2), (1, qm, gq, 1e-4), (2, am, ga, 1e-8), (3, cm, gc, 1e-8)):
        num_g = np.zeros_like(arr)
        for j in range(M):
            p1, p2 = arr.copy(), arr.copy()
            p1[j] += ep
            p2[j] -= ep
            args1 = [fm, qm, am, cm]
            args2 = [fm, qm, am, cm]
            args1[idx] = p1
            args2[idx] = p2
            l1 = violin_forward_and_grad(*args1, d0, z1, z2, tgt, mask, wt, 0.03, mask)[0]
            l2 = violin_forward_and_grad(*args2, d0, z1, z2, tgt, mask, wt, 0.03, mask)[0]
            num_g[j] = (l1 - l2) / (2.0 * ep)
        rel = float(np.linalg.norm(num_g - g_ana) / max(np.linalg.norm(num_g), 1e-12))
        max_rel = max(max_rel, rel)
        print(f"[grad-check violin] param={idx}: rel_err={rel:.3e}")
    assert max_rel < 1e-5, f"Violin analytical gradient mismatch: {max_rel}"

    # Also verify 3-register shared-pole pole-residue analytical gradients
    grid3 = np.geomspace(200.0, 10000.0, 40)
    s_k = 1j * C_T * np.tan(np.pi * grid3 / FS)
    fm3 = np.geomspace(240.0, 9000.0, M)
    qm3 = rng.uniform(2.5, 10.0, M)
    A3 = rng.normal(0.0, 80.0, (3, M))
    B3 = rng.normal(0.0, 80.0, (3, M))
    z03 = rng.uniform(0.3, 1.2, 3)
    tgt3 = rng.normal(0.0, 4.0, (3, len(grid3)))
    wt3 = np.full(len(grid3), 1.0 / len(grid3))
    _, _, _, (gf3, gq3, gA3, gB3, gz3) = pole_residue_3reg_forward_and_grad(fm3, qm3, A3, B3, z03, s_k, tgt3, wt3)
    max_rel3 = 0.0
    for name, idx, arr, g_ana, ep in (
        ("f", 0, fm3, gf3, 1e-2),
        ("q", 1, qm3, gq3, 1e-4),
        ("A", 2, A3, gA3, 1e-3),
        ("B", 3, B3, gB3, 1e-3),
        ("z0", 4, z03, gz3, 1e-5),
    ):
        num_g = np.zeros_like(arr)
        it = np.nditer(arr, flags=["multi_index"])
        while not it.finished:
            mi = it.multi_index
            p1, p2 = arr.copy(), arr.copy()
            p1[mi] += ep
            p2[mi] -= ep
            a1 = [fm3, qm3, A3, B3, z03]
            a2 = [fm3, qm3, A3, B3, z03]
            a1[idx] = p1
            a2[idx] = p2
            l1 = pole_residue_3reg_forward_and_grad(*a1, s_k, tgt3, wt3)[0]
            l2 = pole_residue_3reg_forward_and_grad(*a2, s_k, tgt3, wt3)[0]
            num_g[mi] = (l1 - l2) / (2.0 * ep)
            it.iternext()
        rel = float(np.linalg.norm(num_g - g_ana) / max(np.linalg.norm(num_g), 1e-12))
        max_rel3 = max(max_rel3, rel)
        print(f"[grad-check 3reg] param={name}: rel_err={rel:.3e}")
    assert max_rel3 < 1e-5, f"3-reg pole-residue analytical gradient mismatch: {max_rel3}"


# ---------------------------------------------------------------------- Export to src/body_modes.rs
def export_solo_violin_rust(direct, modes):
    src = open(BODY_MODES_PATH, "r", encoding="utf-8").read()
    lines = [
        "pub static SOLO_VIOLIN: BodyTable = BodyTable {",
        f"    direct: [{direct[0]:.5e}, {direct[1]:.5e}],",
        "    modes: &[",
    ]
    for f, q, am, cm, as_, cs in modes:
        lines.append(
            f"    Mode {{ f: {f:.1f}, q: {q:.1f}, m: [{am:.5e}, {cm:.5e}], s: [{as_:.5e}, {cs:.5e}] }},"
        )
    lines.append("    ],")
    lines.append("};")
    replacement = "\n".join(lines)

    pattern = r"pub static SOLO_VIOLIN:\s*BodyTable\s*=\s*BodyTable\s*\{.*?\n\};"
    new_src, count = re.subn(pattern, replacement, src, count=1, flags=re.S)
    if count != 1:
        raise RuntimeError(f"Expected 1 SOLO_VIOLIN block in {BODY_MODES_PATH}, replaced {count}")
    with open(BODY_MODES_PATH, "w", encoding="utf-8") as f:
        f.write(new_src)
    print(f"Exported {len(modes)}-mode SOLO_VIOLIN to {BODY_MODES_PATH}")


# Pre-Step-2 49-mode SOLO_VIOLIN baseline measurements (kept for idempotent re-runs after 96-mode export)
BASELINE_49_RMS_LIN = 0.029469
BASELINE_49_SIDE_RATIO = 0.05757
BASELINE_49_L1_LOG_DB = 5.4404
BASELINE_49_L1_DENSE_DB = 4.3285


def main():
    parser = argparse.ArgumentParser(description="Differentiable resonator & violin body fitter")
    parser.add_argument("--export", action="store_true", help="Write 96-mode SOLO_VIOLIN into src/body_modes.rs")
    parser.add_argument("--e2e", action="store_true", help="Run end-to-end closed-loop 3-register calibration for Brass & Reeds via pms_bench")
    parser.add_argument("--export-winds", action="store_true", help="Export fitted wind banks into src/trumpet.rs and src/reed.rs")
    parser.add_argument("--winds-only", action="store_true", help="Skip violin 96-mode fit and run only Brass & Reeds end-to-end calibration")
    parser.add_argument("--sax-only", action="store_true", help="Run only 6-anchor AltoSax & TenorSax end-to-end calibration")
    parser.add_argument("--alto-only", action="store_true", help="Run only 6-anchor AltoSax calibration (preserving TenorSax bank)")
    parser.add_argument("--export-sax", action="store_true", help="Export fitted 6-anchor AltoSax & TenorSax banks into src/reed.rs only")
    parser.add_argument("--check-grad", action="store_true", help="Run finite-difference gradient verification")
    args = parser.parse_args()

    t0 = time.time()
    if args.check_grad:
        verify_analytical_gradients()
        if not (args.winds_only or args.sax_only or args.alto_only or args.export):
            return

    if args.alto_only:
        e2e_grid = np.geomspace(180.0, 10800.0, 128)
        alto_cur_db = eval_current_bank_db(
            e2e_grid, parse_current_sax_bank("ALTO_SAX_E2E_BANK"), 340.0, 3600.0, target_anchors=ALTO_SAX_ANCHORS_MIDI
        )
        alto_tgt, alto_del, alto_e2e_meta = measure_e2e_register_targets(
            "alto_sax", E2E_ALTO_SAX_REFS, ALTO_SAX_ANCHORS_MIDI, e2e_grid, alto_cur_db, (49, 83), prior_w=0.45, cross_smooth=False
        )
        alto_e2e_fit = fit_3reg_shared_pole_residue(e2e_grid, alto_tgt, ALTO_SAX_ANCHORS_MIDI, 200.0, 10500.0)
        print(f"[E2E AltoSax  6-reg] L1={alto_e2e_fit['l1_anchors_db']} mid={alto_e2e_fit['l1_midpoints_db']} mean|delta|={[round(float(np.mean(np.abs(d))), 2) for d in alto_del]}")

        existing = json.load(open(OUT_JSON_PATH, "r", encoding="utf-8")) if os.path.isfile(OUT_JSON_PATH) else {}
        existing["schema"] = "pms.diff_fit.resonators/2.1"
        existing["sample_rate_hz"] = int(FS)
        existing["e2e_grid_hz"] = [round(float(x), 2) for x in e2e_grid]
        existing["alto_sax_e2e"] = {**alto_e2e_fit, "sources": alto_e2e_meta}
        with open(OUT_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2)
        print(f"Updated {OUT_JSON_PATH} ({time.time() - t0:.2f}s)")
        if args.export_sax:
            export_sax_banks_rust(alto_e2e_fit, existing["tenor_sax_e2e"])
        return

    if args.sax_only:
        e2e_grid = np.geomspace(180.0, 10800.0, 128)
        alto_cur_db = eval_current_bank_db(
            e2e_grid, parse_current_sax_bank("ALTO_SAX_E2E_BANK"), 340.0, 3600.0, target_anchors=ALTO_SAX_ANCHORS_MIDI
        )
        tenor_cur_db = eval_current_bank_db(
            e2e_grid, parse_current_sax_bank("TENOR_SAX_E2E_BANK"), 340.0, 3600.0, target_anchors=TENOR_SAX_ANCHORS_MIDI
        )

        alto_tgt, alto_del, alto_e2e_meta = measure_e2e_register_targets(
            "alto_sax", E2E_ALTO_SAX_REFS, ALTO_SAX_ANCHORS_MIDI, e2e_grid, alto_cur_db, (49, 83), prior_w=0.45
        )
        alto_e2e_fit = fit_3reg_shared_pole_residue(e2e_grid, alto_tgt, ALTO_SAX_ANCHORS_MIDI, 200.0, 10500.0)
        print(f"[E2E AltoSax  6-reg] L1={alto_e2e_fit['l1_anchors_db']} mid={alto_e2e_fit['l1_midpoints_db']} mean|delta|={[round(float(np.mean(np.abs(d))), 2) for d in alto_del]}")

        tenor_tgt, tenor_del, tenor_e2e_meta = measure_e2e_register_targets(
            "tenor_sax", E2E_TENOR_SAX_REFS, TENOR_SAX_ANCHORS_MIDI, e2e_grid, tenor_cur_db, (44, 78), prior_w=0.45
        )
        tenor_e2e_fit = fit_3reg_shared_pole_residue(e2e_grid, tenor_tgt, TENOR_SAX_ANCHORS_MIDI, 170.0, 10200.0)
        print(f"[E2E TenorSax 6-reg] L1={tenor_e2e_fit['l1_anchors_db']} mid={tenor_e2e_fit['l1_midpoints_db']} mean|delta|={[round(float(np.mean(np.abs(d))), 2) for d in tenor_del]}")

        existing = json.load(open(OUT_JSON_PATH, "r", encoding="utf-8")) if os.path.isfile(OUT_JSON_PATH) else {}
        existing["schema"] = "pms.diff_fit.resonators/2.1"
        existing["sample_rate_hz"] = int(FS)
        existing["e2e_grid_hz"] = [round(float(x), 2) for x in e2e_grid]
        existing["alto_sax_e2e"] = {**alto_e2e_fit, "sources": alto_e2e_meta}
        existing["tenor_sax_e2e"] = {**tenor_e2e_fit, "sources": tenor_e2e_meta}
        with open(OUT_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2)
        print(f"Updated {OUT_JSON_PATH} ({time.time() - t0:.2f}s)")
        if args.export_sax:
            export_sax_banks_rust(alto_e2e_fit, tenor_e2e_fit)
        return

    if args.winds_only:
        e2e_grid = np.geomspace(180.0, 10800.0, 128)
        trp_cur_db = eval_current_bank_db(e2e_grid, parse_current_trumpet_bank(), 400.0, 4000.0)
        alto_cur_db = eval_current_bank_db(
            e2e_grid, parse_current_sax_bank("ALTO_SAX_E2E_BANK"), 340.0, 3600.0, target_anchors=ALTO_SAX_ANCHORS_MIDI
        )
        tenor_cur_db = eval_current_bank_db(
            e2e_grid, parse_current_sax_bank("TENOR_SAX_E2E_BANK"), 340.0, 3600.0, target_anchors=TENOR_SAX_ANCHORS_MIDI
        )

        trp_tgt, trp_del, trp_e2e_meta = measure_e2e_register_targets(
            "bb_trumpet", E2E_TRUMPET_REFS, [62.0, 67.5, 73.0], e2e_grid, trp_cur_db, (52, 86)
        )
        trp_e2e_fit = fit_3reg_shared_pole_residue(e2e_grid, trp_tgt, [62.0, 67.5, 73.0], 200.0, 10500.0)
        print(f"[E2E BbTrumpet 3-reg] L1={trp_e2e_fit['l1_anchors_db']} mid={trp_e2e_fit['l1_midpoints_db']} mean|delta|={[round(float(np.mean(np.abs(d))), 2) for d in trp_del]}")

        alto_tgt, alto_del, alto_e2e_meta = measure_e2e_register_targets(
            "alto_sax", E2E_ALTO_SAX_REFS, ALTO_SAX_ANCHORS_MIDI, e2e_grid, alto_cur_db, (49, 83), prior_w=0.45
        )
        alto_e2e_fit = fit_3reg_shared_pole_residue(e2e_grid, alto_tgt, ALTO_SAX_ANCHORS_MIDI, 200.0, 10500.0)
        print(f"[E2E AltoSax   6-reg] L1={alto_e2e_fit['l1_anchors_db']} mid={alto_e2e_fit['l1_midpoints_db']} mean|delta|={[round(float(np.mean(np.abs(d))), 2) for d in alto_del]}")

        tenor_tgt, tenor_del, tenor_e2e_meta = measure_e2e_register_targets(
            "tenor_sax", E2E_TENOR_SAX_REFS, TENOR_SAX_ANCHORS_MIDI, e2e_grid, tenor_cur_db, (44, 78), prior_w=0.45
        )
        tenor_e2e_fit = fit_3reg_shared_pole_residue(e2e_grid, tenor_tgt, TENOR_SAX_ANCHORS_MIDI, 170.0, 10200.0)
        print(f"[E2E TenorSax  6-reg] L1={tenor_e2e_fit['l1_anchors_db']} mid={tenor_e2e_fit['l1_midpoints_db']} mean|delta|={[round(float(np.mean(np.abs(d))), 2) for d in tenor_del]}")

        existing = json.load(open(OUT_JSON_PATH, "r", encoding="utf-8")) if os.path.isfile(OUT_JSON_PATH) else {}
        existing["schema"] = "pms.diff_fit.resonators/2.0"
        existing["sample_rate_hz"] = int(FS)
        existing["e2e_grid_hz"] = [round(float(x), 2) for x in e2e_grid]
        existing["bb_trumpet_e2e"] = {**trp_e2e_fit, "sources": trp_e2e_meta}
        existing["alto_sax_e2e"] = {**alto_e2e_fit, "sources": alto_e2e_meta}
        existing["tenor_sax_e2e"] = {**tenor_e2e_fit, "sources": tenor_e2e_meta}
        with open(OUT_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(existing, f, indent=2)
        print(f"Updated {OUT_JSON_PATH} ({time.time() - t0:.2f}s)")
        if args.export_winds:
            export_wind_banks_rust(trp_e2e_fit, alto_e2e_fit, tenor_e2e_fit)
        return

    # 1. Extract real Solo Violin transfer function across all 6 recordings
    v_grid = np.geomspace(150.0, 12000.0, 256)
    v_target, v_meta = extract_violin_transfer_function(v_grid)
    v_mask = (v_grid >= 265.0) & (v_grid <= 10500.0)
    freqs_lin = np.linspace(200.0, 12000.0, 512)
    freqs_dense = np.linspace(265.0, 10500.0, 2048)
    tgt_dense = np.interp(freqs_dense, v_grid, v_target)

    # 2. Parse baseline SOLO_VIOLIN and measure exact RMS scaling & side/mid ratio.
    #    If src/body_modes.rs already holds the 96-mode export, preserve the exact
    #    pre-Step-2 49-mode reference constants so re-runs stay idempotent.
    old_direct, old_modes = parse_solo_violin_table()
    if len(old_modes) == 96:
        old_rms_lin = BASELINE_49_RMS_LIN
        old_side_ratio = BASELINE_49_SIDE_RATIO
        l1_before = BASELINE_49_L1_LOG_DB
        l1_before_dense = BASELINE_49_L1_DENSE_DB
    else:
        old_hm_lin, old_hs_lin, old_mag_lin = eval_body_table(freqs_lin, old_modes, old_direct)
        old_rms_lin = math.sqrt(float(np.mean(old_mag_lin ** 2)))
        old_side_ratio = math.sqrt(float(np.mean(np.abs(old_hs_lin) ** 2))) / math.sqrt(float(np.mean(np.abs(old_hm_lin) ** 2)))

        _, _, old_mag_grid = eval_body_table(v_grid, old_modes, old_direct)
        old_db_grid = SCALE_DB * np.log(np.maximum(old_mag_grid, 1e-12))
        old_err = old_db_grid - v_target
        old_err -= np.mean(old_err[v_mask])
        l1_before = float(np.mean(np.abs(old_err[v_mask])))

        _, _, old_dense = eval_body_table(freqs_dense, old_modes, old_direct)
        old_dense_e = SCALE_DB * np.log(np.maximum(old_dense, 1e-12)) - tgt_dense
        l1_before_dense = float(np.mean(np.abs(old_dense_e - np.mean(old_dense_e))))

    # 3. Fit 96-mode SOLO_VIOLIN via analytical Adam
    new_direct, new_modes = fit_violin_96_modes(v_grid, v_target, old_rms_lin, old_side_ratio)
    _, _, new_mag_grid = eval_body_table(v_grid, new_modes, new_direct)
    new_db_grid = SCALE_DB * np.log(np.maximum(new_mag_grid, 1e-12))
    new_err = new_db_grid - v_target
    new_err -= np.mean(new_err[v_mask])
    l1_after = float(np.mean(np.abs(new_err[v_mask])))

    # Also measure on dense 2048-pt linear grid [265..10500 Hz] to verify zero inter-grid modal ripple
    _, _, new_dense = eval_body_table(freqs_dense, new_modes, new_direct)
    new_dense_e = SCALE_DB * np.log(np.maximum(new_dense, 1e-12)) - tgt_dense
    l1_after_dense = float(np.mean(np.abs(new_dense_e - np.mean(new_dense_e))))

    _, _, new_mag_lin = eval_body_table(freqs_lin, new_modes, new_direct)
    new_rms_lin = math.sqrt(float(np.mean(new_mag_lin ** 2)))

    print(
        f"[SOLO_VIOLIN 96-mode] log-grid L1[265..10.5k]: {l1_before:.3f} dB -> {l1_after:.3f} dB | "
        f"dense-lin L1: {l1_before_dense:.3f} dB -> {l1_after_dense:.3f} dB | "
        f"RMS: {old_rms_lin:.6f} -> {new_rms_lin:.6f}"
    )

    # 4. Extract & fit 16-mode pole-residue bell/bore targets for Iowa MIS Trumpet and Alto Sax
    w_grid = np.geomspace(340.0, 11000.0, 128)
    trp_env, trp_rad, trp_meta = extract_wind_transfer_function(TRUMPET_REFS, w_grid)
    trp_fit_env = fit_16_pole_residue_target(w_grid, trp_env)
    trp_fit_rad = fit_16_pole_residue_target(w_grid, trp_rad)
    print(f"[Trumpet 16-mode pole-residue] env L1={trp_fit_env['l1_db']:.3f} dB, rad(-6dB/oct) L1={trp_fit_rad['l1_db']:.3f} dB")

    sax_env, sax_rad, sax_meta = extract_wind_transfer_function(ALTO_SAX_REFS, w_grid)
    sax_fit_env = fit_16_pole_residue_target(w_grid, sax_env)
    sax_fit_rad = fit_16_pole_residue_target(w_grid, sax_rad)
    print(f"[AltoSax 16-mode pole-residue] env L1={sax_fit_env['l1_db']:.3f} dB, rad(-6dB/oct) L1={sax_fit_rad['l1_db']:.3f} dB")

    # 5. Write tools/diff_fit/fitted_resonators.json
    payload = {
        "schema": "pms.diff_fit.resonators/1.0",
        "sample_rate_hz": int(FS),
        "elapsed_s": round(time.time() - t0, 3),
        "solo_violin": {
            "num_modes": len(new_modes),
            "freq_range_hz": [round(new_modes[0][0], 2), round(new_modes[-1][0], 2)],
            "q_range": [round(min(m[1] for m in new_modes), 2), round(max(m[1] for m in new_modes), 2)],
            "l1_before_db": round(l1_before, 4),
            "l1_after_db": round(l1_after, 4),
            "l1_before_dense_db": round(l1_before_dense, 4),
            "l1_after_dense_db": round(l1_after_dense, 4),
            "rms_before": round(old_rms_lin, 6),
            "rms_after": round(new_rms_lin, 6),
            "sources": v_meta,
            "grid_hz": [round(float(x), 2) for x in v_grid],
            "target_tf_db": [round(float(x), 3) for x in v_target],
            "fitted_tf_db": [round(float(x - np.mean(new_db_grid[v_mask])), 3) for x in new_db_grid],
            "direct": [round(new_direct[0], 9), round(new_direct[1], 9)],
            "modes": [
                {
                    "f": round(f, 2),
                    "q": round(q, 2),
                    "m": [float(f"{am:.5e}"), float(f"{cm:.5e}")],
                    "s": [float(f"{as_:.5e}"), float(f"{cs:.5e}")],
                }
                for f, q, am, cm, as_, cs in new_modes
            ],
        },
        "bb_trumpet_iowa": {
            "num_modes": 16,
            "sources": trp_meta,
            "grid_hz": [round(float(x), 2) for x in w_grid],
            "target_env_db": [round(float(x), 3) for x in trp_env],
            "target_rad_deconv_db": [round(float(x), 3) for x in trp_rad],
            "pole_residue_env": trp_fit_env,
            "pole_residue_rad": trp_fit_rad,
        },
        "alto_sax_iowa": {
            "num_modes": 16,
            "sources": sax_meta,
            "grid_hz": [round(float(x), 2) for x in w_grid],
            "target_env_db": [round(float(x), 3) for x in sax_env],
            "target_rad_deconv_db": [round(float(x), 3) for x in sax_rad],
            "pole_residue_env": sax_fit_env,
            "pole_residue_rad": sax_fit_rad,
        },
    }
    with open(OUT_JSON_PATH, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    print(f"Wrote {OUT_JSON_PATH}")

    if args.export:
        export_solo_violin_rust(new_direct, new_modes)


if __name__ == "__main__":
    main()
