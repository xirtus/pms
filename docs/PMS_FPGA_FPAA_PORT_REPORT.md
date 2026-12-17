# PMS on FPGA and FPAA — Full-Fidelity Port Report

**Date:** 2026-12-16  
**Repository revision inspected:** `4a1c47f` (with uncommitted working-tree changes)  
**Scope:** Preserve the full PMS sound and the full control set. No stripped-down “easy” tonal model.  
**Revision note:** This replaces the earlier PMS-Lite proposal. Removing the physics, calibration, effects, and control depth would not be a PMS port; that proposal is withdrawn.

---

## 1. Direct answer

**There is no FPGA or FPAA version of PMS today.**

More importantly, once the requirement is **full real sound plus full control**, the two platforms are not in the same category:

- **FPAA:** **Not feasible for full PMS.** An FPAA is a small field-programmable array of analog blocks. A typical Anadigm-class part has only a few Configurable Analog Blocks, a handful of analog I/O cells, and a switched-capacitor fabric aimed at filters, amplifiers, multipliers, and similar building blocks. It has no large sample memory, no general-purpose processor, and no way to host 107 calibrated engines, polyphony, long delay lines, reverb, wear, MPE, and the complete control set. It can host **an analog subcircuit or one small analog voice**, not the full synthesizer [1][2].
- **FPGA:** **Feasible for full PMS, but only if “FPGA” includes a processor/SoC.** A system-on-chip FPGA (for example, a Zynq-class or equivalent device with ARM cores, DDR, and an audio codec) can run the existing PMS Rust engine at full precision with the full catalog and every control. The FPGA fabric handles audio I/O, MIDI, and—later—verified accelerators. This preserves the real sound and controls.
- **Pure FPGA logic with no CPU:** This is the hardest interpretation. It means reimplementing all 107 engines and every calibrated table in hardware, with fixed-point or custom floating-point arithmetic and careful memory architecture. Some families could be done faithfully; the complete suite with full controls is a multi-year, high-risk project. It is not an “easy version.”

The “Easy” mode in the repository is only a UI abstraction (`UiMode::Easy` in `src/moan.rs`): six curated macro controls over the unchanged engine. It is not a simplified synthesizer and cannot be substituted for one.

**Recommended route:** build a **fidelity-first SoC FPGA version** that runs the full PMS engine unchanged on the processor side, with full MIDI/control exposure and audio I/O in hardware. Keep the FPGA fabric available for exact, verified accelerators. Treat the FPAA as an optional analog companion, not as the core synthesizer.

**Confidence:**

- Full PMS sound and controls on a **SoC FPGA** (same Rust DSP, full catalog): **8/10**, with the main risk being real-time performance and audio/MIDI integration.
- Full PMS in **pure FPGA logic** (no CPU): **2/10** within a realistic project; a multi-year, staged effort is required.
- Full PMS on an **FPAA alone**: **0/10** — not physically targetable.
- “Full sound and controls” plus “easy port”: **1/10** — those requirements pull in opposite directions.

---

## 2. What must be preserved

The codebase, not a simplified model, is the specification. At the inspected revision:

| Item | Current state | Consequence for a faithful port |
|---|---|---|
| Instrument coverage | **107 catalog entries** in `src/suite.rs` (the README’s 73 is stale) | Every engine and calibration table matters; replacing them with a generic model changes the product. |
| Code size | ~59,000 lines of Rust under `src/` | Full port is a large integration, not a small HDL exercise. |
| Numeric behavior | `f64` DSP throughout (~5,100 `f64` occurrences), with calibrated tables | Fixed-point approximations must be validated against the reference; changing precision can change timbre. |
| Memory model | `Vec`/dynamic allocation in many files, plus per-voice state and large mode banks | Pure hardware needs static memory pools; a CPU host needs no rewrite. |
| Effects and performance | Reverb/ambience, ensemble, wear, MPE, morph/blend, per-instrument controls | These are not optional if “full PMS” is the requirement. |
| Existing hardware support | No HDL, no FPGA/FPAA target, no `no_std` | Nothing can be reused directly for a pure-fabric implementation. |
| Strength | Zero external Rust crates and deterministic offline rendering | The existing engine can serve as the golden reference for every hardware variant. |

