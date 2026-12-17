# Harpsichord, timpani, bars and thumb piano

[Note measurements](historic-next.csv) · [Modal engine](../../src/historic_keys.rs) · [Radiation curves](../../src/historic_radiation.rs)

The new response weights each vibrating mode at the strike. Its gains interpolate in decibels between sounding keys and between three velocities. Each voice keeps its gains through pitch bends, glissandos and overlapping notes. The fit uses the existing recordings, including historical held clips. It measures calibration on these takes. Fresh performances are needed to test generalization.

| Instrument and pitch map | Mean before | Mean after | Improved | Below 0.02 |
|---|---:|---:|---:|---:|
| Harpsichord | .09689 | .02825 | 27/27 | 12/27 |
| Timpani | .33489 | .08279 | 15/15 | 2/15 |
| Kalimba | .19485 | .06356 | 21/24 | 4/24 |
| Xylophone, MIDI labels | .99115 | .99615 | 7/24 | 0/24 |
| Glockenspiel, MIDI labels | .98746 | .94752 | 14/18 | 0/18 |
| Xylophone, diagnostic +12 | .22181 | .09019 | 20/24 | 0/24 |
| Glockenspiel, diagnostic +12 | .43665 | .11454 | 18/18 | 0/18 |

## What changed

The harpsichord model compensates both the eight-foot and four-foot choirs. Its treble partials had often overwhelmed the fundamental. Timpani previously drove the kettle close to its own fundamental with excessive energy, masking the fifth and octave. The new continuous coupling scales inversely with sample rate. Check existing timpani levels. Average RMS across these 15 strikes fell from about .198 to .079. The kalimba's upper cantilever modes and wood resonances now vary in strength with each tine.

The xylophone's low bars now ring with a higher third bending ratio. The glockenspiel's flexural ratios vary with bar length. For both, the recorded fundamentals lie one octave above the MIDI labels. At velocity 80 the xylophone C4 recording rings near 527 Hz and the glockenspiel C5 near 1,054 Hz. The +12 diagnostic transposes the model before comparison, preserving the original scores above. The ordinary playing map still uses concert pitch. A remaining mismatch comes from tuning differences within the recorded bars.

## Verification

All five historical keyboard tests passed, including pitch, wear and polyphonic gesture checks. The scoring executable was built in release mode with LTO disabled and 16 codegen units. The original snapshot was the resonance pass.

```sh
cargo test --release --lib historic_keys::tests
uv run --with numpy python tools/bench/tone_distance.py target/release/pms_bench /tmp/historic.csv --ids harpsichord timpani kalimba xylophone glockenspiel
```
