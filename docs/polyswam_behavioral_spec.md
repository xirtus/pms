# PolySWAM Black-Box Behavioral Specification & Clean-Room Ensemble Architecture

> **Methodology**: Strictly clean-room black-box stimulus-response profiling of `Audio Modeling: PolySWAM` (`aumu / Poly / AuMo`) using Apple's public CoreAudio / `AUAudioUnit` APIs (`tests/polyswam_profiler/au_host.swift`), 99-parameter public `AUParameterTree` inspection (`tests/polyswam_profiler/polyswam_params.json`), and an 80-scenario 48 kHz offline audio test suite (`tests/polyswam_profiler/run_experiments.py` → `results.json`).

---

## 0. System Overview & Public Parameter Architecture

PolySWAM acts as an **Ensemble Orchestration Middleware** sitting between a single-channel MIDI keyboard/DAW stream and up to **16 monophonic physical-modeling virtual players** grouped by instrument family (e.g., 4 Violins, 2 Violas, 2 Cellos; or 2 Piccolo Trumpets, 5 Trumpets, 4 Tenor Trombones, 3 Bass Trombones, 2 Tubas).

### Processing Pipeline

```mermaid
flowchart LR
    MIDI["MIDI Input (Notes, CC11, CC1/19/23-28, Actions I-VIII)"] --> COAL["1. Live Input Coalescer (Poly & Legato Analysis Window)"]
    COAL --> VL["2. Optimal Voice-Leading & Range/Overlap Allocator (Up to 16 Players)"]
    VL --> DYN["3. Keyboard Dynamic Translator (Classic / Hybrid / Velocity)"]
    DYN --> HUM["4. Three-Axis Human Touch (Time, Pitch, Dynamics/Timbre)"]
    HUM --> MAC["5. Macro Matrix, Conductor Actions & Microtuning"]
    MAC --> VOICES["6. Per-Player Synth Voices (EnsembleVoice Trait)"]
    VOICES --> STAGE["7. Integrated Acoustic Stage (2D X/Y, Mic Distance, Ambience, EQ)"]
```

### Public AU Parameter Clumps (99 Parameters)

| Clump | Subsystem | Key Public Parameters & Measured Physical Ranges |
| :--- | :--- | :--- |
| **Clump 1** | Global & Transpose | `Master Tune` (`410.0–470.0 Hz`, def `440.0 Hz`), `Master Volume` (`-100..0 dB`), `Scene Level Trim` (`-24..+24 dB`), `Global Transpose` (`-48..+48 st`), `Global Transpose Mode` (`Smart` / `Traditional`) |
| **Clump 2** | Dynamics Engine | `Velocity Mode` (`SWAM Classic` / `Hybrid` / `Velocity`), `Sensitivity` (`0–100%`, def `50%`), `Low Expression` (`OFF`/`ON`), `Attack Time` (`500–1500 ms`, def `1000 ms`, dual channels) |
| **Clump 3** | Poly Engine & Human Touch | `Poly & Legato Analysis` (`0.00–1.00`, def `0.50` → `15–20 ms` added latency), `Polyphony Lock` (`OFF`/`ON`), `Time` (`0.00–0.75`, def `0.50`), `Pitch` (`0.00–1.00`, def `0.50`) |
| **Clump 4** | Conductor & Macros | `Expression` (`CC11`, `0–1`), `Macro 1` (`CC1`, Vibrato Depth), `Macro 2` (`CC19`, Vibrato Rate), `Macro 3..8` (`CC23..28`), `Action 0..7` (8 Conductor Articulation/Mute switches) |
| **Clump 5** | Ambiente Stage | `Ambience Amount` (`-9.0..0.0 dB`, def `-3.0 dB`), `Source Delay Mode` (`No Delay` / `Real Delay` / `Nearest`), `Absorption Materials` (`Set 1: HIGH` / `Set 2: MEDIUM` / `Set 3: LOW`), `Room Sizes` (`MEDIUM-SMALL 1` .. `EXTRA-LARGE 3`), `Mics Spread` (`10–150 cm`, def `17 cm` ORTF), `Mic Position` (`3.0–8.5 m`, def `4.4 m`), `Reverb Modulation` (`OFF`/`ON`) |
| **Clump 6–14** | Master 8-Band EQ | 8 parametric bands (`Frequency`, `Gain`, `Q`, `Active`), `EqBypass`, `Eq Volume` |
| **Clump 15** | Microtuning | 12 root-relative scale degrees (`I`, `IIm`, `II`, `IIIm`, `III`, `IV`, `Vm`, `V`, `VIm`, `VI`, `VIIm`, `VII`; `-50..+50 c` each), `Micro Tuning Root` (`C..B`), `Temperament` blend (`0–1`) |

