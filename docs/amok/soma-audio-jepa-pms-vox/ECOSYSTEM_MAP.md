# Ecosystem Map: `soma-audio-jepa-pms-vox`

In-house tools, crates, and benchmarks directly leveraged (zero reinvented silos):

| Component | Path | How `soma-audio-jepa-pms-vox` Leverages It |
| :--- | :--- | :--- |
| **PMS Pure-Rust Engine & Bench** | `target/release/pms_bench`, `src/*.rs` | Fast 48 kHz zero-sample render target (`0.05–0.11×` real-time) for self-supervised JEPA rollouts & closed-loop parameter optimization. |
| **PMS Harmonic-Balance Adjoint Fitter** | `tools/diff_fit/hb_adjoint_fitter.py` | Steady-state `0.005 dB` harmonic calibration paired with JEPA transient/nonlinearity energy. |
| **PMS Uncanny & Playability Gates** | `tools/bench/gate.py`, `uncanny_gate.py`, `mel_autopsy.py`, `cue_ablation_probe.py`, `non_note_isolate.py` | Hard verification gates called inside `jepa_forge` KEEP/KILL decisions. |
| **PMS Virtuoso Inverter** | `tools/bench/invert_virtuoso.py` | Incumbent baseline for `BASE_CAMP`; upgraded via WPE dereverberation (`dereverb.py`) + JEPA inverse dynamics (`inverse_dynamics.py`). |
| **VOX Singing Engine (`moan_vox`)** | `tools/moan_vox_custom_bench.mjs`, `singer.wasm`, `.bank`/`.motion` | 48 kHz (`240` samples / `5 ms` frame) physical-modeling singing voice target wrapped via `vox_adapter.py`. |
| **Soma `J0` Falsification Discipline** | `/Users/xmacbookm5/Projects/soma/soma-next/moonshot/j0_01_jepa_controls_summary.json` | Paired-null + shuffled-correspondence controls enforced on `J0-Audio` before promoting JEPA weights. |
| **CC0/PD Solo Corpus** | `ref/cc0_solos/`, `ref/flugelhorn/feels_so_good_95s.wav`, `out/pms_demos/`, `out/abx_track3/` | Real acoustic references + human-ear labeled artifact pairs for `oracle_suite/`. |
