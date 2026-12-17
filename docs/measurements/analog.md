# Moan analog synthesis • slow modulation

The [OB-X](../../../Moan/crates/symp-dsp/src/obx.rs) LFO could sweep 8.45% too slowly over a one-second segment at 192 kHz. A similar error shifted the stereo chorus on [Poly-60](../../../Moan/crates/symp-dsp/src/analog.rs). This affects the timing of pitch, pulse width, filter motion and chorus delay in sustained sounds. The absolute effect depends on the initial phase and patch.

## What changed

The original code repeatedly added a tiny phase increment to a 32-bit float. The spacing between representable numbers grows as phase approaches one cycle. At 192 kHz and 0.05 Hz, the intended increment at half-cycle falls between four and five representable steps and rounds down to four on every sample.

The revised engines accumulate phase in double precision and convert to single precision for the audio path. The second OB-X chorus sweep is now exactly opposite the first. The same clock correction covers per-voice thermal drift in OB-X and the shared analog engine, including Mono-D. It also covers the older analog Poly-5 implementation. Moan's registered Poly-5 uses a separate Pro-54 implementation. No control range, preset, voice count or standalone SYMP source changed here.

## Timing measurements

Absolute timing error in milliseconds after one second of processing, calculated as the absolute difference from intended phase in cycles divided by rate in Hz and multiplied by 1,000. Measurements use the same source tree before and after the clock correction. Earlier oscillator corrections were present in both runs.

| Clock | 44.1 kHz before | 48 kHz before | 96 kHz before | 192 kHz before | Worst after across rates |
|---|---:|---:|---:|---:|---:|
| OB-X global, 0.05 Hz | 1.145 | 27.252 | 29.968 | 84.473 | <0.000015 |
| OB-X chorus, 0.42 Hz | 1.358 | 1.358 | 5.454 | 8.170 | <0.000001 |
| Poly-60 chorus A, 0.98 Hz | 0.326 | 0.622 | 0.441 | 1.857 | <0.000001 |
| Poly-60 chorus B, 1.37 Hz | 0.296 | 0.241 | 0.668 | 0.476 | <0.000001 |

Both OB-X clocks start at half-cycle to exercise the least precise range of the original accumulator. Poly-60 uses dual chorus mode, starting at zero and a quarter cycle respectively. Clock B crosses a wrap. The regression threshold is one microsecond of timing error over the measured second. These measurements describe the internal clocks. They do not establish a hardware match, perceptual preference or the timing of a DAW audio callback.

## Reproduce

From the Moan checkout, run the following commands. The first prints the four-rate measurements. The second passed 33 tests including the two new clock tests, the existing analog FX tests, reset determinism, block invariance and OB-X preset checks.

```sh
RUST_MIN_STACK=33554432 cargo test --offline -p symp-dsp --lib clocks_track_wall_time -- --nocapture
RUST_MIN_STACK=33554432 cargo test --offline -p symp-dsp --lib -- analog::tests obx::tests
```

For an audible comparison, sustain a high-depth filter sweep through a complete 20-second cycle and compare its sidebands and cutoff trajectory to a matched instrument capture. Existing patches render with the corrected modulation timing and may no longer null against prior bounces.
