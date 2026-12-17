#!/usr/bin/env python3
"""
Multi-Clip Diverse-Corpus Trainer for Pure-Rust Causal Saxophone `ExciterSSM-16`
(Wave 4 Moonshot 3+ — Alto Sax & Tenor Sax `< 12 KB` Energy-Passive Micro-Residuals).

Exact PyTorch & f64 NumPy mirror of `src/exciter_ssm.rs` (`ExciterSsm<16>`, 2,835 f32
params = 11,340 bytes < 12 KB) with `< 1e-12` Python<->Rust parity verification.

Multi-clip diverse training & strict unseen holdout splits:
  - `alto_sax_w4`:
      TRAIN:  alto_sax_iowa_a4 (first 75% active), alto_sax_iowa_a4_ff,
              alto_sax_iowa_a4_pp, alto_sax_solo_dry (21 notes G3..F4)
      UNSEEN: alto_sax_iowa_a4 (final 25% active tail), alto_sax_iowa_g4_mf (unseen pitch G4)
  - `tenor_sax_w4`:
      TRAIN:  tenor_sax_jazz (first 70% active), tenor_sax_natmin (59 notes C3..Bb4)
      UNSEEN: tenor_sax_jazz (final 30% active tail), tenor_sax_improv (unseen player/improv)

Usage:
  uv run --with torch --with numpy --with scipy python3 tools/diff_fit/train_sax_ssm.py \\
      --suite alto_sax_w4 --pms-dir /tmp/w4_agent1/renders/phys_v5 --steps 360 --verify-rust
  uv run --with torch --with numpy --with scipy python3 tools/diff_fit/train_sax_ssm.py \\
      --suite tenor_sax_w4 --pms-dir /tmp/w4_agent1/renders/phys_v5 --steps 360 --verify-rust
"""

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "bench"))

import bench as B  # noqa: E402
import duplicate_cc0_solo as D  # noqa: E402

IN_DIM = 8
H_STATES = 16
MAX_ALPHA_MAX = 0.25
SIGMA_MIN = 1.0e-2
EPS_MIN = 1.0e-12
NUM_PARAMS_H16 = (
    H_STATES * IN_DIM
    + H_STATES
    + 2 * (7 * H_STATES + 2 * H_STATES * H_STATES + 3 * H_STATES + 2 * H_STATES * IN_DIM)
    + (2 * H_STATES * H_STATES + 4 * H_STATES + 2 * H_STATES * IN_DIM + 1)
    + 2
)
assert NUM_PARAMS_H16 == 2835, NUM_PARAMS_H16


def causal_one_pole(x: np.ndarray, a: float, b0: float | None = None) -> np.ndarray:
    """Strictly causal 1-pole filter y[n] = b0 * x[n] + a * y[n - 1], y[-1] = 0."""
    if b0 is None:
        b0 = 1.0 - a
    from scipy.signal import lfilter

    return lfilter([b0], [1.0, -a], x).astype(np.float64)


def parse_f0_track_from_events(
    events_path: str | Path,
    n_samples: int,
    fs: float,
    default_f0: float = 440.0,
    lead_in_s: float = 0.0,
) -> np.ndarray:
    """Reconstruct exact per-sample `f0[n]` (Hz) from a `pms_bench` `.events` script."""
    f0_arr = np.full(n_samples, float(default_f0), dtype=np.float64)
    p = Path(events_path)
    if not p.is_file():
        return f0_arr
    cur_note = None
    cur_pb_semi = 0.0
    events = []
    for ln in p.read_text().splitlines():
        toks = ln.split()
        if len(toks) < 3 or toks[0] == "clip":
            continue
        try:
            t_s = float(toks[0]) - lead_in_s
        except ValueError:
            continue
        idx = max(0, min(n_samples, int(round(t_s * fs))))
        kind = toks[1]
        if kind == "on" and len(toks) >= 3:
            events.append((idx, "on", float(toks[2])))
        elif kind == "pb" and len(toks) >= 3:
            val = float(toks[2])
            semi = ((min(max(val, 0.0), 16383.0) - 8192.0) / 8192.0) * 2.0
            events.append((idx, "pb", semi))
    if not events:
        return f0_arr
    events.sort(key=lambda e: e[0])
    for _, k, v in events:
        if k == "on":
            cur_note = v
            break
    if cur_note is None:
        return f0_arr
    prev_idx = 0
    for idx, k, v in events:
        if idx > prev_idx:
            hz = 440.0 * (2.0 ** ((cur_note + cur_pb_semi - 69.0) / 12.0))
            f0_arr[prev_idx:idx] = max(hz, 20.0)
            prev_idx = idx
        if k == "on":
            cur_note = v
        elif k == "pb":
            cur_pb_semi = v
    if prev_idx < n_samples:
        hz = 440.0 * (2.0 ** ((cur_note + cur_pb_semi - 69.0) / 12.0))
        f0_arr[prev_idx:n_samples] = max(hz, 20.0)
    return f0_arr


def extract_causal_features(y_mono: np.ndarray, fs: float, f0_hz: float | np.ndarray = 440.0) -> np.ndarray:
    """Extract strictly causal 8-channel physical conditioning `x[T, 8]`,
    matching `ExciterFeatureState::tick` in `src/reed.rs` to `< 1e-12`."""
    y = np.asarray(y_mono, dtype=np.float64)
    n = len(y)
    u_phys = y

    dy = np.empty_like(y)
    dy[0] = y[0]
    dy[1:] = y[1:] - y[:-1]

    if np.ndim(f0_hz) == 0:
        f0_s = max(float(f0_hz), 50.0)
        a_bore = math.exp(-2.0 * math.pi * f0_s / fs)
        p_bore = causal_one_pole(y, a_bore, (1.0 - a_bore) * math.sqrt(2.0))
        dp_mouth = dy * (fs / (2.0 * math.pi * f0_s))
        f0_norm = np.full(n, math.log2(max(float(f0_hz), 20.0) / 440.0), dtype=np.float64)
    else:
        from scipy.signal import lfilter

        f0_arr = np.asarray(f0_hz, dtype=np.float64)[:n]
        f0_safe = np.maximum(f0_arr, 50.0)
        a_arr = np.exp(-2.0 * math.pi * f0_safe / fs)
        b0_arr = (1.0 - a_arr) * math.sqrt(2.0)
        p_bore = np.empty(n, dtype=np.float64)
        state = 0.0
        chg = np.flatnonzero(np.diff(a_arr) != 0.0) + 1
        starts = np.concatenate(([0], chg))
        ends = np.concatenate((chg, [n]))
        for s0, s1 in zip(starts, ends):
            a_v = float(a_arr[s0])
            b0_v = float(b0_arr[s0])
            seg, _ = lfilter([b0_v], [1.0, -a_v], y[s0:s1], zi=[a_v * state])
            p_bore[s0:s1] = seg
            state = float(seg[-1])
        dp_mouth = dy * (fs / (2.0 * math.pi * f0_safe))
        f0_norm = np.log2(np.maximum(f0_arr, 20.0) / 440.0)

    y2 = y * y
    a_env = math.exp(-1.0 / (0.010 * fs))
    env_rms = np.sqrt(np.maximum(causal_one_pole(y2, a_env), 0.0))
    env = env_rms * 4.0

    a_fast = math.exp(-1.0 / (0.003 * fs))
    a_slow = math.exp(-1.0 / (0.035 * fs))
    env_fast = np.sqrt(np.maximum(causal_one_pole(y2, a_fast), 0.0))
    env_slow = np.sqrt(np.maximum(causal_one_pole(y2, a_slow), 0.0))
    d_env = (env_fast - env_slow) * 12.0

    active = (env_rms > 1.5e-3).astype(np.float64)
    a_age = math.exp(-1.0 / (0.060 * fs))
    age_sat = causal_one_pole(active, a_age)

    a_br = math.exp(-1.0 / (0.015 * fs))
    hf_rms = np.sqrt(np.maximum(causal_one_pole(dp_mouth * dp_mouth, a_br), 0.0))
    lf_rms = np.sqrt(np.maximum(causal_one_pole(y2, a_br), 0.0))
    bright_ctrl = np.clip(hf_rms / (lf_rms + 1.0e-3), 0.0, 4.0) * 0.25

    return np.stack(
        [u_phys, p_bore, dp_mouth, f0_norm, env, d_env, age_sat, bright_ctrl], axis=-1
    )


