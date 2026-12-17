# Moan, PMS, SYMP and VRIL • studio quality review

December 13, 2026 · Local source review and measured development builds

[Second pass — all 100 PMS programs, SYMP and VRIL](COLLECTION_PASS.md)

**The strongest evidence for PMS is the improvement on unseen performances.** In the archived v1 and v2 comparisons, every one of the 53 instruments with held-out spectral scores improved. The clearest remaining risk is that a model can match the average tone while losing a player's gesture or a note's natural decay. This pass found examples in the marimba tail, Moan's pressure routing and VRIL's parallel bass path.

## What is in the studio

| Surface | Count and meaning | How to investigate |
|---|---|---|
| PMS | 100 selectable instrument programs in the Rust suite and native PMS CLAP. 60 factory presets are separately tested. | [Suite catalog](../src/suite.rs) · [presets](../src/presets.rs) · [28 paired CC0 results](measurements/cc0-history.md) |
| Moan's SYMP bridge | 71 instrument IDs and 12 effect IDs. Some share an engine. Standalone SYMP and Moan have different source trees and factories. | [All 83 entries, model lineage and test plan](SYMP_INVENTORY.md) |
| VRIL | 11 reorderable processor slots, plus ProChannel and the restoration rack. 227 native presets. The browser bank contains 457 entries, including artist rigs and THR-II imports. | [VRIL effects and measurements](VRIL_QUALITY.md) |
| Moan | DAW hosting native SYMP and external CLAP instruments and effects, with arrangement, launcher, audio editing and modular tools. | [SYMP factory](../../Moan/crates/moan-symp/src/lib.rs) · [host bridge](../../Moan/crates/moan-studio/src/engine_sync.rs) |

One way to count playing choices is **171 instrument entries** across the PMS plug-in and Moan's SYMP picker. This includes overlapping families. A patch, a hardware target, a plug-in descriptor and a synthesis algorithm are different units. The 61 and 73 figures in older PMS documentation describe prior stages. The 28 figure covers the paired CC0 benchmark series alone.

### What PMS CLAP does

[CLAP](../crates/pms-clap/src/lib.rs) is the plug-in interface between this build of PMS and a DAW. One stereo instrument instance selects one program. Give a flute and a trumpet separate tracks to play them together. MIDI notes and gestures drive the model. The 15 host parameters include program, expression, mod wheel, room, wear and its components, seed, tuning, temperament, velocity curve and MPE members. The plug-in understands MIDI as well as native CLAP note events and per-note tuning, brightness and pressure. Which gestures are audible depends on the selected instrument.

The [local Apple Silicon build](../out/studio-pass/PMS.clap) was ad hoc signed and verified, then loaded in Moan's test host. It is an uninstalled development bundle in ignored output. The browser player, VST3 and installed products are separate builds.

## How the previous plans fit together

This history reconstructs the Gemini and Claude workflow from the project documents, saved scores and Git history. The commits generally share one author identity, so individual agent credit would be speculative. Revisions reviewed were PMS Education `4a1c47f`, Moan `636ef28`, standalone SYMP `70f3e50` and VRIL `c6da05c`, plus local changes. Sibling links assume the current directory layout.

