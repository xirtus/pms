"""Rapid Cached ECHOGRAM Iteration Loop for fast DSP parameter & physics tuning.

Precomputes and caches the reference WAV's 4-channel ECHOGRAM analysis
(E_ih, E_cp, E_gap, E_res), quarantine status, and standardized Ein-Sof
ridge model ONCE per reference clip, avoiding redundant STFT / YIN f0 /
5-fold CV ridge recomputation on every synth evaluation.

Usage:
    uv run --with numpy --with scipy python3 -m tools.jepa_opt.echogram_loop \\
        --instrument classical_guitar \\
        --ref ref/piano/guitar_arpeggios/03_note_G3_m55_v90.wav \\
        --midi 55 \\
        --pms-bin /tmp/amok-eg-s5/release/pms_bench \\
        --bench
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

PathLike = Union[str, Path]


def _load_echogram_module():
    """Import sibling tools.jepa_opt.echogram, with worktree fallback if untracked."""
    try:
        from . import echogram as mod
        return mod
    except ImportError:
        here = Path(__file__).resolve()
        for parent in here.parents:
            cand = parent / "tools" / "jepa_opt" / "echogram.py"
            if cand.is_file():
                spec = importlib.util.spec_from_file_location("tools.jepa_opt.echogram", str(cand))
                assert spec is not None and spec.loader is not None
                mod = importlib.util.module_from_spec(spec)
                sys.modules.setdefault("tools.jepa_opt.echogram", mod)
                spec.loader.exec_module(mod)
                return mod
        raise


_eg = _load_echogram_module()
_analyze_with_model = _eg._analyze_with_model
_build_ref_ridge_model = _eg._build_ref_ridge_model
_quarantine_from_metrics = _eg._quarantine_from_metrics
_void_score_from_metrics = _eg._void_score_from_metrics
quarantine_check = _eg.quarantine_check
void_score = _eg.void_score


class CachedEchogramRef:
    """Precomputed, immutable ECHOGRAM reference cache for rapid candidate scoring.

    Computes the reference WAV's 4-channel metrics (E_ih, E_cp, E_gap, E_res),
    2-fold OOF self-baseline, quarantine gate, and Ein-Sof ridge model ONCE.
    Subsequent ``score_candidate(wav)`` calls only analyze the candidate WAV,
    producing results mathematically identical (<= 1e-6) to ``void_score()``
    while running ~1.8x-3x faster per iteration.
    """

    def __init__(self, ref_path: PathLike, *, strict_quarantine: bool = False) -> None:
        rp = Path(ref_path).resolve()
        if not rp.is_file():
            raise FileNotFoundError(f"Reference WAV file not found: {rp}")
        self.ref_path: Path = rp
        t0 = time.perf_counter()
        self.ref_metrics, self.ref_model = _analyze_with_model(rp, is_external_self=True)
        self.quarantine: Dict[str, Any] = _quarantine_from_metrics(self.ref_metrics)
        self.init_ms: float = round((time.perf_counter() - t0) * 1000.0, 2)
        if strict_quarantine and self.quarantine["verdict"] != "CLEAN":
            raise ValueError(
                f"Reference WAV failed quarantine ({self.quarantine['verdict']}): "
                f"{self.quarantine['reasons']} ({rp})"
            )

    @property
    def ref_verdict(self) -> str:
        return str(self.quarantine["verdict"])

    @property
    def ref_reasons(self) -> List[str]:
        return list(self.quarantine["reasons"])

    def rebuild_ridge_model(self) -> Any:
        """Re-fit only the reference ridge model via echogram._build_ref_ridge_model."""
        self.ref_model = _build_ref_ridge_model(self.ref_path)
        return self.ref_model

    def score_candidate_with_metrics(
        self,
        synth_path: PathLike,
    ) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        """Analyze candidate WAV against cached reference; return (synth_metrics, void_score)."""
        sp = Path(synth_path).resolve()
        if not sp.is_file():
            raise FileNotFoundError(f"Synth WAV file not found: {sp}")
        if sp == self.ref_path:
            synth_metrics = self.ref_metrics
        else:
            synth_metrics, _ = _analyze_with_model(
                sp,
                external_model=self.ref_model,
                external_label=self.ref_path.name,
            )
        q = _quarantine_from_metrics(synth_metrics)
        synth_metrics = dict(synth_metrics)
        synth_metrics["verdict"] = q["verdict"]
        synth_metrics["reasons"] = q["reasons"]
        vs = _void_score_from_metrics(synth_metrics, self.ref_metrics)
        return synth_metrics, vs

    def score_candidate(self, synth_path: PathLike) -> Dict[str, Any]:
        """Return Living Emptiness void_score dict identical to void_score(synth, ref)."""
        _, vs = self.score_candidate_with_metrics(synth_path)
        return vs


@dataclass
class LoopDecision:
    gate: str  # KEEP | REPAIR | KILL
    score: float
    delta: float
    verdict: str
    reasons: List[str]
    eval_ms: float
    render_ms: float
    void_score: Dict[str, Any]
    synth_metrics: Dict[str, Any] = field(default_factory=dict)


def classify_gate(
    candidate_vs: Dict[str, Any],
    baseline_score: Optional[float] = None,
    baseline_reasons: Optional[List[str]] = None,
    target_score: float = 80.0,
) -> str:
    """Classify candidate into KEEP / REPAIR / KILL against baseline."""
    score = float(candidate_vs["score"])
    verdict = str(candidate_vs["verdict"])
    reasons = set(candidate_vs.get("reasons", []))
    base_reasons = set(baseline_reasons or [])

    if baseline_score is None:
        if verdict == "CLEAN" and score >= target_score:
            return "KEEP"
        return "REPAIR" if verdict == "CLEAN" or score >= 50.0 else "KILL"

    delta = score - float(baseline_score)
    new_flags = reasons - base_reasons
    if new_flags:
        return "KILL"
    if verdict == "CLEAN" and delta >= -0.05:
        return "KEEP"
    if delta > 0.25 or (len(reasons) < len(base_reasons) and delta >= -0.5):
        return "REPAIR"
    return "KILL"


class RapidEchogramLoop:
    """Render -> Cached ECHOGRAM score -> KEEP/KILL/REPAIR feedback loop."""

    def __init__(
        self,
        instrument: str,
        ref_wav: PathLike,
        midi: int,
        pms_bin: Optional[PathLike] = None,
        *,
        duration_s: float = 2.2,
        velocity: int = 100,
        note_on_s: float = 0.05,
        note_off_s: float = 1.85,
        seed: int = 42,
        baseline_score: Optional[float] = None,
        baseline_reasons: Optional[List[str]] = None,
        target_score: float = 80.0,
        strict_quarantine: bool = False,
    ) -> None:
        self.instrument = instrument
        self.midi = int(midi)
        self.pms_bin = Path(pms_bin).resolve() if pms_bin is not None else None
        self.duration_s = float(duration_s)
        self.velocity = int(velocity)
        self.note_on_s = float(note_on_s)
        self.note_off_s = float(note_off_s)
        self.seed = int(seed)
        self.baseline_score = baseline_score
        self.baseline_reasons = list(baseline_reasons) if baseline_reasons is not None else None
        self.target_score = float(target_score)
        self.cached_ref = CachedEchogramRef(ref_wav, strict_quarantine=strict_quarantine)

    def render_candidate(self, out_wav: PathLike) -> Tuple[Path, float]:
        """Render a single note via pms_bench and return (wav_path, render_ms)."""
        if self.pms_bin is None or not self.pms_bin.is_file():
            raise FileNotFoundError(f"pms_bench binary not found: {self.pms_bin}")
        out_p = Path(out_wav).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        ev_script = (
            f"clip {self.instrument} {self.duration_s:.3f} {out_p} {self.seed}\n"
            f"{self.note_on_s:.3f} on {self.midi} {self.velocity}\n"
            f"{self.note_off_s:.3f} off {self.midi}\n"
        )
        t0 = time.perf_counter()
        with tempfile.NamedTemporaryFile("w", suffix=".events", delete=False) as tf:
            tf.write(ev_script)
            ev_path = Path(tf.name)
        try:
            res = subprocess.run(
                [str(self.pms_bin), str(ev_path)],
                capture_output=True,
                text=True,
                check=False,
            )
            if res.returncode != 0:
                raise RuntimeError(
                    f"pms_bench failed (rc={res.returncode}): {res.stderr.strip() or res.stdout.strip()}"
                )
        finally:
            ev_path.unlink(missing_ok=True)
        render_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return out_p, render_ms

    def evaluate_wav(self, wav_path: PathLike, *, render_ms: float = 0.0) -> LoopDecision:
        """Score an already-rendered candidate WAV against the cached reference."""
        t0 = time.perf_counter()
        synth_metrics, vs = self.cached_ref.score_candidate_with_metrics(wav_path)
        eval_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        score = float(vs["score"])
        delta = round(score - float(self.baseline_score), 2) if self.baseline_score is not None else 0.0
        gate = classify_gate(
            vs,
            baseline_score=self.baseline_score,
            baseline_reasons=self.baseline_reasons,
            target_score=self.target_score,
        )
        return LoopDecision(
            gate=gate,
            score=score,
            delta=delta,
            verdict=str(vs["verdict"]),
            reasons=list(vs["reasons"]),
            eval_ms=eval_ms,
            render_ms=render_ms,
            void_score=vs,
            synth_metrics=synth_metrics,
        )

    def step(self, out_wav: Optional[PathLike] = None) -> LoopDecision:
        """Render candidate via pms_bench and evaluate against cached reference."""
        cleanup = out_wav is None
        if out_wav is None:
            tmp = tempfile.NamedTemporaryFile(prefix="echogram_loop_", suffix=".wav", delete=False)
            tmp.close()
            wav_p = Path(tmp.name)
        else:
            wav_p = Path(out_wav)
        try:
            wav_p, render_ms = self.render_candidate(wav_p)
            return self.evaluate_wav(wav_p, render_ms=render_ms)
        finally:
            if cleanup:
                wav_p.unlink(missing_ok=True)

    def benchmark(self, cand_wav: PathLike, repeats: int = 5) -> Dict[str, Any]:
        """Measure real cached vs uncached speedup and verify numerical equivalence."""
        cp = Path(cand_wav).resolve()
        rp = self.cached_ref.ref_path
        n = max(1, int(repeats))

        # Warm-up + equivalence check
        ref_uncached = void_score(cp, rp)
        ref_cached = self.cached_ref.score_candidate(cp)
        max_diff = _max_numeric_diff(ref_uncached, ref_cached)

        t0 = time.perf_counter()
        for _ in range(n):
            void_score(cp, rp)
        uncached_total_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        for _ in range(n):
            self.cached_ref.score_candidate(cp)
        cached_total_ms = (time.perf_counter() - t1) * 1000.0

        uncached_ms = uncached_total_ms / n
        cached_ms = cached_total_ms / n
        speedup = uncached_ms / max(cached_ms, 1e-6)
        return {
            "repeats": n,
            "uncached_ms": round(uncached_ms, 2),
            "cached_ms": round(cached_ms, 2),
            "speedup": round(speedup, 2),
            "max_abs_diff": max_diff,
            "ref_init_ms": self.cached_ref.init_ms,
        }

    def format_summary(self, dec: LoopDecision) -> str:
        """Format a compact one-block KEEP/KILL/REPAIR report."""
        s_ih = dec.synth_metrics.get("e_ih", {})
        r_ih = self.cached_ref.ref_metrics.get("e_ih", {})
        vs = dec.void_score
        delta_s = f"{dec.delta:+.2f}" if self.baseline_score is not None else "n/a"
        reasons_s = ",".join(dec.reasons) if dec.reasons else "none"
        return (
            f"[{dec.gate}] {self.instrument} (midi={self.midi}) "
            f"score={dec.score:.2f}/100 (delta={delta_s}) verdict={dec.verdict} reasons=[{reasons_s}]\n"
            f"  E_ih: share={s_ih.get('void_share_db')} dB (ref {r_ih.get('void_share_db')}) | "
            f"tilt={s_ih.get('void_tilt_db_per_oct')} vs {r_ih.get('void_tilt_db_per_oct')} dB/oct | "
            f"flat={s_ih.get('void_flatness_1_12k')} vs {r_ih.get('void_flatness_1_12k')} | "
            f"ent={s_ih.get('void_entropy_norm')} vs {r_ih.get('void_entropy_norm')}\n"
            f"  E_res: mae={vs.get('e_res_ref_mae_db')} dB (ref_oof={vs.get('ref_oof_mae_db')}) | "
            f"penalties={vs.get('penalties')}\n"
            f"  timing: ref_init={self.cached_ref.init_ms:.1f}ms render={dec.render_ms:.1f}ms eval={dec.eval_ms:.1f}ms"
        )


def _max_numeric_diff(a: Any, b: Any) -> float:
    """Recursively compute max absolute numeric difference between two dicts/lists."""
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return abs(float(a) - float(b))
    if isinstance(a, dict) and isinstance(b, dict):
        keys = set(a.keys()) & set(b.keys())
        return max((_max_numeric_diff(a[k], b[k]) for k in keys), default=0.0)
    if isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        return max((_max_numeric_diff(x, y) for x, y in zip(a, b)), default=0.0)
    return 0.0


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python3 -m tools.jepa_opt.echogram_loop",
        description="Rapid cached ECHOGRAM render -> score -> KEEP/KILL/REPAIR iteration loop.",
    )
    p.add_argument("--instrument", required=True, help="PMS instrument id (e.g. classical_guitar)")
    p.add_argument("--ref", required=True, type=Path, help="Reference WAV path")
    p.add_argument("--midi", required=True, type=int, help="MIDI note number")
    p.add_argument("--pms-bin", required=False, type=Path, default=None, help="Path to pms_bench binary")
    p.add_argument("--cand-wav", type=Path, default=None, help="Evaluate existing candidate WAV instead of rendering")
    p.add_argument("--out-wav", type=Path, default=None, help="Optional path to save rendered WAV")
    p.add_argument("--duration", type=float, default=2.2, help="Render duration in seconds")
    p.add_argument("--velocity", type=int, default=100, help="MIDI note-on velocity")
    p.add_argument("--seed", type=int, default=42, help="Deterministic RNG seed")
    p.add_argument("--baseline-score", type=float, default=None, help="Baseline void_score for delta/gate")
    p.add_argument("--bench", action="store_true", help="Benchmark cached vs uncached void_score speedup")
    p.add_argument("--repeats", type=int, default=5, help="Benchmark repetitions (default: 5)")
    p.add_argument("--json", action="store_true", help="Emit JSON output")
    return p


def main(argv: Optional[List[str]] = None) -> int:
    args = build_arg_parser().parse_args(argv)
    loop = RapidEchogramLoop(
        instrument=args.instrument,
        ref_wav=args.ref,
        midi=args.midi,
        pms_bin=args.pms_bin,
        duration_s=args.duration,
        velocity=args.velocity,
        seed=args.seed,
        baseline_score=args.baseline_score,
    )

    tmp_wav: Optional[Path] = None
    bench_res: Optional[Dict[str, Any]] = None
    try:
        if args.cand_wav is not None:
            cand_p = args.cand_wav.resolve()
            dec = loop.evaluate_wav(cand_p)
        else:
            if args.out_wav is not None:
                cand_p = args.out_wav.resolve()
            else:
                tf = tempfile.NamedTemporaryFile(prefix="s5_loop_", suffix=".wav", delete=False)
                tf.close()
                cand_p = Path(tf.name)
                tmp_wav = cand_p
            cand_p, render_ms = loop.render_candidate(cand_p)
            dec = loop.evaluate_wav(cand_p, render_ms=render_ms)

        if args.bench:
            bench_res = loop.benchmark(cand_p, repeats=args.repeats)
    finally:
        if tmp_wav is not None:
            tmp_wav.unlink(missing_ok=True)

    if args.json:
        payload: Dict[str, Any] = {
            "gate": dec.gate,
            "score": dec.score,
            "delta": dec.delta,
            "verdict": dec.verdict,
            "reasons": dec.reasons,
            "ref_quarantine": loop.cached_ref.quarantine,
            "void_score": dec.void_score,
            "render_ms": dec.render_ms,
            "eval_ms": dec.eval_ms,
        }
        if bench_res is not None:
            payload["bench"] = bench_res
        print(json.dumps(payload, indent=2))
    else:
        print(f"REF quarantine: {loop.cached_ref.ref_verdict} reasons={loop.cached_ref.ref_reasons} (init {loop.cached_ref.init_ms:.1f}ms)")
        print(loop.format_summary(dec))
        if bench_res is not None:
            print(
                f"BENCH ({bench_res['repeats']}x): uncached={bench_res['uncached_ms']:.1f}ms "
                f"cached={bench_res['cached_ms']:.1f}ms speedup={bench_res['speedup']:.2f}x "
                f"max_diff={bench_res['max_abs_diff']:.2e}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
