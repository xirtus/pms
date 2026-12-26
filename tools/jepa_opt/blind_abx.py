"""Zero-CDN Randomized Blind ABX Listening Test HTML Generator.

Turns any ECHOGRAM atlas JSON (default:
`docs/research/echogram/echogram_all_families_data.json`) into a standalone,
dark-theme interactive Blind ABX Listening Test page
(`docs/abx_blind_test/index.html`) where listeners try to distinguish the real
reference recording from pure-Rust PMS synthesis.

Guarantees:
- Deterministic seeded coin-flip assigns Real vs PMS to Sample A / B (balanced
  so counts differ by at most 1).
- Zero copied WAVs: emits exact relative paths from the output HTML directory
  to the existing WAV files and validates every path exists.
- Zero CDN URLs (`http://`, `https://`): 100% self-contained HTML/CSS/JS.
- Strict Ref B-only VOX rule: rejects any reference to `ref/vocal_synth/wavs/`.

Usage:
    python3 -m tools.jepa_opt.blind_abx \
        --input docs/research/echogram/echogram_all_families_data.json \
        --output docs/abx_blind_test/index.html \
        --seed 2026
"""
from __future__ import annotations

import argparse
import html
import json
import math
import os
import random
import warnings
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from tools.ref_names import real

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_INPUT = REPO_ROOT / "docs" / "research" / "echogram" / "echogram_all_families_data.json"
DEFAULT_OUTPUT = REPO_ROOT / "docs" / "abx_blind_test" / "index.html"
DEFAULT_SEED = 2026
CANONICAL_FAMILIES = ("Brass", "Reeds", "Strings", "Plucked", "VOX")
FORBIDDEN_VOX_SUBSTRING = "ref/vocal_synth/wavs/"


def _normalize_slash(value: str) -> str:
    return value.replace("\\", "/")


def _check_forbidden_vox(raw_path: str, slug: str, field: str) -> None:
    norm = _normalize_slash(raw_path)
    if FORBIDDEN_VOX_SUBSTRING in norm:
        raise ValueError(
            f"Forbidden legacy vocal reference in record '{slug}' ({field}): {raw_path}. "
            f"Strict Ref B-only VOX rule forbids '{FORBIDDEN_VOX_SUBSTRING}'."
        )


def _resolve_relative_wav(raw_path: str, output_dir: Path, slug: str, field: str, check_exists: bool) -> str:
    _check_forbidden_vox(raw_path, slug, field)
    wav_path = Path(real(raw_path)).expanduser().resolve()
    if check_exists and not wav_path.is_file():
        raise FileNotFoundError(
            f"Missing audio file for record '{slug}' ({field}): {wav_path}"
        )
    rel = os.path.relpath(str(wav_path), str(output_dir.resolve()))
    rel_norm = _normalize_slash(rel)
    _check_forbidden_vox(rel_norm, slug, field)
    return rel_norm


def _load_wav_float64(wav_path: Path) -> tuple[int, Any]:
    """Load PCM16/PCM24/PCM32/uint8/float32/float64 WAV as float64 (N, C) in [-1, 1]."""
    import numpy as np
    from scipy.io import wavfile

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", wavfile.WavFileWarning)
        sr, data = wavfile.read(str(wav_path))

    if data.dtype == np.uint8:
        arr = (data.astype(np.float64) - 128.0) / 128.0
    elif data.dtype == np.int16:
        arr = data.astype(np.float64) / 32768.0
    elif data.dtype == np.int32:
        # SciPy loads both PCM24 (left-aligned) and PCM32 as int32 full-scale 2^31.
        arr = data.astype(np.float64) / 2147483648.0
    elif np.issubdtype(data.dtype, np.floating):
        arr = np.nan_to_num(data.astype(np.float64), nan=0.0, posinf=1.0, neginf=-1.0)
    else:
        raise ValueError(f"Unsupported WAV sample dtype {data.dtype} in {wav_path}")

    if arr.ndim == 1:
        arr = arr[:, np.newaxis]
    return int(sr), arr


def _resample_audio(arr: Any, src_sr: int, dst_sr: int) -> Any:
    """Resample (N, C) float64 audio from src_sr to dst_sr using polyphase filtering."""
    if src_sr == dst_sr:
        return arr
    from scipy.signal import resample_poly

    gcd = math.gcd(dst_sr, src_sr)
    up = dst_sr // gcd
    down = src_sr // gcd
    return resample_poly(arr, up, down, axis=0)


def _match_channels(ref: Any, pms: Any) -> tuple[Any, Any]:
    """Preserve stereo when either signal is stereo; otherwise match channel count cleanly."""
    import numpy as np

    ch_r = ref.shape[1]
    ch_p = pms.shape[1]
    if ch_r == ch_p:
        return ref, pms
    if ch_r == 1 and ch_p == 2:
        return np.repeat(ref, 2, axis=1), pms
    if ch_r == 2 and ch_p == 1:
        return ref, np.repeat(pms, 2, axis=1)
    target = min(ch_r, ch_p)
    if target == 1:
        return np.mean(ref, axis=1, keepdims=True), np.mean(pms, axis=1, keepdims=True)
    return ref[:, :target], pms[:, :target]


def _soft_limit_knee(arr: Any, threshold: float = 0.90, ceiling: float = 0.990) -> Any:
    """Smooth tanh soft-limiter above `threshold`, strictly bounded below `ceiling`."""
    import numpy as np

    mag = np.abs(arr)
    over = mag > threshold
    if not np.any(over):
        return arr
    out = arr.copy()
    span = ceiling - threshold
    excess = (mag[over] - threshold) / span
    out[over] = np.sign(arr[over]) * (threshold + span * np.tanh(excess))
    return out


def _rms(arr: Any) -> float:
    import numpy as np

    return float(np.sqrt(np.mean(np.square(arr, dtype=np.float64))))


def _to_pcm16(arr: Any) -> Any:
    """Convert float64 (N, C) in (-1, 1) to clean PCM16 without clipping (>= 0.999)."""
    import numpy as np

    clipped = np.clip(arr, -0.998, 0.998)
    pcm = np.round(clipped * 32767.0).astype(np.int16)
    if pcm.shape[1] == 1:
        return pcm[:, 0]
    return pcm