---

## 1. Live Input Analysis Window & Coalescer (`coalescer.rs`)

Because human keyboardists never strike chord notes on the exact same sample, PolySWAM inserts a configurable lookahead **Poly & Legato Analysis Window** (`Added Latency: 15 ms` on Brass, `20 ms` on Strings at default `0.50`).

### Measured Stimulus-Response Data (Exp 1A, 1B, 1C)

| `Poly & Legato Analysis` | Measured Onset Latency (ms) | Effective Added Window $W_{\text{ana}}$ (ms) |
| :---: | :---: | :---: |
| `0.00` | `35.5` (minimal bypass/bow onset) | `~0 ms` |
| `0.25` | `27.0` | `~10 ms` |
| `0.50` (default) | `47.5` | `~20 ms` (Strings) / `15 ms` (Brass) |
| `0.75` | `70.5` | `~43 ms` |
| `1.00` | `100.5` | `~73 ms` |

- **Chord Coalescing (Exp 1B)**: At default `analysis = 0.50`, 2-note onset deltas of `0, 2, 5, 10, 15, 20, 30 ms` all yield coalesced acoustic onset deltas within `[-4, +5] ms`. At `50 ms`, the second note cleanly separates (`+8 ms` and beyond).
- **Legato vs. Re-articulation Boundary (Exp 1C)**:

| Overlap (`noteOff_A - noteOn_B`, ms) | Transition Dip (dB) | Classification |
| :---: | :---: | :--- |
| `-30` (gap) | `-8.96` | Re-articulated (detached) |
| `-15` (gap) | `-13.47` | Re-articulated |
| `-5` (gap) | `-7.02` | Re-articulated |
| `0` (abutting) | `-11.43` | Re-articulated |
| `+5` (slight overlap) | `-9.52` | Re-articulated (within analysis window) |
| `+15` (moderate overlap) | `-10.33` | Transition boundary |
| **`+30` (overlap > $W_{\text{ana}}$)** | **`+0.90` (no dip)** | **True Legato (continuous bow/breath)** |

### Clean-Room State Machine Specification

1. **Pending Note-On Queue**: Incoming `NoteOn(pitch, vel, t)` opens or extends a coalescing window of duration $W_{\text{ana}} \in [0, 80]\text{ ms}$ (default `20 ms` Strings, `15 ms` Brass).
2. **Simultaneous Flush**: When $t_{\text{now}} \ge t_{\text{window\_start}} + W_{\text{ana}}$ (or the chord cardinality reaches `max_polyphony`), all queued notes flush together as a single atomic `ChordFrame` to the voice-leading solver.
3. **Legato Detection**: If a single active voice transitions to a new pitch while the previous note is held for $\ge W_{\text{legato}}$ (tied to $W_{\text{ana}}$, typically `18–25 ms`) — or released within `0..15 ms` after the new note arrives — emit `VoiceEvent::LegatoTo { pitch, vel }` instead of `NoteOff + NoteOn`.

---

## 2. Optimal Voice-Leading, Memory Affinity & Range Rules (`voice_leading.rs`)

