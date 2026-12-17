# PMS phrase preparation and calibration

December 13, 2026 · [Play the musical phrases](../../out/showcase/index.html) · [Earlier matched notes](calls-notes.csv) · [Overlapping-note stress sweep](phrase-stress.csv)

## What changed

[The radiation model](../../src/phrase_radiation.rs) now follows pitch and playing strength on 41 programs. A cascade of fixed-pole resonators uses 39 center frequencies from 62 Hz to 12.3 kHz. The gains settle with a 6 ms time constant. Changes interpolate between nearby fingerings and diminish away from measured pitches. Bass techniques and piano pedal positions have separate response groups. When notes overlap, the extra correction relaxes toward neutral so the last note cannot impose its full response on an entire chord.

Two excitation changes go beyond spectral shaping.

- The [harmonica](../../src/freereed.rs) couples the top reeds to a modeled 8.12 kHz cover resonance. Energy extracted around the fifth harmonic drives an inharmonic mode. This approximates a high partial in the reference. Its physical cause hasn't been independently established.
- The [erhu](../../src/world_winds.rs) feeds asymmetric bridge motion into a resonant membrane centered around 1.565 kHz. The G5 comparison at velocity 40 fell from .2955 to .0965. At MIDI 72 the target emphasizes approximately 1055, 2112 and 3169 Hz. The synthesized fundamental is near 523 Hz. Review the target's fingering or harmonic technique before changing the pitch map.

## Unchanged comparison protocol

[All 1,381 comparisons](phrase-notes.csv) · [Program results by source](phrase-programs.csv)

| Family | Previous passes | Current passes | Mean distance |
|---|---:|---:|---:|
| Basses | 96/127 | 122/127 | 0.01872 → 0.00708 |
| Brass | 86/119 | 93/119 | 0.03161 → 0.01754 |
| Free reeds | 18/24 | 24/24 | 0.01761 → 0.01206 |
| World winds | 0/21 | 2/21 | 0.24424 → 0.19981 |
| Pianos | 0/15 | 12/15 | 0.11355 → 0.01152 |
| Reeds | 88/107 | 98/107 | 0.01603 → 0.01243 |
| Strings | 69/86 | 75/86 | 0.02024 → 0.01725 |
| Flutes | 37/43 | 37/43 | 0.02102 → 0.02034 |
| Plucked | 39/54 | 41/54 | 0.02311 → 0.02018 |
| Mallets | 35/90 | 41/90 | 0.11329 → 0.05873 |
| Historic keys | 18/108 | 34/108 | 0.41197 → 0.40180 |
| Organs | 3/27 | 3/27 | 0.11926 → 0.09817 |
| Drums | 69/79 | 69/79 | 0.01040 → 0.01040 |
| All matched | 558/900 | 651/900 | 0.08637 → 0.07175 |

249 comparisons remain at or above .02. Of 253 changed distances, 251 improved. Every earlier pass remained below target. Two comparisons worsened.

| Instrument | Clip | Before | After |
|---|---|---:|---:|
| alto_sax | vel-soft | 0.067863 | 0.068148 |
| timpani | note052_v080 | 0.040193 | 0.040195 |

The comparison uses [the same 48-band stereo energy metric](../../tools/bench/tone_distance.py). These are **calibration measurements**. The fit used historical held recordings as well as training recordings. Some reference takes share the same pitch and pressure but differ audibly. The response averages shared coordinates and discards trial adjustments that worsened a take by more than .0005, except the piano and erhu which changed models after the trial. This metric does not establish realism, transient matching, pitch accuracy or loudness balance on new music.

## Phrase safety and limitations

An [additional sweep](../../tools/bench/phrase_stress.py) plays eight changing notes per program at seed 3571, with both gaps and overlaps. All 41 produced finite stereo audio. The first trial hit the .99 ceiling on both harpsichord and timpani. A fixed gain adjustment before the soft knee reduced the harpsichord maximum sample step from 1.245 to .448, below the original .999. Its peak fell to .939 and its RMS dropped 8.74 dB relative to the earlier build. Timpani RMS fell 1.58 dB, with the loudest hit still reaching .99. Check the balance in existing projects. Individual cascaded responses can exceed the per-section gain bounds. The largest modeled boost at an anchor was +21.2 dB in a narrow band on timpani. Timing, articulation and balance still require listening to the phrases.

All 18 targeted Rust tests passed. These included expression sweeps at 32, 44.1, 48 and 96 kHz, reset, overlap, pitch and control checks.

## Reproduction

The [fit script](../../tools/bench/phrase_radiation.py) takes the earlier executable, an empty scratch directory and the [first trial scores](phrase-trial.csv). It writes [the gain tables](../../src/phrase_curves.rs). Use a separate checkout to rerun the fit. It needs the existing local recordings. Only model coefficients ship with the code.

```sh
uv run --with numpy --with scipy python tools/bench/phrase_radiation.py out/call-pass/current /tmp/pms-phrase-fit docs/measurements/phrase-trial.csv
cargo build --release --bin pms_bench
uv run --with numpy python tools/bench/tone_distance.py target/release/pms_bench /tmp/pms-phrase.csv
uv run --with numpy python tools/bench/phrase_stress.py out/call-pass/current target/release/pms_bench /tmp/pms-stress.csv
python3 tools/bench/resonance_report.py /tmp/pms-phrase.csv phrase
cargo test --release --lib -- phrase_radiation::tests freereed::tests world_winds::tests voicing::calibration_tests
```
