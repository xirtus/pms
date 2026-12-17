# ChimeraX Deep Physics-Literature Leads: Bowed Strings, Body Acoustics & Room Space (Wave 6 Moonshots)

**Scout:** ChimeraX Deep Physics-Literature Scout 2 (Bowed Strings, Body Acoustics & Room Space Missing Links)  
**Target Workspace:** `/Users/xmacbookm5/Projects/pms-education` (`xirtus/pms`)  
**Primary Objective:** Close Solo Violin (`3.354 dB → < 1.50 dB` in Wave 6, onward to `< 0.20 dB` deterministic / 99.98% human authenticity), Cello, and Acoustic Stage/Mic Coupling (`lr_corr = -0.49` outdoor, close-mic U87 studio proximity) by harvesting verified 2024–2026 musical-acoustics breakthroughs, open measurement datasets, and missing physical equations.

---

## 1. Forensic Audit: CHIMERAX (`chimerax_physmod.txt`) vs. Live `xirtus/pms`

Before proposing new physics, we audited all 26 pages of CHIMERAX (`chimerax_physmod.txt`) against the live Rust codebase (`src/bowed_string.rs`, `src/violin.rs`, `src/body.rs`, `src/reverb.rs`) to eliminate duplication and isolate the **exact missing links** driving Solo Violin's remaining uncanny tells (`CV24 = 1.28 vs 2.29 dB`, `violin% = 40.6%`, `atk60 = 4.21 dB`, `odd/even` upper-partial variance) and room/mic coupling errors:

| Subsystem | CHIMERAX (`chimerax_physmod.txt`) | Live `xirtus/pms` (`src/`) | Exact Missing Link (Wave 6 Target) |
| :--- | :--- | :--- | :--- |
| **Bow–String Rosin & Ribbon** | 4-state thermal diffusion (`rosin_contact.hpp`), scalar point-bow junction with torsional compliance $Z_c = \frac{2 Z_s}{1+\kappa}$; phenomenological $(|s\Delta v + b| + 0.75)^{-4}$ violin branch | `ThermalElastoPlasticRosin` (4-state thermal + elasto-plastic bristle) + 5-tap *spatial averaging* ring buffer (`RIBBON_WEIGHTS`) feeding a **single** scalar friction solve (`src/bowed_string.rs`) | **True multi-sub-ribbon differential slip** with bow-tilt normal-force asymmetry $F_{N,m}(\tau_{\text{tilt}})$ (Pitteroff & Woodhouse 1998; Lampis et al. 2024) |
| **Finger Termination** | Delay-line length change + `FingerRoll` vibrato (`bow_performer.hpp`); open strings suppress vibrato | Scalar `finger_damping` / `finger_db` loss per period + 1-pole reflection filter (`src/bowed_string.rs`) | **Viscoelastic SLS fingerpad complex impedance $Z_f(\omega)$** + coupled behind-finger string segment + vibrato-roll flesh-compliance modulation |
| **Bridge & Body Coupling** | Single dominant bridge mobility mode ($R_v(\omega) = \frac{Z_s Y(\omega) - 1}{Z_s Y(\omega) + 1}$; cello $175.1\text{ Hz}, Q=13.4$ from Zhang & Woodhouse 2014) + parallel radiation filters; input-side modal gain smoothing (0/7,314 violin clicks) | Analytic 6-FLOP `bridge_scatter_2x2` (`src/bowed_string.rs`), but `ViolinBody` (`src/body.rs`) is a **1D feed-forward modal bank** without a true 2-axis rocking/compression/soundpost ERA admittance loop | **Coupled 2-axis bridge-foot rocking vs. compression admittance matrix $\mathbf{Y}_{\text{ERA}}(s)$** with soundpost asymmetry inside the string loop (Giampiccolo et al. DAFx26; Gough 2018) |
| **Bow Stick & Spiccato** | Kinematic performer bow-force/velocity trajectories (`bow_performer.hpp`) | Kinematic bow-stroke micro-envelope (`src/bowed_string.rs`, `src/player_state.rs`) | **Coupled bow-stick bending modes (`60–250 Hz`) + `6–15 Hz` spiccato bounce** with Hunt–Crossley hair-ribbon unilateral contact |
| **String Nonlinearity & Inverse Fitting** | Hand-tuned waveguide + one-way piano longitudinal forcing | Hand-tuned + black-box `ExciterSsm16` frontend (`src/exciter_ssm.rs`) without structural passivity guarantee | **Differentiable SAV modal/waveguide inverse identification** (`jaxdiffmodal`, Zheleznov et al. JAES 2026) + **Port-Hamiltonian Neural Networks (`PHNN`)** (Linares et al. arXiv:2605.12785) |
| **Room Space & Mic Coupling** | 6-wall unitary Scattering Delay Network ($S = \frac{2}{5}\mathbf{u}\mathbf{u}^T - I$, 15 bidirectional paths / 30 delays, De Sena et al. 2015) | 16-ch Householder FDN + static 10-tap booth ERs + scalar `MicCapsuleFilter` + far-field 1st-order SH + Weinreich quadrupole sway (`src/body.rs`, `src/reverb.rs`) | **Coupled-volume `DiffGFDN` + Differentiable 6-Wall SDN** (`arXiv:2508.06686`, DAFx25) + **Near-field Spherical Hankel multipole transfer** (`30–60 cm` U87 proximity) |

---

## 2. Priority Matrix: 8 Ranked Wave 6 Wild-Bet Moonshots

