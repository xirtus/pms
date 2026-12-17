# VRIL amp, pedal and dynamics pass

[Play the guitar comparison](../../../vril/out/studio-pass/parallel-drive.wav) · [DSP tests](../../../vril/tests/rig_quality.rs) · [Previous report](vril-voice.md)

The local demo plays seven [Emilyguitar DI notes](../../ref/electric_guitar_di/SOURCES.md) at velocity 115. Dry starts at 0 seconds, the preceding build at 4.5 seconds and the revised build at 9 seconds. Both builds use a half-mixed diode drive at low gain into the American clean amp and default cabinet. All three excerpts have the same RMS after playback trim. The raw revised rig produced 0.36 dB more RMS than the previous rig.

## Amp and pedal behavior

The [tube amp](../../../vril/src/analog.rs) runs its coupling filters at four times the session rate. Rounding the poles of a direct-form high-pass at those rates shifted the low end. A trapezoidal state-variable filter now tracks the same two-pole response. A 40 Hz input on the bass amp previously gave −39.40, −39.39 and −42.42 dBFS RMS at 48, 96 and 192 kHz. It now gives −39.35, −39.34 and −39.30 dBFS. This keeps low notes more consistent between sessions and high-rate bounces.

At 48 kHz, a 7.1 kHz sine at 0.3 peak with gain 0.85 and master 0.95 produced the following residuals after removing DC and harmonics from the final quarter second. More negative values indicate less energy outside the expected frequencies. This test includes noise, modulation and aliasing.

| Amp slot | Prior dB | Revised dB |
|---|---:|---:|
| 0 | −67.8 | −82.5 |
| 1 | −68.2 | −76.3 |
| 2 | −72.7 | −77.3 |
| 3 | −69.8 | −71.9 |
| 4 | −63.3 | −64.4 |
| 5 | −60.0 | −61.6 |
| 6 | −58.3 | −83.1 |
| 7 | −61.8 | −81.7 |

The six drive pedals now pass their dry blend through a matching polyphase cascade. At 3.2 kHz with minimum drive, a 50% blend previously lost 22.44, 2.46, 10.57, 3.41, 4.44 and 2.50 dB against the arithmetic mean of the dry and wet RMS levels. The losses fell to 1.21, 0.06, 0.09, 2.78, 0.02 and 0.21 dB respectively. The analog filtering still contributes phase. The dry branch uses extra CPU and shifts phase even at zero mix. Use bypass for the unchanged input.

## Flanger and dynamics

At zero depth the [flanger](../../../vril/src/modfx.rs) used to keep sweeping. An 850 Hz tone rendered at opposite rate settings showed peak differences of 0.285 for bucket brigade and 0.342 for tape. Both differences now measure zero. Depths at and above 0.125 retain the earlier sweep. A stationary through-zero setting can cancel completely at the center.

The [studio compressor's limiter](../../../vril/src/dynamics.rs) now uses the full input for detection at neutral internal sidechain settings and bridges 25 ms between peaks. This extends recovery after individual transients. Deliberate sidechain EQ and external keys retain their filtering. A 25 Hz sine at 0.9 peak against the −12 dBFS ceiling produced a third harmonic of −23.83 dBc before and −94.60 dBc after. This is a sample-domain check. Intersample peaks and playback gain still need monitoring.

## Scope

These are engineering tests. No hardware capture was used for the amp comparisons. The neural capture engine, cabinets and other compressor modes received no changes here. The previous report covers optical, FET and other effect work. The local Apple Silicon CLAP bundle was rebuilt and signed for testing, without installation.

## Verification

The 457 browser presets rendered against their one-second test signals at 48 kHz with no clipped presets or nonfinite samples. The maximum peak was −0.88 dBFS. At the harness's 0.01 dB resolution, 36 RMS readings changed. The largest change was −0.79 dB on Streaming Loudness Master. No factory trims changed. These comparisons use the immediately preceding voice pass as baseline. The bundled [browser engine](../../../vril/docs/vril-studio/volt_rt.wasm) was older and has now been refreshed, so mixes using that build may change more.

All 103 unit tests, 36 integration tests, two CLAP tests and 44 numerical checks passed. From the VRIL checkout, run the commands below to repeat the probes.

```sh
cargo test --release --test rig_quality -- --nocapture
cargo test --release
cargo test --release --manifest-path crates/vril-clap/Cargo.toml
cargo run --release --example vril_oracle
node tools/render_harness.mjs --seconds 1 --json /tmp/rig-browser.json
```
