# UNIFIED MASTER PLAN — Soma-Audio-JEPA × PMS × Real-Time `moan-vox`

- **Status:** `GATE_1_PATCHED` (All P0/P1 findings from fresh `GAP_AUDITOR` resolved; zero runtime Rust edits yet)
- **Date:** `2026-12-23`
- **Merges 3 Moonshot Runs (Zero Duplication):**
  1. [`soma-audio-jepa-pms-vox/STATE.md`](./STATE.md) — `WB1–WB6`, `J0-Audio` controls, real PMS regression pairs, WPE dereverb, `soma-jepa-opt` CLI
  2. [`moan-vox-worldclass/MOONSHOT_BLUEPRINT.md`](../moan-vox-worldclass/MOONSHOT_BLUEPRINT.md) + [`SOMA_JEPA_OPTIMIZER_ARCH.md`](../moan-vox-worldclass/SOMA_JEPA_OPTIMIZER_ARCH.md) — `symp-chimera` FDTD physics (`M1–M10`), 42-ref Audio-JEPA stack, GREEN corpora (`VocalSet` + `CSD KAIST`), Loops A–D
  3. [`ref-vocal-match/MOONSHOT_BLUEPRINT.md`](../ref-vocal-match/MOONSHOT_BLUEPRINT.md) — measured `src/vocal.rs` bugs (`R1–R7`: `8.01 dB` MAE 5k, `0.3718` Mel TV, `+57.5..+76.1 dB` stacked EQ+HPC, **`7/8` `BODY_EQ_*` hardcoded to `ref_f0_hz = 196.0`**, LF `+6.5..+130.2%`)

---

## 1. Hard Architectural & IP Firewalls

| # | Requirement | Mandatory Contract |
| :---: | :--- | :--- |
| **1** | **VOX Target & `ursula` Isolation** | **VOX target = real-time pure-Rust physical modeling:** `Moan/crates/symp-chimera` (+ `symp-chimera/web` WASM + `chimera_bridge.rs`) and cleaned `pms-education/src/vocal.rs` (`R1–R6`). **`docs/pms-studio/connected/singer.wasm` (`4.4 MiB`, sourceless) and `6.5 GiB` banks are quarantined.** **`/Users/xmacbookm5/Projects/ursula`** stays strictly isolated as the AI generative fork (zero imports, weights, or path links into `pms-education`, `Moan`, or `tools/jepa_opt/`). |
| **2** | **GREEN-Only IP / License Firewall** | **Corpora:** `ref/cc0_solos/` (`189` WAVs on disk, `133` curated non-vocal subset) + **`VocalSet`** (`10.5281/zenodo.1193957`, CC BY 4.0 — **to be staged in Track 0C**) + **`CSD KAIST`** (`10.5281/zenodo.4785016`, CC BY 4.0 — **to be staged in Track 0C**) + `LibriTTS-R`/`Common Voice`. **Models:** **`Audio-JEPA`** (`2507.02915`, MIT), custom **`WB1` Scattering-JEPA** (zero external weights), **`WavJEPA`** (`2509.23238`, *verify upstream repo LICENSE prior to download*), **`LeJEPA/SIGReg`** (`2511.08544`, *verify upstream repo LICENSE prior to download*), **`Synth-JEPA`** (`2609.31024`, *verify upstream repo LICENSE prior to download*). **RED (HARD NO):** `MuQ`, `MERT`, `Music2Latent` (`CC-BY-NC-4.0`), `M4Singer`/`OpenCpop`/`GTSinger`/`NUS-48E`/`UPF CSD`/`MedleyDB`/`DeFormer`, `pms-choir` (LGPL/GPL), `connected/banks/`, and `ref/vocal_synth/wavs/` (synthetic dead `>5.5 kHz` toy — diagnostic regression only, never realism target). |
| **3** | **Hybrid Loss (JEPA Blind-Spot Guard)** | JEPA alone is blind to sub-ms clicks, `PLV(H2–H8)`, DC/ZNF bugs, and exact Hz drift. Mandatory loss: $\mathcal{L}_{\text{JEPA}} + \mathcal{L}_{\text{clamped MR-STFT}} + \mathcal{L}_{\text{phys}}(F_0,\text{LPC-18 }F_1\text{–}F_3,H_1\text{–}H_2,\text{HNR},\text{ZNF}) + \mathcal{L}_{\text{gate}}(\text{uncanny\_gate},\text{PLV},\text{attack\_autopsy}) + \mathbf{1}_{|\text{BODY\_EQ}|>3\text{ dB}}\cdot\infty$. |
| **4** | **Strict Rollout Sequencing** | PMS instruments (`Flugelhorn`, `Cello`, `Violin`, `Tenor Sax`) start **Wave 1 (`WB1`, `WB2`, `WB5`) immediately after Track 0C**. **VOX `WB3`/`WB4` rollouts are blocked until `0A` (`M1`) + `0B` (`R1–R6`) pass — and final VOX `WB3`/`WB4` calibration runs strictly AFTER `M3–M6` core physics freeze.** |

