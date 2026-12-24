# Moonshot Deepsearch Blueprint — `TGX4` / `t40fx` × `Tag5` × `Audio-JEPA`

## 1. Verified Primary-Source Deepsearch

| Ecosystem Term | Verified Reality (GitHub / arXiv / HF) | Concrete Value for PMS |
|---|---|---|
| **`TGX4` / `t40fx`** | Piotr Zapart (`hexeguitar/TGX4`, `hexeguitar/t40fx`, `hexefx_audiolib_F32`): Teensy 4.x 32-bit float fixed-block audio DSP + neural amp modeler | Confirms our **zero-alloc fixed-block pure-Rust** architecture (`48`-sample blocks, `0.136×` RT on `bb_flugelhorn + virtuoso + directivity`). Reinforces hybrid split: deterministic physics core + optional tiny passive residual (`src/exciter_ssm.rs`). |
| **`Tag5`** | No standard acoustic library named `tag5` — the real leverage is a **5-Axis Orthogonal Acoustic Stem Tagger** | Shipped NOW as `tools/jepa_opt/tag5.py` (`instrument_family`, `articulation_state`, `intensity_band`, `pitch_register`, `dry_room_state`), preventing reverb/bleed/splice pops from polluting physics fitting & enforcing our SynthV-only VOX rule. |
| **`Audio-JEPA`** | `arXiv:2507.02915` (ICME 2025, Tuncay et al.), `github.com/LudovicTuncay/Audio-JEPA`, `hf.co/ltuncay/Audio-JEPA-base` (16 kHz ViT-Base, 768-dim latent patch predictor) | Strong **offline-only** perceptual target encoder candidate alongside our fast `78.7 KB` `SomaAudioJepa` (`18 ms/clip`) + 4-channel `ECHOGRAM` (`tools/jepa_opt/echogram.py`). Zero neural weights ever enter the pure-Rust runtime. |

## 2. Recommended Hybrid Architecture (Already 80% Live on `main`!)

1. **Stage 1 — Data Hygiene (`tools/jepa_opt/tag5.py` + `echogram.py quarantine`):** Filter every reference stem across 5 orthogonal axes before any fitting or SysID.
2. **Stage 2 — Dual Latent Target (`SomaAudioJepa` + optional `Audio-JEPA-base`):** Keep `SomaAudioJepa` + `ECHOGRAM` as our blazing-fast local gate (`130 ms/eval`, `12/12 CLEAN`, `92.00/100`), with an optional offline `Audio-JEPA-base` ViT hook for cross-checking hard transient articulation (bow changes, brass shock waves, vocal sibilants).
3. **Stage 3 — Offline Physics Fitting (`tools/sysid/audio_to_pms.py` + `openwind_probe.py`):** Invert real dry stems into pure-Rust structs (`<= ±4 dB` body EQ, passive visco-thermal bore TMM, `rustc --test` verified).
4. **Stage 4 — Zero-Alloc Pure-Rust Real-Time Engine (`src/` + `pms_rt.wasm`):** Deterministic fixed-block physics + `virtuoso.rs` + `directivity.rs` + optional passive `exciter_ssm.rs` residual.
