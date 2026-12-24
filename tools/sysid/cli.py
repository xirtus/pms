"""M5: Unified Acoustic SysID CLI (`python3 -m tools.sysid.cli <cmd>`).

Subcommands:
  cello-deconv   M1 multi-pitch body resonator deconvolution
  brass-exciter  M2a brass phase & lip-closure exciter inversion
  reed-residual  M2b+M4 reed skewness & cycle-synchronous residual inversion
  vocal-kl       M3 Kelly-Lochbaum vocal-tract area-function & formant inversion
  summary        Aggregate all `out/sysid_wave1/*/report.json` into a crisp table
"""
from __future__ import annotations

import argparse
import importlib
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .kl_vocal_sysid import run_vocal_kl_cli

REPO_ROOT = Path(__file__).resolve().parents[2]


def _delegate_module(module_name: str, argv: List[str]) -> int:
    """Dynamically dispatch to a sibling SysID slice module if present."""
    try:
        mod = importlib.import_module(module_name)
    except ImportError as exc:
        print(f"[sysid] Module '{module_name}' is not available yet: {exc}", file=sys.stderr)
        return 2

    for entry in ("main", "cli_main", "run_cli"):
        fn = getattr(mod, entry, None)
        if callable(fn):
            try:
                rc = fn(argv)
            except TypeError:
                rc = fn()
            return int(rc) if isinstance(rc, int) else 0

    print(
        f"[sysid] Module '{module_name}' loaded, but exposes no main(argv)/cli_main() entrypoint.",
        file=sys.stderr,
    )
    return 1


def _cmd_vocal_kl(args: argparse.Namespace) -> int:
    voices = ["opera_diva", "soprano_pop"] if args.voice == "all" else [args.voice]
    results: Dict[str, Any] = {}
    for v in voices:
        out_json = args.out_json if len(voices) == 1 else None
        payload = run_vocal_kl_cli(
            ref_wav=args.ref_wav if len(voices) == 1 else None,
            voice=v,
            order=args.order,
            out_json=out_json,
        )
        results[v] = payload
        kl = payload["kl_tract"]
        meta = payload["meta"]
        print(
            f"[vocal-kl] {v:12s} | order={kl['order']} | Rd={kl['estimated_rd']:.3f} | "
            f"F1..F5={kl['formants_hz']} Hz | k1..k4={kl['reflection_k'][:4]} | "
            f"f0={meta['glottal']['f0_hz']:.1f} Hz"
        )
    if args.json:
        print(json.dumps(results if len(voices) > 1 else results[voices[0]], indent=2))
    return 0


def _collect_reports(out_dir: Path) -> List[Dict[str, Any]]:
    """Collect SysIdReport JSON files from out/sysid_wave1/*/report.json."""
    if not out_dir.is_dir():
        return []
    reports: List[Dict[str, Any]] = []
    for path in sorted(out_dir.glob("*/report.json")):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception as exc:
            print(f"[summary] Warning: failed to parse {path}: {exc}", file=sys.stderr)
            continue
        if isinstance(data, dict):
            data.setdefault("_path", str(path))
            reports.append(data)
        elif isinstance(data, list):
            for item in data:
                if isinstance(item, dict):
                    item.setdefault("_path", str(path))
                    reports.append(item)
    return reports


def _cmd_summary(args: argparse.Namespace) -> int:
    out_dir = Path(args.out_dir)
    if not out_dir.is_absolute():
        out_dir = REPO_ROOT / out_dir
    reports = _collect_reports(out_dir)

    if args.json:
        print(json.dumps(reports, indent=2))
        return 0

    if not reports:
        print(f"[summary] No report.json files found under {out_dir}")
        return 0

    header = (
        f"{'Slice':<6} {'Family':<10} {'Instrument':<16} {'Verdict':<7} "
        f"{'JEPA (B->A)':<17} {'Mel dB (B->A)':<17} {'Phase (B->A)':<15} "
        f"{'Skew (B->A)':<14} {'Crk':>3} {'Gate':>4}"
    )
    sep = "-" * len(header)
    print(header)
    print(sep)
    for r in reports:
        slice_id = str(r.get("slice_id", "?"))
        family = str(r.get("family", "?"))
        inst = str(r.get("instrument", "?"))
        verdict = str(r.get("verdict", "?"))
        jb = float(r.get("jepa_before", 0.0))
        ja = float(r.get("jepa_after", 0.0))
        mb = float(r.get("mel_before_db", 0.0))
        ma = float(r.get("mel_after_db", 0.0))
        pb = float(r.get("phase_before", 0.0))
        pa = float(r.get("phase_after", 0.0))
        sb = float(r.get("skew_before", 0.0))
        sa = float(r.get("skew_after", 0.0))
        crk = int(r.get("crackles", 0))
        gate = int(r.get("gate_issues", 0))
        print(
            f"{slice_id:<6} {family:<10} {inst:<16} {verdict:<7} "
            f"{jb:6.2f} -> {ja:6.2f}  {mb:6.2f} -> {ma:6.2f}  "
            f"{pb:5.3f} -> {pa:5.3f}  {sb:5.2f} -> {sa:5.2f}  "
            f"{crk:3d} {gate:4d}"
        )
    print(sep)
    keeps = sum(1 for r in reports if str(r.get("verdict", "")).upper() == "KEEP")
    print(f"Total slices: {len(reports)} | KEEP: {keeps} | KILL: {len(reports) - keeps}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m tools.sysid.cli",
        description="Unified Acoustic SysID Reverse-Engineering CLI (M1-M5).",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_cello = sub.add_parser("cello-deconv", help="M1 multi-pitch body resonator deconvolution")
    p_cello.add_argument("extra", nargs=argparse.REMAINDER)

    p_brass = sub.add_parser("brass-exciter", help="M2a brass phase & lip-closure inversion")
    p_brass.add_argument("extra", nargs=argparse.REMAINDER)

    p_reed = sub.add_parser("reed-residual", help="M2b+M4 reed skewness & residual inversion")
    p_reed.add_argument("extra", nargs=argparse.REMAINDER)

    p_vocal = sub.add_parser("vocal-kl", help="M3 Kelly-Lochbaum vocal-tract & formant inversion")
    p_vocal.add_argument(
        "--voice",
        default="all",
        choices=["all", "opera_diva", "soprano_pop"],
        help="Target voice preset (default: all)",
    )
    p_vocal.add_argument("--ref-wav", default=None, help="Override reference WAV path")
    p_vocal.add_argument("--order", type=int, default=16, help="Burg LPC order (default: 16)")
    p_vocal.add_argument("--out-json", default=None, help="Optional output JSON path")
    p_vocal.add_argument("--json", action="store_true", help="Print full JSON to stdout")

    p_sum = sub.add_parser("summary", help="Aggregate out/sysid_wave1/*/report.json into a table")
    p_sum.add_argument(
        "--out-dir",
        default="out/sysid_wave1",
        help="Directory containing slice report.json files (default: out/sysid_wave1)",
    )
    p_sum.add_argument("--json", action="store_true", help="Emit aggregated JSON instead of table")

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "cello-deconv":
        return _delegate_module("tools.sysid.resonator_deconv", list(args.extra))
    if args.cmd == "brass-exciter":
        return _delegate_module("tools.sysid.brass_exciter_sysid", list(args.extra))
    if args.cmd == "reed-residual":
        return _delegate_module("tools.sysid.reed_residual_sysid", list(args.extra))
    if args.cmd == "vocal-kl":
        return _cmd_vocal_kl(args)
    if args.cmd == "summary":
        return _cmd_summary(args)
    parser.error(f"Unknown command: {args.cmd}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