---

## 2. Architecture (`Reference → Offline JEPA → Live Pure-Rust MIDI/OSC/MPE`)

```mermaid
flowchart LR
    subgraph Refs["GREEN Real Dry/Wet References"]
        PMSREF["ref/cc0_solos/ (189 WAVs / 133 curated)\nFlugelhorn, Cello, Violin, Tenor"]
        VOXREF["VocalSet (CC BY 4.0, staged 0C)\n+ CSD KAIST (CC BY 4.0, staged 0C)"]
    end

    subgraph Offline["OFFLINE ONLY: Soma-Audio-JEPA Optimizer (tools/jepa_opt/)"]
        WPE["WB5: WPE Blind Dereverb\n(z_inst, z_room split)"]
        ENC["WB1 Race: Phase-Aware Scattering-JEPA\nvs Audio-JEPA (2507.02915, MIT)"]
        PRED["WB2: Transition-Surprise Microscope\ne_t = ||P(z_{t-1}, du) - z_t||_2"]
        HYB["Hybrid Loss Gate (J0-Audio Controls)\nJEPA + MR-STFT + LPC/F0/ZNF + uncanny_gate + |EQ|<=3dB"]
        INV["WB3: Self-Sup Inverse Dynamics\n(z_t, z_{t+1}) -> u_hat (Phrasing Rules)"]
        FIT["WB4: tools/diff_fit/hb_adjoint_fitter.py\n+ JEPA-Guided CMA-ES / TuRBO"]
    end

    subgraph Runtime["100% PURE-RUST REAL-TIME RUNTIME (Zero AI, Live MIDI/OSC/MPE)"]
        PMSRT["PMS Instruments\n(src/*.rs, pms_bench, CLAP/WASM)"]
        VOXRT["moan-vox (symp-chimera FDTD + web WASM\n& cleaned src/vocal.rs) <=2 KiB presets + ODE rules"]
    end

    PMSREF --> WPE
    VOXREF --> WPE
    WPE --> ENC
    ENC --> PRED & INV & FIT
    PRED --> HYB
    FIT -->|"<=2 KiB body/glottal/tract params"| PMSRT & VOXRT
    INV -->|"TaskDyn / Prame / PlayerState ODE coeffs"| PMSRT & VOXRT
    PMSRT -->|"re-render (closed loop)"| ENC
    VOXRT -->|"re-render (closed loop)"| ENC
```

**Runtime Budget Contract (48 kHz Single-Core Reference):**
- `128`-sample block wall deadline = **`2.667 ms`** (`64`-sample block = `1.333 ms`; **control-event MIDI/OSC dispatch latency `< 1 ms`**, distinct from audio block period).
- **Mono Live FDTD `moan-vox`:** target **`<= 0.85 ms / 128` (`31.9%` of 1 core M5)**; worst-case kill cap **`<= 1.50 ms / 128` (`56.25%` of 1 core)**; `wasm32` single-voice p99 kill cap **`<= 2.00 ms / 128` (`75.0%` of `2.667 ms`)**, stripped WASM **`<= 2.0 MiB`**.
- **8-Voice Hybrid Choir:** 1 lead FDTD (`0.50 ms`) + 7 light-tier ZDF-Klatt/PAF (`< 0.133 ms` each) + FX (`0.12 ms`) = **`~1.55 ms / 128` (`58.2%` of 1 core)**.
- **Zero neural inference, zero heap allocs, deterministic `libm` (`aarch64 ↔ wasm32` bit-identical).**

---

## 3. Unified Execution DAG (Strict Dependencies, Parallel Within Each Wave)

