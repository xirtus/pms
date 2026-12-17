# Wave 7 Forensic Human-Ear Report: Flugelhorn Exact Timestamps & Alto Sax 0–0.5 s Pre-Phonation Breath

**Scope:** Read-only forensic autopsy of the exact human-ear break timestamps reported on Wave 5/6 renders:
1. `flugelhorn_feels_so_good` (`ref/flugelhorn/feels_so_good_95s.wav` vs `out/pms_demos/flugelhorn_feels_so_good/02_pms_duplicate.wav` + `performance.events` + `controls_used.json`) across all 7 reported windows (`±1.5 s`).
2. `alto_sax_iowa_a4` (`ref/cc0_solos/iowa_mis/alto_sax/AltoSax_vib_A4_mf.wav` vs `out/pms_demos/alto_sax_iowa_a4/02_pms_duplicate.wav` + `performance.events` + `controls_used.json`) during `t = 0.00–0.65 s`.

---

## Executive Summary: Root-Cause Map

| Target & Timestamp | Human-Ear Report | Primary Acoustic Smoking Gun (PMS vs Real) | Exact Code Root Cause |
| :--- | :--- | :--- | :--- |
| **Flugelhorn `t = 4 s`** | *"sounds like a plastic flute"* | Systemic **even-harmonic collapse**: `H2 = -8.1 vs -4.9 dB`, `H4 = -27.6 vs -15.8 dB` (**-11.9 dB**, and `-17.1 dB` at `4.00 s`!), `H4 < H5` (`-27.6 < -25.6 dB`), `H6 < H7` (`-39.5 < -33.9 dB`), centroid `903 vs 1286 Hz` even with `brassiness = 0.843`. | **`src/trumpet.rs:3719`**: `BrassKind::BbFlugelhorn` was **excluded** from the `u² - dc` asymmetric brass flare nonlinearity (`matches!(self.kind, BbTrumpet \| CTrumpet)`), plus softer `X_COLL = 7.5` (`src/trumpet.rs:255`) and no `phrase_eq` (`src/trumpet.rs:3910`). |
| **Flugelhorn `t = 19 s`** | *"revealing glitch"* | At `18.91–18.95 s` (`ON 67` / `OFF 72` / `ON 69`): `CC11` plunges `127 → 0 → 127` in 40 ms while `PB` whips `-13c → -185c → +25c` and `lip_tension` pegs at `0.94`; `pF0` lags `+392 c` (`483.4 vs 385.4 Hz`) and `pHNR` drops to `6.1 dB`. | **`tools/bench/duplicate_cc0_solo.py:1617–1650`** (unclamped PB whip across rapid legato 20 ms overlaps) + **`src/trumpet.rs`** slow lip-servo re-lock when `lip_tension` hits `0.94`. |
| **Flugelhorn `t = 22 s`** | *"revealing glitch"* | **Three stacked glitches:** (A) `21.18–21.22 s`: 40 ms grace-note `ON 67 → ON 69` lags `+600 c` / `+197 c`, `pHNR = 3.9 dB`; (B) `22.66–22.74 s`: **1-frame `+104 c` PB spike** mid-sustain (`pF0 = 457.3 vs 444 Hz`); (C) `23.18–23.20 s`: **pre-`OFF` CC11 windup to `127`** → `+7.1 dB` honk before `-15.4 dB` cliff. | (B) **`duplicate_cc0_solo.py:857`** 3-frame median fails on 2-frame low-HNR YIN outliers; (C) **`invert_virtuoso.py:1529`** `_build_cc11_candidate` updates `CC11` on `act_5ms` without gating by `in_note_5ms` or release taper. |
| **Flugelhorn `t = 36 s`** | *"revealing"* | 10-semitone upward leap `midi 69 → 79` (`36.356 s`) → `81` (`36.419 s`): **`-10.0 dB` attack dropout** (`36.37 s: -21.9 vs -12.0 dB`, `pHNR = -2.2 dB` at `36.35 s`) + PB whip (`+58c → -15c → +82c → +27c`) + flute-like high `A5` (`H2 = -14.3 vs -10.8 dB`, `H4 = -35.0 vs -29.8 dB`). | **`src/trumpet.rs`** wide-leap (`>= 7 semi`) upward lip/valve relock lag + **`src/trumpet.rs:3719`** missing even-harmonic flare. |
| **Flugelhorn `t = 61 s`** | *"revealing"* | (A) `60.00 s`: **pre-`OFF` CC11=127 windup** → **`+12.3 dB` last-gasp blip** (`-18.0 vs -30.3 dB`); (B) `60.05–61.75 s`: **`-18 to -36 dB` silence cliff** (`-45..-82 dB` vs Real `-27..-46 dB` room tail); (C) `61.76 s`: **`+17.0 dB` premature re-entry burst** (CC11 pinned at `127` during rest); (D) `62.20 s`: `-6.6 dB` quiet + `H2..H8` `-6..-15 dB` deficient. | **`invert_virtuoso.py:1529`** unmasked rest CC11 integration (pins CC11=127 into `OFF` and holds `127` into next `ON`) + **`src/trumpet.rs:3719`** even-harmonic deficit. |
| **Flugelhorn `t = 76–78 s`** | *"revealing"* | 54 note events & **126 PB jumps >= 20 c** in 5 s: `75.80–75.95 s` unvoiced rest rings synthetic `1047 Hz` (`pHNR = 13.3 dB`); `76.70 s` `+260 c` pitch lag (`-4.5 dB`, `pHNR = 1.9 dB`); `78.80 s` `-9.2 dB` dropout (`pHNR = -1.1 dB`); `79.4509 s` **CHIMERAX 6.8 kHz onset click** (`crest = +28.9 dB`); `77.9–78.0 s` `H2` `-16 dB` / `H4` `-27 dB` dark. | **`duplicate_cc0_solo.py:1633–1650`** rapid 16th-note PB/overlap collisions + **`src/trumpet.rs`** attack/valve transition transient (`6.8 kHz` click) & missing flare nonlinearity. |
| **Flugelhorn `t = 91 s`** | *"revealing"* | (A) `90.65 s`: **pre-`OFF` CC11=126 windup** (`+6.4 dB` blip before `-15.5 dB` drop); (B) **`90.774–91.278 s` (504 ms): PHANTOM LOW `Bb3` (`midi=58`, `233 Hz`) HONK** (`pHNR = 7.5–8.0 dB`, `H2 = +3.7 dB`) triggered on backing-track/room bleed (`rHNR = 4.9 → -0.7 dB`, `rRMS = -25..-34 dB`); (C) `91.65–92.15 s` `H4 = -35 dB` vs `-17 dB`. | **`duplicate_cc0_solo.py:938–957`** note-level tonal gate lacks an `HNR` / relative-energy floor against low-register bleed + **`invert_virtuoso.py:1529`** pre-`OFF` CC11 windup. |
| **Alto Sax `0.00–0.65 s`** | *"missing the very first half seconds breath"* | **`0.00–0.58 s` is LITERAL DIGITAL SILENCE (`-240.0 dB`)** in PMS vs Real `-51.4..-62.7 dB` across `0.15–0.58 s` (two distinct physical phases: `0.15–0.28 s` inhalation/embouchure/reed-wetting transient + `0.42–0.58 s` sub-threshold bore-filtered air rush rising `+26.4 dB` in `1–3 kHz` and `+26.2 dB` in `3–8 kHz` before `A4` locks at `0.61 s`). | **`duplicate_cc0_solo.py:836–843`** strips unvoiced pre-phonation breath and emits `on 69 119` at `0.6080 s`; **`src/reed.rs:3136–3143`** returns `(0.0, 0.0)` whenever `!self.active`, ignoring all pre-`note_on` `CC11` breath pressure (even though `invert_virtuoso.py` already drove `CC11` to `127` at `0.188 s` and `0.568 s`!). |

