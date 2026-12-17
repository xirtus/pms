# Didgeridoo · falsetto over a live drone

[Listen to the recording, previous model and current model](../../out/studio-pass/voice-pass/didgeridoo-compare.wav). The three excerpts start at 0, 6.05 and 12.10 seconds. The [listening desk](../../out/studio-pass/listen/index.html) can also switch sources. Keep these excerpts local.

## What the earlier work established

The [performance guide](../DIDGERIDOO_PERFORMANCE.md) identifies the six short Audio Hijack calls. Two files on this computer share the name didgeridoo.mp3. The first Audio Hijack recording lasts 14.176 seconds at 48 kHz. Its warble matches the original contour at 2.052 seconds. The longer Downloads recording is a different performance.

I reviewed the stored v16 vocal model, v17 high-resolution warble and v18 MIDI performance code alongside the current [synth](../../src/didgeridoo.rs). Earlier passes modeled the mouth and lip interaction, measured the bore response, separated the call layer and calibrated its residual breath bands. V17 tracked a pitch every 4 ms and gave the voice up to 16 harmonics plus twelve noise bands. V18 let the player trigger the complete recording contour or short phrases above a held note.

Two details limited that approach. The strongest whistled peaks move independently, so locking them to exact integer multiples of one changing frequency loses part of the call. Also, the pulse used the last lip position in a block and the template advanced in units of output samples. The same contour ran twice as fast at 96 kHz.

## Changes and measurements

The [extractor](../../tools/bench/warble_tracks.py) follows independently moving peaks from 560 Hz to 5.4 kHz and leaves space for tracks to fade in and out. The model stores quarter-Hz frequencies and amplitudes. It generates oscillator phases live, adds the existing filtered breath with a separate pickup and whistle balance, and couples the result to the instantaneous lip opening and drone RMS. The 4 ms curve now advances in physical time. MIDI panic clears active warbles. The drone-only render remained identical in the comparison below.

| Passage | Mean band error before → after | Dominant peak error before → after |
|---|---:|---:|
| Airy pickup | 7.334 → 4.500 dB | 87.59 → 34.48 Hz |
| Sustained whistle | 4.067 → 3.365 dB | 48.22 → 28.29 Hz |

The [reproducible comparison](../../tools/bench/warble_check.py) uses 40 ms Hann frames every 10 ms, 13 bands from 550 Hz to 12 kHz and a dominant-peak search from 600 to 825 Hz in 25 Hz bins. Power is relative to the mean 50–400 Hz drone band in the sustained passage. The two windows start 0 and 1.55 seconds into the excerpt and end at 1.45 and 5.20 seconds. These are calibration measurements on one recording. The high call still has audible differences in tone and timing to evaluate. The other five call types use their existing templates.

For the recorded performance select Yidaki, set Recorded to 1, breath pattern to 0 and falsetto pitch to 0.5. Set bend to 9175 with a two-semitone range. Hold MIDI 37 at velocity 100, then trigger MIDI 84 at velocity 95 after one second. MIDI 72 steps through shorter takes. CC13 transposes their pitch.
