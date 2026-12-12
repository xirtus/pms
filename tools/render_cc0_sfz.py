#!/usr/bin/env python3
"""Render standardized multi-pitch / multi-velocity WAV reference grids from a
local CC0 `.sfz` instrument via `crates/pms-sfz/examples/render_refs.rs`, write
`SOURCES.md` provenance into `ref/<instrument>/`, and emit a matching bench
manifest at `tools/bench/manifests/<instrument>.json` ready for
`tools/bench/bench.py`, `tools/bench/voice.py`, and `tools/clone.py`.

Examples:
  python3 tools/render_cc0_sfz.py path/to/violin.sfz --instrument solo_violin \\
      --source-name "Versilian Community Sample Library (VCSL)" \\
      --source-url "https://github.com/sgossner/VCSL"

  python3 tools/render_cc0_sfz.py path/to/harp.sfz -i concert_harp \\
      --velocities 40,80,115 --notes C2,C3,C4,C5,C6 --hold 2.5
"""

import argparse
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SFZ_CRATE = ROOT / "crates" / "pms-sfz"
DEFAULT_LICENSE = "CC0 1.0 Universal (https://creativecommons.org/publicdomain/zero/1.0/)"
SUSTAINED_FAMILIES = {"strings", "brass", "flutes", "reeds"}

sys.path.insert(0, str(ROOT / "tools" / "bench"))
try:
    import bench as _bench  # type: ignore
except Exception:
    _bench = None


