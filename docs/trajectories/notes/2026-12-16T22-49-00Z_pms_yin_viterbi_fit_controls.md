# 2026-12-16T22-49-00Z_pms_yin_viterbi_fit_controls

- **Timestamp:** `2026-12-16T22:49:00Z`
- **Teacher:** `google/gemini-3.1-pro` (`cot_access=summary`, `effort=medium`)
- **Domain:** `dsp-pitch-tracking`
- **Verifier:** `PASS` via `python3 -m py_compile tools/bench/duplicate_cc0_solo.py && re-render all 6 out/pms_demos/* with --fit-controls && audit on/off/pb events` (repaired=True)

## Task
Fix octave-flicker and noise-floor rest glitches in tools/bench/duplicate_cc0_solo.py using YIN CMNDF + Viterbi DP + adaptive noise-floor gate + clean pitch bend, add --fit-controls coordinate descent, and re-render all 6 CC0 demos.

## Context
Repo: xirtus/pms-education, module: tools/bench/duplicate_cc0_solo.py interfacing with target/release/pms_bench and target/release/pms-edu.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Inspect existing duplicate_cc0_solo.py and all 6 demo outputs to confirm exact failure modes and control schemas.
**Action:**
```
read_file(tools/bench/duplicate_cc0_solo.py) && inspect out/pms_demos/*/performance.events and controls_used.json
```
**Observation:**
```
Confirmed 9 fake on 86 rest notes in trumpet_jazz, 65->58->70 and 70->82->70 flickers plus pb 16383 spike in trumpet_taps, 63->75->65 octave jump in tenor_sax_jazz, and pre-onset on 82 in alto_sax_iowa_a4.
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Check RMS percentile distributions and YIN CMNDF across all 6 WAVs before choosing noise-floor gate. Raw p10 is contaminated on continuous sustained clips (trumpet_iowa_a4 p10=-21.3 dB vs peak=-15.7 dB), so guard p10 with median RMS of aperiodic frames (min_cmndf >= 0.35).
**Action:**
```
uv run --with numpy python3 diagnostic over all 6 CC0 WAVs
```
**Observation:**
```
min(p10, median(aper_rms)) yields exact noise floor on every clip (e.g. -67.5 dB on trumpet_taps, -68.1 dB on trumpet_jazz, -87.0 dB on trumpet_iowa_a4, -53.1 dB on tenor_sax_jazz) and zeros out all rest intervals.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Implement FFT-based YIN d(tau)/CMNDF, adaptive noise-floor gate, Viterbi DP with top-4 minima + tau/2 & 2*tau candidates + subharmonic disambiguation, post-segmentation <75ms flicker filter, per-note 3-frame median + 25ms EMA pitch bend clamped to [-1.5, +1.5] st, and 2-round batched --fit-controls coordinate descent over 6 physical controls.
**Action:**
```
edit_file(tools/bench/duplicate_cc0_solo.py) && py_compile && re-render all 6 demos with --fit-controls
```
**Observation:**
```
5/6 demos became spotless immediately; audit of trumpet_taps revealed 4.28s->4.38s on 58 still survived because df>=5 falsely set has_onset_dip=True during a loud continuous slur and Viterbi stepped 58->65->70 across 1 frame to dodge the linear +12st octave penalty.
```

### Turn 4
**Reasoning Summary (CoT-Proxy):** Repair Viterbi onset-dip logic so only genuine RMS dips/silent gaps relax transition penalties, raise the ds>5.5 jump penalty to 1.80+0.45*(ds-5.5) so 2-hop 58->65->70 cannot beat direct 65->70, and stitch <=30ms same-pitch dropouts with no RMS dip.
**Action:**
```
edit_file(tools/bench/duplicate_cc0_solo.py) && py_compile && re-render all 6 demos with --fit-controls && audit events
```
**Observation:**
```
All 6 demos passed with zero on 86 rest notes, zero octave flickers, zero pb 0/16383 spikes, and lower log_mel_db across the board: trumpet_jazz 5.668 dB, trumpet_taps 5.693 dB (6 clean notes), trumpet_iowa_a4 5.521 dB, alto_sax_iowa_a4 6.571 dB, tenor_sax_jazz 4.736 dB, violin_bach 6.196 dB.
```

## Verifier Notes
Verified zero fake on 86 rest notes, zero 40-70ms octave flickers, pb strictly within [2749, 11674] across all 6 demos, and 0.39-3.52 dB log_mel_db reduction from --fit-controls.
