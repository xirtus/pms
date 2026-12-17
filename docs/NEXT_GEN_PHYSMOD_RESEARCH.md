# Next-Generation Physical Modeling & Acoustics Research for `xirtus/pms`

**Authoring Context:** Grounded directly in source-level audits of `src/trumpet.rs`, `src/bowed_string.rs`, `src/violin.rs`, `src/body.rs`, `src/reed.rs`, `src/voicing.rs`, `src/voicing_tables.rs`, `src/player_state.rs`, `src/non_note.rs`, `src/reverb.rs`, `src/presets.rs`, `tools/bench/floor.json`, `tools/bench/v2.json`, `out/pms_demos/`, `out/cc0_compare/`, `uncanny_valley_realism_report.md`, and `non_note_isolation_report.md`, synthesized with state-of-the-art computational acoustics and differentiable DSP literature.

---

## Executive Summary

Over recent waves, `xirtus/pms` has made major progress: steady-state harmonic balance (`harm`) on held-out single notes already sits near the human reference floor (`1.171 dB` median across 50 instruments in `tools/bench/v2.json` vs. `1.144 dB` in `tools/bench/floor.json`), and shared `PlayerState` (`src/player_state.rs`) plus `NonNoteEngine` (`src/non_note.rs`) introduced bow-arm/lung kinematics, delayed vibrato bloom, attack bifurcation jitter, and resonator-injected non-note artifacts.

Yet against **real continuous CC0 / Public Domain solos and anechoic Iowa MIS recordings** (`out/pms_demos/` and `out/cc0_compare/`), PMS still sits at **`5.12–10.09 dB` `log_mel_db`** (and `6.12 dB` `atk` error in `v2.json` vs. `1.53 dB` in `floor.json`), triggering subtle "uncanny/synthetic" tells in human listening.

### Answers to the Two Critical Questions

1. **What is still missing from our current plan to cross from "close" to indistinguishable?**
   Five structural bottlenecks separate PMS from true acoustic equivalence:
   - **(A) Lumped 1D delay lines + static post-EQ patches instead of true bore/body/radiation impedance:** `trumpet.rs` relies on a cylindrical delay line + 2-pole SVF bell splitter + static 5-biquad `bell_rad_eq` (`resonator_l1_db = 8.92 dB` vs. real trumpet), `reed.rs` uses a single post-bore `hole_lp` biquad instead of an in-loop tone-hole lattice and uses 1-pole+2-shelf `visco` approximations, and `SOLO_VIOLIN` (`src/body_modes.rs`) is fitted to SWAM captures rather than real acoustic violins (`resonator_l1_db = 6.82 dB` vs. real Bach solo violin).
   - **(B) Missing upstream vocal-tract acoustic coupling $Z_{vt}(\omega)$ & multi-DOF exciter mechanics:** `trumpet.rs` explicitly suppresses mouth-pressure pitch pulling and has zero vocal-tract impedance; `reed.rs` centers a single bandpass `throat_bp` at $f_0$ (and zeroes it out on clarinets at default `throat = 0.5`) rather than modeling a multi-formant upstream acoustic impedance in a bidirectional scattering junction.
   - **(C) Bowed-string 1-point, 1-polarization, isothermal friction:** `bowed_string.rs` omits **thermal rosin film state** $T(t)$, **finite bow-hair width** spatial averaging, and **dual-polarization** horizontal/vertical string coupling at the bridge.
   - **(D) Phase-cancelling transitions, dead digital gaps, and double/mismatched stage acoustics:** Crossfading two out-of-phase delay tubes in `trumpet.rs` produces **`-17.51 dB` transition dips** (vs. **`-2.31 dB` real**); `tenor_sax` still hits **`dead_digital_gap = true` (`-108.22 dB`)**; anechoic Iowa MIS demos (`trumpet_iowa_a4`, `alto_sax_iowa_a4`) are rendered with `room = 0.5–0.55` (`tail/gap = 13.72 dB`), while `Voiced::Air` runs on top of engine-native `StageAmbience`/`Room`; and `virtual_player` is not yet wired into `StringsSynth`, `ReedSynth`, or `FluteSynth`.
   - **(E) Manual/sparse parameter fitting vs. differentiable global-to-local physics identification:** Hand-tuned 48–56 parameter arrays and sparse 5–10 note `voicing_tables` miss unseen pitch/dynamic combinations by 3–8 dB.

2. **Can pure physical modeling reach `0.2 dB` `log_mel_db`? What is the true theoretical & human-performance floor?**
   - **No—and `0.2 dB` on frame-aligned `log_mel_db` is actually *below* the human take-to-take repeatability floor.**
   - In `tools/bench/floor.json` (which scores two real takes of the *same* instrument, pitch, velocity, and room against each other with `bench.py floor`), the real-instrument floor has a median **`spec` (`log_mel_db`) of `1.803 dB`** (range **`1.454–3.071 dB`** across 10 instruments), **`atk` median `1.534 dB`**, **`env` median `1.296 dB`**, and **`harm` median `1.144 dB`**.
   - Across continuous 15-second solo takes (where vibrato phase, bow/breath micro-timing, and room turbulence accumulate), unwarped 10 ms frame-aligned `log_mel_db` between two human takes sits around **`~1.5–3.0 dB`**. Trying to drive frame-aligned `log_mel_db` to `0.2 dB` against one take would require memorizing phase-locked waveform details of that single recording—suppressing natural stochastic attack bifurcation and destroying generalization.
   - **The true "indistinguishable" ceiling:** Reaching **`1.4–2.2 dB` `spec` on anechoic single notes**, **`2.0–3.0 dB` `log_mel_db` on continuous solo duplicates** (with **`< 1.5–2.0 dB` time-averaged cepstral/resonator error `resonator_l1_db`**, **`< 2.0 dB` `atk`**, and faithful non-note/transition statistics) places pure physical modeling **inside the human take-to-take distribution**—crossing below psychoacoustic critical-band profile JNDs (`~0.5–2.0 dB`) and achieving statistical indistinguishability in blind ABX trials.

---

## 1. Forensic Audit: Where the `5–7 dB` Gap Actually Lives Today

