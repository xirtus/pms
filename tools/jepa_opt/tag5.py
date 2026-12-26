"""Tag5: 5-Axis Orthogonal Acoustic Stem Tagger for PMS & VOX Calibration.

Prevents JEPA predictors, SysID deconvolvers, and inverse renderers from
hallucinating room reverb, backing-band bleed, or splice pops into pure
physical instrument models by tagging every stem across 5 orthogonal axes:

  1. instrument_family  : brass | reed | bowed_string | plucked | vocal | unknown
  2. articulation_state : sustain | staccato | legato_phrase | onset_transient | silence
  3. intensity_band     : pp | mp | mf | ff
  4. pitch_register     : low | mid | high | unpitched
  5. dry_room_state     : dry_anechoic | close_mic_room | wet_reverberant | mixed_bleed | quarantined

Integrates directly with `tools/jepa_opt/echogram.py` (`quarantine_check` +
4-channel negative-space stats) and strictly forbids synthetic
`ref/vocal_synth/wavs/` references.

Usage:
    uv run --with numpy --with scipy python3 -m tools.jepa_opt.tag5 scan <wav_or_dir>... --out-json <path>
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

from tools.ref_names import neutral

from .echogram import analyze_echogram, load_wav_mono, quarantine_check

FORBIDDEN_VOX_SEGMENT = "ref/vocal_synth/wavs"


@dataclass(frozen=True)
class Tag5Record:
    path: str
    duration_s: float
    sample_rate: int
    channels: int
    f0_median_hz: float
    rms_dbfs: float
    peak_dbfs: float
    # 5 orthogonal axes
    instrument_family: str
    articulation_state: str
    intensity_band: str
    pitch_register: str
    dry_room_state: str
    # Gate / suitability
    quarantine_verdict: str
    quarantine_reasons: List[str]
    dry_calibration_ready: bool
    void_tilt_db_per_oct: float
    void_flatness_1_12k: float
    quiet_tail_db: float
    catch_breath_events: int

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _infer_family(path: Path, f0_hz: float, tilt: float, dur_s: float) -> str:
    low = str(path).lower().replace("\\", "/")
    if "ursula/studio/" in low or "note_refb_" in neutral(low) or "vocal" in low:
        return "vocal"
    if any(k in low for k in ("flugel", "trumpet", "trombone", "horn", "tuba", "cornet", "brass")):
        return "brass"
    if any(k in low for k in ("sax", "clarinet", "oboe", "bassoon", "reed")):
        return "reed"
    if any(k in low for k in ("violin", "viola", "cello", "double_bass", "bowed")):
        return "bowed_string"
    if any(k in low for k in ("guitar", "harp", "banjo", "mandolin", "koto", "sitar", "plucked")):
        return "plucked"
    # Acoustic fallback when filename is uninformative
    if f0_hz <= 0.0:
        return "unknown"
    if tilt > -5.8:
        return "reed"
    if dur_s < 1.2:
        return "plucked"
    return "brass"


def _infer_articulation(x: np.ndarray, sr: int, dur_s: float, f0_std_cents: float) -> str:
    if len(x) == 0:
        return "silence"
    rms = float(np.sqrt(np.mean(x * x)))
    if rms < 1e-4:
        return "silence"
    if dur_s < 0.65:
        return "staccato"
    # Frame RMS envelope (20 ms hop)
    hop = max(1, int(0.020 * sr))
    n_f = len(x) // hop
    if n_f >= 4:
        frames = x[: n_f * hop].reshape(n_f, hop)
        env = np.sqrt(np.mean(frames * frames, axis=1) + 1e-18)
        pk = float(np.max(env))
        # Onset/transient dominance if energy drops sharply after attack
        late = float(np.mean(env[int(0.6 * n_f) :]))
        if pk > 0 and late / pk < 0.14 and dur_s <= 5.5:
            return "onset_transient"
    if f0_std_cents >= 120.0 or dur_s >= 6.0:
        return "legato_phrase"
    return "sustain"


def _infer_intensity(rms_dbfs: float) -> str:
    if rms_dbfs >= -18.0:
        return "ff"
    if rms_dbfs >= -27.0:
        return "mf"
    if rms_dbfs >= -36.0:
        return "mp"
    return "pp"


def _infer_register(f0_hz: float) -> str:
    if f0_hz <= 0.0:
        return "unpitched"
    if f0_hz < 185.0:
        return "low"
    if f0_hz < 440.0:
        return "mid"
    return "high"


def _infer_dry_room_state(
    path: Path,
    eg: Dict[str, Any],
    q: Dict[str, Any],
) -> str:
    if q.get("verdict") == "QUARANTINE":
        return "quarantined"
    low = str(path).lower().replace("\\", "/")
    if "feels_so_good" in low or "mix" in low:
        return "mixed_bleed"
    e_gap = eg.get("e_gap", {})
    quiet_med = float(e_gap.get("quiet_non_dead_med_dbfs", -80.0))
    dead_frac = float(e_gap.get("dead_black_frac_m80db", 0.0))
    # Dry anechoic stems drop cleanly toward silence between phrases
    if dead_frac >= 0.08 or quiet_med <= -62.0:
        return "dry_anechoic"
    if quiet_med <= -50.0:
        return "close_mic_room"
    return "wet_reverberant"


def tag_wav(wav_path: Path, enforce_refb_only_vox: bool = True) -> Tag5Record:
    """Compute orthogonal 5-axis acoustic tags + ECHOGRAM quarantine gate."""
    p = Path(wav_path).resolve()
    norm = str(p).lower().replace("\\", "/")
    if enforce_refb_only_vox and FORBIDDEN_VOX_SEGMENT in norm:
        raise ValueError(
            f"Forbidden synthetic VOX reference path rejected by Tag5 rule: {p}. "
            "Use real Ref B renders in /Users/xmacbookm5/Projects/ursula/studio/renders/."
        )
    if not p.exists():
        raise FileNotFoundError(f"WAV not found: {p}")

    x, sr, ch, _ = load_wav_mono(p)
    dur_s = len(x) / max(1, sr)
    eg = analyze_echogram(p)
    q = quarantine_check(p)

    f0_med = float(eg.get("f0_median_hz", 0.0))
    f0_p10 = float(eg.get("f0_p10_hz", 0.0))
    f0_p90 = float(eg.get("f0_p90_hz", 0.0))
    f0_std_cents = (
        1200.0 * math.log2(max(f0_p90, 1.0) / max(f0_p10, 1.0))
        if (f0_p10 > 20.0 and f0_p90 > f0_p10)
        else 0.0
    )
    rms_dbfs = float(eg.get("rms_dbfs", -120.0))
    peak_dbfs = float(eg.get("peak_dbfs", -120.0))
    e_ih = eg.get("e_ih", {})
    e_gap = eg.get("e_gap", {})

    tilt = float(e_ih.get("void_tilt_db_per_oct", 0.0))
    flat = float(e_ih.get("void_flatness_1_12k", 0.0))
    quiet_tail = float(e_gap.get("quiet_non_dead_med_dbfs", -120.0))
    breaths = int(e_gap.get("catch_breath_events", 0))

    family = _infer_family(p, f0_med, tilt, dur_s)
    artic = _infer_articulation(x, sr, dur_s, f0_std_cents)
    intensity = _infer_intensity(rms_dbfs)
    register = _infer_register(f0_med)
    room_state = _infer_dry_room_state(p, eg, q)
    q_verdict = str(q.get("verdict", "CLEAN"))
    q_reasons = list(q.get("reasons", []))
    dry_ready = q_verdict == "CLEAN" and room_state in ("dry_anechoic", "close_mic_room")

    return Tag5Record(
        path=str(p),
        duration_s=round(dur_s, 3),
        sample_rate=int(sr),
        channels=int(ch),
        f0_median_hz=round(f0_med, 2),
        rms_dbfs=round(rms_dbfs, 2),
        peak_dbfs=round(peak_dbfs, 2),
        instrument_family=family,
        articulation_state=artic,
        intensity_band=intensity,
        pitch_register=register,
        dry_room_state=room_state,
        quarantine_verdict=q_verdict,
        quarantine_reasons=q_reasons,
        dry_calibration_ready=dry_ready,
        void_tilt_db_per_oct=round(tilt, 2),
        void_flatness_1_12k=round(flat, 4),
        quiet_tail_db=round(quiet_tail, 2),
        catch_breath_events=breaths,
    )


def build_manifest(wav_paths: Sequence[Path], out_json: Optional[Path] = None) -> Dict[str, Any]:
    records = [tag_wav(p).to_dict() for p in wav_paths]
    by_family: Dict[str, int] = {}
    by_room: Dict[str, int] = {}
    dry_ready = 0
    for r in records:
        by_family[r["instrument_family"]] = by_family.get(r["instrument_family"], 0) + 1
        by_room[r["dry_room_state"]] = by_room.get(r["dry_room_state"], 0) + 1
        if r["dry_calibration_ready"]:
            dry_ready += 1

    manifest: Dict[str, Any] = {
        "schema": "pms.tag5_manifest/1.0",
        "axes": [
            "instrument_family",
            "articulation_state",
            "intensity_band",
            "pitch_register",
            "dry_room_state",
        ],
        "n_stems": len(records),
        "n_dry_calibration_ready": dry_ready,
        "by_family": by_family,
        "by_dry_room_state": by_room,
        "records": records,
    }
    if out_json is not None:
        out_json = Path(out_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(neutral(json.dumps(manifest, indent=2)) + "\n", encoding="utf-8")
    return manifest


def _collect_wavs(inputs: Sequence[str]) -> List[Path]:
    found: List[Path] = []
    for raw in inputs:
        p = Path(raw)
        if p.is_dir():
            found.extend(sorted(p.rglob("*.wav")))
        elif p.exists():
            found.append(p)
    return found


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Tag5 5-Axis Orthogonal Acoustic Stem Tagger")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_scan = sub.add_parser("scan", help="Tag WAV files or directories across all 5 orthogonal axes.")
    p_scan.add_argument("inputs", nargs="+", help="WAV file paths or directories.")
    p_scan.add_argument("--out-json", default=None, help="Output manifest JSON path.")
    args = parser.parse_args(argv)

    wavs = _collect_wavs(args.inputs)
    if not wavs:
        print("No WAV files found.", file=sys.stderr)
        return 1
    manifest = build_manifest(wavs, Path(args.out_json) if args.out_json else None)
    print(
        f"[tag5] stems={manifest['n_stems']} dry_ready={manifest['n_dry_calibration_ready']} "
        f"families={manifest['by_family']} rooms={manifest['by_dry_room_state']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
