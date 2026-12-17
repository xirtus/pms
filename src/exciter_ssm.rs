//! Pure-Rust, zero-sample, real-time-safe **Causal Physics-Informed Diagonal
//! State-Space Micro-Residual (`ExciterSSM-16`)** (Moonshot 3).
//!
//! Injects a strictly energy-passive, bounded nonlinear excitation residual
//! `delta_u_exc[n]` directly inside a white-box physical excitation port
//! (brass lip, woodwind reed, or bowed-string rosin contact) while keeping
//! 100% of the linear acoustic resonator, tone-hole lattice, body modes, and
//! room acoustics pure white-box DSP.
//!
//! # Architecture (`H = 16` default -> 16 complex diagonal poles = 32 real states per block)
//! - Input conditioning vector `x: [f64; 8]` =
//!   `[u_phys, p_bore, dp_mouth, f0_norm, env, d_env, age_sat, bright_ctrl]`.
//! - Linear input projection `8 -> H`.
//! - **2 stacked diagonal complex SSM + FiLM-gated GLU blocks**:
//!   - Continuous-time poles `s_k = -max(softplus(alpha_k), SIGMA_MIN) + i * omega_k`
//!     discretized via **exact Zero-Order Hold (ZOH)** in [`ExciterSsm::new`] so
//!     the filter is sample-rate invariant (`44.1 / 48 / 96 kHz`) and strictly
//!     stable (`|Lambda_k| < 1` guaranteed).
//!   - Channel-mixing FiLM-gated GLU with residual connection:
//!     `u_next = u + res_scale * (tanh(W_val y + b_val + beta_film x) * sigmoid(W_gate y + b_gate + gamma_film x))`.
//! - **FiLM-gated GLU readout** (`H -> H -> 1`) producing `delta_u_raw[n]`.
//! - **Strict Energy-Passivity & Extrapolation Guardrail**:
//!   ```text
//!   delta_u_exc[n] = alpha_max * tanh(delta_u_raw[n] / (alpha_max * E_phys[n] + eps)) * E_phys[n]
//!   ```
//!   with `alpha_max <= 0.25`. Whenever physical energy `E_phys -> 0` (silence,
//!   release, stopped playing, or extreme wear), `delta_u_exc -> 0` strictly.
//!   The residual can never self-oscillate or overpower physical controls.
//!
//! # Real-Time Guarantees
//! - Zero external crate dependencies.
//! - Zero heap allocations in `new()`, `tick()`, `tick_with_energy()`, `reset()`,
//!   and `set_sample_rate()`.
//! - Stack-allocated fixed-size arrays (`#[derive(Clone)]`).
//! - `core::mem::size_of::<ExciterSsmWeights<16>>() == 11_340` bytes (`< 30 KB`).

use core::f64::consts::PI;

/// Conditioning input dimension:
/// `[u_phys, p_bore, dp_mouth, f0_norm, env, d_env, age_sat, bright_ctrl]`.
pub const IN_DIM: usize = 8;

/// Default number of complex diagonal poles per SSM block (`32` real states/block).
pub const DEFAULT_STATES: usize = 16;

/// Hard upper bound on relative residual gain (`alpha_max <= 0.25`).
pub const MAX_ALPHA_MAX: f64 = 0.25;

/// Minimum continuous-time damping rate (rad/s) guaranteeing strict discrete
/// stability `|Lambda_k| = exp(-sigma_k / fs) < 1.0` in `f64` up to 192+ kHz.
pub const SIGMA_MIN: f64 = 1.0e-2;

/// Minimum guardrail denominator epsilon.
pub const EPS_MIN: f64 = 1.0e-12;

/// Type alias for the default 16-state (32 real states/block) micro-residual.
pub type ExciterSsm16 = ExciterSsm<DEFAULT_STATES>;

/// Type alias for the default 16-state weight container (`11,340` bytes `< 30 KB`).
pub type ExciterSsmWeights16 = ExciterSsmWeights<DEFAULT_STATES>;

/// Numerically stable softplus: `ln(1 + exp(x))`.
#[inline]
pub fn softplus(x: f64) -> f64 {
    if !x.is_finite() {
        return if x.is_sign_positive() { 1.0e6 } else { 0.0 };
    }
    if x > 20.0 {
        x
    } else if x < -40.0 {
        0.0
    } else {
        (1.0 + x.exp()).ln()
    }
}

/// Numerically stable logistic sigmoid `1 / (1 + exp(-x))` returning values in `[0, 1]`.
#[inline]
pub fn sigmoid(x: f64) -> f64 {
    if !x.is_finite() {
        return if x.is_sign_positive() { 1.0 } else { 0.0 };
    }
    if x >= 0.0 {
        let e = (-x).exp();
        1.0 / (1.0 + e)
    } else {
        let e = x.exp();
        e / (1.0 + e)
    }
}

/// Weights for one diagonal complex SSM + FiLM-gated GLU block (`H` complex poles).
#[derive(Clone, Debug, PartialEq)]
pub struct SsmBlockWeights<const H: usize = DEFAULT_STATES> {
    /// Unconstrained continuous-time damping parameter `alpha_k` (`rad/s`);
    /// effective damping is `sigma_k = max(softplus(alpha_k), SIGMA_MIN)`.
    pub alpha: [f32; H],
    /// Continuous-time angular pole frequency `omega_k` (`rad/s`).
    pub omega: [f32; H],
    /// Continuous-time complex input gain `B_k` (real part).
    pub b_re: [f32; H],
    /// Continuous-time complex input gain `B_k` (imaginary part).
    pub b_im: [f32; H],
    /// Complex output readout gain `C_k` (real part).
    pub c_re: [f32; H],
    /// Complex output readout gain `C_k` (imaginary part).
    pub c_im: [f32; H],
    /// Direct feedthrough skip gain `D_k`.
    pub d_skip: [f32; H],
    /// GLU value projection `W_val` (`H x H`).
    pub glu_w_val: [[f32; H]; H],
    /// GLU value bias `b_val` (`H`).
    pub glu_b_val: [f32; H],
    /// GLU gate projection `W_gate` (`H x H`).
    pub glu_w_gate: [[f32; H]; H],
    /// GLU gate bias `b_gate` (`H`).
    pub glu_b_gate: [f32; H],
    /// FiLM gate conditioning matrix `gamma_film` (`H x 8`).
    pub film_gamma: [[f32; IN_DIM]; H],
    /// FiLM value conditioning matrix `beta_film` (`H x 8`).
    pub film_beta: [[f32; IN_DIM]; H],
    /// Per-channel residual scaling `res_scale` (`H`).
    pub res_scale: [f32; H],
}

impl<const H: usize> SsmBlockWeights<H> {
    /// Number of `f32` scalar parameters in one block.
    pub const NUM_PARAMS: usize = 7 * H + 2 * H * H + 3 * H + 2 * H * IN_DIM;

