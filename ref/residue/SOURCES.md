# Sources for the residue study (docs/pms-atlas/RESIDUE.md)

The audio itself is not in the repository; these are the files the study used and where to get them.

## VSCO-2-CE (CC0 1.0)
Versilian Studios Chamber Orchestra 2, Community Edition, https://github.com/sgossner/VSCO-2-CE
(commit 440300901dfe9275fd84e0b7763af1f8443ae62e). Public domain dedication; no attribution required.
File names are an octave low against the measured pitch.

| file | folder | measured f0 |
|---|---|---|
| LLVln_ArcoVib_A4_p.wav, LLVln_ArcoVib_A4_f.wav | Strings/Solo Violin/Arco Vib | 440 Hz |
| LLVln_Pizz_A4_f_RR1.wav | Strings/Solo Violin/Pizz | 439 Hz |
| LLVln_spic_A4_v2_rr1.wav | Strings/Solo Violin/spic | 876 Hz |
| BKCtbss_SusNV_A1_v1_rr1.wav, BKCtbss_SusNV_A1_v3_rr1.wav | Strings/Solo Contrabass/SusNV | 110 Hz |
| LDFlute_susNV_A4_v1_1.wav, LDFlute_susNV_A4_v3_1.wav | Woodwinds/Flute/susNV | 880 Hz |
| LDFlute_stac_A4_v3_rr1.wav | Woodwinds/Flute/stac | 881 Hz |
| DCClar_susLong_D4_v1_rr1_sum.wav, DCClar_susLong_D4_v3_rr1_sum.wav | Woodwinds/Clarinet/susLong | 587 Hz |
| DCClar_stac_D4_v3_rr1_sum.wav | Woodwinds/Clarinet/stac | 581 Hz |
| Sum_SHTrumpet_sus_A4_v1_rr1.wav, Sum_SHTrumpet_sus_A4_v3_rr1.wav | Brass/Trumpet/sus | 880 Hz |
| Sum_SHTrumpet_stac_A4_v3_rr1.wav | Brass/Trumpet/stac | 881 Hz |
| Player_dyn1_rr1_020.wav, Player_dyn3_rr1_020.wav | Keys/Upright Piano | 278 Hz (C#4) |
| Player_dyn1_rr1_040.wav, Player_dyn3_rr1_040.wav | Keys/Upright Piano | 2844 Hz (F7, needs --f0) |

The upright piano samples are by Simon Dalzell / Ivy Audio; the folder's Info.txt says redistribution was
granted to Versilian, and the library as a whole is CC0.

## librosa example data (CC BY)
sorohanro - solo-trumpet-06, by Mihai Sorohan, Freesound sound 77711, https://freesound.org/s/77711/
Bb Amati trumpet, jazz loop in F at 90 bpm. Taken from https://github.com/librosa/data
(commit d151e0470d92f6bd3c8822e0f255e4376bdf6184, audio/sorohanro_-_solo-trumpet-06.*), decoded to WAV.
Licence: Creative Commons Attribution (the .toml there says 4.0, the .txt says 3.0). Credit Mihai Sorohan
if any part of it is published.

## PMS renders
`pms_bench`, 6.0 s clips, note on at 0.3 s and off at 4.3 s, velocity 60 (p) and 110 (f), CC11 52 and 110
for winds and bow: solo_violin 69, solo_bass 45, flute 81, bb_clarinet 74, bb_trumpet 81, concert_grand 61,
felt_upright 61. Measurements for every take are in results.json.
