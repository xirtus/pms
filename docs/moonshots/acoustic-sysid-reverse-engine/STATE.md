# Moonshot Run: `acoustic-sysid-reverse-engine`
**Goal:** Reverse-engineer exact physical-modeling parameters (`H_res(ω)`, nonlinear exciter law, cycle-synchronous residual, and room IR) directly from real reference audio into pure-Rust PMS (`src/trumpet.rs`, `src/reed.rs`, `src/bowed_string.rs`, `src/violin.rs`) and VOX (`src/vocal.rs` / `symp-chimera`) — gated by `Soma-Audio-JEPA` (`15/15`), `uncanny_gate`, and `gate.py`.

**Baseline Commit:** `ef5500f` (on Claude's latest `e788369` + `Soma-Audio-JEPA` `71ac945`)
**Run Directory:** `docs/moonshots/acoustic-sysid-reverse-engine/`
**Status:** `WAVE_A_IN_PROGRESS`
**Stop-Loss Budget:** Max 3 failed Wild Bets per family; every dead end logged in `GRAVEYARD.md`.

---

## Core Inversion (Why SPSA on Global Knobs Failed)
Twisting 4–6 global performance knobs (`room`, `brassiness`, `bow_pressure`, `breath_noise`) **cannot** fix structural physics mismatches inside `src/*.rs`. Any acoustic recording factorizes physically into 4 separable components:
$$Y(\omega, t) = R_{\text{room}}(\omega) \cdot H_{\text{res}}(\omega) \cdot \big(E_{\text{exc}}(\omega, t; f_0, u_t) + N_{\text{res}}(\omega, t; u_t)\big)$$
By **reverse-engineering each of the 4 factors directly from the reference** (WPE dereverb → multi-pitch cepstral deconvolution for $H_{\text{res}}$ → harmonic-balance + skewness/phase inversion for $E_{\text{exc}}$ → cycle-synchronous residual fit for $N_{\text{res}}$) and gating emitted Rust constants with **`Soma-Audio-JEPA`**, we replace blind knob-twisting with **direct acoustic system identification**.

---

## 5 Ranked Wild Bets (`MOONSHOT_BLUEPRINT.md`)
1. **M1 — Multi-Pitch Resonator Deconvolution ($H_{\text{res}}(\omega)$):** Average pitch-normalized spectral envelopes across multiple notes of a real instrument to separate fixed body/bell/bore transfer function from harmonic exciter; auto-fit passive biquad/modal cascade directly into Rust.
2. **M2 — Nonlinear Exciter Inversion (Harmonic-Balance Adjoint + Waveform Skewness/Phase):** Invert lip-collision (`X_COLL/X_SOFT`), reed-lay, bow stick-slip, and glottal $R_d$ directly from `pp → mf → ff` partial amplitudes, phases, and waveform skewness.
3. **M3 — Kelly-Lochbaum Vocal-Tract Area-Function Inversion (VOX):** Directly invert reflection coefficients $k_1 \dots k_{16}$ + LF glottal $R_d$ from real human singing references into `src/vocal.rs` / `symp-chimera`.
4. **M4 — Cycle-Synchronous Residual Factorization:** Extract `f0`-phase-locked breath/rosin/turbulence residual via SMS subtraction and fit a 4-pole passive noise shaper (eliminating bow-scrub & breath-drown permanently).
5. **M5 — JEPA-Gated Closed-Loop Rust Constant Emitter (`sysid_to_rust`):** Auto-emit candidate Rust constants → compile `pms_bench` → gate with `Soma-Audio-JEPA` + `uncanny_gate` + `gate.py` (`KEEP` / `KILL`).

---

## Gate Checklist
- [ ] **Wave A:** 4-Family Error-Budget Autopsy (`BASELINE.md`: Brass, Tenor Sax, Solo Cello, VOX on `e788369`) + 4-Quadrant `DEEPREACH_BRIEF.md`
- [ ] **Gate 1:** Fresh `GAP_AUDITOR` Spec Sign-Off
- [ ] **Wave B:** Falsification Micro-Benches (`M1–M5` on real `bb_flugelhorn`, `tenor_sax`, `solo_cello`, `vox`)
- [ ] **Gate 2:** Kill or Crystallize
- [ ] **Wave C:** Pure-Rust Physics Integration + `Soma-Audio-JEPA` + Human-Ear A/B Proof
- [ ] **Gate 3:** `ZERO_GAP_SIGNOFF`
