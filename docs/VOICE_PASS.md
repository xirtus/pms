# Moan instrument and effects listening report

December 13, 2026 · [Listening desk](../out/studio-pass/listen/index.html) · [Per-recording results](measurements/tone-distance.csv) · [Earlier collection pass](COLLECTION_PASS.md) · [Gemini and Claude workflow](STUDIO_QUALITY_REPORT.md)

See the [subsequent resonance pass](RESONANCE_PASS.md) for updated results and listening desk.

**162 of 900 catalog-matched notes scored below 0.02**, up from 157. Mean distance fell from 0.17816 to 0.17410. The goal remains open. Borealis Flute averaged 0.01610, with seven of eight notes below the threshold. C4 still measured 0.03239.

The local desk compares 100 PMS programs. It includes reference excerpts for 95, some approximate. Keep the recordings local. The following files play the source, previous build and current build in order, with playback levels adjusted.

- [Didgeridoo falsetto](../out/studio-pass/voice-pass/didgeridoo-compare.wav) · Listen for the high whistle rising out of the drone.
- [Borealis Flute](../out/studio-pass/voice-pass/variflute-compare.wav) · Listen for the change of register after the initial pressure rise.
- [Tenor sax](../out/studio-pass/voice-pass/tenor_sax-compare.wav) · Compare the high harmonics as the note settles.

## How to read 0.02

I chose total variation distance between the recording and render's normalized energy profiles. The [measurement script](../tools/bench/tone_distance.py) averages stereo power, integrates 48 mel bands from 35 Hz to 16 kHz over a note using 2,048-sample Hann windows at 480-sample intervals, and takes half the sum of absolute differences in band shares. Zero means identical shares and one means no overlap. A score under 0.02 says little about timing, loudness, articulation, stereo placement or perceived realism. Two performances with very different attacks can have identical scores.