---

## Part 1: Flugelhorn (`flugelhorn_feels_so_good`) Forensic Autopsy

Global baseline (`controls_used.json` + CHIMERAX scan):
- `hnr_mean_db = 28.74 dB` vs Real `17.47 dB` (**+11.27 dB too clean/synthetic**); `pms_drop_pct = 6.09%`.
- Global CHIMERAX micro-clicks: PMS `6.8 kHz = 7` (all 7 on onsets), `15 kHz = 5` | Real `6.8 kHz = 8`, `15 kHz = 6`.
- `d2` crackle count (`> 0.25`): `0` (`max_d2 = 0.04043`).

### 1.0 Systemic Discovery: Register-Wide Even-Harmonic (`H2/H4/H6/H8`) Collapse

Measuring median `H1..H8` relative to `H1` across all mutually voiced frames (`50 ms` hop, `RMS > -25 dB`, `|Δf0| < 35 c`) over the full 95 s clip reveals the **exact physical cause of the "plastic flute" timbre**:

| Pitch Register (Frames) | Source | H1 | H2 | H3 | **H4** | H5 | **H6** | H7 | **H8** |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **Low** 200–350 Hz (N=115) | Real | +0.0 | -6.9 | -10.7 | -14.5 | -19.0 | -24.2 | -31.4 | -37.6 |
| | PMS | +0.0 | -6.9 | -9.8 | **-20.5** | -17.5 | **-30.0** | -31.9 | -35.8 |
| | **Diff** | 0.0 | +0.1 | +0.9 | **-6.0** | +1.5 | **-5.8** | -0.5 | +1.8 |
| **Mid** 350–500 Hz (N=428) | Real | +0.0 | -6.6 | -10.3 | -17.1 | -23.9 | -31.5 | -39.0 | -45.6 |
| | PMS | +0.0 | -8.4 | -12.3 | **-26.3** | -24.5 | **-38.4** | -35.9 | **-49.8** |
| | **Diff** | 0.0 | **-1.8** | -1.9 | **-9.2** | -0.5 | **-6.9** | +3.1 | **-4.2** |
| **Upper-Mid** 500–700 Hz (N=197) | Real | +0.0 | -6.3 | -15.5 | -24.2 | -33.0 | -42.6 | -46.9 | -54.9 |
| | PMS | +0.0 | -9.5 | -17.1 | **-30.4** | -32.4 | **-46.0** | -46.2 | **-58.8** |
| | **Diff** | 0.0 | **-3.2** | -1.7 | **-6.2** | +0.6 | **-3.4** | +0.7 | **-3.9** |
| **High** 700–1100 Hz (N=539) | Real | +0.0 | -11.0 | -22.0 | -32.8 | -44.7 | -52.0 | -54.7 | -59.3 |
| | PMS | +0.0 | -13.7 | -21.6 | -34.3 | -44.6 | -54.6 | -59.3 | **-66.9** |
| | **Diff** | 0.0 | **-2.7** | +0.4 | -1.5 | +0.1 | -2.6 | -4.7 | **-7.6** |

