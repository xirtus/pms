# Reed sustain and tenor saxophone

[Play the local tenor dynamics comparison](../../out/studio-pass/reed-voice/tenor-dynamics.wav). Listen to soft, medium and loud B-flats in three groups. The capture starts at 0 s, the previous model at 7.8 s and the revised model at 15.6 s. Each group uses one gain determined by its middle note. This preserves the change in level between dynamics. The soft note is a holdout. Keep the recording local.

## What changed

All eleven [reed voices](../../src/reed.rs) now vary the bore pitch target and radiated level independently of vibrato. Two seeded trajectories with smooth, irregular transitions simulate small jaw and diaphragm corrections. The pitch servo follows these corrections. The mechanical clicks stay separate from the pressure variation. **CC83** controls this motion. Zero removes it, the default is half scale and full scale doubles it. The control is appended after existing parameters. E-flat clarinet shares B-flat clarinet's settings because it lacks a dedicated reference.

The tenor had excess stereo side energy and noise at high pressure. Its revised lateral reflections are quieter, its turbulence decreases as breath pressure rises and its expression curve gives more space to quiet playing. With medium-note level matched, CC11 values from 10 to 127 now span 27.7 dB at MIDI 58, up from 23.3 dB. The tested pressure steps remained monotonic at MIDI 58 and 60.

| Tenor comparison | Before | After |
|---|---:|---:|
| Held-out spectral error, two notes | 3.442 dB | 2.881 dB |
| Level error, ten notes | 1.392 dB | 0.928 dB |
| Envelope error | 2.769 dB | 2.512 dB |
| Side to mid error | 3.522 dB | 2.525 dB |
| Held-out harmonic error | 0.822 dB | 1.070 dB |
| Performance spectral error | 4.291 dB | 4.120 dB |

The harmonic score regressed. The final revision also restores the upper-register third and fourth partials and reduces excess high harmonics at higher breath pressure in the middle register. This improved the phrase score. The movement tests and dynamics reel below describe the initial breath model before this final voicing change. The [latest comparison](../../out/studio-pass/voice-pass/tenor_sax-compare.wav) uses the final voicing. In the tenor legato capture, the final note is already fading noticeably around 3.84 s. The script holds it until 4.436 s. Recheck that alignment before fitting release times. The source and script were left intact.

## Measuring movement

[107 single notes across ten captured instruments](reed-motion.csv). For each note, the [measurement tool](../../tools/bench/reed_motion.py) analyzes 840 ms starting 400 ms after note-on. It measures the first eight partials in 80 ms Hann windows every 20 ms. Pitch motion is the power-weighted average of each partial's local pitch standard deviation. Level motion is the standard deviation of summed partial power in dB. The following values are mean absolute differences from each recording's movement. They measure the amount of variation, independent of its timing.

| Set | Pitch movement error in cents | Level movement error in dB |
|---|---:|---:|
| All 107 notes | 0.910 → 0.326 | 0.324 → 0.247 |
| 26 held-out notes | 0.845 → 0.314 | 0.364 → 0.285 |
| Same holdouts with seed 71 | 0.827 → 0.282 | 0.366 → 0.259 |
| Tenor, all ten notes | 1.013 → 0.555 | 0.462 → 0.391 |

Pitch and level movement error improved in every captured reed family member at seed 2026. Across [224 scripted clips](reed-comparison.csv), strict spectral holdouts improved for four of ten instruments and worsened by up to 0.069 dB on the other six. No excess clicks appeared. A recording's natural motion will rarely synchronize with the model's seeded motion. Check both the audible phrasing and the long-term spectral balance.

Run the following from the PMS checkout with a saved prior release binary. The reed tests passed, including the full range at three dynamics.

```sh
cargo test --release --lib reed::tests
uv run --with numpy python tools/bench/reed_motion.py "$OLD_BENCH" target/release/pms_bench
```
