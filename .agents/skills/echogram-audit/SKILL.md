---
name: echogram-audit
description: Automated 4-channel ECHOGRAM negative-space acoustics toolkit for PMS & VOX. Use to quarantine reference WAVs, diagnose missing acoustic realism between harmonics (`E_ih`, `E_cp`, `E_gap`, `E_res`), gate pure-Rust DSP fixes with KEEP/KILL/REPAIR, and regenerate the publication-ready All-Family ECHOGRAM Research HTML Atlas (`docs/research/echogram/echogram_all_families.html`).
---

# ECHOGRAM Negative-Space Acoustics Toolkit (PMS & VOX)

ECHOGRAM erases the loud textbook harmonics (`k·f0`) and measures the four negative-space channels where acoustic realism actually lives:
1. **`E_ih(t, f)` — Inter-Harmonic Void:** Separates silky breath/rosin/mouthpiece air (`-4` to `-9 dB/oct`) from `VACUUM_VOID` tombs (`flatness < 0.015`) and `WHITE_HISS_OVERSHOOT` static fizz (`flatness >= 0.30` and `tilt > +1.0 dB/oct`).
2. **`E_cp(τ, f)` — Closed-Phase Acoustic X-Ray:** Pitch-synchronous cycle stacking measuring ringing decay, piriform/cavity shadow (`4.3–5.2 kHz`), waveform transient sharpness (`dx_kurtosis`), and living cycle-to-cycle micro-variation.
3. **`E_gap(t)` — Silence, Click & Room-Tail Void:** `0.25 ms` flank-cliff splice-pop detector (`iso_dx_ratio >= 15.0`), dead-black `-80 dBFS` fraction, clipping (`>= 0.999`), and studio room-tail / catch-breath continuity.
4. **`E_res(t, f)` — Ein-Sof Predictive Residual:** `Z_full - P(X_harm)` via 5-fold CV ridge regression, exposing living acoustic micro-surprise invisible to harmonic-only Mel/STFT metrics.

## Core Commands (Automated Pipeline)

```bash
# 1. Regenerate the full All-Family ECHOGRAM Research Atlas (25 PNG plates + HTML + JSON in ~13s)
uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli echogram-report

# 2. Force re-render all PMS single-note WAVs from latest target/release/pms_bench before reporting
uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli echogram-report --force-render

# 3. Quarantine-check any reference directory before calibration or SysID
uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli quarantine ref/trumpet/ --strict-exit

# 4. Score a single PMS/VOX candidate against its real reference
uv run --with numpy --with scipy python3 -m tools.jepa_opt.cli echogram cand.wav --ref real.wav --json
```

## Non-Negotiable Strategy Rules

1. **VOX References (Strict):** NEVER use `ref/vocal_synth/wavs/` synthetic stand-ins. Always score and calibrate VOX exclusively against real Ref B renders in `/Users/xmacbookm5/Projects/ursula/studio/renders/` (`note_refb_v08_m67_*`, `note_refb_v01_m65_*`, `note_refb_v06_m66_*`, etc.).
2. **Quarantine First:** Always run `quarantine` on new references to catch clipping, splice pops, or dead-black truncations before running SysID or inversion.
3. **4-Gate KEEP/KILL/REPAIR for Pure-Rust DSP Edits:**
   - ECHOGRAM `void_score` improves (`0–100`, target `>= 80` / `CLEAN`),
   - Zero `WHITE_HISS_OVERSHOOT` and zero `VACUUM_VOID` regressions,
   - `gate.py <instrument>` reports `issues = 0` and sibling instruments remain byte-exact,
   - Zero neural weights at runtime (pure Rust DSP only).
4. **Research & Content Output:** Always regenerate `docs/research/echogram/echogram_all_families.html` and `docs/research/echogram/echogram_all_families_data.json` after major multi-family DSP waves so researchers and content-creator agents always have fresh verified plates and metrics.
