# DeFormer Research Evaluation & Action Report for the Uncanny-Valley Gap-Closing Agent

**Repository:** `xirtus/pms` (`/Users/xmacbookm5/Projects/pms-education`)  
**Target Audience:** Uncanny-Valley Gap-Closing Agent & `pms` Physics/Calibration Pipeline  
**Reference Research:** *DeFormer: Latent-Based Music Source Separation Beyond Four Stems* — Or Tal & Yossi Adi (Meta / [`facebookresearch.github.io/DeFormer`](https://facebookresearch.github.io/DeFormer/), [`facebookresearch/DeFormer`](https://github.com/facebookresearch/DeFormer))  
**Anchored Against:** [`FINAL_MILE_PERFECTION_REPORT.md`](FINAL_MILE_PERFECTION_REPORT.md), [`TWELVE_MOONSHOTS_TO_0_2_DB.md`](TWELVE_MOONSHOTS_TO_0_2_DB.md), [`CAPTURE_METHODOLOGY.md`](CAPTURE_METHODOLOGY.md), [`tools/diff_fit/train_exciter_ssm.py`](../tools/diff_fit/train_exciter_ssm.py), [`tools/bench/invert_virtuoso.py`](../tools/bench/invert_virtuoso.py), [`tools/bench/uncanny_gate.py`](../tools/bench/uncanny_gate.py), [`src/exciter_ssm.rs`](../src/exciter_ssm.rs), and [`src/player_state.rs`](../src/player_state.rs).

---

## Executive Summary

Meta's **DeFormer** expands neural Music Source Separation (MSS) from the standard 4-stem convention (`drums, bass, vocals, other`) to **12 instrument-group stems** (`drums, bass, vocals, piano, acoustic guitar, electric guitar, wind, pitched percussion, keys, sitar, SFX, strings`), reaching **`6.59 dB` mean cSDR** (`+1.06 dB` over 4 retrained 12-stem baselines) via **latent-space modeling**, **expanded cross-source interaction**, **sparse/skewed supervision**, and **adversarial perceptual fine-tuning** (`deformer_paper_adv`, `155.8M` params; `DeFormer-S`, `46.0M` params; licensed **CC BY-NC 4.0**).

### Bottom-Line Verdict for the Gap-Closing Agent

| Dimension | Verdict | Why |
| :--- | :---: | :--- |
| **Using DeFormer stems for DSP / resonator / exciter fitting** | **HARD NO** | `~6.6 dB` cSDR (~20–25% bleed/distortion) + latent-codec phase reconstruction destroys `PLV(H2–H8)`, `0–60 ms` onset staggering, `HNR` (`30–43 dB` real), and sub-dB body/bore fits. |
| **Shipping DeFormer code/weights or NC-derived parameters in `pms` / `Moan`** | **HARD NO** | `xirtus/pms` is **MIT OR Apache-2.0**; DeFormer is **CC BY-NC 4.0** (non-commercial only). Zero NC artifacts may enter the repo or automated weight-export pipeline. |
| **Adopting DeFormer's *training & evaluation methodology* immediately** | **YES — NOW** | Four clean-room upgrades slot directly into `train_exciter_ssm.py`, `invert_virtuoso.py`, and `uncanny_gate.py` today (adversarial perceptual fine-tuning, sparse-regime loss reweighting, producer-tell gates, and clean-multitrack mix-swap A/B testing). |
| **Using DeFormer locally as an informal human-phrasing microscope** | **YES (R&D ONLY)** | Safe for personal/research listening tests (`mix − stem + pms` swap-ins) and studying macro playing gestures (e.g., sitar *meend*, guitar bends, horn swells) that inspire hand-written `PlayerState` physics—never as direct fitting targets. |
| **New Research Moonshots unlocked by DeFormer's paradigm** | **5 NEW BETS** | Cross-source ensemble coupling (**#13**), latent uncanny confusion critic (**#14**), physics-prior analysis-by-synthesis (**#15**), 11-family continuous phrasing expansion (**#16**), and arrangement-aware physical voicing (**#17**). |

---

## 1. Forensic Reality Check: DeFormer's Ceiling vs. PMS's Current Precision

Before deciding what to integrate, the gap-closing agent must weigh the **signal-to-noise gap** between neural 12-stem separation and PMS's current acoustic accuracy:

| Metric / Dimension | PMS Current Pipeline (`pms-education`) | DeFormer 12-Stem Output | Compatibility |
| :--- | :--- | :--- | :---: |
| **Reference HNR / Cleanliness** | `30–43 dB` HNR (`ref/cc0_solos/`, `ref/iowa_mis/`, 0-click HAL captures) | `6.59 dB` mean cSDR (~20–25% bleed + distortion energy) | **Incompatible for timbre/DSP** |
| **Resonator / Body Accuracy** | `0.01–0.90 dB` L1 (`fit_resonators.py`, `IowaBellResonator`, `SOLO_VIOLIN`) | Spectral bleed + latent comb/masking notches (`3–10+ dB` local error) | **Destructive to LTI fits** |
| **Phase & Attack Micro-Structure** | Auditing `2 ms` harmonic bloom (`H1` vs `H2–H8`), `PLV(H2–H8)`, `SFM(0–20 ms)` | Neural latent decoder re-synthesizes phase & transients | **Destructive to attack/PLV fits** |
| **Instrument Granularity** | **100 individual calibrated instruments** across 11 families | **12 coarse family buckets** (`wind` merges trumpet, sax, clarinet, flute, oboe) | **Coarse; useful only at macro level** |
| **Macro Performance Trajectory** | Currently only **6 solo demos** (`trumpet`, `alto_sax`, `tenor_sax`, `violin`) | Can isolate `f0`, vibrato, onset timing, dynamics from *any* full mix | **High value for phrasing R&D** |
| **License Compatibility** | **MIT OR Apache-2.0** (commercial-safe, zero external crates) | **CC BY-NC 4.0** (non-commercial research/personal only) | **Strict clean-room wall required** |

---

## 2. Hard Guardrails (What the Gap-Closing Agent Must NOT Do)

1. **Never feed separated audio into acoustic fitters:**
   Do **not** point `tools/diff_fit/fit_resonators.py`, `tools/bench/phys_fit.py`, `tools/diff_fit/train_exciter_ssm.py`, or `tools/diff_fit/train_violin_ssm.py` at DeFormer-separated stems. Doing so will re-introduce the exact spectral holes, phase artifacts, and `+10 dB` inter-harmonic mud that `FINAL_MILE_PERFECTION_REPORT.md` spent weeks diagnosing and eliminating.
2. **Enforce strict MIT/Apache-2.0 IP hygiene:**
   - Do **not** add `facebookresearch/DeFormer` as a submodule, dependency, or CI script in `xirtus/pms`.
   - Do **not** export Rust constants (`src/exciter_ssm.rs`, `src/player_state.rs`, `src/voicing_tables.rs`) trained or gradient-fitted on audio processed by CC BY-NC checkpoints.
   - All automated dataset expansion and training must use **permissive/clean-room multitracks** (see Section 5 dataset substitution table) or MIT-licensed tools.
3. **Do not abandon single-instrument dry captures (`CAPTURE_METHODOLOGY.md`):**
   Anechoic Iowa MIS, clean CC0 solos, and bit-exact CoreAudio HAL captures remain the **only** valid ground truth for sub-dB body modes, WDF tone-holes, lip/reed bifurcations, and thermal rosin tribology.

---

## 3. Immediate Integrations for the Gap-Closing Agent (Clean-Room, Ship This Week)

Four high-impact methodological transfers from DeFormer's research directly address active bottlenecks in the gap-closing agent's current codebase—with **zero CC BY-NC dependency** and **zero Rust runtime bloat**.

### Integration 1: Adversarial Perceptual Fine-Tuning Stage in `tools/diff_fit/train_exciter_ssm.py`

* **DeFormer Research Lesson:** Meta ships an adversarially fine-tuned checkpoint (`deformer_paper_adv`) alongside `deformer_paper` because optimizing distortion/spectral-distance metrics alone (`cSDR`, L1, `log_mel_db`) produces overly smooth, smeared transients and subtle metallic/underwater artifacts. Adding a lightweight adversarial perceptual stage dramatically sharpens subjective audio realism in producer blind tests—even when raw L1 metrics remain flat.
* **Exact PMS Gap:** `tools/diff_fit/train_exciter_ssm.py` currently trains `ExciterSsm<16>` (`11,340 bytes` pure Rust in `src/exciter_ssm.rs`) using **only** differentiable `active_log_mel_db` (lines 7–9). Pure mel-L1 optimization cannot see inter-harmonic phase locking (`PLV H6–H8`) or micro-transient crispness, risking the exact Goodhart's Law trap documented in Moonshot 11.
* **Immediate Implementation Spec:**
  1. Add an optional `--adv-stage` second fine-tuning phase (`100–150` steps, lower LR `1e-4`) in [`tools/diff_fit/train_exciter_ssm.py`](../tools/diff_fit/train_exciter_ssm.py) using a clean-room PyTorch **Multi-Resolution STFT Discriminator (`MRD`, FFT sizes `256/512/1024/2048`) + Multi-Period Discriminator (`MPD`, periods `[2, 3, 5, 7, 11]`)** with Hinge GAN + L1 Feature-Matching loss (`λ_adv = 0.05`, `λ_fm = 2.0`), anchored by the existing `active_log_mel_db` term (`λ_mel = 1.0`).
  2. Keep the exact `alpha_max <= 0.25` energy-passivity clamp active during adversarial fine-tuning so the discriminator **cannot** push `ExciterSSM-16` into self-oscillation or runaway gain.
  3. **Zero Rust runtime cost:** Exports the exact same `ExciterSsmWeights<16>` (`11,340 bytes`) into [`src/exciter_ssm.rs`](../src/exciter_ssm.rs).
* **Acceptance Gate:** `active_log_mel_db` must stay within `+0.10 dB` of mel-only baseline while improving `PLV(H6–H8)` error, `SFM(0–20 ms)` onset grain, and `tools/bench/uncanny_gate.py` pass rate.

### Integration 2: Sparse & Skewed-Regime Supervision Weighting in `train_exciter_ssm.py` and `invert_virtuoso.py`

* **DeFormer Research Lesson:** Moving from 4 to 12 stems broke uniform supervision because sparse/rare events were drowned out by high-duty-cycle majority frames. DeFormer's key training win came from explicitly reweighting **sparse and skewed supervision regimes**.
* **Exact PMS Gap:** PMS suffers from severe **temporal & dynamic skew** in continuous solo optimization:
  - In a 15 s solo (`trumpet_jazz`, `tenor_sax_jazz`, `violin_bach`), `~80%` of active frames are comfortable `mf` sustain—where PMS's `harm` is already near the human floor (`1.17 dB`).
  - Meanwhile, **`< 10%` of frames are `0–60 ms` attack ignitions, legato/detached note joins, `pp` breathy edges, and `ff` nonlinear peaks**—and those exact sparse frames account for PMS's worst remaining errors (`attack_60ms_db = 4.77–9.17 dB`, transition dips `-9.92` to `-17.51 dB`).
* **Immediate Implementation Spec:**
  1. Compute a per-frame **regime importance mask $w[t]$** in [`tools/bench/invert_virtuoso.py`](../tools/bench/invert_virtuoso.py) (Stage 3 IRLS objective) and [`tools/diff_fit/train_exciter_ssm.py`](../tools/diff_fit/train_exciter_ssm.py):
     - `w[t] = 4.0` during `[on_t, on_t + 60 ms]` (attack bifurcation & harmonic bloom)
     - `w[t] = 3.0` during `[join_t - 40 ms, join_t + 60 ms]` (legato/valve/bow-change coherence)
     - `w[t] = 2.5` on dynamic extremes (`< 15th` or `> 85th` percentile active RMS, or rapid `|dRMS/dt|`)
     - `w[t] = 1.0` on steady sustain; `w[t] = 0.0` on non-active silence (preventing silent-frame gradient dilution)
  2. Normalize $\tilde{w}[t] = w[t] / \text{mean}(w)$ so total gradient scale and learning rates remain invariant.
  3. Add a **worst-decile CVaR / focal mel term** (`0.25 * mean(top_10%_frame_errors)`) so hard notes/registers cannot hide behind easy sustain notes.
* **Expected Impact:** Directly targets the `4.77–9.17 dB` `attack_60ms_db` gap and `-17.5 dB` transition dips in 1 day of Python work.

### Integration 3: Producer-Tell Perceptual Composite Gate in `tools/bench/uncanny_gate.py`

* **DeFormer Research Lesson:** DeFormer's human evaluation with professional music producers reinforced that **single scalar distortion metrics (`cSDR` / `log_mel_db`) miss the exact artifacts trained ears hear in < 2 seconds**: synthetic periodicity/buzz, onset unnaturalness, and contextual integration.
* **Exact PMS Gap:** [`tools/bench/uncanny_gate.py`](../tools/bench/uncanny_gate.py) currently checks seed-to-seed attack variance (`atk_var`), vibrato bloom/`harm_corr`, and pitch settle/sag—great reference-free checks, but it does not yet enforce the **four structural forensic tells** uncovered in [`FINAL_MILE_PERFECTION_REPORT.md`](FINAL_MILE_PERFECTION_REPORT.md).
* **Immediate Implementation Spec:** Add a `--producer-audit` mode to [`tools/bench/uncanny_gate.py`](../tools/bench/uncanny_gate.py) (reusing helpers from [`tools/bench/mel_autopsy.py`](../tools/bench/mel_autopsy.py)) that flags hard regressions on:
  1. **High-Harmonic Phase Lock (`PLV H6–H8`):** Fail if sustained `PLV(H6–H8) > 0.55` or fails to decay below `PLV(H2–H3)` (catches the `7.3×` buzzy-periodic tell).
  2. **Attack Harmonic Stagger Sign:** Measure `t(-6 dB)` for `H1` vs `H2–H4` vs `H5–H8` at `2 ms` hop; flag inverted blooms (e.g., `H2` firing `> 8 ms` before `H1` on woodwinds) and dead startup lags (`< -50 dBFS` in first `20 ms`).
  3. **Sustain Partial Independence (`CV H2–H4` & lockstep $r$):** Flag frozen sustain where `CV(H2–H4) < 1.0 dB` or pairwise partial lockstep $r > 0.55$ on continuous phrases.
  4. **Interstitial Dead-Gap & Stereo-Honesty Check:** Flag any inter-note gap `< -95 dBFS` (`dead_digital_gap`) and verify mono/anechoic match when `room == 0.0`.

### Integration 4: Clean-Room "Mix-Swap A/B" Benchmark (`tools/bench/mix_swap_ab.py`)

* **DeFormer Research Lesson:** Real instruments live inside dense multi-stem mixes; evaluating only isolated solo clips exaggerates tiny static EQ differences while missing mix-translation flaws (transient punch, midrange projection, dynamic breathing, stereo/room cohesion).
* **Immediate Implementation Spec:**
  1. Build a lightweight `tools/bench/mix_swap_ab.py` harness consuming **clean, dry open multitracks** (**URMP**, **MedleyDB**, **MoisesDB**—zero neural bleed, clean licenses):
     - Extract MIDI + expression from a single dry target stem (`trumpet`, `violin`, `sax`, `acoustic_guitar`, `piano`, `bass`, `cello`, `flute`).
     - Render the PMS duplicate via `invert_virtuoso.py` (or raw-MIDI `PlayerState` mode to test autonomous realism!).
     - Output three loudness-matched WAVs for blind ABX listening:
       - `01_real_mix.wav` (`backing + real_stem`)
       - `02_pms_mix_virtuoso.wav` (`backing + pms_inverted_stem`)
       - `03_pms_mix_raw_midi.wav` (`backing + pms_autonomous_player_stem`)
  2. *(Optional Local Personal R&D Only — Never Committed):* For personal listening exploration on commercial tracks with rare instruments (`sitar`, `electric_guitar`, `wind`), a human developer may run DeFormer locally offline outside the repo to generate a quick minus-one bed (`mix − deformer_stem + pms_stem`), strictly for ear-training/qualitative critique—never for automated metrics or parameter fitting.

---

## 4. Five New Moonshots Unlocked by DeFormer Research (Moonshots 13–17)

These five moonshots extend [`TWELVE_MOONSHOTS_TO_0_2_DB.md`](TWELVE_MOONSHOTS_TO_0_2_DB.md) by translating DeFormer's core scientific breakthroughs (**cross-source interaction**, **latent music representations**, **12-stem decomposition**, **sparse supervision**, and **adversarial perceptual realism**) into **zero-sample, pure-Rust physical modeling**.

---

### Moonshot 13: Cross-Source Acoustic & Performer Interaction (`CrossVoiceCoupler`)

* **(a) The Uncanny-Valley Bottleneck It Crushes:**  
  DeFormer outperformed four strong 12-stem baselines by `+1.06 dB` specifically by **expanding cross-source interaction**—exploiting the fact that simultaneous instruments in a musical performance are physically and musically coupled, never independent. In `xirtus/pms`, even when individual solo instruments approach the human floor, multi-instrument racks (`PmsRack`, `ensemble_engine`, `ViolinEnsemble`, `Moan` tracks) still suffer from the **"sterile isolated-stems" uncanny tell**: voices sum linearly on a dry bus with zero sympathetic acoustic bleed and zero musical interaction between players.
* **(b) Mechanism & Architecture:**  
  Introduce a two-layer real-time **Cross-Source Interaction Engine** in [`src/ensemble.rs`](../src/ensemble.rs) / [`src/coupled_resonator.rs`](../src/coupled_resonator.rs):
  1. **Physical Acoustic Cross-Coupling (Stage Bleed & Sympathetic Excitation):** Tap a low-cost broadband/sub-band stage-pressure bus `P_stage[n]` across active voices in `PmsRack` / `SexosModBus` and route attenuated, distance-delayed acoustic energy into passive physical resonators already in the codebase (`CoupledResonator`, `BodyResonatorFx`, piano undamped sympathetic strings, drum snare-wire rattle excited by bass/kick/brass SPL, harp/sitar/cello sympathetic string bloom).
  2. **Performer-Level Cross-Source Attention (`PlayerState` Ensemble Coupling):** Broadcast compact `200 Hz` control summaries (`[rms, f0_bass, centroid, onset_pulse, vibrato_phase]`) across active voices so each voice's [`PlayerState`](../src/player_state.rs) executes physical ensemble rules:
     - **Just-Intonation Harmonic Gravity:** Pull sustained thirds/fifths `±3–14 cents` toward pure integer ratios relative to the active bass/root voice.
     - **Vibrato Phase Anti-Locking:** Actively push section players (`section_violin`, brass chorales) away from synchronous vibrato phase to eliminate synthetic chorus/flanging.
     - **Breath & Bow-Change Staggering:** Offset catch-breaths and bow reversals across section members so sustained chords never dip together.
* **(c) Research Anchor:** DeFormer (*Cross-Source Interaction* across 12 simultaneous stems, Tal & Adi, Meta); PMS's existing bidirectional `CoupledResonator` (`src/coupled_resonator.rs`) and `SexosModBus` (`src/sexos.rs`).
* **(d) Expected Uncanny-Valley Impact:** Eliminates the #1 multi-track/orchestral synthetic tell ("pasted-together solo tracks") and unlocks living chamber/band realism in `Moan` and `PmsRack`.
* **(e) Zero-Sample / Pure-Rust Plan:** ~40–80 extra FLOPs/sample per active rack voice; zero heap allocations; deterministic per seed; toggleable via `cross_coupling: f64` (`0.0` preserves bit-identical solo renders).

---

### Moonshot 14: Clean-Room Latent "Uncanny Confusion Matrix" & Latent-Space Adversarial Critic

* **(a) The Uncanny-Valley Bottleneck It Crushes:**  
  Frame-averaged `log_mel_db` cannot tell *what* a synthetic artifact sounds like to a human brain—e.g., whether a slightly miscalibrated `alto_sax` drifts perceptually toward `oboe` or `synth_keys`, or whether `solo_violin` drifts toward `bowed_pad`. Meanwhile, raw-waveform GAN discriminators can be unstable to train on small solo corpora.
* **(b) Mechanism & Architecture:**  
  Adopt DeFormer's **latent-space modeling paradigm** strictly offline inside `tools/diff_fit/` using permissive/open audio codecs (**Descript Audio Codec `DAC`** / **EnCodec** / **MERT**—zero NC risk):
  1. **12+ Class Latent Timbre-Confusion Probe (`tools/bench/latent_uncanny_probe.py`):** Train a tiny linear/MLP probe on frozen codec latents from clean dry corpora (`Iowa MIS`, `Philharmonia`, `URMP`, `VCSL`) to classify all 11 PMS acoustic families + sub-instruments (`acoustic_guitar` vs `electric_guitar`, `piano` vs `keys`, `sitar`, `trumpet` vs `sax` vs `clarinet`, `violin` vs `cello`). Run every PMS instrument render through this probe to produce an automated **Uncanny Confusion Matrix** (e.g., `solo_violin: 78% violin, 14% synth_keys, 8% cello`) + **Fréchet Latent Distance (FLD)** per instrument!
  2. **Latent-Space Adversarial Critic for `train_exciter_ssm.py` (Upgrading Moonshot 11):** Run a lightweight WGAN-GP / Hinge critic directly in frozen `DAC` continuous latent space during offline `ExciterSSM-16` and differentiable physics training. Because codec latents already factor out trivial micro-phase shifts while preserving timbre, grain, and periodicity, latent critics converge far faster and penalize synthetic buzz directly.
* **(c) Research Anchor:** DeFormer's latent-space separation + adversarial perceptual fine-tuning (Tal & Adi); Moonshot 11 (`DAC`/`MERT`/`CLAP` perceptual loss in `TWELVE_MOONSHOTS_TO_0_2_DB.md`).
* **(d) Expected Uncanny-Valley Impact:** Gives the gap-closing agent an **automated, quantitative "sounds like a synth vs. sounds like a real instrument" scoreboard** across all 100 instruments—preventing Goodharting on `log_mel_db`.
* **(e) Zero-Sample / Pure-Rust Plan:** 100% offline Python (`tools/bench/latent_uncanny_probe.py` + `tools/diff_fit/perceptual_loss.py`); **0 bytes / 0 FLOPs** in Rust runtime.

---

### Moonshot 15: Physics-Prior "Analysis-by-Synthesis" Stem Resynthesis (`PhysDeFormer` Loop for `Moan` & `PerfFlow-16`)

* **(a) The Uncanny-Valley Bottleneck It Crushes:**  
  Pure neural 12-stem separation hits a hard `~6.6 dB` cSDR ceiling because overlapping harmonics cannot be cleanly unmixed by masks/latents alone without bleed and vocoder artifacts. Simultaneously, PMS's **Moonshot 12 (`PerfFlow-16`)** and **`PlayerState`** are starved for massive, diverse, real-world expressive human performance trajectories across all 11 instrument families.
* **(b) Mechanism & Architecture:**  
  Invert the relationship between source separation and physical modeling: use a **clean-room MIT-licensed separator** (e.g., `Demucs` or an open-trained multi-stem model) solely as a **noisy coarse front-end**, and use **PMS's 100 white-box physical engines + `invert_virtuoso.py` as a strict physical projection prior**:
  1. Coarse separator isolates a noisy stem from a real multi-instrument recording.
  2. Robust macro tracker extracts *bleed-tolerant* control targets (`f0`/pYIN pitch contour, onset/offset grid, vibrato rate/depth, phrase-level RMS envelope, articulation class)—explicitly ignoring high-frequency spectral bleed.
  3. `invert_virtuoso.py` projects those macro gestures onto the exact **playable physical manifold** of the matching PMS instrument (e.g., Schelleng bow-force wedge, physical reed/lip dynamics, guitar pluck/strum mechanics), rendering a **100% bleed-free, phase-coherent, 48 kHz re-synthesized stem** plus its exact **human control trajectory `C(t)`**.
  4. Harvest thousands of validated `C(t)` trajectories to train **Moonshot 12 (`PerfFlow-16`, `< 20 KB` pure Rust flow-matching micro-performer)**—while unlocking a killer **`Moan` DAW feature**: *"Audio-to-Editable-Physical-Instrument"* (extract any part from a reference track directly into an editable, zero-bleed PMS track with full MIDI, articulation, and `Wear` control!).
* **(c) Research Anchor:** DeFormer's 12-stem taxonomy + PMS's `invert_virtuoso.py` (Moonshot 2) & `PerfFlow-16` (Moonshot 12).
* **(d) Expected Uncanny-Valley Impact:** Scales human phrasing training data for `PlayerState` / `PerfFlow-16` by **100×** across genres (jazz, classical, rock, acoustic folk, Indian classical) without ever contaminating PMS timbre with neural separation artifacts.
* **(e) Zero-Sample / Pure-Rust Plan:** Offline Python pipeline (`tools/diff_fit/phys_resynth.py`) using only MIT/permissive front-ends; distilled outputs are pure symbolic `PlayerState` rules or `< 20 KB` `PerfFlow-16` control-space weights in Rust.

---

### Moonshot 16: Full 11-Family Continuous-Solo & Idiomatic Phrasing Expansion (Closing the Non-Brass/Strings Blind Spot)

* **(a) The Uncanny-Valley Bottleneck It Crushes:**  
  DeFormer's 12-stem taxonomy highlights a glaring asymmetry in PMS's current uncanny-valley campaign: **100% of our current `out/pms_demos/` continuous-solo benchmarks and `invert_virtuoso.py` palettes focus on just 3 families** (`trumpet`, `alto_sax`/`tenor_sax`, `violin`). Meanwhile, PMS ships calibrated physical models for **Piano/Keys, Acoustic & Electric Guitar, Sitar/Koto/Guzheng/Banjo, Bass, Mallets/Steelpan, Free-Reeds, Organs, and Drums**—calibrated mainly on isolated static notes (`ref/sitar`, `ref/electric_guitar_di`, VCSL SFZs) with zero continuous-solo phrasing benchmarks!
* **(b) Mechanism & Architecture:**  
  Mirror DeFormer's full instrument-group breadth in [`tools/bench/invert_virtuoso.py`](../tools/bench/invert_virtuoso.py) (`INSTRUMENT_TRAJ_CONTROLS`) and `out/pms_demos/` using **clean, dry, open-licensed continuous-solo corpora** (no stem separation required!):
  - **Acoustic & Electric Guitar:** **GuitarSet** (hexaphonic pickup + mic recordings with exact per-string MIDI!) → calibrate micro-arpeggio strum spread, pick-position dynamics, fret-buzz/slide noise, and palm-mute damping.
  - **Piano & Keys:** **MAESTRO** (aligned Steinway audio + exact Disklavier MIDI!) → calibrate continuous half-pedaling (`CC64`), re-pedaling, duplex sympathetic bloom, and rubato velocity-to-hammer brightness curves.
  - **Sitar & World Plucked/Winds:** **Saraga** (Hindustani/Carnatic research corpus) + CC0 solos → model continuous *meend* pitch-bend curves, *jawari* bridge-buzz dynamic modulation, and *chikari* rhythmic drone phrasing in `src/world_plucked.rs` and `src/player_state.rs`.
  - **Bass, Winds, Strings, Percussion:** **URMP**, **MedleyDB**, **MoisesDB**, **Groove MIDI Dataset** → add dedicated continuous-phrase duplication demos and per-family `INSTRUMENT_TRAJ_CONTROLS` palettes.
* **(c) Research Anchor:** DeFormer's 12-stem coverage (`piano`, `acoustic_guitar`, `electric_guitar`, `keys`, `sitar`, `pitched_percussion`, `wind`, `strings`, `bass`, `drums`); PMS's existing `invert_virtuoso.py` architecture.
* **(d) Expected Uncanny-Valley Impact:** Prevents PMS from becoming "hyper-realistic brass/violin + robotic guitars/pianos/world instruments"; brings all 11 families under the same `uncanny_gate.py` + `invert_virtuoso.py` discipline.
* **(e) Zero-Sample / Pure-Rust Plan:** Pure Python benchmark expansion + family-specific idiomatic phrasing laws in [`src/player_state.rs`](../src/player_state.rs) (`GuitarStrumState`, `PedalState`, `MeendSlideState`). Zero samples, zero external crates.

---

### Moonshot 17: Arrangement-Aware Physical Voicing (`MixContext` Real-Time Technique Adaptation)

* **(a) The Uncanny-Valley Bottleneck It Crushes:**  
  DeFormer's paper emphasizes that real mixes suffer heavy spectral/timbral entanglement between neighboring instrument groups (`piano ↔ keys ↔ strings ↔ guitars`). When a human musician plays inside a dense band vs. an intimate solo, they do **not** keep identical physical technique and let an engineer fix it with static EQ: a violinist moves closer to the bridge with higher bow pressure to cut through an orchestra; an acoustic guitarist picks crisper near the bridge in a rock mix and warmer over the soundhole in a solo; a brass player tightens embouchure and raises projection.
* **(b) Mechanism & Architecture:**  
  Add a single real-time physical macro **`mix_density` / `arrangement_context` $\in [0, 1]$** (controllable manually via CC, or auto-driven at `200 Hz` by a sidechain spectral-energy bus in `Moan` / `PmsRack` / `SexosModBus`) that smoothly shifts **physical playing technique parameters** instead of post-EQ:
  - *Bowed Strings:* shifts `bow_position` (`sul tasto → sul ponticello`), `bow_pressure`, and early-reflection ratio.
  - *Plucked / Guitars:* shifts pluck point $\beta$ (`0.22 → 0.10` toward bridge), pick hardness, and body-knock prominence.
  - *Brass / Reeds:* shifts `lip_tension`/`embouchure`, vocal-tract $F_2$ projection, and `bell_directivity` mic axis.
  - *Pianos / Keys:* shifts felt-hammer hardness, lid/mic proximity, and sympathetic sustain damping.
* **(c) Research Anchor:** DeFormer's cross-source spectral entanglement findings + acoustic radiation directivity (`src/body.rs`, `src/reverb.rs`).
* **(d) Expected Uncanny-Valley Impact:** Makes PMS instruments behave like living session musicians who physically adapt their touch to the mix—closing the final "mix-context uncanny valley" that solo-only benchmarks never test.
* **(e) Zero-Sample / Pure-Rust Plan:** ~15 FLOPs per control tick (`CTRL = 32/64`) in [`src/player_state.rs`](../src/player_state.rs) + optional sidechain envelope follower in [`src/moan.rs`](../src/moan.rs) / [`src/sexos.rs`](../src/sexos.rs).

---

## 5. Action Plan & Clean-Room Dataset Matrix for the Gap-Closing Agent

### Recommended Execution Order

| Priority | Action Item | Files Touched | License Risk | Target Metric / Gate |
| :---: | :--- | :--- | :---: | :--- |
| **P0 (Today)** | **Integration 2:** Add sparse/skewed regime weighting (`4×` onset, `3×` join, `2.5×` dynamic extremes + top-10% focal term) | `tools/bench/invert_virtuoso.py`, `tools/diff_fit/train_exciter_ssm.py` | **None** | Cut `attack_60ms_db` (`4.77–9.17 → < 2.5 dB`) & transition dips |
| **P0 (Today)** | **Integration 3:** Add `--producer-audit` checks (`PLV H6–H8`, `2 ms` onset stagger sign, `CV H2–H4`, dead-gap guard) | `tools/bench/uncanny_gate.py` | **None** | Automated CI gate catching all 4 forensic tells |
| **P1 (This Week)** | **Integration 1:** Add optional `--adv-stage` MRD+MPD adversarial perceptual fine-tuning to `ExciterSSM-16` trainer | `tools/diff_fit/train_exciter_ssm.py` | **None** | Sharper transients & lower `PLV` lock with `0 B` Rust overhead |
| **P1 (This Week)** | **Integration 4:** Build `tools/bench/mix_swap_ab.py` on clean dry multitracks (`URMP` / `MedleyDB` / `MoisesDB`) | `tools/bench/mix_swap_ab.py` | **None** | Blind A/B mix-swap validation (`real` vs `pms` in mix) |
| **P2 (Next Wave)** | **Moonshot 14:** Build clean-room `DAC`/`MERT` latent confusion probe (`latent_uncanny_probe.py`) | `tools/bench/latent_uncanny_probe.py` | **None** | 100-instrument "synth vs. real" confusion matrix |
| **P2 (Next Wave)** | **Moonshot 16:** Expand `invert_virtuoso.py` + `out/pms_demos/` to Guitars (`GuitarSet`), Piano (`MAESTRO`), Sitar (`Saraga`), Bass/Drums | `tools/bench/invert_virtuoso.py`, `src/player_state.rs` | **None** | Continuous-solo parity across all 11 families |
| **P3 (Moonshots)** | **Moonshots 13, 15, 17:** `CrossVoiceCoupler`, `PhysDeFormer` analysis-by-synthesis, `MixContext` physical voicing | `src/ensemble.rs`, `src/player_state.rs`, `src/coupled_resonator.rs` | **None** | Indistinguishable multi-instrument ensemble & mix realism |

### Clean-Room Dataset Substitution Table (Replacing Any Need for CC BY-NC Stem Separation)

| DeFormer 12-Stem Bucket | Clean-Room Dry Dataset (Zero Neural Bleed, True `> 35 dB` HNR) | Best Use in PMS Perfection Pipeline |
| :--- | :--- | :--- |
| **`piano` / `keys`** | **MAESTRO** (audio + exact Disklavier MIDI), **Iowa MIS**, **VCSL** | Continuous pedaling, hammer velocity, duplex resonance |
| **`acoustic_guitar` / `electric_guitar`** | **GuitarSet** (hexaphonic per-string audio + MIDI), `ref/electric_guitar_di/` | Strum timing, pluck position, fret buzz, bends, slides |
| **`strings`** | **URMP** (aligned chamber multitracks + scores), **Iowa MIS**, **Bach CC0** | Bow trajectories, cross-voice intonation & vibrato anti-lock |
| **`wind` (brass & woodwinds)** | **URMP**, **Iowa MIS**, **Philharmonia**, `ref/cc0_solos/` | Attack bifurcations, vocal-tract voicing, fingering impedance |
| **`sitar` / world** | **Saraga** (Hindustani/Carnatic corpus), **CompMusic**, CC0 solo stems | *Meend* bends, *jawari* modulation, sympathetic timing |
| **`drums` / `pitched_percussion`** | **Groove MIDI Dataset** / **ENST-Drums**, **VCSL**, **Iowa MIS** | Micro-timing swing, stick transients, ghost-note velocity arcs |
| **Full Multi-Stem Mix-Swap** | **MoisesDB**, **MedleyDB**, **Slakh2100**, **URMP** | `mix_swap_ab.py` blind listening & `CrossVoiceCoupler` calibration |

---

> **Summary Directive for the Gap-Closing Agent:** Treat DeFormer as **methodological rocket fuel, not an audio data source**. Immediately port its **adversarial perceptual fine-tuning**, **sparse-regime reweighting**, and **producer-rubric mindset** into `train_exciter_ssm.py`, `invert_virtuoso.py`, and `uncanny_gate.py`, keep a strict **MIT/Apache-2.0 clean-room firewall** against CC BY-NC weights/stems, and use its **cross-source interaction** and **latent-space** insights to unlock Moonshots 13–17.