To move beyond guesswork, we decomposed the current Dec 16 `out/pms_demos/` renders (`tools/bench/duplicate_cc0_solo.py`) alongside `out/cc0_compare/*/non_note_metrics.json`, `tools/bench/floor.json`, and `tools/bench/v2.json`.

### 1.1 Measured Benchmark Reality (`floor.json` vs. `v2.json` vs. `out/pms_demos/`)

| Benchmark / Corpus | Metric | Observed Value | Comparison / Floor | Root Cause Revealed |
| :--- | :--- | :---: | :---: | :--- |
| **`tools/bench/floor.json`** (10 real instruments, repeat takes) | `spec` (`log_mel_db`) | **1.803 dB** (1.454–3.071) | *Human repeatability floor* | Even identical-MIDI repeat takes differ by ~1.5–3.1 dB |
| **`tools/bench/floor.json`** | `atk` / `env` / `harm` | **1.534 / 1.296 / 1.144 dB** | *Human repeatability floor* | Attack & envelope vary significantly even on repeated single notes |
| **`tools/bench/v2.json`** (53 instruments vs. refs) | `spec` / `spec_ho` | **2.812 / 2.866 dB** | +1.01 dB above `floor.json` | Steady-state `harm` is at floor (`1.171 dB`), but held-out & time-varying cues lag |
| **`tools/bench/v2.json`** | `atk` / `env` / `perf` | **6.123 / 3.282 / 3.726 dB** | **+4.59 dB `atk` gap** | Attacks (`atk`) & dynamic phrases (`perf`) dominate remaining error |
| **`tenor_sax_jazz`** (15 s CC0 continuous solo) | `log_mel_db` (`full` / `avg_spec` / `env_mae`) | **5.123 / 2.32 / 2.81 dB** | `resonator_l1_db = 1.98 dB` | Time-averaged timbre is close (2.32 dB); frame dynamics & `-9.92 dB` transition dips (vs `-4.88 dB` real) inflate `full` |
| **`trumpet_taps`** (16 s PD solo) | `log_mel_db` (`full` / `avg_spec` / `env_mae`) | **6.579 / 4.13 / 4.00 dB** | `resonator_l1_db = 8.92 dB` | PMS transition dip **`-17.51 dB`** vs real **`-2.31 dB`**; residual centroid `3565 Hz` vs `1220 Hz`; outdoor `<300 Hz` rumble (`+22.5 dB` bias) |
| **`trumpet_jazz`** (15 s CC0 solo) | `log_mel_db` (`full` / `avg_spec` / `env_mae`) | **6.969 / 4.99 / 4.83 dB** | `real - pms` hi = **-7.6 dB** | PMS is +7.6 dB too bright at 2–8 kHz on mid-register jazz notes |
| **`trumpet_iowa_a4`** (4.5 s *anechoic* Iowa MIS A4 *ff*) | `log_mel_db` (`full` / `avg_spec` / `tail/gap`) | **8.504 / 8.00 / 13.72 dB** | `real - pms` lo/hi = **-11.4 / +10.8 dB** | Opposite HF tilt (+10.8 dB deficit at 2–8 kHz!) + `room=0.5, room_size=0.843` applied to *anechoic* recording (`tail/gap = 13.72 dB`) |
| **`violin_bach`** (14 s CC0 Bach solo, U87) | `log_mel_db` (`full` / `avg_spec` / `env_mae`) | **6.790 / 4.20 / 3.47 dB** | `resonator_l1_db = 6.82 dB` | Body formants `[760, 2213, 3553 Hz]` vs real `[403, 1286, 2160 Hz]`; `mid` (0.3–2 kHz) +4.2 dB hot; `interstitial_floor = -86.97 dB` vs `-69.14 dB` |
| **`alto_sax_iowa_a4`** (4.0 s *anechoic* Iowa MIS A4 *mf*) | `log_mel_db` (`full` / `avg_spec` / `env_mae`) | **10.091 / 9.45 / 9.54 dB** | `room=0.55`, `note_count=2` | False 2-note segmentation + `room=0.55` on anechoic reference + `voicing_tables` static `tongue=0.2121` override |
| **`tenor_sax` (`raw_phrase.wav`)** | `interstitial_floor_db` | **-108.22 dB** (`dead_digital_gap=true`) | Real sax: **-61.02 dB** | Voice deactivates (`self.active = false`) in gaps, dropping to digital silence with `taper_air_lag = 0.0 ms` |

### 1.2 Why `trumpet_iowa_a4` and `trumpet_jazz` Have Opposite High-Frequency Errors

A pivotal finding from our diagnostic decomposition is that **`bb_trumpet` is simultaneously `+10.8 dB` too dark at 2–8 kHz on anechoic `Trumpet_vib_A4_ff.wav` and `-7.6 dB` (`+7.6 dB` too bright) on `emirdemirel_trumpet_solo_cc0.wav` (`trumpet_jazz`)**. This proves why tweaking static biquad EQ (`bell_rad_eq` in `src/trumpet.rs:897–908`) hits an immovable wall:
1. A cylindrical delay line + single 2-pole SVF bell splitter does not possess the **frequency-dependent impedance peaks, modal inharmonicity, or bore-coupled radiation transfer** of a true flared brass horn.
2. Nonlinear brassiness is currently computed as a **lumped single-point fractional delay shift** (`adv = steep_eff * v0` at `src/trumpet.rs:1661`) plus a post-bell `tanh` squarer (`rad -= beta * scale * (u2 - rad_x2_dc)` at line 1731). At *ff* high notes (`A4`), `X_STEEP_REG = -0.55` attenuates steepening in the upper register while `bell_rad_eq` rolls off `-6 dB` above 3 kHz—starving A4 *ff* of upper-partial brass ring while leaving lower/mid notes (`trumpet_jazz`) overly bright!

---

## 2. Deep-Dive Audit: What Is Still Missing From Current Code & Plans

While `uncanny_valley_realism_report.md` and `non_note_isolation_report.md` accurately diagnosed perceptual symptoms and added `PlayerState` + `NonNoteEngine`, examining the actual Rust DSP reveals **six deep physical & architectural omissions** that prevent crossing the uncanny valley.

