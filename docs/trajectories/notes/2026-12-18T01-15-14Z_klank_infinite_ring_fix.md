# 2026-12-18T01-15-14Z_klank_infinite_ring_fix

- **Timestamp:** `2026-12-18T01:15:14Z`
- **Teacher:** `google/gemini-4-hydrogen` (`cot_access=summary`, `effort=high`)
- **Domain:** `rust-dsp-percussion`
- **Verifier:** `PASS` via `CARGO_TARGET_DIR=/tmp/pms_klank_fix cargo test --release --lib klank && RUST_MIN_STACK=16777216 CARGO_TARGET_DIR=/tmp/pms_klank_fix cargo test --release --lib drums` (repaired=True)

## Task
Root-cause and permanently fix infinite 2115.2 Hz / 1054.7 Hz ringing in KlankPreset::BronzeCrash, audit all 24 KlankPreset variants in src/klank.rs and all DrumKitPreset notes in src/drums.rs, and add all_klank_presets_decay_cleanly_without_infinite_ringing regression test.

## Context
Repo: pms-education, module: src/klank.rs (24 KlankPreset variants), src/drums.rs (5 DrumKitPreset kits)

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Reproduce infinite self-oscillation on BronzeCrash and audit all 24 KlankPreset variants across 44.1/48/96 kHz plus all 5 DrumKitSynth kits in src/drums.rs.
**Action:**
```
Ran diagnostic decay audits across KlankPreset::ALL (44.1/48/96 kHz, single + 4-hit + 8-hit bursts, vel 40..127) and DrumKitSynth::KITS (notes 35..=57).
```
**Observation:**
```
BronzeCrash locked permanently at -11.4 to -15.7 dBFS (pk 1054.7, 2116.8/2121.1, 3175.8 Hz at 48k); TightHiHat locked at -38.8 dBFS (2964.8/1488.3 Hz); MalletRide hung to -29.9 dBFS at 8-9s (820.3 Hz); WireBrushSnare sustained indefinitely at -41.3 dBFS. All DrumKitSynth kits/notes decayed cleanly (<=-60.5 dBFS by 3-4s, <=-93.9 dBFS by 6-7s).
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Diagnose mathematical root causes in Klank resonator feedback loop: non-passive harm_dl feedback injection on even harmonics 2k*f0, unnormalized 18 Hz DcBlocker gain > 1.0, missing per-line T60 gain on secondary FDN lines, unbounded Macro 6 feedback, WireBrushSnare noise_sustain > 0, and MalletRide excessive noise_decay_ms.
**Action:**
```
Computed loop pole gain at 48 kHz and inspected src/klank.rs + src/dsp.rs.
```
**Observation:**
```
With harm_pitch_ratio=0.50 and default harm_mix=0.18, harm_dl injected +0.006480 into orthogonal FDN wg_coupled while unnormalized DcBlocker added +0.001178 (2/(1+r)=1.001178 at Nyquist), exceeding loop loss 1-g_main=0.003892 on BronzeCrash (open-loop max 1.003762 > 1.0) and driving tanh-saturated limit cycles.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Make resonator loop strictly passive by moving harm_dl strictly feedforward, normalizing DcBlocker, computing exact per-line g_m1_a/b and g_m2_a/b gains, clamping passive Macro 6 eff_res_feedback to [-0.998, 0.998], and clearing noise_sustain/excess noise_decay on WireBrushSnare and MalletRide.
**Action:**
```
Patched src/klank.rs resonator loop and presets, then ran cargo test --release --lib klank.
```
**Observation:**
```
All infinite ringing eliminated, but eight_hit_roll_crash_buildup_vs_snare_saturation failed (+1.47 dB < +4.0 dB) because linear diffuser interpolation droop and SvfModalBand Q<=650 previously masked true cymbal wash (earlier +8.5 dB depended on runaway instability).
```

### Turn 4
**Reasoning Summary (CoT-Proxy):** Fix SvfModalBand high-Q modal preservation (Q<=12000, sqrt(Q).min(48)), upgrade diffuser interpolation to read_cubic with Schroeder allpass group-delay compensation, rebalance BronzeCrash timbre/headroom, and replace diagnostic test with permanent all_klank_presets_decay_cleanly_without_infinite_ringing.
**Action:**
```
Edited src/klank.rs and ran klank + drums release test suites with CARGO_TARGET_DIR=/tmp/pms_klank_fix.
```
**Observation:**
```
klank tests: 15 passed, 0 failed (BronzeCrash 8-hit buildup +4.46 dB, pk48 -10.42 dBFS, 4-5s -70.2 dBFS, 8-9s -136.3 dBFS, KettleTimpani pk48 -5.79 dBFS). drums tests: 9 passed, 0 failed.
```

## Verifier Notes
Post-removal of unstable harm_dl feedback exposed passive cymbal wash droop in SvfModalBand/diffuser (eight_hit_roll +1.47 dB), repaired by passband/allpass physics fixes (+4.46 dB buildup) and verified across all 24 presets and 44.1/48/96 kHz.
