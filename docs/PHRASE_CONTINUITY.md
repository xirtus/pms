# The long line

[Compare 39 voices](../out/continuity/index.html) · [Hear the musicians](../out/players/index.html) · [Brass quintet MIDI](../out/continuity/brass-five.mid)

Start with the exposed French horn. The trombone answers in the second bar. Both trumpets and the tuba enter in the third. The five parts use concert pitch, note length and velocity alone. The earlier *After hours* quintet is a jazz group with tenor sax, electric piano, guitar, bass and drums.

## Playing through a change

The didgeridoo work showed how a change in articulation can interrupt an ongoing resonance. The lesson here was to preserve the player's motion at a change of note. Each family keeps its own excitation model.

- Bow contact now governs how quickly the violin section's bridge settles. Bowed bass pressure eases across changes. Solo violin was kept as a control and its original score rendered identically.
- Brass carries lip and air movement through valve changes. B♭ and C trumpets move from the bright attack into a more centered bell sound on supported lines.
- Saxophones retain throat resonance across short stops and lose less air on small intervals. The tenor gets a 48 ms decay for level correction. A longer correction softened accents on the recorded solos.
- All five flute models retain a moving jet across close finger changes and restore the held key's velocity when a grace note lifts. Register changes still vent some air. A repeated pitch gets a new tongue attack.
- Level correction follows the preceding sound across connected monophonic notes and relaxes as the new pitch settles. It is bounded and excludes solo violin. Polyphonic lines do not use it to match chord levels.

## Listening tests

[Before and after measurements](measurements/continuity.csv) compare this build with the immediately preceding revision. For each instrument we report the median absolute difference in RMS level between the 50 ms before and 100 ms after each onset. The figures below are medians across instruments.

| Score | Previous | Current | Smaller jumps | Unchanged | Larger jumps |
|---|---:|---:|---:|---:|---:|
| Original showcase, all note changes | 1.671 dB | 1.248 dB | 30 | 2 | 7 |
| New notes-only melody, overlapping changes | 0.755 dB | 0.533 dB | 32 | 2 | 5 |

The original score includes gaps. High scores can reflect deliberate rests and accents. Section bass remains the largest at 5.92 dB. Its notes-only slurs measured 0.63 dB. The largest original-score regression was 0.065 dB on tenor bass trombone. Separate software-reference comparisons showed more spectral error for section bass legato and solo bass staccato. A smoother level does not establish a more convincing performance.

[Quantized key tests](measurements/adjacent-keys.csv) exercise nearly even velocities, an intentional rest and three note boundaries. Median jumps went from 0.899 to 0.673 dB on touching keys, 0.819 to 0.597 dB with 5 ms gaps and 0.792 to 0.549 dB with 18 ms overlaps. Section violin still has a larger jump on exact key changes, from 1.724 to 2.067 dB. The two longer phrase tests improved for that instrument.

## Recorded phrases

[Previous](measurements/players-before.csv) and [current](measurements/players-after.csv) measurements use the same estimated MIDI from the four CC0 performances credited in the [phrase room](../out/players/index.html). The measurements cover active 50 ms frames and nine frequency bands. Changes in pitch tracking are small. The processed tenor's median error rose from 7.70 to 7.90 cents. A matching live violin section and a French horn performance are still missing.

| Performance | Band error, previous → current | Envelope error, previous → current |
|---|---:|---:|
| Conn tenor | 5.758 → 5.559 dB | 2.516 → 2.289 dB |
| Processed sax | 5.676 → 5.655 dB | 2.057 → 1.960 dB |
| B♭ trumpet | 11.873 → 9.146 dB | 3.813 → 3.648 dB |
| Solo violin | 6.345 → 6.345 dB | 2.341 → 2.341 dB |

The 369 rescored isolated notes left the full matched count at 651 of 900 below 0.02. The didgeridoo and plucked programs were outside this sweep. All 61 unaffected instrument WAV and MIDI pairs passed the showcase file check.

## Repeating the tests

Keep the preceding original-score WAVs under out/continuity/before. From the repository root, run tools/bench/continuity.py with the previous pms_bench path and the argument before. Render the unchanged score through tools/bench/phrase_compare.py using out/phrasing/current. Run continuity.py with the current binary path and after. The MIDI and both render sets are local under out/continuity. Run tools/bench/adjacent_keys.py with the previous and current binaries for the independent key timing test. The scripts use NumPy and mido.
