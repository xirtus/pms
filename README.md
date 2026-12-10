# PMS Education — Clean-Room Physical Modeling Synthesis in Rust

Zero-dependency Rust library and CLI (`pms-edu`) for clean-room physical modeling synthesis, built for educational study and SYMP integration.

## v2 at a glance

61 instruments behind one trait, with no dependencies, no samples and no recordings.

- **One control surface.** Every instrument lists its controls with CC and NRPN numbers: `pms-edu controls <id>`.
  MIDI learn, program change, RPN and MPE all work.
- **Wear on everything.** CC 102 ages an instrument (tuning, hammers or strings, body, action noise, unevenness);
  CC 103-107 trim each part and CC 108 picks a different aged unit. At 0 the output is bit-identical to a new instrument.
- **Ensembles.** `src/ensemble_engine/` casts real instruments from the catalog into five presets.
- **A reproducible bench.** `tools/bench/` plays each engine with the same performance as each reference and scores both.
  v1 and v2 scores are in `tools/bench/v1.json` and `v2.json`; the atlas shows them side by side.

**Drums** ring through modes measured from the reference hits (`tools/drums/modal.py`, up to 512 per cymbal), struck
together by one blow; noise only fills what the modes leave over. The table holds mode data, not recordings.

**Voicing.** `src/voicing.rs` is the last stage of the strings, winds, basses and plucked instruments: the body's balance
per region, note and dynamic, and the small unsteadiness of a real player, both measured against the references
(`tools/bench/voice.py`). Harps and guitars also take each overtone's level, decay, starting phase and second
polarization, and the wooden knock, from the references (`tools/plucked/partials.py`).

**Known weak spots.** Reeds are the least accurate winds. The concert harp's sustain is no closer than before, only its
attack and knock. Brass, flutes and pianos have not had a voicing pass. The upright bass lacks finger and string noise.
The drum groove parts in the bench are transcribed from the audio, since the drivers that played them are not in the
repository.

```bash
./target/release/pms-edu list
./target/release/pms-edu play song.mid --inst steinway_d --wear 0.4 --out out/song.wav
./target/release/pms-edu play song.mid --ensemble ChamberStringsMed --out out/ensemble.wav
python3 tools/bench/bench.py compare tools/bench/v1.json tools/bench/v2.json
python3 tools/bench/gate.py
```

## Bowed Strings Family (Complete & SYMP-Ready)

Supports **Violin, Viola, Cello, and Double Bass** (Solo & Section):
- **2× oversampled (96 kHz) 2-segment velocity waveguide** with exact closed-form McIntyre–Schumacher–Woodhouse (1983) hyperbolic stick-slip friction solver
- **Dual-string crossfaded legato** (zero Doppler chirp on string crossings)
- **4-string physical gauge profiles** + **4 sympathetic open-string waveguides**
- **Least-squares fitted 28-mode stereo bodies** (`2.2–6.6 dB` H1–H8 MAE vs. black-box SWAM String Section captures)
- **Expressive & SYMP MIDI engine (`StringsSynth`):**
  - `PolyphonyMode::MonoStringCrossing` (velocity-mapped portamento) & `PolyphonyMode::AutoPoly` (divisi/double-stops)
  - Arco, Spiccato, Pizzicato, physical alternating-bow Tremolo, Harmonics (`Octave` / `Twelfth`), Sordino, Bow Lift (`OffString` / `OnString`), Manual Bowing (`dv/dt`), Divisi Anti-Phasing, 2D Stage (`source_angle`, `source_distance`, `mic_spread`), `440/432 Hz` tuning, Pitch Bend, 12-note Microtuning & MAQAM presets, CC64 Sustain, CC123 Panic.

### Library usage (for SYMP integration)
```rust
use pms_education::{InstrumentKind, MicroTuningPreset, PolyphonyMode, StringsSynth};

let mut synth = StringsSynth::new(InstrumentKind::Violin, 48_000.0, 8, 42);
synth.polyphony = PolyphonyMode::MonoStringCrossing;
synth.set_micro_tuning(MicroTuningPreset::Equal);
synth.control_change(11, 100); // Expression
synth.note_on(69, 96);         // A4
let (mut l, mut r) = (vec![0.0; 256], vec![0.0; 256]);
synth.render_stereo(&mut l, &mut r);
```

### CLI commands
```bash
cargo build --release
./target/release/pms-edu demo
./target/release/pms-edu showcase
./target/release/pms-edu features
./target/release/pms-edu render --inst violin --note 60 --dur 2.5 --players 8 --out out/test.wav
./target/release/pms-edu compare ref/violin/c4.wav out/match-violin-c4.wav
```