**Diagnosis:** In every register, odd harmonics (`H1, H3, H5, H7`) match Real within ~1–2 dB, while **even harmonics (`H2, H4, H6, H8`) suffer a -3 to -9.2 dB notch** (so `H4 < H5` and `H6 < H7` in Mid register!). In [`src/trumpet.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L3719-L3731), the smooth $C^\infty$ asymmetric flare nonlinearity (`rad -= beta * scale * (u^2 - rad_x2_dc)`) that generates warm brass even harmonics is gated to `matches!(self.kind, BrassKind::BbTrumpet | BrassKind::CTrumpet)` — **accidentally excluding `BrassKind::BbFlugelhorn` (and `EbFlugelhorn`)**! Compounded by `X_COLL = 7.5` (vs `11.95` on trumpet) and `X_MP_F = 640 Hz` (which boosts `H1` on `Bb4–E5` right at `466–659 Hz`), the flugelhorn collapses into an odd-dominant, `H1`-heavy **plastic recorder/flute** spectrum.

---

### 1.1 Window 1: `t = 4 s` (`[2.50..5.50 s]`) — *"sounds like a plastic flute"*
- **Events:** Sustained `Bb4` (`midi=70`, `469 Hz`) → legato `4.3190 s ON midi=72 vel=110` (`C5`, `524 Hz`), `4.3390 s OFF midi=70`. `CC11` smooth (`40..127`, mean `98.6`). `PB` has a `-176 c` reset across the `4.319 s` legato boundary (`12495 → 5286`) then `+87 c` (`4.344 s`).
- **Controls at `t = 4.0 s`:** `brassiness = 0.843` (mean `0.583`, max `0.944`), `breath_noise = 0.480`, `formant = 0.232`, `lip_tension = 0.172`, `mouthpiece_depth = 0.322`.
- **Acoustics:** Pitch tracking is rock-solid (`|Δf0| <= 2 c`), zero clicks, `max_d2 = 0.00519` (clean). The break is **100% timbral**:
  - At `t = 4.00 s` (`Bb4 = 468 Hz`): Real `H2/H1 = -0.6 dB`, `H3/H1 = -3.5 dB`, `H4/H1 = -10.4 dB`, centroid `1286 Hz`; PMS `H2/H1 = -7.9 dB` (**-7.3 dB**), `H3/H1 = -12.8 dB` (**-9.3 dB**), `H4/H1 = -27.5 dB` (**-17.1 dB**), centroid `903 Hz` (**-383 Hz**).
  - Window median `H1..H8` diff: `H2 = -3.2 dB`, `H3 = -4.9 dB`, **`H4 = -11.9 dB`**, `H5 = -4.6 dB`, **`H6 = -9.1 dB`**, `H7 = +6.5 dB`.
  - Even with the optimizer pegging `brassiness = 0.843` and lowering `lip_tension = 0.172`, the engine physically cannot produce brass `H2/H3/H4` body on `Bb4–C5`.
- **Root Cause & Fix:** Add `BrassKind::BbFlugelhorn | BrassKind::EbFlugelhorn` to the asymmetric flare block at [`src/trumpet.rs:3719`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L3719) (`beta = 0.44..0.52`), raise `X_BB_FLUGEL` `X_COLL` from `7.5 → 9.5`, and enable a warm flugelhorn `phrase_eq` (`+1.8 dB @ 1150 Hz`, `+1.2 dB @ 1800 Hz`, Q=0.8) at [`src/trumpet.rs:3921`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L3921).

### 1.2 Window 2: `t = 19 s` (`[17.50..20.50 s]`) — *"revealing glitch"*
- **Events:** Fast descending/ascending legato turn: `17.968 ON 72` → **`18.9380 ON 67 vel=112`**, `18.9580 OFF 72`, **`19.0180 ON 69 vel=109`**, `19.0380 OFF 67` → `19.968 ON 70` → `20.019 ON 72`.
- **Micro-zoom (`18.85–19.05 s`):**
  - `18.89–18.93 s`: `CC11` plunges `127 → 64 → 0 → 106 → 127` in 40 ms while `PB` whips **`-13 c → -143 c → -185 c → -125 c → +25 c`** and `lip_tension` pegs at **`0.94`** (ceiling) while `formant` hits `0.00`.
  - At `18.93 s`: Real is already at `G4` (`385.4 Hz`), while PMS lags at **`483.4 Hz` (`+392 cents` sharp!)**; at `18.95 s` PMS is `399.2 vs 390.4 Hz` (`+39 c`, `pHNR = 6.1 dB`), then overshoots `-25 c` at `18.97 s` (`385.9 vs 391.6 Hz`).
  - Zero CHIMERAX clicks, `max_d2 = 0.00655` (clean) — the glitch is an **audible pitch-slur tear + CC11 dip-choke** on the 80 ms `C5 → G4 → A4` turn.
- **Root Cause & Fix:** (1) In [`duplicate_cc0_solo.py:1617–1650`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/duplicate_cc0_solo.py#L1617-L1650), clamp PB excursion to `±80 c` within `±30 ms` of legato note transitions so pre-transition YIN glide frames don't drag the previous note `-185 c` into `ON 67`. (2) Cap `lip_tension` trajectory guard at `[0.12, 0.78]` in `invert_virtuoso.py` (`_apply_physical_guards`) so lip stiffness never saturates to `0.94` during a 5-semitone downward leap.

### 1.3 Window 3: `t = 22 s` (`[20.50..23.50 s]`) — *"revealing glitch"*
Three distinct glitches occur in this window:
1. **Glitch A (`21.14–21.24 s`, grace-note turn `C5 → G4 → A4`):** `21.1880 ON 67` is only **40 ms** before `21.2280 ON 69`. `CC11` crashes `78 → 7 → 0 → 127 → 19 → 55`. At `21.18 s`, PMS stays stuck at `532.4 Hz` vs Real `376.5 Hz` (**+600 c**); at `21.20 s`, PMS is `438.5 vs 391.3 Hz` (**+197 c**) with **`pHNR = 3.9 dB`** (vs Real `9.9 dB`) — an audible squeak/choke.
2. **Glitch B (`22.66–22.74 s`, mid-sustain `A4` PB spike):** In the middle of a smooth sustained `A4` (`midi=69`, `444 Hz`), `PB` suddenly spikes **`+17 c → -4 c → +104 c → +65 c → +27 c → +11 c`** (`22.664 s: 8885 → 11956`, `22.674 s: 11956 → 8010`). `pF0` jumps to **`457.3 Hz` (+55 c sharp!)** for 40 ms! Why? Backing-track/room bleed dropped `rHNR` to `1.9–3.2 dB` (`22.70–22.74 s`), and the tracker's 3-frame median filter (`duplicate_cc0_solo.py:857`) let a 2-frame YIN outlier through!
3. **Glitch C (`23.18–23.24 s`, pre-`OFF` CC11=127 windup):** Right before `23.2050 s OFF midi=69`, `CC11` jumps **`0 → 18 → 71 → 127`** (`23.18–23.20 s`), causing a **`+7.1 dB` last-gasp honk** (`-27.1 vs -34.1 dB`, `pHNR = 12.6 dB`) immediately followed by a **`-15.4 dB` hard drop** (`-48.8 vs -33.4 dB`).
- **Root Cause & Fix:**
  - For **Glitch B**: In [`duplicate_cc0_solo.py:857`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/duplicate_cc0_solo.py#L857) / `smooth_note_bend`, reject/interpolate any bend frame where `min_cmndf > 0.22` or `|Δbend| > 35 c/10 ms` inside a sustained note (`> 60 ms` from note edges).
  - For **Glitch C**: In [`invert_virtuoso.py:1529`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/invert_virtuoso.py#L1529), mask `_build_cc11_candidate` updates by `in_note_5ms` AND apply a **monotonic release-taper guard** over the final `35 ms` before every detached `OFF` (forbid `dCC11 > 0` when `t_to_off <= 35 ms`).

### 1.4 Window 4: `t = 36 s` (`[34.50..37.50 s]`) — *"revealing"*
- **Events:** Wide 10-semitone downward leap `35.6980 ON 69` (from `79`), then wide 10-semitone upward leap **`36.3560 ON 79 vel=120`** → **`36.4190 ON 81 vel=118`** (`A5 = 880 Hz`).
- **Micro-zoom (`36.25–36.55 s`):**
  - At `35.70 s`: `pF0 = 0.0`, `pHNR = 0.5 dB` vs Real `7.7 dB`.
  - At `36.35–36.39 s`: `36.356 ON 79` fails to speak for ~40 ms: `36.35 s` `pF0 = 445.4` (still stuck on `A4`, **`pHNR = -2.2 dB`**, `-6.8 dB`), `36.37 s` **`-10.0 dB` RMS dropout** (`-21.9 vs -12.0 dB`, `pF0 = 758.4 vs 777.6 Hz`, `-43 c`), `36.39 s` `-7.8 dB`, while `PB` whips `+1 c → +58 c → -15 c → +82 c → +27 c` across `36.35–36.43 s`.
  - On the sustained high `A5` (`36.45–37.40 s`): PMS is too clean/sinusoidal (`pHNR = 15.0–15.7 dB` vs Real `7.5–13.5 dB`, median `H2 = -14.3 vs -10.8 dB`, `H4 = -35.0 vs -29.8 dB`).
- **Root Cause & Fix:** On wide upward brass leaps (`Δmidi >= 7`), `src/trumpet.rs` legato mode keeps the old bore wave and ramps lip frequency too gently, causing a 35–45 ms speech-initiation sag (`-10 dB`). Fix: (1) In `duplicate_cc0_solo.py`, classify upward brass leaps `>= 7 semitones` with a brief pre-dip (`CC11` dip > 10 dB, as at `36.31 s` where `CC11 = 5`) as **re-tongued / detached** (`off_ev = nxt_on_ev - 0.008`) instead of 20 ms overlapping legato; (2) in `src/trumpet.rs`, add a subtle upward-leap lip-kick boost when `Δmidi >= 7` + enable the even-harmonic flare nonlinearity.

### 1.5 Window 5: `t = 61 s` (1:01, `[59.50..62.50 s]`) — *"revealing"*
- **Events:** `60.0050 OFF 77` → **1.76 s phrase rest** → `61.7650 ON 72 vel=117` → `61.909 ON 73` → `61.978 ON 74` → `62.141 ON 77` → `62.368 ON 79`.
- **Micro-zoom (`59.90–60.15 s` & `61.70–62.35 s`):**
  - **`60.00 s` pre-`OFF` windup:** `CC11` jumps `11 → 62 → 127` (`59.985–59.990 s`) 15 ms before `60.005 OFF 77` → **`+12.3 dB` loud blip** (`-18.0 vs -30.3 dB`, `pHNR = 16.7 dB`).
  - **`60.05–61.74 s` dead-air silence cliff:** PMS drops to **`-45..-82.8 dB`** (`-18` to **`-36.3 dB` below Real** `-27..-46.9 dB`), with a metallic high-centroid (`5800–7078 Hz`) reverb residue at `-75 dB`.
  - **`61.76 s` premature re-entry burst:** Because `CC11` stayed pinned at `127` throughout the rest (`60.02–61.73 s`), `61.765 ON 72` explodes **`+17.0 dB` early** (`-29.5 vs -46.6 dB`).
  - **`62.18–62.32 s` (`F5 = 707 Hz`):** PMS is **`-5.3` to `-6.6 dB` too quiet** (`-18.1 vs -11.5 dB`) even at `CC11 = 127`, with massive upper-harmonic deficit (`H2 = -12.0 vs -4.3 dB`, `H3 = -17.0 vs -10.9 dB`, `H4 = -27.4 vs -18.5 dB`, `H5 = -40.8 vs -26.5 dB` — **-7.7 to -14.3 dB dark!**).
  - Also 1 minor `15 kHz` click at `62.0961 s` (`peak = -67.8 dB`, `crest = 19.2 dB`).
- **Root Cause & Fix:** (1) Mask `_build_cc11_candidate` by `in_note_5ms` + release taper (eliminates both the `60.00 s` `+12.3 dB` blip AND the `61.76 s` `+17.0 dB` rest-carryover burst!). (2) Add `BbFlugelhorn` to the `src/trumpet.rs:3719` even-harmonic flare + `phrase_eq` (restores `-7..-14 dB` harmonic body at `62.2 s`). (3) Check `reverb.rs` damping on `BbFlugelhorn` (`room = 0.55`, `room_size = 0.843`) so the tail stays warm (`centroid < 1800 Hz`, not `6500 Hz`) and decays naturally instead of cutting to `-82 dB`.

### 1.6 Window 6: `t = 76–78 s` (1:16–1:18, `[74.50..79.50 s]`) — *"revealing"*
- **Events:** Dense virtuosic jazz run: **54 note events** (`midi 83` down to `59`) and **126 PB jumps >= 20 c** (`PB` range `614..15770`), `CC11 <= 5` hit 29 times.
- **Acoustics:**
  - `75.80–75.95 s`: Real is in a brief rest (`-28..-31 dB`, `rHNR = -0.7..+2.4 dB`), while PMS sustains a clean synthetic `1047 Hz` tone (`pHNR = 12.4–13.3 dB`).
  - `76.70 s` (`76.685 OFF 81` → `76.715 ON 77`): PMS drops `-4.5 dB` (`-29.3 vs -24.8 dB`), pitch lags **`+260 c`** (`875.5 vs 753.3 Hz`), `pHNR = 1.9 dB`.
  - `77.90–78.00 s`: `H2 = -11.6..-17.3 dB` vs Real `-1.2..-3.3 dB` (**-16 dB**), `H4 = -29.6..-44.0 dB` vs Real `-16.1..-16.6 dB` (**-27 dB**!).
  - `78.80 s` (`78.775 OFF 65` → `78.806 ON 62`): **`-9.2 dB` dropout** (`-35.2 vs -26.0 dB`, `pF0 = 0.0`, `pHNR = -1.1 dB`).
  - `79.4509 s`: **CHIMERAX 6.8 kHz onset click** (`peak = -44.6 dB`, `flank = -73.5 dB`, **`crest = +28.9 dB`**) right on `79.428 ON 59 / 79.448 OFF 60`.
- **Root Cause & Fix:** Rapid 16th-note runs expose (1) PB whip on short notes (`< 120 ms`) — clamp PB slew and limit PB to `±45 c` on notes shorter than `120 ms`; (2) `79.4509 s` `6.8 kHz` onset click (`+28.9 dB` crest) from `valve_noise` / `tongue` step transient on `ON 59 / OFF 60` overlap — verify `valve_noise` / `atk_proj` envelope smoothing in `src/trumpet.rs:3885,3982`; (3) even-harmonic flare fix for `77.9 s` brassiness.

### 1.7 Window 7: `t = 91 s` (1:31, `[89.50..92.50 s]`) — *"revealing"*
- **Events:** `90.6550 OFF 74` → **`90.7740 ON midi=58 vel=100`** (`Bb3 = 233 Hz`, held **504 ms**!) → `91.2780 ON 69` (`+11 semitones!`), `91.2980 OFF 58` → rapid `A4/Bb4` trill (`91.638–92.409 s`).
- **Micro-zoom (`90.55–91.35 s`):**
  - **`90.65 s` pre-`OFF` windup:** `CC11` jumps `0 → 31 → 88 → 126` right before `90.655 OFF 74` → **`+6.4 dB` blip** (`-28.6 vs -35.0 dB`), followed by `-15.5 dB` cliff at `90.75 s`.
  - **`90.774–91.278 s` PHANTOM LOW `Bb3` HONK:** Real has `rRMS = -24.8 → -34.2 dB` and **`rHNR = 4.9 → -0.7 dB`** (low-frequency room/bass accompaniment bleed during a flugelhorn rest, `rF0` jumping between `80 Hz` and `235–259 Hz`, `rH2/1 = -17..-24 dB`). Yet `duplicate_cc0_solo.py` triggered **`ON midi=58 vel=100`** for **504 ms**, synthesizing a prominent low `Bb3` flugelhorn honk (`pHNR = 7.4–8.0 dB`, `H2/H1 = +3.7 dB`) with a `+107 c` PB snap into `91.278 ON 69`!
  - **`91.65–92.15 s` (`Bb4 = 470 Hz`):** Same even-harmonic flute collapse (`H4 = -35.7..-37.7 dB` vs Real `-15.6..-22.1 dB`, centroid `800 vs 1100 Hz`).
- **Root Cause & Fix:** In [`duplicate_cc0_solo.py:938–957`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/duplicate_cc0_solo.py#L938-L957), strengthen the note-level tonal gate for brass/winds: reject candidate notes whose median RMS is `> 16 dB` below `peak_rms_db` **AND** whose median autocorrelation HNR `< 5.5 dB` (or `med_hc < 0.48`), especially when leaping `> 10 semitones` below the surrounding phrase register.

---

## Part 2: Alto Sax (`alto_sax_iowa_a4`) — `t = 0.00–0.65 s` Pre-Phonation Breath Forensics

### 2.1 Frame-by-Frame Acoustic Anatomy (`Real` vs `PMS`, 10 ms hop / 20 ms window, RMS-matched `-18 dBFS`)

In `out/pms_demos/alto_sax_iowa_a4/performance.events`, the **only** note event is **`0.6080 s on 69 119`** (`A4 = 440 Hz`). Consequently, PMS outputs **literal digital silence (`-240.0 dB`, exact `0.0` samples)** from `t = 0.00 s` through `t = 0.58 s` — completely missing **440 ms** of rich, audible pre-phonation saxophonist breath!

| Time Phase | Real RMS (dB) | PMS RMS (dB) | Real Centroid (Hz) | Real Flatness | Real `80–300` | Real `300–1k` | Real `1k–3k` | Real `3k–8k` | Real `8k–16k` | Real `f0` / `cmndf` | Physical Mechanism in Real Recording |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- | :--- |
| **`0.00–0.14 s`** | `-95.4` | `-240.0` | `10500` | `0.50` | `-113` | `-109` | `-103` | `-102` | `-100` | unvoiced (`0.84`) | Anechoic studio noise floor. |
| **`0.15–0.21 s`** | **`-61.9 → -51.5`** | `-240.0` | `3464 → 1550` | `0.04–0.10` | **`-71.5..-81.0`** | `-77.5..-86.2` | `-83.7..-86.2` | `-88.4..-92.2` | `-91.7..-88.4` | unvoiced (`0.97–2.1`) | **Embouchure seating + key-pad/body thump + inhalation onset** (peaks at `61.5, 146.5, 228.5, 319.3 Hz`). |
| **`0.22–0.24 s`** | **`-52.3 → -58.2`** | `-240.0` | **`2833 → 4942`** | **`0.155 → 0.403`** | `-76.1..-82.2` | `-82.8..-84.3` | `-81.9..-87.3` | **`-76.7`** | **`-77.4`** | unvoiced (`0.87`) | **Reed-wetting / mouth-seal & air-intake burst** (`3–16 kHz` jumps `+15 dB`, flatness spikes to `0.403`). |
| **`0.25–0.41 s`** | `-51.4 → -66.3` | `-240.0` | `1507–4662` | `0.03–0.17` | **`-67.1..-86.8`** | `-74.4..-96.0` | `-79.0..-96.5` | `-82.7..-94.6` | `-86.5..-93.8` | unvoiced (`1.2–2.2`) | **Low-frequency breath support & bore air movement** (`0.27 s` thump `-67.1 dB` in `80–300 Hz`; peaks at `67, 185, 284, 562 Hz`). |
| **`0.42–0.58 s`** | **`-59.5 → -55.1`** | `-240.0` | **`1817 → 4665`** | **`0.04 → 0.19`** | `-85.3 → -72.3` | **`-80.8 → -61.4`** | **`-85.9 → -59.5`** | **`-91.7 → -65.5`** | **`-92.3 → -72.2`** | sub-osc (`0.66–0.98`) | **Sub-threshold blowing through conical bore!** `1–3 kHz` climbs **`+26.4 dB`**, `3–8 kHz` climbs **`+26.2 dB`**, shaped by A4 bore modes (`457, 700, 952, 2446, 2783, 2938 Hz`). |
| **`0.59 s`** | **`-53.3`** | `-94.4` | `4072` | `0.071` | `-69.0` | `-56.1` | `-60.4` | `-63.9` | `-72.3` | `426 Hz` (`0.46`) | **Pre-lock reed flutter** (10 ms before PMS `on 69`). |
| **`0.60 s`** | **`-49.2`** | `-54.8` | `3589` | `0.037` | `-66.7` | **`-51.0 vs -61.3`** | **`-58.3 vs -74.0`** | **`-64.7 vs -79.8`** | **`-71.7 vs -85.1`** | `222.5` (`0.22`) | **Reed ignition** (`PMS` is `-10 to -16 dB` missing across `300 Hz–16 kHz`!). |
| **`0.61–0.63 s`** | `-44.0 → -31.0` | `-40.5 → -29.5` | `2852 → 1497` | `0.008 → 0.001` | `-63.4 → -56.3` | `-45.3 → -32.3` | `-57.7 → -56.8` | `-65.5 → -64.9` | `-72.5 → -71.1` | `436 → 442 Hz` (`0.04`) | **Full A4 phonation lock** (PMS matches Real within ~1.5 dB once locked). |

### 2.2 Exact Code Root Cause
1. **Tracker (`tools/bench/duplicate_cc0_solo.py:836–843`):** `breath_reject` explicitly marks unvoiced breath frames (`0.15–0.58 s`) as unvoiced, so `on 69 119` is emitted at `0.6080 s`.
2. **Envelope Inverter (`performance.events:738–809`):** `stage2_cc11_inversion` actually **detected** the `0.15–0.58 s` breath energy and emitted `cc 11 9 → 127` (`0.153–0.188 s`) and `cc 11 22 → 127` (`0.543–0.568 s`) **before** `0.6080 s on 69 119`!
3. **Synth Gate (`src/reed.rs:3136–3143` & `2793–2795`):**
   - At [`src/reed.rs:3136–3143`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L3136-L3143), when `!self.active && self.energy < 1e-6 && nn_live < 1e-6 && self.rest_air_env < 1e-5`, `ReedVoice::sample()` early-returns **`(0.0, 0.0)`**, discarding **100%** of pre-`note_on` `CC11` breath pressure!
   - At [`src/reed.rs:2793–2795`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L2793-L2795), `self.non_note.trigger_breath_intake(self.nn_rest_sec, vel_clamped)` only fires **at `note_on`** (too late!) and only if `nn_rest_sec >= 0.120` (after a prior note).

### 2.3 Actionable Physical Synthesis & Tracker Fix (Test-Safe)

1. **`src/reed.rs` — Sub-Threshold Pre-Phonation Bore Air Path (zero regression when `CC11 == 0`):**
   - Add a **pre-phonation breath-rush branch** when `!self.active` and `p.expression > 0.03` (or `CC11 >= 4`) and `p.breath_noise > 0.0`:
     - **Default-safe guard:** In unit tests / MIDI notes where `CC11` is at default (`0.72`) before the first `note_on`, do **not** hiss indefinitely! Trigger pre-phonation air **only** when `expression` has transitioned upward from near-zero (`< 0.03`) or via a dedicated non-invasive `pre_breath` / `expression`-ramp detector (specifically: track `prev_expr_zero: bool` latched when `p.expression < 0.025`, so `0.0000 cc 11 1` arms the pre-phonation breath gate and subsequent `cc 11 > 3` before `note_on` excites the sub-threshold bore air!).
     - **Physical DSP (matches Real `0.15–0.58 s` exactly):**
       1. **Key/embouchure/body thump (`80–300 Hz`):** Soft low-passed pink-noise + damped 120 Hz impulse when pre-breath first crosses `expr > 0.04` (reproduces the `0.15–0.28 s` `-71 dB` low-band thump).
       2. **Mouthpiece/reed-slit turbulence (`1–8 kHz`):** Pink noise shaped by a 2-pole BPF (`fc = 1800 + 2200 * expr`, `Q = 1.1`, scaled by `expr^1.4 * breath_noise`), producing the `+26 dB` rise in `1–3 kHz` and `3–8 kHz` (`-86 → -59.5 dB` and `-92 → -65.5 dB`).
       3. **Conical bore passive air resonance (`440, 880, 1320, 2450 Hz`):** Feed a small fraction (`0.08 * expr`) of the turbulence into the passive `alto_iowa_res` / bore cavity filter (without reed self-oscillation) so the pre-phonation air carries the unmistakable hollow conical-sax formant coloration (`952, 2446, 2783 Hz`) right into the `0.59–0.61 s` reed ignition!
     - **Zero-regression guarantee:** Standard clips that never send `cc 11 1` (low-floor arming) keep `pre_breath_armed == false` and output bit-identical `0.0` silence before `note_on`.

2. **`tools/bench/duplicate_cc0_solo.py` — Capture Pre-Phonation Breath Envelope Before First Note:**
   - Currently `extract_performance()` computes `cc11` from the full `rms_dbfs` curve (so `0.15–0.58 s` already has `cc11` activity!), and `performance.events` already starts with `0.0000 cc 11 1`.
   - For woodwinds (`family == "reeds"` or `"flutes"`), when `first_note_t >= 0.15 s` and pre-note RMS in `[0.05, first_note_t - 0.02]` exceeds `floor_db + 15 dB` (here `-51.4 dB` vs `-95.4 dB` = **`+44 dB` above floor!**), preserve the pre-note `CC11` contour (mapped cleanly to `[4..55]` proportional to `-65..-45 dB` so `invert_virtuoso.py` can polish its exact `-51..-62 dB` level without slamming to `127`) and emit `set breath_noise` slightly elevated (`+0.15`) during `[breath_start, first_note_t]`, returning to the note's trajectory at `first_note_t`.

---

## Priority Implementation Order for Wave 7

1. **P0 — `src/trumpet.rs:3719` (`BbFlugelhorn` even-harmonic flare + `X_COLL` + `phrase_eq`):** Instantly eliminates the "plastic flute" `H2/H4/H6` hollowness at `t = 4 s`, `36 s`, `61 s`, `77.9 s`, `91.7 s`.
2. **P0 — `tools/bench/invert_virtuoso.py:1529` (`in_note_5ms` mask + 35 ms pre-`OFF` monotonic release taper):** Instantly eliminates the `+6.4` to `+12.3 dB` pre-`OFF` CC11=127 honk spikes at `23.20 s`, `60.00 s`, `90.65 s` AND the `+17.0 dB` rest-carryover burst at `61.76 s`.
3. **P0 — `src/reed.rs:3136` + `tools/bench/duplicate_cc0_solo.py` (pre-phonation sub-threshold bore breath path):** Restores the missing `0.15–0.58 s` Alto Sax breath & reed-ignition air column with zero regression on existing tests.
4. **P1 — `tools/bench/duplicate_cc0_solo.py:857,938,1617` (PB outlier/transition clamp + low-HNR phantom-note gate + wide-leap re-tonguing):** Eliminates the `19 s` & `22 s` PB glitches, `36 s` `-10 dB` leap dropout, `76–78 s` rapid-run pitch lags, and `91 s` 504 ms phantom `Bb3` honk.
5. **P2 — `src/trumpet.rs:3885,3982` (`6.8 kHz` onset click audit at `79.4509 s`) & reverb tail warmth at `60–61.7 s`.**
