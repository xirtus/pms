# Twelve Wild-Bet Moonshots to `0.2 dB`: Pushing `xirtus/pms` Beyond Human-Ear Discrimination

**Repository:** `xirtus/pms` (`/Users/xmacbookm5/Projects/pms-education`)  
**Scope:** Architectural & mathematical blueprint to collapse `active_log_mel_db` from the current **`4.14–6.32 dB`** baseline (`out/pms_demos/*/controls_used.json`) through the human take-to-take repeatability floor (`tools/bench/floor.json`: `1.45–3.07 dB` `spec`) down toward **`0.20 dB`** (beyond blind-ABX human discrimination) with **zero audio samples** and **real-time, zero-heap pure Rust**.

---

## 0. Current Baseline & Why `4.14–6.32 dB → 0.20 dB` Cannot Be Solved by Tuning Alone

Recent upgrades landed in `xirtus/pms` already represent a world-class deterministic physical modeling foundation:
- **Player & Non-Note Realism:** [`PlayerState`](file:///Users/xmacbookm5/Projects/pms-education/src/player_state.rs) (`BowArmState`, `LungState`, `VibratoState`, micro-intonation) and [`NonNoteEngine`](file:///Users/xmacbookm5/Projects/pms-education/src/non_note.rs) (Classes I–V mechanical, phase-modulated residual, bore-coupled injection, taper-air).
- **Brass (`src/trumpet.rs`):** [`VocalTractZvt<2>`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L712), [`Viscothermal3Pole`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L779) ($\sqrt{s}$ diffusive loss), [`valve_unitary_scatter`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L701) (energy-preserving Householder valve bypass), 3-stage loop allpass dispersion, and 16-mode pole-residue [`IowaBellResonator`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L590) (`0.024 dB` L1 against Iowa MIS Bb Trumpet `A4/G4` envelope).
- **Woodwinds (`src/reed.rs`):** [`WdfToneHole`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L31) + [`ToneHoleLattice<2>`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L122), [`VocalTractZvt<2>`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L150), and 16-mode [`AltoSaxIowaResonator`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L239) (`0.0103 dB` L1).
- **Bowed Strings (`src/bowed_string.rs`, `src/body_modes.rs`, `src/body.rs`):** [`ThermalElastoPlasticRosin`](file:///Users/xmacbookm5/Projects/pms-education/src/bowed_string.rs#L428), causal matched 3-tap bow ribbon, [`bridge_scatter_2x2`](file:///Users/xmacbookm5/Projects/pms-education/src/bowed_string.rs#L576) with viscoelastic vertical hair damping (`hair_v_damp`), and **96-mode real-fitted [`SOLO_VIOLIN`](file:///Users/xmacbookm5/Projects/pms-education/src/body_modes.rs#L2)** (`MAX_MODES = 96`).
- **Space & Tooling:** [`StageAmbience`](file:///Users/xmacbookm5/Projects/pms-education/src/reverb.rs#L44) (10-tap `BOOTH_ER_TAPS` + 8-tap `ER_TAPS` + 8-FDN), 2 ms/18 ms asymmetric 5 ms-hop envelope extraction in [`duplicate_cc0_solo.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/duplicate_cc0_solo.py#L329), pure-NumPy analytical LTI resonator fitter [`fit_resonators.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/diff_fit/fit_resonators.py), and 10-parameter derivative-free [`phys_fit.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/phys_fit.py).

Yet look at the measured live `out/pms_demos/*/controls_used.json` scoreboard:

| Demo (`out/pms_demos/`) | `active_log_mel_db` | `log_mel_db` | `resonator_l1_db` | `attack_60ms_db` | Primary Remaining Ceiling |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **`trumpet_iowa_a4`** | **`4.142 dB`** | `4.147 dB` | `2.831 dB` | **`9.171 dB`** | 0–60 ms harmonic bloom + `bell_rad_eq`/bore nonlinearity + room/anechoic leak |
| **`tenor_sax_jazz`** | **`4.709 dB`** | `4.724 dB` | `1.229 dB` | **`4.772 dB`** | Chromatic fingering $Z_{\text{in}}$ drift + frozen time-varying controls + inter-harmonic valley |
| **`violin_bach`** | **`5.745 dB`** | `5.739 dB` | **`0.901 dB`** | **`6.712 dB`** | Body LTI already `< 1 dB`! Remaining error = bow trajectory $C(t)$, pre-slip onset, 3rd pol / sympathetic, U87/room |
| **`trumpet_jazz`** | **`5.919 dB`** | `5.642 dB` | `6.173 dB` | **`7.722 dB`** | Multi-note fingering impedance, 1-DOF lip / lumped flare, static controls, room tail (`0.67 s`) |
| **`alto_sax_iowa_a4`** | **`5.945 dB`** | `6.129 dB` | `1.803 dB` | **`7.136 dB`** | Attack bifurcation (`-62 dBFS` lag & `H2` inversion), vibrato-centroid lock, inter-harmonic floor |
| **`trumpet_taps`** | **`6.315 dB`** | `6.315 dB` | **`8.612 dB`** | **`8.221 dB`** | Outdoor `RT60 = 4.44 s` & anti-correlated stereo (`-0.487`), multi-note horn flare & bell |

### The `0.20 dB` Decomposed Error Budget

Because [`active_log_mel_distance_from_melgrams`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/duplicate_cc0_solo.py#L1278) averages $|M_{\text{real}}(t, b) - M_{\text{pms}}(t, b)|$ in dB across **all active 10 ms frames** and **all non-floor mel bands** (including attack frames, harmonic peaks, **and inter-harmonic mel valleys**), reaching **`0.20 dB`** requires simultaneously shrinking five nearly orthogonal error sources:

$$\text{active\_log\_mel\_db} \approx \epsilon_{\text{LTI/Fingering}} + \epsilon_{\text{ODE/NL}} + \epsilon_{\text{Control}(t)} + \epsilon_{\text{Attack}(0\text{–}60\,\text{ms})} + \epsilon_{\text{Floor/Phase}} + \epsilon_{\text{Room/Mic}} \le 0.20\text{ dB}$$

| Residual Component | Current Contribution | Target for `0.2 dB` | Crushed By Moonshots |
| :--- | :---: | :---: | :--- |
| Static LTI & Per-Fingering Impedance | `0.9–3.0 dB` | `< 0.04 dB` | #1, #6, #7 |
| Nonlinear Exciter & Bore Physics | `0.8–1.5 dB` | `< 0.05 dB` | #1, #3, #7, #8, #9 |
| Time-Varying Performer Trajectory $C(t)$ | `1.2–2.2 dB` | `< 0.05 dB` | #2, #12 |
| `0–60 ms` Attack Bifurcation Timing | `0.6–1.2 dB` (`4.8–9.2 dB` local) | `< 0.03 dB` | #10, #1, #7 |
| Inter-Harmonic Floor & Phase Dispersion | `0.5–1.0 dB` | `< 0.02 dB` | #4, #3 |
| Room IR & Mic Capsule Coloration | `0.4–1.5 dB` | `< 0.01 dB` | #5, #11 |

---

## The 12 Wild-Bet Moonshots

---

### Moonshot 1: End-to-End Differentiable Physics Backprop Through Nonlinear ODEs

#### (a) The Bottleneck It Crushes
[`tools/diff_fit/fit_resonators.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/diff_fit/fit_resonators.py) currently achieves `< 0.03–0.90 dB` L1 error **only on an offline LTI transfer estimate** driven by a hand-coded harmonic excitation template (`analytical fallback: Helmholtz -6 dB/oct + string HF loss`). Meanwhile, all nonlinear constants—lip collision stiffness `X_COLL`, reed beating exponent `slit_gamma`, `h0`, `gam_max`, `steep`, `ThermalElastoPlasticRosin` glass-transition $(T_g, \Delta T_g, R_{\text{th}}, \sigma_0, \theta_{\text{ba}})$—are hand-tuned or poked by derivative-free Nelder–Mead on 10 top-level UI sliders in [`phys_fit.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/phys_fit.py). Because excitation and resonator are bidirectionally coupled inside a nonlinear feedback loop, LTI fitting alone hits a hard `4–6 dB` wall.

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Build a **GPU-accelerated differentiable time-domain mirror** (`tools/diff_fit/diff_physics_jax.py`) of the exact Rust discrete-time ODEs + waveguides in **JAX + `Diffrax` (`lax.scan`)**, optimizing **all** physical constants $\theta_{\text{phys}} \in \mathbb{R}^{60\text{–}140}$ (lip/reed geometry, collision power laws, thermal rosin curve, vocal tract, viscothermal poles, and modal/pole-residue bore/body) **jointly** against real Iowa MIS + CC0 audio.

To prevent the two classic failure modes of differentiating through recursive nonlinear physical loops over $T = 96{,}000\text{–}240{,}000$ samples (`BPTT` gradient explosion near limit-cycle Floquet multipliers $|\mu| > 1$, and $O(T)$ memory blowup):
1. **Checkpointed Implicit-Step / SAV Adjoints:** Wrap the inner waveguide/ODE step $x_{n+1} = \Phi(x_n, u_n; \theta)$ using `jax.checkpoint` (rematerialization every `K = 256` samples, reducing VRAM from `O(240k)` to `O(1k)`), and enforce **Scalar Auxiliary Variable (SAV)** / energy-bounded passive parameterizations:
   $$\dot{s} = \frac{1}{2s}\langle \nabla V(q), \dot{q} \rangle, \quad s = \sqrt{V(q) + C_0} \implies \text{unconditional discrete energy stability } |\nabla_{x_n} x_{n+1}|_2 \le 1 + O(\Delta t)$$
2. **Truncated Multi-Window BPTT with Harmonic Warm-Start:** Initialize each `40 ms` (`1920`-sample) training window with detached steady/transient states $x_{t_0}$ from the forward rollout, backpropagating gradients over `W = 1920` samples (`40 ms`) with exponentially decayed adjoint damping $\gamma_{\text{adj}}^k$ (`0.9985^k`) across loop poles so resonant $Q=40$ poles never explode `BPTT`.
3. **Closed-Form Citardauq & Smooth Junction Surrogates:** Replace hard `if h < 0` collision branches with smooth $C^2$ softplus contact $h_{\text{coll}} = \tau \ln(1 + e^{-h/\tau})$ (`τ = 1e-4`) during training (annealing $\tau \to 10^{-6}$, then exporting exact hard/soft Rust constants).

#### (c) Verified Literature / Repo Anchor
- **Zheleznov, Bilbao, Wright, & King (2026)**, *"Stable Differentiable Modal Synthesis for Learning Nonlinear Dynamics"*, *JAES / arXiv* (proving SAV-stabilized differentiable modal ODEs eliminate gradient blow-up over long nonlinear audio rollouts) + *"Learning Nonlinear Dynamics in Physical Modelling Synthesis using Neural ODEs"* (*DAFx*).
- **Diaz & Sandler (DAFx-25)**, **`jaxdiffmodal`** ([`rodrigodzf/jaxdiffmodal`](https://github.com/rodrigodzf/jaxdiffmodal)) — GPU-accelerated JAX differentiable modal solver for nonlinear Kirchhoff–Carrier / von Kármán inverse identification.
- **Kidger**, **`Diffrax`** — JAX ODE/SDE solver with checkpointed adjoints (`vmap` across 64 clips/batch on GPU).
- **Schwär, Dittmar, Balke, & Müller (ICASSP 2026)**, *"Differentiable Pulsetable Synthesis for Wind Instrument Modeling"* — gradient-based wind excitation + resonator joint optimization.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-1.2 to -1.9 dB`** across all instruments (`trumpet_iowa_a4: 4.14 → ~2.5 dB`, `alto_sax_iowa_a4: 5.95 → ~3.8 dB`, `violin_bach: 5.75 → ~4.1 dB`), collapsing `resonator_l1_db` on jazz/taps brass from `6.17–8.61 dB` to **`< 1.8 dB`**.
- **Perceptual impact:** Eliminates optimizer corner-slamming (`brassiness=0.05`, `subtone=0.99`), authenticates harmonic roll-off slopes across *pp → ff*, and locks nonlinear crest factor & waveform skewness (`skew` `-0.55 → -0.08`) to real brass/reed pulse physics.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Create `tools/diff_fit/diff_physics_jax.py` mirroring `TrumpetVoice`, `ReedVoice`, and `ViolinVoice` inner sample loops in `jax.lax.scan`, batch-training across multi-dynamic Iowa MIS + CC0 datasets (`AdamW` + cosine annealing, `check_grad` verified to `1e-5`).
- **Runtime (Pure Rust):** Zero runtime overhead! Outputs exact updated `const` calibration structs (`X_BB_TRUMPET`, `ReedAcoustics`, `ThermalElastoPlasticRosin` defaults, `SOLO_VIOLIN` coupled bridge weights) directly into [`src/trumpet.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs), [`src/reed.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs), and [`src/bowed_string.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/bowed_string.rs). Verify via `cargo test --lib trumpet && cargo test --lib reed && cargo test --lib bowed_string`.

---

### Moonshot 2: Inverse-Rendering "Virtual Virtuoso" Control-Trajectory Optimization

#### (a) The Bottleneck It Crushes
Right now, [`duplicate_cc0_solo.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/duplicate_cc0_solo.py) drives PMS using **only 2 continuous trajectories** (`CC11` RMS envelope + `pb` YIN pitch) plus static global overrides from [`phys_fit.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/phys_fit.py). Every expressive physical control—lip tension, embouchure aperture, vocal-tract $F_1/F_2$, reed stiffness/position, bow force $F_b(t)$, bow velocity $v_b(t)$, bow-bridge contact $\beta(t)$, and turbulence ratio—is frozen at `t = 0`! That single freeze causes `CV_h2_4` to collapse **2.3×–6.4× below real players** (`0.28 dB` vs `1.79 dB` on `trumpet_jazz`) and destroys `vib_centroid_corr` (`-0.686` real vs `NaN` in PMS).

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Instead of heuristically guessing control curves from YIN/RMS, **invert the real performance directly by gradient descent through the Moonshot 1 differentiable physics engine**:
- Parameterize a continuous `100–200 Hz` (`5–10 ms` spline) physical trajectory vector $C(t) \in [0, 1]^{12}$:
  - *Brass/Reed:* `[p_mouth(t), lip_f0_trim(t), lip_q_embouchure(t), vt_f1(t), vt_f2(t), reed_or_lip_damp(t), aperture(t), tongue_clamp(t), turbulence(t), vib_depth(t), bell_directivity(t), micro_cents(t)]`
  - *Bowed String:* `[v_bow(t), F_bow(t), beta_pos(t), bow_tilt_ribbon(t), finger_damp(t), ros_roughness(t), vibrato_depth(t), micro_cents(t), hair_damp_v(t), bridge_load(t), air_bow(t), gain_trim(t)]`
- Optimize $C(t)$ directly against the target recording $y_{\text{real}}$ using **physical trajectory smoothness + gesture-sparsity priors**:
  $$\min_{C(t)} \mathcal{L}_{\text{MSS+Mel+OT}}\big(\mathcal{P}(\theta_{\text{phys}}, C(t)),\, y_{\text{real}}\big) + \lambda_{\text{TV}}\|\nabla_t C\|_1 + \lambda_{\text{jerk}}\|\nabla_t^2 C\|_2^2 + \lambda_{\text{phys}}\,\mathcal{R}_{\text{Schelleng}}(F_b(t), \beta(t), v_b(t))$$
  where $\mathcal{R}_{\text{Schelleng}}$ keeps bowed-string trajectories physically inside the Helmholtz playability wedge ($F_{\min}(\beta, v_b) < F_b < F_{\max}(\beta, v_b)$).
- **Hidden-Law Distillation into `PlayerState`:** Regress the discovered trajectory ensembles $\{C^{(i)}(t)\}$ across all CC0 solos onto symbolic phrase features (`note_dur`, `interval_semi`, `dyn_level`, `d_dyn/dt`, `phrase_pos`, `vib_phase`) using sparse symbolic/ridge laws, upgrading [`PlayerState::step`](file:///Users/xmacbookm5/Projects/pms-education/src/player_state.rs) so **even plain score MIDI without audio reference inherits master-virtuoso co-modulation**!

#### (c) Verified Literature / Repo Anchor
- **Schwär, Dittmar, Balke, & Müller (ICASSP 2026)**, *"Differentiable Pulsetable Synthesis for Wind Instrument Modeling"* (AudioLabs Erlangen — joint pitch/velocity/timbre control trajectory inversion from minimal target recordings).
- **Fréour, Vergez, Guillemain et al. (2022–2024)**, *"Parameter identification of a physical model of brass instruments by constrained continuation"* (*Acta Acustica*).
- **Lee et al. (2024)**, *"Differentiable Modal Synthesis for Physical Modeling of Planar String Sound and Motion Simulation"* (gradient-based motion & excitation trajectory tracking).
- **Dal Santo et al. (ICASSP 2025)**, **`FLAMO`** ([`gdalsanto/flamo`](https://github.com/gdalsanto/flamo)) for differentiable filter/trajectory backpropagation.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-1.3 to -2.2 dB`** on expressive solos (`violin_bach`, `trumpet_jazz`, `tenor_sax_jazz`, `trumpet_taps`), and **`-0.5 to -0.9 dB`** on sustained vibrato Iowa notes (`trumpet_iowa_a4`, `alto_sax_iowa_a4`).
- **Perceptual impact:** Restores live `CV(H2–H4)` from `0.28–0.88 dB` to **`1.8–3.8 dB`**, drops partial lockstep $r$ to `0.15–0.32`, restores authentic vibrato-centroid lock (`-0.68` on alto sax), and discovers real player bow-speed vs. bow-force swells and brass tongue-embouchure preparation before every note!

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** `tools/diff_fit/invert_virtuoso.py` outputs time-stamped physical gesture frames (`controls_traj.bin` / JSON for benchmark duplication) AND fits a compact `12 × 16` affine-polynomial coupling matrix `CO_MOD_LAW` distilled into [`src/player_state.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/player_state.rs).
- **Runtime (Pure Rust):**
  - Add `pub fn step_with_gesture(&mut self, ..., ext_gesture: Option<&GestureFrame>)` on `TrumpetVoice`, `ReedVoice`, and `ViolinVoice` (plus expose `virtual_player` on `ReedSynth` and pass normalized `expression` instead of `0.0` at `src/reed.rs:1453`).
  - Zero heap allocations; `PlayerState` co-modulation adds ~35 FLOPs per control tick (`CTRL = 32`/`64`). Run `cargo test --lib player_state`.

---

### Moonshot 3: Tiny `< 32 KB` Causal Physics-Informed Neural Exciter Residual (`MicroTCN` / 16-State `Diagonal-SSM`)

#### (a) The Bottleneck It Crushes
Even the cleanest lumped 1-DOF/2-DOF lip, reed, or rosin ODE leaves unmodeled high-order fluid/contact physics: 3D lip-cup vortex roll-up, moist cane reed viscoelastic hysteresis, asymmetric hair-rosin micro-chatter, and subtle dynamic saturation curves inside the excitation port. Adding raw neural networks over the whole waveform destroys physical playability (`wear`, `sordino`, microtonal tuning, half-valve) and costs megabytes of weights.

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Keep **100% of the linear acoustic resonator, WDF tone-hole lattice, 96-mode body, and stage FDN pure white-box DSP**, and inject a **`< 32 KB` causal, energy-bounded neural excitation residual** directly inside the physical excitation port ($\Delta u_{\text{exc}}[n]$ added to $u_{\text{lip}}/u_{\text{reed}}$ or $\Delta f_{\text{exc}}[n]$ added to $f_{\text{bow}}$).

Two ultra-compact, pure-Rust zero-alloc candidate topologies:
1. **Option A (Preferred for Sample-Rate Causality & Minimal Weights): 16-State Physics-Informed Diagonal State-Space Model (`ExciterSSM-16`, `~26 KB` `fp32` / `~13 KB` `fp16`)**
   - Input conditioning vector $x[n] \in \mathbb{R}^{8}$: `[u_phys[n-1], p_bore[n], dp_mouth[n], f0_norm, env, d_env/dt, age_ms_sat, bright_ctrl]`.
   - Layer 1 & Layer 2 diagonal complex SSM blocks ($H = 16$ complex states $\implies 32$ real states per layer, ZOH discretized per sample rate):
     $$z_k[n+1] = \Lambda_k z_k[n] + B_k u[n], \quad |\Lambda_k| = \sigma(a_k) < 1, \quad y[n] = \text{Re}(C z[n]) + D u[n]$$
     followed by a **FiLM-gated GLU (`tanh(W1 y) ⊙ σ(W2 y + γ(ctrl))`)** projecting to scalar $\Delta u_{\text{raw}}[n]$.
   - **Total parameters:** `~6,500` floats (`26 KB` `f32`, `13 KB` `f16`) — **`< 220` FLOPs/sample**.
2. **Option B: 3-Block Dilated Causal `MicroTCN` with FiLM (`d = [1, 4, 16]`, kernel `3`, width `20`)**
   - Operating at `16 kHz` excitation-band or `48 kHz` (`~7,200` params = `28.8 KB` `f32`), conditioning residual turbulence + harmonic asymmetry via `γ(ctrl), β(ctrl)`.

**Strict Passivity & Extrapolation Guardrail:** Never allow the neural residual to generate self-oscillation on its own! Clamp output strictly proportional to physical excitation energy:
$$\Delta u_{\text{exc}}[n] = \alpha_{\max}\, \tanh\!\left(\frac{\Delta u_{\text{raw}}[n]}{\alpha_{\max} E_{\text{phys}}[n] + \epsilon}\right) \cdot E_{\text{phys}}[n], \quad E_{\text{phys}}[n] = \sqrt{u_{\text{phys}}^2 + \overline{p}_{\text{bore}}^2}$$
With $\alpha_{\max} = 0.22$, if the player stops blowing, drops bow pressure, engages `sordino`/`half_valve`, or introduces `wear` (`bald`/`dead`), $\Delta u_{\text{exc}} \to 0$ passively and physical controls always dominate!

#### (c) Verified Literature / Repo Anchor
- **Dallinger, Bittner, Schnöll, Wess, & Jantsch (DAFx-25)**, **`Piano-SSM`** ([`domdal/piano-ssm`](https://github.com/domdal/piano-ssm)) — causal diagonal continuous-time SSMs running faster than real-time in header-only C++ across 16/24/44.1 kHz with zero aliasing and tiny state footprint.
- **Steinmetz & Reiss (152nd AES Convention)**, **`Micro-TCN`** ([`csteinmetz1/micro-tcn`](https://github.com/csteinmetz1/micro-tcn)) — dilated causal TCN with FiLM control conditioning for real-time CPU analog/nonlinear modeling.
- **Zheleznov, Bilbao, Wright, & King (2026)**, *"Stable Differentiable Modal Synthesis for Learning Nonlinear Dynamics"* (*JAES* / *DAFx*) — coupling white-box modal/waveguide cores with bounded neural ODEs.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-0.5 to -0.9 dB`** **after** Moonshots 1, 2, 6, 7 reach the `~1.5 dB` regime, pushing complex brass/sax/violin solos from `~1.2–1.5 dB` into **`0.35–0.70 dB`**.
- **Perceptual impact:** Captures subtle waveform asymmetry, moist reed-slap micro-harmonics, nonlinear jet noise modulation within each glottal/lip cycle, and rosin-hair micro-chatter that closed-form 3-parameter friction equations miss.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Train `ExciterSSM-16` in JAX/PyTorch *inside* the Moonshot 1 differentiable waveguide loop only after freezing the linear resonator (`L2` penalty on residual norm so the white-box ODE explains ≥ 90% of variance). Export as `const SSM_WEIGHTS: [f32; 6500]` (or `u16` IEEE `f16` decoded at `new()`).
- **Runtime (Pure Rust):** New module `src/exciter_ssm.rs` (`struct ExciterSsm16<const H: usize>`) with pre-allocated stack ring/state arrays `[f64; 32]`, ZOH pole resampling in `new(fs)`, deterministic `0`-allocation `tick()`, and optional `--no-neural-residual` flag for 100% pure-physics ablation. Run `cargo test --lib exciter_ssm`.

---

### Moonshot 4: Exact Pitch-Tracked Inter-Harmonic Turbulence & Stochastic Micro-Vortex Floor

#### (a) The Bottleneck It Crushes
Inspecting [`FINAL_MILE_PERFECTION_REPORT.md`](file:///Users/xmacbookm5/Projects/pms-education/docs/FINAL_MILE_PERFECTION_REPORT.md#L66) exposes a glaring split: PMS currently injects **excess low/mid-band inter-harmonic noise** (`ih_low = -29.7 dB` vs `-39.6 dB` real on `trumpet_jazz`, and `+12.35 dB` sub-fundamental spike at `315 Hz` on `alto_sax_iowa_a4`) while **under-decorrelating upper-harmonic phase** (`PLV(H8) = 0.627` vs `0.086` real on `trumpet_taps`) and dropping to **`-160.0 dBFS` digital silence** in gaps on 3/6 demos. Because `melgram` bands above `~1.2 kHz` integrate across **inter-harmonic valleys** between sparse harmonics or high-frequency turbulence skirts, an error of `4–8 dB` in the between-harmonic noise floor alone adds **`0.8–1.5 dB`** directly to `active_log_mel_db`!

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Replace generic pink/bandpass noise mixing with a **3-part pitch-tracked aeroacoustic micro-vortex & stochastic dispersion architecture**:
1. **Strouhal-Scaled Aeroacoustic Jet & Tone-Hole Vortex Shedding (Hirschberg / OpenWInD):**
   - Compute instantaneous jet Reynolds/Strouhal center frequency inside the mouthpiece/reed/tone-hole port:
     $$f_{\text{St}}(t) = \text{St} \cdot \frac{\bar{u}_{\text{jet}}(t)}{h_{\text{eff}}(t) + \epsilon}, \quad R_{\text{vortex}}(t) = c_v \frac{\rho}{2 A_{\text{eff}}^2} |u_{\text{ac}}(t)|$$
   - Shape zero-mean stochastic turbulence through a **2-biquad SVF tracking `[f_St(t), 2.3 * f_St(t)]`** modulated at $f_0$ and $2 f_0$ (phase-locked turbulent boundary-layer shedding!) and inject into the bore/body **with a steep 4th-order Butterworth high-pass tracked to $0.85\,f_0(t)$** so turbulent breath/bow noise NEVER leaks sub-fundamental `+12 dB` mud at `200–315 Hz`!
2. **Continuous Phase-Decorrelating Acoustic Path Jitter:**
   - Perturb the bore/string round-trip delay inside the feedback loop by $\Delta\tau(t)$ (`0.02–0.10 ms` bandlimited pink-to-`1/f²` velocity turbulence at `8–45 Hz`):
     $$\Delta\phi_k(t) = 2\pi k f_0 \Delta\tau(t)$$
   - At $k=1$, $0.05\text{ ms}$ jitter at `300 Hz` is only `0.015` cycles (`~0.9 cents` micro-shimmer); at $k=8\text{–}15$, it creates **`43°–81°` random phase walk**, naturally crashing `PLV(H8)` from `0.63` down to `< 0.15` and creating real inter-harmonic spectral skirts without artificial chorus detune!
3. **Continuous Room/Preamp Floor (`AcousticFloor`):**
   - Fit a 3-biquad AR/spectral envelope of the reference recording's silent/inter-note floor (`-64 to -45 dBFS`) and tick it continuously even when `!self.active` (zero `-160 dBFS` dropouts!).

#### (c) Verified Literature / Repo Anchor
- **Hirschberg, Vergez, Guillemain et al. (2023–2025)** aeroacoustic vortex shedding at tone holes and reed-channel turbulent jet dissipation ($R_{\text{vortex}} \propto |u|^3$, Strouhal broadband + inter-harmonic sidebands).
- **Chabassier & Thibault (`OpenWInD`)** nonlinear vortex-shedding losses in woodwind tone/register holes (*JASA* / Inria).
- **Grey (1977) / Siedenburg / Välimäki** psychoacoustics of high-harmonic relative phase decorrelation ($\psi_k = \phi_k - k\phi_1$) vs. synthetic periodic buzz.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-0.7 to -1.3 dB`** (`alto_sax_iowa_a4` `+12.35 dB @ 315 Hz` sub-fundamental mud eliminated; `trumpet_taps` / `trumpet_jazz` `SFM` and inter-harmonic mel valleys matched to **`< 0.5 dB`**).
- **Perceptual impact:** Kills the #1 "buzzy-periodic" digital synth tell (`PLV H8 = 0.63 → 0.12`), cleans up low-mid mud, and removes unnatural `-160 dBFS` digital-black transitions between phrases.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Add `extract_interharmonic_floor(wav, f0_track)` in `tools/bench/duplicate_cc0_solo.py` using pitch-synchronous comb-notching at $k \cdot f_0 \pm 0.25 f_0$ to extract exact target `ih_profile[32]` (mel-band between-harmonic noise energy) and silence-floor 3-biquad fit.
- **Runtime (Pure Rust):**
  - Upgrade [`NonNoteEngine`](file:///Users/xmacbookm5/Projects/pms-education/src/non_note.rs) with `f0_track_hp: [Biquad; 2]` (tracked at `0.85 * f0`), Strouhal dual-SVF turbulence `strouhal_svf`, and continuous `AcousticFloor` generator ticked unconditionally outside `if self.active` in [`src/trumpet.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs), [`src/reed.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs), and [`src/bowed_string.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/bowed_string.rs).
  - Add bounded sub-ms bore/string jitter inside `ReedVoice` and `ViolinVoice` matching `TrumpetVoice`'s `bore_jit` architecture (`~40` FLOPs/sample, zero heap). Run `cargo test --lib non_note`.

---

### Moonshot 5: Differentiable 16-Channel Householder FDN + Image-Source Acoustic Stage & Microphone Capsule Matcher

#### (a) The Bottleneck It Crushes
[`StageAmbience`](file:///Users/xmacbookm5/Projects/pms-education/src/reverb.rs#L44) uses hand-authored 10-tap `BOOTH_ER_TAPS`, 8-tap `ER_TAPS`, and an 8-FDN—and in `Suite` it is **double-processed** by `Voiced::Air` + `Voiced::Room` ([`src/voicing.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/voicing.rs)). Worse:
- 5 of 6 real references are **mono (`lr_corr = 1.000`, `M/S = +222 dB`)**, yet PMS outputs `lr_corr = 0.877–0.942` (`M/S = 10.9–15.1 dB`).
- `trumpet_iowa_a4` is **anechoic**, yet `phys_fit` sets `room=0.77, distance=0.756` (bloating `GD_spread` 5× to `0.714 ms`!) to compensate for missing mic/room coloration.
- `trumpet_taps` is **wide outdoor anti-correlated stereo (`lr_corr = -0.487`, `RT60 = 4.44 s`)**, whereas `StageAmbience` is positive-correlated (`+0.821`, `RT60 = 1.11 s`)—leaving `resonator_l1_db = 8.612 dB`!
- Close-mic recordings like `bach_partita2_allemande_u87.wav` carry strong **Neumann U87 (K67/K87) cardioid proximity effect + 3–5 kHz presence peak**, forcing the violin instrument model itself to warp when no microphone capsule model exists!

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Replace the double spatial stack (`StageAmbience` + `Voiced::Air/Room`) with a **differentiably identified 3-layer Stage + Transducer pipeline (`StageAmbience16`)**:
1. **Layer 1 — Differentiable Shoebox Image-Source Early Reflections (24–32 reflections, `0–45 ms`):**
   - Given room dimensions $(L_x, L_y, L_z)$, source $(x_s, y_s, z_s)$, and mic $(x_m, y_m, z_m)$ + frequency-dependent wall absorption (2-band shelving biquad per wall reflection), compute delays $\tau_k = \|r_k\|/c$ and gains $g_k = \frac{1}{\|r_k\|} \prod \text{polar}(\theta_k)$, supporting continuous transition from **exact anechoic direct path** (`wet = 0`, bit-true mono if 1 capsule) to **studio booth / concert hall / outdoor ground+wall echoes**.
2. **Layer 2 — 16-Channel Householder / Orthogonal FDN (`DiffFDN-16` via `FLAMO`):**
   - 16 mutually coprime delay lines ($m_i \in [19\text{–}109\text{ ms}]$) mixed via a **16-point lossless orthogonal matrix** $A = I - 2 u u^T$ (Householder: only `32` FLOPs total!) or block Hadamard-16 + per-line **2-band Jot absorption SVF** ($T_{60}(\text{DC}), T_{60}(\text{mid}), T_{60}(\text{HF})$) calibrated up to `RT60 = 5.0 s`, plus output polarity matrix enabling negative-correlation stereo (`lr_corr ∈ [-0.6, +1.0]`).
3. **Layer 3 — Physical Microphone Capsule & Proximity Filter (`MicCapsuleFilter`):**
   - Closed-form pressure-gradient dipole + omni blend (`α = 0.0` omni DPA 4006 / KM 183 → `α = 0.5` cardioid Neumann U87 / KM 84 → `α = 1.0` figure-8):
     $$H_{\text{prox}}(j\omega, r, \theta) = \big[(1 - \alpha) + \alpha \cos\theta \big(1 + \tfrac{c}{j\omega r}\big)\big] \cdot H_{\text{capsule}}(j\omega)$$
   - Where $H_{\text{capsule}}(s)$ is a 3-biquad transfer matching measured **Neumann U87 Ai**, **Neumann KM 84**, **Schoeps MK4**, or **DPA 4006** frequency response!
- Train `(room_dims, wall_abs, fdn16_gains, mic_pos, mic_polar, mic_dist)` offline via **PyTorch `FLAMO`** directly against target room tails + RIRs (`AnyRIR` / deconvolved pauses).

#### (c) Verified Literature / Repo Anchor
- **Dal Santo, De Bortoli, Prawda, Schlecht, & Välimäki (ICASSP 2025)**, **`FLAMO`** ([`gdalsanto/flamo`](https://github.com/gdalsanto/flamo)) — PyTorch frequency-sampling differentiable FDN & audio-module optimization.
- **Dal Santo, Prawda, Schlecht, & Välimäki (DAFx / EURASIP)**, *"Differentiable Feedback Delay Network for Colorless Reverberation"* (`DiffFDN` optimizing Householder/orthogonal feedback matrices + attenuation filters).
- **AV-DAR & Differentiable Shoebox ISM / Higher-Order Microphone FDN papers (DAFx / ICASSP 2024–2025)** — differentiable image-source RIRs and spatially-informed multichannel microphone-array FDN optimization.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-0.8 to -2.4 dB`** on roomed/outdoor targets (`trumpet_taps: 6.32 → ~3.5 dB`, `trumpet_jazz: 5.92 → ~4.3 dB`) and **`-0.4 to -0.7 dB`** on close-mic U87 `violin_bach` and anechoic Iowa targets (`lr_corr = 1.000`, `GD_spread` fixed from `0.714 → 0.143 ms`).
- **Perceptual impact:** Instantly stops instruments from sounding "pasted over a dry/synthetic room"; close-mic U87 proximity warmth and outdoor/hall space decouple cleanly from the physical instrument bore/body!

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** `tools/diff_fit/fit_stage_mic.py` using `FLAMO` (`torch`) to fit `[wall_er_24, fdn16_damp_biquads, mic_dist, mic_polar, capsule_preset]` from isolated tails & inter-note decays.
- **Runtime (Pure Rust):**
  - Bypass `Voiced::Air` and `Voiced::Room` in [`src/voicing.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/voicing.rs) for all instruments running `StageAmbience`.
  - Upgrade [`src/reverb.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/reverb.rs) to `StageAmbience16` (16-line Householder FDN, 24-tap parameterized shoebox ISM, `MicCapsuleFilter` with `U87 / KM84 / DPA4006 / Anechoic` presets, bit-true `mic_spread == 0.0` mono fast-path). Zero heap allocations inside `process_stereo()`, ~180 FLOPs/sample. Run `cargo test --lib reverb`.

---

### Moonshot 6: Full-Range Multi-Note Per-Fingering Pole-Residue Bore & Radiation Matrix

#### (a) The Bottleneck It Crushes
Current 16-mode resonators ([`IowaBellResonator`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L590), [`AltoSaxIowaResonator`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L239)) are **static single-pitch filters fit only to A4/G4 Iowa notes** (`src/trumpet.rs` still stacks `bell_rad_eq` + `phrase_eq` on top, and `src/reed.rs` still only runs 2 fixed holes in `ToneHoleLattice<2>`). Real brass instruments have **8 discrete valve-slide configurations** (`000..111`, each altering cylindrical/conical bore ratio and parasitic bend losses), and real saxophones/clarinets have **20–24 chromatic tone-hole lattice configurations** whose input impedance $Z_{\text{in}}(\omega, f)$ shifts both peak positions (inharmonicity/partials) and the tone-hole radiation cutoff $f_{\text{cutoff}}(f)$ by **over an octave** across low Bb3 → palm-key F6! Single-note A4 resonators create `4–8 dB` spectral errors on every note outside `G4–A4`.

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Compute a **full-range chromatic pole-residue bore + radiation impedance matrix** across every physical fingering $f$:
1. **Physics-Exact Geometry via `OpenWInD`:** Build exact millimeter-scale bore + tone-hole / valve-slide geometries (Selmer/Yamaha alto/tenor sax conical + 24 tone holes + neck octave vent; Bach Stradivarius Bb trumpet leadpipe + 3 valves + Bessel flare bell) in **`OpenWInD`** (1D Spectral Finite Elements + Transfer Matrix Method with exact viscothermal boundary layers and open/closed radiation impedance).
2. **Pole-Residue Modal Decomposition per Fingering:** Decompose input impedance $Z_{\text{in}}(s, f)$ and radiated transfer $H_{\text{rad}}(s, f)$ for each fingering $f \in [0..N_{\text{fing}}]$ into $M = 20$ complex pole-residue modes:
   $$Z_{\text{in}}(s, f) = Z_0(f) + \sum_{n=1}^{M} \left( \frac{C_{n}(f)}{s - s_{n}(f)} + \frac{C_{n}^*(f)}{s - s_{n}^*(f)} \right), \quad s_n(f) = -\alpha_n(f) + j\omega_n(f)$$
3. **Multi-Note Empirical Calibration via `FLAMO`:** Fine-tune $(s_n(f), C_n(f))$ across full chromatic scales from Iowa MIS (`pp/mf/ff` across every note) + CC0 solos, then **retire all conflicting legacy `bell_rad_eq` / `spec.x` / `body_radiation` / `partial_balance` filters**.
4. **Smooth Legato Fingering Interpolation:** Sort modes by harmonic/eigen-order so during finger transitions $f_A \to f_B$, pole coordinates interpolate continuously in $(f_n, Q_n, \text{Re}\,C_n, \text{Im}\,C_n)$ without clicks or filter blowup!

#### (c) Verified Literature / Repo Anchor
- **Chabassier & Thibault (Inria, Makutu)**, **`OpenWInD`** — 1D Spectral Finite Elements & Transfer Matrix Method computing direct modal pole-residue decompositions $\{s_n, C_n\}$ for brass & woodwind bores with side tone-holes and viscothermal losses.
- **Dal Santo, Schlecht, & Välimäki (`FLAMO`, ICASSP 2025)** — frequency-domain differentiable pole/biquad fine-tuning against recorded chromatic spectra.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-1.0 to -1.8 dB`** on multi-note melodies (`trumpet_jazz`, `trumpet_taps`, `tenor_sax_jazz` — crushing `resonator_l1_db` from `6.17–8.61 dB` down toward **`< 1.0 dB`**!).
- **Perceptual impact:** Every note across a 2.5-octave solo has authentic register timber (warm fundamental-heavy low register, reedy/focused middle, piercing palm-key / high-C brilliance) instead of sounding like one A4 filter transposed across the keyboard.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** `tools/diff_fit/build_fingering_matrix.py` coupling `OpenWInD` modal extraction + `FLAMO` refinement to export compact `const` tables: `24 fingerings × 20 modes × 4 f32s = 7.7 KB` for Sax, `8 valve states × 20 modes × 4 f32s = 2.6 KB` for Trumpet!
- **Runtime (Pure Rust):**
  - Upgrade [`IowaBellResonator`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L590) / [`AltoSaxIowaResonator`](file:///Users/xmacbookm5/Projects/pms-education/src/reed.rs#L239) into `FingeringModalMatrix<const F: usize, const M: usize>` using bilinear TDF-II 8-lane batchable loops, interpolating pole parameters smoothly over `4–12 ms` on valve/fingering changes.
  - Zero out conflicting `bell_rad_eq` (`src/trumpet.rs:1336`), `spec.x` legacy sax EQs, and `partial_balance`/`body_radiation` double-filtering. Run `cargo test --lib trumpet && cargo test --lib reed`.

---

### Moonshot 7: True Nonlinear Flared-Horn Wave-Propagation (Discrete Burgers–Webster FDTD / Multi-Segment Kelly–Lochbaum Bore)

#### (a) The Bottleneck It Crushes
In [`src/trumpet.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L2463), brass shock-wave steepening is approximated by **a single lumped fractional-delay read offset `adv`** at the output of a cylindrical delay line (`self.fwd.lin(d_f_eff + 1.0 - adv)`), gated by a heuristic `25 ms` `attack_bloom` quintic ramp! Because real brass shock steepening happens **progressively along the bore** ($p^+ \partial_x p^+$ competing against Webster flare $S'(x)/S(x)$ expansion and $\sqrt{s}$ viscothermal damping), the lumped delay hack jumps upper harmonics `H5–H8` too early (`@8 ms: -6.6 dB` vs `-16.9 dB` real on `trumpet_iowa_a4` -> `attack_60ms_db = 9.171 dB`!), misses subtle brass-flare wave dispersion, and requires `bell_rad_eq` patches.

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Replace the cylindrical delay + lumped `adv` hack with a **true distributed split-step Discrete Burgers–Webster Horn**:
1. **Multi-Segment Power-Normalized Kelly–Lochbaum Bore (`M = 16` segments):**
   - Partition the horn into $M=16$ acoustic cross-sections (mouthpiece cup/backbore → cylindrical leadpipe/valves → exponential/Bessel bell flare $S(x) = S_0 (x_0 / (x_{\text{end}} - x))^{2\gamma}$).
   - At each segment interface $i \leftrightarrow i+1$, apply exact **power-normalized Webster scattering** ($r_i = \frac{Z_{i+1} - Z_i}{Z_{i+1} + Z_i}$, $\sqrt{1 - r_i^2}$ transmission), naturally producing authentic frequency-dependent reflection dispersion where low frequencies reflect earlier in the flare and high frequencies penetrate deeper to the bell rim!
2. **Conservative Split-Step Engquist–Osher Discrete Burgers Steepening:**
   - Across the high-pressure cylindrical / early-flare segments ($i \in [1..8]$, where Mach number is highest), propagate finite-amplitude forward pressure $p_i^+$ on an $N$-cell spatial stencil via the **unconditionally monotone Engquist–Osher flux** (Berjamin, Lombard, & Vergez):
     $$p_{j}^{n+1} = p_j^n - \frac{\Delta t}{\Delta x} \big[ F_{\text{EO}}(p_j^n, p_{j+1}^n) - F_{\text{EO}}(p_{j-1}^n, p_j^n) \big], \quad F_{\text{EO}}(u, v) = \tfrac{\beta_{\text{nl}}}{2\rho_0 c_0^2}\big(\max(u,0)^2 + \min(v,0)^2\big)$$
   - Shock fronts form **physically at the exact space-time distance $\propto 1 / (p_0 f_0)$**, naturally creating realistic `H1 → H2 → H5..H8` build-up over `8–22 ms` **with zero aliasing crackle, zero heuristic `attack_bloom` timers, and zero post-EQ**!

#### (c) Verified Literature / Repo Anchor
- **Berjamin, Lombard, Vergez, & Cottanceau (2017–2024)**, *"Time-domain numerical modeling of brass instruments including nonlinear wave propagation, viscothermal losses, and lips vibration"* (*Acta Acustica* / arXiv `1511.04247`) — TVD/conservative shock-capturing Menguy–Gilbert horn solvers coupled to lip mechanics.
- **Chabassier & Thibault (2020–2024)**, **`OpenWInD`** viscothermal + Webster horn time-domain models.
- **Gilbert, Menguy, & Campbell**, generalized Burgers–Webster brass shock formation ("brassiness").

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-0.9 to -1.5 dB`** overall on brass, and cuts **`attack_60ms_db` on `trumpet_iowa_a4` from `9.17 dB` down toward `< 3.0 dB`**.
- **Perceptual impact:** Replaces artificial "waveshaper buzz" with the genuine, three-dimensional, progressively-blooming *cuivré* brass roar of a real trumpet/trombone bell under *ff* attack!

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Fit the 16-segment radius profile $r[0..16]$ and $\beta_{\text{nl}}$ via Moonshot 1 differentiable JAX rollout against Iowa `pp / mf / ff` dynamic pairs (`Trumpet_vib_A4_{pp,mf,ff}`).
- **Runtime (Pure Rust):**
  - Implement `BurgersWebsterHorn<const N_CELLS: usize>` (`N_CELLS = 24` spatial cells at `4×` OS = `192 kHz`, ~180 FLOPs/sample — completely stack-allocated `[f64; 24]`) inside [`src/trumpet.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs).
  - Keep `valve_unitary_scatter` at the cylindrical valve section (`cells 2..6`), then enter the Engquist–Osher flare (`cells 6..24`) terminating in Levine–Schwinger complex bell reflection. Run `cargo test --lib trumpet`.

---

### Moonshot 8: True 2-DOF Swinging+Stretching Lip Valve + Coupled Time-Varying 3-Formant Vocal Tract Geometry

#### (a) The Bottleneck It Crushes
[`src/trumpet.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L962) currently models brass lips with a **single 1-DOF `Svf` oscillator** (`lip`, `lip_g_eff`, `lip_k_eff`) and couples both brass and sax (`src/reed.rs`) to a **2-formant [`VocalTractZvt<2>`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L712)** whose formants remain nearly static on continuous melodies. Real brass players rely on **two coupled lip degrees of freedom**—outward-swinging "door" motion $\xi_1(t)$ (pressure-driven at low/mid pitch) and transverse stretching motion $\xi_2(t)$ (Bernoulli-driven at high pitch / lip-slurs)—plus **dynamic 3-formant vocal-tract tuning (`F1, F2, F3`)** to voice register jumps, smooth slurs, and modulate brass/sax spectral centroids during vibrato (`vib_centroid_corr = -0.686` real vs `NaN` in PMS!).

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
1. **Passive Trapezoidal ZDF Adachi–Sato 2-DOF Lip Valve (`Lip2DofZdf`):**
   - Evolve two orthogonal modal displacements $(x_1, x_2)$ at resonance ratio $\omega_2 \approx (1.25\text{–}1.65)\,\omega_1$ with combined opening $h(t) = h_0 + c_1 x_1 + c_2 x_2$:
     $$m_i \ddot{x}_i + r_i \dot{x}_i + k_i(h)\, x_i = F_{\text{press}, i}(p_m - p_c) + F_{\text{Bern}, i}(p_{\text{lip}}, h) + F_{\text{coll}, i}(h)$$
   - Discretize each DOF with **exact Bilinear Trapezoidal ZDF** so its instantaneous linear resistance $r_{\text{lip}, i}$ and causal history fold **simultaneously** with the upstream vocal tract into the cancellation-free **Citardauq quadratic Bernoulli solver**, eliminating explicit-Euler 2-DOF instability!
2. **Time-Varying 3-Formant Vocal Tract `VocalTractZvt<3>` with Articulatory Vowel Trajectory:**
   - Upgrade `VocalTractZvt<2>` → `VocalTractZvt<3>` (`F1 ∈ [250, 850] Hz`, `F2 ∈ [750, 2400] Hz`, `F3 ∈ [2200, 3400] Hz` + sub-glottal DC bypass $R_{\text{sub}}$) controlled by a smooth 2D articulatory vowel manifold `(tongue_height(t), tongue_backness(t))` coupled to `f0`, pitch bend/vibrato (`vib_phase`), and dynamic intensity!

#### (c) Verified Literature / Repo Anchor
- **Adachi & Sato (1996)**, *"Trumpet sound simulation using a two-dimensional lip vibration model"*, *JASA* 99(2), 1200–1209.
- **Fréour, Vergez, Scavone, & Cochelin (2013, 2020, 2022)**, *"Acoustical interaction between vibrating lips, downstream air column, and upstream airways"* (*JASA*) and *"Numerical continuation of a physical model of brass instruments"* (*JASA* / *Acta Acustica*).

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-0.5 to -0.9 dB`** across brass and saxophones, specifically collapsing harmonic-ratio mismatches on vibrato notes and register transitions (`alto_sax_iowa_a4`, `trumpet_jazz`).
- **Perceptual impact:** Unlocks authentic brass lip-slur phase hysteresis, natural pulse skewness (`skew` matches real without artificial asymmetric waveshapers), and genuine vowel-shaded vibrato bloom on both sax and trumpet.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Calibrate $(m_2/m_1, \omega_2/\omega_1, c_1, c_2)$ and `[F1, F2, F3]` articulatory curves in Moonshot 1 (`diff_physics_jax.py`).
- **Runtime (Pure Rust):**
  - Replace `lip: Svf` with `lip2: Lip2DofZdf` (`struct` of 2 Trapezoidal ZDF resonators, ~28 FLOPs/sample) in [`src/trumpet.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs).
  - Instantiate existing generic [`VocalTractZvt<3>`](file:///Users/xmacbookm5/Projects/pms-education/src/trumpet.rs#L712) (already `const K: usize` generic in both `trumpet.rs` and `reed.rs`!) and drive `(F1, F2, F3)` smoothly from `PlayerState` + `GestureFrame`. Run `cargo test --lib trumpet && cargo test --lib reed`.

---

### Moonshot 9: Coupled 3-Polarization (Horizontal + Vertical + Longitudinal) Bowed String + Finite-Patch Distributed Thermal Friction & Open-String Sympathetic Matrix

#### (a) The Bottleneck It Crushes
Even after the Dec 17 fix dropped `violin_bach` `resonator_l1_db` to `0.901 dB` and eliminated the 98.8% scratchy break, `violin_bach` still sits at **`active_log_mel_db = 5.745 dB`** and **`attack_60ms_db = 6.712 dB`**! Why? Three missing string-physics mechanisms:
1. Only horizontal + vertical transverse polarizations exist (`delay_b`/`delay_n` + `delay_v`); **longitudinal string tension coupling** (which generates high-frequency *phantom partials* and *ff* pitch-glide stiffening) is absent.
2. Unbowed open strings (`G3, D4, A4, E5`) are **not physically coupled at the bridge** (`wolf` is only 1 static Biquad!), missing authentic cross-string sympathetic shimmer (`CV_h2_4` in `violin_bach` is `0.88 dB` vs `2.33 dB` real!).
3. The 3-tap bow ribbon (`RIBBON_WEIGHTS = [0.08, 0.84, 0.08]`) is still coarse at *sul tasto* / slow-attack onset (`sfm_0_20ms = 0.003` vs `0.021` real).

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
1. **3rd Polarization — Kirchhoff–Carrier Longitudinal Waveguide + SAV Coupling:**
   - Track instantaneous transverse string slope energy $E_{\text{slope}}[n] \approx \frac{1}{2}(v_y^2 + v_z^2)/c_T^2$ to modulate effective tension $\Delta T[n]$ and drive a dedicated high-speed longitudinal waveguide `delay_L` ($d_L \approx d_T / \kappa_L$, $\kappa_L \in [8.5, 14.0]$) scattering longitudinal force $F_L[n] = Z_L (v_L^+ - v_L^-)$ into the `SOLO_VIOLIN` bridge admittance!
   - Guard unconditional energy passivity with a **1-scalar SAV auxiliary state** $r[n]$ so large *ff* amplitudes never chirp or explode.
2. **4-String Open/Unbowed Sympathetic Bridge Matrix (`4 × 4` Coupled Termination):**
   - Run 3 lightweight **auxiliary unbowed modal/waveguide strings** (the 3 non-played open strings, e.g., `[G3, A4, E5]` when bowing `D4`, each needing only a single compact `DelayLine` + 1st-order nut/damping filter = `~35 FLOPs/string`) **terminating into the shared bridge force node**:
     $$v_{\text{bridge, total}} = Y_{\text{bridge}} \sum_{s=0}^{3} F_s, \quad F_s \leftarrow \text{active bowed string + 3 sympathetic strings}$$
   - Instantly captures genuine octave/fifth/fourth sympathetic ring, bridge cross-damping dips, and shimmering sustain (`CV_h2_4 ↑`, `CV_h5_8 ↑`).
3. **5-Tap Lateral-Compliance Bow Ribbon:** Expand from 3 taps to **5 matched causal taps** (`w_tap ∈ [0.04, 0.14, 0.64, 0.14, 0.04]`) with independent lateral hair compliance $k_{\text{hair}}$ so individual edge hairs slip early during `pre_slip_timer`, generating authentic `0–20 ms` broadband rosin bite (`sfm_0_20ms → ~0.02`).

#### (c) Verified Literature / Repo Anchor
- **Mansour, Woodhouse, & Scavone (2016)**, *"Enhanced Wave-Based Modelling of Musical Strings. Part 2: Bowed Strings"* — dual-polarization bridge admittance, finite bow-width mechanics, and cross-string bridge coupling.
- **Bilbao & Desvages**, energy-balanced multi-polarization FDTD bowed string with nonlinear contact and bow-hair compliance.
- **Zheleznov, Bilbao, Wright, & King (2026)**, *"Stable Differentiable Modal Synthesis for Learning Nonlinear Dynamics"* (*JAES*) — SAV stability for Kirchhoff–Carrier transverse-longitudinal coupling and Conklin phantom partials.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** **`-0.8 to -1.4 dB`** on `violin_bach` (combined with Moonshot 2 bow-trajectory inversion: `5.75 → ~1.5–2.2 dB`), raising sustain `CV(H2–4)` from `0.88 dB` toward **`2.1–2.8 dB`** and onset `sfm_0_20ms` from `0.003` to **`~0.019`**.
- **Perceptual impact:** Replaces "single synthetic string into static EQ" with the breathing, woody, multi-string aura and glassy-to-gritty bow-hair attack bite of an actual Strad/Guarneri under a bow!

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Fit longitudinal speed ratio $\kappa_L$, bridge longitudinal admittance weight $Y_{L,\text{bridge}}$, and 5-tap hair compliance via `tools/diff_fit/diff_physics_jax.py` against `Violin_arco_{D4,A4}_{pp,mf,ff}` + `bach_partita2_allemande_u87.wav`.
- **Runtime (Pure Rust):**
  - Expand [`src/bowed_string.rs`](file:///Users/xmacbookm5/Projects/pms-education/src/bowed_string.rs) with `delay_l: DelayLine`, `sav_r: f64`, 5-tap `RIBBON_LEN = 32` matched readback/writeback, and `sympathetic_strings: [SympatheticString; 3]` (`~160` extra FLOPs/sample, zero heap in `tick_os()`). Run `cargo test --lib bowed_string`.

---

### Moonshot 10: Optimal-Transport / Sinkhorn Chaotic Attack Bifurcation Matching (`0–30 ms` Ignition Physics)

#### (a) The Bottleneck It Crushes
Look again at `attack_60ms_db` in `out/pms_demos/*/controls_used.json`: **`9.171 dB`** (`trumpet_iowa_a4`), **`8.221 dB`** (`trumpet_taps`), **`7.722 dB`** (`trumpet_jazz`), **`7.136 dB`** (`alto_sax_iowa_a4`), **`6.712 dB`** (`violin_bach`), **`4.772 dB`** (`tenor_sax_jazz`).
Why does every optimizer get stuck on attacks? Because standard point-wise STFT/Mel L1 loss has **vanishing or destructive gradients** whenever a bifurcation ignition event (reed opening, lip Hopf threshold, Helmholtz corner lock) occurs **even `5–14 ms` early or late**, or when `H2` blooms `14 ms` before `H1` (`alto_sax_iowa_a4`). L1 punishes a `6 ms` shifted transient equally to zero amplitude—so optimizers push attack energy *down* (`-62 dBFS` startup lag!) rather than fixing the ignition timing!

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Optimize all **0–60 ms bifurcation ignition parameters** (pre-tongue reed/lip displacement $h(0^+)$, transient mouth-pressure overshoot slope $\dot{p}_m(0\text{–}12\,\text{ms})$, chaotic subcritical Hopf jet burst, static-to-kinetic rosin breakaway threshold $\theta_{\text{ba}}$, initial bow force/velocity ratio) using **2D Time–Frequency Entropic Optimal Transport (Sinkhorn Divergence) + Joint Time–Frequency Scattering (`SCRAPL`)**:
1. Treat the normalized energy surface $P_{\text{synth}}(t, f)$ and $P_{\text{real}}(t, f)$ over $t \in [0, 60\text{ ms}]$ (`1 ms` hop, `N_FFT = 512`, `64` mel bands) as probability distributions on the 2D $(t, \log f)$ manifold with quadratic transport cost $c\big((t_1, \nu_1), (t_2, \nu_2)\big) = w_t (t_1 - t_2)^2 + w_f (\nu_1 - \nu_2)^2$.
2. Compute the debiased **Sinkhorn Divergence**:
   $$\mathcal{S}_\varepsilon(P, Q) = \text{OT}_\varepsilon(P, Q) - \tfrac{1}{2}\text{OT}_\varepsilon(P, P) - \tfrac{1}{2}\text{OT}_\varepsilon(Q, Q)$$
   using `12` differentiable log-domain Sinkhorn iterations in JAX/PyTorch!
   - Unlike L1, $\nabla \mathcal{S}_\varepsilon$ provides **exact horizontal (time-shift) and vertical (partial-bloom) transport vectors**, literally sliding `H1` earlier (`20 ms → 18 ms`) and pushing `H2–H8` bloom later (`6 ms → 26 ms`) on `alto_sax_iowa_a4`, and sliding brass `H5–H8` shock bloom from `8 ms → 18 ms`!
3. Combine with **Joint Time–Frequency Scattering (`SCRAPL`)** to match transient modulation trajectories (chiff/rosin burst vs smooth onset) cleanly.

#### (c) Verified Literature / Repo Anchor
- **Torres, Peeters, & Richard (2023–2024)**, *"Unsupervised Harmonic Parameter Estimation Using Differentiable DSP and Spectral Optimal Transport"* (Télécom Paris, *arXiv* / *ICASSP*, `spectral-optimal-transport`) — differentiable entropic OT / Sinkhorn spectral divergence solving frequency/time misalignment where bin-wise L1 fails.
- **Vahidi et al. (2023–2026)**, **`SCRAPL`** (*Scattering Transform with Random Paths for Machine Learning*) — Joint Time–Frequency Scattering differentiable loss providing informative gradients on misaligned transient & percussive attacks.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** Cuts `attack_60ms_db` from **`4.8–9.2 dB` down to `< 1.8 dB`**, dropping whole-clip `active_log_mel_db` by **`-0.5 to -1.1 dB`** (especially on multi-note staccato/detached phrases like `tenor_sax_jazz` and `violin_bach`, where 30% of active frames sit within 60 ms of an attack!).
- **Perceptual impact:** Crushes the #1 immediate blind-ABX tell on note starts (Grey/McAdams spectral-center-of-gravity onset asynchrony): sax speaks fundamental first then reeds in, trumpet blooms warm-to-brassy, violin opens with crisp rosin grain before pure Helmholtz ring.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Implement `sinkhorn_tf_loss(M_synth, M_real, eps=0.05, n_iters=12)` (`~40` lines of JAX/PyTorch) in `tools/diff_fit/losses.py` weighted `0.35` alongside `0–60 ms` multi-res STFT (`N_FFT ∈ [128, 256, 512]`).
- **Runtime (Pure Rust):** Zero runtime ML! Exports per-instrument **ignition state presets** (`TonguePreStress`, `ReedInitialBias`, `PreSlipRosinCurve`) + exposes clean `attack_onset_slope` parameter from [`duplicate_cc0_solo.py`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/duplicate_cc0_solo.py) (which already runs `2 ms` attack / `18 ms` release on a `1 ms` micro-grid!). Verify with `cargo test --lib`.

---

### Moonshot 11: Closed-Loop Perceptual + Audio-Foundation-Model (`CLAP` / `DAC` / `MERT`) Differentiable Loss

#### (a) The Bottleneck It Crushes
Minimizing `log_mel_db` alone creates an insidious Goodhart's Law trap: a synth can match `64`-band mel averages while sounding **phase-buzzy, vocoded, metallic, or emotionally dead** to the human auditory cortex, because mel spectrograms smear out fine inter-harmonic phase coherence, psychoacoustic simultaneous/temporal masking asymmetries, and high-level timbral identity. Conversely, penalizing un-masked noise equally to audible mid-band formants wastes optimizer capacity on inaudible bins.

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Deploy a **frozen multi-scale auditory + foundation-model perceptual loss suite** strictly inside the **offline** differentiable optimizer (`tools/diff_fit/`), backpropagating perceptual gradients into physical parameters $\theta_{\text{phys}}$, control trajectories $C(t)$, and Moonshot 3's `< 32 KB` residual:
$$\mathcal{L}_{\text{percept}} = 0.35\,\mathcal{L}_{\text{Gammatone-Mask}} + 0.25\,\mathcal{L}_{\text{DAC-MultiScale+Latent}} + 0.20\,\mathcal{L}_{\text{MERT-L3/L6/L9}} + 0.10\,\mathcal{L}_{\text{CLAP-Cos}} + 0.10\,\mathcal{L}_{\text{PLV+Crest+SFM}}$$
1. **Psychoacoustic Gammatone + Simultaneous/Forward-Masking Weighting ($\mathcal{L}_{\text{Gammatone-Mask}}$):** Weight spectral errors per ERB band by **auditory threshold above instantaneous masking spread**, focusing physical capacity strictly where the human ear hears differences (`0.5–6 kHz` exposed valleys and transient edges).
2. **Descript Audio Codec (`DAC`) Continuous Feature & Multi-Scale STFT Discriminator Loss:** Extract frozen continuous encoder + early-RVQ feature maps (`44.1/48 kHz`-native acoustic fidelity) + multi-scale STFT phase-sensitive features, giving sharp gradients against "metallic / synthetic-periodic" buzz!
3. **`MERT` Intermediate Transformer Layers + `CLAP` Cosine Alignment:** Backpropagate through frozen `MERT` layers (`3, 6, 9` — encoding timbre, articulation, and bow/breath texture) and `CLAP` (`Text2FX`-style single-instance embedding matching) so the physical model locks onto authentic acoustic instrument identity.

#### (c) Verified Literature / Repo Anchor
- **Chu, O'Reilly, Barnett, & Pardo (ICASSP 2025 / arXiv 2024)**, **`Text2FX`** — optimizing differentiable audio DSP parameters via frozen **`CLAP`** joint embeddings through single-instance gradient descent.
- **Kumar et al. (NeurIPS)**, **`DAC` (*Descript Audio Codec*)** — high-fidelity multi-scale STFT & continuous latent perceptual feature spaces; **Défossez et al.** (**`EnCodec`**) codec-space perceptual losses.
- **`MERT` (ICLR)** — self-supervised music representation layers used in perceptual audio synthesis matching and FAD/PAMT feature-matching losses.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** Does **not** chase mel L1 greedily at the expense of phase/realism—in fact it typically keeps `active_log_mel_db` flat (`±0.05 dB`) while boosting **human Blind-ABX indifferentiability rate from ~75% → ~95%+** once mel is below `1.0 dB`!
- **Perceptual impact:** Prevents overfitting to mel-bin artifacts; forces `ExciterSSM-16` and `invert_virtuoso.py` to reproduce fine acoustic breathiness, wood-corpus warmth, and metallic-free attack transients that auditory neuroscience actually judges.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline only (`tools/diff_fit/perceptual_loss.py`):** Loads frozen `DAC`, `MERT`, and `CLAP` checkpoints in PyTorch/ONNX (or JAX-to-PyTorch bridge) strictly during parameter optimization & distillation.
- **Runtime (Pure Rust):** **0 bytes, 0 FLOPs!** The Rust engine stays 100% zero-dependency, deterministic, and lightweight.

---

### Moonshot 12: Learned Human Take-to-Take Variance Manifold (Stochastic Micro-Performer Flow-Matching in Control Space)

#### (a) The Bottleneck It Crushes
Even if `xirtus/pms` matches one reference note to **`0.20 dB`**, a real synthesizer must play **original MIDI performances** where repeating the same phrase or `C4` four times in a row NEVER produces four identical waveforms! Currently [`PlayerState`](file:///Users/xmacbookm5/Projects/pms-education/src/player_state.rs) injects hand-tuned `PinkNoise` + 1/f vibrato `Wander`. Real players exhibit **correlated, phrase-conditioned stochastic manifolds** across takes (verified directly in [`tools/bench/floor.json`](file:///Users/xmacbookm5/Projects/pms-education/tools/bench/floor.json): human same-instrument take variance spans `spec = 1.45–3.07 dB`, `atk = 1.41–3.23 dB`, `cents = 1.25–3.90 c`, `harm = 0.98–1.97 dB`), where micro-timing, attack bite, vibrato bloom delay, bow-force drift, and pitch scoop co-vary non-linearly with note context!

#### (b) Wild-Bet Mechanism & Exact Math / Architecture
Instead of running diffusion in raw audio space (`ViolinDiff` / `Guitar` latent audio diffusion — slow, heavy, sample-dependent), train a **tiny `< 20 KB` Conditional Optimal-Transport Flow-Matching Vector Field (`PerfFlow-16`) strictly in low-rate physical control space**:
1. Extract a dataset of human control trajectories $\{C^{(k)}_{1:T}\}$ using **Moonshot 2 (`invert_virtuoso.py`)** across multi-take corpora (Iowa MIS dynamic grids, Philharmonia, Bach/Jazz CC0 solos).
2. Decompose each note/phrase trajectory into:
   - Deterministic physical mean $\bar{C}(\text{midi}, \text{vel}, \text{dur}, \text{prev\_midi}, \text{dyn\_slope})$
   - Stochastic human take-to-take residual $\Delta C \in \mathbb{R}^{8 \times 8}$ (`8` latent spline knots per note × `8` physical channels: `[onset_ms, atk_slope, scoop_cents, vib_delay, vib_depth, emb_or_press_bias, air_or_noise_bias, release_sag]`).
3. Train a straight-path **Flow-Matching MLP** (`64 -> 64 -> 64`, `~4,800` weights = **`19.2 KB` `f32` / `9.6 KB` `f16`**) predicting velocity $v_\theta(z_t, t \mid \text{note\_ctx})$ along $z_t = (1-t)z_0 + t\,\Delta C$ where $z_0 \sim \mathcal{N}(0, I)$ is drawn deterministically from the instrument's `Rng` seed!
4. At each `note_on` in Rust, execute **2 midpoint ODE integration steps** ($t = 0 \to 0.5 \to 1.0$, total `~1,800` FLOPs **once per note**, amortizing to **< 0.1 FLOPs/sample**!), generating a physically valid, unique human micro-performance curve every single note inside the exact empirical performer covariance!

#### (c) Verified Literature / Repo Anchor
- **Fu, Yeh, & Yang (2025–2026)**, *"Expressive Guitar Synthesis via Controllable Latent Flow Matching"* — predicting editable continuous $f_0$ and amplitude control trajectories from symbolic MIDI via straight-path flow matching.
- **Kim, Dong, & Jeong (ICASSP 2025)**, **`ViolinDiff`** ([`daewoung/ViolinDiff`](https://github.com/daewoung/ViolinDiff)) — two-stage continuous pitch-bend / micro-gesture prediction from symbolic scores for expressive bowed-string synthesis.

#### (d) Estimated `active_log_mel_db` & Perceptual Impact
- **Estimated drop:** Does not lower single-take forced-duplication score (where Moonshot 2 fits the exact take); rather, in **generative MIDI playback & multi-note Blind-ABX tests**, it **eliminates the "machine-gun / robotic loop" tell** and matches `floor.json`'s natural take-to-take variance envelope (`1.45–3.07 dB` across independent takes, `0.0 dB` distributional KL gap!).
- **Perceptual impact:** Every human player hears living breathing nuance—identical MIDI notes vary organically in tongue attack, scoop, vibrato bloom, and bow grit just like a real session musician doing Take 1 vs. Take 2.

#### (e) Zero-Sample / Pure-Rust Runtime Implementation Plan
- **Offline:** Train `PerfFlow-16` in JAX/PyTorch on the Moonshot 2 inverted gesture corpus (`tools/diff_fit/train_perf_flow.py`), export `const PERF_FLOW_WEIGHTS: [f32; 4800]` into `src/player_flow.rs`.
- **Runtime (Pure Rust):**
  - Integrate `PerfFlowGenerator` inside [`PlayerState::note_on`](file:///Users/xmacbookm5/Projects/pms-education/src/player_state.rs) triggered only when `ExpressionMode != Manual`, using `Rng` seeded deterministically per voice so bit-identical determinism per seed is preserved (`cargo test --lib player_state`).

---

## Crushing All Bottlenecks: Immediate Top-4 Moonshots to Prototype Right Now

Ranking all 12 Moonshots strictly by **immediate drop in `active_log_mel_db` + `attack_60ms_db` + Blind-ABX perceptual realism per engineering hour**, these **Top 4** crush ~80% of the entire remaining `4.14–6.32 dB → 0.20 dB` gap right away and unlock the remaining 8 moonshots cleanly:

| Priority Rank | Moonshot | Immediate Bottleneck Crushed | Est. Drop in `active_log_mel_db` | Projected Score After Prototype | Concrete First-Week Engineering Deliverable |
| :---: | :--- | :--- | :---: | :---: | :--- |
| **#1** | **Moonshot 2 + Moonshot 1:** Differentiable Physics Backprop (`diff_physics_jax`) + Virtual Virtuoso Control Inversion (`invert_virtuoso.py`) | Crushes frozen `t=0` controls (`CC11 + pb` only), static hand-tuned lip/reed/rosin constants, and `CV_h2_4` freeze (`0.28 → 2.5+ dB`) | **`-2.0 to -3.0 dB`** | **`1.8–3.2 dB`** (already inside `floor.json`!) | Mirror `TrumpetVoice` + `ReedVoice` + `ViolinVoice` inner loops in `tools/diff_fit/diff_physics_jax.py` (`lax.scan` + `jax.checkpoint`); invert 12-ch trajectories $C(t)$ on all 6 demos; update `X_BB_TRUMPET`/reed/rosin constants + expose `virtual_player` in `ReedSynth` & `ViolinEnsemble`. |
| **#2** | **Moonshot 6 + Moonshot 7:** Per-Fingering Pole-Residue Matrix (`OpenWInD`/`FLAMO`) + Distributed Burgers–Webster Brass Horn | Crushes `trumpet_jazz`/`taps` `resonator_l1_db` (`6.17–8.61 dB`), `trumpet_iowa_a4` `attack_60ms_db` (`9.17 dB`), and multi-note register timbre errors | **`-1.0 to -1.6 dB`** | **`1.1–2.0 dB`** | Run `OpenWInD` + `FLAMO` across 8 brass valve states & 24 sax fingerings (`FingeringModalMatrix<F, 20>`); replace `src/trumpet.rs` lumped `adv` + `bell_rad_eq` with `BurgersWebsterHorn<24>`; retire legacy `bell_rad_eq` / `spec.x` EQ hacks. |
| **#3** | **Moonshot 10 + Moonshot 4:** Sinkhorn Optimal-Transport Attack Matching (`0–60 ms`) + Pitch-Tracked Inter-Harmonic Vortex Floor | Crushes `attack_60ms_db` (`4.77–9.17 dB → < 2.0 dB`), `alto_sax` `-62 dBFS` lag & `H2` inversion, `+12.35 dB @ 315 Hz` sub-fundamental mud, `PLV(H8)` lock (`0.63 → 0.12`), and `-160 dBFS` gaps | **`-0.7 to -1.2 dB`** | **`0.6–1.3 dB`** | Add `sinkhorn_tf_loss` (`12` Sinkhorn iters, `1 ms` hop) to `tools/diff_fit/losses.py`; add `0.85 * f0` tracked HPF, Strouhal dual-SVF turbulence, continuous `AcousticFloor`, and sub-ms path jitter to `NonNoteEngine`, `ReedVoice`, & `ViolinVoice`. |
| **#4** | **Moonshot 5 (+ Moonshot 3 Polish):** Differentiable `StageAmbience16` + `MicCapsuleFilter` (`U87/KM84`) — then `< 32 KB` `ExciterSSM-16` Residual | Crushes `5/6` mono→stereo errors, `trumpet_taps` (`4.44 s` & `-0.49` L/R corr), `trumpet_iowa_a4` anechoic `GD_spread` bloat, U87 proximity skew, and final sub-dB nonlinear residual | **`-0.5 to -1.0 dB`** (`Space`) + **`-0.4 to -0.7 dB`** (`SSM-16`) | **`0.20–0.45 dB`** (beyond human ear discrimination!) | Bypass `Voiced::Air`/`Room` in `src/voicing.rs`; ship `StageAmbience16` + `MicCapsuleFilter` in `src/reverb.rs`; once pure physics reaches `~0.6–1.0 dB`, attach energy-clamped `ExciterSsm16` (`< 26 KB`) in `src/exciter_ssm.rs` for the final push to **`0.2 dB`**. |

### Cumulative Trajectory Check: `4.14–6.32 dB` → `0.20 dB`

```text
Current Dec 17 Baseline (out/pms_demos/)      : 4.14 – 6.32 dB  (attack_60ms: 4.77 – 9.17 dB)
  ├─ After Top #1 (Diff-ODE + Virtuoso C(t))  : 1.80 – 3.10 dB  (crosses human floor.json!)
  ├─ After Top #2 (Fingering Matrix + Burgers): 1.10 – 1.95 dB  (resonator_l1 < 1.0 dB everywhere)
  ├─ After Top #3 (Sinkhorn Atk + Vortex/PLV) : 0.60 – 1.25 dB  (attack_60ms < 1.8 dB, PLV H8 < 0.15)
  └─ After Top #4 (FLAMO Stage16/U87 + SSM16) : 0.20 – 0.45 dB  (beyond human Blind-ABX perception)
```
