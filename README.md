# PMS — Physical Modeling Suite in Pure Rust

[![Release & GitHub Pages](https://github.com/xirtus/pms/actions/workflows/release.yml/badge.svg)](https://github.com/xirtus/pms/actions/workflows/release.yml)
[![License: MIT OR Apache-2.0](https://img.shields.io/badge/license-MIT%20OR%20Apache--2.0-blue.svg)](#license)
[![Zero Dependencies](https://img.shields.io/badge/dependencies-0%20crates-brightgreen.svg)](#architecture)

**73 calibrated physical-modeling instruments across 11 acoustic and electro-mechanical families — written in 100% pure Rust with zero external crates, zero samples, zero recordings, and zero C++.**

> **Live Browser Studio (1.8 MB WebAssembly AudioWorklet):**  
> **[Play all 73 instruments live in your browser → `https://xirtus.github.io/pms/`](https://xirtus.github.io/pms/)**  
> Real-time stereo synthesis at 48 kHz with 73 photorealistic SVG instrument plates, live MIDI/MPE input, 5-Domain Wear, and zero server round-trips.

---

## Highlights

- **73 Instruments, 11 Families, One Trait (`PmsInstrument` / `Suite`):** Every instrument shares a unified control surface with MIDI CC, 14-bit NRPN, RPN (bend range, fine/coarse tuning), MIDI Learn, Program Change (`0..72`), release velocity, and MPE lower-zone expression.
- **Zero External Dependencies:** Both the core DSP library (`pms-education`) and the native CLAP 1.2 plugin (`crates/pms-clap`) compile with **0 external crates** and **0 lines of C++**.
- **Cross-Platform Native CLAP 1.2 Plugin (`PMS.clap`):** Ships for **macOS (Universal Apple Silicon + Intel)**, **Windows (x64)**, and **Linux (x64)** — and wraps cleanly to **AUv2** and **VST3** via [`clap-wrapper`](https://github.com/free-audio/clap-wrapper).
- **1.8 MB Real-Time WebAssembly Engine:** `src/wasm_rt.rs` compiles the entire 73-instrument suite to a single `pms_rt.wasm` (`1.8 MB`) running directly inside a browser `AudioWorklet`.
- **5-Domain Physical Wear (`src/wear.rs`):** Continuously age any instrument along five independent physical axes — **Tuning**, **Exciter**, **Loss**, **Noise**, and **Structure** (`CC 102–108`) — with deterministic per-unit seeds. At `wear = 0`, output is **bit-identical** to the calibrated reference instrument.
- **PolySWAM-Class Ensemble Orchestration Engine (`src/ensemble_engine/`):** Turns a single MIDI stream into up to **16 virtual acoustic players** with live chord coalescing, optimal voice-leading, range/overlap rules, 3-axis humanization (`Time`, `Pitch`, `Dynamics/Timbre`), many-to-many macro matrix, 8 conductor actions, 12-degree microtuning, and 2D acoustic stage positioning.
- **4-Corner 2D Preset Blender (`PresetBlender`):** Morph seamlessly in 2D (`morph_x`, `morph_y`) across up to **4 simultaneous physical-modeling instruments** with key/velocity splits, transpose, pan, and zero-allocation real-time stereo rendering.

---

## All 73 Instruments (11 Families)

| # | Family | Count | Instruments (MIDI Program Order `0..72`) |
|:-:|:-------|------:|:-----------------------------------------|
| 1 | **Bowed Strings** | 8 | Solo Violin, Solo Viola, Solo Cello, Solo Double Bass, Violin Section, Viola Section, Cello Section, Bass Section |
| 2 | **Brass** | 15 | Bb Trumpet, C Trumpet, Piccolo Trumpet, Bb Flugelhorn, Eb Flugelhorn, Alto Trombone, Tenor Trombone, Tenor-Bass Trombone, Bass Trombone, Contrabass Trombone, French Horn in F, French Horn in Bb, Euphonium, Tuba in Eb, Bass Tuba |
| 3 | **Woodwind Reeds** | 11 | Bb Clarinet, Eb Clarinet, Bass Clarinet, Soprano Sax, Alto Sax, Tenor Sax, Baritone Sax, Oboe, English Horn, Bassoon, Contrabassoon |
| 4 | **Flutes** | 5 | Concert Flute, Piccolo, Alto Flute, Bass Flute, VariFlute |
| 5 | **Basses** | 7 | P-Bass, J-Bass, MM Bass, Fretless Bass, Upright Bass, Violin Bass, 6-String Bass |
| 6 | **Plucked Strings** | 4 | Concert Harp, Celtic Harp, Classical Guitar, Fingerpicked Guitar |
| 7 | **Pianos & E-Pianos** | 6 | Concert Grand, Felt Upright, Honky-Tonk, Fortepiano, Tine Electric Piano (Rhodes), Reed Electric Piano (Wurlitzer) |
| 8 | **Acoustic Drums** | 5 | Studio Maple Kit, Rock Birch Kit, Metal Kit, Jazz Bop Kit, Extreme Kit |
| 9 | **Free-Reeds** | 4 | Concert Accordion, Tango Bandoneon, Chromatic Harmonica, Pump Reed Organ |
| 10 | **Organs** | 2 | Tonewheel Organ, Cathedral Pipe Organ |
| 11 | **Mallets & Percussion** | 6 | Rosewood Marimba, Motor Vibraphone, Concert Celesta, Tubular Bells, Acoustic Bongos, Acoustic Congas |
| | **Total** | **73** | **All switchable in real time via CLAP `Program` (`0..72`) or MIDI Program Change** |

---

## Native CLAP Plugin (`crates/pms-clap`)

`crates/pms-clap` implements the official **CLAP 1.2 C ABI** (`clap_entry`, `clap.audio-ports`, `clap.note-ports`, `clap.params`, `clap.state`) directly in pure Rust with zero external crates:

- **All 73 instruments** switchable via the stepped `Program` parameter (`0..72`) or MIDI Program Change (`0xC0`)
- **Sample-accurate event slicing** in `process()` with zero heap allocations during rendering
- Full **Note On/Off (with release velocity)**, **CLAP Note Expression** (per-note tuning, brightness, pressure), **Pitch Bend**, **CC / RPN / NRPN**, **MPE**, **5-Domain Wear**, **Expression**, **Room/Reverb**, **A4 Tuning**, and **Microtuning Temperaments**
- **AUv2 & VST3 Hosts:** Wrap `PMS.clap` into native macOS AUv2 or cross-platform VST3 using [`free-audio/clap-wrapper`](https://github.com/free-audio/clap-wrapper)

### Build the CLAP Plugin from Source

```bash
cd crates/pms-clap
RUSTFLAGS="-D warnings" cargo test --release
cargo build --release
```

Prebuilt bundles (`PMS.clap` + `pms-edu` CLI) for **macOS Universal**, **Windows x64**, and **Linux x64** are built automatically on every push and published on tagged releases via [`.github/workflows/release.yml`](.github/workflows/release.yml).

---

## Quick Start (CLI & Rust Library)

### CLI (`pms-edu`)

```bash
cargo build --release

# List all 73 instruments and their MIDI program numbers
./target/release/pms-edu list

# Inspect CC / NRPN control surface for any instrument
./target/release/pms-edu controls solo_violin

# Render a MIDI file through any instrument with physical wear
./target/release/pms-edu play song.mid --inst concert_grand --wear 0.4 --out out/song.wav

# Render through the PolySWAM-class Ensemble Orchestration Engine
./target/release/pms-edu play song.mid --ensemble ChamberStringsMed --out out/ensemble.wav
```

### Rust Library (`pms-education`)

```rust
use pms_education::{Suite, Wear};

let mut suite = Suite::new("solo_violin", 48_000.0, 2026).unwrap();
suite.set_wear(Wear::new(0.25, 7));      // 5-domain physical wear, deterministic unit #7
suite.cc(11, 110);                       // Expression
suite.note_on(69, 96);                   // A4

let (mut out_l, mut out_r) = (vec![0.0_f32; 256], vec![0.0_f32; 256]);
suite.render(&mut out_l, &mut out_r);

// Switch seamlessly across all 73 instruments via MIDI Program Change
suite.midi(&[0xC0, 50]);                 // -> Concert Grand
```

### 4-Corner Preset Blender

```rust
use pms_education::{BlendLayerConfig, PmsInstrument, PresetBlender};

let mut blender = PresetBlender::new(48_000.0, 42);
blender.set_layer(0, BlendLayerConfig::new("solo_violin"));
blender.set_layer(1, BlendLayerConfig::new("french_horn_f"));
blender.set_layer(2, BlendLayerConfig::new("concert_harp"));
blender.set_layer(3, BlendLayerConfig::new("pipe_organ"));
blender.set_control("morph_x", 0.35);
blender.set_control("morph_y", 0.60);
```

---

## Architecture & Calibration

- **Bowed Strings:** 2× oversampled (96 kHz) 2-segment velocity waveguide with exact closed-form McIntyre–Schumacher–Woodhouse (1983) hyperbolic stick-slip friction, dual-string crossfaded legato, 4 sympathetic open-string waveguides, and 28-mode stereo bodies.
- **Brass, Reeds & Flutes:** Coupled lip-reed, single/double-reed, and air-jet waveguides with continuous slide/valve gestures, hand-in-bell stopping, Harmon/straight/cup mutes, and bore radiation filters.
- **Pianos, Plucked, Basses & Mallets:** Multi-string inharmonic waveguides, nonlinear felt hammers, sympathetic duplex resonance, tine/reed electro-mechanical pickups, and calibrated modal resonator banks.
- **Drums:** Pure modal synthesis (`tools/drums/modal.py`, up to 512 modes per cymbal) excited by physical stick/beater strikes with residual noise fill — zero audio samples.
- **Reproducible Calibration Bench:** `tools/clone.py` and `tools/bench/` measure per-harmonic, onset, release, room, and phrase fidelity against reference performances.

---

## Ecosystem: PMS → SYMP → Moan → Sexos

PMS is the pure-Rust physical-modeling DSP foundation powering a complete open-source audio & operating-system stack:

| Layer | Project | Role |
|:------|:--------|:-----|
| **Physical Modeling DSP** | **[PMS (`xirtus/pms`)](https://github.com/xirtus/pms)** | 73 calibrated zero-dependency Rust instruments, Ensemble Engine, 4-Corner Blender, CLAP 1.2 & WASM |
| **Expressive Synth Host** | **[SYMP (`xirtus/SYMP`)](https://github.com/xirtus/SYMP)** | Physical & modal instrument engine, expressive MPE/MIDI control, and CLAP plugin architecture |
| **DAW & Rack Studio** | **[Moan (`xirtus/Moan`)](https://github.com/xirtus/Moan)** | Native Rust DAW, adaptive UI schema (`src/moan.rs`), multi-slot `PmsRack`, and live CLAP host |
| **Real-Time Audio OS** | **[Sexos (`Xaebia/sexos`)](https://github.com/Xaebia/sexos)** | Hard real-time, zero-allocation operating system target for deterministic audio synthesis |

---

## License

Dual-licensed under **MIT** or **Apache-2.0**, at your option.
