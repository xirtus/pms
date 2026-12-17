# SYMP analog attacks and filter response

December 13, 2026

Each linked audition plays the previous Moan build and then the revision, with the second take starting at 1.237 seconds. The pair shares a gain adjustment and a five millisecond fade at the end of each take. Measurements use the original floating-point samples at 48 kHz, patch 0 and 128-frame buffers. MIDI notes 36, 60 and 72 have velocities 100, 55 and 115. Each lasts 9,472 frames. The remaining 18,944 frames capture release.

| Instrument | First 10 ms RMS, dBFS | Whole phrase RMS, dBFS |
|---|---:|---:|
| [Poly-5](../../../Moan/out/analog-next/poly5.wav) | −52.76 → −29.13 | −29.53 → −29.40 |
| [Monolith](../../../Moan/out/analog-next/sub37.wav) | −15.71 → −13.68 | −16.06 → −15.62 |
| [Monolith 4](../../../Moan/out/analog-next/monolith.wav) | −14.46 → −15.23 | −15.39 → −15.41 |
| [Dualis](../../../Moan/out/analog-next/dualis.wav) | −31.25 → −31.05 | −24.43 → −24.02 |
| [Binaura](../../../Moan/out/analog-next/binaura.wav) | −55.42 → −54.77 | −32.46 → −31.06 |
| [Acidic](../../../Moan/out/analog-next/acidic.wav) | −24.43 → −28.80 | −28.47 → −28.47 |
| [Horizon](../../../Moan/out/analog-next/horizon.wav) | −56.91 → −55.17 | −30.44 → −30.65 |

## What changed

[Moan's Poly-5](../../../Moan/crates/symp-dsp/src/poly5_pro.rs), the Prophet-style model, used to multiply the first note by two simultaneous 20 ms fades. Initializing the dry, wet, feedback and master levels on the first audio tick lets the programmed attack speak. Subsequent changes retain smoothing. The improvement applies to notes starting immediately after initialization or reset. Projects with a silent pre-roll already let these fades settle. The optional antialiased ladder also retains double precision through subtraction to reduce errors on small changes in drive. Standalone SYMP has a different Poly-5 engine and does not use this code.

[Monolith](../../../Moan/crates/symp-dsp/src/swtd_poly.rs), [Monolith 4](../../../Moan/crates/symp-dsp/src/semimod.rs) and Horizon now glide only from an actual preceding pitch. On a request for MIDI 36, Monolith used to begin at 48 and Monolith 4 at 59.964 in the glide test. Both now start at 36. This removes an unintended upward pitch offset from the first bass transient. Subsequent glides remain enabled.

The four-pole ladder shared by Monolith, Dualis, Binaura and Acidic now reads the current output at each pole, scales the feedback history by the correct state coefficient and follows the requested cutoff above the previous ceiling near 0.237 times the sample rate. At one quarter of the sample rate the first pole's small-signal gain measured 0.95750 with no resonance. Its theoretical value is 0.70711. All four slopes now stay within 0.001 of their respective theoretical gains at this cutoff, with resonance set to zero or 0.6 at 44.1, 48, 96 and 192 kHz. The glide and ladder changes also apply in [standalone SYMP](../../../symp/crates/symp-dsp/src/swtd_poly.rs).

Acidic's opening 10 ms lost 4.37 dB and Binaura's phrase gained 1.40 dB. Check these in existing mixes. These measurements describe the rendered gestures and filter response. No matched hardware recordings were used, so hardware fidelity and listener preference remain unverified.

## Tests

Run from each repository, omitting the Poly-5 module in standalone SYMP.

```sh
RUST_MIN_STACK=33554432 cargo test --offline -p symp-dsp --lib -- swtd_poly::tests semimod::tests poly5_pro::tests
```

28 Moan and 17 standalone tests passed across the main and supplemental runs. Coverage includes Moan's 512 Poly-5 patches, the 240 Monolith 4 presets, a full-resonance sweep with maximum drive, first notes after reset, and changing volume during playback.
