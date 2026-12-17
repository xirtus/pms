# VRIL • punch, timing and studio effects

December 13, 2026 · [Main report](STUDIO_QUALITY_REPORT.md) · [All 457 preset measurements](measurements/vril-presets.csv)

**The biggest loss of punch was in routing.** A split bass path could sound fine alone but lose its crossover frequency almost completely as the dry blend reached halfway. That affects any effect using this routing. The compressor also let more sustained energy through than its ratio implied. Those two changes deserve a fresh listen with the same bass or drum take.

## What changed

| Path | Test and result | Why it matters |
|---|---|---|
| [Parallel routing](../../vril/src/chain.rs) | With all slots bypassed at 48 kHz, a 200 Hz sine at a 200 Hz LR4 split and 50% dry went from −92.93 dB gain to −0.0002 dB. | The summed crossover rotates phase by 180° at the split. Reconstructing dry from the same untreated low and high branches preserves that phase. With split on, even full dry now follows the crossover phase. |
| [Latency](../../vril/src/chain.rs) | A 127-sample linear-phase EQ and 72-sample limiter place the dry impulse at sample 199. Tests change the blend during the hit, cross a buffer boundary and clear history on reset. | Both clean paths now follow reported processing latency. The preallocated history holds 512 frames. Revisit capacity if new processors increase the present maximum of 382. |
| [FET compression](../../vril/src/dynamics.rs) | At 4∶1, a 12 dB input rise produced 6.82 dB more sustain before and 3.00 dB after. First-ms to body contrast rose from 7.00 to 14.03 dB. Initial RMS changed by only 0.003 dB. | The averaged feedback correction controls sustain while retaining the leading edge. The test uses a 1 kHz sine at −20 and −8 dBFS, 500 ms bursts, −30 dBFS threshold, normalized attack 0.60 and release 0.35. The regression covers 4∶1, 8∶1 and 20∶1 at 44.1, 48 and 96 kHz. External sidechain behavior is separate. |
| [Limiter blend](../../vril/src/dynamics.rs) | Dry, driven and compressed paths share the lookahead delay. A parallel hit now stays together at 72 samples at 48 kHz. | A premature dry transient could slip through the mix and create a second attack. |
| [BBD and through-zero flangers](../../vril/src/modfx.rs) | Matching grit automation at 32 versus 1,024 frames produced peak sample differences of 0.2114 and 0.0424. Both are now zero in the test. At 192 kHz, a 0.05 Hz sweep accumulated 84.47 ms timing error in one second, now under 0.00002 ms. | Smoothed grit drives phase and damping per sample. The higher-precision sweep and resettable noise seed make renders repeatable. Moving grit costs extra filter calculations. |
| [Profiler and match EQ](../../vril/src/profiler.rs) | A 2,765-sample stereo unit impulse at 48 kHz read −120 dB in the 40 Hz band at the first sample and −56.56 dB at sample 1,024. Both now measure the analytic −63.94 dB within 0.001 dB. | Centered overlapping windows conserve power at edges, fractional bins avoid double counting, and the solver skips unreachable bands at low sample rates. Old profiles should be remeasured before comparison. |

## Preset audit

The [browser bank](../../vril/docs/vril-studio/presets_bank.js) has 133 handcrafted entries, 90 artist and genre rigs, and 234 THR-II imports. Its 457 unique IDs supersede the README's 365 count. [Native code](../../vril/src/presets_bank.rs) has 227 presets. There is overlap. The counts describe different delivery paths.

I built the WebAssembly engine twice, from VRIL revision `c6da05c` and this working tree. The [Studio harness](../../vril/tools/render_harness.mjs) applied each preset to its designated deterministic riff for one second at 48 kHz and 128 frames per block. All 457 IDs were paired. Both runs had zero nonfinite samples, zero reported clipping, and a maximum sample peak of −0.88 dBFS. Mean preset RMS moved from −18.90 to −19.15 dBFS. This short check misses long tails, intersample peaks and some automation behavior.

**21 presets fell by more than 1 dB RMS**, including 19 by more than 3 dB. The largest drops were Industrial Techno Shred (10.01 dB), Parliament Auto-Wah (7.68 dB), FET 1176 All-Buttons Drum Smash (7.60 dB) and FET 1176 Aggressive Rock Vocal (7.05 dB). The [CSV](measurements/vril-presets.csv) orders the entire bank by change. Existing preset trims were preserved. Restoring the old RMS with automatic gain could flatten the very attacks being recovered. Compare longer matched-loudness clips with peak headroom before changing factory gains.

