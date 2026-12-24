"""Automated phrase post-hygiene for PMS `.events` scripts and stereo WAV renders.

Provides zero-hack, physically grounded cleanup for inverse-dynamics / JEPA
`.events` performance scripts:
  1. Micro-stutter pruning: removes spurious `< 45 ms` same-pitch retriggers
     and A-B-A bounce triggers while preserving continuous note sustain.
  2. Intra-note pitch-bend despiking & physical slew limiting: applies a
     median-3 outlier despiker (`> 350` PB units) and clamps intra-note
     pitch-bend slew rate to physical human brass/string vibrato limits
     (`<= 380` PB units per 10 ms), preserving deliberate note-boundary
     legato glides and ornaments.
  3. Physical embouchure slew limiting & smoothing: gently smooths (`~220 ms`)
     and clamps rail-to-rail knob jitter on embouchure controls
     (`mouthpiece_depth`, `formant`, `lip_tension`, `brassiness`,
     `breath_noise`) while preserving crisp note attacks in `cc 11`.
  4. Stereo-preserving exact RMS matching (`match_wav_rms_stereo`): matches
     full or active RMS to a reference WAV within `±0.001 dB`, never corrupts
     stereo `ch=2` headers into mono, and asserts `0` clipped samples
     (`>= 0.999`) and exact duration parity.

CLI usage:
    uv run --with numpy --with scipy python3 -m tools.jepa_opt.phrase_hygiene \\
        clean <in.events> --out <out.events> \\
        [--render --pms-bin <bin> --ref <ref.wav> --out-wav <out.wav> --echogram]
"""
from __future__ import annotations

import argparse
import json
import math
import subprocess
import sys
import tempfile
import warnings
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple, Union

import numpy as np
from scipy.io import wavfile

PathLike = Union[str, Path]

EMBOUCHURE_CONTROLS: Tuple[str, ...] = (
    "mouthpiece_depth",
    "formant",
    "lip_tension",
    "brassiness",
    "breath_noise",
)

PB_MIN: int = 0
PB_MAX: int = 16383
PB_CENTER: int = 8192


@dataclass
class Event:
    """Single timed event inside a PMS `.events` clip."""

    time_s: float
    kind: str
    args: Tuple[str, ...]

    def format_line(self) -> str:
        if self.args:
            return f"{self.time_s:.4f} {self.kind} {' '.join(self.args)}"
        return f"{self.time_s:.4f} {self.kind}"


@dataclass
class ClipScript:
    """Single `clip` block from a PMS `.events` script."""

    instrument: str
    duration_s: float
    out_wav: str
    seed: Optional[int] = 2026
    events: List[Event] = field(default_factory=list)
    comments: List[str] = field(default_factory=list)

    def header_line(self, out_wav_override: Optional[str] = None) -> str:
        out = out_wav_override if out_wav_override is not None else self.out_wav
        if self.seed is not None:
            return f"clip {self.instrument} {self.duration_s:.4f} {out} {self.seed}"
        return f"clip {self.instrument} {self.duration_s:.4f} {out}"


@dataclass
class RmsMatchReport:
    """Verification receipt for stereo-preserving RMS matching."""

    out_wav: str
    sample_rate: int
    n_frames: int
    n_channels: int
    duration_s: float
    mode: str
    ref_rms_dbfs: float
    before_rms_dbfs: float
    after_rms_dbfs: float
    rms_error_db: float
    gain_db: float
    peak_after: float
    clipped_samples: int
    soft_limited: bool = False


@dataclass
class HygieneReport:
    """Summary receipt for all phrase hygiene passes."""

    in_events: str
    out_events: str
    clips_processed: int
    stutters_pruned: int
    stutter_events_removed: int
    pb_spikes_despiked: int
    pb_slew_clamps: int
    pb_max_intranote_jump_before: int
    pb_max_intranote_jump_after: int
    embouchure_events_smoothed: int
    cc11_events_preserved: int
    render_wav: Optional[str] = None
    rms_match: Optional[Dict[str, Any]] = None
    echogram: Optional[Dict[str, Any]] = None


