# Moonshot Run: `soma-audio-jepa-pms-vox`
**Goal:** Build a pure-offline **Soma-Audio-JEPA Reference → Calibration → Generation Optimizer** for **PMS** (`pms_bench`, `src/*.rs`) and **real-time pure-Rust `moan-vox`** (`Moan/crates/symp-chimera` + `symp-chimera/web` WASM + cleaned `pms-education/src/vocal.rs`; keeping **`ursula`** strictly separate as the AI generative fork!) that beats Mel-L1 + heuristic inversion (`invert_virtuoso.py` + `phys_fit.py`) by **3x–100x** in convergence speed and human-ear defect detection — while keeping **100% pure-Rust / zero-sample / zero-neural** live MIDI/OSC/MPE runtimes!

**Master Plan:** [`UNIFIED_MASTER_PLAN.md`](./UNIFIED_MASTER_PLAN.md) (authoritative unified DAG, IP firewall, Hybrid Loss, `WB1` vs `Audio-JEPA` shootout, and `J0-Audio` controls).
**Run Directory:** `docs/moonshots/soma-audio-jepa-pms-vox/`
**Status:** `GATE_1_PATCHED` (all P0/P1 audit defects resolved; awaiting user go-ahead to launch Wave 0 in 3 parallel worktrees)
**Stop-Loss Budget:** Max **3** failed Wild Bets per subsystem before locking the best verified win; every losing bet is immediately logged in `GRAVEYARD.md`.

---

## 1. Bunraku Three-Master Routing
- **`Omozukai` (Puppeteer — Main Thread):** Holds global DAG, frozen contracts, `STATE.md`, and gap ledger. Never writes heavy training/DSP code inline.
- **`Hidarizukai` (Heavy Artisans — Frontier Subagents):** Disjoint parallel workers for Wave 0 (`M1`, `R1–R6`, `P0`/BASE_CAMP), Wave 1 (`WB1`, `WB2`, `WB5`), Wave 2 (`WB3`, `WB4`, `WB6`), and `symp-chimera` physics (`M3–M10`) (`CARGO_TARGET_DIR=/tmp/moonshot-soma-audio-jepa-<worker>`).
- **`Ashizukai` (Fresh `GAP_AUDITOR` + `oracle_suite/`):** Zero shared history with authors; verifies every gate (Gate 1 Spec Sign-Off, Gate 2 `J0-Audio` Kill/Crystallize, Gate 3 Zero-Gap Sign-Off) on real audio & held-out human-ear pairs.

---

## 2. Execution Summary (See `UNIFIED_MASTER_PLAN.md` for Full Contracts)

- **Wave 0 (Parallel Unblock & Ground-Truth Foundations):**
  - **0A (`M1`):** Fix `symp-chimera` (`56` test files + `2` examples `E0433`), add `[features]` (`default = []`), scaffold `symp-chimera/web` WASM, unify `chimera_bridge.rs`, benchmark M5 + `wasm32`.
  - **0B (`R1–R6`):** Clean `pms-education/src/vocal.rs` (`+39 dB` `hpc_eq`, `BODY_EQ_* <= ±3.0 dB`, `set_high_shelf`, `7/8` `ref_f0_hz = 196.0`, LF ZNF, `bw_scale`, `asp_air` post-tract, dual vibrato LFOs / `Opera` SF). **`R7`** (`moan_vox.wasm`/`studio.js` cutover) runs at `M1` integration.
  - **0C (`P0` / `BASE_CAMP`):** Stage `VocalSet` + `CSD KAIST` (CC BY 4.0) alongside `ref/cc0_solos/` (`189` WAVs on disk, `133` curated); build `oracle_suite/` (`>= 12` labeled PMS+VOX pairs + 6-corruption blind-spot suite); measure `tools/bench/invert_virtuoso.py`, `tools/bench/mel_autopsy.py`, `tools/diff_fit/hb_adjoint_fitter.py`, and `tools/bench/uncanny_gate.py`.
- **Gate 1 (`GAP_AUDITOR`):** Verifies zero placeholders, zero NC/RED assets (both `oracle_suite/` and `tools/jepa_opt/` weights, plus `ursula` isolation), real `BASE_CAMP` numbers, and `0A`/`0B` green before VOX rollouts.
- **Wave 1 (`WB1`, `WB2`, `WB5` — Starts on PMS immediately after 0C):** Phase-Aware Scattering-JEPA vs `Audio-JEPA` (`2507.02915`, MIT) vs `Mel-L1` (`<= 2.0 s / 95 s` encoder-only); zero-label transition-surprise timestamp microscope; WPE blind dereverberation with paired synthetic-RIR dry ground truth + blind `bach_suite1_bwv1007_prelude.wav` stability check.
- **Gate 2 (`J0-Audio` Hard Gate):** Paired null control + shuffled-correspondence control + held-out singer/phrase split.
- **Wave 2 (`WB4`, `WB3`, `WB6` — PMS & clean `moan-vox`):** Hybrid `hb_adjoint_fitter.py` (`33×33` IFT) + JEPA-guided CMA-ES/TuRBO (`< 5 min` unattended calibration); self-supervised inverse dynamics distilled to Task Dynamics / Prame / `PlayerState` ODEs; `soma-jepa-opt` CLI (`<= 0.50 s / 15 s` scoring-only latency, `<= 10 MB`).
- **Wave 3 (`M3–M6`, `M7–M8`, `M10`):** Finalize `symp-chimera` physics (`M3–M6`) **strictly before** final VOX `WB3`/`WB4` rollout calibration; then run `M7–M8` & `M10`.
- **Gate 3 (`ZERO_GAP_SIGNOFF`):** Fresh auditor verifies `oracle_suite/` 100% PASS, `max_abs_sample_diff == 0.0` on untouched siblings, RT budget (`<= 0.85 ms / 128` target, `<= 1.50 ms` kill, `<= 2.00 ms` `wasm32`), and verified delta table.

---

## Gate Checklist
- [ ] **Wave 0** (`0A` M1 + `0B` R1–R6 + `0C` P0/BASE_CAMP `oracle_suite/`)
- [ ] **Gate 1** (`GAP_AUDITOR` Spec & IP Firewall Sign-Off)
- [ ] **Wave 1** (`WB1`, `WB2`, `WB5` Falsification Micro-Benches)
- [ ] **Gate 2** (`J0-Audio` Kill or Crystallize)
- [ ] **Wave 2** (`WB4`, `WB3`, `WB6` — PMS & initial clean VOX)
- [ ] **Wave 3** (`M3–M6` core physics → final VOX `WB3`/`WB4` recalibration → `M7–M8`, `M10`)
- [ ] **Gate 3** (`GAP_AUDITOR` Zero-Gap Sign-Off + Delta Table)
