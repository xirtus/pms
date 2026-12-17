# Brass sustain and E-flat flugelhorn

[Play the local E-flat flugelhorn comparison](../../out/studio-pass/brass-voice/eb-flugelhorn-dynamics.wav). Each group plays B-flat at soft, medium and loud dynamics. The capture begins at 0 s, the previous model at 6.6 s and the revised model at 13.2 s. All three notes in a group use the same gain, calibrated from the middle note. Keep capture excerpts local.

## Changes

All 15 [brass voices](../../src/trumpet.rs) now use small, independent lip and pressure corrections through the physical model. The timing comes from the same seeded motion generator as [the reeds](reed-voice.md). Here the model adjusts the tuning of the lip and bore together and varies pressure at the aperture. The variation fades in after articulation, stays independent of periodic vibrato and increases with lower air support. Lower brass and horns use smaller excursions where the measured voices already moved more.

The E-flat flugelhorn also has a softer bell response. The old model had excess upper partials and a bright noise floor. Shifting the high shelf from 1050 to 1700 Hz and lowering its gain by 4 dB reduced excess treble. Held-out spectral error fell from 4.211 to 3.973 dB, held-out harmonic error from 3.895 to 3.699 dB and performance spectral error from 4.763 to 4.340 dB.

## What the measurements show

[119 individual notes](brass-motion.csv) · [167 scripted comparisons by instrument](brass-comparison.csv)

The [motion analysis](../../tools/bench/reed_motion.py) uses the same method as the reed study, over 720 ms beginning 320 ms after note-on. The shorter interval keeps early releases out of the analysis. At seed 2026 the mean absolute error in pitch variation decreased for all 15 instruments. Median pitch variation across notes rose from 0.824 to 2.018 cents against 2.447 cents in the references.

| Set | Pitch movement error in cents | Level movement error in dB |
|---|---:|---:|
| All 119 notes | 3.548 → 2.748 | 0.575 → 0.505 |
| 29 held-out notes | 3.260 → 2.419 | 0.782 → 0.718 |
| Tenor trombone | 1.498 → 0.480 | 0.262 → 0.159 |
| E-flat flugelhorn | 1.548 → 0.392 | 0.434 → 0.353 |

Strict held-out spectral error improved for seven instruments. The other eight regressed by up to 0.045 dB. Average held-out harmonic error across instruments rose from 3.178 to 3.187 dB. No excess clicks were measured. All seven brass tests passed, including pitch checks at three dynamics, pressure response, transitions, mutes and wear.

**Source limitation.** The three trumpet and B-flat flugelhorn collections showed 8–17 cents of median pitch motion compared with about two cents in the other recordings. Some also have irregular sidebands. The cause is uncertain. These voices use conservative excursions based on the cleaner captures. Re-record sustained notes before fitting the irregularities. Trumpet spectral and harmonic errors remain high.

```sh
cargo test --release --lib trumpet::tests
uv run --with numpy python tools/bench/reed_motion.py "$OLD_BENCH" target/release/pms_bench --brass
```
