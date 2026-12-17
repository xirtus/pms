# Which SYMP engine does Moan actually play?

Audit of December 13, 2026. The sibling checkouts were `Moan` at `636ef28` and `symp` at `70f3e50`, with local edits. Links assume those directories sit beside `pms-education`.

**Moan registers 71 instruments and 12 effects.** All 83 unique IDs in the [catalog](../../Moan/crates/moan-symp/src/lib.rs#L36) have matching [instrument](../../Moan/crates/moan-symp/src/lib.rs#L651) or [effect](../../Moan/crates/moan-symp/src/lib.rs#L731) constructor arms. The bridge header and Cargo description still say 55 and 11. Use the IDs when scheduling listening tests. Five V2 IDs, for example, select different models in a single acoustic engine.

| What was counted | Instruments | Effects | Scope |
|---|---:|---:|---|
| [Moan bridge](../../Moan/crates/moan-symp/src/lib.rs) | 71 | 12 | Registered plug-in IDs, including separate crates |
| [Moan DSP sources](../../Moan/crates/symp-dsp/src) | 67 | 15 | Direct Rust trait implementations in this crate |
| [Standalone DSP sources](../../symp/crates/symp-dsp/src) | 55 | 14 | Same implementation count in the other checkout |
| [Standalone CLAP factory](../../symp/crates/symp-clap/src/lib.rs#L641) | 1 | 0 | SYMP Bowed Violin |

To reproduce the source count, search each DSP source directory for `^impl SympInstrument for` and `^impl SympEffect for` and count distinct implementing types. For the bridge count, group the literals inside `CATALOG` by `kind` and compare the ID sets with the two factory matches. Library types, host entries, presets and CLAP descriptors answer different questions. These counts cannot be added together.

## Models that need separate listening tests

| Family | Which implementation is audible | First comparison |
|---|---|---|
| Freyja | [Standalone](../../symp/crates/symp-dsp/src/freyja.rs) has a 16-voice hybrid with three oscillators, a nine-slot matrix and an Odin patch importer. Its [bank](../../symp/crates/symp-dsp/src/freyja_presets.rs) has 260 patches. Moan loads the separate [Odin 2 port](../../Moan/crates/symp-freyja/README.md) with 258 parameters and 260 factory patches. | Reproduce the port README’s reported 234/260 matches at 44.1 kHz within its 1.5 dB level and 3 dB envelope/spectrum criteria. Repeat at 48 and 96 kHz. Establish variation over repeated reference runs before attributing the remaining 26 to randomness. |
| Halcyon | [Moan-only six-voice, two-DCO design](../../Moan/crates/symp-halcyon/README.md) with 16 original tones, 50 controls and 59-byte tone import. The [audit example](../../Moan/crates/symp-halcyon/examples/halcyon_calibration_audit.rs) identifies the JX-8P target. Tone compatibility alone gives no measured hardware error. | Compare both sync directions under slave detune, X-mod depth, resonance tracking and chorus sidebands using matched dry and wet notes. |
| Monolith | Both [standalone](../../symp/crates/symp-dsp/src/semimod.rs) and [Moan](../../Moan/crates/symp-dsp/src/semimod.rs) implement four oscillators, paraphonic allocation, dual ladder filters and an eight-step sequencer. Each has a [240-preset bank](../../Moan/crates/symp-dsp/src/semimod_presets.rs). Moan’s Monolith 37 uses the separate Sub37 engine. | Compare held chords, note stealing and filter retriggering across mono, duo and quad. Then sweep hard sync and audio-rate FM with the mixer driven. |
| Poly-5 | [Standalone analog.rs](../../symp/crates/symp-dsp/src/analog.rs) offers eight voices and two filter voicings. Moan’s registered Poly-5 loads the [five-voice Pro-54 port](../../Moan/crates/symp-dsp/src/poly5_pro.rs) with a [512-entry bank](../../Moan/crates/symp-dsp/src/poly5_pro_presets.rs). | Compare the port to its source with identical patches, oscillator sync, poly-mod and each filter version. Evaluate the standalone design independently. |
| Other analog | [Poly-60 and Mono-D](../../Moan/crates/symp-dsp/src/analog.rs) model DCO/chorus and three-oscillator ladder paths respectively. [OB-X](../../Moan/crates/symp-dsp/src/obx.rs) uses eight discrete voices and a morphing filter. | Measure drift over long held notes, PWM offset, cutoff vs key, resonance gain and stereo chorus collapse in mono. |
| Six-operator FM | Standalone [HexaFM 6](../../symp/crates/symp-dsp/src/fm6_pro.rs) implements 32 algorithms, 64 presets and SysEx parsing. Moan’s HexaFM is the separate [Dexed port](../../Moan/crates/hexafm/engine/src/lib.rs) with 64-sample event boundaries. [FM-6](../../Moan/crates/symp-dsp/src/fm_drums.rs) is another engine. | Replay the same bank and velocity ladder on compatible paths. Compare operator feedback, pitch envelopes and fixed-frequency modes. Measure note onset error separately from spectrum. |
| Chip and console | [ConsoleFM 16](../../symp/crates/symp-dsp/src/md_fm.rs) combines four-operator FM and PSG with 80 patches. [DualOp 8](../../symp/crates/symp-dsp/src/opl3.rs) has two/four-operator routing and 40 patches. Neither has a dedicated Moan catalog ID. | Check pitch and transient timing at both console clock rates and compare DAC/filter settings. Keep FM-4, Fami-8 and ChipBox results separate. |
| Other ports | [Riptide](../../Moan/crates/riptide/engine/src/lib.rs) derives from Surge XT. [Elements](../../Moan/crates/symp-mutable/src/lib.rs) adapts Mutable Instruments’ modal engine with generated exciters. | Reproduce dual-scene modulation and FX ordering for Riptide. Compare modal decay and pickup movement for Elements, accounting for the changed exciters. |

## Complete Moan catalog by category

Names follow the bridge, with the common SYMP prefix omitted. The last column proposes work beyond the comparisons above.

| Instruments | Count | Names | Additional test |
|---|---:|---|---|
| Acoustic | 13 | Violin V2, Cello V2, Trumpet V2, Trombone V2, Tenor Sax V2, Strings, Trombone, Trumpet, Sax, Bowed Strings V3, Winds & Brass V3, Neural-Physical DDSP, Acoustic V5 (Hybrid SMS) | Blind matched articulation, register changes and sustained noise floor |
| Strings | 1 | Bowed Strings V6 (Helmholtz + Body IR) | Bow reversals and body decay against V3 and recordings |
| Bass | 1 | Bass | Pluck position and fret noise across velocities |
| World | 2 | World, Pipa & World Pluck | Compare per-instrument ornament and decay |
| Physical | 6 | Resonator, Collide, Coupled-4, Elements, Droplet, Gutter Chaos | Ring-down, mode spacing and stability under feedback |
| Synth | 14 | Apex, Freyja, Wave, Riptide, SwarmSaw, Binaura, Arpeggia, Crystal-4, Borealis, Helios, Prism-K, Mirage-16, Nova-3, SpectraXY | High-note aliasing, modulation continuity and unison phase |
| Analog | 11 | OB-X, Halcyon, Poly-60, Mono-D, Poly-5, Horizon, Dualis, Monolith, Monolith 37, Acidic, Quadra-4 | Filter and envelope sweeps with identical gate lengths |
| FM | 2 | HexaFM, FM-6 | Velocity-to-sideband response and timing |
| Keys | 4 | Tine, Grand, Guitar, Unsampled Grand | Pedal, release and repeated notes |
| Drums | 5 | Drums, Piston, Fractura, Euclid, FDTD Nonlinear Plate | Transient peak, pitch drop, repeated hits and decay |
| Granular | 4 | Cloud, Abyss, ShimmerGrand, Mist | Grain boundaries under automation and freeze |
| Cinema | 4 | Choir, Dread, Impact, Vocal Tract | Formant movement and long-release overlap |
| Modular | 1 | WestCoast | Wavefolder aliasing versus drive |
| Retro | 3 | Fami-8, FM-4, ChipBox | Envelope stepping, noise period and timing |

| Effects | Count | Names | First measurement |
|---|---:|---|---|
| Modulation | 3 | Bubblegum, Swirl, TapeBrake | Sidebands, phase and stop/restart clicks |
| Reverb | 2 | GateVerb, ChronoVerb | Impulse decay by octave and gate closure |
| Imaging | 1 | Swarm | Mono fold-down and interchannel correlation |
| Dynamics | 2 | Dynamics, SidePulse | Level steps, gain reduction and release |
| Filter | 1 | FilterLab | Resonance stability and sweep discontinuities |
| Delay | 1 | Reel-3 | Delay-time automation, pitch and feedback decay |
| Multi Effects | 1 | TouchPad | Continuous XY movement and parameter jumps |
| Distortion | 1 | Iron Inductor | Harmonic transfer and foldback against an oversampled render |

Standalone also implements [ToneRig, BBD Flanger and Analog Comp](../../symp/crates/symp-dsp/src/fx_studio_analog.rs). These have no dedicated IDs in the audited Moan bridge.

## Measurements made in this pass

- **Halcyon sync.** Both DCOs now emit the current sample before the slave follows a wrap. The slave advances only for the fraction of the sample after that wrap. At 1,760 Hz, after initial lock, the RMS difference between equal-frequency master and slave fell from 0.088–0.261 to at most 0.000000040 across square, narrow pulse and saw at 44.1, 48 and 96 kHz. The [4,096-sample regression](../../Moan/crates/symp-halcyon/src/dsp.rs) also checks an unequal-rate half-sample crossing. This tests timing. Non-integer-ratio sync aliasing and hardware matching remain open. Seven tests reported success with `cargo test -p symp-halcyon`. The external SysEx case returns early without a bank directory.
- **Triangle oscillators.** Correcting the doubled corner residual in [standalone primitives](../../symp/crates/symp-dsp/src/primitives.rs) reduced nonharmonic power relative to total by 7.7–37.9 dB over five coherent test pitches. Mono-D, Poly-5, OB-X and Monolith use that helper in standalone. Moan already had the correct coefficient in analog.rs. Its OB-X and Monolith now share the fix. The measurement precedes voice shaping, filters and effects.
- **Neural violin.** At 48 kHz and velocity 0.85, muting residual noise left A4 energy above 6 kHz at −33.78 dB relative to total. Reducing post-body saturation drive to 0.8 with small-signal gain compensation lowered it to −36.40 dB. The [regression](../../Moan/crates/symp-dsp/src/ddsp_neural.rs) now checks the same −34 dB ceiling on all four open strings. Spectral energy includes harmonics as well as noise.
- **Verification.** The standalone DSP release suite passed 212 tests. Moan passed 333 DSP tests with `RUST_MIN_STACK=33554432 cargo test -p symp-dsp`. The default debug stack overflowed in a neural test. None of these results establishes perceptual superiority over hardware, a source plug-in or a recorded player.
