<p align="center">
  <img src="docs/assets/pms_hero_banner.jpg" alt="PMS — Physical Modeling Synthesizer" width="100%" />
</p>

<p align="center">
  <a href="https://xirtus.github.io/pms/"><img src="https://img.shields.io/badge/%E2%96%B6%20LIVE%20WASM%20STUDIO-Play%20All%2073%20Instruments-F59E0B?style=for-the-badge" alt="Play Live WASM Studio" /></a>
  <a href="https://github.com/xirtus/pms/releases/latest"><img src="https://img.shields.io/badge/%E2%AC%87%20DOWNLOAD%20CLAP-macOS%20%C2%B7%20Win%20%C2%B7%20Linux-38BDF8?style=for-the-badge" alt="Download Native CLAP" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Instruments-73%20Across%2011%20Families-10B981?style=flat-square" alt="73 Instruments" />
  <img src="https://img.shields.io/badge/Rust%20Dependencies-0%20External%20Crates-A855F7?style=flat-square" alt="Zero Dependencies" />
  <img src="https://img.shields.io/badge/Samples-0%20MB%20(100%25%20Physics)-F97316?style=flat-square" alt="Zero Samples" />
  <img src="https://img.shields.io/badge/WASM%20Runtime-1.8%20MB%20Real--Time-22D3EE?style=flat-square" alt="1.8 MB WASM" />
  <img src="https://img.shields.io/badge/Plugin%20ABI-Pure%20Rust%20CLAP%201.2-6366F1?style=flat-square" alt="CLAP 1.2" />
  <img src="https://img.shields.io/badge/License-MIT%20OR%20Apache--2.0-94A3B8?style=flat-square" alt="MIT OR Apache-2.0" />
</p>

<h3 align="center">
  One zero-dependency, 100% pure-Rust physical modeling synthesizer covering the entire orchestra, band, percussion, organs, and world reeds — <em>not a single audio sample inside.</em>
</h3>

---

## Why PMS?

Traditional sample libraries weigh **50–500 GB** and still lock you into static recordings. **PMS** synthesizes every note from **first-principles acoustic physics** in **under 2 MB** of pure Rust:

- **Every Keystroke Breathes:** Lifting a key physically lifts the bow off the string, drops a felt damper onto the piano wire, or collapses the air column on a brass/woodwind reed — while the wooden body and concert hall keep ringing naturally.
- **Zero External Crates & Zero C++:** Compiles cleanly to **macOS (Apple Silicon + Intel)**, **Windows**, **Linux**, **Real-Time Browser WebAssembly (`AudioWorklet`)**, and **SexOS** (`target_os = "hermit"`) from a single auditable codebase.
- **5-Domain Physical Wear (`CC 102–108`):** Age any of the 73 instruments smoothly from *Mint* (bit-identical at `0.0`) to *Vintage / Worn-Out* across five independent physical domains: `Tuning`, `Exciter`, `Loss`, `Noise`, and `Structure`.
- **Polyphonic Voice-Leading Ensemble Engine:** Real-time Hungarian min-cost voice assignment, memory affinity, lookahead chord/legato coalescing, 3-axis decorrelated Human Touch, and Polyphony Lock.
- **4-Corner X/Y Hybrid Preset Blender:** Morph continuously between any 4 acoustic engines in real time (e.g. *Classical Guitar × Concert Harp × Solo Cello × Concert Grand*).

---

## Studio Visual Showcase

<table>
  <tr>
    <td width="50%">
      <img src="docs/assets/showcase_cello.jpg" alt="PMS Solo Cello — Diegetic Bow Position & Sordino" />
      <p align="center"><b>Bowed Strings</b> · Stick-slip bow friction, 4-formant wood body, <code>Sul Ponticello ↔ Sul Tasto</code> &amp; Sordino</p>
    </td>
    <td width="50%">
      <img src="docs/assets/showcase_guitar_lab.jpg" alt="PMS Classical Guitar — Pro Physics Lab & 4-Corner Morph" />
      <p align="center"><b>Plucked &amp; Pro Wave Lab</b> · Modal string rings, H1–H16 partial editor, Bezier curves &amp; 4-Corner Morph</p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/showcase_brass.jpg" alt="PMS Eb Flugelhorn & Brass — Diegetic Bell Mute & Studio EQ" />
      <p align="center"><b>Brass</b> · Lip-reed aeroacoustics, flutter tongue, growl, hand-stop &amp; Straight/Cup/Harmon/Bucket mutes</p>
    </td>
    <td width="50%">
      <img src="docs/assets/showcase_drums.jpg" alt="PMS Acoustic Modal Drum Kit — 200-Mode Bronze & Shells" />
      <p align="center"><b>Acoustic Modal Drums</b> · 200-mode B20 bronze cymbals, 1–2 ms stick transients &amp; snare wire physics</p>
    </td>
  </tr>
  <tr>
    <td width="50%">
      <img src="docs/assets/showcase_piano.jpg" alt="PMS Concert Grand & Vintage Pianos" />
      <p align="center"><b>Pianos &amp; Keys</b> · Weinreich resistive bridge coupling, Railsback stretch, sympathetic strings &amp; Felt/Honky-Tonk/EP</p>
    </td>
    <td width="50%">
      <img src="docs/assets/showcase_ensemble.jpg" alt="PMS Polyphonic Orchestral Stage & Multi-Instance Rack" />
      <p align="center"><b>Polyphonic Orchestral Stage</b> · Hungarian voice-leading, 3-semitone overlap zones &amp; Multi-Instance Rack</p>
    </td>
  </tr>