def normalize_pair_wavs(
    ref_path: Path,
    pms_path: Path,
    out_ref_path: Path,
    out_pms_path: Path,
    fade_ms: float = 20.0,
    max_peak: float = 0.990,
) -> Dict[str, Any]:
    """Duration-trim, cosine-fade, RMS-match (<=0.002 dB), soft-limit, and write PCM16 WAVs."""
    import numpy as np
    from scipy.io import wavfile

    sr_r, ref = _load_wav_float64(ref_path)
    sr_p, pms = _load_wav_float64(pms_path)

    target_sr = sr_r
    if sr_p != target_sr:
        pms = _resample_audio(pms, sr_p, target_sr)

    ref, pms = _match_channels(ref, pms)

    n_shared = min(ref.shape[0], pms.shape[0])
    if n_shared <= 0:
        raise ValueError(f"Empty audio after loading pair: {ref_path}, {pms_path}")
    ref = ref[:n_shared, :].copy()
    pms = pms[:n_shared, :].copy()

    # Smooth 20 ms cosine fade-out on both clips to eliminate trim clicks.
    fade_len = min(n_shared, max(1, int(round((fade_ms / 1000.0) * target_sr))))
    fade = 0.5 * (1.0 + np.cos(np.linspace(0.0, np.pi, fade_len, dtype=np.float64)))
    ref[-fade_len:, :] *= fade[:, np.newaxis]
    pms[-fade_len:, :] *= fade[:, np.newaxis]

    rms_r = _rms(ref)
    rms_p = _rms(pms)
    if rms_r > 1e-12 and rms_p > 1e-12:
        pms = pms * (rms_r / rms_p)
        # Soft-limit PMS only if it hits headroom and is much peakier than Real.
        peak_r = float(np.max(np.abs(ref)))
        peak_p = float(np.max(np.abs(pms)))
        if peak_p > max_peak and peak_p > max(peak_r * 1.25, max_peak):
            for _ in range(8):
                pms = _soft_limit_knee(pms, threshold=0.90, ceiling=max_peak)
                cur_r = _rms(ref)
                cur_p = _rms(pms)
                if cur_p <= 1e-12:
                    break
                gain = cur_r / cur_p
                pms = pms * gain
                if abs(20.0 * math.log10(max(gain, 1e-12))) <= 0.0005 and float(np.max(np.abs(pms))) <= max_peak:
                    break

    # Common headroom attenuation preserves exact RMS ratio while guaranteeing 0 clips >= 0.999.
    peak_both = max(float(np.max(np.abs(ref))), float(np.max(np.abs(pms))))
    if peak_both > max_peak:
        headroom = max_peak / peak_both
        ref = ref * headroom
        pms = pms * headroom

    pcm_r = _to_pcm16(ref)
    pcm_p = _to_pcm16(pms)

    out_ref_path.parent.mkdir(parents=True, exist_ok=True)
    out_pms_path.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(str(out_ref_path), target_sr, pcm_r)
    wavfile.write(str(out_pms_path), target_sr, pcm_p)

    # Measure final written PCM16 levels for diagnostics.
    f_r = pcm_r.astype(np.float64) / 32768.0
    f_p = pcm_p.astype(np.float64) / 32768.0
    final_rms_r = _rms(f_r)
    final_rms_p = _rms(f_p)
    delta_rms_db = (
        20.0 * math.log10(final_rms_p / final_rms_r)
        if final_rms_r > 1e-12 and final_rms_p > 1e-12
        else 0.0
    )
    return {
        "sample_rate": target_sr,
        "n_samples": n_shared,
        "duration_s": n_shared / float(target_sr),
        "delta_rms_db": delta_rms_db,
        "peak_ref": float(np.max(np.abs(f_r))),
        "peak_pms": float(np.max(np.abs(f_p))),
    }


def assign_blind_pairs(
    records: Sequence[Dict[str, Any]],
    output_dir: Path,
    seed: int = DEFAULT_SEED,
    skip_quarantined_refs: bool = False,
    check_paths: bool = True,
    normalize_pairs_dir: Optional[Path] = None,
) -> List[Dict[str, Any]]:
    """Deterministically assign Real vs PMS to Sample A / B for each verified pair."""
    eligible: List[Dict[str, Any]] = []
    for rec in records:
        slug = str(rec.get("slug", "")).strip() or "unknown"
        ref_raw = str(rec.get("ref_wav", "")).strip()
        pms_raw = str(rec.get("pms_wav", "")).strip()
        if not ref_raw or not pms_raw:
            continue
        _check_forbidden_vox(ref_raw, slug, "ref_wav")
        _check_forbidden_vox(pms_raw, slug, "pms_wav")
        if rec.get("ref_quarantined", False) and skip_quarantined_refs:
            continue
        eligible.append(rec)

    rng = random.Random(seed)
    n = len(eligible)
    if n == 0:
        return []

    # Balanced coin-flip: half Real on A, half Real on B (odd item chosen via RNG).
    half = n // 2
    real_is_a_slots: List[bool] = [True] * half + [False] * half
    if n % 2 == 1:
        real_is_a_slots.append(rng.choice([True, False]))
    rng.shuffle(real_is_a_slots)

    # Interleave order deterministically while pairing each record with its slot.
    order = list(range(n))
    rng.shuffle(order)

    norm_dir = Path(normalize_pairs_dir).expanduser().resolve() if normalize_pairs_dir is not None else None
    if norm_dir is not None:
        norm_dir.mkdir(parents=True, exist_ok=True)

    trials: List[Dict[str, Any]] = []
    for display_idx, rec_idx in enumerate(order):
        rec = eligible[rec_idx]
        slug = str(rec.get("slug", f"pair_{rec_idx}"))
        real_is_a = real_is_a_slots[display_idx]

        norm_stats: Optional[Dict[str, Any]] = None
        if norm_dir is not None:
            ref_src = Path(real(rec["ref_wav"])).expanduser().resolve()
            pms_src = Path(str(rec["pms_wav"])).expanduser().resolve()
            if check_paths:
                if not ref_src.is_file():
                    raise FileNotFoundError(f"Missing audio file for record '{slug}' (ref_wav): {ref_src}")
                if not pms_src.is_file():
                    raise FileNotFoundError(f"Missing audio file for record '{slug}' (pms_wav): {pms_src}")

            out_a = norm_dir / f"{slug}_a.wav"
            out_b = norm_dir / f"{slug}_b.wav"
            if real_is_a:
                real_slot, pms_slot = "A", "B"
                out_ref, out_pms = out_a, out_b
            else:
                real_slot, pms_slot = "B", "A"
                out_ref, out_pms = out_b, out_a

            norm_stats = normalize_pair_wavs(ref_src, pms_src, out_ref, out_pms)
            audio_a = _resolve_relative_wav(str(out_a), output_dir, slug, "audio_a", True)
            audio_b = _resolve_relative_wav(str(out_b), output_dir, slug, "audio_b", True)
        else:
            ref_rel = _resolve_relative_wav(str(rec["ref_wav"]), output_dir, slug, "ref_wav", check_paths)
            pms_rel = _resolve_relative_wav(str(rec["pms_wav"]), output_dir, slug, "pms_wav", check_paths)
            if real_is_a:
                real_slot, pms_slot = "A", "B"
                audio_a, audio_b = ref_rel, pms_rel
            else:
                real_slot, pms_slot = "B", "A"
                audio_a, audio_b = pms_rel, ref_rel

        trial: Dict[str, Any] = {
            "index": display_idx,
            "slug": slug,
            "title": str(rec.get("title", slug)),
            "family": str(rec.get("family", "Other")),
            "instrument": str(rec.get("instrument", "")),
            "rust_file": str(rec.get("rust_file", "")),
            "ref_label": str(rec.get("ref_label", "Real Reference")),
            "real_slot": real_slot,
            "pms_slot": pms_slot,
            "audio_a": audio_a,
            "audio_b": audio_b,
            "void_score": rec.get("void_score"),
            "verdict": str(rec.get("verdict", "")),
            "e_res_ref_mae_db": rec.get("e_res_ref_mae_db"),
            "tilt_delta_db_per_oct": rec.get("tilt_delta_db_per_oct"),
            "flatness_delta": rec.get("flatness_delta"),
            "ref_quarantined": bool(rec.get("ref_quarantined", False)),
            "ref_q_reasons": list(rec.get("ref_q_reasons") or []),
        }
        if norm_stats is not None:
            trial["normalized"] = True
            trial["duration_s"] = round(norm_stats["duration_s"], 6)
            trial["delta_rms_db"] = round(norm_stats["delta_rms_db"], 6)
        trials.append(trial)
    return trials