### 2.1 True Bore, Tone-Hole, and Bell Impedance (Why 1D Waveguides + Static Biquads Hit a ~4–6 dB Wall)

1. **Brass Webster Horn Flare + Radiation Impedance $Z_r(\omega)$ (`src/trumpet.rs`):**
   - **Current state:** One cylindrical delay line (`fwd`, `back`), a 2-pole SVF bell splitter (`self.bell`), a 1-pole `visc` lowpass (`src/trumpet.rs:1683–1684`), and a static 5-biquad `bell_rad_eq`. Because a straight cylinder has modes at odd/even multiples lacking the real brass bore stretch (narrow pedal, aligned 2nd–10th partials), `trumpet.rs` relies on an artificial zero-crossing pitch servo (`self.trim`, lines 1695–1715) to pull pitch into tune.
   - **State of the art:** **Menguy & Gilbert (2000)** and **Bilbao & Chick (2013)** demonstrate that brass timbre and playability require solving the **generalized Webster horn equation** with cross-sectional profile $A(x)$ (mouthpiece cup $\to$ tapered venturi $\to$ cylindrical valve section $\to$ exponential/Bessel bell flare), **fractional-order $\sqrt{f}$ viscothermal boundary-layer losses + phase dispersion**, **frequency-dependent bell radiation impedance $Z_r(\omega)$** (spherical/unflanged Levine–Schwinger or Caussé–Kergomard–Lurton complex radiation load), and **distributed nonlinear wave propagation** (split-step Burgers / finite-volume flux-limited shock steepening across the cylindrical section rather than a single lumped point offset).
   - **Real-Time Architecture (`Pole-Residue + Nonlinear Core`):** Instead of running an expensive 200-cell FDTD grid at 96 kHz, **OpenWInD** and **Silva, Debut, Kergomard, Vergez, Deblevid & Guillemain (*arXiv:0705.2803*)** show that any complex acoustic bore geometry (including measured input impedance $Z_{\text{in}}(\omega)$ of a real Bach Stradivarius trumpet or Selmer sax) decomposes **exactly** into a parallel bank of $M \approx 12\text{–}24$ complex 1st/2nd-order modal resonators (poles $s_n$, residues $C_n$):
     $$Z_{\text{in}}(s) = Z_0 + \sum_{n=1}^{M} \left( \frac{C_n}{s - s_n} + \frac{C_n^*}{s - s_n^*} \right)$$
     Coupling a 16–24 mode pole-residue bore (per fingering, smoothly interpolated via pole/residue morphing or wave-scattering valve ports) with nonlinear distributed steepening gives **exact measured bore resonances, natural pitch alignment without servo artifacts, and true register-dependent impedance** at ~20–40 FLOPs/sample!

2. **Woodwind Tone-Hole Lattice Dispersion & Fractional $\sqrt{f}$ Viscothermal Loss (`src/reed.rs`):**
   - **Current state:** `reed.rs` models cylindrical (`Clarinet`) or Dalmont/Kergomard parallel cylinder+stub (`Sax`/`Oboe`/`Bassoon`) delay lines with `visco_lp` (1-pole) + 2 high-shelves (`visco_s1`, `visco_s2`), and delegates tone-hole cutoff to a **single post-bore output biquad `hole_lp`** (`src/reed.rs:1263–1280`).
   - **What is missing:** In real woodwinds (**Keefe 1982; Scavone 1997; van Walstijn & Scavone 2000**), the open tone holes form a **periodic shunt/series impedance lattice** *inside* the feedback loop. Below the lattice cutoff frequency $f_c \approx 1.2\text{–}1.8\text{ kHz}$, waves reflect across the first 2–3 open holes with **strong frequency-dependent phase dispersion** (shifting upper-mode inharmonicity and internal wave shapes). Above $f_c$, energy leaks out of **multiple spatially separated open holes** (creating multi-source comb interference and register-specific formant coloration—which is why `tenor_sax` has formants at `[562, 1345, 2147 Hz]` vs. PMS `[325, 643, 1106 Hz]`). Replacing post-bore `hole_lp` with a **2–4 junction Wave Digital Filter (WDF) open-hole lattice** inside the bore loop (plus a 3-pole/3-zero fractional-order $\sqrt{s}$ diffusive representation for viscothermal boundary layers, **Bilbao 2009**) directly captures woodwind register alignment and tone-hole radiation coloration.

3. **Real-Instrument Bowed-String Body Modes (`src/body_modes.rs`, `src/voicing_tables.rs`, `src/voicing.rs`):**
   - **Current state:** `SOLO_VIOLIN` (`body_modes.rs:2–54`) and `voicing_tables.rs` (`solo_violin` lines 191+) were calibrated to SWAM Solo Violin captures rather than real acoustic violins, yielding `resonator_l1_db = 6.82 dB` against `bach_partita2_allemande_u87.wav` (`+4.2 dB` excess in 300–2000 Hz, formants shifted from `[403, 1286, 2160 Hz]` to `[760, 2213, 3553 Hz]`). Furthermore, `Voiced::wrap` stacks a 13-band `Region` EQ + 1024-tap `Comb` FIR (which only refits when `|expr - fitted| > 6.0`!) + `phrase_radiation` + `Air` on top of `ViolinBody`.
   - **What is missing:** Identify `BodyTable` poles/residues (`A0`, `CBR`, `B1-`, `B1+`, bridge hill `2.2–3.0 kHz`) directly from **real anechoic violin recordings (Iowa MIS 1997 KM84) and bridge-impulse acoustic databases** so the core resonator itself owns the acoustic body—allowing `voicing_tables` to shrink toward zero or be retired entirely!

### 2.2 Vocal-Tract Acoustic Coupling ($Z_{vt}(\omega)$) & Lip/Reed Bifurcation Physics

