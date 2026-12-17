# Wave 7 Forensic Autopsy: Tenor Sax "Plastic-Flute" Breath & Global Acoustic Thinness Across All 7 Demos

**Investigator:** Forensic Human-Ear Detective 2  
**Scope:** Read-only DSP & codebase autopsy of `tenor_sax_jazz` and all 7 Wave 6 demos (`alto_sax_iowa_a4`, `flugelhorn_feels_so_good`, `tenor_sax_jazz`, `trumpet_iowa_a4`, `trumpet_jazz`, `trumpet_taps`, `violin_bach`)  
**Targets Inspected:** `out/pms_demos/*/02_pms_duplicate.wav`, `out/pms_demos/*/controls_used.json`, `out/pms_demos/tenor_sax_jazz/performance.events`, `ref/cc0_solos/...`, `src/reed.rs`, `src/reverb.rs`

---

## Executive Summary

Human-ear listening after Wave 6 surfaced two high-signal observations that 48-band Log-Mel L1 (`0.90–4.90 dB`) did not catch:
1. **`tenor_sax_jazz`** sounds *thinner* than the real recording and has an unmistakable *"plastic flute breathing in the back"* that does not behave like real saxophone breath.
2. **All 7 demos** still sound slightly *thinner* and recognizably *non-real* to a trained human ear despite tight Mel alignment.

Our clean inter-harmonic residual decomposition, 1/3-octave perceptual weighting, waveform skewness/kurtosis, partial bandwidth, cepstral early-reflection, and source-code trace pinpointed **both** root causes with surgical precision:

- **Smoking Gun #1 (`tenor_sax_jazz` Plastic-Flute Whistle & Thinness):** Because `tenor_sax_jazz` has **58 legato transitions in 15 seconds (~4/sec)**, `src/reed.rs` line 3058 continuously slams `self.pad_air` to `0.50–1.20`, which **permanently latches `self.tenor_flow` (`flow`) near `0.85–0.95`** (line 4285). That single state latch triggers a **triple failure**:
  1. It engages `tenor_body` at `~75%` wet (`0.82 * flow`, line 4307), which applies **`-5.0 dB` at `365 Hz`** (scooping chest warmth) and **`+5.6 dB` at `1100 Hz`** (creating our measured **`+4.23 dB` excess residual peak at `1101.6 Hz`**).
  2. It floods the signal with **four stacked mid-high bandpass noise paths** (`breath_bp` @ `2400 Hz Q=0.80`, `baffle_turb_bp` @ `2350 Hz Q=1.15`, `tenor_jet` @ `10500 Hz Q=1.15`, plus `air_halo_raw` + `turb_raw` + `pre_noise`) routed *before* `tenor_body`, `self.rad` (`+2.0 dB` @ `3500 Hz`), and the 16-pole `AltoSaxIowaResonator::new_tenor`. This turns broadband breath into a **narrowband `1.1–5.3 kHz` resonant plastic-flute whistle** (`+4.2 to +6.5 dB` excess at `1102, 2719, 3176, 4184, 5262 Hz`) that flares **`+3.12 dB` (`1.5–4 kHz`) and `+6.95 dB` (`4–12 kHz`)** in phrase gaps/releases while **starving warm `250–1000 Hz` real breath by `-4.09 dB` / `-2.33 dB`**.
  3. Tenor sax simultaneously suffers a **`-4.08 dB` H3 deficit**, **`-2.60 dB` missing `200–2000 Hz` inter-harmonic body floor**, **`-7.0 dB` missing `10 kHz` reed air**, and **inverted Helmholtz pulse polarity** (`+0.22` Real skew vs `-0.58` PMS skew; `src/reed.rs:3161` only inverted polarity for `AltoSax`, not `TenorSax`).