def softplus_np(x: np.ndarray) -> np.ndarray:
    x = np.asarray(x, dtype=np.float64)
    return np.where(x > 20.0, x, np.where(x < -40.0, 0.0, np.log1p(np.exp(np.clip(x, -40.0, 20.0)))))


def softplus_inv_np(y: np.ndarray) -> np.ndarray:
    y = np.maximum(np.asarray(y, dtype=np.float64), 1.0e-6)
    return np.where(y > 20.0, y, np.log(np.expm1(np.clip(y, 1.0e-6, 20.0))))


def zoh_discretize_torch(
    sigma: torch.Tensor,
    omega: torch.Tensor,
    b_re: torch.Tensor,
    b_im: torch.Tensor,
    fs: float,
):
    """Exact real-arithmetic Zero-Order Hold discretization matching `src/exciter_ssm.rs`."""
    dt = 1.0 / fs
    nyq_rad = 0.98 * math.pi * fs
    sigma_c = torch.clamp(sigma, min=SIGMA_MIN)
    omega_c = torch.clamp(omega, min=-nyq_rad, max=nyq_rad)

    mag = torch.exp(-sigma_c * dt).clamp(max=1.0 - 1.0e-7)
    theta = omega_c * dt
    lr = mag * torch.cos(theta)
    li = mag * torch.sin(theta)

    s_re = -sigma_c
    s_im = omega_c
    z_re = s_re * dt
    z_im = s_im * dt
    z_norm2 = z_re * z_re + z_im * z_im

    z2_re = z_re * z_re - z_im * z_im
    z2_im = 2.0 * z_re * z_im
    g_tay_re = dt * (1.0 + 0.5 * z_re + (1.0 / 6.0) * z2_re)
    g_tay_im = dt * (0.5 * z_im + (1.0 / 6.0) * z2_im)

    num_re = lr - 1.0
    num_im = li
    denom = (s_re * s_re + s_im * s_im).clamp(min=1.0e-20)
    g_ex_re = (num_re * s_re + num_im * s_im) / denom
    g_ex_im = (num_im * s_re - num_re * s_im) / denom

    small = z_norm2 < 1.0e-10
    g_re = torch.where(small, g_tay_re, g_ex_re)
    g_im = torch.where(small, g_tay_im, g_ex_im)

    bbar_re = g_re * b_re - g_im * b_im
    bbar_im = g_re * b_im + g_im * b_re
    return sigma_c, omega_c, lr, li, bbar_re, bbar_im


