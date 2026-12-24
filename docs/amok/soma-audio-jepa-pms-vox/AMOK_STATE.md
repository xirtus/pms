# AMOK State: `soma-audio-jepa-pms-vox`

- **Started:** 2026-12-23
- **Completed:** 2026-12-24
- **Slug:** `soma-audio-jepa-pms-vox`
- **Status:** **`ZERO_GAP_SIGNOFF`** (All 5 phases complete, 14/14 audit gaps closed, 18/18 unit tests PASS, 15/15 leak-free `J0-Audio` PASS, standalone `review.html` + 4 real data SVGs verified)
- **Mission:** Build and verify the unified offline **Soma-Audio-JEPA Reference → Calibration → Generation Optimizer** for **PMS** (`pms_bench`) and **VOX** (`singer.wasm` + native Rust vocal voices), proving `J0-Audio` superiority over Mel-L1 on real human-ear failure pairs, with zero gaps and a standalone visual `review.html`.

## Serial Spine ($S$ — Locked in Phase 0)
- `tools/jepa_opt/__init__.py`
- `tools/jepa_opt/schema.py` (`AudioFrameFeatures`, `TimestampAnomaly`, `JepaScore`, `OraclePair`, `ForgeVerdict`)
- `docs/amok/soma-audio-jepa-pms-vox/{AMOK_STATE.md, ECOSYSTEM_MAP.md, GAP_LEDGER.md, NEXT_150_IDEAS.md, PARKING_LOT.md}`

## Wave 1 Parallel Blitz (4 Strictly Disjoint Slices)
| Slice | Worker Role | Owned Paths (Zero Overlap) | Acceptance Verifier | Status |
| :--- | :--- | :--- | :--- | :---: |
| **S1** | Oracle Suite & `BASE_CAMP` Baseline | `docs/amok/soma-audio-jepa-pms-vox/oracle_suite/`, `BASELINE.md` | `oracle_suite/run_oracle.py --baseline` (`45/45` WAVs, `±0.000 dB` RMS lock, Mel-L1 `9/15 = 60%`) | `DONE` |
| **S2** | Phase-Aware Scattering-JEPA & Timestamp Microscope (`WB1+WB2`) | `tools/jepa_opt/features.py`, `tools/jepa_opt/jepa_model.py`, `tools/jepa_opt/microscope.py` | `test_jepa_core.py` + leak-free `J0-Audio`: `15/15 (100%)` full vs `14/15` random vs `12/15` shuffled (`18.5 ms/clip`, `78.7 KB` ckpt) | `DONE` |
| **S3** | WPE Blind Dereverb & JEPA Inverse-Dynamics Extractor (`WB3+WB5`) | `tools/jepa_opt/dereverb.py`, `tools/jepa_opt/inverse_dynamics.py` | `test_invert_dereverb.py`: Bach Cello `+36.4%` mod depth (`0.3650→0.4978`), `RT60=0.73/0.78/0.58s`, `0` oct jumps, `val_mae=0.1524` | `DONE` |
| **S4** | Unified PMS + VOX Forge CLI & Optimizer (`WB4+WB6`) | `tools/jepa_opt/forge.py`, `tools/jepa_opt/vox_adapter.py`, `tools/jepa_opt/cli.py` | `test_forge_cli.py` + live 6-iter SPSA `opera_diva` (`KEEP`, `1.7495→1.4341`, `-18.0%`) & 95s Flugelhorn microscope | `DONE` |

## Gate Ledger
- **Phase 0 (`SERIAL_SPINE`):** `DONE`
- **Wave 1 (`PARALLEL_BLITZ`, N=4):** `DONE`
- **Phase 2 (`GAP_AUDITOR` + 2× Parallel Closure):** `DONE` — **`ZERO_GAP_SIGNOFF`** (`14/14` gaps closed: 4 P0, 6 P1, 4 P2)
- **Phase 3 (`150% SWEEP`):** `DONE` — Leak-free disjoint training (`15/15 = 100%`), unified `18/18` `unittest` discovery, live SPSA `KEEP` & 95s Flugelhorn microscope captures
- **Phase 4 (`review.html` + 4 Real Data SVGs):** `DONE` — [`review.html`](file:///Users/xmacbookm5/Projects/pms-education/docs/amok/soma-audio-jepa-pms-vox/review.html)