| Rank | ID | Target Modules (`src/` & `tools/`) | Physics Breakthrough & Core Reference | Expected Impact |
| :--- | :--- | :--- | :--- | :--- |
| **1 (P0)** | **W6-1** | `src/bowed_string.rs` | **Viscoelastic SLS Fingerpad Impedance + Vibrato-Roll High-Partial Damping & Afterlength Leak** (Mansour, Woodhouse & Scavone 2016; Desvages & Bilbao 2016) | Violin `CV24`: `1.28 → 1.90–2.30 dB`; restores natural upper-partial vibrato shimmer & stops "plastic fingerboard" tell |
| **2 (P0)** | **W6-2** | `src/bowed_string.rs` | **3-Sub-Ribbon Differential Slip & Tilt-Distributed Bow-Hair Normal Force** (Pitteroff & Woodhouse 1998 I–III; Lampis, Mayer & Chatziioannou 2024) | Violin `atk60`: `4.21 → < 2.2 dB`; `violin%`: `40.6% → > 65%`; unlocks authentic rosin silk, *col legno* / half-hair tilt |
| **3 (P0)** | **W6-3** | `src/bowed_string.rs`, `src/body.rs`, `src/body_modes.rs` | **2-Axis Bridge-Foot Rocking vs. Compression ERA State-Space Admittance & Soundpost Asymmetry** (Giampiccolo et al. DAFx26; Gough 2018 *JASA*; Bissinger Strad3D) | Violin `3.354 → < 1.9 dB` (combined w/ W6-1/2); fixes `2–3 kHz` Bridge Hill, `odd/even` variance, & wolf-note physics |
| **4 (P1)** | **W6-4** | `src/bowed_string.rs`, `src/player_state.rs` | **Coupled Bow-Stick Bending Modes (`72, 152, 248 Hz`) & `6–15 Hz` Spiccato Hair-Tension Bounce** (Gough 2012 *JASA*; Askenfelt & Guettler) | Eliminates robotic constant-force detached strokes; cuts `atk60` transient error by `-0.5 to -0.9 dB` on détaché/spiccato |
| **5 (P1)** | **W6-5** | `src/reverb.rs`, `tools/diff_fit/` | **Coupled-Volume `DiffGFDN-16` + Differentiable 6-Wall Unitary SDN Hybrid Room** (Das et al. `arXiv:2508.06686`; Mezza et al. DAFx25) | Matches multi-slope studio booth + hall/outdoor `RT60 = 4.44 s` & `lr_corr = -0.49`; `-0.35 to -0.70 dB` on `violin_bach` & `trumpet_taps` |
| **6 (P1)** | **W6-6** | `src/body.rs`, `src/body_radiation.rs`, `src/reverb.rs` | **Near-Field Spherical Hankel Multipole (`n=0,1,2`) Close-Mic (`30–60 cm`) Transfer** (Shabtai et al. 2017 *JASA* / TU Berlin DepositOnce; Pollow; Weinreich 1997) | Exact `A0/B1-/B1+` dipole/quadrupole proximity boost at `45 cm` U87 distance; `+12–18%` `violin%` timbre authenticity |
| **7 (P1)** | **W6-7** | `tools/diff_fit/`, `src/bowed_string.rs` | **Differentiable SAV Nonlinear Modal/Waveguide Inverse Fitter (`jaxdiffmodal`)** (Zheleznov, Bilbao, Wright & King *JAES* 2026; Russo, Ducceschi & Bilbao DAFx) | Automated gradient-based string/bridge/rosin parameter ID on Bach Violin, URMP, Iowa; unconditionally stable tension modulation |
| **8 (P2)** | **W6-8** | `src/exciter_ssm.rs`, `tools/diff_fit/` | **Discrete-Gradient Port-Hamiltonian Neural Network (`PHNN`) Passive Exciter Residual** (Linares, Doras & Hélie `arXiv:2605.12785` & *Physica D* 2026) | Replaces unconstrained `ExciterSsm16` with machine-precision passive `PHNN` (`d=8..16`); pushes deterministic harmonic MAE toward `< 0.20 dB` |

---

## 3. Detailed Specifications, Equations, Rust Plans & Pass Gates

---

### W6-1 (P0): Viscoelastic Fingerpad Termination Impedance & Vibrato-Roll Damping

#### 1. Verified Citations & Datasets
- **Mansour, H., Woodhouse, J., & Scavone, G. P. (2016).** *"Enhanced Wave-Based Modelling of Musical Strings. Part 2: Bowed Strings."* *Acta Acustica united with Acustica*, 102(6), 1082–1093. (Explicitly models finger-induced viscoelastic termination damping and its role in Helmholtz corner rounding and Schelleng playability limits.)
- **Desvages, C., & Bilbao, S. (2016).** *"Two-Polarisation Physical Model of Bowed Strings with Nonlinear Contact and Friction Forces, and Application to Gesture-Based Sound Synthesis."* *Applied Sciences*, 6(5), 135; and Desvages PhD Thesis (Univ. of Edinburgh, 2018).
- **Schoonderwaldt, E. (2009).** *"Mechanics and Acoustics of Violin Bowing."* PhD Thesis, KTH Royal Institute of Technology, Stockholm.
- **Mellody, M., & Wakefield, G. H. (2000).** *"The time-frequency characteristics of violin vibrato."* *JASA*, 107(1), 598–611.

#### 2. Clean-Room Mathematical Formulation
Replace the scalar loss `finger_db` at the nut/finger boundary of `delay_n` with a **Standard Linear Solid (SLS / Zener viscoelastic) fingerpad impedance** $Z_f(s)$ in parallel with the damped **afterlength string behind the finger** ($Z_{\text{after}}(s)$):

$$Z_f(s) = m_f s + R_0 + \frac{K_0}{s} + \frac{K_1 R_1}{R_1 + K_1/s} \quad\Longrightarrow\quad R_f(s) = \frac{Z_s - Z_f(s)}{Z_s + Z_f(s)}$$

where $Z_s = \sqrt{T \mu}$ is the string transverse wave impedance (`~0.19 N·s/m` for violin A4; `~0.58 N·s/m` for cello A3), $m_f \in [1.2, 3.5]\text{ g}$ is effective fingertip flesh mass, $K_0 \in [2.5, 12]\times 10^3\text{ N/m}$ is static pulp stiffness, and $(K_1, R_1)$ is the viscoelastic Maxwell relaxation branch ($\tau_f = R_1 / K_1 \approx 0.15\text{–}0.45\text{ ms}$).

**Vibrato-Roll Flesh Modulation:** During left-hand vibrato $\phi_{\text{vib}}(t)$, the player rolls between the firmer fingertip/nail-adjacent bone ($\theta > 0$) and the softer, wider palmar pad ($\theta < 0$):

$$R_0(t) = R_{0,\text{nom}} \cdot \big(1 - 0.35\,\theta_{\text{vib}}(t)\big) \cdot \big(0.6 + 0.8\,F_{\text{finger}}(t)\big), \qquad K_0(t) = K_{0,\text{nom}} \cdot \big(1 + 0.40\,\theta_{\text{vib}}(t)\big)$$

Applying the bilinear transform $s = \frac{2}{h}\frac{1 - z^{-1}}{1 + z^{-1}}$ (at 2× or 4× internal rate $f_s = 1/h$) yields a **strictly passive 2nd-order IIR reflection filter** $R_f(z) = \frac{b_0 + b_1 z^{-1} + b_2 z^{-2}}{1 + a_1 z^{-1} + a_2 z^{-2}}$ with $|R_f(e^{j\omega})| \le 1$ guaranteed whenever $m_f, R_0, K_0, K_1, R_1 > 0$. Open strings bypass $R_f(z)$ and use the hard ebony nut impedance ($R_{\text{nut}} \approx -0.996$).