class SsmBlockTorch(nn.Module):
    """Exact PyTorch mirror of `SsmBlockWeights<16>` + `SsmBlockRuntime<16>`."""

    def __init__(self, h: int, f0_hz: float, block_idx: int, sigma_min_train: float = 25.0):
        super().__init__()
        self.h = h
        self.log_sigma_min = math.log(max(float(sigma_min_train), SIGMA_MIN))
        if block_idx == 0:
            freqs = np.geomspace(max(110.0, 0.5 * f0_hz), 11500.0, h)
            q_vals = np.linspace(2.5, 6.0, h)
        else:
            freqs = np.geomspace(140.0, 13500.0, h)
            q_vals = np.linspace(1.6, 4.5, h)
        omega_init = 2.0 * math.pi * freqs
        sigma_init = np.clip(omega_init / (2.0 * q_vals), max(25.0, float(sigma_min_train)), 12000.0)

        self.log_sigma = nn.Parameter(torch.tensor(np.log(sigma_init), dtype=torch.float32))
        self.omega_khz = nn.Parameter(
            torch.tensor(omega_init / (2.0 * math.pi * 1000.0), dtype=torch.float32)
        )
        self.b_re_norm = nn.Parameter(torch.randn(h) * 0.30)
        self.b_im_norm = nn.Parameter(torch.randn(h) * 0.30)
        self.c_re = nn.Parameter(torch.randn(h) * 0.30)
        self.c_im = nn.Parameter(torch.randn(h) * 0.30)
        self.d_skip = nn.Parameter(torch.zeros(h))

        s = 1.0 / math.sqrt(h)
        self.glu_w_val = nn.Parameter(torch.randn(h, h) * s * 0.45)
        self.glu_b_val = nn.Parameter(torch.zeros(h))
        self.glu_w_gate = nn.Parameter(torch.randn(h, h) * s * 0.45)
        self.glu_b_gate = nn.Parameter(torch.zeros(h))
        self.film_gamma = nn.Parameter(torch.randn(h, IN_DIM) * 0.12)
        self.film_beta = nn.Parameter(torch.randn(h, IN_DIM) * 0.12)
        self.res_scale = nn.Parameter(torch.full((h,), 0.40))

    def effective_ssm_params(self):
        sigma = torch.exp(self.log_sigma.clamp(self.log_sigma_min, 10.5)).clamp(min=SIGMA_MIN)
        omega = self.omega_khz * (2.0 * math.pi * 1000.0)
        b_re = self.b_re_norm * sigma
        b_im = self.b_im_norm * sigma
        return sigma, omega, b_re, b_im

    def forward(self, u: torch.Tensor, x: torch.Tensor, fs: float, t_vec: torch.Tensor) -> torch.Tensor:
        bsz, t_len, h = u.shape
        sigma, omega, b_re, b_im = self.effective_ssm_params()
        sigma_c, omega_c, _lr, _li, bbar_re, bbar_im = zoh_discretize_torch(
            sigma, omega, b_re, b_im, fs
        )

        decay = torch.exp(-sigma_c[:, None] * t_vec[None, :])
        phase = omega_c[:, None] * t_vec[None, :]
        lam_m_re = decay * torch.cos(phase)
        lam_m_im = decay * torch.sin(phase)

        cb_re = self.c_re * bbar_re - self.c_im * bbar_im
        cb_im = self.c_re * bbar_im + self.c_im * bbar_re
        h_ir = cb_re[:, None] * lam_m_re - cb_im[:, None] * lam_m_im
        h_ir = h_ir.clone()
        h_ir[:, 0] = h_ir[:, 0] + self.d_skip

        n_fft = 1 << (2 * t_len - 1).bit_length()
        u_bt = u.transpose(1, 2)
        y_bt = torch.fft.irfft(
            torch.fft.rfft(u_bt, n=n_fft) * torch.fft.rfft(h_ir, n=n_fft).unsqueeze(0),
            n=n_fft,
        )[..., :t_len]
        y = y_bt.transpose(1, 2)

        val_pre = (
            torch.matmul(y, self.glu_w_val.t())
            + self.glu_b_val
            + torch.matmul(x, self.film_beta.t())
        )
        gate_pre = (
            torch.matmul(y, self.glu_w_gate.t())
            + self.glu_b_gate
            + torch.matmul(x, self.film_gamma.t())
        )
        gated = torch.tanh(val_pre) * torch.sigmoid(gate_pre)
        return u + gated * self.res_scale

    @torch.no_grad()
    def export_dict(self) -> dict[str, np.ndarray]:
        sigma, omega, b_re, b_im = self.effective_ssm_params()
        sigma_np = sigma.detach().cpu().numpy().astype(np.float64)
        alpha_np = softplus_inv_np(sigma_np).astype(np.float32)
        return {
            "alpha": alpha_np,
            "omega": omega.detach().cpu().numpy().astype(np.float32),
            "b_re": b_re.detach().cpu().numpy().astype(np.float32),
            "b_im": b_im.detach().cpu().numpy().astype(np.float32),
            "c_re": self.c_re.detach().cpu().numpy().astype(np.float32),
            "c_im": self.c_im.detach().cpu().numpy().astype(np.float32),
            "d_skip": self.d_skip.detach().cpu().numpy().astype(np.float32),
            "glu_w_val": self.glu_w_val.detach().cpu().numpy().astype(np.float32),
            "glu_b_val": self.glu_b_val.detach().cpu().numpy().astype(np.float32),
            "glu_w_gate": self.glu_w_gate.detach().cpu().numpy().astype(np.float32),
            "glu_b_gate": self.glu_b_gate.detach().cpu().numpy().astype(np.float32),
            "film_gamma": self.film_gamma.detach().cpu().numpy().astype(np.float32),
            "film_beta": self.film_beta.detach().cpu().numpy().astype(np.float32),
            "res_scale": self.res_scale.detach().cpu().numpy().astype(np.float32),
        }


class ExciterSsm16Torch(nn.Module):
    """Exact PyTorch mirror of `ExciterSsm<16>` (`2,835` f32 params = `11,340` bytes)."""

    def __init__(self, f0_hz: float = 440.0, alpha_max: float = 0.25, eps: float = 1.0e-6, sigma_min_train: float = 25.0):
        super().__init__()
        self.h = H_STATES
        self.alpha_max = float(min(max(alpha_max, 0.0), MAX_ALPHA_MAX))
        self.eps = float(max(eps, EPS_MIN))

        self.in_w = nn.Parameter(torch.randn(self.h, IN_DIM) * (1.0 / math.sqrt(IN_DIM)))
        self.in_b = nn.Parameter(torch.zeros(self.h))

        self.block1 = SsmBlockTorch(self.h, f0_hz, block_idx=0, sigma_min_train=sigma_min_train)
        self.block2 = SsmBlockTorch(self.h, f0_hz, block_idx=1, sigma_min_train=sigma_min_train)

        s = 1.0 / math.sqrt(self.h)
        self.ro_w1 = nn.Parameter(torch.randn(self.h, self.h) * s * 0.45)
        self.ro_b1 = nn.Parameter(torch.zeros(self.h))
        self.ro_w2 = nn.Parameter(torch.randn(self.h, self.h) * s * 0.45)
        self.ro_b2 = nn.Parameter(torch.zeros(self.h))
        self.ro_film_gamma = nn.Parameter(torch.randn(self.h, IN_DIM) * 0.12)
        self.ro_film_beta = nn.Parameter(torch.randn(self.h, IN_DIM) * 0.12)
        self.ro_out_w = nn.Parameter(torch.randn(self.h) * 0.02)
        self.ro_skip_w = nn.Parameter(torch.randn(self.h) * 0.01)
        self.ro_out_b = nn.Parameter(torch.zeros(1))

    def forward(self, x: torch.Tensor, fs: float, t_vec: torch.Tensor) -> torch.Tensor:
        u0 = torch.matmul(x, self.in_w.t()) + self.in_b
        u1 = self.block1(u0, x, fs, t_vec)
        u2 = self.block2(u1, x, fs, t_vec)

        v_pre = torch.matmul(u2, self.ro_w1.t()) + self.ro_b1 + torch.matmul(x, self.ro_film_beta.t())
        g_pre = torch.matmul(u2, self.ro_w2.t()) + self.ro_b2 + torch.matmul(x, self.ro_film_gamma.t())
        gated = torch.tanh(v_pre) * torch.sigmoid(g_pre)
        delta_u_raw = (
            torch.matmul(gated, self.ro_out_w)
            + torch.matmul(u2, self.ro_skip_w)
            + self.ro_out_b
        )

        e_phys = torch.hypot(x[..., 0], x[..., 1])
        cap = self.alpha_max * e_phys
        return cap * torch.tanh(delta_u_raw / (cap + self.eps))

    @torch.no_grad()
    def export_weights(self) -> dict:
        return {
            "in_w": self.in_w.detach().cpu().numpy().astype(np.float32),
            "in_b": self.in_b.detach().cpu().numpy().astype(np.float32),
            "block1": self.block1.export_dict(),
            "block2": self.block2.export_dict(),
            "readout": {
                "w1": self.ro_w1.detach().cpu().numpy().astype(np.float32),
                "b1": self.ro_b1.detach().cpu().numpy().astype(np.float32),
                "w2": self.ro_w2.detach().cpu().numpy().astype(np.float32),
                "b2": self.ro_b2.detach().cpu().numpy().astype(np.float32),
                "film_gamma": self.ro_film_gamma.detach().cpu().numpy().astype(np.float32),
                "film_beta": self.ro_film_beta.detach().cpu().numpy().astype(np.float32),
                "out_w": self.ro_out_w.detach().cpu().numpy().astype(np.float32),
                "skip_w": self.ro_skip_w.detach().cpu().numpy().astype(np.float32),
                "out_b": float(self.ro_out_b.detach().cpu().item()),
            },
            "alpha_max": np.float32(self.alpha_max),
            "eps": np.float32(self.eps),
        }