Real brass and woodwind players do **not** blow from an infinite constant-pressure reservoir ($P_m$). As **Wolfe, Chen & Smith (UNSW)**, **Scavone (McGill)**, and **Gilbert & Vergez (LAUM)** demonstrated via in-mouth broadband impedance measurements during live playing:
- **What happens physically:** The player's vocal tract (larynx, pharynx, tongue hump, oral cavity) presents an upstream impedance $Z_{vt}(\omega)$ with 2–3 tunable resonances ($F_1 \approx 280\text{–}850\text{ Hz}$, $F_2 \approx 900\text{–}2500\text{ Hz}$, $Q \approx 4\text{–}14$) connected **in series** with the reed/lip valve:
  $$P_{\text{mouth}}(t) = P_{\text{lung}}(t) - z_{vt} * U_{\text{reed}}(t), \quad \Delta p(t) = P_{\text{mouth}}(t) - P_{\text{bore}}(t)$$
  When $f_{vt}$ approaches or tunes slightly above the played partial or altissimo note, constructive upstream pressure reinforcement drives smooth register slurs, bends, pitch scoops, timbral vowel shifts ("wa/ee/oo" singing inside the horn), and rich dynamic bloom.
- **What is missing in `src/trumpet.rs` and `src/reed.rs`:**
  - `src/trumpet.rs` has **zero vocal-tract state** (`xx = gam - self.pc + self.mp_a * (self.ubb - un)` at line 1629) and its header (lines 8–12) explicitly notes that *"at the default angle the valve is purely active at its own resonance, so the note sits on the bore resonance at every dynamic and mouth pressure cannot pull the pitch."* Real brass playing relies on a **2-DOF lip valve** (transverse outward-swinging + longitudinal rotational compliance) coupled to $Z_{vt}(\omega)$ so lip tension and tongue voicing ($F_1/F_2$) pull pitch, trigger authentic 15–30 ms attack bifurcations, and shape harmonic rolloff across *pp–ff*.
  - `src/reed.rs:1246` sets `self.throat_bp` to **`f0`** (`zf = f0.min(0.2 * fs_os)`) instead of physical vocal-tract formants ($F_1, F_2$ governed by tongue arch & pitch register), and at default `p.throat = 0.5` on cylindrical bores (`8.0 * (p.throat - 0.5)` at line 1521), **throat coupling is identically zero**! Replacing this with a 2-mode series $Z_{vt}(\omega)$ (low-register $F_1$ warming + high/altissimo $F_2$ voicing track tied to `PlayerState`) unlocks authentic vocal-tract resonance in clarinets, saxophones, and trumpets alike.

### 2.3 Bowed-String Tribology: Thermal Rosin, Finite Bow Width, and Dual Polarization (`src/bowed_string.rs`)

Current `src/bowed_string.rs` (lines 1342–1475) uses an isothermal hyperbolic curve (`MU_S`, `MU_D`, static `v0`), a 1-pole friction smoothing filter `f_soft`, a 1-pole torsional admittance, and a 1-polarization delay loop. State-of-the-art bowed-string physics (**Smith & Woodhouse 2000; Woodhouse 2003; Serafin; Mansour, Woodhouse & Scavone 2016/2017 *Acta Acustica*; Galluzzo, Woodhouse & Mansour 2017/2025; Bilbao**) identifies three critical missing mechanisms:
1. **Thermal + Elasto-Plastic Rosin Friction State:** Real rosin's friction drops with contact **film temperature** $T(t)$ rather than instantaneous slip speed alone:
   $$\frac{dT}{dt} = \alpha \, |F_f(t) \cdot v_{\text{slip}}(t)| - \frac{T - T_0}{\tau_{\text{cool}}}, \quad \mu(v_{\text{slip}}, T) = \mu_{\text{glass}}(T) + \dots$$
   Adding a single thermal state variable $T$ (coupled with an elasto-plastic pre-sliding bristle displacement $z$ before breakaway, **Serafin / Dupont**) creates realistic hysteresis: initial "cold" static-friction catch at bow start/reversal, progressive thermal softening during slip, and natural Guettler attack transients without synthetic click artifacts.
2. **Finite Bow-Hair Width Spatial Averaging:** A real bow hair ribbon (~8–11 mm wide, $\Delta\beta \approx 0.01\text{–}0.025$ of string length) contacts the string over a **distributed patch**, not a single point. Modeling 3–5 discrete distributed contact taps (or a spatial FIR across $\beta \pm \Delta\beta/2$ with compliant hair stiffness) produces differential stick-slip across the ribbon, suppresses unphysical high-frequency double-slip fizz, and makes `sul tasto` vs. `sul ponticello` transitions dramatically more authentic.
3. **Dual-Polarization Transverse String Coupling:** **Mansour, Woodhouse & Scavone (2016)** proved that coupling horizontal ($y$, parallel to top plate) and vertical ($z$, perpendicular to top plate) transverse polarizations at the nut/finger-pad and bridge admittance (with slight polarization impedance/stiffness mismatch) produces realistic beating, authentic wolf-note sensitivity, and natural partial-by-partial decay modulation without post-hoc `Comb`/`Air` phasers.

### 2.4 Transition Coherence, Dead-Gap Elimination, & Acoustic Stage Physics

1. **Eliminating the `-17.51 dB` Brass Transition Dip (`src/trumpet.rs`):**
   - Look at `out/cc0_compare/trumpet/non_note_metrics.json`: PMS transitions drop by **`-17.51 dB`** vs. **`-2.31 dB` real**! In `src/trumpet.rs:1615–1618, 1667–1671`, valve slurs crossfade two independent delay lines (`d_b` and `d_b2`, `d_f` and `d_f2` via `xf`). Because two different tube lengths carry **out-of-phase** standing waves, linear crossfading causes severe destructive phase cancellation!
   - **Fix (Harrison, Bilbao & Chick 2015/2016):** Replace dual-tube crossfading with a **continuous wave-scattering valve port** (where depressing a valve smoothly opens the bypass branch port transmission $\tau(t) \in [0, 1]$ / closes the main junction, conserving acoustic energy while naturally producing brief real-valve impedance blips and smooth phase continuity) or phase-aligned single-bore delay warping + port reflection.
