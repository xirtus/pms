# PMS-Education: Comprehensive Clean-Room Physical Modeling & Reference Archive

Permanent index for agents and engineers continuing iterative physical-modeling synthesis (PMS) parity work across all acoustic instrument families (Strings → Brass → Woodwinds) for **SYMP (for Moan)**.

> **Scope & Methodology:** Strictly clean-room physical modeling + black-box CoreMIDI / CoreAudio HAL reference measurements (`tools/rec_blackhole.swift`, 48 kHz 16-bit PCM, `0 clicks`, `≥ 1.3 s` full release tails). See [CAPTURE_METHODOLOGY.md](CAPTURE_METHODOLOGY.md).

---

## Family Status & Reference Archive

| Family | Rust Engine | Reference Directory | Study Report / Curriculum | Status & Next Polish |
|---|---|---|---|---|
| **Bowed Strings** (Violin, Viola, Cello, Double Bass — Solo & Section) | `src/bowed_string.rs`, `src/body.rs`, `src/violin.rs`, `src/midi.rs` | `ref/{violin,viola,cello,bass}/` | `tools/fit_body.py` (28-mode LSQ bodies, `2.2–6.6 dB` MAE) | **SYMP-ready**; optional polish pass: re-capture refs with `tools/rec_blackhole.swift` + full tails |
| **Flutes** (Borealis Flute: Concert, Piccolo, Alto, Bass, Panpipe, Traverso) | `src/flute.rs` | `ref/variflute/` | `flute_aeroacoustics_curriculum.md` (`2.2–4.1 dB` MAE) | **SYMP-ready**; optional polish pass: re-capture refs with `tools/rec_blackhole.swift` + full tails |
| **Trumpets & Flugelhorns** (Bb, C, Piccolo, Bb Flugel, Eb Flugel) | `src/trumpet.rs` (`BrassSynth`) | `ref/trumpet/{bb,c,piccolo,flugelhorn,flugelhorn_eb}/` (`clean_study/` + `full_features/` 0-click) | `brass_aeroacoustics_curriculum.md`, `ref/trumpet/flugelhorn_eb/clean_study/study_report.json`, `full_features/suite_report.json` | **Calibrated to 0-click Eb Flugelhorn**; optional polish: re-capture Bb/C/Piccolo/Bb Flugel with 0-click HAL |
| **Trombones** (Alto, Tenor, Tenor Bass, Bass, Double Bass) | `src/trumpet.rs` (`BrassSynth`) | `ref/trombone/{bass,tenor,alto,tenor_bass,double_bass}/` (`55/55` 0-click full-tail) | `ref/trombone/trombone_study_report.json` | **Captured & built (`6/6` tests)**; ready for iterative harmonic polish |
| **French Horns, Euphonium & Tubas** (Horn F, Horn Bb, Euphonium, Tuba Eb, Bass Tuba) | `src/trumpet.rs` (`BrassSynth`) | `ref/horns_tubas/{horn_f,horn_bb,euphonium,tuba_eb,bass_tuba}/` (`48/48` 0-click full-tail) | `ref/horns_tubas/horns_tubas_study_report.json` | **Captured & calibrated (`5.1–6.1 dB` Horn MAE, `6/6` tests)** |
| **Woodwinds — Clarinets** (Bb, Eb, Bass Clarinet) | `src/reed.rs` (`ReedSynth`) | `ref/woodwinds/{clarinet,bass_clarinet}/` (`48/48` 0-click full-tail) | `clarinets_study_report.json`, `bass_clarinet_study_report.json` | **Bb Clarinet calibrated (`2.3–3.8 dB` MAE across 3 registers, `7/7` tests)**; Bass Clarinet captured with CC 20–30 FX sweeps |
| **Woodwinds — Saxophones** (Soprano, Alto, Tenor, Baritone Sax) | `src/reed.rs` (`ReedSynth`) | `ref/woodwinds/{soprano,alto,tenor,baritone}_sax/` (`77/77` 0-click full-tail + CC 20–23 FX sweeps) | `alto_sax_study_report.json`, `saxophones_full_report.json` | **All 4 Saxophones captured & verified (`±0.1–2.8 c`, `7/7` tests)** |
| **Woodwinds — Double Reeds & Flutes** (Oboe, English Horn, Bassoon, Contrabassoon, Flutes) | `src/reed.rs`, `src/flute.rs` | `ref/variflute/` (Flute); Double Reeds pending SWAM install | `flute_aeroacoustics_curriculum.md`, `src/reed.rs` conical double-reed spec | **Engines built & tested (`7/7` tests)** → ready to capture Double Reeds / SWAM Flutes when installed |

---

## Core Tools & Commands
- **0-click CoreAudio HAL recorder:** `tools/rec_blackhole.swift` → `/tmp/rec_blackhole <dur_sec> <out.wav>`
- **CoreMIDI study drivers:** `tools/iac_study.swift`, `tools/iac_note.swift`, `tools/list_au_params.swift`
- **Rust CLI & Tests:**
  - `cargo test --release` (6/6 passing, 0 warnings, zero external crates)
  - `cargo run --release -- demo` (Strings) · `flute` · `trumpet` · `compare <ref.wav> <cand.wav>`
