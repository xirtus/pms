# 2026-12-17T11-18-00Z_pms_invert_virtuoso

- **Timestamp:** `2026-12-17T11:18:00Z`
- **Teacher:** `google/antigravity` (`cot_access=summary`, `effort=medium`)
- **Domain:** `audio-inverse-rendering`
- **Verifier:** `PASS` via `python3 -m py_compile tools/bench/duplicate_cc0_solo.py tools/bench/invert_virtuoso.py && uv run --with numpy python3 tools/bench/invert_virtuoso.py + mel_autopsy.py` (repaired=True)

## Task
Upgrade tools/bench/duplicate_cc0_solo.py (latency pre-compensation, harmonic-comb sub-cent f0, zero-phase pb, reverberant tail extension) and implement tools/bench/invert_virtuoso.py closed-loop multi-control inverse-rendering pipeline.

## Context
Repo: pms-education, scope: tools/bench/duplicate_cc0_solo.py and tools/bench/invert_virtuoso.py

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Diagnosed all 6 demos using mel_autopsy.py and custom note/lag/pitch/drop diagnostics. Discovered shifting PMS earlier by 30 ms alone slashed tenor_sax_jazz >50c% from 14.3% to 1.8% and violin_bach from 11.0% to 3.4%, that tenor_sax_jazz note 0 starts at 10 ms (< latency_ms, requiring lead-in + exact sample trim), that 20 ms PB_ATTACK_HOLD_SEC + 25 ms causal EMA + PB_CMNDF_MAX=0.18 froze/lagged pitch bends on slurs, and that trumpet_taps Drop% came from pre-note outdoor wind plus reverberant echo tail after note 2 (9.61..11.33s). Verified exact pms-edu control IDs per instrument (breath_noise, formant_shift, bow_noise, fullness).
**Action:**
```
read_file(duplicate_cc0_solo.py, mel_autopsy.py, phys_fit.py, pms_bench.rs) && run diagnostics on 6 demos
```
**Observation:**
```
trumpet_iowa_a4 base=4.142 gLag=+23ms eMAE=1.66; tenor_sax_jazz base=4.709 gLag=+21ms >50c=14.3% n0=10ms; violin_bach base=5.745 gLag=+40ms >50c=11.0%; trumpet_taps base=6.315 gLag=+31ms drop=18.4%
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Upgraded duplicate_cc0_solo.py with per-instrument latency pre-compensation (--latency-ms + automatic lead_in_s + trim_pms_audio), 4096-FFT parabolic harmonic-comb f0 refinement around YIN candidates, MIN_HOLD_FRAMES=3, zero-phase 2-pass [0.25,0.5,0.25] pitch bend at 10 ms resolution without 20 ms attack hold, reverberant tail extension, and optional cc11/pb_offset/traj_controls hooks in build_events.
**Action:**
```
edit_file(tools/bench/duplicate_cc0_solo.py) && smoke-test on tenor_sax_jazz and trumpet_taps
```
**Observation:**
```
tenor_sax_jazz gLag=+2ms >50c=1.9% (7.5x reduction); trumpet_taps gLag=+11ms >50c=0.0% f0Med=2.3c; --no-ab wrote only 02_pms_duplicate.wav, performance.events, controls_used.json
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Built invert_virtuoso.py with 4 closed-loop stages: (1) 5 ms envelope xcorr + exact active-mel lag alignment + closed-loop sub-cent pitch feedback, (2) 6-round parallel damped CC11 envelope inversion, (3) 4-round multi-scale (90->40 ms knots) joint timbre+CC11 local-Jacobian L1-IRLS trajectory optimization in parallel pms_bench batches with zero-crackle guard (d2 > 0.25 == 0), (4) mel_autopsy-compatible export. First run smashed trumpet_iowa_a4 to 2.515 dB (eMAE 0.46 dB) and tenor_sax_jazz to 3.749 dB, but revealed Stage 2 aborted early on tenor_sax_jazz due to strict +0.06 dB mel cap and Stage 3 lip_tension/embouchure trajectories slightly pulled pitch.
**Action:**
```
write_file(tools/bench/invert_virtuoso.py) && test on trumpet_iowa_a4 & tenor_sax_jazz
```
**Observation:**
```
trumpet_iowa_a4 act_mel=2.515 dB eMAE=0.46 dB gLag=-1ms; tenor_sax_jazz act_mel=3.749 dB >50c=0.7% but Stage 2 aborted at round 1 with eMAE=3.16 dB
```

### Turn 4
**Reasoning Summary (CoT-Proxy):** Relaxed Stage 2 mel slack during eMAE convergence, widened parallel CC11 gains (1.5..7.2) with CC11 floor 0 for quiet gaps, added final post-Stage-3 pitch polish and lag lock, and re-verified across trumpet_iowa_a4, tenor_sax_jazz, violin_bach, and trumpet_taps via mel_autopsy.py.
**Action:**
```
edit_file(tools/bench/duplicate_cc0_solo.py, tools/bench/invert_virtuoso.py) && py_compile && invert_virtuoso + mel_autopsy verification
```
**Observation:**
```
All 4 demos verified with d2>0.25==0: trumpet_iowa_a4 2.515..2.712 dB (gLag 0ms, eMAE 0.46..0.87 dB, f0Med 0.5-0.6c); tenor_sax_jazz 3.603 dB (gLag +1ms, Stage2 eMAE 0.76 dB, >50c 0.7%); violin_bach 3.679 dB (-2.07 dB, >50c 3.0%); trumpet_taps 5.332 dB (gLag -1ms, f0Med 0.9c).
```

## Verifier Notes
Verified zero crackle (d2>0.25==0), exact mel_autopsy.py schema match (base==json), and -1.0 to -2.1 dB active_log_mel_db drops across brass, reeds, strings, and reverberant tails.
