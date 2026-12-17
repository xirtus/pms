# 2026-12-16T22-43-00Z_pms_next_gen_physmod_research

- **Timestamp:** `2026-12-16T22:43:00Z`
- **Teacher:** `google/gemini-3.1-pro` (`cot_access=summary`, `effort=high`)
- **Domain:** `rust-pms-acoustics-research`
- **Verifier:** `PASS` via `python3 path/metric cross-check across docs/NEXT_GEN_PHYSMOD_RESEARCH.md and referenced repo files` (repaired=False)

## Task
Perform deep physical modeling & acoustics research for xirtus/pms (/Users/xmacbookm5/Projects/pms-education): diagnose what is missing beyond uncanny_valley_realism_report.md, non_note_isolation_report.md, and src/ engines, establish the true human/theoretical log_mel_db floor from floor.json, and author docs/NEXT_GEN_PHYSMOD_RESEARCH.md.

## Context
Repo: xirtus/pms (/Users/xmacbookm5/Projects/pms-education); tools/bench/floor.json, v2.json, out/pms_demos, out/cc0_compare, src/{trumpet,bowed_string,reed,voicing,player_state,non_note,reverb,body,body_modes,presets}.rs

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Audit existing realism reports, bench floor/v2 metrics, and recent Dec 16 trajectory notes to establish current baseline numbers before inspecting Rust DSP code.
**Action:**
```
read_file(uncanny_valley_realism_report.md, non_note_isolation_report.md, tools/bench/floor.json, docs/STUDIO_QUALITY_REPORT.md, tools/bench/bench.py, tools/bench/duplicate_cc0_solo.py)
```
**Observation:**
```
floor.json shows real take-to-take median spec=1.803 dB (1.454-3.071 dB), atk=1.534 dB, env=1.296 dB, harm=1.144 dB. v2.json shows spec=2.812 dB, atk=6.123 dB. out/pms_demos shows log_mel_db 5.123-10.091 dB; out/cc0_compare shows trumpet resonator_l1_db=8.92 dB and -17.51 dB transition dips, violin resonator_l1_db=6.82 dB, tenor_sax raw_phrase dead_digital_gap=true (-108.22 dB).
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Inspect core Rust DSP engines and run a spectral/envelope/band decomposition across out/pms_demos WAVs to isolate physical causes of the 5-10 dB gap.
**Action:**
```
read_file(src/player_state.rs, src/non_note.rs, src/voicing.rs, src/trumpet.rs, src/bowed_string.rs, src/reed.rs, src/reverb.rs, src/body.rs, src/presets.rs) + python melgram decomposition of out/pms_demos
```
**Observation:**
```
trumpet.rs uses 1 cylindrical delay + 2-pole SVF + static 5-biquad bell_rad_eq + dual-tube xf crossfading (causing -17.51 dB dip) + zero vocal-tract Z_vt; reed.rs uses post-bore hole_lp biquad and f0-centered throat_bp (zeroed on clarinet); bowed_string.rs uses 1-point isothermal friction without thermal rosin T(t), finite bow width, or dual polarization; anechoic Iowa demos ran with room=0.5-0.55 (tail/gap=13.72 dB); trumpet_iowa_a4 (+10.8 dB hi deficit) vs trumpet_jazz (-7.6 dB hi excess) invert.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Survey state-of-the-art physical modeling and differentiable acoustics literature via search_web and synthesize findings into docs/NEXT_GEN_PHYSMOD_RESEARCH.md.
**Action:**
```
search_web (differentiable waveguides/DDSP-piano/IIR, OpenWInD pole-residue modal Z_in, Menguy-Gilbert/Bilbao-Chick-Harrison brass flare & valve transitions, Scavone/van Walstijn WDF tone holes, Wolfe/Scavone vocal-tract coupling, Woodhouse/Galluzzo/Mansour thermal rosin/finite bow width/dual-polarization, Zotter/Pollow spherical harmonics, Plomp/Moore/Caclin JNDs) + write_file(docs/NEXT_GEN_PHYSMOD_RESEARCH.md)
```
**Observation:**
```
Saved 41 KB / 235-line structured research report to /Users/xmacbookm5/Projects/pms-education/docs/NEXT_GEN_PHYSMOD_RESEARCH.md with verified repo metrics, mathematical error budget, and top 5 breakthroughs.
```

## Verifier Notes
All referenced paths verified on disk and all cited metrics directly observed in floor.json, v2.json, out/pms_demos, out/cc0_compare, and melgram decomposition.
