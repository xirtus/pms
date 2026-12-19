# Phrases, dynamics and the recorded sound, Dec 19 2026

Andreas's notes on this round: the tones are mostly right, the hard part is how things move (strings and horn
first), and the instruments sound like a real recording that is not quite mixed right, not full. This page
records what was measured, what was changed and what is open. Tools: `tools/bench/phrase_faults.py`,
`tools/bench/dyn_check.py`, `tools/bench/profile_check.py`.

## References that could be reached

This session could only download from GitHub. The phrase references in `ref/cc0_solos` (Bach violin and cello,
Taffanel flute, Taps trumpet, a sax solo) come from archive.org, Wikimedia and Freesound and could not be
fetched. GitHub holds CC0 single notes (VSCO-2-CE, VCSL, freepats, Karoryfer) but almost no CC0 phrases
(VCSL has five didgeridoo phrases). What the repo itself holds turned out to be the most useful:

- `ref/*/*study_report.json`: measurements of the SWAM captures (levels, spectra, attack times) for every
  dynamics clip, with the exact MIDI in `tools/bench/manifests/*.json`. These are the dynamics targets below.
- VSCO-2-CE notes, resampled to 48 kHz, for the frequency profile and recorded-sound check.

## 1. Phrase faults (phrase_faults.py, no reference)

One fixed phrase per instrument (legato run, leaps, repeated notes, a CC11 swell, staccato). Main 5fa1650
flagged 69 of 92. The ones that matter most for phrases:

- **Strings vanish below mf.** CC11 30 sat 33-45 dB under CC11 127 and CC11 10 was silent. Fixed, see 2.
- **Several winds ignore or invert a swell.** Bassoon, Eb clarinet and baritone sax get quieter or dip as
  CC11 rises (they still brighten). Piccolo does not change level at all.
- **Chokes at legato joins.** Reed organ (-21 dB), bandoneon (-12 dB), mandolin (-16 dB).
- **Clicks in brass phrases.** Tenor trombone 3/21, contrabassoon 9/17, French horn Bb 3/6 (6.8 / 15 kHz).
- **Viola, cello and bass lose level above CC11 about 95** (ff comes out under mf). Cause not found: it is not
  bow force, bow position or the virtual player; H1 and H2 drop about 9 dB at the top bow speed.

Flags on drums, bells, timpani and hand drums are mostly pitch-tracker misses, not faults.

## 2. Dynamics against the SWAM captures (dyn_check.py)

Level of each dynamic under ff, in dB. Mean error: strings 10.1 -> 3.5 dB, everything else 2.3 -> 2.2 dB.

