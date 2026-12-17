# VSCO 2: Community Edition Curated CC0 Solo Multi-Samples

Curated dry multi-sample WAVs from **VSCO 2: Community Edition** (`sgossner/VSCO-2-CE`), verified and resampled from native `44100 Hz` to `48000 Hz` standard Microsoft PCM WAV (`afconvert --no-filler -f WAVE -d LEI16@48000` / `LEI24@48000`, `--src-quality 127`) for compatibility with `tools/bench/bench.py` (`FS = 48000`) and Python `wave.open`.

## License & Provenance
- **Source Library:** VSCO 2: Community Edition (Versilian Studios / Sam Gossner & Simon Dalzell)
- **Repository:** `https://github.com/sgossner/VSCO-2-CE` (commit `master`: `44030090`)
- **License:** **CC0 1.0 Universal** (`https://creativecommons.org/publicdomain/zero/1.0/`, verified in repo `LICENSE` and GitHub API `spdx_id: CC0-1.0`)
- **Note on Cello:** Solo Cello is **not present** in `VSCO-2-CE` (the repository contains only `Strings/Cello Section` and `Strings/Solo Contrabass`, so no `cello/` directory was populated).
- **Note on Violin Sustain:** `Strings/Solo Violin` provides `Arco Vib`, `spic`, `Pizz`, and `Trem` (no separate non-vibrato sustain folder).
- **Note on VSCO Octave Naming:** Checked against `SFZ` branch `.sfz` `pitch_keycenter` definitions; VSCO labels `Solo Violin/spic`, `Trumpet`, `Flute`, and `Clarinet` using Yamaha C3=60 convention (`SViolinSpic` `G2` = MIDI 55 / G3, `Trumpet` `C3` = MIDI 60 / C4, `Flute` `C3` = MIDI 60 / C4, `Clarinet` `D2` = MIDI 50 / D3), whereas `Solo Violin/Arco Vib` uses C4=60 (`G3` = MIDI 55).

## Curated Files (22 WAVs, 29.10 MiB / 30,515,630 bytes)

### `violin/` (5 files)
| File | Concert Pitch / Details | Format | Duration | Source URL |
|---|---|---|---|---|
| `violin/LLVln_ArcoVib_G3_p.wav` | G3 (MIDI 55), piano (`p`), arco vibrato sustain | 48000 Hz, 16-bit, 2ch PCM | 15.809s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Strings/Solo%20Violin/Arco%20Vib/LLVln_ArcoVib_G3_p.wav` |
| `violin/LLVln_ArcoVib_A4_f.wav` | A4 (MIDI 69), forte (`f`), arco vibrato sustain | 48000 Hz, 16-bit, 2ch PCM | 14.107s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Strings/Solo%20Violin/Arco%20Vib/LLVln_ArcoVib_A4_f.wav` |
| `violin/LLVln_ArcoVib_C6_f.wav` | C6 (MIDI 84), forte (`f`), arco vibrato sustain | 48000 Hz, 16-bit, 2ch PCM | 12.260s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Strings/Solo%20Violin/Arco%20Vib/LLVln_ArcoVib_C6_f.wav` |
| `violin/LLVln_spic_G2_v2_rr1.wav` | G3 (MIDI 55, labeled `G2`), loud (`v2`), spiccato/staccato | 48000 Hz, 16-bit, 2ch PCM | 2.221s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Strings/Solo%20Violin/spic/LLVln_spic_G2_v2_rr1.wav` |
| `violin/LLVln_spic_A3_v1_rr1.wav` | A4 (MIDI 69, labeled `A3`), soft (`v1`), spiccato/staccato | 48000 Hz, 16-bit, 2ch PCM | 1.029s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Strings/Solo%20Violin/spic/LLVln_spic_A3_v1_rr1.wav` |

### `trumpet/` (6 files)
| File | Concert Pitch / Details | Format | Duration | Source URL |
|---|---|---|---|---|
| `trumpet/Sum_SHTrumpet_sus_F2_v1_rr1.wav` | F3 (MIDI 53, labeled `F2`), soft (`v1`), sustain | 48000 Hz, 16-bit, 2ch PCM | 12.496s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Brass/Trumpet/sus/Sum_SHTrumpet_sus_F2_v1_rr1.wav` |
| `trumpet/Sum_SHTrumpet_sus_G3_v3_rr1.wav` | G4 (MIDI 67, labeled `G3`), loud (`v3`), sustain | 48000 Hz, 16-bit, 2ch PCM | 9.288s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Brass/Trumpet/sus/Sum_SHTrumpet_sus_G3_v3_rr1.wav` |
| `trumpet/Sum_SHTrumpet_sus_C5_v3_rr1.wav` | C6 (MIDI 84, labeled `C5`), loud (`v3`), sustain | 48000 Hz, 16-bit, 2ch PCM | 7.595s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Brass/Trumpet/sus/Sum_SHTrumpet_sus_C5_v3_rr1.wav` |
| `trumpet/Sum_SHTrumpet_susvib_D4_v2_rr1.wav` | D5 (MIDI 74, labeled `D4`), med (`v2`), sustain vibrato | 48000 Hz, 16-bit, 2ch PCM | 5.175s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Brass/Trumpet/susvib/Sum_SHTrumpet_susvib_D4_v2_rr1.wav` |
| `trumpet/Sum_SHTrumpet_stac_C3_v1_rr1.wav` | C4 (MIDI 60, labeled `C3`), soft (`v1`), staccato | 48000 Hz, 16-bit, 2ch PCM | 1.044s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Brass/Trumpet/stac/Sum_SHTrumpet_stac_C3_v1_rr1.wav` |
| `trumpet/Sum_SHTrumpet_stac_A4_v3_rr1.wav` | A5 (MIDI 81, labeled `A4`), loud (`v3`), staccato | 48000 Hz, 16-bit, 2ch PCM | 1.351s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Brass/Trumpet/stac/Sum_SHTrumpet_stac_A4_v3_rr1.wav` |

### `flute/` (5 files)
| File | Concert Pitch / Details | Format | Duration | Source URL |
|---|---|---|---|---|
| `flute/LDFlute_susNV_C3_v1_1.wav` | C4 (MIDI 60, labeled `C3`), soft (`v1`), sustain non-vib | 48000 Hz, 24-bit, 2ch PCM | 9.984s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Flute/susNV/LDFlute_susNV_C3_v1_1.wav` |
| `flute/LDFlute_susNV_E4_v3_1.wav` | E5 (MIDI 76, labeled `E4`), loud (`v3`), sustain non-vib | 48000 Hz, 24-bit, 2ch PCM | 9.254s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Flute/susNV/LDFlute_susNV_E4_v3_1.wav` |
| `flute/LDFlute_susvib_A4_v1_1.wav` | A5 (MIDI 81, labeled `A4`), soft (`v1`), sustain vibrato | 48000 Hz, 24-bit, 2ch PCM | 7.338s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Flute/susvib/LDFlute_susvib_A4_v1_1.wav` |
| `flute/LDFlute_stac_C4_v1_rr1.wav` | C5 (MIDI 72, labeled `C4`), soft (`v1`), staccato | 48000 Hz, 24-bit, 2ch PCM | 0.789s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Flute/stac/LDFlute_stac_C4_v1_rr1.wav` |
| `flute/LDFlute_stac_E5_v3_rr1.wav` | E6 (MIDI 88, labeled `E5`), loud (`v3`), staccato | 48000 Hz, 24-bit, 2ch PCM | 0.832s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Flute/stac/LDFlute_stac_E5_v3_rr1.wav` |