    /// Zero-output identity block with safe passive pole damping.
    pub const fn identity_zero() -> Self {
        Self {
            alpha: [100.0; H],
            omega: [0.0; H],
            b_re: [0.0; H],
            b_im: [0.0; H],
            c_re: [0.0; H],
            c_im: [0.0; H],
            d_skip: [0.0; H],
            glu_w_val: [[0.0; H]; H],
            glu_b_val: [0.0; H],
            glu_w_gate: [[0.0; H]; H],
            glu_b_gate: [0.0; H],
            film_gamma: [[0.0; IN_DIM]; H],
            film_beta: [[0.0; IN_DIM]; H],
            res_scale: [0.0; H],
        }
    }

    fn push_flat(&self, out: &mut Vec<f32>) {
        out.extend_from_slice(&self.alpha);
        out.extend_from_slice(&self.omega);
        out.extend_from_slice(&self.b_re);
        out.extend_from_slice(&self.b_im);
        out.extend_from_slice(&self.c_re);
        out.extend_from_slice(&self.c_im);
        out.extend_from_slice(&self.d_skip);
        for row in &self.glu_w_val {
            out.extend_from_slice(row);
        }
        out.extend_from_slice(&self.glu_b_val);
        for row in &self.glu_w_gate {
            out.extend_from_slice(row);
        }
        out.extend_from_slice(&self.glu_b_gate);
        for row in &self.film_gamma {
            out.extend_from_slice(row);
        }
        for row in &self.film_beta {
            out.extend_from_slice(row);
        }
        out.extend_from_slice(&self.res_scale);
    }

    fn read_flat(slice: &[f32], cursor: &mut usize) -> Self {
        let mut s = Self::identity_zero();
        take_arr(&mut s.alpha, slice, cursor);
        take_arr(&mut s.omega, slice, cursor);
        take_arr(&mut s.b_re, slice, cursor);
        take_arr(&mut s.b_im, slice, cursor);
        take_arr(&mut s.c_re, slice, cursor);
        take_arr(&mut s.c_im, slice, cursor);
        take_arr(&mut s.d_skip, slice, cursor);
        for row in &mut s.glu_w_val {
            take_arr(row, slice, cursor);
        }
        take_arr(&mut s.glu_b_val, slice, cursor);
        for row in &mut s.glu_w_gate {
            take_arr(row, slice, cursor);
        }
        take_arr(&mut s.glu_b_gate, slice, cursor);
        for row in &mut s.film_gamma {
            take_arr(row, slice, cursor);
        }
        for row in &mut s.film_beta {
            take_arr(row, slice, cursor);
        }
        take_arr(&mut s.res_scale, slice, cursor);
        s
    }
}

/// Weights for the final FiLM-gated GLU scalar readout (`H -> H -> 1`).
#[derive(Clone, Debug, PartialEq)]
pub struct ReadoutWeights<const H: usize = DEFAULT_STATES> {
    /// Value projection `W1` (`H x H`).
    pub w1: [[f32; H]; H],
    /// Value bias `b1` (`H`).
    pub b1: [f32; H],
    /// Gate projection `W2` (`H x H`).
    pub w2: [[f32; H]; H],
    /// Gate bias `b2` (`H`).
    pub b2: [f32; H],
    /// FiLM gate conditioning matrix `gamma_film` (`H x 8`).
    pub film_gamma: [[f32; IN_DIM]; H],
    /// FiLM value conditioning matrix `beta_film` (`H x 8`).
    pub film_beta: [[f32; IN_DIM]; H],
    /// Output projection over gated units (`H`).
    pub out_w: [f32; H],
    /// Linear skip readout over block-2 features (`H`).
    pub skip_w: [f32; H],
    /// Scalar readout bias.
    pub out_b: f32,
}

impl<const H: usize> ReadoutWeights<H> {
    /// Number of `f32` scalar parameters in the readout head.
    pub const NUM_PARAMS: usize = 2 * H * H + 4 * H + 2 * H * IN_DIM + 1;

    /// Zero-output readout head.
    pub const fn identity_zero() -> Self {
        Self {
            w1: [[0.0; H]; H],
            b1: [0.0; H],
            w2: [[0.0; H]; H],
            b2: [0.0; H],
            film_gamma: [[0.0; IN_DIM]; H],
            film_beta: [[0.0; IN_DIM]; H],
            out_w: [0.0; H],
            skip_w: [0.0; H],
            out_b: 0.0,
        }
    }

    fn push_flat(&self, out: &mut Vec<f32>) {
        for row in &self.w1 {
            out.extend_from_slice(row);
        }
        out.extend_from_slice(&self.b1);
        for row in &self.w2 {
            out.extend_from_slice(row);
        }
        out.extend_from_slice(&self.b2);
        for row in &self.film_gamma {
            out.extend_from_slice(row);
        }
        for row in &self.film_beta {
            out.extend_from_slice(row);
        }
        out.extend_from_slice(&self.out_w);
        out.extend_from_slice(&self.skip_w);
        out.push(self.out_b);
    }

    fn read_flat(slice: &[f32], cursor: &mut usize) -> Self {
        let mut s = Self::identity_zero();
        for row in &mut s.w1 {
            take_arr(row, slice, cursor);
        }
        take_arr(&mut s.b1, slice, cursor);
        for row in &mut s.w2 {
            take_arr(row, slice, cursor);
        }
        take_arr(&mut s.b2, slice, cursor);
        for row in &mut s.film_gamma {
            take_arr(row, slice, cursor);
        }
        for row in &mut s.film_beta {
            take_arr(row, slice, cursor);
        }
        take_arr(&mut s.out_w, slice, cursor);
        take_arr(&mut s.skip_w, slice, cursor);
        s.out_b = slice[*cursor];
        *cursor += 1;
        s
    }
}

/// Complete parameter set for [`ExciterSsm<H>`].
///
/// For `H = 16`, this struct holds `2,835` `f32` values (`11,340` bytes,
/// strictly `< 30 KB` with zero heap allocations).
#[derive(Clone, Debug, PartialEq)]
pub struct ExciterSsmWeights<const H: usize = DEFAULT_STATES> {
    /// Input projection matrix `W_in` (`H x 8`).
    pub in_w: [[f32; IN_DIM]; H],
    /// Input projection bias `b_in` (`H`).
    pub in_b: [f32; H],
    /// First stacked diagonal complex SSM + FiLM-GLU block.
    pub block1: SsmBlockWeights<H>,
    /// Second stacked diagonal complex SSM + FiLM-GLU block.
    pub block2: SsmBlockWeights<H>,
    /// Final FiLM-gated GLU scalar readout head.
    pub readout: ReadoutWeights<H>,
    /// Relative residual energy cap `alpha_max` (clamped to `[0.0, 0.25]`).
    pub alpha_max: f32,
    /// Guardrail denominator floor `eps` (clamped to `>= 1e-12`).
    pub eps: f32,
}

