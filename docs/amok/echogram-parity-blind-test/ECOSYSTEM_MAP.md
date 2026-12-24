# Ecosystem Map — `echogram-parity-blind-test`

- **ECHOGRAM Core (`tools/jepa_opt/echogram.py`):** 4-channel negative-space engine (`E_ih`, `E_cp`, `E_gap`, `E_res`), `quarantine_check()`, `void_score()`.
- **ECHOGRAM Automated Atlas (`tools/jepa_opt/echogram_report.py`, `cli.py echogram-report`):** 13-second full 12-pair plate + SVG + HTML + JSON generator (`docs/research/echogram/`).
- **Ursula ECHOGRAM Proto (`docs/moonshots/echogram/echogram_proto.py`):** Pure-stdlib PNG renderer for 4-channel plates and Rosetta Stone hero strips.
- **SynthV Real VOX Corpus (`/Users/xmacbookm5/Projects/ursula/studio/renders/`):** Ground-truth Solaria, Natalie 2, and Kevin vocal renders (strictly replacing `ref/vocal_synth/wavs/`).
- **Soma-Audio-JEPA & Acoustic SysID (`tools/jepa_opt/`, `tools/sysid/`):** `gate.py`, `mel_autopsy.py`, `invert_virtuoso.py`, `kl_vocal_sysid.py`.
- **Workspace Skill (`.agents/skills/echogram-audit/SKILL.md`):** Permanent automated agent playbook.
- **Pure-Rust Engine (`src/`, `target/release/pms_bench`, `docs/pms-studio/pms_rt.wasm`):** Zero-dependency real-time physical modeling suite.