### `clarinet/` (6 files)
| File | Concert Pitch / Details | Format | Duration | Source URL |
|---|---|---|---|---|
| `clarinet/DCClar_susLong_D2_v1_rr1_sum.wav` | D3 (MIDI 50, labeled `D2`), soft (`v1`), sustain | 48000 Hz, 16-bit, 2ch PCM | 4.572s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Clarinet/susLong/DCClar_susLong_D2_v1_rr1_sum.wav` |
| `clarinet/DCClar_susLong_D2_v3_rr1_sum.wav` | D3 (MIDI 50, labeled `D2`), loud (`v3`), sustain | 48000 Hz, 16-bit, 2ch PCM | 7.833s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Clarinet/susLong/DCClar_susLong_D2_v3_rr1_sum.wav` |
| `clarinet/DCClar_susLong_F3_v2_rr1_sum.wav` | F4 (MIDI 65, labeled `F3`), med (`v2`), sustain | 48000 Hz, 16-bit, 2ch PCM | 11.732s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Clarinet/susLong/DCClar_susLong_F3_v2_rr1_sum.wav` |
| `clarinet/DCClar_susLong_D5_v3_rr1_sum.wav` | D6 (MIDI 86, labeled `D5`), loud (`v3`), sustain | 48000 Hz, 16-bit, 2ch PCM | 9.034s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Clarinet/susLong/DCClar_susLong_D5_v3_rr1_sum.wav` |
| `clarinet/DCClar_stac_F2_v1_rr1_sum.wav` | F3 (MIDI 53, labeled `F2`), soft (`v1`), staccato | 48000 Hz, 16-bit, 2ch PCM | 0.461s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Clarinet/stac/DCClar_stac_F2_v1_rr1_sum.wav` |
| `clarinet/DCClar_stac_D4_v3_rr1_sum.wav` | D5 (MIDI 74, labeled `D4`), loud (`v3`), staccato | 48000 Hz, 16-bit, 2ch PCM | 0.625s | `https://raw.githubusercontent.com/sgossner/VSCO-2-CE/master/Woodwinds/Clarinet/stac/DCClar_stac_D4_v3_rr1_sum.wav` |
