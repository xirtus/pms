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

`xirtus/Vril` on GitHub (97a67ef) holds the guitar chain, tape echo and an 8-line FDN reverb; at the time, the 3D acoustic
stage referenced in `src/violin.rs` (VRIL `AcousticStage`) was not in that repository; it is now (section 5). PMS's own stage is
`AcousticStagePreset` in `src/reverb.rs`. The flugelhorn "Feels So Good" study is in
`docs/FLUGELHORN_WAVEFORM_AUTOPSY_12_MOONSHOTS.md`, `docs/WAVE7_FLUGELHORN_ALTOSAX_FORENSICS.md` and
`docs/trajectories/notes/pms_flugelhorn_brass_embouchure_rescue_20261218.md`; its lessons were not applied to
the other horns in this round.

## 5. The recorded-sound stage (src/recorded.rs)

VRIL's acoustic stage landed in `xirtus/Vril` at 386229a (`src/acoustic_stage.rs`). PMS now runs strings and
brass through it after each instrument's own output, built with `--features vril-stage` (VRIL is a git
dependency; it is GPL-3.0-or-later, so a build with the feature is GPL, and the default build is unchanged).
Without the feature, a small built-in stand-in does the same job. `PMS_STAGE=own` picks the stand-in in a
feature build, `PMS_NO_STAGE=1` turns the stage off, and `Suite::set_recorded_stage` does the same from code.

VRIL setup: warm chamber, three-omni Decca tree 3 m from the player, player 0.7 m left of centre, early 0.75,
late 0.25, no room feedback, level trimmed back to unity at 440 Hz, then a high shelf above 9 kHz (strings
+11 dB, bright brass +12 dB, horns and trombones +3 dB). A centred player in VRIL's symmetric room gives both
microphones the same signal (left/right correlation 1.00), hence the offset.

Left/right correlation, reference / PMS (profile_check.py against VSCO-2-CE):

| instrument | VSCO | no stage | stand-in | VRIL |
|---|---|---|---|---|
| solo_violin | 0.02 | 0.96 | 0.02 | 0.64 |
| sec_violin | 0.09 | 0.83 | 0.51 | 0.36 |
| sec_viola | 0.73 | 0.77 | 0.58 | 0.62 |
| sec_cello | 0.39 | 0.56 | 0.24 | 0.39 |
| solo_bass | 0.33 | 0.88 | 0.33 | 0.84 |
| french_horn_f | 0.51 | 0.90 | 0.80 | 0.41 |
| tenor_trombone | 0.65 | 0.92 | 0.62 | 0.68 |
| bb_trumpet | 0.30 | 0.96 | 0.47 | 0.44 |

Mean correlation error over these nine plus tuba: no stage 0.43, stand-in 0.15, VRIL 0.27 (best of 22 VRIL
setups tried: ORTF, spaced pair and Decca tree at 1.2, 2 and 3 m, player 0.35 or 0.7 m off centre, four
rooms). Presence (2-5 kHz re 250-4k) stays where it was with VRIL (mean -2.4 dB) where the stand-in lost 3 dB.
The 8-16 kHz air is still 11-14 dB short for section violins, viola, tuba and trumpet: that is the instruments'
own top end, not the mics.

Costs: the 3 m path delays the sound about 9 ms (1.5 m halves it at correlation error 0.34). Any room makes the
pitch tracker in phrase_faults.py see the previous note at legato joins, so its "scoop" and "settle" figures
rise by about 10 ms and 50-80 cents with every stage; listen rather than read those two.

Still off, and not a microphone question: 150-400 ms after a note stops, the horn, winds and trombone carry
15-20 dB more room than the VSCO recordings (horn -25 dB against -46 dB). Their own built-in rooms are too wet
for a close-miked sound before any stage is added.

## 6. A mix engineer's EQ fitted to the reference phrases (ref/cc0_solos)

`tools/bench/phrase_match.py` transcribes a reference phrase (pitch track to notes, loudness to CC11), plays
the same notes on PMS with two closed-loop passes that fit CC11 so PMS's loudness follows the player (median
level error 1-5 dB), and compares the long-term spectrum in third-octaves, both levelled at 250 Hz-4 kHz.
`tools/bench/fit_mix_eq.py` takes the median over each instrument's phrases and fits a 24 dB/octave high-pass
under the lowest fundamental plus eight one-octave bands (125 Hz-16 kHz, at most +-6 dB per pass, lows lifted
at most +4 dB, a smoothness weight so it stays a few broad moves, fit stopped at 12 kHz because several
sources are band-limited). The table is `MIX_EQ` in `src/recorded.rs`; it runs after the room for strings and
brass, and on its own for the winds (no room change for winds). `PMS_NO_MIX_EQ=1` turns it off.

Mean tone error, high-pass to 12 kHz, before / after two passes:

| instrument | phrases | before | after | what it does |
|---|---|---|---|---|
| bb_trumpet | 4 | 5.9 dB | 2.6 dB | 124 Hz high-pass, +2-5 dB at 125 Hz-1 kHz, -8 to -9 dB at 4-8 kHz |
| flute | 2 | 5.1 dB | 1.5 dB | 196 Hz high-pass, +5-7 dB at 250-500 Hz, -4 to -6 dB at 1-8 kHz |
| tenor_sax | 4 | 3.1 dB | 1.1 dB | 94 Hz high-pass (PMS had 18-30 dB of sub-bass), -9 dB at 125 Hz |
| bb_clarinet | 2 | 2.6 dB | 2.0 dB | small moves, +5.5 dB at 8 kHz |
| solo_violin | 3 | 1.7 dB | 1.1 dB | 147 Hz high-pass, -2 to -3 dB at 4-8 kHz |
| solo_cello | 1 | 3.9 dB | 3.5 dB | 49 Hz high-pass; the one recording's own colour dominates |

