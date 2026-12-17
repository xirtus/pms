# 2026-12-17T10-56-00Z_pms_mel_autopsy

- **Timestamp:** `2026-12-17T10:56:00Z`
- **Teacher:** `google/gemini-frontier` (`cot_access=summary`, `effort=medium`)
- **Domain:** `dsp-validation-pms`
- **Verifier:** `PASS` via `python3 -m py_compile tools/bench/mel_autopsy.py && uv run --with numpy python3 tools/bench/mel_autopsy.py -v` (repaired=False)

## Task
Build tools/bench/mel_autopsy.py and run it across all 6 flagship out/pms_demos/ renders vs. ref/cc0_solos/ to decompose active_log_mel_db into lag, frame loudness, harmonic vs valley, static EQ vs dynamic timbre, attack/sustain/release, and oracle floor.

## Context
Repo: xirtus/pms-education, tools/bench/{bench.py,duplicate_cc0_solo.py,phys_fit.py,mel_autopsy.py}

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Inspect bench.py, duplicate_cc0_solo.py, phys_fit.py, and all 6 out/pms_demos/*/controls_used.json to match active_log_mel_db bit-for-bit. Note bench.melgram uses NM=48 bands (35-16000 Hz, 2048 Hann, 10ms hop, floor=peak-65 dB) and mel frame f is centered at (f+2.133)*10 ms relative to YIN frame k=f+2.
**Action:**
```
read_file(tools/bench/{bench.py,duplicate_cc0_solo.py,phys_fit.py}) && inspect out/pms_demos/*/controls_used.json
```
**Observation:**
```
All 6 demos have controls_used.json with real_wav, start_s, dur_s, midi_range, and stored active_log_mel_db ranging 4.142 to 6.315 dB (mean 5.462 dB).
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Implement tools/bench/mel_autopsy.py with exact baseline verification, global [-40..+40 ms] & local +-20 ms (5 ms grid) lag alignment, frame total-mel-energy & L1-median loudness normalization, harmonic vs inter-harmonic vs sub-f0 (<0.85*f0) valley partition, static per-band EQ (clamped mean & pre-clamp linear), attack/sustain/release regime partition, and oracle floor.
**Action:**
```
write_file(tools/bench/mel_autopsy.py) && python3 -m py_compile tools/bench/mel_autopsy.py && uv run --with numpy python3 tools/bench/mel_autopsy.py -v
```
**Observation:**
```
Exact 0.000 dB match to controls_used.json on all 6 demos. Revealed +21..+40 ms systematic PMS lag across all 6 demos, sub-f0 wind rumble (-20.4 dB bias, 29% share) skewing total-energy env normalization on trumpet_taps, and a 2.66-5.25 dB oracle floor.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Diagnose the unexpectedly high oracle floor (2.66-5.25 dB) by decomposing pitch-tracking errors, per-quantized-pitch static EQ, PMS dropouts, and temporal modulation bands (0-3 Hz macro dynamics, 3-9 Hz vibrato, >9 Hz fast noise), then integrate Table 5 anatomy directly into mel_autopsy.py and re-verify.
**Action:**
```
edit_file(tools/bench/mel_autopsy.py) && python3 -m py_compile tools/bench/mel_autopsy.py && uv run --with numpy python3 tools/bench/mel_autopsy.py -v
```
**Observation:**
```
Clean pass. Multi-note pieces lose 0.8-1.3 dB to pitch-dependent spectral shape (O_L1EQ 3.645 -> O_Pitch 2.934 dB) plus 6.9-14.3% >50c pitch mismatches; 66.9% of residual variance is 0-3 Hz slow dynamic-timbre coupling and 21.9% is 3-9 Hz vibrato modulation.
```

## Verifier Notes
Verified exact match to controls_used.json active_log_mel_db across all 6 flagship demos to 0.000 dB.
