# pms_w5_t1_tracker_loudness_breath_octave_20261217

- **Timestamp:** `2026-12-17T17:44:00Z`
- **Teacher:** `google/gemini-3-pro` (`cot_access=summary`, `effort=n/a`)
- **Domain:** `debugging`
- **Verifier:** `PASS` via `invert_virtuoso_bench` (repaired=False)

## Task
Fix 3 listening-fairness and tracker issues strictly inside tools/bench/duplicate_cc0_solo.py and tools/bench/invert_virtuoso.py: (1) exact reference active-RMS loudness matching on exported 02_pms_duplicate.wav, (2) unvoiced breath-vs-note gate and breath_noise per-frame voicing awareness on tenor_sax_jazz, (3) global octave-glitch sanitizer on flugelhorn_feels_so_good with 0 false positives.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Loudness audit showed exported 02_pms_duplicate.wav was hardcoded to -18.0 dBFS while raw CC0 references sit at -23.6 to -35.0 dBFS (violin_bach was +17.03 dB louder). Added active_rms_db() in duplicate_cc0_solo.py and scaled final export in invert_virtuoso.py to match raw ref active RMS (peak-clamped at 0.98) while keeping internal metrics on -18 dBFS normalized audio.
**Action:**
```
Added active_rms_db(), compute_tonal_harmonicity(), frame/note unvoiced breath gate, and breath-rise tail stop in tools/bench/duplicate_cc0_solo.py
```
**Observation:**
```
Synthetic 0.60s bandpass breath intake prepended to tenor sax emitted 0 false notes during breath; tenor_sax_jazz dropped 2 noisy 30ms non-tonal glitches (67 -> 65 notes).
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Forensic inspection of tenor_sax_jazz showed clean tonal sax (HNR 20.23 dB, cmndf 0.001..0.06), yet Stage 3 IRLS pinned breath_noise at 0.81..1.00 from t=0 and >0.65 across 49.4% of the clip. Forensic spectral audit of flugelhorn_feels_so_good revealed 10 remaining bass-bleed -12 and -24 octave glitches missed by the old adjacent -16 dB rule.
**Action:**
```
Upgraded _sanitize_phantom_octave_notes() (global -12 dB + local 2s median, isolated +-12 <350ms, sandwiched <=450ms E1<E2-3dB, -24st E(4f0), post-sanitize flicker sweep), added breath_noise per-frame voiced ceiling in _apply_physical_guards(), and added exact raw-ref active-RMS export scaling in tools/bench/invert_virtuoso.py
```
**Observation:**
```
Flugelhorn sanitized phantom octave notes doubled 10 -> 20 with 0 false positives on trumpet_taps (only true 4.20s reverb phantom), trumpet_jazz (0), violin_bach (0), and tenor_sax_jazz (0).
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** End-to-end verification renders to /tmp/w5_t1/violin_test and /tmp/w5_t1/tenor_test confirm all 3 fixes.
**Action:**
```
Ran invert_virtuoso.py on violin_bach and tenor_sax_jazz into /tmp/w5_t1/{violin_test,tenor_test}
```
**Observation:**
```
violin_test: ref_raw_active=-34.766 vs export_active=-34.766 dBFS (+0.000 dB delta; whole-clip +0.001 dB). tenor_test: ref_raw_active=-23.452 vs export_active=-23.453 dBFS (-0.001 dB); breath_noise mean 0.6795->0.4829, >0.65 share 49.4%->5.0%; >50c 1.26%->0.81%; HNR 20.21->21.40 dB (scratch 2->0).
```
