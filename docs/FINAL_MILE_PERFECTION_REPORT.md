# Final Mile to Perfection: Forensic Audio-vs-Audio Audit & Next-Gen Synthesis Roadmap for `xirtus/pms`

**Repository:** `xirtus/pms` (`/Users/xmacbookm5/Projects/pms-education`)  
**Scope:** Forensic DSP comparison of `out/pms_demos/{trumpet_jazz,trumpet_taps,trumpet_iowa_a4,tenor_sax_jazz,alto_sax_iowa_a4,violin_bach}/02_pms_duplicate.wav` against `ref/cc0_solos/`, code-level diagnosis of `src/trumpet.rs`, `src/reed.rs`, `src/bowed_string.rs`, `src/body_modes.rs`, `src/voicing.rs`, `src/reverb.rs`, and `tools/bench/duplicate_cc0_solo.py`, synthesized with 2023–2026 acoustics and differentiable/hybrid physical modeling research.

---

## Executive Summary

Recent physics upgrades in `src/trumpet.rs` (`VocalTractZvt<2>`, `Viscothermal3Pole`, `valve_unitary_scatter`, `svf_ls_lag`), `src/reed.rs` (`WdfToneHole`, `ToneHoleLattice<2>`, `VocalTractZvt<2>`, `BreathMotion`), and `src/bowed_string.rs` (`ThermalElastoPlasticRosin`, 3-tap finite bow ribbon, `bridge_scatter_2x2`) lowered `log_mel_db` to **`4.05–6.37 dB`** and `resonator_l1_db` to **`1.98–7.91 dB`** (`1.98–4.16 dB` outside outdoor `trumpet_taps`) with **zero crackle spikes and zero octave flickers**. Yet trained human listeners still immediately distinguish every render from the real reference recordings.

Measuring the **exact time-domain, phase, transient, partial-trajectory, and spatial dimensions that frame-averaged `log_mel_db` conceals** reveals **five structural perceptual tells**:

1. **Frozen Partial Dance & Over-Locked High-Harmonic Phase ("Buzzy-Periodic" Tell):**
   - In real instruments, individual harmonics fluctuate semi-independently during sustain (`CV_h2_4 = 1.79–3.97 dB`, `CV_h5_8 = 2.98–6.14 dB`, pairwise partial lockstep correlation `0.10–0.30` on continuous solos), and upper-harmonic relative phase locking (`PLV` of $\psi_k = \phi_k - k\phi_1$) decays steeply with harmonic order (e.g., `trumpet_taps` real `psi_PLV` decays monotonically from `0.852` at H2 to **`0.086` at H8**).
   - In PMS, all partials ride a single scalar brightness/cutoff modulation (`PlayerFrame.centroid_mod` / `expr_lp`), freezing `CV_h2_4` to **`0.28 dB` on `trumpet_jazz` (`6.4×` too static)** and `0.87 dB` on `tenor_sax_jazz` (`2.3×` too static), while locking `H8` phase at **`0.627` on `trumpet_taps` (`7.3×` over-locked)** and `PLV_h2_5` at **`0.915` on `tenor_sax_jazz`** (vs. `0.715` real).
2. **Broken Attack Micro-Dynamics & Missing/Inverted Harmonic Staggering:**
   - Tracking 2 ms-resolved harmonic envelopes shows `trumpet_jazz` attack rise is **`54.0 ms` vs. `22.0 ms` real (`2.45×` sluggish)** and `tenor_sax_jazz` is **`54.0 ms` vs. `37.0 ms` real**—caused directly by `tools/bench/duplicate_cc0_solo.py` applying a 25 ms triangular smoothing window + 10 ms hop quantization to `CC11`, plus `Voiced::speaks` latency.
   - On `alto_sax_iowa_a4`, PMS sits at **`-61.9 dBFS` (`45 dB` below sustain)** during the first 20 ms after `note_on`, and `H2` reaches `-6 dB` at `6.0 ms`—**`14 ms` before `H1` (`20.0 ms`)**, whereas real `AltoSax_vib_A4_mf` speaks `H1` first (`18.0 ms`) and blooms `H2–H8` `8–10 ms` later (`26–28 ms`).
   - On `trumpet_iowa_a4`, real `H5–H8` bloom `10 ms` after `H1` (`8 ms` vs. `18 ms`; `@8 ms: -16.9 dB`), whereas PMS jumps prematurely (`@8 ms: -6.6 dB`, `+10.3 dB` early overshoot).
   - On `violin_bach`, real attacks open with broadband pre-slip rosin bite (`sfm_0_20ms = 0.021`, `cent_0_20ms = 1102 Hz` falling to `684 Hz` sustain), whereas PMS opens glassy and tonal (`sfm_0_20ms = 0.003`, `7×` too smooth; `cent_0_20ms = 680 Hz`).
3. **Hard-Baked Structural Filter Spikes/Notches Forcing Optimizer Corner-Slamming:**
   - **Alto Sax (`src/reed.rs:405`):** Legacy SWAM-fitted `x[12..14] = (3708.7 Hz, Q=0.904, +15.0 dB)` shifted by `formant_shift=0.7242 / bore_scale=0.0242` creates a **`+13.40 dB` resonant spike at `5000 Hz`**, plus **`+12.35 dB` sub-fundamental noise at `315 Hz`**, forcing `phys_fit` to slam `subtone=0.9938`, `reed_strength=0.9966`, `reed_position=0.0242`, `throat=0.9758`.
   - **Trumpet (`src/trumpet.rs:1098–1100` + `src/body_radiation.rs:153` + `src/partial_balance.rs:128`):** Stacking `bell_rad_eq` (`-6.0 dB` above 3 kHz) with legacy `body_radiation` (`-5.5 dB` at 1.6–2.5 kHz) and `partial_balance` (`-9.0/-10.4 dB` at H6/H7) punches a **`-7.59 dB` to `-9.62 dB` hole at `2.5–3.15 kHz`** (`H6 = -11.42 dB` vs. `+0.42 dB` real on `trumpet_iowa_a4`!), forcing `phys_fit` to slam `brassiness=0.05` and `lip_tension=0.05` on `trumpet_jazz`.
   - **Solo Violin (`src/body_modes.rs:2–54` + `src/voicing_tables.rs:191`):** SWAM-fitted `SOLO_VIOLIN` creates **`+6.64 dB` excess at `630 Hz`** (`+6.09 dB` at `500 Hz`) and a **`-11.30 dB` hole at `1600 Hz`**.
4. **Control Freeze (`CC11 + pb` Only) & Spatial/Floor Mismatches:**
   - `duplicate_cc0_solo.py` freezes 30+ expressive controls (`vibrato_depth=0`, `lip_tension`, `embouchure`, `bow_pressure`, `bow_position`, `scoop`, `gesture`) as `t=0` constants while feeding YIN attack-transient noise into `pb` (`-38.4` to `+85.0 cents` jump at note onsets).
   - **5 of 6 real references are mono (`lr_corr = 1.000`, `M/S = +222 dB`)**, yet PMS unconditionally adds stereo decorrelation (`lr_corr = 0.877–0.942`, `M/S = 10.9–15.1 dB`) via `StageAmbience` + `Voiced::Air` + `ViolinEnsemble::early`, AND applies `room=0.77, distance=0.756` to **anechoic** `trumpet_iowa_a4` (`GD_spread` bloats `5×` from `0.143 ms` to `0.714 ms`). Conversely, rests drop to **`-160.0 dBFS` digital silence** on `trumpet_jazz`, `trumpet_taps`, and `alto_sax_iowa_a4` when `!self.active`.
