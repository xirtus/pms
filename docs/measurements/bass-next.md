# Bass and free-reed calibration

December 13, 2026 · [Scripted comparisons](bass-reed-notes.csv) · [Field recordings](free-reed-notes.csv)

These are fits to the available recordings, including clips previously marked held. The distance measures normalized energy distribution over 48 mel bands. It cannot verify attack timing, output level, new playing techniques or listener preference.

## Scripted notes

| Program | Mean before | Mean after | Notes below 0.02 |
|---|---:|---:|---:|
| P Bass | .05628 | .00916 | 18/21 |
| J Bass | .07065 | .01323 | 16/21 |
| Violin Bass | .04676 | .00892 | 16/18 |
| Imperial 6 | .10525 | .01918 | 18/24 |
| Fretless | .08202 | .02116 | 17/26 |
| Upright | .13214 | .04332 | 11/17 |
| **Six recorded basses** | **.08199** | **.01872** | **96/127** |
| Chromatic harmonica | .22795 | .01761 | 18/24 |

[The bass model](../../src/bass.rs) now reads out the lowest eight string modes using a [stroke-specific radiation model](../../src/bass_radiation.rs). I estimated gains from the square root of partial energy ratios in 8,192-sample spectra, regularizing low-energy partials and limiting the gains to 0.28–3.0. Each pluck interpolates over pitch, velocity, palm muting and plucking position. The output weights stay constant through slides and leave string motion, contact forces and upper modes intact. Music Man has no matching local source and retains its existing response. Upright D2 harmonics and A1 slaps still differ most.

[Harmonica pressure regulation](../../src/freereed.rs) keeps a soft draw speaking while breath sets radiated amplitude. The revised chromatic reeds sag less under pressure and still take pitch bends. [Per-reed response](../../src/freereed_voicing.rs) includes the missing G5 and C6 calibration points. The three scripted velocities share reference tone for each pitch, so additional independently performed dynamics are needed.

## Free-reed recordings

| Source | Excerpts | Mean before | Mean after |
|---|---:|---:|---:|
| Button accordion | 7 | .43765 | .26843 |
| Hohner chromatic harmonica | 7 | .22077 | .05400 |
| Pump harmonium | 9 | .64645 | .05336 |
| Bandoneon performance | 1 | .61901 | .62470 |

The accordion gives the 16-foot rank more weight and reduces the upper octave in the master register. Six of seven notes improved. C5 regressed from .228 to .367. The pump harmonium now follows the nine actual reed recordings. The bandoneon blends a paired octave and light four-cent beating. The available performance does not isolate a C4, and the approximate score worsened. A matching single-note recording is needed.

Both instruments previously had output filters fitted to a Renaissance pipe-organ substitute. Removing those filters raised the distance to that substitute from .09244 to .53486 for harmonium and .12729 to .38219 for bandoneon. These rows remain visible in the scripted CSV.

## Reproduce

Use the preceding and current release executables with the local reference folders. The [field script](../../tools/bench/free_reed_notes.py) compares the first active second at MIDI velocity 90. The harmonica field takes sound an octave above their filename labels. These excerpts overlap the scripted harmonica sources.

```sh
uv run --with numpy python tools/bench/free_reed_notes.py "$OLD_BENCH" target/release/pms_bench
uv run --with numpy python tools/bench/tone_distance.py target/release/pms_bench /tmp/family.csv --ids p_bass j_bass violin_bass fretless upright imperial6 harmonica accordion bandoneon reed_organ
cargo test --release --lib -- bass::tests freereed::tests
```

All 14 family tests passed in an optimized Rust test build. The new tests check register crossfades and modal gain bounds between measurements.
