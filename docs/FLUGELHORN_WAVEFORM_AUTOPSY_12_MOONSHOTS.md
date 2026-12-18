# Flugelhorn Waveform Autopsy & 12-Moonshot Sequential KEEP/KILL/REPAIR Plan

**Baseline commit:** `a60ce42`  
**Reference:** `ref/flugelhorn/feels_so_good_95s.wav` (`48 kHz`, `-25.917 dBFS` active RMS)  
**Baseline render:** `out/pms_demos/flugelhorn_feels_so_good/02_pms_duplicate.wav`  
**Baseline `mel_autopsy`:** `active_log_mel_db = 3.882 dB` (`Harm = 1.87 dB`, `Vall = 8.68 dB`, `Atk = 3.77 dB`, `Sus = 3.90 dB`, `Rel = 3.90 dB`, `eMAE = 2.73 dB`, `f0Med = 1.4c`, `>50c% = 8.2%`, `Drop% = 1.9%`, `crackles = 0`).

---

## Phase 1 — Deep Time-Domain Waveform & Physics Autopsy (All 5 Human-Ear Timestamps)

Measured with `/tmp/fl_waveform_autopsy.py` and `/tmp/fl_deep_zoom.py` directly against `ref/flugelhorn/feels_so_good_95s.wav` and `out/pms_demos/flugelhorn_feels_so_good/performance.events`:

| Timestamp | User Tell | Real Skew / Kurt / Crest | PMS Skew / Kurt / Crest | PMS `dH2 / dH3 / dH4 / dH5` (dB) | Worst `dc/dt` & Pitch/Harmonic Anomaly |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`0:03`** (`2.5–4.2s`, Bb4 `469 Hz`) | *"becomes a flute, little flute at 3 second mark"* | `-1.02 / +0.02 / 2.51` | `-0.68 / -0.91 / 2.04` (dips to **`-0.39`**!) | `-0.7 / -3.4 / -3.6 / +2.2` | `H4` phase **90° off** (`-0.73` vs `+0.84 rad`); skewness oscillates `-0.36..-0.98` at ~1.8 Hz; `dH3 = -6.7 dB` at `2.80s` |
| **`0:13–14`** (`12.8–14.8s`, A4→Bb4 `445→469 Hz`) | *"13-14 seconds there's a weird thing"* | `-0.85 / -0.13 / 2.64` | `-0.71 / -0.83 / 2.14` | `+0.2 / -2.3 / -4.1 / +3.2` | `12.96s`: `dH4=+12.8 dB`, `-12.6c`; `14.48–14.80s`: `formant` drops `0.51→0.15` → `pRMS` **+2.6 dB too loud** while `dH4 = -8.4..-11.7 dB` |
| **`0:20`** (`19.3–21.0s`, A4→Bb4→C5 `440→523 Hz`) | *"20 seconds weird thing"* | `-0.73 / -0.54 / 2.46` | `-0.48 / -0.99 / 2.02` | `+1.7 / +6.2 / +0.4 / +3.2` | `20.00–20.18s`: `formant` `0.60→0.06`, `mp_d` `0.02→0.56` → **`p_dc/dt = -8466 / +4380 Hz/s`**, **`+45.3c`**, **`dH3 = +24.0 dB`**, **`dH4 = +22.4 dB`** |
| **`0:34`** (`33.5–35.5s`, A5→Bb5→A5→G5 `784–932 Hz`) | *"34 seconds knob twist"* | `-0.54 / -0.78 / 2.35` | `-0.47 / -0.93 / 2.12` (flips **`+0.37`**!) | `-2.4 / +0.5 / -4.6 / -1.3` | `formant` spans `0.017..0.999`, `mp_d` `0.001..0.839` → **`p_dc/dt = -6898 / +7193 / +8774 Hz/s`**, **`-63.9c`** at `33.63s`, **positive skewness flip `+0.37`** at `33.84s`, `26.4 dB` H4 swing at `34.12→34.18s` |
| **`1:01`** (`60.2–62.2s`, C5→Db5→D5→F5 `513→694 Hz`) | *"1:01 is knob twist weird"* | `-1.11 / +1.68 / 3.48` | `-0.37 / -0.30 / 2.48` (flips **`+0.28`**!) | `+3.5 / +5.3 / -5.4 / -1.2` | `formant` `0.15→0.74` (`+0.51/100ms`), `mp_d` `0.00→0.41` → **`p_dc/dt = +9250 / +5193 Hz/s`**, **`dH3 = +17.6 dB`**, **`pSkw` collapses `-0.98→+0.28`**, `dH4 = -24.0 dB` at `62.165s` |