The horn has no reference phrase. Its entry is hand-set at half of what three VSCO-2-CE notes show (PMS 27-36
dB heavy at 63-125 Hz, 6-9 dB hollow at 500 Hz-1 kHz, 5-10 dB hard at 2-8 kHz): -6 dB at 125 Hz, +4 dB at
500 Hz-1 kHz, -4 to -5 dB at 4-8 kHz. Against those notes its 250 Hz-8 kHz error goes from 7.0 to 3.4 dB.

The two reference sets disagree on top end for trumpet and flute: the phrases say PMS is 10-14 dB too bright
at 2.5-8 kHz, the sustained VSCO notes say it is 5-13 dB too dull. The EQ follows the phrases. The phrase
movement measures in phrase_match.py (vibrato, intonation, scoop) are not trustworthy on PMS's output yet:
the pitch track loses PMS notes under its room and legato overlaps.

Generations, loudness-matched at -20 dBFS: reference excerpt, PMS before (no stage, no EQ) and PMS after for
violin, cello, trumpet, flute, tenor sax and clarinet, plus the horn phrase before and after.

## 7. Every instrument, and style test tunes

The mix EQ now covers every pitched instrument (`MIX_EQ`, `MIX_EQ_BORROWED`, `src/recorded.rs`):

- fitted to reference phrases: solo violin, solo cello, Bb trumpet, flute, tenor sax, Bb clarinet (section 6);
- fitted at half strength, at most +-4 dB, to three VSCO-2-CE notes each: section violins, violas and cellos,
  solo bass, piccolo, oboe, bassoon (3-4 dB darker throughout), tenor trombone, bass tuba; the horn is hand-set;
- borrowed from a close relative, sometimes scaled: solo viola, section bass, C and piccolo trumpets, Bb horn,
  the other trombones and euphonium, contrabass tuba, Eb and bass clarinets, soprano, alto and baritone saxes
  (without the tenor's 125 Hz cut), English horn, contrabassoon, alto, bass and vari flutes;
- every other pitched instrument: the high-pass under its lowest note only. Drums, hand drums and timpani get
  nothing.

Each EQ takes back its own average gain over 100 Hz-10 kHz (pink weighting), so it changes the balance and not
the loudness. In the style takes the high-pass took 3-25 dB of energy below each instrument's range away; the
worst before it were the English horn (-17 dB of the total), vibraphone (-22), tenor and baritone saxes (-27).

`tools/bench/style_phrases.py` holds four original tunes written for these tests, with the gestures a player
adds written as MIDI (pitch-bend bends, scoops, falls, doits and shakes, CC1 vibrato that grows in, CC11
accents, ghost notes and phrase arcs, swing timing, slurs, a ritardando, seeded human scatter):

- **blues**: 8 bars of a slow shuffle, 80 bpm, blue-note bends, scoops, a fall at the end;
- **jazz**: a bebop line over a ii-V-I, 168 bpm, ghosted and accented upbeats, a fall and a doit;
- **swing**: a big-band riff moved up a fourth and back, 144 bpm, shakes, doits and a shout chorus;
- **classical**: a 16-bar cantabile melody, 76 bpm, slurred, with crescendo-diminuendo arcs and a ritardando.

Where an instrument has its own control for a gesture the tune moves that control instead of the MIDI stand-in,
so the takes test the instruments' expression and not only their notes: scoop, shake and fall/doit on the
brass, staccato, growl on blues and swing accents, subtone or air tone on ghost notes for reeds and flutes, bow
pressure on accents and a sul tasto first phrase on bowed strings, hand wah on held blues notes for the
harmonica, and vibrato_depth wherever it exists. `manifest.json` next to the takes lists what each one moved.
Plucked, keyboard and mallet instruments only get velocity, CC11 and pitch bend.

Each tune is placed in the middle of the instrument's range. Still to look at from these takes: the harmonica
carries a lot of energy above 5 kHz (-7 dB of its total), the solo violin plays 15-20 dB quieter than the
trumpet for the same notation, and the tonewheel organ and concert grand peak above full scale in these takes
with or without the EQ.

## 8. What Andreas's ear said, and what is now off by default (Dec 20)

Listening to the style takes and the showcase, Andreas preferred the takes without the recorded stage and
mix EQ, and found the piano worse than main's. So:

- The recorded stage and the mix EQ are **off by default**. `PMS_RECORDED=1` or `Suite::set_recorded_stage(true)`
  turns them on; `PMS_MIX_EQ_OFF=id,id` and `PMS_NO_MIX_EQ=1` take the EQ off per instrument or for all.
- The piano is back to main exactly: the direct hammer knock (`Knock` in `src/piano.rs`) added 2-8 dB at
  31-125 Hz and about 10 dB at 8-16 kHz across a whole phrase, a thump and a hiss.
- The high-pass-only EQ for every other pitched instrument and the soft ceiling above 0.9 are gone.

With those defaults, the piano and the electric basses render bit-identical to main. The fitted EQ tables stay
in `src/recorded.rs` as data, so a listening test can switch them back on per instrument. The reference-distance
numbers above are not a reason to turn them on: they disagreed with his ear.

## Next, by how much it should change the sound

1. Done for strings and brass (section 5). Next: dry the horn, wind and trombone built-in rooms by about 15 dB,
   then extend the stage to winds.
2. Horn: weaker low fundamentals through the bell, then the Feels So Good breath and flutter lessons.
3. Viola, cello, bass top-speed level loss; piccolo, bassoon, Eb clarinet, baritone sax swells.
4. Reed organ and bandoneon legato chokes; brass phrase clicks.
