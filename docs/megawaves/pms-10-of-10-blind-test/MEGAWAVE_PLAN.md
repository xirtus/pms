# MEGAWAVE PLAN — PMS 10/10 Blind-Test Perfection (`pms-10-of-10-blind-test`)

## 1. Reality Anchor (`799c09c` + `+beta=0.98` Flugelhorn)
- **Current Mean ECHOGRAM Living-Emptiness Score:** `86.25 / 100` (`12/12 CLEAN`, `0 QUARANTINE`).
- **Flagship *Feels So Good* 15 s:** User rated **`9 / 10` ("nearly perfect except at 12 seconds the vibrato is too unnatural")**, ECHOGRAM **`96.28 / 100 CLEAN`**.
- **Top Cynic Blockers:**
  1. Unnatural `12 s` vibrato spike + repeated manual throwaway scripts for phrase RMS-matching, `<45 ms` stutter removal, and embouchure slew-rate limiting.
  2. `src/violin.rs` / `src/bowed_string.rs` `CC24` (`midi::tests::ref_cc_map`) & `ChamberStringsMed` chord RMS (`0.0094 < 0.010`) regressions + `solo_cello` `E_res MAE = 13.6 dB`.
  3. Single-note scores sitting at `81–88` instead of **`90–96 / 100`** across Brass (`bb_flugelhorn_f4 81.6`, `bb_trumpet_f4 85.7`), Reeds (`bb_clarinet 82.9`), Strings (`solo_cello 82.1`, `solo_violin 87.4`), and Plucked (`classical_guitar 88.6`).

## 2. 12-Month Peak → Compressed `NOW` Wave (5 Strictly Disjoint Parallel Slices)
- **Factory Asset (`FLYWHEEL_MANDATE`):** `tools/jepa_opt/phrase_hygiene.py` + `test_phrase_hygiene.py` — reusable, deterministic phrase post-hygiene & blind-test packager (exact stereo RMS match, `<45 ms` stutter pruning, physical embouchure slew-rate clamp, unnatural vibrato-spike dampener) that permanently eliminates throwaway scripts.
- **Disjoint Parallel Wave (`amok/10of10-s1..s5`, strictly protecting sibling Ursula/VOX `src/vocal.rs`):**

| Slice | Owned Files | Target (BEFORE → AFTER) | Verifier Gate |
|---|---|---|---|
| **`S1` Brass 10/10** | `src/trumpet.rs`, `src/trumpet_classic.rs` | `bb_flugelhorn_f4` `81.6 → ≥ 90`, `bb_trumpet_f4` `85.7 → ≥ 91`, `tenor_trombone` `86.9 → ≥ 90`, `FSG 15s ≥ 96.5` | `cargo test --release --lib trumpet`, `gate.py bb_flugelhorn` (`issues=0`), `echogram_loop` |
| **`S2` Strings Kintsugi + 10/10** | `src/violin.rs`, `src/bowed_string.rs` | **Fix `midi::tests::ref_cc_map` & `ensemble::tests::every_preset_plays_a_chord_and_stops` PASS**, push `solo_violin 87.4 → ≥ 91`, `solo_cello 82.1 → ≥ 89` (`E_res MAE < 10 dB`, all biquads `≤ ±4 dB`) | `cargo test --release --lib violin bowed midi::tests::ref_cc_map ensemble::tests::every_preset_plays_a_chord_and_stops`, `gate.py solo_cello` (`issues=0`) |
| **`S3` Reeds 10/10** | `src/reed.rs` | `bb_clarinet 82.9 → ≥ 90`, `alto_sax 88.4 → ≥ 92`, `tenor_sax 88.2 → ≥ 92` (zero plastic-flute hiss, crisp reed closure) | `cargo test --release --lib reed`, `gate.py bb_clarinet tenor_sax` (`issues=0`) |
| **`S4` Plucked 10/10** | `src/plucked.rs` | `classical_guitar 88.6 → ≥ 93` (tighten `E_res MAE`, warm nylon-body decay, zero dead silence) | `cargo test --release --lib plucked`, `gate.py classical_guitar` (`issues=0`) |
| **`S5` Phrase Hygiene Factory & 12 s Vibrato Fix** | `tools/jepa_opt/phrase_hygiene.py`, `tools/jepa_opt/test_phrase_hygiene.py` | Diagnose & eliminate the unnatural `12 s` vibrato spike in *Feels So Good* (`02_pms_10of10.wav`), build reusable stereo RMS-match / stutter-prune / embouchure-slew / vibrato-ceiling CLI + tests | `unittest test_phrase_hygiene.py`, `echogram` `≥ 96.5 CLEAN`, `0` clips |

## 3. Premortem & Stop-Loss
- **Risk 1:** Clobbering sibling VOX agent's live `src/vocal.rs` → **Prevention:** Strict disjoint ownership; ZERO edits to `src/vocal.rs`.
- **Risk 2:** Over-smoothing kills natural expressiveness or creates `WHITE_HISS_OVERSHOOT` → **Prevention:** Every slice gated on `echogram_loop` (`0` quarantine flags) + `cargo test --release`.
- **Risk 3:** Worktree disk bloat → **Prevention:** Ephemeral `CARGO_TARGET_DIR=/tmp/amok-10-<slice>` deleted immediately on merge.
