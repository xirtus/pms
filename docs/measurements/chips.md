# Standalone SYMP chip instruments • December 13, 2026

[ConsoleFM 16](../../../symp/crates/symp-dsp/src/md_fm.rs) has 80 patches combining a four-operator FM engine with an optional square-wave tone and noise generator (PSG). [DualOp 8](../../../symp/crates/symp-dsp/src/opl3.rs) has 40 two- and four-operator patches. These changes apply to the standalone SYMP checkout at `70f3e50` plus working edits. Moan contains separate DSP source files, but its [bridge](../../../Moan/crates/moan-symp/src/lib.rs) has no dedicated entries for either instrument. FM-4, Fami-8 and ChipBox are separate paths.

## Matching the PSG response

The local [measurement archive](../../ref/md_fm/md_fm_study_report.json) identifies the source as Plogue chipsynth MD. It includes 11 offline AU FM clips and four standalone PSG clips at 48 kHz. These are software references. The PSG and FM captures have different signal paths and must be compared separately.

The C4 PSG clips at velocities 25 and 120 measured −39.81 and −26.61 dBFS using both channels from 0.25 to 1 second. Their 13.21 dB gap exposed a mapping error. The engine directly assigned linear velocity to a logarithmic register. Converting amplitude into the nearest 2 dB register brought the raw tone gap from **20.00 to 14.00 dB**, within the half-step tolerance. This used both C4 clips for calibration. There is no independent velocity pair at another pitch in this set.

The four captures also show a sharp end to the tone, with residual energy decaying at different rates. The old register stayed on its quietest audible step for hundreds of milliseconds. The new engine latches the register at note-on and fades its amplitude at key-off with a 0.85 ms time constant. The raw tone falls 60 dB in **5.86 ms**, previously 606.74 ms at velocity 25 and 732.20 ms at 120. This is an engineering choice for the dry gate. The reference includes downstream filter decay and lacks exact note-off timestamps.

24 factory patches enable PSG tone by default. Their soft notes can be louder and their releases shorter. FM operator envelopes, the separate noise generator’s decay and the factory patch values are unchanged. Audition repeated notes and busy chords before release.

## Controller accuracy

The [regression test](../../../symp/crates/symp-dsp/tests/chip_response.rs) plays MIDI 60 at velocity 0.9, sends CC7 zero at frame 799, and compares 32- and 2,048-frame buffers at 48 kHz. Both engines now start a 1 ms volume slew at the event offset.

| Left-channel diagnostic | Old | New |
|---|---:|---:|
| ConsoleFM 16 peak absolute difference between buffer sizes | 0.21709 | 0 |
| DualOp 8 peak after frame 1,800 following mute | 0.12092 | below 0.000001 |

ConsoleFM formerly cached the gain at the start of each callback. DualOp ignored the event. Neither test measures a physical console or an OPL sound card.

## Verification and next comparisons

From the standalone SYMP workspace, run the following commands.

```sh
cargo test --offline -p symp-dsp --release
cargo test --offline -p symp-dsp --test chip_response -- --nocapture
```

All 211 library tests, three chip regressions and one horn integration test passed. The preset tests check that all 120 patches render audible, finite, bounded audio. The PSG regression covers both console clock settings. Matching all FM patches still requires an explicit register and board-filter mapping to the captured source. DualOp needs independent two- and four-operator references at known settings before hardware fidelity can be scored.
