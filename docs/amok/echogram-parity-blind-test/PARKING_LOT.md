# Parking Lot & Honest Residual Items (`echogram-parity-blind-test`)

1. **`S1` VOX branch (`amok/eg-s1`, commit `3c47ce9` — `opera_diva 93.57 / soprano_pop 87.94 CLEAN`):**
   - Kept safely on branch `amok/eg-s1` without overwriting the working tree because a sibling Ursula/VOX agent is actively editing `src/vocal.rs` on `main` (their live `src/vocal.rs` already hits `82.06 CLEAN` on Solaria and `87.13 CLEAN` on Natalie 2!). Once the Ursula/VOX agent finishes committing `src/vocal.rs`, we can compare `3c47ce9` (`93.57/87.94`) vs their final `src/vocal.rs` cleanly.
2. **`midi::tests::ref_cc_map` (`CC24` *sul ponticello* brightness ratio) & `ensemble::tests::every_preset_plays_a_chord_and_stops` (`ChamberStringsMed` chord RMS `0.0094` vs `0.010`):**
   - Remaining sensitivity from `src/violin.rs` warm top-plate rolloff (`3.9 kHz`), plus pre-existing `midi::tests::every_note_speaks_in_tune_at_pp_mf_ff` (`5.3c` vs `5.0c`), `piano::tests::room_hammer_and_pedal_follow_the_sample_clock`, and `sexos::tests::sexos_resonator_host_zero_alloc_l1_and_cycle_guard`. Queued for a follow-up targeted string-ensemble calibration pass.
3. **WASM Studio Rebuild (`docs/pms-studio/pms_rt.wasm`):**
   - Deferred until the sibling VOX agent's `src/vocal.rs` edits are committed so `pms_rt.wasm` ships both our 4-family ECHOGRAM upgrades AND their final VOX v6 engine together.