impl<const H: usize> ExciterSsmWeights<H> {
    /// Exact number of `f32` parameters in `ExciterSsmWeights<H>`.
    pub const NUM_PARAMS: usize =
        H * IN_DIM + H + 2 * SsmBlockWeights::<H>::NUM_PARAMS + ReadoutWeights::<H>::NUM_PARAMS + 2;

    /// Exact pure-physics bypass weights producing identical `0.0` residual
    /// for all inputs and all energies.
    pub const fn identity_zero() -> Self {
        Self {
            in_w: [[0.0; IN_DIM]; H],
            in_b: [0.0; H],
            block1: SsmBlockWeights::identity_zero(),
            block2: SsmBlockWeights::identity_zero(),
            readout: ReadoutWeights::identity_zero(),
            alpha_max: 0.22,
            eps: 1.0e-6,
        }
    }

    /// Serialize all weights in canonical flat `f32` order matching Python export.
    pub fn to_flat_f32(&self) -> Vec<f32> {
        let mut out = Vec::with_capacity(Self::NUM_PARAMS);
        for row in &self.in_w {
            out.extend_from_slice(row);
        }
        out.extend_from_slice(&self.in_b);
        self.block1.push_flat(&mut out);
        self.block2.push_flat(&mut out);
        self.readout.push_flat(&mut out);
        out.push(self.alpha_max);
        out.push(self.eps);
        out
    }

    /// Deserialize weights from a canonical flat `f32` slice.
    pub fn from_flat_f32(slice: &[f32]) -> Result<Self, &'static str> {
        if slice.len() != Self::NUM_PARAMS {
            return Err("ExciterSsmWeights::from_flat_f32: length mismatch");
        }
        let mut cursor = 0usize;
        let mut in_w = [[0.0f32; IN_DIM]; H];
        for row in &mut in_w {
            take_arr(row, slice, &mut cursor);
        }
        let mut in_b = [0.0f32; H];
        take_arr(&mut in_b, slice, &mut cursor);
        let block1 = SsmBlockWeights::read_flat(slice, &mut cursor);
        let block2 = SsmBlockWeights::read_flat(slice, &mut cursor);
        let readout = ReadoutWeights::read_flat(slice, &mut cursor);
        let alpha_max = slice[cursor];
        cursor += 1;
        let eps = slice[cursor];
        Ok(Self {
            in_w,
            in_b,
            block1,
            block2,
            readout,
            alpha_max,
            eps,
        })
    }

    /// Format these weights as a standalone compilable Rust `pub const` definition.
    pub fn rust_const_export(&self, const_name: &str) -> String {
        let mut s = String::with_capacity(Self::NUM_PARAMS * 14);
        s.push_str(&format!(
            "pub const {const_name}: ExciterSsmWeights<{H}> = ExciterSsmWeights {{\n"
        ));
        push_mat_2d(&mut s, "    in_w", &self.in_w);
        push_arr_1d(&mut s, "    in_b", &self.in_b);
        push_block(&mut s, "block1", &self.block1);
        push_block(&mut s, "block2", &self.block2);
        push_readout(&mut s, &self.readout);
        s.push_str(&format!("    alpha_max: {},\n", fmt_f32(self.alpha_max)));
        s.push_str(&format!("    eps: {},\n", fmt_f32(self.eps)));
        s.push_str("};\n");
        s
    }
}

impl<const H: usize> Default for ExciterSsmWeights<H> {
    fn default() -> Self {
        Self::identity_zero()
    }
}

/// Pre-discretized ZOH complex poles and recurrent states for one SSM block.
#[derive(Clone)]
struct SsmBlockRuntime<const H: usize> {
    lam_re: [f64; H],
    lam_im: [f64; H],
    bbar_re: [f64; H],
    bbar_im: [f64; H],
    z_re: [f64; H],
    z_im: [f64; H],
}

impl<const H: usize> SsmBlockRuntime<H> {
    fn from_weights(fs: f64, w: &SsmBlockWeights<H>) -> Self {
        let mut rt = Self {
            lam_re: [0.0; H],
            lam_im: [0.0; H],
            bbar_re: [0.0; H],
            bbar_im: [0.0; H],
            z_re: [0.0; H],
            z_im: [0.0; H],
        };
        rt.discretize_zoh(fs, w);
        rt
    }

    /// Exact Zero-Order Hold (ZOH) discretization of continuous-time complex
    /// poles `s_k = -max(softplus(alpha_k), SIGMA_MIN) + i * omega_k`:
    ///
    /// - `Lambda_k = exp(s_k * dt)`
    /// - `G_k = (Lambda_k - 1) / s_k` (with 3-term Taylor series for `|s_k dt| < 1e-5`)
    /// - `B_bar_k = G_k * B_k`
    fn discretize_zoh(&mut self, fs: f64, w: &SsmBlockWeights<H>) {
        let fs_safe = if fs.is_finite() && fs > 1.0 {
            fs
        } else {
            48_000.0
        };
        let dt = 1.0 / fs_safe;
        let nyq_rad = 0.98 * PI * fs_safe;

        for k in 0..H {
            let sigma = softplus(w.alpha[k] as f64).max(SIGMA_MIN);
            let omega_raw = w.omega[k] as f64;
            let omega = if omega_raw.is_finite() {
                omega_raw.clamp(-nyq_rad, nyq_rad)
            } else {
                0.0
            };

            let mag = (-sigma * dt).exp();
            // Clamp strictly below 1.0 in f64 even for extreme fs/sigma combinations.
            let mag = mag.min(1.0 - 1.0e-15);
            let theta = omega * dt;
            let (sin_t, cos_t) = theta.sin_cos();
            let lr = mag * cos_t;
            let li = mag * sin_t;

            // Exact ZOH input factor G = (exp(s * dt) - 1) / s, s = -sigma + i * omega.
            let s_re = -sigma;
            let s_im = omega;
            let z_re = s_re * dt;
            let z_im = s_im * dt;
            let z_norm2 = z_re * z_re + z_im * z_im;

            let (g_re, g_im) = if z_norm2 < 1.0e-10 {
                // dt * (1 + z/2 + z^2/6)
                let z2_re = z_re * z_re - z_im * z_im;
                let z2_im = 2.0 * z_re * z_im;
                (
                    dt * (1.0 + 0.5 * z_re + (1.0 / 6.0) * z2_re),
                    dt * (0.5 * z_im + (1.0 / 6.0) * z2_im),
                )
            } else {
                let num_re = lr - 1.0;
                let num_im = li;
                let denom = s_re * s_re + s_im * s_im;
                (
                    (num_re * s_re + num_im * s_im) / denom,
                    (num_im * s_re - num_re * s_im) / denom,
                )
            };

            let br = sanitize_f32(w.b_re[k]);
            let bi = sanitize_f32(w.b_im[k]);

            self.lam_re[k] = lr;
            self.lam_im[k] = li;
            self.bbar_re[k] = g_re * br - g_im * bi;
            self.bbar_im[k] = g_re * bi + g_im * br;
        }
    }