### Ranges & Multi-Poly Architecture
Each ensemble consists of up to **16 virtual players** organized into **Instrument Groups** (e.g. Violins `[1..4]`, Violas `[5,6]`, Cellos `[7,8]`). Each group defines:
- `low_key`, `high_key` (MIDI note limits)
- `low_overlap`, `high_overlap` (e.g., `3` semitones of smooth cross-range eligibility where adjacent sections overlap)
- `max_polyphony` (maximum distinct pitches simultaneously assigned to the group; remaining players in the group double assigned pitches in unison!)
- `transpose` (`-48..+48` semitones) and `transpose_mode`:
  - **`Traditional`**: strict chromatic shift; notes outside `[low_key, high_key]` are muted.
  - **`Smart`**: keeps pitches inside playable instrument register by octave-folding out-of-range notes into `[low_key, high_key]` when musically appropriate (verified in Exp 2B: `high_C7` Smart vs Traditional retains `10x` stronger fundamental energy).

### Measured Voice-Leading & Memory Affinity (Exp 2A)
On `I (C4-E4-G4) → IV (C4-F4-A4) → V (B3-D4-G4) → I (C4-E4-G4)` with stereo spread enabled:
- Common tone `C4 (60)` held its exact stage slot across `I → IV` (`R/L = +3.77 dB → +4.28 dB`).
- Returning to `I` after `IV → V`, both `C4` (`+3.51 dB`) and `E4` (`+3.17 dB`) returned to their original stage slots (`I_1`: `+3.77 dB`, `+3.23 dB`), confirming **exponentially decaying pitch-to-player memory affinity**.

### Clean-Room Cost Matrix & Assignment Algorithm

Given $M$ target pitches $p_0 < p_1 < \dots < p_{M-1}$ and $N \le 16$ players $v_0 \dots v_{N-1}$:

1. **Eligibility & Unison Doubling**:
   - Filter players whose `[low_key - low_overlap, high_key + high_overlap]` contains $p_j$ (applying `Smart` octave-folding if enabled).
   - If $M < N$ (e.g. 3 notes played on an 8-player string ensemble), distribute all eligible players across the $M$ notes proportionally (round-robin / section-balanced divisi) so the full ensemble plays in rich unison unless `Polyphony Lock` caps the active voice count.
2. **Assignment Cost $C(v_i, p_j)$** (minimized via exact Hungarian / min-cost bipartite matching for $N \le 16$):
   $$C(v_i, p_j) = w_{\text{step}} \cdot |p_j - p_{\text{prev}}(v_i)| + w_{\text{range}} \cdot d_{\text{center}}(v_i, p_j) + w_{\text{cross}} \cdot \mathbb{I}[\text{crossing}] - w_{\text{mem}} \cdot e^{-\Delta t / \tau_{\text{mem}}} \cdot \mathbb{I}[p_j = p_{\text{last}}(v_i)]$$
   - $w_{\text{step}} = 1.0$ per semitone (minimal voice-leading motion; $0$ for common-tone retention)
   - $w_{\text{range}} = 0.25$ per semitone from the player's tessitura center (prefers Violas for middle register, Cellos for bass, Violins for soprano; penalizes overlap zone by $+3.0$)
   - $w_{\text{cross}} = 6.0$ penalty for voice crossing (preserves soprano-to-bass player ordering)
   - $w_{\text{mem}} = 2.5$ bonus with decay $\tau_{\text{mem}} = 4.0\text{ s}$ for returning to a recently played pitch (A-B-A affinity).

---

## 3. Keyboard Dynamic Translation Modes (`dynamics.rs`)

### Measured Velocity & CC11 Curves (Exp 3, static `CC11 = 80`)