The 900 notes cover 63 programs and weight each clip equally. The original manifest splits are preserved. Some designated held recordings informed revisions, including the flute and tenor. These results measure calibration. Independent validation needs new, unseen performances. [Reproduction commands](../tools/bench/README.md#voice-pass)

### Catalog-matched notes in the designated held split

| Family | Notes | Mean before | Mean after | Below 0.02 before → after |
|---|---:|---:|---:|---:|
| Basses | 30 | .07444 | .06489 | 10 → 9 |
| Free reeds, harmonica only | 6 | .32811 | .30283 | 0 → 0 |
| World winds, erhu only | 5 | .59387 | .60646 | 0 → 0 |
| Pianos, honky-tonk only | 4 | .33138 | .33149 | 0 → 0 |
| Flutes | 10 | .12184 | .04324 | 3 → 4 |
| Reeds | 26 | .07318 | .07302 | 2 → 4 |
| Strings | 20 | .06333 | .05108 | 5 → 7 |
| Plucked | 14 | .05434 | .05395 | 4 → 4 |
| Brass | 29 | .11911 | .12255 | 3 → 2 |
| Mallets | 22 | .30379 | .30812 | 7 → 7 |
| Organs | 7 | .28516 | .29028 | 0 → 0 |
| Historic keys | 27 | .53202 | .52607 | 1 → 1 |
| Drums | 20 | .06270 | .06270 | 2 → 2 |
| **Combined** | **220** | **.18817** | **.18205** | **37 → 40** |

The remaining 413 scripted comparisons use substitute recordings (351) or different conditions (62). Their held means worsened from .27466 to .27647 and .24662 to .24707 respectively. Separately, 26 approximate field excerpts averaged .49293 → .40410 over the first active second, shortened to 450 ms for banjo. Five programs lack a matching local take altogether, including E-flat clarinet, Music Man, Wurlitzer and the rock and jazz kits.

The 42 additional xylophone and glockenspiel rows test an octave shift because recordings sound above the MIDI labels. They are diagnostic only. The table retains original pitches. Verify sounding pitches for these sets, harmonica and erhu before fitting more filters.

## Basses, free reeds, world instruments and keys

- **Basses.** Revised the [frequency response and stereo width](../src/voicing.rs). All six recorded basses improved on their respective held means. Fretless fell from .0952 to .0612 and violin bass from .0488 to .0389. Across all 127 bass notes the mean fell from .09047 to .08199. Music Man inherits the J bass correction without independent confirmation.
- **Free reeds.** [Rank balance and attack](../src/freereed.rs) changed for accordion, harmonica and harmonium. Bandoneon transitions more smoothly through the register boundary. The approximate accordion score fell from .668 to .576. Harmonica's separate log-spectrum error rose from 6.529 to 6.965 dB despite the improvement in normalized energy.
- **World instruments.** Changes to [excitation, string damping and sympathetic resonance](../src/world_plucked.rs) reduced mean distance on eight approximate excerpts from .6291 to .3715. Twelve-string guitar fell from .769 to .231 and oud from .381 to .168. Guzheng remains at .699. [World winds and hand drums](measurements/world-winds.md) improved on 32 of 34 approximate eight-band comparisons. Erhu regressed on the scripted notes above. Unknown fingering, chords, tuning and velocity limit field comparisons.
- **Pianos.** [Seven piano models](measurements/piano-voice.md) received changes to damping, sustain or release. Tine electric decay error at 1.1 seconds fell from 12.16 to 2.406 dB across ten MkIII calibration notes, with no separate validation takes. The separate scripted log-spectrum scores improved on five models, several with substitute sources. Long pedaled chords can accumulate more energy. The honky-tonk result above shows why these measures need separate review.
- **Other voices.** Historic keys integrate strike timing between samples. Celesta decay and steelpan attack changed. Of 100 selected desk excerpts, 91 changed. The other nine need specific gestures to expose the edits. Try velocity 1–19 on the five kits, C6 over the Mago and Acid drones, a bandoneon register sweep around .33 and tonewheel drive from zero to .15.

## Expressive controls

[Borealis Flute](measurements/flute-voice.md) retains the old internal program ID. Hold C5 and raise CC11 above 118 to move from about 523 to 785 Hz. Use CC80 for manual control. **Send CC84 = 0 before old automation** to restore the classic controller mapping and suppress automatic register changes. The new full-pressure test covers 44 fingerings. The steady pitch test uses classic mode at fortissimo.

[Tenor sax and ten other reeds](measurements/reed-voice.md) gained breath and jaw motion. Tenor's ten-note mean fell from .05201 to .04172, with two notes under .02. Its separate harmonic error worsened from .822 to 1.070 dB. [Brass motion](measurements/brass-voice.md) also changed across 15 instruments, with higher mean tone distance on the designated split.

[Didgeridoo](measurements/warble.md) builds on the earlier v16–18 work. The 14.176-second Audio Hijack recording guided 16 moving peaks and breath bands synthesized over the live drone. The drone-only render stayed identical. Sustained whistle peak error fell from 48.22 to 28.29 Hz. The other five call types retain the previous model.

## SYMP, VRIL and verification

[SYMP](measurements/symp-voice.md) has quieter saturator tails, revised modulation and delay interpolation, and MIDI volume fixes. The fixed gesture changed on 67 of 71 instruments and 12 of 12 effects. [VRIL](measurements/vril-voice.md) includes optical compression, flanging, tremolo, limiter and pedal changes. All 457 preset probes completed without clipping or nonfinite samples. **153 presets shifted by at least 1 dB RMS**, including a 10.46 dB drop on WS Crunch. Check existing mixes at matched loudness. Individual amp, cabinet, neural and restoration models still need separate work.

All 147 PMS release library tests passed. The studio loaded 100 programs with the rebuilt WASM. Moan's hosted aftertouch test passed. Both local Apple Silicon CLAP bundles passed signature verification. CLAP is a plug-in format that lets a compatible host load the PMS instrument and send notes and expression. The bundles remain uninstalled. No blind listening comparison establishes parity with commercial instruments or effects.
