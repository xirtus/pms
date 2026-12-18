# pms_flugelhorn_brass_embouchure_rescue_20261218

- **Timestamp:** `2026-12-18T04:40:00Z`
- **Teacher:** `google/antigravity-frontier` (`cot_access=summary`, `effort=n/a`)
- **Domain:** `physical-modeling-synthesis`
- **Verifier:** `PASS` via `cargo_test_trumpet_31_and_flugelhorn_sub4db` (repaired=False)

## Task
Flugelhorn Brass-Embouchure Rescue based on live musician feedback (modeled too much like an open-jet flute instead of a pressurized brass cup embouchure): restored firm brass lip closure, 2-DOF transverse lip stretch, deep conical-V cup Helmholtz resonance (935 Hz), conical throat/flare (1385/1865 Hz), and wide conical bell velvet rolloff (>3.5 kHz) strictly gated to BbFlugelhorn/EbFlugelhorn.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Diagnosed that softening X_BB_FLUGEL lip closure (X_COLL=8.2, X_SOFT=0.0092) turned the excitation sinusoidal like a flute (Bb4 H2=-8.6, H3=-11.2, H4=-24.0 vs real -0.6/-3.0/-10.1 dB). Upgraded X_BB_FLUGEL/X_EB_FLUGEL to firm brass lip closure + register-tracked conical-V cup & flare resonances + velvet >3.5 kHz shelf inside bell_rad_eq, keeping BbTrumpet bit-exact.
**Action:**
```
src/trumpet.rs (+33/-15 lines) + cargo test --release --lib trumpet::tests + live 95s pms_bench render + loudness-matched export
```
**Observation:**
```
31/31 trumpet::tests pass; BbTrumpet max_abs_diff = 0.000000e+00 (bit-exact); Bb4 t=4.00s H2 -8.63->-2.77 dB (+5.86), H3 -11.16->-5.50 dB (+5.66), H4 -24.04->-13.12 dB (+10.92); full 95s flugelhorn_feels_so_good broke under 4.0 dB: 4.034->3.971 dB (clk68/15 = 0/0, max_d2 = 0.01917, full-clip H2/H1 = -8.1 dB exact match to real -8.1 dB).
```
