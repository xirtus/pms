# pms-sax-timbre-iowa-mis-2026-12-16

- **Timestamp:** `2026-12-16T21:32:00Z`
- **Teacher:** `google/gemini-frontier` (`cot_access=summary`, `effort=n/a`)
- **Domain:** `rust-dsp-physical-modeling`
- **Verifier:** `PASS` via `cargo_test` (repaired=False)

## Task
Reshape TenorSax and AltoSax harmonic spectrum in pms-education/src/reed.rs to match real anechoic Iowa MIS Saxophone at mf while preserving dynamic ff bloom and all reed tests.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Measured baseline TenorSax and AltoSax A4 mf/ff against Iowa MIS AltoSax_vib_A4_mf.wav and ff.wav via band-integrated FFT. Root cause of 15-20 dB excess brightness across H3..H8 at mf: expr_lp was wide open (12.85 kHz AltoSax, 5.74 kHz TenorSax at CC11=90), hole_lp was bypassed (x[46]==0), fitted rad[4] boosted 3.5-3.7 kHz by +10/+15 dB, and in-loop visco_s2 was only active for TenorSax above 5.6 kHz.
**Action:**
```
Analyze Iowa MIS and baseline pms_bench renders for tenor_sax and alto_sax at A4 mf and ff.
```
**Observation:**
```
Iowa mf: H2=-11.8, H3=-24.3, H4=-24.9, H5=-25.2, H6=-30.4, H7=-37.0, H8=-39.0 dB. BASE Tenor mf: H2=-4.9, H3=-11.2, H4=-14.9, H5=-6.6, H6=-14.7, H7=-14.7, H8=-24.8 dB. BASE Alto mf: H2=-9.1, H3=-8.1, H4=-12.4, H5=-17.9, H6=-23.4, H7=-19.8, H8=-25.2 dB.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Pass 1: Deepened dynamic in-loop visco_s2 for both TenorSax and AltoSax, pulled down expr_lp (200-240 Hz base + 2200-2600 Hz dynamic span), and enabled existing hole_lp as a 2-pole lowpass. Pass 1 improved Tenor mf dramatically, but 2-pole LP crushed H6/H8 (-43/-50 dB) while leaving Alto H3 at -13.7 dB. Switched hole_lp to a dynamic woody high-shelf (Q=0.65, 1050-1100 Hz base, -14.5/-15.5 dB pp opening to -5.0/-3.5 dB ff) to attenuate H3..H8 uniformly without crushing upper partials.
**Action:**
```
Edit src/reed.rs (visco_s2, hole_lp high-shelf, expr_lp) and re-measure via pms_bench.
```
**Observation:**
```
NEW Tenor A4 mf: H2=-11.0, H3=-20.0, H4=-30.2, H5=-24.7, H6=-36.5, H7=-35.4, H8=-47.2 dB. NEW Alto A4 mf: H2=-15.5, H3=-16.9, H4=-27.5, H5=-32.8, H6=-44.7, H7=-39.8, H8=-47.1 dB. Tenor ff opened smoothly to H2=-9.2, H3=-10.7 dB (matching Iowa ff H2=-10.2, H3=-10.8 dB).
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Ran full-range every_note_speaks_in_tune_at_every_dynamic and caught a single failure: alto_sax 83 (B5=987.8 Hz) pp was -5.6 cents with rms=0.00163. Diagnosed that at pp on the highest palm-key note, expr_lp (228 Hz) + hole_lp (1286 Hz) attenuated the 987.8 Hz fundamental by ~18 dB into the breath-noise floor, biasing pitch estimation. Clamped expr_fc >= 1.15*f0, hole_lp fc >= 1.8*f0, and tapered visco_s2 wall loss above 660 Hz (physically proportional to bore length ~1/f0). Leaves A4 (440 Hz) spectra unchanged while restoring clean fundamental radiation on MIDI 83 pp.
**Action:**
```
Add f0-tracking lower bounds on expr_lp and hole_lp and high-register bore-loss taper on visco_s2 in src/reed.rs.
```
**Observation:**
```
All tests passed (sax_slurs, register_hysteresis, breath_motion, and every_note_speaks_in_tune_at_every_dynamic) with identical target-matching A4 mf/ff spectra.
```