def slugify(name: str) -> str:
    s = re.sub(r"[^a-zA-Z0-9]+", "_", name.strip().lower()).strip("_")
    return s or "sfz_instrument"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def wav_info(path: Path) -> tuple[int, int, int, float]:
    """Return (channels, sample_rate, bits_per_sample, duration_sec) from a WAV header."""
    data = path.read_bytes()
    if len(data) < 44 or data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise ValueError(f"Not a valid WAV file: {path}")
    i = 12
    ch = sr = bits = 0
    data_bytes = 0
    while i + 8 <= len(data):
        cid = data[i : i + 4]
        sz = struct.unpack_from("<I", data, i + 4)[0]
        body = data[i + 8 : i + 8 + sz]
        if cid == b"fmt " and len(body) >= 16:
            _tag, ch, sr, _br, _ba, bits = struct.unpack_from("<HHIIHH", body, 0)
        elif cid == b"data":
            data_bytes = sz
            break
        i += 8 + sz + (sz & 1)
    frame_bytes = max(1, ch * (bits // 8))
    dur = (data_bytes / frame_bytes) / sr if sr else 0.0
    return ch, sr, bits, dur


def build_render_refs(target_dir: Path | None) -> Path:
    env = os.environ.copy()
    if target_dir is not None:
        env["CARGO_TARGET_DIR"] = str(target_dir)
    cmd = ["cargo", "build", "--release", "--example", "render_refs"]
    subprocess.run(cmd, cwd=SFZ_CRATE, env=env, check=True)
    base = target_dir if target_dir is not None else Path(env.get("CARGO_TARGET_DIR", SFZ_CRATE / "target"))
    exe = base / "release" / "examples" / ("render_refs.exe" if os.name == "nt" else "render_refs")
    if not exe.is_file():
        raise FileNotFoundError(f"Built render_refs binary not found at {exe}")
    return exe


def infer_family(instrument: str) -> str:
    if _bench is not None:
        return _bench.family(instrument)
    if instrument == "piccolo_trumpet":
        return "brass"
    if instrument in ("sec_bass", "solo_bass"):
        return "strings"
    rules = (
        ("strings", ("solo_", "sec_")),
        ("brass", ("trumpet", "flugel", "trombone", "french", "euphon", "tuba")),
        ("flutes", ("flute", "piccolo")),
        ("pianos", ("concert_grand", "honky", "piano", "ep", "harpsichord", "clavichord", "celesta")),
        ("plucked", ("harp", "guitar", "banjo", "mandolin", "sitar", "koto", "guzheng", "oud", "lute")),
        ("drums", ("_kit", "drum", "timpani", "bongo", "conga", "marimba", "vibraphone", "xylophone", "steelpan")),
        ("basses", ("p_bass", "j_bass", "fretless", "upright", "violin_bass", "imperial6")),
    )
    for fam, keys in rules:
        if any(k in instrument for k in keys):
            return fam
    return "reeds"


def resolve_cc11(cc11_mode: str, instrument: str, vel: int) -> int | None:
    if cc11_mode == "none":
        return None
    if cc11_mode == "vel":
        return vel
    if cc11_mode == "auto":
        return vel if infer_family(instrument) in SUSTAINED_FAMILIES else None
    val = int(cc11_mode)
    if not 0 <= val <= 127:
        raise ValueError(f"--cc11 must be in 0..127, got {val}")
    return val


def write_sources_md(
    out_dir: Path,
    instrument: str,
    sfz_path: Path,
    sfz_sha256: str,
    source_name: str,
    source_url: str,
    license_str: str,
    velocities: list[int],
    hold: float,
    rendered: list[Path],
) -> Path:
    sources_path = out_dir / "SOURCES.md"
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        f"# {instrument} CC0 SFZ Reference Audio Sources",
        "",
        f"All reference audio clips in `{out_dir.as_posix()}` were rendered offline from a **CC0** SFZ instrument via `crates/pms-sfz/examples/render_refs.rs`.",
        "",
        "## Provenance",
        f"- **Instrument ID:** `{instrument}`",
        f"- **Source Library:** {source_name}",
        f"- **Source URL:** `{source_url}`" if source_url else "- **Source URL:** (local CC0 SFZ — supply `--source-url` to record upstream link)",
        f"- **License:** {license_str}",
        f"- **SFZ File:** `{sfz_path.name}` (SHA-256: `{sfz_sha256}`)",
        f"- **Rendered:** {now}",
        f"- **Format:** 48000 Hz, 32-bit IEEE float stereo WAV (`hold = {hold:.2f} s`, `total = {hold + 2.0:.2f} s`)",
        f"- **Velocity Layers:** {', '.join(str(v) for v in velocities)}",
        f"- **Clips Rendered:** {len(rendered)}",
        "",
        "## Rendered Files",
    ]
    for p in rendered:
        lines.append(f"- `{p.name}`")
    lines.append("")
    sources_path.write_text("\n".join(lines), encoding="utf-8")
    return sources_path


def build_manifest(
    instrument: str,
    ref_root: Path,
    rendered: list[Path],
    hold: float,
    cc11_mode: str,
) -> dict:
    clips: dict[str, dict] = {}
    pat = re.compile(r"^note(\d{3})_v(\d{3})\.wav$")
    for wav_path in sorted(rendered):
        m = pat.match(wav_path.name)
        if not m:
            continue
        note = int(m.group(1))
        vel = int(m.group(2))
        _ch, sr, _bits, dur = wav_info(wav_path)
        if sr != 48000:
            raise ValueError(f"Expected 48000 Hz WAV for bench compatibility, got {sr} Hz in {wav_path}")
        try:
            rel_ref = wav_path.resolve().relative_to(ref_root.resolve()).as_posix()
        except ValueError:
            rel_ref = wav_path.as_posix()

        cc11 = resolve_cc11(cc11_mode, instrument, vel)
        events: list[list] = []
        if cc11 is not None:
            events.append([0.0, "cc", 11, cc11])
        events.append([0.0, "on", note, vel])
        events.append([round(hold, 4), "off", note])

        clip_key = wav_path.stem
        entry: dict = {
            "ref": rel_ref,
            "dur": round(dur, 4),
            "note": note,
            "kind": "note",
            "events": events,
            "hit": None,
            "vel": vel,
            "by": "hand",
            "source": "cc0_sfz",
        }
        if cc11 is not None:
            entry["cc11"] = cc11
        clips[clip_key] = entry
    return {instrument: clips}


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("sfz", type=Path, help="Path to local CC0 .sfz file")
    p.add_argument("-i", "--instrument", help="PMS instrument ID (default: slugified SFZ stem)")
    p.add_argument("--source-name", default="Local CC0 SFZ Library", help="Upstream CC0 library name for SOURCES.md")
    p.add_argument("--source-url", default="", help="Upstream CC0 library URL for SOURCES.md")
    p.add_argument("--license", default=DEFAULT_LICENSE, help="License string for SOURCES.md")
    p.add_argument(
        "-v",
        "--velocities",
        default="40,80,115",
        help="Comma-separated MIDI velocities to render (default: 40,80,115)",
    )
    p.add_argument(
        "-n",
        "--notes",
        default="",
        help="Optional comma-separated MIDI notes or note names (e.g. C3,G3,C4 or 48,55,60). "
        "When omitted, render_refs renders every 3rd key across the SFZ key range.",
    )
    p.add_argument("--hold", type=float, default=2.0, help="Note hold duration in seconds (default: 2.0)")
    p.add_argument(
        "--cc11",
        default="auto",
        help="CC11 expression value in manifest events: 'auto' (vel for winds/strings, omitted for plucked/keys/drums), "
        "'vel', 'none', or integer 0..127 (default: auto)",
    )
    p.add_argument("--out-dir", type=Path, help="Output WAV directory (default: ref/<instrument>)")
    p.add_argument("--manifest", type=Path, help="Output manifest path (default: tools/bench/manifests/<instrument>.json)")
    p.add_argument("--no-manifest", action="store_true", help="Skip writing the bench manifest JSON")
    p.add_argument("--target-dir", type=Path, help="CARGO_TARGET_DIR for building crates/pms-sfz")
    p.add_argument("--bin", type=Path, dest="render_bin", help="Use an already-built render_refs binary")
    p.add_argument("--dry-run", action="store_true", help="Print planned commands and paths without running")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    sfz_path = args.sfz.resolve()
    if not sfz_path.is_file():
        print(f"error: SFZ file not found: {sfz_path}", file=sys.stderr)
        return 2

    instrument = args.instrument or slugify(sfz_path.stem)
    velocities = [int(v.strip()) for v in args.velocities.split(",") if v.strip()]
    if not velocities or any(not (1 <= v <= 127) for v in velocities):
        print(f"error: velocities must be 1..127, got {args.velocities!r}", file=sys.stderr)
        return 2
    notes = [n.strip() for n in args.notes.split(",") if n.strip()]

    ref_root = Path(os.environ.get("PMS_REF", ROOT / "ref"))
    out_dir = args.out_dir if args.out_dir is not None else ref_root / instrument
    manifest_path = args.manifest if args.manifest is not None else ROOT / "tools" / "bench" / "manifests" / f"{instrument}.json"

    if args.dry_run:
        print(f"sfz:        {sfz_path}")
        print(f"instrument: {instrument}")
        print(f"out_dir:    {out_dir}")
        print(f"velocities: {velocities}")
        print(f"notes:      {notes or ['<every 3rd key in SFZ range>']}")
        print(f"hold:       {args.hold}s")
        print(f"manifest:   {'(disabled)' if args.no_manifest else manifest_path}")
        return 0

    exe = args.render_bin.resolve() if args.render_bin else build_render_refs(args.target_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    rendered: list[Path] = []
    for vel in velocities:
        cmd = [str(exe), str(sfz_path), str(out_dir), str(vel), f"{args.hold}"] + notes
        res = subprocess.run(cmd, check=True, capture_output=True, text=True)
        for line in res.stdout.splitlines():
            p = Path(line.strip())
            if p.is_file():
                rendered.append(p)

    if not rendered:
        print("error: render_refs produced no WAV files", file=sys.stderr)
        return 1

    rendered = sorted(set(rendered))
    sources_path = write_sources_md(
        out_dir=out_dir,
        instrument=instrument,
        sfz_path=sfz_path,
        sfz_sha256=sha256_file(sfz_path),
        source_name=args.source_name,
        source_url=args.source_url,
        license_str=args.license,
        velocities=velocities,
        hold=args.hold,
        rendered=rendered,
    )
    print(f"rendered {len(rendered)} WAVs -> {out_dir}")
    print(f"wrote provenance -> {sources_path}")

    if not args.no_manifest:
        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        manifest = build_manifest(instrument, ref_root, rendered, args.hold, args.cc11)
        manifest_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        n_clips = len(manifest[instrument])
        print(f"wrote manifest ({n_clips} clips) -> {manifest_path}")
        print(f"next: python3 tools/bench/bench.py score {instrument}")
        print(f"      python3 tools/bench/voice.py study {instrument}")
        print(f"      python3 tools/clone.py report {instrument}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