def parse_events_text(text: str) -> List[ClipScript]:
    """Parse a PMS `.events` script matching `src/bin/pms_bench.rs` grammar."""
    clips: List[ClipScript] = []
    pending_comments: List[str] = []

    for lineno, raw_line in enumerate(text.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("#"):
            pending_comments.append(raw_line)
            continue
        parts = line.split()
        if parts[0] == "clip":
            if len(parts) < 4:
                raise ValueError(f"line {lineno}: malformed clip header: {raw_line!r}")
            seed = int(parts[4]) if len(parts) >= 5 else None
            clips.append(
                ClipScript(
                    instrument=parts[1],
                    duration_s=float(parts[2]),
                    out_wav=parts[3],
                    seed=seed,
                    comments=list(pending_comments),
                )
            )
            pending_comments.clear()
            continue

        if not clips:
            # Allow headerless event fragments in unit tests by creating a default clip.
            clips.append(
                ClipScript(
                    instrument="bb_flugelhorn",
                    duration_s=0.0,
                    out_wav="out.wav",
                    seed=2026,
                    comments=list(pending_comments),
                )
            )
            pending_comments.clear()

        try:
            t_s = max(0.0, float(parts[0]))
        except ValueError as exc:
            raise ValueError(f"line {lineno}: invalid timestamp {parts[0]!r}") from exc
        if len(parts) < 2:
            raise ValueError(f"line {lineno}: missing event kind")
        clips[-1].events.append(Event(time_s=t_s, kind=parts[1], args=tuple(parts[2:])))

    for clip in clips:
        clip.events.sort(key=lambda e: e.time_s)
    return clips


def parse_events_file(path: PathLike) -> List[ClipScript]:
    return parse_events_text(Path(path).read_text(encoding="utf-8"))


def format_events_text(
    clips: Sequence[ClipScript],
    *,
    out_wav_override: Optional[str] = None,
) -> str:
    """Serialize `ClipScript` list back to PMS `.events` text."""
    lines: List[str] = []
    for idx, clip in enumerate(clips):
        for c in clip.comments:
            lines.append(c)
        override = out_wav_override if (out_wav_override is not None and idx == 0) else None
        lines.append(clip.header_line(out_wav_override=override))
        for ev in clip.events:
            lines.append(ev.format_line())
    return "\n".join(lines) + "\n"


def write_events_file(
    path: PathLike,
    clips: Sequence[ClipScript],
    *,
    out_wav_override: Optional[str] = None,
) -> None:
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        format_events_text(clips, out_wav_override=out_wav_override),
        encoding="utf-8",
    )


def _event_pitch(ev: Event) -> int:
    return int(round(float(ev.args[0])))


def prune_micro_stutters(
    events: Sequence[Event],
    *,
    min_note_ms: float = 45.0,
) -> Tuple[List[Event], Dict[str, int]]:
    """Remove spurious `< min_note_ms` same-pitch or A-B-A bounce triggers.

    Handles legato-overlapping note-offs cleanly:
    - **A-B-A bounce** (`on A` -> `on B` at `t1` -> `on A` at `t2` with
      `t2 - t1 < min_note_s` and `B != A`): removes the spurious `on B`, its
      paired `off B`, the redundant `on A` bounce-back, and the intermediate
      `off A` that accompanied `on B`, leaving pitch `A` continuously held.
    - **Same-pitch micro-stutter** (`on A` at `t0` -> `on A` at `t1` with
      `t1 - t0 < min_note_s`, OR `off A` at `t_off` -> `on A` at `t1` with
      `t1 - t_off < min_note_s`): removes the duplicate `on A` and any
      intermediate `off A` between `t0` and `t1`.
    """
    min_note_s = min_note_ms / 1000.0
    cur: List[Event] = list(events)
    stutters_pruned = 0
    events_removed = 0

    while True:
        on_indices = [i for i, e in enumerate(cur) if e.kind == "on"]
        to_remove: set[int] = set()

        # Pass 1: A-B-A micro-bounce (t2 - t1 < min_note_s).
        for k in range(len(on_indices) - 2):
            i0, i1, i2 = on_indices[k], on_indices[k + 1], on_indices[k + 2]
            e0, e1, e2 = cur[i0], cur[i1], cur[i2]
            p0, p1, p2 = _event_pitch(e0), _event_pitch(e1), _event_pitch(e2)
            if p0 == p2 and p1 != p0 and (e2.time_s - e1.time_s) < min_note_s:
                to_remove.add(i1)
                to_remove.add(i2)
                # Remove intermediate `off A` triggered for the spurious `on B`.
                for j in range(i1 + 1, i2):
                    if cur[j].kind == "off" and _event_pitch(cur[j]) == p0:
                        to_remove.add(j)
                        break
                # Remove the first `off B` after `on B` (before any subsequent `on B`).
                for j in range(i1 + 1, len(cur)):
                    if cur[j].kind == "on" and _event_pitch(cur[j]) == p1:
                        break
                    if cur[j].kind == "off" and _event_pitch(cur[j]) == p1:
                        to_remove.add(j)
                        break
                stutters_pruned += 1
                break

        # Pass 2: Same-pitch micro-retrigger (`< min_note_s` between consecutive `on A`
        # or `< min_note_s` gap between `off A` and `on A`).
        if not to_remove:
            for k in range(len(on_indices) - 1):
                i0, i1 = on_indices[k], on_indices[k + 1]
                e0, e1 = cur[i0], cur[i1]
                p0, p1 = _event_pitch(e0), _event_pitch(e1)
                if p0 != p1:
                    continue
                inter_offs = [
                    j
                    for j in range(i0 + 1, i1)
                    if cur[j].kind == "off" and _event_pitch(cur[j]) == p0
                ]
                short_retrigger = (e1.time_s - e0.time_s) < min_note_s
                short_gap = bool(inter_offs) and (e1.time_s - cur[inter_offs[-1]].time_s) < min_note_s
                if short_retrigger or short_gap:
                    to_remove.add(i1)
                    for j in inter_offs:
                        to_remove.add(j)
                    stutters_pruned += 1
                    break

        if not to_remove:
            break

        events_removed += len(to_remove)
        cur = [e for idx, e in enumerate(cur) if idx not in to_remove]

    return cur, {
        "stutters_pruned": stutters_pruned,
        "events_removed": events_removed,
    }