5. **`violin_bach` Scratchy Regression — Captured, Diagnosed, and Audited Post-Fix:**
   - In the initial Dec 16 `22:11` build, `violin_bach` suffered **`20.70%` broken frames (`cmndf > 0.20`)**, **`18.22%` subharmonic double-slip (`sub > -14 dB`)**, and **`HNR = 14.25 dB` vs. `31.31 dB` real**—and at default `bow_position=0.5, bow_pressure=0.5`, **`98.80%` of all frames broke (`HNR = 7.51 dB`)**! Root cause: the initial `ThermalElastoPlasticRosin::step_wave_coupled` overrode `solve_bow_junction_tap` with a compliant spring during `sticking=true` (`0.42*d` instead of `d/g`), ignored torsional `g` in slip clamping, and suffered multiplicative force sign-inversion when `bow_noise=0.914` drove `noise_amt > 1.0`.
   - The Dec 17 `02:46` patch to `src/bowed_string.rs` (re-fitted in the `02:53` render with `bow_pos=0.28, bow_pres=0.48, bow_noise=0.41`) tracked `f_target` directly in `step_wave_coupled` with torsional `v_slip_act = d - g*f_ep`, smoothed `ribbon_w_cur`, and used `(w+1)` causal cubic reads, fixing the catastrophic break: `cmndf > 0.20` dropped from `20.70%` to **`3.17%`** (`0.91%` in steady state; `sub > -14 dB` down to **`4.28%`** vs. `3.76%` real), and `log_mel_db` improved from `7.389 dB` to **`6.374 dB`** (`HNR = 29.10 dB`). However, three secondary flaws remain: single-tap delay writeback (`d ± w` pre/post-echo), undamped orthogonal `delay_v` (`+3.1 cents` detuned beating, causing alternating odd/even PLV `[0.113, 0.884, 0.173, 0.767, 0.080]`), and unbounded multiplicative `noise_amt`.

**Bottom Line on Blind-ABX Ceiling:** Pure physics **can** cross into the human take-to-take repeatability floor (`tools/bench/floor.json`: `spec = 1.803 dB`, `atk = 1.534 dB`, `env = 1.296 dB`) **without** black-box neural networks—once `voicing_tables` patches are replaced by `FLAMO`/`jaxdiffmodal`-fitted body & pole-residue bore impedances, `CC11 + pb` extraction is upgraded to multi-control physical inversion, and stochastic partial phase/amplitude dispersion is moved into the physical exciter. An optional `<50 KB` causal FiLM-TCN or 64-state diagonal SSM residual on *excitation only* offers a further `~0.4–0.8 dB` polish on stochastic transients if ever desired.

---

## 1. Forensic Audio-vs-Audio Comparison (Measured Data)

All measurements compare `out/pms_demos/<demo>/02_pms_duplicate.wav` against the exact `[start_s, start_s + dur_s]` slice of `real_wav`, resampled to 48 kHz and RMS-matched to `-18.0 dBFS` (matching `tools/bench/phys_fit.py`). Note: `violin_bach` includes both the **Dec 16 `22:11` broken render** (captured during initial audit) and the **Dec 17 `02:53` repaired render** (`*` denotes current Dec 17 render).

### 1.1 Waveform Phase, Crest Factor, Spectral Flatness & Inter-Harmonic Floor

Measured over voiced steady-state segments (`[on_t + 60 ms, off_t - 30 ms]`, 2048-sample Hann window / 8192-pt FFT, `f0` via YIN CMNDF).

| Demo | Crest (dB) Real / PMS | Skew Real / PMS | HNR (dB) Real / PMS | SFM Mid (1–4k) Real / PMS | SFM Hi (4–12k) Real / PMS | PLV H2–5 Real / PMS | PLV H6–10 Real / PMS | GD Spread (ms) Real / PMS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`trumpet_jazz`** | `6.49` / **`8.07`** | `-0.057` / **`-0.545`** | `38.23` / `28.75` | `0.0003` / `0.0020` | `0.1189` / `0.0774` | `0.755` / `0.786` | `0.569` / `0.468` | `0.662` / `0.579` |
| **`trumpet_taps`** | `8.34` / `8.94` | `-0.413` / **`-0.900`** | `29.75` / `25.50` | `0.0017` / `0.0048` | `0.0065` / **`0.0263`** | `0.636` / `0.707` | `0.354` / **`0.599`** | `0.722` / **`0.431`** |
| **`trumpet_iowa_a4`** | **`9.51`** / `7.31` | `+0.091` / `-0.136` | `35.46` / `31.68` | `0.0015` / `0.0024` | `0.0019` / **`0.0125`** | `0.568` / **`0.376`** | `0.301` / **`0.146`** | `0.143` / **`0.714`** |
| **`tenor_sax_jazz`** | `6.29` / `6.32` | `-0.016` / `-0.085` | `26.19` / `23.99` | `0.0232` / `0.0335` | `0.2405` / `0.2035` | `0.715` / **`0.915`** | `0.575` / **`0.716`** | `0.903` / `1.014` |
| **`alto_sax_iowa_a4`** | **`5.43`** / **`3.99`** | `+0.267` / `-0.136` | `43.61` / `42.26` | `0.0059` / `0.0044` | `0.0389` / `0.0093` | `0.822` / `0.828` | `0.373` / `0.432` | `0.319` / **`0.742`** |
| **`violin_bach` (Dec 16)** | `7.15` / `7.87` | `+0.122` / `+0.025` | `31.31` / **`14.25`** | `0.0064` / **`0.1514`** | `0.0219` / `0.0502` | `0.748` / **`0.360`** | `0.583` / **`0.215`** | `0.775` / `0.740` |
| **`violin_bach` (Dec 17\*)** | `7.15` / `6.56` | `+0.122` / `+0.006` | `31.31` / `29.10` | `0.0064` / `0.0078` | `0.0219` / `0.0060` | `0.748` / `0.723` | `0.583` / `0.601` | `0.775` / `0.775` |

**Per-Harmonic Relative Phase Locking ($\text{PLV}(\psi_k)$ for $H_2 \dots H_8$ on longest sustained note):**

| Demo (Longest Note) | Real $\text{PLV}(H_2 \dots H_8)$ | PMS $\text{PLV}(H_2 \dots H_8)$ | Diagnosis |
| :--- | :---: | :---: | :--- |
| **`trumpet_taps`** (MIDI 70, `5.30 s`) | `[0.852, 0.723, 0.600, 0.380, 0.322, 0.165, 0.086]` | `[0.811, 0.772, 0.608, 0.565, 0.601, 0.565, 0.627]` | Real phase decorrelates steadily to `0.086` at H8; PMS locks flat at **`0.627` (`7.3×` too periodic)** |
| **`tenor_sax_jazz`** (MIDI 50, `0.36 s`) | `[0.998, 0.891, 0.807, 0.956, 0.743, 0.788, 0.672]` | `[0.999, 0.992, 0.892, 0.914, 0.897, 0.636, 0.852]` | PMS over-locked across H3 (`0.992`) & H8 (`0.852`); zero cycle-to-cycle modal dispersion |
| **`trumpet_iowa_a4`** (MIDI 69, `4.28 s`) | `[0.779, 0.736, 0.464, 0.290, 0.010, 0.159, 0.333]` | `[0.662, 0.542, 0.224, 0.086, 0.198, 0.222, 0.169]` | Anechoic real has `GD_spread = 0.143 ms`; PMS adds `room=0.77` FDN smearing `GD_spread` to `0.714 ms` |
| **`violin_bach` \*** (MIDI 62, `1.99 s`) | `[0.410, 0.548, 0.216, 0.602, 0.303, 0.285, 0.222]` | **`[0.113, 0.884, 0.173, 0.767, 0.080, 0.629, 0.222]`** | **Odd/Even PLV oscillation** (even H2/H4/H6 collapse `<0.17`, odd H3/H5/H7 lock `0.63–0.88`) from detuned `delay_v` beating! |