1. **Early strings research.** The [earlier fidelity report](../../pms-physicalmodelingsynthesis/docs/REPORT.md) documents 11 SWAM string comparisons, persistent virtual MIDI, app-only capture, sounding-octave correction, section detuning, modal bodies and blind test material. Its phase-locked default source and higher sustain are important limitations. Preparing ABX pairs did not establish listening results.
2. **Capture and physical models.** The [roadmap](PROJECT_ROADMAP.md) records the shift to HAL captures, 28-mode bowed bodies, jet-driven flutes, lip and bore brass, clarinets and saxophones. It reports 55 trombone and 48 horn/tuba captures with clean tails. Its pending double-reed work was subsequently overtaken by the [reeds manifest](../tools/bench/manifests/reeds.json). The 61-model stage added hammer and soundboard interaction, bass pickups and fret contact, drum membranes, sympathetically coupled plucks and a common MIDI, wear and rendering layer.
3. **Engineering the performance.** The [atlas field guide](pms-atlas/cloning.py) connects listening faults to measurements. Excessive common vibrato makes a sax waver even when its average spectrum is right. Independent partial motion, phase dispersion, fingering-specific resonances and short onset/release corrections address different problems. Plucked-string work extracted partial tracks, stereo paths and room responses from phrases. The [ensemble specification](polyswam_behavioral_spec.md) covers 99 public parameters and 80 scenarios, from chord coalescing and player assignment through dynamics, humanization, tuning and stage placement for up to 16 players. This is a behavioral target, with separate [implementation and tests](../src/ensemble_engine).
4. **Playable products.** The rack, morphing, Studio, Web MIDI, WASM worklet and CLAP path developed alongside the library. The 73-model stage added mallets, organs and free reeds. Later work added steelpan, world instruments and historical keyboards. The [didgeridoo project](DIDGERIDOO_PERFORMANCE.md) put measured calls, mouth gestures and drones under MIDI and OSC control. Its [paper](paper/paper_source.html) separates recording coloration from the instrument. Replaying a recording's pitch and envelope measures reconstruction under known input, a different task from free performance.
5. **PMS expansion waves.** Through wave 5 the history records choir integration work, the offline SFZ pipeline and eight calibrations. Waves 6–10 brought the count to 18, added multi-resolution STFT and expanded MPE. Waves 11–15 brought it to 24 with external excitation, coupled resonators and SexOS host work. Waves 16–20 reached 28, added piano duplex and re-pedal behavior, bass fret buzz and 60 presets. The current native CLAP program selector follows the 100-item catalog. No extra choir program is assumed.
6. **Moan and SYMP.** The [v3 physical modeling plan](../../Moan/docs/SYMP_PHYSMOD_V3_REPORT.md) starts from measured formants and modal and waveguide engines, then proposes more stable coupling, hysteresis and offline fitting. The [modular plan](../../Moan/docs/AI_MODULAR_ARCHITECTURE_REPORT.md) covers routing, assistant tools and modular synthesis. Moan waves 0–8 added CLAP tracks, parallel routing, freeze, a launcher, MPE and Scala. Waves 9–15 added spectral repair, pitch and time tools, Apex, modulation, clip gain and SIMD. Waves 16–20 include control room, VCA, sidechain, modular import, stem separation and wavetable resynthesis. SYMP's own releases cover vintage analog, FM, chiptune, modular, modal, hybrid and effects families. See the [inventory](SYMP_INVENTORY.md) for the exact implementation selected in Moan.
7. **VRIL.** Early work benchmarked NAM inference, circuit drive, oversampling and control response. Waves 0–8 covered native presets, stereo, delay reporting, reference EQ, dual IRs, split bass and tempo sync. Waves 9–15 added feedback and optical compression, clocked BBD, linear-phase EQ, ProChannel, voice tools, drive circuits and a larger numerical test suite. Waves 16–20 added speaker impedance, acoustic feedback, dual amps and high-input stress tests.

## The workflow worth keeping

1. **Specify the performance.** Record the source, version, preset, dry or room chain, sounding pitch, velocity, controllers, tuning and exact timed note events. Keep CC0 SFZ renders with their [library and hash](../ref/marimba/SOURCES.md) separate from licensed black-box measurements.
2. **Reject bad evidence.** The [capture protocol](CAPTURE_METHODOLOGY.md) uses CoreMIDI and a 48 kHz, 16-bit stereo HAL recorder, with at least 1.3 seconds after note-off. Require no clicks or dropouts, peak between −45 and −0.5 dBFS and final 100 ms below −55 dBFS RMS. Earlier packet drops produced spurious modulation. The [bench notes](../tools/bench/README.md) also flag wrong octaves, silent string notes, monophonic divisi and a detuned piano preset.
3. **Measure the reference against itself.** Repeat a performance and estimate natural variation before chasing small errors. [floor.json](../tools/bench/floor.json) currently covers just ten IDs. Hold out a deterministic quarter of note clips where possible. For future sessions reserve whole pitches, gestures and unseen takes as well. A velocity held out at a known pitch is a weaker test.
4. **Fit the right mechanism.** Compare onset, sustain, partial levels and drift, noise, tuning, envelope, stereo, decay and transitions. For percussion, inspect individual modes, crest, beat and body knock. Use [clone.py](../tools/clone.py), [voicing](../tools/bench/voice.py) and [phrase analysis](../tools/phrase.py) on training material. Keep the exciter, resonator, performance, microphone and room adjustable separately.
5. **Verify the player experience.** Rerender the same MIDI, run the [range and control checks](../tools/bench/gate.py), sweep wear, bends and pressure, then repeat through the actual host. Check audio at multiple block sizes. Use level-matched randomized listening trials for realism and preference. ABX discrimination and musical preference answer different questions.

