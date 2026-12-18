# pms_flugelhorn_fixed_geometry_formants_20261218

- **Timestamp:** `2026-12-18T12:05:00Z`
- **Teacher:** `google/antigravity-frontier` (`cot_access=summary`, `effort=n/a`)
- **Domain:** `physical-modeling-synthesis`
- **Verifier:** `PASS` via `cargo_test_trumpet_31_gate_flugelhorn_0_and_fixed_geometry` (repaired=False)

## Task
Eliminate knob-twisting filter-sweep artifact at 0:19, 0:36, 0:59-1:03, and 1:16 on BbFlugelhorn by replacing f0-swept peaking biquads (2*f0/3*f0/4*f0) with fixed physical-geometry conical-V cup (920 Hz), throat (1480 Hz), and flare (2450 Hz) formants + 38 ms gain slewing + 28 ms timbre smoothing.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** User heard a knob-twisting clue at 0:36 and brief digital clues at 0:19, 0:59-1:03, and 1:16. Forensic inspection confirmed all 4 occurred where bell_rad_eq[2..4] swept center frequencies with 2*f0/3*f0/4*f0 at Q=1.85-2.60 with zero gain slew alongside 10-12/s formant/mouthpiece_depth swings. Replaced with fixed physical-geometry formants (920/1480/2450 Hz, Q=1.20-1.35) + 38 ms gain slewing + 28 ms c_fl_timbre smoothing strictly for BbFlugelhorn/EbFlugelhorn.
**Action:**
```
src/trumpet.rs (+36/-26) + cargo test --release --lib trumpet::tests + gate.py bb_flugelhorn + loudness-matched 95s render + mel_autopsy.py
```
**Observation:**
```
31/31 trumpet::tests PASS; BbTrumpet byte-exact (0.000000 diff); gate.py bb_flugelhorn issues=0; mel_autopsy 3.826 dB (eMAE 2.71->2.65, Vall 8.64->8.59, Harm 1.83 dB, 0 crackles); 0:36 p95 centroid dc/dt dropped 8186->6989 Hz/s (-15%), 0:19 centroid std 58->50 Hz (real 47 Hz), 1:16 centroid mean 1228 vs real 1226 Hz.
```
