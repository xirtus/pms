# Moan collection listening and engineering report

December 13, 2026 · Second pass · [First pass and Gemini/Claude workflow](STUDIO_QUALITY_REPORT.md)

[Open the local listening desk](../out/studio-pass/listen/index.html) in a browser. Start with steel guitar, sitar and vintage keys. Each program has a previous and current render. The desk includes 95 source excerpts and labels the kind of comparison. The 295 WAVs stay local. Keep them beside the HTML.

Only **11 of the 100 selected excerpts changed** at the desk's 16-bit resolution. A single isolated note misses changes to overlapping notes, sustain, modulation and long releases. The player adjusts active RMS with a peak cap, so use raw renders to judge output gain. The previous build includes the first pass's marimba changes.

The desk is now refreshed for the [subsequent voice pass](VOICE_PASS.md). The 11 changed excerpts above describe the earlier snapshot.

## What the recordings establish

[All 100 programs and scores](measurements/pms-collection.csv) · 1,742 scripted clips, including 323 held-out notes. The bench used strict holdouts for each of the 82 programs with manifests. Scores for unaffected engines were retained and the affected families rescored after the changes.

| Source status | Programs | Clips | Held out | How to interpret it |
|---|---:|---:|---:|---|
| Catalog match | 63 | 1,292 | 220 | Check capture quality before fitting |
| Substitute instrument | 15 | 351 | 87 | Useful for playback checks. A folk harp cannot establish banjo accuracy |
| Condition or labeling mismatch | 4 | 99 | 16 | Section violin and cello pitch labels, concert grand wear and upright variant need review |
| No manifest | 18 | 0 | 0 | 13 have an approximate recording. Five are model only |

For 26 programs the desk uses an additional recording, including 13 with a substitute in the scripted bench. The CSV retains both sources. The extra comparison measures mean absolute differences in normalized power across eight bands during the first active second, shorter for banjo. Pitch, touch and articulation can differ. Keep this measure separate from held-out spectral error.

**Missing matching recordings** include E-flat clarinet, Music Man bass, Wurlitzer, rock kit and jazz kit. These five have neither a usable script nor an additional comparison here. The separate electric guitar DI manifest has no corresponding catalog ID.

Every program also played three pitches at velocities 35, 85 and 122. The 900 renders had finite samples and a maximum peak of 0.99. Jazz kit 42 and Pianet T 96 fell below −80 dBFS RMS in the first half-second at velocity 35. Check the intended velocity curves before raising either. No scripted comparison flagged excess clicks.

## Changes listeners can test

* [Strings and plucked instruments](measurements/strings.md). Compensating waveguide delay across eight models reduced mean absolute tuning error from 19.66 to 1.47 cents on 24 notes. Nine of 11 reconstructed excerpts improved in pitch. Decay results were mixed. The sitar bridge now dissipates energy and its trim doubled. The late release dropped from −15.2 to −71.5 dBFS.
* [Keys and mallets](measurements/keys.md). Eight historic keyboards now end the wear pulse and retire idle voices. After 12 seconds at high wear their final second fell below the −150 dBFS measurement floor. Vibraphone's softer mallet is optional on CC27. Five held-out VCSL notes improved in envelope and harmonic balance but lost spectral and attack accuracy. The default preserves all 21 original renders.
* [Winds and brass](measurements/winds.md). Flutes, reeds and brass now handle overlapping releases and pedal priority. Shakuhachi tilt responds consistently across block sizes. All 65 checked isolated notes stayed identical. Ten reed phrases split evenly between improvement and regression, with average spectral error moving from 5.293 to 5.317 dB. Listen to the joins before changing the voicing.

## SYMP and the Moan bridge

[Inventory](SYMP_INVENTORY.md) · [249 render checks](measurements/moan-symp.csv). All 71 registered instruments and 12 effects played at 44.1, 48 and 96 kHz. The default patch played MIDI 36, 60 and 72 at varied velocities. Effects received a two-tone signal. Every run produced finite, nonzero audio with zero block-size RMS difference at seven decimal places for 128 versus 256 frames. The three affected analog IDs were refreshed after the clock change.

* [Analog timing](measurements/analog.md). More precise clocks corrected OB-X and Poly-60 modulation and Mono-D drift. A slow sweep previously lost 84.47 ms in one second at 192 kHz. The corrected error was under 0.000015 ms.
* [Standalone chip synths](measurements/chips.md). FM and DualOp gained smoother volume changes. PSG release to −60 dB now takes about 5.86 ms. The velocity gap moved from 20 to 14 dB against a 13.21 dB software reference. Some soft patches are louder. These standalone engines have no corresponding registered Moan IDs.
* Dense pressure events can no longer crowd releases out of the bridge queue. If all 128 entries are indispensable, an incoming release can force all notes off. Stress-test sustained chords under heavy automation.

## VRIL

[Consistency results](measurements/vril-consistency.csv) · [Earlier preset and dynamics review](VRIL_QUALITY.md). The new probe covers 27 configurations at three rates across 11 reorderable units and ProChannel, including six pedal, five compressor, four modulation and four reverb modes. It compares repeated half-second stereo bounces after reset and 128 versus 1,024 frames.

The neural amp retained gain smoothing and reverbs retained modulation phase. Their peak repeat differences reached 0.096815 and 0.045634 respectively. Reset now settles gain and restores phase. Modulation uses higher precision clocks. VoiceRack clears previous-take audio and adaptive state while preserving learned profiles. Its leakage test fell from 0.025866 to zero. All 81 runs showed zero reset and block differences at eight decimal places. Isolated internal peaks reached 1.361, so check gain staging before the final limiter.

## Release judgement

The release suite passed 137 PMS tests. The Moan SYMP and DSP run passed 339 tests, standalone SYMP passed 215, and VRIL passed 103 unit, 23 integration and two CLAP tests plus 44 numerical checks. The local Apple Silicon [PMS](../out/studio-pass/PMS.clap) and [VRIL](../../vril/out/studio-pass/VRIL.clap) bundles passed strict ad hoc signature verification. Moan loaded PMS and played trumpet and flute. Neither bundle was installed.

These checks establish specific tuning, gesture and repeatability improvements. A studio-quality verdict still needs listening evidence.

1. Capture the five gaps and replace substitutes with isolated notes and phrases at known velocities. Recheck the largest nominal held-out spectral errors first, especially erhu (12.797 dB), C trumpet (11.526), glockenspiel (11.043) and B-flat trumpet (10.157). Inspect trumpet source quality before fitting.
2. Blind-test matched phrases across registers and dynamics, including the two plucked pitch regressions and reed transitions. Keep a separate set of unseen performances for comparison with SWAM.
3. Record matched hardware sweeps and chords for the analog and FM families. Compare oscillator spectra, filter drive, modulation depth and envelope times for each patch.
4. Compare compressors at equal gain reduction and output loudness on drums and vocals. Measure transient retention, recovery and aliasing. Compare flanger notch travel, feedback decay and mono compatibility. The multirate tests alone cannot rank these effects against commercial plug-ins.

[Reproduction commands](../tools/bench/README.md#collection-pass)