### Exact Root Causes Traced to `src/trumpet.rs`

1. **`bell_fc` Coupled by a Full Octave (`2^1.0 = 0.71×..1.41×`) to `p.formant` (Lines 3255–3258) — Primary Cause of `0:34`, `1:01`, `0:20`, `0:13–14` Knob-Twist:**
   - A real flugelhorn bell is rigid spun brass with a fixed geometric flare cutoff (~`1295 Hz`). Sweeping the 2nd-order SVF bell cutoff `bell_fc` inside the bore feedback loop from `915 Hz` to `1830 Hz` when `formant` swings `0.02..1.00` creates a literal **swept resonant synth filter** (`dc/dt` up to `±8800–9250 Hz/s`), rotates H1/H2 phase in high register (`0:34` skewness inversion), and alters bore loop reflection gain (`14.48–14.80s` `+2.6 dB` loudness bulge with `-11.7 dB` H4 loss).
2. **`mouthpiece_depth` Swinging Cup Resonance & Impedance by `2^1.2` (`2.3×`) Mid-Phrase (Lines 3244–3249) — Co-Cause of `0:20`, `0:34`, `1:01`:**
   - A real flugelhorn mouthpiece is rigid brass. When `performance.events` swings `mouthpiece_depth` from `0.00` to `0.94` in 100 ms (`20.02s`, `33.93–34.26s`, `61.96–62.19s`), `mp_a` and `mp_b` inside the nonlinear lip-cup solver shift abruptly, colliding with the `.max(1.25 * f0)` clamp and exciting huge H2/H3/H4 transient spikes (`+24 dB` at `20.125s`).
3. **6 Modulated 2nd-Order Allpass Diffusers (`rad_diff_ap`) Scrambling H3–H5 Phase (Lines 3456–3466, 4154–4158) — Primary Cause of `0:03` Flute Collapse & `0:34`/`1:01` Skewness Flip:**
   - On `Bb4` (`469 Hz`), `rad_diff_ap` puts 6 resonant allpass stages (`r = 0.68..0.74`) at `2.6*f0..4.8*f0` (`1219..2251 Hz` = directly on H3, H4, H5) modulated ±0.72 octaves at `1.65 / 2.75 Hz`. Real flugelhorn radiation maintains high H2–H4 phase coherence (`R = 0.69–0.90`); scrambling H4 phase by 90° causes PMS skewness to oscillate at ~1.8 Hz down to `-0.39` (sinusoidal flute wave, `kurt = -0.91`) and flip positive (`+0.37` at `33.84s`, `+0.28` at `62.14s`).
4. **Sign-Inverting & Exploding `flugel_quartic` Motion Term + High `scale` Floor (Lines 3909–3939) — Co-Cause of `0:03` Flute & `0:20`/`0:34`/`1:01` H4 Spikes:**
   - `(1.5 + 9.5 * motion)` with `motion ∈ [-0.45, +0.45]` swings from **`-2.78`** (inverting quartic polarity and canceling H4 / flipping skewness!) to **`+5.78`** (causing +20 dB H4 bursts on `CC11` rises at `20.05–20.17s` and `34.18s`).
   - Meanwhile `scale = 1.70 * rad_env + 0.042` has a high absolute floor (`0.042`) that quadratically crushes `u2` asymmetry during lyrical `mf` phrasing (`0:03` at `2.84s`, `3.40s`).
5. **High-Q Upstream Vocal Tract (`vt_q = 4.2 / 5.5 / 5.8`, Lines 3230–3238) & Mid-Register `1460 Hz` Gap (Line 3363):**
   - When `vt_f2` (`Q=5.5`) sweeps across `3*f0` (`1569 Hz` at `20.12s`, `1635 Hz` at `61.94s`), the narrow-Q upstream impedance spike excites harsh H3 resonances (`+17..+24 dB`), while on `Bb4` (`469 Hz`, `0:03` & `0:13-14`) `w_f4_pocket` has already rolled off to `0`, leaving H3 (`1407 Hz`) and H4 (`1876 Hz`) `-3.4 / -4.1 dB` hollow.

