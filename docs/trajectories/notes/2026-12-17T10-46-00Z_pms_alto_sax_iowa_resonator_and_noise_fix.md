# 2026-12-17T10-46-00Z_pms_alto_sax_iowa_resonator_and_noise_fix

- **Timestamp:** `2026-12-17T10:46:00Z`
- **Teacher:** `google/gemini-3.1-pro` (`cot_access=summary`, `effort=medium`)
- **Domain:** `rust-dsp-physical-modeling`
- **Verifier:** `PASS` via `cargo test --release --lib reed::tests && cargo test --lib voicing` (repaired=True)

## Task
Neutralize legacy SWAM curves for alto_sax and solo_violin in phrase_curves.rs, body_radiation.rs, and partial_balance.rs; eliminate alto_sax sub-fundamental noise rumble (+37.3 dB @ 315 Hz / +23.1 dB @ 630 Hz) and smooth dynamic set controls (~15 ms); wire the fitted 16-mode Iowa Alto Sax resonator into src/reed.rs.

## Context
Repo: xirtus/pms-education; edited src/phrase_curves.rs, src/body_radiation.rs, src/partial_balance.rs, src/reed.rs.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Inspect legacy SWAM tables in phrase_curves.rs, body_radiation.rs, partial_balance.rs, fitted_resonators.json (alto_sax_iowa.pole_residue_rad, 0.0103 dB L1 fit), and src/reed.rs; measure exact spectral residual of PMS alto_sax_iowa_a4 vs real Iowa MIS AltoSax_vib_A4_mf.wav.
**Action:**
```
read_file(phrase_curves.rs, body_radiation.rs, partial_balance.rs, fitted_resonators.json, reed.rs) && python3 spectral Goertzel comparison
```
**Observation:**
```
Confirmed +28.5 dB @ 200 Hz, +35.5 dB @ 315 Hz, +23.3 dB @ 630 Hz rumble vs real Iowa MIS A4; pole_residue_rad matches 0.0103 dB L1 fit with 16 Jury-stable bilinear sections (rms_pb = 0.4901 across 44.1/48/96 kHz).
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Neutralize alto_sax and solo_violin to &[] in phrase_curves.rs, body_radiation.rs, and partial_balance.rs (leaving tenor_sax untouched). Implement zero-alloc, Jury-stable 16-mode AltoSaxIowaResonator (0 dB passband RMS normalized), ~15 ms smoothers for embouchure/throat/subtone/breath_noise/reed_strength, post-AM HPFs at max(180 Hz, 0.78*f0), and capped subtone noise in src/reed.rs.
**Action:**
```
edit_file(phrase_curves.rs, body_radiation.rs, partial_balance.rs, reed.rs) && cargo test --release --lib reed::tests
```
**Observation:**
```
25/26 passed (all notes/dynamics in tune); AltoSax A4 mf H3 sat at -32.6 dB because AltoSaxIowaResonator (-16.5 dB @ H3 re H1) stacked on choked bore visco_s2 and expr_lp.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Relax AltoSax bore visco_s2 and expr_lp and add physical conical-bore radiation pre-emphasis (~740 Hz high-shelf) feeding AltoSaxIowaResonator; add unit test probing 200/315/630 Hz noise floor at subtone=0.95 and 4-case ablation across subtone/breath_noise/breath_motion.
**Action:**
```
edit_file(src/reed.rs) && cargo test --release --lib reed::tests::alto_sax_iowa_resonator_noise_floor_and_control_smoothing_work -- --nocapture
```
**Observation:**
```
4-case ablation revealed the hidden root cause of the remaining -45.4 dB @ 315 Hz / -40.1 dB @ 630 Hz rumble: turning off breath_motion dropped 200/315/630 Hz from -60.9/-45.4/-40.1 dB to -88.5/-72.6/-77.3 dB because rad_disp_ap stepped every 32 samples while rad_comp_dl slewed with 4.5 ms lag, plus fast jit_cur modulation in update_rad_partial_dance.
```

### Turn 4
**Reasoning Summary (CoT-Proxy):** Slew disp_ap and rad_disp_ap coefficients per sample in lockstep with rad_dtau_cur, remove fast jit_cur from AltoSax rad_disp_ap, trim AltoSax radiation pre-emphasis to 3.4 + 10.5*dyn_open dB so H1..H12 align tightly with Iowa MIS A4, and run full verification suites.
**Action:**
```
edit_file(src/reed.rs) && cargo test --release --lib reed::tests -- --nocapture && cargo test --lib voicing
```
**Observation:**
```
reed::tests: 27 passed, 0 failed (AltoSax A4 mf H1=0.0 H2=-13.5 H3=-20.0 H4=-30.3; subtone=0.95 noise floor 200Hz=-87.2 315Hz=-65.1 630Hz=-62.3 dB re H1; H6=-30.6 H8=-44.2 H10=-55.4 H12=-60.9). voicing: 10 passed, 0 failed.
```

## Verifier Notes
27/27 reed::tests (release) and 10/10 voicing tests passed cleanly after final edit.