def _partition_pb_note_segments(events: Sequence[Event]) -> List[Tuple[Optional[float], List[int]]]:
    """Group `pb` event indices by active note segment.

    A new segment begins at every `on` event. A `pb` event placed at the exact
    same timestamp as an `on` event (the standard legato pitch-continuity reset
    emitted immediately before `on`) is assigned to that new note's segment.
    """
    n = len(events)
    on_positions = [i for i, e in enumerate(events) if e.kind == "on"]
    if not on_positions:
        pb_indices = [i for i, e in enumerate(events) if e.kind == "pb"]
        return [(None, pb_indices)] if pb_indices else []

    # Determine segment start index for each `on` event: include any `pb` at the
    # exact same timestamp immediately preceding the `on`.
    seg_starts: List[Tuple[int, float]] = []
    for on_idx in on_positions:
        t_on = events[on_idx].time_s
        start_idx = on_idx
        while start_idx > 0 and events[start_idx - 1].kind == "pb" and abs(events[start_idx - 1].time_s - t_on) <= 1e-6:
            start_idx -= 1
        seg_starts.append((start_idx, t_on))

    segments: List[Tuple[Optional[float], List[int]]] = []
    # Any `pb` before the first note-on.
    first_start = seg_starts[0][0]
    pre_pbs = [i for i in range(0, first_start) if events[i].kind == "pb"]
    if pre_pbs:
        segments.append((None, pre_pbs))

    for s_idx, (start_i, t_on) in enumerate(seg_starts):
        end_i = seg_starts[s_idx + 1][0] if s_idx + 1 < len(seg_starts) else n
        pbs = [i for i in range(start_i, end_i) if events[i].kind == "pb"]
        if pbs:
            segments.append((t_on, pbs))

    return segments


def measure_max_intranote_pb_jump(
    events: Sequence[Event],
    *,
    boundary_grace_ms: float = 25.0,
    window_s: Optional[Tuple[float, float]] = None,
) -> int:
    """Measure maximum consecutive intra-note PB jump (outside note-boundary grace)."""
    grace_s = boundary_grace_ms / 1000.0
    max_jump = 0
    for t_on, pb_indices in _partition_pb_note_segments(events):
        if len(pb_indices) < 2:
            continue
        for k in range(1, len(pb_indices)):
            e_prev = events[pb_indices[k - 1]]
            e_curr = events[pb_indices[k]]
            if t_on is not None and (e_curr.time_s - t_on) <= grace_s:
                continue
            if window_s is not None:
                lo, hi = window_s
                if not (lo <= e_curr.time_s <= hi or lo <= e_prev.time_s <= hi):
                    continue
            v_prev = int(round(float(e_prev.args[0])))
            v_curr = int(round(float(e_curr.args[0])))
            jump = abs(v_curr - v_prev)
            if jump > max_jump:
                max_jump = jump
    return max_jump


