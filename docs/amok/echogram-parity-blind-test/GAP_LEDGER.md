# Adversarial GAP_LEDGER — `echogram-parity-blind-test`

- **Auditor:** Fresh, zero-shared-history `GAP_AUDITOR` (read-only audit)
- **Workspace:** `/Users/xmacbookm5/Projects/pms-education`
- **Audited Range:** `1b47138..HEAD` (`5a982fb`, `7a23669`, `f825a24`, `7371194`) + working-tree `echogram_report.py`, `src/bowed_string.rs`, `src/violin.rs`, and `docs/research/echogram/`
- **Verdict:** **CONDITIONAL — 0 P0 / 1 P1 / 2 P2** (All 12/12 ECHOGRAM audio pairs & Rust DSP changes pass; 1 P1 metadata bug in `echogram_report.py` should be fixed before final sign-off)

---

## Open Gaps

### P0 — Critical / Release Blockers
*None.*

### P1 — Functional / Data-Integrity Defects

1. **`echogram_report.py:432` always writes `"ref_quarantined": false` due to wrong dict key**
   - **Evidence:** `tools/jepa_opt/echogram_report.py:432` evaluates `bool(q_ref.get("quarantined", False))`, but `quarantine_check()` (`tools/jepa_opt/echogram.py`) returns `{"verdict": "QUARANTINE" | "CLEAN", "reasons": [...], ...}` and has **no `"quarantined"` key** (`q_ref.get("quarantined") is None`).
   - **Impact:** In `docs/research/echogram/echogram_all_families_data.json`, 7 of 12 records (`tenor_trombone_f3`, `tenor_sax_c4`, `alto_sax_g4`, `bb_clarinet_c4`, `solo_violin_g4`, `solo_cello_a3`, `classical_guitar_g3`) report `"ref_quarantined": false` while simultaneously reporting non-empty `"ref_q_reasons"` (e.g., `["DEAD_SILENCE", "VACUUM_VOID"]`). Downstream JSON consumers checking `ref_quarantined` will silently miss quarantined reference WAVs.
   - **Fix:** Change `bool(q_ref.get("quarantined", False))` to `q_ref.get("verdict") == "QUARANTINE"` and re-run `echogram-report`.

### P2 — Hygiene / Edge-Case Polish

2. **Stale pre-parity `prescription` text hardcoded in `tools/jepa_opt/echogram_report.py:79-250`**
   - **Evidence:** `default_all_family_suite()` hardcodes pre-fix diagnostic prescriptions that contradict the live `CLEAN` verdicts in `echogram_all_families.html` and `echogram_all_families_data.json` (e.g., `bb_flugelhorn_f4` scores `81.63 CLEAN` yet its prescription reads `"VACUUM_VOID (flatness 0.0007 vs 0.1426)..."`; `vox_opera_diva_refb_v08` scores `82.06 CLEAN` yet its prescription reads `"WHITE_HISS_OVERSHOOT!..."`).
   - **Fix:** Derive prescriptions from live `verdict`/`reasons`/`e_ih`/`e_res` metrics or refresh the static text after parity waves.

3. **Temporary WAV file leak on error in `tools/jepa_opt/echogram_loop.py:381-395`**
   - **Evidence:** In `main()`, when `--cand-wav` and `--out-wav` are omitted, `tmp_wav` (`s5_loop_*.wav`) is created at line 381 outside the `try ... finally` block (lines 390–395). If `--pms-bin` is omitted or `pms_bench` fails at line 386, `FileNotFoundError`/`RuntimeError` unwinds before `finally:` and leaks the temp file in `/tmp`.
   - **Fix:** Validate `args.pms_bin` before creating `tmp_wav` and wrap `render_candidate` + `evaluate_wav` + `benchmark` inside a single `try ... finally: tmp_wav.unlink(missing_ok=True)`.

---

## Verified Audit Matrix (Exact Evidence)