The [control audit](../../vril/examples/control_audit.rs) also ran 110 sweeps across 14 configurations during development. Its guitar stimulus flagged weak responses in gate attack, some sidechain controls and tape saturation. A centered stereo riff cannot adequately test stereo link, and selector steps are intentional. These are leads for targeted tests. The audit lacks the dedicated EQ slot.

## Comparison plan for each signal path

Use repeatable input levels, matched reference settings and a bypass capture. First compare raw transfer, latency and level. Then audition a second pair matched for loudness. A professional effect needs to improve the performance in context and stay predictable during automation.

| [Rack slot](../../vril/src/chain.rs) or subsystem | What to test next |
|---|---|
| Noise gate | Quiet guitar pickup hum, soft articulations and a decaying cymbal. Measure lost first milliseconds, hysteresis, chatter and release truncation. |
| Six drive pedals | Silicon OD, Tube Screamer, RAT, germanium fuzz, Klon and Big Muff paths. Match low-end pre-emphasis, asymmetric transfer, pick response and alias residual at matched output. |
| 12AX7 amp | Compare dry DI at low, breakup and saturated gain. Track sag recovery, tone-stack interaction, speaker impedance and sustained intermodulation. |
| Neural amp | Recheck NAM and AIDA-X captures at calibrated input gain, matching sample rate and processing history. Compare residual, transient and silence after reset. |
| Cabinet IR | Use impulses and two microphones. Check head alignment, polarity, dual-IR nulls, stereo crosstalk and mono fold-down. |
| Dynamics | Compare FET snap, VCA bus glue, optical memory, vari-mu recovery and limiter overshoot with drum, bass and vocal bursts. Include off-center transients, keyed ducking and gain-matched parallel blends. |
| Eight-band EQ | Sweep Q, gain, dynamic threshold and M/S placement in clean, tube and inductor modes. Check pre-ringing, latency, bypass and filter automation. |
| BBD flanger | Measure notch trajectory and depth, feedback sign, clock coloration, zero crossing and mono compatibility under host tempo changes. |
| Modulation rack | For chorus measure delay spread. For phaser track notch spacing. For wah measure the envelope threshold. For tremolo compare low/high balance and depth at zero. |
| Three-head echo | Separate the first repeat from feedback. Measure spacing, high-frequency loss per repeat, wow/flutter spectrum, saturation and stability through tempo jumps. |
| Eight-line reverb | Measure early arrival, density, octave-band decay, stereo correlation and gated release in hall, plate, spring and gated modes. Listen to exposed tails after a stopped transport. |
| [ProChannel](../../vril/src/prochannel.rs) | Verify gain staging through HPF, console drive, three compressor choices, EQ and trim. Compare a multi-track sum against matched isolated inserts. |
| [Restoration and voice](../../vril/src/restore.rs) | Test hum, click, clip, denoise, plosive, sibilance, rider, clarity, character and loudness stages with a clean reference plus known contamination. Score removed noise and damaged consonants separately. |
| [Stage](../../vril/src/acoustic_stage.rs) | Move sources and mics through the room. Check directivity, early arrival, bass coupling, feedback stability and mono downmix. |

## Verification

From the VRIL checkout, run the following commands. Repeat the final two against a clean baseline to compare results. The explicit WASM path keeps the tracked browser binary untouched.

```sh
cargo test --release
cargo test --release --manifest-path crates/vril-clap/Cargo.toml
cargo run --release --example vril_oracle
cargo run --release --example control_audit
cargo build --release --lib --target wasm32-unknown-unknown
node tools/render_harness.mjs --wasm target/wasm32-unknown-unknown/release/vril.wasm --seconds 1 --json /tmp/vril-bank.json
```

103 unit tests, 21 integration tests, two CLAP tests and 44 numerical checks passed. The [local VRIL CLAP](../../vril/out/studio-pass/VRIL.clap) is an ad hoc signed Apple Silicon development build. It passed signature verification. The effect bundle has yet to be exercised in a live Moan session. These checks establish specific timing, gain and stability properties. Comparisons with commercial studio plug-ins and listening preference remain open.
