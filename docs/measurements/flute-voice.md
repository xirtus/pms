# Borealis Flute and the flute family

December 13, 2026 · [Engine](../../src/flute.rs) · [MIDI performances](../../tools/bench/manifests/flutes.json)

**Hold C5 and raise CC11 past 118.** The note first sounds around 523 Hz. After sustained pressure a second resonance takes over around 785 Hz. Ease back to return to the original fingering. The same interaction responds to upward lip bends. CC80 gives direct control over the blend. Keep the bore open for this gesture.

Local comparisons play the recording first, then the preceding build, then the revised model. Each part is adjusted independently for RMS and peak headroom.

[Fortissimo](../../out/studio-pass/borealis/dyn-ff.wav) · [Swell](../../out/studio-pass/borealis/swell.wav) · [Bend](../../out/studio-pass/borealis/pitch-bend.wav) · [Flutter](../../out/studio-pass/borealis/cc21-sweep.wav) · [Edge](../../out/studio-pass/borealis/cc23-sweep.wav) · [Legato](../../out/studio-pass/borealis/legato-phrase.wav) · [Vibrato](../../out/studio-pass/borealis/vibrato.wav)

## Controls and compatibility

Borealis Flute is the new catalog and studio name. The previous internal ID, MIDI program and existing NRPN slots remain valid. Existing automation using raw CC numbers can sound different. **Send CC84 at zero before playback for the previous CC assignments and to suppress the automatic third mode.** Nonzero CC84 selects the adaptive map and sets the maximum automatic blend. The default is 127. Map changes do not zero techniques already engaged.

| Technique | Adaptive | Classic |
|---|---:|---:|
| Flutter tongue | 21 | 20 |
| Growl | 81 | 21 |
| Jet edge offset | 23 | 82 |
| Breath noise | 83 | 23 |
| Overblow | 79 | 26 |
| Direct third mode | 80 | 80 |
| Formant, key noise | 22, 24 | 22, 24 |

The adaptive assignments follow the observed captures. CC21 produced sidebands about 26 Hz either side of the tone. CC23 lifted the second harmonic by roughly 11 dB. Neither CC20 nor CC26 produced the flutter or octave jump expected from the other flutes. This accounts for part of the improvement on those two sweeps. The moves to 79, 81 and 83 are local design choices.

The extra mode tracks the energy of the existing waveguide and radiates through its body filters. Delayed onset and release create different transition thresholds on the rising and falling strokes. Upper partials fade before the output Nyquist limit. This is a hybrid modal approximation. It cannot reproduce every unstable split tone or alternate fingering from the recordings.

## Measured changes

The same 123 scripted clips ran through the release benchmark with seed 2026 and strict gain calibration. Values show mean spectral error in dB before and after the pass. The standard holdout columns remain useful for regression checks. I inspected the loud C5 capture while deriving the mode, so those scores no longer constitute an independent test.

| Model | Notes | Performance | Two designated holdouts |
|---|---:|---:|---:|
| Borealis Flute | 2.725 → 2.096 | 2.842 → 2.318 | 4.790 → 2.259 |
| Concert | 2.271 → 2.240 | 2.622 → 2.575 | 2.488 → 2.495 |
| Piccolo | 2.852 → 2.804 | 4.142 → 3.872 | 3.158 → 3.085 |
| Alto | 2.337 → 2.321 | 2.320 → 2.266 | 2.009 → 2.011 |
| Bass | 2.673 → 2.621 | 2.429 → 2.390 | 3.017 → 2.926 |

Borealis fortissimo improved from 7.95 to 3.12 dB, swell from 4.23 to 3.49, pitch bend from 5.84 to 4.55, flutter from 2.99 to 2.32 and edge from 2.91 to 1.73. Pitch bends still transition differently. Check the irregular CC28 release timing before tuning to that clip.

Across the other four flutes, the initial jet pressure now includes a short attack pulse. Throat modulation follows a subharmonic of the playing pitch and flutter also modulates radiation. Piccolo CC26 now excites the adjacent 3:2 resonance on the open pipe, reducing error from 6.48 to 3.74 dB. The piccolo sweep's envelope error rose from 1.62 to 2.41 dB, bass attack error rose from 7.03 to 7.32 dB and concert and alto designated holdouts were marginally worse. All nine flute release tests passed, including mode return, the alternate control map and full-range pitch checks.


The final attack model introduces a weak upper voice before full lock, sharpens the opening tone under hard pressure, and blends in the octave component in the bottom register. The recording at 0.5 seconds has its strongest component near 532 Hz. The revised attack reaches about 530 Hz before moving to 785 Hz. The steady pitch test uses classic mode for fortissimo. A second full-range test checks the default automatic attack, adjacent register pitch, dominance and release on all 44 fingerings.

The [final fortissimo comparison](../../out/studio-pass/voice-pass/variflute-compare.wav) plays the source, previous build and current build. Other gesture demos were made before the final attack adjustment.