def _ordered_families(trials: Sequence[Dict[str, Any]]) -> List[str]:
    present = {t["family"] for t in trials}
    ordered = [f for f in CANONICAL_FAMILIES if f in present]
    extras = sorted(present - set(CANONICAL_FAMILIES))
    return ordered + extras


def _safe_json_for_script(payload: Dict[str, Any]) -> str:
    return json.dumps(payload, indent=2, ensure_ascii=False).replace("</", "<\\/")


def build_blind_abx_html(
    atlas_data: Dict[str, Any],
    output_path: Path,
    seed: int = DEFAULT_SEED,
    title: str = "ECHOGRAM Blind ABX Listening Test",
    skip_quarantined_refs: bool = False,
    check_paths: bool = True,
    source_label: Optional[str] = None,
    normalize_pairs_dir: Optional[Path] = None,
) -> tuple[str, Dict[str, Any]]:
    """Build standalone zero-CDN Blind ABX HTML and its embedded payload."""
    records = atlas_data.get("records", [])
    output_dir = output_path.parent
    trials = assign_blind_pairs(
        records,
        output_dir=output_dir,
        seed=seed,
        skip_quarantined_refs=skip_quarantined_refs,
        check_paths=check_paths,
        normalize_pairs_dir=normalize_pairs_dir,
    )
    families = _ordered_families(trials)
    payload: Dict[str, Any] = {
        "schema": "pms.blind_abx_test/1.0",
        "title": title,
        "seed": seed,
        "source_schema": atlas_data.get("schema", ""),
        "source_generated_at": atlas_data.get("generated_at", ""),
        "source_label": source_label or "",
        "normalized_pairs": normalize_pairs_dir is not None,
        "n_pairs": len(trials),
        "families": families,
        "trials": trials,
    }
    safe_title = html.escape(title)
    embedded_json = _safe_json_for_script(payload)

    doc = _HTML_TEMPLATE.replace("__PAGE_TITLE__", safe_title).replace("__ABX_JSON__", embedded_json)
    return doc, payload


def generate_blind_abx_file(
    input_path: Path = DEFAULT_INPUT,
    output_path: Path = DEFAULT_OUTPUT,
    seed: int = DEFAULT_SEED,
    title: str = "ECHOGRAM Blind ABX Listening Test",
    skip_quarantined_refs: bool = False,
    check_paths: bool = True,
    normalize_pairs_dir: Optional[Path] = None,
) -> Dict[str, Any]:
    """Read atlas JSON, generate blind ABX HTML, and write it to `output_path`."""
    input_resolved = Path(input_path).expanduser().resolve()
    output_resolved = Path(output_path).expanduser().resolve()
    with input_resolved.open("r", encoding="utf-8") as fh:
        atlas_data = json.load(fh)

    source_label = _normalize_slash(os.path.relpath(str(input_resolved), str(output_resolved.parent)))
    doc, payload = build_blind_abx_html(
        atlas_data=atlas_data,
        output_path=output_resolved,
        seed=seed,
        title=title,
        skip_quarantined_refs=skip_quarantined_refs,
        check_paths=check_paths,
        source_label=source_label,
        normalize_pairs_dir=normalize_pairs_dir,
    )
    output_resolved.parent.mkdir(parents=True, exist_ok=True)
    output_resolved.write_text(doc, encoding="utf-8")
    return payload