**Behind-Finger Leak:** A fractional transmission $T_f(z) = 1 + R_f(z)$ injects damped high-frequency waves into a short 2-pole resonator approximating the stopped behind-finger segment $f_{\text{behind}} = f_{\text{open}} / (1 - L_{\text{play}}/L_{\text{open}})$, adding authentic left-hand woody micro-damping on high positions (`E5–E6`).

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Target file:** `src/bowed_string.rs` (new `struct FingerpadTermination` embedded in `BowedString`, zero heap allocs, 8 `f64` state/coeff fields).
- **Cost:** 1 biquad DF-II transposed step (`5 mul + 4 add`) + 1 coefficient update per control block (`64` samples) when `is_stopped == true`.
- **Invariants:** Assert $|R_f(z)| \le 1.0$ across $\omega \in [0, \pi]$ in unit tests; open strings (`semitone_above_open < 0.05`) smoothly crossfade to rigid nut reflection over `2.5 ms`.

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** Violin `CV24` increases from `1.28 dB` toward `1.80–2.35 dB` (closer to human `2.29 dB`), `violin_bach` active log-mel drops `>= 0.25 dB`, `odd/even` upper-partial variance improves `>= 15%`, zero pitch drift (`< 0.5 cents`), zero heap allocs.
- **REPAIR:** If `CV24` improves but high-position (`> A5`) sustain drops `> 3 dB`, tighten $K_0$ upper bound and reduce Maxwell damping $R_1$ by 30%.
- **KILL:** If `violin_bach` regresses `> 0.05 dB` or any note fails to reach Helmholtz motion within `45 ms`.

---

### W6-2 (P0): 3-Sub-Ribbon Finite-Width Bow-Hair Differential Slip & Normal-Force Tilt

#### 1. Verified Citations & Datasets
- **Pitteroff, R., & Woodhouse, J. (1998).** *"Mechanics of the contact area between a violin bow and a string. Part I: reflection and transmission behaviour"*, *Part II: simulating the bowed string*, *Part III: parameter dependence*. *Acustica / Acta Acustica*, 84, 543–562, 744–757, 929–946.
- **Lampis, A., Mayer, A., & Chatziioannou, V. (2024).** *"Assessing playability limits of bowed-string transients using experimental measurements."* *Acta Acustica*, 8, 2024; and *"Elasto-plastic friction modeling toward reconstructing measured bowed-string transients"*, *JASA*, 2024. (Robotic-arm Guettler transient measurements & inverse friction reconstruction on real cello strings.)
- **Guettler, K. (2002).** *"On the Creation of the Helmholtz Motion in Bowed Strings."* *Acta Acustica*, 88, 970–985.

#### 2. Clean-Room Mathematical Formulation
In `src/bowed_string.rs`, the current 5-tap `vb_ribbon`/`vn_ribbon` averages velocities *before* a single `ThermalElastoPlasticRosin` solve—suppressing **differential slip** (where the bridge-side hair edge slips while the nut-side sticks due to string slope rotation under the `~10 mm` hair ribbon).

Discretize the finite hair ribbon width $w_b \in [6, 11]\text{ mm}$ into **$M = 3$ coupled sub-ribbons** $m \in \{-1, 0, +1\}$ (bridge-side, center, nut-side) at spatial offsets $x_m = x_b + m \frac{w_b}{3}$ (sample offsets $\Delta d_m = m \frac{w_b f_s}{3 c_s}$):

1. **Tilt-Distributed Normal Force** (bow stick tilt $\tau \in [-1, +1]$, where $\tau = 0$ is flat hair, $\tau \to \pm 1$ tilts onto one edge / half-hair):
   $$F_{N,m} = F_N \cdot \frac{\max\big(0.05,\; w_{0,m} + 0.42\,\tau\,m\big)}{\sum_{j=-1}^{1} \max\big(0.05,\; w_{0,j} + 0.42\,\tau\,j\big)}, \qquad w_0 = [0.25, 0.50, 0.25]$$
2. **Per-Sub-Ribbon Waveguide Velocity & Local Hair Compliance:** Each sub-ribbon $m$ reads its own spatially offset incoming waves $v_{b,m}^+, v_{n,m}^+$ from the ribbon ring buffers (`vb_ribbon`, `vn_ribbon`) and includes individual hair-strand lateral compliance $K_{\text{hair}}$ + damping $R_{\text{hair}}$:
   $$v_{\text{rel},m} = \big(v_b + \dot{\xi}_m\big) - \big(v_{b,m}^+ + v_{n,m}^+ + \tfrac{F_{t,m}}{Z_c}\big), \qquad m_{\text{hair}}\ddot{\xi}_m + R_{\text{hair}}\dot{\xi}_m + K_{\text{hair}}\xi_m = -F_{t,m}$$
3. **Independent Elasto-Plastic Bristle + Shared 4-Mode Thermal Rosin Field:** Each sub-ribbon runs its own 1-state elasto-plastic bristle deflection $z_m$ (Dupont/Lampis 2024) coupled to a shared thermal rosin film $T_{\text{rosin}}(t)$ heated by total frictional power $P_{\text{fric}} = \sum_{m=-1}^{1} \max(0, F_{t,m} v_{\text{slip},m})$:
   $$\dot{z}_m = v_{\text{rel},m}\left(1 - \alpha(z_m, v_{\text{rel},m}) \frac{\sigma_0 |v_{\text{rel},m}|}{F_{\text{ss},m}(T, v_{\text{rel},m})} z_m\right), \qquad F_{t,m} = \sigma_0 z_m + \sigma_1 \dot{z}_m + \sigma_2 v_{\text{rel},m}$$
4. **Matched Wave Writeback:** Each sub-ribbon injects $\Delta v_m = \frac{F_{t,m}}{2 Z_s}$ at its corresponding spatial tap $m$ into the bridge-going and nut-going waveguides, naturally generating **corner rounding + micro-aperiodic differential slip** during sustained notes and smoother pre-Helmholtz catch during `atk60` transients!

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Target file:** `src/bowed_string.rs` — upgrade `ThermalElastoPlasticRosin` to hold `[f64; 3]` arrays for `z_bristle`, `xi_hair`, `v_hair`, while keeping the 4-mode thermal state `temp_modes: [f64; 4]` shared across the ribbon.
- **Add parameter:** `pub bow_tilt: f64` (`0.0..1.0`, modulated dynamically by `player_state.rs`: higher tilt on `pp`/soft attacks and rapid détaché, flatter hair on `ff`).
- **Cost:** 3× scalar bristle updates (`~45 FLOPs` per oversampled step), zero heap allocations, strictly stack-resident.

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** Violin `atk60` drops `4.21 → <= 2.50 dB`, `violin%` classifier score rises `40.6% → >= 62%`, `violin_bach` active log-mel drops `>= 0.40 dB`, and Schelleng/Guettler playable region (no raucous scratch on `pp`–`ff` sweep) passes 100% of test notes.
- **REPAIR:** If high-frequency rosin hiss (`> 8 kHz`) exceeds real violin by `> 2 dB`, increase hair-strand lateral damping $R_{\text{hair}}$ and widen $w_{0,0}$ center weight from `0.50` to `0.58`.
- **KILL:** If `atk60` worsens or cello G2/C2 onset latency increases `> 8 ms`.