Examples that make the “simplified model” failure concrete:

- The **mallet** engine has 16 voices, up to 14 modes per voice, velocity-dependent contact behavior, multiple modal profiles, and `StageAmbience`; its character is not just a bank of four sine modes. See `src/mallet.rs`.
- The **plucked** engine includes modal strings, body modes, sympathetic strings, hand gestures, and ambience. See `src/plucked.rs`.
- The **organ** uses 91 phase-locked tonewheels, drawbars, percussion, scanner vibrato/chorus, rotary-speaker Doppler, and tube-style overdrive. See `src/organ.rs`.
- The **piano**, drums, winds, brass, and reeds all depend on their own excitation, coupling, loss, and calibration data.

A hardware version that omits those details may make a pleasant mallet-like tone, but it is not a PMS port. That was the error in the withdrawn PMS-Lite plan.

---

## 3. The FPAA reality

If the requirement is “full PMS on an FPAA,” the project has an unsatisfiable hardware constraint. This should be settled before any purchase or design work.

An FPAA such as the AN231E04 provides:

- Four Configurable Analog Blocks (CABs) and seven analog I/O cells.
- A fully differential switched-capacitor signal path.
- Predefined Configurable Analog Modules (CAMs) for functions such as filters, gain stages, and comparators.
- An external clock and sampled-analog behavior, not general-purpose digital computation.

That architecture is useful for **one small analog signal chain**. It is not a host for a 107-instrument software engine. Specifically, full PMS needs:

| PMS requirement | FPAA limitation |
|---|---|
| Long string/pipeline delays and waveguide-style feedback | No large sample RAM or arbitrary delay memory. |
| Hundreds of modes and many voices | Only a few analog blocks per device; each complex mode consumes analog resources. |
| `f64`-scale arithmetic and nonlinear models | Limited coefficient resolution, analog component tolerances, noise, and no general-purpose CPU. |
| Reverb, ambience, wear, ensemble, MPE, full CC/NRPN control | No control processor, no MIDI stack, and no memory for full state/automation. |
| 107 calibrated instruments | A small analog array cannot contain the corresponding models and calibration data. |

**What is feasible on an FPAA:** a single analog physical voice, or one stage of a physical model, with continuous analog controls and calibration. For example, a small resonator/filter bank, a body-resonance stage, or an analog excitation circuit. That can be an interesting educational or sonic addition, but it is not “PMS.”

**What is feasible in a hybrid system:** an SoC FPGA running the complete PMS engine, with an FPAA optionally inserted as an analog coloration stage. The FPAA must have a bypass path; otherwise it changes the full sound. The digital core remains the source of truth.

**What is not feasible:** an FPAA-only, full-suite, full-control, full-sound PMS. No scheduling change or clever use of the CAM library fixes the lack of memory, blocks, and compute.

---

## 4. Fidelity-first FPGA architectures

### Option A — SoC FPGA running the full PMS engine (recommended)

A system-on-chip FPGA board combines:

- ARM (or equivalent) application cores,
- FPGA fabric,
- external DDR memory,
- an audio codec with I²S/SPDIF/TDM, and
- USB/SPI/UART MIDI input.

The existing Rust crate can be cross-compiled for the board’s Linux (or real-time Linux) environment. The `Suite` API, all 107 instruments, all `f64` DSP, all effects, and all control mappings remain in place. A small audio host feeds the render calls and writes samples to the codec. MIDI is parsed by the existing PMS MIDI layer or routed through the host’s MIDI stack.

Why this is the highest-fidelity route:

- **No DSP rewrite.** The mathematical models, lookup tables, and calibration data are the ones already validated in the repository.
- **No control reduction.** Every CC, NRPN, RPN, MPE path, wear control, room control, and instrument-specific parameter is still available. The Easy/Pro distinction was only UI over this same engine.
- **No approximation of the physics.** The real contact behavior, body coupling, sympathetic strings, nonlinear loops, and so on remain.
- **Reversible.** Any future FPGA fabric accelerator can be checked against the CPU path; the CPU path stays as the reference.

