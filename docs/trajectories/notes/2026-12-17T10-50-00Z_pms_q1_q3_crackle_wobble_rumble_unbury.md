# 2026-12-17T10-50-00Z_pms_q1_q3_crackle_wobble_rumble_unbury

- **Timestamp:** `2026-12-17T10-50-00Z`
- **Teacher:** `google/gemini-4-neon` (`cot_access=summary`, `effort=high`)
- **Domain:** `rust-pms-physical-modeling`
- **Verifier:** `PASS` via `cargo_release_tests_and_6demo_phys_fit` (repaired=False)

## Task
Fix trumpet Iowa A4 crackle & Taps wobble, fix AltoSax +37 dB sub-fundamental rumble & wire 16-mode Iowa resonators, unbury 96-mode real violin body from all 4 legacy SWAM tables, and add baroque bow-change re-articulation detection.

## Context
Repo: xirtus/pms (/Users/xmacbookm5/Projects/pms-education)

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Diagnosed 4 root causes: (1) solo_violin was still buried under legacy SWAM tables in voicing_tables, phrase_curves, body_radiation, partial_balance; (2) alto_sax had +37.3 dB @ 315 Hz / +23.1 dB @ 630 Hz rumble (traced by Q2 ablation to 32-sample step-updated rad_disp_ap + subtone noise bleed); (3) trumpet_iowa_a4 slight crackle came from high-Q r=0.945 swept rad_diff_ap + unsmoothed 20ms set updates; (4) trumpet_taps wobble came from trim servo + BreathMotion fighting external pitch bend.
**Action:**
```
Fanned out 3 parallel agents (Q1 src/trumpet.rs, Q2 src/reed.rs + legacy tables, Q3 src/voicing_tables.rs + src/bowed_string.rs + duplicate_cc0_solo.py)
```
**Observation:**
```
All tests passed: trumpet 26/26 (worst 5.3c, 0 crackle, 5.3s Bb4 wobble 3.30c), reed 27/27 (200/315/630 Hz rumble down -41/-26/-19 dB), bowed_string 13/13, violin 3/3, voicing 10/10.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Rebuilt release binaries and re-ran phys_fit.py across all 6 flagship CC0 demos.
**Action:**
```
cargo build --release --bins && phys_fit.py across all 6 demos
```
**Observation:**
```
alto_sax_iowa_a4 dropped 8.61 -> 6.13 dB (active 5.95 dB, resonator 1.80 dB); tenor_sax_jazz hit all-time best 4.72 dB / 1.23 dB resonator; violin_bach held 0.90 dB resonator purely on the unburied 96-mode body with baroque bow-change re-articulations; trumpet_iowa_a4 crackle-free at 4.15 dB / room=0.0.
```
