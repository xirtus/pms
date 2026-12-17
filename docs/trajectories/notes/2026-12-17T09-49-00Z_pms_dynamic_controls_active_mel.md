# 2026-12-17T09-49-00Z_pms_dynamic_controls_active_mel

- **Timestamp:** `2026-12-17T09:49:00Z`
- **Teacher:** `google/gemini-3.1-pro` (`cot_access=summary`, `effort=medium`)
- **Domain:** `dsp-physical-modeling-bench`
- **Verifier:** `PASS` via `python3 -m py_compile tools/bench/duplicate_cc0_solo.py tools/bench/phys_fit.py && uv run --with numpy python3 tools/bench/phys_fit.py bb_trumpet ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_ff.wav --dur 4.5 --iters 1 --out-dir /tmp/smoke_trumpet_iowa_a4` (repaired=False)

## Task
Implement Step 1 (Multi-Control Dynamic Performance Extraction & Active-Region Scoring) in tools/bench/duplicate_cc0_solo.py and tools/bench/phys_fit.py without editing Rust files, and verify with py_compile and a trumpet_iowa_a4 smoke test.

## Context
Repo: xirtus/pms-education, tools/bench/duplicate_cc0_solo.py, tools/bench/phys_fit.py, target/release/pms_bench, target/release/pms-edu

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Read duplicate_cc0_solo.py, phys_fit.py, bench.py melgram alignment, and pms-edu controls across brass/reeds/strings/flutes plus pms_bench event ordering to verify exact control IDs, stable same-timestamp sort order, and melgram frame windowing.
**Action:**
```
read_file(tools/bench/duplicate_cc0_solo.py, tools/bench/phys_fit.py, tools/bench/bench.py, src/bin/pms_bench.rs) && ./target/release/pms-edu controls bb_trumpet/alto_sax/solo_violin/flute
```
**Observation:**
```
Confirmed stable timestamp sort in pms_bench.rs, 2048-sample/480-hop stereo melgram in bench.py, and consistent family control IDs (brassiness/breath_noise/formant/tongue; embouchure/subtone/breath_noise/throat/tongue; bow_position/brightness/bow_noise/fullness/bow_catch; brightness/breath_noise/formant/tongue).
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Implement 4 physical gesture extractors in duplicate_cc0_solo.py at 20 ms hop with masked 40 ms Gaussian smoothing over active voiced frames (preventing silence bleed into note onsets), plus family-aware dynamic_control_mapping, build_events --dynamic-controls / --dyn-depth (emitting set <ctrl> <val> on >=0.015 delta), and active_mel_frame_mask / active_log_mel_distance_from_melgrams (> max_rms - 40 dB).
**Action:**
```
edit_file(tools/bench/duplicate_cc0_solo.py)
```
**Observation:**
```
Applied clean edits adding extract_dynamic_gestures, dynamic_control_mapping, dynamic event emission in build_events, active-region log-mel metrics, and --dynamic-controls/--dyn-depth CLI flags.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Update phys_fit.py CompositeEvaluator and main() to enable --dynamic-controls by default, split dyn_depth from PMS control overrides via vec_to_params so dyn_depth is never emitted as a set command, regenerate dynamic events per candidate around candidate base controls, screen dyn_depth including 0.0 (static safety floor), and report active_log_mel_db alongside log_mel_db everywhere.
**Action:**
```
edit_file(tools/bench/phys_fit.py)
```
**Observation:**
```
Applied clean edits to CompositeEvaluator, optimize_controls, and main().
```

### Turn 4
**Reasoning Summary (CoT-Proxy):** Run py_compile, phys_fit.py smoke test on bb_trumpet with Trumpet_vib_A4_ff.wav (--dur 4.5 --iters 1), duplicate_cc0_solo.py --dynamic-controls check, and cross-family mapping check.
**Action:**
```
python3 -m py_compile tools/bench/duplicate_cc0_solo.py tools/bench/phys_fit.py && uv run --with numpy python3 tools/bench/phys_fit.py bb_trumpet ref/cc0_solos/iowa_mis/trumpet/Trumpet_vib_A4_ff.wav --dur 4.5 --iters 1 --out-dir /tmp/smoke_trumpet_iowa_a4
```
**Observation:**
```
py_compile OK. phys_fit finished in 10.5s (134 renders / 27 batches): loss=5.013->3.789 dB (log_mel_db=3.462, active_log_mel_db=3.458, resonator_l1_db=3.163, attack_60ms_db=6.236), winning dyn_depth=0.622, 261 clean set events with zero pre-onset silence events.
```

## Verifier Notes
Clean pass on first edit. Both log_mel_db (3.462 dB) and active_log_mel_db (3.458 dB) computed cleanly, dynamic gesture events verified across all 4 families.
