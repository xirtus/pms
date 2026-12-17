#!/usr/bin/env python3
"""Multi-parameter physical control & acoustic fitter for PMS instruments.

Extracts a clean monophonic performance from a real CC0 / reference WAV once via
duplicate_cc0_solo.py (YIN CMNDF + Viterbi DP + adaptive noise gate), then runs
batched multi-parameter optimization (Coordinate Screening -> Powell Conjugate
Directions -> Speculative Batched Nelder-Mead Simplex) via target/release/pms_bench
over up to 10 relevant tone/excitation/radiation/space physical controls.

Minimizes the composite perceptual loss (pure numpy + stdlib):
  loss = 0.55 * log_mel_db + 0.30 * resonator_l1_db + 0.15 * attack_60ms_db

Usage:
  phys_fit.py <instrument_id> <real_wav> [--dur SEC] [--out-dir DIR] [--iters N]
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bench as B
import duplicate_cc0_solo as D
import non_note_isolate as NNI

FS = D.FS
BIN = D.BIN
RENDER_SEED = D.RENDER_SEED

W_MEL = 0.55
W_RESONATOR = 0.30
W_ATTACK = 0.15
SILENT_PENALTY_DB = 40.0

# Curated priority pools across physical tone/radiation, excitation, and acoustic space
TONE_RADIATION_CONTROLS = (
    "brightness",
    "brassiness",
    "fullness",
    "formant",
    "formant_shift",
    "mouthpiece_depth",
    "bore_scale",
    "bore_diameter",
    "bore_length",
    "material",
    "sympathetic",
    "warmth",
    "body",
    "resonance",
    "damping",
    "bell_flare",
    "radiation",
)

EXCITATION_CONTROLS = (
    "reed_stiffness",
    "reed_strength",
    "reed_position",
    "embouchure",
    "lip_tension",
    "air_support",
    "air_tone",
    "jet_angle",
    "aperture",
    "lip_coverage",
    "edge",
    "subtone",
    "throat",
    "bow_position",
    "bow_pressure",
    "bow_noise",
    "bow_catch",
    "bow_unsteady",
    "breath_noise",
    "breath_hiss",
    "attack",
    "tongue",
    "reactivity",
    "hardness",
    "hammer_hardness",
    "pluck_position",
    "finger_damping",
)

SPACE_CONTROLS = (
    "room",
    "room_size",
    "distance",
    "angle",
    "mic_angle",
    "mic_spread",
)

# Controls excluded from optimization (discrete modes, performance/pitch/volume overrides)
EXCLUDED_GROUPS = {"Performance", "Tuning"}
EXCLUDED_IDS = {
    "volume",
    "expression",
    "dynamics",
    "compression",
    "polyphony",
    "articulation",
    "harmonics",
    "tremolo",
    "bounce",
    "bow_lift",
    "sordino",
    "mute",
    "mute_wah",
    "hand_stop",
    "bell_mute",
    "flutter",
    "flutter_rate",
    "growl",
    "growl_rate",
    "sing",
    "split",
    "whisper",
    "jet_whistle",
    "slap_tongue",
    "overblow",
    "overblow_sens",
    "multiphonic",
    "alt_fingering",
    "half_hole",
    "half_valve",
    "bore_type",
    "string_choice",
    "string_type",
    "staccato",
    "legato",
    "portamento",
    "portamento_time",
    "tuning",
    "detune",
    "pitch",
    "key_noise",
    "pad_noise",
    "valve_noise",
}


def select_physical_controls(controls, locked_keys, max_controls=10):
    """Select up to `max_controls` continuous tone/excitation/radiation/space controls."""
    by_id = {c["id"]: c for c in controls}
    selected = []

    def try_add(cid):
        if (
            cid in by_id
            and cid not in locked_keys
            and cid not in EXCLUDED_IDS
            and cid not in selected
            and len(selected) < max_controls
        ):
            selected.append(cid)

    # Balanced initial allocation: up to 4 tone/radiation, 4 excitation, 3 space
    for pool, quota in (
        (TONE_RADIATION_CONTROLS, 4),
        (EXCITATION_CONTROLS, 4),
        (SPACE_CONTROLS, 3),
    ):
        added = 0
        for cid in pool:
            before = len(selected)
            try_add(cid)
            if len(selected) > before:
                added += 1
                if added >= quota or len(selected) >= max_controls:
                    break

    # Top up remaining slots from prioritized pools
    for pool in (TONE_RADIATION_CONTROLS, EXCITATION_CONTROLS, SPACE_CONTROLS):
        for cid in pool:
            try_add(cid)
            if len(selected) >= max_controls:
                return selected

    # Fallback: any remaining continuous Resonator / Excitation / Space controls
    for c in controls:
        if c["group"] not in EXCLUDED_GROUPS:
            try_add(c["id"])
            if len(selected) >= max_controls:
                break

    return selected


def build_cepstral_meta(audio, sr, ref_f0=None, ref_voicing=None):
    """Compute STFT magnitude & pitch metadata for non_note_isolate.compute_spectral_envelope."""
    spec0, _ = NNI.stft_1d(audio[:, 0], NNI.N_FFT, NNI.HOP)
    _n_bins, n_frames = spec0.shape
    freqs = np.fft.rfftfreq(NNI.N_FFT, 1.0 / sr)
    if audio.shape[1] > 1:
        spec1, _ = NNI.stft_1d(audio[:, 1], NNI.N_FFT, NNI.HOP)
        spec_mag = 0.5 * (np.abs(spec0) + np.abs(spec1))
    else:
        spec_mag = np.abs(spec0)

    if ref_f0 is None or ref_voicing is None:
        mono = audio.mean(axis=1)
        f0_hz, voicing = NNI.track_f0_aligned(
            mono, sr, n_frames, NNI.HOP, NNI.F0_MIN, NNI.F0_MAX
        )
    else:
        m = min(n_frames, len(ref_f0))
        f0_hz = np.zeros(n_frames, dtype=np.float64)
        voicing = np.zeros(n_frames, dtype=np.float64)
        f0_hz[:m] = ref_f0[:m]
        voicing[:m] = ref_voicing[:m]

    return {
        "freqs": freqs,
        "f0_hz": f0_hz,
        "voicing": voicing,
        "spec_mag": spec_mag,
    }


def build_attack_frame_indices(perf, n_mel_frames):
    """Collect bench.melgram frame indices spanning 0..60 ms after every note onset.

    bench.melgram frame f has its 2048-sample Hann window centered at (f + 2.13) * 10 ms,
    while duplicate_cc0_solo note onsets are at start_f * 10 ms. Frames [start_f - 2 .. start_f + 4]
    span center times [0 ms .. +60 ms] around each note attack.
    """
    idxs = set()
    for note in perf["notes"]:
        sf = int(note["start_f"])
        lo = max(0, sf - 2)
        hi = min(n_mel_frames, sf + 5)
        for f in range(lo, hi):
            idxs.add(f)
    if not idxs and n_mel_frames > 0:
        for f in range(min(n_mel_frames, 7)):
            idxs.add(f)
    return np.array(sorted(idxs), dtype=np.int64)


def attack_60ms_distance_from_melgrams(M_real, M_pms, attack_idx):
    """Log-mel spectrogram L1 error in dB strictly across 60 ms note attack windows."""
    n = min(len(M_real), len(M_pms))
    if n == 0 or len(attack_idx) == 0:
        return 0.0
    idx = attack_idx[attack_idx < n]
    if len(idx) == 0:
        return 0.0
    M = M_real[idx]
    N = M_pms[idx]
    pk = float(M_real[:n].max())
    fl = pk - 65.0
    d = np.abs(np.maximum(M, fl) - np.maximum(N, fl))
    on = M.max(axis=1) > pk - 45.0
    bands = np.maximum(M, N).max(axis=0) > fl + 6.0
    if not np.any(on) or not np.any(bands):
        return float(d.mean())
    return float(d[on][:, bands].mean())


class CompositeEvaluator:
    """Batched parallel pms_bench renderer & composite perceptual loss evaluator."""

    def __init__(
        self,
        instrument_id,
        dur_s,
        perf,
        fit_keys,
        locked_overrides,
        real_norm,
        real_rms_final,
        threads="8",
        family=None,
        ctrl_defaults=None,
        dynamic_controls=True,
        default_dyn_depth=D.DEFAULT_DYN_DEPTH,
    ):
        self.instrument_id = instrument_id
        self.dur_s = dur_s
        self.perf = perf
        self.fit_keys = list(fit_keys)
        self.locked_overrides = dict(locked_overrides)
        self.real_len = len(real_norm)
        self.real_rms_final = real_rms_final
        self.threads = str(threads)
        self.family = family
        self.ctrl_defaults = dict(ctrl_defaults) if ctrl_defaults is not None else None
        self.dynamic_controls = bool(dynamic_controls)
        self.default_dyn_depth = float(np.clip(default_dyn_depth, 0.0, 1.0))

        # Build override-free performance script body once (for stats & static fast-path)
        base_script, self.stats = D.build_events(
            instrument_id,
            dur_s,
            "/dev/null",
            perf,
            {},
            family=self.family,
            ctrl_defaults=self.ctrl_defaults,
            dynamic_controls=self.dynamic_controls,
            dyn_depth=self.default_dyn_depth,
        )
        self.base_event_lines = base_script.splitlines()[1:]

        # Precompute reference melgram, active-frame mask, 60 ms attack frames, and cepstral envelope once
        self.M_real = B.melgram(real_norm)
        self.active_mask = D.active_mel_frame_mask(real_norm, threshold_db=-40.0)
        self.active_frame_ratio = (
            float(np.mean(self.active_mask)) if len(self.active_mask) else 0.0
        )
        self.attack_idx = build_attack_frame_indices(perf, len(self.M_real))
        self.real_meta = build_cepstral_meta(real_norm, FS)
        self.real_env = NNI.compute_spectral_envelope(real_norm, FS, self.real_meta)
        self.real_has_voiced = self.real_env["voiced_frames_used"] > 0
        self.real_res_db = np.asarray(self.real_env["mean_resonator_db"], dtype=np.float64)

        self.cache = {}
        self.n_rendered = 0
        self.n_batches = 0

    def vec_to_params(self, x):
        """Split optimization vector into (pms_control_overrides, dyn_depth)."""
        ov = dict(self.locked_overrides)
        dyn_depth = self.default_dyn_depth if self.dynamic_controls else 0.0
        for k, v in zip(self.fit_keys, x):
            val = float(np.clip(v, 0.0, 1.0))
            if k == "dyn_depth":
                dyn_depth = val
            else:
                ov[k] = val
        return ov, dyn_depth

    def vec_to_overrides(self, x):
        ov, _ = self.vec_to_params(x)
        return ov

    @staticmethod
    def _cache_key(x):
        return tuple(round(float(np.clip(v, 0.0, 1.0)), 4) for v in x)

    def _score_audio(self, pms_raw):
        if len(pms_raw) < self.real_len:
            pms_raw = np.pad(pms_raw, ((0, self.real_len - len(pms_raw)), (0, 0)))
        else:
            pms_raw = pms_raw[:self.real_len]

        if not np.all(np.isfinite(pms_raw)) or D.rms_db(pms_raw) < -75.0:
            return {
                "loss": SILENT_PENALTY_DB,
                "log_mel_db": SILENT_PENALTY_DB,
                "active_log_mel_db": SILENT_PENALTY_DB,
                "resonator_l1_db": SILENT_PENALTY_DB,
                "attack_60ms_db": SILENT_PENALTY_DB,
            }

        pms_norm = D.normalize_rms(pms_raw, self.real_rms_final)
        M_pms = B.melgram(pms_norm)
        log_mel = D.log_mel_distance_from_melgrams(self.M_real, M_pms)
        active_log_mel = D.active_log_mel_distance_from_melgrams(
            self.M_real, M_pms, self.active_mask
        )
        attack_60ms = attack_60ms_distance_from_melgrams(
            self.M_real, M_pms, self.attack_idx
        )

        if self.real_has_voiced:
            cand_meta = build_cepstral_meta(
                pms_norm,
                FS,
                ref_f0=self.real_meta["f0_hz"],
                ref_voicing=self.real_meta["voicing"],
            )
            cand_env = NNI.compute_spectral_envelope(pms_norm, FS, cand_meta)
            cand_res_db = np.asarray(cand_env["mean_resonator_db"], dtype=np.float64)
            resonator_l1 = float(np.mean(np.abs(cand_res_db - self.real_res_db)))
        else:
            resonator_l1 = 0.0

        loss = W_MEL * log_mel + W_RESONATOR * resonator_l1 + W_ATTACK * attack_60ms
        return {
            "loss": float(loss),
            "log_mel_db": float(log_mel),
            "active_log_mel_db": float(active_log_mel),
            "resonator_l1_db": float(resonator_l1),
            "attack_60ms_db": float(attack_60ms),
        }

    def eval_batch(self, xs):
        """Evaluate a list of control vectors (deduplicated & cached) via parallel pms_bench."""
        keys = [self._cache_key(x) for x in xs]
        pending_keys = []
        pending_vecs = []
        seen = set()
        for k, x in zip(keys, xs):
            if k not in self.cache and k not in seen:
                seen.add(k)
                pending_keys.append(k)
                pending_vecs.append(np.clip(np.asarray(x, dtype=np.float64), 0.0, 1.0))

        if pending_vecs:
            with tempfile.TemporaryDirectory(prefix="pms_phys_fit_") as td:
                script_lines = []
                wav_paths = []
                for idx, vec in enumerate(pending_vecs):
                    wpath = os.path.join(td, f"{idx}.wav")
                    wav_paths.append(wpath)
                    ov, dyn_depth = self.vec_to_params(vec)
                    if self.dynamic_controls:
                        cand_script, _ = D.build_events(
                            self.instrument_id,
                            self.dur_s,
                            wpath,
                            self.perf,
                            ov,
                            seed=RENDER_SEED,
                            family=self.family,
                            ctrl_defaults=self.ctrl_defaults,
                            dynamic_controls=True,
                            dyn_depth=dyn_depth,
                        )
                        script_lines.extend(cand_script.splitlines())
                    else:
                        script_lines.append(
                            f"clip {self.instrument_id} {self.dur_s:.4f} {wpath} {RENDER_SEED}"
                        )
                        for ck, cv in ov.items():
                            script_lines.append(f"0.0000 set {ck} {cv:.6g}")
                        script_lines.extend(self.base_event_lines)

                env = {**os.environ, "PMS_THREADS": self.threads}
                res = subprocess.run(
                    [os.path.join(BIN, "pms_bench")],
                    input="\n".join(script_lines) + "\n",
                    text=True,
                    capture_output=True,
                    env=env,
                )
                if res.returncode != 0:
                    raise RuntimeError(
                        f"pms_bench batch failed:\n{res.stderr}\n{res.stdout}"
                    )

                for k, wpath in zip(pending_keys, wav_paths):
                    pms_raw = D.load_wav_48k(wpath)
                    self.cache[k] = self._score_audio(pms_raw)

            self.n_rendered += len(pending_vecs)
            self.n_batches += 1

        return [self.cache[k] for k in keys]


def _feasible_alpha_bounds(x, u):
    """Return (alpha_min, alpha_max) such that x + alpha * u stays in [0, 1]^D."""
    a_min, a_max = -1.0, 1.0
    for xi, ui in zip(x, u):
        if abs(ui) < 1e-9:
            continue
        t0 = (0.0 - xi) / ui
        t1 = (1.0 - xi) / ui
        lo, hi = (t0, t1) if t0 <= t1 else (t1, t0)
        a_min = max(a_min, lo)
        a_max = min(a_max, hi)
    if a_min > a_max:
        return 0.0, 0.0
    return float(a_min), float(a_max)


def _batched_line_search(evaluator, x, u, cur_score, step_scale=0.22):
    """Evaluate a multi-scale batched line search along unit direction u in 1 pms_bench call."""
    norm_u = float(np.linalg.norm(u))
    if norm_u < 1e-9:
        return x, cur_score
    u_unit = u / norm_u
    a_min, a_max = _feasible_alpha_bounds(x, u_unit)
    if a_max - a_min < 1e-4:
        return x, cur_score

    # 6-point multi-scale stencil around 0 (clamped to feasible box)
    raw_alphas = [
        -step_scale,
        -0.45 * step_scale,
        -0.18 * step_scale,
        0.18 * step_scale,
        0.45 * step_scale,
        step_scale,
    ]
    cands = []
    for a in raw_alphas:
        ac = float(np.clip(a, a_min, a_max))
        if abs(ac) < 1e-4:
            continue
        cands.append(np.clip(x + ac * u_unit, 0.0, 1.0))

    if not cands:
        return x, cur_score

    scores = evaluator.eval_batch(cands)
    best_i = int(np.argmin([s["loss"] for s in scores]))
    if scores[best_i]["loss"] < cur_score["loss"] - 1e-5:
        return cands[best_i], scores[best_i]
    return x, cur_score


def optimize_controls(evaluator, x0, iters=3, verbose=True):
    """3-stage batched physical optimizer:
      1. Coarse Coordinate Screening (identifies basin & ranks control sensitivities)
      2. Powell Conjugate Direction Optimization (jointly descends coupled valleys)
      3. Speculative Batched Nelder-Mead Simplex Polishing (fine local convergence)
    """
    dim = len(x0)
    x_best = np.clip(np.asarray(x0, dtype=np.float64), 0.0, 1.0)
    best_score = evaluator.eval_batch([x_best])[0]
    baseline_score = dict(best_score)

    if dim == 0:
        return x_best, baseline_score, best_score, []

    history = [
        {
            "stage": "baseline",
            "loss": round(best_score["loss"], 4),
            "log_mel_db": round(best_score["log_mel_db"], 4),
            "active_log_mel_db": round(best_score["active_log_mel_db"], 4),
            "resonator_l1_db": round(best_score["resonator_l1_db"], 4),
            "attack_60ms_db": round(best_score["attack_60ms_db"], 4),
            "rendered": evaluator.n_rendered,
        }
    ]
    if verbose:
        print(
            f"  [baseline] loss={best_score['loss']:.3f} dB "
            f"(mel={best_score['log_mel_db']:.3f}, act_mel={best_score['active_log_mel_db']:.3f}, "
            f"res={best_score['resonator_l1_db']:.3f}, "
            f"atk60={best_score['attack_60ms_db']:.3f})"
        )

    # ---- Stage 1: Coarse Batched Coordinate Screening ----
    sensitivities = np.zeros(dim, dtype=np.float64)
    grid_vals = (0.05, 0.28, 0.50, 0.72, 0.95)
    dyn_grid_vals = (0.0, 0.20, 0.40, 0.65, 0.90)
    for j in range(dim):
        key_j = evaluator.fit_keys[j] if j < len(evaluator.fit_keys) else ""
        vals_j = dyn_grid_vals if key_j == "dyn_depth" else grid_vals
        cands = []
        for v in vals_j:
            if abs(v - x_best[j]) < 1e-3:
                continue
            xc = x_best.copy()
            xc[j] = v
            cands.append(xc)
        if not cands:
            continue
        scores = evaluator.eval_batch(cands)
        losses = [s["loss"] for s in scores]
        sensitivities[j] = float(max(losses) - min(losses))
        best_i = int(np.argmin(losses))
        if scores[best_i]["loss"] < best_score["loss"] - 1e-5:
            x_best = cands[best_i]
            best_score = scores[best_i]

    history.append(
        {
            "stage": "coord_screen",
            "loss": round(best_score["loss"], 4),
            "log_mel_db": round(best_score["log_mel_db"], 4),
            "active_log_mel_db": round(best_score["active_log_mel_db"], 4),
            "resonator_l1_db": round(best_score["resonator_l1_db"], 4),
            "attack_60ms_db": round(best_score["attack_60ms_db"], 4),
            "rendered": evaluator.n_rendered,
        }
    )
    if verbose:
        print(
            f"  [coord_screen] loss={best_score['loss']:.3f} dB "
            f"(mel={best_score['log_mel_db']:.3f}, act_mel={best_score['active_log_mel_db']:.3f}, "
            f"res={best_score['resonator_l1_db']:.3f}, "
            f"atk60={best_score['attack_60ms_db']:.3f}) [{evaluator.n_rendered} renders]"
        )

    # Order directions by descending sensitivity so highest-impact controls converge first
    order = np.argsort(sensitivities)[::-1]
    directions = []
    for j in order:
        e = np.zeros(dim, dtype=np.float64)
        e[j] = 1.0
        directions.append(e)

    # ---- Stage 2: Powell Conjugate Direction Optimization ----
    n_powell = max(1, (iters + 1) // 2)
    for p_it in range(n_powell):
        x_start = x_best.copy()
        f_start = best_score["loss"]
        step_scale = 0.20 * (0.65 ** p_it)

        max_drop = -1.0
        max_drop_idx = 0

        for d_idx, u in enumerate(directions):
            f_prev = best_score["loss"]
            x_best, best_score = _batched_line_search(
                evaluator, x_best, u, best_score, step_scale=step_scale
            )
            drop = f_prev - best_score["loss"]
            if drop > max_drop:
                max_drop = drop
                max_drop_idx = d_idx

        # Powell conjugate direction update along net displacement
        u_net = x_best - x_start
        net_norm = float(np.linalg.norm(u_net))
        if net_norm > 2e-3:
            u_conj = u_net / net_norm
            x_best, best_score = _batched_line_search(
                evaluator, x_best, u_conj, best_score, step_scale=min(0.30, net_norm * 1.6)
            )
            # Replace direction with largest single-step drop (standard Powell rule)
            if max_drop > 1e-4:
                directions[max_drop_idx] = u_conj

        history.append(
            {
                "stage": f"powell_{p_it + 1}",
                "loss": round(best_score["loss"], 4),
                "log_mel_db": round(best_score["log_mel_db"], 4),
                "active_log_mel_db": round(best_score["active_log_mel_db"], 4),
                "resonator_l1_db": round(best_score["resonator_l1_db"], 4),
                "attack_60ms_db": round(best_score["attack_60ms_db"], 4),
                "rendered": evaluator.n_rendered,
            }
        )
        if verbose:
            print(
                f"  [powell {p_it + 1}/{n_powell}] loss={best_score['loss']:.3f} dB "
                f"(mel={best_score['log_mel_db']:.3f}, act_mel={best_score['active_log_mel_db']:.3f}, "
                f"res={best_score['resonator_l1_db']:.3f}, "
                f"atk60={best_score['attack_60ms_db']:.3f}) [{evaluator.n_rendered} renders]"
            )
        if f_start - best_score["loss"] < 1e-3:
            break

    # ---- Stage 3: Speculative Batched Nelder-Mead Simplex Polishing ----
    n_nm = max(2, iters * 2)
    init_step = 0.07
    simplex = [x_best.copy()]
    init_offsets = []
    for j in range(dim):
        v = x_best.copy()
        # Step away from box boundary to preserve non-degenerate simplex volume
        delta = -init_step if v[j] > 0.85 else init_step
        v[j] = float(np.clip(v[j] + delta, 0.0, 1.0))
        init_offsets.append(v)

    offset_scores = evaluator.eval_batch(init_offsets)
    simplex.extend(init_offsets)
    s_scores = [best_score] + offset_scores

    stagnant = 0
    for nm_it in range(n_nm):
        # Sort vertices ascending by composite loss
        idx_order = np.argsort([s["loss"] for s in s_scores])
        simplex = [simplex[i] for i in idx_order]
        s_scores = [s_scores[i] for i in idx_order]

        if s_scores[0]["loss"] < best_score["loss"] - 1e-5:
            x_best = simplex[0].copy()
            best_score = s_scores[0]
            stagnant = 0
        else:
            stagnant += 1

        # Stop if simplex collapsed or converged
        spread = max(float(np.linalg.norm(v - simplex[0])) for v in simplex[1:])
        if spread < 4e-3 or stagnant >= 5:
            break

        centroid = np.mean(simplex[:-1], axis=0)
        x_worst = simplex[-1]
        d_vec = centroid - x_worst

        # Speculatively evaluate reflect / expand / outside-contract / inside-contract in 1 batch
        x_r = np.clip(centroid + 1.0 * d_vec, 0.0, 1.0)
        x_e = np.clip(centroid + 2.0 * d_vec, 0.0, 1.0)
        x_oc = np.clip(centroid + 0.5 * d_vec, 0.0, 1.0)
        x_ic = np.clip(centroid - 0.5 * d_vec, 0.0, 1.0)

        sc_r, sc_e, sc_oc, sc_ic = evaluator.eval_batch([x_r, x_e, x_oc, x_ic])
        f_best_s = s_scores[0]["loss"]
        f_second_w = s_scores[-2]["loss"]
        f_worst = s_scores[-1]["loss"]

        if sc_r["loss"] < f_best_s:
            if sc_e["loss"] < sc_r["loss"]:
                simplex[-1], s_scores[-1] = x_e, sc_e
            else:
                simplex[-1], s_scores[-1] = x_r, sc_r
        elif sc_r["loss"] < f_second_w:
            simplex[-1], s_scores[-1] = x_r, sc_r
        elif sc_r["loss"] < f_worst and sc_oc["loss"] <= sc_r["loss"]:
            simplex[-1], s_scores[-1] = x_oc, sc_oc
        elif sc_ic["loss"] < f_worst:
            simplex[-1], s_scores[-1] = x_ic, sc_ic
        else:
            # Parallel simplex shrink toward best vertex
            shrunk = [
                np.clip(simplex[0] + 0.5 * (v - simplex[0]), 0.0, 1.0)
                for v in simplex[1:]
            ]
            sh_scores = evaluator.eval_batch(shrunk)
            simplex = [simplex[0]] + shrunk
            s_scores = [s_scores[0]] + sh_scores

    # Final sync with best simplex vertex
    best_s_idx = int(np.argmin([s["loss"] for s in s_scores]))
    if s_scores[best_s_idx]["loss"] < best_score["loss"]:
        x_best = simplex[best_s_idx].copy()
        best_score = s_scores[best_s_idx]

    history.append(
        {
            "stage": "nelder_mead",
            "loss": round(best_score["loss"], 4),
            "log_mel_db": round(best_score["log_mel_db"], 4),
            "active_log_mel_db": round(best_score["active_log_mel_db"], 4),
            "resonator_l1_db": round(best_score["resonator_l1_db"], 4),
            "attack_60ms_db": round(best_score["attack_60ms_db"], 4),
            "rendered": evaluator.n_rendered,
        }
    )
    if verbose:
        print(
            f"  [nelder_mead] loss={best_score['loss']:.3f} dB "
            f"(mel={best_score['log_mel_db']:.3f}, act_mel={best_score['active_log_mel_db']:.3f}, "
            f"res={best_score['resonator_l1_db']:.3f}, "
            f"atk60={best_score['attack_60ms_db']:.3f}) [{evaluator.n_rendered} renders]"
        )

    return x_best, baseline_score, best_score, history


def main():
    p = argparse.ArgumentParser(
        description=(
            "Multi-parameter physical control & acoustic fitter minimizing "
            "0.55*log_mel_db + 0.30*resonator_l1_db + 0.15*attack_60ms_db."
        )
    )
    p.add_argument("instrument_id", help="PMS instrument id from `pms-edu list`")
    p.add_argument("real_wav", help="Path to real CC0 / reference solo WAV")
    p.add_argument("--dur", type=float, default=15.0, help="Duration in seconds (default: 15.0)")
    p.add_argument("--start", type=float, default=0.0, help="Start time in seconds (default: 0.0)")
    p.add_argument(
        "--out-dir",
        default=None,
        help="Output directory (default: out/phys_fit/<instrument_id>_<wav_stem>)",
    )
    p.add_argument(
        "--iters",
        type=int,
        default=3,
        help="Optimization depth controlling Powell sweeps and Nelder-Mead steps (default: 3)",
    )
    p.add_argument(
        "--max-controls",
        type=int,
        default=10,
        help="Maximum number of physical controls to optimize (default: 10)",
    )
    p.add_argument(
        "--set",
        dest="sets",
        nargs="+",
        action="extend",
        default=[],
        metavar="key=val",
        help="Locked control override(s), e.g. --set room=0.25",
    )
    p.add_argument(
        "--dynamic-controls",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Enable continuous 20 ms multi-control dynamic gesture modulation & optimize dyn_depth (default: enabled)",
    )
    p.add_argument(
        "--dyn-depth",
        type=float,
        default=D.DEFAULT_DYN_DEPTH,
        help=f"Initial dynamic gesture modulation depth in [0.0, 1.0] (default: {D.DEFAULT_DYN_DEPTH})",
    )
    p.add_argument(
        "--threads",
        type=int,
        default=int(os.environ.get("PMS_THREADS", "8")),
        help="Worker threads for pms_bench batch rendering (default: 8)",
    )
    args = p.parse_args()

    t0 = time.monotonic()
    stem = os.path.splitext(os.path.basename(args.real_wav))[0]
    out_dir = args.out_dir or os.path.join("out", "phys_fit", f"{args.instrument_id}_{stem}")
    os.makedirs(out_dir, exist_ok=True)

    locked_overrides = D.parse_set_args(args.sets)
    fam, midi_lo, midi_hi = D.catalog_range(args.instrument_id)
    controls = D.instrument_controls(args.instrument_id)
    ctrl_defaults = {c["id"]: c["default"] for c in controls}
    ctrl_by_id = {c["id"]: c for c in controls}
    for k, v in locked_overrides.items():
        if k in ctrl_by_id:
            ctrl_by_id[k]["value"] = v
        else:
            print(
                f"warning: --set key '{k}' not found in `pms-edu controls {args.instrument_id}`",
                file=sys.stderr,
            )

    # 1. Load, slice, and normalize real reference WAV
    full_audio = D.load_wav_48k(args.real_wav)
    i0 = max(0, int(round(args.start * FS)))
    i1 = min(len(full_audio), int(round((args.start + args.dur) * FS)))
    if i1 <= i0:
        raise ValueError(f"Empty slice [{args.start}, {args.start + args.dur}] for {args.real_wav}")
    real_slice = full_audio[i0:i1]
    dur_s = len(real_slice) / FS
    mono = real_slice.mean(axis=1)

    real_norm = D.normalize_rms(real_slice, D.TARGET_RMS_DBFS)
    real_rms_final = D.rms_db(real_norm)

    # 2. Extract clean YIN+Viterbi performance & continuous physical gesture curves once
    perf = D.extract_performance(mono, midi_lo, midi_hi)

    # 3. Select up to 10 relevant tone/excitation/radiation/space controls (+ dyn_depth when dynamic enabled)
    fit_keys = select_physical_controls(
        controls,
        locked_keys=set(locked_overrides.keys()),
        max_controls=max(1, args.max_controls),
    )
    init_vals = [ctrl_by_id[k]["default"] for k in fit_keys]
    init_dyn_depth = float(np.clip(args.dyn_depth, 0.0, 1.0)) if args.dynamic_controls else 0.0
    if args.dynamic_controls:
        fit_keys = list(fit_keys) + ["dyn_depth"]
        init_vals.append(init_dyn_depth)
    x0 = np.array(init_vals, dtype=np.float64)

    print(
        f"[phys_fit:{args.instrument_id}] dur={dur_s:.2f}s notes={len(perf['notes'])} "
        f"dynamic={args.dynamic_controls} controls({len(fit_keys)})={','.join(fit_keys)}"
    )

    # 4. Run batched composite physical optimization
    evaluator = CompositeEvaluator(
        instrument_id=args.instrument_id,
        dur_s=dur_s,
        perf=perf,
        fit_keys=fit_keys,
        locked_overrides=locked_overrides,
        real_norm=real_norm,
        real_rms_final=real_rms_final,
        threads=args.threads,
        family=fam,
        ctrl_defaults=ctrl_defaults,
        dynamic_controls=args.dynamic_controls,
        default_dyn_depth=init_dyn_depth,
    )
    x_best, baseline_scores, best_scores, history = optimize_controls(
        evaluator, x0, iters=max(1, args.iters), verbose=True
    )

    winning_overrides, winning_dyn_depth = evaluator.vec_to_params(x_best)
    for k, v in winning_overrides.items():
        if k in ctrl_by_id:
            ctrl_by_id[k]["value"] = round(v, 4)

    # 5. Render final winning duplicate & write outputs
    pms_out = os.path.join(out_dir, "02_pms_duplicate.wav")
    events_out = os.path.join(out_dir, "performance.events")
    controls_out = os.path.join(out_dir, "controls_used.json")

    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        raw_pms_wav = tf.name

    try:
        script_saved, stats = D.build_events(
            args.instrument_id,
            dur_s,
            pms_out,
            perf,
            winning_overrides,
            seed=RENDER_SEED,
            family=fam,
            ctrl_defaults=ctrl_defaults,
            dynamic_controls=args.dynamic_controls,
            dyn_depth=winning_dyn_depth,
        )
        with open(events_out, "w", encoding="utf-8") as f:
            f.write(script_saved)

        script_render = script_saved.replace(
            f"clip {args.instrument_id} {dur_s:.4f} {pms_out}",
            f"clip {args.instrument_id} {dur_s:.4f} {raw_pms_wav}",
            1,
        )
        res = subprocess.run(
            [os.path.join(BIN, "pms_bench")],
            input=script_render,
            text=True,
            capture_output=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"pms_bench final render failed:\n{res.stderr}\n{res.stdout}")
        pms_raw = D.load_wav_48k(raw_pms_wav)
    finally:
        if os.path.exists(raw_pms_wav):
            os.unlink(raw_pms_wav)

    if len(pms_raw) < len(real_slice):
        pms_raw = np.pad(pms_raw, ((0, len(real_slice) - len(pms_raw)), (0, 0)))
    else:
        pms_raw = pms_raw[:len(real_slice)]

    pms_norm = D.normalize_rms(pms_raw, real_rms_final)
    pms_rms_final = D.rms_db(pms_norm)
    D.write_wav_pcm16(pms_out, pms_norm)

    # Re-verify exact per-component scores on the final written PCM16 audio
    final_scores = evaluator._score_audio(D.load_wav_48k(pms_out))
    elapsed_s = time.monotonic() - t0

    payload = {
        "instrument_id": args.instrument_id,
        "family": fam,
        "midi_range": [midi_lo, midi_hi],
        "real_wav": os.path.abspath(args.real_wav),
        "start_s": args.start,
        "dur_s": round(dur_s, 4),
        "target_rms_dbfs": D.TARGET_RMS_DBFS,
        "real_rms_dbfs": round(real_rms_final, 3),
        "pms_rms_dbfs": round(pms_rms_final, 3),
        "loss_weights": {
            "log_mel_db": W_MEL,
            "resonator_l1_db": W_RESONATOR,
            "attack_60ms_db": W_ATTACK,
        },
        "composite_loss_db": round(final_scores["loss"], 3),
        "log_mel_db": round(final_scores["log_mel_db"], 3),
        "active_log_mel_db": round(final_scores["active_log_mel_db"], 3),
        "active_frame_ratio": round(evaluator.active_frame_ratio, 4),
        "resonator_l1_db": round(final_scores["resonator_l1_db"], 3),
        "attack_60ms_db": round(final_scores["attack_60ms_db"], 3),
        "dynamic_controls": bool(args.dynamic_controls),
        "dyn_depth": round(winning_dyn_depth, 4),
        "baseline_scores": {
            "composite_loss_db": round(baseline_scores["loss"], 3),
            "log_mel_db": round(baseline_scores["log_mel_db"], 3),
            "active_log_mel_db": round(baseline_scores["active_log_mel_db"], 3),
            "resonator_l1_db": round(baseline_scores["resonator_l1_db"], 3),
            "attack_60ms_db": round(baseline_scores["attack_60ms_db"], 3),
        },
        "stats": stats,
        "tracking": {
            "gate_db": perf["gate_db"],
            "floor_db": perf["floor_db"],
            "peak_rms_db": perf["peak_rms_db"],
        },
        "overrides": {k: round(v, 4) for k, v in winning_overrides.items()},
        "optimization": {
            "fitted_keys": fit_keys,
            "iters": args.iters,
            "renders": evaluator.n_rendered,
            "batches": evaluator.n_batches,
            "elapsed_s": round(elapsed_s, 2),
            "history": history,
        },
        "controls": {c["id"]: c["value"] for c in controls},
        "control_details": controls,
        "outputs": {
            "pms_duplicate": os.path.abspath(pms_out),
            "performance_events": os.path.abspath(events_out),
        },
    }
    with open(controls_out, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
        f.write("\n")

    win_parts = [
        f"{k}={winning_dyn_depth:.3f}" if k == "dyn_depth" else f"{k}={winning_overrides[k]:.3f}"
        for k in fit_keys
    ]
    win_str = ", ".join(win_parts)
    print(
        f"[{args.instrument_id}] DONE in {elapsed_s:.1f}s ({evaluator.n_rendered} renders / "
        f"{evaluator.n_batches} batches) "
        f"loss={baseline_scores['loss']:.3f}->{final_scores['loss']:.3f} dB "
        f"(log_mel_db={final_scores['log_mel_db']:.3f}, "
        f"active_log_mel_db={final_scores['active_log_mel_db']:.3f}, "
        f"resonator_l1_db={final_scores['resonator_l1_db']:.3f}, "
        f"attack_60ms_db={final_scores['attack_60ms_db']:.3f}) "
        f"ref={os.path.abspath(args.real_wav)} -> {out_dir}"
    )
    print(f"  winning_controls: {win_str}")


if __name__ == "__main__":
    main()