2. **Eliminating Dead Digital Gaps (`src/non_note.rs`, `src/reed.rs`, `src/bowed_string.rs`):**
   - `out/astra_slices/tenor_sax/non_note/non_note_metrics.json` still flags `dead_digital_gap = true` (`-108.22 dB` vs. `-61.02 dB` real). Why? When `ReedVoice` / `BowedString` drops below `energy < 1e-5` and sets `self.active = false` (`reed.rs:1770`, `bowed_string.rs:1409`), the engine returns `(0.0, 0.0)`—cutting off `NonNoteEngine` breath intakes, mechanical resets, and ambient room floor!
   - **Fix:** Keep `NonNoteEngine` and `StageAmbience` ticking continuously across short inter-note rests (< 2.5 s) even when the pitched oscillator sleeps, so catch-breaths (`LungTankState::breath_intake`), subtle key/bow-lift resets, and realistic `-65 to -72 dBFS` room noise floor bridge every gap cleanly.
3. **Fixing Double/Mismatched Stage Acoustics & Adding Spherical-Harmonic Directivity (`src/reverb.rs`, `src/voicing.rs`, `src/body.rs`):**
   - **Audit findings:** `trumpet_iowa_a4` and `alto_sax_iowa_a4` (anechoic references!) rendered with `room = 0.5–0.55`; `tenor_sax` hardcodes `set: [("room", 1.0), ("room_size", 0.7766)]` inside `voicing_tables.rs`; and `Voiced::Air` (4 modulated ER taps + 3 allpasses) runs *in series* on top of `TrumpetSynth::er`/`StageAmbience` and `ViolinEnsemble::early`/`Room`.
   - **State of the art (Meyer; Zotter & Pollow OpenDAFF):** Real instruments do not radiate identically into the direct mic and into room walls! Low frequencies ($< 500\text{ Hz}$) radiate almost omnidirectionally (exciting early floor/wall reflections strongly), while high frequencies ($> 1.5\text{ kHz}$) beam sharply along specific lobes (brass bell axis, violin bridge/top-plate normal, woodwind open-hole axis). By routing `ViolinBody::process_radiator4` (`[W, X, Y, Z]` spherical harmonics already prototyped in `src/body.rs:227`!)—and adding matching spherical-harmonic radiation splitting for brass bells and woodwind bores—into **direction-coupled early reflections** in `StageAmbience` (`src/reverb.rs`), early reflections automatically receive the physically correct **off-axis spectrum** while the direct mic receives angle-, distance-, and proximity-effect-accurate radiation (with **zero** duplicate `Voiced::Air` smearing).
4. **Completing `virtual_player` Exposure & Adding Lookahead Phrase Planning (`src/player_state.rs`, `src/midi.rs`, `src/reed.rs`, `src/flute.rs`):**
   - Currently, `virtual_player` is only exposed as a control in `trumpet.rs`, `presets.rs`, and `moan.rs`—missing from `StringsSynth`, `ReedSynth`, and `FluteSynth`. Moreover, `PlayerState` (`src/player_state.rs`) has **zero lookahead**, so it cannot scale breath depth to upcoming phrase length, place catch-breaths cleanly before a downbeat, or prepare an anticipatory bow-weight shift (`frog_weight`) at phrase climaxes. Adding an optional 150 ms lookahead ring buffer for offline/DAW-lookahead rendering (while keeping zero-latency causal fallback for live input) directly closes the expressiveness gap on flat raw MIDI.

### 2.5 Differentiable Physical Modeling & Automated Inverse Identification

Even with flawless physics equations, PMS currently suffers from **parameter-fitting brittleness**: `src/trumpet.rs` has 48 `X_*` constants, `src/reed.rs` has ~56 `x[..]` constants + per-instrument `if` patches, and `tools/clone.py` fits static post-EQ `voicing_tables` from sparse captures.

Recent breakthroughs in **Differentiable Physical Modeling (DDSP-physics)** solve this directly:
- **Differentiable Modal & IIR/Waveguide Parameter Identification:** **Renault, Mignot & Roebel (*DDSP-Piano*, IRCAM / *JAES*)**, **Kuznetsov et al. (2020, differentiable IIR via truncated BPTT)**, **Diaz et al. (2022, differentiable modal banks)**, and **Südholt & Erkut (2023, *DAFx*, gradient-based waveguide tuning)** show that implementing differentiable surrogates of physical resonators and nonlinear exciters in **JAX or PyTorch** allows exact gradients $\nabla_\theta \mathcal{L}$ to flow from **multi-resolution STFT (`MSS`) + mel-spectral L1 + pitch-normalized cepstral envelope + transient flux losses** directly back to physical parameters $\theta$ (bore poles/residues, bell flare cutoff, nonlinear steepening $\gamma$, reed stiffness/damping, thermal rosin constants, body mode frequencies/Qs).
- **Hybrid Differentiable + CMA-ES Pipeline (Zero Runtime ML):** For discontinuous regimes (bow stick-slip threshold, reed beating, chaotic attack bifurcations where gradients vanish or explode), pairing **gradient descent on differentiable resonator/radiation blocks** with **CMA-ES (Covariance Matrix Adaptation Evolution Strategy)** over `pms_bench` renders optimizes the *exact compiled Rust engine* jointly across **all anechoic Iowa MIS pitches × dynamics (`pp/mf/ff`) + continuous CC0 solos**, exporting pure physical constants back to Rust with **zero neural networks and zero heap allocations at runtime**.

---

## 3. Theoretical & Empirical Accuracy Floor: Can Pure Physics Reach `0.2 dB`?

### 3.1 What `log_mel_db` Actually Measures (and Why `0.2 dB` Is Below Human Physics)

In `tools/bench/bench.py:537–541` and `tools/bench/duplicate_cc0_solo.py:469–484`, `spec` / `log_mel_db` computes the **mean absolute L1 difference in dB across 48 mel bands (`35 Hz–16 kHz`) at 10 ms frame hops**, with at most a rigid integer shift `xalign` (in `bench.py`) or zero time shift (in `duplicate_cc0_solo.py`).