def _parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a zero-CDN Randomized Blind ABX Listening Test HTML page from an ECHOGRAM atlas JSON."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT, help="Path to ECHOGRAM atlas JSON.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Output HTML file path.")
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED, help="Deterministic shuffle seed (default: 2026).")
    parser.add_argument("--title", type=str, default="ECHOGRAM Blind ABX Listening Test", help="Page title.")
    parser.add_argument(
        "--normalize-pairs",
        type=Path,
        default=None,
        help="Output directory for duration-trimmed, 20ms-faded, RMS-matched neutral <slug>_a.wav / <slug>_b.wav PCM16 files.",
    )
    parser.add_argument(
        "--skip-quarantined-refs",
        action="store_true",
        help="Exclude pairs whose reference WAV carries ref_quarantined=true.",
    )
    parser.add_argument(
        "--no-check-paths",
        action="store_true",
        help="Skip verifying that referenced WAV files exist on disk.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = _parse_args(argv)
    payload = generate_blind_abx_file(
        input_path=args.input,
        output_path=args.output,
        seed=args.seed,
        title=args.title,
        skip_quarantined_refs=args.skip_quarantined_refs,
        check_paths=not args.no_check_paths,
        normalize_pairs_dir=args.normalize_pairs,
    )
    n_a = sum(1 for t in payload["trials"] if t["real_slot"] == "A")
    n_b = sum(1 for t in payload["trials"] if t["real_slot"] == "B")
    norm_note = f" | normalized={args.normalize_pairs}" if args.normalize_pairs is not None else ""
    print(
        f"Generated {args.output} | pairs={payload['n_pairs']} "
        f"| seed={payload['seed']} | real_slot A={n_a} B={n_b} "
        f"| families={', '.join(payload['families'])}{norm_note}"
    )
    return 0


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>__PAGE_TITLE__</title>
<style>
  :root {
    --bg: #080b10;
    --bg-elev: #0f141d;
    --card: #131a26;
    --card-2: #182131;
    --border: #243044;
    --text: #e6edf7;
    --muted: #8ea0b8;
    --gold: #f59e0b;
    --gold-soft: rgba(245, 158, 11, 0.14);
    --emerald: #10b981;
    --emerald-soft: rgba(16, 185, 129, 0.14);
    --cyan: #38bdf8;
    --cyan-soft: rgba(56, 189, 248, 0.14);
    --rose: #f43f5e;
    --rose-soft: rgba(244, 63, 94, 0.14);
    --radius: 14px;
    --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
    --sans: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
  }
  * { box-sizing: border-box; }
  html, body {
    margin: 0;
    padding: 0;
    background:
      radial-gradient(900px 420px at 15% -10%, rgba(245, 158, 11, 0.08), transparent 60%),
      radial-gradient(760px 380px at 90% 0%, rgba(56, 189, 248, 0.07), transparent 55%),
      var(--bg);
    color: var(--text);
    font-family: var(--sans);
    min-height: 100vh;
    line-height: 1.45;
  }
  .wrap {
    max-width: 1040px;
    margin: 0 auto;
    padding: 28px 20px 64px;
  }
  header {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 22px;
  }
  .eyebrow {
    font-family: var(--mono);
    font-size: 11px;
    letter-spacing: 0.16em;
    text-transform: uppercase;
    color: var(--gold);
    margin-bottom: 6px;
  }
  h1 {
    margin: 0;
    font-size: clamp(24px, 3.2vw, 34px);
    font-weight: 750;
    letter-spacing: -0.02em;
  }
  .subtitle {
    margin: 6px 0 0;
    color: var(--muted);
    font-size: 14px;
    max-width: 620px;
  }
  .stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
    gap: 10px;
    margin-bottom: 18px;
  }
  .stat {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 12px 14px;
  }
  .stat .label {
    font-family: var(--mono);
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.12em;
    color: var(--muted);
  }
  .stat .value {
    font-family: var(--mono);
    font-size: 22px;
    font-weight: 700;
    margin-top: 4px;
  }
  .stat .value.gold { color: var(--gold); }
  .stat .value.emerald { color: var(--emerald); }
  .stat .value.cyan { color: var(--cyan); }
  .toolbar {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    margin-bottom: 16px;
  }
  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
  }
  .chip {
    border: 1px solid var(--border);
    background: var(--bg-elev);
    color: var(--muted);
    font-family: var(--mono);
    font-size: 12px;
    padding: 6px 12px;
    border-radius: 999px;
    cursor: pointer;
    transition: all 0.15s ease;
  }
  .chip:hover { color: var(--text); border-color: #3a4c6a; }
  .chip.active {
    background: var(--gold-soft);
    border-color: var(--gold);
    color: #fde68a;
  }
  .progress-bar {
    height: 6px;
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: 999px;
    overflow: hidden;
    margin-bottom: 14px;
  }
  .progress-fill {
    height: 100%;
    width: 0%;
    background: linear-gradient(90deg, var(--gold), var(--emerald));
    transition: width 0.25s ease;
  }
  .pill-row {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
    margin-bottom: 18px;
  }
  .pill {
    font-family: var(--mono);
    font-size: 11px;
    min-width: 34px;
    height: 28px;
    padding: 0 8px;
    border-radius: 8px;
    border: 1px solid var(--border);
    background: var(--bg-elev);
    color: var(--muted);
    cursor: pointer;
  }
  .pill.current {
    border-color: var(--cyan);
    color: var(--text);
    box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.35);
  }
  .pill.voted { border-color: #64748b; color: var(--text); }
  .pill.right { background: var(--emerald-soft); border-color: var(--emerald); color: #a7f3d0; }
  .pill.fooled { background: var(--gold-soft); border-color: var(--gold); color: #fde68a; }
  .card {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 20px;
    box-shadow: 0 18px 40px rgba(0, 0, 0, 0.32);
  }
  .card-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 16px;
  }
  .pair-title {
    margin: 0;
    font-size: 20px;
    font-weight: 700;
  }
  .badges {
    display: flex;
    gap: 8px;
    align-items: center;
    flex-wrap: wrap;
  }
  .badge {
    font-family: var(--mono);
    font-size: 11px;
    padding: 4px 10px;
    border-radius: 999px;
    border: 1px solid var(--border);
    background: var(--card-2);
    color: var(--muted);
  }
  .badge.fam { color: #bae6fd; border-color: rgba(56, 189, 248, 0.45); background: var(--cyan-soft); }
  .players {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 14px;
    margin-bottom: 18px;
  }
  @media (max-width: 720px) {
    .players { grid-template-columns: 1fr; }
  }
  .player {
    background: var(--card-2);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 14px;
    transition: border-color 0.15s ease, box-shadow 0.15s ease;
  }
  .player.playing {
    border-color: var(--cyan);
    box-shadow: 0 0 0 1px rgba(56, 189, 248, 0.3);
  }
  .player.selected {
    border-color: var(--gold);
    box-shadow: 0 0 0 1px rgba(245, 158, 11, 0.35);
  }
  .player.reveal-real {
    border-color: var(--emerald);
    background: linear-gradient(180deg, rgba(16, 185, 129, 0.08), var(--card-2));
  }
  .player.reveal-pms {
    border-color: var(--gold);
    background: linear-gradient(180deg, rgba(245, 158, 11, 0.08), var(--card-2));
  }
  .player-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;
  }
  .sample-name {
    font-family: var(--mono);
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.02em;
  }
  .kbd {
    font-family: var(--mono);
    font-size: 11px;
    padding: 2px 7px;
    border-radius: 6px;
    background: #0b0f16;
    border: 1px solid #334155;
    color: var(--muted);
  }
  .identity-tag {
    font-family: var(--mono);
    font-size: 11px;
    font-weight: 700;
    padding: 3px 9px;
    border-radius: 999px;
    display: none;
  }
  .identity-tag.show { display: inline-block; }
  .identity-tag.real { background: var(--emerald-soft); color: #6ee7b7; border: 1px solid var(--emerald); }
  .identity-tag.pms { background: var(--gold-soft); color: #fde68a; border: 1px solid var(--gold); }
  audio {
    width: 100%;
    height: 36px;
    margin: 6px 0 10px;
    filter: invert(0.92) hue-rotate(180deg);
    border-radius: 6px;
  }
  .vote-row {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 12px;
    margin-bottom: 14px;
  }
  @media (max-width: 600px) {
    .vote-row { grid-template-columns: 1fr; }
  }
  .btn {
    border: 1px solid var(--border);
    background: var(--card-2);
    color: var(--text);
    font-family: var(--sans);
    font-size: 14px;
    font-weight: 600;
    padding: 11px 14px;
    border-radius: 10px;
    cursor: pointer;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 8px;
    transition: all 0.14s ease;
  }
  .btn:hover { border-color: #475569; background: #1f2a3d; }
  .btn.vote.active {
    background: var(--gold-soft);
    border-color: var(--gold);
    color: #fef3c7;
  }
  .btn.primary {
    background: var(--emerald-soft);
    border-color: var(--emerald);
    color: #d1fae5;
  }
  .btn.primary:hover { background: rgba(16, 185, 129, 0.24); }
  .btn.ghost {
    background: transparent;
    color: var(--muted);
    font-size: 13px;
    padding: 8px 12px;
  }
  .btn.ghost:hover { color: var(--text); border-color: var(--border); }
  .confidence-box {
    background: var(--bg-elev);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 12px 14px;
    margin-bottom: 16px;
  }
  .conf-labels {
    display: flex;
    justify-content: space-between;
    font-family: var(--mono);
    font-size: 11px;
    color: var(--muted);
    margin-bottom: 6px;
  }
  .conf-labels strong { color: var(--text); }
  input[type="range"] {
    width: 100%;
    accent-color: var(--gold);
    cursor: pointer;
  }
  .actions {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    padding-top: 8px;
    border-top: 1px solid var(--border);
  }
  .action-group {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    align-items: center;
  }
  .toggle-label {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    color: var(--muted);
    cursor: pointer;
    user-select: none;
  }
  .reveal-panel {
    display: none;
    margin-top: 16px;
    padding: 16px;
    border-radius: 12px;
    border: 1px solid var(--border);
    background: var(--bg-elev);
  }
  .reveal-panel.show { display: block; }
  .reveal-banner {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 10px;
    margin-bottom: 12px;
  }
  .verdict-title {
    font-size: 18px;
    font-weight: 800;
  }
  .verdict-title.right { color: var(--emerald); }
  .verdict-title.fooled { color: var(--gold); }
  .verdict-title.unvoted { color: var(--cyan); }
  .metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 10px;
  }
  .metric {
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 10px 12px;
  }
  .metric .k {
    font-family: var(--mono);
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.1em;
    color: var(--muted);
  }
  .metric .v {
    font-family: var(--mono);
    font-size: 15px;
    font-weight: 700;
    margin-top: 4px;
  }
  .reveal-meta {
    margin-top: 10px;
    font-family: var(--mono);
    font-size: 11px;
    color: var(--muted);
    display: flex;
    flex-wrap: wrap;
    gap: 14px;
  }
  .summary-panel {
    margin-top: 20px;
    background: var(--card);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 18px 20px;
  }
  .summary-head {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    margin-bottom: 14px;
  }
  .summary-head h2 {
    margin: 0;
    font-size: 16px;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    font-family: var(--mono);
    font-size: 12px;
  }
  th, td {
    text-align: left;
    padding: 8px 10px;
    border-bottom: 1px solid var(--border);
  }
  th { color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: 0.08em; }
  .shortcuts-hint {
    margin-top: 14px;
    font-family: var(--mono);
    font-size: 11px;
    color: var(--muted);
    text-align: center;
  }
  .empty-state {
    padding: 40px 20px;
    text-align: center;
    color: var(--muted);
  }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <div class="eyebrow">Pure-Rust PMS &times; ECHOGRAM Zero-CDN Showcase</div>
      <h1>__PAGE_TITLE__</h1>
      <p class="subtitle">
        Can you tell the real recording from our pure-Rust physically modeled synthesis?
        Sample A and Sample B are assigned by a deterministic seeded coin-flip and stay hidden until you vote.
      </p>
    </div>
    <div class="action-group">
      <button class="btn primary" id="export-btn" type="button">Download JSON Report</button>
      <button class="btn ghost" id="reset-btn" type="button">Reset</button>
    </div>
  </header>

  <section class="stats-grid" aria-label="Session scoreboard">
    <div class="stat">
      <div class="label">Pairs Shown</div>
      <div class="value" id="stat-total">0</div>
    </div>
    <div class="stat">
      <div class="label">Voted</div>
      <div class="value cyan" id="stat-voted">0</div>
    </div>
    <div class="stat">
      <div class="label">Accuracy</div>
      <div class="value emerald" id="stat-acc">&mdash;</div>
    </div>
    <div class="stat">
      <div class="label">Fooled the Ear!</div>
      <div class="value gold" id="stat-fooled">&mdash;</div>
    </div>
    <div class="stat">
      <div class="label">Seed</div>
      <div class="value" id="stat-seed">&mdash;</div>
    </div>
  </section>

  <div class="toolbar">
    <div class="chips" id="family-chips" role="tablist" aria-label="Filter by instrument family"></div>
    <label class="toggle-label">
      <input type="checkbox" id="instant-reveal-toggle" checked />
      Instant Reveal on vote
    </label>
  </div>

  <div class="progress-bar" aria-label="Test progress">
    <div class="progress-fill" id="progress-fill"></div>
  </div>
  <div class="pill-row" id="pill-row"></div>

  <main class="card" id="test-card">
    <div class="card-head">
      <div>
        <div class="badges" style="margin-bottom:6px;">
          <span class="badge fam" id="pair-family">Family</span>
          <span class="badge" id="pair-counter">1 / 12</span>
        </div>
        <h2 class="pair-title" id="pair-title">Loading&hellip;</h2>
      </div>
      <button class="btn ghost" id="reveal-btn" type="button">Reveal Answer <span class="kbd">R</span></button>
    </div>

    <div class="players">
      <div class="player" id="player-card-A">
        <div class="player-top">
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="sample-name">Sample A</span>
            <span class="kbd">A</span>
          </div>
          <span class="identity-tag" id="tag-A"></span>
        </div>
        <audio id="audio-A" controls preload="metadata"></audio>
        <button class="btn" id="play-A" type="button" style="width:100%;">Play / Pause A</button>
      </div>

      <div class="player" id="player-card-B">
        <div class="player-top">
          <div style="display:flex;align-items:center;gap:8px;">
            <span class="sample-name">Sample B</span>
            <span class="kbd">B</span>
          </div>
          <span class="identity-tag" id="tag-B"></span>
        </div>
        <audio id="audio-B" controls preload="metadata"></audio>
        <button class="btn" id="play-B" type="button" style="width:100%;">Play / Pause B</button>
      </div>
    </div>

    <div class="vote-row">
      <button class="btn vote" id="vote-A" type="button">Sample A is REAL <span class="kbd">1</span></button>
      <button class="btn vote" id="vote-B" type="button">Sample B is REAL <span class="kbd">2</span></button>
    </div>

    <div class="confidence-box">
      <div class="conf-labels">
        <span>Guessing (0%)</span>
        <strong>Confidence: <span id="conf-value">50</span>% (<span id="conf-word">Leaning</span>)</strong>
        <span>Sure (100%)</span>
      </div>
      <input type="range" id="conf-slider" min="0" max="100" step="5" value="50" aria-label="Confidence slider" />
    </div>

    <div class="actions">
      <div class="action-group">
        <button class="btn" id="prev-btn" type="button">&larr; Prev <span class="kbd">P</span></button>
        <button class="btn primary" id="next-btn" type="button">Next Pair <span class="kbd">N</span> &rarr;</button>
      </div>
      <div class="action-group">
        <span class="badge" id="vote-status">Not voted yet</span>
      </div>
    </div>

    <section class="reveal-panel" id="reveal-panel" aria-live="polite">
      <div class="reveal-banner">
        <div class="verdict-title" id="reveal-verdict">Revealed</div>
        <span class="badge" id="reveal-conf-badge">Confidence: 50%</span>
      </div>
      <div class="metrics-grid">
        <div class="metric">
          <div class="k">Living-Emptiness Score</div>
          <div class="v" id="m-void">&mdash;</div>
        </div>
        <div class="metric">
          <div class="k">Tilt Delta</div>
          <div class="v" id="m-tilt">&mdash;</div>
        </div>
        <div class="metric">
          <div class="k">Flatness Delta</div>
          <div class="v" id="m-flat">&mdash;</div>
        </div>
        <div class="metric">
          <div class="k">E_res MAE</div>
          <div class="v" id="m-eres">&mdash;</div>
        </div>
      </div>
      <div class="reveal-meta">
        <span id="meta-real"></span>
        <span id="meta-pms"></span>
      </div>
    </section>
  </main>

  <section class="summary-panel" aria-label="Family breakdown">
    <div class="summary-head">
      <h2>Per-Family Confusion Breakdown</h2>
      <span class="badge" id="summary-overall">0 / 0 voted</span>
    </div>
    <table>
      <thead>
        <tr>
          <th>Family</th>
          <th>Pairs</th>
          <th>Voted</th>
          <th>Accuracy</th>
          <th>Fooled the Ear!</th>
          <th>Mean Confidence</th>
        </tr>
      </thead>
      <tbody id="family-tbody"></tbody>
    </table>
  </section>

  <div class="shortcuts-hint">
    Shortcuts: <span class="kbd">A</span> Play A &middot; <span class="kbd">B</span> Play B &middot;
    <span class="kbd">1</span> Vote A Real &middot; <span class="kbd">2</span> Vote B Real &middot;
    <span class="kbd">R</span> Reveal &middot; <span class="kbd">P</span> Prev &middot; <span class="kbd">N</span> Next
  </div>
</div>

<script id="abx-data" type="application/json">__ABX_JSON__</script>
<script>
(() => {
  "use strict";
  const DATA = JSON.parse(document.getElementById("abx-data").textContent);
  const TRIALS = Array.isArray(DATA.trials) ? DATA.trials : [];
  const FAMILIES = ["All"].concat(Array.isArray(DATA.families) ? DATA.families : []);

  const state = {
    family: "All",
    cursor: 0,
    instantReveal: true,
    // keyed by slug: { choice: "A"|"B"|null, confidence: 0..100, revealed: bool, votedAt: ISO }
    responses: Object.create(null),
  };

  const el = (id) => document.getElementById(id);
  const audioA = el("audio-A");
  const audioB = el("audio-B");
  const confSlider = el("conf-slider");

  function getFiltered() {
    if (state.family === "All") return TRIALS;
    return TRIALS.filter((t) => t.family === state.family);
  }

  function getResp(slug) {
    if (!state.responses[slug]) {
      state.responses[slug] = { choice: null, confidence: 50, revealed: false, votedAt: null };
    }
    return state.responses[slug];
  }

  function confLabel(val) {
    if (val <= 20) return "Guessing";
    if (val <= 45) return "Slight hunch";
    if (val <= 65) return "Leaning";
    if (val <= 85) return "Confident";
    return "Sure";
  }

  function stopBothAudio() {
    audioA.pause();
    audioB.pause();
    el("player-card-A").classList.remove("playing");
    el("player-card-B").classList.remove("playing");
  }

  function togglePlay(slot) {
    const target = slot === "A" ? audioA : audioB;
    const other = slot === "A" ? audioB : audioA;
    const targetCard = el("player-card-" + slot);
    const otherCard = el("player-card-" + (slot === "A" ? "B" : "A"));
    if (target.paused) {
      other.pause();
      otherCard.classList.remove("playing");
      target.play().catch(() => {});
      targetCard.classList.add("playing");
    } else {
      target.pause();
      targetCard.classList.remove("playing");
    }
  }

  audioA.addEventListener("play", () => {
    audioB.pause();
    el("player-card-A").classList.add("playing");
    el("player-card-B").classList.remove("playing");
  });
  audioA.addEventListener("pause", () => el("player-card-A").classList.remove("playing"));
  audioA.addEventListener("ended", () => el("player-card-A").classList.remove("playing"));
  audioB.addEventListener("play", () => {
    audioA.pause();
    el("player-card-B").classList.add("playing");
    el("player-card-A").classList.remove("playing");
  });
  audioB.addEventListener("pause", () => el("player-card-B").classList.remove("playing"));
  audioB.addEventListener("ended", () => el("player-card-B").classList.remove("playing"));

  function computeMetrics(list) {
    let voted = 0;
    let correct = 0;
    let confSum = 0;
    for (const t of list) {
      const r = state.responses[t.slug];
      if (r && r.choice) {
        voted += 1;
        confSum += r.confidence;
        if (r.choice === t.real_slot) correct += 1;
      }
    }
    const accuracy = voted > 0 ? (correct / voted) * 100 : null;
    const fooled = voted > 0 ? 100 - accuracy : null;
    const meanConf = voted > 0 ? confSum / voted : null;
    return { total: list.length, voted, correct, accuracy, fooled, meanConf };
  }

  function renderChips() {
    const box = el("family-chips");
    box.innerHTML = "";
    for (const fam of FAMILIES) {
      const count = fam === "All" ? TRIALS.length : TRIALS.filter((t) => t.family === fam).length;
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip" + (state.family === fam ? " active" : "");
      btn.textContent = fam + " (" + count + ")";
      btn.addEventListener("click", () => {
        stopBothAudio();
        state.family = fam;
        state.cursor = 0;
        renderAll();
      });
      box.appendChild(btn);
    }
  }

  function renderStats() {
    const filtered = getFiltered();
    const overall = computeMetrics(TRIALS);
    const fStats = computeMetrics(filtered);
    el("stat-total").textContent = String(filtered.length);
    el("stat-voted").textContent = fStats.voted + " / " + filtered.length;
    el("stat-acc").textContent = overall.accuracy === null ? "—" : overall.accuracy.toFixed(1) + "%";
    el("stat-fooled").textContent = overall.fooled === null ? "—" : overall.fooled.toFixed(1) + "%";
    el("stat-seed").textContent = String(DATA.seed);
    el("summary-overall").textContent = overall.voted + " / " + overall.total + " voted";
    const pct = filtered.length > 0 ? (fStats.voted / filtered.length) * 100 : 0;
    el("progress-fill").style.width = pct.toFixed(1) + "%";
  }

  function renderPills(filtered) {
    const row = el("pill-row");
    row.innerHTML = "";
    filtered.forEach((t, idx) => {
      const r = state.responses[t.slug];
      const pill = document.createElement("button");
      pill.type = "button";
      pill.className = "pill";
      if (idx === state.cursor) pill.classList.add("current");
      if (r && r.revealed && r.choice) {
        pill.classList.add(r.choice === t.real_slot ? "right" : "fooled");
      } else if (r && r.choice) {
        pill.classList.add("voted");
      }
      pill.textContent = String(idx + 1);
      pill.title = t.title;
      pill.addEventListener("click", () => {
        stopBothAudio();
        state.cursor = idx;
        renderAll();
      });
      row.appendChild(pill);
    });
  }

  function fmtNum(v, digits, suffix) {
    if (v === null || v === undefined || Number.isNaN(Number(v))) return "—";
    const n = Number(v);
    const sign = suffix === " dB/oct" && n > 0 ? "+" : "";
    return sign + n.toFixed(digits) + suffix;
  }

  function renderCard(filtered) {
    const card = el("test-card");
    if (filtered.length === 0) {
      card.innerHTML = '<div class="empty-state">No pairs match this family filter.</div>';
      return;
    }
    if (state.cursor >= filtered.length) state.cursor = filtered.length - 1;
    if (state.cursor < 0) state.cursor = 0;

    const trial = filtered[state.cursor];
    const resp = getResp(trial.slug);

    el("pair-family").textContent = trial.family;
    el("pair-counter").textContent = (state.cursor + 1) + " / " + filtered.length;
    el("pair-title").textContent = trial.title;

    if (audioA.getAttribute("data-src") !== trial.audio_a) {
      audioA.setAttribute("data-src", trial.audio_a);
      audioA.src = trial.audio_a;
      audioA.load();
    }
    if (audioB.getAttribute("data-src") !== trial.audio_b) {
      audioB.setAttribute("data-src", trial.audio_b);
      audioB.src = trial.audio_b;
      audioB.load();
    }

    el("vote-A").classList.toggle("active", resp.choice === "A");
    el("vote-B").classList.toggle("active", resp.choice === "B");
    confSlider.value = String(resp.confidence);
    el("conf-value").textContent = String(resp.confidence);
    el("conf-word").textContent = confLabel(resp.confidence);

    const status = el("vote-status");
    if (!resp.choice) {
      status.textContent = "Not voted yet";
    } else if (resp.revealed) {
      status.textContent = resp.choice === trial.real_slot ? "Correct!" : "Fooled the ear!";
    } else {
      status.textContent = "Voted: Sample " + resp.choice + " (hidden)";
    }

    const revealed = resp.revealed;
    const panel = el("reveal-panel");
    panel.classList.toggle("show", revealed);

    const cardA = el("player-card-A");
    const cardB = el("player-card-B");
    cardA.classList.toggle("selected", resp.choice === "A" && !revealed);
    cardB.classList.toggle("selected", resp.choice === "B" && !revealed);
    cardA.classList.toggle("reveal-real", revealed && trial.real_slot === "A");
    cardA.classList.toggle("reveal-pms", revealed && trial.pms_slot === "A");
    cardB.classList.toggle("reveal-real", revealed && trial.real_slot === "B");
    cardB.classList.toggle("reveal-pms", revealed && trial.pms_slot === "B");

    const tagA = el("tag-A");
    const tagB = el("tag-B");
    tagA.className = "identity-tag" + (revealed ? " show " + (trial.real_slot === "A" ? "real" : "pms") : "");
    tagB.className = "identity-tag" + (revealed ? " show " + (trial.real_slot === "B" ? "real" : "pms") : "");
    tagA.textContent = revealed ? (trial.real_slot === "A" ? "REAL" : "PMS RUST") : "";
    tagB.textContent = revealed ? (trial.real_slot === "B" ? "REAL" : "PMS RUST") : "";

    el("reveal-btn").textContent = revealed ? "Hide Answer [R]" : "Reveal Answer [R]";

    if (revealed) {
      const verdictEl = el("reveal-verdict");
      if (!resp.choice) {
        verdictEl.className = "verdict-title unvoted";
        verdictEl.textContent = "Answer Revealed: Sample " + trial.real_slot + " is REAL";
      } else if (resp.choice === trial.real_slot) {
        verdictEl.className = "verdict-title right";
        verdictEl.textContent = "Correct — Sample " + trial.real_slot + " is the REAL recording";
      } else {
        verdictEl.className = "verdict-title fooled";
        verdictEl.textContent = "Fooled the Ear! Pure-Rust PMS (" + trial.pms_slot + ") beat your guess";
      }
      el("reveal-conf-badge").textContent = "Confidence: " + resp.confidence + "% (" + confLabel(resp.confidence) + ")";
      const vs = trial.void_score !== null && trial.void_score !== undefined ? Number(trial.void_score).toFixed(2) : "—";
      el("m-void").textContent = vs + (trial.verdict ? " " + trial.verdict : "");
      el("m-tilt").textContent = fmtNum(trial.tilt_delta_db_per_oct, 2, " dB/oct");
      el("m-flat").textContent = fmtNum(trial.flatness_delta, 4, "");
      el("m-eres").textContent = fmtNum(trial.e_res_ref_mae_db, 2, " dB");
      const qNote = trial.ref_quarantined
        ? " [ref note: " + ((trial.ref_q_reasons || []).join(", ") || "quarantined") + "]"
        : "";
      el("meta-real").textContent = "REAL (" + trial.real_slot + "): " + trial.ref_label + qNote;
      el("meta-pms").textContent = "PMS (" + trial.pms_slot + "): " + (trial.rust_file || "pure-Rust PMS");
    }
  }

  function renderFamilyTable() {
    const tbody = el("family-tbody");
    tbody.innerHTML = "";
    const groups = ["All"].concat(Array.isArray(DATA.families) ? DATA.families : []);
    for (const fam of groups) {
      const list = fam === "All" ? TRIALS : TRIALS.filter((t) => t.family === fam);
      const m = computeMetrics(list);
      const tr = document.createElement("tr");
      tr.innerHTML =
        "<td><strong>" + fam + "</strong></td>" +
        "<td>" + m.total + "</td>" +
        "<td>" + m.voted + "</td>" +
        "<td>" + (m.accuracy === null ? "—" : m.accuracy.toFixed(1) + "%") + "</td>" +
        "<td>" + (m.fooled === null ? "—" : m.fooled.toFixed(1) + "%") + "</td>" +
        "<td>" + (m.meanConf === null ? "—" : m.meanConf.toFixed(0) + "%") + "</td>";
      tbody.appendChild(tr);
    }
  }

  function renderAll() {
    const filtered = getFiltered();
    renderChips();
    renderStats();
    renderPills(filtered);
    renderCard(filtered);
    renderFamilyTable();
  }

  function castVote(slot) {
    const filtered = getFiltered();
    if (!filtered.length) return;
    const trial = filtered[state.cursor];
    const resp = getResp(trial.slug);
    resp.choice = slot;
    resp.confidence = Number(confSlider.value);
    resp.votedAt = new Date().toISOString();
    if (state.instantReveal) resp.revealed = true;
    renderAll();
  }

  function step(delta) {
    const filtered = getFiltered();
    if (!filtered.length) return;
    stopBothAudio();
    state.cursor = (state.cursor + delta + filtered.length) % filtered.length;
    renderAll();
  }

  function toggleReveal() {
    const filtered = getFiltered();
    if (!filtered.length) return;
    const resp = getResp(filtered[state.cursor].slug);
    resp.revealed = !resp.revealed;
    renderAll();
  }

  function exportReport() {
    const overall = computeMetrics(TRIALS);
    const byFamily = {};
    for (const fam of (Array.isArray(DATA.families) ? DATA.families : [])) {
      byFamily[fam] = computeMetrics(TRIALS.filter((t) => t.family === fam));
    }
    const report = {
      schema: "pms.blind_abx_results/1.0",
      exported_at: new Date().toISOString(),
      title: DATA.title,
      seed: DATA.seed,
      source_schema: DATA.source_schema,
      overall,
      by_family: byFamily,
      trials: TRIALS.map((t) => {
        const r = state.responses[t.slug] || { choice: null, confidence: 50, revealed: false, votedAt: null };
        return {
          slug: t.slug,
          family: t.family,
          title: t.title,
          real_slot: t.real_slot,
          pms_slot: t.pms_slot,
          user_choice: r.choice,
          correct: r.choice ? r.choice === t.real_slot : null,
          fooled_the_ear: r.choice ? r.choice !== t.real_slot : null,
          confidence: r.confidence,
          revealed: r.revealed,
          voted_at: r.votedAt,
          void_score: t.void_score,
          verdict: t.verdict,
          tilt_delta_db_per_oct: t.tilt_delta_db_per_oct,
          flatness_delta: t.flatness_delta,
          e_res_ref_mae_db: t.e_res_ref_mae_db,
        };
      }),
    };
    const blob = new Blob([JSON.stringify(report, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "pms_blind_abx_results_seed" + DATA.seed + ".json";
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  el("play-A").addEventListener("click", () => togglePlay("A"));
  el("play-B").addEventListener("click", () => togglePlay("B"));
  el("vote-A").addEventListener("click", () => castVote("A"));
  el("vote-B").addEventListener("click", () => castVote("B"));
  el("prev-btn").addEventListener("click", () => step(-1));
  el("next-btn").addEventListener("click", () => step(1));
  el("reveal-btn").addEventListener("click", toggleReveal);
  el("export-btn").addEventListener("click", exportReport);
  el("reset-btn").addEventListener("click", () => {
    stopBothAudio();
    for (const k of Object.keys(state.responses)) delete state.responses[k];
    state.cursor = 0;
    renderAll();
  });
  el("instant-reveal-toggle").addEventListener("change", (ev) => {
    state.instantReveal = Boolean(ev.target.checked);
  });
  confSlider.addEventListener("input", () => {
    const val = Number(confSlider.value);
    el("conf-value").textContent = String(val);
    el("conf-word").textContent = confLabel(val);
    const filtered = getFiltered();
    if (filtered.length) {
      getResp(filtered[state.cursor].slug).confidence = val;
    }
  });

  document.addEventListener("keydown", (ev) => {
    const tag = (ev.target && ev.target.tagName) ? ev.target.tagName.toUpperCase() : "";
    if (tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT") return;
    if (ev.metaKey || ev.ctrlKey || ev.altKey) return;
    const key = ev.key.toLowerCase();
    if (key === "a") { ev.preventDefault(); togglePlay("A"); }
    else if (key === "b") { ev.preventDefault(); togglePlay("B"); }
    else if (key === "1") { ev.preventDefault(); castVote("A"); }
    else if (key === "2") { ev.preventDefault(); castVote("B"); }
    else if (key === "r") { ev.preventDefault(); toggleReveal(); }
    else if (key === "n" || ev.key === "ArrowRight") { ev.preventDefault(); step(1); }
    else if (key === "p" || ev.key === "ArrowLeft") { ev.preventDefault(); step(-1); }
  });

  renderAll();
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    raise SystemExit(main())