**Key Phase & Waveform Takeaways:**
- `trumpet_jazz` (`skew = -0.545` vs. `-0.057`) and `trumpet_taps` (`skew = -0.900` vs. `-0.413`) exhibit strong asymmetric sawtooth pulse skewness, whereas `alto_sax_iowa_a4` hits a clipped-square-like crest factor (`3.99 dB` vs. `5.43 dB` real, `kurt = -1.396`).
- Meanwhile, **`ih_total_db` (`-28.75 dB` vs. `-38.23 dB` on `trumpet_jazz`; `-29.10 dB` vs. `-31.31 dB` on `violin_bach`)** shows PMS currently injects **excess low/mid-band inter-harmonic noise (`ih_low = -29.7 dB` vs. `-39.6 dB` real on `trumpet_jazz`)** while still starving high-order harmonic phase dispersion (`PLV H8 = 0.627` vs. `0.086` on `trumpet_taps`).

---

### 1.2 First 60 ms Attack Micro-Trajectory & Harmonic Onset Staggering

Measured at **2 ms hop** (`512`-sample Hann window, `4096`-pt FFT) aligned to each detached note's true acoustic onset (`15%` of sustain RMS):

| Demo (n detached) | 10→90% Rise (ms) Real / PMS | `t(-6 dB)` H1 (ms) Real / PMS | `t(-6 dB)` H2 (ms) Real / PMS | `t(-6 dB)` H3–4 (ms) Real / PMS | `t(-6 dB)` H5–8 (ms) Real / PMS | `SFM(0–20 ms)` Real / PMS | Centroid 0–20 / Sust (Hz) Real vs. PMS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **`trumpet_jazz`** (3) | `22.0` / **`54.0`** | `16.0` / `5.0` | `14.0` / `10.0` | `9.0` / `12.0` | `7.0` / `9.0` | `0.003` / `0.003` | `1008→932` vs. `728→919` |
| **`trumpet_taps`** (2) | `59.0` / `60.0` | `27.0` / `29.0` | `23.0` / `29.0` | `20.0` / `33.0` | `0.0` / `32.0` | `0.004` / `0.005` | `1099→1063` vs. `855→954` |
| **`trumpet_iowa_a4`** (1) | `22.0` / **`36.0`** | `8.0` / `6.0` | `12.0` / `6.0` | `16.0` / `6.0` | `18.0` / `12.0` | `0.002` / `0.005` | `1127→1199` vs. `1016→1267` |
| **`tenor_sax_jazz`** (8) | `37.0` / **`54.0`** | **`1.0`** / **`17.0`** | `19.0` / **`37.0`** | `35.0` / `32.0` | `22.0` / `34.0` | `0.010` / `0.030` | `420→473` vs. `508→434` |
| **`alto_sax_iowa_a4`** (1) | `40.0` / `46.0` | `18.0` / `20.0` | `26.0` / **`6.0`** | `28.0` / `26.0` | `26.0` / `34.0` | `0.001` / `0.000` | `453→494` vs. `485→483` |
| **`violin_bach` \*** (10) | `112.0` / `94.0` | `48.0` / `18.0` | `34.0` / `24.0` | `36.0` / `58.0` | **`10.0`** / `18.0` | **`0.021`** / **`0.003`** | `1102→684` vs. `680→601` |

**Concrete Attack Failures Revealed by 2 ms Bloom Curves:**
- **`alto_sax_iowa_a4` Delayed Start + Inverted H2:** Real `H1` crosses `-6 dB` at `18 ms`, followed by `H2–H8` at `26–28 ms` (`@8 ms: H1 = -10.8 dB, H2 = -21.4 dB, H5–8 = -22.9 dB`). PMS stays dead silent until **`20–32 ms` after `on 69`** (`atkRMS_P = -61.9 dBFS` vs. `-16.9 dBFS` sustain), and once it speaks, **`H2` shoots up `14 ms` before `H1`** (`@8 ms: H2 = -4.0 dB` vs. `-21.4 dB` real = **`+17.4 dB` premature H2 burst**)!
- **`trumpet_iowa_a4` Premature Upper-Partial Jump:** Real A4 *ff* establishes `H1` (`8 ms`) then blooms `H5–H8` (`18 ms`; `@8 ms: -16.9 dB`, `@16 ms: -9.2 dB`). PMS jumps all upper harmonics simultaneously (`@8 ms: H2 = -1.2 dB, H5–8 = -6.6 dB`; `@16 ms: H5–8 = -0.8 dB`), lacking the natural acoustic buildup of bell-flare nonlinear steepening.
- **`tenor_sax_jazz` Sluggish Fundamental & `CC11` Smearing:** Real `H1` locks in `1.0 ms` while `H3–H4` bloom `34 ms` later (`35.0 ms`), creating classic sax fundamental punch before reed buzz arrives. PMS smears `H1` out to `17.0 ms` (`H2` to `37.0 ms`) because `duplicate_cc0_solo.py` filters RMS with a symmetric 25 ms triangular kernel (`track_rms_envelope` lines 319–331) and quantizes `CC11` to 10 ms hops.
- **Pitch Glitches in First 30 ms:** In `ablation_and_attacks.py` and `phase_and_er.py`, `duplicate_cc0_solo.py` emits noisy YIN transient `pb` jumps right at `on_t` (e.g., `tenor_sax_jazz n4` jumps `+85.0c → -26.2c` in 20 ms; `trumpet_jazz n1` at `1.360 s` hits `+129.7c` early vs. `+5.2c` real; `alto_sax_iowa_a4` starts `-57.8c` flat with `cmndf = 0.567`).
- **`violin_bach` Missing Pre-Slip Rosin Bite:** Real Bach attacks start bright and grainy (`sfm_0_20ms = 0.021`, `cent_0_20ms = 1102 Hz`, `H5–8` `-6 dB` at `10 ms` while `H1` locks at `48 ms`); PMS opens smooth/dark (`sfm_0_20ms = 0.003`, `cent_0_20ms = 680 Hz`, `H1` locks at `18 ms` while `H3–4` lag to `58 ms`).

---

### 1.3 Sustain Partial Dance, Spectral Flux & Structural 1/3-Octave Residuals

