# BASE_CAMP Baseline: `soma-audio-jepa-pms-vox` Oracle Suite

- **Date:** 2026-12-23
- **Git Base:** `origin/main` (`e788369`)
- **Suite Manifest:** [`oracle_manifest.json`](file:///Users/xmacbookm5/Projects/pms-education/docs/amok/soma-audio-jepa-pms-vox/oracle_suite/oracle_manifest.json) (`15` ground-truth pairs = `45` 48 kHz mono float32 WAVs: `12` PMS + `3` VOX)
- **Runner:** [`run_oracle.py`](file:///Users/xmacbookm5/Projects/pms-education/docs/amok/soma-audio-jepa-pms-vox/oracle_suite/run_oracle.py)
- **Generator:** [`build_oracle_suite.py`](file:///Users/xmacbookm5/Projects/pms-education/docs/amok/soma-audio-jepa-pms-vox/oracle_suite/build_oracle_suite.py)
- **Raw JSON Report:** [`baseline_report.json`](file:///Users/xmacbookm5/Projects/pms-education/docs/amok/soma-audio-jepa-pms-vox/oracle_suite/baseline_report.json)

## 1. Exact Reproduction Command

```bash
uv run --with numpy --with scipy python3 \
  docs/amok/soma-audio-jepa-pms-vox/oracle_suite/run_oracle.py \
  --baseline \
  --json docs/amok/soma-audio-jepa-pms-vox/oracle_suite/baseline_report.json
```

Pluggable hook for Slice S2 (`Soma-Audio-JEPA` & `J0-Audio` paired-null / shuffled controls):
```bash
uv run --with numpy --with scipy python3 \
  docs/amok/soma-audio-jepa-pms-vox/oracle_suite/run_oracle.py \
  --scorer tools.jepa_opt.jepa_model:score_pair
```
*(Accepts any callable returning a `JepaScore`, a `dict` with `composite_energy`/`distance`/`score`, or a `float`.)*

## 2. Self-Probe Integrity & Loudness-Matching Audit

- **WAVs Checked:** `45 / 45` exist, non-empty, 48,000 Hz, 100% finite float32 samples.
- **Target Active RMS:** `-18.06 dBFS` (`0.125` linear RMS over active 20 ms frames within `-26 dB` of peak).
- **Max Active RMS Mismatch (`|better - ref|` & `|worse - ref|`):** `0.000000 dB` (strictly `<= 0.01 dB` — zero volume cheating possible).
- **Provenance Mix:**
  - `13` pairs sliced from real 48 kHz acoustic references in `ref/` (`ref/flugelhorn/feels_so_good_95s.wav`, `ref/cc0_solos/continuous/*`, `ref/cc0_solos/varied/*`, `ref/violin/phrase-legato.wav`, `ref/vocal_synth/wavs/*`).
  - `2` pairs rendered live via `./target/release/pms_bench` (`solo_cello` and `opera_diva` vocal voice) as controlled synthetic-defect probes.

## 3. Incumbent Baseline Summary

| Metric / Incumbent Scorer | Pairwise Accuracy | PMS Acc (12) | VOX Acc (3) | Microscope Rec@5 (±0.25 s) | Mean Latency / Clip | p95 Latency / Clip | Peak RSS |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **Incumbent Mel-L1 (`active_log_mel_db`)** | **9 / 15 (60.0%)** | **6 / 12 (50.0%)** | 3 / 3 (100.0%) | 30 / 30 (100.0%) | 8.50 ms | 13.49 ms | 127.53 MB |
| **Incumbent Spectral Centroid L1 (Hz)** | **5 / 15 (33.3%)** | **3 / 12 (25.0%)** | 2 / 3 (66.7%) | 27 / 30 (90.0%) | 9.88 ms | 12.87 ms | 127.58 MB |

> [!IMPORTANT]
> **Key `BASE_CAMP` Finding:** The incumbent `active_log_mel_db` (exact `tools/bench/mel_autopsy.py` 48-band 35–16000 Hz 10 ms hop metric) achieves only **60.0% overall** (**50.0% on PMS** — indistinguishable from a coin flip!) because it suffers **0.0% accuracy (0/3)** on **Phase-Scrambled Flute Collapse** (`phase_collapse`) and **0.0% accuracy (0/3)** on **10 Hz Resonant Knob-Twist Sweeps** (`knob_twist_sweep`). Spectral Centroid L1 collapses to **33.3% (5/15)**, failing `phase_collapse`, `knob_twist_sweep`, and `timid_dip` completely.

## 4. Per-Category Breakdown (All 5 Uncanny-Valley Failure Modes)

| Defect Category | Real-World Failure Mode | Pairs | Mel-L1 Acc | Centroid L1 Acc | Why Incumbent Fails |
| :--- | :--- | :---: | :---: | :---: | :--- |
| `phase_collapse` | Flugelhorn `0:03` H3–H5 all-pass phase dispersion → hollow flute | 3 | **0/3 (0.0%)** | **0/3 (0.0%)** | STFT magnitude discards harmonic phase coherence & lip-closure pulse skewness. |
| `knob_twist_sweep` | Flugelhorn `0:36` rapid 10 Hz resonant bandpass sweep | 3 | **0/3 (0.0%)** | **0/3 (0.0%)** | Clip-averaged L1 dilutes localized 10 Hz filter-sweep bursts below benign mic tilt. |
| `guitar_amp_eq` | Solo Cello `754fa12` ±10 dB EQ cheat (`185 Hz` scoop / `1.45+3 kHz` boost) | 3 | 3/3 (100.0%) | 3/3 (100.0%) | Global broadband spectral shift is visible to L1. |
| `timid_dip` | Flugelhorn `0:17` / Violin mid-note `-13 dB` V-dip / slur drop | 3 | 3/3 (100.0%) | **0/3 (0.0%)** | Mel-L1 passes with narrow margin (`+0.33` to `+0.98 dB`); Centroid L1 is blind to amplitude dips. |
| `vox_formant_defect` | VOX formant-snap / glottal-phase / breathy-buzz (`vocal_synth` + `pms_bench opera_diva`) | 3 | 3/3 (100.0%) | 2/3 (66.7%) | Centroid L1 misses `opera_diva` formant-snap + timid dip (`-56.35 Hz` margin). |

## 5. Per-Pair Measured Scores (`incumbent_mel_l1_db` vs `incumbent_spectral_centroid_l1_hz`)

| Pair ID | Engine | Category | Known Defect Timestamps (s) | Mel-L1 Better (dB) | Mel-L1 Worse (dB) | Mel-L1 Result | Centroid Better (Hz) | Centroid Worse (Hz) | Centroid Result |
| :--- | :---: | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| `pms_flugelhorn_phase_collapse_01` | `pms` | `phase_collapse` | `[1.40, 2.85]` | 1.169 | 0.822 | **FAIL** (`-0.348`) | 66.57 | 17.51 | **FAIL** |
| `pms_trumpet_phase_collapse_02` | `pms` | `phase_collapse` | `[1.25, 2.90]` | 0.867 | 0.814 | **FAIL** (`-0.052`) | 65.45 | 10.64 | **FAIL** |
| `pms_sax_phase_collapse_03` | `pms` | `phase_collapse` | `[1.10, 2.75]` | 1.592 | 0.814 | **FAIL** (`-0.777`) | 179.82 | 25.61 | **FAIL** |
| `pms_flugelhorn_knob_twist_04` | `pms` | `knob_twist_sweep` | `[1.20, 2.70]` | 1.101 | 0.759 | **FAIL** (`-0.342`) | 78.20 | 17.08 | **FAIL** |
| `pms_violin_knob_twist_05` | `pms` | `knob_twist_sweep` | `[1.30, 2.80]` | 1.498 | 0.339 | **FAIL** (`-1.160`) | 157.91 | 26.62 | **FAIL** |
| `pms_flute_knob_twist_06` | `pms` | `knob_twist_sweep` | `[1.15, 2.65]` | 1.155 | 0.457 | **FAIL** (`-0.698`) | 56.81 | 10.57 | **FAIL** |
| `pms_cello_guitar_amp_eq_07` | `pms` | `guitar_amp_eq` | `[1.40, 2.90]` | 1.260 | 2.961 | PASS (`+1.700`) | 92.52 | 326.82 | PASS |
| `pms_violin_guitar_amp_eq_08` | `pms` | `guitar_amp_eq` | `[1.20, 2.75]` | 0.818 | 3.668 | PASS (`+2.850`) | 152.16 | 177.50 | PASS |
| `pms_bench_cello_guitar_amp_eq_09` | `pms` | `guitar_amp_eq` | `[1.15, 2.40]` | 1.093 | 3.699 | PASS (`+2.606`) | 57.87 | 368.69 | PASS |
| `pms_flugelhorn_timid_dip_10` | `pms` | `timid_dip` | `[1.35, 2.75]` | 1.156 | 1.667 | PASS (`+0.511`) | 68.82 | 21.03 | **FAIL** |
| `pms_violin_timid_dip_11` | `pms` | `timid_dip` | `[1.10, 2.60]` | 1.254 | 1.588 | PASS (`+0.334`) | 143.28 | 50.45 | **FAIL** |
| `pms_trumpet_timid_dip_12` | `pms` | `timid_dip` | `[1.25, 2.85]` | 0.888 | 1.868 | PASS (`+0.980`) | 82.08 | 26.06 | **FAIL** |
| `vox_soprano_pop_formant_snap_13` | `vox` | `vox_formant_defect` | `[0.65, 1.35]` | 0.989 | 8.506 | PASS (`+7.517`) | 49.74 | 664.81 | PASS |
| `vox_alto_soul_glottal_phase_14` | `vox` | `vox_formant_defect` | `[0.60, 1.35]` | 1.024 | 5.619 | PASS (`+4.595`) | 55.88 | 79.37 | PASS |
| `vox_pms_opera_diva_formant_dip_15` | `vox` | `vox_formant_defect` | `[0.85, 2.15]` | 0.982 | 2.089 | PASS (`+1.107`) | 99.13 | 42.78 | **FAIL** |

## 6. Target Beat-Bar for Wave 1 Slice S2 (`Soma-Audio-JEPA`)

To beat `BASE_CAMP` and pass `J0-Audio` falsification:
1. **Pairwise Accuracy:** `>= 14 / 15` (`>= 93.3%`, beating incumbent Mel-L1's `60.0%` by `>= +33.3 pp` and closing both `phase_collapse` and `knob_twist_sweep` from `0%` → `100%`).
2. **Paired-Null & Shuffled Controls (`J0-Audio`):** Untrained/shuffled JEPA must drop materially below trained `Soma-Audio-JEPA`.
3. **Latency Budget:** `< 50 ms / clip` CPU-only on Apple Silicon (`<= 256 MB` peak RSS).