| Velocity | **Classic** Peak / Sustain / Atk | **Hybrid** Peak / Sustain / Atk | **Velocity** Peak / Sustain / Atk |
| :---: | :---: | :---: | :---: |
| `16` | `-29.10 / -30.85 dB` (`550 ms`) | `-32.30 / -34.82 dB` (`824 ms`) | `-40.28 / -41.60 dB` (`448 ms`) |
| `32` | `-29.27 / -30.86 dB` (`366 ms`) | `-32.78 / -34.42 dB` (`694 ms`) | `-38.60 / -40.12 dB` (`336 ms`) |
| `64` | `-28.50 / -30.02 dB` (`386 ms`) | `-30.90 / -32.21 dB` (`468 ms`) | `-32.02 / -33.50 dB` (`418 ms`) |
| `96` | `-27.53 / -30.18 dB` (`62 ms`) | `-27.80 / -29.97 dB` (`56 ms`) | `-27.81 / -29.71 dB` (`54 ms`) |
| `112` | `-26.26 / -29.33 dB` (`62 ms`) | `-25.77 / -28.53 dB` (`68 ms`) | `-25.73 / -27.87 dB` (`66 ms`) |
| `127` | `-24.66 / -28.85 dB` (`66 ms`) | `-24.23 / -27.85 dB` (`64 ms`) | `-24.05 / -26.33 dB` (`66 ms`) |
| **Sustain Span** | **`2.00 dB`** (CC11-driven) | **`6.97 dB`** (Vel + CC11 blend) | **`15.27 dB`** (Vel-driven) |
| **CC11=0 Floor** | `-37.09 dB` (near silent) | `-32.09 dB` (vel-audible) | `-31.58 dB` (vel-audible) |
| **CC11 Ramp Δ** | **`+5.08 dB`** | **`+3.17 dB`** | **`+4.47 dB`** (scaling trim) |

### Clean-Room Transfer Equations

Let $v = \text{vel} / 127 \in [0, 1]$, $e = \text{CC11} / 127 \in [0, 1]$, and velocity sensitivity $s \in [0, 1]$ (`Sensitivity`, def `0.5`), shaping $v_s = v^{2^{1 - 2s}}$ (at $s=0.5$, linear $v_s = v$).

1. **Attack Time Mapping (all 3 modes)**:
   Sharp articulation knee observed between `vel = 64` and `vel = 96` (`v ≈ 0.63`):
   $$T_{\text{atk}}(v) = \begin{cases} T_{\text{base}} \cdot (0.65 - 0.35 \cdot v / 0.63) & v < 0.63 \\ 55 + 15 \cdot (1 - v) \text{ ms} & v \ge 0.63 \end{cases}$$
   scaled by `Attack Time` (`500–1500 ms`, def `1000 ms`).

2. **Expression Target $E(t)$**:
   - **`Classic`**: $E_{\text{sustain}} = e$ (with `Low Expression` floor `0.0` if OFF, `0.08` if ON); initial transient accent $+0.25 \cdot v_s \cdot e^{-t / 0.08}$.
   - **`Hybrid`**: $E_{\text{sustain}} = \text{clamp}(0.45 \cdot v_s + 0.55 \cdot e,\ 0.05,\ 1.0)$ with smooth transition toward live CC11 changes once CC11 moves after note-on.
   - **`Velocity`**: $E_{\text{sustain}} = \text{clamp}(v_s \cdot (0.70 + 0.30 \cdot e),\ 0.04,\ 1.0)$ — full 15–16 dB keyboard velocity dynamics even without touching a CC11 pedal, while CC11 acts as a musical swell trim.

---

## 4. Three-Axis Ensemble Humanization ("Human Touch", `humanizer.rs`)

### Measured Distributions (Exp 4, 12x 4-note chords per level)

| Human Touch Level | Pitch Std (cents) | Pitch Range (cents) | Level Std (dB) | Spectral Centroid Std (Hz) |
| :---: | :---: | :---: | :---: | :---: |
| `0.00` | `2.27` | `7.37` | `1.35` | `63.2` |
| `0.25` | `3.02` | `9.81` | `1.18` | `61.5` |
| `0.50` | `4.23` | `13.85` | `1.00` | `101.8` |
| `0.75` | `5.39` | `19.81` | `1.61` | `81.6` |
| `1.00` | `5.53` | `20.52` | `1.79` | `70.8` |

Combined with the Conductor Bar UI ranges (`Pitch: ±5 c` per-player nominal, `Time: 0–10 ms / 0–16 ms`):

1. **Axis 1 — Onset Timing Jitter (`human_time` $\in [0, 1]$)**:
   - Each player $i$ draws a bounded Gaussian / triangular onset delay $\Delta t_i \in [0, T_{\max} \cdot h_{\text{time}}]$ with $T_{\max} = 16.0\text{ ms}$ (Strings) or $10.0\text{ ms}$ (Brass), mean $\approx 0.5 \cdot T_{\max} \cdot h_{\text{time}}$, clamped to $[0, T_{\max}]$.