| Demo | Spec Flux Real / PMS | `CV(H2–4)` (dB) Real / PMS | `CV(H5–8)` (dB) Real / PMS | Partial Lockstep $r$ Real / PMS | Worst 1/3-Octave Errors `(PMS - Real)` (dB) |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`trumpet_jazz`** | `0.0226` / `0.0476` | **`1.79`** / **`0.28`** | **`3.27`** / **`0.98`** | `0.300` / **`0.488`** | `500 Hz: +6.02`, **`3150 Hz: -9.62`**, `8 kHz: -5.38` |
| **`trumpet_taps`** | `0.0423` / `0.0617` | **`3.75`** / **`1.35`** | **`4.83`** / **`1.53`** | `0.226` / `0.349` | `200 Hz: -12.28`, `500 Hz: +7.69`, **`1.6–2.5 kHz: +9.9/+11.1`**, **`10 kHz: +12.16`** |
| **`trumpet_iowa_a4`** | `0.0351` / `0.0662` | `0.91` / **`2.87`** | `3.32` / `3.46` | **`0.883`** / **`0.250`** | **`200–250 Hz: +12.65/+12.59`**, `630 Hz: +5.62`, **`2500 Hz (H6): -7.59`** |
| **`tenor_sax_jazz`** | `0.0536` / `0.0679` | **`1.97`** / **`0.87`** | **`2.98`** / **`1.61`** | `0.101` / **`0.204`** | `400 Hz: -4.04`, **`2–4 kHz: +3.5..+4.8`**, `8–10 kHz: -7.1/-7.2` |
| **`alto_sax_iowa_a4`** | `0.0175` / `0.0120` | **`3.97`** / **`2.02`** | **`6.14`** / **`3.91`** | `0.868` / `0.640` | **`315 Hz: +12.35`**, `800 Hz: -5.57`, **`5000 Hz: +13.40`**, `10 kHz: -9.61` |
| **`violin_bach` \*** | `0.0403` / `0.0465` | **`2.33`** / **`0.88`** | **`3.32`** / **`1.72`** | `0.591` / `0.222` | `200 Hz: +8.03`, **`500–630 Hz: +6.09/+6.64`**, **`1600 Hz: -11.30`**, `2500 Hz: +5.86` |

**Root-Cause Code Mapping of Structural Spectral Errors:**
1. **`alto_sax_iowa_a4` `+13.40 dB` spike at `5000 Hz`:** Directly caused by legacy `src/reed.rs:405` (`x[12..14] = (3708.7 Hz, Q=0.904, +15.0 dB)` peaking filter) scaled by `sc = 2^(0.7242 - 0.5 + 0.5*(0.5 - 0.0242)) = 1.377 → 5109 Hz` on top of the new `WdfToneHole` + `hole_lp` high-shelf (`1050–1900 Hz, -15.5..-3.5 dB`) and `body_radiation::curve("alto_sax")`.
2. **`trumpet_iowa_a4` / `trumpet_jazz` `2.5–3.15 kHz` hole (`-7.59 dB` / `-9.62 dB`, `H6 = -11.42 dB` vs. `+0.42 dB` real):** Caused by stacking `bell_rad_eq` (`src/trumpet.rs:1098–1100`: `-6.0 dB` shelf at `3000 Hz` + `+4.5 dB` peak at `1300 Hz`) with legacy `body_radiation.rs:153` (`-5.5 dB` at `1.58/2.51 kHz`) and `partial_balance.rs:128–131` (`-9.0/-10.4 dB` at H6/H7 on MIDI 58, `-1.2/-1.3 dB` on H5 at MIDI 65/70). Meanwhile, `+12.6 dB` sub-fundamental energy at `200–250 Hz` on `A4 (440 Hz)` stems from low-passed `NonNoteEngine` puffs + FDN room energy where anechoic Iowa has `-81.6 dB`.
3. **`violin_bach` `+6.64 dB` at `630 Hz` / `-11.30 dB` at `1600 Hz`:** `SOLO_VIOLIN` (`src/body_modes.rs:2–54`) clusters strong modes at `473.5, 498.9, 538.6 Hz` (`m ~ 5e-4..7.3e-4`) fitted to **SWAM Violin** while leaving a weak gap between `1292 Hz` and `1612 Hz` (`Q=45`), compounded by `voicing_tables.rs:191` (`gain: [-12, -12, -12, -0.39, -7.14, ...]`) and `body_radiation::curve("solo_violin")`.

---

### 1.4 Forensic Post-Mortem: Why `violin_bach` Went Scratchy/Broken (and Dec 17 Repair Audit)

During initial investigation of the Dec 16 `22:11` render and controlled parameter ablations via `target/release/pms_bench`, we directly observed **catastrophic stick-slip collapse** across `src/bowed_string.rs`:

| `violin_bach` Condition (`solo_violin`, 1169 steady frames) | HNR (dB) | SFM Mid (1–4k) | `cmndf > 0.20` (%) | `sub > -14 dB` (%) | Spectral Flux |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Real Reference (`bach_partita2_allemande_u87.wav`)** | **`31.31`** | **`0.0064`** | **`4.36%`** | **`3.76%`** | **`0.0403`** |
| **Dec 16 `22:11` Render** (`bow_pos=0.0`, `bow_pres=0.05`, `bow_noise=0.914`) | **`14.25`** | **`0.1514`** | **`20.70%`** | **`18.22%`** | **`0.1935`** |
| **Dec 16 `22:11` @ Default Ordinario** (`bow_pos=0.5`, `bow_pres=0.5`, `bow_noise=0.5`) | **`7.51`** | **`0.1991`** | **`98.80%`** | **`95.38%`** | **`0.3848`** |
| **Dec 16 `22:11` @ Ordinario Low-Noise** (`bow_pos=0.5`, `bow_pres=0.5`, `bow_noise=0.25`) | **`8.71`** | **`0.1593`** | **`97.78%`** | **`94.10%`** | **`0.4035`** |
| **Dec 16 `22:11` Fitted w/ `bow_noise=0.0`** | `19.60` | `0.0105` | `2.65%` | `5.13%` | `0.0953` |
| **Dec 17 `02:53` Repaired Render** (`bow_pos=0.28`, `bow_pres=0.48`, `bow_noise=0.41`) | **`29.10`** | **`0.0078`** | **`3.17%`** | **`4.28%`** | **`0.0465`** |
| **Dec 17 `02:46` @ Default Ordinario** (`bow_pos=0.5`, `bow_pres=0.5`, `bow_noise=0.5`) | `27.69` | `0.0117` | `5.65%` | `6.67%` | `0.0521` |
| **Dec 17 `02:46` @ Ordinario Low-Noise** (`bow_pos=0.5`, `bow_pres=0.5`, `bow_noise=0.25`) | **`33.83`** | **`0.0030`** | **`4.96%`** | **`5.82%`** | **`0.0381`** |

