#!/usr/bin/env python3
"""Ground-Truth Human-Ear Pairwise Ranking Oracle Suite Runner.

Evaluates either:
  - `--baseline`: Incumbent **Mel-L1** (`active_log_mel_db`, matching `tools/bench/mel_autopsy.py`:
    48 mel bands, 35-16000 Hz, 2048-sample Hann, 10 ms hop) AND **Spectral Centroid L1** (Hz).
  - `--scorer <module:func>`: Any pluggable scorer (e.g. `tools.jepa_opt.jepa_model:score_pair`
    or `J0-Audio` controls) on the exact same 15 loudness-matched pairs.

Also verifies WAV integrity (existence, non-empty, finite, ±0.01 dB active RMS match)
and computes Timestamp Microscope Recall@5 when the scorer returns `top_anomalies`.

Usage:
  uv run --with numpy --with scipy python3 docs/amok/soma-audio-jepa-pms-vox/oracle_suite/run_oracle.py --baseline
  uv run --with numpy --with scipy python3 docs/amok/soma-audio-jepa-pms-vox/oracle_suite/run_oracle.py --scorer tools.jepa_opt.jepa_model:score_pair
"""
from __future__ import annotations

import argparse
import importlib
import inspect
import json
import platform
import resource
import sys
import time
import warnings
from collections import defaultdict
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np
from scipy.io import wavfile
from scipy.io.wavfile import WavFileWarning

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SUITE_DIR = Path(__file__).resolve().parent
DEFAULT_MANIFEST = SUITE_DIR / "oracle_manifest.json"

FS = 48_000
N_FFT = 2048
HOP = 480  # 10 ms at 48 kHz (matches tools/bench/bench.py & mel_autopsy.py)
N_MEL = 48


def _mel_scale(hz: np.ndarray) -> np.ndarray:
    return 2595.0 * np.log10(1.0 + np.asarray(hz, dtype=np.float64) / 700.0)


def _inv_mel_scale(m: np.ndarray) -> np.ndarray:
    return 700.0 * (10.0 ** (np.asarray(m, dtype=np.float64) / 2595.0) - 1.0)


def _build_mel_bank(sr: int = FS, n_fft: int = N_FFT, n_mel: int = N_MEL) -> np.ndarray:
    freqs = np.fft.rfftfreq(n_fft, d=1.0 / sr)
    edges = _inv_mel_scale(np.linspace(_mel_scale(35.0), _mel_scale(16000.0), n_mel + 2))
    fb = np.zeros((n_mel, len(freqs)), dtype=np.float64)
    for m in range(n_mel):
        f0, f1, f2 = edges[m], edges[m + 1], edges[m + 2]
        up = (freqs - f0) / max(f1 - f0, 1e-12)
        dn = (f2 - freqs) / max(f2 - f1, 1e-12)
        fb[m] = np.maximum(0.0, np.minimum(up, dn))
    return fb


_HANN = np.hanning(N_FFT).astype(np.float64)
_MEL_FB = _build_mel_bank()
_RFFT_FREQS = np.fft.rfftfreq(N_FFT, d=1.0 / FS)


def load_wav_f64(path: Path) -> Tuple[int, np.ndarray]:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", WavFileWarning)
        sr, x = wavfile.read(str(path))
    if x.dtype.kind in ("i", "u"):
        x = x.astype(np.float64) / float(np.iinfo(x.dtype).max)
    else:
        x = x.astype(np.float64)
    if x.ndim == 2:
        x = x.mean(axis=1)
    return sr, x