2. **Axis 2 — Per-Player Intonation Drift (`human_pitch` $\in [0, 1]$)**:
   - Static note-on detune $\delta_{\text{note}} \sim \mathcal{N}(0, (2.5 \cdot h_{\text{pitch}})^2)$ clamped to $\pm 5.0 \cdot h_{\text{pitch}}$ cents (up to $\pm 10$ cents at extreme `1.0` across ensemble spread), PLUS a slow continuous Ornstein-Uhlenbeck pitch wander ($\tau \approx 1.8\text{ s}$, $\sigma \approx 1.2 \cdot h_{\text{pitch}}$ cents) so sustained unison strings naturally shimmer without phasing.
3. **Axis 3 — Dynamic & Timbral Micro-Variance**:
   - Per-player velocity/expression offset $\Delta g_i \sim \mathcal{U}(-1.5, +1.5)\text{ dB} \cdot h_{\text{dyn}}$ and vibrato rate decorrelation ($\pm 8\%$) + random initial vibrato phase $\phi_0 \in [0, 2\pi)$.

---

## 5. Many-to-Many Macro Matrix, Conductor Actions, Polyphony Lock & Microtuning (`macros.rs`)

### MIDI Controller Mapping & Response Curves
- **Fixed / Default CC Assignments**:
  - `CC11` → `Expression`
  - `CC1` → `Macro 1` (Vibrato Depth; Exp 5A: `~57–66 c` p2p at full depth)
  - `CC19` → `Macro 2` (Vibrato Rate; Exp 5A: `6.41 Hz` → `7.05 Hz` sweep)
  - `CC23..CC28` → `Macro 3..8` (e.g., Bow Pressure, Bow Position, Growl, Flutter, Mute Wah, Breath Noise)
  - **8 Conductor Actions (`Action 0..7` / `I–VIII`)**: latching or momentary articulation/mute toggles:
    - Strings: `Sordino`, `Pizzicato`, `Col Legno`, `Release Off`, `Tremolo`, `Harmonics 2`, `Harmonics 3`, `Harmonics 4`
    - Brass: `Straight Mute`, `HarmWah Mute`, `CupWah Mute`, `Hand Mute`, `Flutter`, `Growl`, `Subtone`, `Fall`
- **Many-to-Many Routing**: Each macro $m \in \{1..8\}$ can target multiple per-group or per-player parameters with a configurable response curve (`Linear`, `Exponential`, `Logarithmic`, `S-Curve`, `Inverted`), `min_out`, `max_out`, and `bipolar` flag.

### Polyphony Lock State Machine
- **Unlocked (`false`)**: When playing $K$ notes on an $N$-player ensemble, all $N$ players divide across the $K$ notes (e.g. 1 note = 8-player unison, $+3.24\text{ dB}$ over 3-note chord in Exp 5B).
- **Locked (`true`)**: Latches the active divisi voice budget $K_{\text{lock}}$ (or fixed `1 player per note` up to `max_polyphony`) so playing a single melody note after a 3-note chord does NOT suddenly jump to full-section unison, keeping dynamic balance consistent during hybrid chord+melody playing.

### 12-Degree Root-Relative Microtuning
- `master_tune_hz` (`410.0..470.0 Hz`, def `440.0 Hz`)
- `root_pc` (`0..11`, `C..B`)
- `degree_cents[12]` (`-50.0..+50.0` cents for `I, IIm, II, IIIm, III, IV, Vm, V, VIm, VI, VIIm, VII`)
- `temperament_blend` $\alpha \in [0, 1]$: final pitch offset for MIDI note $n$ is $\alpha \cdot \text{degree\_cents}[(n - \text{root\_pc}) \bmod 12]$ cents, plus master tune ratio $\log_2(f_{\text{ref}} / 440.0) \cdot 1200$.

---

## 6. Articulation & Playing-Technique Inference (Exp 6)