Important precision caveat: the same Rust `f64` source is used, but transcendental functions (`sin`, `exp`, `powf`, etc.) can differ in the last bits between C math libraries and architectures. For golden regression tests, either allow a very small numeric tolerance or ship a consistent math implementation. This is a reproducibility detail, not a reason to simplify the model.

The FPGA fabric is still useful in this architecture:

- Audio interface and sample clocking.
- Low-latency MIDI and hardware control surfaces.
- Direct I²S/TDM routing.
- Later: accelerators for hot kernels (modal banks, delay lines, filters) **only if** they are verified to match the CPU reference within the agreed tolerance. A faster simplified model is not acceptable.

Resource and real-time questions remain, but they are integration questions, not model-fidelity questions. The worst-case PMS engine (large modal bank + reverb + polyphony) must be profiled at the chosen sample rate. If a kernel is too slow, optimize or offload that kernel; do not replace the instrument.

**This route is a port in the product sense, not a pure-logic port.** That distinction must be explicit. If the requirement is that the FPGA fabric alone must execute all DSP, see Option B.

### Option B — Pure FPGA logic / HLS, no CPU

The audio algorithms are implemented as hardware:

- Handwritten RTL, or HLS from a C/C++/SystemC model.
- Fixed-point or custom floating-point datapaths.
- Static state and memory for voices, modes, delay lines, and reverb.
- Hardware MIDI/control front end.

What makes full fidelity hard:

- The current `f64` expressions and transcendental functions must be reproduced or replaced with approximations that are validated per instrument. A fixed-point version can sound different, especially at low levels, at high modes, and in nonlinear feedback.
- Dynamic structures (`Vec`, voice pools, loaded modal banks) must become static pools or memory controllers.
- 107 engines carry their own calibration tables and parameter semantics. Each table and control range must be preserved.
- Reverb, ensemble, polyphony, and full control automation consume memory and arithmetic; a full-suite device needs a large FPGA and external DDR.

Feasible staging for pure logic:

1. Select **one complete PMS instrument** and port its full model—not a stripped version—including all its controls, effects, and calibration.
2. Verify against the CPU golden reference across notes, velocities, control sweeps, and sample rates. If fixed-point changes the sound beyond the acceptable tolerance, increase precision or retain the CPU path for that instrument.
3. Repeat family by family.
4. Only claim support for an instrument when every control and effect it exposes is implemented and verified.

This is a legitimate “full sound” hardware project, but it is not “easy” and not a short task. The 107-instrument suite as a whole is a multi-year effort at this level of fidelity.

### Option C — Soft-core CPU inside the FPGA

If the board must be an FPGA-only device but a hard ARM SoC is unacceptable, a soft-core CPU with a double-precision FPU could run a port of the Rust engine. It would still be a processor executing software, not a hardware implementation of the physics. Linux, the Rust runtime, memory, and FPU throughput would all be design constraints. This is a middle path, not a shortcut.

### Option D — SoC FPGA plus FPAA companion

The full PMS engine runs on the SoC as in Option A. The FPAA implements one selected analog coloring stage—for example, a body resonator or an analog excitation circuit. It must be bypassable. This can add an analog character not present in the digital engine, but it does not move the full PMS model onto the FPAA and it cannot be required for the faithful digital sound.

### MiSTer / DE10-Nano specifically

The MiSTer platform is built on the Terasic DE10-Nano, which is a real SoC FPGA and therefore belongs to the same family as Option A. It is not a throwaway idea; it is a useful low-cost candidate, with important caveats.

Hardware relevant to PMS:

- Intel Cyclone V SE `5CSEBA6` FPGA: **110,000 logic elements**, **5,570 Kbit block RAM**, **224 18×19 multipliers / 112 variable-precision DSP blocks** [3].
- Dual-core **ARM Cortex-A9 at 800 MHz** hard processor system (HPS) with **1 GB DDR3** shared between ARM and FPGA [4].
- Standard MiSTer core audio path is typically **48 kHz, 16-bit stereo** (some configurations use 96 kHz/16-bit HDMI audio). The FPGA fabric generates core audio; HPS Linux audio is mixed in through the framework [6].
- USB MIDI is possible through Linux (for example, the MidiLink daemon for selected cores), but a custom core/daemon integration is still required [5].

Three ways it could be used:

| MiSTer path | What it preserves | Main problem |
|---|---|---|
| **HPS software path:** cross-compile the full Rust engine for ARMv7 Linux, run the complete PMS engine on the Cortex-A9, stream audio/MIDI through a custom core | Full algorithms and all controls in principle | The Cortex-A9 is old and the engine is `f64`-heavy with reverb and up to 16 voices. Real-time performance at 48 kHz is **unproven and may be insufficient**. Output is likely 48 kHz/16-bit, below the engine’s internal precision. The stock MiSTer Linux audio path is not a low-latency synth audio stack. |
| **Fabric DSP path:** implement full PMS instruments in FPGA logic | Hardware execution | 110k LE and 112 DSP blocks are modest for the full 107-engine, full-control suite. Fidelity requires fixed-point/custom-float validation. The whole suite is not realistic on this device; one complete instrument family could be a real project. |
| **Hybrid:** HPS runs full PMS, FPGA fabric accelerates selected hot kernels exactly | Full sound if every accelerator is verified | This is the most plausible MiSTer-based route, but it is custom hardware/software work, not a stock MiSTer core. The A9 still has to handle the rest of the engine in real time. |

Important MiSTer-specific constraints:

- The stock MiSTer framework is designed around retro-computer/console cores, not around a general-purpose floating-point audio engine. Running a large Rust synthesizer on the HPS is off the normal path; it needs a custom core, Linux integration, and a reliable HPS-to-FPGA audio transport. The ALSA path to the FPGA mixer exists, but it is not a low-latency DAW audio interface.
- HPS audio passes through the FPGA framework. A custom core can expose an audio FIFO, but the latency/bandwidth/real-time behavior has to be verified.
- 16-bit output is a hard limit in the standard MiSTer audio path. If “full fidelity” means 24-bit/float output, MiSTer itself is a bottleneck. That is separate from the internal DSP quality, but it matters.
- The DE10-Nano is relatively inexpensive and available. A custom standalone Linux image on the same board is often a cleaner development target than trying to conform to the MiSTer menu/core framework.

#### Benchmark harness for the MiSTer

A full-engine throughput benchmark has been added at `src/bin/pms-bench.rs`. It builds every `Suite` instrument through the normal render path, holds a 16-note chord, and reports the real-time factor (`audio seconds / wall seconds`) per instrument. It does not disable DSP or substitute a simplified model.

Build the harness for the MiSTer's ARM/Linux side with the ARMv7 musl target:

```text
rustup target add armv7-unknown-linux-musleabihf
cargo build --release --bin pms-bench --target armv7-unknown-linux-musleabihf
```

A prebuilt static ARMv7/musl binary has been produced here at `out/pms-bench-mister` (stripped, SHA-256 `41f06b0bd50471219a154d689f530246321607d9f9cd061dd72c6a893428c1f8`). Copy it to a writable directory on the MiSTer, make it executable, and run it there. It has not yet been executed on MiSTer hardware in this session.

Suggested first run (the heaviest known engines on the host were drums, choir, and pipe organ, but the ordering can differ on ARM):

```text
chmod +x pms-bench-mister
./pms-bench-mister --seconds 1 --only choir_ensemble,studio_kit,rock_kit,pipe_organ,concert_grand,tonewheel_organ
```

If that passes, run all 107 instruments with a shorter duration first:

```text
./pms-bench-mister --seconds 0.5
```

The first run on the MiSTer is the real measurement.

