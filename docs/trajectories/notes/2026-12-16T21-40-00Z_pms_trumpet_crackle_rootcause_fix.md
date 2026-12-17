# 2026-12-16T21-40-00Z_pms_trumpet_crackle_rootcause_fix

- **Timestamp:** `2026-12-16T21-40-00Z`
- **Teacher:** `google/gemini-4-neon` (`cot_access=summary`, `effort=medium`)
- **Domain:** `rust-pms-physical-modeling`
- **Verifier:** `PASS` via `cargo_test_and_zero_crackle_spikes` (repaired=False)

## Task
Diagnose and eliminate severe intermittent crackling on bb_trumpet in src/trumpet.rs.

## Context
Repo: xirtus/pms (/Users/xmacbookm5/Projects/pms-education)

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Measured 402 second-derivative spikes (>0.25) in trumpet/02_pms_duplicate.wav. First fixed beta=2.0 hard-clamped (-1.8..1.8) flare shaper to smooth C-infinity tanh (beta<=0.48) and gentle 3-band bell_rad_eq, dropping spikes 402 -> 167.
**Action:**
```
edit_file(src/trumpet.rs) + isolate crackle on static D4 note
```
**Observation:**
```
Even a static D4 note at CC11=115 had 295 spikes spaced by exact multiples of D4 period (163 samples), proving intermittent shockwave folding in adv = steep_eff * v0.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Traced shockwave folding to stacked multipliers on self.steep (tube_len_scale * edge * centroid_mod * nl_gamma up to 2.7x over calibrated X_STEEP). Capped tube_len_scale <= 1.02, centroid_mod <= 1.05, and nl_gamma in [0.65, 0.98].
**Action:**
```
edit_file(src/trumpet.rs) && cargo build --release --bin pms_bench && cargo test --lib trumpet::tests::brassiness_steepening && duplicate_cc0_solo.py
```
**Observation:**
```
d2_spikes dropped 402 -> 0 (max_d2 0.543 -> 0.026 on Taps, 0.196 -> 0.012 on Iowa A4), log_mel_db on USAF Taps improved to 7.545 dB, test passed.
```