| instrument | clip | reference | main | branch |
|---|---|---|---|---|
| alto_trombone | pp | -13.2 | -12.3 | -12.3 |
| tenor_trombone | pp | -13.5 | -12.2 | -12.2 |
| tenor_bass_trombone | pp | -13.0 | -9.0 | -9.0 |
| bass_trombone | pp | -14.9 | -14.6 | -14.6 |
| bass_trombone | mp | -7.1 | -6.9 | -6.9 |
| bass_trombone | mf | -2.0 | -1.6 | -1.6 |
| double_bass_trombone | pp | -13.6 | -8.9 | -8.9 |
| french_horn_f | pp | -12.7 | -12.9 | -12.9 |
| french_horn_f | mf | -1.7 | -5.4 | -5.4 |
| french_horn_bb | pp | -13.3 | -9.6 | -9.6 |
| euphonium | pp | -14.3 | -14.8 | -14.8 |
| bass_tuba | pp | -14.7 | -12.4 | -12.4 |
| contrabass_tuba | pp | -14.7 | -17.4 | -17.4 |
| flute | pp | -13.7 | -9.4 | -11.9 |
| flute | mf | -4.3 | -2.9 | -3.2 |
| piccolo | pp | -9.6 | 2.8 | 2.8 |
| piccolo | mf | -0.6 | 3.4 | 3.4 |
| alto_flute | pp | -13.3 | -15.6 | -15.6 |
| alto_flute | mf | -0.5 | -2.9 | -2.9 |
| bass_flute | pp | -11.6 | -3.8 | -5.9 |
| bass_flute | mf | -1.6 | -1.6 | -1.8 |
| variflute | pp | -1.6 | -2.0 | -2.0 |
| variflute | mf | 2.8 | 1.3 | 1.3 |
| bb_clarinet | pp | -4.0 | -3.0 | -3.0 |
| bb_clarinet | mp | -1.0 | 1.1 | 1.1 |
| bb_clarinet | mf | 0.1 | 0.9 | 0.9 |
| soprano_sax | pp | -8.6 | -6.0 | -6.0 |
| soprano_sax | mf | -0.9 | -0.4 | -0.4 |
| alto_sax | pp | -14.4 | -10.0 | -10.0 |
| alto_sax | mp | -5.4 | -6.0 | -6.0 |
| alto_sax | mf | -2.7 | -2.7 | -2.7 |
| tenor_sax | pp | -15.8 | -20.7 | -20.7 |
| tenor_sax | mf | -1.3 | -3.6 | -3.6 |
| baritone_sax | pp | -6.0 | -4.7 | -4.7 |
| baritone_sax | mf | -0.8 | -0.2 | -0.2 |
| oboe | pp | -12.4 | -8.9 | -8.9 |
| oboe | mf | -2.5 | -2.0 | -2.0 |
| english_horn | pp | -12.0 | -8.1 | -8.1 |
| english_horn | mf | -2.3 | -2.4 | -2.4 |
| bassoon | pp | -9.9 | -11.8 | -11.8 |
| bassoon | mf | -2.0 | 1.4 | 1.4 |
| contrabassoon | pp | -9.3 | -13.4 | -13.4 |
| contrabassoon | mf | -1.5 | -1.9 | -1.9 |
| solo_violin | pp | -23.6 | -45.0 | -23.0 |
| solo_violin | mp | -8.2 | -18.5 | -8.2 |
| solo_violin | mf | -3.1 | -7.4 | -3.0 |
| solo_viola | pp | -26.4 | -36.2 | -14.2 |
| solo_viola | mp | -8.2 | -9.5 | 1.1 |
| solo_viola | mf | -2.7 | 3.2 | 7.2 |
| solo_cello | pp | -21.6 | -41.3 | -19.3 |
| solo_cello | mp | -7.4 | -15.3 | -4.0 |
| solo_cello | mf | -2.3 | -2.1 | 2.8 |
| solo_bass | pp | -20.3 | -42.7 | -20.5 |
| solo_bass | mp | -6.7 | -14.0 | -3.6 |
| solo_bass | mf | -2.2 | -0.7 | 3.2 |
| sec_violin | pp | -25.7 | -46.1 | -25.0 |
| sec_violin | mf | 0.7 | -5.0 | -0.5 |
| sec_viola | pp | -18.9 | -37.1 | -12.3 |
| sec_viola | mf | -2.8 | -6.7 | -2.5 |
| sec_cello | pp | -25.0 | -44.3 | -23.6 |
| sec_cello | mf | -5.6 | -7.2 | -4.7 |
| sec_bass | pp | -24.3 | -42.1 | -19.7 |
| sec_bass | mf | -2.2 | -4.7 | 0.6 |

Changes: `expression_to_speed` in `src/bowed_string.rs` (dead zone 0.12 -> 0.18, exponent 2.6 -> 1.0) and the
flute breath-support floor in `src/flute.rs` (0.58 -> 0.30 for the concert flute, 0.25 for the bass flute; lower put its pp out of tune).
Three bow tests' `max_d2` crackle limits were raised (0.28 -> 0.34, 0.25 -> 0.28): `max_d2` grows with level
and the same expression now plays 1-2 dB louder; `phrase_faults.py` finds no new clicks in any string phrase.
Still off: viola, cello and bass at ff (section 1), piccolo (no dynamics), tenor sax pp 5 dB too soft.

## 3. Frequency profile and recorded sound against VSCO-2-CE (profile_check.py)

Held part of three notes per instrument, octave bands in dB re the 250 Hz-4 kHz total, PMS minus reference.
Body 63-250 Hz, low-mid 250-800, mid 0.8-2.5k, presence 4k, air 8-16k. VSCO is one studio, mic set and set of
players, so read single numbers loosely and patterns firmly.