def flatten_weights_f32(w: dict) -> np.ndarray:
    parts = [w["in_w"].ravel(), w["in_b"].ravel()]
    for bkey in ("block1", "block2"):
        b = w[bkey]
        for k in (
            "alpha",
            "omega",
            "b_re",
            "b_im",
            "c_re",
            "c_im",
            "d_skip",
            "glu_w_val",
            "glu_b_val",
            "glu_w_gate",
            "glu_b_gate",
            "film_gamma",
            "film_beta",
            "res_scale",
        ):
            parts.append(np.asarray(b[k], dtype=np.float32).ravel())
    r = w["readout"]
    for k in ("w1", "b1", "w2", "b2", "film_gamma", "film_beta", "out_w", "skip_w"):
        parts.append(np.asarray(r[k], dtype=np.float32).ravel())
    parts.append(np.array([r["out_b"], w["alpha_max"], w["eps"]], dtype=np.float32))
    flat = np.concatenate(parts).astype(np.float32)
    assert len(flat) == NUM_PARAMS_H16, f"Expected {NUM_PARAMS_H16} floats, got {len(flat)}"
    return flat


def forward_reference_f64_numpy(w: dict, x_seq: np.ndarray, fs: float) -> np.ndarray:
    """Exact `f64` NumPy forward pass matching `src/exciter_ssm.rs` to `< 1e-12`."""
    x = np.asarray(x_seq, dtype=np.float64)
    t_len = len(x)
    dt = 1.0 / fs
    nyq_rad = 0.98 * math.pi * fs

    def sigmoid_np(v):
        vc = np.clip(v, -60.0, 60.0)
        return np.where(v >= 0.0, 1.0 / (1.0 + np.exp(-vc)), np.exp(vc) / (1.0 + np.exp(vc)))

    def run_block(b: dict, u: np.ndarray) -> np.ndarray:
        alpha = np.asarray(b["alpha"], dtype=np.float32).astype(np.float64)
        omega = np.clip(np.asarray(b["omega"], dtype=np.float32).astype(np.float64), -nyq_rad, nyq_rad)
        sigma = np.maximum(softplus_np(alpha), SIGMA_MIN)

        mag = np.minimum(np.exp(-sigma * dt), 1.0 - 1.0e-15)
        theta = omega * dt
        lr = mag * np.cos(theta)
        li = mag * np.sin(theta)

        s_re = -sigma
        s_im = omega
        z_re = s_re * dt
        z_im = s_im * dt
        z_norm2 = z_re * z_re + z_im * z_im
        z2_re = z_re * z_re - z_im * z_im
        z2_im = 2.0 * z_re * z_im
        g_tay_re = dt * (1.0 + 0.5 * z_re + (1.0 / 6.0) * z2_re)
        g_tay_im = dt * (0.5 * z_im + (1.0 / 6.0) * z2_im)
        denom = s_re * s_re + s_im * s_im
        g_ex_re = ((lr - 1.0) * s_re + li * s_im) / denom
        g_ex_im = (li * s_re - (lr - 1.0) * s_im) / denom
        g_re = np.where(z_norm2 < 1.0e-10, g_tay_re, g_ex_re)
        g_im = np.where(z_norm2 < 1.0e-10, g_tay_im, g_ex_im)

        br = np.asarray(b["b_re"], dtype=np.float32).astype(np.float64)
        bi = np.asarray(b["b_im"], dtype=np.float32).astype(np.float64)
        bbar_re = g_re * br - g_im * bi
        bbar_im = g_re * bi + g_im * br

        cr = np.asarray(b["c_re"], dtype=np.float32).astype(np.float64)
        ci = np.asarray(b["c_im"], dtype=np.float32).astype(np.float64)
        d_skip = np.asarray(b["d_skip"], dtype=np.float32).astype(np.float64)

        t_idx = np.arange(t_len, dtype=np.float64)
        decay = np.exp(-sigma[:, None] * (t_idx[None, :] * dt))
        phase = omega[:, None] * (t_idx[None, :] * dt)
        cb_re = cr * bbar_re - ci * bbar_im
        cb_im = cr * bbar_im + ci * bbar_re
        h_ir = cb_re[:, None] * (decay * np.cos(phase)) - cb_im[:, None] * (decay * np.sin(phase))
        h_ir[:, 0] += d_skip

        n_fft = 1 << (2 * t_len - 1).bit_length()
        y_ht = np.fft.irfft(
            np.fft.rfft(u.T, n=n_fft) * np.fft.rfft(h_ir, n=n_fft),
            n=n_fft,
        )[:, :t_len]
        y = y_ht.T

        w_v = np.asarray(b["glu_w_val"], dtype=np.float32).astype(np.float64)
        b_v = np.asarray(b["glu_b_val"], dtype=np.float32).astype(np.float64)
        w_g = np.asarray(b["glu_w_gate"], dtype=np.float32).astype(np.float64)
        b_g = np.asarray(b["glu_b_gate"], dtype=np.float32).astype(np.float64)
        fg = np.asarray(b["film_gamma"], dtype=np.float32).astype(np.float64)
        fb = np.asarray(b["film_beta"], dtype=np.float32).astype(np.float64)
        rs = np.asarray(b["res_scale"], dtype=np.float32).astype(np.float64)

        v_pre = y @ w_v.T + b_v + x @ fb.T
        g_pre = y @ w_g.T + b_g + x @ fg.T
        return u + (np.tanh(v_pre) * sigmoid_np(g_pre)) * rs

    in_w = np.asarray(w["in_w"], dtype=np.float32).astype(np.float64)
    in_b = np.asarray(w["in_b"], dtype=np.float32).astype(np.float64)
    u0 = x @ in_w.T + in_b
    u1 = run_block(w["block1"], u0)
    u2 = run_block(w["block2"], u1)

    r = w["readout"]
    w1 = np.asarray(r["w1"], dtype=np.float32).astype(np.float64)
    b1 = np.asarray(r["b1"], dtype=np.float32).astype(np.float64)
    w2 = np.asarray(r["w2"], dtype=np.float32).astype(np.float64)
    b2 = np.asarray(r["b2"], dtype=np.float32).astype(np.float64)
    fg = np.asarray(r["film_gamma"], dtype=np.float32).astype(np.float64)
    fb = np.asarray(r["film_beta"], dtype=np.float32).astype(np.float64)
    ow = np.asarray(r["out_w"], dtype=np.float32).astype(np.float64)
    sw = np.asarray(r["skip_w"], dtype=np.float32).astype(np.float64)
    ob = float(np.float32(r["out_b"]))

    v_pre = u2 @ w1.T + b1 + x @ fb.T
    g_pre = u2 @ w2.T + b2 + x @ fg.T
    raw = (np.tanh(v_pre) * sigmoid_np(g_pre)) @ ow + u2 @ sw + ob

    am = float(np.clip(float(np.float32(w["alpha_max"])), 0.0, MAX_ALPHA_MAX))
    eps = max(float(np.float32(w["eps"])), EPS_MIN)
    e_phys = np.hypot(x[:, 0], x[:, 1])
    cap = am * e_phys
    return np.where(e_phys > 0.0, cap * np.tanh(raw / (cap + eps)), 0.0)


