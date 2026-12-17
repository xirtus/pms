# Strings, basses and plucked instruments

The [suite](../../src/suite.rs) has eight bowed string, seven bass, four harp/guitar and eight world plucked programs. The scripts include performances for the eight bowed programs, six basses, and all four harp/guitar programs. Musicman lacks a dedicated script in this set. Section violin and cello have [capture defects](../../tools/bench/README.md) so their measurements need separate review.

The strongest actionable issue was in the [world plucked waveguide](../../src/world_plucked.rs). Low guitar E sounded more than half a semitone sharp. The sitar kept oscillating after note-off. Changes here affect all eight world plucked programs. The bowed, bass and classical plucked voices were untouched.

## Why it happened

The loop delay accounted for the lowpass and dispersive filters but omitted the phase lead of the DC blocker. Its high-frequency gain also exceeded unity. The revised calculation compensates both effects and lowers the internal blocker from 18 to 2 Hz to limit relative detuning of upper partials. The final output still has a separate 16 Hz blocker.

The jawari bridge's feedback saturator had a small-signal gain greater than one. A quiet string could gain energy indefinitely. Its normalized feedback now has unit slope at zero and dissipates energy as the excursion increases. The brighter pickup response remains outside the feedback loop. The sitar output trim went from 0.20 to 0.40 to recover some pluck level. Existing performances may sound substantially quieter as the drone disappears.

## Controlled comparison

Both 48 kHz release binaries used seed 2026, velocity 90, two seconds held and five seconds released, with default settings. The baseline was built from PMS Education revision `4a1c47f`. For each note, measure the strongest peak within 6% of nominal frequency over 100–500 ms. Use a Hann window, stereo power sum, 262144-point FFT and parabolic interpolation of log power. Mean absolute pitch error across these 24 observations fell **from 19.66 to 1.47 cents**, calculated from per-note values rounded to 0.1 cent. This test targets equal temperament. Course detuning is intentional.

| Program | MIDI notes | Worst absolute error before → after, cents |
|---|---|---:|
| Steel guitar | 40, 60, 84 | 56.7 → 0.2 |
| Twelve-string | 40, 60, 84 | 57.0 → 6.5 |
| Oud | 41, 57, 79 | 53.7 → 5.3 |
| Mandolin | 55, 73, 93 | 21.7 → 3.3 |
| Sitar | 45, 60, 84 | 12.1 → 4.4 |
| Koto | 48, 66, 86 | 36.7 → 0.5 |
| Guzheng | 43, 67, 91 | 49.2 → 1.5 |
| Banjo | 50, 68, 86 | 29.1 → 2.0 |

Sitar A2 measured **−15.2 → −71.5 dBFS RMS** in the last 500 ms. Both debug and release runs of `cargo test --lib world_plucked::tests` passed all seven tests, including new checks of E2 tuning at 44.1/48/96 kHz and sitar release at default and maximum buzz.

## Separate check against actual instrument recordings

The [world plucked archive](../../ref/world_plucked/SOURCES.md) contains 37 recordings, including full performances without timed MIDI. After freezing the model changes, I selected 11 excerpts with identifiable stable partials. The pitch, gesture and onset reconstructions below are approximations. The comparison cannot establish timbre parity. Neither the proxy scores nor the named recording excerpts were used to fit response curves.

For each row, the model plays the listed notes together at velocity 90. Compare one second from the indicated recording offset and the start of the generated signal, except 450 ms for banjo to avoid the next note. Measure the listed partial over 100–400 ms by the same FFT method. Envelope error is the mean absolute difference of 50 ms stereo RMS levels in dB after matching each clip's first 250 ms RMS. Paths are relative to `ref/world_plucked/`.

| File stem | Start, s | MIDI | Reference partial, Hz | Absolute error, cents | Envelope error, dB |
|---|---:|---|---:|---:|---:|
| steel_guitar/steel_pluck_single | 0.09 | 40 | H1 81.92 | 66.97 → 10.51 | 4.14 → 4.00 |
| steel_guitar/steel_g_pluck | 0 | 55 | H1 196.03 | 24.72 → 0.32 | 1.71 → 2.04 |
| twelve_string/12str_eb | 0.16 | 40, bend −1 semitone | H1 77.64 | 63.12 → 3.11 | 2.71 → 2.79 |
| banjo/banjo_notes | 0.40 | 63 | H1 311.24 | 12.37 → 0.00 | 1.48 → 1.00 |
| mandolin/mandolin_g_chord | 0.05 | 62, 67, 71, 79 | D4 291.70 | 30.33 → 13.76 | 12.65 → 13.40 |
| sitar/sitar_01 | 0.05 | 52, bend +0.45 semitone | H2 338.91 | 1.75 → 3.79 | 10.15 → 3.13 |
| koto/koto_c2_c6 | 48.00 | 48 | H2 264.25 | 7.81 → 20.49 | 2.32 → 3.39 |
| guzheng/guzheng_single_note | 0.06 | 57 | H2 438.34 | 12.38 → 5.48 | 3.25 → 7.52 |
| oud/oud_g2 | 0.04 | 43 | H1 97.80 | 52.05 → 4.06 | 1.50 → 1.63 |
| oud/oud_a2 | 0.04 | 45 | H1 108.56 | 67.19 → 23.74 | 4.92 → 3.35 |
| oud/oud_c3 | 0.02 | 48 | H1 129.54 | 54.65 → 18.02 | 7.29 → 5.92 |

Nine partials moved closer to the recordings. Median absolute error fell from 30.33 to 5.48 cents. Envelope results were mixed, with a mean change from 4.74 to 4.38 dB and median from 3.25 to 3.35 dB. Guzheng decay and mandolin strumming need follow-up. Koto and sitar pitch estimates moved farther from those particular recordings. Concert tuning, playing style and room acoustics differ between takes.

## Historical proxy comparison

The four current SFZ manifests in this family are different instruments. I ran the same bench on both renders with the early plucked window (60–750 ms), 16 training clips for gain/tuning only and five held-out clips per ID. The window was selected explicitly by using the plucked family for these four IDs in the evaluation process. The historical bench fallback can use a later sustained window. These results only measure distance from the listed proxy.

| Program | Actual SFZ | Held-out spectrum, dB | Held-out harmonic error, dB |
|---|---|---:|---:|
| Banjo | [Folk Harp](../../ref/banjo/SOURCES.md) | 3.734 → 3.952 | 5.437 → 5.385 |
| Sitar | [Strumstick](../../ref/sitar/SOURCES.md) | 9.129 → 5.357 | 6.483 → 9.546 |
| Koto | [Dan Tranh](../../ref/koto/SOURCES.md) | 4.261 → 3.563 | 5.254 → 5.600 |
| Guzheng | [Dan Tranh](../../ref/guzheng/SOURCES.md) | 4.238 → 3.758 | 6.344 → 7.290 |

No excess clicks were reported in these held-out sets. Real pitch and release checks take precedence over chasing a proxy harmonic score. Next, collect timed, isolated notes and matched articulations of each named instrument at multiple dynamics and preserve unseen performances for blind comparisons.