---

### W6-3 (P0): Coupled 2-Axis Bridge-Foot Rocking vs. Compression ERA Admittance & Soundpost Asymmetry

#### 1. Verified Citations & Open Datasets
- **Giampiccolo, R., Mezza, A. I., Malvermi, R., Pezzoli, M., Bernardini, A., & Antonacci, F. (2026).** *"Eigensystem Realization of Violin Bridge Admittances."* Proc. 29th Int. Conf. on Digital Audio Effects (**DAFx26**), MIT, Cambridge, MA, Sept 1–4, 2026. (Derives compact, passive reduced-order state-space models directly from impact-hammer violin/viola/cello bridge admittance IRs.)
- **Gough, C. E. (2018).** *"The violin bridge-island input filter."* *JASA*, 143(1), 1–12; and **Gough, C. E. (2015).** *"A violin shell model: Vibrational modes and acoustics."* *JASA*, 137(3), 1210–1225.
- **Bissinger, G. (2008).** *"Structural acoustics of good and bad violins."* *JASA*, 124(3), 1764–1773; **Strad3D Project** (`http://strad3d.org/`, modal shapes & bridge admittances of Stradivari/Guarneri instruments).
- **Zhang, A., & Woodhouse, J. (2014).** *"Reliability of the input admittance of bowed-string instruments measured by the hammer method."* *JASA*, 136(6), 3371–3381 (Table II player-held cello `175.1 Hz, Q=13.4`).

#### 2. Clean-Room Mathematical Formulation
Currently, `bridge_scatter_2x2` in `src/bowed_string.rs` solves the 2×2 polarization scattering, *but* `ViolinBody` (`src/body.rs`) only runs a feed-forward 1D modal radiation bank. Real violin timbre (`2–3 kHz` Bridge Hill, `A0`/`B1-`/`B1+` coupling, and living `odd/even` partial variance) arises because the bridge is an **asymmetric mechanical transformer** pinned near the treble foot by the soundpost ($Y_{\text{treble}} \ll Y_{\text{bass}}$):

1. **2-Axis Bridge-Foot Force Transformation:** Let $\mathbf{F}_s = [F_y, F_z]^T$ be horizontal (bowing-plane) and vertical string forces at bridge top height $h_b$ (`~32 mm`) and foot spacing $2 d_b$ (`~41 mm`), with soundpost pivot offset $\epsilon_{\text{sp}} \in [0.15, 0.35]$:
   $$\begin{bmatrix} F_{\text{rock}} \\ F_{\text{comp}} \end{bmatrix} = \mathbf{T}_{\text{sp}} \begin{bmatrix} F_y \\ F_z \end{bmatrix}, \qquad \mathbf{T}_{\text{sp}} = \begin{bmatrix} \frac{h_b}{2 d_b} & \epsilon_{\text{sp}} \\ \epsilon_{\text{sp}} & 1 \end{bmatrix}$$
2. **ERA Reduced-Order 2×2 State-Space Admittance Loop (Giampiccolo et al. DAFx26):** Fit a compact $N_{\text{adm}} = 12$-mode (24-state) **strictly passive** modal state-space system $(\mathbf{A}_d, \mathbf{B}_d, \mathbf{C}_d, \mathbf{D}_d)$ via Hankel-SVD **Eigensystem Realization Algorithm (ERA)** to measured 2-axis violin/cello bridge admittances (covering `A0 ~ 275 Hz`, `CBR ~ 405 Hz`, `B1- ~ 465 Hz`, `B1+ ~ 535 Hz`, mid-body `750–1400 Hz`, and the **bridge-waist rocking resonance at `2.45–2.95 kHz`**):
   $$\mathbf{q}[n+1] = \mathbf{A}_d \mathbf{q}[n] + \mathbf{B}_d \mathbf{F}_s[n], \qquad \mathbf{v}_{\text{bridge}}[n] = \mathbf{C}_d \mathbf{q}[n] + \mathbf{D}_d \mathbf{F}_s[n]$$
   Because $\mathbf{A}_d$ is block-diagonal $2\times 2$ damped rotations (polar form $r_k e^{\pm j\theta_k}$), the instantaneous feedthrough $\mathbf{Y}_0 = \mathbf{D}_d$ and modal velocity history $\mathbf{v}_{\text{hist}}[n] = \mathbf{C}_d \mathbf{A}_d \mathbf{q}[n-1]$ plug **directly into the existing 6-FLOP `bridge_scatter_2x2(v_plus, v_hist, y0, zs)`**!
3. **Two-Way Passivity Guarantee:** Enforce $\mathbf{Y}_0 = \mathbf{Y}_0^T \succeq 0$ and per-mode residue reciprocity $\mathbf{c}_k = \mathbf{b}_k^T \ge 0$ in the ERA projection so $\text{Re}\{\mathbf{Y}(j\omega)\} \succeq 0\;\forall\omega$. The resulting **exact** bridge force vector $\mathbf{F}_s[n]$ then drives the full 96-mode `ViolinBody` radiation filter!

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Target files:** `src/bowed_string.rs` (new `struct BridgeAdmittanceEra12` with `[f64; 12]` polar states + `[f64; 2]` input/output residues per mode, total `< 1.5 KiB` stack memory), `src/body_modes.rs` (static `const` ERA tables for Stradivari-like violin, Guarneri-like violin, and player-held cello from Zhang & Woodhouse 2014).
- **Offline tool:** `tools/diff_fit/era_bridge_fit.py` (Hankel-matrix SVD ERA extractor -> passive residue projection -> Rust `const` table).
- **Cost:** `12` coupled 2×2 polar oscillators (`~120 FLOPs/sample`), zero heap allocations.

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** Combined with W6-1/W6-2, `violin_bach` active log-mel drops from `3.354 dB → <= 1.80 dB`, `2–3 kHz` Bridge Hill band error drops `>= 1.0 dB`, cello G2/F#3 wolf-note proximity exhibits authentic beating without runaway instability, and zero energy blowup on 60 s continuous `ff` bow sweeps.
- **REPAIR:** If a single mode causes excessive wolf-note pitch splitting on standard Bach notes, apply player-held damping floor ($Q_{\max} \le 28$ for violin `B1+`, $Q_{\max} \le 15$ for cello `175.1 Hz`).
- **KILL:** If `violin_bach` improves `< 0.20 dB` over the existing 1D bridge approximation or introduces `> 2 cents` tuning bias.