On the host (Apple M5, 48 kHz, 16 held voices), a smoke run of all 107 instruments showed the worst engines around **4x real time** and a median near **40x**. That is a reference point, not a prediction for the 800 MHz Cortex-A9: the MiSTer is much slower, especially for `f64` work, so the measurement must be done on the board.

**Confidence for MiSTer specifically:**

- Full PMS running on the HPS with custom audio/MIDI integration and acceptable real-time behavior: **4/10** until a Cortex-A9 benchmark proves otherwise. It may run a reduced number of voices or lighter instruments, but “full suite with full effects” is not assured.
- Full PMS pure fabric on the DE10-Nano: **1–2/10** for the whole suite.
- One full-fidelity instrument family in fabric, or a hybrid HPS-plus-accelerator design: plausible as a research project, but still a large step beyond an “easy” port.
- If the real requirement is a cheap SoC FPGA that runs full PMS in real time, a **newer SoC FPGA** (for example, a Zynq UltraScale+ class board with Cortex-A53/A55-class cores and more DDR) is a better bet than a MiSTer. It costs more but removes the 800 MHz Cortex-A9 and 16-bit-output bottlenecks.

The honest conclusion: **MiSTer is in the right hardware category, but it is not a drop-in full-PMS platform.** The stock platform and its audio path can be part of a prototype; the full engine and full control set are more likely to work on the HPS of a more capable SoC FPGA, or on a custom MiSTer/DE10-Nano Linux build after real-time profiling.

---

## 5. Preparation plan

The sequence is deliberately fidelity-first. Do not start by writing HDL for a simplified model.

### Step 0 — Decide what “FPGA” means (blocking decision)

Choose explicitly between:

1. **SoC FPGA allowed** (recommended): the PMS engine runs on the integrated processor; the fabric provides I/O and, later, verified acceleration.
2. **Pure FPGA logic required**: no CPU executing the DSP. Scope becomes a staged, potentially multi-year reimplementation of individual engines in hardware.

Also decide whether FPAA is required in the signal path or is an optional analog companion. If an FPAA-only full PMS is required, the project should stop here: the hardware cannot meet the requirement.

### Step 1 — Build the golden corpus (about 1 week)

Before any new platform exists, render a large reference set from the current engine:

- All 107 instruments, across their full MIDI ranges.
- Multiple velocities and articulations.
- Every control, including CC, NRPN, RPN, MPE, wear, room/ambience, morph/blend, and ensemble modes.
- Polyphonic and multi-voice cases.
- Several note lengths and re-trigger patterns.
- Full effect tails and release behavior.
- Multiple sample rates if they will be supported.

Store either PCM or per-block hashes plus waveform metadata. The corpus is the definition of “the sound did not change.” It also protects against regressions in the existing engine while the hardware work proceeds.

### Step 2 — Establish the real-time performance target (2–3 days of bench work)

On the chosen SoC or candidate board, measure the worst-case engines and effects at the intended sample rate and buffer size. Include the full control/automation load. This tells you whether the CPU path is sufficient as-is and which kernels are candidates for fabric acceleration.

Without this measurement, an audio-glitch problem could be misdiagnosed as a model problem and lead to the wrong decision (for example, simplifying the engine). Do not simplify the DSP to hide an integration bottleneck.

### Step 3 — Bring up the full engine on the SoC FPGA

- Cross-compile the existing Rust library for the board’s architecture and OS.
- Write a real-time audio host around the `Suite`/instrument API.
- Connect the audio codec and verify signal format, clocking, and sample rate.
- Connect MIDI and expose the complete control surface.
- Use real-time scheduling and preallocated buffers in the audio thread.
- Keep the full `f64` engine. Do not add a “lite” mode.

Expected validations:

- The reference corpus matches on the CPU path within the agreed precision tolerance.
- All 107 instruments instantiate and render.
- Every control changes the intended parameter; no Easy/Pro filtering removes parameters.
- Audio runs at the target latency without x-runs under the worst-case test.
- MIDI/MPE/NRPN behavior matches the software engine.

### Step 4 — Add FPGA fabric coverage only after the CPU path is solid