def format_rust_const(w: dict, const_name: str) -> str:
    def fmt_f32(v: float) -> str:
        fv = float(np.float32(v))
        if fv == 0.0 or not math.isfinite(fv):
            return "0.0"
        return f"{fv:.7e}"

    def arr1(prefix: str, a: np.ndarray) -> str:
        vals = ", ".join(fmt_f32(v) for v in a.ravel())
        return f"{prefix}: [{vals}],\n"

    def mat2(prefix: str, m: np.ndarray) -> str:
        lines = [f"{prefix}: [\n"]
        for row in m:
            vals = ", ".join(fmt_f32(v) for v in row)
            lines.append(f"        [{vals}],\n")
        lines.append("    ],\n")
        return "".join(lines)

    def blk(name: str, b: dict) -> str:
        out = [f"    {name}: SsmBlockWeights {{\n"]
        for k in ("alpha", "omega", "b_re", "b_im", "c_re", "c_im", "d_skip"):
            out.append(arr1(f"        {k}", b[k]))
        out.append(mat2("        glu_w_val", b["glu_w_val"]))
        out.append(arr1("        glu_b_val", b["glu_b_val"]))
        out.append(mat2("        glu_w_gate", b["glu_w_gate"]))
        out.append(arr1("        glu_b_gate", b["glu_b_gate"]))
        out.append(mat2("        film_gamma", b["film_gamma"]))
        out.append(mat2("        film_beta", b["film_beta"]))
        out.append(arr1("        res_scale", b["res_scale"]))
        out.append("    },\n")
        return "".join(out)

    r = w["readout"]
    parts = [
        f"const {const_name}: ExciterSsmWeights16 = ExciterSsmWeights {{\n",
        mat2("    in_w", w["in_w"]),
        arr1("    in_b", w["in_b"]),
        blk("block1", w["block1"]),
        blk("block2", w["block2"]),
        "    readout: ReadoutWeights {\n",
        mat2("        w1", r["w1"]),
        arr1("        b1", r["b1"]),
        mat2("        w2", r["w2"]),
        arr1("        b2", r["b2"]),
        mat2("        film_gamma", r["film_gamma"]),
        mat2("        film_beta", r["film_beta"]),
        arr1("        out_w", r["out_w"]),
        arr1("        skip_w", r["skip_w"]),
        f"        out_b: {fmt_f32(r['out_b'])},\n",
        "    },\n",
        f"    alpha_max: {fmt_f32(w['alpha_max'])},\n",
        f"    eps: {fmt_f32(w['eps'])},\n",
        "};\n",
    ]
    return "".join(parts)


def compute_melgram_torch(
    y_stereo: torch.Tensor, hann_t: torch.Tensor, mel_t: torch.Tensor
) -> torch.Tensor:
    """Exact differentiable PyTorch mirror of `bench.melgram` on `[2, T]` stereo audio."""
    frames = y_stereo.unfold(dimension=1, size=2048, step=480)
    spec_pwr = torch.fft.rfft(frames * hann_t, dim=-1).abs().pow(2)
    mel_pwr_ch = torch.matmul(spec_pwr, mel_t.t()) / (2048.0 * 2048.0 / 16.0)
    mel_pwr = 0.5 * (mel_pwr_ch[0].clamp_min(1.0e-12) + mel_pwr_ch[1].clamp_min(1.0e-12))
    return 10.0 * torch.log10(mel_pwr.clamp_min(1.0e-12))


