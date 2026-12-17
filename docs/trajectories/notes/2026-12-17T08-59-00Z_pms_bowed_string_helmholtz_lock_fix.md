# 2026-12-17T08-59-00Z_pms_bowed_string_helmholtz_lock_fix

- **Timestamp:** `2026-12-17T08:59:00Z`
- **Teacher:** `google/gemini-3.1-pro` (`cot_access=summary`, `effort=medium`)
- **Domain:** `rust-pms-physical-modeling`
- **Verifier:** `PASS` via `cargo_tests_and_phys_fit_solo_violin` (repaired=False)

## Task
Diagnose and fix subharmonic scratchiness and Helmholtz slip-stick breakdown on solo_violin (Bach Partita No. 2 Allemande) in src/bowed_string.rs while preserving thermal rosin softening, 3-tap bow-ribbon rounding, and passive 2x2 dual-polarization bridge coupling.

## Context
Repo: xirtus/pms (/Users/xmacbookm5/Projects/pms-education), module: src/bowed_string.rs, benchmark: tools/bench/phys_fit.py solo_violin against bach_partita2_allemande_u87.wav.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Inspected git diff of src/bowed_string.rs around ThermalElastoPlasticRosin::step_wave_coupled, read_ribbon/RIBBON_WEIGHTS, and bridge_scatter_2x2, and measured the broken violin_bach render. Identified three coupled bugs causing subharmonic breakdown: (1) step_wave_coupled ignored torsion admittance g = 1 + rho*a (~1.35) during sticking, driving f_ep toward raw d instead of f_target = d/g (35% positive torsional feedback), while low s0 = sigma_0*dt (~0.22-0.57) plus plastic yielding alpha > 0 collapsed z during sticking and falsely heated rosin via d - f_ep instead of d - g*f_ep; (2) read_ribbon used linear interpolation at fractional w inside the string feedback loop and read DelayLine::read_cubic down to 1.5 where d_int=1 leaks the oldest buffer slot; (3) bridge_scatter_2x2 algebra was exact and passive, but 0.35*wolf_vel over-pumped vertical polarization on Bb4 (466 Hz).
**Action:**
```
git diff -- src/bowed_string.rs && read_file(src/bowed_string.rs, src/dsp.rs) && python3 octave/env_corr audit on broken out/pms_demos/violin_bach/02_pms_duplicate.wav
```
**Observation:**
```
Confirmed broken baseline: composite_loss=6.473 dB (baseline 7.980 dB), log_mel_db=7.389 dB, 125 Hz=+8.56 dB, env_corr=0.5756, phys_fit forced bow_pressure=0.050, bow_position=0.000, bow_noise=0.914.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Rewrote ThermalElastoPlasticRosin::step_wave_coupled to track the exact torsion-coupled equilibrium f_target = d/g with convex, unconditionally passive elasto-plastic relaxation (stiff elastic pre-sliding a_eff = a_soft*(1 + 0.25*(1 - alpha)) below breakaway z_ba, relaxing smoothly to a_soft at corner transitions) and true interface slip heating p_fric = |f_ep * (d - g*f_ep)|. Upgraded read_ribbon to 4-point cubic Lagrange at delays (1.0, 1.0+w, 1.0+2w) with DelayLine reads clamped >= 2.0 and audio-rate smoothed ribbon_w_cur. Balanced mu_0/mu_min to 0.34/0.25 around MU_D=0.30 and toned vertical wolf cross-feed to 0.15*wolf_vel.
**Action:**
```
edit_file(src/bowed_string.rs) && cargo test --lib bowed_string && cargo build --release --bin pms_bench && phys_fit.py solo_violin
```
**Observation:**
```
Caught initially building pms-bench instead of pms_bench (underscore); after building pms_bench, baseline log_mel_db immediately dropped 8.875 -> 6.787 dB and fitted loss dropped 6.473 -> 5.829 dB (log_mel_db=6.474, resonator_l1_db=4.089, 125 Hz=+1.80 dB, env_corr=0.6989, bow_pressure=0.500, bow_position=0.280, bow_noise=0.500).
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Tested mel-only vs composite weighting and ribbon weighting ablation ([0.15,0.70,0.15] vs [0.10,0.80,0.10] vs [0.08,0.84,0.08]). Observed larger side-tap weight 0.15 raised 125 Hz (+3.80 dB) and lowered env_corr, whereas [0.08, 0.84, 0.08] with stiff pre-sliding (1 + 0.25*(1-alpha)) and trimmed 550 Hz boxiness (-3.8 dB) achieved the cleanest Helmholtz lock (125 Hz=+1.10 dB) and lowest composite & resonator error while keeping all voicing unit tests passing. Added helmholtz_lock_stays_clean_without_subharmonics_on_fast_passages unit test.
**Action:**
```
edit_file(src/bowed_string.rs) && cargo test --release --lib bowed_string && cargo test --release --lib violin && cargo build --release --bin pms_bench && phys_fit.py solo_violin
```
**Observation:**
```
All 11 bowed_string and 3 violin tests passed in debug and release. phys_fit achieved composite_loss=5.763 dB (log_mel_db=6.462 dB, resonator_l1_db=4.007 dB, attack_60ms_db=6.713 dB), 125 Hz=+1.10 dB, env_corr=0.6914 (50ms) / 0.6795 (20ms), d2_spikes=0, bow_pressure=0.535, bow_position=0.257, bow_noise=0.442.
```
