# What is left when the notes are taken out

`tools/residue.py` splits a solo recording into its notes and everything else (breath, bow hair, tonguing,
key and pad clicks, hammer and damper, body knock, the room) and measures that remainder in terms PMS
already has controls for. This page says how it works, what it found on 20 openly licensed solo takes and
on the same notes rendered by PMS, and what that suggests changing.

## Use

```
python3 tools/residue.py selftest
python3 tools/residue.py split ref/x/*.wav --out out/residue --json out/residue/all.json
python3 tools/residue.py split top_note.wav --f0 2844          # very high or bell-like notes need a pitch hint
python3 tools/residue.py compare soft.wav loud.wav             # how the noise grows with dynamics
```

Each file gives five mono stems at its own rate (harmonic, residual, transient, noise, and residual_x, the
residual raised to -3 dBFS for listening) plus `report.json`. Harmonic plus residual equals the input.
Numpy only, like the rest of `tools/`.

## How it splits

1. Pitch with YIN, then a Blackman-Harris frame 16 harmonic spacings long (side lobes 92 dB down).
2. Spectral peaks that hold their frequency for 90 ms or more are partials; a noise peak cannot, because a
   frame forgets its noise after about one window. This is what lets vibrato, beating piano partials and
   inharmonic strings through as "notes" without any harmonic template.
3. Each partial is fitted as a sinusoid (amplitude, phase and a small frequency correction) against the
   window's own shape and subtracted. Noise under a partial keeps its own phase, so a click stays a click
   and breath stays where it happened. Only about 5 bins around each partial are touched.
4. Bursts are found in the residual's 1 ms envelope against what comes before and after, and split out as
   the transient stem; the rest is the noise stem.
5. Every level is given against the harmonic level in the sustain, so recording gain drops out. The quietest
   250 ms with no note gives the studio floor, which is subtracted, and `clear` says per octave band how
   far the residual stands above it. A band under about 6 dB clear describes the room, not the instrument.

The selftest builds a tone with known breath (HNR 30.8 dB) and a 6 ms click at 12 kHz. The tool measures
30.4 dB, puts the harmonic stem within -41 dB of the true tone, and finds the click at the right time with
its centroid at 12.6 kHz.

## What the numbers mean for PMS

| measure | what it is | PMS control it maps to |
|---|---|---|
| `hnr` | harmonics over everything else in the sustain, dB | overall noise level: `air_gain`, `breath_noise`, `noise_amt`, `X_NOISE` |
| `bands`, `half` | residual per octave band; frequency below which half its power lies | `air_fc`, bowed `noise_lp`, `X_NOISE_LP` |
| `pulse` | how strongly the noise comes in bursts locked to the cycle (0-1, with its chance level) | `noise_sync`; same metric as `tools/bench/anatomy.py` |
| `gamma` (compare) | dB of residual per dB of harmonics between two dynamics | `noise_exp`, `X_NOISE_Q` |
| `follow` | the same inside one note, and how closely noise tracks tone | `noise_exp` within a swell |
| `attack` | the burst at note start: level re sustain, length, centroid, share under 300 Hz and over 4 kHz | piano `knock`, `HammerNoise`, `KeyNoise`; reed `pad_noise`; `X_KICK` |
| `kurt`, `other_bursts` | clicks or scrape inside the sustain (3 is plain turbulence) | nothing yet for bow scrape |
| `release` | residual in the 100 ms after the note stops | `DampNoise`, key-off noise |

## Findings

References are VSCO-2-CE (CC0) at two dynamics, an upright piano in the same library, and one CC BY jazz
trumpet phrase. PMS renders are the same pitch at velocity 60 and 110 (CC11 52 and 110 for wind and bow),
6 s clips from `pms_bench`. These are different players, instruments and rooms from the captures PMS is
calibrated to, so treat the numbers below as directions, not targets. Note that VSCO's file names are an
octave low against the measured pitch (its "A4" flute is 880 Hz).

| instrument | reference HNR (p / f) | PMS HNR (p / f) | reference half | PMS half | gamma ref / PMS | pulse ref / PMS |
|---|---|---|---|---|---|---|
| violin A, arco | 27.8 / 27.6 | 31.8 / 33.8 | 3.4-3.5 kHz | 1.1 kHz | 1.01 / 0.81 | 0.25-0.13 / 0.15 |
| flute A | 37.9 / 32.2 | 48.0 / 41.1 | 1.9-2.5 kHz | 1.4-1.5 kHz | tone +1.1, noise +6.7 dB / tone +0.3, noise +7.1 dB | 0.12 / 0.16 |
| clarinet D | 36.8 / 40.5 | 46.7 / 49.0 | 1.3 kHz (f) | 1.6-2.1 kHz | 0.50 / level did not change | 0.38 / 0.24 |
| trumpet A | 34.0 / 33.6 | 33.2 / 25.7 | 1.3-1.6 kHz | 3.0 kHz | 1.05 / 2.48 | 0.31 -> 0.62 / 0.57 -> 0.39 |
| contrabass A | 42.2 / 39.2 | 29.9 / 27.9 | 190-270 Hz | 120-175 Hz | - / 1.28 | 0.41-0.29 / 0.41-0.52 |
| piano C#, upright / grand | 22.5 / 28.5 | 41.5 / 41.5 | 170-240 Hz | 210 Hz | 0.66 / 1.0 | - |

What stands out, roughly in order of how much it should change the sound:

1. **Violin bow noise is too dark.** In the reference the residual is strongest in the 4 kHz octave (-30 dB
   re the notes) and half its power sits above 3.4 kHz at both dynamics. PMS's bow noise goes through a
   fixed 3 kHz one-pole (`bowed_string.rs`, `noise_lp`), so it is 4-5 dB short up to 2 kHz and 9 dB short
   at 4 and 8 kHz, with half its power at 1.1 kHz. A higher corner, or a band-pass around 3-5 kHz that
   tracks bow speed, is the single clearest change.
2. **Real bowing scrapes; PMS doesn't.** The forte violin has about ten short bursts (about 20 ms, 2.6-4 kHz,
   13 to 22 dB under the notes) scattered through a held note, and its 1-10 kHz kurtosis is 62 where plain
   turbulence gives 3. PMS's violin gives 3.3: smooth hiss only. These look like brief slips out of clean
   stick-slip; a rare, pressure-dependent slip event in the bow model would add the "hair on the string"
   that the reference has. Worth listening to `transient` for `LLVln_ArcoVib_A4_f` before building it.
3. **The PMS piano has almost no knock and no noise of its own in the sustain.** The upright's attack burst
   stands 7.8 dB (soft) and 14.3 dB (loud) above the sustained tone and grows 24 dB for 18 dB of tone, about
   1.4 dB per dB. The concert grand's burst sits 0.4 dB above its sustain at both velocities and grows
   1:1; the felt upright preset sits at -0.5 dB. Once the attack has passed, the grand's 1-10 kHz noise is
   essentially digital silence (median about -118 dB), where the upright's carries soundboard, damper and
   room noise up to 14 dB above the studio floor. `piano.rs` scales the thud by `(v0/3)^1.3`, so the growth law is there; the level is what is
   missing. Different pianos (and VSCO's room) make this the least exact comparison, but the gap is large.
   On the top keys (F7) the knock is the sound: HNR is about 1 dB.
4. **Trumpet noise grows far too fast with level.** In the reference breath noise grows 1 dB per dB of tone
   (gamma 1.05) and its pulse locked to the lip cycle rises from 0.31 to 0.62 as it gets louder. PMS grows
   2.5 dB per dB, so the forte is 8 dB noisier than the reference (HNR 25.7 against 33.6) with 6-15 dB too
   much in 2-8 kHz, and its pulse falls (0.57 to 0.39). For `bb_trumpet`, `X_NOISE_Q` around 1.0 instead of
   1.158, a lower `X_NOISE_LP` (the reference's half power is 1.3-1.6 kHz, PMS's 3 kHz) and noise that is
   gated by the lip opening at forte would all move it the right way.
5. **Flute, clarinet and violin are too clean overall.** They are 5-10 dB above the reference's HNR. The
   flute shape is right in one important way: as it gets louder its tone barely changes while its breath
   rises about 7 dB, exactly like the reference. But its breath sits about 10 dB low at 2-4 kHz. Raising
   `air_gain` and `air_fc` a little for the flute, and `breath_noise` for the clarinet, is the cheap fix.
   The reference clarinet's breath is strongly locked to the reed cycle (pulse 0.38 against a chance level
   of 0.11); PMS's is 0.24, so `noise_sync` on the clarinet can come up.
6. **The contrabass is the one that is already close or a little noisy.** Its pulse matches; its HNR is
   10 dB lower than this reference, which may be a closer mic in VSCO's take. Leave it.

Attacks, for the record: violin pizzicato's burst is 9.5 dB over the ringing note and 16 ms long; spiccato
is -4.6 dB with its centroid near 6 kHz; trumpet staccato tonguing is -9.7 dB, 32 ms, centroid 6 kHz, two
thirds of it above 4 kHz. The jazz trumpet phrase has five attacks at a median -12.6 dB, 19 ms, starting
within 1 ms of the note, and an HNR of 21 dB: a real phrase carries about 12 dB more breath than a studio
long tone. PMS's trumpet forte tongue (-8 dB, 12 ms, 97% above 4 kHz) is close in level but too short and
too bright.

## Rows for the atlas

These rows are now in the EARS table of `cloning.py` (listener complaint, measurement, reference / ours):

- "Violin sounds filtered, no rosin" - residual half-power frequency - violin 3.4 kHz / 1.1 kHz
- "Bowing too smooth" - 1-10 kHz kurtosis of the residual in the sustain - violin f 62 / 3.3
- "Piano has no hammer" - attack burst over the sustain - upright 7.8-14.3 dB / grand 0.4 dB
- "Trumpet gets hissy when loud" - dB of noise per dB of tone between p and f - 1.05 / 2.48
- "Winds sound synthetic, too pure" - harmonics over the rest in the sustain - flute 32-38 dB / 41-48 dB

## Limits

- Nobody has listened to these stems yet. The numbers are cross-checked against each other and against the
  selftest, but the scrape bursts and the piano knock deserve a listen before anything is built.
- One player, one room and one take per dynamic for each instrument. VSCO's studio floor is close to the
  breath of the quieter takes (`clear` under 6 dB in several bands), so those bands describe the room.
- Very high or bell-like notes can still fool the pitch tracker; pass `--f0`.
- The sources were limited to what is hosted on GitHub; the larger archives (University of Iowa, Wikimedia
  Commons, archive.org) could not be reached from where this was run. `ref/residue/SOURCES.md` lists the
  files and their licences.