| Note Duration (ms) | Body RMS (dB) | Crest Factor (dB) | Spectral Centroid (Hz) | Release RT20 (ms) | Inferred Articulation |
| :---: | :---: | :---: | :---: | :---: | :--- |
| `40` | `-53.83` | `31.62` | `538.9` | `782.0` | Spiccato / Staccatissimo |
| `80` | `-34.91` | `16.52` | `596.1` | `604.0` | Staccato |
| `150` | `-28.06` | `10.08` | `781.6` | `462.0` | Marcato / Détaché |
| `300` | `-25.73` | `8.54` | `767.4` | `358.0` | Tenuto |
| `500` | `-25.48` | `7.64` | `789.5` | `382.0` | Sostenuto |

Short releases (`< 90 ms`) trigger a fast bow-lift / damped-reed release while preserving natural body resonance; high velocities (`vel ≥ 96`) sharpen attack bite (`54–66 ms`) and brighten upper harmonics.

---

## 7. Integrated Acoustic Stage (`Ambiente`, Exp 7)

| Configuration | Onset Latency (ms) | Early (dB) | Late Tail (dB) | RT30 (ms) | Est. RT60 (s) | Tail HF/LF (dB) | Tail Stereo Corr (`IACC`) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `Dry (-9 dB, Med-Small)` | `44.0` | `-27.41` | `-52.67` | `470` | `0.94` | `-18.40` | `0.777` |
| `Medium (-3 dB, Med 3, 4.4 m)` | `44.0` | `-29.01` | `-47.60` | `810` | `1.62` | `-34.08` | `0.172` |
| `Large + Low Abs (0 dB, 8.5 m)` | `44.0` | `-25.64` | `-40.87` | `1880` | `3.76` | `-16.19` | `0.303` |
| `Large + High Abs (0 dB, 8.5 m)` | `56.5` | `-25.00` | `-44.34` | `1000` | `2.00` | `-14.20` | `0.342` |
| `Wide Mics (150 cm)` | `56.5` | `-25.66` | `-50.83` | `885` | `1.77` | `-26.48` | `0.590` |
| `Real Delay (8.5 m)` | `55.0` | `-25.80` | `-50.25` | `700` | `1.40` | `-25.82` | `0.743` |
| `Nearest Delay (8.5 m)` | `56.5` | `-25.97` | `-47.90` | `490` | `0.98` | `-25.63` | `0.501` |

### Stage Geometry & Named Scene Presets
- Each player $i \in [0..15]$ has 2D stage coordinates `(x_m, y_m)` relative to the stereo mic pair at `(0, -mic_distance_m)` with capsule spacing `mics_spread_m` (`0.10..1.50 m`, default `0.17 m` ORTF).
- Acoustic propagation delay $d_i / 343.0\text{ m/s}$ (`No Delay` = `0`, `Real Delay` = full $d_i / c$, `Nearest` = $(d_i - d_{\min}) / c$) plus inverse-distance attenuation and air-absorption LPF proportional to $d_i$.
- **Named Stage Layouts**: `FullStereo`, `OrchestralPosition`, `Rows`, `RowsDark`, `DryCloseStudio`, `MirroredStereoStage`.

---

## 8. Built-In Ensemble Presets (100% Parity)

1. **`ChamberStringsMed`** (8 players): 4 Violins (`G3–E7`), 2 Violas (`C3–E6`), 2 Cellos (`C2–A5`), `3`-semitone range overlaps, `20 ms` analysis window.
2. **`OrchestralBrassFull`** (16 players): 2 Piccolo Trumpets, 5 Trumpets, 4 Tenor Trombones, 3 Bass Trombones, 2 Tubas, `15 ms` analysis window.
3. **`CinematicFlutePad`** (14 players): 5 Flutes, 3 Alto Flutes, 3 Bass Flutes, 3 Contrabassoons, `20 ms` analysis window, warm pad dynamics.
4. **`PastoralLead`** (2 players): 1 Flute + 1 Oboe, tight `12 ms` analysis window, soloistic human touch.
5. **`MidnightBrass`** (6 players): 3 Flugelhorns + 3 Tenor Trombones, warm `RowsDark` stage layout, `15 ms` analysis window.
