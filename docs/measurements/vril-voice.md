# VRIL • transient, filter and modulation changes

December 13, 2026 · [Preset comparison](vril-voice.csv) · [Earlier changes](../VRIL_QUALITY.md)

The most audible problems were missing midrange in harmonic tremolo, overly gentle optical compression and incomplete cancellation when the two flanger paths met. This pass changes the audio itself. The prior working build already included the FET feedback correction, reset fixes and latency alignment.

## Measurements

The [new regression suite](../../../vril/tests/voice_quality.rs) applies the same synthetic inputs to the old and new processors. Values below use 44.1 kHz unless marked. The final gate, optical, tremolo, limiter and tape tests also passed at 48 and 96 kHz.

| Path | Input and measurement | Previous | Current |
|---|---|---:|---:|
| Optical compressor | 1 kHz sustained input from −20 to −8 dBFS, −30 dB threshold, 4∶1. Expected rise 3 dB | 6.830 dB | 2.992 dB |
| Limiter | 1 kHz, 0.9 peak, −12 dB threshold. Third harmonic relative to fundamental | −50.81 dBc | −94.79 dBc |
| Tape flanger | 1 kHz, 0.9 peak, 1 Hz sweep, centered manual and mix, zero feedback, grit 0.8. Absolute sample residual at first crossing | 0.060738 | 0.00000006 |
| Harmonic tremolo | 700 Hz at crossover, zero depth, half mix | −112.60 dB | +0.00003 dB |
| Delay interpolation | 12 kHz tone at 48 kHz, 17.5 sample delay | −1.072 dB | −0.195 dB |
| Clean EQ | 7 kHz, 0.99 peak at 48 kHz. Flat EQ residual against dry | −51.03 dBFS | −137.55 dBFS |
| Gate | 0.25 peak, eight-sample pulse after isolated spike, −20 dB threshold, 0.1 ms attack. Last sample | 0.091 | 0.199 |

* [Dynamics](../../../vril/src/dynamics.rs) references the optical detector to its applied gain over the lamp release. Deep optical memory builds progressively. A half-second accent no longer holds the following phrase down as strongly as the first compensated prototype. The longer illumination test still recovers more slowly. The limiter safety knee now starts at 99.8% of ceiling. This measures sustained sample behavior only. Intersample peaks and highly overdriven attacks need separate checks.
* [Flanger and modulation](../../../vril/src/modfx.rs) match the reference deck's saturation at equal mix. Regeneration or stereo offset can intentionally leave a signal at the crossing. Harmonic tremolo blends in the crossover's phase domain. This gives the dry endpoint the crossover's phase rotation. Bypass retains the original phase.
* [Eight-point interpolation](../../../vril/src/dsp.rs) reduces moving high-frequency loss in BBD and tape flanging, chorus, [three-head echo and reverb tails](../../../vril/src/space.rs). Cubic interpolation handles taps too close to buffer boundaries. Additional arithmetic is a CPU tradeoff. The stored [BL-20 profile](../../ref/bl20_flanger/bl20_profile.json) has a different delay range, polarity and control map. The cancellation test cannot establish a match to that unit.
* [Clean EQ](../../../vril/src/eq.rs) now stays linear to ±2.0 internally. Tube and iron character stages retain their transfer functions. [The gate](../../../vril/src/analog.rs) recognizes two adjacent peaks at least 6 dB above threshold while retaining the gain attack. Test close-miked drums for extra bleed when setting thresholds.

## Six drive pedals

The pedal drive smoother advanced an extra time at every block boundary. Inside the oversampled gain stage, bandwidth and slew calculations then held that block's initial resistance constant as drive kept changing. The new [pedal code](../../../vril/src/analog.rs) uses a single smoothed drive per sample and refreshes the op-amp filters while the control moves. The feedback diode circuit now evaluates both endpoints of the antialiasing calculation at the same resistance.

The 1,234 Hz test swept drive from 0.02 to 0.96 at 48 kHz. Before the change, 32 and 1,024 frame renders differed in peak absolute sample value by 0.1781, 0.1409, 0.7881, 0.0064, 0.0844 and 0.0262 in modes 0–5 respectively. All six now match exactly. Moving the gain pot costs extra filter calculations.

## Gain staging and coverage

All 457 browser presets ran with their assigned one-second test signal before and after at 48 kHz. No nonfinite samples or clipped presets were reported. The highest measured peak was −0.88 dBFS. **153 presets moved by at least 1 dB RMS** at the precision of the harness. Mean RMS went from −19.15 to −20.78 dBFS. WS Crunch lost 10.46 dB and Intro Something from Nothing gained 2.84 dB. Check these rigs on DI material and match playback loudness before judging. Factory trims are unchanged. Individual amp, cabinet, neural and restoration models received no new voicing in this pass.

From the VRIL checkout, run the following commands. Use the prior working build for the first preset render and the new one for the second.

```sh
cargo test --release --test voice_quality -- --nocapture
cargo test --release
cargo test --release --manifest-path crates/vril-clap/Cargo.toml
cargo run --release --example vril_oracle
cargo build --release --lib --target wasm32-unknown-unknown
node tools/render_harness.mjs --wasm target/wasm32-unknown-unknown/release/vril.wasm --seconds 1 --json /tmp/vril-voice.json
```

103 unit tests, 31 integration tests, two CLAP tests and 44 numerical checks passed. The local [Apple Silicon bundle](../../../vril/out/studio-pass/VRIL.clap) was rebuilt, ad hoc signed and verified. Installation and live host listening remain separate.
