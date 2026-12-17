#!/usr/bin/env python3
"""
Wave 4 Multi-Clip Diverse Corpus Post-Body ExciterSSM-16 Trainer & Holdout Gate
for Solo Violin (Moonshot 3+).

Mirrors `src/exciter_ssm.rs` (`ExciterSsm<16>`, 2,835 f32 params = 11,340 B = 11.07 KB)
and `ViolinEnsemble`'s post-body / pre-ambience hook in `src/violin.rs` with exact
`< 1e-12` Python <-> Rust parity and strict energy passivity (`e_phys == 0 -> 0`).

Multi-Clip Diverse Training Corpus (STRICTLY EXCLUDING all holdouts):
  1. `violin_bach` FIRST 70% of notes ONLY (24/35 notes, t < split_sample/FS)
  2. `Violin_arco_A4_mf.wav` (Iowa MIS, A4 mf)
  3. `Violin_arco_D4_mf.wav` (Iowa MIS, D4 mf)
  4. `qmul_paganini_caprice20_spiccato_cc0.wav` (QMUL CC0, 0..10 s, virtuoso spiccato)
  5. Optional: `qmul_bach_sonata1_adagio_cantabile_cc0.wav` (QMUL CC0, 16..26 s, cantabile)

STRICT UNSEEN HOLDOUT GATE (NEVER used in loss or gradients):
  - Final 30% of `violin_bach` (11 unseen Bach notes, t >= split_sample/FS)
  - Unseen `Violin_arco_D4_ff.wav` (fortissimo)
  - Unseen `Violin_arco_D4_pp.wav` (pianissimo)

Usage:
  uv run --with torch --with numpy --with scipy python3 tools/diff_fit/train_violin_ssm.py \
      --pms-bench /tmp/w4_agent2/target/release/pms_bench \
      --work-dir /tmp/w4_agent2/ssm_corpus \
      --steps 360 --verify-rust --export-rust /tmp/w4_agent2/violin_exciter_ssm16.rs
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

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools" / "bench"))
sys.path.insert(0, str(REPO_ROOT / "tools" / "diff_fit"))

import bench as B  # noqa: E402
import duplicate_cc0_solo as D  # noqa: E402
import non_note_isolate as NNI  # noqa: E402
import phys_fit as PF  # noqa: E402
import train_exciter_ssm as T  # noqa: E402

FS = 48_000.0
F_REF = 440.0
# Scale raw post-body violin dry audio (rms ~ 0.007-0.017) into O(0.1-0.25) operating range
# matching ExciterSSM-16's tanh guardrail & age_sat threshold; divide residual back by same norm.
VIOLIN_SSM_NORM = 15.0


def hnr_metrics(real_norm: np.ndarray, pms_norm: np.ndarray, perf: dict, active_mask: np.ndarray) -> dict:
    act_idx = np.flatnonzero(active_mask)
    k_hnr = np.minimum(perf["n_frames"] - 1, act_idx + 2)
    v_hnr = perf["voiced"][k_hnr] & np.isfinite(perf["midi_f0"][k_hnr]) & (perf["min_cmndf"][k_hnr] < 0.16)
    ks, taus = [], []
    for pos, k in enumerate(k_hnr):
        if not v_hnr[pos]:
            continue
        f0 = float(D.midi_to_hz(float(perf["midi_f0"][k])))
        tau = int(round(FS / max(f0, 50.0)))
        if 8 <= tau <= 500:
            ks.append(int(k))
            taus.append(tau)
    if not ks:
        return {"hnr_mean": 20.0, "hnr_p05": 20.0, "scr": 0, "hnr_lt14": 0}
    ks_a = np.asarray(ks, dtype=np.int64)
    taus_a = np.asarray(taus, dtype=np.int64)
    mono = pms_norm.mean(axis=1)
    win = 960
    half = win // 2
    max_end = int(ks_a.max()) * D.HOP_SAMPLES + 2 * int(taus_a.max()) + win + 16
    padded = np.pad(mono, (half, max(0, max_end - len(mono))), mode="constant")
    offs = np.arange(win, dtype=np.int64)[None, :]
    base = ks_a * D.HOP_SAMPLES
    x0 = padded[base[:, None] + offs]
    x1 = padded[(base + taus_a)[:, None] + offs]
    x2 = padded[(base + 2 * taus_a)[:, None] + offs]
    r1 = np.sum(x0 * x1, axis=1) / np.sqrt(np.maximum(np.sum(x0 * x0, axis=1) * np.sum(x1 * x1, axis=1), 1e-18))
    r2 = np.sum(x0 * x2, axis=1) / np.sqrt(np.maximum(np.sum(x0 * x0, axis=1) * np.sum(x2 * x2, axis=1), 1e-18))
    r1_c = np.clip(r1, 0.0, 0.9995)
    hnr = 10.0 * np.log10(np.maximum(r1_c, 1e-4) / np.maximum(1.0 - r1_c, 1e-4))
    low = hnr < 5.0
    sub = (~low) & (r2 > r1 + 0.14) & (r1 < 0.85)
    return {
        "hnr_mean": float(np.mean(hnr)),
        "hnr_p05": float(np.percentile(hnr, 5)),
        "scr": int(np.sum(low | sub)),
        "hnr_lt14": int(np.sum(hnr < 14.0)),
    }


def eval_clip(real_norm: np.ndarray, pms_raw: np.ndarray, perf: dict, split_frame: int | None = None) -> dict:
    real_rms = D.rms_db(real_norm)
    pms_norm = D.normalize_rms(pms_raw[: len(real_norm)], real_rms)
    M = B.melgram(real_norm)
    N = B.melgram(pms_norm)
    am = np.asarray(D.active_mel_frame_mask(real_norm, threshold_db=-40.0), dtype=bool)
    n = min(len(M), len(N), len(am))
    M, N, am = M[:n], N[:n], am[:n]
    M_a, N_a = M[am], N[am]
    fl = float(M_a.max()) - 65.0
    bnds = np.maximum(M_a, N_a).max(axis=0) > fl + 6.0
    M_c, N_c = np.maximum(M_a, fl)[:, bnds], np.maximum(N_a, fl)[:, bnds]
    act_mel = float(np.mean(np.abs(N_c - M_c)))
    atk_idx = PF.build_attack_frame_indices(perf, n)
    atk60 = float(PF.attack_60ms_distance_from_melgrams(M, N, atk_idx))
    real_meta = PF.build_cepstral_meta(real_norm, FS)
    real_env = NNI.compute_spectral_envelope(real_norm, FS, real_meta)
    if real_env.get("voiced_frames_used", 0) > 0:
        cand_meta = PF.build_cepstral_meta(pms_norm, FS, ref_f0=real_meta["f0_hz"], ref_voicing=real_meta["voicing"])
        cand_env = NNI.compute_spectral_envelope(pms_norm, FS, cand_meta)
        res_l1 = float(np.mean(np.abs(np.asarray(cand_env["mean_resonator_db"]) - np.asarray(real_env["mean_resonator_db"]))))
    else:
        res_l1 = 0.0
    hnr = hnr_metrics(real_norm, pms_norm, perf, am)
    mono = pms_norm.mean(axis=1)
    d2 = np.abs(mono[2:] - 2.0 * mono[1:-1] + mono[:-2])
    out = {
        "act_mel": act_mel,
        "res_l1": res_l1,
        "atk60": atk60,
        "hnr_mean": hnr["hnr_mean"],
        "hnr_p05": hnr["hnr_p05"],
        "scr": hnr["scr"],
        "hnr_lt14": hnr["hnr_lt14"],
        "d2_gt_025": int(np.sum(d2 > 0.25)),
        "max_d2": float(np.max(d2)),
    }
    if split_frame is not None:
        act_idx = np.flatnonzero(am)
        m_tr = act_idx < split_frame
        m_va = act_idx >= split_frame
        out["train70"] = float(np.mean(np.abs(N_c[m_tr] - M_c[m_tr]))) if np.any(m_tr) else float("nan")
        out["unseen30"] = float(np.mean(np.abs(N_c[m_va] - M_c[m_va]))) if np.any(m_va) else float("nan")
    return out


def prepare_corpus(pms_bench: Path, work_dir: Path, include_paganini: bool, include_adagio: bool, force_render: bool):
    work_dir.mkdir(parents=True, exist_ok=True)
    demo_dir = REPO_ROOT / "out" / "pms_demos" / "violin_bach"
    meta = json.loads((demo_dir / "controls_used.json").read_text())
    lat_ms = float(meta.get("latency_ms", 52.0))
    dry_overrides = dict(meta["overrides"])
    dry_overrides["room"] = 0.0

    # Define all clips: (name, real_wav, start_s, dur_s, role, train_weight, use_bach_events)
    specs = [
        ("violin_bach", Path(meta["real_wav"]), 0.0, float(meta["dur_s"]), "split70_30", 1.35, True),
        ("Violin_arco_A4_mf", REPO_ROOT / "ref/cc0_solos/iowa_mis/violin/Violin_arco_A4_mf.wav", 0.0, 3.0, "train", 0.90, False),
        ("Violin_arco_D4_mf", REPO_ROOT / "ref/cc0_solos/iowa_mis/violin/Violin_arco_D4_mf.wav", 0.0, 3.0, "train", 0.90, False),
        ("Violin_arco_D4_ff", REPO_ROOT / "ref/cc0_solos/iowa_mis/violin/Violin_arco_D4_ff.wav", 0.0, 3.0, "holdout", 0.0, False),
        ("Violin_arco_D4_pp", REPO_ROOT / "ref/cc0_solos/iowa_mis/violin/Violin_arco_D4_pp.wav", 0.0, 3.0, "holdout", 0.0, False),
    ]
    if include_paganini:
        p_wav = REPO_ROOT / "ref/cc0_solos/varied/violin/qmul_paganini_caprice20_spiccato_cc0.wav"
        if p_wav.is_file():
            specs.append(("paganini_caprice20", p_wav, 0.0, 6.0, "train", 0.80, False))
    if include_adagio:
        a_wav = REPO_ROOT / "ref/cc0_solos/varied/violin/qmul_bach_sonata1_adagio_cantabile_cc0.wav"
        if a_wav.is_file():
            specs.append(("bach_sonata1_adagio", a_wav, 16.0, 10.0, "train", 0.65, False))

    clips = []
    batch_lines = []
    for name, wav_path, start_s, dur_s, role, weight, use_bach_ev in specs:
        full_a = D.load_wav_48k(str(wav_path))
        i0 = int(round(start_s * FS))
        i1 = min(len(full_a), int(round((start_s + dur_s) * FS)))
        real_norm = D.normalize_rms(full_a[i0:i1], D.TARGET_RMS_DBFS)
        actual_dur = len(real_norm) / FS
        perf = D.extract_performance(real_norm.mean(axis=1), 55, 103)
        ev_path = work_dir / f"{name}.events"
        out_wav = work_dir / f"{name}_dry.wav"

        if use_bach_ev:
            raw_lines = (demo_dir / "performance.events").read_text().splitlines()
            hdr = raw_lines[0].split()
            hdr[3] = str(out_wav)
            lines = [" ".join(hdr)]
            for ln in raw_lines[1:]:
                if ln.strip().endswith("set room 0.02") or " set room " in ln:
                    parts = ln.split()
                    lines.append(f"{parts[0]} set room 0.0")
                else:
                    lines.append(ln)
            scr = "\n".join(lines) + "\n"
        else:
            scr, _ = D.build_events(
                "solo_violin", actual_dur, str(out_wav), perf, dry_overrides,
                seed=2026, family="strings", latency_ms=lat_ms, lead_in_s=0.0,
            )
            scr += "\n"
        ev_path.write_text(scr, encoding="utf-8")
        if force_render or not out_wav.is_file():
            batch_lines.append(scr)

        split_frame = None
        split_sample = len(real_norm)
        if role == "split70_30":
            notes = perf["notes"]
            split_idx = int(round(0.7 * len(notes)))
            split_frame = int(notes[split_idx]["start_f"])
            split_sample = min(len(real_norm), (split_frame + 2) * 480)

        clips.append({
            "name": name,
            "role": role,
            "weight": weight,
            "real_norm": real_norm,
            "perf": perf,
            "ev_path": ev_path,
            "pms_wav": out_wav,
            "split_frame": split_frame,
            "split_sample": split_sample,
        })

    if batch_lines:
        print(f"Rendering {len(batch_lines)} dry corpus clips via {pms_bench}...")
        proc = subprocess.run([str(pms_bench)], input="".join(batch_lines), text=True, capture_output=True)
        if proc.returncode != 0:
            raise RuntimeError(f"pms_bench failed:\n{proc.stderr}")

    for c in clips:
        pms_raw = D.load_wav_48k(str(c["pms_wav"]))[: len(c["real_norm"])]
        if len(pms_raw) < len(c["real_norm"]):
            pms_raw = np.pad(pms_raw, ((0, len(c["real_norm"]) - len(pms_raw)), (0, 0)))
        c["pms_raw"] = pms_raw
        c["base"] = eval_clip(c["real_norm"], pms_raw, c["perf"], split_frame=c["split_frame"])
        print(
            f"  [dry base] {c['name']:22s} ({c['role']:10s}) "
            f"actMel={c['base']['act_mel']:.4f} resL1={c['base']['res_l1']:.4f} "
            f"atk60={c['base']['atk60']:.4f} HNR={c['base']['hnr_mean']:.2f} scr={c['base']['scr']}"
            + (f" (tr70={c['base']['train70']:.4f}, un30={c['base']['unseen30']:.4f})" if c["split_frame"] else "")
        )
    return clips


def main():
    ap = argparse.ArgumentParser(description="Train & gate Wave 4 multi-clip post-body ExciterSSM-16 for Solo Violin.")
    ap.add_argument("--pms-bench", default=str(REPO_ROOT / "target/release/pms_bench"))
    ap.add_argument("--work-dir", default="/tmp/w4_agent2/ssm_corpus")
    ap.add_argument("--steps", type=int, default=360)
    ap.add_argument("--lr", type=float, default=2.2e-3)
    ap.add_argument("--wd", type=float, default=6.0e-3)
    ap.add_argument("--alpha-max", type=float, default=0.22)
    ap.add_argument("--hinge", type=float, default=3.5, help="Per-clip no-regression hinge barrier weight")
    ap.add_argument("--bach-weight", type=float, default=2.2)
    ap.add_argument("--iowa-weight", type=float, default=0.90)
    ap.add_argument("--feat-mode", choices=("v3", "v4_vib"), default="v3")
    ap.add_argument("--pitch-invariant", action="store_true")
    ap.add_argument("--include-paganini", action="store_true", default=True)
    ap.add_argument("--no-paganini", action="store_false", dest="include_paganini")
    ap.add_argument("--include-adagio", action="store_true", default=False)
    ap.add_argument("--force-render", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--device", choices=("auto", "cpu", "mps"), default="cpu")
    ap.add_argument("--verify-rust", action="store_true")
    ap.add_argument("--export-rust", default="")
    args = ap.parse_args()

    torch.manual_seed(args.seed)
    np.random.seed(args.seed)
    if args.device == "auto":
        device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
    else:
        device = torch.device(args.device)
    print(f"Device: {device} | steps={args.steps} lr={args.lr} wd={args.wd} alpha_max={args.alpha_max} feat={args.feat_mode} pitch_inv={args.pitch_invariant}")

    clips = prepare_corpus(Path(args.pms_bench), Path(args.work_dir), args.include_paganini, args.include_adagio, args.force_render)

    hann_t = torch.tensor(B.HANN, dtype=torch.float32, device=device)
    mel_t = torch.tensor(B.MEL, dtype=torch.float32, device=device)
    stft_wins = {
        512: torch.hann_window(512, periodic=False, dtype=torch.float32, device=device),
        2048: torch.hann_window(2048, periodic=False, dtype=torch.float32, device=device),
    }

    # Build causal features & training tensors (STRICTLY excluding unseen 30% of Bach & D4_ff/D4_pp!)
    train_items = []
    for c in clips:
        n_full = len(c["real_norm"])
        mono_dry_scaled = 0.5 * (c["pms_raw"][:, 0] + c["pms_raw"][:, 1]) * VIOLIN_SSM_NORM
        if args.pitch_invariant:
            f0_arr = F_REF
        else:
            f0_arr = T.parse_f0_track_from_events(c["ev_path"], n_full, FS, default_f0=F_REF)
        x_full = T.extract_causal_features(mono_dry_scaled, FS, f0_hz=f0_arr, feat_mode=args.feat_mode)
        c["x_full"] = x_full

        if c["role"] not in ("split70_30", "train"):
            continue
        t_tr = c["split_sample"] if c["role"] == "split70_30" else n_full
        y_real_tr = torch.tensor(c["real_norm"][:t_tr].T, dtype=torch.float32, device=device)
        y_pms_tr = torch.tensor(c["pms_raw"][:t_tr].T, dtype=torch.float32, device=device)
        x_tr_t = torch.tensor(x_full[:t_tr], dtype=torch.float32, device=device).unsqueeze(0)
        t_vec_tr = torch.arange(t_tr, dtype=torch.float32, device=device) / float(FS)
        am_full = np.asarray(D.active_mel_frame_mask(c["real_norm"][:t_tr], threshold_db=-40.0), dtype=bool)
        with torch.no_grad():
            M_tr = T.compute_melgram_torch(y_real_tr, hann_t, mel_t)
            n_f = min(M_tr.shape[0], len(am_full))
            M_tr = M_tr[:n_f]
            am_t = torch.tensor(am_full[:n_f], dtype=torch.bool, device=device)
            pk = float(M_tr[am_t].max().item())
            fl = pk - 65.0
            rms_ref = torch.sqrt(torch.mean(y_real_tr * y_real_tr) + 1.0e-12)
            rms_pms = torch.sqrt(torch.mean(y_pms_tr * y_pms_tr) + 1.0e-12)
            N_init = T.compute_melgram_torch(y_pms_tr * (rms_ref / rms_pms), hann_t, mel_t)[:n_f]
            bnds = torch.maximum(M_tr[am_t], N_init[am_t]).max(dim=0).values > (fl + 6.0)
            M_c = M_tr[am_t].clamp_min(fl)[:, bnds]
            N_init_c = N_init[am_t].clamp_min(fl)[:, bnds]
            base_mel_tr = float(torch.mean(torch.abs(N_init_c - M_c)).item())
        if c["name"] == "violin_bach":
            w_clip = float(args.bach_weight)
        elif c["name"].startswith("Violin_arco_"):
            w_clip = float(args.iowa_weight)
        else:
            w_clip = float(c["weight"])
        train_items.append({
            "name": c["name"],
            "weight": w_clip,
            "base_mel_tr": base_mel_tr,
            "x_tr": x_tr_t,
            "y_pms_tr": y_pms_tr,
            "y_real_tr": y_real_tr,
            "t_vec": t_vec_tr,
            "n_f": n_f,
            "am": am_t,
            "fl": fl,
            "bnds": bnds,
            "M_c": M_c,
            "rms_ref": rms_ref,
        })

    w_sum = sum(it["weight"] for it in train_items)
    print(f"\nTraining on {len(train_items)} clips: " + ", ".join(f"{it['name']} (w={it['weight']/w_sum:.2f})" for it in train_items))

    model = T.ExciterSsm16Torch(f0_hz=F_REF, alpha_max=args.alpha_max, eps=1.0e-6).to(device)
    with torch.no_grad():
        model.ro_out_w.zero_()
        model.ro_skip_w.zero_()
        model.ro_out_b.zero_()

    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=args.wd)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=args.steps, eta_min=args.lr * 0.05)

    t0 = time.time()
    best_loss = float("inf")
    best_w = None

    for step in range(1, args.steps + 1):
        opt.zero_grad(set_to_none=True)
        tot_mel = 0.0
        du_rms_acc = 0.0

        # Per-clip gradient accumulation (exact mathematical equivalence to summed loss,
        # 4x lower peak autograd RAM so long-FFT training never swaps).
        per_clip_str = []
        for it in train_items:
            du_s = model(it["x_tr"], FS, it["t_vec"])[0]  # [T_tr] in scaled units
            du = du_s / VIOLIN_SSM_NORM
            y_pred = it["y_pms_tr"] + du.unsqueeze(0)
            rms_pred = torch.sqrt(torch.mean(y_pred * y_pred) + 1.0e-12)
            y_pred_n = y_pred * (it["rms_ref"] / rms_pred)

            N_tr = T.compute_melgram_torch(y_pred_n, hann_t, mel_t)[: it["n_f"]]
            N_c = N_tr[it["am"]].clamp_min(it["fl"])[:, it["bnds"]]
            mel_l = torch.mean(torch.abs(N_c - it["M_c"]))
            stft_l = T.compute_stft_mag_loss(y_pred_n, it["y_real_tr"], stft_wins)
            d2_du = du_s[2:] - 2.0 * du_s[1:-1] + du_s[:-2]
            reg_l = 0.08 * torch.mean(d2_du * d2_du) + 0.005 * torch.mean(du_s * du_s)

            w_n = it["weight"] / w_sum
            hinge_l = torch.relu(mel_l - it["base_mel_tr"])
            clip_loss = w_n * (mel_l + 0.12 * stft_l + reg_l + args.hinge * hinge_l)
            clip_loss.backward()
            ml_v = float(mel_l.item())
            tot_mel += w_n * ml_v
            du_rms_acc += w_n * float(torch.sqrt(torch.mean(du_s.detach() * du_s.detach()) + 1e-12).item())
            per_clip_str.append(f"{it['name'][:6]}={ml_v:.3f}({ml_v - it['base_mel_tr']:+.3f})")

        gnorm = float(torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0))
        opt.step()
        sched.step()

        # Track best weights minimizing weighted improvement while respecting no-harm
        if tot_mel < best_loss:
            best_loss = tot_mel
            best_w = model.export_weights()

        if step in (1, 5, 10, 20) or step % 20 == 0 or step == args.steps:
            print(
                f"  step {step:3d}/{args.steps} | w_mel={tot_mel:.4f} du_s={du_rms_acc:.4f} | {' '.join(per_clip_str)} ({time.time()-t0:.1f}s)",
                flush=True,
            )

    # Exact f64 NumPy evaluation on ALL clips (train + STRICT UNSEEN HOLDOUTS!)
    print("\n=== WAVE 4 MULTI-CLIP POST-BODY EXCITER-SSM16 GATE (Exact f64 ZOH) ===")
    holdout_deltas = []
    bach_unseen_delta = 0.0
    for c in clips:
        du_f64 = T.forward_reference_f64_numpy(best_w, c["x_full"], FS) / VIOLIN_SSM_NORM
        y_ssm = c["pms_raw"] + du_f64[:, None]
        sc = eval_clip(c["real_norm"], y_ssm, c["perf"], split_frame=c["split_frame"])
        b = c["base"]
        d_mel = sc["act_mel"] - b["act_mel"]
        d_res = sc["res_l1"] - b["res_l1"]
        d_atk = sc["atk60"] - b["atk60"]
        extra = ""
        if c["split_frame"] is not None:
            d_tr = sc["train70"] - b["train70"]
            d_un = sc["unseen30"] - b["unseen30"]
            bach_unseen_delta = d_un
            extra = f" | tr70={b['train70']:.4f}->{sc['train70']:.4f} ({d_tr:+.4f}) UNSEEN30={b['unseen30']:.4f}->{sc['unseen30']:.4f} ({d_un:+.4f})"
        if c["role"] == "holdout":
            holdout_deltas.append(d_mel)
        print(
            f"  {c['name']:22s} ({c['role']:10s}): "
            f"actMel={b['act_mel']:.4f}->{sc['act_mel']:.4f} ({d_mel:+.4f}) "
            f"resL1={b['res_l1']:.4f}->{sc['res_l1']:.4f} ({d_res:+.4f}) "
            f"atk60={b['atk60']:.4f}->{sc['atk60']:.4f} ({d_atk:+.4f}) "
            f"HNR={b['hnr_mean']:.2f}->{sc['hnr_mean']:.2f} scr={b['scr']}->{sc['scr']} d2={sc['d2_gt_025']}"
            + extra
        )

    mean_iowa_hold = float(np.mean(holdout_deltas)) if holdout_deltas else 0.0
    print(f"\n  GATE SUMMARY: Bach_UNSEEN30={bach_unseen_delta:+.4f} dB | Iowa_HOLDOUT(D4_ff/pp)={mean_iowa_hold:+.4f} dB")

    if args.verify_rust:
        bach_c = clips[0]
        s0 = bach_c["split_sample"]
        x_par = bach_c["x_full"][s0 : s0 + 4096].copy()
        exp_par = T.forward_reference_f64_numpy(best_w, x_par, FS)
        flat = T.flatten_weights_f32(best_w)
        with tempfile.TemporaryDirectory(prefix="violin_ssm_parity_") as tmp:
            tmp_p = Path(tmp)
            flat.astype("<f4").tofile(tmp_p / "weights.f32")
            np.ascontiguousarray(x_par, dtype="<f8").tofile(tmp_p / "inputs.f64")
            np.ascontiguousarray(exp_par, dtype="<f8").tofile(tmp_p / "expected.f64")
            env = os.environ.copy()
            env["EXCITER_SSM_PARITY_DIR"] = str(tmp_p)
            proc = subprocess.run(
                ["cargo", "test", "--release", "--lib", "exciter_ssm::tests::python_rust_parity_check", "--", "--nocapture"],
                cwd=str(REPO_ROOT), env=env, capture_output=True, text=True, check=True,
            )
            for ln in proc.stdout.splitlines():
                if "Python<->Rust" in ln:
                    print("  Parity:", ln.strip())

    if args.export_rust:
        code = (
            "// Auto-generated by tools/diff_fit/train_violin_ssm.py (Wave 4 Multi-Clip Moonshot 3+, 11.07 KB)\n"
            + T.format_rust_const(best_w, "VIOLIN_EXCITER_SSM16")
        )
        Path(args.export_rust).write_text(code, encoding="utf-8")
        print(f"  Exported Rust weights ({len(T.flatten_weights_f32(best_w))*4} bytes) to {args.export_rust}")


if __name__ == "__main__":
    main()