Because real performances are **stochastic dynamical systems**, two live recordings of the exact same human musician playing the exact same note or phrase on the exact same instrument differ unavoidably in:
1. **Pre-phonation & attack bifurcation timing** ($\pm 5\text{–}20\text{ ms}$ jitter in lip lock, reed bifurcation, or bow stick-slip catch);
2. **Vibrato & micro-dynamic trajectory phase** (cycle-to-cycle frequency/amplitude modulation drift);
3. **Turbulent aeroacoustic & rosin friction noise** (uncorrelated stochastic realizations);
4. **In-room air convection & performer sway** (millimeter shifts altering early-reflection comb notches).

As measured directly in **`tools/bench/floor.json`** (comparing two real takes of the same instrument, note, velocity, and room):

| Metric (`tools/bench/floor.json`, 10 instruments) | Median | Mean | Min | Max |
| :--- | :---: | :---: | :---: | :---: |
| **`spec` (`log_mel_db`, whole note)** | **1.803 dB** | 1.942 dB | 1.454 dB (`bb_clarinet`) | 3.071 dB (`alto_sax`) |
| **`harm` (steady-state H1..H12 relative dB)** | **1.144 dB** | 1.387 dB | 0.342 dB (`french_horn_f`) | 3.743 dB (`concert_harp`) |
| **`atk` (first ~90 ms `log_mel_db`)** | **1.534 dB** | 2.458 dB | 1.079 dB (`french_horn_f`) | 7.252 dB (`concert_grand`) |
| **`env` (10 ms RMS envelope MAE)** | **1.296 dB** | 2.060 dB | 0.951 dB (`bass_clarinet`) | 5.269 dB (`alto_sax`) |
| **`cents` (fundamental tuning difference)** | **1.614 c** | 1.874 c | 0.015 c (`concert_harp`) | 4.564 c (`bass_clarinet`) |

**Key Theoretical Conclusion:**
- On single held notes, the **irreducible human take-to-take variance floor is `~1.45–3.07 dB` (`1.80 dB` median)** in `log_mel_db`.
- On **continuous 15-second CC0 solo duplicates** (`duplicate_cc0_solo.py`, which also incurs 10 ms hop F0/RMS extraction quantization and zero DTW alignment), two real takes of the same continuous phrase differ by roughly **`~1.8–3.0 dB`** in raw `log_mel_db`.
- Achieving **`0.2 dB` `log_mel_db`** on real human audio is **not physically desirable** for a generative model: it can only happen by overfitting deterministic phase/envelope trajectories to a single frozen take (violating the `uncanny_gate.py` attack-variance requirement!).
- Conversely, **psychoacoustic profile-analysis and timbre-JND research (Plomp; Moore; Caclin et al.)** establishes that critical-band spectral envelope JNDs sit around **`~0.5–2.0 dB`**, while time-varying phase and sub-15 ms stochastic jitter within the human take-to-take distribution are perceptually absorbed as natural performance variation.
- Therefore, the **true indistinguishable ceiling** for pure physical modeling is:
  - **Anechoic Single Notes (`bench.py` / Iowa MIS):** `spec` **`1.4–2.2 dB`**, `harm` **`0.5–1.1 dB`**, `atk` **`1.5–2.5 dB`**, `env` **`1.0–1.8 dB`** (matching `floor.json`).
  - **Continuous CC0 Solo Duplicates (`duplicate_cc0_solo.py`):** `log_mel_db` **`1.8–2.8 dB`** (`avg_spec` **`0.8–1.5 dB`**, `resonator_l1_db` **`1.0–2.0 dB`**), plus matched transition dips (`-2 to -5 dB`) and interstitial floors (`-60 to -72 dBFS`).
  - **Blind ABX Test Target:** Listener accuracy $\le 55\text{–}60\%$ ($p > 0.05$, indistinguishable from real vs. real alternate takes).

### 3.2 Quantitative Error Budget: Bridging the Remaining `5–7 dB` Gap Down to `1.5–2.5 dB`

Using our measured `out/pms_demos/` and `v2.json` breakdown as a baseline (`~5.1–10.1 dB` on CC0/Iowa duplicates, `~2.8–5.9 dB` on `v2.json`), here is how each architectural upgrade closes the gap:

| Stage / Technique | Current Measured Gap | Target Error Reduction | Resulting `log_mel_db` Band |
| :--- | :--- | :---: | :---: |
| **Baseline (Current Dec 16 `out/pms_demos`)** | `5.12–10.09 dB` CC0/Iowa (`2.81 dB` `v2.json` median) | — | `5.1–10.1 dB` (CC0) / `2.8 dB` (`v2`) |
| **1. Dry vs. Stage Separation + Eliminate `Voiced::Air` Double-Stage** | `room=0.5–1.0` on anechoic Iowa (`tail/gap = 13.72 dB`), `alto_sax` `env_mae = 9.54 dB` | **`-1.5 to -3.0 dB`** (Iowa) / **`-0.5 to -1.0 dB`** (CC0) | `4.2–6.0 dB` |
| **2. Pole-Residue Bore ($Z_{\text{in}}$) + Tone-Hole WDF + Real Body Modes** | `resonator_l1_db = 8.92 dB` (trumpet), `6.82 dB` (violin); `avg_spec = 4.2–8.0 dB` | **`-1.5 to -2.2 dB`** | `2.8–4.0 dB` |
| **3. Vocal-Tract $Z_{vt}$ + Thermal Rosin / Finite Bow Width / 2-DOF Lip** | `atk = 6.12 dB` (`v2`) vs `1.53 dB` (`floor`); *pp–ff* HF tilt inversion | **`-0.6 to -1.2 dB`** (`-3.5 dB` on `atk`) | `2.2–3.2 dB` |
| **4. Energy-Conserving Valve Ports + Continuous Env/Non-Note Gap Fill** | `-17.51 dB` transition dip (trumpet), `-108 dB` dead gap (sax), 10 ms CC11 quantization | **`-0.5 to -0.9 dB`** | `1.8–2.7 dB` |
| **5. Differentiable Surrogate + CMA-ES Joint Multi-Dynamic Fitting** | Cross-register & *pp/mf/ff* coupling errors on unseen notes | **`-0.4 to -0.8 dB`** | **`1.4–2.3 dB` (At Human Floor)** |

---

