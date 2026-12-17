#!/usr/bin/env python3
"""Play a Standard MIDI File to a CoreMIDI destination (default: IAC Bus 1).

Converts the .mid to the timed byte stream expected by tools/midi_play.swift,
then streams it. Use --list to inspect destinations, --dry-run to print timing.

    python3 tools/midi_file_play.py out/showcase/quintet.mid
    python3 tools/midi_file_play.py out/showcase/classical_guitar.mid --dest 0
    python3 tools/midi_file_play.py song.mid --loop --gap 3
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FALLBACK_PLAYER = Path("/tmp/midi_play")


def read_varlen(data, pos):
    value = 0
    for _ in range(4):
        if pos >= len(data):
            raise ValueError("truncated variable-length quantity")
        b = data[pos]
        pos += 1
        value = (value << 7) | (b & 0x7F)
        if not b & 0x80:
            return value, pos
    raise ValueError("variable-length quantity too long")


def parse_track(data, pos, end):
    tick = 0
    running = None
    events = []
    tempos = []
    while pos < end:
        delta, pos = read_varlen(data, pos)
        tick += delta
        if pos >= end:
            raise ValueError("truncated event")
        status = data[pos]
        pos += 1
        if status == 0xFF:
            if pos >= end:
                raise ValueError("truncated meta event")
            meta_type = data[pos]
            pos += 1
            length, pos = read_varlen(data, pos)
            payload = data[pos:pos + length]
            pos += length
            if meta_type == 0x51 and length == 3:
                tempos.append((tick, int.from_bytes(payload, "big")))
            running = None
            continue
        if status in (0xF0, 0xF7):
            length, pos = read_varlen(data, pos)
            pos += length
            running = None
            continue
        if status & 0x80:
            running = status
        else:
            if running is None:
                raise ValueError("running status without previous status")
            pos -= 1
            status = running
        kind = status & 0xF0
        if kind in (0xC0, 0xD0):
            nargs = 1
        elif kind in (0x80, 0x90, 0xA0, 0xB0, 0xE0):
            nargs = 2
        else:
            raise ValueError(f"unsupported status byte 0x{status:02X}")
        args = data[pos:pos + nargs]
        if len(args) != nargs:
            raise ValueError("truncated channel message")
        pos += nargs
        events.append((tick, bytes([status]) + bytes(args)))
    return events, tempos


def parse_smf(path):
    data = Path(path).read_bytes()
    if data[:4] != b"MThd":
        raise ValueError("not a Standard MIDI File")
    length = struct.unpack(">I", data[4:8])[0]
    fmt, ntrks, division = struct.unpack(">HHH", data[8:14])
    if division & 0x8000:
        raise ValueError("SMPTE time division is not supported")
    if fmt not in (0, 1):
        raise ValueError(f"SMP-File format {fmt} is not supported")
    pos = 8 + length
    tracks = []
    tempos = []
    for _ in range(ntrks):
        if data[pos:pos + 4] != b"MTrk":
            raise ValueError("missing MTrk chunk")
        track_len = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        start = pos + 8
        events, track_tempos = parse_track(data, start, start + track_len)
        tracks.append(events)
        tempos.extend(track_tempos)
        pos = start + track_len
    return fmt, ntrks, division, tracks, tempos


def tick_to_seconds(tempos, division):
    points = sorted(tempos) or [(0, 500_000)]
    if points[0][0] != 0:
        points.insert(0, (0, 500_000))
    # Collapse duplicate ticks (last tempo wins at that tick).
    merged = []
    for tick, tempo in points:
        if merged and merged[-1][0] == tick:
            merged[-1] = (tick, tempo)
        else:
            merged.append((tick, tempo))
    segments = []
    sec = 0.0
    for i, (tick, tempo) in enumerate(merged):
        if i:
            prev_tick, prev_tempo = merged[i - 1]
            sec += (tick - prev_tick) * prev_tempo / 1_000_000.0 / division
        segments.append((tick, sec, tempo))

    def convert(tick):
        lo, hi = 0, len(segments)
        while lo + 1 < hi:
            mid = (lo + hi) // 2
            if segments[mid][0] <= tick:
                lo = mid
            else:
                hi = mid
        start_tick, start_sec, tempo = segments[lo]
        return start_sec + (tick - start_tick) * tempo / 1_000_000.0 / division

    return convert


def collect(path):
    _, _, division, tracks, tempos = parse_smf(path)
    to_sec = tick_to_seconds(tempos, division)
    events = []
    for track_index, track in enumerate(tracks):
        for tick, message in track:
            events.append((to_sec(tick), track_index, message))
    events.sort(key=lambda item: (item[0], item[1]))
    return events


def find_player(explicit):
    if explicit:
        return Path(explicit)
    candidates = []
    env = os.environ.get("PMS_MIDI_PLAY")
    if env:
        candidates.append(Path(env))
    candidates.extend([ROOT / "target/midi_play", FALLBACK_PLAYER, ROOT / "tools/midi_play"])
    for candidate in candidates:
        if candidate.exists() and os.access(candidate, os.X_OK):
            return candidate
    raise SystemExit(
        "timed MIDI player not found. Build it with:\n"
        "  swiftc -O tools/midi_play.swift -o /tmp/midi_play -framework CoreMIDI"
    )


def build_player(player_path):
    src = ROOT / "tools" / "midi_play.swift"
    out = Path("/tmp/midi_play")
    cache = ROOT / ".tmp-swift-cache"
    cache.mkdir(exist_ok=True)
    env = os.environ.copy()
    env.setdefault("TMPDIR", str(cache))
    env.setdefault("CLANG_MODULE_CACHE_PATH", str(cache))
    subprocess.run(
        ["swiftc", "-O", "-module-cache-path", str(cache), str(src), "-o", str(out), "-framework", "CoreMIDI"],
        check=True,
        env=env,
    )
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("midi_file", help="Standard MIDI File (.mid)")
    ap.add_argument("--dest", type=int, default=0, help="CoreMIDI destination index (default 0)")
    ap.add_argument("--player", help="path to compiled tools/midi_play")
    ap.add_argument("--loop", action="store_true", help="play until interrupted")
    ap.add_argument("--gap", type=float, default=0.0, help="seconds between loops")
    ap.add_argument("--delay", type=float, default=0.0, help="seconds before first event")
    ap.add_argument("--dry-run", action="store_true", help="print duration and event count only")
    ap.add_argument("--save-script", help="write the raw timed MIDI script to this path")
    args = ap.parse_args()

    events = collect(args.midi_file)
    if not events:
        raise SystemExit("no channel messages in file")
    duration = events[-1][0] + args.delay
    if args.dry_run:
        print(f"{len(events)} channel messages, {duration:.3f}s")
        return
    script = "\n".join(
        f"{t + args.delay:.6f} " + " ".join(str(b) for b in message)
        for t, _, message in events
    ) + "\n"
    if args.save_script:
        Path(args.save_script).write_text(script)

    player = find_player(args.player)
    if not player.exists():
        player = build_player(player)
    cycles = 0
    try:
        while True:
            subprocess.run([str(player), str(args.dest)], input=script, text=True, check=True)
            cycles += 1
            if not args.loop:
                break
            if args.gap > 0:
                time.sleep(args.gap)
    except KeyboardInterrupt:
        print(f"\nstopped after {cycles} cycle(s)", file=sys.stderr)


if __name__ == "__main__":
    main()