def clean_pitch_bend(
    events: Sequence[Event],
    *,
    spike_thresh: int = 350,
    max_slew_per_10ms: float = 380.0,
    boundary_grace_ms: float = 25.0,
) -> Tuple[List[Event], Dict[str, int]]:
    """Despike single-frame PB outliers and clamp intra-note PB slew rate.

    Within each active note segment (partitioned at `on` events):
      1. Preserve deliberate note-boundary glides inside `[t_on, t_on + boundary_grace_ms]`.
      2. Apply a median-3 despiker to intra-note PB points: any interior point
         deviating by `> spike_thresh` PB units from `median(prev, curr, next)`
         is replaced by the local median.
      3. Apply a physical intra-note slew limiter: consecutive intra-note PB
         steps are clamped to `<= max_slew_per_10ms * max(dt_ms, 1.0) / 10.0`
         (so a 10 ms frame step is strictly `<= 380` PB units).
    """
    grace_s = boundary_grace_ms / 1000.0
    out: List[Event] = list(events)
    spikes_despiked = 0
    slew_clamps = 0

    for t_on, pb_indices in _partition_pb_note_segments(out):
        if len(pb_indices) < 2:
            continue

        times = [out[i].time_s for i in pb_indices]
        vals = [int(round(float(out[i].args[0]))) for i in pb_indices]

        # Indices eligible for intra-note despiking/slew limiting.
        def _in_grace(t: float) -> bool:
            return t_on is not None and (t - t_on) <= grace_s

        # Step 1: Median-3 single-frame outlier despiker on intra-note interior points.
        despiked = list(vals)
        for k in range(1, len(vals) - 1):
            if _in_grace(times[k]):
                continue
            med = int(sorted((vals[k - 1], vals[k], vals[k + 1]))[1])
            if abs(vals[k] - med) > spike_thresh:
                despiked[k] = med
                spikes_despiked += 1

        # Step 2: Physical intra-note slew limiter.
        slewed = list(despiked)
        for k in range(1, len(slewed)):
            if _in_grace(times[k]):
                continue
            dt_ms = (times[k] - times[k - 1]) * 1000.0
            if dt_ms <= 0.0:
                max_step = max_slew_per_10ms
            else:
                # Cap dt scaling at 10 ms * 1.0 when dt <= 10 ms, proportional otherwise
                # (with a sensible 50 ms cap so sparse gaps don't allow huge glitches).
                eff_dt_ms = min(max(dt_ms, 1.0), 50.0)
                max_step = max_slew_per_10ms * (eff_dt_ms / 10.0)
            prev_v = slewed[k - 1]
            curr_v = slewed[k]
            delta = curr_v - prev_v
            if abs(delta) > max_step:
                step = int(math.floor(max_step)) if delta > 0 else -int(math.floor(max_step))
                slewed[k] = max(PB_MIN, min(PB_MAX, prev_v + step))
                slew_clamps += 1

        for idx, new_val in zip(pb_indices, slewed):
            clamped = max(PB_MIN, min(PB_MAX, int(new_val)))
            out[idx] = Event(time_s=out[idx].time_s, kind="pb", args=(str(clamped),))

    return out, {
        "pb_spikes_despiked": spikes_despiked,
        "pb_slew_clamps": slew_clamps,
    }


def smooth_embouchure_controls(
    events: Sequence[Event],
    *,
    smooth_ms: float = 220.0,
    max_slew_per_s: float = 4.0,
    controls: Iterable[str] = EMBOUCHURE_CONTROLS,
    clamp_bounds: Tuple[float, float] = (0.05, 0.95),
) -> Tuple[List[Event], Dict[str, int]]:
    """Clamp & gently smooth rail-to-rail embouchure knob jitter (~220 ms).

    Uses a zero-phase forward-backward exponential smoother on the irregular
    event timestamps followed by a physical slew-rate limiter, leaving `cc 11`
    note attacks and non-embouchure controls (`room`, `room_size`, etc.)
    completely untouched.
    """
    target_set = set(controls)
    lo_b, hi_b = clamp_bounds
    out: List[Event] = list(events)

    # Group event indices by control name.
    by_ctrl: Dict[str, List[int]] = {}
    cc11_count = 0
    for idx, ev in enumerate(out):
        if ev.kind == "cc" and len(ev.args) >= 1 and ev.args[0] == "11":
            cc11_count += 1
        elif ev.kind == "set" and len(ev.args) >= 2 and ev.args[0] in target_set:
            by_ctrl.setdefault(ev.args[0], []).append(idx)

    # Symmetric time-domain Gaussian smoother (FWHM = smooth_ms) -> zero phase
    # lag and zero boundary bias even on irregularly spaced event timestamps.
    sigma_s = max((smooth_ms / 1000.0) / 2.3548200450309493, 1e-4)
    cutoff_s = 3.0 * sigma_s
    smoothed_count = 0

    for ctrl_name, indices in by_ctrl.items():
        if not indices:
            continue
        times = np.array([out[i].time_s for i in indices], dtype=np.float64)
        raw = np.array([float(out[i].args[1]) for i in indices], dtype=np.float64)
        clamped = np.clip(raw, lo_b, hi_b)

        if len(indices) >= 2 and smooth_ms > 0.0:
            smoothed = np.empty_like(clamped)
            n_pts = len(clamped)
            left = 0
            right = 0
            inv_2sig2 = 0.5 / (sigma_s * sigma_s)
            for k in range(n_pts):
                tk = times[k]
                while left < k and (tk - times[left]) > cutoff_s:
                    left += 1
                while right + 1 < n_pts and (times[right + 1] - tk) <= cutoff_s:
                    right += 1
                dt_win = times[left : right + 1] - tk
                w = np.exp(-(dt_win * dt_win) * inv_2sig2)
                smoothed[k] = float(np.dot(w, clamped[left : right + 1]) / np.sum(w))

            # Physical slew-rate clamp
            final = np.empty_like(smoothed)
            final[0] = smoothed[0]
            for k in range(1, n_pts):
                dt = max(0.0, times[k] - times[k - 1])
                max_step = max_slew_per_s * dt
                delta = smoothed[k] - final[k - 1]
                if max_step > 0.0 and abs(delta) > max_step:
                    final[k] = final[k - 1] + math.copysign(max_step, delta)
                else:
                    final[k] = smoothed[k]
            final = np.clip(final, lo_b, hi_b)
        else:
            final = clamped

        for idx, val in zip(indices, final):
            out[idx] = Event(
                time_s=out[idx].time_s,
                kind="set",
                args=(ctrl_name, f"{float(val):.4f}"),
            )
            smoothed_count += 1

    return out, {
        "embouchure_events_smoothed": smoothed_count,
        "cc11_events_preserved": cc11_count,
    }