    #[inline]
    fn reset(&mut self) {
        self.z_re = [0.0; H];
        self.z_im = [0.0; H];
    }

    #[inline]
    fn step_block(&mut self, w: &SsmBlockWeights<H>, u: &[f64; H], x: &[f64; IN_DIM]) -> [f64; H] {
        // 1. Diagonal complex SSM recurrence (exact ZOH, causal).
        let mut y = [0.0f64; H];
        for k in 0..H {
            let zr = self.z_re[k];
            let zi = self.z_im[k];
            let uk = u[k];
            let mut nr = self.lam_re[k] * zr - self.lam_im[k] * zi + self.bbar_re[k] * uk;
            let mut ni = self.lam_re[k] * zi + self.lam_im[k] * zr + self.bbar_im[k] * uk;
            if !nr.is_finite() || !ni.is_finite() {
                nr = 0.0;
                ni = 0.0;
            }
            self.z_re[k] = nr;
            self.z_im[k] = ni;
            y[k] = (w.c_re[k] as f64) * nr - (w.c_im[k] as f64) * ni + (w.d_skip[k] as f64) * uk;
        }

        // 2. FiLM-gated GLU channel mixer + residual.
        let mut out = [0.0f64; H];
        for i in 0..H {
            let mut val_pre = w.glu_b_val[i] as f64;
            let mut gate_pre = w.glu_b_gate[i] as f64;
            let row_v = &w.glu_w_val[i];
            let row_g = &w.glu_w_gate[i];
            for j in 0..H {
                let yj = y[j];
                val_pre += (row_v[j] as f64) * yj;
                gate_pre += (row_g[j] as f64) * yj;
            }
            let row_beta = &w.film_beta[i];
            let row_gamma = &w.film_gamma[i];
            for j in 0..IN_DIM {
                let xj = x[j];
                val_pre += (row_beta[j] as f64) * xj;
                gate_pre += (row_gamma[j] as f64) * xj;
            }
            let gated = val_pre.tanh() * sigmoid(gate_pre);
            let res = u[i] + (w.res_scale[i] as f64) * gated;
            out[i] = if res.is_finite() { res } else { 0.0 };
        }
        out
    }

    fn pole_magnitudes(&self) -> [f64; H] {
        let mut mags = [0.0f64; H];
        for k in 0..H {
            mags[k] = self.lam_re[k].hypot(self.lam_im[k]);
        }
        mags
    }
}

/// Real-time causal physics-informed diagonal SSM micro-residual (`ExciterSSM-16`).
#[derive(Clone)]
pub struct ExciterSsm<const H: usize = DEFAULT_STATES> {
    fs: f64,
    weights: ExciterSsmWeights<H>,
    rt1: SsmBlockRuntime<H>,
    rt2: SsmBlockRuntime<H>,
    alpha_max: f64,
    eps: f64,
}

impl<const H: usize> ExciterSsm<H> {
    /// Construct a new causal `ExciterSsm<H>` discretized via exact ZOH at sample rate `fs`.
    ///
    /// Performs zero heap allocations.
    pub fn new(fs: f64, weights: ExciterSsmWeights<H>) -> Self {
        let fs_safe = if fs.is_finite() && fs > 1.0 {
            fs
        } else {
            48_000.0
        };
        let rt1 = SsmBlockRuntime::from_weights(fs_safe, &weights.block1);
        let rt2 = SsmBlockRuntime::from_weights(fs_safe, &weights.block2);
        let alpha_max = if weights.alpha_max.is_finite() {
            (weights.alpha_max as f64).clamp(0.0, MAX_ALPHA_MAX)
        } else {
            0.0
        };
        let eps = if weights.eps.is_finite() {
            (weights.eps as f64).max(EPS_MIN)
        } else {
            1.0e-6
        };
        Self {
            fs: fs_safe,
            weights,
            rt1,
            rt2,
            alpha_max,
            eps,
        }
    }

    /// Construct a pure-physics zero-residual instance (`delta_u_exc == 0.0` always).
    pub fn identity_zero(fs: f64) -> Self {
        Self::new(fs, ExciterSsmWeights::identity_zero())
    }

    /// Reset all recurrent SSM states deterministically to zero.
    #[inline]
    pub fn reset(&mut self) {
        self.rt1.reset();
        self.rt2.reset();
    }

    /// Re-discretize all continuous-time ZOH poles for a new sample rate `fs`.
    pub fn set_sample_rate(&mut self, fs: f64) {
        let fs_safe = if fs.is_finite() && fs > 1.0 {
            fs
        } else {
            48_000.0
        };
        self.fs = fs_safe;
        self.rt1.discretize_zoh(fs_safe, &self.weights.block1);
        self.rt2.discretize_zoh(fs_safe, &self.weights.block2);
    }

    /// Configured sample rate in Hz.
    #[inline]
    pub fn sample_rate(&self) -> f64 {
        self.fs
    }

    /// Effective passive residual energy cap `alpha_max in [0.0, 0.25]`.
    #[inline]
    pub fn alpha_max(&self) -> f64 {
        self.alpha_max
    }

    /// Inspect discrete ZOH pole magnitudes `(|Lambda_1|, |Lambda_2|)` for both blocks.
    pub fn pole_magnitudes(&self) -> ([f64; H], [f64; H]) {
        (self.rt1.pole_magnitudes(), self.rt2.pole_magnitudes())
    }

    /// Borrow the underlying immutable weight struct.
    #[inline]
    pub fn weights(&self) -> &ExciterSsmWeights<H> {
        &self.weights
    }

    /// Advance one sample causally using `E_phys = hypot(u_phys, p_bore) = hypot(x[0], x[1])`.
    ///
    /// Zero heap allocations, deterministic, strictly bounded by `|out| <= alpha_max * E_phys`.
    #[inline]
    pub fn tick(&mut self, x: [f64; IN_DIM]) -> f64 {
        let u_phys = sanitize_f64(x[0]);
        let p_bore = sanitize_f64(x[1]);
        let e_phys = u_phys.hypot(p_bore);
        self.tick_with_energy(x, e_phys)
    }