The first fabric work should be infrastructure:

- I²S/TDM audio.
- MIDI UART or USB MIDI bridge.
- Sample clock and synchronization.
- Hardware control panel/encoders if required.

Then, optionally, accelerators:

- Modal banks or delay lines.
- Reverb/convolution blocks.
- Voice management.

Every accelerator must be checked against the full CPU reference. If it changes the sound, either improve precision or leave that instrument on the CPU. There is no “sounds close enough” shortcut when full fidelity is the requirement.

### Step 5 — Pure-fabric ports, only if that is the chosen constraint

If no CPU path is allowed, work one instrument at a time:

1. Extract the complete model, tables, and control semantics.
2. Choose numeric precision that satisfies measured fidelity tests.
3. Implement the full model in RTL or HLS, including effects.
4. Verify note/velocity/control behavior against the golden corpus.
5. Document the supported instrument and controls; do not claim full PMS support until all are present.

Give each family its own go/no-go gate. Do not use a simplified “representative” model to claim parity.

### Step 6 — FPAA work, if pursued

Keep this separate from the full PMS core. Select one analog stage or voice, define its controls, provide bypass, and measure it. Document that it is an optional analog module, not the PMS engine. If the FPAA is required to be the whole synth, see Section 3.

---

## 6. Effort and confidence

### If “FPGA” includes a SoC processor

This is primarily integration and real-time audio work:

- Hardware choice, board bring-up, audio, and MIDI: weeks.
- Full engine cross-compilation and control exposure: mostly reuse of the existing crate.
- Performance tuning and verification: depends on the sample rate, polyphony, and effects.
- No DSP rewrite is required to preserve the sound.

The full catalog and full control set come along with the existing code. The risk is whether the chosen SoC sustains the worst-case workload in real time, not whether the physics can be preserved.

**Confidence: 8/10** for preserving the full sound and controls on a **capable** SoC FPGA. The MiSTer/DE10-Nano’s 800 MHz Cortex-A9 and 16-bit output are weaker than that assumption; treat MiSTer as a **4/10** real-time candidate until benchmarked. The model preservation itself is not in doubt on the HPS path; real-time throughput and output resolution are.

### If the FPGA must execute all DSP in fabric

Every instrument is a new hardware design, and each must preserve its calibration and control behavior. Fixed-point replacement must be validated for each model; some models may need wider datapaths or memory than a small FPGA can support at full fidelity.

**Confidence: 2/10** for the complete 107-instrument suite in a realistic project window. One fully faithful instrument family is a more reasonable first target, but it is still not “easy.”

### FPAA-only

**Confidence: 0/10** for full PMS. This is a mismatch between the requirement and the hardware, not a matter of effort. A single analog voice or analog stage is feasible; the full synthesizer is not.

### Overall

- **Your actual goal — full sound and controls on FPGA:** achievable with high confidence **if a SoC FPGA is acceptable**. If the requirement is pure logic, the cost rises dramatically.
- **Full sound and controls on FPAA alone:** not achievable.
- **Full sound and controls, and easy:** not a coherent set of requirements. Fidelity is the hard part; “easy” would require removing it, which is exactly what should not happen.

---

## 7. Risks and what would change the confidence

| Risk | Effect | Mitigation |
|---|---|---|
| “FPGA” means pure logic, not SoC | Full-suite port becomes a multi-year hardware project | Decide now; use a soft-core/CPU path if acceptable, or stage one family at a time. |
| FPAA is required as the main synth | Requirement cannot be met | Re-scope FPAA to optional analog companion; keep the digital core on FPGA/SoC. |
| Real-time CPU load on the SoC | Audio dropouts or limited polyphony | Measure the worst-case engine first; optimize/offload hot kernels without changing the model. |
| Golden corpus does not cover all controls | Regressions hide in untested parameters | Build exhaustive control/MPE/NRPN/effect tests before porting. |
| Fixed-point or fabric optimization alters low-level sound | Fidelity loss despite matching block diagrams | Validate against the PCM corpus; keep CPU fallback for instruments that fail tolerance. |
| Math-library differences across platforms | Last-bit differences in reference comparisons | Use tolerances or bundle the same math implementation; do not treat tiny numeric differences as permission to simplify. |
| Toolchain/hardware lead times | Schedule slip | Choose supported boards/tools; keep the software route independent of FPAA availability. |