</table>

> **73 Photorealistic Pure-SVG Instrument Plates Included:** Every single instrument in [`docs/pms-studio/svg_plates/`](docs/pms-studio/svg_plates/) ships with its own custom scalable vector art plate and alternate finish variants — browse and play them all live at **[xirtus.github.io/pms](https://xirtus.github.io/pms/)** (with hardware **Web MIDI + MIDI Learn**!).

---

## All 73 Instruments Across 11 Acoustic Families

| Family | Count | Calibrated Models | Core Acoustic Physics |
|---|---:|---|---|
| **Bowed Strings** | 8 | Solo & Section Violin, Viola, Cello, Double Bass | Hysteretic stick-slip bow, torsional admittance, `A0/B1-/B1+` wood body, sympathetic strings, Sordino, Tremolo, Harmonics |
| **Brass** | 15 | Bb/C/Piccolo Trumpets, Bb/Eb Flugelhorns, 5 Trombones (Alto → Contrabass), F/Bb French Horns, Euphonium, Eb & Contrabass Tubas | Nonlinear lip-reed bore, continuous slide/valve gestures, Flutter Tongue, Growl, Hand-Stop, Straight/Cup/Harmon/Bucket mutes |
| **Woodwind Reeds** | 11 | Bb/Eb/Bass Clarinets, Soprano/Alto/Tenor/Baritone Saxes, Oboe, English Horn, Bassoon, Contrabassoon | Cylindrical & conical bore reflections, anti-Barkhausen reed junction, Subtone, Growl, Flutter, Formant shift, Pad noise |
| **Flutes** | 5 | Concert Flute, Piccolo, Alto Flute, Bass Flute, Borealis Flute | Air-jet labium delay, Open Cylinder / Closed Panpipe / Conical Traverso bore morphing, Overblow, Breath turbulence |
| **Free-Reeds** | 4 | Concert Accordion, Tango Bandoneon, Chromatic Harmonica, Pump Reed Organ | Millot–Baumann Bernoulli clearance flow, `LMMH` musette chorus, bellows shake, hand-cup wah, reed-box formants |
| **Organs** | 2 | Tonewheel Organ + Doppler Rotary Speaker, Cathedral Pipe Organ | 91 geared phase-locked tonewheels, 9 drawbars, 9-contact key click, dual-rotor Doppler horn/woofer, pipe chiff & wind sag |
| **Pianos & Keys** | 6 | Concert Grand, Felt Upright, Honky-Tonk, Fortepiano, Tine EP, Reed EP | Passive resistive bridge coupling, Railsback stretch, sympathetic string bank, velocity-to-hammer felt, continuous half-pedaling |
| **Plucked Strings** | 4 | Concert Harp, Celtic Harp, Classical Guitar, Fingerpicked Guitar | Two-stage singing string decay, 25–50 ms woody body knock, pluck-position comb, harmonic nodes & stereo room tails |
| **Electric & Upright Bass** | 7 | P-Bass, J-Bass, MM Bass, Fretless, Studio Upright, Violin Bass, Imperial 6-String | Exact magnetic pickup spatial combs, Finger / Pick / Slap / Pop / Harmonics / Ghost notes, palm mute, amp/cab voicing |
| **Tuned Mallets & Hand Perc** | 6 | Rosewood Marimba, Motor Vibraphone, Concert Celesta, Tubular Bells, Bongos, Congas | `1:4:10` arch-cut free-bar modes, motorized tremolo fans, nonlinear bronze chime bloom, Bessel membrane tension-stretch glide |
| **Acoustic Drum Kits** | 5 | Studio Maple, Rock Birch, Metal Punch, Jazz Bop, Extreme Blast | 200-mode B20 bronze cymbals & hi-hats, 1–2 ms stick impacts, snare wire rattle, shell tuning & overhead room |

---

## 60-Second Quick Start

### 1. Play Live in Your Browser (Zero Install)
Open **[xirtus.github.io/pms](https://xirtus.github.io/pms/)** — loads all 73 compiled Rust engines via a **1.8 MB `AudioWorklet` WASM** binary with full hardware **Web MIDI**, **MIDI Learn**, **4-Corner Morph Pad**, and **5-Domain Physical Wear**.

### 2. Drop Into Your DAW (macOS · Windows · Linux)
Download the latest release from **[Releases](https://github.com/xirtus/pms/releases/latest)** (`PMS-macOS-universal.zip`, `PMS-Windows-x64.zip`, or `PMS-Linux-x64.tar.gz`) and copy **`PMS.clap`** into your system CLAP folder:
- **macOS:** `~/Library/Audio/Plug-Ins/CLAP/PMS.clap` *(wrap to AUv2 for Logic Pro or VST3 via `clap-wrapper`)*
- **Windows:** `C:\Program Files\Common Files\CLAP\PMS.clap`
- **Linux:** `~/.clap/PMS.clap`

### 3. Render MIDI to 48 kHz Stereo WAV from the CLI
```bash
cargo build --release

# List all 73 instruments & MIDI program numbers
./target/release/pms-edu list

# Render a Standard MIDI File with any instrument (or multi-channel mapping)
./target/release/pms-edu play song.mid --inst classical_guitar --wear 0.15 --out out/guitar.wav

# Render through the Polyphonic Orchestral Ensemble Engine
./target/release/pms-edu play symphony.mid --ensemble ChamberStringsMed --out out/strings.wav
```

### 4. Embed Zero-Dep Pure Rust Into Your App, Game, or OS
```rust
use pms_education::{PresetBlender, PmsRack, Suite, Wear};

// Single calibrated instrument with 5-domain physical wear
let mut cello = Suite::new("solo_cello", 48_000.0, 42).unwrap();
cello.set_wear(Wear::new(0.18, 7));
cello.note_on(48, 104);

let (mut left, mut right) = ([0.0_f32; 128], [0.0_f32; 128]);
cello.render(&mut left, &mut right);

// Or blend 4 instruments with 2D equal-power X/Y morphing
let mut hybrid = PresetBlender::preset_acoustic_harp_guitar(48_000.0, 99);
hybrid.set_morph(0.45, 0.0);

// Or host arbitrary multi-instance racks via natural names
let mut rack = PmsRack::new(48_000.0, 2026);
rack.add_moan_default("guitar", Some(0));
rack.add_moan_default("drum", Some(9));
rack.add_moan_default("strings", Some(1));
```

---

## Built for the Open Pure-Rust Audio Ecosystem

**PMS** is the acoustic heart of a modular, zero-C++ Rust audio stack — use any piece standalone in your favorite DAW, or combine all four for the full native experience:

| Project | Role | Highlights |
|---|---|---|
| **[`xirtus/pms`](https://github.com/xirtus/pms)** *(you are here)* | **Acoustic Physical Modeling Synth** | 73 calibrated instruments · 73 pure-SVG plates · Real-time WASM & CLAP · Zero external crates |
| **[`xirtus/SYMP`](https://github.com/xirtus/SYMP)** | **Full Synth & Analog Studio FX Suite** | Semi-modular **Monolith 4** (240 patches), **ConsoleFM 16** (80 patches), **HexaFM 6** (`.syx` banks), **DualOp 8**, **WDF Amp / BBD Flanger / FET+Opto Comp** |
| **[`xirtus/Moan`](https://github.com/xirtus/Moan)** | **Cross-Platform Pure-Rust DAW** | Full DAW with PMS & SYMP built in as default tracks (`"guitar"`, `"drum"`, `"strings"`, `"accordion"`, `"organ"`, etc.) |
| **[`Xaebia/sexos`](https://github.com/Xaebia/sexos)** | **Non-POSIX Rust Microkernel OS** | Unlocks **`src/sexos.rs`**: cache-line-aligned lock-free Bell audio/MIDI rings, zero POSIX jitter, and 16-lane audio-rate cross-instance `SexosModBus` |

---

## Build & Verify Locally

```bash
# Run the full 96-test release suite (zero warnings, zero external crates)
RUSTFLAGS="-D warnings" cargo test --release

# Build the pure-Rust native CLAP 1.2 plugin
cd crates/pms-clap && RUSTFLAGS="-D warnings" cargo build --release

# Launch the local PMS Studio + SYMP Monolith 4 live web server
python3 tools/pms_studio_server.py --port 8765
# Open http://127.0.0.1:8765/ and http://127.0.0.1:8765/monolith.html
```

---

<p align="center">
  Licensed under <b>MIT OR Apache-2.0</b> · Built cleanly from acoustic physics with zero external Rust crates.
</p>
