"""Unified PMS + VOX rendering adapter for Soma-Audio-JEPA.

Supports:
1. Native Rust `pms_bench` instruments & vocal voices (`soprano_pop`, `alto_soul`,
   `tenor_rock`, `opera_diva`, `choir_ensemble`, `chimera_vocal`, plus all PMS
   catalog instruments).
2. `moan_vox` (`singer.wasm` + `banks/*.bank` + `banks/*.motion`) via
   `tools/moan_vox_custom_bench.mjs` when external site assets exist on disk.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Sequence, Tuple, Union

import numpy as np
from scipy.io import wavfile

FS = 48_000
REPO_ROOT = Path(__file__).resolve().parents[2]

# Exact native vocal catalog entries from src/suite.rs
NATIVE_VOCAL_CATALOG: Tuple[Dict[str, Any], ...] = (
    {"id": "soprano_pop", "name": "Soprano Pop Vocal", "family": "vocals", "range": (55, 88)},
    {"id": "alto_soul", "name": "Alto Soul Vocal", "family": "vocals", "range": (50, 81)},
    {"id": "tenor_rock", "name": "Tenor Rock Vocal", "family": "vocals", "range": (45, 76)},
    {"id": "opera_diva", "name": "Opera Diva Vocal", "family": "vocals", "range": (57, 91)},
    {"id": "choir_ensemble", "name": "Choir Ensemble", "family": "vocals", "range": (40, 84)},
    {"id": "chimera_vocal", "name": "Chimera V2 Vocal Synth", "family": "vocals", "range": (36, 91)},
)

NATIVE_VOCAL_IDS: Tuple[str, ...] = tuple(v["id"] for v in NATIVE_VOCAL_CATALOG)

VOCAL_ALIASES: Dict[str, str] = {
    "soprano": "soprano_pop",
    "alto": "alto_soul",
    "tenor": "tenor_rock",
    "opera": "opera_diva",
    "diva": "opera_diva",
    "choir": "choir_ensemble",
    "chimera": "chimera_vocal",
    "bass": "chimera_vocal",
}


class MoanVoxAssetsMissingError(FileNotFoundError):
    """Raised when `moan_vox` external assets (`singer.wasm`, `banks/`, etc.) are not found."""


@dataclass(frozen=True)
class MoanVoxStatus:
    available: bool
    bench_script: str
    site_dir: Optional[str]
    project_dir: Optional[str]
    voices: Tuple[str, ...]
    reason: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "available": self.available,
            "bench_script": self.bench_script,
            "site_dir": self.site_dir,
            "project_dir": self.project_dir,
            "voices": list(self.voices),
            "reason": self.reason,
        }


def _release_bin_dir() -> Path:
    target_dir = os.environ.get("CARGO_TARGET_DIR")
    if target_dir:
        cand = Path(target_dir) / "release"
        if cand.exists():
            return cand
    return REPO_ROOT / "target" / "release"


def pms_bench_bin() -> Path:
    return _release_bin_dir() / "pms_bench"


def pms_edu_bin() -> Path:
    return _release_bin_dir() / "pms-edu"


def resolve_vocal_id(voice: str) -> Optional[str]:
    """Resolve a canonical native vocal ID or friendly alias."""
    key = voice.strip().lower()
    if key in NATIVE_VOCAL_IDS:
        return key
    return VOCAL_ALIASES.get(key)


def discover_pms_catalog(family: Optional[str] = None) -> List[Dict[str, Any]]:
    """Discover instruments from `pms-edu list`, falling back to `src/suite.rs`."""
    entries: List[Dict[str, Any]] = []
    edu = pms_edu_bin()
    if edu.is_file() and os.access(edu, os.X_OK):
        try:
            proc = subprocess.run(
                [str(edu), "list"],
                capture_output=True,
                text=True,
                check=True,
                timeout=15,
            )
            line_re = re.compile(
                r"^\s*\d+\s+(\S+)\s+(.+?)\s+(\S+)\s+MIDI\s+(\d+)-(\d+)\s*$"
            )
            for line in proc.stdout.splitlines():
                m = line_re.match(line)
                if m:
                    entries.append(
                        {
                            "id": m.group(1),
                            "name": m.group(2).strip(),
                            "family": m.group(3),
                            "range": (int(m.group(4)), int(m.group(5))),
                        }
                    )
        except Exception:
            entries = []

    if not entries:
        suite_rs = REPO_ROOT / "src" / "suite.rs"
        if suite_rs.is_file():
            pat = re.compile(
                r'd\("([^"]+)",\s*"([^"]+)",\s*"([^"]+)",\s*(\d+),\s*(\d+),'
            )
            for m in pat.finditer(suite_rs.read_text(encoding="utf-8")):
                entries.append(
                    {
                        "id": m.group(1),
                        "name": m.group(2),
                        "family": m.group(3),
                        "range": (int(m.group(4)), int(m.group(5))),
                    }
                )

    if not entries:
        entries = [dict(v) for v in NATIVE_VOCAL_CATALOG]

    if family is not None:
        fam = family.strip().lower()
        entries = [e for e in entries if e["family"].lower() == fam]
    return entries


def list_vocal_voices() -> List[Dict[str, Any]]:
    """Return all native Rust `pms_bench` vocal voices."""
    voices = discover_pms_catalog(family="vocals")
    return voices if voices else [dict(v) for v in NATIVE_VOCAL_CATALOG]


def list_controls(instrument_id: str) -> Dict[str, float]:
    """Query default control values for a PMS/vocal instrument via `pms-edu controls`."""
    canonical = resolve_vocal_id(instrument_id) or instrument_id
    edu = pms_edu_bin()
    if not (edu.is_file() and os.access(edu, os.X_OK)):
        return {}
    try:
        proc = subprocess.run(
            [str(edu), "controls", canonical],
            capture_output=True,
            text=True,
            check=True,
            timeout=15,
        )
    except Exception:
        return {}

    controls: Dict[str, float] = {}
    for line in proc.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 5:
            try:
                controls[parts[2]] = float(parts[4])
            except ValueError:
                continue
    return controls


def detect_moan_vox(
    site_dir: Optional[Union[str, Path]] = None,
    project_dir: Optional[Union[str, Path]] = None,
) -> MoanVoxStatus:
    """Detect whether external `moan_vox` assets (`singer.wasm`, `banks/`, etc.) exist on disk."""
    bench_script = REPO_ROOT / "tools" / "moan_vox_custom_bench.mjs"
    site_candidates: List[Path] = []
    if site_dir:
        site_candidates.append(Path(site_dir))
    if os.environ.get("MOAN_VOX_SITE_DIR"):
        site_candidates.append(Path(os.environ["MOAN_VOX_SITE_DIR"]))
    # Check common sibling workspace locations without assuming they exist
    for rel in (
        REPO_ROOT / "assets" / "moan_vox_site",
        REPO_ROOT.parent / "Moan" / "site",
        REPO_ROOT.parent / "Moan" / "vox_site",
    ):
        site_candidates.append(rel)

    resolved_site: Optional[Path] = None
    for cand in site_candidates:
        if (cand / "singer.wasm").is_file() and (cand / "banks").is_dir():
            resolved_site = cand
            break

    proj_candidates: List[Path] = []
    if project_dir:
        proj_candidates.append(Path(project_dir))
    if os.environ.get("MOAN_VOX_PROJECT_DIR"):
        proj_candidates.append(Path(os.environ["MOAN_VOX_PROJECT_DIR"]))
    if resolved_site is not None:
        proj_candidates.append(resolved_site)
        proj_candidates.append(resolved_site.parent)

    resolved_proj: Optional[Path] = None
    for cand in proj_candidates:
        if (cand / "phrasing.js").is_file() and (cand / "lyrics.js").is_file():
            resolved_proj = cand
            break

    if not bench_script.is_file():
        return MoanVoxStatus(
            available=False,
            bench_script=str(bench_script),
            site_dir=str(resolved_site) if resolved_site else None,
            project_dir=str(resolved_proj) if resolved_proj else None,
            voices=(),
            reason=f"Bench wrapper not found at {bench_script}.",
        )

    if resolved_site is None:
        return MoanVoxStatus(
            available=False,
            bench_script=str(bench_script),
            site_dir=None,
            project_dir=str(resolved_proj) if resolved_proj else None,
            voices=(),
            reason=(
                "External moan_vox site assets (singer.wasm + banks/) were not found. "
                "Pass site_dir=... or set MOAN_VOX_SITE_DIR, or use native Rust vocal IDs: "
                + ", ".join(NATIVE_VOCAL_IDS)
            ),
        )

    voices: List[str] = []
    scores_path = resolved_site / "scores.json"
    if scores_path.is_file():
        try:
            data = json.loads(scores_path.read_text(encoding="utf-8"))
            voices = [str(v) for v in data.get("voices", [])]
        except Exception:
            voices = []
    if not voices:
        voices = sorted(p.stem for p in (resolved_site / "banks").glob("*.bank"))

    if resolved_proj is None:
        return MoanVoxStatus(
            available=False,
            bench_script=str(bench_script),
            site_dir=str(resolved_site),
            project_dir=None,
            voices=tuple(voices),
            reason=(
                f"Found singer.wasm at {resolved_site}, but phrasing.js/lyrics.js project_dir "
                "was not found. Pass project_dir=... or set MOAN_VOX_PROJECT_DIR."
            ),
        )

    return MoanVoxStatus(
        available=True,
        bench_script=str(bench_script),
        site_dir=str(resolved_site),
        project_dir=str(resolved_proj),
        voices=tuple(voices),
        reason="ok",
    )


def _parse_events_source(
    events_or_params: Union[str, Path, Sequence[str], Mapping[str, Any]],
) -> Tuple[List[str], Optional[float], Dict[str, float]]:
    """Normalize event file path, list of event lines, or param dict into (lines, duration_s, controls)."""
    duration_s: Optional[float] = None
    extra_controls: Dict[str, float] = {}

    if isinstance(events_or_params, (str, Path)):
        p = Path(events_or_params)
        if not p.is_file():
            raise FileNotFoundError(f"Events file not found: {p}")
        raw_lines = p.read_text(encoding="utf-8").splitlines()
    elif isinstance(events_or_params, Mapping):
        if "duration_s" in events_or_params and events_or_params["duration_s"] is not None:
            duration_s = float(events_or_params["duration_s"])
        if isinstance(events_or_params.get("controls"), Mapping):
            extra_controls = {
                str(k): float(v) for k, v in events_or_params["controls"].items()
            }
        if "events" in events_or_params and events_or_params["events"] is not None:
            raw_lines = [str(line) for line in events_or_params["events"]]
        else:
            note = int(events_or_params.get("note", 64))
            vel = int(events_or_params.get("velocity", 100))
            expr = int(events_or_params.get("expression", 96))
            note_start = float(events_or_params.get("note_start_s", 0.05))
            note_dur = float(events_or_params.get("note_duration_s", 1.1))
            raw_lines = [
                f"0.000 cc 11 {expr}",
                f"{note_start:.4f} on {note} {vel}",
                f"{note_start + note_dur:.4f} off {note}",
            ]
    else:
        raw_lines = [str(line) for line in events_or_params]

    event_lines: List[str] = []
    for line in raw_lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        parts = stripped.split()
        if parts[0] == "clip":
            if len(parts) >= 3 and duration_s is None:
                try:
                    duration_s = float(parts[2])
                except ValueError:
                    pass
            continue
        event_lines.append(stripped)

    return event_lines, duration_s, extra_controls


def _merge_controls(event_lines: List[str], controls: Mapping[str, float]) -> List[str]:
    """Inject or override t=0 `set <control> <val>` lines cleanly."""
    if not controls:
        return list(event_lines)
    override_keys = set(controls.keys())
    filtered: List[str] = []
    for line in event_lines:
        parts = line.split()
        if len(parts) >= 4 and parts[1] == "set" and parts[2] in override_keys:
            try:
                if float(parts[0]) <= 1e-6:
                    continue
            except ValueError:
                pass
        filtered.append(line)
    prefix = [f"0.000 set {k} {float(np.clip(v, 0.0, 1.0)):.6f}" for k, v in controls.items()]
    return prefix + filtered


def _infer_duration(event_lines: Sequence[str], default_tail_s: float = 0.65) -> float:
    max_t = 0.0
    for line in event_lines:
        parts = line.split()
        if parts:
            try:
                max_t = max(max_t, float(parts[0]))
            except ValueError:
                pass
    return max(1.2, max_t + default_tail_s)


def render_pms_bench(
    instrument_id: str,
    events_or_params: Union[str, Path, Sequence[str], Mapping[str, Any]],
    out_wav: Union[str, Path],
    seed: int = 2026,
    duration_s: Optional[float] = None,
    controls: Optional[Mapping[str, float]] = None,
) -> Path:
    """Render any PMS instrument or native vocal voice via `target/release/pms_bench`."""
    bench = pms_bench_bin()
    if not (bench.is_file() and os.access(bench, os.X_OK)):
        raise FileNotFoundError(
            f"pms_bench binary not found at {bench}. Build it with `cargo build --release --bin pms_bench`."
        )

    out_path = Path(out_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    event_lines, parsed_dur, param_controls = _parse_events_source(events_or_params)
    merged_controls = dict(param_controls)
    if controls:
        merged_controls.update({str(k): float(v) for k, v in controls.items()})
    final_events = _merge_controls(event_lines, merged_controls)

    dur = duration_s if duration_s is not None else (parsed_dur if parsed_dur is not None else _infer_duration(final_events))
    script = "\n".join([f"clip {instrument_id} {dur:.4f} {out_path} {int(seed)}", *final_events]) + "\n"

    proc = subprocess.run(
        [str(bench)],
        input=script,
        text=True,
        capture_output=True,
        timeout=120,
    )
    if proc.returncode != 0:
        raise RuntimeError(
            f"pms_bench failed for instrument '{instrument_id}' (exit {proc.returncode}): "
            f"{proc.stderr.strip() or proc.stdout.strip()}"
        )
    if not out_path.is_file():
        raise RuntimeError(f"pms_bench succeeded but output WAV was not created: {out_path}")
    return out_path


def render_moan_vox(
    voice: str,
    out_wav: Union[str, Path],
    site_dir: Optional[Union[str, Path]] = None,
    project_dir: Optional[Union[str, Path]] = None,
    line_index: int = 0,
) -> Path:
    """Invoke `tools/moan_vox_custom_bench.mjs` when `singer.wasm` + `banks/` exist on disk."""
    status = detect_moan_vox(site_dir=site_dir, project_dir=project_dir)
    if not status.available:
        raise MoanVoxAssetsMissingError(status.reason)

    clean_voice = voice.removeprefix("moan:")
    if status.voices and clean_voice not in status.voices:
        raise ValueError(
            f"Unknown moan_vox voice '{clean_voice}'. Available voices: {', '.join(status.voices)}"
        )

    out_path = Path(out_wav)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="moan_vox_") as tmpdir:
        proc = subprocess.run(
            [
                "node",
                status.bench_script,
                str(status.project_dir),
                str(status.site_dir),
                tmpdir,
                clean_voice,
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            raise RuntimeError(
                f"moan_vox_custom_bench.mjs failed for voice '{clean_voice}': "
                f"{proc.stderr.strip() or proc.stdout.strip()}"
            )
        f32_path = Path(tmpdir) / f"{clean_voice}-{int(line_index)}.f32"
        if not f32_path.is_file():
            candidates = sorted(Path(tmpdir).glob(f"{clean_voice}-*.f32"))
            if not candidates:
                raise RuntimeError(f"moan_vox produced no .f32 output for voice '{clean_voice}'")
            f32_path = candidates[0]
        samples = np.fromfile(f32_path, dtype="<f4")
        wavfile.write(out_path, FS, samples.astype(np.float32))
    return out_path


def render_candidate(
    engine: str,
    instrument_or_voice: str,
    events_or_params: Union[str, Path, Sequence[str], Mapping[str, Any]],
    out_wav: Union[str, Path],
    seed: int = 2026,
    duration_s: Optional[float] = None,
    controls: Optional[Mapping[str, float]] = None,
    site_dir: Optional[Union[str, Path]] = None,
    project_dir: Optional[Union[str, Path]] = None,
) -> Path:
    """Unified render entrypoint for both `engine='pms'` and `engine='vox'`.

    For `engine='vox'`:
    - Native Rust vocal voices (`soprano_pop`, `alto_soul`, `tenor_rock`, `opera_diva`,
      `choir_ensemble`, `chimera_vocal`, plus aliases `soprano`, `alto`, `tenor`, `choir`)
      render directly through `target/release/pms_bench`.
    - `moan:<voice>` (or explicit `site_dir` for a `moan_vox` voice) renders via
      `tools/moan_vox_custom_bench.mjs` if `singer.wasm` + `banks/` exist on disk,
      raising a clear `MoanVoxAssetsMissingError` otherwise.
    """
    eng = engine.strip().lower()
    if eng == "pms":
        return render_pms_bench(
            instrument_id=instrument_or_voice,
            events_or_params=events_or_params,
            out_wav=out_wav,
            seed=seed,
            duration_s=duration_s,
            controls=controls,
        )

    if eng == "vox":
        if instrument_or_voice.startswith("moan:") or (
            site_dir is not None and resolve_vocal_id(instrument_or_voice) is None
        ):
            line_idx = 0
            if isinstance(events_or_params, Mapping):
                line_idx = int(events_or_params.get("line_index", 0))
            return render_moan_vox(
                voice=instrument_or_voice,
                out_wav=out_wav,
                site_dir=site_dir,
                project_dir=project_dir,
                line_index=line_idx,
            )

        native_id = resolve_vocal_id(instrument_or_voice)
        if native_id is not None:
            return render_pms_bench(
                instrument_id=native_id,
                events_or_params=events_or_params,
                out_wav=out_wav,
                seed=seed,
                duration_s=duration_s,
                controls=controls,
            )

        # If not a native voice, check if moan_vox is available; otherwise raise a clear error
        status = detect_moan_vox(site_dir=site_dir, project_dir=project_dir)
        if status.available and instrument_or_voice in status.voices:
            return render_moan_vox(
                voice=instrument_or_voice,
                out_wav=out_wav,
                site_dir=status.site_dir,
                project_dir=status.project_dir,
            )
        raise MoanVoxAssetsMissingError(
            f"Voice '{instrument_or_voice}' is not a native PMS vocal voice "
            f"({', '.join(NATIVE_VOCAL_IDS)}) and moan_vox assets are unavailable: {status.reason}"
        )

    raise ValueError(f"Unsupported engine '{engine}'. Expected 'pms' or 'vox'.")
