# Residue fixes, Dec 19 2026

Follow-up to [RESIDUE.md](RESIDUE.md). Andreas asked for the instruments to come closer to ChimeraX and for
the audio to be fixed where it still falls short. This page records what was measured on `main` (5fa1650,
Dec 18), what was changed, the numbers before and after, and what is still open, so the next agent can carry
on without measuring everything again.

## About ChimeraX

ChimeraX is the 26-page write-up the Dec 17 waves worked from (`chimerax_physmod.txt`, quoted as
"CHIMERAX #1" to "#6" and by page in `src/reed.rs`, `src/trumpet.rs`, `src/body.rs`, `src/violin.rs` and
`tools/bench/uncanny_gate.py`). The file itself was only ever in `/tmp` on Andreas's Mac and is not in this
repository, and no public ChimeraX synth repository turned up on GitHub or the web (searched Dec 19). What
it says is summarised in [CHIMERAX_DEEP_LEADS_STRINGS_BODY_SPACE.md](../CHIMERAX_DEEP_LEADS_STRINGS_BODY_SPACE.md)
and [CHIMERAX_DEEP_LEADS_WOODWINDS_BRASS.md](../CHIMERAX_DEEP_LEADS_WOODWINDS_BRASS.md). If the text is
added to `ref/`, compare it with this page first: these fixes come from measuring PMS against real
recordings, not from the write-up.

## Method

`tools/residue.py report` on 6 s clips from `pms_bench` (note on 0.3 s, off 4.3 s; velocity 60 and 110,
CC11 52 and 110 for wind and bow; violin A4, flute A5, clarinet D5, trumpet A5, piano C#4) against the same
VSCO-2-CE takes as RESIDUE.md. Bands are the residual per octave in dB against the harmonic total; `atk` is
the attack burst over the sustained tone. Scripts and renders for this run are in the project folder
`pms-chimerax-fixes/`.

## What changed

| change | file | why |
|---|---|---|
| Two cascaded 12 Hz DC blockers on the output, re-limited | `src/trumpet.rs` (`TrumpetSynth`), `src/violin.rs` (before the room) | The bb trumpet carried a DC offset of +0.017 at forte and the violin a sub-20 Hz drift 13-20 dB under the total. A microphone passes neither. It also inflated every noise measure: with it removed the trumpet's forte HNR goes from 22.1 to 38.5 dB, so the Dec 16 "too hissy" finding was mostly DC. |
| Direct keybed/hammer knock, `Knock` | `src/piano.rs` | The strike only went into the soundboard, whose modes ring long enough to count as notes, so no knock reached the microphone. Now a 5.5 ms decaying noise burst through 95 / 300 / 1200 Hz bands is added at the output, scaled by `Scale::knock`, `(v0/3)^1.7` and the existing `key_noise` control (`KNOCK_DIRECT` = 2.2). |
| Trumpet breath | `src/trumpet.rs` `X_BB_TRUMPET` | Once DC was out the trumpet was 5-9 dB too clean, 10-14 dB short at 1 kHz. `X_NOISE` 0.16 -> 0.55, `X_NOISE_Q` 1.158 -> 0.8, `X_NOISE_LP` 4800 -> 1000. Other brass presets unchanged. |
| Violin bow hiss | `src/bowed_string.rs` | Solo violin `hiss_scale` 0.29 -> 2.0 and hiss corner 7.2 -> 11 kHz. Raising the friction-noise corner (`noise_lp`) was tried first and moved 4-8 kHz by under 1.5 dB, so it was left at 2.4 kHz. Viola, cello, bass and sections unchanged. |

## Before and after

HNR (p / f), dB, and residual bands at 1, 2, 4 and 8 kHz for the forte take.

| | HNR before | HNR after | reference | 1k / 2k / 4k / 8k before | after | reference |
|---|---|---|---|---|---|---|
| violin | 14.7 / 21.1 (31.2 / 30.9 without DC) | 27.8 / 27.4 | 27.8 / 27.6 | -35.5 / -38.8 / -35.5 / -47.9 | -34.9 / -33.5 / -29.6 / -38.9 | -37.2 / -35.5 / -29.8 / -38.3 |
| trumpet | 31.9 / 22.1 (42.8 / 38.5 without DC) | 35.4 / 32.6 | 34.0 / 33.6 | -48.2 / -41.0 / -42.5 / -52.7 | -41.3 / -34.6 / -37.4 / -47.7 | -37.8 / -35.8 / -41.9 / -51.1 |

Piano attack burst over the sustained tone, dB (p / f):

| | before | after | reference |
|---|---|---|---|
| felt upright | 1.1 / 2.2 | 8.0 / 13.8 | upright 7.8 / 14.3 |
| concert grand | 0.1 / 0.6 | 4.6 / 8.6 | no grand reference; set about 4 dB under the upright |

Flute and clarinet were not touched and measure the same.

## Still open, roughly by how much it changes the sound

1. **Clarinet breath too bright at forte.** 2-8 kHz sits 12-15 dB over the reference (2 kHz -32 against
   -47 dB) while its HNR is right. The noise needs moving down in frequency, not down in level. The reed
   noise lives in the fitted `x[]` table and several paths in `src/reed.rs` (`breath_n_hp`, `turb_raw`,
   `baffle_turb_bp`); find which one carries the 2-8 kHz before tuning.
2. **Pianos have no noise in the sustain.** The grand's residual above 1 kHz is 10-20 dB under the upright
   reference and the felt upright's HNR is about 58 dB against 22-28. Soundboard, damper and room noise.
3. **Violin scrape bursts.** The reference forte has about ten 20 ms bursts per held note (kurtosis 62);
   PMS now gives 12. Rare, pressure-dependent slips in the bow model.
4. **Flute 3-4 dB too clean** at 2-4 kHz (`air_gain`, `air_fc`).
5. **Trumpet 1 kHz breath** still 3-6 dB short; a broad band near 1 kHz in the turbulence would close it.

## Tests

`cargo test --release --lib`: 314 pass. The 6 that fail also fail on `main` 5fa1650 without these changes
(`ensemble::every_preset_plays_a_chord_and_stops`, `midi::every_note_speaks_in_tune_at_pp_mf_ff`,
`midi::swam_cc_map`, `piano::room_hammer_and_pedal_follow_the_sample_clock`,
`reed::tongue_tip_damper_alto_sax_h3_and_virtual_player_comodulation_work`,
`sexos::sexos_resonator_host_zero_alloc_l1_and_cycle_guard`). All 31 trumpet tests pass, including the
clipping guard, which is why the trumpet's DC-blocked output goes through `soft_limit` again.

Nobody has listened yet. The numbers say these moved toward the references; the ears decide.
