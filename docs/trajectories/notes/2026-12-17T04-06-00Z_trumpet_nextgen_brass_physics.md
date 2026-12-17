# 2026-12-17T04-06-00Z_trumpet_nextgen_brass_physics

- **Timestamp:** `2026-12-17T04:06:00Z`
- **Teacher:** `google/gemini-3-pro` (`cot_access=summary`, `effort=medium`)
- **Domain:** `rust-dsp-physmod`
- **Verifier:** `PASS` via `cargo test --release --lib trumpet::tests -- --nocapture && pms_bench 6-instrument d2>0.25 crackle check` (repaired=True)

## Task
Implement next-gen brass physics breakthroughs in src/trumpet.rs: 2-formant VocalTractZvt folded into Citardauq Bernoulli solver, unitary 2x2 Householder valve scattering (valve_unitary_scatter), 3-pole sqrt(s) diffusive viscothermal bore damping with exact phase compensation + Levine-Schwinger bell nuance & bell_rad_eq warmth (-6.5 dB -> -3.5 dB).

## Context
Repo: xirtus/pms (/Users/xmacbookm5/Projects/pms-education), file: src/trumpet.rs, 2x oversampled 96 kHz physical modeling brass synth (15 BrassKind instruments).

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Read PHYSMOD_MATH_AND_REPOS.md Sections 1 & 3 and full src/trumpet.rs; run baseline release tests. Derive exact ZDF coupling for VocalTractZvt into cup/lip Bernoulli solve (p_mouth_eff = gam - p_vt_hist, r_tot = mp_a + r_vt_inst, Citardauq root), exact all-pass unitary Householder valve bypass loop H(z) = (c + z^-D)/(1 + c z^-D) with prefilled slide rings on shortening, and exact trapezoidal 3-pole diffusive sqrt(s) viscothermal filter with closed-form phase lag atan2(Im_D, Re_D) verified to 1e-15 rad in Python.
**Action:**
```
edit_file(src/trumpet.rs) adding VocalTractZvt<2>, valve_unitary_scatter + valve_fwd/valve_back rings, Viscothermal3Pole, svf_ls_lag + BELL_LS_NU=0.12, bell_rad_eq -3.5 dB warmth, and 3 unit tests.
```
**Observation:**
```
Initial compile caught missing f64 type annotation on f_poles array; fixed immediately. First full test run passed 16/17 tests; only double_bass_trombone note 65 ff failed at -55.7 cents.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Diagnosed double_bass_trombone note 65 ff via pms_bench WAV analysis: note started at -4.9 cents at t=0.1s then dropped to -56.4 cents at t=0.5s. Root cause: X_DBL_BASS_TBN has X_STEEP=22.39 and period=274.9 ticks; symmetric +-0.80 slew clamp on adv forced rise+fall=270 ticks (full-period slew-limited triangle wave lagging the bore). Relaxing downward adv clamp to self.adv - 0.95 still guarantees strictly monotone emission time (dt_e >= 0.05 > 0) while eliminating the nonlinear phase lag.
**Action:**
```
edit_file(src/trumpet.rs) changing adv downward clamp to self.adv - 0.95 and re-running every_catalog_note_speaks_in_tune_at_every_dynamic + pms_bench 6-instrument stress check.
```
**Observation:**
```
All 17 tests passed (worst pitch error 7.2 cents at bass_tuba note 40 pp). Stress test at cc11=127, brassiness=1.0 showed bb_trumpet valve dip improved from -17.51 dB to -2.23 dB, but caught d2 spikes at transition timestamps on tenor_trombone (0.355563s, d2=0.3875) and c_trumpet (0.705208s, d2=0.2543).
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Root-caused the transition-timestamp d2 spikes: on shortening transitions (!valve_lengthen_f), valve_fwd prefilled from self.fwd.lin(d_min + k) without subtracting current self.adv, causing an instantaneous step jump in pf equal to adv samples on tick 0 of the transition. Subtracting self.adv in the valve_fwd shortening prefill eliminated the step discontinuity completely.
**Action:**
```
edit_file(src/trumpet.rs) updating valve_fwd shortening prefill to (d_min + k - self.adv).clamp(1.0, max_r) while keeping adv clamp [-0.95, +0.85], then ran cargo test --release --lib trumpet::tests -- --nocapture and pms_bench 6-instrument crackle/valve-dip verification.
```
**Observation:**
```
17 passed; 0 failed (worst pitch error 7.2 cents at bass_tuba note 40 pp). All 6 pms_bench stress clips (bb_trumpet, c_trumpet, tenor_trombone, double_bass_trombone, french_horn_f, bass_tuba at cc11=127, brassiness=1.0) had nonfin=0 and spikes(d2>0.25)=0, with bb_trumpet valve_dip(F4->Db4)=-2.23 dB, (Db4->F4)=-0.76 dB.
```

## Verifier Notes
17/17 release trumpet tests pass; worst catalog pitch error 7.2 cents; 0 crackle spikes (d2 > 0.25) across all 6 stress-tested brass instruments; Bb trumpet valve dip reduced from -17.51 dB to -2.23 dB.