## What the score archives establish

Unweighted medians of instrument summaries from [v1](../tools/bench/v1.json) and [v2](../tools/bench/v2.json), using only IDs with both values. These historical files were read directly. They are not fresh renders of today's catalog.

| Error, lower is better | v1 | v2 | IDs improved |
|---|---:|---:|---:|
| Held-out log-mel spectrum, dB | 5.736 | 2.866 | 53/53 |
| Held-out relative harmonic levels, dB | 5.510 | 1.069 | 48/50 |
| Phrases, sweeps and grooves, dB | 5.912 | 3.726 | 49/50 |

The [28 CC0 pairs](measurements/cc0-history.md) tell a more mixed story. Harmonic error improved on 27, held-out spectrum on 22 and envelope on 19. Pan flute improved from 8.49 to 2.22 dB harmonic error while its held-out spectrum worsened from 6.64 to 6.91 dB. Those differences are why this review scores several properties separately.

## New PMS result • how long should a marimba ring?

The original low C lost about 65 dB by one second, versus roughly 9–15 dB in the training recordings. [The revised bar model](../src/mallet.rs) scales the fundamental loss with frequency, lets the arch-cut fourth partial persist on bass bars, adjusts impulse strength by register and velocity, and adds weak second and third harmonics with a high-frequency fade. The sound is still synthesized.

The old bench treated mallets as reeds. It estimated level and pitch from late in the note, sometimes after the bar had stopped ringing. Both builds below use **the same corrected early window** and the same 21 VCSL clips. The new strict option derives overall gain and tuning from 16 training clips only. The other five were withheld from this pass. Prior development may have used them. The old archived marimba scores use a different window and are unsuitable as this baseline.

| Mean absolute error on five held-out clips | [Before](measurements/marimba_before.json) | [After](measurements/marimba_after.json) |
|---|---:|---:|
| Envelope, dB | 17.522 | 2.516 |
| Log-mel spectrum, dB | 3.830 | 1.521 |
| Multi-resolution STFT loss | 1.795 | 0.453 |
| Attack, dB | 11.509 | 10.336 |
| Level, dB | 1.686 | 1.000 |
| Harmonics, dB | 4.544 | 4.642 |
| Pitch, cents | 1.186 | 1.536 |
| Body knock, dB | 5.580 | 6.856 |
| Side/mid balance, dB | 9.502 | 10.417 |
| Excess clicks | 0 | 0 |

**Keep this as a development candidate.** The tail and spectral improvements are large. The loss of body detail and stereo accuracy is audible material to investigate. All-note harmonic error fell from 5.27 to 4.83 dB despite the small held-out regression. The [36-second listening reel](../out/marimba-reference-before-after.wav) plays reference, old, new at four-second intervals. C3 starts at 0 seconds, C4 at 12 and G5 at 24. Each hit is matched by RMS over its first 250 ms to expose the tail. This labeled demonstration is separate from a blind trial.

The 54-note/dynamic gate found no muted, clipped, wrong-register or clicking notes, with worst tuning error 1.0 cent. It **still exits with five flags** for motor speed/depth, slap, glide and bloom. These shared controls had negligible effect on marimba. Preserve their NRPN positions for session compatibility and mark applicability in the UI. The [bench](../tools/bench/bench.py) also invalidates cached features after reference file changes and avoids duplicating individual SFZ manifests.

## Cross-project results

