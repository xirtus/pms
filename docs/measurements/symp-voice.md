# SYMP • quieter tails and performance controls

December 13, 2026 · [Per-engine comparison](symp-voice.csv) · [Inventory](../SYMP_INVENTORY.md)

Listen to the same Sub37 phrase [before](../../out/studio-pass/symp/sub37-before.wav) and [after](../../out/studio-pass/symp/sub37-after.wav). The isolated last 150 ms are amplified equally by 30.1 dB in the [previous](../../out/studio-pass/symp/sub37-tail-before.wav) and [new](../../out/studio-pass/symp/sub37-tail-after.wav) tail clips. These 24-bit excerpts have 5 ms edge fades. Measurements below use the original floating-point samples.

## Why some quiet notes sounded grainy

The [Moan](../../../Moan/crates/symp-dsp/src/primitives.rs) and [standalone](../../../symp/crates/symp-dsp/src/primitives.rs) antialiased saturators subtract two nearby values and divide by a small signal change. Subtracting in single precision occasionally left a larger error than the instrument's output. Keeping both antiderivative values and their difference in double precision fixed this without changing the transfer function. It costs more arithmetic per sample.

| 997 Hz test input peak | Previous RMS error | New RMS error |
|---|---:|---:|
| 0.0001 | −54.37 dBFS | −229.11 dBFS |
| 0.001 | −61.89 dBFS | −214.55 dBFS |
| 0.01 | −72.13 dBFS | −194.10 dBFS |
| 0.2 | −86.57 dBFS | −169.30 dBFS |

The test compares a second at 48 kHz with independent Simpson integration of the same nonlinear function. Values below 24-bit resolution describe arithmetic error. They do not measure a physical noise floor.

For the last 100 ms of the [catalog gesture](../../../Moan/crates/moan-symp/examples/catalog_audio.rs), Hann-windowed energy above 10 kHz fell from −56.98 dBFS to the −200 dB measurement floor on Sub37, −70.08 to −134.93 on Poly-60, −70.32 to −103.93 on Mono-D and −73.36 to −106.46 on Tine. Lower high-frequency energy on its own is inconclusive. The controlled saturation test identifies a specific artificial source.

## Tone, time and playing response

* A 192 kHz plate tank used to clamp both channels at 16,352 samples. Reallocating the existing storage budget restored the intended 16,868 and 17,812 samples. Cubic interpolation reduces high attenuation between taps. Reset clears the modulation phase. A 25 Hz sine sub-oscillator's residual after one second at 192 kHz fell from 0.015789 to 0.000000175. Pulse generation retains its matching SIMD arithmetic.
* Higher precision clocks now drive vibrato, drift, arpeggio or modulation in Strings, Bass, Poly5 Pro, ChipBox, Fami8, SMS V5, Bowed V6, Elements, Droplet, Paraphonic, Swarm, FilterLab and SidePulse. These corrections are most relevant on held notes or slow modulation at high sample rates.
* [GutterChaos](../../../Moan/crates/symp-dsp/src/vocal_chaos_fx.rs) had depended partly on the saturator's numerical noise. With that removed, the Bowed Chaos Drone first 64 ms fell to 0.000313 RMS. Moving the stability guard out of the oscillator's normal excursion, feeding turbulence into the resonators and changing pre-saturation trim from 1.45 to 3 restored audible excitation across the 12-patch test. The default audition grew by 2.67 dB. Long chaotic trajectories can differ considerably.
* [SYMP Dynamics](../../../Moan/crates/symp-dsp/src/fx_dynamics.rs) now retains peak-detector charge over zero crossings. On a 60 Hz bass test with fast FET compression, third harmonic fell from −36.87 to −51.58 dBc. [SidePulse](../../../Moan/crates/symp-dsp/src/swtd_drums_fx.rs) replaces a phase-canceling low/high sum with a complementary first-order bass split. Zero depth now passes the 240 Hz crossover at 0 dB. The bass-only transition is gentler.
* [HexaFM](../../../Moan/crates/hexafm/engine/src/lib.rs) and [Riptide](../../../Moan/crates/riptide/engine/src/instrument.rs) now honor [CC7](../../../Moan/crates/symp-model/src/channel_volume.rs) at the exact host offset. A 5 ms ramp and squared amplitude taper allow fades without stepping the output or rewriting patch gain. Both tests mute and restore an active note at non-aligned offsets.

## Scope

The CSV compares the previous working build with the current Moan checkout, including parallel Freyja and Halcyon changes. It uses patch 0, 48 kHz, 128 frames and the same three-note or two-tone gesture as the earlier catalog probe. The difference column measures the RMS of sample-by-sample subtraction with a −200 dB floor. **67 of 71 instruments and all 12 effects changed** on this gesture. Poly5 and ChipBox had identical output for this patch. HexaFM and Riptide need a CC7 event to exercise their change. A changed render can mean a tiny timing difference. It is no proof of listener preference or a match to hardware.

From the corresponding checkout, use the following tests. Include the final two commands only in Moan.

```sh
RUST_MIN_STACK=33554432 cargo test --offline -p symp-dsp
RUST_MIN_STACK=33554432 cargo test --offline -p symp-dsp --lib -- voice_quality compressor_tone crossover_quality --nocapture
RUST_MIN_STACK=33554432 cargo test --offline -p symp-hexafm -p symp-riptide channel_volume_tracks_host_offset
cargo check --offline -p symp-dsp --no-default-features
```


## Freyja and Halcyon

Freyja delay used to round negative fractional read positions toward zero. A half-sample tap across the ring boundary with adjacent values 0, 1 and 0 could produce 1.5. It now returns 0.5. Freyja and Halcyon choruses use four-point Lagrange interpolation. At a half-sample delay and a quarter of the sample rate, the sample in the regression test rose from 0.50 to 0.625 against an ideal 0.707. Halcyon also keeps its chorus clock in double precision. All 17 Freyja and Halcyon tests and the supplemental Riptide whole-library render test passed.
