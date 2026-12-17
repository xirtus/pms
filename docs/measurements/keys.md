# Keys, mallets and percussion • December 13, 2026

## Eight instruments now stop ringing

The contact counter in [historic_keys.rs](../../src/historic_keys.rs) stopped at the end of the strike, leaving the next 128 samples of wear noise enabled indefinitely. This continuously excited the modes. Even mint voices could stay active because their attack and release envelopes stopped updating just above the voice retirement threshold. Contact noise now expires after the pulse plus 128 samples. Inaudible envelope residues are cleared.

I rendered one 12-second clip per instrument with the same 48 kHz bench, seed 42, wear 0.85, wear seed 99, note-on at velocity 100 and note-off after 200 ms. The table measures stereo RMS over seconds 11–12. The reporting floor is −150 dBFS. All eight now reach it.

| Program | MIDI | Previous dBFS | New dBFS |
|---|---:|---:|---:|
| Pianet T | 60 | −25.20 | ≤ −150 |
| Harpsichord | 60 | −16.02 | ≤ −150 |
| Clavinet | 52 | −33.44 | ≤ −150 |
| Timpani | 43 | −9.43 | ≤ −150 |
| Xylophone | 72 | −24.50 | ≤ −150 |
| Glockenspiel | 79 | −29.53 | ≤ −150 |
| Kalimba | 62 | −4.99 | ≤ −150 |
| Handpan | 57 | −14.79 | ≤ −150 |

The regression test also checks that the engine actually retires each voice at wear 0 and 0.85. It failed on the original Pianet T even at wear 0.

## Two vibraphone responses

The [vibraphone](../../src/mallet.rs) now has a continuous **Soft Mallet Response** control. Use CC27, NRPN index 12, or the engine control `soft_mallet`. Set it before the strike. At 0 it retains the original response. At 127 it applies the full softer dynamic curve and register-dependent fundamental decay. The control is appended only for vibraphone. All 21 default WAV renders matched the previous binary byte for byte. The 21 CC27=127 renders also matched the calibrated candidate.

The target was [VCSL Vibraphone – Soft Mallets](../../ref/vibraphone/SOURCES.md). I used 16 training clips to shape strike transfer and bar damping, then scored five withheld clips. The real-time model preserves its original pedal behavior. The SFZ tails continue to ring after key-up, so a large release difference remains. I did not weaken the damper to imitate that playback behavior.

| Held-out error, lower is better | Default | Soft |
|---|---:|---:|
| Level, dB | 3.830 | 2.401 |
| Envelope, dB | 12.750 | 11.699 |
| Relative harmonics, dB | 4.013 | 3.810 |
| Multi-resolution STFT loss | 1.040 | 0.841 |
| Held decay, dB/s | 2.851 | 2.601 |
| Attack, dB | 11.804 | 12.405 |
| Log-mel spectrum, dB | 2.656 | 2.817 |
| Pitch, cents | 1.255 | 1.335 |

Held decay compares stereo RMS at 0.50–0.75 s and 1.50–1.75 s. The remaining metrics use the standard [bench](../../tools/bench/bench.py) with strict training-only normalization. The common gain correction changed from +10.26 to +13.61 dB. Low velocities play more quietly by design. These five clips sample velocity combinations at familiar pitches. They do not establish accuracy on an unseen instrument or at every pitch.

An independent cross-check against nine existing [vibraphone captures](../../ref/mallets/vibraphone) favored the original response for spectrum (3.45 versus 3.80 dB), level (3.30 versus 4.31 dB) and envelope (5.64 versus 6.62 dB). That tradeoff is why the soft response is optional. The new tests cover held decay and velocity contrast at 44.1, 48 and 96 kHz, plus control ordering. All 13 mallet and historic-key unit tests passed.

## Independent recordings and reference gaps

The existing manifests for the 33 piano, drum, mallet, historic key, organ and free-reed entries cover 27 programs with at least one playable clip, including proxies. Rhodes, Wurlitzer, Pianet T, rock and jazz kits and accordion lack standard note manifests in this snapshot. Do not treat a passing range test as a reference comparison.

I also ran 58 grid and velocity recordings outside those manifests. I used filenames containing `_grid_` or `_vel_`, the bench's `build_named` onset/offset estimator, the early decay window and training-only normalization. Results below cover all eligible clips using default controls. File names supply pitch and velocity, but inferred note-offs and different effects make these diagnostic. The four clavinet files include auto-wah. A direct hardware match cannot be inferred.

| Directory under ref/ | Program | Clips | Spectral error, dB | Harmonic error, dB |
|---|---|---:|---:|---:|
| piano/mkiii | Rhodes | 10 | 7.74 | 10.81 |
| piano/pianet_t_orion | Pianet T | 10 | 6.46 | 7.87 |
| piano/clavinet_autowah | Clavinet | 4 | 11.27 | 7.00 |
| mallets/celesta | Celesta | 9 | 2.62 | 9.31 |
| mallets/steelpan | Steelpan | 9 | 8.19 | 9.30 |
| mallets/vibraphone | Vibraphone | 9 | 3.45 | 8.58 |
| mallets/marimba | Marimba | 7 | 5.64 | 6.79 |

The [handpan SFZ](../../ref/handpan/SOURCES.md) and [celesta SFZ](../../ref/celesta/SOURCES.md) both name Hand Chimes. The [steelpan SFZ](../../ref/steelpan/SOURCES.md) names Balafon. The [historic keys archive](../../ref/historic_keys/SOURCES.md) separately identifies eight actual FreePats handpan takes. With pitch from the filename, assumed velocity 95, note-off at 1.5 s and stem-based holdout, the two withheld E4 and F4 recordings gave 5.05 dB spectral and 12.27 dB harmonic error. Both hit the 120 ms alignment limit. Establish true impact times and strike force before refitting.

Use the [free reeds](../../ref/freereeds/SOURCES.md) and [organs](../../ref/organs/SOURCES.md) archive for targeted future checks. Renaissance organ presets cannot establish bandoneon, reed-organ or tonewheel accuracy. A Knight upright is a limited comparison for fortepiano, and FM keyboard patches cannot establish a physical clavinet match.