What would change the conclusion:

- If a specific **SoC FPGA** is selected with a working audio codec, MIDI path, and Linux BSP, confidence in the full-sound/full-control goal rises further.
- If a specific **pure-fabric** device and one full instrument family are chosen, confidence can be assessed concretely for that family, but not for the entire suite.
- If a specific **FPAA** is named and the requirement is only one analog voice or stage, a realistic prototype plan can be written. If the requirement remains full PMS, no FPAA specification will change the answer.

---

## 8. Recommended next actions

1. **Confirm the intended meaning of FPGA:** SoC with integrated CPU, or pure fabric logic. This decision changes the project from an integration effort to a multi-year hardware reimplementation.
2. **Remove FPAA-only from the critical path.** Decide whether FPAA is an optional analog companion; if so, define it as a bypassable stage, not the PMS engine.
3. **Generate the full PCM/control golden corpus from the current engine.**
4. **Choose a SoC FPGA board and its audio/MIDI path** if the recommended route is accepted. A MiSTer/DE10-Nano is a valid low-cost test bed, but first benchmark the full engine on its 800 MHz Cortex-A9 and check whether 48 kHz/16-bit audio is acceptable. If full real-time PMS is mandatory, prefer a newer SoC FPGA over the DE10-Nano.
5. **Profile the worst-case full engine** on that board; use the result to decide what, if anything, moves into FPGA fabric.
6. **Do not write a stripped-down model.** If a later pure-fabric engine is attempted, implement one complete instrument with all controls and validate it against the golden corpus.

The honest summary is: **the full PMS experience is a software engine first. FPGA can host it faithfully using a processor/SoC; FPAA cannot host it at all. A pure-fabric full-fidelity port is possible in principle, but it is a much larger, multi-year hardware project—not an easy version.**

---

## References

1. Anadigm, *AN231E04 Datasheet* — four CABs, seven analog I/O cells, switched-capacitor fabric, external clock.  
   <https://okikadevices.com/cdn/shop/files/AN231E04DSv2.1.pdf?v=10460664363751432085>
2. Anadigm, *FPAA Switched Capacitor Technology* training document — sampled-analog operation and sample-clock guidance.  
   <https://www.anadigm.com/_doc/trainingdocument2.pdf>
3. Intel, *Terasic DE10-Nano Kit* specifications — 110K LE, 5,570 Kbit memory, 224 18×19 multipliers, 112 DSP blocks, 1 GB DDR3.  
   <https://www.intel.com/content/www/us/en/developer/topic-technology/edge-5g/hardware/fpga-de10-nano.html>
4. MiSTer Project wiki — DE10-Nano/Cyclone V SE platform, 110,000 LE, 5,570 Kbit block RAM, dual Cortex-A9 at 800 MHz, 1 GB DDR3.  
   <https://github.com/MiSTer-devel/Wiki_MiSTer/wiki/Home>
5. MiSTer MidiLink — ALSA USB MIDI support for selected cores.  
   <https://github.com/MiSTer-devel/MidiLink_MiSTer>
6. MiSTer core audio path example — `audio_out.sv` (core audio plus Linux/ALSA audio mix, 48 kHz/16-bit path) and `alsa.sv`.  
   <https://github.com/MiSTer-devel/Arcade-Guardians_MiSTer/blob/main/sys/audio_out.sv>  
   <https://github.com/MiSTer-devel/Arcade-Guardians_MiSTer/blob/main/sys/alsa.sv>
7. Repository files inspected: `src/suite.rs`, `src/moan.rs`, `src/mallet.rs`, `src/organ.rs`, `src/plucked.rs`, `src/lib.rs`, `Cargo.toml`, and the benchmark harness `src/bin/pms-bench.rs`.
