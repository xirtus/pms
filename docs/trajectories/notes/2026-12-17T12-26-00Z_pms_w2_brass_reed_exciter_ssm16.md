# 2026-12-17T12-26-00Z_pms_w2_brass_reed_exciter_ssm16

- **Timestamp:** `2026-12-17T12:26:00Z`
- **Teacher:** `google/gemini-frontier` (`cot_access=summary`, `effort=medium`)
- **Domain:** `rust-dsp-physical-modeling`
- **Verifier:** `PASS` via `cargo test --release --lib trumpet::tests && cargo test --release --lib reed::tests` (repaired=True)

## Task
Wave 2 Agent 1: Repair Alto Sax 311Hz/1094Hz and Bb Trumpet 2-10kHz residual band leaks in src/reed.rs & src/trumpet.rs, and wire + strictly generalization-gate Moonshot 3 ExciterSSM-16.

## Context
Repo: pms-education; owned files: src/reed.rs, src/trumpet.rs, tools/diff_fit/train_exciter_ssm.py

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Forensic FFT and control ablation on AltoSax A4 mf revealed the +8.6 dB 311 Hz sub-f0 leak came from two distinct modulation sideband mechanisms: (1) OnePole::set_cutoff clamped vt_lp1(2.6Hz)/vt_lp2(3.8Hz)/jit_lp(4.5Hz) to 10 Hz, injecting +31 dB of 30-200 Hz FM noise; (2) p.formant_shift was unsmoothed so 20 ms (50 Hz) trajectory steps rebuilt all 16 modal biquads of AltoSaxIowaResonator at 50 Hz, creating exact 440-46/93/144 Hz sidebands. Also AltoSax breath_bp(2600Hz) + 0.10*x[21] starved the real ~1100 Hz reed-jet air floor.
**Action:**
```
Added SlowLp2 (unclamped 2-pole sub-4Hz smoother), 45 ms formant_shift_smooth, damped AltoSax tune_c pitch servo, 4th-order pitch-tracked air HPF (1.85*f0 + 2.20*f0) with 1140 Hz Q=2.1 breath_bp + 2.40*x[21] turbulence, and trimmed fitted(AltoSax) 906.9 Hz from +1.5 to -0.8 dB in src/reed.rs.
```
**Observation:**
```
alto_sax_iowa_a4 active_log_mel_db dropped 2.392 -> 1.999 dB (-0.393 dB); 311 Hz bias +8.6 -> +1.2 dB, 604 Hz +3.4 -> +0.2 dB, 1094 Hz -5.7 -> -1.7 dB, max_d2=0.0110, 0 spikes.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Side-by-side 48-band comparison of trumpet_iowa_a4, trumpet_jazz, and trumpet_taps revealed static bell EQ overshot taps/jazz at 5-7 kHz and shrank taps n_bands (46->41) when rolling off >8.4 kHz statically, whereas dynamic ff-gated brilliance (ff_u = clamp((flare_db_smooth - 2.0)/3.8, 0, 1)) plus connected-phrase 2.45/3.18 kHz bell alignment improved all 3 trumpet demos simultaneously.
**Action:**
```
Updated bell_rad_eq[2..4] with ff_u-gated 3.9 kHz (+2.0 dB), 6.15 kHz (+4.6 dB), 8.4 kHz shelf (-7.5 dB) and expanded phrase_eq to 5 sections (+2450 Hz Q=2.2 -4.0 dB, +3180 Hz Q=2.3 +4.0 dB) in src/trumpet.rs.
```
**Observation:**
```
Pure-physics Trumpet active_log_mel_db dropped on all 3 demos: trumpet_iowa_a4 2.194 -> 1.978 (-0.216 dB), trumpet_jazz 3.617 -> 3.555 (-0.062 dB), trumpet_taps 4.501 -> 4.460 (-0.041 dB), 0 spikes.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Wired zero-allocation ExciterSsm16 + exact causal 8-ch ExciterFeatureState + exciter_ssm control into TrumpetVoice and ReedVoice, upgraded train_exciter_ssm.py for multi-clip live-amplitude per-sample-f0 training with unseen holdout gating. AltoSax SSM overfit unseen 25% tail (+0.175 dB single-clip, +0.246 dB multi-dynamic) -> KILLED (kept identity_zero default 0.0). BbTrumpet SSM improved all 5 clips including unseen 30% jazz tail, unseen taps, unseen A4_mf (-0.618 dB), and unseen G4_mf (-0.450 dB) -> KEPT (embedded 11,340 B const, default 1.0).
**Action:**
```
Embedded BB_TRUMPET_EXCITER_SSM16 in src/trumpet.rs (default exciter_ssm=1.0), kept identity_zero (default 0.0) in src/reed.rs, repaired AltoSax wet extended-rest room send x[56] (1.5->1.15) after release_rest_air test caught -73.87 dBFS, and ran full release test suites.
```
**Observation:**
```
Live compiled Rust: trumpet_iowa_a4 2.194 -> 1.852 (-0.342 dB), trumpet_jazz 3.617 -> 3.493 (-0.124 dB, unseen 30% tail 3.773 -> 3.729), alto_sax_iowa_a4 2.392 -> 1.999 (-0.393 dB), 0 spikes. cargo test --release --lib trumpet::tests (27/27 ok) && reed::tests (28/28 ok).
```

## Verifier Notes
27/27 trumpet::tests and 28/28 reed::tests passed after repairing AltoSax extended-rest room send x[56] (1.5 -> 1.15); live Rust pms_bench verified all 5 brass/reed demos + unseen holdouts with 0 crackle spikes and 8.565e-17 Python<->Rust ExciterSSM-16 parity.
