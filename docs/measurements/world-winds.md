# World winds, erhu and hand drums

December 13, 2026 · [Model changes](../../src/world_winds.rs) · [Per-take distances](world-winds.csv) · [Comparison script](../../tools/bench/world_wind_comparison.py)

Each of the six models moved closer to its own instrument recordings on average. **32 of 34 approximate matches improved.** These are tuning results. The same recordings guided the changes.

| Instrument | Excerpts | Eight-band distance before → after, dB | What changed |
|---|---:|---:|---|
| Bagpipes | 8 | 3.995 → 2.828 | More energy in the chanter's upper buzz, less fifth harmonic, new partials roll out near Nyquist |
| Djembe | 7 | 14.243 → 5.405 | A bass strike excites higher skin modes over a longer cavity decay. Open and rim hits couple additional modes to the shell |
| Tabla | 6 | 7.277 → 5.482 | Extended the low kettle ring, added short shell knocks on the wooden drum and retuned upper partials |
| Erhu | 7 | 4.765 → 3.738 | Slower bow onset, narrower vibrato, less violin brilliance and a clearer membrane resonance |
| Shakuhachi | 3 | 10.552 → 9.371 | Narrow rim-air resonance and stronger edge excitation follow breath. Head tilt stays independent of Borealis mode changes |
| Pan flute | 3 | 5.145 → 4.876 | Adjusted bore losses and the balance of rim hiss and stopped-pipe harmonics |

The two regressions were `erhu_d6_sus_rr1` and `panflute_j008b`. The latter is substantially darker than the other panpipe examples. Shakuhachi recordings include strong low-frequency rumble, especially the 44 Hz peak in `shakuhachi_blow_11`. I preserved the playing pitch instead of adding recording noise.

The script measures the first active second with the collection bench's normalized band powers. Matching uses estimated notes or strike zones and velocity 90. Bagpipe recordings isolate the chanter, so both builds omit automatic cuts and drones in this test. Tabla Da takes use a simultaneous bass and treble strike. The main listening desk still plays a single treble note for that recording. The comparison script lists the exact MIDI pairings. Three listening-desk auditions now use corrected notes. Djembe bass is MIDI 40, Shakuhachi F4 is 65 and the low Zanka D3 is 50, below the catalog's recommended panpipe range.

## Separate scripted comparisons

The 21 erhu clips improved from 9.921 to 9.399 dB in spectral error and 8.898 to 7.777 dB in harmonic error. Five designated holdouts moved from 12.797 to 12.212 dB spectrally. Inspect the C5 sample before fitting further. Its prominent peaks occur around 1055, 2112 and 3167 Hz with little energy near the expected 523 Hz. This suggests a register mismatch. I left the source and manifest unchanged.

Recorder proxies became less similar. Across 21 scripted notes each, pan flute spectral error increased from 6.257 to 6.935 dB and Shakuhachi from 7.293 to 8.636 dB. The tuning decision favored the actual panpipe and bamboo recordings. More isolated, pitch-matched takes with known breath settings are needed.

The drums now follow channel bends and pressure through their release, including the return to zero. The embedded flutes no longer add aftertouch twice when another control moves. Seven world instrument tests and the catalog control-table check passed in release mode.

Run the field comparison from the repository root with a pre-change executable and the current release build.

```sh
uv run --with numpy python tools/bench/world_wind_comparison.py /path/to/previous/pms_bench
```
