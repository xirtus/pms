# SWAM phrase set

The same 10 short phrases for every wind and brass instrument, written as MIDI with every control
curve in it, so SWAM can be recorded playing them and PMS can be played the exact same way. No
breath is guessed from loudness: both get the same notes, velocities, expression (CC11), vibrato
(CC1) and pitch bend at the same times, and what differs is the instrument.

| phrase | what it tests |
|---|---|
| slur_line | stepwise slurs up an octave and back, swelling |
| tongued | detached notes, soft and strong attacks in turn |
| staccato | short notes, repeated and moving |
| leaps | slurred leaps across registers |
| fast_run | fast slurred run up and down |
| long_swell | one note from almost nothing to full and back, vibrato coming in |
| melody | a tune with a scoop, slurs, tongued notes and a fall |
| soft / loud | a short tune very soft, and very loud |
| bend_probe | full bend up and down, to measure the bend range |

29 instruments, 290 phrases, about 29 minutes of audio.

## Record on the Mac (same setup as the earlier SWAM captures)

SWAM apps' output on BlackHole 2ch, their MIDI input on IAC Bus 1.

    python3 tools/swam_phrases/make_phrases.py
    python3 tools/swam_phrases/capture_swam_phrases.py --list                 # which apps are found
    python3 tools/swam_phrases/capture_swam_phrases.py flute bb_clarinet tenor_sax french_horn_f bb_trumpet
    python3 tools/swam_phrases/capture_swam_phrases.py                        # everything found

The script opens one SWAM app at a time, probes its MIDI offset, records each phrase with the
CoreAudio recorder and checks it (no clicks or dropouts, level, clean tail), retrying up to 3 times.
Takes land in ref/swam_phrases/<instrument>/ with capture_report.json. They are git-ignored here:
put them in the private references repo, not in this one.

## Compare

    python3 tools/swam_phrases/compare.py flute --pairs

prints, per phrase, the spectrogram distance overall, in held notes and at note starts, slurs and
ends, the long-term spectrum difference, and fast level flicker for both. With --pairs it writes
level-matched SWAM and PMS takes for listening into out/swam_phrases/<instrument>/.