**Exact Root Causes of the Dec 16 Failure:**
1. **`ThermalElastoPlasticRosin::step_wave_coupled` Fought `solve_bow_junction_tap`:** In the Dec 16 implementation, `solve_bow_junction_tap` solved the McIntyre-Schumacher-Woodhouse quadratic junction and flipped `tap_sticking[j]`, **but** `step_wave_coupled` ignored `f_target` during `sticking == true` (returning `(c_v * d + z_coeff * z) / (1 + c_v) ≈ 0.42 * d` instead of `d / g`, causing continuous elastic creep while "sticking"), smoothed `f_target` with a `1/(1 + s0 + s1)` lag during slip, and clamped to `±1.25 * f_b * 0.80` without torsional `g`. Because `phys_fit` could only escape the `98.8%` subharmonic regime at ordinario by pushing `bow_position → 0.0` (`beta = 0.275`, deep *sul tasto*) and `bow_pressure → 0.05`, it sacrificed normal tone and cranked `bow_noise → 0.914` to compensate for lost HF energy.
2. **Multiplicative Rosin Noise Force Inversion:** At `src/bowed_string.rs:1584, 1676–1678`, `self.noise_amt = 0.3 * (2.0 * p.bow_noise)^2 * ...` exceeds `1.0` whenever `bow_noise >= 0.72` (especially during `catch_env` / `pre_slip_catch` / `frog_grit`, reaching `1.0–1.8`). Multiplying `f_tgt *= 1.0 + self.noise_amt * n` with `n ∈ [-1, 1]` flips the sign of sliding friction force, destabilizing Helmholtz capture.

**What the Dec 17 `02:46` Update Fixed — and 3 Remaining Bugs in `src/bowed_string.rs`:**
- The Dec 17 `02:46` patch rewrote `step_wave_coupled` (lines 516–561) to track `f_target` cleanly (`z_next = z + a_eff * (f_target/sigma_0 - z)` with torsional `v_slip_act = d - g * f_ep`), smoothed `ribbon_w_cur`, and used `(db - w - 1.0)` strictly causal cubic reads. That eliminated the `98.8%` break and brought `log_mel_db` down to `6.374 dB` (`HNR = 29.10 dB`, `cmndf > 0.20 = 3.17%`, steady `cmndf > 0.20 = 0.91%`).
- **Three structural defects remain in `src/bowed_string.rs`:**
  1. **Single-Tap Ribbon Writeback Ghosting (lines 1648–1688, 1711–1712):** `vb_taps[0..2]` and `vn_taps[0..2]` sample the wave at `(db - w, db, db + w)` and `(dn + w, dn, dn - w)`, compute `f_sum = 0.15*f0 + 0.70*f1 + 0.15*f2`, and inject the **entire `f_sum` only at center tap `(db, dn)`**. Injecting `0.15*f0` (`w` samples early) and `0.15*f2` (`w` samples late) at the center junction creates pre/post-echo corners at `d ± w`, causing residual subharmonic slips (`3.17%` of all active frames).
  2. **Undamped Vertical Polarization `delay_v` (lines 1624–1642):** `delay_v` runs at `dv = 0.9982 * d` (`+3.1 cents` sharp) and is coupled via `bridge_scatter_2x2` (`y0 = [[0.0018, 0.0019], [0.0019, 0.0032]]`), **without ever passing through bow-hair damping or matching `disp_nut2`**. This creates strong odd/even harmonic PLV alternation (`[0.113, 0.884, 0.173, 0.767, 0.080]` vs. smooth `[0.410, 0.548, 0.216, 0.602, 0.303]` real).
  3. **Unclamped Multiplicative `noise_amt` (lines 1584, 1677):** Still allows `1.0 + noise_amt * n < 0` when `bow_noise > 0.7`.

---

### 1.5 Room, Microphone, Stereo Decorrelation & Silence Floor Signature

| Demo | Real Ch / PMS Ch | L/R Corr Real / PMS | M/S Ratio (dB) Real / PMS | Floor p05 (dBFS) Real / PMS | RT60 (s) Real / PMS | `phys_fit` Space Overrides |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **`trumpet_jazz`** | `1` / `2` | `1.0000` / `0.9945` | `+222.0` / `+25.61` | `-63.00` / **`-160.00`** | `0.668` / **`0.090`** | `room=0.0, size=0.28, dist=0.14` |
| **`trumpet_taps`** | `2` / `2` | **`-0.4867`** / **`+0.8211`** | **`-4.07`** / **`+10.04`** | `-54.84` / **`-160.00`** | **`4.437`** / **`1.114`** | `room=0.754, size=0.840, dist=0.666` |
| **`trumpet_iowa_a4`** | `1` / `2` | `1.0000` / **`0.8774`** | `+222.0` / **`+10.88`** | `-31.58` / `-27.69` | — / — | **`room=0.77, size=0.72, dist=0.756`** (anechoic!) |
| **`tenor_sax_jazz`** | `1` / `2` | `1.0000` / **`0.8913`** | `+222.0` / **`+12.14`** | `-45.67` / `-39.71` | — / — | `room=0.50, size=1.00, dist=0.12` |
| **`alto_sax_iowa_a4`** | `1` / `2` | `1.0000` / **`0.8794`** | `+222.0` / **`+11.84`** | `-64.20` / **`-160.00`** | — / — | `room=0.164, size=0.99, dist=1.0` (anechoic!) |
| **`violin_bach` \*** | `1` / `2` | `1.0000` / **`0.9417`** | `+222.0` / **`+15.14`** | `-49.50` / **`-61.36`** | — / — | `room=0.05, size=0.05, dist=0.0` |

**Spatial & Silence-Floor Findings:**
1. **Double Spatial Processing:** `TrumpetVoice` / `ReedVoice` / `ViolinEnsemble` run `StageAmbience` (`src/reverb.rs`: 10-tap wooden booth ER + 8-tap stage ER + 8-FDN) **and then** `Suite` wraps them inside `Voiced` (`src/voicing.rs`), which adds `Voiced::Air` (3 allpasses + 4 modulated ER taps), `Voiced::Room` (a second 8-FDN, active on `tenor_sax`), `BellCarry`, and `phrase_radiation`. Even when `room=0.0` (`trumpet_jazz`), `Voiced::Air` still applies stereo ERs and allpasses (`sway=0.03, air=0.120`).
2. **Spatial Optimizer Perversion:** Because `trumpet_iowa_a4` lacked upper-mid/HF smoothness, `phys_fit` set `room=0.77, distance=0.756` on an **anechoic** recording (inflating `GD_spread` 5× from `0.143 ms` to `0.714 ms`). Conversely, on `trumpet_jazz` (real `RT60 = 0.668 s`), `StageAmbience` hurt `log_mel_db`, so `phys_fit` killed `room → 0.0` (`RT60 = 0.090 s`). On outdoor `trumpet_taps` (`RT60 = 4.437 s`, anti-correlated stereo field `lr_corr = -0.487`), `StageAmbience` tops out at `1.114 s` and positive correlation `+0.821`.
3. **Dead `-160 dBFS` Digital Silence:** Whenever `!self.active` (`src/trumpet.rs:2124–2128`, `src/reed.rs:2238–2240`), output returns exact `(0.0, 0.0)` before the first note and in gaps, creating jarring `-160 dBFS` dropouts vs. `-55 to -64 dBFS` acoustic room/mic air floor.

---

## 2. Cutting-Edge 2023–2026 Literature Synthesis for the Final Mile

