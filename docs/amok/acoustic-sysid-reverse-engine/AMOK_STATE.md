# AMOK State: `acoustic-sysid-reverse-engine`

- **Started:** 2026-12-23
- **Baseline:** `ef5500f` (Claude's latest `e788369` + `Soma-Audio-JEPA` `71ac945`)
- **Mission:** Reverse-engineer exact resonator, exciter, vocal-tract, and residual physics directly from real reference audio into pure-Rust PMS & VOX engines (`src/bowed_string.rs`, `src/violin.rs`, `src/trumpet.rs`, `src/reed.rs`, `src/vocal.rs`), gated by `Soma-Audio-JEPA` (`15/15`), `cargo test --release --lib`, and `gate.py`.

## Wave 1 Parallel Blitz (4 Strictly Disjoint Rust + SysID Slices)
| Slice | Mechanism | Owned Paths (Zero Overlap) | Target Bottleneck on `e788369` |
| :--- | :--- | :--- | :--- |
| **S1** | M1 Multi-Pitch Body Deconvolution | `tools/sysid/resonator_deconv.py`, `src/bowed_string.rs`, `src/violin.rs` (`is_cello`), `out/sysid_wave1/cello/` | Solo Cello `JEPA 3.64`, `Surp95 2.73`, `Mel 7.74 dB` |
| **S2** | M2a Brass Phase & Lip-Closure Inversion | `tools/sysid/brass_exciter_sysid.py`, `src/trumpet.rs` (`BbFlugelhorn`), `out/sysid_wave1/brass/` | Flugelhorn `Phase 0.471` (Dec 10 rollback) |
| **S3** | M2b+M4 Reed Skewness & Residual Inversion | `tools/sysid/reed_residual_sysid.py`, `src/reed.rs` (`TenorSax`), `out/sysid_wave1/tenor_sax/` | Tenor Sax `Skew 0.67`, `timid_slur_dip` |
| **S4** | M3+M5 Kelly-Lochbaum Vocal Tract Inversion | `tools/sysid/kl_vocal_sysid.py`, `tools/sysid/cli.py`, `src/vocal.rs`, `out/sysid_wave1/vox/` | VOX `opera_diva` / `soprano_pop` `Mel 16.02 dB` |
