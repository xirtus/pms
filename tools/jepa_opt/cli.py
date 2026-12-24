"""Unified zero-dependency argparse CLI for Soma-Audio-JEPA (PMS + VOX).

Usage:
    uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli <cmd> [args]

Commands:
    train       Train & save SomaAudioJepa checkpoint on ref/cc0_solos/ + ref/flugelhorn/
    score       Score a candidate WAV against a reference WAV (JepaScore)
    microscope  Locate top-K timestamped 'breaks-the-illusion' anomalies
    invert      Invert reference WAV (+ optional WPE dereverb) into .events
    optimize    SPSA physical-control optimizer with strict KEEP/KILL gate
    oracle      Run docs/amok/soma-audio-jepa-pms-vox/oracle_suite/run_oracle.py
    voices      List native PMS vocal voices and moan_vox detection status
    echogram        Run 4-channel ECHOGRAM negative-space analysis (+ optional --ref void score)
    echogram-report Generate full all-family ECHOGRAM research HTML atlas, PNG plates, and JSON
    quarantine  Gate WAV files through ECHOGRAM negative-space quarantine
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import re
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Set, Tuple

from .forge import DEFAULT_CHECKPOINT, JepaForge
from .vox_adapter import REPO_ROOT, detect_moan_vox, list_vocal_voices

DEFAULT_ORACLE_DIR = REPO_ROOT / "docs" / "amok" / "soma-audio-jepa-pms-vox" / "oracle_suite"
DEFAULT_ORACLE_SCRIPT = DEFAULT_ORACLE_DIR / "run_oracle.py"
DEFAULT_ORACLE_MANIFEST = DEFAULT_ORACLE_DIR / "oracle_manifest.json"


def _collect_oracle_exclusions(manifest_path: Path) -> Tuple[Set[Path], Set[str]]:
    """Collect resolved WAV paths and stems to exclude from training (zero oracle leakage).

    Reads `oracle_manifest.json` (all `ref_path`, `better_path`, `worse_path`, and any
    `source_path` entries) AND sibling `build_oracle_suite.py` (all `ref/.../*.wav`
    source stems sliced to construct the oracle suite).
    """
    excluded_paths: Set[Path] = set()
    excluded_stems: Set[str] = set()

    if manifest_path.is_file():
        try:
            data = json.loads(manifest_path.read_text(encoding="utf-8"))
            for pair in data.get("pairs", []):
                if not isinstance(pair, dict):
                    continue
                for key in ("ref_path", "better_path", "worse_path", "source_path", "source_wav"):
                    raw = pair.get(key)
                    if not raw or not isinstance(raw, str):
                        continue
                    p = Path(raw)
                    if not p.is_absolute():
                        p = REPO_ROOT / p
                    excluded_paths.add(p.resolve())
                    excluded_stems.add(p.stem.lower())
        except Exception as exc:
            warnings.warn(
                f"Failed to parse oracle manifest {manifest_path}: {exc}",
                UserWarning,
                stacklevel=2,
            )

    builder = manifest_path.parent / "build_oracle_suite.py"
    if builder.is_file():
        try:
            text = builder.read_text(encoding="utf-8")
            for rel in re.findall(r'["\'](ref/[^"\']+\.wav)["\']', text):
                p = (REPO_ROOT / rel).resolve()
                excluded_paths.add(p)
                excluded_stems.add(p.stem.lower())
        except Exception as exc:
            warnings.warn(
                f"Failed to parse oracle builder {builder}: {exc}",
                UserWarning,
                stacklevel=2,
            )

    return excluded_paths, excluded_stems


def _discover_training_wavs(
    corpus_dirs: Sequence[Path],
    max_files: Optional[int] = None,
    exclude_oracle_manifest: Optional[Path] = None,
) -> Tuple[List[Path], int]:
    wavs: List[Path] = []
    for root in corpus_dirs:
        if root.is_file() and root.suffix.lower() == ".wav":
            wavs.append(root)
        elif root.is_dir():
            wavs.extend(sorted(root.rglob("*.wav")))

    excluded_count = 0
    if exclude_oracle_manifest is not None:
        ex_paths, ex_stems = _collect_oracle_exclusions(exclude_oracle_manifest)
        if ex_paths or ex_stems:
            kept: List[Path] = []
            for w in wavs:
                if w.resolve() in ex_paths or w.stem.lower() in ex_stems:
                    excluded_count += 1
                else:
                    kept.append(w)
            wavs = kept

    if max_files is not None and max_files > 0:
        wavs = wavs[:max_files]
    return wavs, excluded_count


def _cmd_train(args: argparse.Namespace) -> int:
    corpus_dirs = (
        [Path(p) for p in args.corpus]
        if args.corpus
        else [REPO_ROOT / "ref" / "cc0_solos", REPO_ROOT / "ref" / "flugelhorn"]
    )
    oracle_manifest = None if args.include_oracle else Path(args.oracle_manifest)
    wavs, excluded_count = _discover_training_wavs(
        corpus_dirs,
        max_files=args.max_files,
        exclude_oracle_manifest=oracle_manifest,
    )
    if not args.include_oracle and excluded_count > 0 and not args.json:
        print(
            f"Excluded {excluded_count} oracle WAV(s) from training corpus (leak-free J0-Audio split)."
        )
    if not wavs:
        print(
            f"ERROR: No .wav files found in {[str(p) for p in corpus_dirs]} "
            f"(excluded {excluded_count} oracle WAVs)",
            file=sys.stderr,
        )
        return 1

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        mod = importlib.import_module("tools.jepa_opt.jepa_model")
        jepa_cls = getattr(mod, "SomaAudioJepa")
    except Exception as exc:
        print(
            f"ERROR: tools.jepa_opt.jepa_model.SomaAudioJepa is not available yet: {exc}",
            file=sys.stderr,
        )
        return 2

    model = jepa_cls()
    wav_strs = [str(w) for w in wavs]
    if hasattr(model, "fit_on_corpus"):
        summary = model.fit_on_corpus(wav_strs, epochs=args.epochs, seed=args.seed)
    elif hasattr(model, "train_on_corpus"):
        summary = model.train_on_corpus(wav_strs, epochs=args.epochs, seed=args.seed)
    elif hasattr(model, "fit"):
        summary = model.fit(wav_strs)
    else:
        raise RuntimeError("SomaAudioJepa exposes no recognized train/fit method.")

    if hasattr(model, "save"):
        model.save(str(out_path))
    else:
        raise RuntimeError("SomaAudioJepa exposes no save() method.")

    payload = {
        "checkpoint": str(out_path),
        "num_wavs": len(wavs),
        "excluded_oracle_wavs": excluded_count,
        "include_oracle": bool(args.include_oracle),
        "epochs": args.epochs,
        "seed": args.seed,
        "summary": summary if isinstance(summary, dict) else str(summary),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"Trained SomaAudioJepa on {len(wavs)} WAVs "
            f"(excluded {excluded_count} oracle WAVs) -> {out_path}"
        )
    return 0


def _cmd_score(args: argparse.Namespace) -> int:
    forge = JepaForge(checkpoint=args.checkpoint)
    score = forge.score_pair(
        ref_wav=args.ref_wav,
        cand_wav=args.cand_wav,
        engine=args.engine,
        instrument=args.instrument,
        top_k=args.top_k,
        match_loudness=not args.no_loudness_match,
    )
    if args.json:
        print(json.dumps(score.to_dict(), indent=2))
    else:
        print(
            f"[{score.engine}:{score.instrument}] composite_energy={score.composite_energy:.4f} "
            f"latent_l2={score.latent_l2:.4f} trans_mean={score.transition_surprise_mean:.4f} "
            f"trans_p95={score.transition_surprise_p95:.4f} phase_err={score.phase_coherence_err:.4f} "
            f"skew_err={score.waveform_skew_err:.4f} mel_l1={score.mel_l1_db:.2f} dB "
            f"({score.elapsed_ms:.1f} ms)"
        )
    return 0


def _cmd_microscope(args: argparse.Namespace) -> int:
    forge = JepaForge(checkpoint=args.checkpoint)
    anomalies = forge.find_anomalies(
        ref_wav=args.ref_wav,
        cand_wav=args.cand_wav,
        top_k=args.top_k,
    )
    if args.json:
        print(json.dumps([a.to_dict() for a in anomalies], indent=2))
    else:
        print(f"Top {len(anomalies)} JEPA Timestamp Microscope anomalies:")
        for idx, a in enumerate(anomalies, start=1):
            print(
                f"  {idx}. t={a.time_s:6.3f}s [{a.severity}] z={a.surprise_z:+.2f} "
                f"latent={a.latent_dist:.3f} skew={a.skew_err:.3f} phase={a.phase_err:.3f} "
                f"mel={a.mel_err_db:.2f}dB -> {a.likely_mechanism}"
            )
    return 0


def _cmd_invert(args: argparse.Namespace) -> int:
    forge = JepaForge(checkpoint=args.checkpoint)
    out_events = forge.invert_reference(
        ref_wav=args.ref_wav,
        instrument=args.instrument,
        out_events=args.out,
        dereverb=args.dereverb,
        engine=args.engine,
        max_dur_s=args.max_dur,
    )
    payload = {
        "ref_wav": str(args.ref_wav),
        "engine": args.engine,
        "instrument": args.instrument,
        "dereverb": bool(args.dereverb),
        "out_events": str(out_events),
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(
            f"Inverted {args.ref_wav} ({args.engine}:{args.instrument}, dereverb={args.dereverb}) "
            f"-> {out_events}"
        )
    return 0


def _cmd_optimize(args: argparse.Namespace) -> int:
    forge = JepaForge(checkpoint=args.checkpoint)
    controls = [c.strip() for c in args.controls.split(",") if c.strip()] if args.controls else None
    report = forge.optimize_controls_spsa(
        ref_wav=args.ref_wav,
        events_path=args.events,
        engine=args.engine,
        instrument=args.instrument,
        iters=args.iters,
        controls=controls,
        seed=args.seed,
        out_dir=args.out_dir,
        run_gate=args.gate,
    )
    verdict = report["verdict"]
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(
            f"Verdict: {verdict['verdict']} ({verdict['engine']}:{verdict['instrument']}) | "
            f"energy {verdict['before_energy']:.4f} -> {verdict['after_energy']:.4f} "
            f"(delta {verdict['delta_energy']:+.4f}) | "
            f"mel {verdict['before_mel_db']:.2f} -> {verdict['after_mel_db']:.2f} dB"
        )
        print(f"Reason: {verdict['reason']}")
        if verdict.get("artifacts"):
            print(f"Artifacts: {verdict['artifacts']}")
    return 0 if verdict["verdict"] == "KEEP" or not args.strict_exit else 1


def _cmd_oracle(args: argparse.Namespace, extra: Sequence[str]) -> int:
    script = Path(args.script)
    if not script.is_file():
        print(
            f"ERROR: Oracle script not found at {script}. "
            "Ensure Wave 1 Slice S1 (oracle_suite) is present.",
            file=sys.stderr,
        )
        return 2

    ckpt_path = Path(args.checkpoint) if args.checkpoint else DEFAULT_CHECKPOINT
    script_src = script.read_text(encoding="utf-8")
    supports_ckpt = "--checkpoint" in script_src
    supports_j0 = "--j0-controls" in script_src

    # If run_oracle.py supports all requested flags natively, forward cleanly via subprocess.
    can_forward = (not args.checkpoint or supports_ckpt) and (not args.j0_controls or supports_j0)
    if can_forward:
        cmd = [sys.executable, str(script)]
        if args.manifest:
            cmd.extend(["--manifest", str(args.manifest)])
        if args.baseline:
            cmd.append("--baseline")
        use_ckpt = args.checkpoint is not None or args.j0_controls or not args.baseline
        if use_ckpt and supports_ckpt:
            if not ckpt_path.is_file():
                warnings.warn(
                    f"SomaAudioJepa checkpoint not found at {ckpt_path}; "
                    "oracle will score with untrained random weights.",
                    UserWarning,
                    stacklevel=2,
                )
            cmd.extend(["--checkpoint", str(ckpt_path)])
        if args.j0_controls and supports_j0:
            cmd.append("--j0-controls")
        tmp_json_dir: Optional[tempfile.TemporaryDirectory] = None
        tmp_json_path: Optional[Path] = None
        if args.json == "-":
            tmp_json_dir = tempfile.TemporaryDirectory(prefix="jepa_oracle_json_")
            tmp_json_path = Path(tmp_json_dir.name) / "oracle_report.json"
            cmd.extend(["--json", str(tmp_json_path)])
        elif args.json:
            cmd.extend(["--json", str(args.json)])
        cmd.extend(extra)
        try:
            if args.json == "-":
                proc = subprocess.run(cmd, capture_output=True, text=True)
                if proc.returncode != 0:
                    if proc.stderr:
                        print(proc.stderr, file=sys.stderr, end="")
                    return int(proc.returncode)
                if tmp_json_path is not None and tmp_json_path.is_file():
                    print(tmp_json_path.read_text(encoding="utf-8"), end="")
                else:
                    print(proc.stdout, end="")
                return 0
            proc = subprocess.run(cmd)
            return int(proc.returncode)
        finally:
            if tmp_json_dir is not None:
                tmp_json_dir.cleanup()

    # Fallback: load run_oracle.py in-process so --checkpoint, --j0-controls, --baseline, and --json
    # ALWAYS work cleanly even if run_oracle.py only exposes --manifest / --baseline / --scorer / --json <path>.
    spec = importlib.util.spec_from_file_location("_jepa_run_oracle", str(script))
    if spec is None or spec.loader is None:
        print(f"ERROR: Could not load oracle script {script}", file=sys.stderr)
        return 2
    ro = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(ro)

    manifest_path = Path(args.manifest) if args.manifest else Path(ro.DEFAULT_MANIFEST)
    extra_list = list(extra)
    scorer_spec: Optional[str] = None
    i = 0
    while i < len(extra_list):
        if extra_list[i] == "--manifest" and i + 1 < len(extra_list):
            manifest_path = Path(extra_list[i + 1])
            i += 2
        elif extra_list[i] == "--scorer" and i + 1 < len(extra_list):
            scorer_spec = extra_list[i + 1]
            i += 2
        else:
            i += 1

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    pairs = manifest["pairs"]
    integrity = ro.verify_manifest_wavs(pairs)
    emit_stdout_json = args.json == "-"
    if not emit_stdout_json:
        print(
            f"[Oracle Self-Probe] Verified {integrity['wavs_checked']} WAVs "
            f"(max active RMS mismatch: {integrity['max_active_rms_mismatch_db']:.6f} dB <= 0.01 dB)."
        )

    results: Dict[str, object] = {
        "integrity": integrity,
        "checkpoint": str(ckpt_path),
        "scorers": [],
    }
    scorers_list = results["scorers"]
    assert isinstance(scorers_list, list)

    if args.baseline:
        r_mel = ro.evaluate_scorer("incumbent_mel_l1_db", ro.score_mel_l1_db, pairs)
        if not emit_stdout_json:
            ro.print_summary(r_mel)
        scorers_list.append(r_mel)

        r_cen = ro.evaluate_scorer("incumbent_spectral_centroid_l1_hz", ro.score_centroid_l1_hz, pairs)
        if not emit_stdout_json:
            ro.print_summary(r_cen)
        scorers_list.append(r_cen)

    if scorer_spec:
        fn = ro.load_pluggable_scorer(scorer_spec)
        r_custom = ro.evaluate_scorer(scorer_spec, fn, pairs)
        if not emit_stdout_json:
            ro.print_summary(r_custom)
        scorers_list.append(r_custom)

    run_jepa = (not args.baseline and not scorer_spec) or bool(args.j0_controls) or bool(args.checkpoint_explicit)
    if run_jepa:
        forge = JepaForge(checkpoint=ckpt_path)
        model = forge._model
        if model is None:
            print("ERROR: SomaAudioJepa model could not be loaded.", file=sys.stderr)
            return 2

        r_full = ro.evaluate_scorer(
            "soma_audio_jepa:full",
            lambda a, b: model.score_pair(a, b),
            pairs,
        )
        if not emit_stdout_json:
            ro.print_summary(r_full)
        scorers_list.append(r_full)

        if args.j0_controls and hasattr(model, "score_with_j0_controls"):
            for mode in ("mel_only", "shuffled_correspondence", "untrained_random"):
                r_ctrl = ro.evaluate_scorer(
                    f"j0_control:{mode}",
                    lambda a, b, m=mode: model.score_with_j0_controls(a, b, mode=m),
                    pairs,
                )
                if not emit_stdout_json:
                    ro.print_summary(r_ctrl)
                scorers_list.append(r_ctrl)

    if emit_stdout_json:
        print(json.dumps(results, indent=2))
    elif args.json:
        out_p = Path(args.json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
        print(f"\nWrote JSON report -> {out_p}")
    return 0


def _cmd_voices(args: argparse.Namespace) -> int:
    native = list_vocal_voices()
    moan = detect_moan_vox(site_dir=args.site_dir, project_dir=args.project_dir)
    payload = {"native_pms_vocals": native, "moan_vox": moan.to_dict()}
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print("Native Rust pms_bench vocal voices:")
        for v in native:
            lo, hi = v["range"]
            print(f"  - {v['id']:16s} {v['name']} (MIDI {lo}-{hi})")
        print(f"moan_vox available: {moan.available} ({moan.reason})")
    return 0


def _cmd_echogram(args: argparse.Namespace) -> int:
    from .echogram import analyze_echogram, analyze_with_void_score

    if args.ref:
        metrics, vs = analyze_with_void_score(args.wav, args.ref)
        payload = dict(metrics)
        payload["void_score"] = vs
    else:
        metrics = analyze_echogram(args.wav)
        vs = None
        payload = metrics

    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        e_ih = metrics["e_ih"]
        e_cp = metrics["e_cp"]
        e_gap = metrics["e_gap"]
        e_res = metrics["e_res"]
        reasons = ",".join(metrics["reasons"]) if metrics["reasons"] else "NONE"
        print(
            f"[{metrics['verdict']}] {metrics['file']} "
            f"(dur={metrics['duration_s']:.2f}s sr={metrics['sr']}Hz f0={metrics['f0_median_hz']:.1f}Hz "
            f"reasons={reasons} {metrics['compute_ms']:.1f}ms)"
        )
        print(
            f"  E_ih:  share={e_ih['void_share_db']:+.2f}dB flat={e_ih['void_flatness_1_12k']:.4f} "
            f"tilt={e_ih['void_tilt_db_per_oct']:+.2f}dB/oct ent={e_ih['void_entropy_norm']:.4f}"
        )
        print(
            f"  E_cp:  n={e_cp['n_cycles']} decay={e_cp['ringing_decay_db_per_ms']:+.2f}dB/ms "
            f"piriform={e_cp['piriform_dip_4p3_5p2k_db']:+.2f}dB var={e_cp['cycle_void_var_db']:.2f}dB"
        )
        print(
            f"  E_gap: dead={e_gap['dead_black_frac_m80db']*100:.1f}% pops={e_gap['pop_event_count']} "
            f"iso_max={e_gap['iso_dx_ratio_max']:.1f}x breaths={e_gap['catch_breath_events']} "
            f"clipped={e_gap['clipped_samples']}"
        )
        ref_txt = (
            f" ref_mae={e_res['ref_mae_db']:.2f}dB ref_hf_bias={e_res['ref_hf_4_12k_bias_db']:+.2f}dB"
            if "ref_mae_db" in e_res
            else ""
        )
        print(f"  E_res: cv_mae={e_res['cv_mae_db']:.2f}dB spike={e_res['cv_spike_ratio_p99_med']:.2f}x{ref_txt}")
        if vs is not None:
            print(f"  VoidScore: {vs['score']:.2f}/100 (penalty={vs['total_penalty']:.2f}, higher=better)")
    return 0


def _cmd_echogram_report(args: argparse.Namespace) -> int:
    from .echogram_report import generate_all_family_report

    res = generate_all_family_report(
        out_dir=Path(args.out_dir),
        pms_bin=Path(args.pms_bin) if args.pms_bin else None,
        force_render=bool(args.force_render),
    )
    if args.json:
        print(json.dumps(res, indent=2))
    else:
        print(
            f"[echogram-report] pairs={res['n_pairs']} plates={res['n_plates']} "
            f"mean_void={res['mean_void_score']:.2f}/100 time={res['compute_s']:.1f}s -> {res['html_path']}"
        )
    return 0


def _cmd_quarantine(args: argparse.Namespace) -> int:
    from .echogram import expand_wav_paths, quarantine_check

    targets = expand_wav_paths(args.paths)
    if not targets:
        print("ERROR: No WAV files found in provided paths.", file=sys.stderr)
        return 1

    results = []
    for p in targets:
        if not p.is_file():
            print(f"ERROR: WAV file not found: {p}", file=sys.stderr)
            return 1
        results.append(quarantine_check(p))

    quarantined = sum(1 for r in results if r["verdict"] == "QUARANTINE")
    payload = {
        "total": len(results),
        "clean": len(results) - quarantined,
        "quarantined": quarantined,
        "results": results,
    }
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        for r in results:
            tag = ",".join(r["reasons"]) if r["reasons"] else "NONE"
            print(
                f"{r['verdict']:10s} {r['file']} | reasons={tag} | "
                f"pops={r['pop_event_count']} dead={r['dead_black_frac_m80db']*100:.1f}% "
                f"flat={r['void_flatness_1_12k']:.3f} tilt={r['void_tilt_db_per_oct']:+.1f}dB/o"
            )
        print(f"Summary: {payload['clean']}/{payload['total']} CLEAN, {quarantined} QUARANTINE")
    return 0 if quarantined == 0 or not args.strict_exit else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m tools.jepa_opt.cli",
        description="Unified PMS + VOX Soma-Audio-JEPA Forge CLI & Optimizer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # train
    p_train = sub.add_parser(
        "train",
        help="Train & save SomaAudioJepa checkpoint on ref/cc0_solos/ (+ ref/flugelhorn/).",
    )
    p_train.add_argument("--corpus", nargs="*", help="Corpus directories or WAV files.")
    p_train.add_argument("--out", default=str(DEFAULT_CHECKPOINT), help="Output checkpoint path.")
    p_train.add_argument("--epochs", type=int, default=20, help="Training epochs.")
    p_train.add_argument("--max-files", type=int, default=None, help="Optional cap on training WAVs.")
    p_train.add_argument("--seed", type=int, default=2026, help="Random seed.")
    p_train.add_argument(
        "--oracle-manifest",
        default=str(DEFAULT_ORACLE_MANIFEST),
        help="Oracle manifest whose source/better/worse WAV stems are excluded from training.",
    )
    p_train.add_argument(
        "--include-oracle",
        action="store_true",
        help="Explicitly disable automatic oracle-stem exclusion (not recommended).",
    )
    p_train.add_argument("--json", action="store_true", help="Emit JSON output.")

    # score
    p_score = sub.add_parser(
        "score",
        help="Score candidate WAV against reference WAV using Soma-Audio-JEPA.",
    )
    p_score.add_argument("ref_wav", help="Reference WAV path.")
    p_score.add_argument("cand_wav", help="Candidate WAV path.")
    p_score.add_argument("--engine", choices=("pms", "vox"), default="pms")
    p_score.add_argument("--instrument", default="unknown", help="Instrument or vocal voice ID.")
    p_score.add_argument("--top-k", type=int, default=5, help="Top anomalies to include.")
    p_score.add_argument(
        "--checkpoint",
        default=str(DEFAULT_CHECKPOINT),
        help="SomaAudioJepa checkpoint path (defaults to shipped checkpoint).",
    )
    p_score.add_argument("--no-loudness-match", action="store_true", help="Skip active-RMS matching.")
    p_score.add_argument("--json", action="store_true", help="Emit JSON output.")

    # microscope
    p_mic = sub.add_parser(
        "microscope",
        help="Run JEPA Timestamp Microscope to find top-K 'breaks-the-illusion' anomalies.",
    )
    p_mic.add_argument("ref_wav", help="Reference WAV path.")
    p_mic.add_argument("cand_wav", help="Candidate WAV path.")
    p_mic.add_argument("--top-k", type=int, default=5, help="Number of top anomalies to report.")
    p_mic.add_argument("--engine", choices=("pms", "vox"), default="pms")
    p_mic.add_argument("--instrument", default="unknown")
    p_mic.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT))
    p_mic.add_argument("--json", action="store_true", help="Emit JSON output.")

    # invert
    p_inv = sub.add_parser(
        "invert",
        help="Invert reference WAV (+ optional WPE dereverb) into a pms_bench .events script.",
    )
    p_inv.add_argument("ref_wav", help="Reference WAV path.")
    p_inv.add_argument("--instrument", required=True, help="Target instrument or vocal ID.")
    p_inv.add_argument("--out", required=True, help="Output .events path.")
    p_inv.add_argument("--dereverb", action="store_true", help="Run WPE blind dereverberation first.")
    p_inv.add_argument("--max-dur", type=float, default=None, help="Optional max duration (s) to invert.")
    p_inv.add_argument("--engine", choices=("pms", "vox"), default="pms")
    p_inv.add_argument("--checkpoint", default=str(DEFAULT_CHECKPOINT))
    p_inv.add_argument("--json", action="store_true", help="Emit JSON output.")

    # optimize
    p_opt = sub.add_parser(
        "optimize",
        help="Run SPSA physical-control optimization with strict KEEP/KILL gate.",
    )
    p_opt.add_argument("ref_wav", help="Reference WAV path.")
    p_opt.add_argument("--events", required=True, help="Input .events path.")
    p_opt.add_argument("--instrument", required=True, help="Instrument or vocal voice ID.")
    p_opt.add_argument("--engine", choices=("pms", "vox"), default="pms")
    p_opt.add_argument("--iters", type=int, default=10, help="Number of SPSA iterations.")
    p_opt.add_argument("--controls", default=None, help="Comma-separated list of control IDs.")
    p_opt.add_argument("--out-dir", default=None, help="Output directory for artifacts.")
    p_opt.add_argument(
        "--checkpoint",
        default=str(DEFAULT_CHECKPOINT),
        help="SomaAudioJepa checkpoint path (defaults to shipped checkpoint).",
    )
    p_opt.add_argument("--gate", action="store_true", help="Also run tools/bench/gate.py.")
    p_opt.add_argument("--seed", type=int, default=2026, help="Random seed.")
    p_opt.add_argument("--strict-exit", action="store_true", help="Return exit code 1 on KILL.")
    p_opt.add_argument("--json", action="store_true", help="Emit JSON output.")

    # oracle
    p_ora = sub.add_parser(
        "oracle",
        help="Run oracle_suite/run_oracle.py comparing Mel-L1 vs Soma-Audio-JEPA + J0 controls.",
    )
    p_ora.add_argument("--script", default=str(DEFAULT_ORACLE_SCRIPT), help="Path to run_oracle.py.")
    p_ora.add_argument("--manifest", default=None, help="Optional oracle_manifest.json path.")
    p_ora.add_argument("--baseline", action="store_true", help="Run BASE_CAMP baseline mode.")
    p_ora.add_argument(
        "--j0-controls",
        action="store_true",
        help="Also evaluate J0-Audio falsification controls (mel_only, shuffled_correspondence, untrained_random).",
    )
    p_ora.add_argument(
        "--checkpoint",
        default=None,
        help=f"SomaAudioJepa checkpoint path (defaults to {DEFAULT_CHECKPOINT}).",
    )
    p_ora.add_argument(
        "--json",
        nargs="?",
        const="-",
        default=None,
        help="Emit JSON report to stdout (bare --json) or write to a file path (--json report.json).",
    )

    # voices
    p_vox = sub.add_parser(
        "voices",
        help="List native Rust vocal voices and moan_vox availability.",
    )
    p_vox.add_argument("--site-dir", default=None, help="Optional moan_vox site directory.")
    p_vox.add_argument("--project-dir", default=None, help="Optional moan_vox project directory.")
    p_vox.add_argument("--json", action="store_true", help="Emit JSON output.")

    # echogram
    p_echo = sub.add_parser(
        "echogram",
        help="Run 4-channel ECHOGRAM negative-space analysis (+ optional --ref void score).",
    )
    p_echo.add_argument("wav", help="Input WAV path.")
    p_echo.add_argument("--ref", default=None, help="Optional human reference WAV for E_res and Living Emptiness Score.")
    p_echo.add_argument("--json", action="store_true", help="Emit JSON output.")

    # echogram-report
    p_erep = sub.add_parser(
        "echogram-report",
        help="Generate full all-family ECHOGRAM research HTML article, PNG plates, and JSON.",
    )
    p_erep.add_argument(
        "--out-dir",
        default="docs/research/echogram",
        help="Output directory for HTML article, JSON data, and assets/ PNG plates.",
    )
    p_erep.add_argument("--pms-bin", default=None, help="Optional path to pms_bench binary.")
    p_erep.add_argument("--force-render", action="store_true", help="Re-render all single-note PMS WAVs.")
    p_erep.add_argument("--json", action="store_true", help="Emit JSON summary.")

    # quarantine
    p_quar = sub.add_parser(
        "quarantine",
        help="Run ECHOGRAM negative-space quarantine check on one or more WAV files or directories.",
    )
    p_quar.add_argument("paths", nargs="+", help="WAV file paths or directories to scan.")
    p_quar.add_argument("--strict-exit", action="store_true", help="Return exit code 1 if any file is QUARANTINE.")
    p_quar.add_argument("--json", action="store_true", help="Emit JSON output.")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args, extra = parser.parse_known_args(argv)
    if args.command != "oracle" and extra:
        parser.error(f"unrecognized arguments: {' '.join(extra)}")

    if args.command == "train":
        return _cmd_train(args)
    if args.command == "score":
        return _cmd_score(args)
    if args.command == "microscope":
        return _cmd_microscope(args)
    if args.command == "invert":
        return _cmd_invert(args)
    if args.command == "optimize":
        return _cmd_optimize(args)
    if args.command == "oracle":
        args.checkpoint_explicit = args.checkpoint is not None
        return _cmd_oracle(args, extra)
    if args.command == "voices":
        return _cmd_voices(args)
    if args.command == "echogram":
        return _cmd_echogram(args)
    if args.command == "echogram-report":
        return _cmd_echogram_report(args)
    if args.command == "quarantine":
        return _cmd_quarantine(args)
    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