### 2.1 Harmonic Onset Staggering & Transient Modal Dispersion
- **Psychoacoustics (Grey 1977; McAdams; Siedenburg et al.):** Auditory stream fusion and instrument recognition rely critically on **spectral center-of-gravity (SCG) rise** and **partial onset asynchrony** within the first 10–50 ms. When all partials rise synchronously from a static filter or waveshaper, listeners identify the source as synthetic even when long-term average spectra match within `1 dB`. Conversely, excessive delay across partials breaks auditory fusion.
- **Physical Reality Observed in Our Corpus:**
  - *Single Reed (`tenor_sax_jazz` / `alto_sax_iowa_a4`):* Fundamental standing-wave lock precedes upper-partial reed-beating bloom by **`8–34 ms`** (`t_m6(H1) = 1–18 ms` vs. `H2–H4 = 19–35 ms`).
  - *Brass (`trumpet_iowa_a4`):* Low-order bore resonance speaks first (`8 ms`) before nonlinear wave-steepening builds shock harmonics `H5–H8` at `18 ms`.
  - *Bowed String (`violin_bach`):* High-frequency rosin pre-slip noise + upper bridge modes speak **first** (`10 ms`, `sfm_0_20 = 0.021`) while fundamental Helmholtz capture locks last (`48 ms`).
- **Implication for `xirtus/pms`:** Attack realism requires **(a)** removing `25 ms` symmetric `CC11` pre-smoothing in performance extraction (`duplicate_cc0_solo.py`) so onset velocity/slope isn't smeared, **(b)** coupling reed/lip/bow excitation *directly* to energy-dependent bifurcation thresholds rather than flat `Voiced::speaks` / `exp` envelopes, and **(c)** per-band / modal startup dynamics inside the resonator rather than global `0.0` `onset` tables (`voicing_tables::bb_trumpet` / `alto_sax`).

### 2.2 Measured Acoustic Body/Bell IRs: Differentiable Modal Banks (`jaxdiffmodal` / `FLAMO`) vs. Partitioned Convolution
- **Differentiable Modal & Filter Optimization (2024–2025):**
  - **`jaxdiffmodal` (Diaz & Sandler, DAFx-25 / C4DM QMUL):** GPU-accelerated differentiable modal simulation of linear and nonlinear strings/plates (Kirchhoff–Carrier, von Kármán) supporting gradient-based inverse identification of mode frequencies, Qs, and coupling directly from target impulse responses and audio.
  - **`FLAMO` (Dal Santo, De Bortoli, Prawda, Schlecht & Välimäki, Aalto 2024–2025):** PyTorch frequency-sampling differentiable LTI audio-module library (`biquads`, SVFs, delays, FDN mixing matrices) enabling end-to-end gradient optimization of acoustic bodies and low-coloration FDN reverberators from multi-resolution spectral + modal coloration losses.
  - **`OpenWInD` (Chabassier & Thibault, Inria 2023–2024):** Generalized 1D viscothermal horn/tone-hole modeling decomposed into **pole-residue complex modal impedance** $Z_{\text{in}}(s) = Z_0 + \sum_{n=1}^{M} \left(\frac{C_n}{s - s_n} + \frac{C_n^*}{s - s_n^*}\right)$, directly capturing real brass bell flare, stretched/compressed partial alignments, and woodwind tone-hole cutoff coloration without FDTD grids.
- **Architectural Tradeoff for `xirtus/pms` (Real-Time Zero-Heap Rust):**
  - **Uniform/Non-Uniform Partitioned FFT Convolution** gives exact static IR transfer (`0.0 dB` linear error) on an unvarying body, **but** requires FFT scratch buffers, couples poorly to dynamic bridge admittance / sordino / finger damping / angle-dependent radiation, and locks the instrument to one static mic/room recording.
  - **64–96 Mode Parametric Body Bank (`BodyTable` + `modal_bank.rs` 8-lane SIMD) + 16–24 Mode Pole-Residue Bore:** Fits real measured bridge-to-body IRs (violin) and real measured horn input/radiation impedance (trumpet, sax) offline via **`FLAMO` / `jaxdiffmodal` / `OpenWInD`**, storing **zero neural nets and ~1.5 KB of modal constants per instrument** (`~100–160 FLOPs/sample`, zero latency, full dynamic sordino/angle/size morphing, and natural spherical-harmonic `[W, X, Y, Z]` room directivity).
  - *Crucial:* Fitting these directly to **real acoustic recordings / IRs** lets us **retire** the conflicting `voicing_tables` + `body_radiation` + `partial_balance` + `bell_rad_eq` / `x[0..18]` EQ patches (which currently cause the `+13.4 dB` 5 kHz sax spike, `-9.6 dB` trumpet notch, and `-11.3 dB` violin hole).

### 2.3 Phase Dispersion & Group-Delay Realism
- **Why Static Periodic Waves Sound "Buzzy" (Grey 1977; McAdams; Siedenburg; Välimäki):** When harmonics emerge from a memoryless waveshaper or low-dispersion waveguide loop, relative phases $\psi_k = \phi_k - k\phi_1$ remain tightly clustered ($\text{PLV} \approx 0.7\text{–}1.0$) with flat group delay, concentrating peak energy into periodic sawtooth spikes (`crest_db` & `skew` artifacts).
- **Two Missing Physical Dispersion Mechanisms in `xirtus/pms`:**
  1. **Intra-Loop Modal & Viscothermal Allpass Dispersion:** Real flared horns, tone-hole lattices, and violin bodies exhibit non-uniform group delay (`0.3–1.0 ms` spread across partials). Cascading 4–8 calibrated 1st/2nd-order allpass sections (or pole-residue complex modes) inside the bore/radiation path naturally breaks sawtooth phase lock without altering magnitude flatness.
  2. **Time-Varying Partial Phase Decorrelation:** Why does real `trumpet_taps` $\text{PLV}(H_k)$ drop from `0.852` (H2) to **`0.086` (H8)** while PMS stays at **`0.627`**? Because **micro-turbulence in the bore/jet**, **player lip/jaw micro-motion (`0.5–6 Hz`)**, and **subtle room/air thermal fluctuations** modulate the effective acoustic path length by fractions of a millimeter ($\Delta \tau \approx 0.02\text{–}0.15\text{ ms}$). A `0.1 ms` delay jitter shifts `H1 (300 Hz)` phase by only `11°`, **but shifts `H8 (2400 Hz)` phase by `86°`**—preserving pitch stability (`< 1 cent`) while organically decorrelating upper-partial phase and creating real partial dance (`CV_h5_8 = 3–6 dB`)!

### 2.4 Nonlinear Control-to-Physics Coupling & Expressive Performance Extraction
- **Instrumented & Inverse Acoustics (Maestre, Scavone, Vergez, Guillemain; DAFx-24/25 Differentiable Physics):** Real brass, reed, and string players never vary only `CC11` (RMS) + `pb` (`f0`). Every dynamic swell, accent, and phrase taper co-modulates **embouchure/lip stiffness, vocal-tract $F_1/F_2$, tongue release, bow force $F_b$, bow-bridge distance $\beta$, and vibrato-timbre coupling**:
  - In real Iowa A4 vibrato (`trumpet_iowa_a4`, `alto_sax_iowa_a4`), vibrato modulates both pitch and upper-harmonic tilt synchronously (`vib_centroid_corr = -0.686` on real alto sax vs. `NaN`/uncorrelated on PMS).
  - In `duplicate_cc0_solo.py`, extracting **only `CC11` + `pb`** leaves `lip_tension`, `embouchure`, `throat`, `bow_pressure`, `bow_position`, `breath_noise`, and `vibrato_depth` frozen at `t=0`, forcing static `phys_fit` overrides into extreme corners to match average timbre while losing phrase-level timbral evolution (`CV_h2_4` 2–6× too low).
