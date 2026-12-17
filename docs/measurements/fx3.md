# VRIL compared with FX Collection 3

December 13, 2026 · [Arturia's official 26-title comparison](https://support.arturia.com/hc/en-us/articles/5078362552476-What-s-new-in-FX-Collection-3) · [VRIL DSP source](../../../vril/src/colour.rs) · [Local CLAP bundle](../../../vril/out/studio-pass/VRIL.clap)

**26 of 26 titles have a related sound-processing path. Zero have demonstrated full feature and sound parity.** Coverage means a related operation is available in the rack. The list includes shared building blocks, limited approximations and generic alternatives. No Arturia binaries, presets, waveforms or matched output measurements were used for this work. A host can stack instances. A single instance has one Colour selector.

[Audition all 16 Colour modes against dry guitar](../../../vril/out/studio-pass/colour/index.html). The additional three examples cover plate, spring and granular freeze. The local clips use seven Emilyguitar DI notes and matched playback level with a peak cap.

## Where to find the additions

In VRIL Studio's Pedals view choose **Colour · Post Rack**. Bypass is the default. The insert processes the wet branch after analog wear and before final parallel mixing, output gain and protection. Preset snapshots and offline renders include its seven settings. A browser preview fallback without WebAssembly cannot process it.

The Moan adapter uses parameter 24 for the mode number divided by 16 and parameters 25–30 for the six normalized panel controls.

In CLAP choose **Colour → Processor**, then set **Insert Only** to hear it without the existing guitar rig. Disable Voice Rack separately if enabled. Insert Only also skips the master trim and safety limiter. Leave headroom. Parameters 26–34 follow the original 26 IDs. **Insert Only Tank** (ID 34) adds a hall, plate, spring or gated tank after Colour in Insert Only mode. The existing Reverb Mix sets its blend. Set Colour to Bypass to isolate the selected tank. State format VLK3 reads legacy VLK1 and VLK2 files. Keep older builds away from VLK2 projects. Processor changes fade through dry over roughly eight milliseconds and discard the previous effect's tail. Insert Only is a routing switch. Change it between takes, as switching can change latency and output level. The existing CLAP event handling operates per block.

## Title-by-title gap matrix

Each right-hand cell records the first remaining implementation or measurement task. The table does not imply one-for-one circuitry. Colour names identify the new modes.

| Arturia title | Closest VRIL path | Remaining gap |
|---|---|---|
| Dist TUBE-CULTURE | Colour Biased drive, Valve input | Validate transfer curves over bias, drive and frequency. Add tube-specific grid current and multiple operating points. |
| Dist OPAMP-21 | Six drive pedals, amp, cabinet | Add integrated op-amp and switchable speaker-network voicings with measured frequency responses. |
| Efx FRAGMENTS | Colour Drift grains | Add clocked event grids, independent grain envelopes and position sequencing. |
| Tape MELLO-FI | Colour Worn transport and Wear | Add transport braking, dropout patterns and independent mechanical noise. |
| Bus FORCE | Colour Parallel bus plus EQ and parallel routing | Expose independent levels, filters and ordering for three paths. |
| Chorus Dimension-D | Colour Dual ensemble | Match crossfeed matrix, fixed combinations and side response on stereo sources. |
| Chorus JUN-6 | Colour Mirror chorus and Mod Rack BBD | Model clock-to-bandwidth coupling and fixed button combinations. |
| Comp DIODE-609 | Colour Bridge compressor | Linked compression curve only. Add diode-bridge nonlinearity, dual-mono control and a separate limiter. |
| Comp FET-76 | VM-COMP FET | Verify all-buttons recovery, distortion and sidechain response against captures. |
| Comp TUBE-STA | VM-COMP VariMu | Verify stage bias, variable recovery and tube distortion. |
| Comp VCA-65 | VM-COMP VCA Glue | Fit RMS detector, soft-knee law and transient response. |
| Delay Eternity | Colour Cross echo | Add independent clocks, per-tap effects and pitch-stable delay changes. |
| Delay Brigade | Colour Bucket echo | Filtered modulated feedback. Add charge transfer losses, companding and clock bleed. |
| Delay Tape 201 | Three-head tape echo | Match head levels, saturation and motor drift. |
| EQ SITRAL-295 | Dynamic EQ inductor voicing | Add measured stepped EQ curves and transformer response. |
| Filter M12 | Colour Twin cascade | Both sections use resonant low-pass. Add independent type selection, parallel routing and complex envelopes. |
| Filter MINI | Colour Four pole | Verify resonance, input overdrive and cutoff tracking at high frequencies. |
| Filter SEM | Colour Variable state | Separate morph from rate and add an envelope follower. |
| Flanger BL-20 | BBD and through-zero flanger | Match bucket clock, notch motion and regeneration. |
| Phaser BI-TRON | Colour Double phase | Two serial six-stage sweeps. Add separate rate, routing and feedback for each bank. |
| Pre 1973 | Colour Iron input | Low-band emphasis with asymmetric saturation. Add measured transformer and EQ interaction. |
| Pre TridA | Colour Console input | Broad mid emphasis. Add console-specific EQ bands, gain steps and drive. |
| Pre V76 | Colour Valve input | Asymmetric soft saturation. Add cascaded tube stages and stepped filtering. |
| Rev INTENSITY | Studio Reverb FDN | Add an envelope-controlled modulation matrix and nonlinear decay shaping. |
| Rev PLATE-140 | Studio Reverb plate | Dispersive FDN. Add independent pickup positions and damping profiles. |
| Rev SPRING-636 | Studio Reverb spring | Dispersive FDN with spring coloration. Fit separate mechanical paths, chirps and transducer dynamics to a measured tank. |

## Six normalized controls

| Mode | Time | Depth | Tone | Character | Width | Mix |
|---|---|---|---|---|---|---|
| Drift grains | 25–200 ms length | Reverse probability up to 50% | −12 to +12 semitones | Scatter up to 430 ms, freeze at maximum | Random pan | Wet |
| Worn transport | Drift rate | Wow and flutter | Bandwidth | Drive | Motor phase | Wet |
| Twin cascade, Four pole | Sweep rate | Sweep range | Cutoff | Resonance | Stereo phase | Wet |
| Variable state | Morph and sweep rate | Motion and band emphasis | Cutoff | Resonance | Stereo phase | Wet |
| Dual ensemble, Mirror chorus | Rate | Excursion | Bandwidth | Feedback | Stereo phase | Wet |
| Double phase | Sweep rate | Range | Pivot | Feedback | Stereo phase | Wet |
| Bucket echo, Cross echo | Delay and motion rate | Excursion | Bandwidth | Feedback | Phase or crossfeed | Wet |
| Bridge compressor, Parallel bus | Attack | Detector drive | Recovery | Saturation | Compression strength | Wet |
| Iron, Console, Valve | Bass corner | Drive | Tilt | Nonlinear blend | High corner | Wet |
| Biased drive | Bass corner | Drive | Tilt | Bias | High corner | Wet |

The grain engine overlaps Hann windows fourfold at steady settings. Read positions are bounded in a stereo circular buffer. The preamp paths use a first-order antiderivative of a smooth saturator to reduce aliasing. Controls slew over 14 ms. The rack allocates delay history at setup. Neither processing nor switching modes reallocates delay memory.

## Freeze and tank response

Feed **Drift grains** for at least one second. Set Character to 100% to hold the last input while read heads keep moving and pitching independently. The freeze arms after one second of buffer history, which can contain silence if there is no signal. Drop Character below 99.5% to resume recording. Use full Mix to hear only the held material. The host receives an indefinite tail while freeze is armed.

The [plate and spring tanks](../../../vril/src/space.rs) add six lossless propagation sections to each of the eight feedback paths. The plate spreads low-frequency arrivals using first-order allpasses. The spring slows packets around staggered resonances using second-order sections. At 48 kHz a 330 Hz packet through the third line's propagation section took 1.982 ms longer than the unfiltered signal for plate and 0.223 ms longer for spring. A 2.5 kHz packet took 0.232 ms and 5.536 ms respectively. Energy ratios stayed within 0.0001 of unity for these packet tests at 44.1, 48 and 96 kHz. These times isolate dispersion from existing delay, damping and feedback. Existing spring and plate mixes can change. Reverb tail reporting is still an estimate.

## Checks and limits

[Colour tests](../../../vril/tests/colour.rs) verified non-silent, non-identical output and exact block-size and reset repeatability for all 16 modes at 44.1, 48 and 96 kHz. A full-scale sine stress sweep across engine changes and maximum controls peaked at 1.486 before master protection at 192 kHz. [CLAP tests](../../../vril/crates/vril-clap/src/lib.rs) include partial reads and writes, truncated state rejection, legacy restoration and tail reporting. The browser loaded 17 choices with six knobs, initialized the WebAssembly backend and restored separate A/B selections without a page error.

The release run including the Moan adapter passed 105 library tests, 39 integration tests and three CLAP tests. The local CLAP bundle was ad hoc signed and checked, without installation. Factory bank probes in the [prior rig report](rig-next.md) did not exercise the new selector. Remaining release work includes CPU deadlines under automation, mono fold-down, new patch design, matched-level comparisons and independent blind evaluation.

Run in the VRIL checkout.

```sh
cargo test --release
cargo test --release --manifest-path crates/vril-clap/Cargo.toml
cargo build --release --lib --target wasm32-unknown-unknown
```
