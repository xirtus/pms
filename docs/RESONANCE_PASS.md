# Moan · resonance and attack revisions

December 13, 2026 · [Listening desk](../out/studio-pass/listen/index.html) · [100-program breakdown](measurements/resonance-programs.csv) · [All comparisons](measurements/resonance-notes.csv) · [Previous build](VOICE_PASS.md)

**544 of 900 matched notes now fall below 0.02**, up from 162. Mean distance fell from 0.17410 to 0.09680. Thirteen programs clear the threshold on every matched note. Thirty-five clear it on average. Of the 63 programs with matched note recordings, 61 improved on average and two stayed unchanged. Fifty individual notes worsened, 19 by more than 0.002.

The [measurement](VOICE_PASS.md#how-to-read-002) is half the absolute difference summed across 48 normalized mel-band energy shares. A note can score well and still have incorrect timing, dynamics, articulation or stereo image. The fit uses available recordings including historical held notes. These are calibration results. The 900 scores and the listening desk answer different questions. The desk plays one gesture per instrument, frequently a different take from those in the score.

## Didgeridoo

[Hear the original, previous and revised calls](../out/studio-pass/listen/didgeridoo-compare.wav) starting at 0, 6.05 and 12.10 seconds. Keep the reference clips local. I used the same 14.176-second Audio Hijack recording as the [previous analysis](measurements/warble.md).

The previous pickup lacked the low resonance around 75 Hz and had too much energy near 200–225 Hz. The [extractor](../tools/bench/warble_tracks.py) now follows ten low modes with a longer window, plus 24 upper tracks extending to 10.5 kHz. The [synth](../src/didgeridoo.rs) crossfades the bore while the lips change position and generates the whistle and noise separately. It uses stored pitch and amplitude trajectories, without recorded waveform playback. CC13 moves the falsetto independently of the bore. The isolated drone was sample-identical. Other call types still use their earlier models.

| Measurement | Previous | Revised |
|---|---:|---:|
| Whole 5.5-second call, mono tone distance | .191107 | .012915 |
| Pickup, 50–550 Hz band error | 6.359 dB | 1.440 dB |
| Sustained, 50–550 Hz band error | 4.860 dB | 1.669 dB |
| Pickup, 550 Hz–12 kHz band error | 4.500 dB | 4.044 dB |
| Sustained, 550 Hz–12 kHz band error | 3.365 dB | 2.875 dB |
| Sustained dominant whistle peak error | 28.29 Hz | 21.78 Hz |

The call is a separate performance measurement. The existing generic didgeridoo single-note comparison remains in the CSV, unchanged. [Warble measurement script](../tools/bench/warble_check.py)

## Matched notes by family

| Family | Notes | Mean before → after | Below .02 before → after |
|---|---:|---:|---:|
| Basses | 127 | .08199 → .01872 | 25 → 96 |
| Free reeds, harmonica only | 24 | .22795 → .01761 | 0 → 18 |
| Pianos, honky-tonk only | 15 | .35595 → .11355 | 0 → 0 |
| World winds, erhu only | 21 | .38913 → .24424 | 0 → 0 |
| Strings | 86 | .05757 → .02024 | 27 → 69 |
| Brass | 119 | .13039 → .03161 | 11 → 86 |
| Reeds | 107 | .08080 → .01603 | 12 → 88 |
| Flutes | 43 | .05879 → .02102 | 15 → 37 |
| Plucked | 54 | .05943 → .02311 | 11 → 39 |
| Drums | 79 | .04908 → .01040 | 23 → 69 |
| Mallets | 90 | .25842 → .11329 | 35 → 35 |
| Organs | 27 | .21526 → .11926 | 0 → 3 |
| Historic keys | 108 | .55093 → .49887 | 3 → 4 |

Every measured note passed for alto and tenor trombones, both French horns, euphonium, bass and contrabass tubas, B-flat clarinet, tenor sax, oboe, English horn, Borealis Flute and guitar arpeggios. [Tenor sax](../out/studio-pass/listen/tenor_sax-compare.wav) averaged .00815 across ten notes. [Borealis](../out/studio-pass/listen/variflute-compare.wav) averaged .01383 across eight.

## What changed and what to listen for

The shared [radiation stage](../src/voicing.rs) interpolates 13 body-band gains by fingering and playing strength. The next stage corrects up to 16 partials through a minimum-phase filter. This can increase processing work during note changes. I kept Borealis's previous C5 response after checking its controller sweeps.

- [Basses and free reeds](measurements/bass-next.md) now account for stroke, plucking position, muting and reed pressure. Fretless and upright means remain .02116 and .04332. The harmonium improved on nine real recordings. Bandoneon worsened slightly on an approximate performance.
- [Honky-tonk](../out/studio-pass/listen/honky_tonk-compare.wav) and the worn concert grand apply measured bridge response to each string's modes at note creation so pedal-held notes preserve their own tone. The worn grand's mean fell from .38680 to .13656. Its recorded tuning differs. [MkIII electric piano](measurements/tine-next.md) reached .02126 on ten notes, with seven below target. [Pianet T](measurements/pianet-next.md) reached .04378 on ten. Check levels on existing projects.
- [World plucked instruments](measurements/plucked-next.md) improved on nine field excerpts, including [steel guitar](../out/studio-pass/listen/steel_guitar-compare.wav) at .01533 and [mandolin](../out/studio-pass/listen/mandolin-compare.wav) at .04659. The erhu C5 recording still needs a sounding-pitch check.
- [Kits](measurements/drums-next.md) have revised resonance weights and snare velocity transitions. Nine radial snare strokes and one crash still miss. **Bongo MIDI 60–65 and conga MIDI 60–64 now select the measured heads and strokes.** These keys previously followed a chromatic scale. Existing sequences may sound different. Their respective means fell from .41345 to .18072 and .60112 to .11270.
- [SYMP](measurements/analog-next.md) changes address Poly-5's startup fade, Monolith's opening pitch, and ladder response on four models. [VRIL](measurements/rig-next.md) changes cover eight amp voicings, six drives, the flanger and the studio compressor's limiter. Check parallel drive polarity, limiter recovery and existing preset levels. Cabinets, neural captures and other compressor modes were outside this revision. No hardware or commercial plug-in listening comparison was performed.

## Remaining evidence gaps

The [performance check](measurements/performance-next.csv) covers 392 phrases, sweeps and other gestures. It compares time-aligned mel levels within 55 dB of the reference maximum after removing one median gain offset. Mean absolute error fell from 5.2856 to 5.2055 dB. 265 improved, 122 worsened and five tied at report precision. Concert harp, J bass and baritone sax worsened on average. These performances provide a separate check on the isolated-note fit. They have been used in development.

The 351 proxy comparisons worsened from .25951 to .29258, largely because harmonium and bandoneon no longer use filters fitted to a Renaissance organ. The 62 different-condition comparisons improved from .25283 to .13492. The 26 field excerpts improved from .40410 to .30233. The 42 octave diagnostics stay separate. Xylophone and glockenspiel remain near .99 at the original labels. Verify octave conventions before changing playing pitch.

E-flat clarinet, Music Man, Wurlitzer, rock kit and jazz kit lack matching local takes. Other programs have only approximate or substitute material. Authentic matched performances across pitch, velocity and articulation are necessary to substantiate a 100-program result. [Reproduction instructions](../tools/bench/README.md#resonance-pass)