- **Inverse Control Extractor Upgrade:** Using differentiable proxy mapping (or fast analytic acoustic inversion per 5–10 ms frame), extract time-varying trajectories for:
  1. **True Pressure/Speed Envelope** (deconvolved from room tail & 5 ms attack onset detector, **not** 25 ms symmetric smoothed RMS),
  2. **Time-Varying Spectral Brightness / Lip-Tension / Embouchure (`CC14`/`CC19`/`CC22`/`CC24`)** tracked from instantaneous `(H3..H8 / H1..H2)` residual vs. dynamic level,
  3. **Time-Varying Breath/Rosin Turbulence (`CC27`/`CC14`)** from frame-wise inter-harmonic noise floor / SFM,
  4. **Clean Vibrato Decomposition** (separating vibrato depth/rate `CC1`/`CC76` from micro-scoop & transient YIN jitter so `pb` never jumps `+85 cents` at `on_t`).

### 2.5 Pure Physics vs. `<50 KB` Causal Neural Residual on Excitation Only
- **Recent Benchmarks (2022–2025):**
  - **`MicroTCN` (Steinmetz & Reiss):** Dilated causal TCN (`d_n = 10^n`) with **FiLM conditioning** (`γ, β` from physical controls) runs real-time on CPU (`< 1 ms` latency) with **`10k–30k` parameters (`40–120 KB` fp32, `20–60 KB` fp16/int16)**.
  - **`Piano-SSM` (Dallinger et al., DAFx-25):** Diagonal continuous-time state-space layers (`H = 64`, **`79.4k` params**, causal sample-by-sample / block IIR updates + `tanh`).
  - **Hybrid Exciter Residual Architecture:** Keep 100% of the linear resonator, tone-hole WDF, bore/body modal bank, and spatial acoustics **pure white-box DSP**, and place a **tiny causal residual corrector (`< 12k` params = `24 KB` fp16 or `48 KB` fp32, e.g., 3-layer FiLM-conditioned causal TCN or 16-state diagonal SSM)** strictly on the **nonlinear excitation signal** (mouthpiece/reed flow perturbation or bow friction residual) conditioned on `(pitch, pressure/speed, velocity, age_since_onset, control_vec)`.
- **Exact Engineering Tradeoff for `xirtus/pms`:**

| Dimension | 100% Pure Physics (`xirtus/pms` + Section 3 Upgrades) | Hybrid Physics + `< 50 KB` Causal Excitation Residual |
| :--- | :---: | :---: |
| **Runtime Binary / Weight Size** | **0 KB ML weights**; pure Rust constants | **`24–48 KB`** (`12k` weights in `fp16`/`f32`, static const array) |
| **CPU / Real-Time Safety** | Zero heap, ~120–250 FLOPs/sample | +150–300 FLOPs/sample (or hop-rate `4 kHz` control residual: +20 FLOPs/sample) |
| **Expected `log_mel_db` (Continuous Solos)** | **`2.0–3.0 dB`** (inside human take-to-take floor `1.5–3.1 dB`) | **`1.6–2.3 dB`** (matches fine nonlinear jet/turbulence nuances) |
| **Generalization to Unseen Wear / Mutes / Controls** | **Guaranteed physical extrapolation** (`wear`, `sordino`, `half_valve`, `432 Hz`) | Must be conditioned/regularized carefully outside training control box |
| **Blind-ABX Verdict** | **Sufficient for blind-ABX parity** once spectral notches, attack stagger, phase decorrelation, and control inversion are fixed | Useful **only after** physical resonators/controls hit `~2.5 dB`; cannot rescue broken body EQ or 25 ms CC11 smearing |

---

## 3. Ranked "Final Mile" Breakthrough Roadmap for `xirtus/pms`

Ranked strictly by **Perceptual Impact per Engineering Hour**, grounded in the exact `xirtus/pms` codebase:

