# Drum kit modal balance

The [kit engine](../../src/drums.rs) now blends adjacent velocity layers around the middle of their range. The hard snare layer comes in later to reduce cancellation against the medium layer. Default strikes have less random spectral scatter. Maximum humanization remains available. A bounded correction of up to 4 dB adjusts the [stereo radiation](../../src/modal_bank.rs) of each measured resonance during bank initialization. Its frequency, phase and decay remain unchanged.

Corrections use the original modal analysis frequency, so they follow the instrument as it is retuned. Four passes measured the normalized power residual on the existing 48-band scale with a 0.0001 power-share floor, accumulating 1.1 times the dB error in increments capped at 2 dB. The final curves are quantized to tenths of a dB. No playback samples or benchmark clip names enter the synthesis engine.

## Calibration results

The 79 isolated recordings include material from the original held split. We used those recordings to tune the models. These are calibration scores. New recordings are needed for independent validation. Rock and jazz use resized versions of the studio modes. Their accuracy remains unmeasured.

| Kit | Notes | Mean before | Mean after | Below 0.02 before → after |
|---|---:|---:|---:|---:|
| studio_kit | 25 | 0.04992 | 0.01139 | 6 → 22 |
| metal_kit | 27 | 0.04652 | 0.00809 | 11 → 24 |
| extreme_kit | 27 | 0.05086 | 0.01181 | 6 → 23 |
| All | 79 | 0.04908 | 0.01040 | 23 → 69 |
| held | 20 | 0.06270 | 0.01092 | 2 → 17 |

## Remaining misses

- studio_kit · 07_snare_radial_cc1_000_center · 0.03919
- studio_kit · 08_snare_radial_cc1_064_mid · 0.051046
- studio_kit · 09_snare_radial_cc1_127_edge · 0.052569
- metal_kit · 08_snare_radial_cc1_000_center · 0.030487
- metal_kit · 09_snare_radial_cc1_064_mid · 0.033712
- metal_kit · 10_snare_radial_cc1_127_edge · 0.024309
- extreme_kit · 08_snare_radial_cc1_000_center · 0.028133
- extreme_kit · 09_snare_radial_cc1_064_mid · 0.052996
- extreme_kit · 10_snare_radial_cc1_127_edge · 0.061574
- extreme_kit · 24_cymbal_crash1_m49_v110 · 0.034973

All seven drum tests passed, including the five-kit controls and dynamics sweeps. Reproduce from the repository root with the local references and saved baseline.

```sh
cargo test --release --lib drums::
cargo build --release --bin pms_bench
uv run --with numpy python tools/bench/tone_distance.py out/resonance/previous /tmp/kit-previous.csv --ids studio_kit metal_kit extreme_kit
uv run --with numpy python tools/bench/tone_distance.py target/release/pms_bench /tmp/kit-compare.csv --baseline /tmp/kit-previous.csv --ids studio_kit metal_kit extreme_kit
```