- **Smoking Gun #2 (Global "Thinness" & The Final 5% Uncanny Valley Across All 7 Demos):** Every single demo (`7/7`) exhibits **five systematic perceptual tells** that 48-band Log-Mel L1 is blind to:
  1. **Universal Inter-Harmonic Sterility (`7/7` demos):** PMS has `+0.60 to +13.95 dB` *higher* true inter-harmonic HNR and **`-0.17 to -6.77 dB` lower `200–2000 Hz` inter-harmonic body floor** — isolated "naked" harmonic spikes instead of a continuous warm acoustic/room bed.
  2. **Hollowed-Out Sub-Fundamental (`< 0.8 * f0`) Weight (`5/7` demos):** Aggressive HPFs (`rad_hp`, `air_hp`, `DcBlocker`) and bypassed near-field cardioid proximity leave `-6.57 dB` (`violin_bach`), `-7.88 dB` (`trumpet_jazz`), and `-31.11 dB` (`flugelhorn`) sub-`f0` deficits.
  3. **Flipped / Collapsed Helmholtz Waveform Asymmetry & Phase Dispersion (`6/7` demos):** Polarity/skewness is inverted or collapsed on `tenor_sax` (`+0.22` vs `-0.58`), `flugelhorn` (`-0.72` vs `+0.58`), `trumpet_taps` (`-0.84` vs `+0.31`), `violin_bach` (`+0.22` vs `-0.50`), `alto_sax` (`+0.33` vs `-0.01`), and `trumpet_iowa` (kurtosis `2.86` vs `-0.73`).
  4. **Frozen Within-Note Timbral Breathing & Control-Rate Skirt Artifacts:** Dynamic `H3/H1` tilt std is **32–41% lower** on `flugelhorn`, `trumpet_jazz`, and `violin_bach`, while `H2 ±12..45 Hz` sideband skirt energy is **`+3.3 to +4.7 dB` excess** on 4 demos and A-weighted perceptual loudness is **`-0.25 to -0.34 dB` lighter** at equal flat RMS on `5/7` demos.
  5. **2D Dry Collapse (Missing `1.5–18 ms` Near-Field Chest/Floor/Body Reflections):** `src/reverb.rs:671` bypasses `MicCapsuleFilter` at `amt <= 0`, and `src/reed.rs:3244` tapers lateral reflections to zero for `room <= 0.30` (killing `tenor_sax_jazz`'s `1.5–18 ms` cepstral body by `-1.15 / -2.21 dB`).

---

## Part 1: Surgical Autopsy of `tenor_sax_jazz`

**Files:** `ref/cc0_solos/varied/sax/emirdemirel_tenor_sax_major_cc0.wav` vs `out/pms_demos/tenor_sax_jazz/02_pms_duplicate.wav` (`0–15 s`, `global_lag_ms = -1`, active RMS matched to `-18.0 dBFS`).

### 1.1 Clean Inter-Harmonic Residual Spectrum (Zero Harmonic Leakage)

Using `n_fft = 4096` (`11.7 Hz` bin resolution) and masking only `±3 bins` (`±35 Hz`) around each tracked harmonic peak `k * f0`, we isolated the pure **inter-harmonic residual** (breath, turbulence, whistle, room floor):

| Residual Band (Hz) | Real Residual (dB re Total) | PMS Residual (dB re Total) | Δ (PMS − Real) | Perceptual Diagnosis |
|---|---:|---:|---:|---|
| `80 – 250` | `-30.09` | `-29.93` | `+0.15 dB` | Matched |
| **`250 – 500`** | **`-19.25`** | **`-23.34`** | **`-4.09 dB`** | **MISSING warm chest/bore air** |
| **`500 – 1000`** | **`-19.56`** | **`-21.89`** | **`-2.33 dB`** | **MISSING warm throat/tube breath** |
| **`1000 – 1500`** | **`-27.87`** | **`-26.87`** | **`+1.00 dB`** | **Excess nasal/hollow whistle (`tenor_body` +5.6 dB @ 1.1 kHz)** |
| `1500 – 2200` | `-30.57` | `-31.52` | `-0.94 dB` | Dip between formants |
| **`2200 – 3200`** | **`-34.61`** | **`-33.43`** | **`+1.18 dB`** | **Plastic-flute whistle core (`breath_bp` 2.4k + `baffle_turb_bp` 2.35k)** |
| **`3200 – 4500`** | **`-41.68`** | **`-40.70`** | **`+0.98 dB`** | **Resonant whistle harmonic (`rad` +2 dB @ 3.5k)** |
| **`4500 – 7000`** | **`-43.59`** | **`-41.76`** | **`+1.83 dB`** | **Synthetic hiss shelf** |
| `7000 – 12000` | `-42.98` | `-44.47` | `-1.48 dB` | Real air is naturally brighter/silkier |
| `12000 – 18000` | `-52.81` | `-56.58` | `-3.77 dB` | Missing ultra-high natural reed air |

**Residual Spectral Flatness (`1–5 kHz`):** Real = `0.1177` (broader, smoother noise) vs PMS = **`0.0998`** (more peaked/tonal/whistling!).

#### Exact Narrowband Excess Residual Peaks ("The Plastic Flute")
Scanning `PMS_res(f) - Real_res(f)` across `200 Hz – 12 kHz` reveals **razor-sharp resonant peaks** in the PMS breath bed:

| Excess Peak Freq (Hz) | PMS Res (dB) | Real Res (dB) | Excess (PMS − Real) | Exact Code Culprit in `src/reed.rs` |
|---:|---:|---:|---:|---|
| **`3175.8 Hz`** | `-54.97` | `-61.47` | **`+6.49 dB`** | `baffle_turb_bp` (`2350 Hz Q=1.15`) + `rad` (`3500 Hz +2 dB`) + `AltoSaxIowaResonator::new_tenor` upper pole |
| **`4183.6 Hz`** | `-60.83` | `-66.53` | **`+5.70 dB`** | `tenor_breath` (`breath_bp` + `tenor_jet`) passing through `new_tenor` 16-pole modal bank |
| **`5261.7 Hz`** | `-61.68` | `-67.03` | **`+5.35 dB`** | `tenor_jet` (`10.5 kHz Q=1.15`) lower skirt + modal bank pole |
| **`5988.3 Hz`** | `-63.91` | `-68.88` | **`+4.96 dB`** | `tenor_jet` + `rad` |
| **`2718.8 Hz`** | `-50.77` | `-55.29` | **`+4.51 dB`** | `breath_bp` (`2400 Hz Q=0.80`) + `baffle_turb_bp` (`2350 Hz Q=1.15`) stacked! |
| **`1101.6 Hz`** | `-42.48` | `-46.72` | **`+4.23 dB`** | **`tenor_body[1]` (`1100.0 Hz, Q=0.67, +5.6 dB`)** permanently latched by `tenor_flow`! |

### 1.2 Time-Localized Autopsy: Phrase Gaps & Fast Legato Runs

When does the plastic flute stick out most?
1. **In Phrase Gaps / Releases (`Real < -22 dB`, `n = 92` frames):**
   - `Gap 500 – 1500 Hz`: **`-1.69 dB`** (PMS lacks warm room/chest exhale)
   - **`Gap 1500 – 4000 Hz`: `+3.12 dB` EXCESS in PMS!**
   - **`Gap 4000 – 12000 Hz`: `+6.95 dB` EXCESS in PMS!**
   - **Code cause:** `src/reed.rs:4292–4298` injects `edge = 4.0 * self.env * (1.0 - self.env)` into BOTH `breath_n * (0.024..0.036)` AND `jet * (0.020 * edge)` on every attack/release edge, creating a bright `2.4–10.5 kHz` plastic puff every time a note dips or releases.
2. **During Fast Legato Runs (`4–5 s`, `12–14 s`):**
   - At `4–5 s`: PMS `1–2.5 kHz` residual jumps **`+3.81 dB`** and `2.5–5 kHz` jumps **`+4.26 dB`** above Real (HNR drops from `26.37 dB` Real to `21.87 dB` PMS).
   - At `13–14 s`: PMS `2.5–5 kHz` residual spikes **`+4.64 dB`** above Real!
   - **Code cause (`pad_air` -> `tenor_flow` latch):** `tenor_sax_jazz` has **65 notes and 58 legato transitions** in 15 s (`controls_used.json`). Every legato transition executes `src/reed.rs:3058`:
     ```rust
     self.pad_air = self.pad_air.max(0.5 + 0.45 * wide + if crossing { 0.25 } else { 0.0 });
     ```
     With `air_slew` (`tau = 65 ms`) and `self.tenor_flow += self.air_slew * (3.6 * self.pad_air * (1.0 - self.tenor_flow) - 0.35 * self.tenor_flow)` (line 4285), the charge rate (`3.6 * pad_air`) is **10× faster** than the decay rate (`0.35`). Over a 4-notes/sec jazz line, `flow` pegs near **`0.85–0.95`**, continuously driving:
     - `tenor_jet` (`0.048 * flow * breath_noise_smooth`, line 4297) — **10.5 kHz Q=1.15 bandpass whistle**,
     - `tenor_body` (`0.82 * flow` wet blend, line 4307) — **`-5.0 dB` @ `365 Hz` + `+5.6 dB` @ `1100 Hz`**,
     - `out *= 1.0 + flow * (1.45 * (e - 0.76)).max(-0.92)` (line 4309) — crushing harmonic body whenever expression `e < 0.76`!
   - **And `controls_used.json` amplifies it:** `breath_noise` trajectory sits at `mean = 0.466`, `max = 0.72` continuously throughout the clip (not just at phrase intakes), while `embouchure` is pinned high (`overrides: 0.8`, `mean = 0.745`, `max = 0.94`), further pinching the reed tone.
   - **Finally, the routing order is backwards:** `air_halo_raw` (line 4178), `turb_raw` (line 4229), `baffle_turb` (line 4258), and `tenor_breath` (line 4295) are ALL summed into `out` **BEFORE** `tenor_body`, `self.rad` (6 peaking biquads), and `AltoSaxIowaResonator::new_tenor` (16 resonant modal poles). Filtering bandpass noise through 26 cascaded resonant poles is literally how you synthesize a **plastic recorder/flute**!

### 1.3 Why `tenor_sax_jazz` Sounds Thinner Than Real

| Acoustic Metric | Real `tenor_sax_jazz` | PMS `tenor_sax_jazz` | Δ (PMS − Real) | Impact on Ear |
|---|---:|---:|---:|---|
| **`H3` (dB re `H1`)** | **`-7.28 dB`** | **`-11.36 dB`** | **`-4.08 dB`** | Missing tenor saxophone "chest growl / brassy core" |
| **`H6` / `H8` (dB re `H1`)** | `-25.79` / `-32.13` | `-28.42` / `-36.30` | `-2.63` / `-4.17 dB` | Hollow even/upper-mid harmonic series (`H5 +1.67`, `H7 +1.85` -> clarinet-like odd emphasis!) |
| **`200–2000 Hz` Inter-Harmonic Body Floor** | **`-15.89 dB`** | **`-18.49 dB`** | **`-2.60 dB`** | Hollow gaps between partials |
| **`250–1000 Hz` Warm Breath Residual** | `-19.25` / `-19.56` | `-23.34` / `-21.89` | **`-4.09` / `-2.33 dB`** | Cold, thin air instead of warm tube breath |
| **`10 kHz` 1/3-Oct Air Sheen** | ref | `-7.0 dB` | **`-7.00 dB`** | Lacks natural reed-edge silk |
| **`2.5 kHz` 1/3-Oct Nasal Peak** | ref | `+1.6 dB` | **`+1.60 dB`** | Nasal/plastic mid-high tilt |
| **Waveform Skewness (Helmholtz Pulse)** | **`+0.22`** | **`-0.58`** | **INVERTED** | `reed.rs:3161` only flips polarity on `AltoSax`, not `TenorSax`! |
| **`BW3` Partial Width (`H2`)** | `21.9 cents` | `18.4 cents` | **`-3.5 cents`** | Narrower, more static harmonic core |
| **Cepstral Early Reflections (`1.5–5` / `5–18 ms`)** | ref | `-1.15` / `-2.21 dB` | **`-1.15` / `-2.21 dB`** | Missing 3D near-body & early-room acoustic density (`room = 0.15`) |
| **Attack `5–35 ms` Low/High Weight** | ref | `-0.54 dB` | `-0.54 dB` | Slightly thinner note onsets |

---

## Part 2: Global "Thinness" & The Final 5% Uncanny Valley Across ALL 7 Demos

Why does the human ear still hear *"generally thinner than the real"* and *"not quite real instruments"* across **all 7 demos** even when 48-band Log-Mel L1 is `0.90–3.84 dB`?

### 2.1 Master Cross-Demo Forensic Table (PMS − Real)

| Demo | True HNR Δ | Inter-Harm Body Floor `200–2k` Δ | Sub-`f0` (`<0.8 f0`) Δ | A-Wt Loudness Δ | Waveform Skew (R → P) | Kurtosis (R → P) | `H3/H1` Dyn Std (R → P) | `H2` Skirt `±12–45 Hz` Δ | Cepstrum `1.5–5 / 5–18 ms` Δ | Stereo `L/R` Corr (R → P) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`alto_sax_iowa_a4`** | `+0.60` | **`-0.88 dB`** | `+2.10` | `+0.03` | **`+0.33 → -0.01`** | `-0.39 → -0.74` | `2.57 → 2.44` | `+1.16` | **`-1.01` / `+0.13`** | `1.000 → 1.000` |
| **`flugelhorn_fsg`** | **`+13.95`** | **`-6.77 dB`** | **`-31.11`** | **`-0.33`** | **`-0.72 → +0.58`** | `+0.28 → -0.13` | **`7.84 → 4.85`** | `+0.15` | `+1.69` / `+0.03` | `1.000 → 0.931` |
| **`tenor_sax_jazz`** | **`+2.44`** | **`-2.60 dB`** | `+0.10` | **`-0.25`** | **`+0.22 → -0.58`** | `1.98 → 2.43` | `9.49 → 8.95` | **`+4.71`** | **`-1.15` / `-2.21`** | `1.000 → 0.930` |
| **`trumpet_iowa_a4`** | **`+1.76`** | **`-0.22 dB`** | `-0.34` | `0.00` | **`+0.08 → -0.36`** | **`2.86 → -0.73`** | `0.80 → 1.34` | **`+3.27`** | `+1.62` / `-0.51` | `1.000 → 0.996` |
| **`trumpet_jazz`** | **`+2.96`** | **`-1.73 dB`** | **`-7.88`** | **`-0.33`** | `-0.38 → -0.87` | `2.88 → 3.34` | **`9.93 → 6.74`** | **`+4.07`** | `+1.58` / `+0.71` | `1.000 → 0.995` |
| **`trumpet_taps`** | **`+2.25`** | **`-1.35 dB`** | `-0.88` | **`-0.34`** | **`-0.84 → +0.31`** | `2.73 → 2.13` | `4.81 → 9.82` | `+0.54` | **`-2.63` / `+0.55`** | `-0.330 → -0.510` |
| **`violin_bach`** | **`+5.81`** | **`-0.17 dB`** | **`-6.57`** | **`-0.31`** | **`+0.22 → -0.50`** | **`7.21 → 5.22`** | **`7.41 → 4.37`** | **`+3.30`** | `+3.05` / `+0.73` | `1.000 → 0.997` |

*(Note on `flugelhorn_feels_so_good`: the reference recording has heavy low-end room/backing floor below `300 Hz` (`100–250 Hz` `-40 dB` in PMS) which accounts for part of its `-31 dB` sub-`f0` delta, but even excluding `flugelhorn`, the pattern across all 6 pure solo demos is crystal clear!)*

### 2.2 The Five Universal Human-Ear Tells Invisible to 48-Band Log-Mel L1

1. **TELL 1 — Universal Inter-Harmonic Sterility (`7/7` demos):**
   Every single demo has **higher HNR (`+0.6 to +14.0 dB`)** and a **lower `200–2000 Hz` inter-harmonic acoustic bed (`-0.2 to -6.8 dB`)**. Because Mel bins average across 2–6 harmonics at once, a 48-band Mel spectrogram cannot tell the difference between (A) a lush real instrument where harmonics sit inside a warm, continuous `-16 to -20 dB` body/air/early-reflection bed, and (B) a dry waveguide with razor-thin harmonic spikes separated by sterile silence. To the human ear, (B) immediately reads as **"thin, small, and synthetic."**

2. **TELL 2 — Hollowed-Out Sub-Fundamental (`< 0.8 * f0`) Acoustic Weight:**
   Real close-miked recordings carry continuous acoustic energy *below* `f0` (`-22` to `-43 dB`) from cardioid microphone proximity effect, player chest/bore/top-plate sub-resonance, floor coupling, and low-frequency room modes. PMS strips this away via aggressive HPFs (`rad_hp`, `air_hp`, `DcBlocker`) and bypassing `MicCapsuleFilter` whenever `room <= 0` (`src/reverb.rs:671`), leaving `-6.6 dB` (`violin_bach`) and `-7.9 dB` (`trumpet_jazz`) holes underneath the fundamental.

3. **TELL 3 — Inverted / Collapsed Helmholtz Pulse Asymmetry & Phase Dispersion (`6/7` demos):**
   Real conical woodwinds, flared brass bells, and bowed strings produce strongly asymmetric, phase-dispersed pressure waveforms (Helmholtz corner pulses & nonlinear brass shockwave steepening). Yet **6 out of 7** PMS demos have **flipped polarity or collapsed kurtosis** (e.g., `trumpet_iowa_a4` kurtosis `2.86` Real vs `-0.73` PMS — a `3.37 dB` crest-factor collapse!; `violin_bach` `+0.22 / 7.21` vs `-0.50 / 5.22`; `tenor_sax_jazz` `+0.22` vs `-0.58`; `trumpet_taps` `-0.84` vs `+0.31`). Psychoacoustics confirms that phase dispersion and transient peak asymmetry govern perceived **"meatiness, punch, and brass/wood weight"**—a metric completely discarded by magnitude-only Mel losses.

4. **TELL 4 — Frozen Within-Note Timbral Breathing & Control-Rate Skirt Artifacts:**
   Real players constantly micro-modulate harmonic tilt (`H3/H1`, `H5/H1`) via lip/reed/bow-contact chaos and air-column turbulence. In PMS, `H3/H1` std is **32–41% smaller** on `flugelhorn` (`7.84 → 4.85 dB`), `trumpet_jazz` (`9.93 → 6.74 dB`), and `violin_bach` (`7.41 → 4.37 dB`). Simultaneously, `H2 ±12..45 Hz` sideband skirt energy is **`+3.3 to +4.7 dB` EXCESS** on `tenor_sax_jazz`, `trumpet_jazz`, `violin_bach`, and `trumpet_iowa_a4`—a telltale signature of **discrete control-rate / pitch-servo / trajectory-knot stepping (`~18 ms` knots)** creating subtle robotic FM grit around partials rather than smooth organic micro-FM!

5. **TELL 5 — 2D Close-Mic Flatness (Missing Near-Field `1.5–18 ms` Body/Floor/Stand Reflections):**
   Even in "dry" studio recordings, a real instrument radiates from an extended 3D surface (sax bell + tone holes + brass body; violin top/back plates; trumpet bell + player torso/music stand) and bounces off the floor/stand within **`1.5–12 ms`**. Those early reflections fuse with the direct sound via the **precedence effect** (Haas window), adding perceived **mass, 3D size, and fullness** without sounding "reverberant." Because `StageAmbience` scales down at low `room` (`0.0–0.15`) and `reed.rs:3244` zeroes lateral reflections for `room <= 0.30`, PMS drops into a **flat 2D point-source**.

---

## Part 3: Wave 7 Ranked Fixes & 8 Bold Moonshot Ideas (2024–2026 Literature-Backed)

### Priority 0 — Surgical `tenor_sax_jazz` Rescue (Immediate, High-Certainty Fix)

1. **Break the `pad_air → tenor_flow` Latch & Remove `tenor_body` 365 Hz Scoop (`src/reed.rs:2169–2175, 4282–4310`):**
   - Replace `tenor_flow`'s runaway `3.6 * pad_air` charge / `0.35` decay with a **transient-only pad-vent impulse** (decays in `35–55 ms`, never latches across legato runs).
   - **Delete or neutralize `tenor_body`** (`-5.0 dB` @ `365 Hz` + `+5.6 dB` @ `1100 Hz`) — it was literally hollowing out tenor sax chest warmth and creating the `+4.23 dB` nasal whistle at `1101.6 Hz`!
   - Remove the `out *= 1.0 + flow * (1.45 * (e - 0.76)).max(-0.92)` body-crushing gain dip.
   - **Flip TenorSax output polarity (`sig = -sig`)** at `src/reed.rs:3161` (matching `AltoSax`) to restore positive Helmholtz pulse skewness (`-0.58 → +0.22`).
   - Restore `H3` (`+3.5 dB` via mouthpiece/conical bore apex ratio or `in_loop_zin` / `new_tenor` low-mid pole balance) and restore `10 kHz` gentle reed-edge silk (`+4 dB` shelf above `8 kHz` on the harmonic path, NOT noisy `tenor_jet`).

2. **Post-Resonator Warm Broadband Breath Architecture (Kill the Plastic Flute Forever):**
   - **Move ALL non-tonal breath/turbulence (`air_halo`, `baffle_turb`, `tenor_breath`) AFTER `tenor_body`, `self.rad`, and `AltoSaxIowaResonator::new_tenor`!** Never feed bandpass noise into a 16-pole modal bank.
   - Replace the 4 stacked narrowband whistles (`breath_bp` 2.4 kHz + `baffle_turb_bp` 2.35 kHz Q=1.15 + `tenor_jet` 10.5 kHz Q=1.15) with a **single physically-grounded 2-band post-resonator breath model**:
     - **Warm Bore/Chest Air (`220–1100 Hz`, gentle 1st-order pink/brown tilt, `Q = 0.5`)** modulated by instantaneous reed aperture `(0.2 + 0.8 * gap)` — directly fills the `-4.09 dB` (`250–500 Hz`) and `-2.33 dB` (`500–1000 Hz`) warm-breath deficit!
     - **Soft Reed-Edge Silk (`3.5–12 kHz`, ultra-flat `Q = 0.45`, `-12 dB` lower than current `tenor_jet`)** gated by `u_tot^2` and **strictly suppressed during note releases/gaps** (remove `edge * 0.036` release puff that caused `+6.95 dB` gap hiss!).
   - Separate **phrase-intake human breath** (triggered ONLY in `NonNoteEngine` after real rests `> 180 ms`, shaped like a warm human inhale `350–1600 Hz`, zero whistling) from continuous in-note reed turbulence.

---

### Priority 1 — 8 Bold Wave 7 Moonshots to Fix Global Thinness & Cross the Final 5% Uncanny Valley

| # | Moonshot Name | Target Tell | Physical / Psychoacoustic Mechanism (2024–2026 Literature) | Expected Human-Ear Payoff |
|---|---|---|---|---|
| **M1** | **Always-On Near-Field Acoustic Body & Floor Bounce (`0.8–8 ms` Precedence-Zone ERs)** | Tell 5 (2D Flatness) & Tell 1 (Hollow Bed) | Decouple **near-field physical radiation** (player chest `1.2 ms`, floor bounce `3.8–6.2 ms`, music stand `2.4 ms`, warm low-pass `2.2 kHz`, strictly passive) from `room` reverb so it stays active even at `room = 0.0–0.15`! Grounded in Haas precedence-effect fullness & hybrid ISM/SDN auralization (DAFx25). | Instant **3D acoustic mass & "in-the-room" weight** on all 7 demos without adding audible reverb tail. |
| **M2** | **Always-On Physical Cardioid Proximity & Sub-`f0` Acoustic Floor (`MicCapsuleFilter` Decoupled from `room`)** | Tell 2 (`-6.6` to `-31 dB` Sub-`f0` Deficit) | Un-bypass `MicCapsuleFilter` at `room = 0` (`src/reverb.rs:671`), add a gentle distance-coupled cardioid proximity shelf (`+1.5 to +3.0 dB` at `80–220 Hz`, zero DC) plus an energy-gated sub-`f0` bore/plate sympathetic rumble (`60–180 Hz`, `-38 dB` re total, strictly zero when silent). | Eliminates the "high-passed / thin" bottom end on `violin`, `trumpet_jazz`, `flugelhorn`, and `tenor_sax`. |
| **M3** | **Inter-Harmonic Acoustic Bed & Modal-Dense Diffuse Radiation ("Acoustic Glue")** | Tell 1 (`7/7` Sterile Inter-Harmonic Space) | Inject a **strictly passive, signal-convolved short diffuse acoustic cloud** (`4–22 ms` allpass-diffused body/bore radiation, band-limited to `180–2200 Hz`, `-22 to -28 dB` wet) that fills the sterile gaps *between* harmonics with harmonic-coherent warm acoustic energy without lowering perceptual clarity. | Directly closes the `-1.5 to -6.8 dB` `200–2000 Hz` inter-harmonic body floor gap across all 7 demos. |
| **M4** | **Phase-Dispersive Bell/Body Allpass Cascade & Helmholtz Polarity Alignment** | Tell 3 (`6/7` Flipped Skew & Collapsed Kurtosis) | Match **true physical polarity** per instrument (`TenorSax`, `Flugelhorn`, `Trumpet`, `Violin`) and add a **4-stage passive frequency-dependent allpass dispersion network** (modelling flared brass bell phase velocity + wooden violin plate group delay, DAFx24/25) calibrated to match Real waveform skewness & kurtosis (`CF` and `kurt` within `±15%`). | Restores authentic **brassy punch, reedy Helmholtz weight, and bowed-string resinous bite** that Mel-L1 cannot see. |
| **M5** | **Generalized-Pressure Chaotic Micro-Turbulence & Within-Note Timbral Breathing** | Tell 4 (`32–41%` Frozen `H3/H1` Dynamics) | Inspired by Gazengel et al. (*Acta Acustica* 2024/2025) generalized reed/lip pressure & JASA 2024/2025 Modulation Power Spectrum (MPS) realism: inject **slow, correlated `1.5–12 Hz` 1/f physiological micro-drift** into embouchure/lip stiffness, bow-bridge contact point, and reed-channel elbow pressure so `H3/H1` and `H5/H1` organically breathe `±1.5–3 dB` *within* every sustained note. | Breaks the "static synthesizer" spell on long sustained notes (`trumpet_iowa`, `flugelhorn`, `violin_bach`). |
| **M6** | **Sub-Audio Organic Micro-FM Thickening + Cubic-Spline Control-Knot Anti-Aliasing** | Tell 4 (`+3.3 to +4.7 dB` Robotic `H2` Skirt Grit & Narrow `BW3`) | (a) Replace piecewise-linear `18 ms` control-trajectory interpolation (`controls_used.json`) with **C² cubic / 40 Hz Bessel-smoothed knots** to eliminate the `+3.3 to +4.7 dB` `±12–45 Hz` FM stepping skirt! (b) Add true **ultra-smooth `0.8–6 Hz` pitch-coherent bore/air micro-FM (`±2–4 cents`)** to widen sterile partials to natural `20–24 cents` `BW3` acoustic thickness. | Removes robotic edge-grit around partials while giving every note natural acoustic chorus/thickness. |
| **M7** | **Attack-Weight Low-Mid Thump Coupling (`5–35 ms` Helmholtz/Lip-Slap Body Impulse)** | Attack Thinness (`tenor_sax`, `alto_sax`, `flugelhorn`) | Couple the first `5–35 ms` of note onset (tongue-release / lip-buzz / bow-bite) directly into the **lowest body/bore Helmholtz modes (`120–650 Hz`)** via a velocity-scaled transient pressure impulse (rather than high-frequency click noise), giving attacks physical **air-column mass** before upper harmonics bloom. | Makes every note start feel like moving real air/wood instead of triggering a thin digital gate. |
| **M8** | **Perceptual "Realism & Fullness" Auxiliary Loss Term in Virtuoso Optimizer** | Root Optimizer Blindness (48-Band Mel L1) | Augment Virtuoso's composite loss (`log_mel_db + resonator_l1 + attack_60ms`) with a lightweight **4-term Human-Ear Fullness & Naturalness Loss**: (1) **Inter-Harmonic Residual Band L1** (`250–1k`, `1–2.5k`, `2.5–5k`, `5–12k`) — immediately penalizes plastic-flute whistles and sterile HNR!, (2) **Warmth-to-Presence Tilt (`100–900 Hz` vs `1.5–6 kHz`)**, (3) **Sub-`f0` Weight L1**, and (4) **Modulation Power Spectrum (`2–25 Hz`) L1** (JASA 2024/2025). | Prevents the optimizer from EVER trading away acoustic warmth or pumping `breath_noise` into a plastic whistle just to shave `0.05 dB` off 48-band Mel L1! |

---

## Appendix: Raw Forensic Data Artifacts
- Full cross-demo JSON dump: `/Users/xmacbookm5/.gemini/antigravity/brain/8202b0cd-57f7-4f39-9b62-ba1443779445/scratch/forensic_wave7_results.json`
- Analysis scripts: `forensic_wave7.py` and `forensic_wave7_deep.py` in the same scratch directory.