## 4. Top 5 Highest-Leverage Breakthroughs to Implement Next

Ordered by **perceptual impact per unit engineering effort** across `xirtus/pms`:

### Breakthrough 1: Differentiable Physics + CMA-ES Joint Fitting Against Anechoic Iowa MIS & CC0 Solos (Zero Runtime ML)
- **Why #1:** Currently, `trumpet.rs` (`X_*`), `reed.rs` (`x[..]`), and `body_modes.rs` (`SOLO_VIOLIN`) have parameters either tuned sparsely against SWAM or adjusted manually per note—causing `bb_trumpet` to swing from `+10.8 dB` deficit at 2–8 kHz on Iowa A4 *ff* to `-7.6 dB` excess on `trumpet_jazz`, and leaving `SOLO_VIOLIN` `6.82 dB` away from a real acoustic violin.
- **Concrete Architecture:**
  - Build `tools/diff_fit/` in Python (**JAX** or **PyTorch**): implement exact differentiable mirrors of PMS's pole-residue bore/body banks, Webster/radiation IIRs, and nonlinear reed/lip/bow equations using truncated BPTT.
  - Optimize jointly against **all pitches × 3 dynamics (`pp/mf/ff`) in `ref/cc0_solos/iowa_mis/`** (at strict `room = 0.0`!) plus **held-out continuous solos in `ref/cc0_solos/varied/`**, minimizing a composite loss:
    $$\mathcal{L} = \mathcal{L}_{\text{MSS}(128,512,2048)} + \lambda_{\text{mel}} \mathcal{L}_{\text{log-mel}} + \lambda_{\text{cep}} \mathcal{L}_{\text{cepstral\_env}} + \lambda_{\text{atk}} \mathcal{L}_{\text{attack\_60ms}}$$
  - Run a final **CMA-ES** polish directly invoking `target/release/pms_bench` so discontinuous hysteresis/bifurcation effects match bit-for-bit, then export clean static Rust tables (`body_modes.rs`, `trumpet.rs`, `reed.rs`) and retire compensating `voicing_tables.rs` hacks.

### Breakthrough 2: Pole-Residue Bore Impedance ($Z_{\text{in}}$), Brass Webster Flare, & WDF Woodwind Tone-Hole Lattice
- **Why #2:** Replaces static post-EQ patches (`bell_rad_eq` in `trumpet.rs`, post-bore `hole_lp` in `reed.rs`) with true frequency-dependent acoustic impedance **inside the self-sustained oscillation loop** (Silva et al. *arXiv:0705.2803*; OpenWInD; Scavone & van Walstijn; Menguy–Gilbert).
- **Concrete Rust DSP Design (Real-Time Safe, Zero Alloc):**
  - **Brass (`src/trumpet.rs`):** Replace the 1-delay + 1-SVF bore with a **hybrid waveguide + 16-mode pole-residue bell/mouthpiece impedance** (or cascaded 4-section Webster flare + 2-stage Levine–Schwinger radiation reflection filter + 3-pole fractional $\sqrt{s}$ viscothermal boundary filter), paired with **2–4 sub-step split Burgers advection** along the cylindrical section and **wave-scattering valve junction ports** (eliminating the `-17.51 dB` dual-tube crossfade cancellation!).
  - **Reeds (`src/reed.rs`):** Move `hole_lp` **inside** the bore feedback path as a **3-junction Wave Digital Filter (WDF) tone-hole lattice** whose cutoff and dispersion vary continuously with note/fingering, paired with a 3-pole/3-zero $\sqrt{s}$ viscothermal filter.

### Breakthrough 3: Bidirectional Upstream Vocal-Tract Impedance $Z_{vt}(\omega)$ & 2-DOF Exciter Coupling
- **Why #3:** Gives winds and brass the unmistakable *"human voice inside the horn"* and authentic attack/slur pitch bending documented in Wolfe/Chen/Smith and Scavone's measurements.
- **Concrete Rust DSP Design:**
  - Add a compact **2-mode parallel biquad/pole-residue vocal-tract impedance** ($F_1 \in [280, 850]\text{ Hz}$, $F_2 \in [900, 2400]\text{ Hz}$, $Q \in [4, 12]$) upstream of the lip/reed aperture in both `src/trumpet.rs` and `src/reed.rs`:
    $$P_{\text{mouth}}(t) = P_{\text{lung}}(t) - z_{vt}(u_{\text{lip/reed}}(t))$$
  - Enable `throat` coupling on cylindrical bores (`BbClarinet`, `BassClarinet`) as well as conical bores and brass (`BbTrumpet`), and drive $F_1/F_2$ subtly from `PlayerState` pitch register, dynamics, and vibrato (so vibrato modulates both vocal-tract formant timbre and breath pressure simultaneously).
  - Unlock **2-DOF lip-valve pitch pulling** in `src/trumpet.rs` (moving away from rigid `pi/2` neutral phase locking) during attacks and slurs while preserving pitch stability in steady state.

### Breakthrough 4: Bowed-String Thermal Rosin State, Finite Bow-Hair Width, & Dual-Polarization String Coupling
- **Why #4:** Bridges the gap between "clean 1D waveguide violin" and real bow-hair-on-gut/steel physical richness (Smith & Woodhouse 2000; Mansour, Woodhouse & Scavone 2016; Galluzzo et al. 2017/2025).
- **Concrete Rust DSP Design (`src/bowed_string.rs`):**
  - **Thermal + Elasto-Plastic Rosin Friction:** Replace static `v0` + heuristic `f_soft` with a 1-ODE film temperature state $T_{\text{rosin}}$ driven by instantaneous slip power $F \cdot |v_{\text{slip}}|$, softening dynamic yield stress with temperature and adding pre-sliding elasto-plastic compliance.
  - **3-Tap Finite Bow-Width Ribbon:** Evaluate friction / velocity across 3 closely spaced delay taps $[\beta - \Delta\beta, \beta, \beta + \Delta\beta]$ ($\Delta\beta \approx 0.008$) with compliant hair coupling—naturally damping unphysical razor-buzz harmonics and creating authentic differential rosin slip noise.
  - **Dual-Polarization String:** Add a second lightweight orthogonal string delay line coupled through an asymmetric 2x2 bridge admittance matrix (`ViolinBody`), generating organic partial decay beating and richer double-stop/open-string coupling.

