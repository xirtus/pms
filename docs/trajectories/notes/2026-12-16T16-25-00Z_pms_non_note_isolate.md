# 2026-12-16T16-25-00Z_pms_non_note_isolate

- **Timestamp:** `2026-12-16T16:25:00Z`
- **Teacher:** `google/gemini-3.1-pro` (`cot_access=summary`, `effort=medium`)
- **Domain:** `python-dsp-validation`
- **Verifier:** `PASS` via `python3 -m py_compile tools/bench/non_note_isolate.py && uv run --with numpy python3 tools/bench/non_note_isolate.py isolate /Users/xmacbookm5/Projects/pms-education/out/astra_slices/solo_violin/raw_phrase.wav --out-dir /tmp/non_note_smoke` (repaired=True)

## Task
Create tools/bench/non_note_isolate.py with isolate/compare CLI, STFT HPR separation around tracked f0(t), interstitial & inflection metrics, py_compile check, and smoke test on solo_violin/raw_phrase.wav.

## Context
Repo: xirtus/pms-education, module: tools/bench

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Read tools/bench/bench.py, gate.py, and uncanny_gate.py to match zero-heavy-dep conventions (numpy + stdlib wave/json/argparse, bench.db, 16-bit PCM WAV writing).
**Action:**
```
read_file(tools/bench/bench.py, gate.py, uncanny_gate.py)
```
**Observation:**
```
Confirmed bench.load, bench.db, bench.f0_track conventions and 48 kHz stereo PCM WAV helpers.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Write tools/bench/non_note_isolate.py with centered STFT/iSTFT (n_fft=2048, hop=256, Hann COLA), frame-aligned autocorrelation f0(t) with parabolic peak refinement, smooth Gaussian harmonic mask (k=1..32, HWHM=max(25 Hz, 0.025*k*f0)), and 4 interstitial metrics.
**Action:**
```
write_file(tools/bench/non_note_isolate.py) && py_compile && isolate solo_violin/raw_phrase.wav
```
**Observation:**
```
Exact reconstruction (max err 4.16e-17), but release_count=0 because -25 dB threshold missed violin phrase dips (22 dB) and 95th-percentile r_ref was biased upward by bow-attack transients.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Switch harmonic and residual release references to symmetric active-frame medians minus 15 dB and re-verify py_compile + isolate smoke test.
**Action:**
```
edit_file(tools/bench/non_note_isolate.py) && py_compile && isolate solo_violin/raw_phrase.wav --out-dir /tmp/non_note_smoke
```
**Observation:**
```
Passed: residual_to_harmonic_db=-14.11 dB, taper_air_lag_ms=26.67 ms (2 releases), interstitial_floor_db=-87.21 dB, residual_centroid_hz=2561.5 Hz.
```

## Verifier Notes
Verified exact STFT/iSTFT reconstruction (4.16e-17), isolate mode, and compare mode.