---

### W6-4 (P1): Coupled Bow-Stick Bending Modes (`60–250 Hz`) & Spiccato Hair-Tension Bounce

#### 1. Verified Citations
- **Gough, C. E. (2012).** *"Violin bow vibrations."* *JASA*, 131(5), 4152–4163. (Comprehensive FEA & modal analysis of pernambuco/carbon bow-stick in-plane bending modes near `60–75 Hz`, `~150 Hz`, `~250 Hz` and tensioned hair coupling.)
- **Askenfelt, A., & Guettler, K. (1997).** *"On the mechanics of the bouncing bow (spiccato/sautillé)"*; and **Guettler, K. & Askenfelt, A. (1998)** (*Acta Acustica* / KTH TMH-QPSR: *"The perfect spiccato"* — proving $2 f_{\text{bounce}}$ rotational hand-frog synchronization).
- **Woodhouse, J. (2014).** *"The acoustics of the violin: a review."* *Reports on Progress in Physics*, 77(11), 115901.

#### 2. Clean-Room Mathematical Formulation
Couple the bow-string normal force $F_N(t)$ to a **4-mode lumped bow-stick/hair resonator** (1 macro bouncing mode $f_0 \in [6, 15]\text{ Hz}$ + 3 Tourte-stick flexural bending modes $f_{1,2,3} = [72, 152, 248]\text{ Hz}$, $Q_{1,2,3} = [18, 22, 26]$):

1. **Modal Stick Displacement** $y_{\text{stick}}(t) = y_{\text{hand}}(t) + \sum_{k=0}^{3} \phi_k(x_{\text{bow}}) q_k(t)$, where $\phi_k(x_{\text{bow}})$ is the stick mode shape evaluated at the current bow-contact fraction $x_{\text{bow}} \in [0, 1]$ (frog $\to$ tip):
   $$\ddot{q}_k + 2\zeta_k \omega_k \dot{q}_k + \omega_k^2 q_k = \frac{\phi_k(x_{\text{bow}})}{m_k}\Big(F_{\text{hand},k}(t) - F_N(t)\Big)$$