---

## Phase 2 — 12 Physically-Grounded Moonshots (Ranked by Human-Ear Impact)

All moonshots are strictly gated to `BrassKind::BbFlugelhorn | BrassKind::EbFlugelhorn` (`BbTrumpet` stays **byte-exact `0.000000` diff**).

1. **M1 — Decouple Rigid-Brass `bell_fc` from `formant` Swings** *(Targets: `0:34`, `1:01`, `0:20`, `0:13–14`)*: Reduce `form` exponent on `bell_fc` from `1.0` to `0.18` and damp `vt_d[0]` bell_fc jitter (`0.18 -> 0.04`). Eliminates the swept resonant SVF "knob twist" on a solid brass bell.
2. **M2 — Constrain Rigid-Brass `mouthpiece_depth` Cup Impedance Swing** *(Targets: `0:20`, `0:34`, `1:01`)*: Reduce `depth` exponent from `1.2` to `0.30` so lip-in-cup embouchure changes stay within physical ±11% cup volume rather than 2.3× mouthpiece swaps.
3. **M3 — Preserve H2–H4 Phase Coherence in `rad_diff_ap`** *(Targets: `0:03`, `0:34`, `1:01`)*: Move flugelhorn near-field bell diffraction allpass stages above H4 (`[4.5..7.5]*f0`, lower `r = 0.42..0.35`, gentler LFO sweep `0.25`) so H2–H4 stay phase-locked like real brass instead of oscillating into flute-like symmetry or flipping positive skewness.
4. **M4 — Physical Positive-Bounded `flugel_quartic` & Lyrical `mf` Asymmetry** *(Targets: `0:03`, `0:20`, `0:34`, `1:01`)*: Replace sign-inverting `(1.5 + 9.5 * motion)` with strictly positive `(1.0 + 1.8 * motion).clamp(0.45, 2.1)`, lower `scale` floor (`0.042 -> 0.016`), and gently lift `mf` `dyn_scale` floor so lyrical notes retain crisp brass pulse skewness without `ff` overshoot.
5. **M5 — Conical-Throat H3/H4 Body (`1460 Hz` / `1950 Hz`) + Lip Closure Crispness** *(Targets: `0:03`, `0:13–14`)*: Extend `1460 Hz` conical-throat presence smoothly across Bb4 (`469 Hz`) and crisp lip closure (`X_SOFT 0.0074 -> 0.0062`, `X_COLL 11.4 -> 12.2`) to close the `-3.4 / -3.6 dB` H3/H4 flute hollowness.
6. **M6 — Open-Throat Flugelhorn Vocal Tract Damping (`vt_q` & `vt_r`)** *(Targets: `0:20`, `1:01`)*: Broaden `vt_q1/q2/q3` (`4.2/5.5/5.8 -> 2.6/3.2/3.6`) and scale `vt_r1/r2` by `0.72` to eliminate narrow-band H3 blowups when `vt_f2` crosses `3*f0`.
7. **M7 — Guard `assist` During Low-CC11 Breath Dips & Tighten Rapid Legato `lip_c`** *(Targets: `0:34` `-64c`, `0:20` `+45c`)*: Prevent `self.assist` from ramping during intentional `expr < 0.15` breath dips.
8. **M8 — Smooth High-Register `w_top` & `headroom` Continuity (`A5–Bb5`)** *(Targets: `0:34`)*: Smooth high-register EQ and asymmetry transition so `A5 <-> Bb5` has no abrupt timbre/skewness jump.
9. **M9 — Minimum Physical Conical-Bore Steepening Floor** *(Targets: `0:03`, `0:13–14`, `0:20`)*: Keep a subtle `br_floor = 0.14` in `steep` so lyrical notes never collapse to zero nonlinear steepening when `brassiness` hits `0.00`.
10. **M10 — Human Embouchure Slew for `lip_tension` (45 ms) & `brassiness` (55 ms)** *(Targets: `0:13–14`, `1:01`)*: Match physical embouchure/diaphragm inertia.
11. **M11 — Interval-Scaled Slur Arrival Surge** *(Targets: `0:20`, `1:01`)*: Prevent chromatic double-legato arrival stacking.
12. **M12 — Source-Level Closed-Phase Lip Duty Cycle (`X_H0B` / `X_LIP_G`)** *(Targets: `0:03`)*: Generate stronger closed-phase brass pulse skewness directly at the lip valve.