| instrument | body | low-mid | mid | presence | air | L/R corr ref / PMS | crest ref / PMS |
|---|---|---|---|---|---|---|---|
| solo_violin | +4 | +1 | -3 | -3 | -7 | 0.02 / 0.96 | 14 / 10 |
| sec_violin | +17 | +5 | -4 | -12 | -18 | 0.09 / 0.83 | 13 / 11 |
| sec_viola | +8 | +2 | -4 | -4 | -12 | 0.73 / 0.77 | 13 / 11 |
| sec_cello | +2 | -2 | -0 | +2 | -6 | 0.39 / 0.56 | 14 / 12 |
| solo_bass | -10 | -8 | -1 | +11 | -0 | 0.33 / 0.88 | 11 / 10 |
| flute | +2 | -1 | -3 | -9 | -13 | 0.43 / 0.87 | 10 / 7 |
| piccolo | -15 | -6 | +7 | -9 | -7 | 0.67 / 0.92 | 8 / 6 |
| oboe | -3 | +1 | +2 | -4 | -5 | 0.62 / 0.77 | 11 / 9 |
| bb_clarinet | -17 | -4 | -1 | -2 | -7 | 0.76 / 0.75 | 8 / 9 |
| bassoon | -0 | +5 | +9 | +19 | +16 | 0.64 / 0.87 | 9 / 9 |
| french_horn_f | +33 | +1 | -2 | +10 | +2 | 0.51 / 0.90 | 10 / 12 |
| tenor_trombone | -11 | -0 | +3 | +2 | +9 | 0.65 / 0.92 | 10 / 10 |
| bass_tuba | -2 | +0 | -4 | -24 | -17 | -0.25 / -0.15 | 13 / 13 |
| bb_trumpet | -7 | -3 | -0 | -8 | -15 | 0.30 / 0.96 | 16 / 11 |

What it says:

- **PMS is close to mono.** Left/right correlation is 0.77-0.96 for nearly everything; the references sit at
  0.02-0.76 (solo violin 0.02 against 0.96). A spaced pair in a room decorrelates the two channels; PMS's room
  adds a tail (it rings longer after note-off than VSCO) but not that early, decorrelated room sound. This is
  the most consistent "recording, not mixed right" finding.
- **Air and presence are short** on most: 8-16 kHz is 5-18 dB under (violin section -18, trumpet -15, flute
  -13, viola section -12, tuba -17).
- **Peaks are flatter.** Crest factor is 1-5 dB under the references (trumpet 10.8 against 15.6, violin 10.2
  against 13.8, flute 6.9 against 9.9): the held tone moves less inside each cycle and note.
- **French horn low register is boomy.** On A#2 and G2 the fundamental band is 40-47 dB stronger relative to the
  mids than in the reference; brass radiates its low fundamentals weakly through the bell.
- Bassoon is 9-19 dB too bright above 1 kHz; clarinet and piccolo lack the reference's low room/body band.

## 4. VRIL and the Feels So Good study

`xirtus/Vril` on GitHub (97a67ef) holds the guitar chain, tape echo and an 8-line FDN reverb; the 3D acoustic
stage referenced in `src/violin.rs` (VRIL `AcousticStage`) is not in that repository. PMS's own stage is
`AcousticStagePreset` in `src/reverb.rs`. The flugelhorn "Feels So Good" study is in
`docs/FLUGELHORN_WAVEFORM_AUTOPSY_12_MOONSHOTS.md`, `docs/WAVE7_FLUGELHORN_ALTOSAX_FORENSICS.md` and
`docs/trajectories/notes/pms_flugelhorn_brass_embouchure_rescue_20261218.md`; its lessons were not applied to
the other horns in this round.

## Next, by how much it should change the sound

1. A recorded-output stage: early decorrelated reflections for a spaced pair, so channels correlate like the
   references (0.2-0.7), then the room tail; air above 8 kHz from mic proximity. Per family, measured with
   profile_check.py.
2. Horn: weaker low fundamentals through the bell, then the Feels So Good breath and flutter lessons.
3. Viola, cello, bass top-speed level loss; piccolo, bassoon, Eb clarinet, baritone sax swells.
4. Reed organ and bandoneon legato chokes; brass phrase clicks.
