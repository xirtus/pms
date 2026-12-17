# Open Air · Didgeridoo performance review

[Hear the showcase](../out/didge-review/index.html) · [Play the MIDI](../out/didge-review/open-air.mid) · [Keyboard guide](DIDGERIDOO_PERFORMANCE.md)

The first 29 seconds are an original performance made entirely by PMS. At 10 seconds the held drone moves up five semitones. Around 24 seconds CC13 bends a chirp above the held pitch. The six comparison panels use local recordings and let you switch sources without restarting the phrase. Audio stays local.

## Bass continuity

Choose **Yips**, then **Bass only**, and switch between the musician, previous build and PMS. The [bass audition](../out/didge-review/yips-bass-audition.wav) plays those three in order. The monitor fades out frequencies from 215 to 260 Hz. Scores use full-range audio.

The recordings following the warble emphasize a second harmonic near 186 Hz. Previously, the model could lose that resonance at a key change and return to a 281 Hz peak. The first two bore modes now keep their phase across changes in oscillator assignment. They ring briefly over a sustained drone and decay faster when the player releases the low key. Separate live controls adjust the root, second, third and fifth harmonics. Open Air uses these controls after the drone changes pitch at 10 seconds.

The [bass measurements](measurements/didge-bass.csv) track peaks on 85 ms Hann windows every 10 ms. For yips, the 95th percentile change in the fundamental fell from 3.685 to 1.372 Hz. The player measured 1.527 Hz. The second harmonic fell from 2.697 to 1.033 Hz against 1.155 Hz for the player. The original warble WAV is unchanged byte for byte. All six comparisons use identical MIDI across revisions.

| Recording | Previous phrase distance | Current | Windows below 0.02 |
|---|---:|---:|---:|
| Warble | .005603 | .005603 | 1/1 |
| Whistle | .004200 | .007373 | 11/11 |
| Yips | .008801 | .006907 | 12/17 |
| Squeal | .005371 | .007361 | 8/8 |
| Chirps | .003049 | .003049 | 1/1 |
| Whoops | .003847 | .003498 | 6/6 |

[Sequence scores](measurements/didge-sequences.csv) use total variation across 48 normalized spectral bands. This ignores absolute level and can hide local errors. Whistle and squeal had slightly worse integrated scores while both gained a passing call. Five [individual windows](measurements/didge-windows.csv) still miss the threshold, all in the yips. The largest distance was .027900 at 11.223 seconds in recording three.

The [51 isolated triggers](measurements/didge-triggers.csv) passed at seed 2026 and on [four more noise seeds](measurements/didge-seeds.csv). The worst of 255 was .019473. Several triggers reuse the same recordings. These are calibration results. The scores do not establish perceptual equivalence or coverage of unfamiliar calls.

## Archive drones

Each [archive comparison](measurements/didge-archive.csv) tunes controls on the first half of the recording and tests the later half with another seed. All six improved. Mean absolute level error across four harmonic bands fell from 3.35 to 2.24 dB. Mean spectral distance fell from .250 to .202. The closest, Yidaki A, reached .0296. All six remain above .02. These static presets cannot reproduce the timing of a rhythmic passage or two overlapping players. The listening files play the reference, previous settings and updated settings in order.

## Reproduction

Build the release pms_bench executable. With the six source recordings in Music/Audio Hijack, run tools/bench/didge_sequences.py with the new executable followed by the previous engine to freeze the MIDI transcription. The local previous engine is out/didge-review/bass-before/current. With only one executable the script derives a fresh score and both model buttons play the same engine. The script uses NumPy, mido and FFmpeg. Run tools/bench/archive_drones.py with the new executable to regenerate the six additional comparisons. Start a fresh PMS instance for each exported MIDI. Each comparison starts with a one-second drone lead-in. Re-rendering the MIDI files gave spectral differences below .00004 from the listening WAVs with edge fades excluded.

## Other instrument phrases

[Phrase room](../out/players/index.html) compares human performances with both engine revisions on the same estimated MIDI. The CC0 sources are [Hockinfinger’s Conn tenor](https://freesound.org/people/Hockinfinger/sounds/388055/), [nowherestudios’ processed sax](https://freesound.org/people/nowherestudios/sounds/447843/), [Cunningar0807’s violin](https://freesound.org/people/Cunningar0807/sounds/401899/) and [emirdemirel’s trumpet](https://freesound.org/people/emirdemirel/sounds/417964/). The musicians supplied audio only. Praat pitch tracking, pitch bends and expression recover approximate scores from high quality previews. The violin and trumpet use excerpts. The section plays the soloist’s line for comparison. There is no matched live section recording.

On the Conn, mean absolute error across nine frequency bands in active 50 ms windows fell from 6.43 to 5.76 dB. The processed sax stayed near 5.67 dB and its envelope error fell from 2.44 to 2.06 dB. Trumpet remains the furthest away at 11.87 dB. The solo violin was preserved. Section projection increased, but median level jumps on the original MIDI worsened from 2.26 to 2.56 dB. Tenor also worsened from 1.91 to 2.12 dB on this measure. Both remain below the older original engine's 4.79 and 2.57 dB. The other eight changes cover both bowed basses, concert and alto flute, bass tuba, B♭ and E♭ clarinets and English horn. Rescoring 369 matched notes left 651/900 below .02 across the collection.