### Wave 0 — Parallel Unblock & Ground-Truth Foundations (Zero JEPA Compute)
Run **3 disjoint artisans in parallel** (isolated worktrees, `CARGO_TARGET_DIR=/tmp/moonshot-<slug>`):
- **Track 0A — `M1` (`Moan/crates/symp-chimera`):** Fix `chimera::` → `symp_chimera::` (`56` test files + `2` examples), add `[features]` (`default = []`, gating `creatures`/`syrinx`/`beatbox`/`songs`), scaffold `symp-chimera/web` WASM stub, unify `chimera_bridge.rs`, benchmark M5 + `wasm32` `render()` cost.
- **Track 0B — `R1–R6` (`pms-education/src/vocal.rs` surgical cleanup):**
  - `R1`: Remove `+39 dB` `hpc_eq`, clamp `BODY_EQ_* <= ±3.0 dB`, fix `air_shelf_hz` → `set_high_shelf`, normalize `gain_trim` (`199×` spread).
  - `R2`: Fix **`7/8` `BODY_EQ_*` entries** hardcoded to `ref_f0_hz = 196.0` (L657–L897; only `AVELA` L617 is `392.0`).
  - `R3`: Enforce LF zero-net-flow (`|∫E| <= 1e-6`), fix `open_env` peak `te/2 → tp`, remove `tilt_lp` double roll-off, nonlinear `tension→Rd`.
  - `R4`: Drop `bw_scale = 1.9–2.0`, widen `Q.clamp(1.3, 9.5)`, fix `VOWELS_*` `B4=210` pin & `17 cm` locus bug, eliminate `wg_blend=0.08` comb.
  - `R5`: Route `asp_air` post-tract, kill vowel white noise (`sub_rumble`/`chest_breath`), fix `deep_w*0.015` cliff & `OperaDiva` `fric_lvl` saturation.
  - `R6`: Deduplicate dual vibrato LFOs (`vib_rate_hz` + `PlayerState 5.4 Hz`), fix `VIB_ENV` `0.55` vs `80c`, tighten `atk_tau` to `25–50 ms` onset, replace raw `singer_svf` BP with F3–F5 clustering.
  - *Sanity re-bench:* 28/28 `ref/vocal_synth/` clips (`MAE 0.08–5k`: `8.01 → <2.5 dB`, `Mel TV`: `0.3718 → <0.12`).
- **Track 0C — `P0` / `M2` (Unified GREEN `oracle_suite/` + `BASE_CAMP`):**
  - Stage `VocalSet` (`>= 6` singers `3M/3F` × 5 vowels × 4+ techniques) + `CSD KAIST` (`oracle_suite/csd_en_leaps.json`, English leaps `>= 7 st`, `44.1 → 48 kHz` 100 dB Kaiser sinc) alongside `ref/cc0_solos/` (`189` WAVs on disk, `133` curated), with SHA-256 `PROVENANCE.json` manifest (strict 70/30 singer-disjoint split).
  - Assemble **`>= 12` labeled human-ear pairs** (Flugelhorn `543ee3c` vs `aa46e97`/`8d7e9c5`/`a31f6f3`; Cello `28b704d` vs `754fa12`; Tenor Sax Wave 8 vs pre-Wave 7; Violin `a5c28b3` vs dry baseline; plus VOX `R1–R6` before/after pairs once `0B` lands!).
  - Build **6-Corruption Blind-Spot Suite** (exact known ground truth): `+10 dB` EQ, `0:36` knob-twist, `H2–H4` phase scramble, latched breath hiss, `±35 Hz` formant shift, `6.8 kHz` click.
  - Measure exact incumbent `BASE_CAMP` (`tools/bench/invert_virtuoso.py`, `tools/bench/mel_autopsy.py`, `tools/diff_fit/hb_adjoint_fitter.py`, `tools/bench/uncanny_gate.py`) runtime, RSS, throughput, and pairwise accuracy.

### Gate 1 — Spec, Unblock & IP Firewall Sign-Off (Fresh `GAP_AUDITOR`)
- Zero placeholders; valid JSON manifests; **automated license audit passes on BOTH `oracle_suite/` AND `tools/jepa_opt/` pretrained weights**; **zero path/import references to `/Users/xmacbookm5/Projects/ursula`**; real measured `BASE_CAMP` numbers; `J0-Audio` controls wired.
- **Explicit split gate:** Track `0C` PASS unlocks **Wave 1 on PMS**; Tracks `0A` (`M1`) + `0B` (`R1–R6`) PASS are **mandatory prerequisites** before any VOX rollout in Wave 2.

