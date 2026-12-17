# 2026-12-16T21-10-00Z_pms_duplicate_cc0_solo

- **Timestamp:** `2026-12-16T21:10:00Z`
- **Teacher:** `google/gemini-frontier` (`cot_access=summary`, `effort=medium`)
- **Domain:** `dsp-audio-validation`
- **Verifier:** `PASS` via `python3 -m py_compile tools/bench/duplicate_cc0_solo.py && uv run --with numpy python3 tools/bench/duplicate_cc0_solo.py (bb_trumpet, solo_violin, tenor_sax)` (repaired=True)

## Task
Create tools/bench/duplicate_cc0_solo.py to extract exact monophonic performance (notes, legato overlaps, CC11 expression, continuous 14-bit pitch bend) from real CC0 solo WAVs and render RMS-matched PMS duplicates, A/B demos, and controls_used.json.

## Context
Repo: xirtus/pms-education, module: tools/bench

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Inspect tools/bench/bench.py, tools/bench/gate.py, src/bin/pms_bench.rs, and pms-edu CLI output to confirm exact pitch-bend directive syntax (`pb <0..16383>`), control listing format, and melgram scoring.
**Action:**
```
read_file(tools/bench/bench.py, src/bin/pms_bench.rs, tools/bench/gate.py) && ./target/release/pms-edu list && ./target/release/pms-edu controls bb_trumpet
```
**Observation:**
```
pms_bench uses `pb <0..16383>` (not `bend`) for ±2 semitone 14-bit pitch bend, `cc 11 <v>`, `on/off`, and `set <id> <val>`. pms-edu list provides MIDI lo-hi per instrument.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Implement tools/bench/duplicate_cc0_solo.py with centered 10ms-hop parabolic autocorrelation restricted to [lo, hi], 25ms-smoothed RMS->CC11 (-48 dB floor), 40ms hysteresis note segmentation, <25ms silence -> 20ms legato overlap, and 20ms continuous pitch bend, then test on all 3 flagship CC0 solos.
**Action:**
```
write_file(tools/bench/duplicate_cc0_solo.py) && run on bb_trumpet, solo_violin, tenor_sax
```
**Observation:**
```
bb_trumpet=12.747 dB (false MIDI 86 note at 0.02s during silence because outdoor rumble had monotonically decaying autocorrelation falling back to argmax at lag_lo), solo_violin=6.938 dB, tenor_sax=8.495 dB.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Fix track_f0_parabolic to skip the monotonically-decaying main lobe past the first autocorrelation trough, accept only true interior local maxima, and raise voicing periodicity threshold to 0.45 so rumble/reverb tails cannot trigger false notes.
**Action:**
```
edit_file(tools/bench/duplicate_cc0_solo.py) && python3 -m py_compile && re-run on bb_trumpet, solo_violin, tenor_sax + validate WAVs and controls_used.json
```
**Observation:**
```
False silence notes eliminated; bb_trumpet log_mel_db dropped from 12.747 dB to 10.659 dB (10 notes); solo_violin=6.954 dB (38 notes); tenor_sax=8.481 dB (27 notes). All WAVs verified 48kHz stereo 16-bit PCM with exact RMS match.
```

## Verifier Notes
Autocorrelation main-lobe fallback bug caught by inspecting bb_trumpet events and repaired.