2. **Unilateral Hunt–Crossley Hair-Ribbon Contact Law** (same unconditionally non-adhesive form proven in CHIMERAX's jawari/hammer contact):
   $$\delta(t) = \big[y_{\text{string},z}(t) - y_{\text{stick}}(t)\big]_+, \qquad F_N(t) = K_{\text{hair}}(x_{\text{bow}})\,\delta(t)^{3/2}\,\big[1 + \alpha_{\text{hair}}\,\dot{\delta}(t)\big]_+$$
   where $K_{\text{hair}}(x_{\text{bow}})$ is stiffer near the frog/tip and more compliant at the balance point ($x_{\text{bow}} \approx 0.35$, yielding natural spiccato bounce at `8–12 Hz`).
3. **Detached / Spiccato Excitation:** On detached strokes (`stroke_kind == 0`) or staccato/spiccato, the player model releases an initial downward approach velocity $\dot{y}_{\text{hand}}(0)$ + frog rotational impulse, allowing the `72–248 Hz` stick modes to ring into $F_N(t)$ during the first `35–80 ms` of bow-hair landing before damping into steady-state legato.

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Target files:** `src/bowed_string.rs` (new `struct BowStickModal4` with 4 damped 2nd-order SVF/polar oscillators, `32 FLOPs/sample`, zero heap allocs) and `src/player_state.rs` (supply bow-contact position $x_{\text{bow}}(t)$ and stroke landing impulse).
- **Safety Guard:** Clamp $F_N(t) \in [0.0, F_{N,\max}]$ and apply symplectic semi-implicit Euler at 2×/4× rate so Hunt–Crossley stiffness never destabilizes.

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** Detached/spiccato `atk60` drops `>= 0.45 dB` on Bach Violin detached 16th-note passages, natural `70–250 Hz` onset envelope modulation appears without audible double-bounce artifacts on legato notes, zero heap allocs.
- **REPAIR:** If legato bow changes exhibit unwanted bounce, increase hand-grip damping $\zeta_0$ during sustained contact (`contact_time > 50 ms`).
- **KILL:** If steady-state sustained notes regress `> 0.05 dB` or pitch stability degrades.

---

### W6-5 (P1): Coupled-Volume `DiffGFDN-16` + Differentiable 6-Wall Unitary SDN Hybrid Room

#### 1. Verified Citations & Open Code
- **Das, O., Dal Santo, G., Schlecht, S. J., Välimäki, V., & Cvetković, Z. (2025).** *"Differentiable Grouped Feedback Delay Networks for Learning Coupled Volume Acoustics."* **arXiv:2508.06686** (*IEEE TASLP* / WASPAA 2025). Code: `https://github.com/orchidas/DiffGFDN`.
- **Mezza, A. I., Giampiccolo, R., De Sena, E., & Bernardini, A. (2025).** *"Differentiable Scattering Delay Networks for Artificial Reverberation."* Proc. 28th Int. Conf. on Digital Audio Effects (**DAFx25**), Ancona, Italy, Sept 2025. Code: `https://github.com/ilic-mezza/differentiable-sdn`.
- **De Sena, E., Hacıhabiboğlu, H., Cvetković, Z., & Smith, J. O. III (2015).** *"Efficient Synthesis of Room Acoustics via Scattering Delay Networks."* *IEEE/ACM TASLP*, 23(9), 1478–1492 (CHIMERAX ref `M1`).

#### 2. Clean-Room Mathematical Formulation
Replace the static 10-tap `BOOTH_ER_TAPS` / 8-tap `ER_TAPS` and single-group Householder FDN in `src/reverb.rs` with a **2-stage physically coupled architecture**:

1. **Stage A — Differentiable 6-Wall Unitary SDN Early Core (Mezza et al. DAFx25):**
   Six virtual wall nodes $k \in \{1..6\}$ connected by $15$ bidirectional links ($30$ short delay lines corresponding to room dimensions $L_x, L_y, L_z$). Each wall receives $5$ incoming pressures $\mathbf{x}_k \in \mathbb{R}^5$ and scatters via a **frequency-dependent unitary/orthogonal reflection**:
   $$\mathbf{y}_k = \mathbf{H}_{\text{wall},k}(z)\,\mathbf{S}_k(\phi_k)\,\mathbf{x}_k + \mathbf{s}_{\text{src},k}, \qquad \mathbf{S}_k = \mathbf{Q}_k \left(\frac{2}{5}\mathbf{u}\mathbf{u}^T - \mathbf{I}_5\right)\mathbf{Q}_k^T, \quad \mathbf{S}_k^T\mathbf{S}_k = \mathbf{I}_5$$
   where $\mathbf{Q}_k$ is a learnable orthogonal Givens rotation (from DAFx25 `differentiable-sdn`) that breaks rectangular flutter echoes while preserving exact norm conservation!
2. **Stage B — 2-Group Coupled-Volume `DiffGFDN-16` Late Tail (Das et al. arXiv:2508.06686):**
   Partition the 16 coprime delay lines into **Group 1** (8 short lines `11–39 ms`: close studio wooden booth / local stage shell) and **Group 2** (8 long lines `43–109 ms`: concert hall / open-air field with `RT60` up to `4.44 s`), coupled via a **strictly orthogonal block aperture matrix** $\mathbf{A}(\theta)$:
   $$\mathbf{A}(\theta) = \begin{bmatrix} \cos\theta\,\mathbf{U}_1 & -\sin\theta\,\mathbf{U}_{12} \\ \sin\theta\,\mathbf{U}_{21} & \cos\theta\,\mathbf{U}_2 \end{bmatrix}, \qquad \mathbf{A}^T\mathbf{A} = \mathbf{I}_{16}$$
   where $\mathbf{U}_1, \mathbf{U}_2$ are $8\times 8$ Hadamard/Householder orthogonal matrices and $\theta \in [0, \pi/2]$ controls **aperture coupling** between the two volumes—creating genuine **double-slope Energy Decay Curves (EDC)**!
3. **Polarity-Controlled Stereo Readout (`lr_corr`):** Mix Group 2 outputs into $(L, R)$ with learnable/preset inter-channel correlation $\rho_{\text{LR}} \in [-0.65, +1.0]$ (using orthogonal even/odd delay-line parity signs) to reproduce both `lr_corr = 1.000` (mono archival), `lr_corr ≈ +0.35` (studio stereo), and **`lr_corr = -0.49`** (outdoor open-air Taps field)!

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Target file:** `src/reverb.rs` (`StageAmbience` upgraded with fixed `[DelayLine; 30]` SDN core for early reflections + 2-group `DiffGFDN-16` orthogonal aperture mixer, zero heap allocs in `process()`).
- **Offline tool:** `tools/diff_fit/diff_gfdn_sdn_fit.py` (fits $\theta$, wall absorption 1-pole cutoffs, and stereo readout signs to target Energy Decay Relief `EDR` + `lr_corr` of studio booth / concert hall / outdoor field).
- **Passivity:** Because $\mathbf{S}_k^T\mathbf{S}_k = \mathbf{I}_5$, $\mathbf{A}^T\mathbf{A} = \mathbf{I}_{16}$, and all per-line damping gains satisfy $0 < g_i(\omega) < 1$, the combined system is unconditionally BIBO-stable.

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** `violin_bach` drops `>= 0.25 dB` (studio close-mic coherence), `trumpet_taps` outdoor `RT60` matches `4.44 ± 0.30 s` with `lr_corr` within `[-0.55, -0.40]`, mono demos preserve `lr_corr = 1.000`, zero metallic ringing on impulse test, zero heap allocs.
- **REPAIR:** If close-mic studio sounds overly boxy (`200–400 Hz`), rotate SDN Givens angles $\phi_k$ and increase floor/ceiling absorption in $\mathbf{H}_{\text{wall},k}(z)$.
- **KILL:** If CPU cost exceeds `1.6×` current `StageAmbience` or any demo regresses `> 0.05 dB`.

---

### W6-6 (P1): Near-Field Spherical Hankel Multipole Instrument-to-Mic Transfer (`30–60 cm`)

#### 1. Verified Citations & Open Datasets
- **Shabtai, N. R., Behler, G., Vorländer, M., & Weinzierl, S. (2017).** *"Generation and analysis of an acoustic radiation pattern database for forty-one musical instruments."* *JASA*, 141(2), 1246–1256. **Open Dataset:** TU Berlin **DepositOnce** 32-channel spherical array directivity database (SOFA / OpenDAFF format, includes modern & historical violins and cellos).
- **Pollow, M., Behler, G., & Masiero, B. (2012/2015).** *"Measuring Directivities of Natural Sound Sources with a Spherical Microphone Array"* & Pollow PhD Thesis (RWTH Aachen, 2015: *"Directivity Patterns for Room Acoustical Measurements and Simulations"*).
- **Weinreich, G. (1997).** *"Directional tone color."* *JASA*, 101(4), 2338–2346.

#### 2. Clean-Room Mathematical Formulation
At close studio mic distances ($r \in [0.30, 0.60]\text{ m}$), the acoustic wavenumber-distance product $k r = \frac{2\pi f r}{c}$ is $\mathcal{O}(1)$ across the violin's primary body resonances (`A0 = 275 Hz` $\Rightarrow kr \approx 2.25$ at `45 cm`; cello `A0 = 98 Hz` $\Rightarrow kr \approx 0.80$). A far-field radiation model misses the **near-field evanescent boost** of dipole ($n=1$, bridge rocking / `B1-`) and quadrupole ($n=2$, `B1+` / plate flex) modes relative to the monopole ($n=0$, `A0` $f$-hole breathing)!

From the exact spherical Hankel function $h_n^{(2)}(kr)$ radial transfer (normalized to far-field $r^{-1} e^{-jkr}$):

$$H_0(s, r) = 1, \qquad H_1(s, r) = 1 + \frac{c}{r s}, \qquad H_2(s, r) = 1 + \frac{3c}{r s} + \frac{3 c^2}{r^2 s^2}$$

To keep the filter strictly causal, finite-DC, and physically regularized by the finite instrument radius $a_{\text{body}}$ (`~0.11 m` violin, `~0.24 m` cello, preventing unphysical $s \to 0$ pole blowup below the body's acoustic cutoff $\omega_a = c / (2\pi a_{\text{body}})$), apply the **regularized near-field radial shelving filters**:

$$\tilde{H}_1(s, r) = \frac{s + c/r}{s + c/r_{\max}}, \qquad \tilde{H}_2(s, r) = \frac{s^2 + \frac{3c}{r} s + \frac{3c^2}{r^2}}{s^2 + \frac{3c}{r_{\max}} s + \frac{3c^2}{r_{\max}^2}}$$

Project each `ViolinBody` mode $m$ onto its multipole order ($n=0$ monopole `rad_w`, $n=1$ dipole `rad_x/y/z`, $n=2$ quadrupole `rad_q`) fitted directly from the TU Berlin **DepositOnce** violin/cello SOFA dataset, sum into **3 shared multipole buses** $(y_0, y_1, y_2)$, and pass only those 3 buses through $(\tilde{H}_0, \tilde{H}_1, \tilde{H}_2)$ before the cardioid mic capsule projection!

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Target files:** `src/body.rs` (accumulate 3 scalar sums `out_mono`, `out_dip`, `out_quad` inside the existing mode loop—zero extra mode states!), `src/body_radiation.rs` (new `struct NearFieldHankelBus`: 1 first-order shelf for dipole + 1 biquad for quadrupole, updated smoothly with `source_distance`).
- **Offline tool:** `tools/diff_fit/depositonce_sh_extract.py` (extracts $n=0,1,2$ spherical harmonic power ratios per frequency band from TU Berlin DepositOnce SOFA files).
- **Cost:** `10 FLOPs/sample` total (only 2 filters on the summed dipole/quadrupole buses!), zero heap allocations.

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** `violin_bach` close-mic (`r = 0.45 m`) `A0/B1-/B1+` spectral balance (`250–650 Hz`) error drops `>= 0.8 dB`, `violin%` rises `>= 8%`, distance sweep `0.3 m → 3.0 m` smoothly transitions from intimate close-mic dipole warmth to far-field monopole/hall balance with zero phase/DC clicks.
- **REPAIR:** If `r < 0.35 m` over-boosts `250–400 Hz` mud, lower $r_{\max}$ regularization radius from `1.2 m` to `0.8 m`.
- **KILL:** If far-field (`r >= 2.0 m`) demos deviate `> 0.03 dB` from baseline.

---

### W6-7 (P1): Offline Inverse Identification via Differentiable SAV Modal/Waveguide Strings (`jaxdiffmodal`)

#### 1. Verified Citations & Open Code
- **Zheleznov, V., Bilbao, S., Wright, A., & King, S. (2026).** *"Stable Differentiable Modal Synthesis for Learning Nonlinear Dynamics."* *Journal of the Audio Engineering Society (JAES)*, 2026 (arXiv Jan 2026). Open-source JAX framework: `https://github.com/rodrigodzf/jaxdiffmodal`.
- **Russo, R., Ducceschi, M., & Bilbao, S. (2023/2024).** *"Efficient simulation of the bowed string in modal form."* Proc. **DAFx** (non-iterative modal stick-slip integration).
- **Willemsen, S., Bilbao, S., Ducceschi, M., & Serafin, S. (2022).** *"The Dynamic Grid: Time-Varying Parameters for Musical Instrument Simulations Based on FDTD Schemes."* *JAES*, 70(11).

#### 2. Clean-Room Mathematical Formulation
For high-amplitude bowed and plucked strings (e.g., `ff` cello C2/G2, Bartók pizzicato, and violin `E5` fortissimo pitch glide), geometric stretching introduces Kirchhoff–Carrier tension modulation with nonlinear potential energy $V_{\text{nl}}(\mathbf{q}) = \frac{E A}{8 L} \left(\sum_k \gamma_k q_k^2\right)^2$. Standard explicit solvers blow up; implicit solvers are too slow for differentiable backpropagation.

Using the **Scalar Auxiliary Variable (SAV)** method (Zheleznov et al. 2026), define a single scalar auxiliary variable:

$$r(t) = \sqrt{2 V_{\text{nl}}(\mathbf{q}(t)) + C_0}, \qquad \mathbf{g}(\mathbf{q}) = \frac{\nabla V_{\text{nl}}(\mathbf{q})}{\sqrt{2 V_{\text{nl}}(\mathbf{q}) + C_0}}$$

The discrete-time coupled modal equations become **linearly implicit (non-iterative) and unconditionally energy-stable**:

$$\delta_{t\cdot}\mathbf{q}^n = \mathbf{v}^{n+\frac{1}{2}}, \qquad \delta_{t\cdot}\mathbf{v}^n = -\mathbf{\Omega}^2 \mu_{t\cdot}\mathbf{q}^n - 2\mathbf{\Sigma}\mathbf{v}^{n+\frac{1}{2}} - \mathbf{g}(\mathbf{q}^n)\,\mu_{t\cdot} r^n + \mathbf{f}_{\text{ext}}^n$$
$$r^{n+1} - r^n = \mathbf{g}(\mathbf{q}^n)^T (\mathbf{q}^{n+1} - \mathbf{q}^n)$$

Substituting $r^{n+1}$ yields a rank-1 Sherman–Morrison update (closed-form, **zero Newton iterations**, exact energy conservation $E^{n+1} \le E^n$)!

**Two-Stage Role in `xirtus/pms`:**
1. **Offline Differentiable Fitter (`tools/diff_fit/sav_violin_fitter.py`):** Mirror `src/bowed_string.rs` physics in JAX using `jaxdiffmodal`'s SAV integrator; backpropagate Multi-Resolution STFT + Harmonic-Envelope loss directly from real recordings (**Bach Violin Dataset**, **URMP**, **University of Iowa** cello/violin) to jointly identify exact physical parameters ($B$ inharmonicity, frequency-dependent loss $\sigma_0, \sigma_1$, fingerpad SLS params of W6-1, rosin thermal time constants, and tension-modulation gain).
2. **Optional Real-Time SAV Tension-Modulation Kernel (`src/bowed_string.rs`):** A 1-scalar SAV auxiliary state `r_sav: f64` modulating waveguide delay length $\Delta D_{\text{nl}}[n] \propto r_{\text{sav}}[n] \cdot g(\text{rms})$ for authentic `ff` cello/violin pitch-attack glide with guaranteed stability!

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Offline tool:** `tools/diff_fit/sav_violin_fitter.py` (exports verified physical constants to `src/voicing_tables.rs` / `src/bowed_string.rs`).
- **Runtime (optional SAV pitch-tension mod):** `src/bowed_string.rs` — 1 `f64` SAV scalar + 1 RMS accumulator (`8 FLOPs/sample`, zero heap allocs).

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** Offline SAV-fitted physical parameter table lowers unseen Iowa/URMP solo violin & cello active log-mel by `>= 0.35 dB` *without* adding any post-EQ or black-box neural weights, and `ff` cello C2/G2 pitch-glide error drops `>= 40%`.
- **REPAIR:** If JAX gradients vanish across long bow strokes (`> 1.5 s`), use truncated BPTT (`200 ms` overlapping windows) + cosine learning-rate decay.
- **KILL:** If fitted parameters violate physical bounds (e.g., negative damping, non-physical tension/stiffness outside `±30%` of measured string specs).

---

### W6-8 (P2): Discrete-Gradient Port-Hamiltonian Neural Network (`PHNN`) Passive Exciter Residual

#### 1. Verified Citations
- **Linares, M., Doras, G., & Hélie, T. (2026).** *"Identifying the nonlinear string dynamics with port-Hamiltonian neural networks."* **arXiv:2605.12785** (May 2026, IRCAM / Sorbonne Université).
- **Linares, M., Doras, G., & Hélie, T. (2026).** *"Controlled oscillation modeling using port-Hamiltonian neural networks."* *Physica D: Nonlinear Phenomena*, 2026. (Power-preserving discrete-gradient time stepping for self-sustained limit-cycle oscillators.)

#### 2. Clean-Room Mathematical Formulation
`src/exciter_ssm.rs` currently applies a learned 16-state residual SSM (`ExciterSsm16`) to capture subtle bow-rosin/bridge micro-nonlinearities beyond analytic equations, *but* unconstrained SSMs can violate passivity on extreme velocities or unseen MIDI gestures.

Replace `ExciterSsm16` with a **tiny $d=8$ or $d=12$ Port-Hamiltonian Neural Network (`PHNN`)** governed by:

$$\dot{\mathbf{x}} = \big(\mathbf{J}_\theta - \mathbf{R}_\theta(\mathbf{x})\big)\nabla H_\theta(\mathbf{x}) + \mathbf{G}_\theta \mathbf{u}(t), \qquad \mathbf{y}(t) = \mathbf{G}_\theta^T \nabla H_\theta(\mathbf{x})$$

where:
- **Skew-symmetric interconnection:** $\mathbf{J}_\theta = \mathbf{W}_J - \mathbf{W}_J^T$ (purely energy-conserving power routing between internal modes).
- **Positive semi-definite dissipation:** $\mathbf{R}_\theta(\mathbf{x}) = \mathbf{L}_R(\mathbf{x})\mathbf{L}_R(\mathbf{x})^T \succeq 0$ (strictly dissipative!).
- **Convex Quadratic + Softplus Hamiltonian:** $H_\theta(\mathbf{x}) = \frac{1}{2}\mathbf{x}^T \mathbf{Q}_\theta \mathbf{x} + \sum_{j=1}^{M} w_j \ln\big(1 + e^{\mathbf{a}_j^T \mathbf{x}}\big)$ with $\mathbf{Q}_\theta = \mathbf{L}_Q \mathbf{L}_Q^T + \epsilon \mathbf{I} \succ 0$ and $w_j > 0$.
- **Exact Power-Preserving Discrete Gradient (Gonzalez / Linares 2026):**
  $$\mathbf{x}^{n+1} - \mathbf{x}^n = h\Big(\big(\mathbf{J}_\theta - \mathbf{R}_\theta(\bar{\mathbf{x}})\big)\bar{\nabla} H_\theta(\mathbf{x}^{n+1}, \mathbf{x}^n) + \mathbf{G}_\theta \mathbf{u}^{n+\frac{1}{2}}\Big)$$
  where the discrete gradient satisfies $\bar{\nabla} H_\theta(\mathbf{x}^{n+1}, \mathbf{x}^n)^T (\mathbf{x}^{n+1} - \mathbf{x}^n) \equiv H_\theta(\mathbf{x}^{n+1}) - H_\theta(\mathbf{x}^n)$ identically! Thus, for zero external input $\mathbf{u} = \mathbf{0}$, $\Delta H = -h\,\bar{\nabla} H^T \mathbf{R}_\theta \bar{\nabla} H \le 0$ is **mathematically guaranteed to machine precision**!

#### 3. Zero-Alloc Pure-Rust Implementation Plan
- **Target file:** `src/exciter_ssm.rs` (new `pub struct ExciterPhnn8` with fixed `[[f64; 8]; 8]` `j_mat`, `r_chol`, `q_mat` and `[f64; 8]` state vector; 2 fixed-point / Newton steps on the discrete gradient, `< 350 FLOPs/sample`, zero heap allocations).
- **Training pipeline:** `tools/diff_fit/train_violin_phnn.py` trained on the residual between `(W6-1 + W6-2 + W6-3)` physical violin output and real solo violin stems (Bach Violin + URMP + Lampis 2024 robotic-bow transients).

#### 4. Strict KEEP / REPAIR / KILL Pass Gates
- **KEEP:** Strict zero-input passivity verified ($H(\mathbf{x}^{n+1}) \le H(\mathbf{x}^n) + 10^{-14}$ across $10^6$ random states), deterministic harmonic MAE drops toward `< 0.25 dB` (and `violin_bach` active log-mel drops `< 1.40 dB` combined with W6-1..W6-6), zero NaN/drift on 10-minute stress test, zero heap allocs.
- **REPAIR:** If 2-step fixed-point iteration leaves discrete-gradient residual `> 1e-7`, switch to a closed-form quadratic-plus-SAV Hamiltonian (zero iterations, exact passivity).
- **KILL:** If `PHNN` fails to beat `ExciterSsm16` by `>= 0.15 dB` on held-out unseen violin recordings or fails real-time CPU budget (`> 8%` of 1 core at 48 kHz).

---

## 4. Recommended Wave 6 Execution Order & Cumulative Trajectory

1. **Wave 6A (Core Bowed-String Physics — Highest Leverage on `violin_bach` `3.354 dB`):** Execute **W6-1** (Viscoelastic Fingerpad) + **W6-2** (3-Sub-Ribbon Differential Slip) + **W6-3** (2-Axis Bridge ERA Admittance) first. These three directly attack the exact measured deficits (`CV24 = 1.28 vs 2.29 dB`, `atk60 = 4.21 dB`, `violin% = 40.6%`, `odd/even` variance) and are projected to drop `violin_bach` from **`3.354 dB → ~1.55–1.85 dB`** purely from first-principles mechanics.
2. **Wave 6B (Gesture & Acoustic Space):** Execute **W6-4** (Bow-Stick Bending/Spiccato) + **W6-5** (`DiffGFDN-16` + Differentiable 6-Wall SDN) + **W6-6** (Near-Field Spherical Hankel Close-Mic Transfer) to lock in studio U87 intimacy, outdoor `lr_corr = -0.49`, and detached-stroke realism (**`violin_bach → ~1.15–1.40 dB`**).
3. **Wave 6C (Differentiable Inverse Physics & Passive Residual):** Run **W6-7** (`jaxdiffmodal` SAV parameter ID) + **W6-8** (`PHNN` passive residual) to converge deterministic harmonic MAE toward **`< 0.20 dB`** (at the stochastic human-performance floor!).
