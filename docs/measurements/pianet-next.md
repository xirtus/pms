# Pianet T pickup calibration

The [Pianet engine](../../src/historic_keys.rs) now models 16 partials with interpolated reed response across seven pitches and velocity-dependent pickup response around middle C. The original nine modes missed a strong 1,045 Hz component on low C2. Longer upper-mode decay supports the sustained tone.

Mean distance fell from **0.35862 to 0.04378**. Two of ten notes scored below 0.02. C6 slightly regressed and the low C2 still needs more upper partials. Existing mixes may need gain adjustment.

| MIDI | Velocity | Before | After | Level error before, dB | After, dB |
|---:|---:|---:|---:|---:|---:|
| 36 | 90 | 0.82871 | 0.16964 | +7.1 | -1.3 |
| 48 | 90 | 0.45711 | 0.01739 | +11.0 | 0.0 |
| 55 | 90 | 0.17085 | 0.02053 | +11.7 | 0.0 |
| 60 | 90 | 0.40720 | 0.03513 | +10.4 | 0.0 |
| 67 | 90 | 0.38202 | 0.01491 | +5.5 | 0.0 |
| 72 | 90 | 0.05587 | 0.03697 | +4.2 | 0.0 |
| 84 | 90 | 0.04890 | 0.04916 | -3.7 | 0.0 |
| 60 | 30 | 0.24700 | 0.03062 | +8.7 | 0.0 |
| 60 | 75 | 0.46796 | 0.03513 | +9.6 | 0.0 |
| 60 | 122 | 0.52055 | 0.02831 | +12.7 | 0.0 |

I compared the first active second of each grid and velocity take in `ref/piano/pianet_t_orion` to the same note and velocity rendered with seed 2026, 20 ms delay and 2.5 s key-up. Activity starts above 3% of peak. Distance uses the 48-band normalized power profile. Level error is stereo RMS relative to the recording. The same recordings guided calibration. No phrase or pedal takes entered the fit. All five historic keyboard tests passed.