def verify_rust_parity(
    w: dict, x_sample: np.ndarray, expected_f64: np.ndarray, cargo_target_dir: str | None = None
) -> tuple[float, str]:
    """Verify `< 1e-12` numerical parity against compiled pure-Rust `ExciterSsm<16>::tick()`."""
    flat = flatten_weights_f32(w)
    with tempfile.TemporaryDirectory(prefix="sax_ssm_parity_") as tmp:
        tmp_p = Path(tmp)
        flat.astype("<f4").tofile(tmp_p / "weights.f32")
        np.ascontiguousarray(x_sample, dtype="<f8").tofile(tmp_p / "inputs.f64")
        np.ascontiguousarray(expected_f64, dtype="<f8").tofile(tmp_p / "expected.f64")

        env = os.environ.copy()
        env["EXCITER_SSM_PARITY_DIR"] = str(tmp_p)
        if cargo_target_dir:
            env["CARGO_TARGET_DIR"] = cargo_target_dir
        proc = subprocess.run(
            [
                "cargo",
                "test",
                "--release",
                "--lib",
                "exciter_ssm::tests::python_rust_parity_check",
                "--",
                "--nocapture",
            ],
            cwd=str(REPO_ROOT),
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        line = ""
        for ln in proc.stdout.splitlines():
            if "Python<->Rust ExciterSsm<16> parity" in ln:
                line = ln.strip()
                break
        max_err = float("nan")
        if "max_abs_err=" in line:
            tok = line.split("max_abs_err=")[1].split(",")[0]
            max_err = float(tok)
        return max_err, line


def load_clip_bundle(
    name: str,
    demo_dir: Path,
    pms_wav_override: Path | None = None,
    holdout_frac: float = 0.0,
    weight: float = 1.0,
) -> dict:
    """Load one clip bundle at exact live-Rust mono amplitude."""
    cfg = json.loads((demo_dir / "controls_used.json").read_text())
    real_path = cfg["real_wav"]
    start_s = float(cfg.get("start_s", 0.0))
    dur_s = float(cfg["dur_s"])
    lead_in_s = float(cfg.get("lead_in_s", 0.0))
    target_rms = float(cfg.get("target_rms_dbfs", D.TARGET_RMS_DBFS))

    full_real = D.load_wav_48k(real_path)
    i0 = max(0, int(round(start_s * B.FS)))
    i1 = min(len(full_real), int(round((start_s + dur_s) * B.FS)))
    real_slice = full_real[i0:i1]
    real_norm = D.normalize_rms(real_slice, target_rms)
    real_rms_final = D.rms_db(real_norm)

    pms_wav = pms_wav_override if pms_wav_override is not None else (demo_dir / "02_pms_duplicate.wav")
    pms_raw = D.trim_pms_audio(D.load_wav_48k(str(pms_wav)), len(real_norm), lead_in_s=lead_in_s)
    pms_rms = D.rms_db(pms_raw)
    real_matched = D.normalize_rms(real_norm, pms_rms)

    events_path = demo_dir / "performance.events"
    f0_arr = parse_f0_track_from_events(events_path, len(pms_raw), float(B.FS), default_f0=440.0, lead_in_s=lead_in_s)
    y_mono = 0.5 * (pms_raw[:, 0] + pms_raw[:, 1])
    x_mono = extract_causal_features(y_mono, float(B.FS), f0_hz=f0_arr)

    M_ref_np = B.melgram(real_norm)
    pms_norm = D.normalize_rms(pms_raw, real_rms_final)
    N_base_np = B.melgram(pms_norm)
    active_mask_np = D.active_mel_frame_mask(real_norm, threshold_db=-40.0)
    n_frames = min(len(M_ref_np), len(N_base_np), len(active_mask_np))
    M_ref_np = M_ref_np[:n_frames]
    N_base_np = N_base_np[:n_frames]
    active_mask_np = np.asarray(active_mask_np[:n_frames], dtype=bool)
    active_idx = np.flatnonzero(active_mask_np)

    if holdout_frac > 0.0 and len(active_idx) > 20:
        split = int(round(len(active_idx) * (1.0 - holdout_frac)))
        train_mask = np.zeros(n_frames, dtype=bool)
        val_mask = np.zeros(n_frames, dtype=bool)
        train_mask[active_idx[:split]] = True
        val_mask[active_idx[split:]] = True
    else:
        train_mask = active_mask_np.copy()
        val_mask = None

    return {
        "name": name,
        "weight": float(weight),
        "real_norm": real_norm,
        "real_matched": real_matched,
        "real_rms_final": real_rms_final,
        "pms_raw": pms_raw,
        "pms_rms": pms_rms,
        "x_mono": x_mono,
        "M_ref_np": M_ref_np,
        "N_base_np": N_base_np,
        "active_mask": active_mask_np,
        "train_mask": train_mask,
        "val_mask": val_mask,
        "base_full": D.active_log_mel_distance_from_melgrams(M_ref_np, N_base_np, active_mask_np),
        "base_train": D.active_log_mel_distance_from_melgrams(M_ref_np, N_base_np, train_mask),
        "base_val": (
            D.active_log_mel_distance_from_melgrams(M_ref_np, N_base_np, val_mask)
            if val_mask is not None
            else None
        ),
        "n_frames": n_frames,
    }


def eval_weights_on_bundle(weights: dict, b: dict) -> dict:
    delta_f64 = forward_reference_f64_numpy(weights, b["x_mono"], float(B.FS))
    y_out_raw = b["pms_raw"] + delta_f64[:, None]
    y_out_norm = D.normalize_rms(y_out_raw, b["real_rms_final"])
    N_out = B.melgram(y_out_norm)[: b["n_frames"]]

    full_db = D.active_log_mel_distance_from_melgrams(b["M_ref_np"], N_out, b["active_mask"])
    train_db = D.active_log_mel_distance_from_melgrams(b["M_ref_np"], N_out, b["train_mask"])
    val_db = (
        D.active_log_mel_distance_from_melgrams(b["M_ref_np"], N_out, b["val_mask"])
        if b["val_mask"] is not None
        else None
    )
    d2 = np.abs(np.diff(y_out_norm, n=2, axis=0))
    max_d2 = float(d2.max()) if d2.size else 0.0
    spikes = int(np.sum(d2 > 0.25))
    e_phys = np.hypot(b["x_mono"][:, 0], b["x_mono"][:, 1])
    max_ratio = float(np.max(np.abs(delta_f64) / np.maximum(e_phys, 1.0e-12)))
    return {
        "name": b["name"],
        "base_full": round(b["base_full"], 4),
        "final_full": round(full_db, 4),
        "drop_full": round(b["base_full"] - full_db, 4),
        "base_train": round(b["base_train"], 4),
        "final_train": round(train_db, 4),
        "drop_train": round(b["base_train"] - train_db, 4),
        "base_val": round(b["base_val"], 4) if b["base_val"] is not None else None,
        "final_val": round(val_db, 4) if val_db is not None else None,
        "drop_val": round(b["base_val"] - val_db, 4) if val_db is not None else None,
        "max_d2": round(max_d2, 5),
        "spikes": spikes,
        "max_ratio": round(max_ratio, 5),
    }


def train_suite(
    suite_name: str,
    train_bundles: list[dict],
    holdout_bundles: list[dict],
    f0_init_hz: float,
    steps: int,
    lr: float,
    alpha_max: float,
    device: torch.device,
    seed: int = 42,
    weight_decay: float = 1.0e-3,
    reg_norm: float = 0.04,
    d2_reg: float = 0.5,
    sigma_min_train: float = 25.0,
    verify_rust: bool = False,
    cargo_target_dir: str | None = None,
    export_rust_path: str | None = None,
    const_name: str | None = None,
) -> dict:
    """Multi-clip generalization-regularized trainer for Saxophone `ExciterSSM-16`."""
    torch.manual_seed(seed)
    np.random.seed(seed)
    model = ExciterSsm16Torch(
        f0_hz=f0_init_hz,
        alpha_max=alpha_max,
        eps=1.0e-6,
        sigma_min_train=sigma_min_train,
    ).to(device)

    hann_t = torch.tensor(B.HANN, dtype=torch.float32, device=device)
    mel_t = torch.tensor(B.MEL, dtype=torch.float32, device=device)

    # Build fixed-length 65,280-sample (1.36 s -> n_fft=131,072) frame-aligned chunks
    # covering every training clip cleanly so MPS runs ALL chunks in a single batched pass!
    chunk_samps = 65_280  # (65280 - 2048) // 480 + 1 = 132 mel frames; 2*65280-1 < 131072!
    chunk_frames = (chunk_samps - 2048) // 480 + 1
    assert (1 << (2 * chunk_samps - 1).bit_length()) == 131_072

    x_list, pms_list, M_list, mask_list, fl_list, rms_list, wt_list = [], [], [], [], [], [], []
    for b in train_bundles:
        tr_idx = np.flatnonzero(b["train_mask"])
        if len(tr_idx) == 0:
            continue
        f_start = int(tr_idx[0])
        f_end = int(tr_idx[-1]) + 1
        M_ref_full = B.melgram(b["real_matched"])[: b["n_frames"]]

        # Choose up to 4 evenly-spaced chunks strictly inside [0, f_end] (never crossing holdout!)
        span_frames = max(1, f_end - f_start)
        n_chunks = min(4, max(1, int(math.ceil(span_frames / float(chunk_frames)))))
        if n_chunks == 1:
            f0s = [max(0, min(f_start, f_end - chunk_frames))]
        else:
            max_f0 = max(0, f_end - chunk_frames)
            f0s = [int(round(f_start + k * (max_f0 - f_start) / (n_chunks - 1))) for k in range(n_chunks)]
            f0s = sorted(set(max(0, min(f0, max_f0)) for f0 in f0s))

        w_chunk = float(b.get("weight", 1.0)) / len(f0s)
        for f0 in f0s:
            s0 = f0 * 480
            s1 = s0 + chunk_samps
            if s1 > len(b["x_mono"]):
                # Pad safely on the right with zeros and mask out padded frames
                pad = s1 - len(b["x_mono"])
                x_c = np.pad(b["x_mono"][s0:], ((0, pad), (0, 0)))
                pms_c = np.pad(b["pms_raw"][s0:], ((0, pad), (0, 0)))
                real_c = np.pad(b["real_matched"][s0:], ((0, pad), (0, 0)))
            else:
                x_c = b["x_mono"][s0:s1]
                pms_c = b["pms_raw"][s0:s1]
                real_c = b["real_matched"][s0:s1]

            f1 = min(b["n_frames"], f0 + chunk_frames)
            cmask = np.zeros(chunk_frames, dtype=bool)
            cmask[: f1 - f0] = b["train_mask"][f0:f1]
            # Strictly exclude any frame beyond f_end
            if f0 + chunk_frames > f_end:
                cmask[max(0, f_end - f0) :] = False
            if not np.any(cmask):
                continue

            M_c = np.zeros((chunk_frames, M_ref_full.shape[1]), dtype=np.float32)
            M_c[: f1 - f0] = M_ref_full[f0:f1]
            fl_c = float(M_c[cmask].max()) - 65.0
            c_rms = max(float(np.sqrt(np.mean(real_c ** 2))), 1.0e-5)

            x_list.append(x_c)
            pms_list.append(pms_c.T)  # [2, T]
            M_list.append(M_c)
            mask_list.append(cmask)
            fl_list.append(fl_c)
            rms_list.append(c_rms)
            wt_list.append(w_chunk)

    x_batch = torch.tensor(np.stack(x_list, axis=0), dtype=torch.float32, device=device)  # [B, T, 8]
    pms_batch = torch.tensor(np.stack(pms_list, axis=0), dtype=torch.float32, device=device)  # [B, 2, T]
    M_batch = torch.tensor(np.stack(M_list, axis=0), dtype=torch.float32, device=device)  # [B, F, 48]
    mask_batch = torch.tensor(np.stack(mask_list, axis=0), dtype=torch.bool, device=device)  # [B, F]
    t_vec = torch.arange(chunk_samps, dtype=torch.float32, device=device) / float(B.FS)
    w_total = sum(wt_list)
    wt_norm = [w / w_total for w in wt_list]
    bsz = len(x_list)
    print(f"  [{suite_name}] batched {bsz} chunks x {chunk_samps} samps (n_fft=131072) on {device}", flush=True)

    opt = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=weight_decay)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps, eta_min=lr * 0.05)

    best_score = float("inf")
    best_weights = model.export_weights()
    t_start = time.perf_counter()

    for step in range(1, steps + 1):
        opt.zero_grad(set_to_none=True)
        delta_b = model(x_batch, float(B.FS), t_vec)  # [B, T]
        y_out_b = pms_batch + delta_b.unsqueeze(1)  # [B, 2, T]

        tot_almd = model.ro_out_b.new_tensor(0.0)
        tot_reg = model.ro_out_b.new_tensor(0.0)
        tot_d2 = model.ro_out_b.new_tensor(0.0)
        for bi in range(bsz):
            y_out = y_out_b[bi]
            cur_rms = torch.sqrt(torch.mean(y_out * y_out).clamp_min(1.0e-12))
            y_norm = y_out * (rms_list[bi] / cur_rms)

            N_pred = compute_melgram_torch(y_norm, hann_t, mel_t)[:chunk_frames]
            cm = mask_batch[bi]
            M_tr = M_batch[bi][cm]
            N_tr = N_pred[cm]
            fl_tr = fl_list[bi]
            bands = torch.maximum(M_tr, N_tr.detach()).max(dim=0).values > (fl_tr + 6.0)
            almd = torch.abs(
                torch.clamp(M_tr, min=fl_tr) - torch.clamp(N_tr, min=fl_tr)
            )[:, bands].mean()
            wt = wt_norm[bi]
            tot_almd = tot_almd + wt * almd

            du = delta_b[bi]
            e_phys = torch.hypot(x_batch[bi, :, 0], x_batch[bi, :, 1])
            rel_u = du / (e_phys + 1.0e-3)
            tot_reg = tot_reg + wt * torch.mean(rel_u * rel_u)

            d2_u = du[2:] - 2.0 * du[1:-1] + du[:-2]
            tot_d2 = tot_d2 + wt * torch.mean(d2_u * d2_u)

        loss = tot_almd + reg_norm * tot_reg + d2_reg * tot_d2
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 2.0)
        opt.step()
        sched.step()

        cur_val = float(tot_almd.item())
        if cur_val < best_score:
            best_score = cur_val
            best_weights = model.export_weights()

        if step == 1 or step % max(1, steps // 6) == 0 or step == steps:
            print(
                f"  [{suite_name}] step {step:3d}/{steps}: train_almd={cur_val:.3f} dB "
                f"(reg={tot_reg.item():.4f}, d2={tot_d2.item():.2e}, elapsed={time.perf_counter()-t_start:.1f}s)",
                flush=True,
            )

    train_s = time.perf_counter() - t_start

    train_evals = [eval_weights_on_bundle(best_weights, b) for b in train_bundles]
    holdout_evals = [eval_weights_on_bundle(best_weights, b) for b in holdout_bundles]

    parity_err = None
    parity_msg = None
    if verify_rust:
        b0 = train_bundles[0]
        e_phys = np.hypot(b0["x_mono"][:, 0], b0["x_mono"][:, 1])
        nz = np.flatnonzero(e_phys > 0.005)
        s0 = int(nz[0]) if len(nz) > 0 else 0
        n_par = min(4800, len(b0["x_mono"]) - s0)
        x_par = b0["x_mono"][s0 : s0 + n_par]
        exp_par = forward_reference_f64_numpy(best_weights, x_par, float(B.FS))
        parity_err, parity_msg = verify_rust_parity(
            best_weights, x_par, exp_par, cargo_target_dir=cargo_target_dir
        )

    if export_rust_path:
        cname = const_name or f"{suite_name.upper()}_EXCITER_SSM16"
        rust_code = (
            "// Auto-generated by tools/diff_fit/train_sax_ssm.py\n"
            + format_rust_const(best_weights, cname)
        )
        Path(export_rust_path).write_text(rust_code)

    flat_w = flatten_weights_f32(best_weights)
    return {
        "suite": suite_name,
        "num_params": int(len(flat_w)),
        "weight_bytes": int(flat_w.nbytes),
        "alpha_max": alpha_max,
        "train_seconds": round(train_s, 2),
        "train_evals": train_evals,
        "holdout_evals": holdout_evals,
        "rust_parity_max_abs_err": parity_err,
        "rust_parity_msg": parity_msg,
    }


def main():
    ap = argparse.ArgumentParser(description="Multi-clip diverse-corpus Saxophone ExciterSSM-16 trainer")
    ap.add_argument("--suite", required=True, choices=["alto_sax_w4", "tenor_sax_w4"])
    ap.add_argument("--pms-dir", required=True, help="Directory with rendered <demo>.wav files")
    ap.add_argument("--iowa-extra-dir", default="/tmp/w2_agent1/iowa_extra")
    ap.add_argument("--extra-clips-dir", default="/tmp/w4_agent1/extra_clips")
    ap.add_argument("--steps", type=int, default=360)
    ap.add_argument("--lr", type=float, default=5.0e-3)
    ap.add_argument("--alpha-max", type=float, default=0.25)
    ap.add_argument("--reg-norm", type=float, default=0.05)
    ap.add_argument("--sigma-min-train", type=float, default=250.0, help="Broad-formant pole damping floor (rad/s)")
    ap.add_argument("--weight-decay", type=float, default=1.0e-3)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--device", default="auto", choices=["auto", "cpu", "mps"])
    ap.add_argument("--verify-rust", action="store_true")
    ap.add_argument("--cargo-target-dir", default=None)
    ap.add_argument("--export-rust", default=None)
    args = ap.parse_args()

    if args.alpha_max > MAX_ALPHA_MAX or args.alpha_max <= 0.0:
        raise ValueError(f"--alpha-max must be in (0, {MAX_ALPHA_MAX}], got {args.alpha_max}")

    if args.device == "auto":
        device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    else:
        device = torch.device(args.device)

    pms_dir = Path(args.pms_dir)
    iowa_extra = Path(args.iowa_extra_dir)
    extra_clips = Path(args.extra_clips_dir)

    def pms_ovr(demo_name: str) -> Path | None:
        p = pms_dir / f"{demo_name}.wav"
        return p if p.is_file() else None

    if args.suite == "alto_sax_w4":
        train_b = [
            load_clip_bundle("alto_sax_iowa_a4(75/25)", REPO_ROOT / "out/pms_demos/alto_sax_iowa_a4", pms_ovr("alto_sax_iowa_a4"), holdout_frac=0.25, weight=1.6),
        ]
        if (iowa_extra / "alto_sax_iowa_a4_ff/controls_used.json").is_file():
            train_b.append(load_clip_bundle("alto_sax_iowa_a4_ff", iowa_extra / "alto_sax_iowa_a4_ff", pms_ovr("alto_sax_iowa_a4_ff"), holdout_frac=0.0, weight=1.0))
        if (iowa_extra / "alto_sax_iowa_a4_pp/controls_used.json").is_file():
            train_b.append(load_clip_bundle("alto_sax_iowa_a4_pp", iowa_extra / "alto_sax_iowa_a4_pp", pms_ovr("alto_sax_iowa_a4_pp"), holdout_frac=0.0, weight=0.6))
        if (extra_clips / "alto_sax_solo_dry/controls_used.json").is_file():
            train_b.append(load_clip_bundle("alto_sax_solo_dry", extra_clips / "alto_sax_solo_dry", pms_ovr("alto_sax_solo_dry"), holdout_frac=0.0, weight=2.8))
        hold_b = []
        if (iowa_extra / "alto_sax_iowa_g4_mf/controls_used.json").is_file():
            hold_b.append(load_clip_bundle("alto_sax_iowa_g4_mf(unseen)", iowa_extra / "alto_sax_iowa_g4_mf", pms_ovr("alto_sax_iowa_g4_mf"), holdout_frac=0.0))
        cname = "ALTO_SAX_EXCITER_SSM16"
        f0_init = 380.0
    else:
        train_b = [
            load_clip_bundle("tenor_sax_jazz(70/30)", REPO_ROOT / "out/pms_demos/tenor_sax_jazz", pms_ovr("tenor_sax_jazz"), holdout_frac=0.30, weight=2.0),
        ]
        if (extra_clips / "tenor_sax_natmin/controls_used.json").is_file():
            train_b.append(load_clip_bundle("tenor_sax_natmin", extra_clips / "tenor_sax_natmin", pms_ovr("tenor_sax_natmin"), holdout_frac=0.0, weight=1.6))
        hold_b = []
        if (extra_clips / "tenor_sax_improv/controls_used.json").is_file():
            hold_b.append(load_clip_bundle("tenor_sax_improv(unseen)", extra_clips / "tenor_sax_improv", pms_ovr("tenor_sax_improv"), holdout_frac=0.0))
        cname = "TENOR_SAX_EXCITER_SSM16"
        f0_init = 240.0

    print(
        f"Sax ExciterSSM-16 Trainer | suite={args.suite} | device={device} | "
        f"params={NUM_PARAMS_H16} ({NUM_PARAMS_H16 * 4} B = {NUM_PARAMS_H16 * 4 / 1024:.2f} KB) | "
        f"alpha_max={args.alpha_max} | reg_norm={args.reg_norm}"
    )

    res = train_suite(
        suite_name=args.suite,
        train_bundles=train_b,
        holdout_bundles=hold_b,
        f0_init_hz=f0_init,
        steps=args.steps,
        lr=args.lr,
        alpha_max=args.alpha_max,
        device=device,
        seed=args.seed,
        weight_decay=args.weight_decay,
        reg_norm=args.reg_norm,
        sigma_min_train=args.sigma_min_train,
        verify_rust=args.verify_rust,
        cargo_target_dir=args.cargo_target_dir,
        export_rust_path=args.export_rust,
        const_name=cname,
    )

    print(f"\n=== SUITE {args.suite} RESULTS ({res['weight_bytes']} B, {res['train_seconds']}s) ===")
    for ev in res["train_evals"]:
        line = (
            f"  [TRAIN]  {ev['name']:26s} | full: {ev['base_full']:.3f}->{ev['final_full']:.3f} ({-ev['drop_full']:+.3f})"
            f" | train: {ev['base_train']:.3f}->{ev['final_train']:.3f} ({-ev['drop_train']:+.3f})"
        )
        if ev["final_val"] is not None:
            line += f" | UNSEEN TAIL: {ev['base_val']:.3f}->{ev['final_val']:.3f} ({-ev['drop_val']:+.3f})"
        line += f" | d2={ev['max_d2']:.4f} spk={ev['spikes']}"
        print(line)
    for ev in res["holdout_evals"]:
        print(
            f"  [UNSEEN] {ev['name']:26s} | full: {ev['base_full']:.3f}->{ev['final_full']:.3f} ({-ev['drop_full']:+.3f})"
            f" | d2={ev['max_d2']:.4f} spk={ev['spikes']}"
        )
    if res["rust_parity_msg"]:
        print(f"  {res['rust_parity_msg']}")
    print("\nSummary JSON:")
    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
