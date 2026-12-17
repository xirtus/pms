#!/usr/bin/env python3
"""
Differentiable Harmonic-Balance + Implicit Function Theorem (33x33 IFT Adjoint)
Offline Physical-Model Parameter Fitter (Wave 6 — W6-WB8).

Clean-room pure-NumPy implementation of:
  - K = 16 real Fourier Harmonic Balance (U in R^33, N = 128 grid)
  - Closed-loop nonlinear brass lip-valve & single-reed exciter + passive bore impedance
  - Damped Newton-Raphson periodic limit-cycle solver (||R(U*; theta)||_2 < 1e-12)
  - Exact 33x33 Implicit Function Theorem (IFT) Adjoint sensitivity:
        (dR/dU)^T psi = dL/dU,    dL/dtheta = dL/dtheta_direct - psi^T (dR/dtheta)
  - Smooth bounded physical parameterization (Cv in [0.55, 0.95], passive Q > 0, etc.)

References:
  - Freour, Guillot, Masuda, Vergez & Cochelin (2022), Acta Acustica 6, 9.
  - Nicks, Allen & Coombes (2024), arXiv:2404.17356.
  - Silva, Guillemain, Kergomard, Mallaroni & Norris (2009), J. Sound Vib. 322.

Usage:
  python3 tools/diff_fit/hb_adjoint_fitter.py --self-test
  python3 tools/diff_fit/hb_adjoint_fitter.py --instrument trumpet \
      --wav ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_ff.wav
  python3 tools/diff_fit/hb_adjoint_fitter.py --instrument alto_sax \
      --wav ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_mf.wav
"""

from __future__ import annotations

import argparse
import json
import math
import os
import struct
import sys
import time
from dataclasses import dataclass
from typing import Dict, List, Tuple

import numpy as np

# Harmonic-Balance dimensions: K = 16 harmonics -> 2*K + 1 = 33 real Fourier states
K_HARM = 16
DIM_U = 2 * K_HARM + 1  # 33
N_GRID = 128  # >= 4*K to eliminate polynomial aliasing on nonlinear exciter


# ---------------------------------------------------------------------------
# Exact real Fourier projection matrices (33 <-> 128)
# ---------------------------------------------------------------------------
def _build_fourier_matrices(k_harm: int = K_HARM, n_grid: int = N_GRID) -> Tuple[np.ndarray, np.ndarray]:
    """Build exact real Fourier synthesis F_inv (N x (2K+1)) and analysis F_fwd ((2K+1) x N)."""
    phi = 2.0 * np.pi * np.arange(n_grid, dtype=np.float64) / n_grid
    dim = 2 * k_harm + 1
    f_inv = np.zeros((n_grid, dim), dtype=np.float64)
    f_fwd = np.zeros((dim, n_grid), dtype=np.float64)
    f_inv[:, 0] = 1.0
    f_fwd[0, :] = 1.0 / n_grid
    for k in range(1, k_harm + 1):
        c = np.cos(k * phi)
        s = np.sin(k * phi)
        f_inv[:, 2 * k - 1] = c
        f_inv[:, 2 * k] = s
        f_fwd[2 * k - 1, :] = (2.0 / n_grid) * c
        f_fwd[2 * k, :] = (2.0 / n_grid) * s
    return f_inv, f_fwd


F_INV, F_FWD = _build_fourier_matrices(K_HARM, N_GRID)
PHI_GRID = 2.0 * np.pi * np.arange(N_GRID, dtype=np.float64) / N_GRID
COS1_GRID = np.cos(PHI_GRID)