---

### Wave 1 — Perceptual Gate & Microscope Shootout (`WB1`, `WB2`, `WB5`)
- **`WB1` — Phase-Aware Scattering-JEPA (Zero-ViT) vs `Audio-JEPA` (`2507.02915`, MIT) vs `Mel-L1 + uncanny_gate`:**
  - *Feature stack:* Multi-scale Log-Mel + Harmonic Phase Coherence (`PLV`) + Waveform Skewness + Joint Time-Frequency Scattering (`JTFS`) + causal transition predictor $P_\phi(z_t, \Delta u_t) \to \hat{z}_{t+1}$ (anti-collapse: `SIGReg` / `LeJEPA` `2511.08544`).
  - *Kill Criterion:* Must beat `Mel-L1 + uncanny_gate` by **`>= +20 pp`** (target `>= 90%` overall pairwise accuracy) **AND** catch **`>= 5/6` corruption types individually at `>= 80%`** with **zero blind spots on `PLV`, `6.8 kHz` click, or DC/ZNF corruptions**; encoder-only latency **`<= 2.0 s / 95 s` clip (`<= 0.316 s / 15 s`)** on Apple M5.
- **`WB2` — Zero-Label Transition-Surprise Timestamp Microscope ("Automated Astra"):**
  - *Hypothesis:* $e_t = \|P_\phi(z_{t-1}, \Delta u_{t-1}) - z_t\|_2$ trained *only* on clean real recordings spikes at Flugelhorn `0:03`/`0:17`/`0:36`/`1:01` and VOX C–V seams.
  - *Kill Criterion:* `Recall@5 < 70%` (within `±0.5 s`) on `>= 10` human-flagged timestamps.
- **`WB5` — WPE Blind Dereverberation + $(z_{\text{inst}}, z_{\text{room}})$ Disentanglement:**
  - *Dual evaluation:* (a) **Dry-ground-truth test:** convolve dry `ref/cc0_solos/` + `VocalSet` phrases with synthetic room IRs (`RT60 ∈ [0.4, 2.0] s`); measure **exact dereverbed dry-timbre & `F0` recovery error** vs **paired-null (bypass WPE)** and **simple spectral-subtraction** controls. (b) **Blind real-hall test:** `bach_suite1_bwv1007_prelude.wav` note-extraction stability / `f0` octave-jump rate (no dry ground truth claimed!).
  - *Kill Criterion:* `< 40%` reduction in synthetic-RIR dry recovery error or Bach `f0`/note stability error vs paired-null control.