- **Moan** now forwards live channel aftertouch to native SYMP and hosted CLAP. The [integration test](../../Moan/crates/moan-studio/src/engine_sync.rs) loaded the actual PMS bundle at 48 kHz with 128-frame blocks. Paired renders matched for 8,192 frames before pressure. Over the next 8,192 frames, the difference between pressure 0 and 127 measured 0.1841 RMS on B-flat trumpet and 0.1125 on concert flute. This proves the gesture changes output. Internal track playback of recorded controls needs separate work.
- **SYMP** now has corrected triangle corner smoothing, fractional hard sync in Moan's Halcyon and less post-body saturation in Moan's neural violin. The latter reduced A4 power above 6 kHz from −33.78 to −36.40 dB. [Details and limits](SYMP_INVENTORY.md).
- **VRIL** now preserves the crossover fundamental during parallel mixing, aligns bypass paths, corrects FET ratio behavior, stabilizes the flanger sweep and measures edge transients more accurately. [Detailed results and effect priorities](VRIL_QUALITY.md).

## Astra plan and release criteria

No Astra-specific runtime or skill was exposed in this session. Three parallel Codex agents handled SYMP, Moan and VRIL while the main pass handled PMS, routing, validation and reporting. The following plan uses the same division of work with shared evidence.

| Priority | Experiment | Evidence before promotion |
|---|---|---|
| 1. Restore trustworthy references | Re-capture compromised strings, older winds and section divisi. Gather every semitone at three dynamics, two takes, and separate dry and room versions. Reserve scales and phrases before tuning. | Capture checks, sounding-note labels, hashed manifests and repeatability per register. Reject silent or mislabeled takes. |
| 2. Make the model respond like a player | Start with marimba frame/body knock and stereo, handpan decay, steelpan attack, then horn valve versus slide transitions, bow changes and reed releases. The [horn notes](../../symp/docs/SWAM_HORN_GAP.md) flag 120–200 ms settling in a prior SYMP demo. | Compare low, middle and high registers, repeated strikes, transitions and quiet endings. Require held-out improvement beyond repeat variability and review individual regressions. |
| 3. Match synth behavior | Give Freyja, Halcyon, Monolith, Prophet-style, Moog-style, FM and modular families separate fixtures. Measure oscillator drift, sync, filter cutoff, drive, resonance, envelope retriggers, modulation depth and velocity. | Matched patches, test tones and musical riffs across sample rates, release tails and automation. Keep vintage variation bounded and reproducible. |
| 4. Stress every effect | Apply the [VRIL matrix](VRIL_QUALITY.md) to dry DI, drums, vocals and full mixes. Print matched professional plug-in settings and hardware returns when available. | Publish ratio, attack, recovery, aliasing, latency, mono sum, true peak and loudness alongside blinded listening decisions. Reject improvements caused solely by extra gain. |
| 5. Verify the whole DAW | Exercise live and recorded gestures, patch changes, session recall, freeze/bounce, offline rendering, hot bypass, sidechain and peak polyphony. | No dropped controls, NaNs, discontinuities or callback allocations. Log worst block time and dropouts at 44.1/48/96 kHz and 32–1024 frames. |
| 6. Test the SWAM goal | Randomize labeled tasks across the old build, candidate, SWAM where applicable and real-player recordings. Match short-term loudness and separate dry playing from production sound. | Collect player and listener judgments on realism, response and mix fit, with confidence intervals by family. Claim a win only for tasks with supporting evidence. |

## Reproduce this pass

From PMS Education, with a saved baseline executable built at `4a1c47f`, run the same current bench on both binaries. The references live locally under `ref/`. The temporary baseline used for the report is outside the repository.

```sh
cargo build --release
cargo test --release
cargo test --release --manifest-path crates/pms-clap/Cargo.toml
uv run --with numpy python -m unittest discover -s tools/bench
uv run --with numpy python tools/bench/bench.py score marimba --strict-holdout --bin /tmp/pms_a_before --json /tmp/before.json
uv run --with numpy python tools/bench/bench.py score marimba --strict-holdout --json /tmp/after.json
uv run --with numpy python tools/bench/gate.py marimba -v
cd ../Moan
PMS_CLAP_PATH="$PWD/../pms-education/out/studio-pass/PMS.clap" cargo test --offline -p moan-studio --bin moan hosted_pms_aftertouch -- --ignored --nocapture
```

PMS passed 128 release tests, one CLAP test and three bench tests. Two existing didgeridoo dead-code warnings remain. Moan passed ten targeted SYMP, host and bridge tests plus the opt-in PMS bundle test. The full DAW suite, external hardware captures and a listener panel were outside this verification. No plug-in was installed or published.