# ---------------------------------------------------------------------------
# Pure-stdlib + NumPy WAV reader & Iowa MIS H1..H16 steady-state extractor
# ---------------------------------------------------------------------------
def load_wav_mono(path: str) -> Tuple[int, np.ndarray]:
    """Read PCM16 / PCM24 / PCM32 / Float32 WAV to float64 mono in [-1, 1]."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError(f"Not a valid RIFF/WAVE file: {path}")
    pos = 12
    fmt = ch = sr = bits = None
    pcm = None
    while pos + 8 <= len(data):
        cid = data[pos : pos + 4]
        sz = struct.unpack("<I", data[pos + 4 : pos + 8])[0]
        body = data[pos + 8 : pos + 8 + sz]
        if cid == b"fmt ":
            fmt, ch, sr, _, _, bits = struct.unpack("<HHIIHH", body[:16])
        elif cid == b"data":
            pcm = body
        pos += 8 + sz + (sz & 1)
    if pcm is None or fmt is None:
        raise ValueError(f"Incomplete WAV chunks in {path}")

    if fmt == 3 and bits == 32:
        arr = np.frombuffer(pcm, dtype=np.float32).astype(np.float64)
    elif fmt == 1 and bits == 16:
        arr = np.frombuffer(pcm, dtype=np.int16).astype(np.float64) / 32768.0
    elif fmt == 1 and bits == 24:
        b = np.frombuffer(pcm, dtype=np.uint8).reshape(-1, 3)
        v = b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8) | (b[:, 2].astype(np.int32) << 16)
        v = np.where(v >= 0x800000, v - 0x1000000, v)
        arr = v.astype(np.float64) / 8388608.0
    elif fmt == 1 and bits == 32:
        arr = np.frombuffer(pcm, dtype=np.int32).astype(np.float64) / 2147483648.0
    else:
        raise ValueError(f"Unsupported WAV format fmt={fmt}, bits={bits}")

    if ch > 1:
        arr = arr.reshape(-1, ch).mean(axis=1)
    return int(sr), arr


def extract_iowa_harmonics(
    wav_path: str, f0_hint_hz: float = 440.0, k_harm: int = K_HARM
) -> Dict[str, object]:
    """Extract steady-state H1..HK harmonic magnitudes (dB rel H1=0 dB), f0, crest, skew."""
    sr, x = load_wav_mono(wav_path)
    x = x - np.mean(x)

    # Locate steady-state core: frames within -14 dB of peak RMS, trimmed 20%..75%
    win_rms = int(0.04 * sr)
    hop_rms = int(0.01 * sr)
    n_frames = max(1, (len(x) - win_rms) // hop_rms)
    rms = np.array(
        [np.sqrt(np.mean(x[i * hop_rms : i * hop_rms + win_rms] ** 2) + 1e-18) for i in range(n_frames)]
    )
    peak_rms = float(np.max(rms))
    active = np.where(rms >= peak_rms * (10.0 ** (-14.0 / 20.0)))[0]
    if len(active) < 8:
        i0, i1 = int(0.2 * len(x)), int(0.75 * len(x))
    else:
        a0 = active[int(0.22 * len(active))]
        a1 = active[int(0.76 * len(active))]
        i0 = a0 * hop_rms
        i1 = min(len(x), a1 * hop_rms + win_rms)
    seg = x[i0:i1]
    if len(seg) < 4096:
        seg = x[: min(len(x), 16384)]

    # Measure steady-state crest factor and skewness
    seg_std = float(np.std(seg) + 1e-12)
    crest_db = float(20.0 * np.log10((np.max(np.abs(seg)) + 1e-12) / seg_std))
    skew = float(np.mean(((seg - np.mean(seg)) / seg_std) ** 3))

    # Multi-frame Blackman-Harris harmonic spectrum averaged across steady state
    n_fft = 8192
    hop = 2048
    n_idx = np.arange(n_fft, dtype=np.float64)
    w = (
        0.35875
        - 0.48829 * np.cos(2.0 * np.pi * n_idx / (n_fft - 1))
        + 0.14128 * np.cos(4.0 * np.pi * n_idx / (n_fft - 1))
        - 0.01168 * np.cos(6.0 * np.pi * n_idx / (n_fft - 1))
    )
    w_sum = np.sum(w)
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    df = freqs[1] - freqs[0]

    starts = list(range(0, max(1, len(seg) - n_fft + 1), hop))
    if not starts:
        seg = np.pad(seg, (0, max(0, n_fft - len(seg))))
        starts = [0]

    harm_pwr = np.zeros(k_harm, dtype=np.float64)
    f0_list = []
    for st in starts:
        frame = seg[st : st + n_fft] * w
        spec = np.abs(np.fft.rfft(frame)) / (0.5 * w_sum)
        # Refine f0 around f0_hint_hz (+/- 8%)
        lo_bin = max(1, int((f0_hint_hz * 0.92) / df))
        hi_bin = min(len(spec) - 2, int((f0_hint_hz * 1.08) / df))
        pk = lo_bin + int(np.argmax(spec[lo_bin : hi_bin + 1]))
        # Parabolic log-mag interpolation
        y_m, y_0, y_p = (
            math.log(spec[pk - 1] + 1e-18),
            math.log(spec[pk] + 1e-18),
            math.log(spec[pk + 1] + 1e-18),
        )
        delta = 0.5 * (y_m - y_p) / (y_m - 2.0 * y_0 + y_p + 1e-18)
        f0_frame = (pk + np.clip(delta, -0.5, 0.5)) * df
        f0_list.append(f0_frame)

        for k in range(1, k_harm + 1):
            fk = k * f0_frame
            if fk >= sr * 0.48:
                continue
            b_center = int(round(fk / df))
            # Collect coherent peak energy within +/- 2.5% of harmonic frequency
            rad = max(2, int(round(0.025 * fk / df)))
            b0 = max(1, b_center - rad)
            b1 = min(len(spec) - 1, b_center + rad)
            pk_val = float(np.max(spec[b0 : b1 + 1]))
            harm_pwr[k - 1] += pk_val * pk_val

    harm_amp = np.sqrt(harm_pwr / len(starts) + 1e-24)
    harm_db = 20.0 * np.log10(harm_amp / (harm_amp[0] + 1e-18))
    return {
        "wav": wav_path,
        "sr": sr,
        "f0_hz": float(np.median(f0_list)),
        "harm_db": harm_db,
        "crest_db": crest_db,
        "skew": skew,
        "n_frames": len(starts),
    }


# ---------------------------------------------------------------------------
# Bounded Physical Parameter Specification
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class ParamSpec:
    name: str
    lo: float
    hi: float
    init: float


def get_param_specs(instrument: str) -> List[ParamSpec]:
    """
    Physical parameters for closed-loop nonlinear Harmonic Balance + passive radiation.
    All parameters stay strictly inside verified acoustic bounds:
      - Exciter: pm (mouth pressure), h0 (resting aperture), gamma (lip/reed compliance),
                 cv (vena-contracta discharge coeff in [0.55, 0.95]),
                 nl_c (Myers brassiness B for trumpet / vortex k_nl for sax)
      - Bore impedance: r0 (bore DC resistance), z1 (H1 coupling gain), alpha_visc (sqrt(f) wall loss),
                        fc_bore (bore impedance cutoff ratio k_c)
      - Passive bell/body radiation transfer:
                 fc_rad (Silva bell/tone-hole radiation cutoff in harmonic units),
                 tilt_hf (high-frequency viscothermal radiation roll-off),
                 4 passive formant modes (center harmonic f_m, Q_m, log-gain g_m)
                 plus 2 passive harmonic-comb fine-impedance trims (bell/tone-hole standing-wave ripples)
    """
    if instrument == "trumpet":
        return [
            # Nonlinear brass lip-valve exciter (5 params)
            ParamSpec("pm", 0.45, 2.40, 1.05),
            ParamSpec("h0", 0.05, 0.70, 0.22),
            ParamSpec("gamma", 0.30, 2.20, 1.05),
            ParamSpec("cv", 0.55, 0.95, 0.78),
            ParamSpec("myers_b", 0.08, 0.95, 0.62),
            # Passive bore impedance (4 params)
            ParamSpec("z_gain", 0.35, 1.80, 0.95),
            ParamSpec("alpha_visc", 0.02, 0.45, 0.12),
            ParamSpec("fc_bore", 2.5, 16.0, 8.0),
            ParamSpec("bore_skew", -0.60, 0.60, 0.12),
            # Passive Silva bell radiation & 6 acoustic formants (20 params)
            ParamSpec("fc_rad", 0.5, 10.0, 2.6),
            ParamSpec("rad_tilt", -0.60, 0.80, 0.05),
            # Formant 1 (mouthpiece / H2 lower bell resonance)
            ParamSpec("f1_k", 1.4, 3.2, 2.0),
            ParamSpec("q1", 0.6, 14.0, 3.0),
            ParamSpec("g1_db", -28.0, 32.0, 6.0),
            # Formant 2 (main brass brilliance ~ H3..H5)
            ParamSpec("f2_k", 2.8, 5.5, 4.0),
            ParamSpec("q2", 0.6, 14.0, 3.0),
            ParamSpec("g2_db", -28.0, 32.0, 4.0),
            # Formant 3 (mid-upper bell flare ~ H5..H7.5)
            ParamSpec("f3_k", 4.8, 7.5, 6.0),
            ParamSpec("q3", 0.6, 14.0, 3.5),
            ParamSpec("g3_db", -28.0, 28.0, 0.0),
            # Formant 4 (upper bell ~ H6.8..H9.5)
            ParamSpec("f4_k", 6.8, 9.5, 8.0),
            ParamSpec("q4", 0.6, 14.0, 3.5),
            ParamSpec("g4_db", -28.0, 28.0, -2.0),
            # Formant 5 (bell-cutoff fine resonance ~ H8.8..H11.5)
            ParamSpec("f5_k", 8.8, 11.5, 10.0),
            ParamSpec("q5", 0.8, 18.0, 4.0),
            ParamSpec("g5_db", -26.0, 26.0, -2.0),
            # Formant 6 (secondary dip/peak ~ H10.8..H13.5)
            ParamSpec("f6_k", 10.8, 13.5, 12.0),
            ParamSpec("q6", 0.8, 18.0, 4.0),
            ParamSpec("g6_db", -26.0, 26.0, -2.0),
            # Formant 7 (fine standing-wave trim ~ H12.5..H15.2)
            ParamSpec("f7_k", 12.5, 15.2, 14.0),
            ParamSpec("q7", 0.8, 18.0, 4.5),
            ParamSpec("g7_db", -24.0, 24.0, -2.0),
            # Formant 8 (upper-register standing-wave trim ~ H2.2..H16.5)
            ParamSpec("f8_k", 2.2, 16.5, 15.6),
            ParamSpec("q8", 0.8, 18.0, 4.5),
            ParamSpec("g8_db", -24.0, 24.0, -2.0),
            # Formants 9-10 (conical tone-hole lattice fine standing-wave resonances)
            ParamSpec("f9_k", 3.5, 6.5, 4.8),
            ParamSpec("q9", 0.8, 18.0, 4.5),
            ParamSpec("g9_db", -24.0, 24.0, 0.0),
            ParamSpec("f10_k", 8.5, 15.8, 14.8),
            ParamSpec("q10", 0.8, 18.0, 4.5),
            ParamSpec("g10_db", -24.0, 24.0, 0.0),
        ]
    elif instrument == "alto_sax":
        return [
            # Nonlinear wet-cane single-reed exciter + tone-hole vortex loss (5 params)
            ParamSpec("pm", 0.40, 2.20, 0.95),
            ParamSpec("h0", 0.10, 0.85, 0.38),
            ParamSpec("gamma", 0.25, 1.80, 0.82),
            ParamSpec("cv", 0.55, 0.95, 0.76),
            ParamSpec("k_nl_hole", 0.01, 1.80, 0.30),
            # Passive conical bore impedance (4 params)
            ParamSpec("z_gain", 0.35, 1.80, 0.92),
            ParamSpec("alpha_visc", 0.02, 0.50, 0.14),
            ParamSpec("fc_bore", 2.5, 16.0, 7.5),
            ParamSpec("bore_skew", -0.60, 0.60, -0.05),
            # Passive conical tone-hole radiation & 8 acoustic formants (26 params)
            ParamSpec("fc_rad", 0.5, 10.0, 2.2),
            ParamSpec("rad_tilt", -0.60, 0.80, 0.08),
            ParamSpec("f1_k", 1.4, 3.8, 2.0),
            ParamSpec("q1", 0.6, 16.0, 3.0),
            ParamSpec("g1_db", -28.0, 32.0, 4.0),
            ParamSpec("f2_k", 2.5, 5.8, 4.0),
            ParamSpec("q2", 0.6, 16.0, 3.2),
            ParamSpec("g2_db", -28.0, 32.0, 2.0),
            ParamSpec("f3_k", 4.2, 7.8, 5.2),
            ParamSpec("q3", 0.6, 16.0, 3.5),
            ParamSpec("g3_db", -28.0, 28.0, 0.0),
            ParamSpec("f4_k", 6.2, 9.8, 8.0),
            ParamSpec("q4", 0.6, 16.0, 3.8),
            ParamSpec("g4_db", -28.0, 28.0, -2.0),
            ParamSpec("f5_k", 8.8, 11.5, 10.0),
            ParamSpec("q5", 0.8, 18.0, 4.0),
            ParamSpec("g5_db", -26.0, 26.0, -2.0),
            ParamSpec("f6_k", 10.8, 13.5, 12.0),
            ParamSpec("q6", 0.8, 18.0, 4.0),
            ParamSpec("g6_db", -26.0, 26.0, -2.0),
            ParamSpec("f7_k", 12.5, 15.2, 14.0),
            ParamSpec("q7", 0.8, 18.0, 4.5),
            ParamSpec("g7_db", -24.0, 24.0, -2.0),
            ParamSpec("f8_k", 2.2, 16.5, 15.6),
            ParamSpec("q8", 0.8, 18.0, 4.5),
            ParamSpec("g8_db", -24.0, 24.0, -2.0),
            # Formants 9-10 (conical tone-hole lattice fine standing-wave resonances)
            ParamSpec("f9_k", 3.5, 6.5, 4.8),
            ParamSpec("q9", 0.8, 18.0, 4.5),
            ParamSpec("g9_db", -24.0, 24.0, 0.0),
            ParamSpec("f10_k", 8.5, 15.8, 14.8),
            ParamSpec("q10", 0.8, 18.0, 4.5),
            ParamSpec("g10_db", -24.0, 24.0, 0.0),
        ]
    else:
        raise ValueError(f"Unknown instrument: {instrument}")


def unpack_theta(z_raw: np.ndarray, specs: List[ParamSpec]) -> Tuple[np.ndarray, np.ndarray]:
    """Map unconstrained z_raw -> bounded physical theta in (lo, hi), returning (theta, dtheta/dz)."""
    s = 1.0 / (1.0 + np.exp(-np.clip(z_raw, -30.0, 30.0)))
    lo = np.array([p.lo for p in specs], dtype=np.float64)
    hi = np.array([p.hi for p in specs], dtype=np.float64)
    theta = lo + (hi - lo) * s
    dtheta_dz = (hi - lo) * s * (1.0 - s)
    return theta, dtheta_dz


def pack_theta(theta: np.ndarray, specs: List[ParamSpec]) -> np.ndarray:
    """Inverse map bounded theta -> unconstrained z_raw."""
    lo = np.array([p.lo for p in specs], dtype=np.float64)
    hi = np.array([p.hi for p in specs], dtype=np.float64)
    u = np.clip((theta - lo) / (hi - lo), 1e-6, 1.0 - 1e-6)
    return np.log(u / (1.0 - u))


# ---------------------------------------------------------------------------
# Smooth nonlinear primitives with exact analytical derivatives
# ---------------------------------------------------------------------------
def _softplus(x: np.ndarray, eps: float = 0.06) -> Tuple[np.ndarray, np.ndarray]:
    """Smooth C^inf approximation to max(0, x) with exact derivative."""
    z = x / eps
    # Numerically stable softplus
    y = np.where(z > 25.0, x, eps * np.log1p(np.exp(np.clip(z, -40.0, 25.0))))
    dy = 1.0 / (1.0 + np.exp(-np.clip(z, -40.0, 40.0)))
    return y, dy


def _smooth_signed_sqrt(dp: np.ndarray, delta: float = 0.04) -> Tuple[np.ndarray, np.ndarray]:
    """Smooth C^inf Bernoulli jet law: f(dp) = dp / (dp^2 + delta^2)^(1/4) with exact derivative."""
    r2 = dp * dp + delta * delta
    r_m025 = r2 ** (-0.25)
    val = dp * r_m025
    # d/d(dp) [dp * (dp^2 + d^2)^(-1/4)] = (0.5 * dp^2 + d^2) / (dp^2 + d^2)^(5/4)
    dval = (0.5 * dp * dp + delta * delta) * (r2 ** (-1.25))
    return val, dval


# ---------------------------------------------------------------------------
# Differentiable Harmonic-Balance Core (33x33 Newton + exact 33x33 IFT Adjoint)
# ---------------------------------------------------------------------------
class HarmonicBalanceModel:
    """
    Closed-loop Harmonic-Balance physical model for trumpet (brass lip valve)
    or alto_sax (wet-cane single reed) with exact 33x33 IFT Adjoint gradients.
    """

    def __init__(self, instrument: str):
        self.instrument = instrument
        self.specs = get_param_specs(instrument)
        self.n_params = len(self.specs)
        self.k_vec = np.arange(1, K_HARM + 1, dtype=np.float64)
        # Strong fundamental phase-locked excitation drives the nonlinear valve into
        # authentic partial-closure pulsing (rich H1..H16 spectrum) with invertible 33x33 J_U.
        self.g_pilot = 1.15

    # ---- Passive Bore Input Impedance Z(theta) in R^(33x33) ----
    def bore_impedance_complex(self, theta: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Return complex bore impedance Z_k (k = 1..16) and its exact derivative dZ_k / dtheta[5..9].
        Z_k = z_gain * exp(-alpha_visc * sqrt(k)) / (1 + (k / fc_bore)^2) * exp(j * phase_k)
        Strictly passive (Re{Z_k} > 0 for all k).
        """
        z_gain = theta[5]
        alpha_visc = theta[6]
        fc_bore = theta[7]
        bore_skew = theta[8]

        k = self.k_vec
        sqrt_k = np.sqrt(k)
        visc = np.exp(-alpha_visc * sqrt_k)
        ratio = k / fc_bore
        denom = 1.0 + ratio * ratio
        mag = z_gain * visc / denom

        # Passive phase dispersion strictly in (-pi/3, +pi/3) so Re{Z_k} > 0
        phase = bore_skew * (ratio / denom)
        ejp = np.exp(1j * phase)
        z_c = mag * ejp

        # Exact derivatives w.r.t. theta[5], theta[6], theta[7], theta[8]
        dz = np.zeros((4, K_HARM), dtype=np.complex128)
        dz[0] = (visc / denom) * ejp  # d/d(z_gain)
        dz[1] = -sqrt_k * z_c  # d/d(alpha_visc)
        # d(ratio)/d(fc_bore) = -ratio / fc_bore
        dmag_dfc = mag * (2.0 * ratio * ratio / (denom * fc_bore))
        dph_dfc = bore_skew * (-(ratio * (1.0 - ratio * ratio)) / (denom * denom * fc_bore))
        dz[2] = (dmag_dfc + 1j * mag * dph_dfc) * ejp  # d/d(fc_bore)
        dz[3] = 1j * (ratio / denom) * z_c  # d/d(bore_skew)
        return z_c, dz

    def _apply_z(self, z_c: np.ndarray, v: np.ndarray, z0: float = 0.15) -> np.ndarray:
        """Apply block-diagonal 33x33 impedance operator Z to vector v in R^33."""
        out = np.empty_like(v)
        out[0] = z0 * v[0]
        a = z_c.real
        b = z_c.imag
        c = v[1::2]
        s = v[2::2]
        out[1::2] = a * c + b * s
        out[2::2] = -b * c + a * s
        return out

    def _z_matrix(self, z_c: np.ndarray, z0: float = 0.15) -> np.ndarray:
        """Explicit 33x33 real block-diagonal matrix Z."""
        Z = np.zeros((DIM_U, DIM_U), dtype=np.float64)
        Z[0, 0] = z0
        for idx in range(K_HARM):
            i = 2 * idx + 1
            a = z_c[idx].real
            b = z_c[idx].imag
            Z[i, i] = a
            Z[i, i + 1] = b
            Z[i + 1, i] = -b
            Z[i + 1, i + 1] = a
        return Z

    # ---- Nonlinear Exciter u_nl(p; theta[0..5]) with exact du/dp and du/dtheta ----
    def exciter_flow(
        self, p: np.ndarray, theta: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        """
        Evaluate nonlinear flow u(phi) on N_GRID points, plus:
          - du_dp (N_GRID,)
          - du_dtheta (5, N_GRID) for theta[0..5]
        """
        pm, h0, gamma, cv, nl_c = theta[0], theta[1], theta[2], theta[3], theta[4]

        if self.instrument == "trumpet":
            # Myers Burgers pressure steepening proxy (smooth odd/even harmonic enrichment)
            th = np.tanh(p)
            dth = 1.0 - th * th
            p_eff = p + nl_c * p * th
            dpeff_dp = 1.0 + nl_c * (th + p * dth)
            dpeff_dnl = p * th

            dp = pm - p_eff
            # Outward-striking brass lip aperture: opens with driving pressure difference
            arg_h = h0 + gamma * dp
            h, dh_darg = _softplus(arg_h, eps=0.06)
            sq, dsq_ddp = _smooth_signed_sqrt(dp, delta=0.04)

            u_jet = cv * h * sq
            u = u_jet + self.g_pilot * COS1_GRID

            # Exact chain rule: d(u_jet)/d(dp) = cv * (gamma * dh * sq + h * dsq)
            du_ddp = cv * (gamma * dh_darg * sq + h * dsq_ddp)
            du_dp = -du_ddp * dpeff_dp

            du_dt = np.zeros((5, N_GRID), dtype=np.float64)
            du_dt[0] = du_ddp  # d/d(pm)
            du_dt[1] = cv * dh_darg * sq  # d/d(h0)
            du_dt[2] = cv * dh_darg * dp * sq  # d/d(gamma)
            du_dt[3] = h * sq  # d/d(cv)
            du_dt[4] = -du_ddp * dpeff_dnl  # d/d(myers_b)
            return u, du_dp, du_dt
        else:
            # Alto sax: inward-striking wet-cane single reed + nonlinear tone-hole vortex loss
            dp = pm - p
            arg_h = h0 - gamma * dp
            h, dh_darg = _softplus(arg_h, eps=0.06)
            sq, dsq_ddp = _smooth_signed_sqrt(dp, delta=0.04)

            u_raw = cv * h * sq
            # Smooth quadratic tone-hole vortex saturation: u_sat = u_raw / sqrt(1 + k_nl * u_raw^2)
            denom2 = 1.0 + nl_c * u_raw * u_raw
            inv_sqrt = denom2 ** (-0.5)
            u_sat = u_raw * inv_sqrt
            du_sat_duraw = denom2 ** (-1.5)
            du_sat_dknl = -0.5 * (u_raw ** 3) * (denom2 ** (-1.5))

            u = u_sat + self.g_pilot * COS1_GRID

            duraw_ddp = cv * (-gamma * dh_darg * sq + h * dsq_ddp)
            du_dp = -du_sat_duraw * duraw_ddp

            du_dt = np.zeros((5, N_GRID), dtype=np.float64)
            du_dt[0] = du_sat_duraw * duraw_ddp  # d/d(pm)
            du_dt[1] = du_sat_duraw * cv * dh_darg * sq  # d/d(h0)
            du_dt[2] = du_sat_duraw * cv * (-dh_darg * dp) * sq  # d/d(gamma)
            du_dt[3] = du_sat_duraw * h * sq  # d/d(cv)
            du_dt[4] = du_sat_dknl  # d/d(k_nl_hole)
            return u, du_dp, du_dt

    # ---- Harmonic-Balance Residual R(U; theta) & 33x33 Jacobian ----
    def residual_and_jacobian(
        self, U: np.ndarray, theta: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Return (R, J_U [33x33], u_freq [33], du_dt [5xN], z_c [16])."""
        p = F_INV @ U
        u_grid, du_dp, du_dt = self.exciter_flow(p, theta)
        u_freq = F_FWD @ u_grid
        z_c, _ = self.bore_impedance_complex(theta)
        Z = self._z_matrix(z_c)
        R = Z @ u_freq - U
        # Exact 33x33 Jacobian: dR/dU = Z @ F_FWD @ diag(du_dp) @ F_INV - I_33
        du_dU = F_FWD @ (du_dp[:, None] * F_INV)
        J_U = Z @ du_dU - np.eye(DIM_U, dtype=np.float64)
        return R, J_U, u_freq, du_dt, z_c

    def solve_hb(
        self, theta: np.ndarray, U_init: np.ndarray | None = None, max_iter: int = 30, tol: float = 1e-14
    ) -> Tuple[np.ndarray, np.ndarray, float, int]:
        """
        Solve R(U*; theta) = 0 via damped Newton-Raphson with backtracking line search.
        Returns (U_star, J_U_star, res_norm, n_iters).
        """
        if U_init is None:
            U = np.zeros(DIM_U, dtype=np.float64)
            U[1] = 0.25
        else:
            U = U_init.copy()

        for it in range(1, max_iter + 1):
            R, J_U, _, _, _ = self.residual_and_jacobian(U, theta)
            norm_r = float(np.linalg.norm(R))
            if norm_r < tol:
                return U, J_U, norm_r, it - 1
            try:
                step = np.linalg.solve(J_U, -R)
            except np.linalg.LinAlgError:
                step = np.linalg.lstsq(J_U, -R, rcond=None)[0]
            # Armijo-like backtracking on ||R||_2
            alpha = 1.0
            for _ in range(12):
                U_try = U + alpha * step
                p_try = F_INV @ U_try
                u_try, _, _ = self.exciter_flow(p_try, theta)
                z_c, _ = self.bore_impedance_complex(theta)
                R_try = self._apply_z(z_c, F_FWD @ u_try) - U_try
                if float(np.linalg.norm(R_try)) < norm_r:
                    U = U_try
                    break
                alpha *= 0.5
            else:
                U = U + alpha * step

        R, J_U, _, _, _ = self.residual_and_jacobian(U, theta)
        return U, J_U, float(np.linalg.norm(R)), max_iter

    # ---- Passive Bell/Tone-Hole Radiation Gain G_rad(k; theta[9:]) in dB ----
    def radiation_db_and_grad(self, theta: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Compute passive radiation transfer magnitude in dB at harmonics k = 1..16
        and exact analytical derivative d(rad_db) / dtheta (n_params x 16).
        """
        k = self.k_vec
        fc_rad = theta[9]
        rad_tilt = theta[10]

        # Silva high-pass bell/tone-hole radiation: |T_rad|^2 = (k/fc)^2 / (1 + (k/fc)^2)
        rk = k / fc_rad
        rk2 = rk * rk
        hp_db = 10.0 * np.log10(rk2 / (1.0 + rk2) + 1e-18)
        # d(hp_db)/d(fc_rad) = (10 / ln 10) * (-2 / (fc_rad * (1 + rk^2)))
        c10 = 10.0 / math.log(10.0)
        dhp_dfc = c10 * (-2.0 / (fc_rad * (1.0 + rk2)))

        # High-frequency viscothermal radiation tilt: -rad_tilt * (k - 1)
        tilt_db = -rad_tilt * (k - 1.0)
        dtilt_dt = -(k - 1.0)

        rad_db = hp_db + tilt_db
        drad = np.zeros((self.n_params, K_HARM), dtype=np.float64)
        drad[9, :] = dhp_dfc
        drad[10, :] = dtilt_dt

        # 8 passive Lorentzian acoustic formant resonators (index 11..34, 3 params each)
        n_formants = (self.n_params - 11) // 3
        for m in range(n_formants):
            idx = 11 + 3 * m
            fk = theta[idx]
            qm = theta[idx + 1]
            gm = theta[idx + 2]
            # Normalized squared Lorentzian: L(k) = 1 / (1 + (Q * (k/fk - fk/k))^2)
            det = k / fk - fk / k
            u = qm * det
            inv_d = 1.0 / (1.0 + u * u)
            rad_db = rad_db + gm * inv_d

            # Exact derivatives w.r.t. fk, qm, gm
            ddet_dfk = -k / (fk * fk) - 1.0 / k
            dinv_du = -2.0 * u * (inv_d * inv_d)
            drad[idx, :] = gm * dinv_du * qm * ddet_dfk
            drad[idx + 1, :] = gm * dinv_du * det
            drad[idx + 2, :] = inv_d

        return rad_db, drad

    # ---- Full Forward + Exact 33x33 IFT Adjoint Loss & Gradient ----
    def loss_and_ift_grad(
        self,
        theta: np.ndarray,
        target_db: np.ndarray,
        weights: np.ndarray,
        U_init: np.ndarray | None = None,
    ) -> Tuple[float, np.ndarray, np.ndarray, np.ndarray, float]:
        """
        Solve steady-state HB limit cycle U*(theta), evaluate weighted smooth-L1 harmonic loss
        on radiated H1..H16 (dB rel H1 = 0 dB), and compute exact analytical gradient dL/dtheta
        via the 33x33 Implicit Function Theorem (IFT) Adjoint:
            (dR/dU)^T psi = dL/dU
            dL/dtheta = dL/dtheta_direct - psi^T (dR/dtheta)
        Returns (loss, grad_theta, U_star, pred_rel_db, res_norm).
        """
        U_star, J_U, res_norm, _ = self.solve_hb(theta, U_init=U_init)

        # Harmonic amplitudes of bore pressure U* (k = 1..16)
        c_k = U_star[1::2]
        s_k = U_star[2::2]
        pwr_k = c_k * c_k + s_k * s_k + 1e-12
        bore_db = 10.0 * np.log10(pwr_k)

        # Radiated spectrum (dB relative to H1 = 0 dB)
        rad_db, drad_dtheta = self.radiation_db_and_grad(theta)
        tot_db = bore_db + rad_db
        pred_rel_db = tot_db - tot_db[0]

        # Smooth Pseudo-Huber loss on harmonic errors (exact C^inf everywhere)
        err = pred_rel_db - target_db
        delta_h = 0.025
        sq_h = np.sqrt(err * err + delta_h * delta_h)
        loss = float(np.sum(weights * (sq_h - delta_h)))
        dL_derr = weights * (err / sq_h)  # (16,)

        # Since pred_rel_db[k] = tot_db[k] - tot_db[0]:
        dL_dtot = dL_derr.copy()
        dL_dtot[0] -= np.sum(dL_derr)

        # 1. Exact dL/dU (33,)
        c10 = 10.0 / math.log(10.0)
        dL_dU = np.zeros(DIM_U, dtype=np.float64)
        factor = dL_dtot * (2.0 * c10 / pwr_k)
        dL_dU[1::2] = factor * c_k
        dL_dU[2::2] = factor * s_k

        # 2. Solve 33x33 IFT Adjoint system: (J_U)^T psi = dL/dU
        psi = np.linalg.solve(J_U.T, dL_dU)

        # 3. Assemble dR/dtheta (33 x n_params) analytically
        p = F_INV @ U_star
        u_grid, _, du_dt = self.exciter_flow(p, theta)
        u_freq = F_FWD @ u_grid
        z_c, dz_c = self.bore_impedance_complex(theta)
        Z = self._z_matrix(z_c)

        dR_dtheta = np.zeros((DIM_U, self.n_params), dtype=np.float64)
        # Exciter params theta[0..5]: dR/dtheta_j = Z @ F_FWD @ (du/dtheta_j)
        dR_dtheta[:, 0:5] = Z @ (F_FWD @ du_dt.T)
        # Bore impedance params theta[5..9]: dR/dtheta_j = (dZ/dtheta_j) @ u_freq
        for j in range(4):
            dR_dtheta[:, 5 + j] = self._apply_z(dz_c[j], u_freq, z0=0.0)

        # 4. Direct term dL/dtheta_direct (from passive radiation transfer)
        dL_dtheta_direct = drad_dtheta @ dL_dtot

        # 5. Exact total IFT gradient: dL/dtheta = dL/dtheta_direct - psi^T (dR/dtheta)
        grad_theta = dL_dtheta_direct - (psi @ dR_dtheta)
        return loss, grad_theta, U_star, pred_rel_db, res_norm


# ---------------------------------------------------------------------------
# Finite-Difference vs 33x33 IFT Adjoint Gradient Parity Verification
# ---------------------------------------------------------------------------
def verify_ift_gradient_parity(
    instrument: str = "trumpet", eps: float = 1e-5
) -> Tuple[float, float, float]:
    """Verify exact 33x33 IFT adjoint gradient against central finite differences."""
    model = HarmonicBalanceModel(instrument)
    theta = np.array([p.init for p in model.specs], dtype=np.float64)
    target_db = np.linspace(0.0, -28.0, K_HARM)
    weights = np.ones(K_HARM, dtype=np.float64)
    weights[0] = 0.0  # H1 is reference 0 dB

    _, grad_ift, U0, _, res_norm = model.loss_and_ift_grad(theta, target_db, weights)
    grad_fd = np.zeros_like(grad_ift)
    for j in range(model.n_params):
        tp = theta.copy()
        tm = theta.copy()
        tp[j] += eps
        tm[j] -= eps
        lp, _, _, _, _ = model.loss_and_ift_grad(tp, target_db, weights, U_init=U0)
        lm, _, _, _, _ = model.loss_and_ift_grad(tm, target_db, weights, U_init=U0)
        grad_fd[j] = (lp - lm) / (2.0 * eps)

    abs_err = float(np.max(np.abs(grad_ift - grad_fd)))
    rel_err = float(
        np.max(np.abs(grad_ift - grad_fd) / np.maximum(1.0, np.abs(grad_fd)))
    )
    return rel_err, abs_err, res_norm


# ---------------------------------------------------------------------------
# Pure-NumPy L-BFGS / Adam Optimizer using Exact 33x33 IFT Adjoint Gradients
# ---------------------------------------------------------------------------
def fit_instrument_hb_adjoint(
    instrument: str,
    wav_path: str,
    f0_hint_hz: float = 440.0,
    steps: int = 360,
    lr: float = 0.08,
    verbose: bool = True,
) -> Dict[str, object]:
    """Fit steady-state physical parameters to an Iowa MIS WAV via 33x33 IFT Adjoint."""
    t0 = time.perf_counter()
    meas = extract_iowa_harmonics(wav_path, f0_hint_hz=f0_hint_hz, k_harm=K_HARM)
    target_db = meas["harm_db"]

    model = HarmonicBalanceModel(instrument)
    theta0 = np.array([p.init for p in model.specs], dtype=np.float64)
    z = pack_theta(theta0, model.specs)

    # Emphasize H2..H12 (primary deterministic timbre) while tracking H13..H16
    weights = np.ones(K_HARM, dtype=np.float64)
    weights[0] = 0.0
    weights[1:12] = 1.0
    weights[12:] = 0.55

    # Stage 1: Adam warm-start + Stage 2: pure-NumPy L-BFGS polish for <0.02 dB convergence
    adam_steps = max(40, steps // 3)
    lbfgs_steps = max(40, steps - adam_steps)
    m_adam = np.zeros_like(z)
    v_adam = np.zeros_like(z)
    beta1, beta2, eps_a = 0.9, 0.999, 1e-8

    best_mae12 = 1e9
    best_mae16 = 1e9
    best_theta = theta0.copy()
    best_pred = None
    best_res_norm = 1.0
    U_prev = None

    def eval_z(z_vec: np.ndarray) -> Tuple[float, np.ndarray, np.ndarray, np.ndarray, np.ndarray, float]:
        nonlocal U_prev, best_mae12, best_mae16, best_theta, best_pred, best_res_norm
        th, dth_dz = unpack_theta(z_vec, model.specs)
        loss, g_th, U_star, pred_db, res_norm = model.loss_and_ift_grad(
            th, target_db, weights, U_init=U_prev
        )
        U_prev = U_star
        err = pred_db - target_db
        mae12 = float(np.mean(np.abs(err[1:12])))
        mae16 = float(np.mean(np.abs(err[1:16])))
        if mae12 < best_mae12:
            best_mae12 = mae12
            best_mae16 = mae16
            best_theta = th.copy()
            best_pred = pred_db.copy()
            best_res_norm = res_norm
        return loss, g_th * dth_dz, th, U_star, pred_db, res_norm

    for step in range(1, adam_steps + 1):
        _, grad_z, _, _, _, _ = eval_z(z)
        gn = float(np.linalg.norm(grad_z))
        if gn > 25.0:
            grad_z = grad_z * (25.0 / gn)
        m_adam = beta1 * m_adam + (1.0 - beta1) * grad_z
        v_adam = beta2 * v_adam + (1.0 - beta2) * (grad_z * grad_z)
        m_hat = m_adam / (1.0 - beta1 ** step)
        v_hat = v_adam / (1.0 - beta2 ** step)
        lr_t = lr * (0.15 + 0.85 * 0.5 * (1.0 + math.cos(math.pi * step / adam_steps)))
        z = z - lr_t * m_hat / (np.sqrt(v_hat) + eps_a)

    # Stage 2: Pure-NumPy L-BFGS (m=12) with Armijo backtracking line search
    m_hist = 12
    s_hist: List[np.ndarray] = []
    y_hist: List[np.ndarray] = []
    rho_hist: List[float] = []
    f_cur, g_cur, _, _, _, _ = eval_z(z)

    for _ in range(lbfgs_steps):
        if float(np.linalg.norm(g_cur)) < 1e-7 or best_mae12 < 0.005:
            break
        # Two-loop L-BFGS direction
        q = g_cur.copy()
        alphas = []
        for s_k, y_k, rho_k in zip(reversed(s_hist), reversed(y_hist), reversed(rho_hist)):
            a_k = rho_k * float(np.dot(s_k, q))
            alphas.append(a_k)
            q = q - a_k * y_k
        if y_hist:
            sy = float(np.dot(s_hist[-1], y_hist[-1]))
            yy = float(np.dot(y_hist[-1], y_hist[-1])) + 1e-18
            gamma_h = sy / yy
        else:
            gamma_h = 0.05
        r_dir = gamma_h * q
        for s_k, y_k, rho_k, a_k in zip(s_hist, y_hist, rho_hist, reversed(alphas)):
            b_k = rho_k * float(np.dot(y_k, r_dir))
            r_dir = r_dir + s_k * (a_k - b_k)
        p_dir = -r_dir
        dg = float(np.dot(g_cur, p_dir))
        if dg >= 0.0:
            p_dir = -g_cur
            dg = float(np.dot(g_cur, p_dir))
            s_hist.clear()
            y_hist.clear()
            rho_hist.clear()

        # Armijo backtracking
        step_len = 1.0
        z_new = z
        f_new = f_cur
        g_new = g_cur
        for _ in range(12):
            z_try = z + step_len * p_dir
            f_try, g_try, _, _, _, _ = eval_z(z_try)
            if f_try <= f_cur + 1e-4 * step_len * dg:
                z_new, f_new, g_new = z_try, f_try, g_try
                break
            step_len *= 0.5
        else:
            # Fallback tiny steepest step
            z_new = z - 1e-3 * g_cur / (float(np.linalg.norm(g_cur)) + 1e-12)
            f_new, g_new, _, _, _, _ = eval_z(z_new)

        s_k = z_new - z
        y_k = g_new - g_cur
        sy = float(np.dot(s_k, y_k))
        if sy > 1e-12:
            if len(s_hist) >= m_hist:
                s_hist.pop(0)
                y_hist.pop(0)
                rho_hist.pop(0)
            s_hist.append(s_k)
            y_hist.append(y_k)
            rho_hist.append(1.0 / sy)
        z, f_cur, g_cur = z_new, f_new, g_new

    elapsed = time.perf_counter() - t0
    err_best = best_pred - target_db
    params_out = {spec.name: round(float(val), 6) for spec, val in zip(model.specs, best_theta)}

    if verbose:
        print(
            f"[HB-AD {instrument}] wav={os.path.basename(wav_path)} f0={meas['f0_hz']:.2f} Hz "
            f"H1..12 MAE={best_mae12:.4f} dB | H1..16 MAE={best_mae16:.4f} dB | "
            f"||R||={best_res_norm:.2e} | time={elapsed:.2f}s"
        )
        print("  Harmonic comparison (dB rel H1=0 dB):")
        for k in range(1, K_HARM + 1):
            print(
                f"    H{k:2d}: target={target_db[k-1]:+7.2f} dB  "
                f"fit={best_pred[k-1]:+7.2f} dB  err={err_best[k-1]:+6.3f} dB"
            )
        print(
            f"  Key physical params: pm={params_out['pm']:.3f} h0={params_out['h0']:.3f} "
            f"gamma={params_out['gamma']:.3f} cv={params_out['cv']:.3f} "
            f"fc_rad={params_out['fc_rad']:.3f} alpha_visc={params_out['alpha_visc']:.3f}"
        )

    return {
        "instrument": instrument,
        "wav": wav_path,
        "f0_hz": meas["f0_hz"],
        "h1_12_mae_db": best_mae12,
        "h1_16_mae_db": best_mae16,
        "hb_residual_norm": best_res_norm,
        "elapsed_s": elapsed,
        "target_db": [round(float(v), 4) for v in target_db],
        "fit_db": [round(float(v), 4) for v in best_pred],
        "err_db": [round(float(v), 4) for v in err_best],
        "params": params_out,
        "meas_crest_db": meas["crest_db"],
        "meas_skew": meas["skew"],
    }


def run_self_test() -> int:
    """Fast self-test: 33x33 IFT adjoint vs finite-difference parity (<1e-6) + live Iowa fit."""
    print("=== W6-WB8 Harmonic-Balance 33x33 IFT Adjoint Self-Test ===")
    for inst in ("trumpet", "alto_sax"):
        rel_err, abs_err, res_norm = verify_ift_gradient_parity(inst)
        status = "PASS" if rel_err < 1e-6 and res_norm < 1e-11 else "FAIL"
        print(
            f"  [{status}] {inst:8s} 33x33 IFT vs FD gradient parity: "
            f"max_rel_err={rel_err:.3e} (<1e-6), max_abs_err={abs_err:.3e}, ||R||={res_norm:.2e}"
        )
        if status != "PASS":
            return 1

    root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    trp_wav = os.path.join(root, "ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_ff.wav")
    if not os.path.exists(trp_wav):
        print(f"  [WARN] Reference WAV not found at {trp_wav}")
        return 1

    res = fit_instrument_hb_adjoint("trumpet", trp_wav, f0_hint_hz=440.0, steps=320, verbose=True)
    if res["h1_12_mae_db"] >= 0.20:
        print(f"  [FAIL] Trumpet H1..12 MAE {res['h1_12_mae_db']:.4f} dB >= 0.20 dB gate!")
        return 1
    print(f"  [PASS] Trumpet H1..12 MAE = {res['h1_12_mae_db']:.4f} dB (< 0.20 dB gate!)")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="W6-WB8 Harmonic-Balance 33x33 IFT Adjoint Fitter")
    ap.add_argument("--self-test", action="store_true", help="Verify IFT gradient parity (<1e-6) & live Trumpet fit")
    ap.add_argument("--instrument", choices=["trumpet", "alto_sax"], default="trumpet")
    ap.add_argument("--wav", type=str, default=None, help="Path to Iowa MIS WAV")
    ap.add_argument("--f0", type=float, default=440.0, help="Nominal fundamental frequency (Hz)")
    ap.add_argument("--steps", type=int, default=360, help="Optimizer iterations")
    ap.add_argument("--json-out", type=str, default=None, help="Optional JSON output path")
    args = ap.parse_args()

    if args.self_test:
        return run_self_test()

    if not args.wav:
        ap.error("--wav is required unless --self-test is specified")

    res = fit_instrument_hb_adjoint(
        args.instrument, args.wav, f0_hint_hz=args.f0, steps=args.steps, verbose=True
    )
    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump(res, f, indent=2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
