# Moan · Connecting the notes

[Open the player](../out/showcase/index.html) · [Violin section](../out/showcase/index.html#sec_violin) · [Solo violin](../out/showcase/index.html#solo_violin) · [Tenor sax](../out/showcase/index.html#tenor_sax) · [B-flat trumpet](../out/showcase/index.html#bb_trumpet)

The player offers three takes for 39 instruments and the quintet. Switching takes keeps your place. **Original** plays the previous build. **New engine · same MIDI** uses the same event sequence, timing, seed and pitches on the revised build. **New performance** also changes the music. The WAV and MIDI links follow the selected take. Each audition uses the same target RMS with a peak cap.

## Listening guide

- [Violin section A/B](../out/phrasing/sec_violin-ab.wav) and [solo violin A/B](../out/phrasing/solo_violin-ab.wav) play the earlier take followed by the revised synthesis. Listen to the quick notes at the beginning, the climb in bar two and the decay of the final D. The revised performance uses a lower octave for solo violin and keeps the section in its original octave.
- [Tenor A/B](../out/phrasing/tenor_sax-ab.wav) isolates the quintet lead. [Quintet A/B](../out/phrasing/quintet-ab.wav) puts it back against identical drums, bass, electric piano and guitar. The new performance lowers the sax by an octave and adds breath, changes in reed tone and a small downward release. [Hear it through VRIL](../../vril/out/studio-pass/phrases/index.html).
- [B-flat trumpet A/B](../out/phrasing/bb_trumpet-ab.wav) keeps the original range and velocities. Compare the sound as the player moves between partials. Trombone slides now settle faster on small intervals.

## What changed

Overlapping MIDI keys could flatten the radiation response on a monophonic instrument. Releasing the higher key could leave the filter tuned to a note the player had already left. The [shared voicing stage](../src/voicing.rs) tracks held pitches and returns to the sounding key. It preserves the current blend when redirecting a harmonic filter, reuses its work buffers and eases into the release curve. A tiny key gap no longer forces a fresh attack filter.

The [bow model](../src/bowed_string.rs) now carries the finger position into a new slide and keeps a moving bow through close joins. [Section players](../src/violin.rs) can finish ringing through their next onset delay. Pitch-dependent [level corrections](../src/note_trim.rs) reduce differences between adjacent registers. The [sax](../src/reed.rs) uses the landing velocity, changing reed opening and evolving breath noise. [Brass](../src/trumpet.rs) carries pressure through valve changes. A bounded, stereo-linked correction eases bell energy toward the new resonance during slurs. Detached attacks retain separate dynamics.

The [performance generator](../tools/bench/showcase.py) now draws distinct gestures for the four families. Bow strokes and breath groups vary in length. Wind players take rests, vibrato grows into sustained notes and the last pitch relaxes. Plucked parts are unchanged.

## Checks and limits

[All transition measurements](measurements/phrase-transitions.csv) · [Note comparison ledger](measurements/legato-notes.csv)

For each original note onset after time zero, the comparison measures the absolute difference in stereo power between the preceding 50 ms and the following 100 ms, then takes the median for that instrument. This includes both slurs and deliberate attacks. A smaller difference can indicate smoother joins. It cannot grade naturalness, pitch accuracy or appropriate musical accents.

| Original MIDI | Earlier | Revised |
|---|---:|---:|
| Solo violin | 3.388 dB | 1.671 dB |
| Violin section | 4.791 dB | 2.256 dB |
| Tenor sax | 2.569 dB | 1.912 dB |
| B-flat trumpet | 2.217 dB | 2.146 dB |
| Tenor trombone | 1.202 dB | 0.723 dB |

31 of 39 had smaller changes, including 14 of 15 brass parts. The remaining eight had larger changes. They are solo and section double bass, bass tuba, B-flat and E-flat clarinets, English horn, concert flute and alto flute. The double bass score contains separated bass attacks, so its numbers mainly describe rearticulation. Listen before treating any of these as quality rankings.

369 original comparisons in the four families were rerun, including 355 matched notes. Other families retain their previous measurements. The count below 0.02 stayed at 651 of 900 with no crossings. Mean distance increased slightly from 0.071749 to 0.071771. The normalized spectral measurement does not assess phrase-level performance. No independent player recordings were used to validate the new phrases.

## Reproduction

The local snapshot under out/phrasing/previous holds the earlier WAV, event and MIDI files. Preserve it for repeatable A/B comparisons. Run these commands in bash from the PMS repository after a release build.

```sh
cp target/release/pms_bench out/phrasing/current
ids=$(awk -F, '$2=="strings" || $2=="flutes" || $2=="brass" || $2=="reeds" {print $1}' docs/measurements/pms-collection.csv)
uv run --with numpy --with mido python tools/bench/showcase.py out/phrasing/current $ids
uv run --with numpy --with mido python tools/bench/phrase_compare.py
uv run --with numpy python tools/bench/tone_distance.py out/phrasing/current /tmp/legato.csv --ids $ids
python3 tools/bench/phrase_audit.py /tmp/legato.csv
```