def clean_events_script(
    text: str,
    *,
    min_note_ms: float = 45.0,
    pb_spike_thresh: int = 350,
    pb_max_slew_per_10ms: float = 380.0,
    pb_boundary_grace_ms: float = 25.0,
    embouchure_smooth_ms: float = 220.0,
    embouchure_max_slew_per_s: float = 4.0,
    embouchure_bounds: Tuple[float, float] = (0.05, 0.95),
    out_wav_override: Optional[str] = None,
) -> Tuple[str, Dict[str, Any]]:
    """Run all three `.events` hygiene passes on script text."""
    clips = parse_events_text(text)
    totals = {
        "clips_processed": len(clips),
        "stutters_pruned": 0,
        "stutter_events_removed": 0,
        "pb_spikes_despiked": 0,
        "pb_slew_clamps": 0,
        "pb_max_intranote_jump_before": 0,
        "pb_max_intranote_jump_after": 0,
        "embouchure_events_smoothed": 0,
        "cc11_events_preserved": 0,
    }

    for clip in clips:
        before_jump = measure_max_intranote_pb_jump(
            clip.events, boundary_grace_ms=pb_boundary_grace_ms
        )
        totals["pb_max_intranote_jump_before"] = max(
            totals["pb_max_intranote_jump_before"], before_jump
        )

        # 1. Micro-stutter pruner (run first so PB segmentation sees clean notes).
        evs, st_stats = prune_micro_stutters(clip.events, min_note_ms=min_note_ms)
        totals["stutters_pruned"] += st_stats["stutters_pruned"]
        totals["stutter_events_removed"] += st_stats["events_removed"]

        # 2. Pitch-bend despiker & physical slew limiter.
        evs, pb_stats = clean_pitch_bend(
            evs,
            spike_thresh=pb_spike_thresh,
            max_slew_per_10ms=pb_max_slew_per_10ms,
            boundary_grace_ms=pb_boundary_grace_ms,
        )
        totals["pb_spikes_despiked"] += pb_stats["pb_spikes_despiked"]
        totals["pb_slew_clamps"] += pb_stats["pb_slew_clamps"]

        # 3. Physical embouchure slew limiter & smoother (preserves `cc 11`).
        evs, emb_stats = smooth_embouchure_controls(
            evs,
            smooth_ms=embouchure_smooth_ms,
            max_slew_per_s=embouchure_max_slew_per_s,
            clamp_bounds=embouchure_bounds,
        )
        totals["embouchure_events_smoothed"] += emb_stats["embouchure_events_smoothed"]
        totals["cc11_events_preserved"] += emb_stats["cc11_events_preserved"]

        after_jump = measure_max_intranote_pb_jump(
            evs, boundary_grace_ms=pb_boundary_grace_ms
        )
        totals["pb_max_intranote_jump_after"] = max(
            totals["pb_max_intranote_jump_after"], after_jump
        )
        clip.events = evs

    return format_events_text(clips, out_wav_override=out_wav_override), totals


