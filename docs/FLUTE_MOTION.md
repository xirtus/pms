# Concert flute listening pass

Open [the listening room](../out/flute/index.html). First compare the two unassisted performances. The third uses the same notes plus CC11, CC1 and pitch bend. The five-note reference tests two breaths. A slur keeps the jet moving and briefly corrects pitch toward the new fingering. A new breath brings back the short upper-register resonance. Long notes gradually take on pitch movement. CC77 at zero disables the automatic pulse and pitch irregularity. Explicit vibrato takes over as CC1 rises.

## What changed

The C5 pitch span on plain MIDI widened from 1.71 to 11.71 cents. A separate mod-wheel performance spans 41.17 cents on either build. A [CC0 flute improvisation by cms4f](https://freesound.org/people/cms4f/sounds/159124/) spans 39.83 cents on the opening C5. These are the 90th minus 10th percentiles of tracked pitch from 0.55 to 2.80 seconds. A similar range does not establish an identical pitch contour. The acoustic excerpt is independent of the catalog tests.

The catalog uses total variation of normalized, time-integrated mel power. It cannot show when pitch changes occur. All nine standard comparisons are below 0.02. Across five seeds (2026, 7, 53, 419, 2027), 42 of 45 passed. Seed 53 missed on C5, pp and mf. The references informed tuning, including C6, so the split labels describe the original catalog only.

The [phrase and resonance measurements](measurements/flute-motion.csv) include a separate dB check. Power within 65 Hz either side of 1.5 times the nominal frequency is expressed relative to total mono power over the clip. Absolute errors are 0.257 dB for G5 and 0.295 dB for C6. This measures one resonance. Whole-phrase legato distance is 0.2727, vibrato 0.0609 and staccato 0.1078.

## Phrase revision

The [legato](../out/flute/legato-phrase-revision.wav) and [melody](../out/flute/melody-revision.wav) comparisons play the first motion pass followed by the revision, normalized independently to −23 LUFS with a half-second gap. The listening room's Earlier take is the original pre-motion model.

The first pass strongly suppressed E5's second harmonic, boosted individual notes by up to 5.5 dB and let automatic vibrato deepen during fast slurs. The revision uses a broad register adjustment, lets vibrato fall back through runs and softens the secondary pitch on quick re-entry. The melody's median absolute level change across slurs dropped from 0.880 to 0.595 dB (50 ms before vs 100 ms after). On the catalog legato example, the integrated spectral distance increased from 0.0744 to 0.2727. The original pre-motion model scored 0.3268. Judge the change in timbre and phrasing by listening alongside these measurements.

## Reproduce

From the repository root with ffmpeg installed, supply the two saved pms_bench builds. The script retrieves the CC0 preview if missing. Measurements use raw renders before playback normalization.

```sh
uv run --python 3.12 --with praat-parselmouth --with numpy --with scipy --with mido python tools/bench/flute_motion.py out/flute/before out/flute/current
uv run --with numpy python tools/bench/tone_distance.py out/flute/current /tmp/flute.csv --ids flute
```
