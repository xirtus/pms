//! Clean-room physical modeling Single-Reed & Double-Reed Woodwinds in Rust
//! (Clarinets: Bb, Eb, Bass; Saxophones: Soprano, Alto, Tenor, Baritone;
//!  Double Reeds: Oboe, English Horn, Bassoon, Contrabassoon)
//! running at 2x oversampling (96 kHz internal -> 48 kHz stereo output).
//!
//! Architecture (from Woodwind Aeroacoustics Specification):
//!   - 2-pass Tustin dynamic inward-striking cane reed oscillator + Kelvin-Voigt lay contact
//!   - Cancellation-free Citardauq ZDF Bernoulli volume flow + double-reed staple vortex loss R_v
//!   - Cylindrical half-period inverting waveguide (Clarinets: odd chalumeau + clarion break + 12th)
//!   - Conical full-period waveguide + spherical-wave Allpass1 apex dispersion (Sax & Double Reeds)
//!   - Iconic 3-biquad radiation/formant bank, key-click noise, sub-tone breathiness,
//!     stochastic Flutter Tongue, stochastic Growl, and SYMP-ready `ReedSynth` MIDI router.

use crate::instrument::{ControlGroup, ControlSpec, PmsInstrument};
use crate::bowed_string::MicroTuningPreset;
use crate::dsp::{
    midi_to_hz, Allpass1, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, Rng, TWO_PI,
};
use crate::exciter_ssm::{ExciterSsm16, ExciterSsmWeights, ExciterSsmWeights16, ReadoutWeights, SsmBlockWeights};
use crate::non_note::{NonNoteEngine, NonNoteProfile};
use crate::player_state::{ExpressionMode, PlayerFrame, PlayerState};
use crate::reverb::StageAmbience;
use crate::wear::{Wear, WearDomain};

/// Adapted 3-port Wave Digital Filter (WDF) shunt tone-hole junction
/// (van Walstijn & Scavone 2000; Keefe 1982; Fettweis 1986).
///
/// Models a lumped acoustic tone-hole shunt (`C_h` closed chimney compliance in
/// parallel with series `L_h` open inertance + `R_rad` radiation resistance)
/// coupled via a reflection-free 3-port parallel adaptor to the main bore.
#[derive(Clone, Copy, Default)]
pub struct WdfToneHole {
    g_junc: f64, // 2.0 / Z0 (adapted bore junction conductance)
    g_c: f64,    // 2 * fs * C_h(g)
    r_l: f64,    // 2 * fs * L_h(g)
    r_rad: f64,  // open-hole radiation resistance
    k_nl: f64,   // W6-WB1 quadratic aeroacoustic vortex-shedding loss coefficient R_nl(|u_h|) = k_nl |u_h|
    z_c: f64,    // capacitor wave state b_C[n]
    z_l: f64,    // inductor wave state b_L[n]
    last_u: f64, // last volume flow u_LR[n] through open hole
}

impl WdfToneHole {
    #[inline]
    pub fn reset(&mut self) {
        self.z_c = 0.0;
        self.z_l = 0.0;
        self.last_u = 0.0;
    }

    /// Update lumped shunt geometry from continuous opening state `g` in [0.0, 1.0].
    #[inline]
    pub fn set_opening(
        &mut self,
        fs: f64,
        z0: f64,
        c_closed: f64,
        l_open: f64,
        r_rad_open: f64,
        g: f64,
    ) {
        let g = g.clamp(0.0, 1.0);
        let ct = 2.0 * fs;
        self.g_junc = 2.0 / z0;
        self.g_c = ct * ((1.0 - g) * c_closed).max(1e-18);
        let g_eff = g.max(1e-5);
        self.r_l = ct * (l_open / g_eff);
        self.r_rad = r_rad_open / g_eff;
    }

    /// Set OpenWInD/Dalmont/Atig quadratic vortex-shedding loss coefficient
    /// `k_nl(g) = k_nl_open / g_eff^2` for nonlinear tone-hole/register-vent saturation.
    #[inline]
    pub fn set_vortex_loss(&mut self, k_nl_open: f64, g: f64) {
        let g_eff = g.clamp(0.0, 1.0).max(1e-5);
        self.k_nl = k_nl_open.max(0.0) / (g_eff * g_eff);
    }

    /// Scatter upstream `p_up_in` and downstream `p_dn_in`; returns `(p_up_out, p_dn_out, p_rad)`.
    #[inline]
    pub fn scatter(&mut self, p_up_in: f64, p_dn_in: f64) -> (f64, f64, f64) {
        // 1. Upward incident waves into root parallel junction
        let a_junc = 0.5 * (p_up_in + p_dn_in);
        let b_c = self.z_c;
        let b_l = self.z_l;
        let g_jc = self.g_junc + self.g_c;
        let r_th = 1.0 / g_jc;
        let v_th = (self.g_junc * a_junc + self.g_c * b_c) * r_th;

        // 2. Exact closed-form Citardauq root for quadratic vortex-shedding pressure drop:
        //    k_nl |u_h| u_h + (r_l + r_rad + r_th) u_h = v_th - b_l
        //    Handles k_nl == 0.0 identically with zero iterations and strict passivity (k_nl >= 0).
        let r_eff = self.r_l + self.r_rad + r_th;
        let v0 = v_th - b_l;
        let u_lr = if self.k_nl > 0.0 {
            let disc = (r_eff * r_eff + 4.0 * self.k_nl * v0.abs()).sqrt();
            (2.0 * v0) / (r_eff + disc)
        } else {
            v0 / r_eff
        };
        let p_hole = v_th - r_th * u_lr;

        // 3. Update reactive states & radiated pressure
        self.z_c = 2.0 * p_hole - b_c;
        self.z_l = -b_l - 2.0 * self.r_l * u_lr;
        self.last_u = u_lr;
        let p_rad = self.r_rad * u_lr;

        // 4. Downward bore scatter
        let a_ret = 2.0 * p_hole - a_junc;
        let diff = 0.5 * (p_dn_in - p_up_in);
        (diff + a_ret, -diff + a_ret, p_rad)
    }

    /// Last volume velocity through the open-hole inertance/radiation branch.
    #[inline]
    pub fn last_flow(&self) -> f64 {
        self.last_u
    }

    /// Exact complex reflection & transmission `(R(e^{jw}), T(e^{jw}))` at normalized radian freq `w`.
    #[inline]
    pub fn rt_at(&self, w: f64) -> ((f64, f64), (f64, f64)) {
        let omega = (0.5 * w).tan();
        let xl = omega * self.r_l;
        let denom_lr = self.r_rad * self.r_rad + xl * xl;
        let y_re = self.r_rad / denom_lr;
        let y_im = omega * self.g_c - xl / denom_lr;

        let d_re = self.g_junc + y_re;
        let d_im = y_im;
        let d_mag2 = d_re * d_re + d_im * d_im;
        let t_re = self.g_junc * d_re / d_mag2;
        let t_im = -self.g_junc * d_im / d_mag2;
        ((t_re - 1.0, t_im), (t_re, t_im))
    }
}

/// Fixed-size zero-allocation WDF tone-hole lattice.
#[derive(Clone, Copy)]
pub struct ToneHoleLattice<const N: usize> {
    pub holes: [WdfToneHole; N],
}

impl<const N: usize> Default for ToneHoleLattice<N> {
    fn default() -> Self {
        Self {
            holes: [WdfToneHole::default(); N],
        }
    }
}

impl<const N: usize> ToneHoleLattice<N> {
    #[inline]
    pub fn reset(&mut self) {
        for h in &mut self.holes {
            h.reset();
        }
    }
}

/// Bidirectional upstream multi-formant vocal-tract impedance `Z_vt(z)` in
/// Transposed Direct Form II (Chen, Smith & Wolfe 2009/2011; Scavone et al. 2008).
///
/// Zero DC attenuation (`H_k(z=1) = 0`) so steady lung pressure passes
/// unattenuated, while instantaneous resistance `r_inst` and causal history
/// `p_hist` fold directly into the ZDF Citardauq Bernoulli solver.
#[derive(Clone, Copy)]
pub struct VocalTractZvt<const K: usize> {
    r_sub: f64,
    r_inst: f64,
    b0: [f64; K],
    a1: [f64; K],
    a2: [f64; K],
    s1: [f64; K],
    s2: [f64; K],
}

impl<const K: usize> Default for VocalTractZvt<K> {
    fn default() -> Self {
        Self {
            r_sub: 0.0,
            r_inst: 0.0,
            b0: [0.0; K],
            a1: [0.0; K],
            a2: [0.0; K],
            s1: [0.0; K],
            s2: [0.0; K],
        }
    }
}

impl<const K: usize> VocalTractZvt<K> {
    #[inline]
    pub fn reset(&mut self) {
        self.s1 = [0.0; K];
        self.s2 = [0.0; K];
    }

    #[inline]
    pub fn set_r_sub(&mut self, r_sub: f64) {
        self.r_sub = r_sub.max(0.0);
        let mut r = self.r_sub;
        for k in 0..K {
            r += self.b0[k];
        }
        self.r_inst = r;
    }

    #[inline]
    pub fn set_formant(&mut self, k: usize, fs: f64, f_hz: f64, q: f64, r_peak: f64) {
        let ct = 2.0 * fs;
        let w = TWO_PI * f_hz.clamp(120.0, 0.42 * fs);
        let alpha = 0.5 * w / q.max(0.7);
        let d0 = ct * ct + 2.0 * alpha * ct + w * w;
        self.b0[k] = (2.0 * alpha * r_peak.max(0.0) * ct) / d0;
        self.a1[k] = 2.0 * (w * w - ct * ct) / d0;
        self.a2[k] = (ct * ct - 2.0 * alpha * ct + w * w) / d0;
        let mut r = self.r_sub;
        for j in 0..K {
            r += self.b0[j];
        }
        self.r_inst = r;
    }

    /// Pre-step before Citardauq Bernoulli solve: returns `(r_vt_inst, p_vt_hist)`.
    #[inline]
    pub fn predict_hist(&self) -> (f64, f64) {
        let mut p_hist = 0.0;
        for k in 0..K {
            p_hist += self.s1[k];
        }
        (self.r_inst, p_hist)
    }

    /// Post-step after solving total reed volume flow `u_tot`: advances TDF-II state.
    #[inline]
    pub fn update(&mut self, u_tot: f64) -> f64 {
        let mut p = self.r_sub * u_tot;
        for k in 0..K {
            let y = self.b0[k] * u_tot + self.s1[k];
            self.s1[k] = -self.a1[k] * y + self.s2[k];
            self.s2[k] = -self.b0[k] * u_tot - self.a2[k] * y;
            p += y;
        }
        p
    }
}

/// Measured chromatic 4-mode passive Lorentzian input impedance table (`Z_in(f)`)
/// fitted from public UNSW Music Acoustics saxophone impedance measurements
/// (`tools/diff_fit/fit_unsw_sax_zin.py`).
///
/// Total table footprint across Tenor + Alto (10 chromatic anchors each): 2,080 bytes (< 2.5 KB).
#[derive(Clone, Copy)]
struct SaxZinTable<const A: usize> {
    anchors_midi: [f64; A],
    /// Per chromatic anchor: `[(f_hz, Q, R_norm); 4]` —
    /// Modes 0..2 are measured chromatic bore peaks; Mode 3 is the mouthpiece/neck cavity resonance.
    modes: [[(f64, f64, f64); 4]; A],
}

// UNSW-SAX-ZIN-BEGIN (generated by tools/diff_fit/fit_unsw_sax_zin.py --rust)
const TENOR_SAX_UNSW_ZIN: SaxZinTable<10> = SaxZinTable {
    anchors_midi: [45.0, 48.0, 51.0, 54.0, 57.0, 60.0, 63.0, 66.0, 69.0, 72.0],
    modes: [
        [( 110.93, 31.63,  2.865), ( 226.54, 29.33,  4.537), ( 341.21, 30.51,  5.602), (2531.99,  3.50,  2.166)], // B3 (midi 45, f0=110.0 Hz)
        [( 132.34, 49.37,  6.315), ( 268.90, 46.72,  9.507), ( 399.15, 36.23,  7.216), (2525.31,  3.50,  2.190)], // D4 (midi 48, f0=130.8 Hz)
        [( 158.45, 47.04,  8.412), ( 321.22, 50.05, 12.472), ( 476.61, 14.39,  3.349), (2507.72,  3.50,  2.181)], // F4 (midi 51, f0=155.6 Hz)
        [( 188.71, 46.60, 11.221), ( 381.62, 52.72, 15.194), ( 583.65, 51.54,  9.611), (2509.96,  3.50,  2.178)], // Gx4 (midi 54, f0=185.0 Hz)
        [( 225.59, 47.70, 15.146), ( 458.45, 42.31, 13.625), ( 708.86, 32.49,  4.767), (2482.62,  3.50,  2.233)], // B4 (midi 57, f0=220.0 Hz)
        [( 269.69, 45.50,  9.621), ( 400.52, 33.12,  6.396), ( 590.27, 24.37,  2.164), (2519.72,  3.50,  2.189)], // D5 (midi 60, f0=261.6 Hz)
        [( 321.24, 47.48, 11.872), ( 480.10, 12.55,  3.064), ( 826.73, 48.44,  2.370), (2503.35,  3.50,  2.176)], // F5 (midi 63, f0=311.1 Hz)
        [( 382.87, 49.66, 13.888), ( 585.04, 53.11,  9.849), ( 813.99,  7.82,  1.079), (2501.53,  3.50,  2.175)], // Gx5 (midi 66, f0=370.0 Hz)
        [( 461.59, 43.17, 14.780), ( 714.71, 35.31,  4.383), (1008.81, 22.53,  1.538), (2471.26,  3.50,  2.233)], // B5 (midi 69, f0=440.0 Hz)
        [( 549.86, 48.76, 14.628), ( 886.60, 22.23,  2.704), (1241.53,  7.83,  0.803), (2458.90,  3.50,  2.154)], // D6 (midi 72, f0=523.3 Hz)
    ],
};

const ALTO_SAX_UNSW_ZIN: SaxZinTable<10> = SaxZinTable {
    anchors_midi: [50.0, 53.0, 56.0, 59.0, 62.0, 65.0, 68.0, 71.0, 74.0, 77.0],
    modes: [
        [( 148.05, 36.04,  4.927), ( 300.83, 33.00,  7.671), ( 451.74, 32.82,  8.205), (2942.93,  3.50,  2.367)], // B3 (midi 50, f0=146.8 Hz)
        [( 176.11, 45.73,  8.669), ( 355.82, 39.95, 11.810), ( 528.94, 35.95,  8.856), (2941.72,  3.50,  2.389)], // D4 (midi 53, f0=174.6 Hz)
        [( 210.50, 41.55, 10.996), ( 423.41, 38.94, 13.836), ( 630.52, 17.34,  4.111), (2924.81,  3.50,  2.375)], // F4 (midi 56, f0=207.7 Hz)
        [( 249.72, 35.88, 13.009), ( 500.90, 40.06, 15.525), ( 776.27, 41.78,  7.433), (2957.40,  3.50,  2.389)], // Gx4 (midi 59, f0=246.9 Hz)
        [( 297.52, 32.34, 15.496), ( 600.94, 36.85, 13.749), ( 944.35, 19.12,  2.667), (2902.78,  3.92,  2.442)], // B4 (midi 62, f0=293.7 Hz)
        [( 357.58, 37.69, 11.892), ( 532.49, 34.37,  7.752), ( 779.68, 10.86,  1.475), (2927.75,  3.50,  2.351)], // D5 (midi 65, f0=349.2 Hz)
        [( 423.74, 38.27, 13.444), ( 637.36, 15.94,  3.730), (1161.02, 16.21,  1.305), (2912.46,  3.50,  2.328)], // F5 (midi 68, f0=415.3 Hz)
        [( 504.68, 41.27, 14.732), ( 780.57, 42.27,  7.584), (1254.36,  5.59,  0.841), (2932.88,  3.50,  2.332)], // Gx5 (midi 71, f0=493.9 Hz)
        [( 604.54, 36.76, 14.591), ( 956.08, 22.20,  2.289), (1615.67, 10.37,  1.526), (2900.64,  5.65,  2.199)], // B5 (midi 74, f0=587.3 Hz)
        [( 724.13, 38.26, 11.815), (1210.44, 18.91,  1.911), (1924.36,  5.60,  1.244), (2918.49,  9.66,  1.568)], // D6 (midi 77, f0=698.5 Hz)
    ],
};
// UNSW-SAX-ZIN-END

/// Passive, zero-allocation, unconditionally Jury-stable M-mode Lorentzian bore input
/// impedance `InLoopZin<M>` coupled INSIDE `ReedVoice`'s Citardauq ZDF Bernoulli solve.
///
/// Each mode implements `Z_m(s) = (2 * alpha_m * R_m * s) / (s^2 + 2 * alpha_m * s + w_m^2)`
/// via Bilinear TDF-II (~24 FLOPs/sample for `M = 4`): zero DC attenuation (`Z_m(0) = 0`),
/// strictly positive-real (`Re(Z_m) >= 0`), and folds `(r_zin_inst, p_zin_hist)` directly
/// into `r_tot` and `p_eq` with zero unit-delay lag.
#[derive(Clone, Copy)]
pub struct InLoopZin<const M: usize> {
    r_inst: f64,
    b0: [f64; M],
    a1: [f64; M],
    a2: [f64; M],
    s1: [f64; M],
    s2: [f64; M],
}

impl<const M: usize> Default for InLoopZin<M> {
    fn default() -> Self {
        Self {
            r_inst: 0.0,
            b0: [0.0; M],
            a1: [0.0; M],
            a2: [0.0; M],
            s1: [0.0; M],
            s2: [0.0; M],
        }
    }
}

impl<const M: usize> InLoopZin<M> {
    #[inline]
    pub fn reset(&mut self) {
        self.s1 = [0.0; M];
        self.s2 = [0.0; M];
    }

    #[inline]
    pub fn set_mode(&mut self, k: usize, fs: f64, f_hz: f64, q: f64, r_peak: f64) {
        let ct = 2.0 * fs.max(8_000.0);
        let w = TWO_PI * f_hz.clamp(60.0, 0.42 * fs);
        let alpha = 0.5 * w / q.max(1.0);
        let d0 = ct * ct + 2.0 * alpha * ct + w * w;
        self.b0[k] = (2.0 * alpha * r_peak.max(0.0) * ct) / d0;
        self.a1[k] = 2.0 * (w * w - ct * ct) / d0;
        self.a2[k] = (ct * ct - 2.0 * alpha * ct + w * w) / d0;
        let mut r = 0.0;
        for j in 0..M {
            r += self.b0[j];
        }
        self.r_inst = r;
    }

    /// Smoothly interpolate 4 chromatic UNSW impedance modes for `(note_midi, f0_hz)` and
    /// update the Bilinear TDF-II coefficients. Bore modes 0..2 preserve exact `f_m / f0`
    /// bore-length ratios between anchors; cavity mode 3 interpolates directly in Hz.
    #[inline]
    fn set_from_table<const A: usize>(
        &mut self,
        table: &SaxZinTable<A>,
        fs: f64,
        note_midi: f64,
        f0_hz: f64,
        zin_mix: f64,
        q_scale: f64,
    ) {
        let anchors = &table.anchors_midi;
        let (idx0, idx1, t) = if note_midi <= anchors[0] {
            (0, 0, 0.0)
        } else if note_midi >= anchors[A - 1] {
            (A - 1, A - 1, 0.0)
        } else {
            let mut k = 0;
            while k + 1 < A && note_midi >= anchors[k + 1] {
                k += 1;
            }
            let k1 = (k + 1).min(A - 1);
            let u = ((note_midi - anchors[k]) / (anchors[k1] - anchors[k]).max(1e-6)).clamp(0.0, 1.0);
            (k, k1, u * u * (3.0 - 2.0 * u))
        };
        let f0_a0 = midi_to_hz(anchors[idx0]).max(40.0);
        let f0_a1 = midi_to_hz(anchors[idx1]).max(40.0);
        let mix = zin_mix.max(0.0);
        let m_count = M.min(4);
        for m in 0..m_count {
            let (f0_m, q0_m, r0_m) = table.modes[idx0][m];
            let (f1_m, q1_m, r1_m) = table.modes[idx1][m];
            let fm = if m < 3 {
                let ratio = (1.0 - t) * (f0_m / f0_a0) + t * (f1_m / f0_a1);
                f0_hz * ratio
            } else {
                (1.0 - t) * f0_m + t * f1_m
            };
            let qm = if m < 3 {
                (((1.0 - t) * q0_m + t * q1_m) * q_scale).max(2.5)
            } else {
                ((1.0 - t) * q0_m + t * q1_m).max(2.5)
            };
            let rm = ((1.0 - t) * r0_m + t * r1_m) * mix;
            self.set_mode(m, fs, fm, qm, rm);
        }
    }

    /// Pre-step before Citardauq Bernoulli solve: returns `(r_zin_inst, p_zin_hist)`.
    #[inline]
    pub fn predict_hist(&self) -> (f64, f64) {
        let mut p_hist = 0.0;
        for k in 0..M {
            p_hist += self.s1[k];
        }
        (self.r_inst, p_hist)
    }

    /// Post-step after solving total reed volume flow `u_tot`: advances TDF-II modal states.
    #[inline]
    pub fn update(&mut self, u_tot: f64) -> f64 {
        let mut p = 0.0;
        for k in 0..M {
            let y = self.b0[k] * u_tot + self.s1[k];
            self.s1[k] = -self.a1[k] * y + self.s2[k];
            self.s2[k] = -self.b0[k] * u_tot - self.a2[k] * y;
            p += y;
        }
        p
    }

    /// Exact Jury stability check for all `M` Lorentzian sections.
    pub fn is_jury_stable(&self) -> bool {
        for k in 0..M {
            let a1 = self.a1[k];
            let a2 = self.a2[k];
            if !a1.is_finite() || !a2.is_finite() || a2.abs() >= 1.0 || a1.abs() >= 1.0 + a2 {
                return false;
            }
        }
        true
    }
}

/// Number of chromatic register anchors for AltoSax & TenorSax shared-pole modal banks (Moonshot 6+).
const SAX_REG_ANCHORS: usize = 6;

/// End-to-end calibrated 6-register shared-pole 16-mode saxophone radiation/body resonator
/// (`tools/diff_fit/fitted_resonators.json` -> `alto_sax_e2e` & `tenor_sax_e2e`).
///
/// Zero-allocation, unconditionally Jury-stable parallel bank of 16 Bilinear
/// Transposed Direct Form II 2-pole sections with 6 chromatic register anchor residue vectors
/// smoothly crossfaded by `f0`, each normalized cleanly to 0 dB passband gain.
#[derive(Clone, Copy)]
struct SaxModalBankData {
    anchors_midi: [f64; SAX_REG_ANCHORS],
    poles: [(f64, f64); 16],
    z0: [f64; SAX_REG_ANCHORS],
    residues: [[(f64, f64); 16]; SAX_REG_ANCHORS],
}

// E2E-SAX-RESONATORS-BEGIN (generated by tools/diff_fit/fit_resonators.py --sax-only --export-sax, 6-anchor)
const ALTO_SAX_E2E_BANK: SaxModalBankData = SaxModalBankData {
    anchors_midi: [53.0, 58.0, 63.0, 67.0, 69.0, 74.0],
    poles: [
        (  251.987,  3.584),
        (  263.860,  3.568),
        (  359.149,  3.203),
        (  414.439,  3.494),
        (  649.712,  2.647),
        (  749.597,  2.804),
        (  982.673,  2.197),
        ( 1368.930,  3.809),
        ( 1571.823,  3.439),
        ( 2135.647,  5.973),
        ( 2856.960,  3.589),
        ( 3655.059,  3.596),
        ( 4471.013,  4.102),
        ( 6009.553,  4.211),
        ( 8840.025,  5.581),
        (10467.271,  3.492),
    ],
    z0: [0.170543, 0.157718, 0.153774, 0.192972, 0.219777, 0.206112],
    residues: [
        [
            ( -221.893475,    99.531769),
            (  221.855676,  -163.054385),
            (   18.626773,   -44.208914),
            (   67.371877,    67.018429),
            (  -65.880274,   -98.358295),
            (   33.800642,   -21.459035),
            (   25.113611,    90.126776),
            (  -73.561687,   125.790220),
            (  -30.465579,  -176.055980),
            (   22.158506,    62.709025),
            (   56.387208,   195.328520),
            ( -114.904957,   186.352679),
            (  257.540330,  -379.358561),
            (  -47.865792,  -231.835666),
            (  754.840062,   331.395659),
            (  284.927010,   116.319646),
        ],
        [
            (  470.126169,   106.105564),
            ( -454.088103,   -28.132103),
            (  -12.883503,    37.065885),
            ( -127.720094,    90.909174),
            ( -261.836793,  -115.521533),
            (  -28.278451,  -164.976220),
            (    3.300720,  -303.553896),
            (  216.691696,   -15.341013),
            (   21.218186,   -71.559002),
            (  129.696970,   132.682480),
            (  255.906601,   293.336199),
            ( -292.182780,   202.217759),
            (  291.862383,  -343.516119),
            (  146.425971,   203.318342),
            (  248.785868, -1009.773951),
            ( -474.808776,  -330.567534),
        ],
        [
            (  -94.247309,   210.141333),
            (  101.390051,  -259.783228),
            (   34.421076,    79.491949),
            (   60.083776,   -53.365866),
            (  103.914307,   183.038689),
            ( -449.854888,   138.344575),
            (  303.264033,  -704.269139),
            (  128.043967,    32.662276),
            (   17.022631,    16.855867),
            (  119.600796,   114.216000),
            (  240.594840,    69.916243),
            (   59.286524,   274.022121),
            (   45.980530,   -63.135474),
            (  374.501054,   338.459448),
            ( -133.819631,   109.042483),
            ( -750.734675,   260.641802),
        ],
        [
            (  -18.685236,    22.334895),
            (   -3.737563,   -34.627612),
            (  219.103127,   -57.165201),
            (  -58.448832,    41.933647),
            (  139.528035,     0.054538),
            (  -42.751398,    51.428157),
            ( -152.069719,   140.364312),
            ( -237.092706,    14.589014),
            (  261.236644,  -129.101119),
            (  188.649006,    93.676869),
            (  533.304026,     4.346150),
            ( -155.039998,  -105.802850),
            ( -125.185655,    -5.830777),
            (   -4.250601,   379.106915),
            (   90.740335,   271.856187),
            ( -413.400551,  1183.575231),
        ],
        [
            (  -20.257276,    -6.208177),
            (   13.582824,   -22.694535),
            (  265.160755,    40.133685),
            (  -48.348953,   112.326409),
            (  -15.054491,    12.518082),
            (  -69.007421,   -54.706982),
            (  -75.200601,    14.216704),
            (  -61.695232,    69.431875),
            (  -43.789000,  -117.945546),
            (   77.444002,    90.241823),
            (  100.482415,  -237.923365),
            (  -72.941265,    12.218490),
            (  -63.074814,  -165.741622),
            (  -75.857366,   406.073872),
            (   60.369126,   318.222308),
            ( -729.056402,  1049.421276),
        ],
        [
            (   -9.179167,    -8.758925),
            (   16.070560,     1.502106),
            (   30.199414,   -36.992961),
            (   37.192223,    37.333973),
            (   17.261537,    35.606167),
            (  -37.036859,    34.263397),
            (  -54.468582,    91.686936),
            ( -345.793814,   719.660431),
            ( -177.604922,  -424.351277),
            (  226.308546,    91.384091),
            (  744.074765, -1236.329185),
            (  123.121083,   311.682221),
            (   23.757329,   849.268170),
            (  -58.550853,  -345.542238),
            ( -127.936233,    34.332381),
            ( -971.940344,   165.602395),
        ],
    ],
};

const TENOR_SAX_E2E_BANK: SaxModalBankData = SaxModalBankData {
    anchors_midi: [48.0, 53.0, 58.0, 63.0, 68.0, 73.0],
    poles: [
        (  251.476,  2.700),
        (  267.156,  3.321),
        (  381.841,  3.588),
        (  445.995,  3.029),
        (  548.044,  3.593),
        (  636.251,  2.739),
        (  949.412,  2.399),
        ( 1214.503,  5.783),
        ( 1731.684,  3.907),
        ( 2152.640,  2.173),
        ( 2880.018,  4.849),
        ( 3516.175,  3.286),
        ( 5148.068,  3.801),
        ( 7385.155,  4.446),
        ( 8160.869,  8.339),
        ( 9206.486,  8.477),
    ],
    z0: [0.260431, 0.259767, 0.308241, 0.323993, 0.262372, 0.278720],
    residues: [
        [
            ( -111.840338,   587.851693),
            ( -111.113638,  -563.267931),
            ( -179.238579,   -50.015402),
            (  378.509911,  -499.911752),
            (   71.324623,   111.519216),
            (  117.138594,    33.088616),
            (   69.837204,    55.563449),
            (   29.370090,    24.686103),
            (  120.283867,   220.757764),
            ( -450.184648,   -85.753128),
            (  -42.084046,   157.473956),
            (  235.283649,    -5.090427),
            (    3.334288,   679.495525),
            ( -488.662348,   296.870318),
            (  167.309549,   484.446958),
            (  613.757977,  -614.212590),
        ],
        [
            ( -179.213501,   206.460666),
            (  109.215437,  -227.191652),
            (   22.493309,   153.420031),
            (   88.254962,  -130.423008),
            (  100.775979,   -12.546621),
            ( -117.311041,  -155.199334),
            (  -55.451283,   -28.397636),
            (  161.030686,   -36.943352),
            (   67.126734,   202.412464),
            ( -460.571942,   -90.916054),
            (  -48.111495,   183.064146),
            (  225.075382,  -558.922810),
            (  113.315083,   306.023128),
            ( -455.143316,   535.035043),
            ( -309.731954,   297.481086),
            (  354.310028,   -15.668690),
        ],
        [
            ( -207.568780,   137.285475),
            (  175.454796,  -108.226670),
            (   -1.221206,   299.064693),
            ( -516.164205,  -271.395257),
            (  412.536836,  -425.457926),
            (  120.248079,   108.235720),
            (   20.010490,    -6.295096),
            (   92.755238,   109.836041),
            (   65.343231,   234.955087),
            ( -517.128255,   173.724602),
            (  -47.562529,    37.495673),
            (    6.797842,  -731.272322),
            (   45.605124,   267.745224),
            ( -435.967686,   735.426941),
            (   90.310275,   739.995999),
            (  591.082550,  -497.200691),
        ],
        [
            (  -33.626154,   347.352788),
            (  -53.628874,  -245.920522),
            (   77.012386,   485.813599),
            ( -894.463096,  -232.148922),
            (   27.405878,  -792.267638),
            (  429.212379,   -70.477501),
            (   89.841428,  -171.628881),
            (   43.349386,    49.168304),
            (   96.561477,    70.613918),
            ( -686.331479,   -44.519261),
            (  254.232891,   -42.745261),
            (   92.564579,  -264.254901),
            ( -203.852552,   394.991433),
            (  -67.946058,   500.867835),
            (   70.350668,    42.569227),
            (  111.510999,  -421.072951),
        ],
        [
            ( -188.584088,    36.541484),
            (  151.005301,  -124.120798),
            (  312.238375,    65.848988),
            ( -267.657975,    20.557311),
            (  108.795136,    17.480002),
            (   48.166882,  -121.083815),
            (  161.215708,    92.256174),
            (   53.140026,   104.372182),
            (  298.797663,   -68.900660),
            ( -302.510065,   198.783084),
            (  103.400005,    76.508196),
            (   85.085723,   226.271558),
            (  163.899545,   419.536086),
            (   91.326370,   418.744056),
            (   90.972567,    -3.378394),
            (  140.377442,  -228.082503),
        ],
        [
            ( -212.667964,   164.189237),
            (   90.689045,  -163.966729),
            (  -68.842880,    91.772887),
            ( -104.370380,  -259.007291),
            (  101.539735,  -218.119129),
            (  322.702808,   104.939097),
            (   33.180986,   418.328525),
            (   95.994946,   -72.053098),
            (  217.989891,   457.581811),
            ( -452.408201,  -174.915483),
            (  176.898324,   171.806161),
            (  358.914498,   432.421324),
            (  177.711951,   437.173025),
            (  357.147728,   496.687747),
            (  121.391178,     3.349731),
            (  501.908544,  -726.729599),
        ],
    ],
};
// E2E-SAX-RESONATORS-END

#[derive(Clone, Copy)]
pub struct AltoSaxIowaResonator {
    bank: SaxModalBankData,
    a1: [f64; 16],
    a2: [f64; 16],
    z0_reg: [f64; SAX_REG_ANCHORS],
    b0_reg: [[f64; 16]; SAX_REG_ANCHORS],
    b1_reg: [[f64; 16]; SAX_REG_ANCHORS],
    b2_reg: [[f64; 16]; SAX_REG_ANCHORS],
    w_cur: [f64; SAX_REG_ANCHORS],
    w_tgt: [f64; SAX_REG_ANCHORS],
    w_slew: f64,
    z0_cur: f64,
    b0_cur: [f64; 16],
    b1_cur: [f64; 16],
    b2_cur: [f64; 16],
    s1: [f64; 16],
    s2: [f64; 16],
}

impl AltoSaxIowaResonator {
    fn from_bank(bank: SaxModalBankData, fs: f64) -> Self {
        let mut w_init = [0.0; SAX_REG_ANCHORS];
        w_init[SAX_REG_ANCHORS / 2] = 1.0;
        let mut r = Self {
            bank,
            a1: [0.0; 16],
            a2: [0.0; 16],
            z0_reg: [1.0; SAX_REG_ANCHORS],
            b0_reg: [[0.0; 16]; SAX_REG_ANCHORS],
            b1_reg: [[0.0; 16]; SAX_REG_ANCHORS],
            b2_reg: [[0.0; 16]; SAX_REG_ANCHORS],
            w_cur: w_init,
            w_tgt: w_init,
            w_slew: 1.0 - (-1.0 / (0.015 * fs.max(8_000.0))).exp(),
            z0_cur: 1.0,
            b0_cur: [0.0; 16],
            b1_cur: [0.0; 16],
            b2_cur: [0.0; 16],
            s1: [0.0; 16],
            s2: [0.0; 16],
        };
        r.rebuild(fs, 1.0);
        r
    }

    pub fn new(fs: f64) -> Self {
        Self::from_bank(ALTO_SAX_E2E_BANK, fs)
    }

    pub fn new_tenor(fs: f64) -> Self {
        Self::from_bank(TENOR_SAX_E2E_BANK, fs)
    }

    #[inline]
    pub fn reset(&mut self) {
        self.s1 = [0.0; 16];
        self.s2 = [0.0; 16];
    }

    #[inline]
    fn weights_for_f0(&self, f0_hz: f64) -> [f64; SAX_REG_ANCHORS] {
        let m = 69.0 + 12.0 * (f0_hz.max(30.0) / 440.0).log2();
        let anchors = self.bank.anchors_midi;
        let mut w = [0.0; SAX_REG_ANCHORS];
        if m <= anchors[0] {
            w[0] = 1.0;
            return w;
        }
        for k in 0..(SAX_REG_ANCHORS - 1) {
            if m < anchors[k + 1] {
                let u = ((m - anchors[k]) / (anchors[k + 1] - anchors[k]).max(1e-6)).clamp(0.0, 1.0);
                let t = u * u * (3.0 - 2.0 * u);
                w[k] = 1.0 - t;
                w[k + 1] = t;
                return w;
            }
        }
        w[SAX_REG_ANCHORS - 1] = 1.0;
        w
    }

    #[inline]
    fn refresh_cur(&mut self) {
        let mut z0 = 0.0;
        for reg in 0..SAX_REG_ANCHORS {
            z0 += self.w_cur[reg] * self.z0_reg[reg];
        }
        self.z0_cur = z0;
        for i in 0..16 {
            let (mut b0, mut b1, mut b2) = (0.0, 0.0, 0.0);
            for reg in 0..SAX_REG_ANCHORS {
                let wr = self.w_cur[reg];
                if wr != 0.0 {
                    b0 += wr * self.b0_reg[reg][i];
                    b1 += wr * self.b1_reg[reg][i];
                    b2 += wr * self.b2_reg[reg][i];
                }
            }
            self.b0_cur[i] = b0;
            self.b1_cur[i] = b1;
            self.b2_cur[i] = b2;
        }
    }

    #[inline]
    pub fn set_f0(&mut self, f0_hz: f64, slew: f64) {
        let tgt = self.weights_for_f0(f0_hz);
        self.w_tgt = tgt;
        if slew >= 0.999 {
            self.w_cur = tgt;
            self.refresh_cur();
        }
    }

    pub fn rebuild(&mut self, fs: f64, scale: f64) {
        let fs = if fs.is_finite() { fs.max(8_000.0) } else { 48_000.0 };
        self.w_slew = 1.0 - (-1.0 / (0.015 * fs)).exp();
        let scale = scale.clamp(0.5, 2.0);
        let ct = 2.0 * fs;
        for (i, &(f_hz, q)) in self.bank.poles.iter().enumerate() {
            let f_i = (f_hz * scale).clamp(100.0, 0.45 * fs);
            let q_i = q.max(0.5);
            let alpha = std::f64::consts::PI * f_i / q_i;
            let omega = TWO_PI * f_i;
            let s2 = alpha * alpha + omega * omega;
            let r_scale = f_i / f_hz.max(1.0);
            let d0 = ct * ct + 2.0 * alpha * ct + s2;
            self.a1[i] = 2.0 * (s2 - ct * ct) / d0;
            self.a2[i] = (ct * ct - 2.0 * alpha * ct + s2) / d0;
            for reg in 0..SAX_REG_ANCHORS {
                let (res_re, res_im) = self.bank.residues[reg][i];
                let a_re = res_re * r_scale;
                let b_im = res_im * r_scale;
                let gamma = a_re * alpha - b_im * omega;
                self.b0_reg[reg][i] = 2.0 * (a_re * ct + gamma) / d0;
                self.b1_reg[reg][i] = 4.0 * gamma / d0;
                self.b2_reg[reg][i] = 2.0 * (gamma - a_re * ct) / d0;
            }
        }
        // Normalize each register anchor cleanly to 0 dB passband RMS gain across [340..3600 Hz]
        const N_PB: usize = 32;
        for reg in 0..SAX_REG_ANCHORS {
            self.z0_reg[reg] = self.bank.z0[reg];
            let mut sum_sq = 0.0;
            for k in 0..N_PB {
                let f = 340.0 * (3600.0_f64 / 340.0).powf(k as f64 / (N_PB - 1) as f64);
                let h = self.raw_mag_reg(fs, f, reg);
                sum_sq += h * h;
            }
            let rms_pb = (sum_sq / N_PB as f64).sqrt();
            let norm = if rms_pb > 1e-9 { 1.0 / rms_pb } else { 1.0 };
            self.z0_reg[reg] *= norm;
            for i in 0..16 {
                self.b0_reg[reg][i] *= norm;
                self.b1_reg[reg][i] *= norm;
                self.b2_reg[reg][i] *= norm;
            }
        }
        self.refresh_cur();
    }

    fn raw_mag_reg(&self, fs: f64, freq_hz: f64, reg: usize) -> f64 {
        let w = TWO_PI * freq_hz.clamp(1.0, 0.49 * fs) / fs;
        let (s1, c1) = w.sin_cos();
        let (s2, c2) = (2.0 * w).sin_cos();
        let mut h_re = self.z0_reg[reg];
        let mut h_im = 0.0;
        for i in 0..16 {
            let n_re = self.b0_reg[reg][i] + self.b1_reg[reg][i] * c1 + self.b2_reg[reg][i] * c2;
            let n_im = -(self.b1_reg[reg][i] * s1 + self.b2_reg[reg][i] * s2);
            let d_re = 1.0 + self.a1[i] * c1 + self.a2[i] * c2;
            let d_im = -(self.a1[i] * s1 + self.a2[i] * s2);
            let d2 = (d_re * d_re + d_im * d_im).max(1e-24);
            h_re += (n_re * d_re + n_im * d_im) / d2;
            h_im += (n_im * d_re - n_re * d_im) / d2;
        }
        (h_re * h_re + h_im * h_im).sqrt()
    }

    /// Current interpolated discrete-time magnitude `|H(e^{jw})|` at `freq_hz`.
    pub fn mag_at(&self, fs: f64, freq_hz: f64) -> f64 {
        let w = TWO_PI * freq_hz.clamp(1.0, 0.49 * fs) / fs;
        let (s1, c1) = w.sin_cos();
        let (s2, c2) = (2.0 * w).sin_cos();
        let mut h_re = self.z0_cur;
        let mut h_im = 0.0;
        for i in 0..16 {
            let n_re = self.b0_cur[i] + self.b1_cur[i] * c1 + self.b2_cur[i] * c2;
            let n_im = -(self.b1_cur[i] * s1 + self.b2_cur[i] * s2);
            let d_re = 1.0 + self.a1[i] * c1 + self.a2[i] * c2;
            let d_im = -(self.a1[i] * s1 + self.a2[i] * s2);
            let d2 = (d_re * d_re + d_im * d_im).max(1e-24);
            h_re += (n_re * d_re + n_im * d_im) / d2;
            h_im += (n_im * d_re - n_re * d_im) / d2;
        }
        (h_re * h_re + h_im * h_im).sqrt()
    }

    /// Exact Jury stability check for all 16 second-order sections.
    pub fn is_jury_stable(&self) -> bool {
        for i in 0..16 {
            let a1 = self.a1[i];
            let a2 = self.a2[i];
            if !a1.is_finite() || !a2.is_finite() || a2.abs() >= 1.0 || a1.abs() >= 1.0 + a2 {
                return false;
            }
        }
        true
    }

    #[inline]
    pub fn process(&mut self, x: f64) -> f64 {
        // CHIMERAX #3: per-sample input-side modal gain slew on register crossfades
        // (shared poles a1/a2 remain fixed so ringing tails never step-click on rapid pitch shifts).
        let mut diff = 0.0;
        for r in 0..SAX_REG_ANCHORS {
            diff += (self.w_tgt[r] - self.w_cur[r]).abs();
        }
        if diff > 1e-7 {
            let s = self.w_slew;
            let mut sum = 0.0;
            for r in 0..SAX_REG_ANCHORS {
                self.w_cur[r] += s * (self.w_tgt[r] - self.w_cur[r]);
                sum += self.w_cur[r];
            }
            if sum > 1e-12 {
                let inv = 1.0 / sum;
                for r in 0..SAX_REG_ANCHORS {
                    self.w_cur[r] *= inv;
                }
            }
            self.refresh_cur();
        }
        let mut acc = self.z0_cur * x;
        for i in 0..16 {
            let y = self.b0_cur[i] * x + self.s1[i];
            self.s1[i] = self.b1_cur[i] * x - self.a1[i] * y + self.s2[i];
            self.s2[i] = self.b2_cur[i] * x - self.a2[i] * y;
            acc += y;
        }
        acc
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BoreType {
    Cylindrical,
    Conical,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReedType {
    SingleReed,
    DoubleReed,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ReedKind {
    // Clarinets (3)
    BbClarinet,
    EbClarinet,
    BassClarinet,
    // Saxophones (4)
    SopranoSax,
    AltoSax,
    TenorSax,
    BaritoneSax,
    // Double Reeds (4)
    Oboe,
    EnglishHorn,
    Bassoon,
    Contrabassoon,
}

#[derive(Clone, Copy, Debug)]
pub struct ReedAcoustics {
    pub bore: BoreType,
    pub reed: ReedType,
    pub reed_f_hz: f64,
    pub reed_q: f64,
    pub p_close: f64,
    pub zeta: f64,
    pub lay_eps: f64,
    pub slit_gamma: f64,
    pub r_vortex: f64,
    pub g_ref: f64,
    pub visco_fc: f64,
    pub bell_fc: f64,
    pub cone_ap_a: f64,
    pub dc_loop_hz: f64,
    pub rad_hp_hz: f64,
    pub pad_click_hz: f64,
    pub f1: (f64, f64, f64),
    pub f2: (f64, f64, f64),
    pub f3_shelf: (f64, f64, f64),
    pub note_min: f64,
    pub note_max: f64,
    pub break_note: f64,
}

impl ReedKind {
    pub fn name(self) -> &'static str {
        match self {
            Self::BbClarinet => "bb_clarinet",
            Self::EbClarinet => "eb_clarinet",
            Self::BassClarinet => "bass_clarinet",
            Self::SopranoSax => "soprano_sax",
            Self::AltoSax => "alto_sax",
            Self::TenorSax => "tenor_sax",
            Self::BaritoneSax => "baritone_sax",
            Self::Oboe => "oboe",
            Self::EnglishHorn => "english_horn",
            Self::Bassoon => "bassoon",
            Self::Contrabassoon => "contrabassoon",
        }
    }

    pub fn spec(self) -> ReedAcoustics {
        match self {
            Self::BbClarinet => ReedAcoustics {
                bore: BoreType::Cylindrical, reed: ReedType::SingleReed,
                reed_f_hz: 2800.0, reed_q: 1.18, p_close: 1.00, zeta: 0.56, lay_eps: 0.10,
                slit_gamma: 1.00, r_vortex: 0.00, g_ref: 0.962, visco_fc: 7800.0, bell_fc: 1750.0,
                cone_ap_a: 0.0, dc_loop_hz: 10.0, rad_hp_hz: 350.0, pad_click_hz: 520.0,
                f1: (820.0, 1.50, -10.5), f2: (1730.0, 2.95, 5.8), f3_shelf: (2400.0, 0.70, -4.3),
                note_min: 50.0, note_max: 92.0, break_note: 69.0,
            },
            Self::EbClarinet => ReedAcoustics {
                bore: BoreType::Cylindrical, reed: ReedType::SingleReed,
                reed_f_hz: 3400.0, reed_q: 1.25, p_close: 1.00, zeta: 0.58, lay_eps: 0.09,
                slit_gamma: 1.00, r_vortex: 0.00, g_ref: 0.962, visco_fc: 9400.0, bell_fc: 2100.0,
                cone_ap_a: 0.0, dc_loop_hz: 24.0, rad_hp_hz: 450.0, pad_click_hz: 640.0,
                f1: (1080.0, 1.50, -9.5), f2: (2280.0, 2.85, 6.2), f3_shelf: (3200.0, 0.70, -3.5),
                note_min: 55.0, note_max: 96.0, break_note: 74.0,
            },
            Self::BassClarinet => ReedAcoustics {
                bore: BoreType::Cylindrical, reed: ReedType::SingleReed,
                reed_f_hz: 1520.0, reed_q: 1.22, p_close: 0.98, zeta: 0.58, lay_eps: 0.11,
                slit_gamma: 1.00, r_vortex: 0.00, g_ref: 0.966, visco_fc: 7200.0, bell_fc: 1500.0,
                cone_ap_a: 0.0, dc_loop_hz: 12.0, rad_hp_hz: 270.0, pad_click_hz: 340.0,
                f1: (360.0, 0.70, -13.0), f2: (760.0, 1.75, 5.5), f3_shelf: (1800.0, 0.70, 5.0),
                note_min: 34.0, note_max: 77.0, break_note: 76.0,
            },
            Self::SopranoSax => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::SingleReed,
                reed_f_hz: 3100.0, reed_q: 2.1, p_close: 1.05, zeta: 0.70, lay_eps: 0.10,
                slit_gamma: 1.00, r_vortex: 0.04, g_ref: 0.965, visco_fc: 8400.0, bell_fc: 2400.0,
                cone_ap_a: -0.36, dc_loop_hz: 22.0, rad_hp_hz: 200.0, pad_click_hz: 560.0,
                f1: (980.0, 1.73, -8.0), f2: (1890.0, 1.25, 7.0), f3_shelf: (3250.0, 0.70, -5.5),
                note_min: 56.0, note_max: 88.0, break_note: 0.0,
            },
            Self::AltoSax => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::SingleReed,
                reed_f_hz: 2450.0, reed_q: 2.0, p_close: 1.00, zeta: 0.76, lay_eps: 0.11,
                slit_gamma: 1.00, r_vortex: 0.04, g_ref: 0.968, visco_fc: 7000.0, bell_fc: 1800.0,
                cone_ap_a: -0.46, dc_loop_hz: 18.0, rad_hp_hz: 165.0, pad_click_hz: 460.0,
                f1: (920.0, 3.80, -10.8), f2: (1510.0, 0.80, 2.1), f3_shelf: (2962.0, 0.70, -4.5),
                note_min: 49.0, note_max: 81.0, break_note: 0.0,
            },
            Self::TenorSax => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::SingleReed,
                reed_f_hz: 1950.0, reed_q: 1.9, p_close: 0.98, zeta: 0.76, lay_eps: 0.12,
                slit_gamma: 1.00, r_vortex: 0.04, g_ref: 0.970, visco_fc: 7200.0, bell_fc: 1950.0,
                cone_ap_a: -0.52, dc_loop_hz: 15.0, rad_hp_hz: 55.0, pad_click_hz: 380.0,
                f1: (770.0, 3.20, -3.5), f2: (1290.0, 1.57, 4.0), f3_shelf: (3600.0, 0.70, -2.5),
                note_min: 44.0, note_max: 76.0, break_note: 0.0,
            },
            Self::BaritoneSax => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::SingleReed,
                reed_f_hz: 1450.0, reed_q: 1.8, p_close: 0.95, zeta: 0.78, lay_eps: 0.13,
                slit_gamma: 1.00, r_vortex: 0.05, g_ref: 0.972, visco_fc: 5400.0, bell_fc: 1200.0,
                cone_ap_a: -0.62, dc_loop_hz: 12.0, rad_hp_hz: 120.0, pad_click_hz: 290.0,
                f1: (660.0, 1.35, -8.5), f2: (1540.0, 3.00, 10.2), f3_shelf: (2600.0, 0.70, 0.5),
                note_min: 36.0, note_max: 69.0, break_note: 0.0,
            },
            Self::Oboe => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::DoubleReed,
                reed_f_hz: 2722.6, reed_q: 2.53, p_close: 1.012, zeta: 1.145, lay_eps: 0.015,
                slit_gamma: 1.107, r_vortex: 0.010, g_ref: 0.9702, visco_fc: 12776.0, bell_fc: 1952.0,
                cone_ap_a: -0.181, dc_loop_hz: 24.0, rad_hp_hz: 467.1, pad_click_hz: 620.0,
                f1: (764.7, 3.00, -16.0), f2: (592.0, 2.88, 16.0), f3_shelf: (4246.2, 0.655, 8.73),
                note_min: 58.0, note_max: 91.0, break_note: 0.0,
            },
            Self::EnglishHorn => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::DoubleReed,
                reed_f_hz: 2727.5, reed_q: 1.52, p_close: 1.043, zeta: 1.180, lay_eps: 0.026,
                slit_gamma: 1.160, r_vortex: 0.020, g_ref: 0.9754, visco_fc: 9856.0, bell_fc: 2534.8,
                cone_ap_a: -0.700, dc_loop_hz: 20.0, rad_hp_hz: 301.2, pad_click_hz: 500.0,
                f1: (1386.2, 2.49, -12.17), f2: (1691.2, 3.00, 8.32), f3_shelf: (2460.9, 0.950, -15.55),
                note_min: 52.0, note_max: 84.0, break_note: 0.0,
            },
            Self::Bassoon => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::DoubleReed,
                reed_f_hz: 800.0, reed_q: 1.99, p_close: 1.020, zeta: 1.191, lay_eps: 0.038,
                slit_gamma: 1.181, r_vortex: 0.051, g_ref: 0.9732, visco_fc: 2200.0, bell_fc: 1485.6,
                cone_ap_a: -0.758, dc_loop_hz: 12.0, rad_hp_hz: 194.6, pad_click_hz: 320.0,
                f1: (767.4, 2.88, -7.28), f2: (566.4, 3.00, 16.0), f3_shelf: (2364.4, 0.866, 8.30),
                note_min: 34.0, note_max: 75.0, break_note: 0.0,
            },
            Self::Contrabassoon => ReedAcoustics {
                bore: BoreType::Conical, reed: ReedType::DoubleReed,
                reed_f_hz: 658.0, reed_q: 2.00, p_close: 1.020, zeta: 1.200, lay_eps: 0.015,
                slit_gamma: 1.094, r_vortex: 0.020, g_ref: 0.9688, visco_fc: 4029.0, bell_fc: 2391.0,
                cone_ap_a: -0.352, dc_loop_hz: 8.0, rad_hp_hz: 96.1, pad_click_hz: 220.0,
                f1: (302.1, 0.60, 13.08), f2: (862.7, 2.80, -12.57), f3_shelf: (1392.0, 0.850, 13.20),
                note_min: 22.0, note_max: 58.0, break_note: 0.0,
            },
        }
    }
}

// FIT-BEGIN (generated by the fitting scripts; indices as in `tune_x`)
fn fitted(kind: ReedKind) -> &'static [(usize, f64)] {
    match kind {
        ReedKind::BbClarinet => &[(0, 282.3), (1, 3.5), (2, 5.64), (3, 578.4), (4, 0.87), (5, 5.05), (6, 481.8), (7, 0.5), (8, -1.71), (9, 2428.2), (10, 2.66), (11, 2.21), (12, 4753.9), (13, 1.42), (14, 15.78), (15, 10194.0), (16, 0.5), (17, -11.51), (18, 1500.0), (19, 18.38), (20, -2.28), (21, 0.006325543355272477), (22, -1.2402369475802593), (26, 0.3587747621839646), (28, -6.106694649446677), (29, 0.03), (45, 0.4209106116057294)],
        ReedKind::EbClarinet => &[(0, 376.81404000000003), (1, 3.5), (2, 5.64), (3, 772.04832), (4, 0.87), (5, 5.05), (6, 643.10664), (7, 0.5), (8, -1.71), (9, 3241.1613599999996), (10, 2.66), (11, 2.21), (12, 6345.505719999999), (13, 1.42), (14, 15.78), (15, 13606.9512), (16, 0.5), (17, -11.51), (18, 1500.0), (19, 18.38), (20, -2.28), (21, 0.006325543355272477), (22, -1.2402369475802593), (26, 0.3587747621839646), (28, -6.106694649446677), (29, 0.03), (45, 0.4209106116057294)],
        ReedKind::BassClarinet => &[(0, 114.8), (1, 1.48), (2, -3.18), (3, 578.4), (4, 2.2), (5, 2.6), (6, 832.8), (7, 2.2), (8, -2.07), (9, 1514.3), (10, 1.43), (11, -3.4), (12, 2226.6), (13, 2.2), (14, 0.64), (15, 10194.0), (16, 2.2), (17, -0.12), (18, 1500.0), (19, 13.25), (20, 3.48), (21, 0.002275), (22, -18.405362333526895), (25, 0.75), (26, 0.10234025684087095), (28, -2.9618299199160165), (30, 0.7), (45, -3.20711040535002), (54, -23.326343614110503), (55, 0.0)],
        ReedKind::SopranoSax => &[(0, 294.6), (1, 1.18), (2, 16.0), (3, 384.7), (4, 0.82), (5, 3.59), (6, 1550.2), (7, 2.2), (8, 8.43), (9, 3105.6), (10, 2.2), (11, 0.44), (12, 4884.0), (13, 2.2), (14, 9.79), (15, 8366.9), (16, 1.36), (17, -10.31), (18, 1500.0), (19, -1.05), (20, 8.96), (21, 0.009075), (22, 16.20550773946518), (23, 6.0), (24, 180.0), (25, 0.75), (26, 0.19742728156123276), (27, 0.47), (28, 2.6505608009630635), (29, 0.03), (34, -3.0), (35, 1.0), (36, 1.5764), (37, 1578.565), (38, 0.8172), (39, 0.4306), (42, 2588.4012), (43, 2.5496), (45, -1.7271329814769012)],
        ReedKind::AltoSax => &[(0, 221.7), (1, 0.904), (2, 0.0), (3, 448.4), (4, 0.904), (5, 2.2), (6, 906.9), (7, 0.904), (8, -0.8), (9, 1833.9), (10, 0.904), (11, -1.0), (12, 3708.7), (13, 0.904), (14, 0.5), (15, 7500.0), (16, 0.904), (17, -1.5), (18, 1500.0), (19, 2.5), (20, -5.22), (21, 0.023394), (22, -17.64763945499221), (23, 7.0), (24, 42.0), (25, 0.95), (26, 0.18901398153121068), (27, 0.56), (28, -1.5), (32, 1.0), (33, 0.6211), (34, -2.0), (35, 0.875), (36, 1.92), (37, 930.0), (38, 0.9174), (39, 0.385), (42, 2050.0), (43, 1.55), (45, 5.76276739026092), (46, 0.0), (48, 0.7311), (49, 1.0), (50, 0.0), (51, 0.393), (53, 1.0), (54, 0.0), (55, 0.0), (56, 1.15)],
        ReedKind::TenorSax => &[(0, 170.0), (1, 0.829), (2, -2.9), (3, 355.9), (4, 0.829), (5, 3.4), (6, 820.0), (7, 0.829), (8, 0.7), (9, 1633.8), (10, 0.829), (11, 0.8), (12, 3500.5), (13, 0.829), (14, 2.0), (15, 7500.0), (16, 0.829), (17, -1.5), (18, 1500.0), (19, 30.0), (20, 1.32), (21, 0.0102), (22, -8.0), (23, 6.0), (25, 0.95), (26, 0.156), (27, 0.47), (28, -10.2), (32, 1.0), (33, 0.6138), (34, -4.5), (36, 1.2271), (37, 640.0), (38, 0.9916), (39, 0.36), (42, 7332.934), (43, 0.8203), (44, 0.0), (45, -2.7886780424804978), (46, 0.0), (48, 0.863), (49, 1.2931), (50, 0.0331), (51, 1.5084), (53, 2.2106), (54, -32.0), (55, 0.0), (56, 1.5)],
        ReedKind::BaritoneSax => &[(0, 114.8), (1, 0.5), (2, -8.29), (3, 458.7), (4, 2.2), (5, 8.43), (6, 749.6), (7, 2.2), (8, -8.84), (9, 1864.5), (10, 0.81), (11, 16.0), (12, 4675.5), (13, 0.5), (14, -4.05), (15, 4144.6), (16, 2.2), (17, -5.65), (18, 1500.0), (19, -9.88), (20, -5.73), (21, 0.000339), (22, 40.0), (23, 6.0), (25, 0.95), (26, 0.21104821524395817), (27, 0.6296), (28, 0.6301802772901308), (29, 0.004), (30, 0.3), (34, -6.0), (35, 0.8848), (38, 0.7), (39, 0.4257), (42, 1699.6285), (43, 2.0401), (44, 1.5), (45, -5.123739149627588)],
        ReedKind::Oboe => &[(0, 372.9), (1, 1.074), (2, 8.27), (3, 679.7), (4, 1.074), (5, 1.12), (6, 1238.8), (7, 1.074), (8, 12.28), (9, 2257.8), (10, 1.074), (11, 15.0), (12, 4115.0), (13, 1.074), (14, -2.35), (15, 7500.0), (16, 1.074), (17, -3.29), (18, 1500.0), (19, 5.44), (20, 9.0), (21, 0.030153), (22, 13.16457011955142), (23, 35.0), (26, 0.21736833863517166), (27, 0.6667), (28, -2.3019967587744428), (32, 1.0), (33, 1.0), (34, -21.0), (35, 1.1251), (36, 1.0), (37, 965.3407), (38, 0.9391), (39, 0.395), (42, 6015.1043), (43, 2.5027), (45, -4.853005978618617), (46, 0.0), (48, 0.4939), (49, 1.0), (50, 0.0293), (51, 1.0), (53, 1.0), (54, 0.0), (55, 0.0), (56, 1.0)],
        ReedKind::EnglishHorn => &[(0, 263.7), (1, 0.955), (2, 2.13), (3, 515.1), (4, 0.955), (5, 2.87), (6, 1006.2), (7, 0.955), (8, 11.98), (9, 1965.5), (10, 0.955), (11, 3.83), (12, 3839.5), (13, 0.955), (14, -10.8), (15, 7500.0), (16, 0.955), (17, -7.6), (18, 1500.0), (19, 5.58), (20, 9.0), (21, 0.033912), (22, 8.915958005791394), (23, 6.0), (26, 0.09650466386952664), (27, 0.47), (28, -0.9254057849098245), (32, 0.8608), (33, 1.0), (34, -21.0), (35, 0.9617), (36, 1.2586), (37, 908.1818), (38, 0.868), (39, 0.36), (42, 6015.1043), (43, 2.076), (45, -3.969968701967029), (46, 0.0), (48, 0.7856), (49, 1.0), (50, 0.0), (51, 1.0), (53, 1.0), (54, 0.0), (55, 0.0), (56, 1.5)],
        ReedKind::Bassoon => &[(0, 93.2), (1, 0.708), (2, -2.04), (3, 224.2), (4, 0.708), (5, 1.41), (6, 539.2), (7, 0.708), (8, 7.05), (9, 1296.8), (10, 0.708), (11, 0.25), (12, 3118.6), (13, 0.708), (14, -3.43), (15, 7500.0), (16, 0.708), (17, -0.9), (18, 1500.0), (19, -2.99), (20, 7.15), (21, 0.002803), (22, 7.470372534879691), (23, 60.0), (25, 0.95), (26, 0.07498307771084964), (27, 0.509), (28, -1.6185136277099703), (32, 1.7451), (33, 0.7676), (36, 0.9889), (37, 562.4953), (38, 0.94), (39, 0.4485), (42, 1280.7568), (44, 0.0), (45, -4.1878178556888574), (46, 0.0), (48, 0.7311), (49, 1.0), (50, 0.0), (51, 1.0), (53, 1.0), (54, -19.6), (55, -2.7828956893068195), (56, 1.5)],
        ReedKind::Contrabassoon => &[(0, 46.6), (1, 0.597), (2, -4.13), (3, 128.8), (4, 0.597), (5, -4.59), (6, 355.8), (7, 0.597), (8, 10.61), (9, 982.8), (10, 0.597), (11, -0.98), (12, 2714.9), (13, 0.597), (14, -5.87), (15, 7500.0), (16, 0.597), (17, 2.08), (18, 1500.0), (19, 12.71), (20, 5.64), (21, 0.007353), (22, 6.7407856235666435), (23, 12.0), (25, 0.95), (26, 0.1754801222548353), (27, 0.5423), (28, -5.5499811652268445), (32, 1.0), (33, 1.0), (34, -17.0), (35, 1.081), (36, 1.0034), (37, 373.0617), (38, 0.9), (39, 0.4264), (42, 1277.7615), (43, 2.8793), (44, 1.5), (45, -4.487604179823372), (46, 0.0), (48, 0.0), (49, 1.0), (50, 0.0), (51, 1.0), (53, 1.0), (54, -19.0), (55, 0.0), (56, 1.8)],
        #[allow(unreachable_patterns)]
        _ => &[],
    }
}
// FIT-END

const NX: usize = 60;

/// Per-instrument fitted voicing (v2). Layout:
///  0..18  six radiation sections (Hz, Q, dB): open-hole lattice, bell and body colouring
///  18..21 dynamic shelf: corner Hz, dB per unit expression, dB per octave of register
///  21,22  turbulence noise amplitude, its dB per unit expression
///  23..26 attack ms (hard tongue, breath), starting mouth pressure
///  26     lateral stereo field level   27 spare
///  28     level dB per unit expression 29 tongue burst   30,31 spare
fn tune_x(kind: ReedKind) -> [f64; NX] {
    let mut x = [0.0; NX];
    for i in 0..6 {
        x[3 * i] = 300.0 * 2f64.powi(i as i32);
        x[3 * i + 1] = 1.4;
    }
    x[18] = 2000.0;
    let s = kind.spec();
    let (ah, as_, e0) = if s.bore == BoreType::Cylindrical { (95.0, 380.0, 0.02) } else { (18.0, 98.0, 0.05) };
    x[23] = ah;
    x[24] = as_;
    x[25] = e0 * 0.0 + 0.6;
    x[31] = 0.12;
    x[32] = if kind == ReedKind::Bassoon { 2.0 } else { 1.0 };
    x[33] = 1.0;
    x[35] = if s.bore == BoreType::Cylindrical { 1.0 } else { 0.97 };
    x[43] = 1.0;
    x[49] = 1.0;
    x[56] = 1.0;
    x[51] = 1.0;
    x[53] = 1.0;
    x[36] = 1.0;
    // cone truncation: stub frequency c / 2 x1 (Hz), stub reflection, largest share of the period
    x[37] = match kind {
        ReedKind::SopranoSax => 1250.0,
        ReedKind::AltoSax => 880.0,
        ReedKind::TenorSax => 640.0,
        ReedKind::BaritoneSax => 440.0,
        ReedKind::Oboe => 1500.0,
        ReedKind::EnglishHorn => 1000.0,
        ReedKind::Bassoon => 520.0,
        ReedKind::Contrabassoon => 260.0,
        _ => 1000.0,
    };
    x[38] = 0.97;
    x[42] = 3.0 * x[37];
    x[39] = 0.36;
    x[34] = match kind {
        ReedKind::Contrabassoon | ReedKind::Bassoon => -10.0,
        _ => 0.0,
    };
    x[40] = if s.bore == BoreType::Cylindrical { 0.0 } else { 5.0 };
    x[41] = 3.0;
    x[27] = if s.bore == BoreType::Cylindrical { 0.86 } else { 0.70 };
    x[30] = if s.bore == BoreType::Cylindrical { 0.5 } else { 0.0 };
    for &(i, v) in fitted(kind) {
        x[i] = v;
    }
    x
}

#[derive(Clone, Copy, Debug)]
pub struct ReedParams {
    /// Blowing pressure / expression [0.0..1.0]
    pub expression: f64,
    /// Embouchure reed stiffness / brightness [0.0..1.0]
    pub embouchure: f64,
    /// Sub-tone smoky air leak [0.0..1.0] (single-reed Jazz/Clarinet breathiness)
    pub sub_tone: f64,
    /// Key-click mechanical noise [0.0..1.0]
    pub key_click: f64,
    /// Register vent / overblow [0.0..1.0] (12th on Clarinet, octave on Sax/Double Reed)
    pub overblow: f64,
    /// Vibrato rate in Hz
    pub vibrato_rate: f64,
    /// Vibrato depth in cents
    pub vibrato_depth: f64,
    /// Stochastic Flutter Tongue [0.0..1.0]
    pub flutter_tongue: f64,
    /// Stochastic Vocal Growl [0.0..1.0]
    pub growl: f64,
    /// Growl vocal pitch in Hz
    pub growl_freq: f64,
    /// Portamento / legato time in ms
    pub portamento_ms: f64,
    /// Staccato damping [0.0..1.0]
    pub staccato: f64,
    /// Smooth RMS compression [0.0..1.0]
    pub compression: f64,
    /// Concert A tuning in Hz (440.0 or 432.0)
    pub tuning_hz: f64,
    /// Live pitch bend in semitones
    pub pitch_bend: f64,
    /// 12-note microtuning cent offsets
    pub micro_tuning_cents: [f64; 12],
    /// Room ambience [0.0..1.0]
    pub ambience: f64,
    /// Room size [0.35..1.5]
    pub room_size: f64,
    /// Master volume
    pub volume: f64,
    /// Cane stiffness, 0.5 = the calibrated reed (soft .. hard)
    pub reed_strength: f64,
    /// How much reed is taken into the mouth, 0.5 = calibrated
    pub reed_position: f64,
    /// Vocal-tract resonance coupled to the reed, 0.5 = neutral
    pub throat: f64,
    /// Tongue hardness of the attack, 0.5 = calibrated
    pub tongue: f64,
    /// Turbulence (breath) noise scale, 1.0 = calibrated
    pub breath_noise: f64,
    /// Flutter rate scale, 1.0 = calibrated
    pub flutter_rate: f64,
    /// 0 = diaphragm (pressure) vibrato, 1 = jaw (pitch) vibrato
    pub vibrato_type: f64,
    pub multiphonic: f64,
    pub alt_fingering: f64,
    pub half_hole: f64,
    pub slap: f64,
    pub pad_noise: f64,
    pub bell_mute: f64,
    /// Bore / mouthpiece scale, 0.5 = calibrated
    pub bore_scale: f64,
    /// Radiation formant shift, 0.5 = calibrated
    pub formant_shift: f64,
    pub distance: f64,
    /// -1 left .. +1 right
    pub angle: f64,
    /// Stereo width scale, 1.0 = calibrated
    pub mic_spread: f64,
    /// Aftertouch: extra breath pressure
    pub pressure: f64,
    /// Per-note bend (MPE), semitones
    pub note_bend: f64,
    /// Per-note timbre (MPE), offsets the embouchure; 0.5 = neutral
    pub timbre: f64,
    /// Virtual player autonomous expression amount [0..1] (default 0.75)
    pub virtual_player: f64,
    /// Moonshot 3 causal ExciterSSM-16 micro-residual blend [0..1] (0.0 = bit-identical pure physics)
    pub exciter_ssm: f64,
}

impl Default for ReedParams {
    fn default() -> Self {
        Self {
            expression: 0.72,
            embouchure: 0.50,
            sub_tone: 0.30,
            key_click: 0.35,
            overblow: 0.0,
            vibrato_rate: 5.2,
            vibrato_depth: 0.0,
            flutter_tongue: 0.0,
            growl: 0.0,
            growl_freq: 84.0,
            portamento_ms: 10.0,
            staccato: 0.0,
            compression: 0.35,
            tuning_hz: 440.0,
            pitch_bend: 0.0,
            micro_tuning_cents: [0.0; 12],
            ambience: 0.55,
            room_size: 1.20,
            volume: 1.0,
            reed_strength: 0.5,
            reed_position: 0.5,
            throat: 0.5,
            tongue: 0.5,
            breath_noise: 1.0,
            flutter_rate: 1.0,
            vibrato_type: 1.0,
            multiphonic: 0.0,
            alt_fingering: 0.0,
            half_hole: 0.0,
            slap: 0.0,
            pad_noise: 0.35,
            bell_mute: 0.0,
            bore_scale: 0.5,
            formant_shift: 0.5,
            distance: 0.35,
            angle: 0.0,
            mic_spread: 1.0,
            pressure: 0.0,
            note_bend: 0.0,
            timbre: 0.5,
            virtual_player: 0.75,
            exciter_ssm: 0.0,
        }
    }
}

/// Slow, nonperiodic corrections by the player's jaw and diaphragm. Each
/// target has a bounded excursion. Interpolate with zero endpoint velocity
/// so that no discontinuity reaches the bore, even at a legato transition.
pub(crate) struct BreathMotion {
    rng: Rng,
    phase: f64,
    step: f64,
    from: [f64; 2],
    to: [f64; 2],
    depth: f64,
    slew: f64,
}

impl BreathMotion {
    pub(crate) fn new(seed: u64, fs: f64) -> Self {
        Self {
            rng: Rng::new(seed ^ 0x4352_414e_4552_4545),
            phase: 1.0,
            step: 0.0,
            from: [0.0; 2],
            to: [0.0; 2],
            depth: 0.0,
            slew: 1.0 - (-1.0 / (0.020 * fs)).exp(),
        }
    }

    #[inline]
    pub(crate) fn tick(&mut self, fs: f64, depth: f64) -> (f64, f64) {
        if self.phase >= 1.0 {
            self.phase -= 1.0;
            self.from = self.to;
            self.to = [self.rng.next_bipolar(), self.rng.next_bipolar()];
            self.step = (8.0 + 8.0 * self.rng.next_unipolar()) / fs;
        }
        self.depth += self.slew * (depth - self.depth);
        let a = smoothstep(self.phase);
        self.phase += self.step;
        let at = |i: usize| (self.from[i] + (self.to[i] - self.from[i]) * a) * self.depth;
        (at(0), at(1))
    }
}

/// Exact 2-pole cascaded exponential lowpass without `OnePole`'s 10 Hz cutoff floor.
/// Keeps organic player/vocal-tract drift strictly sub-5 Hz so it never injects
/// 30-200 Hz FM sideband skirts into the sub-fundamental or inter-harmonic valleys.
#[derive(Clone, Copy, Debug)]
struct SlowLp2 {
    a: f64,
    y1: f64,
    y2: f64,
}

impl SlowLp2 {
    fn new(fs: f64, fc: f64) -> Self {
        let fc = fc.clamp(0.1, fs * 0.45);
        Self {
            a: (-TWO_PI * fc / fs).exp(),
            y1: 0.0,
            y2: 0.0,
        }
    }

    #[inline]
    fn process(&mut self, x: f64) -> f64 {
        self.y1 = (1.0 - self.a) * x + self.a * self.y1;
        self.y2 = (1.0 - self.a) * self.y1 + self.a * self.y2;
        self.y2
    }

    #[inline]
    fn reset(&mut self) {
        self.y1 = 0.0;
        self.y2 = 0.0;
    }
}

/// Strictly causal, zero-allocation 8-channel physical conditioning state for `ExciterSsm16`,
/// matching `tools/diff_fit/train_exciter_ssm.py::extract_causal_features` to `< 1e-12`.
#[derive(Clone, Copy)]
struct ExciterFeatureState {
    fs: f64,
    y_prev: f64,
    p_bore: f64,
    env_sq: f64,
    fast_sq: f64,
    slow_sq: f64,
    age: f64,
    hf_sq: f64,
    lf_sq: f64,
    a_env: f64,
    a_fast: f64,
    a_slow: f64,
    a_age: f64,
    a_br: f64,
}

impl ExciterFeatureState {
    fn new(fs: f64) -> Self {
        let mut s = Self {
            fs: 48_000.0,
            y_prev: 0.0,
            p_bore: 0.0,
            env_sq: 0.0,
            fast_sq: 0.0,
            slow_sq: 0.0,
            age: 0.0,
            hf_sq: 0.0,
            lf_sq: 0.0,
            a_env: 0.0,
            a_fast: 0.0,
            a_slow: 0.0,
            a_age: 0.0,
            a_br: 0.0,
        };
        s.set_sample_rate(fs);
        s
    }

    fn set_sample_rate(&mut self, fs: f64) {
        let fs_safe = if fs.is_finite() && fs > 1.0 { fs } else { 48_000.0 };
        self.fs = fs_safe;
        self.a_env = (-1.0 / (0.010 * fs_safe)).exp();
        self.a_fast = (-1.0 / (0.003 * fs_safe)).exp();
        self.a_slow = (-1.0 / (0.035 * fs_safe)).exp();
        self.a_age = (-1.0 / (0.060 * fs_safe)).exp();
        self.a_br = (-1.0 / (0.015 * fs_safe)).exp();
    }

    #[inline]
    fn reset(&mut self) {
        self.y_prev = 0.0;
        self.p_bore = 0.0;
        self.env_sq = 0.0;
        self.fast_sq = 0.0;
        self.slow_sq = 0.0;
        self.age = 0.0;
        self.hf_sq = 0.0;
        self.lf_sq = 0.0;
    }

    #[inline]
    fn tick(&mut self, y: f64, f0_hz: f64) -> ([f64; 8], f64) {
        let f0 = f0_hz.max(50.0);
        let u_phys = y;
        let a_bore = (-TWO_PI * f0 / self.fs).exp();
        let b0_bore = (1.0 - a_bore) * std::f64::consts::SQRT_2;
        self.p_bore = b0_bore * y + a_bore * self.p_bore;
        let p_bore = self.p_bore;
        let dy = y - self.y_prev;
        self.y_prev = y;
        let dp_mouth = dy * (self.fs / (TWO_PI * f0));
        let f0_norm = (f0_hz.max(20.0) / 440.0).log2();
        let y2 = y * y;
        self.env_sq = (1.0 - self.a_env) * y2 + self.a_env * self.env_sq;
        let env_rms = self.env_sq.max(0.0).sqrt();
        let env = env_rms * 4.0;
        self.fast_sq = (1.0 - self.a_fast) * y2 + self.a_fast * self.fast_sq;
        self.slow_sq = (1.0 - self.a_slow) * y2 + self.a_slow * self.slow_sq;
        let d_env = (self.fast_sq.max(0.0).sqrt() - self.slow_sq.max(0.0).sqrt()) * 12.0;
        let active = if env_rms > 1.5e-3 { 1.0 } else { 0.0 };
        self.age = (1.0 - self.a_age) * active + self.a_age * self.age;
        let age_sat = self.age;
        self.hf_sq = (1.0 - self.a_br) * (dp_mouth * dp_mouth) + self.a_br * self.hf_sq;
        self.lf_sq = (1.0 - self.a_br) * y2 + self.a_br * self.lf_sq;
        let bright_ctrl = (self.hf_sq.max(0.0).sqrt() / (self.lf_sq.max(0.0).sqrt() + 1.0e-3))
            .clamp(0.0, 4.0)
            * 0.25;
        let e_phys = u_phys.hypot(p_bore);
        ([u_phys, p_bore, dp_mouth, f0_norm, env, d_env, age_sat, bright_ctrl], e_phys)
    }
}

/// Generalization-gated multi-clip `ExciterSSM-16` weights for AltoSax (Wave 4 Moonshot 3+:
/// 11,340 B < 12 KB, alpha_max=0.078 <= 0.25, broad-formant sigma_min=380 rad/s, < 1e-16 Rust parity).
/// Trained on A4_mf (75% head) + A4_ff + A4_pp + sax_solo_dry; beats 0.0 on BOTH unseen 25% tail & unseen G4_mf.
const ALTO_SAX_EXCITER_SSM16: ExciterSsmWeights16 = ExciterSsmWeights {
    in_w: [
        [6.6135335e-01, 6.8748730e-01, 2.8599700e-01, -6.5680277e-01, 2.1414524e-01, -4.5581475e-01, -3.4435436e-02, -5.8999377e-01],
        [-2.9355323e-01, 6.5470821e-01, -8.1006385e-02, -4.6507385e-01, -2.1505174e-01, -2.2428486e-01, -2.1741812e-01, 3.1110328e-01],
        [6.1026555e-01, -1.9882581e-01, -1.7551248e-01, 2.6889067e-02, -2.6281059e-01, 4.1784644e-01, 2.8023353e-01, 5.9485644e-01],
        [4.0847230e-01, 6.1312956e-01, 2.0812011e-01, 5.3951293e-01, -9.9469885e-02, 3.9297786e-02, -8.2577325e-02, 3.0625248e-01],
        [-5.3829294e-01, -1.6302679e-01, -7.6400869e-02, 7.2553629e-01, 1.0144462e-01, -1.8759903e-01, 1.0817444e-01, -2.7667993e-01],
        [-5.5572611e-01, 1.9234113e-01, -2.6817691e-01, -3.3860803e-01, -4.3414006e-01, 7.5944084e-01, -4.1903099e-01, -1.4587195e-01],
        [-2.4911138e-01, -4.0422633e-01, 6.9036886e-02, 5.8602024e-02, -1.2581785e-01, 4.1853595e-01, -2.5717607e-01, -2.2509642e-01],
        [-4.7830403e-01, -1.6253634e-01, 2.8870316e-02, 1.2307364e-01, 3.5224538e-03, 6.3332021e-01, -3.8967103e-01, 5.2349371e-01],
        [4.9351981e-01, 4.5912310e-01, 7.6549619e-01, 2.9887339e-01, 1.0598250e-01, -1.0431764e-01, -3.8292342e-01, 4.3569785e-01],
        [-9.1573231e-02, 3.2736292e-01, 3.1672258e-02, 2.6410106e-01, 2.0669517e-01, -2.6018921e-01, -7.5264746e-01, -2.4074323e-01],
        [1.7174713e-02, -2.5827152e-01, -4.9113438e-01, -3.1810510e-01, 1.8054260e-01, 2.0024742e-01, 3.8327041e-01, 2.7157813e-03],
        [1.9623026e-01, -9.0855874e-02, -3.4667420e-01, 2.7895525e-01, -5.9068751e-01, -2.9480556e-01, 5.0047559e-01, 1.9310021e-01],
        [-8.6189443e-01, 6.5259419e-02, 2.8295544e-01, -6.9347985e-02, 2.2253451e-01, 2.4565578e-01, 3.6985454e-01, -1.6569404e-01],
        [-9.4049022e-02, 2.0833725e-01, 1.6800605e-01, 6.1596476e-02, 7.9014316e-02, 3.7740684e-01, -9.1747018e-03, -1.1480755e-01],
        [-5.6951672e-01, 9.1977656e-02, -2.0519836e-01, 2.4623401e-01, 2.4367781e-01, -1.3864234e-02, -1.3784942e-01, 1.8309681e-01],
        [-5.7123482e-02, 2.2145152e-01, 4.9075731e-03, 3.1539556e-01, 3.0570099e-01, 1.0292936e-01, 1.9652942e-01, 8.7346621e-02],
    ],
    in_b: [-1.9999079e-02, 5.0051037e-02, -3.9569489e-03, 2.4632288e-03, 1.9626953e-03, 1.8922787e-02, 3.2260388e-02, 3.1959511e-02, -1.0415347e-02, 2.6824936e-02, -1.8810583e-02, 2.6974192e-02, -1.2291304e-02, -8.5896421e-03, 2.2179235e-03, -6.0499832e-02],
    block1: SsmBlockWeights {
        alpha: [3.8000000e+02, 3.8000000e+02, 3.8000000e+02, 3.8000000e+02, 5.7170050e+02, 7.0724738e+02, 8.3853320e+02, 1.1182288e+03, 1.4426200e+03, 1.4971398e+03, 2.3229524e+03, 2.2465503e+03, 2.7766960e+03, 4.0028567e+03, 4.8226191e+03, 5.9361846e+03],
        omega: [7.6244086e+02, 1.8191244e+03, 2.3549534e+03, 2.6368452e+03, 2.5813503e+03, 3.7005669e+03, 6.3644287e+03, 8.3798564e+03, 1.1688326e+04, 1.4338260e+04, 1.9449402e+04, 2.2870123e+04, 3.1679691e+04, 4.1025723e+04, 5.4081039e+04, 7.2196492e+04],
        b_re: [2.2861569e+02, 1.4369012e+02, -1.4843320e+02, -1.3980374e+02, 7.4589272e+01, 3.6049588e+02, 1.9031656e+02, 3.9357126e+02, 3.5531766e+02, 1.0402182e+01, -1.7206455e+03, 1.0505698e+03, -6.2219977e+02, 1.0852910e+03, -1.6701329e+03, 1.1207562e+03],
        b_im: [-1.4364102e+02, 8.9252037e+01, 2.5547958e+02, 2.2924046e+02, 3.2328106e+01, -1.0462832e+02, -2.4291106e+02, 7.3661476e+01, 3.8613229e+02, 4.3174771e+02, -8.4772247e+02, 1.5207135e+03, -2.3437356e+03, -1.0468164e+03, -2.0581011e+03, 1.4272323e+03],
        c_re: [-6.1998898e-01, 1.1596929e-01, -1.2952060e-01, -2.7820492e-01, -7.7954315e-02, -3.3897984e-01, 7.8333504e-02, -5.1860094e-01, -3.9111966e-01, 4.0338361e-01, 6.1337113e-01, 2.0690195e-01, -4.9195457e-01, 7.9939611e-02, 3.6293858e-01, 6.0446805e-01],
        c_im: [9.4989225e-02, -3.1852897e-02, -3.0034202e-01, -4.4738457e-02, -3.1766921e-01, -4.7479510e-01, -3.8199425e-01, -2.0081618e-01, -3.2016984e-01, -4.5068759e-01, -5.2079958e-01, 2.2252047e-01, 5.1023471e-01, -3.0525905e-01, 2.5204527e-01, 2.0871349e-01],
        d_skip: [1.5759131e-02, 1.6134381e-02, 3.1016998e-02, 8.0526590e-02, -1.3150495e-01, -2.4472615e-02, 2.8569471e-02, 1.4214627e-02, -2.0054733e-02, 7.3112743e-03, -5.2635964e-02, 1.0272069e-02, 2.5800800e-02, 1.2462457e-01, -3.2445457e-02, 2.4782319e-03],
        glu_w_val: [
        [1.3840918e-01, -5.3242571e-03, 1.8768348e-01, 1.4476323e-01, -1.8623991e-01, -6.6935434e-03, 5.8485501e-02, 1.1706210e-01, 7.3903270e-02, 2.4889594e-01, 1.0048779e-01, -3.0162551e-02, 1.3019550e-01, 2.2447498e-01, 6.5714225e-02, 7.2375804e-02],
        [-1.4437844e-01, -4.8170161e-02, -1.9214870e-02, 7.0872538e-02, -3.3536773e-02, -2.5968490e-02, -8.0331825e-02, -3.1181568e-01, -1.1804838e-01, 1.1389585e-01, -3.2597832e-02, 3.3150843e-01, 1.0136413e-01, 1.0728072e-01, -3.2546885e-02, 1.3798434e-01],
        [5.8620349e-02, 7.7345416e-02, -3.9754670e-02, -2.9362541e-01, 4.0777463e-02, 7.1080983e-02, 6.3470975e-02, 2.6557499e-01, 2.5221079e-03, -1.2734385e-01, -4.2345884e-01, -2.2930771e-01, -1.0941663e-01, -9.9324465e-02, 1.5026931e-01, 4.8173308e-02],
        [-2.3343436e-01, 1.1542967e-01, -7.9114398e-04, 2.2397730e-01, -1.6300127e-01, -2.4372352e-02, -4.6767157e-02, 1.5290043e-01, 1.3633597e-01, -2.7488070e-02, 2.7945673e-01, 1.7224693e-01, 1.8051806e-01, 2.0781946e-01, -8.2183301e-02, 3.2694049e-02],
        [-1.4162660e-01, 1.7968182e-01, -1.1522824e-01, -4.6760775e-03, -2.8426835e-01, -1.7581504e-02, -3.0175760e-02, 4.4982601e-02, -1.8996879e-01, 1.7778119e-02, 2.7224857e-01, 1.1787453e-01, 2.6725090e-01, 1.3045751e-01, -3.5351059e-01, 4.4100014e-03],
        [-8.8224217e-02, -3.2782212e-02, -3.9162892e-01, -1.8136637e-01, 1.5255095e-02, -3.1607293e-02, 1.9925922e-01, 3.8796820e-02, 1.0174158e-01, 2.0017667e-01, -6.8525374e-02, 5.2112136e-02, -6.4893693e-02, 4.5761749e-02, 1.0642730e-01, -1.3912689e-02],
        [2.0797607e-01, -2.1601053e-01, -1.4824259e-01, -2.4077296e-01, 4.8380353e-02, 9.0428563e-03, -1.0420630e-01, 1.9095203e-02, 2.0248719e-01, 9.6862409e-03, -5.3418994e-02, -1.4744819e-02, -1.5253440e-01, -1.0542704e-01, 2.5613812e-01, 3.8456075e-02],
        [1.3863190e-01, -1.9100070e-01, 8.2365023e-03, -3.0293688e-01, 1.0161095e-01, 1.5304890e-01, -2.8341782e-01, -1.3763267e-01, -2.7755606e-03, -2.6195505e-01, -1.6443175e-01, -2.0196265e-01, -2.2263782e-01, -1.2282378e-01, 2.2086199e-01, -1.5021172e-01],
        [-1.6132731e-02, 2.5381433e-02, 1.9018963e-01, 2.1704348e-02, -5.5116277e-02, -1.5846819e-02, -5.9302407e-03, -2.6116168e-02, 5.8951955e-02, 9.9707305e-02, -2.0015314e-02, -3.2484413e-03, 1.7105551e-01, 1.1921206e-01, -1.6678140e-01, 2.6240746e-02],
        [2.5166130e-02, 1.0991290e-01, 1.3319141e-01, 1.5226609e-01, -1.8380126e-02, -1.4531215e-01, -9.1823630e-02, -4.2646389e-02, 4.7196165e-02, 2.3601964e-01, 1.8524645e-01, 2.3327439e-01, 2.0460418e-01, 4.7830183e-02, -2.0871051e-01, -5.0289162e-02],
        [1.4592311e-03, -4.9906302e-02, -3.5141263e-02, -3.1114510e-01, 2.4983805e-02, -5.1093202e-02, -3.0630680e-02, 2.4703446e-01, 2.4996771e-01, 1.3979991e-01, -2.0615377e-01, -1.4607289e-01, -3.0082470e-01, -2.2194886e-01, 1.0080954e-01, 2.2763507e-01],
        [-9.8486841e-02, 9.1953136e-02, 2.7194864e-01, 3.0694407e-01, -4.3102860e-02, 2.3865834e-02, -4.6766341e-02, 6.1431512e-02, -3.6154367e-02, -1.0737631e-01, 1.8564712e-02, 2.0868419e-01, 1.7220436e-02, 2.6749429e-01, -1.9162934e-01, -7.4812606e-02],
        [7.7939399e-02, -8.4961757e-02, -7.3490016e-02, -1.0664092e-01, 2.2917713e-01, -4.2336315e-02, -4.5167752e-02, 3.7831772e-02, -1.0004217e-01, -2.8898087e-01, -1.5321122e-01, 5.4123156e-02, 4.9026165e-02, -9.2568889e-02, -4.9230590e-02, 1.0060702e-01],
        [1.7221924e-02, -1.0063222e-01, -1.1621188e-01, -4.1152392e-02, 1.6554395e-02, -4.8590701e-02, 1.3356201e-02, -2.8844653e-02, 7.8346036e-02, -1.8093383e-01, 1.2852511e-01, 1.8028636e-01, 1.9930135e-02, -4.4023555e-02, -6.6439606e-02, 8.5336827e-02],
        [1.3681842e-02, -3.1636819e-02, -8.2954587e-03, 2.4858528e-01, -1.6413940e-01, -1.3625498e-01, -2.3185197e-02, -2.2997026e-01, -7.6146737e-02, -5.5525206e-02, 2.1625072e-01, 1.3229704e-01, 2.3529314e-01, 3.2156959e-02, -1.7676930e-01, 7.7691965e-02],
        [-1.5966962e-01, 2.6051208e-01, -1.4911687e-02, 3.2318389e-01, 2.5318472e-02, -5.4566525e-02, 1.3257864e-01, 1.2596484e-01, 9.4342902e-02, -1.1014029e-01, 1.3590740e-01, -3.5723593e-02, 1.3718553e-01, 2.0061123e-01, 4.9472637e-03, -3.1793751e-02],
    ],
        glu_b_val: [-1.7557783e-02, 5.0898485e-02, -4.6660546e-03, 2.6817543e-03, 4.0184456e-04, 1.4070560e-02, 3.1858440e-02, 3.3700507e-02, -1.3248612e-02, 2.7535144e-02, -2.0402804e-02, 2.8702734e-02, -1.0902671e-02, -6.3322308e-03, 1.6395072e-03, -6.1673541e-02],
        glu_w_gate: [
        [-1.0054905e-01, -3.7785955e-02, -1.3643631e-01, -1.6634755e-01, 9.5076524e-02, -8.5232310e-02, -1.0414892e-01, 9.5458001e-02, 1.6456904e-01, -2.1050327e-02, -1.9924702e-01, -7.7471092e-02, -9.9575244e-02, -2.0464069e-01, -9.0479806e-02, 7.9959735e-02],
        [4.9477279e-02, -3.1833746e-02, 4.2715568e-02, 1.6640769e-01, 1.3158448e-02, 7.1839646e-02, -2.0310825e-01, -1.8350732e-01, -2.1480532e-01, 4.6716105e-02, 1.7746626e-01, 3.3838283e-02, 3.9371917e-01, 3.8892210e-01, 1.0520824e-01, -1.6869442e-01],
        [2.1009858e-01, 1.4214733e-02, -4.7052121e-03, -1.6679908e-01, 7.6489590e-02, -6.4851172e-02, -2.0129789e-01, -1.4184333e-01, 2.0407317e-03, -2.7969655e-02, -2.6118448e-01, -2.6224816e-01, -8.4962517e-02, -1.5162773e-02, 9.4668172e-02, -2.8605025e-02],
        [2.2406743e-01, -1.0193634e-01, 1.1058130e-02, -1.9290249e-01, -1.4279135e-01, 1.6997838e-02, -9.2717193e-02, 2.8837007e-01, -4.7110081e-02, -2.5039312e-01, -7.7312104e-02, -3.6106516e-02, -4.5854572e-02, -4.4913687e-02, 8.2474999e-02, 7.6200008e-02],
        [-1.7016155e-01, -5.5916309e-02, -7.2296180e-02, -1.7268631e-01, 3.0448964e-01, 8.5620955e-02, -3.1774238e-02, -7.7004671e-02, 1.2411586e-01, -8.2315572e-02, -1.9723028e-01, -2.1531594e-01, -2.2433841e-01, -1.6121870e-01, -1.0784759e-01, -2.8494816e-02],
        [3.9487761e-02, -3.0085284e-02, 2.2182101e-01, 2.6534310e-01, -2.7698105e-02, -4.1167447e-01, -2.2691256e-01, -1.5412505e-01, 1.3772750e-01, 2.1921847e-02, 2.4392746e-01, 2.7769780e-02, 2.6737306e-01, 1.5328526e-01, 3.3239018e-02, -1.1552311e-01],
        [-7.2238840e-02, -8.5271493e-02, -1.0456084e-01, -1.3974287e-02, 5.9953459e-02, -1.1513685e-01, -5.7173885e-02, 1.6448179e-01, 2.0371412e-01, -1.5138407e-01, -1.0949949e-02, 1.1360672e-01, -3.7705848e-01, -1.2703398e-01, -1.6170302e-02, -5.7346381e-02],
        [2.8791478e-01, 3.4570771e-01, 1.9865181e-01, 2.5577384e-01, -1.4460962e-01, -2.0870997e-01, -8.1401303e-02, -1.6603513e-01, 2.0303567e-01, 1.0416833e-01, 1.8276973e-02, -1.2835167e-01, 1.9745369e-01, -4.4930272e-02, -6.9995016e-02, -2.8351801e-02],
        [-6.3245445e-02, -8.2235985e-02, 6.1568681e-02, 4.8169453e-02, -4.1048735e-01, -6.2543750e-02, -5.0611097e-02, 2.3656556e-01, -4.1040372e-02, -1.1591238e-01, 1.7609766e-01, -8.5760176e-04, 3.4061953e-02, -6.5589003e-02, -1.1923159e-01, -1.0783457e-01],
        [-8.6308837e-02, 9.2595667e-02, 1.3866505e-01, 1.4902379e-01, -1.7062342e-01, -3.0741319e-02, 6.0199153e-02, -1.6201076e-01, 3.0865062e-02, -7.5339667e-02, 2.1092311e-01, 1.6769563e-01, 1.7844193e-01, 1.3232303e-01, 6.0963348e-02, 6.9836915e-02],
        [-1.5995009e-01, 2.2951858e-01, 5.3306952e-02, 7.7787958e-02, -1.1519794e-01, -3.1736228e-01, 8.3168760e-02, -3.6200188e-02, 2.7958903e-02, 1.8224595e-01, -1.2365709e-02, -1.6389246e-01, 1.0638364e-01, -1.0542440e-01, 2.5129057e-02, 7.5198509e-02],
        [-6.8886809e-02, 1.1639205e-01, -1.0986770e-01, 9.1193229e-02, -7.5290054e-02, -1.9224813e-02, 4.2482860e-02, -5.9270352e-02, -2.0349380e-01, -2.1936348e-02, 2.7661452e-01, 3.2155719e-01, 2.5812212e-02, 3.1246594e-01, -8.0380537e-02, 3.3605102e-02],
        [-1.3204959e-01, 5.5898603e-02, 2.6680779e-01, 1.8793319e-01, 7.5567663e-02, -1.1809848e-01, -1.5944377e-01, 7.0661627e-02, 5.5837993e-02, 3.5913493e-02, -2.9299986e-02, 2.4230640e-01, -1.7835438e-02, 3.5919726e-02, -1.0566217e-01, -9.5928319e-02],
        [-9.8995954e-02, -1.0265747e-01, -1.5106416e-01, -2.8797430e-01, -6.6649847e-02, 1.4608760e-01, 2.5799166e-02, -3.6892984e-02, -1.2097040e-01, -6.8479660e-04, -9.4835229e-02, 6.0048215e-02, 1.2487725e-03, 4.0584579e-02, -7.5584255e-02, -1.2426950e-01],
        [1.5374744e-01, -6.5618709e-02, 1.1654659e-01, 5.9529539e-02, 3.9496586e-02, 3.9268199e-02, -4.0834501e-02, -1.5060589e-01, -3.8221511e-01, -2.1136090e-02, 2.6093003e-01, -7.3110536e-02, 1.8265581e-01, 1.3121581e-01, -1.3476530e-01, 3.8380589e-02],
        [1.0813501e-01, -2.3313245e-02, 1.9943714e-02, 1.5444228e-01, 7.4403793e-02, -3.2268170e-02, -6.1353873e-02, 1.6047229e-01, 2.7446445e-02, -9.2223302e-02, 2.1372044e-03, -2.0230922e-01, -2.9805857e-01, 2.3762372e-01, 2.4268764e-01, 6.9872141e-02],
    ],
        glu_b_gate: [3.7861839e-02, 5.3174909e-02, 2.4894992e-02, -1.8001229e-02, -2.7363876e-02, 4.4628419e-02, 2.3190878e-02, 9.1075458e-02, -6.1013461e-03, 1.7881358e-02, 5.8634926e-02, 1.8467689e-02, 1.1621228e-02, -4.5490332e-02, 6.1905544e-02, 5.9405226e-02],
        film_gamma: [
        [9.8185152e-02, -9.7222090e-02, 2.1770570e-01, 7.0118792e-02, 2.7086711e-02, 1.7317826e-01, -1.9048456e-02, -7.7956319e-02],
        [-1.7598216e-01, 1.2866193e-01, -1.3780472e-03, -9.4427526e-02, 4.2838734e-03, 7.0238113e-02, 1.7062373e-01, 2.0812838e-01],
        [1.3972838e-01, -7.6415956e-02, 7.8983143e-02, 1.6075212e-01, 1.1516216e-01, 1.0920368e-01, 4.8401356e-02, 6.5303564e-02],
        [-4.8403822e-02, 2.8997986e-02, -1.8279575e-01, -4.3622188e-02, 2.2160690e-02, -9.5589258e-02, -1.9572756e-01, -3.8145043e-02],
        [-3.0540789e-03, -1.6038568e-01, 2.7409254e-02, 7.3333733e-02, -2.2725916e-02, 2.3455001e-01, -1.2397760e-01, -2.0491590e-01],
        [3.1881109e-02, 2.3867141e-01, -2.3649584e-01, 3.4725684e-01, 2.3354734e-01, -9.5463872e-02, -1.0539018e-01, -2.4798138e-01],
        [8.7996468e-02, -2.3829858e-01, -1.5076739e-01, -1.0834833e-01, 1.8679214e-01, 1.4087840e-02, -2.2251634e-02, 3.8247469e-01],
        [1.7761147e-01, 2.9096210e-01, 1.6025901e-01, 1.4741535e-01, 1.2067603e-01, -2.3537533e-01, 3.7911706e-02, 1.2953459e-01],
        [3.4474563e-02, -2.6593268e-01, -2.0607062e-01, -1.0844539e-01, -6.8852045e-02, -1.0969183e-01, -9.4733074e-02, -5.9845708e-02],
        [3.0500226e-02, 5.1708549e-02, -5.4710548e-02, 1.7991075e-01, -4.0406924e-02, 6.1408889e-02, -7.5613812e-02, -9.6470520e-02],
        [5.2911334e-02, 4.4107810e-02, 3.4567360e-02, 1.1532173e-01, 6.2618084e-02, -2.8805178e-01, 1.0827412e-01, 2.7775112e-01],
        [-8.8832162e-02, 1.1940374e-01, -1.2733889e-01, 1.1516879e-01, 1.0576945e-01, 1.1878195e-01, 1.0034838e-01, 5.5713560e-03],
        [1.6688386e-01, 1.9340524e-01, 3.1166540e-02, -1.3522828e-01, -4.1156247e-02, -9.3293324e-02, 3.4874585e-02, -1.4606294e-01],
        [-1.1037966e-01, 1.0591499e-01, 4.9665019e-02, -1.5646976e-01, -1.5753035e-01, -1.2272081e-01, -1.9873357e-01, 1.1075995e-01],
        [-7.4051216e-02, -8.3288483e-02, 8.9689180e-02, 1.1102439e-01, 3.6594078e-02, -1.8080859e-01, 8.8512592e-02, -3.5827763e-02],
        [2.3417145e-01, -1.8486413e-01, -8.1400104e-02, 1.7097872e-01, -1.5219690e-01, 2.6519150e-01, -2.0448675e-02, 7.0126563e-02],
    ],
        film_beta: [
        [-4.0474143e-02, 2.4738555e-01, 1.1848303e-02, 2.7952197e-01, -6.4020865e-02, -7.8677669e-02, -1.6444129e-01, -9.1796353e-02],
        [-6.4607881e-02, 8.5772917e-02, 1.0834468e-01, 9.2494458e-02, 1.0023724e-01, 9.6320242e-02, -1.6828291e-02, 8.8903651e-02],
        [1.2890351e-01, -2.4903233e-01, 1.7539993e-01, -2.9390369e-02, -1.9028306e-02, 1.5752114e-01, 8.3099842e-02, -1.5400571e-02],
        [-2.0674799e-01, -1.2724717e-01, -4.4981305e-02, 6.0572926e-02, -3.4796167e-02, 1.6474900e-01, -2.2895847e-02, 2.0120810e-01],
        [-1.1387344e-01, -1.1848199e-01, -1.9806860e-01, 3.6219638e-02, 3.1368889e-02, -8.8018849e-02, 5.8242992e-02, -2.8895253e-01],
        [-7.4375622e-02, -2.3369813e-01, 1.9256403e-01, 2.1260237e-02, -1.2741902e-01, -3.4681000e-03, -1.0479917e-01, 1.9865498e-01],
        [2.4627446e-01, -3.3234540e-01, -1.1482561e-01, -2.7591124e-01, -1.4263092e-01, -3.0880943e-01, 1.9414608e-01, -3.0147344e-02],
        [1.0853187e-01, -2.8161752e-01, 5.0649058e-02, 4.6490412e-02, 1.5211330e-01, -5.9937075e-02, -1.5672685e-01, -6.0821790e-02],
        [-1.0908891e-01, 1.0695758e-01, 9.1610774e-02, 2.0313980e-02, -3.0866829e-01, 7.3705353e-03, 2.1149503e-01, 1.1389706e-01],
        [-9.5140129e-02, 5.3049833e-02, 3.0055480e-02, 8.5483149e-02, 6.4056672e-02, 1.6606510e-01, 2.1813354e-01, -2.5170879e-02],
        [2.3171465e-01, -2.7215025e-01, 8.6389937e-02, -2.1270382e-01, 1.1435086e-01, -8.9371078e-02, -8.9676350e-02, 2.1688621e-02],
        [6.2193267e-02, -6.3812904e-02, 3.3163846e-01, 5.3488951e-02, -1.5336175e-03, 1.5331656e-01, 1.3413030e-01, -9.3354166e-02],
        [3.0640874e-02, -1.4566088e-01, -2.7298340e-01, -1.3325538e-01, 4.8364542e-02, -6.1054491e-03, -3.2881122e-02, -5.3720228e-02],
        [7.9878494e-02, -1.8155648e-01, -1.3716002e-01, 8.7316647e-02, 3.3768501e-02, -9.4678556e-04, 1.0373452e-01, 7.3415622e-02],
        [-1.2575056e-02, 1.5104233e-01, 2.1380359e-02, 1.3826326e-01, 2.0425379e-02, -1.1446855e-01, 6.7571647e-02, -9.8949924e-02],
        [-9.1079250e-02, -2.1443926e-02, -1.1064332e-01, 6.1720330e-02, -4.1175772e-02, 1.5866904e-01, -9.9889971e-02, -9.2214435e-02],
    ],
        res_scale: [4.3703347e-01, 4.5357028e-01, 4.2272884e-01, 3.7825489e-01, 3.7188777e-01, 4.5606917e-01, 4.2474470e-01, 4.8664394e-01, 3.9300406e-01, 4.1746166e-01, 4.5334277e-01, 4.1771251e-01, 4.1127980e-01, 3.5745192e-01, 4.5871028e-01, 4.5939004e-01],
    },
    block2: SsmBlockWeights {
        alpha: [3.8000000e+02, 3.8000000e+02, 4.2313705e+02, 4.7456442e+02, 6.1966577e+02, 7.9328217e+02, 1.1265833e+03, 1.2064030e+03, 1.7063738e+03, 1.9813424e+03, 3.1460010e+03, 3.4657170e+03, 3.9686433e+03, 6.6081670e+03, 7.3999912e+03, 9.4415898e+03],
        omega: [3.9199063e+02, 1.0798739e+03, 1.7814401e+03, 2.0118140e+03, 2.6947812e+03, 3.8207129e+03, 4.0605291e+03, 7.3388940e+03, 1.0509201e+04, 1.3354999e+04, 1.7664109e+04, 2.5584951e+04, 3.2546768e+04, 4.5507320e+04, 6.2245480e+04, 8.4767875e+04],
        b_re: [-4.7853546e+01, -8.8087799e+01, -2.0658920e+01, -1.0208144e+02, -1.6254179e+02, -2.0711339e+02, 4.9761273e+02, -2.7609677e+02, -2.0191586e+02, 5.3195178e+02, 1.5184459e+02, -9.0616656e+02, -1.7596022e+03, 4.6076172e+03, -1.2015649e+03, 1.1488667e+03],
        b_im: [1.5381601e+02, -2.0577238e+02, 1.7868947e+02, -3.9543964e+02, -4.3120022e+01, -1.5323958e+02, -7.7218762e+02, -1.8546809e+02, 3.4966251e+01, 4.0023199e+02, 2.4213218e+03, -2.0084674e+03, -1.4253655e+03, 1.1841818e+03, 8.9871039e+02, -6.5769243e+03],
        c_re: [-1.1482864e-02, -2.3810914e-02, 4.5566384e-02, -1.1073191e-01, 1.1096879e-01, -9.7120181e-02, -2.0404644e-01, -1.1980442e-01, -3.3644077e-01, 1.2029105e-01, 8.0362302e-01, -1.3333982e-01, 3.4301507e-01, 4.1192526e-01, 2.5275746e-01, 8.1739284e-02],
        c_im: [3.2958686e-01, -1.8709406e-01, 2.0031141e-01, 1.4249083e-01, 2.2924334e-01, -1.2395745e-01, 5.2331102e-01, 1.6283891e-01, 2.3838761e-01, -2.2926602e-01, -6.2068635e-01, -1.4750826e-01, -9.8100513e-02, 3.6184794e-01, 1.4665847e-01, 4.6303603e-01],
        d_skip: [1.0802038e-02, -2.3595858e-02, 3.6398549e-02, 1.4860477e-02, 2.5279967e-03, 7.6445718e-03, -3.4500886e-02, -2.1875490e-02, -1.7692540e-02, -1.8062053e-02, 5.9425618e-02, -4.2857058e-02, -2.1477398e-02, -1.0421958e-02, 2.3049539e-02, 1.4091466e-02],
        glu_w_val: [
        [-2.9578137e-01, 9.4615668e-02, -1.8276985e-01, 3.7619654e-02, -6.2249038e-02, -6.0407363e-02, -1.6603990e-01, -9.1892816e-02, 6.2337872e-03, 6.4083293e-02, -2.0778352e-01, -1.3660064e-02, -1.8428102e-01, 8.0270514e-02, -9.5012642e-02, 3.6762509e-02],
        [-1.6104013e-01, 2.1507585e-02, 1.6300584e-01, -1.3531187e-01, -1.7904459e-02, -3.0725892e-03, 2.4724372e-01, -1.2709795e-01, -9.0351894e-02, 2.7960011e-01, -1.7306699e-01, 8.6011291e-02, 1.0791894e-01, 2.6388453e-02, -9.7885899e-02, 2.1298373e-02],
        [2.0466749e-01, 1.2664891e-02, 4.9130384e-02, 2.5551120e-02, 7.4362531e-02, 1.7643520e-01, 1.1105328e-01, 1.3176525e-01, 2.3631363e-01, -1.1137719e-01, 3.1889707e-01, -6.2667519e-02, -2.5594970e-02, -1.1616365e-01, -7.0379630e-02, -2.7326596e-01],
        [-1.4522848e-01, -1.5809312e-01, 5.4563070e-03, 1.5463307e-01, -2.0516720e-01, -9.5732780e-03, 9.1781944e-02, 3.2308795e-03, 4.7518067e-02, 1.4483532e-01, -7.8175738e-02, 6.3700177e-02, -5.5007748e-02, -1.8474044e-01, -1.2128774e-01, -1.0999433e-01],
        [-1.0484427e-01, -6.1723376e-03, -6.7295104e-02, 8.1163257e-02, -2.1216694e-02, 2.2262011e-02, 1.9695351e-01, 1.2383771e-01, -5.5300072e-02, 1.3664043e-02, -3.9067772e-01, -1.5402736e-01, 1.1893818e-02, -1.8511415e-01, 8.2273953e-02, -1.6985986e-02],
        [1.0699578e-01, 1.6695477e-01, -1.0333384e-01, -5.9134323e-02, 3.2134037e-02, 1.5338792e-01, 7.5503550e-03, 1.8765086e-02, 1.9006722e-01, -1.3380197e-01, 2.8718287e-01, -1.2636518e-01, 1.5320753e-01, -1.2552185e-01, -5.5225831e-03, -1.7576789e-02],
        [1.9127585e-01, 3.6141917e-02, 1.5897986e-01, 1.3360150e-01, -1.4809406e-01, 1.1241364e-01, 1.6612099e-01, -1.1596192e-01, 5.3161975e-02, -5.9488066e-02, 2.1210581e-01, 7.9612155e-03, 1.8520208e-01, 3.1788968e-02, 8.1978694e-02, 3.7101379e-01],
        [6.3741818e-02, -1.6664680e-02, 6.8555831e-04, 1.0552893e-01, 1.0786940e-01, -1.6188201e-02, 1.1847475e-01, 4.6613742e-02, 1.0934593e-01, 2.6526651e-01, 2.3459257e-01, 3.3994429e-02, -9.2132032e-02, -5.1522646e-02, 1.4483236e-01, -3.7919685e-02],
        [-3.0195415e-01, -1.7803909e-02, 5.0817542e-02, 1.1214325e-01, 1.9103940e-01, 1.6355930e-01, 7.3237240e-02, -2.8258705e-01, -1.7954236e-01, -1.3122874e-01, -2.7131090e-01, -6.1990954e-02, 1.6940381e-01, -8.0311030e-02, -7.1967371e-02, -6.8764828e-02],
        [-1.0542048e-01, -6.1308157e-02, 6.4690545e-02, -1.0828574e-01, -1.8627410e-01, -1.2854031e-01, 3.9853156e-01, 1.2861250e-01, -2.1075384e-01, -1.0895646e-01, -3.0091876e-01, 4.7605556e-02, -3.5832424e-02, -1.2380813e-01, 1.6228256e-03, 9.8380715e-02],
        [2.3644112e-01, 9.0384886e-02, 1.1809023e-01, 8.0658317e-02, 9.8724753e-02, -4.7485456e-02, -1.6543964e-01, -1.4203951e-01, 3.4635235e-02, 7.1895987e-02, 2.8722307e-01, 3.8551550e-02, 1.5114892e-01, 2.3932490e-01, 1.7104761e-01, 1.9131844e-01],
        [-5.2312501e-02, -2.0123369e-03, 6.7453109e-02, 1.8218353e-01, 3.5941461e-03, 2.3074891e-02, 5.9207104e-02, 1.3423303e-01, -1.1505422e-01, -6.3192956e-02, -2.0370770e-01, 2.8170469e-01, -8.0665365e-02, -1.3434318e-01, 7.5337149e-02, -3.4780674e-02],
        [3.4657799e-02, 8.9783967e-02, 1.7383774e-01, 1.1256696e-01, -2.0538716e-02, 5.2238099e-02, -4.6969965e-02, -4.6261355e-02, -1.4338310e-01, 3.2241985e-02, 7.6701663e-02, -3.0746462e-02, -3.7480351e-02, 1.3579562e-01, -1.0328921e-01, -3.1695217e-02],
        [1.5673016e-03, -1.5632968e-01, -2.0666417e-01, -3.4030233e-02, 1.0289817e-01, -1.2151901e-01, 1.4686236e-01, -2.0277961e-01, 1.1885324e-01, 3.4165904e-02, -1.4608324e-01, 5.3564455e-02, -1.1286824e-01, -5.2648727e-02, 2.2941560e-03, 6.1627295e-02],
        [-1.8926243e-01, 6.3739769e-02, -1.0995917e-01, -2.5392631e-03, -1.1163745e-01, 1.0537812e-01, 1.0941613e-01, 1.1628959e-01, -5.1048845e-02, -1.0457401e-01, -2.9586977e-01, 1.6353896e-02, -9.5730416e-02, -6.8952546e-02, -7.5965472e-03, 2.4494813e-01],
        [-3.3884203e-01, -1.7080188e-01, 2.4732235e-03, 1.0188776e-01, -1.8486535e-02, -1.3994540e-02, -1.3494655e-01, -1.3189542e-01, 1.7048359e-01, -2.3460573e-01, -1.2244598e-01, -1.7995621e-01, -1.4855582e-01, -2.3578936e-02, -1.1991665e-01, -1.8585800e-01],
    ],
        glu_b_val: [-2.0833638e-02, 4.8848297e-02, -5.6865676e-03, 2.4319752e-03, 1.6430317e-03, 2.2525810e-02, 3.1760812e-02, 2.7821496e-02, -9.2975022e-03, 2.3094406e-02, -1.9500399e-02, 2.8337294e-02, -1.0707371e-02, -7.6458040e-03, 5.1351734e-03, -6.1867572e-02],
        glu_w_gate: [
        [1.0019426e-01, -9.3456432e-03, 1.5144442e-01, 8.3941653e-02, 1.2304585e-01, -3.0728230e-02, 1.3405758e-01, 5.2958965e-02, 8.8290714e-02, -9.7842388e-02, 1.7885113e-01, -1.2758553e-01, 2.0646431e-02, 2.1874951e-01, -7.4138314e-02, -5.5714613e-03],
        [-6.8593107e-02, -2.6268659e-02, -2.9236464e-02, 3.7439849e-02, -5.0381646e-02, -1.8285672e-01, -1.4907335e-01, 1.2505101e-01, 4.3951921e-02, -7.6956391e-02, -1.1303215e-01, 1.3675891e-01, -6.8505362e-02, 1.5947383e-02, -8.9859925e-02, -3.1836875e-02],
        [1.2788500e-01, -8.6771451e-02, -2.0786120e-01, -2.8923314e-02, 6.2346835e-02, 1.7263179e-01, 7.7726003e-03, 1.7403047e-01, 3.0522972e-01, -1.1283280e-02, 8.7496400e-02, -1.7178410e-01, 6.3301392e-02, -4.9221072e-02, -5.4724839e-02, -2.4443230e-04],
        [3.2861523e-02, -2.0117912e-01, 1.5090329e-02, -3.0131536e-02, -3.4397140e-01, -7.2851636e-02, -2.3904702e-02, -1.3620003e-01, -1.8336567e-01, 1.0477867e-03, -1.3703133e-01, 1.5019785e-01, 1.8352504e-01, 3.2023403e-01, -3.0441593e-02, -1.3917111e-01],
        [-1.8743359e-01, -5.7567086e-02, 5.9556141e-02, -1.4219627e-01, -4.0964305e-02, 5.7935119e-02, -5.2617904e-02, -5.2442156e-02, -2.8220940e-01, 1.5927358e-02, -2.7823779e-01, 5.0255466e-02, 1.4741744e-02, -6.3880309e-02, -1.5222472e-01, 8.7105431e-02],
        [-9.4645262e-02, 1.4724627e-01, -1.7226564e-02, 1.4924027e-01, -1.6382279e-01, 2.2865377e-02, 1.5546395e-02, -3.3674791e-02, -1.4452657e-01, -5.2455798e-02, -1.8690394e-01, -4.3304633e-02, 1.2758097e-01, 2.3013145e-02, -1.4323431e-01, -4.3891355e-02],
        [4.7619331e-01, -9.6105687e-02, 2.4890596e-01, -8.1914283e-02, -1.0054948e-01, 1.2652297e-01, -1.0744839e-01, -3.8105875e-02, 5.2203029e-02, 3.9256429e-03, 2.4828082e-01, -2.0989750e-01, 1.7104682e-01, -1.5293876e-02, 2.8498802e-01, -1.3286944e-02],
        [-2.3228846e-01, 2.0183666e-01, 6.5701589e-02, -6.4926654e-02, 1.7911294e-01, 9.1504425e-02, 3.3072259e-02, 2.8491953e-02, 2.1935610e-01, 8.8320114e-02, 1.5535829e-02, -1.6693437e-01, 1.3113625e-01, 2.4490021e-01, 1.2447530e-01, 1.1162977e-01],
        [1.6744129e-01, -1.0505886e-01, -7.0250645e-02, -7.4848086e-03, -6.6023096e-02, 1.1285689e-01, -1.1517160e-01, 1.1612955e-01, 2.2485790e-01, -2.8340491e-02, 2.4694072e-01, -2.1462476e-01, -5.9098676e-02, -5.8783475e-02, 1.2101487e-01, 1.1986914e-01],
        [-2.3139608e-01, 9.6667133e-02, 1.2400163e-01, -5.0931226e-02, -2.0629236e-02, 3.7837438e-02, 3.1458199e-01, -1.0158433e-01, -3.0526108e-01, -1.5179715e-02, -1.8490632e-01, -7.2896466e-02, -8.0137223e-02, -1.0893786e-01, 3.5239398e-02, -1.6081296e-01],
        [1.9977412e-01, -2.0946061e-02, -6.7951709e-02, 6.3993819e-02, 1.6748002e-02, 8.8069327e-02, -2.1532696e-01, 1.7032969e-01, 1.4789237e-01, 1.3907498e-01, 1.9209236e-01, -4.5189742e-02, -1.5158909e-02, 2.4487359e-02, 5.2380428e-02, 1.5096392e-01],
        [5.9140950e-02, -9.9588763e-03, 1.8813777e-01, -4.7940060e-02, 7.8760132e-02, 1.6220209e-01, -1.8020330e-01, -5.1856831e-02, 2.2573419e-01, 1.7656761e-01, 1.4319601e-02, -1.4082227e-02, -4.8817631e-02, 3.1042324e-02, 4.3713268e-02, -4.7363516e-02],
        [-9.6728340e-02, -3.3943017e-03, 1.9048914e-02, 4.9269907e-02, -6.8017028e-02, -9.9493779e-02, -1.0362557e-01, 8.2616501e-02, 1.2059966e-01, -2.4067414e-01, 1.8303138e-01, 1.3056758e-01, 5.3057402e-02, 1.9033544e-01, -5.7274431e-02, -6.7337535e-02],
        [1.6287957e-01, -1.8601727e-01, 4.1469067e-02, 7.0144311e-02, 9.2408054e-02, -9.0019144e-02, -5.2454583e-02, -2.5788557e-02, 8.5125111e-02, -2.3515853e-01, -6.3887946e-02, 1.1011390e-02, -8.8173505e-03, -1.9786088e-02, -6.0320999e-02, 3.5507087e-02],
        [-1.2323697e-01, -7.1298383e-02, -1.8236028e-01, 9.9953547e-02, -9.3175553e-02, -7.7827826e-02, 1.4005612e-01, -2.3075919e-01, -2.6529610e-01, 1.7097434e-02, -2.5656056e-01, -9.8354556e-02, -1.7643048e-01, -1.9805714e-01, -1.9655439e-01, 1.1217335e-01],
        [-9.4680458e-02, -5.3754061e-02, 2.3705629e-01, 1.3399386e-01, 1.5781276e-01, -9.1068605e-03, -7.7162132e-02, 9.9454887e-02, -8.6562559e-03, 1.4456123e-01, -1.6273197e-02, -4.0444425e-01, 1.6783996e-01, 1.0287987e-01, 1.2316077e-01, 2.1492930e-01],
    ],
        glu_b_gate: [3.8828351e-02, -8.2370222e-02, 4.3093827e-02, -5.4863621e-03, 1.0396018e-02, -4.6452447e-03, 3.5125952e-02, 8.4143020e-02, 3.3096336e-02, 4.4929497e-02, -1.2517046e-02, -2.9340900e-02, -2.9483665e-02, 2.0759709e-02, -1.8634345e-02, 7.4976861e-02],
        film_gamma: [
        [-8.1503540e-02, -2.3147903e-01, -9.9169640e-03, -1.9891673e-01, 1.1971480e-01, 9.3658000e-02, -9.4275981e-02, -3.3270544e-01],
        [-2.2712171e-01, -4.7260147e-02, -1.2974244e-01, -2.1287842e-02, -1.4634680e-02, 3.5777432e-01, 4.9786806e-02, -9.5808610e-02],
        [-6.1777759e-02, -6.4734183e-02, 2.2778207e-01, -1.8351164e-01, -7.6806091e-02, 3.7309635e-02, -2.0292087e-02, -5.5439905e-03],
        [-1.6711091e-01, -7.9947107e-02, -7.6788262e-02, 7.2706416e-02, 2.3545250e-03, -4.5062941e-02, -3.0768297e-03, -4.5967665e-02],
        [-2.2908610e-03, 1.4020947e-01, -1.5275119e-01, -8.2216360e-02, 8.2774479e-03, -1.3707788e-01, 1.5682623e-01, -9.1328748e-02],
        [1.5103477e-01, 2.6686125e-02, -4.1171025e-02, 1.9761865e-01, 1.1248920e-01, 8.8475412e-03, 6.9881856e-02, -9.7983979e-02],
        [-5.0228532e-02, -3.9325960e-02, -4.8605032e-02, -4.2109333e-02, -5.0363015e-02, -1.5404931e-03, 8.5636407e-02, 1.9800797e-01],
        [-2.6887545e-02, 2.8704655e-01, -1.8152936e-01, 2.7504453e-01, 2.3070385e-01, 1.8775691e-01, 1.6213289e-01, -6.3425720e-02],
        [3.5261706e-02, -9.2220254e-02, -2.3444340e-02, -1.7392495e-01, 8.0886580e-02, 1.6324736e-01, 1.3280904e-01, 1.4782336e-01],
        [2.4068993e-02, 4.2787208e-03, 1.1675231e-02, 4.9319984e-03, 1.8067050e-01, 1.4499272e-01, 8.9405682e-03, 1.6836447e-01],
        [1.6122967e-01, -2.3928264e-01, -4.3920059e-02, 4.2938581e-03, -2.8847979e-02, -2.2868326e-02, 7.8143999e-02, 3.6607016e-02],
        [-5.0677553e-02, -2.2059662e-02, -3.9825064e-01, -4.1724894e-02, -7.5713217e-02, -1.0975439e-01, -2.0922244e-01, 1.5648390e-01],
        [-1.0276673e-01, -1.7241691e-01, -2.8773556e-03, -1.5333019e-01, -3.8510356e-02, 3.9162919e-02, 1.6889898e-01, 1.0409173e-01],
        [2.9633559e-02, -1.2025569e-01, 7.0025861e-02, -2.5909550e-02, 4.1566648e-02, 2.1003014e-01, -7.1770363e-02, 1.2553456e-01],
        [2.8296245e-02, 1.7766215e-01, 2.0465538e-02, 3.5530748e-03, -2.2344595e-01, -7.6914586e-02, 7.7908091e-02, -3.6468409e-02],
        [-6.8412632e-02, -4.0725119e-02, -1.7908961e-01, 4.8947882e-02, 5.5986889e-02, 5.6013563e-03, -1.2408227e-01, 1.8751716e-02],
    ],
        film_beta: [
        [-1.0156669e-02, 1.4812855e-01, -2.3119764e-02, 1.7526318e-01, -1.3444208e-01, 8.8422149e-02, 3.7168738e-02, -1.2476984e-01],
        [4.0695560e-04, -8.9995809e-02, -1.8076021e-02, -2.0217533e-01, -7.4840806e-02, 2.1778574e-02, -1.7089240e-02, 1.8793181e-01],
        [1.3052991e-01, -2.0843521e-01, 1.4788532e-01, -2.3787044e-01, 9.4198301e-02, 2.3523323e-01, 5.1228320e-03, 2.4373809e-02],
        [-4.7415122e-03, 3.8523294e-02, 1.7670564e-01, 2.8932053e-01, -1.4558823e-01, 1.7315366e-03, 3.6540762e-02, 1.4092675e-01],
        [-6.9323361e-02, 1.3760121e-01, 1.0132055e-01, 2.0194022e-02, -8.9445889e-02, 9.1960102e-02, 1.4600803e-01, 8.9010909e-02],
        [-1.5671591e-01, -3.4052166e-01, -2.8474171e-02, -8.9475013e-02, 1.3754578e-02, -1.3426876e-01, -3.1221709e-01, 2.6325550e-02],
        [-3.0056007e-02, -1.1446234e-01, 2.7070493e-01, -7.3727183e-02, 5.3976186e-02, 4.3245114e-02, 1.4323206e-01, 8.8938609e-02],
        [-4.1079773e-03, -3.5702914e-01, 1.1314303e-01, -9.2533238e-02, 1.9661619e-01, -1.2794185e-01, -1.6714226e-01, 1.1257336e-01],
        [-1.3679090e-01, 1.1585811e-01, 7.2863442e-03, 2.5092369e-01, -1.9601642e-01, -6.3253962e-02, -6.7645729e-02, -2.2466609e-02],
        [-1.4322741e-01, 2.1987607e-01, 1.0005038e-01, -1.3016520e-01, -8.1394970e-02, -1.4099187e-01, 1.6803898e-01, -1.4008206e-01],
        [-4.8249979e-02, 6.7155011e-02, -7.5039797e-02, -4.6128887e-01, 1.2147989e-01, 2.5665788e-02, 1.2711336e-01, 3.3343485e-01],
        [1.6055119e-01, 4.0596221e-03, -1.3717915e-01, 1.8067345e-01, -7.1228169e-02, 1.6751821e-01, -2.6690543e-01, 1.2354557e-02],
        [3.5056591e-02, -9.0205133e-02, -7.0781624e-03, -2.6601134e-02, 2.5976028e-02, -6.5931767e-02, 1.6637412e-01, -2.3653847e-01],
        [-9.3266733e-02, -1.3829304e-01, 1.4780403e-02, 1.1328439e-01, 9.8650120e-03, -8.5468084e-02, -3.5239909e-02, -4.8254047e-02],
        [-1.8245567e-01, 6.1614044e-02, -3.2923836e-02, 8.1713475e-02, 2.4439366e-01, 4.2615861e-02, -3.8458925e-02, 1.4678518e-01],
        [-8.1626989e-02, 1.7172800e-01, -1.2919581e-01, -3.8625728e-03, -3.5537295e-02, 7.2714202e-02, -5.2505575e-02, -2.7334383e-02],
    ],
        res_scale: [4.3973538e-01, 3.1250781e-01, 4.4026917e-01, 3.9249820e-01, 4.1023415e-01, 3.9570615e-01, 4.3427944e-01, 4.9075666e-01, 4.3510839e-01, 4.4239208e-01, 3.8869822e-01, 3.7030792e-01, 3.7104806e-01, 4.1968888e-01, 3.8499963e-01, 4.7660077e-01],
    },
    readout: ReadoutWeights {
        w1: [
        [4.0634521e-03, 1.7680477e-01, 9.4123580e-02, -1.0018306e-01, -1.1673472e-01, -4.5206536e-02, -2.7000057e-02, -9.4634347e-02, 3.1468172e-02, 1.4872925e-01, -6.4759046e-02, 3.0167760e-02, 5.6664649e-02, 1.0560852e-01, 2.3149440e-01, -2.2200841e-02],
        [-1.9722809e-01, -6.7401677e-03, 8.8828646e-02, -3.3629868e-02, 5.2307323e-03, 1.6960127e-02, -8.8407069e-02, -1.8702064e-01, 1.0909015e-01, 5.2628927e-02, 1.9282229e-01, -3.5335649e-02, 5.3085715e-02, -2.7765965e-01, -1.2821046e-01, -2.5402179e-01],
        [-1.2375578e-01, 3.3753528e-03, 1.1790624e-01, -1.2504689e-01, -1.6725184e-01, -1.7619665e-01, 1.0062739e-01, -1.3517728e-03, 1.3169664e-01, 7.3884301e-02, -1.5361302e-01, -1.5838550e-02, 2.5621252e-03, -1.3438445e-01, -1.5534244e-01, 1.3914706e-01],
        [8.6631171e-02, 1.6031677e-01, -2.4269743e-02, 1.3173160e-01, 9.1276251e-02, 7.3793359e-02, -1.4509216e-01, 9.2372395e-02, -3.9580528e-02, 1.1393701e-01, -2.3675132e-01, 9.2089064e-02, 3.5169642e-02, -7.5733244e-02, -1.5195698e-01, -5.1524919e-02],
        [7.1372576e-02, 3.5070828e-03, 4.0656962e-02, -2.7852854e-01, 9.2979670e-02, 5.5146385e-02, -4.1239996e-02, 2.2585408e-01, -1.7985675e-02, -4.9951799e-02, 6.3753009e-02, -6.3040815e-02, -6.8896294e-02, -3.4132790e-02, -2.0338540e-01, -1.7064622e-01],
        [9.8180555e-02, 7.9190791e-02, -2.0442229e-02, 8.2487971e-02, 6.0852107e-02, -8.5571103e-02, -1.2831372e-01, -9.3756244e-02, 1.5559430e-01, 1.6970597e-01, -8.5777558e-02, -1.3090140e-01, -6.6191398e-02, 1.4528501e-01, 1.0854067e-01, 8.3849631e-02],
        [-4.9701333e-03, -1.3390757e-01, 1.6469289e-01, 1.2400891e-01, 8.0362177e-03, 6.5983608e-02, -2.8057292e-02, -1.2761629e-01, -1.7481731e-01, 2.1047873e-04, -1.0595790e-01, 1.7739770e-01, 1.7143516e-03, 5.3446256e-03, 7.4024849e-02, -3.8112281e-03],
        [1.4192334e-01, 1.9712448e-01, 9.5233144e-03, -4.3360937e-02, -1.4599090e-02, -1.2073543e-01, 2.2492804e-02, 1.3627981e-02, -1.8805152e-01, 6.2730394e-02, -3.4969408e-02, -5.7295792e-02, -2.3840290e-02, 6.4765669e-02, 1.8993396e-03, 1.0410941e-01],
        [5.6439541e-02, 3.3038516e-02, 1.5653931e-01, -1.6107003e-01, 9.1928639e-02, -2.1728413e-02, 1.7281072e-01, 1.0370706e-02, -6.1708435e-02, -3.7451338e-02, 8.7711021e-02, 6.5152630e-02, 6.7631863e-02, -1.3845479e-01, 4.2746592e-02, 8.7263748e-02],
        [-4.3042451e-01, 5.2570878e-03, 2.4728195e-01, 3.9140947e-02, 1.9570860e-01, 2.4216712e-02, 1.4268453e-01, -1.3971317e-01, -1.0859603e-01, -3.8475644e-02, 6.9428205e-02, 6.7586176e-02, -2.2766830e-02, 5.0860662e-02, 1.2631764e-01, 1.7352831e-02],
        [-8.8745564e-02, -1.2984221e-01, -3.5289261e-03, -2.2424406e-01, -8.1038080e-02, 6.2195718e-02, 1.9961745e-02, 1.4807279e-01, -4.5712680e-02, -7.8530923e-02, 1.0172399e-01, 7.4803963e-02, 4.2140838e-02, 8.2868516e-02, 1.5056148e-01, -1.7242337e-03],
        [8.6643219e-02, -1.4393933e-01, -4.3633211e-02, 3.3453461e-02, -8.3298348e-02, -4.0493816e-02, 7.1489871e-02, 1.0035477e-04, 3.0949453e-02, 5.1329724e-02, -1.4832354e-01, -7.3486365e-02, -7.6984480e-02, -2.4235340e-02, -8.5231870e-02, -1.7986850e-01],
        [9.0540603e-02, -4.8000611e-02, 3.4117747e-02, -1.4935022e-02, -6.1256893e-02, 2.0557173e-02, 6.0679436e-02, -1.6751939e-01, -1.2564217e-01, 8.9616932e-02, -2.0610740e-02, 7.3172227e-02, 1.2319013e-01, -1.8329793e-01, 6.3744292e-02, 4.9379122e-02],
        [-1.0174792e-01, -2.6108170e-02, -7.0817038e-02, -1.2284475e-01, -6.0206065e-03, 4.0037669e-02, -1.0542436e-01, 1.3652292e-01, 1.3309336e-02, 4.9153749e-02, -1.0312315e-01, 6.4238675e-02, 1.3091701e-01, 7.1682036e-02, 5.9650887e-02, 3.2059703e-02],
        [-1.1232127e-01, -1.1002491e-01, 1.3008931e-01, -1.4888532e-01, -1.9376063e-01, -1.0249899e-01, 1.5229744e-01, 4.6141889e-02, -2.4889052e-01, -2.2297811e-02, 1.1881170e-01, 1.1604124e-01, -1.2789668e-01, -9.8005451e-02, -2.0547894e-01, -6.9599234e-02],
        [-7.4121356e-02, 7.6079272e-02, 3.8485847e-02, 6.4687729e-02, 2.0536074e-02, -5.3163704e-02, -1.6083612e-01, 2.0283684e-01, -5.1480583e-03, 8.6255357e-02, 3.2712143e-02, 7.5729176e-02, -6.7034021e-02, 1.2628761e-02, -6.3057005e-02, -3.5994940e-02],
    ],
        b1: [2.5347870e-02, 6.7237476e-03, 1.0950373e-02, 3.3421375e-02, 4.5762509e-03, -1.4184476e-02, 4.8455045e-02, 4.1291565e-03, -9.8846871e-03, 4.7444422e-03, 1.2289488e-02, -6.3980785e-03, 4.5744041e-03, 8.0111045e-03, 3.9405348e-03, 4.8505571e-03],
        w2: [
        [-7.1867846e-02, -3.0801611e-04, -1.8070824e-02, 2.1175890e-01, -1.4251937e-01, -2.3408283e-02, -2.7278325e-02, -8.1024081e-02, -1.6752538e-01, -1.2167019e-01, 5.4260265e-02, 8.5262917e-03, 5.5172513e-03, -5.2721981e-02, -5.0597236e-02, 6.9920346e-02],
        [3.0163613e-01, 1.1036565e-01, -2.3970093e-01, 5.0726153e-02, -3.6240980e-02, -1.5828605e-01, -4.9748622e-02, 4.8166972e-02, 6.9878578e-02, -6.6778682e-02, -1.0461854e-01, -3.3631802e-02, -1.6100003e-01, -5.1449388e-03, -1.0733793e-01, -1.5387993e-01],
        [-4.5454010e-02, 8.5076160e-04, -5.5936284e-02, -1.8010518e-01, -9.1541491e-02, 2.0726962e-01, 3.4646042e-02, 2.9194463e-02, -1.0999493e-01, 2.1605855e-01, -4.6624664e-02, 8.8405885e-02, -1.5116452e-01, -2.2846965e-01, 1.2345960e-01, 3.1849999e-02],
        [-1.7389090e-01, 1.9288514e-03, -7.3557392e-02, -4.3948401e-02, -3.1061199e-01, -9.7685963e-02, 4.3728653e-02, -7.5337164e-02, 6.9589600e-02, -1.4310072e-01, 7.2564632e-02, 7.2186710e-03, 1.7020551e-02, 3.6793739e-02, -1.0806485e-01, -1.2053130e-02],
        [-3.1075047e-02, -1.0238197e-01, 1.9723970e-01, 2.0148905e-01, -4.5254141e-02, -2.0387992e-01, 1.1838572e-01, 8.4722608e-02, -9.9365354e-02, -4.8755132e-02, -1.1159935e-01, 4.6437001e-03, -1.6887434e-01, 1.1368915e-02, -1.6867740e-02, 1.0771583e-01],
        [1.6127205e-01, 1.5011284e-01, -2.0706387e-01, 3.2602221e-02, 1.6479729e-02, 4.6797227e-02, 1.6831877e-03, 2.7319778e-02, -9.2314698e-02, 4.9363028e-02, -8.1486858e-02, 3.7538599e-02, -4.3642618e-02, 2.4264379e-01, -1.7265387e-01, -1.1482050e-01],
        [-1.7745079e-01, 3.4552306e-02, 1.1483946e-01, -2.7817499e-02, 1.3869409e-01, 1.1538960e-01, 8.1899419e-02, 2.9190533e-02, 8.8122301e-02, 3.4331250e-01, -3.2599248e-02, -2.4401296e-03, -1.9101778e-01, -1.5501481e-01, 1.5250057e-01, -1.2442385e-02],
        [5.0365008e-02, 2.7201677e-02, -1.5886648e-01, -2.6955811e-02, 2.5991249e-01, 2.6784532e-02, 7.5086849e-03, -2.0752644e-02, -7.6828502e-02, -6.2921748e-02, -2.2849464e-01, 1.4607987e-01, 3.2333083e-02, 1.5006217e-01, -1.2715141e-02, 9.9283397e-02],
        [-1.2875386e-01, -5.9406031e-02, 1.2950089e-02, 1.5477392e-02, 2.9134551e-02, 1.4508860e-01, 4.4341527e-02, -7.8717442e-03, -9.8909564e-02, -1.2775271e-01, 1.0807593e-01, -2.1853617e-01, 9.9230940e-03, -3.7352826e-02, 4.4892449e-02, -1.7932624e-03],
        [5.7548933e-02, -2.8280942e-02, 1.1774825e-01, 1.6117970e-02, 1.3404993e-02, -7.0106633e-02, -1.2398423e-01, 3.3752328e-01, -6.5221973e-02, 1.5303390e-01, 3.8659979e-02, -5.2968349e-02, 1.1327706e-01, -1.0160587e-01, -2.0416969e-02, -2.1375142e-01],
        [8.5730605e-02, 1.2304967e-01, -1.4960593e-01, 9.5102899e-02, 1.0293227e-01, -1.6143869e-01, -5.2760221e-02, -1.8095274e-01, 1.7620680e-01, 7.5517021e-02, 1.2887386e-02, -1.5210609e-01, -1.0517557e-01, -1.1938940e-01, 3.7293304e-02, 3.3224661e-02],
        [-1.8345138e-01, 1.4877950e-01, -1.0784963e-01, 1.1337847e-01, 1.9937509e-01, 9.1178693e-02, 9.8341405e-02, 9.7080484e-02, -7.1404562e-03, 9.1957621e-02, -9.6284054e-02, 2.2852683e-01, -5.2364565e-02, -7.9212509e-02, 2.0247376e-01, -2.7897827e-02],
        [-1.2897611e-02, -8.2668342e-02, 1.2206946e-01, -5.5241242e-02, -6.7298882e-02, 7.3797017e-02, -3.3053763e-02, -1.5574654e-03, -1.1219037e-01, 3.3920866e-02, -3.2429606e-02, 1.6548188e-02, 1.6537853e-01, -5.1839188e-02, -7.7610150e-02, -1.2073217e-01],
        [-2.7085494e-02, -7.9600103e-02, -1.1457575e-01, 8.4270842e-02, 9.1502190e-02, 1.3280132e-01, -2.3394880e-01, 7.0799880e-02, -9.8672919e-02, 1.1133819e-01, 5.3981513e-02, -2.8035691e-02, -4.7148738e-02, 2.0728897e-02, 2.8703529e-02, -1.1779266e-01],
        [3.2108003e-01, -6.0317740e-02, 2.4605662e-01, 1.0695998e-01, -7.6089188e-02, -8.0372065e-02, -4.7324724e-03, -9.6768364e-02, 3.4941027e-01, 1.4667544e-01, 6.0335521e-02, -3.7881810e-02, 3.8102917e-02, 1.6820651e-01, -2.4976778e-01, 1.0552312e-01],
        [4.2727203e-03, -4.1678585e-02, 2.9701126e-01, 4.9433775e-02, -9.0419985e-02, -8.7518834e-02, -2.1686222e-02, 1.5621544e-01, -1.2247428e-01, 2.0350157e-01, 9.6473247e-02, 5.2543610e-02, 4.9962025e-02, -2.7458437e-02, 1.0637686e-01, 1.2058496e-01],
    ],
        b2: [-2.9667493e-02, 6.8069967e-03, -1.9412572e-02, -1.3140227e-02, 1.7051820e-02, 6.5649431e-03, -3.4188710e-02, -1.7564472e-02, -1.2966057e-02, -3.9699908e-02, -1.5065221e-02, -2.4948237e-02, -3.1581070e-02, -2.2296982e-02, 6.3920550e-02, 9.5973751e-03],
        film_gamma: [
        [-1.4463492e-01, -1.5585512e-02, -6.6056788e-02, 6.8162300e-02, 1.1470037e-02, 9.2725627e-02, -2.1457559e-01, 9.8354876e-02],
        [-6.4957470e-02, 8.0625691e-02, 2.4932366e-02, 7.7982023e-02, 1.1688751e-01, 1.8722810e-01, 2.0563208e-02, 3.6800396e-02],
        [3.9184965e-02, -1.3481964e-01, -3.4044698e-01, -2.8330293e-01, 1.8412705e-01, 1.0021825e-02, 7.4188687e-02, 1.3632224e-02],
        [1.3061015e-01, 1.2769583e-02, 1.8759853e-01, 1.1042872e-01, 2.7400970e-02, -9.2269108e-02, -6.8214469e-02, 1.5735866e-01],
        [-3.7836175e-02, 1.1782518e-02, -1.4598918e-01, -1.0874213e-01, -1.2191816e-01, -1.1640937e-01, 2.1574302e-02, -7.8352161e-02],
        [-8.7401986e-02, 3.2471668e-02, 9.9602975e-02, 8.6152360e-02, 3.1014812e-01, 1.9020339e-02, 8.3630182e-02, -4.7572862e-02],
        [-2.2077303e-01, 2.0128092e-01, -1.5344055e-01, -1.4074063e-01, 1.7436494e-01, 2.3205552e-01, -1.5957130e-01, 1.3659695e-01],
        [-3.4692427e-03, 2.2004651e-01, -3.2678455e-02, 1.2896794e-01, -7.1793281e-02, -1.0880525e-01, -1.0832607e-01, -7.7568889e-02],
        [9.6174285e-02, -2.9936600e-01, -7.5900547e-02, -1.4900838e-01, -1.6763987e-02, -7.4576191e-03, 1.0115469e-01, 1.1984394e-02],
        [8.4311336e-02, -2.2391762e-01, 2.9155636e-01, 1.2219508e-01, 7.7271111e-02, 7.7442735e-02, -9.6483193e-03, 1.0474920e-01],
        [1.9579774e-02, 3.6202180e-01, 2.8179207e-01, 1.1692563e-01, 1.4531223e-01, -1.6385645e-02, -3.4714870e-02, 4.4420246e-02],
        [9.4629467e-02, 9.0933219e-02, 1.2686445e-02, 2.3134984e-02, -1.5147939e-01, -1.0100159e-01, 3.0274641e-02, 1.0106081e-01],
        [1.2624080e-02, -1.7388749e-01, 3.9404519e-02, -2.3960082e-01, 1.1927552e-01, -1.7598711e-02, 1.0407349e-01, -4.7840267e-02],
        [1.9652236e-03, -8.8820063e-02, 1.0681025e-01, -1.4102374e-01, -5.0908972e-02, 5.9985254e-02, 1.6566274e-01, -9.6252173e-02],
        [1.8124723e-01, 4.1164538e-01, 2.8772071e-02, -1.6743928e-01, 4.6798989e-02, -1.9044292e-01, -8.6877882e-02, 2.3312892e-01],
        [-1.3157656e-02, -2.5888214e-01, 1.7222384e-02, 2.1144198e-02, -2.0335170e-02, 1.0083022e-01, -4.8426795e-03, 4.5028921e-02],
    ],
        film_beta: [
        [-3.8127530e-02, -1.9248824e-01, -3.3068344e-02, 2.3099850e-01, -3.5253748e-02, 1.0957870e-01, -2.3961708e-01, 6.7112498e-02],
        [6.3229665e-02, -2.4840565e-01, -6.9457464e-02, -4.3953113e-02, -1.2221000e-01, 2.0831384e-01, -1.1032996e-01, -5.9770681e-02],
        [1.6935268e-01, 1.5212615e-02, 3.7230257e-02, 1.5435401e-01, 1.9707984e-01, -1.0669628e-01, 7.0155911e-02, 9.4380319e-02],
        [-1.1532221e-01, 1.2379316e-02, -9.8216489e-02, 2.5088745e-01, -1.1355907e-01, -9.9403830e-03, -2.7077593e-02, -6.5753702e-03],
        [3.5490375e-02, -1.3823941e-01, 1.8926184e-01, 2.5836378e-02, 1.5977222e-01, 4.8006870e-02, -1.0285443e-01, 3.5788435e-02],
        [1.1242814e-01, 3.1666733e-02, 2.3779894e-01, 1.1292531e-01, -2.0305772e-01, -6.4412102e-02, -1.3343899e-02, 1.6159518e-02],
        [3.0610453e-02, -1.4173691e-01, -4.6472665e-02, 8.8577040e-02, -6.2128294e-02, -7.6948375e-02, 1.3922129e-03, -1.3928592e-01],
        [-1.2609330e-01, 5.1216606e-02, 2.0122999e-01, 4.9994454e-02, -7.2459914e-02, 1.2840253e-02, 8.3703496e-02, 8.6186886e-02],
        [2.4201000e-01, -2.9151460e-02, 2.1560502e-01, -2.1156792e-01, -2.5306305e-01, -2.7109440e-02, 4.5596093e-02, 9.3894728e-02],
        [3.8087156e-02, 3.7224196e-02, 8.4115677e-02, -5.6476779e-02, -4.6261959e-03, 1.0948239e-01, 8.7324701e-02, -1.9853313e-02],
        [9.5561638e-02, 7.8416448e-03, 1.1937200e-01, -2.8348159e-02, -1.0490548e-01, 2.4501656e-01, -3.2408091e-01, -1.7234253e-02],
        [-6.9277376e-02, 4.0569898e-02, 1.9491214e-01, -8.0219030e-02, 3.6404751e-02, 4.9973585e-02, -8.1561990e-02, 1.2598224e-01],
        [-2.7251193e-01, -2.0437617e-02, -4.9926367e-02, -5.7735186e-02, 1.2185467e-01, 3.3390708e-02, 9.0888366e-02, 1.1262358e-01],
        [-1.6701633e-01, -2.9200560e-01, -1.2539835e-01, 4.7351200e-02, -5.7698768e-02, -4.5012675e-02, 2.3669437e-01, -8.8180371e-02],
        [2.2379555e-01, -1.9430044e-01, -6.2047753e-02, -8.1342096e-03, -3.4084481e-03, -6.5801279e-03, -4.6219122e-02, -1.0343666e-01],
        [-8.7461784e-02, 2.3205742e-01, -3.0142166e-02, 1.8824528e-01, -9.9027790e-03, -2.4321729e-01, -2.3223080e-01, 1.2368423e-02],
    ],
        out_w: [1.5916911e-04, -3.1948627e-02, -1.9065743e-02, 5.9838199e-03, -2.1319361e-02, 2.1869812e-02, 2.1822143e-05, 1.6099821e-02, -5.9310368e-03, -7.1124267e-04, -1.1176664e-02, -7.7890046e-03, 1.8081511e-03, 1.0480041e-02, -5.1721257e-02, 3.1145561e-02],
        skip_w: [5.1528881e-04, 6.2918191e-03, -3.0674677e-02, 4.6879808e-02, 4.8823362e-02, -3.5453849e-03, -7.6923360e-03, -1.1758497e-02, 1.6745458e-02, 1.2592028e-02, -3.3329862e-02, 1.2483435e-02, 4.0479230e-03, 1.2484891e-02, 3.6456566e-02, 1.7513774e-03],
        out_b: 2.5847439e-04,
    },
    alpha_max: 7.8000000e-02,
    eps: 1.0000000e-06,
};
/// Active `ExciterSSM-16` weights for TenorSax (`identity_zero()` until generalization-gated).
const TENOR_SAX_EXCITER_SSM16: ExciterSsmWeights16 = ExciterSsmWeights16::identity_zero();

pub struct ReedVoice {
    motion: BreathMotion,
    motion_depth: f64,
    kind: ReedKind,
    fs_os: f64,

    // Dynamic inward-striking reed oscillator state (h = 1 rest, h <= 0 beaten shut)
    reed_h: f64,
    reed_v: f64,
    reed_a: f64,
    dp_prev: f64,
    // W6-WB2: 2-DOF first torsional mode (q2, v2) + 2-branch Prony wet-cane viscoelastic hysteresis
    reed_q2: f64,
    reed_v2: f64,
    reed_z_prony1: f64,
    reed_z_prony2: f64,
    // Physical reed tongue-tip damper state on detached/re-tongued attacks
    tongue_damp: f64,
    tongue_damp_dur: f64,
    tongue_damp_depth: f64,

    // Bore waveguide & in-loop acoustic filters
    bore_delay: DelayLine,
    visco_lp: OnePole,
    visco_s1: Biquad,
    visco_s2: Biquad,
    bell_lp: OnePole,
    bell_lp_fc: f64,
    tone_holes: ToneHoleLattice<2>,
    th_z0: f64,
    th_z1: f64,
    th_rad_lp: OnePole,
    vocal_tract: VocalTractZvt<3>,
    in_loop_zin: InLoopZin<4>,
    disp_ap: [Allpass1; 3],
    disp_ap_cur: [f64; 3],
    disp_ap_target: [f64; 3],
    jit_noise: PinkNoise,
    jit_lp: OnePole,
    jit_lp_slow: SlowLp2,
    jit_hi_lp: OnePole,
    jit_target: f64,
    jit_cur: f64,
    jit_slew: f64,
    vt_noise1: PinkNoise,
    vt_noise2: PinkNoise,
    vt_lp1: OnePole,
    vt_lp2: OnePole,
    vt_lp1_slow: SlowLp2,
    vt_lp2_slow: SlowLp2,
    vt_drift1: f64,
    vt_drift2: f64,
    prime_phase: f64,
    prime_env: f64,
    prime_decay: f64,
    onset_bloom_lp: Biquad,
    rad_disp_ap: [Allpass1; 4],
    rad_ap_cur: [f64; 4],
    rad_ap_target: [f64; 4],
    rad_comp_dl: DelayLine,
    rad_dtau_target: f64,
    rad_dtau_cur: f64,
    rad_ap_slew: f64,
    dir_bp1: Biquad,
    dir_bp2: Biquad,
    cone_ap: Allpass1,
    cone_hp: Biquad,
    dc_loop: DcBlocker,
    vent_hp: DcBlocker,
    asym_lp: OnePole,
    asym_dc: DcBlocker,
    asym_hp: Biquad,

    // Radiation & 3-biquad iconic woodwind formant bank
    rad_hp: DcBlocker,
    rad_hp_cl: Biquad,
    expr_lp: OnePole,
    eq_update_ctr: u32,
    f1: Biquad,
    f2: Biquad,
    f3_shelf: Biquad,
    decimator: Decimator2x,

    // Noise, key-click & FX
    noise: PinkNoise,
    breath_bp: Biquad,
    pad_bp: Biquad,
    rod_bp: Biquad,
    fl_jit_lp: OnePole,
    gr_jit_lp: OnePole,
    ambience: StageAmbience,

    // Envelopes & modulation
    active: bool,
    releasing: bool,
    note: f64,
    target_note: f64,
    velocity: f64,
    landing_velocity: f64,
    // Saxophone air follows the diaphragm more slowly than the tongue.
    lip_slew: f64,
    air_slew: f64,
    air_pressure: f64,
    pad_air: f64,
    tenor_flow: f64,
    tenor_body: [Biquad; 4],
    tenor_jet: Biquad,
    /// W6-WB5: Post-junction mouthpiece baffle-jet Strouhal turbulence BPF (gated by u_tot^2)
    baffle_turb_bp: Biquad,
    env: f64,
    attack_rate: f64,
    release_rate: f64,
    click_env: f64,
    click_decay: f64,
    portamento_coeff: f64,
    vib_phase: f64,
    vib_wander: f64,
    fl_phase: f64,
    gr_phase: f64,
    expr_smooth: f64,
    comp_env: f64,
    energy: f64,
    wet_tail_env: f64,

    // v2: fitted voicing, pitch servo, transitions, stereo field, wear
    x: [f64; NX],
    rad: [Biquad; 6],
    rad_shelf: Biquad,
    rad_on: bool,
    lvl_gain: f64,
    zc_lp1: Biquad,
    zc_lp2: Biquad,
    zc_prev: f64,
    zc_n: f64,
    zc_pk: f64,
    zc_arm: bool,
    tune_c: f64,
    tune_mem: [f32; 128],
    f0_now: f64,
    trans: f64,
    trans_rate: f64,
    trans_depth: f64,
    burst: f64,
    throat_bp: Biquad,
    mute_lp: OnePole,
    side_dl: DelayLine,
    side_lp: OnePole,
    wear: Wear,
    wl: [f64; 5],
    w_cents: f64,
    w_leak: f64,
    w_leak_s: f64,
    rel_scale: f64,
    rad_scale: f64,
    kick: f64,
    kick_rate: f64,
    on_lp: OnePole,
    hole_lp: Biquad,
    jaw_vib_eq: Biquad,
    pb_s: f64,
    pb_slow: f64,
    jaw_vib: f64,
    pb_activity: f64,
    stub_lp: OnePole,
    vt_w: f64,
    u_prev: f64,
    bore2: DelayLine,
    t1m: f64,
    t2m: f64,
    ov: f64,
    ov_decay: f64,
    q_dl: DelayLine,
    q_lp: OnePole,
    q_hp: OnePole,
    q_fb: f64,
    q_rad: f64,
    reg_state: f64,
    reg_latched: bool,
    pub(crate) player: PlayerState,
    player_frame: PlayerFrame,
    non_note: NonNoteEngine,
    nn_direct_lp: OnePole,
    tenor_taper_gate: f64,
    nn_rest_sec: f64,
    nn_prepared_breath: bool,
    nn_f0_phase: f64,
    nn_res_in: f64,
    rest_air_noise: PinkNoise,
    rest_air_hp: DcBlocker,
    rest_air_lp: OnePole,
    rest_air_env: f64,
    // W7-R2: Test-safe pre-phonation sub-threshold bore breath (armed only when expression < 0.025)
    pre_breath_armed: bool,
    pre_breath_thump_fired: bool,
    pre_breath_env: f64,
    pre_breath_thump_env: f64,
    pre_breath_thump_phase: f64,
    pre_breath_noise: PinkNoise,
    pre_breath_thump_lp: OnePole,
    pre_breath_slit_bp: Biquad,

    // Fitted 16-mode Iowa Alto Sax resonator + sub-fundamental noise HPFs + ~16 ms control smoothers
    alto_iowa_res: AltoSaxIowaResonator,
    pre_noise_hp: Biquad,
    air_hp1: Biquad,
    air_hp2: Biquad,
    tenor_air_hp: Biquad,
    // W7-R1 / W8-R2: Post-resonator reed-cycle-modulated turbulence + harmonic silk shelf for TenorSax
    tenor_post_noise: PinkNoise,
    tenor_post_prev_n: f64,
    tenor_post_warm_hp: Biquad,
    tenor_post_warm_bp: Biquad,
    tenor_post_jet_hp: Biquad,
    tenor_post_jet_lp: Biquad,
    tenor_post_silk_hp: Biquad,
    tenor_post_silk_shelf: Biquad,
    tenor_post_aperture: f64,
    tenor_post_aperture_prev: f64,
    tenor_post_ujet: f64,
    tenor_post_ujet_prev: f64,
    nn_sustain_hp: Biquad,
    nn_sustain_hp2: Biquad,
    sub_air_lp_hi: OnePole,
    sub_air_lp_lo: OnePole,
    ctl_slew: f64,
    formant_slew: f64,
    emb_smooth: f64,
    throat_smooth: f64,
    subtone_smooth: f64,
    breath_noise_smooth: f64,
    reed_strength_smooth: f64,
    formant_shift_smooth: f64,
    exciter_ssm: ExciterSsm16,
    exciter_feat: ExciterFeatureState,
}

impl ReedVoice {
    pub fn new(kind: ReedKind, fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let spec = kind.spec();
        let max_bore = 4096usize; // headroom down to Contrabassoon Bb0 (29.14 Hz)

        let mut visco_lp = OnePole::new();
        visco_lp.set_cutoff(fs_os, spec.visco_fc * 1.45);
        // 2-shelf fractional-order sqrt(f) viscothermal bore attenuation (~ -3 dB/oct)
        let visco_s1 = Biquad::high_shelf(fs_os, (spec.visco_fc * 0.35).clamp(200.0, fs_os * 0.42), 0.55, -2.2);
        let visco_s2 = Biquad::high_shelf(fs_os, (spec.visco_fc * 1.15).clamp(400.0, fs_os * 0.45), 0.55, -2.6);
        let mut bell_lp = OnePole::new();
        bell_lp.set_cutoff(fs_os, spec.bell_fc);
        let mut th_rad_lp = OnePole::new();
        th_rad_lp.set_cutoff(fs_os, spec.bell_fc);
        let mut rest_air_lp = OnePole::new();
        rest_air_lp.set_cutoff(
            fs_out,
            match kind {
                ReedKind::TenorSax | ReedKind::BaritoneSax | ReedKind::BassClarinet | ReedKind::Bassoon | ReedKind::Contrabassoon => 820.0,
                _ => 980.0,
            },
        );
        let mut asym_lp = OnePole::new();
        asym_lp.set_cutoff(fs_os, 2800.0);
        let mut fl_jit_lp = OnePole::new();
        fl_jit_lp.set_cutoff(fs_os, 4.0);
        let mut gr_jit_lp = OnePole::new();
        gr_jit_lp.set_cutoff(fs_os, 6.0);
        let fs_ctl = fs_os / 32.0;
        let mut jit_lp = OnePole::new();
        jit_lp.set_cutoff(fs_ctl, 4.5);
        let jit_lp_slow = SlowLp2::new(fs_ctl, 3.2);
        let mut jit_hi_lp = OnePole::new();
        jit_hi_lp.set_cutoff(fs_ctl, 18.0);
        let mut vt_lp1 = OnePole::new();
        vt_lp1.set_cutoff(fs_ctl, 2.6);
        let mut vt_lp2 = OnePole::new();
        vt_lp2.set_cutoff(fs_ctl, 3.8);
        let vt_lp1_slow = SlowLp2::new(fs_ctl, 2.6);
        let vt_lp2_slow = SlowLp2::new(fs_ctl, 3.8);
        let onset_bloom_lp = Biquad::lowpass(fs_os, 520.0, 0.7071);
        let mut expr_lp = OnePole::new();
        expr_lp.set_cutoff(fs_os, 3800.0);
        let mut nn_direct_lp = OnePole::new();
        nn_direct_lp.set_cutoff(fs_out, if kind == ReedKind::TenorSax { 2000.0 } else { 3200.0 });
        let mut pre_breath_thump_lp = OnePole::new();
        pre_breath_thump_lp.set_cutoff(fs_out, 240.0);
        let mut sub_air_lp_hi = OnePole::new();
        sub_air_lp_hi.set_cutoff(fs_os, 120.0);
        let mut sub_air_lp_lo = OnePole::new();
        sub_air_lp_lo.set_cutoff(fs_os, 55.0);
        let asym_hp_hz = match kind {
            ReedKind::EbClarinet => 1380.0,
            ReedKind::BassClarinet => 1450.0,
            _ => 1050.0,
        };
        let rad_hp_q = match kind {
            ReedKind::Oboe => 0.536,
            ReedKind::EnglishHorn => 0.688,
            ReedKind::Bassoon => 0.502,
            ReedKind::Contrabassoon => 0.675,
            _ => 0.92,
        };
        let asym_hp = match kind {
            ReedKind::Oboe => Biquad::lowpass(fs_os, 1688.8, 1.282),
            ReedKind::EnglishHorn => Biquad::lowpass(fs_os, 1956.3, 0.500),
            ReedKind::Bassoon => Biquad::lowpass(fs_os, 1551.7, 1.053),
            ReedKind::Contrabassoon => Biquad::lowpass(fs_os, 1378.4, 1.277),
            _ => Biquad::highpass(fs_os, asym_hp_hz, 0.707),
        };

        Self {
            kind,
            fs_os,
            reed_h: 1.0,
            reed_v: 0.0,
            reed_a: 0.0,
            dp_prev: 0.0,
            reed_q2: 0.0,
            reed_v2: 0.0,
            reed_z_prony1: 1.0,
            reed_z_prony2: 1.0,
            tongue_damp: 0.0,
            tongue_damp_dur: 0.0,
            tongue_damp_depth: 0.0,
            bore_delay: DelayLine::new(max_bore),
            visco_lp,
            visco_s1,
            visco_s2,
            bell_lp,
            bell_lp_fc: spec.bell_fc,
            tone_holes: ToneHoleLattice::default(),
            th_z0: 0.0,
            th_z1: 0.0,
            th_rad_lp,
            vocal_tract: VocalTractZvt::default(),
            in_loop_zin: InLoopZin::default(),
            disp_ap: [Allpass1::new(0.0); 3],
            disp_ap_cur: [0.0; 3],
            disp_ap_target: [0.0; 3],
            jit_noise: PinkNoise::new(seed ^ 0x4A49_5450_4154_4831),
            jit_lp,
            jit_lp_slow,
            jit_hi_lp,
            jit_target: 0.0,
            jit_cur: 0.0,
            jit_slew: 1.0 - (-TWO_PI * 35.0 / fs_os).exp(),
            vt_noise1: PinkNoise::new(seed ^ 0x5654_4452_4946_5431),
            vt_noise2: PinkNoise::new(seed ^ 0x5654_4452_4946_5432),
            vt_lp1,
            vt_lp2,
            vt_lp1_slow,
            vt_lp2_slow,
            vt_drift1: 0.0,
            vt_drift2: 0.0,
            prime_phase: 0.0,
            prime_env: 0.0,
            prime_decay: 0.99,
            onset_bloom_lp,
            rad_disp_ap: [Allpass1::new(0.0); 4],
            rad_ap_cur: [0.0; 4],
            rad_ap_target: [0.0; 4],
            rad_comp_dl: DelayLine::new(2048),
            rad_dtau_target: 0.0,
            rad_dtau_cur: 0.0,
            rad_ap_slew: 1.0 - (-TWO_PI * 22.0 / fs_os).exp(),
            dir_bp1: Biquad::bypass(),
            dir_bp2: Biquad::bypass(),
            cone_ap: Allpass1::new(spec.cone_ap_a),
            cone_hp: Biquad::highpass(fs_os, 60.0, 0.7071),
            dc_loop: DcBlocker::new(fs_os, spec.dc_loop_hz),
            vent_hp: DcBlocker::new(fs_os, 380.0),
            asym_lp,
            asym_dc: DcBlocker::new(fs_os, 35.0),
            asym_hp,
            rad_hp: DcBlocker::new(fs_os, spec.rad_hp_hz),
            rad_hp_cl: Biquad::highpass(fs_os, spec.rad_hp_hz, rad_hp_q),
            expr_lp,
            eq_update_ctr: 0,
            f1: Biquad::peaking(fs_os, spec.f1.0, spec.f1.1, spec.f1.2),
            f2: Biquad::peaking(fs_os, spec.f2.0, spec.f2.1, spec.f2.2),
            f3_shelf: Biquad::high_shelf(fs_os, spec.f3_shelf.0, spec.f3_shelf.1, spec.f3_shelf.2),
            decimator: Decimator2x::new(fs_os),
            noise: PinkNoise::new(seed),
            motion: BreathMotion::new(seed, fs_os),
            motion_depth: 1.0,
            breath_bp: if kind == ReedKind::AltoSax {
                Biquad::bandpass_peak(fs_os, 2450.0, 0.72)
            } else {
                Biquad::bandpass_peak(fs_os, 2400.0, 0.80)
            },
            pad_bp: Biquad::bandpass_peak(fs_os, spec.pad_click_hz, 2.4),
            rod_bp: Biquad::bandpass_peak(fs_os, 2800.0, 3.2),
            fl_jit_lp,
            gr_jit_lp,
            ambience: StageAmbience::new(fs_out),
            active: false,
            releasing: false,
            note: spec.note_min + 12.0,
            target_note: spec.note_min + 12.0,
            velocity: 0.8,
            landing_velocity: 0.8,
            lip_slew: 1.0 - (-1.0 / (0.014 * fs_os)).exp(),
            air_slew: 1.0 - (-1.0 / (0.065 * fs_os)).exp(),
            air_pressure: 0.0,
            pad_air: 0.0,
            tenor_flow: 0.0,
            tenor_body: [
                Biquad::peaking(fs_os, 165.0, 0.60, -3.8),
                Biquad::peaking(fs_os, 860.0, 0.72, 4.2),
                Biquad::peaking(fs_os, 4200.0, 0.95, -2.5),
                Biquad::bypass(),
            ],
            tenor_jet: Biquad::bandpass_peak(fs_os, (fs_os * 0.22).min(10500.0), 1.15),
            baffle_turb_bp: Biquad::bandpass_peak(
                fs_os,
                if kind == ReedKind::AltoSax { 3200.0 } else { 2350.0 },
                1.15,
            ),
            env: 0.0,
            attack_rate: 1.0 / (0.025 * fs_os),
            release_rate: 1.0 / (0.068 * fs_os),
            click_env: 0.0,
            click_decay: (-1.0 / (0.008 * fs_os)).exp(),
            portamento_coeff: 1.0 - (-1.0 / (0.010 * fs_os)).exp(),
            vib_phase: 0.0,
            vib_wander: 0.5,
            fl_phase: 0.0,
            gr_phase: 0.0,
            expr_smooth: 0.72,
            comp_env: 0.0,
            energy: 0.0,
            wet_tail_env: 0.0,
            x: tune_x(kind),
            rad: [Biquad::bypass(); 6],
            rad_shelf: Biquad::bypass(),
            rad_on: false,
            lvl_gain: 1.0,
            zc_lp1: Biquad::bypass(),
            zc_lp2: Biquad::bypass(),
            zc_prev: 0.0,
            zc_n: 0.0,
            zc_pk: 0.0,
            zc_arm: false,
            tune_c: 0.0,
            tune_mem: [0.0; 128],
            f0_now: 220.0,
            trans: 0.0,
            trans_rate: 0.0,
            trans_depth: 0.0,
            burst: 0.0,
            throat_bp: Biquad::bandpass_peak(fs_os, spec.reed_f_hz * 0.42, 2.5),
            mute_lp: OnePole::new(),
            side_dl: DelayLine::new(2048),
            side_lp: OnePole::new(),
            wear: Wear::default(),
            wl: [0.0; 5],
            w_cents: 0.0,
            w_leak: 0.0,
            w_leak_s: 0.0,
            rel_scale: 1.0,
            rad_scale: 1.0,
            kick: 0.0,
            kick_rate: 0.0,
            on_lp: OnePole::new(),
            hole_lp: Biquad::bypass(),
            jaw_vib_eq: Biquad::bypass(),
            pb_s: 0.0,
            pb_slow: 0.0,
            jaw_vib: 0.0,
            pb_activity: 0.0,
            stub_lp: OnePole::new(),
            vt_w: 0.0,
            u_prev: 0.0,
            bore2: DelayLine::new(2048),
            t1m: 0.0,
            t2m: 0.0,
            ov: 0.0,
            ov_decay: 0.999,
            q_dl: DelayLine::new(2048),
            q_lp: OnePole::new(),
            q_hp: OnePole::new(),
            q_fb: 0.0,
            q_rad: 0.0,
            reg_state: 0.0,
            reg_latched: false,
            player: PlayerState::new(seed),
            player_frame: PlayerState::new(seed).step(0.0, false, 0.0, 0.0),
            non_note: NonNoteEngine::new(NonNoteProfile::Reed, fs_out, seed ^ 0x4E4E_5244),
            nn_direct_lp,
            tenor_taper_gate: 1.0,
            nn_rest_sec: 0.0,
            nn_prepared_breath: false,
            nn_f0_phase: 0.0,
            nn_res_in: 0.0,
            rest_air_noise: PinkNoise::new(seed ^ 0x4149_5254_4149_4C31),
            rest_air_hp: DcBlocker::new(fs_out, 140.0),
            rest_air_lp,
            rest_air_env: 0.0,
            pre_breath_armed: false,
            pre_breath_thump_fired: false,
            pre_breath_env: 0.0,
            pre_breath_thump_env: 0.0,
            pre_breath_thump_phase: 0.0,
            pre_breath_noise: PinkNoise::new(seed ^ 0x5052_4542_5245_4154),
            pre_breath_thump_lp,
            pre_breath_slit_bp: Biquad::bandpass_peak(fs_out, (fs_out * 0.055).min(2400.0), 0.85),
            alto_iowa_res: if kind == ReedKind::TenorSax {
                AltoSaxIowaResonator::new_tenor(fs_out)
            } else {
                AltoSaxIowaResonator::new(fs_out)
            },
            pre_noise_hp: Biquad::highpass(fs_os, 220.0, 0.7071),
            air_hp1: Biquad::highpass(fs_os, 220.0, 0.7071),
            air_hp2: Biquad::highpass(fs_os, 220.0, 0.7071),
            tenor_air_hp: Biquad::highpass(fs_os, 220.0, 0.7071),
            tenor_post_noise: PinkNoise::new(seed ^ 0x5445_4E4F_5242_5237),
            tenor_post_prev_n: 0.0,
            tenor_post_warm_hp: Biquad::highpass(fs_out, 260.0, 0.7071),
            tenor_post_warm_bp: Biquad::bandpass_peak(fs_out, 580.0, 0.70),
            tenor_post_jet_hp: Biquad::highpass(fs_out, 1280.0, 0.65),
            tenor_post_jet_lp: Biquad::lowpass(fs_out, 2800.0, 0.7071),
            tenor_post_silk_hp: Biquad::highpass(fs_out, (fs_out * 0.178).min(8500.0), 0.7071),
            tenor_post_silk_shelf: Biquad::high_shelf(fs_out, (fs_out * 0.18).min(8500.0), 0.75, 4.5),
            tenor_post_aperture: 0.5,
            tenor_post_aperture_prev: 0.5,
            tenor_post_ujet: 0.0,
            tenor_post_ujet_prev: 0.0,
            nn_sustain_hp: Biquad::highpass(fs_out, 220.0, 0.7071),
            nn_sustain_hp2: Biquad::highpass(fs_out, 720.0, 0.7071),
            sub_air_lp_hi,
            sub_air_lp_lo,
            ctl_slew: 1.0 - (-1.0 / (0.016 * fs_os)).exp(),
            formant_slew: 1.0 - (-1.0 / (0.045 * fs_os)).exp(),
            emb_smooth: 0.50,
            throat_smooth: 0.50,
            subtone_smooth: 0.30,
            breath_noise_smooth: 1.0,
            reed_strength_smooth: 0.50,
            formant_shift_smooth: 0.50,
            exciter_ssm: match kind {
                ReedKind::AltoSax => ExciterSsm16::new(fs_out, ALTO_SAX_EXCITER_SSM16),
                ReedKind::TenorSax => ExciterSsm16::new(fs_out, TENOR_SAX_EXCITER_SSM16),
                _ => ExciterSsm16::identity_zero(fs_out),
            },
            exciter_feat: ExciterFeatureState::new(fs_out),
        }
        .init()
    }

    fn init(mut self) -> Self {
        self.mute_lp.set_cutoff(self.fs_os, 900.0);
        self.side_lp.set_cutoff(self.fs_os * 0.5, 5200.0);
        self.rebuild_rad(1.0);
        let default_p = ReedParams::default();
        self.update_vocal_tract(&default_p, self.expr_smooth);
        self.update_in_loop_zin(self.f0_now);
        self.update_tone_holes(&default_p, self.f0_now);
        self.update_disp_allpass(self.f0_now, 0.0);
        self.update_rad_partial_dance(self.f0_now);
        self.snap_allpass_targets();
        self
    }

    /// Update 3-stage calibrated 1st-order allpass dispersion cascade inside the bore loop.
    /// Break frequencies track `f0` with a safe floor so total phase delay always stays
    /// below ~10% of the bore delay (zero clamping at high notes, exact compensation in `d_filt`).
    #[inline]
    fn update_disp_allpass(&mut self, f0: f64, mod_sig: f64) {
        let spec = self.kind.spec();
        let (base_fc, mult_f0, mod_depth): ([f64; 3], [f64; 3], f64) = if spec.bore == BoreType::Cylindrical {
            if self.kind == ReedKind::BassClarinet {
                ([2000.0, 3600.0, 6400.0], [7.5, 11.5, 17.5], 0.18)
            } else {
                ([2400.0, 4200.0, 7500.0], [8.5, 13.5, 21.0], 0.16)
            }
        } else if self.kind == ReedKind::AltoSax {
            // Preserve authentic cane-reed upper-partial phase coherence (PLV H2-H10) on AltoSax.
            ([1450.0, 2650.0, 4900.0], [6.5, 10.5, 16.0], 0.0)
        } else if matches!(self.kind, ReedKind::TenorSax | ReedKind::BaritoneSax) {
            ([1450.0, 2650.0, 4900.0], [6.5, 10.5, 16.0], 0.24)
        } else {
            ([2000.0, 3600.0, 6500.0], [7.5, 12.0, 18.0], 0.18)
        };
        let m = mod_sig.clamp(-1.0, 1.0);
        // Orthogonal per-stage modulation signs preserve mean delay while spreading upper-partial phases
        let signs = [1.0, -0.75, 0.55];
        let fc_hi = 0.42 * self.fs_os;
        for k in 0..3 {
            let fc_nom = base_fc[k].max(mult_f0[k] * f0);
            let fc = (fc_nom * (1.0 + mod_depth * signs[k] * m))
                .max(5.0 * f0)
                .clamp(250.0, fc_hi);
            let t = (std::f64::consts::PI * fc / self.fs_os).tan();
            let a = ((t - 1.0) / (t + 1.0)).clamp(-0.86, 0.65);
            self.disp_ap_target[k] = a;
        }
    }

    #[inline]
    fn snap_allpass_targets(&mut self) {
        for k in 0..3 {
            self.disp_ap_cur[k] = self.disp_ap_target[k];
            self.disp_ap[k].set_coeff(self.disp_ap_cur[k]);
        }
        for k in 0..4 {
            self.rad_ap_cur[k] = self.rad_ap_target[k];
            self.rad_disp_ap[k].set_coeff(self.rad_ap_cur[k]);
        }
        self.rad_dtau_cur = self.rad_dtau_target;
    }

    /// Exact analytical phase delay (in oversampled samples) of the 3-stage bore
    /// allpass dispersion cascade at fundamental `f0`.
    #[inline]
    fn disp_phase_delay(&self, f0: f64) -> f64 {
        self.disp_ap[0].phase_delay(self.fs_os, f0)
            + self.disp_ap[1].phase_delay(self.fs_os, f0)
            + self.disp_ap[2].phase_delay(self.fs_os, f0)
    }

    #[inline]
    fn process_disp_cascade(&mut self, x: f64) -> f64 {
        for k in 0..3 {
            self.disp_ap_cur[k] += self.rad_ap_slew * (self.disp_ap_target[k] - self.disp_ap_cur[k]);
            self.disp_ap[k].set_coeff(self.disp_ap_cur[k]);
        }
        let y0 = self.disp_ap[0].process(x);
        let y1 = self.disp_ap[1].process(y0);
        self.disp_ap[2].process(y1)
    }

    /// Update time-varying radiation allpass dispersion (bell-vs-tone-hole path
    /// phase decorrelation; passive unity magnitude, exact f0 phase-delay compensation
    /// via `rad_comp_dl`) and orthogonal zero-mean directivity partial-dance sections.
    #[inline]
    fn update_rad_partial_dance(&mut self, f0: f64) {
        let m_on = self.motion_depth.clamp(0.0, 2.0) * self.env;
        let fc_hi = 0.42 * self.fs_os;
        // 4-stage passive radiation allpass sweeping smoothly via slow organic vt_drift
        // relaxes upper-harmonic PLV_h2_5 from ~0.95 toward ~0.70 with 0.00 dB coloration,
        // while `rad_comp_dl` cancels the f0 phase shift in lockstep (0.00 cents wobble, zero FM rumble).
        let (m_disp, m_disp2, ap_depth, dir_scale) = if self.kind == ReedKind::AltoSax {
            // Real AltoSax is tightly phase-locked (PLV H2-5 ~ 0.93, H6-10 ~ 0.60, GD_spd ~ 0.27 ms);
            // keep radiation allpass dispersion bypassed and directivity subtle for crisp cane focus.
            (
                0.0,
                0.0,
                0.0,
                0.08,
            )
        } else {
            (
                ((0.85 * self.vt_drift1 + 0.55 * self.vt_drift2 + 0.55 * self.jit_cur) * 1.25).tanh() * m_on.min(1.5),
                ((0.55 * self.vt_drift1 + 0.85 * self.vt_drift2 - 0.45 * self.jit_cur) * 1.25).tanh() * m_on.min(1.5),
                0.74,
                1.0,
            )
        };
        let mults = [1.45, 2.10, 3.00, 4.30];
        let ap_hi = ap_depth * (0.70 / 0.74);
        let mods = [ap_depth * m_disp, ap_depth * m_disp2, ap_hi * m_disp, ap_hi * m_disp2];
        let mut tau_nom = 0.0;
        let mut tau_mod = 0.0;
        for k in 0..4 {
            let fc_nom = (mults[k] * f0).clamp(80.0, fc_hi);
            let t_nom = (std::f64::consts::PI * fc_nom / self.fs_os).tan();
            let a_nom = ((t_nom - 1.0) / (t_nom + 1.0)).clamp(-0.96, 0.70);
            tau_nom += Allpass1::new(a_nom).phase_delay(self.fs_os, f0);

            let fc = (fc_nom * (1.0 + mods[k])).clamp(0.45 * f0.max(40.0), fc_hi);
            let t = (std::f64::consts::PI * fc / self.fs_os).tan();
            let a = ((t - 1.0) / (t + 1.0)).clamp(-0.97, 0.70);
            self.rad_ap_target[k] = a;
            tau_mod += Allpass1::new(a).phase_delay(self.fs_os, f0);
        }
        let d0 = (0.0028 * self.fs_os).clamp(24.0, 960.0);
        self.rad_dtau_target = (tau_mod - tau_nom).clamp(-(d0 - 4.0), d0 - 4.0);

        // Orthogonal zero-mean bell/tone-hole interference directivity (H2-H4 & H5-H8)
        let db1 = 3.5 * dir_scale * self.vt_drift1 * m_on.min(1.5);
        let db2 = 4.0 * dir_scale * self.vt_drift2 * m_on.min(1.5);
        self.dir_bp1.set_coeffs_from(if db1.abs() > 1e-4 {
            let f_b1 = (2.7 * f0 * (1.0 + 0.16 * self.vt_drift2)).clamp(150.0, 0.40 * self.fs_os);
            Biquad::peaking(self.fs_os, f_b1, 1.30, db1.clamp(-5.5, 5.5))
        } else {
            Biquad::bypass()
        });
        self.dir_bp2.set_coeffs_from(if db2.abs() > 1e-4 {
            let f_b2 = (5.8 * f0 * (1.0 - 0.16 * self.vt_drift1)).clamp(300.0, 0.42 * self.fs_os);
            Biquad::peaking(self.fs_os, f_b2, 1.40, db2.clamp(-6.0, 6.0))
        } else {
            Biquad::bypass()
        });
    }

    #[inline]
    fn process_rad_disp(&mut self, x: f64) -> f64 {
        if self.kind == ReedKind::AltoSax {
            // Bypass artificial 4-stage radiation phase-smearing on AltoSax so harmonic group-delay
            // spread (~0.27 ms) and upper-partial PLV (H2-H10) match real cane-reed measurements.
            return x;
        }
        let s = self.rad_ap_slew;
        self.rad_dtau_cur += s * (self.rad_dtau_target - self.rad_dtau_cur);
        for k in 0..4 {
            self.rad_ap_cur[k] += s * (self.rad_ap_target[k] - self.rad_ap_cur[k]);
            self.rad_disp_ap[k].set_coeff(self.rad_ap_cur[k]);
        }
        let y0 = self.rad_disp_ap[0].process(x);
        let y1 = self.rad_disp_ap[1].process(y0);
        let y2 = self.rad_disp_ap[2].process(y1);
        let y3 = self.rad_disp_ap[3].process(y2);
        self.rad_comp_dl.write(y3);
        let d0 = (0.0028 * self.fs_os).clamp(24.0, 960.0);
        let d_read = (d0 - self.rad_dtau_cur).clamp(2.0, 2000.0);
        self.rad_comp_dl.read_cubic(d_read)
    }

    #[inline]
    fn virtual_player_depth(&self) -> f64 {
        match self.player.mode {
            ExpressionMode::Manual => 0.0,
            _ => self.player.virtual_player.clamp(0.0, 1.0),
        }
    }

    /// Update bidirectional 3-formant upstream vocal-tract impedance `Z_vt(z)` (Moonshot 8).
    /// Active by default at `throat = 0.5` and couples `F1` (350-650 Hz), `F2` (1050-1850 Hz),
    /// and palatal/oral-cavity `F3` (2400-3600 Hz) smoothly to `throat`, `expression`, `f0` register,
    /// and audio-rate `jaw_vib`.
    #[inline]
    fn update_vocal_tract(&mut self, _p: &ReedParams, e: f64) {
        let spec = self.kind.spec();
        let vp = self.virtual_player_depth();
        let t_comod = 0.22 * vp * (self.expr_smooth - 0.65);
        let t_norm = (self.throat_smooth + t_comod).clamp(0.0, 1.0);
        let kq = if spec.bore == BoreType::Cylindrical { 1.0 } else { 0.5 };
        // Active by default at throat = 0.5 (scale = 1.0), spanning ~0.45x..1.55x across throat
        let tract_scale = (0.45 + 1.10 * t_norm) * (0.72 + 0.38 * e);
        // Smooth f0 register coupling [0..1] across the instrument's playing range
        let reg_norm = ((self.note - spec.note_min) / (spec.note_max - spec.note_min).max(1.0)).clamp(0.0, 1.0);

        let (f1, q1, r1, f2, q2, r2, f3, q3, r3, r_sub) = match self.kind {
            // Saxophones: F1 ~ 350..650 Hz, F2 ~ 1050..1850 Hz, F3 ~ 2400..3600 Hz (oral cavity)
            ReedKind::SopranoSax => (
                (470.0 + 115.0 * (1.0 - t_norm) + 65.0 * e + 30.0 * reg_norm).clamp(380.0, 650.0),
                4.8,
                0.15 * kq * tract_scale,
                (1260.0 + 290.0 * t_norm + 170.0 * e + 80.0 * reg_norm).clamp(1120.0, 1850.0),
                6.2,
                0.21 * kq * tract_scale,
                (2750.0 + 420.0 * t_norm + 260.0 * e + 150.0 * reg_norm).clamp(2500.0, 3600.0),
                7.2,
                0.14 * kq * tract_scale,
                0.014 * kq,
            ),
            ReedKind::AltoSax => (
                (510.0 + 145.0 * (1.0 - t_norm) + 85.0 * e + 30.0 * reg_norm).clamp(450.0, 760.0),
                4.8,
                0.16 * kq * tract_scale,
                (1210.0 + 320.0 * t_norm + 195.0 * e + 80.0 * reg_norm).clamp(1120.0, 1850.0),
                6.2,
                0.22 * kq * tract_scale,
                (2600.0 + 440.0 * t_norm + 260.0 * e + 150.0 * reg_norm).clamp(2400.0, 3600.0),
                7.0,
                0.08 * kq * tract_scale * (0.50 + 0.60 * e),
                0.014 * kq,
            ),
            ReedKind::TenorSax => (
                (485.0 + 150.0 * (1.0 - t_norm) + 95.0 * e + 30.0 * reg_norm).clamp(440.0, 760.0),
                4.6,
                0.17 * kq * tract_scale,
                (1170.0 + 325.0 * t_norm + 205.0 * e + 80.0 * reg_norm).clamp(1100.0, 1850.0),
                6.0,
                0.23 * kq * tract_scale,
                (2480.0 + 400.0 * t_norm + 250.0 * e + 140.0 * reg_norm).clamp(2400.0, 3500.0),
                6.6,
                0.08 * kq * tract_scale * (0.50 + 0.60 * e),
                0.015 * kq,
            ),
            ReedKind::BaritoneSax => (
                (370.0 + 130.0 * (1.0 - t_norm) + 75.0 * e + 30.0 * reg_norm).clamp(350.0, 640.0),
                4.5,
                0.16 * kq * tract_scale,
                (1080.0 + 300.0 * t_norm + 185.0 * e + 75.0 * reg_norm).clamp(1050.0, 1780.0),
                5.8,
                0.21 * kq * tract_scale,
                (2400.0 + 360.0 * t_norm + 220.0 * e + 120.0 * reg_norm).clamp(2400.0, 3300.0),
                6.4,
                0.12 * kq * tract_scale,
                0.014 * kq,
            ),
            // Clarinets: F1 ~ 550..850 Hz, F2 ~ 1400..2200 Hz, subtle F3 ~ 2800..3500 Hz
            ReedKind::EbClarinet => (
                (600.0 + 155.0 * (1.0 - t_norm) + 95.0 * e).clamp(550.0, 850.0),
                5.4,
                0.13 * kq * tract_scale,
                (1520.0 + 420.0 * t_norm + 260.0 * e).clamp(1400.0, 2200.0),
                7.0,
                0.19 * kq * tract_scale,
                (3000.0 + 300.0 * t_norm + 150.0 * e).clamp(2800.0, 3600.0),
                7.5,
                0.06 * kq * tract_scale,
                0.012 * kq,
            ),
            ReedKind::BbClarinet => (
                (575.0 + 165.0 * (1.0 - t_norm) + 105.0 * e).clamp(550.0, 850.0),
                5.2,
                0.14 * kq * tract_scale,
                (1450.0 + 450.0 * t_norm + 290.0 * e).clamp(1400.0, 2200.0),
                6.8,
                0.20 * kq * tract_scale,
                (2850.0 + 320.0 * t_norm + 160.0 * e).clamp(2700.0, 3500.0),
                7.2,
                0.06 * kq * tract_scale,
                0.012 * kq,
            ),
            ReedKind::BassClarinet => (
                (550.0 + 155.0 * (1.0 - t_norm) + 100.0 * e).clamp(550.0, 850.0),
                5.0,
                0.13 * kq * tract_scale,
                (1400.0 + 410.0 * t_norm + 250.0 * e).clamp(1400.0, 2200.0),
                6.4,
                0.18 * kq * tract_scale,
                (2600.0 + 280.0 * t_norm + 140.0 * e).clamp(2450.0, 3300.0),
                6.8,
                0.05 * kq * tract_scale,
                0.012 * kq,
            ),
            // Double reeds: scaled gently so the narrow staple remains dominant
            ReedKind::Oboe | ReedKind::EnglishHorn => (
                (535.0 + 160.0 * (1.0 - t_norm) + 100.0 * e).clamp(520.0, 800.0),
                4.8,
                0.09 * kq * tract_scale,
                (1380.0 + 400.0 * t_norm + 260.0 * e).clamp(1350.0, 2050.0),
                6.2,
                0.13 * kq * tract_scale,
                (2750.0 + 280.0 * t_norm + 150.0 * e).clamp(2600.0, 3400.0),
                7.0,
                0.04 * kq * tract_scale,
                0.010 * kq,
            ),
            ReedKind::Bassoon | ReedKind::Contrabassoon => (
                (395.0 + 135.0 * (1.0 - t_norm) + 90.0 * e).clamp(380.0, 620.0),
                4.6,
                0.08 * kq * tract_scale,
                (1080.0 + 310.0 * t_norm + 210.0 * e).clamp(1050.0, 1600.0),
                6.0,
                0.12 * kq * tract_scale,
                (2450.0 + 240.0 * t_norm + 120.0 * e).clamp(2400.0, 3100.0),
                6.5,
                0.03 * kq * tract_scale,
                0.010 * kq,
            ),
        };
        self.vocal_tract.set_r_sub(r_sub);
        // Gentle orthogonal VocalTractZvt formant micro-drift + audio-rate jaw-vibrato
        // oral-cavity coupling on Alto & Tenor Sax (F1/F2/F3 articulatory resonance!).
        let jv = if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
            self.jaw_vib
        } else {
            0.0
        };
        let drift_scale = if self.kind == ReedKind::AltoSax { 0.14 } else { 1.0 };
        let f1_eff = (f1 * (1.0 + 0.028 * drift_scale * self.vt_drift1 + 0.055 * jv)).clamp(180.0, 0.35 * self.fs_os);
        let f2_eff = (f2 * (1.0 + 0.030 * drift_scale * self.vt_drift2 - 0.055 * jv)).clamp(350.0, 0.40 * self.fs_os);
        let f3_eff = (f3 * (1.0 + 0.025 * drift_scale * (self.vt_drift1 - self.vt_drift2) - 0.065 * jv)).clamp(1200.0, 0.42 * self.fs_os);
        let r1_eff = (r1 * (1.0 + 0.12 * drift_scale * self.vt_drift1 - 0.14 * jv)).max(0.0);
        let r2_eff = (r2 * (1.0 + 0.14 * drift_scale * self.vt_drift2 - 0.16 * jv)).max(0.0);
        let r3_eff = (r3 * (1.0 + 0.12 * drift_scale * self.vt_drift2 - 0.22 * jv)).max(0.0);
        self.vocal_tract.set_formant(0, self.fs_os, f1_eff, q1, r1_eff);
        self.vocal_tract.set_formant(1, self.fs_os, f2_eff, q2, r2_eff);
        self.vocal_tract.set_formant(2, self.fs_os, f3_eff, q3, r3_eff);
    }

    /// Update CHIMERAX #1 measured chromatic 4-mode passive input impedance `InLoopZin<4>`
    /// coupled INSIDE the Citardauq ZDF Bernoulli solve for `AltoSax` and `TenorSax`.
    #[inline]
    fn update_in_loop_zin(&mut self, f0: f64) {
        match self.kind {
            ReedKind::TenorSax => {
                self.in_loop_zin.set_from_table(&TENOR_SAX_UNSW_ZIN, self.fs_os, self.note, f0, 0.032, 0.42);
            }
            ReedKind::AltoSax => {
                self.in_loop_zin.set_from_table(&ALTO_SAX_UNSW_ZIN, self.fs_os, self.note, f0, 0.014, 0.42);
            }
            _ => {}
        }
    }

    /// Update 2-hole adapted WDF tone-hole shunt lattice from note register and key state.
    #[inline]
    fn update_tone_holes(&mut self, p: &ReedParams, f0: f64) {
        let spec = self.kind.spec();
        let reg_norm = ((self.note - spec.note_min) / (spec.note_max - spec.note_min).max(1.0)).clamp(0.0, 1.0);
        // Hole 0: upstream closed chimney (opens on half-hole, alt fingering, key/pad transitions)
        let g0 = (0.35 * p.half_hole.clamp(0.0, 1.0)
            + 0.16 * p.alt_fingering.clamp(0.0, 1.0)
            + 0.35 * self.trans * self.trans_depth)
            .clamp(0.0, 0.85);
        // Hole 1: active open tone-hole at register cutoff (nearly closed on lowest bell note, open up the scale)
        let g1 = (0.02 + 0.90 * smoothstep(reg_norm * 1.45) + 0.08 * p.alt_fingering.clamp(0.0, 1.0))
            .clamp(0.02, 0.98);
        let f_th = (self.bell_lp_fc * (0.95 + 0.55 * reg_norm) * (1.0 + 0.025 * self.vt_drift2))
            .max(f0 * 2.2)
            .clamp(650.0, 0.32 * self.fs_os);
        let l_open = 1.0 / (2.0 * TWO_PI * f_th);
        let f_closed = (4.5 * f_th).clamp(4000.0, 0.42 * self.fs_os);
        let c_closed = 1.0 / (std::f64::consts::PI * f_closed);
        let r_rad_open = (0.018 + 0.018 * reg_norm) * (1.0 - 0.35 * p.bell_mute.clamp(0.0, 1.0));
        self.tone_holes.holes[0].set_opening(self.fs_os, 1.0, c_closed * 0.85, l_open * 1.15, r_rad_open, g0);
        self.tone_holes.holes[1].set_opening(self.fs_os, 1.0, c_closed, l_open, r_rad_open, g1);
    }

    /// Process the in-loop 2-hole WDF tone-hole cascade terminated by `bell_lp`.
    /// Returns `(p_ref_pos, bell_and_hole_rad, hole_only_rad)` where `p_ref_pos` has
    /// `+1` DC reflection polarity matching `bell_lp`.
    #[inline]
    fn process_tone_holes_and_bell(&mut self, p_in: f64) -> (f64, f64, f64) {
        let (r0_up, t0_dn, rad0) = self.tone_holes.holes[0].scatter(p_in, self.th_z0);
        let (r1_up, t1_dn, rad1) = self.tone_holes.holes[1].scatter(t0_dn, self.th_z1);
        let p_bell = self.bell_lp.process(t1_dn);
        self.th_z0 = r1_up;
        self.th_z1 = -p_bell;

        // Conservation-matched radiation: bell high-pass + open tone-hole monopole flow radiation
        let u_half = 0.5 * (self.tone_holes.holes[0].last_flow() + self.tone_holes.holes[1].last_flow());
        let u_hp = u_half - self.th_rad_lp.process(u_half);
        let hole_rad = u_hp + 0.30 * (rad0 + rad1);
        let total_rad = (t1_dn - p_bell) + hole_rad;
        (-r0_up, total_rad, hole_rad)
    }

    /// Exact analytical phase delay (in oversampled samples) of the 2-hole WDF
    /// tone-hole lattice + `bell_lp` cascade at frequency `f0`, so pitch stays exact.
    #[inline]
    fn wdf_bell_phase_delay(&self, f0: f64) -> f64 {
        let w = TWO_PI * f0 / self.fs_os;
        if w < 1e-6 {
            return self.bell_lp.phase_delay(self.fs_os, f0) + 2.0;
        }
        let (sw, cw) = w.sin_cos();
        // Bell OnePole response H_bell(e^{jw}) = (1 - a) / (1 - a e^{-jw})
        let fc = self.bell_lp_fc.clamp(10.0, self.fs_os * 0.48);
        let a = (-TWO_PI * fc / self.fs_os).exp();
        let d_re = 1.0 - a * cw;
        let d_im = a * sw;
        let d2 = d_re * d_re + d_im * d_im;
        let hb_re = (1.0 - a) * d_re / d2;
        let hb_im = -(1.0 - a) * d_im / d2;

        // Gamma_bell = -e^{-jw} * H_bell = (-cw + j*sw) * (hb_re + j*hb_im)
        let gb_re = -cw * hb_re - sw * hb_im;
        let gb_im = -cw * hb_im + sw * hb_re;

        // Cascade backward through Hole 1 -> z^-1 -> Hole 0
        let (r1, t1) = self.tone_holes.holes[1].rt_at(w);
        let g1 = cascade_reflect(r1, t1, (gb_re, gb_im));
        // Gamma_mid = e^{-jw} * g1 = (cw - j*sw) * g1
        let gm = (cw * g1.0 + sw * g1.1, cw * g1.1 - sw * g1.0);
        let (r0, t0) = self.tone_holes.holes[0].rt_at(w);
        let g0 = cascade_reflect(r0, t0, gm);

        // Positive-polarity reflection H_pos = -g0
        let mut phi = -(-g0.1).atan2(-g0.0);
        if phi < 0.0 {
            phi += TWO_PI;
        }
        phi / w
    }

    /// Static part of the fitted radiation chain (tone-hole lattice / bell / body sections).
    fn rebuild_rad(&mut self, scale: f64) {
        self.rad_on = false;
        for i in 0..6 {
            let (f, q, g) = (self.x[3 * i], self.x[3 * i + 1], self.x[3 * i + 2]);
            self.rad[i].set_coeffs_from(if g.abs() > 1e-9 {
                self.rad_on = true;
                Biquad::peaking(self.fs_os, (f * scale).clamp(30.0, 20000.0), q.clamp(0.3, 8.0), g)
            } else {
                Biquad::bypass()
            });
        }
    }

    pub(crate) fn set_x(&mut self, i: usize, v: f64) {
        if i < NX {
            self.x[i] = v;
            self.rebuild_rad(1.0);
        }
    }

    pub(crate) fn set_wear(&mut self, w: Wear) {
        self.wear = w;
        for (i, d) in [WearDomain::Tuning, WearDomain::Exciter, WearDomain::Loss, WearDomain::Noise, WearDomain::Structure]
            .into_iter()
            .enumerate()
        {
            self.wl[i] = w.level(d);
        }
        self.wear_note(self.target_note);
    }

    /// Per-tone-hole condition: the same pad leaks and the same hole is out of tune every time.
    fn wear_note(&mut self, note: f64) {
        if self.wear.is_mint() {
            self.w_cents = 0.0;
            self.w_leak = 0.0;
            return;
        }
        let spec = self.kind.spec();
        let n = note.round().clamp(0.0, 127.0) as u32;
        let low = (1.0 - (note - spec.note_min) / 14.0).clamp(0.0, 1.0);
        self.w_cents = self.wl[0] * 14.0 * self.wear.part_gauss(n, 1)
            - self.wl[4] * (6.0 + 8.0 * self.wear.part(900, 2).abs());
        self.w_leak = self.wl[2] * (0.006 + 0.03 * low) * (0.4 + 0.6 * self.wear.part(n, 3).abs())
            + 0.05 * self.wear.fault(n, 4, WearDomain::Loss, 0.25);
    }

    fn breaks(&self) -> f64 {
        match self.kind {
            ReedKind::SopranoSax => 72.5,
            ReedKind::AltoSax => 65.5,
            ReedKind::TenorSax => 60.5,
            ReedKind::BaritoneSax => 53.5,
            ReedKind::Oboe => 73.5,
            ReedKind::EnglishHorn => 66.5,
            ReedKind::Bassoon => 53.5,
            ReedKind::Contrabassoon => 41.5,
            _ => self.kind.spec().break_note + 0.5,
        }
    }

    /// Reset deterministic recurrent state of the Moonshot 3 `ExciterSSM-16` micro-residual.
    pub fn reset_exciter_ssm(&mut self) {
        self.exciter_ssm.reset();
        self.exciter_feat.reset();
    }

    /// Update sample rate for the Moonshot 3 `ExciterSSM-16` ZOH discretization & feature state.
    pub fn set_sample_rate(&mut self, fs: f64) {
        let fs_safe = if fs.is_finite() && fs > 1.0 { fs } else { 48_000.0 };
        self.exciter_ssm.set_sample_rate(fs_safe);
        self.exciter_feat.set_sample_rate(fs_safe);
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &ReedParams) {
        let spec = self.kind.spec();
        let vel_clamped = velocity.clamp(0.05, 1.0);
        let was_cold = !self.active || self.env == 0.0;
        let phrase_gap = self.nn_rest_sec;
        let tg = p.tongue.clamp(0.0, 1.0);
        let kick_target = (self.x[25] * (0.25 + 0.75 * vel_clamped) * (0.5 + tg)).min(0.98);
        if self.nn_rest_sec >= 0.120 && (!self.active || self.releasing) && !self.nn_prepared_breath {
            self.non_note.trigger_breath_intake(self.nn_rest_sec, vel_clamped);
        }
        self.nn_rest_sec = 0.0;
        self.nn_prepared_breath = false;
        if (note - self.target_note).abs() > 0.01 {
            self.non_note.trigger_bore_click(midi_to_hz(note), vel_clamped);
        }
        if !self.active {
            self.bore_delay.clear();
            self.bore2.clear();
            self.q_dl.clear();
            self.q_lp.reset();
            self.q_hp.reset();
            self.stub_lp.reset();
            self.visco_lp.reset();
            self.visco_s1.reset();
            self.visco_s2.reset();
            self.reg_state = 0.0;
            self.reg_latched = false;
            self.bell_lp.reset();
            self.tone_holes.reset();
            self.th_z0 = 0.0;
            self.th_z1 = 0.0;
            self.th_rad_lp.reset();
            self.vocal_tract.reset();
            self.in_loop_zin.reset();
            for ap in &mut self.disp_ap {
                ap.reset();
            }
            for ap in &mut self.rad_disp_ap {
                ap.reset();
            }
            self.rad_comp_dl.clear();
            self.rad_dtau_target = 0.0;
            self.rad_dtau_cur = 0.0;
            self.dir_bp1.reset();
            self.dir_bp2.reset();
            if self.kind == ReedKind::AltoSax {
                self.jit_lp_slow.reset();
                self.vt_lp1_slow.reset();
                self.vt_lp2_slow.reset();
            }
            self.jit_target = 0.0;
            self.jit_cur = 0.0;
            self.vt_drift1 = 0.0;
            self.vt_drift2 = 0.0;
            self.prime_phase = 0.0;
            self.prime_env = 0.0;
            self.onset_bloom_lp.reset();
            self.cone_ap.reset();
            self.cone_hp.reset();
            self.dc_loop.reset();
            self.vent_hp.reset();
            self.asym_lp.reset();
            self.asym_dc.reset();
            self.asym_hp.reset();
            self.rad_hp.reset();
            self.rad_hp_cl.reset();
            self.expr_lp.reset();
            self.eq_update_ctr = 0;
            self.f1.reset();
            self.f2.reset();
            self.f3_shelf.reset();
            self.decimator.reset();
            if spec.bore == BoreType::Cylindrical {
                self.reed_h = 0.95;
                self.reed_v = 0.0;
                self.reed_a = 0.0;
                self.dp_prev = 0.0;
                self.env = 0.0;
            } else {
                self.reed_h = if self.sax() { 0.88 } else { 0.75 };
                self.reed_v = if self.sax() { -4.0 } else { -8.0 };
                self.reed_a = 0.0;
                self.dp_prev = if self.sax() { 0.18 } else { 0.25 };
                self.reed_q2 = 0.0;
                self.reed_v2 = 0.0;
                self.reed_z_prony1 = self.reed_h;
                self.reed_z_prony2 = self.reed_h;
                self.env = 0.0;
            }
            self.expr_smooth = p.expression.clamp(0.0, 1.0);
            self.emb_smooth = p.embouchure.clamp(0.0, 1.0);
            self.throat_smooth = p.throat.clamp(0.0, 1.0);
            self.subtone_smooth = p.sub_tone.clamp(0.0, 1.0);
            self.breath_noise_smooth = p.breath_noise.clamp(0.0, 4.0);
            self.reed_strength_smooth = p.reed_strength.clamp(0.0, 1.0);
            self.formant_shift_smooth = p.formant_shift.clamp(0.0, 1.0);
            self.alto_iowa_res.reset();
            self.exciter_ssm.reset();
            self.exciter_feat.reset();
            self.pre_noise_hp.reset();
            self.air_hp1.reset();
            self.air_hp2.reset();
            self.tenor_air_hp.reset();
            self.nn_sustain_hp.reset();
            self.nn_sustain_hp2.reset();
            self.sub_air_lp_hi.reset();
            self.sub_air_lp_lo.reset();
            self.note = note;
            self.pb_s = p.pitch_bend + p.note_bend;
            self.pb_slow = self.pb_s;
            self.jaw_vib = 0.0;
            self.jaw_vib_eq.reset();
            self.jaw_vib_eq.set_coeffs_from(Biquad::bypass());
            self.pb_activity = if self.pb_s.abs() > 0.01 { 1.0 } else { 0.0 };
            self.energy = 0.0;
            self.zc_lp1.reset();
            self.zc_lp2.reset();
            self.zc_prev = 0.0;
            self.zc_pk = 0.0;
            self.zc_arm = false;
            self.zc_n = 0.0;
            self.rad_shelf.reset();
            self.hole_lp.reset();
            for b in &mut self.rad {
                b.reset();
            }
            self.throat_bp.reset();
            self.mute_lp.reset();
            self.trans = 0.0;
            let f0_init = midi_to_hz(note).clamp(24.0, 2600.0);
            if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
                self.alto_iowa_res.set_f0(f0_init, 1.0);
            }
            let air_hp_fc = (0.85 * f0_init).clamp(110.0, 0.35 * self.fs_os);
            let air_hp2_fc = if self.kind == ReedKind::AltoSax {
                (1.65 * f0_init).max(720.0).clamp(220.0, 0.38 * self.fs_os)
            } else {
                air_hp_fc
            };
            self.pre_noise_hp.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp2_fc, 0.7071));
            self.air_hp1.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp_fc, 0.7071));
            self.air_hp2.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp2_fc, 0.7071));
            self.tenor_air_hp.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp_fc, 0.7071));
            let fs_out = self.fs_os * 0.5;
            self.nn_sustain_hp.set_coeffs_from(Biquad::highpass(
                fs_out,
                air_hp_fc.min(0.40 * fs_out),
                0.7071,
            ));
            self.nn_sustain_hp2.set_coeffs_from(Biquad::highpass(
                fs_out,
                air_hp2_fc.min(0.40 * fs_out),
                0.7071,
            ));
            self.update_disp_allpass(f0_init, 0.0);
            self.update_rad_partial_dance(f0_init);
            self.snap_allpass_targets();
            self.onset_bloom_lp.set_coeffs_from(Biquad::lowpass(
                self.fs_os,
                (1.22 * f0_init).clamp(80.0, 0.3 * self.fs_os),
                0.7071,
            ));
            // Pre-prime conical sax mouth/bore onset ramp on fresh note_on so H1 speaks
            // cleanly first without a 20 ms dead-silence delay or premature H2 overshoot.
            if self.sax() {
                let expr_gate = (self.expr_smooth / 0.05).clamp(0.0, 1.0);
                let env_prime = if self.kind == ReedKind::AltoSax {
                    ((0.56 + 0.24 * vel_clamped) * (0.72 + 0.28 * tg) * expr_gate)
                        .min(kick_target * 0.94)
                } else {
                    ((0.48 + 0.24 * vel_clamped) * (0.65 + 0.35 * tg) * expr_gate)
                        .min(kick_target * 0.90)
                };
                self.env = env_prime;
                let p_gain = if self.kind == ReedKind::AltoSax { 0.18 } else { 0.22 };
                self.prime_env = p_gain * (0.55 + 0.45 * vel_clamped)
                    * (0.45 + 0.55 * self.expr_smooth)
                    * expr_gate;
                self.prime_decay = (-f0_init / (2.5 * self.fs_os)).exp();
            }
            // tongued accent: a pressure surplus lasting a few periods gets a long air column moving
            self.ov = 1.0;
            self.ov_decay = if self.kind == ReedKind::AltoSax {
                (-1.0 / (0.016 * self.fs_os)).exp()
            } else {
                (-f0_init / (5.0 * self.fs_os)).exp()
            };
            // slap tongue: the reed is pulled off the lay and snaps back
            let slap = p.slap.clamp(0.0, 1.0);
            self.reed_h += 0.9 * slap;
            self.reed_v -= 6000.0 * slap;
            self.burst = (self.x[29] * (0.4 + 1.2 * tg) * (0.3 + 0.7 * vel_clamped)
                + 0.25 * slap)
                * 1.0;
        }
        self.tune_c = self.tune_mem[note.round().clamp(0.0, 127.0) as usize] as f64;
        self.wear_note(note);
        self.rel_scale = 1.0;
        self.kick = kick_target;
        self.kick_rate = self.kick / ((0.0075 - 0.005 * tg) * self.fs_os);
        // Physical tongue-tip reed damper on detached/re-tongued attacks:
        // gently clamps & damps reed_h for 5-14 ms scaled by tongue & velocity
        // while mouth pressure p_m builds behind it, then snaps open cleanly.
        let slap = p.slap.clamp(0.0, 1.0);
        let damp_ms = if self.kind == ReedKind::AltoSax {
            (7.5 - 2.4 * tg - 1.8 * vel_clamped).clamp(3.0, 7.5)
        } else {
            (13.5 - 5.0 * tg - 3.5 * vel_clamped).clamp(5.0, 14.0)
        };
        self.tongue_damp_dur = damp_ms * 0.001;
        self.tongue_damp = self.tongue_damp_dur;
        let damp_scale = match self.kind {
            ReedKind::AltoSax => 0.26,
            ReedKind::TenorSax => {
                // The reed can speak while the tongue pulls away at a low-pressure
                // phrase entrance. Keep the full stop on tongued accents and close repeats.
                let rest = smoothstep((phrase_gap - 0.12) / 0.080);
                let low_pressure = 1.0 - smoothstep((p.expression - 0.09) / 0.30);
                1.0 - 0.70 * rest * low_pressure * (1.0 - slap)
            }
            _ => 1.0,
        };
        self.tongue_damp_depth =
            (((0.18 + 0.62 * tg) * (0.45 + 0.55 * vel_clamped) * (1.0 - 0.85 * slap)) * damp_scale).clamp(0.0, 1.0);
        self.active = true;
        self.releasing = false;
        self.pre_breath_armed = false;
        self.pre_breath_thump_fired = false;
        self.wet_tail_env = 1.0;
        self.target_note = note;
        self.velocity = vel_clamped;
        self.landing_velocity = self.velocity;
        self.player.note_on(note.round().clamp(0.0, 127.0) as u8, self.velocity, true);
        // Tonguing the same pitch briefly damps the reed, but the throat
        // and bell still carry energy. Reset them only after pressure dies.
        if self.kind != ReedKind::TenorSax || was_cold {
            self.air_pressure = self.expr_smooth;
            self.pad_air = 0.0;
            self.tenor_flow = 0.0;
            self.tenor_jet.reset();
            self.baffle_turb_bp.reset();
            self.tenor_post_prev_n = 0.0;
            self.tenor_post_warm_hp.reset();
            self.tenor_post_warm_bp.reset();
            self.tenor_post_jet_hp.reset();
            self.tenor_post_jet_lp.reset();
            self.tenor_post_silk_hp.reset();
            self.tenor_post_silk_shelf.reset();
            self.tenor_post_aperture = 0.5;
            self.tenor_post_aperture_prev = 0.5;
            self.tenor_post_ujet = 0.0;
            self.tenor_post_ujet_prev = 0.0;
            for filter in &mut self.tenor_body { filter.reset(); }
        }
        self.click_env = p.key_click.clamp(0.0, 1.0) * (0.5 + 0.5 * self.velocity);

        let stacc = p.staccato.clamp(0.0, 1.0);
        let vel_t = (1.0 - self.velocity).clamp(0.0, 1.0);
        let _ = spec;
        // tongued (hard) vs breath (soft) attack: velocity sets how fast the mouth pressure arrives
        let atk_s = 0.001
            * (self.x[23] + (self.x[24] - self.x[23]) * vel_t * vel_t)
            * (1.0 - 0.45 * stacc)
            * (1.6 - 1.2 * p.tongue.clamp(0.0, 1.0));
        self.attack_rate = 1.0 / (atk_s.max(0.006) * self.fs_os);
        let rel_s = 0.068 - 0.030 * stacc;
        self.release_rate = 1.0 / (rel_s.max(0.022) * self.fs_os);
        self.portamento_coeff =
            1.0 - (-1.0 / ((p.portamento_ms.max(2.0) * 0.001) * self.fs_os)).exp();
    }

    fn sax(&self) -> bool {
        matches!(self.kind, ReedKind::TenorSax | ReedKind::AltoSax | ReedKind::BaritoneSax | ReedKind::SopranoSax)
    }

    #[inline]
    fn woodwind_legato(&self) -> bool {
        matches!(self.kind, ReedKind::BbClarinet | ReedKind::EbClarinet | ReedKind::EnglishHorn)
    }

    pub fn glide_to(&mut self, note: f64, p: &ReedParams) {
        if self.active && !self.releasing {
            self.tongue_damp = 0.0;
            self.pb_slow = self.pb_s;
            let old = self.target_note;
            self.tune_mem[old.round().clamp(0.0, 127.0) as usize] = self.tune_c as f32;
            self.tune_c = self.tune_mem[note.round().clamp(0.0, 127.0) as usize] as f64;
            self.wear_note(note);
            // fingers pass through cross-fingered states; crossing the register break takes longer
            let br = self.breaks();
            let crossing = (old - br) * (note - br) < 0.0;
            let wide = ((note - old).abs() / 12.0).min(1.0);
            self.trans = 1.0;
            if self.sax() {
                // The open pad vents air briefly after fingering seats; keep transient-bounded
                // while preserving short tongue-stop column continuity.
                let pad_imp = if self.kind == ReedKind::TenorSax {
                    0.50 + 0.42 * wide + if crossing { 0.25 } else { 0.0 }
                } else {
                    0.5 + 0.45 * wide + if crossing { 0.25 } else { 0.0 }
                };
                self.pad_air = self.pad_air.max(pad_imp);
            }
            self.trans_depth = (0.10 + 0.10 * wide + if crossing { 0.16 } else { 0.0 }) * (0.5 + 1.4 * p.pad_noise.clamp(0.0, 1.0));
            self.trans_rate = 1.0 / ((if crossing { 0.034 } else { 0.020 }) * self.fs_os);
            if self.sax() {
                // Small finger changes leak less than opening the octave vent.
                // A repeated pitch with a tongue stop does not move a pad.
                let travel = (wide * 4.0).min(1.0);
                self.trans_depth *= travel * if crossing { 0.85 } else { 0.63 };
                self.trans_rate = 1.0 / ((if crossing { 0.027 } else { 0.016 }) * self.fs_os);
            }
            if self.woodwind_legato() {
                // Several pads can move together without venting the bore as
                // far as the register key. Keep oscillator energy across trills.
                self.trans_depth *= if crossing { 0.73 } else { 0.52 };
                self.trans_rate = 1.0 / ((if crossing { 0.024 } else { 0.014 }) * self.fs_os);
            }
            self.target_note = note;
            self.player.note_on(note.round().clamp(0.0, 127.0) as u8, self.landing_velocity, false);
            if (note - old).abs() > 0.01 {
                self.click_env = p.key_click.clamp(0.0, 1.0) * (0.65 + 0.35 * wide);
                self.non_note.trigger_bore_click(midi_to_hz(note), self.landing_velocity);
            }
            // 10 ms as a time constant gives an audible 46 ms pitch sweep
            // on every key change. Shorten the ordinary pad transition while
            // leaving explicitly slow lip glides available to the performer.
            let ms = if self.sax() {
                let fast = (p.portamento_ms * (0.39 + 0.14 * wide + if crossing { 0.11 } else { 0.0 })).max(2.0);
                fast + (p.portamento_ms - fast) * smoothstep((p.portamento_ms - 10.0) / 24.0)
            } else if self.woodwind_legato() {
                // The delay follows an exponential. Normal finger motion
                // reaches the new bore in 3–4 time constants. Respect
                // slow expressive slides above the ordinary playing range.
                let time = p.portamento_ms.max(2.0);
                let finger = if self.kind == ReedKind::EnglishHorn { 0.24 } else { 0.29 };
                let fast = (time * (finger + wide * 0.14 + if crossing { 0.10 } else { 0.0 })).max(2.0);
                fast + (time - fast) * smoothstep((time - 10.0) / 24.0)
            } else {
                p.portamento_ms.max(2.0)
            };
            self.portamento_coeff = 1.0 - (-1.0 / (ms * 0.001 * self.fs_os)).exp();
        }
    }

    pub fn note_off(&mut self) {
        if self.active {
            self.releasing = true;
            self.player.note_off();
        }
    }

    #[inline]
    pub fn process_stereo(&mut self, p: &ReedParams) -> (f32, f32) {
        let dt_out = 2.0 / self.fs_os;
        let is_sounding = self.active && !self.releasing;
        if !is_sounding {
            self.nn_rest_sec = (self.nn_rest_sec + dt_out).min(5.0);
        }
        if is_sounding {
            let a_up = 1.0 - (-dt_out / 0.030).exp();
            self.rest_air_env += a_up * (1.0 - self.rest_air_env);
        } else if self.rest_air_env > 0.0 {
            let tau = if self.nn_rest_sec <= 0.55 { 0.55 } else { 0.045 };
            self.rest_air_env *= (-dt_out / tau).exp();
            if self.rest_air_env < 1e-5 {
                self.rest_air_env = 0.0;
            }
        }
        let p_in = (p.expression + 0.3 * p.pressure).clamp(0.0, 1.0);
        self.player_frame = self.player.step(dt_out, is_sounding, 0.0, p_in);
        self.nn_f0_phase += TWO_PI * self.f0_now.max(24.0) * dt_out;
        if self.nn_f0_phase >= TWO_PI {
            self.nn_f0_phase -= TWO_PI;
        }
        let bn_nn = if self.active { self.breath_noise_smooth } else { p.breath_noise };
        let nn_amt = (0.30 + 0.25 * bn_nn.clamp(0.0, 1.5)) * (1.0 + 0.35 * self.wl[3]);
        let nn = self.non_note.tick(self.nn_f0_phase, self.expr_smooth, is_sounding, nn_amt);
        let nn_live = nn.direct_out.abs() + nn.taper_air.abs() + nn.resonator_in.abs();
        // W7-R2: Arm pre-phonation breath ONLY when expression visits near-zero (< 0.025)
        // while silent, so default MIDI clips (expression=0.72, never < 0.025) remain
        // 100% bit-identical 0.0 before first note_on.
        if !self.active && self.energy < 1e-6 && p.expression < 0.025 {
            self.pre_breath_armed = true;
            self.pre_breath_thump_fired = false;
        }
        let pre_breath_target = if self.pre_breath_armed
            && !self.active
            && self.energy < 1e-6
            && p.expression > 0.03
            && p.breath_noise > 0.0
        {
            if !self.pre_breath_thump_fired && p.expression > 0.04 {
                self.pre_breath_thump_fired = true;
                self.pre_breath_thump_env = 1.0;
                self.pre_breath_thump_phase = 0.0;
            }
            ((p.expression - 0.03) / 0.97).clamp(0.0, 1.0)
        } else {
            0.0
        };
        if pre_breath_target > 0.0 || self.pre_breath_env > 1e-6 {
            let tau_pb = if pre_breath_target > self.pre_breath_env { 0.014 } else { 0.028 };
            let a_pb = 1.0 - (-dt_out / tau_pb).exp();
            self.pre_breath_env += a_pb * (pre_breath_target - self.pre_breath_env);
            if self.pre_breath_env < 1e-6 && pre_breath_target == 0.0 {
                self.pre_breath_env = 0.0;
            }
        }
        if self.pre_breath_thump_env > 1e-6 {
            self.pre_breath_thump_env *= (-dt_out / 0.042).exp();
            if self.pre_breath_thump_env < 1e-6 {
                self.pre_breath_thump_env = 0.0;
            }
        }
        let pre_breath_live = self.pre_breath_env > 1e-6 || self.pre_breath_thump_env > 1e-6;
        if !self.active
            && self.energy < 1e-6
            && self.wet_tail_env < 1e-5
            && nn_live < 1e-6
            && self.rest_air_env < 1e-5
            && !pre_breath_live
        {
            return (0.0, 0.0);
        }
        let nn_res_gain = match self.kind {
            ReedKind::AltoSax => 0.18,
            ReedKind::TenorSax => 0.14,
            _ => 1.6,
        };
        self.nn_res_in = if (self.active || self.energy >= 1e-6) && !self.nn_prepared_breath {
            nn.resonator_in * nn_res_gain
        } else {
            0.0
        };

        let mut mono = if self.active || self.energy >= 1e-6 {
            let s0 = self.tick_os(p);
            let s1 = self.tick_os(p);
            let mut sig = self.decimator.decimate(s0, s1);
            if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
                sig = self.alto_iowa_res.process(sig);
                // Match real conical Saxophone positive Helmholtz pulse polarity/skewness
                // (AltoSax +0.27 vs -0.43; TenorSax +0.22 vs -0.58).
                sig = -sig;
            }
            if self.kind == ReedKind::TenorSax && self.env > 1e-4 {
                // W7-R1 + W8-R2 (MOONSHOTS #3): Post-resonator reed-cycle-modulated turbulence
                // (AFTER self.rad + alto_iowa_res so breath never excites the 26 resonant poles).
                sig = self.tenor_post_silk_shelf.process(sig);
                let bn = self.breath_noise_smooth.clamp(0.0, 1.8);
                let raw_n = self.tenor_post_noise.next();
                let white_n = raw_n - self.tenor_post_prev_n;
                self.tenor_post_prev_n = raw_n;
                let h_open = self.tenor_post_aperture.clamp(0.0, 1.25);
                let u_flow = self.tenor_post_ujet.clamp(0.0, 1.60);
                // C^inf smooth reed-cycle Bernoulli dipole modulation in [0, 1):
                // drops smoothly toward 0 at reed closure, peaks cleanly on forward Bernoulli jet
                // without hard-clip sidebands.
                let cycle_prod = (h_open * u_flow * 2.2).tanh();
                let cycle_mod = 0.15 + 0.85 * cycle_prod;
                // Band 1: Warm chest/bore air (260-1100 Hz, zero 80-250 Hz sub-f0 rumble)
                let warm_n = self.tenor_post_warm_bp.process(self.tenor_post_warm_hp.process(raw_n));
                let warm_air = warm_n
                    * 0.0125
                    * (0.25 + 0.75 * self.tenor_post_aperture)
                    * (0.45 + 0.55 * self.expr_smooth)
                    * (0.50 + 0.50 * bn)
                    * self.env;
                // Band 2: Reed-cycle-modulated voiced slit-jet turbulence (1280-2800 Hz, 2-pole LPF)
                let jet_n = self.tenor_post_jet_lp.process(self.tenor_post_jet_hp.process(raw_n));
                let jet_air = jet_n
                    * 0.0044
                    * cycle_mod
                    * (0.40 + 0.60 * self.expr_smooth)
                    * (0.40 + 0.60 * bn)
                    * self.env
                    * self.env;
                // Band 3: Soft reed-edge silk (>8.5 kHz), strictly env^3 * cycle_prod (zero release ring)
                let silk_air = self.tenor_post_silk_hp.process(white_n)
                    * 0.0118
                    * cycle_prod
                    * bn
                    * self.env
                    * self.env
                    * self.env;
                sig += warm_air + jet_air + silk_air;
            }
            // Smooth pre-phonation slit breath handoff across note_on so air blooms into tone
            if pre_breath_live && self.env < 0.99 {
                let bn = p.breath_noise.clamp(0.0, 1.8);
                let raw_pb = self.pre_breath_noise.next();
                let handoff = (1.0 - self.env).clamp(0.0, 1.0);
                let slit_n = self.pre_breath_slit_bp.process(raw_pb)
                    * 0.0155
                    * self.pre_breath_env.powf(0.95)
                    * bn
                    * handoff;
                sig += slit_n;
            }
            sig * p.volume
        } else if pre_breath_live {
            // W7-R2: Sub-threshold pre-phonation breath synthesis:
            // (1) 80-300 Hz embouchure seating / pad thump
            // (2) 1-8 kHz reed-slit turbulence BPF
            // (3) Passive 0.08 * expr excitation through alto_iowa_res conical bore modes
            let bn = p.breath_noise.clamp(0.0, 1.8);
            let raw_pb = self.pre_breath_noise.next();
            let thump_sig = if self.pre_breath_thump_env > 1e-6 {
                self.pre_breath_thump_phase += TWO_PI * 135.0 * dt_out;
                if self.pre_breath_thump_phase >= TWO_PI {
                    self.pre_breath_thump_phase -= TWO_PI;
                }
                let lp_n = self.pre_breath_thump_lp.process(raw_pb);
                (0.45 * self.pre_breath_thump_phase.sin() + 0.55 * lp_n)
                    * 0.0095
                    * self.pre_breath_thump_env
                    * (0.4 + 0.6 * bn)
            } else {
                0.0
            };
            let env_pb = self.pre_breath_env;
            let slit_n = self.pre_breath_slit_bp.process(raw_pb)
                * 0.0155
                * env_pb.powf(0.95)
                * bn;
            let bore_air = if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
                let exc = 0.08 * env_pb * slit_n;
                -self.alto_iowa_res.process(exc)
            } else {
                0.0
            };
            (thump_sig + slit_n + bore_air) * p.volume
        } else {
            0.0
        };
        let pp_weight = (1.0 - self.expr_smooth).clamp(0.0, 1.0);
        let rel_boost = if !is_sounding {
            1.65
        } else if self.kind == ReedKind::AltoSax {
            0.06
        } else if self.kind == ReedKind::TenorSax {
            0.08
        } else {
            0.50
        };
        let taper = if self.kind == ReedKind::TenorSax {
            // The shared air generator already puts this component in direct_out.
            // Close both feeds smoothly when the player closes the reed. The
            // separate broad rest air and explicitly timed intake still radiate.
            let step = if is_sounding { dt_out / 0.024 } else { -dt_out / 0.012 };
            self.tenor_taper_gate = (self.tenor_taper_gate + step).clamp(0.0, 1.0);
            nn.taper_air * smoothstep(self.tenor_taper_gate)
        } else {
            nn.taper_air
        };
        let nn_direct_warm = self.nn_direct_lp.process(nn.direct_out + (taper - nn.taper_air));
        let nn_direct_gain = match self.kind {
            ReedKind::TenorSax if is_sounding => 0.048,
            ReedKind::TenorSax if self.nn_prepared_breath => 0.32,
            ReedKind::TenorSax => 0.12,
            ReedKind::AltoSax if is_sounding => 0.022,
            _ => 0.24,
        };
        let nn_mix_raw = nn_direct_warm * nn_direct_gain
            + taper * 0.45 * (0.45 + 0.55 * pp_weight) * rel_boost;
        let nn_hp1 = self.nn_sustain_hp.process(nn_mix_raw);
        let nn_hp2 = self.nn_sustain_hp2.process(nn_hp1);
        let nn_mix = if self.kind == ReedKind::AltoSax && is_sounding {
            nn_hp2
        } else if self.kind == ReedKind::TenorSax && is_sounding {
            nn_hp1
        } else {
            nn_mix_raw
        };
        let gap_blend = (1.0 - self.env).clamp(0.0, 1.0) * self.rest_air_env;
        let rest_air = if gap_blend > 1e-5 {
            let raw = self.rest_air_noise.next();
            let warm = self.rest_air_lp.process(self.rest_air_hp.process(raw));
            let amb_scale = 0.60 + 0.40 * p.ambience.clamp(0.0, 1.0);
            let wear_scale = 1.0 + 0.20 * self.wl[3];
            warm * 0.0056 * gap_blend * amb_scale * wear_scale
        } else {
            0.0
        };
        mono += (nn_mix + rest_air) * p.volume;

        let comp = p.compression.clamp(0.0, 1.0);
        if comp > 1e-4 && mono != 0.0 {
            self.comp_env = self.comp_env * 0.996 + mono.abs() * 0.004;
            let thresh = 0.18;
            let makeup = 1.0 + 0.28 * comp;
            if self.comp_env > thresh {
                let ratio = 1.0 + 2.8 * comp;
                let gain = (thresh / self.comp_env).powf(1.0 - 1.0 / ratio);
                mono *= gain * makeup;
            } else {
                mono *= makeup;
            }
        }

        // Moonshot 3 strictly energy-passive causal ExciterSSM-16 micro-residual.
        // At exciter_ssm == 0.0 this branch is bypassed completely (bit-identical pure physics),
        // and whenever e_phys == 0.0 tick_with_energy() returns exact 0.0.
        let ssm_amt = p.exciter_ssm.clamp(0.0, 1.0);
        if ssm_amt > 0.0 {
            let (feat_x, e_phys) = self.exciter_feat.tick(mono, self.f0_now);
            let delta_u = self.exciter_ssm.tick_with_energy(feat_x, e_phys);
            mono += ssm_amt * delta_u;
        }

        self.ambience.amount = (p.ambience * self.x[56]).min(1.0);
        self.ambience.room_size = p.room_size;
        let spread_room_scale = if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
            let r = p.ambience.clamp(0.0, 1.0);
            smoothstep((r - 0.20) / 0.12)
        } else {
            1.0
        };
        self.ambience.mic_spread = 1.02 * p.mic_spread.clamp(0.0, 1.0) * spread_room_scale;
        self.ambience.source_distance = p.distance.clamp(0.0, 1.0);
        self.ambience.source_angle = (p.angle + self.player_frame.stereo_offset).clamp(-1.0, 1.0);
        self.ambience.update();
        let (al, ar) = self.ambience.process_stereo(mono, mono);
        // lateral early field: the bell and the open holes reach a spaced pair by different paths.
        // On dry/anechoic saxophone recordings (room=0), scale lateral comb reflections down cleanly
        // so close-mic tones stay focused and free of 9-32 ms stereo comb coloration.
        let side_room_scale = if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
            let r = p.ambience.clamp(0.0, 1.0);
            // Smoothly taper lateral comb reflections to 0 for close-mic / low-room (room <= 0.30)
            // so stereo correlation stays honest (lr_corr >= 0.96), while preserving full width for room >= 0.45.
            smoothstep((r - 0.30) / 0.15)
        } else {
            1.0
        };
        self.side_dl.write(mono);
        let sd = self.side_lp.process(
            0.6 * (self.side_dl.read_linear(447.0) - self.side_dl.read_linear(725.0))
                + 0.4 * (self.side_dl.read_linear(1090.0) - self.side_dl.read_linear(1531.0)),
        ) * self.x[26] * p.mic_spread * side_room_scale;
        // the pair is never perfectly symmetric about the player; directional beaming tilts L/R HF energy
        let beam_tilt = 0.08 * (self.player_frame.hf_beaming - 1.0) * spread_room_scale;
        let (al, ar) = (al * (1.0 + beam_tilt) + sd, ar * (1.0 - beam_tilt) - 0.8 * sd);
        self.wet_tail_env = self.wet_tail_env * 0.9992 + (al.abs() + ar.abs()) * 0.0008;
        (soft_limit(al as f32), soft_limit(ar as f32))
    }

    #[inline]
    fn tick_os(&mut self, p: &ReedParams) -> f64 {
        let spec = self.kind.spec();
        let dt = 1.0 / self.fs_os;
        let half_dt = 0.5 * dt;
        let q_dt2 = 0.25 * dt * dt;

        // 1. Envelopes & modulations
        if self.releasing {
            self.env = (self.env - self.release_rate * self.rel_scale * (0.35 + 0.65 * self.env)).max(0.0);
        } else {
            // tongue release (a few ms, up to the pressure held behind the tongue), then the breath
            let r = if self.env < self.kick { self.kick_rate } else { self.attack_rate };
            self.env = (self.env + r).min(1.0);
        }
        self.click_env *= self.click_decay;
        let expr_slew = if self.kind == ReedKind::AltoSax { 0.0045 } else { 0.002 };
        self.expr_smooth += expr_slew * ((p.expression + 0.3 * p.pressure).clamp(0.0, 1.0) - self.expr_smooth);
        self.emb_smooth += self.ctl_slew * (p.embouchure.clamp(0.0, 1.0) - self.emb_smooth);
        self.throat_smooth += self.ctl_slew * (p.throat.clamp(0.0, 1.0) - self.throat_smooth);
        self.subtone_smooth += self.ctl_slew * (p.sub_tone.clamp(0.0, 1.0) - self.subtone_smooth);
        self.breath_noise_smooth += self.ctl_slew * (p.breath_noise.clamp(0.0, 4.0) - self.breath_noise_smooth);
        self.reed_strength_smooth += self.ctl_slew * (p.reed_strength.clamp(0.0, 1.0) - self.reed_strength_smooth);
        self.formant_shift_smooth += self.formant_slew * (p.formant_shift.clamp(0.0, 1.0) - self.formant_shift_smooth);
        self.trans = (self.trans - self.trans_rate).max(0.0);
        if self.sax() || self.woodwind_legato() {
            self.velocity += self.lip_slew * (self.landing_velocity - self.velocity);
            self.air_pressure += self.air_slew * (self.expr_smooth - self.air_pressure);
            self.pad_air *= 1.0 - self.air_slew;
        }
        self.w_leak_s += 0.0005 * (self.w_leak - self.w_leak_s);
        self.burst *= 0.9993;
        let pf = self.player_frame;
        let e = ((self.expr_smooth + 0.08 * pf.centroid_mod).clamp(0.0, 1.0) * (1.0 - 0.16 * pf.pressure_sag))
            .clamp(0.0, 1.0);

        let n_raw = self.noise.next();
        self.vib_wander += TWO_PI * 0.55 / self.fs_os;
        if self.vib_wander >= TWO_PI {
            self.vib_wander -= TWO_PI;
        }
        let vib_r = p.vibrato_rate.max(0.1) * (1.0 + 0.06 * self.vib_wander.sin());
        self.vib_phase += TWO_PI * vib_r / self.fs_os;
        if self.vib_phase >= TWO_PI {
            self.vib_phase -= TWO_PI;
        }
        let vib_sin = self.vib_phase.sin();

        // Stochastic Flutter Tongue (~28.5 Hz Bass Clarinet / ~30.5 Hz others +/-9%)
        let fl_amt = p.flutter_tongue.clamp(0.0, 1.0);
        let fl_jit = self.fl_jit_lp.process(n_raw).clamp(-1.0, 1.0);
        let f_fl_base = if self.kind == ReedKind::BassClarinet {
            28.5
        } else if spec.bore == BoreType::Conical && spec.reed == ReedType::SingleReed {
            29.3
        } else {
            30.5
        };
        let f_fl = f_fl_base * p.flutter_rate * (1.0 + 0.09 * fl_jit);
        self.fl_phase += TWO_PI * f_fl / self.fs_os;
        if self.fl_phase >= TWO_PI {
            self.fl_phase -= TWO_PI;
        }
        let fl_wave = (0.5 - 0.5 * self.fl_phase.cos()).powf(1.3);
        let fl_centered = fl_wave - 0.453; // exact zero-mean for (0.5 - 0.5*cos)^1.3
        let fl_depth = if self.kind == ReedKind::BassClarinet {
            0.24
        } else if spec.reed == ReedType::DoubleReed {
            0.11
        } else if spec.bore == BoreType::Conical {
            0.22
        } else {
            0.42
        };
        let fl_mod = 1.0 - fl_depth * fl_amt * fl_centered;

        // Stochastic Sax / Clarinet Growl (~84 Hz +/-6%)
        let gr_amt = p.growl.clamp(0.0, 1.0);
        let gr_jit = self.gr_jit_lp.process(n_raw).clamp(-1.0, 1.0);
        let f_gr = p.growl_freq.clamp(45.0, 160.0) * (1.0 + 0.06 * gr_jit);
        self.gr_phase += TWO_PI * f_gr / self.fs_os;
        if self.gr_phase >= TWO_PI {
            self.gr_phase -= TWO_PI;
        }
        let gr_sig = 0.65 * self.gr_phase.sin() + 0.35 * (2.0 * self.gr_phase).sin();
        let gr_depth = if self.kind == ReedKind::BassClarinet {
            0.20
        } else if spec.reed == ReedType::DoubleReed {
            0.12
        } else if spec.bore == BoreType::Conical {
            0.24
        } else {
            0.28
        };
        let gr_mod = 1.0 + gr_depth * gr_amt * gr_sig;

        // 2. Pitch & exact bore delay
        self.note += self.portamento_coeff * (self.target_note - self.note);
        let pc = ((self.note.round() as i32).rem_euclid(12)) as usize;
        let vt = p.vibrato_type.clamp(0.0, 1.0);
        let vib_amp = 1.0 + (1.0 - vt) * (p.vibrato_depth / 24.0).min(2.0) * 0.10 * self.env * vib_sin;
        // Measured sustain fluctuations, independent of periodic vibrato.
        // Vary the bore target so the pitch servo follows the player's lip.
        let (jaw, breath) = self.motion.tick(self.fs_os, self.motion_depth);
        let pb_raw = p.pitch_bend + p.note_bend;
        let pb_target = ((pb_raw.abs() * 12.0).max((pb_raw - self.pb_s).abs() * 80.0)).clamp(0.0, 1.0);
        let pb_slew = if pb_target > self.pb_activity { 0.01 } else { 0.00004 };
        self.pb_activity += pb_slew * (pb_target - self.pb_activity);
        let vib_bloom_scale =
            (0.20 + 0.80 * (p.vibrato_depth / 24.0).clamp(0.0, 1.0)) * (1.0 - 0.90 * self.pb_activity);
        let cents = p.micro_tuning_cents[pc]
            + self.env * (2.9 * jaw + 0.7 * breath)
            + p.vibrato_depth * self.env * vib_sin * (0.2 + 0.8 * vt)
            + pf.vibrato_cents * vib_bloom_scale
            + pf.intonation_cents
            - 12.0 * pf.pressure_sag
            + self.w_cents
            - 7.0 * p.alt_fingering
            - 60.0 * self.trans * self.trans_depth * (1.0 - self.trans)
            + fl_amt * 4.5 * fl_centered
            + gr_amt * 5.0 * gr_sig;
        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.9, 1.1);
        self.pb_s += 0.002 * (pb_raw - self.pb_s);
        // Audio-rate jaw-vibrato deviation tracker (Moonshot 7b):
        // High-pass pb_s above ~1.4 Hz (isolating 3-9 Hz jaw vibrato from static pitch offsets)
        // and sum with built-in jaw vibrato oscillator. Positive = tighter lip (+f0), negative = looser jaw (-f0).
        // Gated by (1 - ov) * (1 - trans) so attack pitch-scoops & rapid legato transitions stay clean.
        let pb_slow_slew = 1.0 - (-TWO_PI * 1.4 / self.fs_os).exp();
        self.pb_slow += pb_slow_slew * (self.pb_s - self.pb_slow);
        let jaw_cents = (self.pb_s - self.pb_slow) * 100.0
            + p.vibrato_depth * self.env * vib_sin * vt
            + pf.vibrato_cents * vib_bloom_scale * vt;
        let jaw_gate = self.env * (1.0 - self.ov).clamp(0.0, 1.0) * (1.0 - self.trans).clamp(0.0, 1.0);
        let jaw_target = (jaw_cents / 14.0).tanh() * jaw_gate;
        let jaw_slew = 1.0 - (-TWO_PI * 24.0 / self.fs_os).exp();
        self.jaw_vib += jaw_slew * (jaw_target - self.jaw_vib);
        let f0 = (midi_to_hz(self.note + self.pb_s + cents / 100.0) * tune_ratio)
            .clamp(24.0, 2600.0);

        // 3. Bore reflection (Cylindrical half-period inverting vs Conical full-period + tracking HP)
        self.f0_now = f0;
        let tc = self.tune_c.exp();
        let vp = self.virtual_player_depth();
        let expr_delta = self.expr_smooth - 0.65;
        let emb = (self.emb_smooth + p.timbre - 0.5 + 0.18 * vp * expr_delta).clamp(0.0, 1.0);
        let f_r_eff = spec.reed_f_hz * (0.85 + 0.30 * emb) * 2f64.powf(0.6 * (self.reed_strength_smooth - 0.5)) * (1.0 - 0.22 * self.wl[1]) * self.x[32];
        let reed_q = spec.reed_q * (1.0 - 0.3 * self.wl[1]) * self.x[33];
        let p_close = spec.p_close * (1.0 + 0.3 * (self.reed_strength_smooth - 0.5));
        let zeta = spec.zeta * (1.0 + 0.5 * (p.reed_position - 0.5)) * self.x[36];
        let g_ref = spec.g_ref
            * (1.0 - self.w_leak_s - 0.012 * p.alt_fingering - 0.02 * p.bell_mute)
            * (1.0 - self.trans_depth * self.trans * (1.0 - self.trans) * 2.0);
        if (self.eq_update_ctr & 31) == 0 {
            let m_scale = self.motion_depth.clamp(0.0, 2.0) * self.env;
            let j_raw = self.jit_noise.next();
            if self.kind == ReedKind::AltoSax {
                let j_lo = self.jit_lp_slow.process(j_raw);
                self.jit_target = (1.6 * j_lo).tanh() * m_scale;
                let v1 = self.vt_lp1_slow.process(self.vt_noise1.next());
                let v2 = self.vt_lp2_slow.process(self.vt_noise2.next());
                self.vt_drift1 = (3.4 * v1).tanh() * m_scale;
                self.vt_drift2 = (3.4 * v2).tanh() * m_scale;
            } else {
                let j_lo = self.jit_lp.process(j_raw);
                let j_hi = self.jit_hi_lp.process(j_raw);
                self.jit_target = ((3.8 * j_lo + 1.8 * j_hi).tanh()) * m_scale;
                let v1 = self.vt_lp1.process(self.vt_noise1.next());
                let v2 = self.vt_lp2.process(self.vt_noise2.next());
                self.vt_drift1 = (5.5 * v1).tanh() * m_scale;
                self.vt_drift2 = (5.5 * v2).tanh() * m_scale;
            }

            let bs = 2f64.powf(p.bore_scale - 0.5) * (1.0 - 0.3 * self.wl[4]);
            let visco_fc = spec.visco_fc * bs;
            self.visco_lp.set_cutoff(self.fs_os, visco_fc * 1.45);
            self.visco_s1.set_coeffs_from(Biquad::high_shelf(
                self.fs_os,
                (visco_fc * 0.35).clamp(200.0, self.fs_os * 0.42),
                0.55,
                -2.2,
            ));
            let (v2_fc, v2_db) = if self.kind == ReedKind::TenorSax {
                // Deepen upper viscothermal damping at pp–mf to round off reed-bore sawtooth
                // harmonics, opening dynamically with blowing pressure for authentic brassy bloom.
                // Wall loss scales with bore length (~1/f0), so taper off on short palm-key notes.
                let dyn_open = e.clamp(0.0, 1.0).powf(2.4);
                let hi_taper = smoothstep((f0 - 660.0) / 260.0);
                let fc_low = ((950.0 + 2600.0 * dyn_open) * bs)
                    .max(f0 * 2.6)
                    .clamp(500.0, self.fs_os * 0.45);
                let fc_hi = (visco_fc * 1.15).clamp(400.0, self.fs_os * 0.45);
                let fc = fc_low + (fc_hi - fc_low) * hi_taper;
                let db_low = -9.5 + 7.2 * dyn_open;
                let db = db_low + (-2.6 - db_low) * hi_taper;
                (fc, db + 0.65 * self.vt_drift1)
            } else if self.kind == ReedKind::AltoSax {
                // Physical conical bore viscothermal damping cooperating with the 16-mode Iowa Alto Sax resonator:
                // deepens upper damping at pp while opening smoothly across mf..ff for authentic dynamic elasticity.
                let dyn_open = e.clamp(0.0, 1.0).powf(2.4);
                let hi_taper = smoothstep((f0 - 660.0) / 260.0);
                let fc_low = ((2000.0 + 4200.0 * dyn_open) * bs)
                    .max(f0 * 2.8)
                    .clamp(750.0, self.fs_os * 0.45);
                let fc_hi = (visco_fc * 1.15).clamp(400.0, self.fs_os * 0.45);
                let fc = fc_low + (fc_hi - fc_low) * hi_taper;
                let db_low = -4.6 + 2.6 * dyn_open;
                let db = db_low + (-2.6 - db_low) * hi_taper;
                (fc, db + 0.15 * self.vt_drift1)
            } else {
                ((visco_fc * 1.15).clamp(400.0, self.fs_os * 0.45), -2.6)
            };
            self.visco_s2.set_coeffs_from(Biquad::high_shelf(
                self.fs_os,
                v2_fc,
                0.55,
                v2_db,
            ));
            self.on_lp.set_cutoff(self.fs_os, (3.0 * f0).min(0.3 * self.fs_os));
            self.onset_bloom_lp.set_coeffs_from(Biquad::lowpass(
                self.fs_os,
                (1.22 * f0).clamp(80.0, 0.3 * self.fs_os),
                0.7071,
            ));
            self.update_disp_allpass(f0, 0.60 * self.jit_cur + 0.40 * self.vt_drift2);
            self.update_rad_partial_dance(f0);
            self.stub_lp.set_cutoff(self.fs_os, (self.x[42] * bs).min(0.4 * self.fs_os));
            self.q_lp.set_cutoff(self.fs_os, (self.x[42] * bs).min(0.4 * self.fs_os));
            let zf = f0.min(0.2 * self.fs_os);
            // vocal tract tuned to the note: a series resonance on the mouth side of the reed
            self.throat_bp.set_coeffs_from(Biquad::bandpass_peak(self.fs_os, zf, self.x[41]));
            self.zc_lp1.set_coeffs_from(Biquad::bandpass_peak(self.fs_os, zf, 2.0));
            self.zc_lp2.set_coeffs_from(Biquad::lowpass(self.fs_os, zf, 0.7));
            let fs_ctrl = if self.kind == ReedKind::AltoSax {
                self.formant_shift_smooth
            } else {
                p.formant_shift
            };
            let sc = 2f64.powf(fs_ctrl - 0.5 + 0.5 * (0.5 - p.bore_scale))
                * (1.0 - 0.06 * p.alt_fingering)
                * (1.0 + 0.04 * self.wl[4] * self.wear.part(901, 5));
            if (sc - self.rad_scale).abs() > 1e-6 {
                self.rad_scale = sc;
                self.rebuild_rad(sc);
                if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
                    self.alto_iowa_res.rebuild(self.fs_os * 0.5, sc);
                }
            }
            if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
                let reg_slew = (64.0 / (0.015 * self.fs_os)).min(1.0);
                self.alto_iowa_res.set_f0(f0, reg_slew);
            }
            let air_hp_fc = if self.kind == ReedKind::AltoSax {
                (1.65 * f0).max(710.0).clamp(180.0, 0.35 * self.fs_os)
            } else {
                (0.85 * f0).clamp(110.0, 0.35 * self.fs_os)
            };
            let air_hp2_fc = if self.kind == ReedKind::AltoSax {
                (1.95 * f0).max(830.0).clamp(220.0, 0.38 * self.fs_os)
            } else {
                air_hp_fc
            };
            self.pre_noise_hp.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp2_fc, 0.7071));
            self.air_hp1.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp_fc, 0.7071));
            self.air_hp2.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp2_fc, 0.7071));
            self.tenor_air_hp.set_coeffs_from(Biquad::highpass(self.fs_os, air_hp_fc, 0.7071));
            let fs_out = self.fs_os * 0.5;
            self.nn_sustain_hp.set_coeffs_from(Biquad::highpass(
                fs_out,
                air_hp_fc.min(0.40 * fs_out),
                0.7071,
            ));
            self.nn_sustain_hp2.set_coeffs_from(Biquad::highpass(
                fs_out,
                air_hp2_fc.min(0.40 * fs_out),
                0.7071,
            ));
            let mid = 0.5 * (spec.note_min + spec.note_max);
            let sg = self.x[19] * (e - 0.75) + self.x[20] * (self.note - mid) / 12.0;
            self.rad_shelf.set_coeffs_from(if sg.abs() > 1e-9 {
                Biquad::high_shelf(self.fs_os, self.x[18] * sc, 0.7, sg.clamp(-30.0, 30.0))
            } else {
                Biquad::bypass()
            });
            if self.x[46] > 0.0 {
                self.hole_lp.set_coeffs_from(Biquad::lowpass(self.fs_os, (self.x[46] * sc).clamp(200.0, 20000.0), 0.7071));
            } else if self.kind == ReedKind::TenorSax {
                // Smooth woody post-bore radiation high-shelf: attenuates harsh upper-partial
                // buzz across H3..H8 at pp–mf while opening smoothly at ff for warm brassy bloom.
                let dyn_open = e.clamp(0.0, 1.0).powf(3.0);
                let pitch_track = (f0 / 440.0).clamp(0.5, 2.0).powf(0.25);
                let fc = ((1100.0 + 700.0 * dyn_open) * pitch_track * sc)
                    .max(f0 * 1.8)
                    .clamp(500.0, 14000.0);
                let db = -14.5 + 9.5 * dyn_open - 1.0 * self.jaw_vib;
                self.hole_lp.set_coeffs_from(Biquad::high_shelf(self.fs_os, fc, 0.65, db));
            } else if self.kind == ReedKind::AltoSax {
                // Smooth conical-bore dynamic upper-partial bloom across pp..ff feeding the
                // end-to-end 6-register Alto Sax modal bank (warm & velvety at pp..mf, rich conical ff),
                // coupled with audio-rate jaw-vibrato brightness modulation (Moonshot 7b/8).
                let dyn_open = e.clamp(0.0, 1.0).powf(2.00);
                let pitch_track = (f0 / 440.0).clamp(0.5, 2.0).powf(0.25);
                let fc = ((860.0 + 480.0 * dyn_open) * pitch_track * sc)
                    .clamp(420.0, 14000.0);
                let db = -12.9 + 7.6 * dyn_open - 3.6 * self.jaw_vib;
                self.hole_lp.set_coeffs_from(Biquad::high_shelf(self.fs_os, fc, 0.68, db));
            }
            if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
                let (h2_gain_scale, h2_q) = if self.kind == ReedKind::AltoSax {
                    (-6.5, 2.0)
                } else {
                    (-1.2, 1.8)
                };
                let jv_db = (h2_gain_scale * self.jaw_vib).clamp(-8.0, 8.0);
                self.jaw_vib_eq.set_coeffs_from(if jv_db.abs() > 1e-3 {
                    Biquad::peaking(self.fs_os, (2.0 * f0).clamp(160.0, 0.35 * self.fs_os), h2_q, jv_db)
                } else {
                    Biquad::bypass()
                });
            }
            let (de, dn) = (e - 0.75, (self.note - mid) / 12.0);
            // loudness law: breath (saturating towards ff) and register, low-order in dB
            self.lvl_gain = 10f64.powf(0.05 * (self.x[34] + (self.x[28] + self.x[54] * de) * de + (self.x[45] + self.x[55] * dn) * dn));
            self.update_vocal_tract(p, e);
            self.update_in_loop_zin(f0);
        }
        // Register/overblow Schmitt-trigger hysteresis
        let ob_raw = p.overblow.clamp(0.0, 1.0);
        let ob_drive = if ob_raw > 0.05 { (ob_raw + 0.15 * e).clamp(0.0, 1.0) } else { 0.0 };
        let prev_latch = self.reg_latched;
        if !self.reg_latched && ob_drive > 0.55 {
            self.reg_latched = true;
        } else if self.reg_latched && ob_drive < 0.35 {
            self.reg_latched = false;
        }
        if self.reg_latched != prev_latch && self.active && !self.releasing {
            self.click_env = self.click_env.max(p.key_click.clamp(0.0, 1.0) * 0.45);
        }
        let reg_target = if self.reg_latched { 1.0 } else { 0.0 };
        self.reg_state += 0.002 * (reg_target - self.reg_state);
        let ob = (ob_raw + 0.18 * self.reg_state * ob_raw.signum()).clamp(0.0, 1.0);

        let (r_th_bump, r_cl, r_alt, r_low) =
            if spec.bore == BoreType::Cylindrical && spec.break_note > 0.0 {
                let bn = spec.break_note;
                let th_d = (self.note - bn) / 1.9;
                let r_th = (-0.5 * th_d * th_d).exp();
                let r_c = smoothstep((self.note - (bn + 3.5)) / 6.5);
                let r_a = smoothstep((self.note - (bn + 10.0)) / 5.0);
                let r_l = smoothstep(((bn - 9.0) - self.note) / 8.0);
                (r_th, r_c, r_a, r_l)
            } else {
                (0.0, 0.0, 0.0, 0.0)
            };

        if spec.bore == BoreType::Cylindrical && (self.eq_update_ctr & 31) == 0 {
            let bell_fc_eff =
                spec.bell_fc * (0.85 + 0.22 * e) * (1.0 - 0.42 * r_low + 0.45 * r_cl);
            self.bell_lp.set_cutoff(self.fs_os, bell_fc_eff);
            self.bell_lp_fc = bell_fc_eff;
            self.th_rad_lp.set_cutoff(self.fs_os, bell_fc_eff);
            self.asym_lp.set_cutoff(self.fs_os, 3800.0 + 2800.0 * r_cl);
            let (lp_base, lp_span, f2_ed, f3_ed) = match self.kind {
                ReedKind::EbClarinet => (135.0, 11200.0, 9.0, 16.0),
                ReedKind::BassClarinet => (3000.0, 1800.0, 5.5, 8.5),
                _ => (115.0, 9200.0, 9.0, 16.0),
            };
            let expr_fc = (lp_base + lp_span * e.powf(3.2))
                * (1.0 + 2.2 * r_cl)
                * if self.kind == ReedKind::BassClarinet {
                    1.0 - 0.14 * self.subtone_smooth
                } else {
                    1.0
                };
            self.expr_lp.set_cutoff(self.fs_os, expr_fc);
            let e_delta = e - 0.756;
            self.f2.set_coeffs_from(Biquad::peaking(
                self.fs_os,
                spec.f2.0,
                spec.f2.1,
                spec.f2.2 + f2_ed * e_delta,
            ));
            self.f3_shelf.set_coeffs_from(Biquad::high_shelf(
                self.fs_os,
                spec.f3_shelf.0,
                spec.f3_shelf.1,
                spec.f3_shelf.2 + f3_ed * e_delta,
            ));
        }
        if spec.bore == BoreType::Conical
            && spec.reed == ReedType::SingleReed
            && (self.eq_update_ctr & 31) == 0
        {
            let bell_fc_eff = spec.bell_fc * self.x[53] * (0.88 + 0.16 * e);
            self.bell_lp.set_cutoff(self.fs_os, bell_fc_eff);
            self.bell_lp_fc = bell_fc_eff;
            self.th_rad_lp.set_cutoff(self.fs_os, bell_fc_eff);
            self.q_hp.set_cutoff(self.fs_os, bell_fc_eff);
            let (lp_base, lp_span, lp_pow, f2_slope, f3_slope) = match self.kind {
                ReedKind::SopranoSax => (420.0, 36000.0, 2.8, 9.5, 18.0),
                ReedKind::AltoSax => (560.0, 4600.0, 2.2, 8.5, 14.0),
                ReedKind::TenorSax => (220.0, 2600.0, 3.8, 7.0, 13.0),
                ReedKind::BaritoneSax => (340.0, 26000.0, 2.6, 5.0, 8.5),
                _ => (360.0, 30000.0, 2.7, 7.0, 13.0),
            };
            let sub_ex = (self.subtone_smooth - 0.30).max(0.0);
            let sub_warm = 1.0 - 0.78 * sub_ex;
            let expr_fc = ((lp_base + lp_span * e.powf(lp_pow)) * sub_warm)
                .max(if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) { f0 * 1.15 } else { 0.0 })
                .max(250.0);
            self.expr_lp.set_cutoff(self.fs_os, expr_fc);
            let e_delta = e - 0.75;
            self.f2.set_coeffs_from(Biquad::peaking(
                self.fs_os,
                spec.f2.0,
                spec.f2.1,
                spec.f2.2 + f2_slope * e_delta - 1.5 * sub_ex,
            ));
            self.f3_shelf.set_coeffs_from(Biquad::high_shelf(
                self.fs_os,
                spec.f3_shelf.0,
                spec.f3_shelf.1,
                spec.f3_shelf.2 + f3_slope * e_delta - 5.5 * sub_ex,
            ));
        }
        if spec.bore == BoreType::Conical
            && spec.reed == ReedType::DoubleReed
            && (self.eq_update_ctr & 31) == 0
        {
            let (bell_b, bell_s, lp_b, lp_s, lp_p, f2_s, f3_s, f4_hz, f4_q, f4_es) = match self.kind {
                ReedKind::Oboe => (0.958, 0.300, 1520.0, 7139.0, 2.49, 6.48, -5.83, 1688.8, 1.282, 0.448),
                ReedKind::EnglishHorn => (0.926, 0.168, 1520.0, 27620.0, 3.17, 5.67, 0.94, 1956.3, 0.500, 0.495),
                ReedKind::Bassoon => (0.905, 0.157, 410.0, 1000.0, 2.50, 3.40, 14.76, 1551.7, 1.053, 0.214),
                ReedKind::Contrabassoon => (0.783, 0.195, 270.0, 13601.0, 1.41, -4.00, 22.55, 1378.4, 1.277, 0.178),
                _ => (0.92, 0.16, 1520.0, 8000.0, 2.5, 4.0, 6.0, 1700.0, 1.0, 0.30),
            };
            let bell_fc_eff = spec.bell_fc * self.x[53] * (bell_b + bell_s * e);
            self.bell_lp.set_cutoff(self.fs_os, bell_fc_eff);
            self.bell_lp_fc = bell_fc_eff;
            self.th_rad_lp.set_cutoff(self.fs_os, bell_fc_eff);
            self.q_hp.set_cutoff(self.fs_os, bell_fc_eff);
            self.expr_lp.set_cutoff(self.fs_os, (lp_b + lp_s * e.powf(lp_p)).max(200.0));
            let e_delta = e - 0.75;
            self.f2.set_coeffs_from(Biquad::peaking(
                self.fs_os,
                spec.f2.0,
                spec.f2.1,
                spec.f2.2 + f2_s * e_delta,
            ));
            self.f3_shelf.set_coeffs_from(Biquad::high_shelf(
                self.fs_os,
                spec.f3_shelf.0,
                spec.f3_shelf.1,
                spec.f3_shelf.2 + f3_s * e_delta,
            ));
            self.asym_hp.set_coeffs_from(Biquad::lowpass(
                self.fs_os,
                (f4_hz * (1.0 + f4_es * e_delta)).clamp(250.0, 18000.0),
                f4_q,
            ));
        }
        if (self.eq_update_ctr & 31) == 0 {
            self.update_tone_holes(p, f0);
        }
        self.eq_update_ctr = self.eq_update_ctr.wrapping_add(1);

        self.jit_cur += self.jit_slew * (self.jit_target - self.jit_cur);
        let d_wdf_bell = self.wdf_bell_phase_delay(f0);
        let d_disp = self.disp_phase_delay(f0);
        let (p_rad_term, p_hole_rad, p_minus) = match spec.bore {
            BoreType::Cylindrical => {
                let w0 = TWO_PI * f0 / self.fs_os;
                let r_dc = (1.0 - TWO_PI * spec.dc_loop_hz / self.fs_os).clamp(0.95, 0.9999);
                let d_dc = if w0 > 1e-6 {
                    let phi_num = w0.sin().atan2(1.0 - w0.cos());
                    let phi_den = (r_dc * w0.sin()).atan2(1.0 - r_dc * w0.cos());
                    (phi_den - phi_num) / w0
                } else {
                    0.0
                };
                let r_ratio = f0 / f_r_eff;
                let d_reed = (r_ratio / reed_q)
                    .atan2((1.0 - r_ratio * r_ratio).max(0.05))
                    / w0.max(1e-6);
                let d_filt = (self.visco_lp.phase_delay(self.fs_os, f0)
                    + self.visco_s1.phase_delay(self.fs_os, f0)
                    + self.visco_s2.phase_delay(self.fs_os, f0)
                    + d_wdf_bell
                    + d_disp
                    + 0.18 * d_dc
                    + (0.23 + 1.26 * r_ratio.min(0.265)) * d_reed
                    + 1.45 * (0.756 - e) * (self.fs_os / 96000.0))
                .max(0.0);
                let d_bore = (self.fs_os / (2.0 * f0) * tc - d_filt).clamp(3.0, 4080.0);
                let p_bell_in = self.bore_delay.read_cubic(d_bore);
                let (p_ref_pos, p_rad_term, p_hole_rad) = self.process_tone_holes_and_bell(p_bell_in);
                let p_visco = self.visco_s2.process(self.visco_s1.process(self.visco_lp.process(p_ref_pos)));
                let p_disp = self.process_disp_cascade(p_visco);
                let mut p_minus = self.dc_loop.process(-p_disp) * g_ref;
                if ob > 1e-4 {
                    let v_tap = self
                        .vent_hp
                        .process(self.bore_delay.read_cubic((d_bore / 3.0).max(4.0)));
                    p_minus -= ob * 0.24 * v_tap;
                }
                (p_rad_term, p_hole_rad, p_minus)
            }
            BoreType::Conical => {
                // Truncated cone as two cylinders in parallel at the reed (Dalmont/Kergomard):
                // the air column and a short stub of the missing apex length. Resonances are
                // exactly harmonic and the pressure is a Helmholtz pulse whose width is the
                // stub's share of the period, which puts the cone's spectral zeros at
                // multiples of c / 2 x1.
                let per = self.fs_os / f0 * tc;
                let k2 = (self.fs_os / self.x[37]).max(3.0);
                let d2 = k2.min(self.x[39] * per);
                // the fundamental's share of the junction impedance falls as sin^2(pi beta): the
                // player's vocal tract makes up the difference on low notes
                self.vt_w = (std::f64::consts::PI * d2 / per).cos().powi(2);
                let d_filt = self.visco_lp.phase_delay(self.fs_os, f0)
                    + self.visco_s1.phase_delay(self.fs_os, f0)
                    + self.visco_s2.phase_delay(self.fs_os, f0)
                    + d_wdf_bell
                    + d_disp;
                // Sub-ms phase-compensated path jitter (±0.055 ms smoothed pink noise):
                // shifts column/stub split while keeping total period d1 + d2_eff + d_filt = per exact.
                let d1_nom = (per - d2 - d_filt).max(4.0);
                let max_jit = (0.045 * d2).min(0.045 * d1_nom);
                let jit_ms = if self.kind == ReedKind::AltoSax { 0.0006e-3 } else { 0.055e-3 };
                let d_jit = (self.jit_cur * jit_ms * self.fs_os).clamp(-max_jit, max_jit);
                let d2_eff = (d2 + d_jit).max(3.0);
                let d1 = (per - d2_eff - d_filt).clamp(4.0, 4080.0);
                let p_bell_in = self.bore_delay.read_cubic(d1);
                let p_vented = if ob > 1e-4 && d1 > 0.5 * per + 4.0 {
                    // octave vent: half a period earlier in the column cancels the fundamental
                    let v_tap = self.bore_delay.read_cubic(d1 - 0.5 * per);
                    (1.0 - 0.46 * ob) * p_bell_in + 0.46 * ob * v_tap
                } else {
                    p_bell_in
                };
                let (p_ref_pos, p_rad_term, p_hole_rad) = self.process_tone_holes_and_bell(p_vented);
                let p_visco = self.visco_s2.process(self.visco_s1.process(self.visco_lp.process(p_ref_pos)));
                let p_disp = self.process_disp_cascade(p_visco);
                self.t1m = -g_ref * p_disp;
                let d2r = (d2_eff - self.stub_lp.phase_delay(self.fs_os, f0)).max(2.0);
                // the apex volume is spread over mouthpiece chamber and neck taper, not one length
                let (da, db) = ((d2r * (1.0 - self.x[50])).max(2.0), d2r * (1.0 + self.x[50]));
                self.t2m = -self.x[38] * self.stub_lp.process(0.5 * (self.bore2.read_cubic(da) + self.bore2.read_cubic(db)));
                self.q_fb = self.x[48] * self.x[38] * self.q_lp.process(0.5 * (self.q_dl.read_cubic(da) + self.q_dl.read_cubic(db)));
                (p_rad_term, p_hole_rad, self.t1m + self.t2m)
            }
        };

        // multiphonic / half-hole: a partly open hole adds a second, inharmonic reflection
        let d_gen = self.fs_os / f0 * if spec.bore == BoreType::Cylindrical { 0.5 } else { 1.0 };
        let p_minus = if p.multiphonic > 1e-4 || p.half_hole > 1e-4 {
            p_minus - 0.34 * p.multiphonic.min(1.0) * self.bore_delay.read_linear((d_gen * 0.618).max(4.0))
                - 0.16 * p.half_hole.min(1.0) * self.bore_delay.read_linear((d_gen * 0.36).max(4.0))
        } else {
            p_minus
        };

        // 4. 2-Pass Tustin Inward-Striking Cane Reed + Exact Citardauq ZDF Bernoulli Solver
        let p_m = if spec.bore == BoreType::Cylindrical {
            spec.p_close
                * (0.48 + 0.50 * e.powf(0.85))
                * (0.86 + 0.14 * self.velocity)
                * self.env
                * fl_mod
                * gr_mod
        } else {
            // from just above threshold (round, dark) into the beating regime (bright)
            spec.p_close
                * (self.x[27] + (self.x[35] - self.x[27]) * e.powf(self.x[43]))
                * (0.90 + 0.10 * self.velocity)
                * self.env
                * fl_mod
                * gr_mod
        };
        // never blow below the speaking threshold: pp is a quieter, darker note, not a dead one
        let p_m = if spec.bore == BoreType::Cylindrical {
            (p_m * self.x[35]).max(spec.p_close * (self.x[27] + 0.1 * e) * self.env * fl_mod * gr_mod)
        } else {
            p_m
        };
        let ov_d = if self.kind == ReedKind::AltoSax && e < 0.55 {
            self.ov_decay.powf(0.45)
        } else {
            self.ov_decay
        };
        self.ov *= ov_d;
        // Pre-primed tongue-release pressure assist on AltoSax soft onsets so H1 clears
        // threshold cleanly within <10 ms without waiting 20+ ms in silence.
        let alto_onset_assist = if self.kind == ReedKind::AltoSax && e > 0.12 {
            0.18 * spec.p_close * self.ov * (1.0 - e).clamp(0.0, 1.0) * self.env
        } else {
            0.0
        };
        let (jaw_h0, jaw_dmp, jaw_pm) = match self.kind {
            ReedKind::AltoSax => (1.0 - 0.06 * self.jaw_vib, 1.0 + 0.12 * self.jaw_vib, 1.0 - 0.024 * self.jaw_vib),
            ReedKind::TenorSax => (1.0 - 0.035 * self.jaw_vib, 1.0 + 0.07 * self.jaw_vib, 1.0 - 0.015 * self.jaw_vib),
            _ => (1.0, 1.0, 1.0),
        };
        let p_m = ((p_m * jaw_pm + alto_onset_assist) * (vib_amp + self.x[30] * self.ov)).min(((p_m * jaw_pm + alto_onset_assist) * vib_amp).max(0.98 * spec.p_close)) - (if spec.bore == BoreType::Cylindrical { 8.0 * (self.throat_smooth - 0.5) } else { 2.0 * self.throat_smooth * self.x[40] * self.vt_w })
                * self.throat_bp.process(self.u_prev);
        let (td_clamp, td_snap) = if self.tongue_damp > 0.0 && !self.releasing && self.tongue_damp_dur > 0.0 {
            let u = (1.0 - self.tongue_damp / self.tongue_damp_dur).clamp(0.0, 1.0);
            self.tongue_damp = (self.tongue_damp - dt).max(0.0);
            let hold_env = if u < 0.12 {
                smoothstep(u / 0.12)
            } else if u < 0.72 {
                1.0
            } else {
                1.0 - smoothstep((u - 0.72) / 0.28)
            };
            let snap_env = if u >= 0.68 {
                (std::f64::consts::PI * ((u - 0.68) / 0.32).clamp(0.0, 1.0)).sin()
            } else {
                0.0
            };
            (hold_env * self.tongue_damp_depth, snap_env * self.tongue_damp_depth)
        } else {
            self.tongue_damp = 0.0;
            (0.0, 0.0)
        };
        let sub_tone = if spec.reed == ReedType::SingleReed {
            self.subtone_smooth
        } else {
            ((self.subtone_smooth - 0.30) / 0.70).clamp(0.0, 1.0)
        };
        // Smooth monotonic soft-cap on subtone broadband noise so high subtone stays airy without mud
        let sub_noise_alto = sub_tone / (1.0 + 1.8 * sub_tone);
        let breath_n = self.breath_bp.process(n_raw);
        let breath_n_hp = self.pre_noise_hp.process(breath_n);
        let reed_open = self.reed_h.clamp(0.0, 1.0).powf(1.25);
        let tongue_chiff = breath_n * 0.055 * td_snap * p_m.max(0.0).sqrt() * (0.4 + 0.6 * self.breath_noise_smooth.clamp(0.0, 1.5));
        let pre_noise = if self.kind == ReedKind::AltoSax {
            breath_n_hp * 0.0014 * self.breath_noise_smooth.min(1.6) * sub_noise_alto * (1.0 - 0.6 * e) * p_m.max(0.0).sqrt()
                + tongue_chiff
        } else if self.kind == ReedKind::TenorSax {
            // Keep in-loop reed-slit turbulence ultra-low (matching AltoSax) so the conical bore
            // feedback loop never self-resonates as a blown-pipe whistle; warm human breath is
            // synthesized post-resonator in process_stereo() (W7-R1).
            breath_n_hp * 0.0012 * self.breath_noise_smooth.min(1.6) * sub_tone * (1.0 - 0.6 * e) * p_m.max(0.0).sqrt()
                * (0.25 + 0.75 * reed_open)
                + tongue_chiff * 0.35
        } else {
            breath_n_hp * 0.042 * self.breath_noise_smooth * sub_tone * (1.0 - 0.6 * e) * p_m.max(0.0).sqrt()
                * (0.25 + 0.75 * reed_open)
                + tongue_chiff
        };

        let w_r = TWO_PI * f_r_eff;
        let w_r2 = w_r * w_r;
        let alpha = (0.5 * w_r / reed_q) * jaw_dmp.clamp(0.75, 1.35);
        let k_tongue = 3.0 * td_clamp;
        let alpha_tongue = 5.5 * alpha * td_clamp;
        let h_tongue = 0.36 - 0.22 * td_clamp;
        let snap_lift = 0.22 * td_snap;
        let k_wall = if spec.reed == ReedType::DoubleReed { 55.0 } else { 26.0 };
        let s_r = 0.007 / w_r;
        let h_leak = sub_tone * 0.045 * (1.0 - e) * (1.0 - e);
        let lay2 = (spec.lay_eps * self.x[51]).powi(2);

        // junction: one tube (p = 2p- + u) or two in parallel (p = p1- + p2- + u/2)
        // in series with bidirectional upstream 2-formant vocal-tract impedance Z_vt(z)
        let (kq, p_in) = if spec.bore == BoreType::Cylindrical { (1.0, 2.0 * p_minus) } else { (0.5, p_minus) };
        let (r_vt_inst, p_vt_hist) = self.vocal_tract.predict_hist();
        let (r_zin_inst, p_zin_hist) = if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
            self.in_loop_zin.predict_hist()
        } else {
            (0.0, 0.0)
        };
        let r_tot = kq + r_vt_inst + r_zin_inst;
        let v_hist = self.reed_v + half_dt * self.reed_a;
        let h_pred = self.reed_h + half_dt * (self.reed_v + v_hist);

        let mut dp = self.dp_prev;
        let mut h_est = self.reed_h;
        let mut v_est = self.reed_v;
        let mut a_new = self.reed_a;
        let mut v_new = self.reed_v;
        let mut h_new = self.reed_h;
        let mut h_smooth_last = 0.0;
        let mut u_bern = 0.0;
        let mut u_reed = 0.0;

        let use_curved_lay = matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax);
        let n_passes = if use_curved_lay { 3 } else { 2 };
        // CHIMERAX #4 + W6-WB2: 4-site progressive curved mouthpiece lay + 2-branch Prony
        // wet-cane viscoelastic hysteresis + 1st torsional mode q2 (C^1 smooth & strictly passive).
        let (lay_h, lay_k, lay_alpha_hc): ([f64; 4], [f64; 4], f64) = if self.kind == ReedKind::AltoSax {
            ([0.18, 0.095, 0.028, 0.00], [0.13, 0.60, 3.00, 82.0], 0.20)
        } else {
            ([0.15, 0.08, 0.025, 0.00], [0.12, 0.52, 2.80, 74.0], 0.20)
        };
        let (g_prony1, g_prony2, eps_asym) = if self.kind == ReedKind::AltoSax {
            (0.085, 0.060, 0.034)
        } else {
            (0.0, 0.0, 0.0)
        };
        let k_prony_base = 1.0;
        let inv_wr = 1.0 / w_r;
        let mut f_lay_last = 0.0;

        for _ in 0..n_passes {
            if use_curved_lay {
                let hc_raw = 1.0 - lay_alpha_hc * v_est * inv_wr;
                let hc_damp = hc_raw.clamp(0.0, 2.5);
                let hc_active = hc_raw > 0.0 && hc_raw < 2.5;
                let mut f_lay = 0.0;
                let mut k_tan = 0.0;
                let mut c_tan = 0.0;
                for i in 0..4 {
                    let pen = lay_h[i] - h_est;
                    if pen > 0.0 {
                        let s = pen.sqrt();
                        let p15 = pen * s;
                        let ki = lay_k[i];
                        f_lay += ki * p15 * hc_damp;
                        k_tan += 1.5 * ki * s * hc_damp;
                        if hc_active {
                            c_tan += ki * p15 * lay_alpha_hc * inv_wr;
                        }
                    }
                }
                f_lay_last = f_lay;
                let k_eff = k_prony_base + k_tongue + k_tan + g_prony1 + g_prony2;
                let alpha_eff = alpha + alpha_tongue + 0.5 * w_r2 * c_tan;
                let denom = 1.0 + alpha_eff * dt + q_dt2 * w_r2 * k_eff;
                let f_lin = f_lay + k_tan * h_est + c_tan * v_est
                    + g_prony1 * self.reed_z_prony1
                    + g_prony2 * self.reed_z_prony2;
                a_new = (w_r2 * (k_prony_base * jaw_h0 - dp / p_close + k_tongue * h_tongue + snap_lift + f_lin - k_eff * h_pred)
                    - 2.0 * alpha_eff * v_hist)
                    / denom;
            } else {
                let k_eff = (if h_est < 0.0 { 1.0 + k_wall } else { 1.0 }) + k_tongue;
                let alpha_eff = alpha + alpha_tongue;
                let denom = 1.0 + alpha_eff * dt + q_dt2 * w_r2 * k_eff;
                a_new = (w_r2 * (jaw_h0 - dp / p_close + k_tongue * h_tongue + snap_lift - k_eff * h_pred)
                    - 2.0 * alpha_eff * v_hist)
                    / denom;
            }
            v_new = v_hist + half_dt * a_new;
            h_new = h_pred + q_dt2 * a_new;
            h_est = h_new;
            v_est = v_new;

            let h_smooth = if use_curved_lay {
                let hp = h_new + self.reed_q2;
                let hm = h_new - self.reed_q2;
                0.25 * ((hp + (hp * hp + lay2).sqrt()) + (hm + (hm * hm + lay2).sqrt()))
            } else {
                0.5 * (h_new + (h_new * h_new + lay2).sqrt())
            };
            h_smooth_last = h_smooth;
            let h_eff = if (spec.slit_gamma - 1.0).abs() < 1e-4 {
                h_smooth + h_leak
            } else {
                h_smooth.powf(spec.slit_gamma) + h_leak
            };
            let g_raw = (zeta * h_eff).max(0.0);
            u_reed = -s_r * v_new;
            let g2 = g_raw * g_raw;
            let g2_rtot = g2 * r_tot;
            let p_eq = p_m - p_vt_hist - p_zin_hist - p_in - r_tot * u_reed + pre_noise;
            let p_abs = p_eq.abs();
            // Cancellation-free Citardauq ZDF Bernoulli + upstream Z_vt + staple vortex loss R_v
            let disc = (g2_rtot * g2_rtot + 4.0 * g2 * (1.0 + g2 * kq * kq * spec.r_vortex) * p_abs).sqrt();
            u_bern = p_eq.signum() * (2.0 * g2 * p_abs) / (g2_rtot + disc + 1e-18);
            dp = p_eq - r_tot * u_bern;
        }

        self.reed_a = a_new.clamp(-1e8, 1e8);
        self.reed_v = v_new.clamp(-2e4, 2e4);
        self.reed_h = h_new.clamp(-0.6, 2.0);
        if use_curved_lay {
            // Exact exponential Euler update for 2-branch Prony wet-cane hysteresis (tau = 0.08ms, 0.45ms)
            let a_p1 = (-dt * 12_500.0).exp();
            let a_p2 = (-dt * 2_222.222).exp();
            self.reed_z_prony1 = a_p1 * self.reed_z_prony1 + (1.0 - a_p1) * self.reed_h;
            self.reed_z_prony2 = a_p2 * self.reed_z_prony2 + (1.0 - a_p2) * self.reed_h;
            // Semi-implicit update for 1st torsional mode q2 (f2 = 2.8*f_r, Q2 = 3.5)
            let w2 = (2.8 * w_r).min(TWO_PI * 0.22 * self.fs_os);
            let w2_2 = w2 * w2;
            let alpha2 = 0.5 * w2 / 3.5;
            let denom2 = 1.0 + 2.0 * alpha2 * dt + dt * dt * w2_2;
            let v2_new = (self.reed_v2 + dt * w2_2 * (eps_asym * f_lay_last - self.reed_q2)) / denom2;
            self.reed_v2 = v2_new.clamp(-2e4, 2e4);
            self.reed_q2 = (self.reed_q2 + dt * self.reed_v2).clamp(-0.22, 0.22);
        }
        self.dp_prev = dp.clamp(-6.0, 6.0);
        let u_tot = u_bern + u_reed;
        let _ = self.vocal_tract.update(u_tot);
        if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
            let _ = self.in_loop_zin.update(u_tot);
        }
        self.u_prev = u_tot;

        let mut prime_sig = 0.0;
        if self.prime_env > 1e-5 {
            self.prime_phase += TWO_PI * f0 * dt;
            if self.prime_phase >= TWO_PI {
                self.prime_phase -= TWO_PI;
            }
            let ramp_in = (self.prime_phase * 0.5).min(1.0);
            prime_sig = self.prime_env * ramp_in * self.prime_phase.sin();
            self.prime_env *= self.prime_decay;
            if self.prime_env <= 1e-5 {
                self.prime_env = 0.0;
            }
        }

        let gr_inj = if spec.reed == ReedType::DoubleReed { 0.014 } else { 0.030 };
        let p_mp = if spec.bore == BoreType::Cylindrical {
            let p_plus_raw = p_minus + u_bern + u_reed + gr_inj * gr_amt * gr_sig * self.env;
            let p_plus = 4.0 * (p_plus_raw / 4.0).tanh();
            self.bore_delay.write(p_plus);
            p_plus + p_minus
        } else {
            let pj = p_in + kq * (u_bern + u_reed) + gr_inj * gr_amt * gr_sig * self.env + prime_sig;
            let pj = 4.0 * (pj / 4.0).tanh();
            self.bore_delay.write(pj - self.t1m);
            self.bore2.write(pj - self.t2m);
            // The wave the flow launches into the cone. The stub stands in for the apex air mass
            // and gives harmonic resonances, but its echo (1 + R2) combs the column wave at
            // multiples of c / 2 x1; a cone has no such zeros, so the echo is taken out again.
            let q = (pj - self.t1m + self.q_fb).clamp(-64.0, 64.0);
            self.q_dl.write(q);
            self.q_rad = q - self.q_hp.process(q);
            pj
        };

        // Pitch servo: the player listens and lips the note into tune. Period from the
        // zero crossings of the mouthpiece fundamental; integral correction of the air column.
        let zl = self.zc_lp2.process(self.zc_lp1.process(p_mp));
        self.zc_n += 1.0;
        self.zc_pk = (self.zc_pk * 0.99995).max(zl.abs());
        if zl < -0.3 * self.zc_pk {
            self.zc_arm = true;
        }
        if self.zc_arm && self.zc_prev <= 0.0 && zl > 0.0 {
            let frac = zl / (zl - self.zc_prev);
            let period = self.zc_n - frac;
            self.zc_n = frac;
            self.zc_arm = false;
            let err = (period * f0 / self.fs_os).ln();
            if !self.releasing && self.env > 0.9 && self.trans <= 0.0 && err.abs() < 0.30 && p.overblow < 0.05 {
                let k_servo = if self.kind == ReedKind::AltoSax {
                    // Well-damped integral pitch servo (phase margin > 60 deg) prevents
                    // ~48 Hz Hopf limit-cycle FM sidebands leaking into the 311 Hz sub-f0 band.
                    0.035 + 0.040 * (err.abs() * 30.0).min(1.0)
                } else {
                    self.x[31] + 0.3 * (err.abs() * 100.0).min(1.0)
                };
                self.tune_c = (self.tune_c - err * k_servo).clamp(-0.3, 0.3);
            }
        }
        self.zc_prev = zl;

        // 5. Radiation + 3-register Clarinet even-harmonic emergence + formant bank
        let mut rad_in = match spec.bore {
            BoreType::Cylindrical => p_rad_term + 0.22 * p_mp,
            BoreType::Conical => {
                let mp_mix = match self.kind {
                    ReedKind::Oboe => 0.0019,
                    ReedKind::EnglishHorn => 0.0014,
                    ReedKind::Bassoon => 0.0035,
                    ReedKind::Contrabassoon => 0.0040,
                    _ => 0.06,
                };
                if self.x[48] > 0.0 {
                    self.q_rad * 1.45 + self.x[49] * mp_mix * p_mp + 0.14 * p_hole_rad
                } else {
                    p_rad_term * 1.45 + mp_mix * p_mp
                }
            }
        };
        if spec.bore == BoreType::Cylindrical && spec.break_note > 0.0 {
            let beta_fb = 0.008 - 0.020 * r_low + 0.55 * r_th_bump + 0.26 * r_cl + 1.15 * r_alt;
            let beta_hi = 0.36 * (1.0 - 0.80 * r_cl);
            let asym_raw = self.asym_lp.process(p_mp * p_mp);
            rad_in += beta_fb * self.asym_dc.process(asym_raw)
                + beta_hi * self.asym_hp.process(asym_raw);
        }
        rad_in += self.nn_res_in * 0.012;

        let pad_n = self.pad_bp.process(n_raw);
        let rod_n = self.rod_bp.process(n_raw);
        let pad_trans_gain = if self.kind == ReedKind::TenorSax { 0.14 } else { 0.5 };
        let key_click = (pad_n * 0.065 + rod_n * 0.035) * self.click_env * (1.0 + 5.0 * self.wl[3])
            + pad_n * pad_trans_gain * self.trans * self.trans_depth * p.pad_noise;
        // mechanical noise does not follow the tone's level trim
        let key_click = key_click
            * (1.0 + (10f64.powf(-0.05 * self.x[34]) - 1.0) * ((p.key_click - 0.35) / 3.0).clamp(0.0, 1.0));
        let sax_expr_gain = if spec.bore == BoreType::Conical && spec.reed == ReedType::SingleReed {
            0.30 + 0.933 * e.powf(1.05)
        } else {
            1.0
        };
        let gap = self.reed_h.clamp(0.0, 1.0);
        let aperture = gap.powf(1.25);
        let air_halo_raw = if self.kind == ReedKind::BassClarinet {
            breath_n
                * (0.0012 * sub_tone * (0.35 + 0.65 * e) + 0.006 * fl_amt * fl_wave)
                * (0.25 + 0.75 * aperture)
                * self.env
        } else if spec.bore == BoreType::Cylindrical {
            breath_n
                * (0.0045 * sub_tone * (0.35 + 0.65 * e) + 0.028 * fl_amt * fl_wave)
                * (0.25 + 0.75 * aperture)
                * self.env
        } else if self.kind == ReedKind::AltoSax {
            breath_n
                * (0.0020 * sub_noise_alto * (1.0 - 0.55 * e) * sax_expr_gain + 0.020 * fl_amt * fl_wave)
                * (0.25 + 0.75 * aperture)
                * self.env
        } else if self.kind == ReedKind::TenorSax {
            breath_n
                * (0.0038 * sub_tone * (1.0 - 0.55 * e) * sax_expr_gain + 0.024 * fl_amt * fl_wave)
                * (0.25 + 0.75 * aperture)
                * self.env
        } else if spec.reed == ReedType::SingleReed {
            breath_n
                * (0.0095 * sub_tone * (1.0 - 0.55 * e) * sax_expr_gain + 0.026 * fl_amt * fl_wave)
                * (0.25 + 0.75 * aperture)
                * self.env
        } else {
            breath_n * (0.0045 * fl_amt * fl_wave) * (0.25 + 0.75 * aperture) * self.env
        };

        let rad_sig = if spec.bore == BoreType::Cylindrical {
            self.expr_lp.process(self.rad_hp_cl.process(rad_in) * 0.65)
        } else if spec.reed == ReedType::SingleReed {
            self.expr_lp
                .process(self.rad_hp.process(rad_in) * 0.65 * sax_expr_gain)
        } else {
            let (gb, gs, gp) = match self.kind {
                ReedKind::Oboe => (0.272, 1.050, 1.090),
                ReedKind::EnglishHorn => (0.281, 1.121, 1.033),
                ReedKind::Bassoon => (0.446, 0.630, 0.809),
                ReedKind::Contrabassoon => (0.448, 2.328, 1.132),
                _ => (0.30, 1.00, 1.05),
            };
            let dr_expr_gain = gb + gs * e.powf(gp);
            self.expr_lp
                .process(self.rad_hp_cl.process(rad_in) * 0.65 * dr_expr_gain)
        };
        let shaped = if spec.bore == BoreType::Cylindrical {
            self.f3_shelf.process(self.f2.process(self.f1.process(rad_sig)))
        } else {
            rad_sig
        };
        // turbulence at the reed gap (modulated by instantaneous reed opening for natural AM sidebands),
        // tongue-release burst, leak hiss and a loose-ligature buzz when the reed closes
        let turb_raw = if self.kind == ReedKind::AltoSax {
            // Authentic cane-reed slit turbulence across 1.5-6 kHz (modulated by reed aperture):
            // matches real Iowa MIS inter-harmonic breath sheen (-55..-68 dB re H1) across pp..ff.
            let dyn_turb = 10f64.powf(0.05 * (-6.0) * (e - 0.75)).clamp(0.65, 1.8);
            breath_n
                * (self.x[21] * 3.0 * dyn_turb * self.breath_noise_smooth.min(1.8)
                    * (1.0 + 3.0 * fl_amt * fl_wave + 2.5 * gr_amt)
                    * (0.15 + 0.85 * aperture)
                    * self.env
                    + self.burst
                    + 0.25 * self.w_leak_s * self.env)
                + rod_n * 0.05 * self.wl[3] * (1.0 - gap) * self.env
        } else {
            breath_n
                * (self.x[21] * 10f64.powf(0.05 * self.x[22] * (e - 0.75)) * self.breath_noise_smooth
                    * (1.0 + 3.0 * fl_amt * fl_wave + 2.5 * gr_amt)
                    * (0.10 + 0.90 * aperture)
                    * self.env
                    + self.burst
                    + 0.25 * self.w_leak_s * self.env)
                + rod_n * 0.05 * self.wl[3] * (1.0 - gap) * self.env
        };
        // Pitch-tracked 2nd-order Butterworth HPF at ~0.85*f0 (4th-order on AltoSax) removes
        // sub-fundamental AM difference rumble while preserving airy upper breathiness.
        let (air_halo, turb) = if self.kind == ReedKind::AltoSax {
            // W6-WB5: Lorenzoni-Ragni post-junction mouthpiece baffle-jet turbulence gated by u_tot^2
            // (strictly post-junction so breath fuses into tone at f0 without bore-loop hum).
            let u_jet2 = (u_tot * u_tot).min(3.5);
            let baffle_n = self.baffle_turb_bp.process(n_raw);
            let baffle_turb = baffle_n * 0.011 * u_jet2 * self.breath_noise_smooth.min(1.8)
                * (0.45 + 0.55 * (1.0 - e).max(0.0))
                * self.env;
            let clean_air = self.air_hp2.process(self.air_hp1.process(air_halo_raw + turb_raw + baffle_turb));
            // Subtle physically-bounded sub-fundamental bore/air warmth (~-77 dB re H1 at 140-260 Hz,
            // strictly zero when env == 0) matching anechoic Iowa MIS close-mic air-column warmth.
            let sub_air_bp = self.sub_air_lp_hi.process(n_raw) - self.sub_air_lp_lo.process(n_raw);
            let sub_air_warm = sub_air_bp * 0.0055 * (0.35 + 0.65 * e) * self.env;
            (clean_air + sub_air_warm, 0.0)
        } else if self.kind == ReedKind::TenorSax {
            // W7-R1 + W8-R2: Do NOT route broadband breath/baffle turbulence before self.rad + alto_iowa_res;
            // export 2-tick boxcar-averaged instantaneous reed opening h_smooth and forward Bernoulli jet u_bern.
            let h_cyc = h_smooth_last.clamp(0.0, 1.2);
            let u_cyc = (u_bern.max(0.0) + 0.20 * u_tot.abs()).min(1.8);
            self.tenor_post_aperture = 0.5 * (self.tenor_post_aperture_prev + h_cyc);
            self.tenor_post_aperture_prev = h_cyc;
            self.tenor_post_ujet = 0.5 * (self.tenor_post_ujet_prev + u_cyc);
            self.tenor_post_ujet_prev = u_cyc;
            let burst_only = self.air_hp1.process(breath_n * (self.burst + 0.20 * self.w_leak_s * self.env));
            (burst_only, 0.0)
        } else {
            let clean_air = self.air_hp1.process(air_halo_raw + turb_raw);
            (clean_air, 0.0)
        };
        // AltoSax H1-first onset bloom: 2-pole Butterworth at 1.22*f0 shapes the reed harmonic
        // tone during the initial ~20-30 ms while preserving natural tongue-release chiff in air_halo.
        let shaped = if self.kind == ReedKind::AltoSax {
            let blp = self.onset_bloom_lp.process(shaped);
            shaped + (0.82 * self.ov.powf(0.85)).clamp(0.0, 0.85) * (blp - shaped)
        } else {
            shaped
        };
        // Keep mechanical noises separate from the pressure variation.
        let depth = match self.kind {
            ReedKind::BbClarinet | ReedKind::EbClarinet => 0.10,
            ReedKind::BassClarinet | ReedKind::EnglishHorn | ReedKind::Bassoon => 0.045,
            _ => 0.085,
        };
        let mut out = shaped * (1.0 + depth * breath * self.env) + key_click + air_halo + turb;
        if self.kind == ReedKind::TenorSax {
            // W7-R1: Transient-bounded legato column flow (never drives tenor_body scoop,
            // tenor_jet whistle, or body-crushing gain dip; preserves short tongue-stop continuity).
            self.tenor_flow += self.air_slew * (3.2 * self.pad_air * (1.0 - self.tenor_flow)
                - 0.45 * self.tenor_flow);
            let flow = self.tenor_flow;
            let change = ((e - self.air_pressure).abs() * 7.0).min(1.0);
            // Subtle asymmetric reed-landing bite only (no pre-resonator breath_bp/tenor_jet whistle,
            // no edge=4*env*(1-env) release puff, no -5 dB 365 Hz chest scoop, no body-crushing gain dip).
            let bite = (self.pad_air + change).min(1.0)
                * smoothstep((e - 0.42) / 0.46) * self.env;
            out += (0.28 * bite + 0.12 * flow * e) * shaped * (0.53 - gap);
            for filter in &mut self.tenor_body { out = filter.process(out); }
        }
        if self.rad_on {
            for b in &mut self.rad {
                out = b.process(out);
            }
        }
        if self.x[46] > 0.0 || matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
            // tone-hole lattice cutoff: above it the open holes stop radiating coherently
            out = self.hole_lp.process(out);
        }
        if matches!(self.kind, ReedKind::AltoSax | ReedKind::TenorSax) {
            out = self.jaw_vib_eq.process(out);
        }
        out = self.rad_shelf.process(out) * self.lvl_gain;
        // upper modes of a long air column take a few round trips to fill
        let olp = self.on_lp.process(out);
        out += (self.x[44] * self.ov).min(1.0) * (olp - out);
        // Passive bell-vs-tone-hole radiation dispersion + orthogonal partial-dance directivity
        out = self.process_rad_disp(out);
        out = self.dir_bp2.process(self.dir_bp1.process(out));
        let mlp = self.mute_lp.process(out);
        out += p.bell_mute.clamp(0.0, 1.0) * (0.8 * mlp - out);

        self.energy = self.energy * 0.9994 + out.abs() * 0.0006;
        if self.releasing && self.env <= 0.0 && self.energy < 1e-5 {
            self.active = false;
        }
        out
    }
}

/// Real-time SYMP-ready Single-Reed & Double-Reed Woodwind MIDI synthesizer.
pub struct ReedSynth {
    voice: ReedVoice,
    pub params: ReedParams,
    pub pitch_bend_range: f64,
    held_notes: Vec<u8>,
    key_velocity: [u8; 128],
    sustained_notes: Vec<u8>,
    sustain_down: bool,
    kind: ReedKind,
    ctl: [f64; NCTL],
    wear: Wear,
}

impl ReedSynth {
    pub fn new(kind: ReedKind, sample_rate: f64, seed: u64) -> Self {
        let mut s = Self {
            voice: ReedVoice::new(kind, sample_rate, seed),
            params: ReedParams::default(),
            pitch_bend_range: 2.0,
            held_notes: Vec::with_capacity(128),
            key_velocity: [0; 128],
            sustained_notes: Vec::with_capacity(128),
            sustain_down: false,
            kind,
            ctl: [0.0; NCTL],
            wear: Wear::default(),
        };
        for i in 0..NCTL {
            s.ctl[i] = if i == 36 && kind == ReedKind::AltoSax { 1.0 } else { DEFAULTS[i] };
            s.apply(i);
        }
        s
    }

    pub fn set_micro_tuning(&mut self, preset: MicroTuningPreset) {
        self.params.micro_tuning_cents = preset.cents();
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.05, 1.0);
        let was_sounding = !self.held_notes.is_empty() || !self.sustained_notes.is_empty();
        self.sustained_notes.retain(|&n| n != note);
        self.held_notes.retain(|&n| n != note);
        self.held_notes.push(note);
        self.key_velocity[note.min(127) as usize] = velocity;

        // A zero-length gap can arrive as note-off then note-on in the same
        // MIDI packet. Preserve the continuous bore when pressure remains.
        let moving = self.voice.sax() || self.voice.woodwind_legato();
        // A brief tongue stop leaves the air column and the throat resonances
        // in motion. Resume from the pressure actually left at the reed.
        let connected = moving && self.voice.active && self.voice.releasing
            && self.voice.env > if self.voice.sax() { 0.28 } else { 0.50 }
            && self.voice.target_note != note as f64;
        if was_sounding || connected {
            if moving {
                self.voice.releasing = false;
                self.voice.rel_scale = 1.0;
                self.voice.landing_velocity = vel;
            }
            // slurred: a soft landing velocity is a slower finger / lip glide
            let base = self.params.portamento_ms;
            self.params.portamento_ms = base + if vel < 0.35 { 8.0 + (0.35 - vel) * 110.0 } else { 0.0 };
            self.voice.glide_to(note as f64, &self.params);
            self.params.portamento_ms = base;
        } else {
            // A rested tongue can change fingering silently once the
            // pressure has vanished, while the room still decays.
            if moving && self.voice.releasing && self.voice.env == 0.0 {
                self.voice.note = note as f64;
            }
            self.voice.note_on(note as f64, vel, &self.params);
        }
    }

    pub fn note_off(&mut self, note: u8) {
        self.release(note, 64);
    }

    fn resume_key(&mut self, note: u8) {
        if self.voice.sax() || self.voice.woodwind_legato() {
            let velocity = self.key_velocity[note.min(127) as usize];
            self.voice.landing_velocity = (velocity as f64 / 127.0).clamp(0.05, 1.0);
        }
        self.voice.glide_to(note as f64, &self.params);
    }

    fn release(&mut self, note: u8, velocity: u8) {
        let Some(index) = self.held_notes.iter().position(|&n| n == note) else {
            return;
        };
        self.held_notes.remove(index);
        // With last-note priority the fingering has already changed at the
        // new note-on. Lifting its predecessor must not restart the glide,
        // cross-fingering dip or key click 30 ms into a slur.
        if self.voice.target_note != note as f64 {
            return;
        }
        if self.sustain_down {
            self.sustained_notes.push(note);
        } else if let Some(&last) = self.held_notes.last() {
            self.resume_key(last);
        } else {
            // Only the sounding note controls the release rate.
            self.voice.rel_scale = 2f64.powf((velocity as f64 - 64.0) / 40.0);
            self.voice.note_off();
        }
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let norm = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            64 => {
                let down = value >= 64;
                if self.sustain_down && !down {
                    self.sustain_down = false;
                    self.sustained_notes.clear();
                    // Releasing the pedal restores a still-depressed key.
                    // A key already sounding must not trigger a second glide.
                    if let Some(&last) = self.held_notes.last() {
                        if self.voice.target_note != last as f64 {
                            self.resume_key(last);
                        }
                    } else {
                        self.voice.note_off();
                    }
                } else {
                    self.sustain_down = down;
                }
            }
            120 | 123 => self.panic(),
            _ => {
                if matches!(cc, 1 | 2 | 11 | 74) {
                    self.voice.player.cc_override(cc, norm);
                }
                if let Some(i) = table(self.kind).iter().position(|c| c.cc == Some(cc)) {
                    self.ctl[i] = norm;
                    self.apply(i);
                }
            }
        }
    }

    /// Normalized control -> physical parameter.
    fn apply(&mut self, i: usize) {
        let (v, p) = (self.ctl[i], &mut self.params);
        match i {
            0 => p.expression = v,
            1 => p.vibrato_depth = v * 24.0,
            2 => p.vibrato_rate = 3.0 + 5.0 * v,
            3 => p.vibrato_type = v,
            4 => p.portamento_ms = 2.0 + 300.0 * v * v,
            5 => p.flutter_tongue = v,
            6 => p.growl = v,
            7 => p.breath_noise = 4.0 * v * v,
            8 => p.sub_tone = 0.30 + 0.70 * v,
            9 => p.flutter_rate = 0.6 + 0.8 * v,
            10 => p.growl_freq = 45.0 + 115.0 * v,
            11 => p.embouchure = v,
            12 => p.reed_strength = v,
            13 => p.reed_position = v,
            14 => p.throat = v,
            15 => p.tongue = v,
            16 => p.overblow = v,
            17 => p.multiphonic = v,
            18 => p.alt_fingering = v,
            19 => p.half_hole = v,
            20 => p.slap = v,
            21 => p.formant_shift = v,
            22 => p.bore_scale = v,
            23 => p.key_click = 0.35 * (v / 0.35).powf(3.2),
            24 => p.pad_noise = v,
            25 => p.bell_mute = v,
            26 => p.staccato = v,
            27 => p.compression = v,
            28 => p.volume = 0.05 + 1.15 * v,
            29 => p.ambience = v,
            30 => p.room_size = 0.35 + 1.15 * v,
            31 => p.distance = v,
            32 => p.angle = 2.0 * v - 1.0,
            33 => p.mic_spread = 2.0 * v,
            34 => self.voice.motion_depth = 2.0 * v,
            35 => {
                p.virtual_player = v;
                self.voice.player.virtual_player = v;
            }
            _ => p.exciter_ssm = v,
        }
    }

    pub fn pitch_bend(&mut self, value_14bit: u16) {
        let centered = ((value_14bit.min(16383) as f64) - 8192.0) / 8192.0;
        self.params.pitch_bend = centered * self.pitch_bend_range;
    }

    pub fn panic(&mut self) {
        self.held_notes.clear();
        self.sustained_notes.clear();
        self.sustain_down = false;
        if self.voice.nn_prepared_breath {
            self.voice.non_note.reset();
            self.voice.nn_prepared_breath = false;
        }
        self.voice.note_off();
        self.voice.reset_exciter_ssm();
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let len = out_l.len().min(out_r.len());
        for i in 0..len {
            let (l, r) = self.voice.process_stereo(&self.params);
            out_l[i] += l;
            out_r[i] += r;
        }
    }
}

/// Complex scattering cascade `R + T^2 * Gamma / (1 - R * Gamma)` for exact
/// WDF tone-hole phase-delay compensation.
#[inline]
fn cascade_reflect(r: (f64, f64), t: (f64, f64), g: (f64, f64)) -> (f64, f64) {
    // t2 = t * t
    let t2 = (t.0 * t.0 - t.1 * t.1, 2.0 * t.0 * t.1);
    // num = t2 * g
    let num = (t2.0 * g.0 - t2.1 * g.1, t2.0 * g.1 + t2.1 * g.0);
    // den = 1 - r * g
    let rg = (r.0 * g.0 - r.1 * g.1, r.0 * g.1 + r.1 * g.0);
    let den = (1.0 - rg.0, -rg.1);
    let den2 = (den.0 * den.0 + den.1 * den.1).max(1e-24);
    let frac = (
        (num.0 * den.0 + num.1 * den.1) / den2,
        (num.1 * den.0 - num.0 * den.1) / den2,
    );
    (r.0 + frac.0, r.1 + frac.1)
}

#[inline]
fn smoothstep(x: f64) -> f64 {
    let t = x.clamp(0.0, 1.0);
    t * t * (3.0 - 2.0 * t)
}

#[inline]
fn soft_limit(x: f32) -> f32 {
    let ax = x.abs();
    if ax <= 0.85 {
        x
    } else {
        x.signum() * (0.85 + 0.14 * ((ax - 0.85) / 0.14).tanh())
    }
}

// ---------------------------------------------------------------------------
// Suite interface
// ---------------------------------------------------------------------------

const NCTL: usize = 37;

macro_rules! controls {
    ($fl:expr, $gr:expr, $br:expr, $su:expr) => {
        &[
            ControlSpec::new("expression", "Breath pressure", ControlGroup::Performance, Some(11)),
            ControlSpec::new("vibrato_depth", "Vibrato depth", ControlGroup::Performance, Some(1)),
            ControlSpec::new("vibrato_rate", "Vibrato rate", ControlGroup::Performance, Some(76)),
            ControlSpec::new("vibrato_type", "Vibrato: diaphragm .. jaw", ControlGroup::Performance, Some(77)),
            ControlSpec::new("portamento", "Legato / portamento time", ControlGroup::Performance, Some(5)),
            ControlSpec::new("flutter", "Flutter tongue", ControlGroup::Excitation, Some($fl)),
            ControlSpec::new("growl", "Growl", ControlGroup::Excitation, Some($gr)),
            ControlSpec::new("breath_noise", "Breath noise", ControlGroup::Excitation, Some($br)),
            ControlSpec::new("subtone", "Subtone", ControlGroup::Excitation, Some($su)),
            ControlSpec::new("flutter_rate", "Flutter rate", ControlGroup::Excitation, Some(12)),
            ControlSpec::new("growl_rate", "Growl pitch", ControlGroup::Excitation, Some(13)),
            ControlSpec::bipolar("embouchure", "Embouchure (lip pressure)", ControlGroup::Excitation, Some(14)),
            ControlSpec::bipolar("reed_strength", "Reed strength", ControlGroup::Excitation, Some(15)),
            ControlSpec::bipolar("reed_position", "Reed position in mouth", ControlGroup::Excitation, Some(16)),
            ControlSpec::bipolar("throat", "Throat resonance", ControlGroup::Excitation, Some(17)),
            ControlSpec::bipolar("tongue", "Tongue hardness", ControlGroup::Excitation, Some(18)),
            ControlSpec::new("overblow", "Overblow / register vent", ControlGroup::Resonator, Some(19)),
            ControlSpec::new("multiphonic", "Multiphonic", ControlGroup::Resonator, Some(31)),
            ControlSpec::new("alt_fingering", "Alternate fingering", ControlGroup::Resonator, Some(70)),
            ControlSpec::new("half_hole", "Half-hole", ControlGroup::Resonator, Some(71)),
            ControlSpec::new("slap_tongue", "Slap tongue", ControlGroup::Excitation, Some(72)),
            ControlSpec::bipolar("formant_shift", "Formant shift", ControlGroup::Resonator, Some(73)),
            ControlSpec::bipolar("bore_scale", "Bore / mouthpiece scale", ControlGroup::Resonator, Some(75)),
            ControlSpec::new("key_noise", "Key noise", ControlGroup::Mechanics, Some(78)),
            ControlSpec::new("pad_noise", "Pad noise / finger transitions", ControlGroup::Mechanics, Some(79)),
            ControlSpec::new("bell_mute", "Bell mute", ControlGroup::Resonator, Some(80)),
            ControlSpec::new("staccato", "Staccato", ControlGroup::Performance, Some(81)),
            ControlSpec::new("compression", "Compression", ControlGroup::Space, Some(82)),
            ControlSpec::new("volume", "Volume", ControlGroup::Space, Some(7)),
            ControlSpec::new("room", "Room amount", ControlGroup::Space, Some(91)),
            ControlSpec::new("room_size", "Room size", ControlGroup::Space, Some(92)),
            ControlSpec::new("distance", "Mic distance", ControlGroup::Space, Some(93)),
            ControlSpec::bipolar("angle", "Player angle", ControlGroup::Space, Some(10)),
            ControlSpec::bipolar("mic_spread", "Mic spread", ControlGroup::Space, Some(94)),
            ControlSpec::new("breath_motion", "Breath and jaw motion", ControlGroup::Performance, Some(83)),
            ControlSpec::new("virtual_player", "Virtual player expression", ControlGroup::Performance, None),
            ControlSpec::new("exciter_ssm", "Causal ExciterSSM-16 micro-residual", ControlGroup::Excitation, Some(84)),
        ]
    };
}

/// Saxophones and double reeds follow the measured SWAM map (20 flutter, 21 growl,
/// 22 breath, 23 subtone).
pub static CONTROLS: &[ControlSpec] = controls!(20, 21, 22, 23);
/// SWAM clarinets leave CC 20-30 unassigned, so the same controls sit on 85-88.
pub static CONTROLS_CLARINET: &[ControlSpec] = controls!(85, 86, 87, 88);

const DEFAULTS: [f64; NCTL] = [
    0.72, 0.0, 0.44, 1.0, 0.1633, 0.0, 0.0, 0.5, 0.0, 0.5, 0.339, 0.5, 0.5, 0.5, 0.5, 0.5, 0.0, 0.0, 0.0, 0.0, 0.0,
    0.5, 0.5, 0.35, 0.35, 0.0, 0.0, 0.35, 0.826, 0.55, 0.739, 0.35, 0.5, 0.5, 0.5, 0.75, 0.0,
];

fn table(kind: ReedKind) -> &'static [ControlSpec] {
    if kind.spec().bore == BoreType::Cylindrical {
        CONTROLS_CLARINET
    } else {
        CONTROLS
    }
}

impl PmsInstrument for ReedSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        ReedSynth::note_on(self, note, velocity);
    }
    fn breath_intake(&mut self, gap_sec: f64, intensity: f64) {
        if self.kind == ReedKind::TenorSax
            && (!self.voice.active || self.voice.releasing)
            && self.voice.nn_rest_sec >= 0.120
            && !self.voice.nn_prepared_breath
            && intensity.is_finite()
            && intensity > 1e-5
        {
            self.voice.non_note.trigger_breath_intake(gap_sec, intensity);
            self.voice.nn_prepared_breath = true;
        }
    }
    fn note_off(&mut self, note: u8) {
        ReedSynth::note_off(self, note);
    }
    fn note_off_velocity(&mut self, note: u8, velocity: u8) {
        // fast release = tongue stops the reed; slow = the breath is let go
        self.release(note, velocity);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        ReedSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        ReedSynth::pitch_bend(self, value_14bit);
    }
    fn set_bend_range(&mut self, semitones: f64) {
        let c = self.params.pitch_bend / self.pitch_bend_range.max(1e-9);
        self.pitch_bend_range = semitones;
        self.params.pitch_bend = c * semitones;
    }
    fn channel_pressure(&mut self, v: f64) {
        self.params.pressure = v.clamp(0.0, 1.0);
    }
    fn poly_pressure(&mut self, note: u8, v: f64) {
        if self.held_notes.last() == Some(&note) {
            self.params.pressure = v.clamp(0.0, 1.0);
        }
    }
    fn note_bend(&mut self, note: u8, semitones: f64) {
        if self.held_notes.last().map_or(true, |&n| n == note) {
            self.params.note_bend = semitones;
        }
    }
    fn note_timbre(&mut self, note: u8, v: f64) {
        if self.held_notes.last().map_or(true, |&n| n == note) {
            self.params.timbre = v.clamp(0.0, 1.0);
        }
    }
    fn controls(&self) -> &'static [ControlSpec] {
        table(self.kind)
    }
    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        if let Some(i) = CONTROLS.iter().position(|c| c.id == id) {
            let v = norm.clamp(0.0, 1.0);
            self.ctl[i] = v;
            self.apply(i);
            if (v - DEFAULTS[i]).abs() > 1e-12 {
                match i {
                    0 => self.voice.player.cc_override(11, v),
                    1 => self.voice.player.cc_override(1, v),
                    _ => {}
                }
            }
            return true;
        }
        // fitting hook: raw voicing vector, not part of the public table
        if let Some(i) = id.strip_prefix("_x").and_then(|n| n.parse::<usize>().ok()) {
            self.voice.set_x(i, norm);
            return true;
        }
        false
    }
    fn get_control(&self, id: &str) -> Option<f64> {
        CONTROLS.iter().position(|c| c.id == id).map(|i| self.ctl[i])
    }
    fn set_wear(&mut self, wear: Wear) {
        self.wear = wear;
        self.voice.set_wear(wear);
    }
    fn wear(&self) -> Wear {
        self.wear
    }
    fn set_tuning_hz(&mut self, a4: f64) {
        self.params.tuning_hz = a4;
    }
    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        self.params.micro_tuning_cents = cents;
    }
    fn panic(&mut self) {
        ReedSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::suite::CATALOG;
    const FS: f64 = 48_000.0;
    const KINDS: [ReedKind; 11] = [
        ReedKind::BbClarinet,
        ReedKind::EbClarinet,
        ReedKind::BassClarinet,
        ReedKind::SopranoSax,
        ReedKind::AltoSax,
        ReedKind::TenorSax,
        ReedKind::BaritoneSax,
        ReedKind::Oboe,
        ReedKind::EnglishHorn,
        ReedKind::Bassoon,
        ReedKind::Contrabassoon,
    ];

    fn play(s: &mut ReedSynth, n: usize) -> Vec<f32> {
        let (mut l, mut r) = (vec![0f32; n], vec![0f32; n]);
        for (a, b) in l.chunks_mut(64).zip(r.chunks_mut(64)) {
            PmsInstrument::render(s, a, b);
        }
        l.iter().zip(&r).map(|(a, b)| 0.5 * (a + b)).collect()
    }

    /// Pitch error in cents from the autocorrelation peak near the expected period.
    fn cents(x: &[f32], f: f64) -> f64 {
        let t = FS / f;
        let n = x.len() - (2.2 * t) as usize - 2;
        let ac = |lag: usize| (0..n).map(|i| x[i] as f64 * x[i + lag] as f64).sum::<f64>();
        // two periods: twice the resolution, and an octave error fails outright
        let (lo, hi) = ((1.88 * t) as usize, (2.12 * t) as usize + 1);
        let v: Vec<f64> = (lo..=hi).map(ac).collect();
        let k = (1..v.len() - 1).max_by(|&a, &b| v[a].partial_cmp(&v[b]).unwrap()).unwrap();
        let d = 0.5 * (v[k - 1] - v[k + 1]) / (v[k - 1] - 2.0 * v[k] + v[k + 1]);
        1200.0 * (2.0 * t / ((lo + k) as f64 + d)).log2()
    }

    #[test]
    fn tenor_tongue_yields_at_airy_phrase_reentry() {
        let mut airy = ReedSynth::new(ReedKind::TenorSax, FS, 101);
        let mut accented = ReedSynth::new(ReedKind::TenorSax, FS, 101);
        for voice in [&mut airy, &mut accented] {
            voice.set_control("room", 0.0);
            play(voice, 12_000);
        }
        airy.set_control("expression", 0.16);
        accented.set_control("expression", 0.72);
        airy.note_on(60, 120);
        accented.note_on(60, 120);
        assert!(airy.voice.tongue_damp_depth < 0.5 * accented.voice.tongue_damp_depth);
        assert_eq!(airy.voice.tongue_damp_dur, accented.voice.tongue_damp_dur);
        airy.set_control("expression", 0.72);
        let entrance = play(&mut airy, 4800);
        assert!(entrance.iter().all(|sample| sample.is_finite()));
        assert!(entrance.iter().any(|sample| sample.abs() > 1e-3));
    }

    #[test]
    fn scheduled_tenor_intake_sounds_in_the_rest_and_is_consumed_at_note_on() {
        let mut tenor = ReedSynth::new(ReedKind::TenorSax, FS, 101);
        tenor.set_control("room", 0.0);
        assert!(play(&mut tenor, 8_000).iter().all(|&x| x == 0.0));

        tenor.breath_intake(0.50, 1.0);
        let intake = play(&mut tenor, 10_000);
        assert!(intake.iter().any(|x| x.abs() > 1e-5));
        assert_eq!(tenor.voice.nn_res_in, 0.0);
        assert!(tenor.voice.nn_prepared_breath);

        tenor.note_on(62, 110);
        assert!(!tenor.voice.nn_prepared_breath);
        tenor.breath_intake(0.50, 1.0);
        assert!(!tenor.voice.nn_prepared_breath);

        let mut suite = crate::suite::Suite::new("tenor_sax", FS, 101).unwrap();
        let mut baseline = crate::suite::Suite::new("tenor_sax", FS, 101).unwrap();
        suite.engine_mut().set_control("room", 0.0);
        baseline.engine_mut().set_control("room", 0.0);
        let (mut left, mut right) = ([0.0; 8_000], [0.0; 8_000]);
        suite.render(&mut left, &mut right);
        let (mut dry_left, mut dry_right) = ([0.0; 8_000], [0.0; 8_000]);
        baseline.render(&mut dry_left, &mut dry_right);
        suite.engine_mut().breath_intake(0.50, 1.0);
        left.fill(0.0);
        right.fill(0.0);
        dry_left.fill(0.0);
        dry_right.fill(0.0);
        suite.render(&mut left, &mut right);
        baseline.render(&mut dry_left, &mut dry_right);
        assert!(left.iter().zip(dry_left.iter()).any(|(&a, &b)| (a - b).abs() > 1e-5));
    }

    #[test]
    fn breath_motion_is_continuous_bounded_and_switchable() {
        // Also exercise the lower control rates used by brass.
        for fs in [11025.0, 24000.0, 88200.0, 192000.0] {
            let mut a = BreathMotion::new(97, fs);
            let mut b = BreathMotion::new(97, fs);
            let mut prev = (0.0_f64, 0.0_f64);
            let mut peak = 0.0_f64;
            for i in 0..(fs as usize * 2) {
                let depth = if i < fs as usize { 2.0 } else { 0.0 };
                let v = a.tick(fs, depth);
                assert_eq!(v, b.tick(fs, depth));
                assert!((v.0 - prev.0).abs().max((v.1 - prev.1).abs()) < 200.0 / fs);
                peak = peak.max(v.0.abs()).max(v.1.abs());
                prev = v;
            }
            assert!(peak > 0.5 && peak <= 2.0);
            assert!(prev.0.abs().max(prev.1.abs()) < 1e-12);
        }
        for kind in KINDS {
            let mut synth = ReedSynth::new(kind, FS, 22);
            assert_eq!(synth.get_control("breath_motion"), Some(0.5));
            synth.control_change(83, 0);
            assert_eq!(synth.get_control("breath_motion"), Some(0.0));
            assert_eq!(synth.get_control("mic_spread"), Some(0.5));
        }
    }

    #[test]
    fn pedal_lift_resumes_the_held_fingering() {
        let mut s = ReedSynth::new(ReedKind::BbClarinet, FS, 12);
        s.control_change(64, 127);
        s.note_off(63); // unmatched releases must not create a sustained note
        assert!(s.sustained_notes.is_empty());
        s.note_on(65, 96);
        s.note_on(69, 88);
        s.note_off(69);
        assert_eq!(s.voice.target_note, 69.0);
        s.control_change(64, 0);
        assert_eq!(s.voice.target_note, 65.0);
    }

    #[test]
    fn releasing_an_old_key_does_not_rearticulate_the_new_one() {
        for kind in KINDS {
            let note = kind.spec().note_min as u8 + 9;
            let slur = |release_first| {
                let mut s = ReedSynth::new(kind, FS, 7);
                s.note_on(note, 95);
                play(&mut s, 4800);
                s.note_on(note + 3, 90);
                play(&mut s, 1440);
                if release_first {
                    s.note_off_velocity(note, 127);
                }
                play(&mut s, 2400)
            };
            assert!(slur(true) == slur(false), "{} stale note-off", kind.name());
        }
    }

    #[test]
    fn clarinet_and_english_horn_legato_follows_keys_and_dynamics() {
        for kind in [ReedKind::BbClarinet, ReedKind::EbClarinet, ReedKind::EnglishHorn] {
            for fs in [44_100.0, 48_000.0, 96_000.0] {
                let line = |off_first| {
                    let mut s = ReedSynth::new(kind, fs, 19);
                    s.note_on(60, 70);
                    play(&mut s, (0.2 * fs) as usize);
                    if off_first { s.note_off(60); }
                    s.note_on(64, 99);
                    if !off_first { s.note_off(60); }
                    let slur = play(&mut s, (0.025 * fs) as usize);
                    assert!((s.voice.note - 64.0).abs() < 0.06 && s.voice.env > 0.99);
                    assert!(s.voice.velocity > 0.71);
                    s.params.portamento_ms = 70.0;
                    s.note_on(69, 60);
                    play(&mut s, (0.025 * fs) as usize);
                    assert!(s.voice.note > 64.0 && s.voice.note < 68.0);
                    s.note_off(69);
                    play(&mut s, (0.1 * fs) as usize);
                    assert!((s.voice.velocity - 99.0 / 127.0).abs() < 0.003);
                    slur
                };
                assert!(line(true) == line(false), "{} at {fs}", kind.name());
            }
        }
    }

    #[test]
    fn sax_slurs_preserve_air_and_land_on_the_new_dynamic() {
        for kind in [ReedKind::AltoSax, ReedKind::TenorSax, ReedKind::SopranoSax, ReedKind::BaritoneSax] {
            for fs in [44_100.0, 48_000.0, 96_000.0] {
                let mut s = ReedSynth::new(kind, fs, 31);
                s.note_on(62, 60);
                play(&mut s, (fs * 0.2) as usize);
                s.note_on(65, 105);
                let line = play(&mut s, (fs * 0.025) as usize);
                assert!((s.voice.note - 65.0).abs() < 0.05);
                assert!(s.voice.velocity > 0.74 && s.voice.velocity < 105.0 / 127.0);
                assert!(line.iter().all(|v| v.is_finite()) && s.voice.env > 0.99);
                if kind == ReedKind::TenorSax {
                    assert!((0.3..1.0).contains(&s.voice.tenor_flow));
                }
                s.note_off(65);
                play(&mut s, (fs * 0.08) as usize);
                assert!((s.voice.velocity - 60.0 / 127.0).abs() < 0.003);
                assert!((s.voice.note - 62.0).abs() < 0.01);
            }
        }
    }

    #[test]
    fn short_tongue_stops_keep_the_tenor_column_live_until_pressure_dies() {
        for fs in [44_100.0, 48_000.0, 96_000.0] {
            let mut s = ReedSynth::new(ReedKind::TenorSax, fs, 17);
            s.note_on(55, 90);
            play(&mut s, (fs * 0.18) as usize);
            s.note_on(59, 86);
            s.note_off(55);
            play(&mut s, (fs * 0.08) as usize);
            for key in [59, 62] {
                s.note_off(59);
                play(&mut s, (fs * 0.032) as usize);
                let flow = s.voice.tenor_flow;
                assert!(flow > 0.3 && s.voice.env < 0.80);
                s.note_on(key, 84);
                assert_eq!(flow, s.voice.tenor_flow);
                play(&mut s, (fs * 0.06) as usize);
                assert!((s.voice.note - key as f64).abs() < 0.05);
            }
            s.note_off(62);
            play(&mut s, (fs * 0.25) as usize);
            s.note_on(57, 90);
            assert_eq!(s.voice.tenor_flow, 0.0);
        }
    }

    #[test]
    fn tenor_same_frame_note_order_keeps_the_same_bore_motion() {
        let play_line = |first_off| {
            let mut s = ReedSynth::new(ReedKind::TenorSax, FS, 21);
            s.note_on(62, 84);
            play(&mut s, 9600);
            if first_off { s.note_off(62); }
            s.note_on(65, 90);
            if !first_off { s.note_off(62); }
            play(&mut s, 4800)
        };
        assert!(play_line(true) == play_line(false));
    }

    #[test]
    fn every_note_speaks_in_tune_at_every_dynamic() {
        let mut bad = Vec::new();
        for kind in KINDS {
            let def = CATALOG.iter().find(|d| d.id == kind.name()).unwrap();
            for note in def.range.0..=def.range.1 {
                for (dynamic, cc, vel) in [("pp", 30u8, 35u8), ("mf", 90, 85), ("ff", 127, 122)] {
                    let mut s = ReedSynth::new(kind, FS, 7);
                    s.control_change(11, cc);
                    s.note_on(note, vel);
                    let x = play(&mut s, 40_000);
                    let tail = &x[19_000..];
                    let rms = (tail.iter().map(|v| (v * v) as f64).sum::<f64>() / tail.len() as f64).sqrt();
                    let pk = x.iter().fold(0f32, |m, v| m.max(v.abs()));
                    let c = cents(tail, midi_to_hz(note as f64));
                    if !x.iter().all(|v| v.is_finite()) || rms < 2e-4 || pk > 0.98 || c.abs() >= 5.0 {
                        bad.push(format!("{} {note} {dynamic}: rms {rms:.5} pk {pk:.2} {c:+.1}c", kind.name()));
                    }
                }
            }
        }
        assert!(bad.is_empty(), "{} failures:\n{}", bad.len(), bad.join("\n"));
    }

    #[test]
    fn controls_are_complete_and_default_is_a_no_op() {
        for kind in [ReedKind::BbClarinet, ReedKind::TenorSax, ReedKind::Bassoon] {
            let mut a = ReedSynth::new(kind, FS, 3);
            let mut b = ReedSynth::new(kind, FS, 3);
            let t = PmsInstrument::controls(&a);
            assert_eq!(t.len(), NCTL);
            for (i, c) in t.iter().enumerate() {
                assert!(t[..i].iter().all(|o| o.id != c.id && o.cc != c.cc), "duplicate {}", c.id);
                assert!(!matches!(c.cc, Some(102..=112) | Some(20..=30) if kind == ReedKind::BbClarinet));
                let v = b.get_control(c.id).unwrap();
                assert!(b.set_control(c.id, v));
            }
            assert!(!a.set_control("nope", 0.5));
            a.note_on(60, 100);
            b.note_on(60, 100);
            assert_eq!(play(&mut a, 9_000), play(&mut b, 9_000));
            // every control moves the sound somewhere in its range, without NaN
            for c in t.iter().filter(|c| !["vibrato_rate", "vibrato_type", "flutter_rate", "growl_rate", "exciter_ssm"].contains(&c.id)) {
                let run = |v: f64| {
                    let mut s = ReedSynth::new(kind, FS, 3);
                    s.set_control(c.id, v);
                    s.note_on(60, 100);
                    let mut x = play(&mut s, 12_000);
                    s.note_on(62, 90);
                    s.note_off(60);
                    x.extend(play(&mut s, 12_000));
                    x
                };
                let (lo, hi) = (run(0.0), run(1.0));
                assert!(lo.iter().chain(&hi).all(|v| v.is_finite()), "{}", c.id);
                assert!(lo != hi, "{} is inert on {}", c.id, kind.name());
            }
        }
    }

    #[test]
    fn measured_cc_map() {
        let cc = |k: ReedKind, id: &str| table(k).iter().find(|c| c.id == id).unwrap().cc;
        for k in [ReedKind::AltoSax, ReedKind::Oboe] {
            assert_eq!((cc(k, "flutter"), cc(k, "growl"), cc(k, "breath_noise"), cc(k, "subtone")), (Some(20), Some(21), Some(22), Some(23)));
        }
        // SWAM clarinets: nothing on 20..30
        let mut a = ReedSynth::new(ReedKind::BbClarinet, FS, 3);
        let mut b = ReedSynth::new(ReedKind::BbClarinet, FS, 3);
        for n in 20..=30 {
            b.control_change(n, 127);
        }
        a.note_on(60, 100);
        b.note_on(60, 100);
        assert_eq!(play(&mut a, 6_000), play(&mut b, 6_000));
    }

    #[test]
    fn wear_is_identity_at_zero_deterministic_and_playable() {
        for kind in [ReedKind::BbClarinet, ReedKind::AltoSax, ReedKind::Contrabassoon] {
            let note = (kind.spec().note_min + 5.0) as u8;
            let render = |w: Option<Wear>| {
                let mut s = ReedSynth::new(kind, FS, 11);
                if let Some(w) = w {
                    PmsInstrument::set_wear(&mut s, w);
                }
                s.note_on(note, 100);
                let mut x = play(&mut s, 30_000);
                s.note_on(note + 4, 90);
                s.note_off(note);
                x.extend(play(&mut s, 10_000));
                x
            };
            let mint = render(None);
            assert_eq!(mint, render(Some(Wear::new(0.0, 9))), "wear 0 must be bit-identical");
            let (w1, w2) = (render(Some(Wear::new(0.6, 5))), render(Some(Wear::new(0.6, 5))));
            assert_eq!(w1, w2);
            assert!(w1 != mint && w1 != render(Some(Wear::new(0.6, 6))));
            let wreck = render(Some(Wear::new(1.0, 5)));
            let rms = (wreck[15_000..30_000].iter().map(|v| (v * v) as f64).sum::<f64>() / 15_000.0).sqrt();
            assert!(wreck.iter().all(|v| v.is_finite()) && rms > 2e-4, "{} wreck rms {rms}", kind.name());
        }
    }

    #[test]
    fn expressive_inputs_are_finite_and_bounded() {
        for kind in KINDS {
            let mut s = ReedSynth::new(kind, FS, 5);
            let n = (kind.spec().note_min + 12.0) as u8;
            s.note_on(n, 110);
            let mut x = play(&mut s, 6_000);
            PmsInstrument::channel_pressure(&mut s, 1.0);
            PmsInstrument::note_bend(&mut s, n, 1.5);
            PmsInstrument::note_timbre(&mut s, n, 1.0);
            s.pitch_bend(16_383);
            for c in [1u8, 19, 31, 71, 72, 80] {
                s.control_change(c, 127);
            }
            x.extend(play(&mut s, 12_000));
            s.note_on(n + 7, 60);
            PmsInstrument::note_off_velocity(&mut s, n, 120);
            x.extend(play(&mut s, 12_000));
            PmsInstrument::note_off_velocity(&mut s, n + 7, 10);
            x.extend(play(&mut s, 30_000));
            assert!(x.iter().all(|v| v.is_finite() && v.abs() <= 1.0), "{}", kind.name());
            let tail = x[x.len() - 2_000..].iter().fold(0f32, |m, v| m.max(v.abs()));
            assert!(tail < 0.02, "{} does not stop: {tail}", kind.name());
        }
    }

    #[test]
    fn register_hysteresis_key_click_and_player_state_work() {
        let mut s = ReedSynth::new(ReedKind::BbClarinet, FS, 19);
        s.note_on(60, 100);
        let _ = play(&mut s, 12_000);

        // Overblow hysteresis: drive above 0.55 latches, stays latched at 0.40, drops below 0.35
        s.set_control("overblow", 0.65);
        let _ = play(&mut s, 4_000);
        assert!(s.voice.reg_latched, "overblow > 0.55 should latch upper register");

        s.set_control("overblow", 0.40);
        let _ = play(&mut s, 2_000);
        assert!(s.voice.reg_latched, "hysteresis should hold upper register at 0.40");

        s.set_control("overblow", 0.20);
        let _ = play(&mut s, 2_000);
        assert!(!s.voice.reg_latched, "overblow < 0.35 should release register latch");

        // Pitch transition triggers brief (5-15 ms) key/pad click transient
        s.set_control("overblow", 0.0);
        s.set_control("key_noise", 1.0);
        s.note_on(67, 100);
        let click_0 = s.voice.click_env;
        assert!(click_0 > 0.1, "pitch transition should arm key/pad click transient");
        let _ = play(&mut s, (0.015 * FS) as usize);
        let click_15ms = s.voice.click_env;
        assert!(click_15ms < click_0 * 0.25, "key click should decay within 5-15 ms: {click_0} -> {click_15ms}");

        // PlayerState lung depletion & release sag
        let air_before = s.voice.player.lung.air;
        let _ = play(&mut s, (6.0 * FS) as usize);
        assert!(s.voice.player.lung.air < air_before, "lung air should deplete while sounding");
        s.note_off(67);
        s.note_off(60);
        let rel = play(&mut s, 4_800);
        assert!(rel.iter().all(|v| v.is_finite()));
    }

    #[test]
    fn vocal_tract_zvt_is_active_at_default_and_zero_dc_loss() {
        // Verify zero DC attenuation (steady lung pressure passes unattenuated)
        let mut vt = VocalTractZvt::<3>::default();
        vt.set_r_sub(0.0);
        vt.set_formant(0, 96_000.0, 620.0, 5.0, 0.20);
        vt.set_formant(1, 96_000.0, 1480.0, 6.5, 0.25);
        vt.set_formant(2, 96_000.0, 2950.0, 7.0, 0.10);
        let (r_inst, _) = vt.predict_hist();
        assert!(r_inst > 0.0, "Z_vt instantaneous resistance must be positive");
        let mut y_dc = 0.0;
        for _ in 0..20_000 {
            y_dc = vt.update(1.0);
        }
        assert!(y_dc.abs() < 1e-6, "Z_vt must have zero DC attenuation, got {y_dc}");

        // Verify VocalTractZvt is active by default at throat=0.5 on both sax and clarinet
        for kind in [ReedKind::TenorSax, ReedKind::AltoSax, ReedKind::BbClarinet] {
            let s = ReedSynth::new(kind, FS, 13);
            let (r_inst, _) = s.voice.vocal_tract.predict_hist();
            assert!(
                r_inst > 1e-4,
                "{} must have active VocalTractZvt at default throat=0.5, got r_inst={r_inst}",
                kind.name()
            );
        }
    }

    #[test]
    fn wdf_tone_hole_lattice_scatters_passively_and_compensates_phase_delay() {
        let mut th = WdfToneHole::default();
        th.set_opening(96_000.0, 1.0, 1.0e-5, 4.0e-5, 0.025, 0.85);
        // Passivity check: impulse energy out <= energy in
        let mut e_out = 0.0;
        for n in 0..2048 {
            let x = if n == 0 { 1.0 } else { 0.0 };
            let (up, dn, rad) = th.scatter(x, 0.0);
            assert!(up.is_finite() && dn.is_finite() && rad.is_finite());
            e_out += up * up + dn * dn;
        }
        assert!(e_out <= 1.0 + 1e-9, "WdfToneHole must be passive: e_out={e_out}");

        // Analytical phase delay must be finite, positive, and well-behaved across the range
        for kind in [ReedKind::BbClarinet, ReedKind::TenorSax, ReedKind::Oboe] {
            let s = ReedSynth::new(kind, FS, 7);
            let f0 = midi_to_hz(kind.spec().note_min + 12.0);
            let d = s.voice.wdf_bell_phase_delay(f0);
            assert!(d.is_finite() && d > 1.5 && d < 40.0, "{} phase delay {d}", kind.name());
        }
    }

    #[test]
    fn release_rest_air_stays_alive_in_phrase_gaps_and_decays_cleanly_after_600ms() {
        for kind in [ReedKind::TenorSax, ReedKind::AltoSax, ReedKind::BbClarinet] {
            let mut s = ReedSynth::new(kind, FS, 29);
            // Before any note: exact digital silence
            let pre = play(&mut s, 512);
            assert!(pre.iter().all(|&v| v == 0.0), "{} must be silent before first note", kind.name());

            let note = (kind.spec().note_min + 12.0) as u8;
            s.note_on(note, 96);
            let _ = play(&mut s, (0.35 * FS) as usize);
            s.note_off(note);

            // Render 1.4 s of release + phrase rest + extended silence
            let tail = play(&mut s, (1.40 * FS) as usize);
            assert!(tail.iter().all(|v| v.is_finite()));

            // Phrase gap window [0.25s .. 0.45s]: subtle living air >= -75 dBFS (1.78e-4) and < -45 dBFS
            let gap = &tail[(0.25 * FS) as usize..(0.45 * FS) as usize];
            let gap_rms = (gap.iter().map(|&v| (v as f64) * (v as f64)).sum::<f64>() / gap.len() as f64).sqrt();
            let gap_db = 20.0 * (gap_rms + 1e-12).log10();
            assert!(
                gap_db >= -75.0 && gap_db < -42.0,
                "{} inter-note phrase rest should have living air in [-75, -42] dBFS, got {gap_db:.2} dBFS",
                kind.name()
            );

            // Extended rest [1.20s .. 1.40s] (>0.6s after release): decays cleanly well below -75 dBFS
            let end = &tail[(1.20 * FS) as usize..];
            let end_rms = (end.iter().map(|&v| (v as f64) * (v as f64)).sum::<f64>() / end.len() as f64).sqrt();
            let end_db = 20.0 * (end_rms + 1e-12).log10();
            assert!(
                end_db < -75.0,
                "{} extended rest (>0.6s) must decay cleanly (< -75 dBFS), got {end_db:.2} dBFS",
                kind.name()
            );

            // Dry mic (room = 0): living air still >= -75 dBFS in phrase gap, exact silence (< -100 dBFS) after >0.6s
            let mut dry = ReedSynth::new(kind, FS, 29);
            dry.set_control("room", 0.0);
            dry.note_on(note, 96);
            let _ = play(&mut dry, (0.35 * FS) as usize);
            dry.note_off(note);
            let dry_tail = play(&mut dry, (1.20 * FS) as usize);
            let dry_gap = &dry_tail[(0.25 * FS) as usize..(0.45 * FS) as usize];
            let dry_gap_rms = (dry_gap.iter().map(|&v| (v as f64) * (v as f64)).sum::<f64>() / dry_gap.len() as f64).sqrt();
            let dry_gap_db = 20.0 * (dry_gap_rms + 1e-12).log10();
            assert!(
                dry_gap_db >= -75.0 && dry_gap_db < -48.0,
                "{} dry phrase rest should have living air in [-75, -48] dBFS, got {dry_gap_db:.2} dBFS",
                kind.name()
            );
            let dry_end = &dry_tail[(1.05 * FS) as usize..];
            let dry_end_rms = (dry_end.iter().map(|&v| (v as f64) * (v as f64)).sum::<f64>() / dry_end.len() as f64).sqrt();
            let dry_end_db = 20.0 * (dry_end_rms + 1e-12).log10();
            assert!(
                dry_end_db < -100.0,
                "{} dry extended rest (>0.6s) must decay to silence (< -100 dBFS), got {dry_end_db:.2} dBFS",
                kind.name()
            );
        }
    }

    #[test]
    fn final_mile_eq_onset_and_partial_dance_hold() {
        // 1A: No extreme >6 dB legacy SWAM EQ spikes on AltoSax or TenorSax
        for kind in [ReedKind::AltoSax, ReedKind::TenorSax] {
            let x = tune_x(kind);
            for band in 0..6 {
                let db = x[3 * band + 2];
                assert!(
                    db.abs() <= 6.0,
                    "{} band {band} ({:.1} Hz) has extreme EQ spike {db:+.2} dB",
                    kind.name(),
                    x[3 * band]
                );
            }
        }

        // Helper: Hann-windowed DFT bin at exact frequency
        let dft_bin = |seg: &[f32], freq: f64| -> (f64, f64) {
            let n = seg.len();
            let w = TWO_PI * freq / FS;
            let c = TWO_PI / (n.saturating_sub(1).max(1) as f64);
            let (mut re, mut im) = (0.0, 0.0);
            for (i, &v) in seg.iter().enumerate() {
                let xw = v as f64 * (0.5 - 0.5 * (c * i as f64).cos());
                let (s, cs) = (w * i as f64).sin_cos();
                re += xw * cs;
                im -= xw * s;
            }
            (re, im)
        };

        // 2B: AltoSax A4 onset speaks cleanly without 20 ms dead silence and H1 leads H2
        let mut alto = ReedSynth::new(ReedKind::AltoSax, FS, 7);
        alto.control_change(11, 90);
        alto.note_on(69, 100);
        let y = play(&mut alto, (1.0 * FS) as usize);
        let f0_a4 = midi_to_hz(69.0);
        let rms_fn = |s: &[f32]| (s.iter().map(|&v| (v as f64) * (v as f64)).sum::<f64>() / s.len() as f64).sqrt();
        let sust = &y[(0.40 * FS) as usize..(0.90 * FS) as usize];
        let sust_rms = rms_fn(sust);
        let atk20_rms = rms_fn(&y[..(0.020 * FS) as usize]);
        let atk_diff_db = 20.0 * ((atk20_rms + 1e-12) / (sust_rms + 1e-12)).log10();
        assert!(
            atk_diff_db > -20.0,
            "alto_sax 0-20ms attack too silent vs sustain: {atk_diff_db:.2} dB"
        );
        // Compare H1 vs H2 relative to sustain at +8 ms
        let mut h_sust = [0.0; 2];
        for j in 0..8 {
            let seg = &sust[j * 512..(j + 1) * 512];
            for k in 0..2 {
                let (re, im) = dft_bin(seg, (k + 1) as f64 * f0_a4);
                h_sust[k] += 20.0 * ((re * re + im * im).sqrt() + 1e-12).log10() / 8.0;
            }
        }
        let i8 = (0.008 * FS) as usize;
        let seg8 = &y[i8..i8 + 512];
        let (r1, i1) = dft_bin(seg8, f0_a4);
        let (r2, i2) = dft_bin(seg8, 2.0 * f0_a4);
        let h1_8 = 20.0 * ((r1 * r1 + i1 * i1).sqrt() + 1e-12).log10() - h_sust[0];
        let h2_8 = 20.0 * ((r2 * r2 + i2 * i2).sqrt() + 1e-12).log10() - h_sust[1];
        assert!(
            h1_8 > h2_8,
            "alto_sax H1 should lead H2 at 8 ms onset: H1={h1_8:.2} dB, H2={h2_8:.2} dB"
        );

        // 3A: TenorSax 3-stage bore dispersion + path jitter + VocalTractZvt drift wakes up
        // sustain CV_h2_4 and relaxes high-harmonic PLV while keeping exact pitch (< 5c)
        let mut tenor = ReedSynth::new(ReedKind::TenorSax, FS, 7);
        tenor.control_change(11, 90);
        tenor.note_on(50, 96);
        let ty = play(&mut tenor, (2.0 * FS) as usize);
        let f0_d3 = midi_to_hz(50.0);
        let tsust = &ty[(0.40 * FS) as usize..];
        let pitch_c = cents(tsust, f0_d3);
        assert!(pitch_c.abs() < 5.0, "tenor_sax D3 pitch error {pitch_c:+.2}c");
        let mut mags = [Vec::new(), Vec::new(), Vec::new(), Vec::new(), Vec::new()];
        let mut phis = [Vec::new(), Vec::new(), Vec::new(), Vec::new(), Vec::new()];
        let win = 2048usize;
        let hop = 1024usize;
        let mut pos = 0;
        while pos + win <= tsust.len() {
            let seg = &tsust[pos..pos + win];
            for k in 0..5 {
                let (re, im) = dft_bin(seg, (k + 1) as f64 * f0_d3);
                mags[k].push(20.0 * ((re * re + im * im).sqrt() + 1e-12).log10());
                phis[k].push(im.atan2(re));
            }
            pos += hop;
        }
        let std_fn = |v: &[f64]| -> f64 {
            let m = v.iter().sum::<f64>() / v.len() as f64;
            (v.iter().map(|x| (x - m) * (x - m)).sum::<f64>() / v.len() as f64).sqrt()
        };
        let cv_h2_4 = (std_fn(&mags[1]) + std_fn(&mags[2]) + std_fn(&mags[3])) / 3.0;
        assert!(
            cv_h2_4 > 1.20,
            "tenor_sax sustain CV_h2_4 should wake up > 1.2 dB, got {cv_h2_4:.3} dB"
        );
        let mut plv_sum = 0.0;
        for k in 1..5 {
            let n = phis[0].len() as f64;
            let (mut cr, mut ci) = (0.0, 0.0);
            for i in 0..phis[0].len() {
                let psi = phis[k][i] - (k + 1) as f64 * phis[0][i];
                let (s, c) = psi.sin_cos();
                cr += c;
                ci += s;
            }
            plv_sum += (cr * cr + ci * ci).sqrt() / n;
        }
        let plv_h2_5 = plv_sum / 4.0;
        assert!(
            plv_h2_5 < 0.90,
            "tenor_sax PLV_h2_5 should relax below 0.90, got {plv_h2_5:.3}"
        );
    }

    #[test]
    fn tongue_tip_damper_alto_sax_h3_and_virtual_player_comodulation_work() {
        // 1. Physical reed tongue-tip damper (5-14 ms) arms on detached/re-tongued note_on,
        //    clears on slur (glide_to), and preserves CC11 (expr_smooth) without dropping it.
        let mut cl = ReedSynth::new(ReedKind::BbClarinet, FS, 23);
        cl.control_change(11, 96);
        cl.set_control("tongue", 0.75);
        cl.note_on(64, 108);
        let dur_ms = cl.voice.tongue_damp_dur * 1000.0;
        assert!(
            (5.0..=14.0).contains(&dur_ms),
            "tongue_damp_dur must be in [5, 14] ms, got {dur_ms:.2} ms"
        );
        assert!(cl.voice.tongue_damp > 0.0 && cl.voice.tongue_damp_depth > 0.3);
        let expr_before = cl.voice.expr_smooth;
        let atk = play(&mut cl, (0.040 * FS) as usize);
        assert!(atk.iter().all(|v| v.is_finite()));
        assert_eq!(cl.voice.tongue_damp, 0.0, "tongue damper must release cleanly after <=14 ms");
        assert!(
            (cl.voice.expr_smooth - expr_before).abs() < 0.02,
            "tongue damper must not drop CC11/expr_smooth: {expr_before:.3} -> {:.3}",
            cl.voice.expr_smooth
        );
        // Slur (glide_to) must NOT re-arm tongue damper
        cl.note_on(67, 96);
        assert_eq!(cl.voice.tongue_damp, 0.0, "legato slur must not trigger tongue_damp");

        // Harder tongue -> shorter, crisper clamp duration & deeper clamp than soft breath attack
        let mut soft = ReedSynth::new(ReedKind::AltoSax, FS, 23);
        soft.set_control("tongue", 0.05);
        soft.note_on(69, 45);
        let mut hard = ReedSynth::new(ReedKind::AltoSax, FS, 23);
        hard.set_control("tongue", 0.95);
        hard.note_on(69, 120);
        assert!(hard.voice.tongue_damp_dur < soft.voice.tongue_damp_dur);
        assert!(hard.voice.tongue_damp_depth > soft.voice.tongue_damp_depth);

        // 2. AltoSax A4 H3 calibration: H3 drops smoothly into -20..-24 dB at mf while opening warmly at ff
        let measure_harmonics = |cc11: u8, vel: u8| -> [f64; 4] {
            let mut sax = ReedSynth::new(ReedKind::AltoSax, FS, 7);
            sax.control_change(11, cc11);
            sax.note_on(69, vel);
            let y = play(&mut sax, (1.1 * FS) as usize);
            let sust = &y[(0.45 * FS) as usize..(0.95 * FS) as usize];
            let f0 = midi_to_hz(69.0);
            let n = sust.len();
            let c = TWO_PI / (n.saturating_sub(1).max(1) as f64);
            let mut db = [0.0; 4];
            for k in 0..4 {
                let w = TWO_PI * (k + 1) as f64 * f0 / FS;
                let (mut re, mut im) = (0.0, 0.0);
                for (i, &v) in sust.iter().enumerate() {
                    let xw = v as f64 * (0.5 - 0.5 * (c * i as f64).cos());
                    let (s, cs) = (w * i as f64).sin_cos();
                    re += xw * cs;
                    im -= xw * s;
                }
                db[k] = 20.0 * ((re * re + im * im).sqrt() + 1e-12).log10();
            }
            let h1 = db[0];
            [0.0, db[1] - h1, db[2] - h1, db[3] - h1]
        };
        let mf = measure_harmonics(90, 90);
        let ff = measure_harmonics(127, 120);
        eprintln!(
            "AltoSax A4 mf: H1={:.1} H2={:.1} H3={:.1} H4={:.1} | ff: H1={:.1} H2={:.1} H3={:.1} H4={:.1}",
            mf[0], mf[1], mf[2], mf[3], ff[0], ff[1], ff[2], ff[3]
        );
        assert!(
            (-25.0..=-19.0).contains(&mf[2]),
            "AltoSax A4 mf H3 should sit near -20..-24 dB, got {:.2} dB (H2={:.2}, H4={:.2})",
            mf[2], mf[1], mf[3]
        );
        assert!(
            ff[2] > mf[2] + 3.0,
            "AltoSax A4 H3 should open warmly at ff: mf={:.2} dB -> ff={:.2} dB",
            mf[2], ff[2]
        );

        // 3. Throat (VocalTractZvt) & embouchure co-modulate with expr_smooth when virtual_player > 0
        let measure_vt = |cc11: u8, vp: f64| -> f64 {
            let mut sax = ReedSynth::new(ReedKind::AltoSax, FS, 11);
            sax.voice.player.virtual_player = vp;
            sax.control_change(11, cc11);
            sax.note_on(69, 90);
            let _ = play(&mut sax, 4800);
            sax.voice.vocal_tract.predict_hist().0
        };
        let r_pp_on = measure_vt(25, 1.0);
        let r_ff_on = measure_vt(125, 1.0);
        let r_pp_off = measure_vt(25, 0.0);
        let r_ff_off = measure_vt(125, 0.0);

        assert!(
            r_ff_on > r_ff_off && r_pp_on < r_pp_off,
            "virtual_player > 0 should co-modulate VocalTractZvt throat impedance down at pp and up at ff: pp(on={r_pp_on:.6}, off={r_pp_off:.6}), ff(on={r_ff_on:.6}, off={r_ff_off:.6})"
        );
        assert!(
            (r_ff_on - r_pp_on) > (r_ff_off - r_pp_off) * 1.20,
            "virtual_player co-modulation should widen dynamic VocalTractZvt span: on={:.6}, off={:.6}",
            r_ff_on - r_pp_on,
            r_ff_off - r_pp_off
        );
    }

    #[test]
    fn alto_sax_iowa_resonator_noise_floor_and_control_smoothing_work() {
        // 1. Fitted 6-register shared-pole 16-mode AltoSax & TenorSax resonators are Jury-stable
        //    across 44.1/48/96 kHz, normalized to 0 dB passband RMS gain across all 6 anchors,
        //    and decay cleanly on impulse.
        for fs in [44_100.0, 48_000.0, 96_000.0] {
            for (label, mut r) in [
                ("AltoSax", AltoSaxIowaResonator::new(fs)),
                ("TenorSax", AltoSaxIowaResonator::new_tenor(fs)),
            ] {
                assert!(r.is_jury_stable(), "{label} resonator must be Jury-stable at {fs} Hz");
                let anchors = r.bank.anchors_midi;
                for &m_a in &anchors {
                    let f0_a = midi_to_hz(m_a);
                    r.set_f0(f0_a, 1.0);
                    let mut sum_sq = 0.0;
                    for k in 0..32 {
                        let f = 340.0 * (3600.0_f64 / 340.0).powf(k as f64 / 31.0);
                        let m = r.mag_at(fs, f);
                        assert!(m.is_finite() && m > 0.0);
                        sum_sq += m * m;
                    }
                    let rms_db = 10.0 * (sum_sq / 32.0).log10();
                    assert!(
                        rms_db.abs() < 0.05,
                        "{label} passband RMS should be ~0 dB at {fs} Hz (midi={m_a}, f0={f0_a:.1}), got {rms_db:+.3} dB"
                    );
                }
                // Verify impulse response is strictly finite and decays cleanly
                let mut y_last = 0.0;
                for n in 0..4096 {
                    let x = if n == 0 { 1.0 } else { 0.0 };
                    y_last = r.process(x);
                    assert!(y_last.is_finite());
                }
                assert!(y_last.abs() < 1e-6, "{label} impulse tail should decay cleanly, got {y_last}");
            }
        }
        // Verify end-to-end calibrated AltoSax transfer tames the 1.2-2.7 kHz excess relative to 440 Hz,
        // and TenorSax varies across low/mid/high pitch registers.
        let mut r48 = AltoSaxIowaResonator::new(48_000.0);
        r48.set_f0(440.0, 1.0);
        let db = |r: &AltoSaxIowaResonator, f: f64| 20.0 * r.mag_at(48_000.0, f).log10();
        let d_h3 = db(&r48, 1320.0) - db(&r48, 440.0);
        let d_h6 = db(&r48, 2640.0) - db(&r48, 440.0);
        assert!(d_h3 < -4.0 && d_h6 < -3.0, "AltoSax E2E resonator should tame 1.3-2.6 kHz vs 440 Hz: d_h3={d_h3:+.2}, d_h6={d_h6:+.2}");

        let mut t48 = AltoSaxIowaResonator::new_tenor(48_000.0);
        t48.set_f0(155.56, 1.0);
        let t_lo_448 = db(&t48, 448.0);
        t48.set_f0(415.30, 1.0);
        let t_hi_448 = db(&t48, 448.0);
        assert!((t_lo_448 - t_hi_448).abs() > 0.5, "TenorSax 3-register resonator should vary across registers: lo={t_lo_448:+.2}, hi={t_hi_448:+.2}");

        // Verify ReedSynth exposes virtual_player control (default 0.75) and propagates it to PlayerState
        let mut vp_sax = ReedSynth::new(ReedKind::AltoSax, FS, 19);
        assert!((vp_sax.get_control("virtual_player").unwrap() - 0.75).abs() < 1e-9);
        assert!(vp_sax.set_control("virtual_player", 0.30));
        assert!((vp_sax.params.virtual_player - 0.30).abs() < 1e-9);
        assert!((vp_sax.voice.player.virtual_player - 0.30).abs() < 1e-9);

        // 2. AltoSax A4 with subtone=0.95 & breath_noise=0.61 has clean sub-fundamental floor
        //    (no +37 dB @ 315 Hz / +23 dB @ 630 Hz rumble) and authentic H1..H12 profile.
        let measure_case = |label: &str, sub: f64, bn: f64, bm: f64| -> (f64, f64, f64) {
            let mut sax = ReedSynth::new(ReedKind::AltoSax, FS, 2026);
            sax.set_control("room", 0.0);
            sax.set_control("subtone", sub);
            sax.set_control("breath_noise", bn);
            sax.set_control("breath_motion", bm);
            sax.control_change(11, 90);
            sax.note_on(69, 100);
            let y = play(&mut sax, (1.2 * FS) as usize);
            let sust = &y[(0.45 * FS) as usize..(1.05 * FS) as usize];
            let f0 = midi_to_hz(69.0);
            let band_db = |freq: f64| -> f64 {
                let n = 4096usize;
                let hop = 2048usize;
                let c = TWO_PI / (n - 1) as f64;
                let w = TWO_PI * freq / FS;
                let mut acc = 0.0;
                let mut cnt = 0;
                let mut pos = 0;
                while pos + n <= sust.len() {
                    let (mut re, mut im) = (0.0, 0.0);
                    for i in 0..n {
                        let xw = sust[pos + i] as f64 * (0.5 - 0.5 * (c * i as f64).cos());
                        let (s, cs) = (w * i as f64).sin_cos();
                        re += xw * cs;
                        im -= xw * s;
                    }
                    acc += (re * re + im * im) / ((n * n) as f64);
                    cnt += 1;
                    pos += hop;
                }
                10.0 * (acc / cnt.max(1) as f64 + 1e-20).log10()
            };
            let h1 = band_db(f0);
            let n200 = band_db(200.0) - h1;
            let n315 = band_db(315.0) - h1;
            let n630 = band_db(630.0) - h1;
            let h2 = band_db(2.0 * f0) - h1;
            let h3 = band_db(3.0 * f0) - h1;
            let h4 = band_db(4.0 * f0) - h1;
            let h6 = band_db(6.0 * f0) - h1;
            let h8 = band_db(8.0 * f0) - h1;
            let h10 = band_db(10.0 * f0) - h1;
            let h12 = band_db(12.0 * f0) - h1;
            eprintln!(
                "{label}: 200Hz={n200:.1} 315Hz={n315:.1} 630Hz={n630:.1} | H2={h2:.1} H3={h3:.1} H4={h4:.1} H6={h6:.1} H8={h8:.1} H10={h10:.1} H12={h12:.1}"
            );
            (n200, n315, n630)
        };
        let (n200, n315, n630) = measure_case("AltoSax A4 (sub=.95 bn=.61)", 0.95, 0.61, 0.5);
        assert!(n200 < -72.0, "200 Hz sub-fundamental noise too loud: {n200:.1} dB re H1");
        assert!(n315 < -58.0, "315 Hz sub-fundamental noise too loud: {n315:.1} dB re H1");
        assert!(n630 < -56.0, "630 Hz inter-harmonic noise too loud: {n630:.1} dB re H1");

        // 3. Dynamic set controls (~15 ms smoother) slew smoothly without zipper spikes on 20 ms updates.
        let mut sm = ReedSynth::new(ReedKind::AltoSax, FS, 9);
        sm.set_control("room", 0.0);
        sm.note_on(69, 96);
        let _ = play(&mut sm, (0.30 * FS) as usize);
        let mut max_step = 0.0_f32;
        let mut prev = 0.0_f32;
        for step in 0..8 {
            let v = if step % 2 == 0 { 0.95 } else { 0.15 };
            sm.set_control("embouchure", v);
            sm.set_control("throat", v);
            sm.set_control("subtone", v);
            sm.set_control("breath_noise", v);
            sm.set_control("reed_strength", v);
            let seg = play(&mut sm, (0.020 * FS) as usize);
            assert!(seg.iter().all(|x| x.is_finite()));
            if step > 0 {
                max_step = max_step.max((seg[0] - prev).abs());
            }
            prev = *seg.last().unwrap();
        }
        assert!(max_step < 0.08, "20 ms dynamic control steps must not zipper: max_step={max_step:.4}");
    }

    #[test]
    fn exciter_ssm_hook_is_passive_bit_identical_at_zero_and_sample_rate_safe() {
        assert!(core::mem::size_of::<ExciterSsmWeights16>() <= 12 * 1024);
        let mut s = ReedSynth::new(ReedKind::AltoSax, FS, 2026);
        assert!((s.get_control("exciter_ssm").unwrap() - 1.0).abs() < 1e-9);
        assert!(s.voice.exciter_ssm.alpha_max() <= 0.25);
        // Silence passivity: before note_on, exact 0.0 output.
        let silent = play(&mut s, 2048);
        assert!(silent.iter().all(|&v| v == 0.0), "ExciterSSM-16 must emit exact 0.0 in silence");

        // AltoSax uses generalization-gated multi-clip ExciterSSM-16 (default 1.0);
        // exciter_ssm=0.0 is deterministic pure physics and differs cleanly from 1.0.
        let run = |kind: ReedKind, v: f64| {
            let mut r = ReedSynth::new(kind, FS, 2026);
            r.set_control("room", 0.0);
            r.set_control("exciter_ssm", v);
            r.note_on(69, 100);
            play(&mut r, 12_000)
        };
        let y0_a = run(ReedKind::AltoSax, 0.0);
        let y0_b = run(ReedKind::AltoSax, 0.0);
        let y1_a = run(ReedKind::AltoSax, 1.0);
        let y1_b = run(ReedKind::AltoSax, 1.0);
        assert_eq!(y0_a, y0_b, "exciter_ssm=0.0 must be deterministic");
        assert_eq!(y1_a, y1_b, "exciter_ssm=1.0 must be deterministic");
        assert!(y1_a.iter().all(|v| v.is_finite()));
        let diff_rms = (y0_a.iter().zip(&y1_a).map(|(a, b)| (*a - *b) as f64 * (*a - *b) as f64).sum::<f64>()
            / y0_a.len() as f64)
            .sqrt();
        assert!(diff_rms > 1e-4, "AltoSax ExciterSSM-16 should emit non-zero residual, diff_rms={diff_rms}");

        // TenorSax keeps identity_zero() (killed on unseen-holdout gate) and defaults to 0.0.
        let t = ReedSynth::new(ReedKind::TenorSax, FS, 2026);
        assert!((t.get_control("exciter_ssm").unwrap() - 0.0).abs() < 1e-9);
        assert_eq!(run(ReedKind::TenorSax, 0.0), run(ReedKind::TenorSax, 1.0));

        // set_sample_rate() & reset_exciter_ssm() across 44.1/48/96 kHz
        for &fs in &[44_100.0, 48_000.0, 96_000.0] {
            s.voice.set_sample_rate(fs);
            s.voice.reset_exciter_ssm();
            let (m1, m2) = s.voice.exciter_ssm.pole_magnitudes();
            assert!(m1.iter().chain(m2.iter()).all(|&m| m.is_finite() && m < 1.0));
        }
    }

    #[test]
    fn jaw_vibrato_couples_antiphase_h2_and_centroid_without_crackle() {
        let mut s = ReedSynth::new(ReedKind::AltoSax, FS, 2026);
        s.set_control("room", 0.0);
        s.control_change(11, 100);
        s.note_on(69, 100);
        let _ = play(&mut s, (0.35 * FS) as usize);

        // Drive 4.5 Hz jaw pitch-bend vibrato (±12 cents) for 1.0 s in 5 ms blocks
        let blk = (0.005 * FS) as usize;
        let n_blks = 200usize;
        let mut audio = Vec::with_capacity(blk * n_blks);
        let mut pb_cents = Vec::with_capacity(n_blks);
        for b in 0..n_blks {
            let t = b as f64 * 0.005;
            let c = 12.0 * (TWO_PI * 4.5 * t).sin();
            pb_cents.push(c);
            let bend14 = (8192.0 + (c / 200.0) * 8192.0).round().clamp(0.0, 16383.0) as u16;
            s.pitch_bend(bend14);
            audio.extend(play(&mut s, blk));
        }
        assert!(audio.iter().all(|v| v.is_finite() && v.abs() <= 1.0));
        let mut max_d2 = 0.0_f32;
        for i in 2..audio.len() {
            let d2 = (audio[i] - 2.0 * audio[i - 1] + audio[i - 2]).abs();
            max_d2 = max_d2.max(d2);
        }
        assert!(max_d2 < 0.25, "jaw vibrato must remain crackle-free, max_d2={max_d2:.4}");

        // Measure H2/H1 dB ratio per 5 ms frame on steady middle 0.8 s and verify anti-phase correlation
        let win = 1024usize;
        let mut xs = Vec::new();
        let mut ys = Vec::new();
        for b in 20..180 {
            let start = b * blk;
            if start + win > audio.len() {
                break;
            }
            let f0 = 440.0 * 2.0_f64.powf(pb_cents[b] / 1200.0);
            let mag_at = |freq: f64| -> f64 {
                let w = TWO_PI * freq / FS;
                let c_w = TWO_PI / (win - 1) as f64;
                let (mut re, mut im) = (0.0, 0.0);
                for i in 0..win {
                    let xw = audio[start + i] as f64 * (0.5 - 0.5 * (c_w * i as f64).cos());
                    let (sn, cs) = (w * i as f64).sin_cos();
                    re += xw * cs;
                    im -= xw * sn;
                }
                (re * re + im * im).sqrt()
            };
            let h1 = mag_at(f0);
            let h2 = mag_at(2.0 * f0);
            xs.push(pb_cents[b]);
            ys.push(20.0 * ((h2 + 1e-12) / (h1 + 1e-12)).log10());
        }
        let mx = xs.iter().sum::<f64>() / xs.len() as f64;
        let my = ys.iter().sum::<f64>() / ys.len() as f64;
        let (mut num, mut dx, mut dy) = (0.0, 0.0, 0.0);
        for (&x, &y) in xs.iter().zip(&ys) {
            num += (x - mx) * (y - my);
            dx += (x - mx) * (x - mx);
            dy += (y - my) * (y - my);
        }
        let corr = num / (dx.sqrt() * dy.sqrt() + 1e-12);
        assert!(
            corr < -0.55,
            "AltoSax jaw vibrato should couple H2/H1 in anti-phase with f0 (corr < -0.55), got {corr:+.3}"
        );
    }

    #[test]
    fn chimerax_in_loop_zin_and_curved_lay_are_passive_stable_and_crackle_free() {
        // 1. UNSW chromatic impedance table footprint <= 2.5 KB (zero heap allocs)
        let bytes = core::mem::size_of_val(&TENOR_SAX_UNSW_ZIN) + core::mem::size_of_val(&ALTO_SAX_UNSW_ZIN);
        assert!(bytes <= 2560, "UNSW Zin tables must be <= 2.5 KB, got {bytes} B");

        // 2. InLoopZin<4> is strictly passive (Z(0) == 0, r_inst > 0), Jury-stable across
        //    44.1 / 48 / 96 kHz, and decays cleanly on impulse across every chromatic anchor.
        for &fs in &[44_100.0, 48_000.0, 96_000.0] {
            let fs_os = fs * 2.0;
            for (label, table, zin_mix) in [
                ("TenorSax", &TENOR_SAX_UNSW_ZIN, 0.032),
                ("AltoSax", &ALTO_SAX_UNSW_ZIN, 0.014),
            ] {
                let mut zin = InLoopZin::<4>::default();
                for &m in &table.anchors_midi {
                    let f0 = midi_to_hz(m);
                    zin.reset();
                    zin.set_from_table(table, fs_os, m, f0, zin_mix, 0.42);
                    assert!(
                        zin.is_jury_stable(),
                        "{label} InLoopZin<4> must be Jury-stable at fs={fs} Hz, midi={m}"
                    );
                    let (r_inst, p_hist0) = zin.predict_hist();
                    assert!(r_inst > 0.0 && r_inst.is_finite(), "{label} r_inst={r_inst}");
                    assert_eq!(p_hist0, 0.0);
                    // Impulse energy & decay check
                    let mut y_last = 0.0;
                    for n in 0..8192 {
                        let u = if n == 0 { 1.0 } else { 0.0 };
                        y_last = zin.update(u);
                        assert!(y_last.is_finite());
                    }
                    assert!(
                        y_last.abs() < 1e-4,
                        "{label} InLoopZin<4> impulse tail must decay cleanly, got {y_last}"
                    );
                }
                // Zero DC attenuation check (run 0.8 s so high-Q low-f0 step transient rings out completely)
                zin.reset();
                zin.set_from_table(table, fs_os, table.anchors_midi[4], midi_to_hz(table.anchors_midi[4]), zin_mix, 0.42);
                let mut y_dc = 0.0;
                let n_dc = (0.8 * fs_os) as usize;
                for _ in 0..n_dc {
                    y_dc = zin.update(1.0);
                }
                assert!(
                    y_dc.abs() < 1e-6,
                    "{label} InLoopZin<4> must have zero DC attenuation, got {y_dc}"
                );
            }
        }

        // 3. Combined InLoopZin<4> + 4-site progressive curved-lay Hunt-Crossley reed +
        //    per-sample AltoSaxIowaResonator modal crossfade stays crackle-free (d2 < 0.25)
        //    across rapid octave jumps and pp..ff dynamics on both AltoSax and TenorSax.
        for kind in [ReedKind::AltoSax, ReedKind::TenorSax] {
            let mut s = ReedSynth::new(kind, FS, 2026);
            s.set_control("room", 0.0);
            let lo = (kind.spec().note_min + 4.0) as u8;
            let hi = lo + 19;
            let mut out = Vec::new();
            for (step, &(note, cc11, vel)) in [
                (lo, 45u8, 60u8),
                (hi, 125u8, 120u8),
                (lo + 7, 95u8, 100u8),
                (hi - 5, 118u8, 112u8),
            ]
            .iter()
            .enumerate()
            {
                s.control_change(11, cc11);
                s.note_on(note, vel);
                out.extend(play(&mut s, (0.18 * FS) as usize));
                if step % 2 == 1 {
                    s.note_off(note);
                    out.extend(play(&mut s, (0.06 * FS) as usize));
                }
            }
            assert!(out.iter().all(|v| v.is_finite() && v.abs() <= 1.0));
            let mut max_d2 = 0.0_f32;
            for i in 2..out.len() {
                let d2 = (out[i] - 2.0 * out[i - 1] + out[i - 2]).abs();
                max_d2 = max_d2.max(d2);
            }
            assert!(
                max_d2 < 0.25,
                "{} rapid register/dynamic sweep must be crackle-free, max_d2={max_d2:.4}",
                kind.name()
            );
        }
    }

    #[test]
    fn pre_phonation_breath_is_zero_when_unarmed_and_bounded_when_cc11_armed() {
        for kind in [ReedKind::AltoSax, ReedKind::TenorSax] {
            // (a) Default ReedSynth without cc 11 1 arming must stay bit-identical 0.0 before first note_on
            let mut unarmed = ReedSynth::new(kind, FS, 2026);
            unarmed.set_control("room", 0.0);
            let pre_unarmed = play(&mut unarmed, (0.25 * FS) as usize);
            assert!(
                pre_unarmed.iter().all(|&v| v == 0.0),
                "{} unarmed pre-note must be exact 0.0",
                kind.name()
            );

            // (b) Armed ReedSynth (cc 11 1 -> cc 11 ramp before note_on) emits finite, bounded
            //     (-65..-45 dBFS) bore-colored pre-phonation breath, and stays silent while cc 11 == 1
            let mut armed = ReedSynth::new(kind, FS, 2026);
            armed.set_control("room", 0.0);
            armed.set_control("breath_noise", 0.50);
            armed.control_change(11, 1);
            let floor_seg = play(&mut armed, (0.10 * FS) as usize);
            assert!(
                floor_seg.iter().all(|&v| v == 0.0),
                "{} armed floor (cc11=1) must remain exact 0.0",
                kind.name()
            );

            armed.control_change(11, 96);
            let breath_seg = play(&mut armed, (0.30 * FS) as usize);
            assert!(breath_seg.iter().all(|v| v.is_finite() && v.abs() <= 1.0));
            let rms = (breath_seg.iter().map(|&v| (v as f64) * (v as f64)).sum::<f64>()
                / breath_seg.len() as f64)
                .sqrt();
            let db = 20.0 * (rms + 1e-12).log10();
            assert!(
                (-65.0..=-45.0).contains(&db),
                "{} armed pre-phonation breath should sit in [-65, -45] dBFS, got {db:.2} dBFS",
                kind.name()
            );
        }
    }

    #[test]
    fn tenor_reed_cycle_turbulence_handoff_and_close_mic_focus_work() {
        for &fs in &[44_100.0, 48_000.0, 96_000.0] {
            let mut a = ReedSynth::new(ReedKind::TenorSax, fs, 2026);
            let mut b = ReedSynth::new(ReedKind::TenorSax, fs, 2026);
            for s in [&mut a, &mut b] {
                s.set_control("room", 0.0);
                s.set_control("breath_noise", 0.65);
            }
            // Armed pre-breath into note_on handoff must stay crackle-free and deterministic
            let mut out_a = Vec::new();
            let mut out_b = Vec::new();
            for (s, out) in [(&mut a, &mut out_a), (&mut b, &mut out_b)] {
                s.control_change(11, 1);
                out.extend(play(s, (0.04 * fs) as usize));
                s.control_change(11, 29);
                out.extend(play(s, (0.02 * fs) as usize));
                s.control_change(11, 95);
                s.note_on(60, 118);
                out.extend(play(s, (0.25 * fs) as usize));
            }
            assert_eq!(out_a, out_b, "TenorSax reed-cycle turbulence must be deterministic at fs={fs}");
            assert!(out_a.iter().all(|v| v.is_finite() && v.abs() <= 1.0));
            let max_d2 = out_a.windows(3).map(|w| (w[0] - 2.0 * w[1] + w[2]).abs()).fold(0.0_f32, f32::max);
            assert!(max_d2 < 0.25, "TenorSax breath-to-tone handoff crackled at fs={fs}: max_d2={max_d2:.4}");
            // Post-resonator reed-cycle state must decay away cleanly after release & panic
            a.note_off(60);
            let _ = play(&mut a, (0.85 * fs) as usize);
            assert!(!a.voice.active, "TenorSax must deactivate after full release at fs={fs}");
        }

        // Close-mic spread gating keeps room <= 0.15 mono-focused while room = 0.35 preserves stereo width
        let render_room = |room: f64| -> f64 {
            let mut s = ReedSynth::new(ReedKind::TenorSax, FS, 2026);
            s.set_control("room", room);
            s.note_on(58, 100);
            let n = (0.30 * FS) as usize;
            let (mut l, mut r) = (vec![0.0_f32; n], vec![0.0_f32; n]);
            s.render_stereo(&mut l, &mut r);
            let (mut dot, mut el, mut er) = (0.0, 0.0, 0.0);
            for (&a, &b) in l.iter().zip(&r) {
                let (a, b) = (a as f64, b as f64);
                dot += a * b;
                el += a * a;
                er += b * b;
            }
            dot / (el * er).sqrt().max(1e-18)
        };
        assert!((render_room(0.0) - 1.0).abs() < 1e-6);
        assert!(render_room(0.15) > 0.999, "close-mic TenorSax room=0.15 must stay mono-focused");
        assert!(render_room(0.35) < 0.985, "studio/room TenorSax room=0.35 must preserve stereo decorrelation");
    }
}