    /// Advance one sample causally with an explicit physical excitation energy `e_phys`.
    ///
    /// Zero heap allocations, deterministic, strictly passive (`e_phys == 0.0 => 0.0`),
    /// and strictly bounded by `|out| <= alpha_max * max(e_phys, 0.0)`.
    #[inline]
    pub fn tick_with_energy(&mut self, x: [f64; IN_DIM], e_phys: f64) -> f64 {
        // Sanitize inputs so NaN/Inf can never poison recurrent states.
        let mut xs = [0.0f64; IN_DIM];
        for j in 0..IN_DIM {
            xs[j] = sanitize_f64(x[j]);
        }

        // 0. Input projection: 8 -> H.
        let mut u0 = [0.0f64; H];
        for i in 0..H {
            let mut acc = self.weights.in_b[i] as f64;
            let row = &self.weights.in_w[i];
            for j in 0..IN_DIM {
                acc += (row[j] as f64) * xs[j];
            }
            u0[i] = if acc.is_finite() { acc } else { 0.0 };
        }

        // 1 & 2. Two stacked exact-ZOH diagonal complex SSM + FiLM-GLU blocks.
        let u1 = self.rt1.step_block(&self.weights.block1, &u0, &xs);
        let u2 = self.rt2.step_block(&self.weights.block2, &u1, &xs);

        // 3. FiLM-gated GLU readout -> raw unbounded residual.
        let ro = &self.weights.readout;
        let mut delta_u_raw = ro.out_b as f64;
        for i in 0..H {
            let mut v_pre = ro.b1[i] as f64;
            let mut g_pre = ro.b2[i] as f64;
            let row_w1 = &ro.w1[i];
            let row_w2 = &ro.w2[i];
            for j in 0..H {
                let u2j = u2[j];
                v_pre += (row_w1[j] as f64) * u2j;
                g_pre += (row_w2[j] as f64) * u2j;
            }
            let row_beta = &ro.film_beta[i];
            let row_gamma = &ro.film_gamma[i];
            for j in 0..IN_DIM {
                let xj = xs[j];
                v_pre += (row_beta[j] as f64) * xj;
                g_pre += (row_gamma[j] as f64) * xj;
            }
            let gated = v_pre.tanh() * sigmoid(g_pre);
            delta_u_raw += (ro.out_w[i] as f64) * gated + (ro.skip_w[i] as f64) * u2[i];
        }

        // 4. Strict Energy-Passivity & Extrapolation Guardrail:
        //    delta_u_exc = alpha_max * tanh(delta_u_raw / (alpha_max * E_phys + eps)) * E_phys
        let e = if e_phys.is_finite() && e_phys > 0.0 {
            e_phys
        } else {
            return 0.0;
        };
        let am = self.alpha_max;
        if am <= 0.0 || delta_u_raw.is_nan() {
            return 0.0;
        }
        let cap = am * e;
        if !cap.is_finite() {
            return 0.0;
        }
        let scaled = if delta_u_raw.is_infinite() {
            delta_u_raw.signum()
        } else {
            let denom = cap + self.eps;
            (delta_u_raw / denom).tanh()
        };
        let out = cap * scaled;
        if out.is_finite() {
            out.clamp(-cap, cap)
        } else {
            0.0
        }
    }
}

#[inline]
fn sanitize_f64(v: f64) -> f64 {
    if v.is_finite() {
        v
    } else {
        0.0
    }
}

#[inline]
fn sanitize_f32(v: f32) -> f64 {
    if v.is_finite() {
        v as f64
    } else {
        0.0
    }
}

fn take_arr<const N: usize>(dst: &mut [f32; N], src: &[f32], cursor: &mut usize) {
    dst.copy_from_slice(&src[*cursor..*cursor + N]);
    *cursor += N;
}

fn fmt_f32(v: f32) -> String {
    if v == 0.0 {
        "0.0".to_string()
    } else if v.is_finite() {
        format!("{:.7e}", v)
    } else {
        "0.0".to_string()
    }
}

fn push_arr_1d<const N: usize>(s: &mut String, prefix: &str, arr: &[f32; N]) {
    s.push_str(prefix);
    s.push_str(": [");
    for (i, &v) in arr.iter().enumerate() {
        if i > 0 {
            s.push_str(", ");
        }
        s.push_str(&fmt_f32(v));
    }
    s.push_str("],\n");
}

fn push_mat_2d<const R: usize, const C: usize>(s: &mut String, prefix: &str, mat: &[[f32; C]; R]) {
    s.push_str(prefix);
    s.push_str(": [\n");
    for row in mat {
        s.push_str("        [");
        for (j, &v) in row.iter().enumerate() {
            if j > 0 {
                s.push_str(", ");
            }
            s.push_str(&fmt_f32(v));
        }
        s.push_str("],\n");
    }
    s.push_str("    ],\n");
}

fn push_block<const H: usize>(s: &mut String, name: &str, b: &SsmBlockWeights<H>) {
    s.push_str(&format!("    {name}: SsmBlockWeights {{\n"));
    push_arr_1d(s, "        alpha", &b.alpha);
    push_arr_1d(s, "        omega", &b.omega);
    push_arr_1d(s, "        b_re", &b.b_re);
    push_arr_1d(s, "        b_im", &b.b_im);
    push_arr_1d(s, "        c_re", &b.c_re);
    push_arr_1d(s, "        c_im", &b.c_im);
    push_arr_1d(s, "        d_skip", &b.d_skip);
    push_mat_2d(s, "        glu_w_val", &b.glu_w_val);
    push_arr_1d(s, "        glu_b_val", &b.glu_b_val);
    push_mat_2d(s, "        glu_w_gate", &b.glu_w_gate);
    push_arr_1d(s, "        glu_b_gate", &b.glu_b_gate);
    push_mat_2d(s, "        film_gamma", &b.film_gamma);
    push_mat_2d(s, "        film_beta", &b.film_beta);
    push_arr_1d(s, "        res_scale", &b.res_scale);
    s.push_str("    },\n");
}