def active_rms(x: np.ndarray, sr: int = FS) -> float:
    arr = np.nan_to_num(np.asarray(x, dtype=np.float64), nan=0.0, posinf=0.0, neginf=0.0)
    if arr.size == 0:
        return 0.0
    if arr.ndim == 2:
        arr = arr.mean(axis=1)
    win = max(1, int(0.020 * sr))
    hop = max(1, int(0.010 * sr))
    if arr.size < win:
        return float(np.sqrt(np.mean(arr ** 2)))
    n = max(1, (arr.size - win) // hop + 1)
    idx = np.arange(win)[None, :] + hop * np.arange(n)[:, None]
    frms = np.sqrt(np.mean(arr[idx] ** 2, axis=1) + 1e-18)
    peak = float(np.max(frms))
    if peak <= 1e-12:
        return 0.0
    mask = frms >= 0.05 * peak
    if not np.any(mask):
        return float(np.sqrt(np.mean(arr ** 2) + 1e-18))
    return float(np.sqrt(np.mean(frms[mask] ** 2)))


def _stft_power(x: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    n = max(0, (len(x) - N_FFT) // HOP + 1)
    idx = np.arange(N_FFT)[None, :] + HOP * np.arange(n)[:, None]
    frames = x[idx]
    frms = np.sqrt(np.mean(frames ** 2, axis=1) + 1e-18)
    spec = np.abs(np.fft.rfft(frames * _HANN[None, :], axis=1)) ** 2
    return spec, frms


def score_mel_l1_db(ref_path: str, cand_path: str) -> Dict[str, Any]:
    """Incumbent Mel-L1 (`active_log_mel_db`, 48 mel bands, 35-16000 Hz, 10 ms hop)."""
    _, ref = load_wav_f64(Path(ref_path))
    _, cand = load_wav_f64(Path(cand_path))
    n = min(len(ref), len(cand))
    ref, cand = ref[:n], cand[:n]

    p_ref, r_ref = _stft_power(ref)
    p_cand, _ = _stft_power(cand)

    mel_ref = 10.0 * np.log10(np.maximum(p_ref @ _MEL_FB.T / (N_FFT * N_FFT / 16.0), 1e-12))
    mel_cand = 10.0 * np.log10(np.maximum(p_cand @ _MEL_FB.T / (N_FFT * N_FFT / 16.0), 1e-12))

    # Active frames: within 40 dB of peak reference frame RMS
    active = r_ref >= (0.01 * float(np.max(r_ref)))
    if not np.any(active):
        active = np.ones(len(r_ref), dtype=bool)

    frame_err = np.mean(np.abs(mel_ref - mel_cand), axis=1)
    mel_l1 = float(np.mean(frame_err[active]))

    # Top-5 frame error timestamps for naive Mel-L1 microscope baseline
    times = (np.arange(len(frame_err)) * HOP + N_FFT // 2) / float(FS)
    masked_err = np.where(active, frame_err, -1.0)
    top_times: List[float] = []
    work = masked_err.copy()
    suppress = int(0.35 * FS / HOP)
    for _ in range(5):
        k = int(np.argmax(work))
        if work[k] <= 0:
            break
        top_times.append(float(times[k]))
        lo, hi = max(0, k - suppress), min(len(work), k + suppress + 1)
        work[lo:hi] = -1.0

    return {"distance": mel_l1, "top_anomalies": top_times}


def score_centroid_l1_hz(ref_path: str, cand_path: str) -> Dict[str, Any]:
    """Incumbent Spectral Centroid L1 (Hz) over active frames."""
    _, ref = load_wav_f64(Path(ref_path))
    _, cand = load_wav_f64(Path(cand_path))
    n = min(len(ref), len(cand))
    ref, cand = ref[:n], cand[:n]

    p_ref, r_ref = _stft_power(ref)
    p_cand, _ = _stft_power(cand)

    mag_ref = np.sqrt(p_ref + 1e-18)
    mag_cand = np.sqrt(p_cand + 1e-18)
    c_ref = (mag_ref @ _RFFT_FREQS) / (np.sum(mag_ref, axis=1) + 1e-12)
    c_cand = (mag_cand @ _RFFT_FREQS) / (np.sum(mag_cand, axis=1) + 1e-12)

    active = r_ref >= (0.01 * float(np.max(r_ref)))
    if not np.any(active):
        active = np.ones(len(r_ref), dtype=bool)
    frame_err = np.abs(c_ref - c_cand)
    dist = float(np.mean(frame_err[active]))

    times = (np.arange(len(frame_err)) * HOP + N_FFT // 2) / float(FS)
    work = np.where(active, frame_err, -1.0)
    top_times: List[float] = []
    suppress = int(0.35 * FS / HOP)
    for _ in range(5):
        k = int(np.argmax(work))
        if work[k] <= 0:
            break
        top_times.append(float(times[k]))
        lo, hi = max(0, k - suppress), min(len(work), k + suppress + 1)
        work[lo:hi] = -1.0

    return {"distance": dist, "top_anomalies": top_times}


def _extract_score_and_anomalies(res: Any) -> Tuple[float, List[float]]:
    """Normalize return value from any pluggable scorer into (distance, anomaly_times_s)."""
    anomalies: List[float] = []
    if isinstance(res, (int, float, np.floating, np.integer)):
        return float(res), []
    if hasattr(res, "composite_energy"):
        dist = float(getattr(res, "composite_energy"))
        raw_a = getattr(res, "top_anomalies", []) or []
    elif isinstance(res, dict):
        for k in ("composite_energy", "distance", "score", "energy"):
            if k in res:
                dist = float(res[k])
                break
        else:
            raise ValueError(f"Scorer dict missing score key: {list(res.keys())}")
        raw_a = res.get("top_anomalies", res.get("anomaly_times_s", [])) or []
    else:
        raise TypeError(f"Unsupported scorer return type: {type(res)}")

    for item in raw_a[:5]:
        if isinstance(item, (int, float, np.floating)):
            anomalies.append(float(item))
        elif hasattr(item, "time_s"):
            anomalies.append(float(getattr(item, "time_s")))
        elif isinstance(item, dict) and "time_s" in item:
            anomalies.append(float(item["time_s"]))
    return dist, anomalies


def _peak_rss_mb() -> float:
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if platform.system() == "Darwin":
        return rss / (1024.0 * 1024.0)
    return rss / 1024.0


def verify_manifest_wavs(pairs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Self-probe: verify every WAV exists, is non-empty, finite, and ±0.01 dB matched."""
    max_mismatch_db = 0.0
    checked_files = 0
    for p in pairs:
        ref_p = ROOT / p["ref_path"]
        bet_p = ROOT / p["better_path"]
        wor_p = ROOT / p["worse_path"]
        for wp in (ref_p, bet_p, wor_p):
            if not wp.exists() or wp.stat().st_size <= 44:
                raise FileNotFoundError(f"Missing or empty WAV: {wp}")
            sr, x = load_wav_f64(wp)
            if sr != FS:
                raise ValueError(f"Expected {FS} Hz in {wp}, got {sr}")
            if len(x) == 0 or not np.all(np.isfinite(x)):
                raise ValueError(f"Non-finite or empty audio in {wp}")
            checked_files += 1
        _, x_ref = load_wav_f64(ref_p)
        _, x_bet = load_wav_f64(bet_p)
        _, x_wor = load_wav_f64(wor_p)
        r0 = active_rms(x_ref)
        eb = abs(20.0 * np.log10(active_rms(x_bet) / max(r0, 1e-12)))
        ew = abs(20.0 * np.log10(active_rms(x_wor) / max(r0, 1e-12)))
        max_mismatch_db = max(max_mismatch_db, eb, ew)
        if eb > 0.01 or ew > 0.01:
            raise AssertionError(
                f"Loudness mismatch > 0.01 dB on {p['pair_id']}: better={eb:.4f}, worse={ew:.4f}"
            )
    return {
        "wavs_checked": checked_files,
        "max_active_rms_mismatch_db": round(max_mismatch_db, 6),
        "all_valid": True,
    }


def evaluate_scorer(
    name: str,
    scorer_fn: Callable[[str, str], Any],
    pairs: List[Dict[str, Any]],
    tol_s: float = 0.25,
) -> Dict[str, Any]:
    correct = 0
    cat_hits: Dict[str, int] = defaultdict(int)
    cat_total: Dict[str, int] = defaultdict(int)
    engine_hits: Dict[str, int] = defaultdict(int)
    engine_total: Dict[str, int] = defaultdict(int)
    per_pair: List[Dict[str, Any]] = []

    recall_hits = 0
    recall_total = 0
    clip_times_ms: List[float] = []

    for p in pairs:
        ref_p = str(ROOT / p["ref_path"])
        bet_p = str(ROOT / p["better_path"])
        wor_p = str(ROOT / p["worse_path"])

        t0 = time.perf_counter()
        res_b = scorer_fn(ref_p, bet_p)
        t1 = time.perf_counter()
        res_w = scorer_fn(ref_p, wor_p)
        t2 = time.perf_counter()

        clip_times_ms.append((t1 - t0) * 1000.0)
        clip_times_ms.append((t2 - t1) * 1000.0)

        d_better, _ = _extract_score_and_anomalies(res_b)
        d_worse, anom_worse = _extract_score_and_anomalies(res_w)

        # Lower distance/energy should prefer `better` over `worse`
        is_correct = d_better < d_worse
        if is_correct:
            correct += 1
            cat_hits[p["defect_category"]] += 1
            engine_hits[p["engine"]] += 1
        cat_total[p["defect_category"]] += 1
        engine_total[p["engine"]] += 1

        # Timestamp Microscope Recall@5 on `worse`
        known_ts = p.get("known_defect_timestamps_s", [])
        pair_rec_hits = 0
        if known_ts and anom_worse:
            for kt in known_ts:
                if any(abs(at - kt) <= tol_s for at in anom_worse[:5]):
                    pair_rec_hits += 1
            recall_hits += pair_rec_hits
            recall_total += len(known_ts)

        per_pair.append(
            {
                "pair_id": p["pair_id"],
                "engine": p["engine"],
                "instrument": p["instrument"],
                "defect_category": p["defect_category"],
                "d_better": round(d_better, 4),
                "d_worse": round(d_worse, 4),
                "margin": round(d_worse - d_better, 4),
                "correct": is_correct,
                "known_defect_timestamps_s": known_ts,
                "predicted_top5_s": [round(t, 3) for t in anom_worse[:5]],
                "recall_hits": pair_rec_hits,
                "recall_total": len(known_ts),
            }
        )

    per_category = {
        cat: {
            "correct": cat_hits[cat],
            "total": cat_total[cat],
            "accuracy": round(cat_hits[cat] / max(cat_total[cat], 1), 4),
        }
        for cat in sorted(cat_total.keys())
    }
    per_engine = {
        eng: {
            "correct": engine_hits[eng],
            "total": engine_total[eng],
            "accuracy": round(engine_hits[eng] / max(engine_total[eng], 1), 4),
        }
        for eng in sorted(engine_total.keys())
    }

    return {
        "scorer": name,
        "num_pairs": len(pairs),
        "correct": correct,
        "pairwise_accuracy": round(correct / max(len(pairs), 1), 4),
        "recall_at_5": round(recall_hits / recall_total, 4) if recall_total else None,
        "recall_hits": recall_hits,
        "recall_total": recall_total,
        "latency_ms_per_clip_mean": round(float(np.mean(clip_times_ms)), 3),
        "latency_ms_per_clip_p95": round(float(np.percentile(clip_times_ms, 95)), 3),
        "peak_rss_mb": round(_peak_rss_mb(), 2),
        "per_category": per_category,
        "per_engine": per_engine,
        "per_pair": per_pair,
    }


def load_pluggable_scorer(spec: str) -> Callable[[str, str], Any]:
    if ":" not in spec:
        raise ValueError(f"--scorer must be '<module>:<func>', got {spec!r}")
    mod_name, func_name = spec.split(":", 1)
    mod = importlib.import_module(mod_name)
    fn = getattr(mod, func_name)
    return fn


def print_summary(result: Dict[str, Any], stream: Any = None) -> None:
    out = stream or sys.stdout
    print(f"\n=== Oracle Suite Report: {result['scorer']} ===", file=out)
    acc_pct = 100.0 * result["pairwise_accuracy"]
    print(
        f"Pairwise Accuracy : {result['correct']}/{result['num_pairs']} ({acc_pct:.1f}%)",
        file=out,
    )
    if result["recall_at_5"] is not None:
        print(
            f"Microscope Rec@5  : {result['recall_hits']}/{result['recall_total']} "
            f"({100.0 * result['recall_at_5']:.1f}%, ±0.25s)",
            file=out,
        )
    print(
        f"Latency / clip    : {result['latency_ms_per_clip_mean']:.2f} ms mean "
        f"(p95: {result['latency_ms_per_clip_p95']:.2f} ms)",
        file=out,
    )
    print(f"Peak RSS          : {result['peak_rss_mb']:.2f} MB", file=out)
    print("Per-Category Accuracy:", file=out)
    for cat, stats in result["per_category"].items():
        print(
            f"  - {cat:20s}: {stats['correct']}/{stats['total']} "
            f"({100.0 * stats['accuracy']:.1f}%)",
            file=out,
        )
    print("Per-Engine Accuracy:", file=out)
    for eng, stats in result["per_engine"].items():
        print(
            f"  - {eng:20s}: {stats['correct']}/{stats['total']} "
            f"({100.0 * stats['accuracy']:.1f}%)",
            file=out,
        )
    print("Per-Pair Details:", file=out)
    for row in result["per_pair"]:
        mark = "PASS" if row["correct"] else "FAIL"
        print(
            f"  [{mark}] {row['pair_id']:36s} | better={row['d_better']:8.3f} "
            f"worse={row['d_worse']:8.3f} (margin={row['margin']:+8.3f})",
            file=out,
        )


def print_j0_table(j0_results: List[Dict[str, Any]], stream: Any = None) -> None:
    out = stream or sys.stdout
    cats = sorted(j0_results[0]["per_category"].keys()) if j0_results else []
    short = {
        "guitar_amp_eq": "eq",
        "knob_twist_sweep": "knob",
        "phase_collapse": "phase",
        "timid_dip": "dip",
        "vox_formant_defect": "vox",
    }
    cat_hdr = " ".join(f"{short.get(c, c[:6]):>6s}" for c in cats)
    print("\n=== J0-Audio Falsification Comparison Table ===", file=out)
    print(
        f"{'Mode':24s} | {'Overall':13s} | {cat_hdr} | {'Rec@5':7s} | {'ms/clip':7s}",
        file=out,
    )
    print("-" * (24 + 3 + 13 + 3 + len(cat_hdr) + 3 + 7 + 3 + 7), file=out)
    for r in j0_results:
        mode = r["scorer"].split(":")[-1]
        overall = f"{r['correct']:2d}/{r['num_pairs']:2d} ({100.0 * r['pairwise_accuracy']:5.1f}%)"
        cat_cells = " ".join(
            f"{r['per_category'][c]['correct']}/{r['per_category'][c]['total']}".rjust(6)
            for c in cats
        )
        rec = f"{100.0 * r['recall_at_5']:5.1f}%" if r["recall_at_5"] is not None else "    n/a"
        lat = f"{r['latency_ms_per_clip_mean']:6.2f}"
        print(f"{mode:24s} | {overall:13s} | {cat_cells} | {rec:>7s} | {lat:>7s}", file=out)


def _bind_checkpoint(
    fn: Callable[..., Any], checkpoint: Optional[Path]
) -> Callable[[str, str], Any]:
    if checkpoint is None:
        return fn
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return fn
    if "checkpoint" in sig.parameters:
        ckpt_str = str(checkpoint)
        return lambda ref_p, cand_p: fn(ref_p, cand_p, checkpoint=ckpt_str)
    return fn


def main() -> None:
    ap = argparse.ArgumentParser(description="Run Soma-Audio-JEPA Oracle Suite.")
    ap.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    ap.add_argument("--baseline", action="store_true", help="Run incumbent Mel-L1 & Spectral Centroid L1.")
    ap.add_argument("--scorer", type=str, default=None, help="Pluggable scorer `<module>:<func>`.")
    ap.add_argument(
        "--checkpoint",
        type=Path,
        default=None,
        help="Optional SomaAudioJepa .npz checkpoint path.",
    )
    ap.add_argument(
        "--j0-controls",
        action="store_true",
        help="Evaluate full, mel_only, untrained_random, and shuffled_correspondence side-by-side.",
    )
    ap.add_argument(
        "--json",
        nargs="?",
        const="-",
        default=None,
        help="Output JSON report path, or `-` / bare `--json` to print JSON to stdout.",
    )
    args = ap.parse_args()

    if not args.baseline and not args.scorer and not args.j0_controls:
        if args.checkpoint is not None:
            args.scorer = "tools.jepa_opt.jepa_model:score_pair"
        else:
            args.baseline = True

    json_stdout = args.json == "-"
    log_stream = sys.stderr if json_stdout else sys.stdout

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    pairs = manifest["pairs"]
    integrity = verify_manifest_wavs(pairs)
    print(
        f"[Oracle Self-Probe] Verified {integrity['wavs_checked']} WAVs "
        f"(max active RMS mismatch: {integrity['max_active_rms_mismatch_db']:.6f} dB <= 0.01 dB).",
        file=log_stream,
    )

    results: Dict[str, Any] = {"integrity": integrity, "scorers": []}

    if args.baseline:
        r_mel = evaluate_scorer("incumbent_mel_l1_db", score_mel_l1_db, pairs)
        print_summary(r_mel, stream=log_stream)
        results["scorers"].append(r_mel)

        r_cen = evaluate_scorer("incumbent_spectral_centroid_l1_hz", score_centroid_l1_hz, pairs)
        print_summary(r_cen, stream=log_stream)
        results["scorers"].append(r_cen)

    if args.scorer:
        fn = _bind_checkpoint(load_pluggable_scorer(args.scorer), args.checkpoint)
        r_custom = evaluate_scorer(args.scorer, fn, pairs)
        print_summary(r_custom, stream=log_stream)
        results["scorers"].append(r_custom)

    if args.j0_controls:
        from tools.jepa_opt.jepa_model import get_default_model

        model = get_default_model(checkpoint=args.checkpoint)
        j0_modes = ("full", "mel_only", "untrained_random", "shuffled_correspondence")
        j0_results: List[Dict[str, Any]] = []
        for mode in j0_modes:
            r_mode = evaluate_scorer(
                f"j0:{mode}",
                lambda ref_p, cand_p, m=mode: model.score_with_j0_controls(ref_p, cand_p, mode=m),
                pairs,
            )
            j0_results.append(r_mode)
        print_j0_table(j0_results, stream=log_stream)
        results["j0_controls"] = j0_results

    if args.json is not None:
        payload = json.dumps(results, indent=2) + "\n"
        if json_stdout:
            sys.stdout.write(payload)
        else:
            out_path = Path(args.json)
            out_path.parent.mkdir(parents=True, exist_ok=True)
            out_path.write_text(payload, encoding="utf-8")
            print(f"\nWrote JSON report -> {out_path}", file=log_stream)


if __name__ == "__main__":
    main()