### Gate 2 — `J0-Audio` Kill or Crystallize (Fresh `GAP_AUDITOR`)
- Mandatory `J0` controls (learned from Soma's `J0-01` honest KILL!): (1) paired null control (untrained encoder, identical dim & Hybrid Loss), (2) shuffled-correspondence control (breaks temporal alignment of $P_\phi$), (3) held-out singer/phrase split (zero leakage). Log every killed bet in `GRAVEYARD.md`.

---

### Wave 2 (Stage A: PMS + Tooling) — `WB4`, `WB3`, `WB6`
- **`WB4` — Hybrid JEPA + `tools/diff_fit/hb_adjoint_fitter.py` (`33×33` IFT) Body Calibrator (Loop A):**
  - Steady-state partials via `hb_adjoint_fitter.py` (`~0.005 dB` precision) + transient/nonlinear constants via **JEPA-guided CMA-ES / TuRBO** (optional latent-delta inverse-Jacobian surrogate targeting **`50k → 200–500` evals**, **`< 5 min`** unattended offline calibration).
  - *Stage A Pilot:* **Flugelhorn** (`ref/cc0_solos/`) — proves `>= 10×` speedup vs blind search and beats hand-tuned baseline on **held-out** phrase JEPA + `uncanny_gate` within 50 evals.
- **`WB3` — Self-Supervised JEPA Inverse-Dynamics Phrasing Extractor (Loop B — PMS):**
  - Train tiny causal head $(z_t, z_{t+1}) \mapsto \hat{u}_t$ on clean PMS rollouts (`CC11`, `bow_pressure`, `brassiness`, `formant`).
  - *Kill Criterion:* Re-rendered controls score worse on `oracle_suite/` than `tools/bench/invert_virtuoso.py` on `>= 2/4` PMS solos.
- **`WB6` — Unified `soma-jepa-opt` CLI (Pure-Rust `f32` SIMD / MLX):**
  - Single CLI orchestrating: `reference.wav → WPE → JEPA+phys gate → timestamp anomalies → hb_adjoint + CMA-ES → <=2 KiB preset + ODE rules`.
  - *Kill Criterion (Scoring-Only Mode, consistent w/ `WB1`):* **`> 0.50 s / 15 s` clip** for full `WPE + encoder + surprise + phys gate` scoring (full offline `CMA-ES` calibration budgeted separately at `< 5 min`), OR weight/binary footprint **`> 10 MB`**.

---

### Wave 3 — `moan-vox` Core Physics Freeze → Final VOX `WB3`/`WB4` Recalibration → **`R7`** Cutover
**Strict sequential order (prevents `WB3`/`WB4` from calibrating a moving target!):**
1. **Stage 3A — Core `symp-chimera` Physics Freeze:**
   - **`M4`** (Calibrate `human_airway.rs` piriform/nasal/sinus + 4-tier anti-knob-twist slew)
   - **`M3`** (Zero-net-flow LF/`R_d` + passive WDF epilarynx coupler)
   - **`M5`** (`H2–H4` phase rule + post-resonator pitch-sync `AH` + sibilants/plosives/catch-breaths)
   - **`M6`** (`M0–M3` continuous registers + false/aryepiglottic folds: fry, growl, Kargyraa, belt, whistle!)
2. **Stage 3B — Final VOX `WB4` & `WB3` Calibration (Loop A + B on Frozen `M3–M6` Physics):**
   - Run `soma-jepa-opt` on `VocalSet` + `CSD KAIST` against frozen `symp-chimera` to fit `<= 2 KiB` speaker-DNA profiles (`WB4`) and distill real-human phrasing into deterministic **Task Dynamics + Prame vibrato (`~6 Hz`, `+15%` accel) + `PlayerState`** ODE rules (`WB3`).
   - *VOX `WB3` Kill Criterion:* Fails to cut held-out `CSD KAIST` leap/coarticulation error by **`>= 25%` on `F0` contour RMSE (cents)** or **`>= 2.0 dB` on `40 ms` C–V seam Mel/MR-STFT** vs `M1` default timing `[provisional pending 0C baseline]`.
3. **Stage 3C — World-Class Polish & Browser Cutover (`M7–M8`, `M10`, `R7`):**
   - **`M7–M8` & `M10`:** Wire distilled Task-Dynamics/Prame/`1/f` drift + head directivity/proximity/`DiffGFDN-16` + 8v hybrid choir.
   - **`R7`:** Cut over `docs/pms-studio/moan-vox/` (`moan_vox.wasm` ← `symp-chimera/web`, fix `studio.js` clobbering `base_breath`/`vib_rate`/`vib_depth`/`tension=+0.213` & singing 5–14 semitones low, bump `preview.js` `24 → 48 kHz`), retire stale `ref/vocal_synth/` spec labels (`sweep_gender` inversion, `newly_captured_17` quarantine).

### Gate 3 — `ZERO_GAP_SIGNOFF` (Fresh `GAP_AUDITOR`)
- `oracle_suite/` 100% PASS on strictly held-out PMS + GREEN vocal phrases, `max_abs_sample_diff == 0.0` on untouched siblings, RT budget verified (`<= 0.85 ms / 128` target, `<= 1.50 ms` kill, `<= 2.00 ms` `wasm32`, `<= 2.0 MiB` WASM, `< 1 ms` MIDI/OSC event dispatch), clean worktrees, and verified baseline-vs-new delta table.

---

## 4. Exact First Move (Launch Wave 0 in 3 Parallel Isolated Worktrees)
1. **`0A` (`M1`):** Fix `symp-chimera` `56+2 E0433` + `[features]` + M5/wasm32 bench.
2. **`0B` (`R1–R6`):** Clean all 6 DSP bug clusters in `src/vocal.rs` (re-bench 28/28 `ref/vocal_synth/`).
3. **`0C` (`P0` / `BASE_CAMP`):** Stage `VocalSet` + `CSD KAIST`, build `oracle_suite/` (`>= 12` labeled pairs + 6-corruption blind-spot suite), measure incumbent `invert_virtuoso.py` / `mel_autopsy.py` / `hb_adjoint_fitter.py` / `uncanny_gate.py`.
