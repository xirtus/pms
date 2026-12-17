# 2026-12-16T23-05-00Z_physmod_math_and_repos_handbook

- **Timestamp:** `2026-12-16T23:05:00Z`
- **Teacher:** `google/gemini-4-hydrogen` (`cot_access=summary`, `effort=high`)
- **Domain:** `rust-physmod-acoustics`
- **Verifier:** `PASS` via `rustc --crate-type lib --edition 2021 snippet check && cargo test --lib trumpet && cargo test --lib reed && cargo test --lib bowed_string` (repaired=True)

## Task
Research verified open-source repositories, papers, and real-time discrete-time physical modeling equations across 5 computational acoustics areas and author docs/PHYSMOD_MATH_AND_REPOS.md for xirtus/pms.

## Context
Repo: xirtus/pms (/Users/xmacbookm5/Projects/pms-education); targets src/trumpet.rs, src/reed.rs, src/bowed_string.rs, src/body.rs, and tools/diff_fit/.

## Trajectory
### Turn 1
**Reasoning Summary (CoT-Proxy):** Audit existing PMS DSP loops (trumpet.rs, reed.rs, bowed_string.rs, body.rs) and docs/NEXT_GEN_PHYSMOD_RESEARCH.md before running targeted web searches so equations match existing primitives and bottlenecks.
**Action:**
```
read_file(docs/NEXT_GEN_PHYSMOD_RESEARCH.md, src/trumpet.rs, src/reed.rs, src/bowed_string.rs, src/dsp.rs, src/body.rs) + search_web across all 5 areas
```
**Observation:**
```
Verified OpenWInD (gitlab.inria.fr/openwind/openwind), NESS (Edinburgh-Acoustics-and-Audio-Group/ness), chowdsp_wdf (arXiv:2210.12554), Silva et al. 2009 unflanged coeffs (n1=0.167, d1=1.393, d2=0.457), Adachi & Sato 1996, Woodhouse 2003, Mansour-Woodhouse-Scavone 2016, and 13 differentiable DSP repos (ddsp-piano, diffmoog, jaxdiffmodal, golf, grafx, flamo, nablafx, synth-proxy, philtorch, dasp-pytorch).
```

### Turn 2
**Reasoning Summary (CoT-Proxy):** Draft docs/PHYSMOD_MATH_AND_REPOS.md with exact Tustin pole-residue Z_in(z), Levine-Schwinger R_LS(z), Engquist-Osher Burgers, 3-pole sqrt(s) filters, Householder valve port, 3-port WDF tone-hole adaptors, Z_vt + 2-DOF lip ODEs, thermal+elasto-plastic rosin + 2x2 bridge scattering, and PyTorch/JAX+CMA-ES blueprint.
**Action:**
```
write_file(docs/PHYSMOD_MATH_AND_REPOS.md) + edit_file(fix Householder [[c, s], [s, -c]] sign & WDF series-to-parallel inductor wave sign)
```
**Observation:**
```
Verified WDF inductor step response (1, 3, 5 * dt/(2L)) and DC shorting u_LR = p_hole/R_rad analytically, and eliminated phase inversion at v=1 in valve_unitary_scatter.
```

### Turn 3
**Reasoning Summary (CoT-Proxy):** Extract and compile-check all embedded Rust code snippets with rustc --edition 2021; fix E0277 ([f64; K]: Default) on VocalTractZvt<const K: usize> and safely guard near-zero determinant in bridge_scatter_2x2.
**Action:**
```
edit_file(docs/PHYSMOD_MATH_AND_REPOS.md) + rustc --crate-type lib --edition 2021 snippet check + cargo test --lib trumpet/reed/bowed_string
```
**Observation:**
```
rustc exited 0 with zero errors/warnings; cargo test passed (15 trumpet + 22 reed + 9 bowed_string = 46 passed, 0 failed).
```

## Verifier Notes
Caught and fixed generic array Default derive error (E0277) in VocalTractZvt<const K: usize> plus Householder valve sign and WDF inductor port sign.