| Rank | Breakthrough | Est. Eng. Effort | Target Perceptual / Metric Gain | Exact `xirtus/pms` Architectural Spec |
| :---: | :--- | :---: | :--- | :--- |
| **1** | **Strip Conflicting Legacy EQ/Voicing Patches & Fit Real-Reference Modal/Bore Resonators via `FLAMO` / `OpenWInD`** | 12–16 h | Fixes **`+13.4 dB` 5 kHz sax spike**, **`-9.6 dB` trumpet notch**, **`-11.3 dB` violin 1.6 kHz hole**; drops `resonator_l1_db` from `4.0–7.9 dB` to **`< 1.5 dB`**; stops optimizer corner-slamming (`0.05`/`0.99`) | • **Offline fitter (`tools/bench/`):** Build a PyTorch/`FLAMO` script optimizing against **real Iowa MIS + CC0 solos** (NOT SWAM captures).<br>• **Violin (`src/body_modes.rs`, `src/body.rs`):** Expand `MAX_MODES` from `64` to **`96`** (`8-lane` SIMD layout like `src/modal_bank.rs`) and refit `SOLO_VIOLIN` directly to real bridge/anechoic violin spectra.<br>• **Sax (`src/reed.rs:405`):** Remove the legacy `x[0..18]` SWAM EQ (`+15 dB` at `3708 Hz`), let `WdfToneHole` + conical stub + 4-biquad real-fitted radiation own the timbre.<br>• **Trumpet (`src/trumpet.rs:1093`, `bell`):** Replace cylindrical loop + `bell_rad_eq` (`-6 dB @ 3 kHz`) with a **16-mode pole-residue bore (`OpenWInD`-style complex resonators)** or calibrated Webster-flare reflection filter.<br>• **Zero-out legacy patches** in `voicing_tables.rs`, `body_radiation.rs`, `partial_balance.rs` as each family is re-identified. |
| **2** | **Attack Fidelity Overhaul: 2–4 ms Causal Performance Extraction + Physical Onset Staggering** | 6–8 h | Cuts `attack_60ms_db` from `4.8–7.2 dB` to **`< 2.2 dB`**; fixes `trumpet_jazz` `54→22 ms` rise, `alto_sax` `-62 dBFS` startup silence & `-14 ms` inverted `H2`, and `+85c` YIN onset pitch glitches | • **`tools/bench/duplicate_cc0_solo.py`:** Replace symmetric 25 ms triangular RMS smoothing + 10 ms hop (`track_rms_envelope`) with **asymmetric 2 ms attack / 18 ms release envelope follower** (`2 ms` onset event resolution) + **de-reverbed pressure estimate**. Gate `pb` estimation during high-`cmndf` onset frames (`cmndf > 0.12` holds steady note pitch instead of emitting `-58c` / `+85c` transient noise).<br>• **`src/reed.rs` & `src/trumpet.rs`:** Pre-prime `env` / `p_m` / `gam` with a `3–6 ms` pre-tone tongue/air transient burst (`p_m` starts near speaking threshold instead of zero) so `H1` locks in `< 8 ms` while `bell_fc` / `expr_lp` / reed beating opens over `12–30 ms` (**natural `H1 → H3..H8` stagger**).<br>• **`src/bowed_string.rs`:** Couple initial `pre_slip_timer` (`5–18 ms`) rosin transient directly through `ViolinBody` so `sfm_0_20ms` matches `~0.02` real bite before Helmholtz capture. |
| **3** | **Time-Varying Partial Dance & High-Harmonic Phase Decorrelation** | 6–8 h | Restores organic life: raises `CV_h2_4` from `0.28–0.92 dB` to **`1.8–3.5 dB`**, drops `trumpet_taps` `psi_PLV(H8)` from `0.627` to **`< 0.25`**, kills "buzzy-periodic" lockstep | • **Sub-millisecond Bore/String Acoustic Path Jitter (`src/trumpet.rs`, `src/reed.rs`, `src/bowed_string.rs`):** Modulate loop fractional delay by `±0.03–0.12 ms` (`~0.5–4 Hz` smooth `Wander` + breath/bow turbulence bandlimited `8–35 Hz`) inside phase-compensated bounds. This preserves `f0` within `±0.5 cents` while organically spreading `H5–H12` phase (`PLV(H8) ↓`) and sweeping partials across body/bell modes (`CV_h5_8 ↑`).<br>• **In-Loop Allpass Phase Dispersion Cascade:** Insert 3–4 calibrated 1st-order allpasses (`a_k ∈ [0.15, 0.55]`) in brass/reed reflection loops (compensated in `comp_d` at `f0` only) so upper partials experience authentic horn/tone-hole group-delay dispersion (`GD_spread` `0.4–0.9 ms` without smearing pitch).<br>• **Independent Harmonic Micro-Turbulence:** Replace scalar `centroid_mod` alone with 2–3 orthogonal `PlayerState` slow modulators (`lip_aperture`, `throat_f1`, `air_flutter`) driving distinct physical ports (`Z_vt`, `bell_fc`, `steep`). |
| **4** | **Unify Spatial Pipeline, Fix Mono-vs-Stereo & Eliminate `-160 dBFS` Dead Silence** | 4–6 h | Fixes `5/6` mono references forced stereo (`1.0 → 0.88`), eliminates double reverb (`StageAmbience` + `Voiced::Air`/`Room`), fixes `-160 dBFS` digital floor, and stabilizes `trumpet_taps` stereo/RT60 | • **Single Spatial Stage (`src/reverb.rs` + `src/voicing.rs`):** Bypass `Voiced::Air` (`g=0, level=0`) and `Voiced::Room` for instruments that own `StageAmbience` / internal room reverb.<br>• **True `mic_spread = 0.0` Mono Path & Anechoic Calibration:** Allow `mic_spread = 0.0` to collapse `ER_TAPS` / `BOOTH_ER_TAPS` / 8-channel Hadamard FDN to bit-true mono (`L == R`, `lr_corr = 1.0`) when duplicating mono studio/Iowa recordings, and fix `phys_fit` to lock `room = 0.0` on anechoic Iowa targets.<br>• **Continuous Room/Breath Noise Floor + Wide RT60:** Tick `NonNoteEngine` + shaped `-65 dBFS` mic/room floor continuously even when `!self.active` (fixing `-160 dBFS` gaps); extend `StageAmbience` FDN feedback range up to `RT60 ≈ 4.5 s` with optional anti-phase stereo ambience (`mic_spread > 0.85`) for wide outdoor/hall captures (`trumpet_taps`). |
| **5** | **Fix Remaining 3 Defects in `src/bowed_string.rs`** | 4–5 h | Eliminates remaining `3.17%` residual subharmonic/slip frames (`→ <1.0%`), fixes odd/even `PLV` alternation (`[0.113, 0.884...]`) and `bow_noise > 0.7` force flips | • **Matched 3-Tap Ribbon Writeback:** Distribute `0.15*f0`, `0.70*f1`, `0.15*f2` across matched tap delays `(db - w, db, db + w)` / `(dn + w, dn, dn - w)` (or couple all 3 taps into a passive 3-port ribbon scatterer) instead of summing to center `(db, dn)` only.<br>• **Bow-Damped Vertical Polarization:** Couple `delay_v` lightly (`15–25%` of `fb` viscous/hair loss during contact, and match `disp_nut2` dispersion) so vertical waves cannot ring undamped `+3.1 cents` sharp and beat against odd/even harmonics.<br>• **Bounded Additive/Clipped Rosin Roughness:** Clamp `1.0 + noise_amt * n` to `[0.35, 1.65]` (or apply tangential roughness additively bounded by `0.25 * mu_d * fb`) so high `bow_noise` never reverses friction sign. |
| **6** | **Multi-Control Physical Inversion in `duplicate_cc0_solo.py` + `PlayerState` Parity** | 8–10 h | Unlocks expressive timbral tracking on continuous solos (`CV_h2_4` + dynamic brightness/vibrato coupling) instead of freezing 30 controls at `t=0` | • **Expose `virtual_player`** in `ReedSynth` and `ViolinEnsemble`, and pass actual normalized `expression` (instead of `0.0`) into `ReedVoice::player.step` (`src/reed.rs:1453`).<br>• **Per-Frame Expressive Control Trajectory Extraction:** In `duplicate_cc0_solo.py`, emit 20 ms trajectories for `vibrato_depth` / `vibrato_rate` (extracted from smoothed `f0` modulation), `lip_tension` / `embouchure` / `bow_pressure` (extracted from residual `centroid - expected_centroid(CC11)`), `breath_noise` / `bow_noise` (from frame HNR/SFM), and `bow_position` / `brightness`. |
| **7** | **Optional `< 50 KB` Causal Neural Excitation Residual (`MicroTCN` / `Diagonal-SSM`)** | 16–24 h | Final `~0.4–0.8 dB` polish on stochastic breath/turbulence/transient details after Ranks 1–6 reach `~2.2–2.8 dB` pure physics | • **Strictly Excitation-Only:** Train a `12k`-param causal FiLM-TCN (`3` dilated blocks, width `24`, kernel `3`, `fp16` = **`24 KB`**) or 16-state diagonal SSM predicting only residual lip/reed volume-flow perturbation $\Delta u(t)$ or bow-force residual $\Delta f(t)$ conditioned on `[f0, env, d_env/dt, age, controls]`.<br>• **Deploy only if pure-physics blind-ABX fails** after Ranks 1–6, keeping zero-dependency pure-Rust inference (`const WEIGHTS: [f32; 12288]`). |

---

### Expected Trajectory After Ranks 1–6 (Pure Physics)

| Metric | Current Range (`out/pms_demos/`) | Target After Ranks 1–6 | Human Reference Floor (`floor.json` / Real Solos) |
| :--- | :---: | :---: | :---: |
| **`log_mel_db`** (continuous solos / Iowa) | `4.05–6.37 dB` | **`1.8–2.8 dB`** | `1.80 dB` (`1.45–3.07 dB`) |
| **`resonator_l1_db`** | `1.98–7.91 dB` | **`0.8–1.5 dB`** | `< 1.2 dB` |
| **`attack_60ms_db`** | `4.85–6.84 dB` | **`1.5–2.3 dB`** | `1.53 dB` (`atk` floor) |
| **`CV_h2_4`** (partial dance) | `0.28–0.88 dB` (jazz/violin) | **`1.5–3.2 dB`** | `1.79–3.97 dB` |
| **`psi_PLV(H6–H10)`** | `0.47–0.72` (up to `0.85` at H8) | **`0.15–0.45`** | `0.09–0.58` |
| **Interstitial Floor (`p05`)** | `-160.0 dBFS` (3/6 demos) | **`-65 to -55 dBFS`** | `-64 to -45 dBFS` |