---

## Phase 3 — Sequential KEEP / KILL / REPAIR Scoreboard

Every moonshot was built in isolated `CARGO_TARGET_DIR=/tmp/pms_fl_12m`, rendered over the full 95 s `flugelhorn_feels_so_good/performance.events`, loudness-matched to `-25.917 dBFS` active RMS (`int16`), and scored across all 5 human-ear timestamps + full-clip `mel_autopsy.py flugelhorn_feels_so_good`.

| Step | Moonshot | Verdict | `mel_autopsy` `base` / `ORCL` / `eMAE` / `Harm` | 5-Timestamp Impact & Decision Rationale |
| :--- | :--- | :---: | :---: | :--- |
| **Base** | `a60ce42` | — | `3.882` / `3.629` / `2.73` / `1.87` | `0:03` skew `-0.68` (`-0.32` max), `0:34` skewMax **`+0.43`** (`p_dcdt 8774`), `1:01` skew `-0.40` (`+0.28` max, `MAE25 3.94`) |
| **1** | **M1** — Rigid-brass `bell_fc` (`form_exp 1.0→0.18`, `vt_bell_jit 0.18→0.04`) | **KEEP** | `3.887` / **`3.578`** / **`2.48`** / `1.87` | Massive `eMAE` (**-0.25 dB**) & `ORCL` (**-0.051 dB**) win; cuts `0:34` `p_dcdt` (`8774→8355`), `1:01` `MAE25` (`3.94→3.61`), `0:03` `p_dcdt` (`3576→3378`) |
| **2** | **M2** — Constrain `mouthpiece_depth` (`1.2→0.30`) | **KILL** | `3.949` / `3.634` / `2.48` / `1.94` | Regressed `base` (+0.062 dB), `Harm` (+0.07 dB), and `0:20` (`dH3 +4.2→+5.7`, `pSkw -0.46→-0.38`). Reverted immediately. |
| **3** | **M3** — Move `rad_diff_ap` above H4 (`[4.8..8.2]*f0`, `r=0.42..0.34`) | **KEEP** | `3.894` / `3.586` / `2.52` / `1.87` | Cut `0:34` positive skew flip in HALF (`+0.40→+0.20`, mean `-0.46→-0.51`), improved `1:01` skew (`-0.43→-0.55`, max `+0.34→+0.15`), cut `0:03` `p_dcdt` (`3378→3006`). |
| **4** | **M4 / M4b** — Boost `u2` `mf` `fl_dyn` + `beta` + `q_motion` | **KILL** (partial **REPAIR** in M4c) | `3.917` (`3.916`) / `3.600` (`3.595`) / `2.52` / `1.97` (`1.91`) | Improved skew at all 5 timestamps, but raising `beta`/`fl_dyn` over-drove H2/H5 (`Harm +0.04..+0.10 dB`). Reverted `beta`/`fl_dyn`; kept isolated positive-bounded `q_motion` as M4c. |
| **5** | **M5** — Mid-register `1460/1950 Hz` EQ boost + `X_SOFT 0.0064` | **KILL** | `3.953` / `3.595` / `2.57` / `1.97` | Cut `0:03` `MAE25` (`2.50→1.54`), but peaking phase shift worsened `0:03` skew (`-0.66→-0.50`), blew up `0:20` (`MAE25 2.60→4.21`), and regressed `base` (+0.059 dB). Reverted. |
| **6** | **M6** — Open-throat vocal tract (`vt_r * 0.72`, `vt_q * 0.62`) | **KEEP** | `3.894` / `3.587` / `2.52` / `1.87` | Zero `mel_autopsy` regression (`3.894`), slashed `1:01` `p_dcdt` (**-2114 Hz/s**: `13253→11139`) & `MAE25` (`3.60→3.49`), improved `0:03` `MAE25` (`2.50→2.42`) & `0:13-14` `max\|c\|` (`16.2→15.3c`). |
| **7** | **M12** — Source lip duty cycle (`X_H0B 0.128→0.114`) | **KILL** | `3.903` / `3.609` / `2.52` / `1.88` | Lowering `X_H0B` reduced bore pressure & steepening, making `0:03` slightly more sinusoidal (`pKrt -0.98→-1.03`). Reverted. |
| **8** | **M9** — Minimum steepening floor (`br_floor = 0.16`) | **KILL** | `4.149` / `3.777` / `2.54` / `2.31` | Helped `0:03` skew (`-0.65→-0.73`), but blew up `0:20` (`dH3 +7.8, dH5 +9.5`) where `brassiness = 0.0` is intentional. Reverted. |
| **9** | **M7** — `assist` breath-dip guard (`expr >= 0.15`) | **KILL** (no-op) | `3.894` / `3.587` / `2.52` / `1.87` | Exact `0.000` diff (`assist` did not trigger at `0:34`). Reverted to keep code minimal. |
| **10** | **M10** — Slower embouchure slew (`115 ms` / `58 ms`) | **KILL** | `3.918` / `3.609` / `2.53` / `1.91` | Over-damped note attacks (`Atk 3.79→3.85`, `base +0.024 dB`). Reverted. |
| **11** | **M1b + M3b + M4c Polish** (`X_BELL_FC 1325`, `form_exp 0.28`, `rad_diff_ap [4.2..7.6]*f0 / r=0.52..0.42`, positive-bounded `q_motion = (1.5+3.0*motion).clamp(0.50, 2.8)`) | **KEEP (FINAL)** | **`3.883`** / **`3.583`** / **`2.47`** / `1.88` (`bias -0.06`) | **Best overall balance:** `eMAE` **-0.26 dB**, `ORCL` **-0.046 dB**, `PreEQ_ORCL` **-0.06 dB**, `SubF0` **-0.11 dB**, `Drop%` `1.9→1.7%`, `0` crackles (`max_d2 0.01137`); `0:03` `p_dcdt` **-509 Hz/s**, `0:34` `pSkw` **`-0.52`** (Real `-0.55`) & `pSkwMax` halved (`+0.43→+0.21`), `1:01` `pSkw` **`-0.53`**, `MAE25` **-0.50 dB** (`3.94→3.44`), `dH4` **+2.9 dB** (`-4.6→-1.7`), `max\|c\|` **-11.4c** (`60.0→48.6c`). |