### Breakthrough 5: Clean Dry/Stage Separation, Spherical-Harmonic Early Reflections, & Continuous `NonNote` / Lookahead `PlayerState`
- **Why #5:** Immediately fixes `tail/gap = 13.72 dB` on anechoic benchmarks, `dead_digital_gap = true` (`-108.22 dB`) on `tenor_sax`, double-ER smearing in `Voiced::Air`, and incomplete `virtual_player` exposure across families.
- **Concrete Rust DSP Design:**
  - **Strict Dry/Stage Separation:** Remove `Voiced::Air` and `Voiced::Room` whenever the underlying engine already implements `StageAmbience` / `Room` (and clear `tenor_sax`'s hardcoded `room = 1.0` in `voicing_tables.rs`); ensure benchmark scripts score anechoic `iowa_mis` references at `room = 0.0`.
  - **Spherical-Harmonic Directivity Coupling (`src/reverb.rs`, `src/body.rs`, `src/trumpet.rs`, `src/reed.rs`):** Route `[W, X, Y, Z]` (or axial/diffuse omnidirectional split) into `StageAmbience` so direct sound receives on-axis HF beaming + close-mic proximity boost while early floor/wall reflections receive true off-axis radiation (Meyer; Zotter & Pollow).
  - **Continuous Non-Note Bed & Lookahead `PlayerState`:** Keep `NonNoteEngine` + room ambient floor alive across inter-note rests (eliminating `-108 dBFS` dead gaps), wire `virtual_player` + `ExpressionMode` into `StringsSynth` (`src/midi.rs`), `ReedSynth` (`src/reed.rs`), and `FluteSynth` (`src/flute.rs`), and add an optional 150 ms lookahead phrase planner for non-real-time / DAW-lookahead playback.

---

## 5. Verification & Validation Protocol (`tools/bench/`)

To ensure every physics upgrade improves *both* objective match to real instruments and subjective musical humanity without regressing into sterile smoothness:
1. **Strict Dry vs. Room Split in `tools/bench/`:** Evaluate core physical timbre on **anechoic `ref/cc0_solos/iowa_mis/`** with `room = 0.0` (target: `log_mel_db <= 2.2 dB`, `atk <= 2.5 dB`), and evaluate full performance + stage realism separately on **`ref/cc0_solos/continuous/` & `varied/`** (target: `log_mel_db <= 2.8 dB`, `resonator_l1_db <= 2.0 dB`).
2. **Non-Note & Transition Gates (`tools/bench/non_note_isolate.py`):** Require `dead_digital_gap == false` (`interstitial_floor_db` within `±6 dB` of reference), `median_amp_dip_db` within `±2.5 dB` of reference (fixing the `-17.51 dB` brass slur dip), and `taper_air_lag_ms > 15 ms` on winds/strings.
3. **Uncanny-Valley Gate (`tools/bench/uncanny_gate.py`) + Blind 300 ms / 4-bar ABX:** Keep deterministic seed-to-seed attack variance (`atk_var > -45 dB`), out-of-phase vibrato harmonic modulation (`harm_corr < 0.985`), and confirm blind ABX indistinguishability ($\le 60\%$ accuracy) against alternate real takes.

---

## 6. Key Literature References

1. **Silva, F., Debut, V., Kergomard, J., Vergez, C., Deblevid, A., & Guillemain, P.** *Simulation of Single Reed Instruments Oscillations Based on Modal Decomposition of Bore and Reed Dynamics*, arXiv:0705.2803.
2. **Chabassier, J., & Ernoult, A. (Inria / ITEMM).** *OpenWInD: Open Wind Instrument Design* — Frequency- and time-domain modal/FEM wind instrument simulation and bore reconstruction.
3. **Menguy, L., & Gilbert, J. (2000).** *Weakly nonlinear gas oscillations in air-filled tubes; solutions and experiments* (*Acta Acustica united with Acustica*).
4. **Bilbao, S., & Chick, J. (2013); Harrison, R., Bilbao, S., & Chick, J. (2015–2016).** *Time-domain finite-difference/finite-volume simulation of brass instruments, shock waves, and valve transitions.*
5. **Scavone, G. P. (1997); van Walstijn, M., & Scavone, G. P. (2000).** *Wave Digital Filter modeling of woodwind tone-hole lattices and bore junctions.*
6. **Wolfe, J., Chen, J. M., & Smith, J. (UNSW); Scavone, G. P.** *Vocal tract impedance coupling in brass, saxophone, and clarinet performance.*
7. **Smith, J. H., & Woodhouse, J. (2000); Woodhouse, J. (2003); Galluzzo, P., Woodhouse, J., & Mansour, H. (2017/2025).** *Thermal and elasto-plastic rosin friction modeling and finite-width bow ribbon mechanics.*
8. **Mansour, H., Woodhouse, J., & Scavone, G. P. (2016–2017).** *Enhanced wave-based modelling of musical strings. Part 2: Bowed strings* & *On minimum bow force for bowed strings* (*Acta Acustica united with Acustica*).
9. **Renault, L., Mignot, R., & Roebel, A. (IRCAM, 2022–2023).** *DDSP-Piano: A Neural Sound Synthesizer Informed by Instrument Knowledge* (*JAES*).
10. **Kuznetsov, B., Parker, J. D., & Esqueda, F. (2020); Südholt, D., & Erkut, C. (2023, DAFx); Diaz, R. et al. (2022).** *Differentiable IIR filters, differentiable modal synthesis, and gradient-based digital waveguide optimization* (see also *arXiv:2308.15422*).
11. **Meyer, J.; Zotter, F., & Pollow, M.** *Acoustics and the Performance of Music* & *Spherical-harmonic musical instrument directivity decomposition for virtual acoustics (OpenDAFF).*
12. **Plomp, R.; Moore, B. C. J.; Caclin, M. et al.** *Critical-band auditory profile analysis, spectral-envelope JNDs, and perceptual timbre spaces.*