fn push_readout<const H: usize>(s: &mut String, r: &ReadoutWeights<H>) {
    s.push_str("    readout: ReadoutWeights {\n");
    push_mat_2d(s, "        w1", &r.w1);
    push_arr_1d(s, "        b1", &r.b1);
    push_mat_2d(s, "        w2", &r.w2);
    push_arr_1d(s, "        b2", &r.b2);
    push_mat_2d(s, "        film_gamma", &r.film_gamma);
    push_mat_2d(s, "        film_beta", &r.film_beta);
    push_arr_1d(s, "        out_w", &r.out_w);
    push_arr_1d(s, "        skip_w", &r.skip_w);
    s.push_str(&format!("        out_b: {},\n", fmt_f32(r.out_b)));
    s.push_str("    },\n");
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    /// Deterministic xorshift64* PRNG for repeatable tests (zero external deps).
    struct Rng(u64);
    impl Rng {
        fn next_u64(&mut self) -> u64 {
            let mut x = self.0;
            x ^= x >> 12;
            x ^= x << 25;
            x ^= x >> 27;
            self.0 = x;
            x.wrapping_mul(0x2545F4914F6CDD1D)
        }
        fn uniform(&mut self, lo: f64, hi: f64) -> f64 {
            let u = (self.next_u64() >> 11) as f64 * (1.0 / ((1u64 << 53) as f64));
            lo + (hi - lo) * u
        }
    }

    fn make_nontrivial_weights(seed: u64) -> ExciterSsmWeights<16> {
        let mut rng = Rng(seed);
        let mut flat = vec![0.0f32; ExciterSsmWeights::<16>::NUM_PARAMS];
        for v in &mut flat {
            *v = rng.uniform(-0.35, 0.35) as f32;
        }
        let mut w = ExciterSsmWeights::<16>::from_flat_f32(&flat).unwrap();
        // Set realistic musical pole frequencies & dampings across 120 Hz .. 8 kHz.
        for k in 0..16 {
            let freq = 120.0 * (8000.0_f64 / 120.0).powf(k as f64 / 15.0);
            let damp = 40.0 + 18.0 * (k as f64);
            w.block1.alpha[k] = damp as f32;
            w.block1.omega[k] = (2.0 * PI * freq) as f32;
            w.block1.b_re[k] = (damp * 0.4) as f32;
            w.block1.b_im[k] = (damp * 0.15) as f32;
            w.block1.res_scale[k] = 0.5;

            w.block2.alpha[k] = (damp * 1.3) as f32;
            w.block2.omega[k] = (2.0 * PI * freq * 1.12) as f32;
            w.block2.b_re[k] = (damp * 0.35) as f32;
            w.block2.b_im[k] = (-damp * 0.1) as f32;
            w.block2.res_scale[k] = 0.5;
        }
        w.alpha_max = 0.22;
        w.eps = 1.0e-6;
        w
    }

    #[test]
    fn size_under_30kb() {
        let bytes = core::mem::size_of::<ExciterSsmWeights<16>>();
        let num_floats = ExciterSsmWeights::<16>::NUM_PARAMS;
        assert_eq!(bytes, num_floats * core::mem::size_of::<f32>());
        assert!(
            num_floats <= 7_500,
            "Expected <= 7,500 f32 params, got {}",
            num_floats
        );
        assert!(
            bytes <= 30 * 1024,
            "ExciterSsmWeights<16> must be <= 30 KB, got {} bytes",
            bytes
        );
        println!(
            "ExciterSsmWeights<16>: {} f32 params = {} bytes ({:.2} KB <= 30 KB)",
            num_floats,
            bytes,
            bytes as f64 / 1024.0
        );
    }

    #[test]
    fn strict_passivity_at_zero_energy() {
        let mut w = make_nontrivial_weights(0xDEADBEEF);
        // Add large non-zero readout bias and weights so raw output is strongly non-zero!
        w.readout.out_b = 5.0;
        let mut ssm = ExciterSsm::<16>::new(48_000.0, w);

        // Pump energetic oscillation for 256 samples so internal SSM states z1, z2 are large.
        let mut max_active = 0.0f64;
        for n in 0..256 {
            let ph = 2.0 * PI * 440.0 * (n as f64) / 48_000.0;
            let u = 0.6 * ph.sin();
            let p = 0.5 * ph.cos();
            let x = [u, p, 0.25, 0.5, 0.8, 0.1, 0.4, 0.6];
            max_active = max_active.max(ssm.tick(x).abs());
        }
        assert!(
            max_active > 0.01,
            "Active excitation should produce non-trivial residual, got {}",
            max_active
        );

        // Now drop physical energy to zero while non-zero prior state & conditioning exist:
        for _ in 0..64 {
            let out_tick = ssm.tick([0.0, 0.0, 0.9, 0.5, 0.9, -0.2, 0.9, 0.9]);
            assert!(
                out_tick.abs() <= 1.0e-12,
                "Expected exact 0.0 when u_phys == p_bore == 0.0, got {}",
                out_tick
            );

            let out_explicit = ssm.tick_with_energy([0.8, 0.7, 0.9, 0.5, 0.9, 0.2, 0.9, 0.9], 0.0);
            assert!(
                out_explicit.abs() <= 1.0e-12,
                "Expected exact 0.0 when explicit e_phys == 0.0, got {}",
                out_explicit
            );
        }
    }

    #[test]
    fn bounded_by_alpha_max() {
        let mut w = make_nontrivial_weights(0x1234_5678_9ABC_DEF0);
        // Attempt to exceed MAX_ALPHA_MAX (0.25) -> must clamp to 0.25.
        w.alpha_max = 0.99;
        let mut ssm = ExciterSsm::<16>::new(48_000.0, w);
        assert!((ssm.alpha_max() - MAX_ALPHA_MAX).abs() < 1e-12);

        let mut rng = Rng(0xCAFE_BABE_1337);
        for i in 0..10_000 {
            let x = match i % 25 {
                0 => [
                    rng.uniform(-1e6, 1e6),
                    rng.uniform(-1e6, 1e6),
                    rng.uniform(-1e4, 1e4),
                    rng.uniform(-100.0, 100.0),
                    rng.uniform(-10.0, 10.0),
                    rng.uniform(-100.0, 100.0),
                    rng.uniform(-10.0, 10.0),
                    rng.uniform(-10.0, 10.0),
                ],
                1 => [f64::NAN, 0.3, f64::INFINITY, -f64::INFINITY, 1.0, 0.0, 0.5, 0.5],
                2 => [1e-300, -1e-300, 1e-20, 0.0, 0.0, 0.0, 0.0, 0.0],
                3 => [1e100, -1e100, 1e50, 1.0, 1.0, 1.0, 1.0, 1.0],
                _ => [
                    rng.uniform(-2.0, 2.0),
                    rng.uniform(-2.0, 2.0),
                    rng.uniform(-1.0, 1.0),
                    rng.uniform(0.0, 1.0),
                    rng.uniform(0.0, 1.0),
                    rng.uniform(-1.0, 1.0),
                    rng.uniform(0.0, 1.0),
                    rng.uniform(0.0, 1.0),
                ],
            };
            let u_clean = if x[0].is_finite() { x[0] } else { 0.0 };
            let p_clean = if x[1].is_finite() { x[1] } else { 0.0 };
            let e_phys = u_clean.hypot(p_clean);
            let out = ssm.tick(x);
            assert!(out.is_finite(), "Sample {} produced non-finite output {}", i, out);
            let cap = ssm.alpha_max() * e_phys;
            assert!(
                out.abs() <= cap * (1.0 + 1e-12) + 1e-15,
                "Sample {}: |out|={} exceeded alpha_max*e_phys={} (e_phys={})",
                i,
                out.abs(),
                cap,
                e_phys
            );
        }
    }

    #[test]
    fn pole_stability_and_sample_rate_invariance() {
        // Part 1: Strict stability |Lambda_k| < 1 even under extreme alpha_k values across 44.1 / 48 / 96 kHz.
        let mut w_ext = make_nontrivial_weights(0x5555_AAAA);
        w_ext.block1.alpha[0] = -1000.0;
        w_ext.block1.alpha[1] = -20.0;
        w_ext.block1.alpha[2] = 0.0;
        w_ext.block1.alpha[3] = 50_000.0;
        w_ext.block2.alpha[0] = -500.0;
        w_ext.block2.alpha[1] = 1.0e5;

        for &fs in &[44_100.0_f64, 48_000.0, 96_000.0] {
            let ssm = ExciterSsm::<16>::new(fs, w_ext.clone());
            let (m1, m2) = ssm.pole_magnitudes();
            for k in 0..16 {
                assert!(
                    m1[k] > 0.0 && m1[k] < 1.0 && m1[k].is_finite(),
                    "fs={} block1 pole {} unstable: |Lambda|={}",
                    fs,
                    k,
                    m1[k]
                );
                assert!(
                    m2[k] > 0.0 && m2[k] < 1.0 && m2[k].is_finite(),
                    "fs={} block2 pole {} unstable: |Lambda|={}",
                    fs,
                    k,
                    m2[k]
                );
            }
        }

        // Part 2: Exact continuous-time ZOH decay-rate invariance across 44.1 / 48 / 96 kHz.
        // Build a single-pole linear probe inside ExciterSsm<16> with sigma = 80 rad/s (tau = 12.5 ms),
        // omega = 0 (pure exponential decay) so we can measure exact decay ratio between t1 = 5 ms and t2 = 15 ms.
        let sigma_target = 80.0_f64;
        let mut w_iso = ExciterSsmWeights::<16>::identity_zero();
        w_iso.in_w[0][0] = 1.0;
        w_iso.block1.alpha[0] = sigma_target as f32;
        w_iso.block1.omega[0] = 0.0;
        w_iso.block1.b_re[0] = sigma_target as f32;
        w_iso.block1.c_re[0] = 1.0;
        // Pass block1 SSM output linearly through glu into residual via small unsaturated tanh:
        // Wait: even cleaner, probe via block1 res_scale + readout skip_w on a 10 ms pulse -> free decay!
        // With u0 = 0 after t=0, u1 = res_scale * tanh(glu_w_val * y1) * sigmoid(0) = 0.5 * res_scale * tanh(eps * y1) ~ linear!
        w_iso.block1.glu_w_val[0][0] = 1.0e-3;
        w_iso.block1.res_scale[0] = 1000.0;
        w_iso.block2.d_skip[0] = 0.0;
        w_iso.readout.skip_w[0] = 1.0;
        w_iso.alpha_max = 0.25;
        w_iso.eps = 1.0e-9;

        let expected_ratio = (-sigma_target * 0.010).exp(); // 10 ms decay = exp(-0.8) = 0.44932896
        let mut measured_ratios = Vec::new();
        let mut step_steady_vals = Vec::new();

        for &fs in &[44_100.0_f64, 48_000.0, 96_000.0] {
            // (a) Impulse decay rate invariance (delta t = 10 ms):
            let mut ssm = ExciterSsm::<16>::new(fs, w_iso.clone());
            let n1 = (0.005 * fs).round() as usize;
            let n2 = (0.015 * fs).round() as usize;
            let mut y_t1 = 0.0;
            let mut y_t2 = 0.0;
            for n in 0..=n2 {
                let u_in = if n == 0 { 1.0 } else { 0.0 };
                // Constant large e_phys = 10.0 keeps guardrail completely in linear regime!
                let y = ssm.tick_with_energy([u_in, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 10.0);
                if n == n1 {
                    y_t1 = y;
                }
                if n == n2 {
                    y_t2 = y;
                }
            }
            let dt_exact = (n2 - n1) as f64 / fs;
            let expected_exact = (-sigma_target * dt_exact).exp();
            let ratio = y_t2 / y_t1;
            assert!(
                (ratio - expected_exact).abs() < 1.0e-4,
                "fs={}: decay ratio {:.6} != expected {:.6}",
                fs,
                ratio,
                expected_exact
            );
            measured_ratios.push(ratio);

            // (b) Step-response DC gain invariance across sample rates (exact ZOH property!):
            ssm.reset();
            let n_steady = (0.100 * fs).round() as usize;
            let mut y_dc = 0.0;
            for _ in 0..n_steady {
                y_dc = ssm.tick_with_energy([0.02, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 10.0);
            }
            step_steady_vals.push(y_dc);
        }

        // Compare 44.1 kHz, 48 kHz, and 96 kHz step steady-state responses (must agree within 1e-3):
        let ref_dc = step_steady_vals[1];
        for (idx, &v) in step_steady_vals.iter().enumerate() {
            assert!(
                (v - ref_dc).abs() / ref_dc.abs().max(1e-9) < 1.0e-3,
                "Sample-rate DC gain mismatch at idx {}: got {}, ref {}",
                idx,
                v,
                ref_dc
            );
        }
        println!(
            "ZOH decay ratio (expected {:.5}): 44.1k={:.5}, 48k={:.5}, 96k={:.5}; DC step: {:.6}, {:.6}, {:.6}",
            expected_ratio,
            measured_ratios[0],
            measured_ratios[1],
            measured_ratios[2],
            step_steady_vals[0],
            step_steady_vals[1],
            step_steady_vals[2]
        );
    }

    #[test]
    fn zero_weights_exact_bypass() {
        let mut ssm = ExciterSsm::<16>::identity_zero(48_000.0);
        for n in 0..512 {
            let ph = 2.0 * PI * 440.0 * (n as f64) / 48_000.0;
            let x = [ph.sin(), ph.cos(), 0.5, 0.5, 0.9, 0.1, 0.3, 0.7];
            let out = ssm.tick(x);
            assert_eq!(out, 0.0, "identity_zero must produce exact 0.0, got {}", out);
        }
    }

    #[test]
    fn deterministic_reset() {
        let w = make_nontrivial_weights(0x9876_5432_10FE_DCBA);
        let mut ssm = ExciterSsm::<16>::new(48_000.0, w);

        let mut run1 = Vec::with_capacity(256);
        for n in 0..256 {
            let t = n as f64 / 48_000.0;
            let x = [
                (2.0 * PI * 440.0 * t).sin() * 0.4,
                (2.0 * PI * 880.0 * t).cos() * 0.3,
                0.2,
                0.5,
                0.7,
                0.05,
                0.2,
                0.6,
            ];
            run1.push(ssm.tick(x));
        }

        ssm.reset();

        let mut run2 = Vec::with_capacity(256);
        for n in 0..256 {
            let t = n as f64 / 48_000.0;
            let x = [
                (2.0 * PI * 440.0 * t).sin() * 0.4,
                (2.0 * PI * 880.0 * t).cos() * 0.3,
                0.2,
                0.5,
                0.7,
                0.05,
                0.2,
                0.6,
            ];
            run2.push(ssm.tick(x));
        }

        assert_eq!(run1, run2, "Output after reset() must be bit-identical");
    }

    #[test]
    fn flat_f32_roundtrip_and_rust_const_export() {
        let w = make_nontrivial_weights(0xABCD_1234);
        let flat = w.to_flat_f32();
        assert_eq!(flat.len(), ExciterSsmWeights::<16>::NUM_PARAMS);
        let w2 = ExciterSsmWeights::<16>::from_flat_f32(&flat).unwrap();
        assert_eq!(w, w2);

        let exported = w.rust_const_export("TRUMPET_EXCITER_SSM16");
        assert!(exported.contains("pub const TRUMPET_EXCITER_SSM16: ExciterSsmWeights<16>"));
        assert!(exported.contains("block1: SsmBlockWeights"));
        assert!(exported.contains("readout: ReadoutWeights"));
    }

    #[test]
    fn causal_tick_benchmark_ns_per_sample() {
        let w = make_nontrivial_weights(0x4242_4242);
        let mut ssm = ExciterSsm::<16>::new(48_000.0, w);
        let n_samples = 48_000usize; // 1 second @ 48 kHz
        let inputs: Vec<[f64; IN_DIM]> = (0..n_samples)
            .map(|n| {
                let ph = (n as f64) * 0.057595865;
                [0.5 * ph.sin(), 0.4 * ph.cos(), 0.1, 0.5, 0.8, 0.0, 0.5, 0.5]
            })
            .collect();
        let mut acc = 0.0f64;

        let t0 = Instant::now();
        for &x in &inputs {
            acc += ssm.tick(x);
        }
        let elapsed_ns = t0.elapsed().as_nanos() as f64;
        let ns_per_sample = elapsed_ns / (n_samples as f64);
        assert!(acc.is_finite());
        println!(
            "ExciterSsm<16>::tick throughput: {:.1} ns/sample ({:.2}x realtime @ 48 kHz, acc={:.4})",
            ns_per_sample,
            (1.0e9 / 48_000.0) / ns_per_sample,
            acc
        );
    }

    #[test]
    fn python_rust_parity_check() {
        // 1. Always-on self-consistency check: compare exact ZOH causal impulse
        //    convolution against sample-by-sample SsmBlockRuntime recurrence.
        let w = make_nontrivial_weights(0x7777_8888);
        let fs = 48_000.0;
        let mut rt = SsmBlockRuntime::<16>::from_weights(fs, &w.block1);
        let t_len = 64usize;
        let mut u_seq = [[0.0f64; 16]; 64];
        let mut rng = Rng(0x3141_5926);
        for t in 0..t_len {
            for k in 0..16 {
                u_seq[t][k] = rng.uniform(-1.0, 1.0);
            }
        }
        // Compute impulse response h[k][m] = Re(C_k * Lambda_k^m * B_bar_k) + D_k * delta[m]
        let mut h_ir = [[0.0f64; 64]; 16];
        for k in 0..16 {
            let mut pr = 1.0f64;
            let mut pi = 0.0f64;
            let cb_re = (w.block1.c_re[k] as f64) * rt.bbar_re[k]
                - (w.block1.c_im[k] as f64) * rt.bbar_im[k];
            let cb_im = (w.block1.c_re[k] as f64) * rt.bbar_im[k]
                + (w.block1.c_im[k] as f64) * rt.bbar_re[k];
            for m in 0..t_len {
                h_ir[k][m] = cb_re * pr - cb_im * pi + if m == 0 { w.block1.d_skip[k] as f64 } else { 0.0 };
                let npr = pr * rt.lam_re[k] - pi * rt.lam_im[k];
                let npi = pr * rt.lam_im[k] + pi * rt.lam_re[k];
                pr = npr;
                pi = npi;
            }
        }
        let mut max_conv_err = 0.0f64;
        for t in 0..t_len {
            for k in 0..16 {
                let zr = rt.z_re[k];
                let zi = rt.z_im[k];
                let uk = u_seq[t][k];
                let nr = rt.lam_re[k] * zr - rt.lam_im[k] * zi + rt.bbar_re[k] * uk;
                let ni = rt.lam_re[k] * zi + rt.lam_im[k] * zr + rt.bbar_im[k] * uk;
                rt.z_re[k] = nr;
                rt.z_im[k] = ni;
                let y_rec = (w.block1.c_re[k] as f64) * nr - (w.block1.c_im[k] as f64) * ni
                    + (w.block1.d_skip[k] as f64) * uk;
                let mut y_conv = 0.0f64;
                for m in 0..=t {
                    y_conv += h_ir[k][m] * u_seq[t - m][k];
                }
                max_conv_err = max_conv_err.max((y_rec - y_conv).abs());
            }
        }
        assert!(
            max_conv_err < 1.0e-12,
            "SSM recurrence vs causal IR convolution error too large: {}",
            max_conv_err
        );

        // 2. Optional external Python <-> Rust parity check driven by train_exciter_ssm.py
        //    when EXCITER_SSM_PARITY_DIR is set.
        if let Ok(dir) = std::env::var("EXCITER_SSM_PARITY_DIR") {
            let dir_path = std::path::Path::new(&dir);
            let w_bytes = std::fs::read(dir_path.join("weights.f32")).expect("read weights.f32");
            assert_eq!(w_bytes.len(), ExciterSsmWeights::<16>::NUM_PARAMS * 4);
            let flat: Vec<f32> = w_bytes
                .chunks_exact(4)
                .map(|c| f32::from_le_bytes([c[0], c[1], c[2], c[3]]))
                .collect();
            let weights = ExciterSsmWeights::<16>::from_flat_f32(&flat).expect("parse weights");

            let x_bytes = std::fs::read(dir_path.join("inputs.f64")).expect("read inputs.f64");
            assert_eq!(x_bytes.len() % (IN_DIM * 8), 0);
            let n_steps = x_bytes.len() / (IN_DIM * 8);
            let exp_bytes =
                std::fs::read(dir_path.join("expected.f64")).expect("read expected.f64");
            assert_eq!(exp_bytes.len(), n_steps * 8);

            let mut ssm = ExciterSsm::<16>::new(48_000.0, weights);
            let mut max_err = 0.0f64;
            let mut sq_sum = 0.0f64;
            for t in 0..n_steps {
                let mut x = [0.0f64; IN_DIM];
                for j in 0..IN_DIM {
                    let off = (t * IN_DIM + j) * 8;
                    x[j] = f64::from_le_bytes(x_bytes[off..off + 8].try_into().unwrap());
                }
                let exp = f64::from_le_bytes(exp_bytes[t * 8..(t + 1) * 8].try_into().unwrap());
                let got = ssm.tick(x);
                let err = (got - exp).abs();
                max_err = max_err.max(err);
                sq_sum += err * err;
            }
            let rms_err = (sq_sum / (n_steps.max(1) as f64)).sqrt();
            println!(
                "Python<->Rust ExciterSsm<16> parity ({} samples): max_abs_err={:.3e}, rms_err={:.3e}",
                n_steps, max_err, rms_err
            );
            assert!(
                max_err < 1.0e-5,
                "Python<->Rust parity failed: max_abs_err={:.3e}",
                max_err
            );
        }
    }
}