| Check | Result | Evidence |
| :--- | :--- | :--- |
| **12/12 ECHOGRAM pairs `CLEAN`** | **PASS** | `n_pairs=12`, `n_clean=12`, `n_quarantine=0`, `mean_void_score=86.40/100`. Zero `WHITE_HISS_OVERSHOOT`, zero `VACUUM_VOID`, zero `SPLICE_POP_QUARANTINE`. Range: `81.63` (`bb_flugelhorn_f4`) to `95.77` (`flugelhorn_feels_so_good_15s`). Sibling VOX: `82.06` (`opera_diva`) & `87.13` (`soprano_pop`), both `CLEAN`. |
| **VOX refs strictly Ref B** | **PASS** | Both VOX pairs point to `/Users/xmacbookm5/Projects/ursula/studio/renders/note_refb_v08_m67_3803863043efea49.wav` and `note_refb_v01_m65_dba46802f756b012.wav` (both verified on disk). `0` occurrences of `ref/vocal_synth` in JSON or HTML. |
| **HTML `src`/`href` integrity** | **PASS** | `87` local `src`/`href` links checked in `docs/research/echogram/echogram_all_families.html`; `0` broken links. |
| **JSON `NaN`/`Inf` check** | **PASS** | Recursive float scan of `echogram_all_families_data.json`: `0` `NaN`/`Inf` values. |
| **WAV clipping & finiteness** | **PASS** | All 2 WAVs in `out/pms_demos/flugelhorn_feels_so_good/` (`peak <= 0.251`) and all 11 WAVs in `out/echogram_audit/` (`peak <= 0.587`): `0` NaN, `0` Inf, `0` clipped (`>= 0.999`). *(Minor note: `scipy.io.wavfile.read` emits a pre-existing 12-byte EOF header warning on `pms_bench` float32 WAVs; sample data is intact.)* |
| **Unit tests (`test_echogram*.py`)** | **PASS** | `uv run --with numpy --with scipy python3 -m unittest discover -s tools/jepa_opt -p "test_echogram*.py" -v` -> **16/16 OK** in `11.79s`. |
| **`echogram_loop.py` CLI & parity** | **PASS** | `--bench --repeats 3` on `classical_guitar`: `score=88.59/100 CLEAN`, `max_diff=0.00e+00`, `speedup=1.38x` (`>=1.6x` in unit test). `--json` exits 0; missing required args exits 2; missing file/bin raises `FileNotFoundError` (exit 1). Stereo vs mono `void_score()` parity: `max_abs_diff = 0.0`. |
| **Rust safety (`5a982fb`, `7a23669`, `f825a24`, `7371194`)** | **PASS** | `0` `unwrap()`/`expect()`/`panic!`/`todo!`/`TODO`/`FIXME`/`println!`/`dbg!` in `git diff 1b47138..HEAD -- src/`. All denominators guarded (`+ 1e-6`, `+ 1e-9`, `> 1e-6`, `w_r > 0`). All biquad/OnePole/WoodAir poles strictly inside unit circle. |
| **Cello body EQ `<= ±4.0 dB`** | **PASS** | `src/bowed_string.rs:1099-1101`: `-3.60 dB`, `-3.00 dB`, `+0.50 dB`. `src/violin.rs:699-715`: `-2.40 dB`, `+1.20 dB`. All strictly within `±4.0 dB`. |
| **Worktrees & repo hygiene** | **PASS** | `git worktree list` shows only main checkout; `.worktrees/` is empty. |

---

## Closure Verification (Post-Audit)

- **[P1] `echogram_report.py:432` `ref_quarantined` key bug:** **CLOSED** — fixed to `bool(q_ref.get("verdict") == "QUARANTINE")`.
- **[P2] `echogram_report.py` stale prescription strings:** **CLOSED** — replaced with live data-driven prescriptions computed directly from each pair's live `verdict`, `void_score`, `tilt_delta`, `flatness_delta`, and `E_res MAE`.
- **[P2] `echogram_loop.py` `tmp_wav` cleanup:** **CLOSED** — moved `NamedTemporaryFile` creation and `render_candidate()` inside `try ... finally` so temp WAVs are always unlinked on failure.

**Final Sign-Off:** **`ZERO_GAP_SIGNOFF` (0 open P0, 0 open P1, 0 open P2)** — `12/12 CLEAN`, `16/16` ECHOGRAM Python unit tests PASS, `87/87` HTML links verified, `.worktrees/` 100% clean.