def _read_wav_float64(path: PathLike) -> Tuple[int, np.ndarray, np.dtype]:
    """Read WAV preserving exact channel layout `(N,)` or `(N, C)` in `[-1, 1]` float64."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", wavfile.WavFileWarning)
        sr, data = wavfile.read(str(path))
    orig_dtype = data.dtype
    if np.issubdtype(orig_dtype, np.integer):
        if orig_dtype == np.int16:
            arr = data.astype(np.float64) / 32768.0
        elif orig_dtype == np.int32:
            arr = data.astype(np.float64) / 2147483648.0
        elif orig_dtype == np.uint8:
            arr = (data.astype(np.float64) - 128.0) / 128.0
        else:
            info = np.iinfo(orig_dtype)
            arr = data.astype(np.float64) / float(max(abs(info.min), info.max))
    else:
        arr = data.astype(np.float64)
    return int(sr), arr, orig_dtype


def _compute_rms(audio: np.ndarray, *, mode: str = "full", active_thresh_db: float = -40.0, sr: int = 48000) -> float:
    """Compute full or active-frame RMS across all channels."""
    if mode == "full":
        return float(np.sqrt(np.mean(audio * audio)))
    if mode == "active":
        frame_len = max(1, int(round(sr * 0.020)))  # 20 ms frames
        n_frames = audio.shape[0]
        n_blocks = n_frames // frame_len
        if n_blocks == 0:
            return float(np.sqrt(np.mean(audio * audio)))
        trimmed = audio[: n_blocks * frame_len]
        if trimmed.ndim == 2:
            blocks = trimmed.reshape(n_blocks, frame_len, trimmed.shape[1])
            frame_rms = np.sqrt(np.mean(blocks * blocks, axis=(1, 2)))
        else:
            blocks = trimmed.reshape(n_blocks, frame_len)
            frame_rms = np.sqrt(np.mean(blocks * blocks, axis=1))
        peak_rms = float(np.max(frame_rms))
        if peak_rms <= 1e-12:
            return 0.0
        thresh = peak_rms * (10.0 ** (active_thresh_db / 20.0))
        mask = frame_rms >= thresh
        if not np.any(mask):
            return float(np.sqrt(np.mean(audio * audio)))
        active_blocks = blocks[mask]
        return float(np.sqrt(np.mean(active_blocks * active_blocks)))
    raise ValueError(f"Unsupported RMS mode: {mode!r} (expected 'full' or 'active')")


def _soft_limit_peaks(audio: np.ndarray, *, knee: float = 0.96, ceiling: float = 0.995) -> np.ndarray:
    """Transparent soft-knee peak limiter affecting ONLY samples with `|x| > knee`."""
    mag = np.abs(audio)
    over = mag > knee
    if not np.any(over):
        return audio
    headroom = ceiling - knee
    excess = mag[over] - knee
    compressed = knee + headroom * np.tanh(excess / headroom)
    out = audio.copy()
    out[over] = np.sign(audio[over]) * compressed
    return out


def match_wav_rms_stereo(
    synth_wav: PathLike,
    ref_wav: PathLike,
    out_wav: Optional[PathLike] = None,
    *,
    mode: str = "full",
    max_rms_err_db: float = 0.001,
    clip_threshold: float = 0.999,
    active_thresh_db: float = -40.0,
    output_dtype: str = "float32",
) -> RmsMatchReport:
    """Match synth WAV RMS to reference WAV while strictly preserving stereo `ch=2`.

    Guarantees:
      - Never downmixes or corrupts stereo `ch=2` headers into mono.
      - Asserts exact sample rate and frame-count (duration) parity with `ref_wav`.
      - Matches RMS within `±max_rms_err_db` (default `±0.001 dB`).
      - Asserts `0` clipped samples (`abs(sample) >= clip_threshold`, default `0.999`).
    """
    sr_syn, syn, _ = _read_wav_float64(synth_wav)
    sr_ref, ref, _ = _read_wav_float64(ref_wav)

    if sr_syn != sr_ref:
        raise ValueError(f"Sample rate mismatch: synth={sr_syn} Hz vs ref={sr_ref} Hz")
    if syn.shape[0] != ref.shape[0]:
        raise ValueError(
            f"Duration mismatch: synth={syn.shape[0]} frames vs ref={ref.shape[0]} frames"
        )

    n_frames = int(syn.shape[0])
    n_channels = int(syn.shape[1]) if syn.ndim == 2 else 1

    ref_rms = _compute_rms(ref, mode=mode, active_thresh_db=active_thresh_db, sr=sr_ref)
    syn_rms = _compute_rms(syn, mode=mode, active_thresh_db=active_thresh_db, sr=sr_syn)
    if syn_rms <= 1e-12:
        raise ValueError(f"Synth WAV is silent (RMS={syn_rms:.3e}): {synth_wav}")
    if ref_rms <= 1e-12:
        raise ValueError(f"Reference WAV is silent (RMS={ref_rms:.3e}): {ref_wav}")

    gain = ref_rms / syn_rms
    matched = syn * gain
    soft_limited = False

    # If pure linear gain would clip transients, apply transparent soft-knee
    # limiting above 0.96 and converge scalar gain so RMS stays within ±0.001 dB.
    if float(np.max(np.abs(matched))) >= clip_threshold:
        soft_limited = True
        ceiling = min(clip_threshold - 0.002, 0.995)
        knee = min(0.95, ceiling - 0.03)
        g = gain
        for _ in range(12):
            cand = _soft_limit_peaks(syn * g, knee=knee, ceiling=ceiling)
            c_rms = _compute_rms(cand, mode=mode, active_thresh_db=active_thresh_db, sr=sr_syn)
            err_db = 20.0 * math.log10(max(c_rms, 1e-15) / ref_rms)
            matched = cand
            if abs(err_db) <= max_rms_err_db * 0.5:
                break
            g *= ref_rms / max(c_rms, 1e-15)

    # Quantize / cast and write output WAV preserving exact `(N, C)` stereo shape.
    dest = Path(out_wav) if out_wav is not None else Path(synth_wav)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if output_dtype == "float32":
        written = matched.astype(np.float32)
        wavfile.write(str(dest), sr_syn, written)
    elif output_dtype == "int16":
        written_i16 = np.clip(np.round(matched * 32768.0), -32768, 32767).astype(np.int16)
        wavfile.write(str(dest), sr_syn, written_i16)
    else:
        raise ValueError(f"Unsupported output_dtype: {output_dtype!r}")

    # Re-read the written WAV from disk to verify header, channels, duration, RMS, and clips.
    sr_out, out_arr, _ = _read_wav_float64(dest)
    out_channels = int(out_arr.shape[1]) if out_arr.ndim == 2 else 1
    assert sr_out == sr_ref, f"Written sample rate mismatch: {sr_out} != {sr_ref}"
    assert out_arr.shape[0] == n_frames, f"Written frame count mismatch: {out_arr.shape[0]} != {n_frames}"
    assert out_channels == n_channels, f"Channel corruption: expected ch={n_channels}, got ch={out_channels}"

    after_rms = _compute_rms(out_arr, mode=mode, active_thresh_db=active_thresh_db, sr=sr_out)
    rms_err_db = 20.0 * math.log10(max(after_rms, 1e-15) / ref_rms)
    peak_after = float(np.max(np.abs(out_arr)))
    clipped_samples = int(np.sum(np.abs(out_arr) >= clip_threshold))

    if clipped_samples > 0:
        raise AssertionError(
            f"Clipped samples detected after RMS match: {clipped_samples} samples >= {clip_threshold} (peak={peak_after:.6f})"
        )
    if abs(rms_err_db) > max_rms_err_db:
        raise AssertionError(
            f"RMS error {rms_err_db:+.6f} dB exceeds tolerance ±{max_rms_err_db} dB"
        )

    return RmsMatchReport(
        out_wav=str(dest),
        sample_rate=sr_out,
        n_frames=n_frames,
        n_channels=out_channels,
        duration_s=round(n_frames / float(sr_out), 6),
        mode=mode,
        ref_rms_dbfs=round(20.0 * math.log10(ref_rms), 4),
        before_rms_dbfs=round(20.0 * math.log10(syn_rms), 4),
        after_rms_dbfs=round(20.0 * math.log10(after_rms), 4),
        rms_error_db=round(rms_err_db, 6),
        gain_db=round(20.0 * math.log10(gain), 4),
        peak_after=round(peak_after, 6),
        clipped_samples=clipped_samples,
        soft_limited=soft_limited,
    )


def render_events_with_pms(
    events_path: PathLike,
    pms_bin: PathLike,
    *,
    out_wav: Optional[PathLike] = None,
) -> Path:
    """Render a PMS `.events` script using `pms_bench` and return the WAV path."""
    bin_path = Path(pms_bin)
    if not bin_path.is_file():
        raise FileNotFoundError(f"pms_bench binary not found: {bin_path}")

    script_path = Path(events_path)
    clips = parse_events_file(script_path)
    if not clips:
        raise ValueError(f"No clip found in {script_path}")

    if out_wav is not None:
        dest_wav = Path(out_wav)
        dest_wav.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".events", encoding="utf-8", delete=False
        ) as tmp:
            tmp.write(format_events_text(clips, out_wav_override=str(dest_wav)))
            tmp_script = Path(tmp.name)
        try:
            proc = subprocess.run(
                [str(bin_path), str(tmp_script)],
                capture_output=True,
                text=True,
                check=False,
            )
        finally:
            tmp_script.unlink(missing_ok=True)
    else:
        dest_wav = Path(clips[0].out_wav)
        dest_wav.parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [str(bin_path), str(script_path)],
            capture_output=True,
            text=True,
            check=False,
        )

    if proc.returncode != 0:
        raise RuntimeError(
            f"pms_bench failed (rc={proc.returncode}):\n{proc.stderr.strip() or proc.stdout.strip()}"
        )
    if not dest_wav.is_file():
        raise FileNotFoundError(f"pms_bench succeeded but output WAV missing: {dest_wav}")
    return dest_wav


def run_echogram_check(synth_wav: PathLike, ref_wav: PathLike) -> Dict[str, Any]:
    """Score rendered WAV against reference using CachedEchogramRef."""
    from .echogram_loop import CachedEchogramRef

    cache = CachedEchogramRef(ref_wav)
    synth_metrics, vs = cache.score_candidate_with_metrics(synth_wav)
    return {
        "ref_verdict": cache.ref_verdict,
        "synth_verdict": synth_metrics["verdict"],
        "synth_reasons": synth_metrics.get("reasons", []),
        "void_score": float(vs["score"]),
        "total_penalty": float(vs.get("total_penalty", 0.0)),
        "penalties": vs.get("penalties", {}),
        "details": vs,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python3 -m tools.jepa_opt.phrase_hygiene",
        description="Automated phrase post-hygiene for PMS .events scripts and stereo WAV renders.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_clean = sub.add_parser("clean", help="Clean a PMS .events file (and optionally render/match/score).")
    p_clean.add_argument("input_events", type=str, help="Input .events file path")
    p_clean.add_argument("--out", required=True, type=str, help="Output cleaned .events file path")
    p_clean.add_argument("--min-note-ms", type=float, default=45.0, help="Micro-stutter threshold in ms (default: 45)")
    p_clean.add_argument("--pb-spike-thresh", type=int, default=350, help="Median-3 PB spike threshold (default: 350)")
    p_clean.add_argument("--pb-max-slew", type=float, default=380.0, help="Max intra-note PB slew per 10 ms (default: 380)")
    p_clean.add_argument("--pb-grace-ms", type=float, default=25.0, help="Note-boundary legato grace window in ms (default: 25)")
    p_clean.add_argument("--embouchure-smooth-ms", type=float, default=220.0, help="Embouchure smoothing timescale in ms (default: 220)")
    p_clean.add_argument("--embouchure-max-slew", type=float, default=4.0, help="Embouchure max slew rate per second (default: 4.0)")
    p_clean.add_argument("--render", action="store_true", help="Render cleaned .events via --pms-bin")
    p_clean.add_argument("--pms-bin", type=str, default=None, help="Path to pms_bench binary")
    p_clean.add_argument("--ref", type=str, default=None, help="Reference WAV for stereo RMS match & ECHOGRAM")
    p_clean.add_argument("--out-wav", type=str, default=None, help="Output WAV path when rendering")
    p_clean.add_argument("--rms-mode", choices=("full", "active"), default="full", help="RMS matching mode (default: full)")
    p_clean.add_argument("--echogram", action="store_true", help="Run ECHOGRAM void_score verification")
    p_clean.add_argument("--json", action="store_true", help="Print full JSON report")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "clean":
        in_path = Path(args.input_events)
        out_path = Path(args.out)
        raw_text = in_path.read_text(encoding="utf-8")
        cleaned_text, stats = clean_events_script(
            raw_text,
            min_note_ms=args.min_note_ms,
            pb_spike_thresh=args.pb_spike_thresh,
            pb_max_slew_per_10ms=args.pb_max_slew,
            pb_boundary_grace_ms=args.pb_grace_ms,
            embouchure_smooth_ms=args.embouchure_smooth_ms,
            embouchure_max_slew_per_s=args.embouchure_max_slew,
            out_wav_override=args.out_wav,
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(cleaned_text, encoding="utf-8")

        report = HygieneReport(
            in_events=str(in_path),
            out_events=str(out_path),
            **stats,
        )

        rendered_wav: Optional[Path] = None
        if args.render:
            if not args.pms_bin:
                parser.error("--render requires --pms-bin")
            rendered_wav = render_events_with_pms(out_path, args.pms_bin, out_wav=args.out_wav)
            report.render_wav = str(rendered_wav)
            if args.ref:
                rms_rep = match_wav_rms_stereo(
                    rendered_wav,
                    args.ref,
                    out_wav=rendered_wav,
                    mode=args.rms_mode,
                )
                report.rms_match = asdict(rms_rep)

        if args.echogram:
            if not args.ref:
                parser.error("--echogram requires --ref")
            wav_to_score = rendered_wav if rendered_wav is not None else (Path(args.out_wav) if args.out_wav else None)
            if wav_to_score is None:
                parser.error("--echogram requires --render or --out-wav")
            report.echogram = run_echogram_check(wav_to_score, args.ref)

        if args.json:
            print(json.dumps(asdict(report), indent=2))
        else:
            print(
                f"phrase_hygiene clean: {in_path.name} -> {out_path} | "
                f"stutters_pruned={report.stutters_pruned} "
                f"pb_despiked={report.pb_spikes_despiked} "
                f"pb_slew_clamps={report.pb_slew_clamps} "
                f"pb_max_jump={report.pb_max_intranote_jump_before}->{report.pb_max_intranote_jump_after} "
                f"emb_smoothed={report.embouchure_events_smoothed} "
                f"cc11_preserved={report.cc11_events_preserved}"
            )
            if report.rms_match:
                rm = report.rms_match
                print(
                    f"  rms_match: ch={rm['n_channels']} dur={rm['duration_s']}s "
                    f"err={rm['rms_error_db']:+.6f}dB peak={rm['peak_after']:.4f} "
                    f"clips={rm['clipped_samples']}"
                )
            if report.echogram:
                eg = report.echogram
                print(
                    f"  echogram: void_score={eg['void_score']:.2f}/100 "
                    f"verdict={eg['synth_verdict']} ref={eg['ref_verdict']}"
                )
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