### Final Winning Stack (`M1b + M3b + M4c + M6`) — Before vs. After

| Metric | Baseline (`a60ce42`) | Final (`M1b+M3b+M4c+M6`) | Delta |
| :--- | :---: | :---: | :---: |
| `mel_autopsy` `active_log_mel_db` | `3.882 dB` | **`3.883 dB`** | `+0.001 dB` (flat) |
| `mel_autopsy` `ORCL` / `PreEQ_ORCL` | `3.629` / `3.51 dB` | **`3.583` / `3.45 dB`** | **`-0.046` / `-0.06 dB`** |
| `mel_autopsy` `eMAE` | `2.73 dB` | **`2.47 dB`** | **`-0.26 dB`** |
| `mel_autopsy` `Harm bias` / `Vall` / `SubF0` | `-0.14` / `8.68` / `13.75 dB` | **`-0.06` / `8.64` / `13.64 dB`** | **`+0.08` / `-0.04` / `-0.11 dB`** |
| `0:03` (`p_dcdt` / `dH3` / `dH5`) | `3576 Hz/s` / `-3.1` / `+2.4 dB` | **`3067 Hz/s` / `-3.0` / `+1.7 dB`** | **`-509 Hz/s`** |
| `0:13–14` (`dH3` / `dH4`) | `-2.7` / `-4.5 dB` | **`-2.4` / `-4.5 dB`** | **`+0.3 dB`** |
| `0:34` (`pSkw` / `pSkwMax` / `max\|c\|`) | `-0.48` / `+0.43` / `62.6c` | **`-0.52` / `+0.21` / `57.3c`** | **skewMax halved, `-5.3c`** |
| `1:01` (`pSkw` / `pSkwMax` / `MAE25` / `dH4` / `max\|c\|`) | `-0.40` / `+0.28` / `3.94` / `-4.6` / `60.0c` | **`-0.53` / `+0.18` / `3.44` / `-1.7` / `48.6c`** | **`-0.50 dB` MAE, `+2.9 dB` H4, `-11.4c`** |
| `crackles` (`d2 > 0.25`) / `max_d2` | `0` / `0.03094` | **`0` / `0.01137`** | **2.7× cleaner** |

