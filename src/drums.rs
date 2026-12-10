//! Clean-room physical modeling Acoustic & Metal Drum Kit (`src/drums.rs`, 48 kHz).
//!
//! Physics:
//!   - Unconditionally stable coupled-form (complex phasor) modal oscillators so
//!     per-sample membrane tension pitch drops and real-time CC4 Hi-Hat choking
//!     never glitch or blow up.
//!   - 16 exact Bessel circular-membrane modes J_m(alpha_mn * r) + 2 cylindrical
//!     shell/air-cavity modes with radial strike-position weighting (CC 1 center -> edge)
//!     and amplitude-dependent nonlinear pitch drop (kick punch, snare snap, tom dive).
//!   - Coupled bottom-head -> nonlinear rectified snare-wire rattle (with snare-bed choke,
//!     6 spiral-wire modes, and optional sympathetic snare buzz from kick & toms),
//!     plus 6-mode Rimshot steel hoop and 6-mode Sidestick wood-on-hoop banks.
//!   - 28-mode inharmonic bronze-plate cymbals (Hi-Hat, Crash 1/2, Ride Bow/Bell,
//!     Splash, China) with nonlinear quadratic/cubic modal energy cascade (hard crash
//!     shimmer bloom), overhead stereo mode decorrelation, and continuous CC 4 Hi-Hat
//!     openness (tight closed -> half-open sizzle chatter -> wide-open + pedal chick).

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::dsp::{Allpass1, Biquad, DcBlocker, Rng, TWO_PI};
use crate::reverb::StageAmbience;
use crate::wear::Wear;

pub const CTRL_STRIDE: usize = 8;
pub const DRUM_MODES: usize = 18; // 16 Bessel membrane + 2 shell/cavity
pub const CYMBAL_MODES: usize = 28; // 28 bronze plate modes

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DrumKitPreset {
    StudioMaple,
    RockBirch,
    MetalPunch,
    JazzBop,
    ExtremeBlast,
}

impl DrumKitPreset {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "rock" | "birch" | "rock_birch" => Self::RockBirch,
            "metal" | "metal_punch" | "metal8" => Self::MetalPunch,
            "jazz" | "bop" | "jazz_bop" => Self::JazzBop,
            "extreme" | "extreme_blast" | "extremeblast" | "blast" | "death" => Self::ExtremeBlast,
            _ => Self::StudioMaple,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BeaterType {
    Felt,
    Wood,
    Plastic,
}

#[derive(Clone, Copy, Debug)]
pub struct DrumKitParams {
    pub preset: DrumKitPreset,
    pub beater: BeaterType,
    /// Snare & tom radial strike position [0.0 center .. 0.92 edge] (CC 1)
    pub strike_pos: f64,
    /// Continuous hi-hat openness [0.0 tight closed .. 1.0 wide open] (CC 4)
    pub hihat_open: f64,
    /// Snare wire tension [0.0 loose buzz .. 1.0 tight crisp]
    pub snare_tension: f64,
    /// Snare wire throw-off mix [0.0 wires off .. 1.0 full]
    pub snare_wires: f64,
    /// Sympathetic snare buzz from kick & toms [0.0 .. 1.0]
    pub sympathetic_buzz: f64,
    /// Shell moon-gel damping [0.0 open ring .. 1.0 heavily damped]
    pub shell_damping: f64,
    /// Room mic ambience send [0.0 .. 0.85] (CC 91)
    pub room_amount: f64,
    /// Master volume
    pub volume: f64,
}

impl DrumKitParams {
    pub fn for_preset(preset: DrumKitPreset) -> Self {
        match preset {
            DrumKitPreset::StudioMaple => Self {
                preset,
                beater: BeaterType::Wood,
                strike_pos: 0.14,
                hihat_open: 0.0,
                snare_tension: 0.62,
                snare_wires: 0.85,
                sympathetic_buzz: 0.28,
                shell_damping: 0.25,
                room_amount: 0.28,
                volume: 1.0,
            },
            DrumKitPreset::RockBirch => Self {
                preset,
                beater: BeaterType::Wood,
                strike_pos: 0.10,
                hihat_open: 0.0,
                snare_tension: 0.70,
                snare_wires: 0.90,
                sympathetic_buzz: 0.22,
                shell_damping: 0.35,
                room_amount: 0.34,
                volume: 1.0,
            },
            DrumKitPreset::MetalPunch => Self {
                preset,
                beater: BeaterType::Plastic,
                strike_pos: 0.08,
                hihat_open: 0.0,
                snare_tension: 0.82,
                snare_wires: 0.95,
                sympathetic_buzz: 0.12,
                shell_damping: 0.48,
                room_amount: 0.26,
                volume: 1.0,
            },
            DrumKitPreset::JazzBop => Self {
                preset,
                beater: BeaterType::Felt,
                strike_pos: 0.26,
                hihat_open: 0.0,
                snare_tension: 0.48,
                snare_wires: 0.78,
                sympathetic_buzz: 0.40,
                shell_damping: 0.10,
                room_amount: 0.38,
                volume: 1.0,
            },
            DrumKitPreset::ExtremeBlast => Self {
                preset,
                beater: BeaterType::Plastic,
                strike_pos: 0.06,
                hihat_open: 0.0,
                snare_tension: 0.84,
                snare_wires: 0.80,
                sympathetic_buzz: 0.08,
                shell_damping: 0.28,
                room_amount: 0.22,
                volume: 1.0,
            },
        }
    }
}

/// Exact Bessel J_m(x) via rapidly converging power series (accurate < 1e-12 for x <= 12).
fn bessel_j(m: u32, x: f64) -> f64 {
    let half = 0.5 * x;
    let mut term = half.powi(m as i32);
    for i in 2..=m {
        term /= i as f64;
    }
    let mut sum = term;
    let neg_q = -0.25 * x * x;
    for k in 1..=24u32 {
        term *= neg_q / ((k * (k + m)) as f64);
        sum += term;
        if term.abs() < 1e-13 {
            break;
        }
    }
    sum
}

/// 16 circular membrane Bessel modes: (m, alpha_mn, ratio = alpha_mn / alpha_01, rel_t60, rel_weight)
const BESSEL_TABLE: [(u8, f64, f64, f64, f64); 16] = [
    (0, 2.404826, 1.0000, 1.00, 1.00), // (0,1)- batter fundamental
    (0, 2.404826, 1.0750, 0.88, 0.78), // (0,1)+ resonant head sympathetic split
    (1, 3.831706, 1.5933, 0.82, 0.72), // (1,1) primary off-center overtone
    (2, 5.135622, 2.1356, 0.70, 0.58), // (2,1) singing overtone
    (0, 5.520078, 2.2954, 0.62, 0.54), // (0,2) center secondary punch
    (3, 6.380162, 2.6531, 0.56, 0.45), // (3,1) rim/edge shimmer
    (1, 7.015587, 2.9173, 0.50, 0.42), // (1,2) mid-ring body
    (4, 7.588342, 3.1555, 0.45, 0.36), // (4,1) edge overtone ring
    (2, 8.417244, 3.5002, 0.40, 0.34), // (2,2) bright upper body
    (0, 8.653728, 3.5985, 0.38, 0.38), // (0,3) center snap harmonic
    (5, 8.771484, 3.6475, 0.36, 0.30), // (5,1) high edge ring
    (3, 9.761023, 4.0589, 0.32, 0.28), // (3,2) upper transient definition
    (6, 9.936110, 4.1317, 0.30, 0.24), // (6,1) metallic edge overtone
    (1, 10.173468, 4.2304, 0.28, 0.24), // (1,3) high radial body
    (4, 11.064709, 4.6010, 0.25, 0.20), // (4,2) high snare/tom crack
    (0, 11.791534, 4.9033, 0.22, 0.26), // (0,4) center attack brightness
];

/// Unconditionally stable 2-state coupled-form (complex phasor) modal oscillator.
#[derive(Clone, Copy)]
pub struct ModalOsc {
    pub u: f64,
    pub v: f64,
    pub cos_w: f64,
    pub sin_w: f64,
    pub r: f64,
    pub base_hz: f64,
    pub base_t60: f64,
    pub base_weight: f64,
    pub gain: f64,
    pub m: u8,
    pub alpha: f64,
    pub pitch_scale: f64, // (alpha_01 / alpha_mn)^0.45
}

impl ModalOsc {
    pub fn new(fs: f64, hz: f64, t60: f64, weight: f64, m: u8, alpha: f64) -> Self {
        let mut osc = Self {
            u: 0.0,
            v: 0.0,
            cos_w: 1.0,
            sin_w: 0.0,
            r: 0.99,
            base_hz: hz,
            base_t60: t60.max(0.004),
            base_weight: weight,
            gain: weight,
            m,
            alpha,
            pitch_scale: (2.404826 / alpha.max(2.404826)).powf(0.45),
        };
        osc.set_freq_t60(fs, hz, t60);
        osc
    }

    #[inline]
    pub fn set_freq_t60(&mut self, fs: f64, hz: f64, t60: f64) {
        let f = hz.clamp(18.0, fs * 0.455);
        let w = TWO_PI * f / fs;
        self.cos_w = w.cos();
        self.sin_w = w.sin();
        self.r = (-6.90775527898 / (t60.max(0.004) * fs)).exp();
    }

    #[inline]
    pub fn set_t60(&mut self, fs: f64, t60: f64) {
        self.r = (-6.90775527898 / (t60.max(0.004) * fs)).exp();
    }

    #[inline]
    pub fn process(&mut self, exc: f64) -> f64 {
        let u_new = self.r * (self.cos_w * self.u - self.sin_w * self.v);
        let v_new = self.r * (self.sin_w * self.u + self.cos_w * self.v) + self.gain * exc;
        self.u = u_new;
        self.v = v_new;
        v_new
    }

    #[inline]
    pub fn energy(&self) -> f64 {
        self.u * self.u + self.v * self.v
    }

    pub fn reset(&mut self) {
        self.u = 0.0;
        self.v = 0.0;
    }
}

#[derive(Clone, Copy)]
struct DrumSpec {
    f0: f64,
    res_split: f64,
    stiff_b: f64,
    t60_base: f64,
    high_mode_damp: f64,
    high_mode_gain: f64,
    cav_hz: f64,
    cav_t60: f64,
    cav_w: f64,
    shell_hz: f64,
    shell_t60: f64,
    shell_w: f64,
    pitch_drop_max: f64,
    pitch_gamma: f64,
    pitch_tau_ms: f64,
    vel_gamma: f64,
    tc_min_ms: f64,
    tc_max_ms: f64,
    click_hz: f64,
    click_q: f64,
    click_gain: f64,
    pan: f64,
    #[allow(dead_code)]
    stereo_width: f64,
    out_gain: f64,
}

pub struct MembraneDrumVoice {
    fs: f64,
    spec: DrumSpec,
    pub active: bool,
    pub modes: [ModalOsc; DRUM_MODES],
    pitch_env: f64,
    pitch_decay: f64,
    pitch_depth: f64,
    pitch_mult: f64,
    exc_phase: f64,
    exc_inc: f64,
    exc_amp: f64,
    click_env: f64,
    click_decay: f64,
    click_bp: Biquad,
    dc: DcBlocker,
    ctrl_count: usize,
    pub pan: f64,
}

impl MembraneDrumVoice {
    fn new(fs: f64, spec: DrumSpec) -> Self {
        let mut modes = [ModalOsc::new(fs, 100.0, 0.2, 0.0, 0, 2.404826); DRUM_MODES];
        for (k, &(m, alpha, base_ratio, t_mult, w)) in BESSEL_TABLE.iter().enumerate() {
            let ratio = if k == 1 { spec.res_split } else { base_ratio };
            let hz = spec.f0 * ratio * (1.0 + spec.stiff_b * ratio * ratio).sqrt();
            let damp_hi = if k >= 2 { spec.high_mode_damp } else { 1.0 };
            let gain_hi = if k >= 2 { spec.high_mode_gain } else { 1.0 };
            let t60 = (spec.t60_base * t_mult * damp_hi).max(0.012);
            modes[k] = ModalOsc::new(fs, hz, t60, w * gain_hi, m, alpha);
        }
        modes[16] = ModalOsc::new(fs, spec.cav_hz, spec.cav_t60, spec.cav_w, 0, 2.404826);
        modes[17] = ModalOsc::new(fs, spec.shell_hz, spec.shell_t60, spec.shell_w, 0, 3.831706);

        Self {
            fs,
            spec,
            active: false,
            modes,
            pitch_env: 0.0,
            pitch_decay: (-1.0 / (spec.pitch_tau_ms * 0.001 * fs)).exp(),
            pitch_depth: 0.0,
            pitch_mult: 1.0,
            exc_phase: 2.0,
            exc_inc: 0.01,
            exc_amp: 0.0,
            click_env: 0.0,
            click_decay: (-1.0 / (0.0009 * fs)).exp(),
            click_bp: Biquad::bandpass_peak(fs, spec.click_hz, spec.click_q),
            dc: DcBlocker::new(fs, 20.0),
            ctrl_count: 0,
            pan: spec.pan,
        }
    }

    fn trigger(
        &mut self,
        vel: f64,
        strike_r: f64,
        damping: f64,
        beater_override: Option<BeaterType>,
        pitch_mult: f64,
        rng: &mut Rng,
    ) {
        let v = vel.clamp(0.05, 1.0);
        self.active = true;
        self.pitch_mult = pitch_mult;
        let r_jit = (strike_r + rng.next_bipolar() * 0.025).clamp(0.0, 0.92);
        let phi = rng.next_unipolar() * TWO_PI;
        // Damping scales gently around the StudioMaple default (0.25 -> 1.0)
        let damp_scale = (1.18 - 0.72 * damping.clamp(0.0, 1.0)).clamp(0.35, 1.35);

        for k in 0..16 {
            let m = self.modes[k].m as u32;
            let alpha = self.modes[k].alpha;
            let jm = bessel_j(m, alpha * r_jit);
            let ang = if m == 0 {
                1.0
            } else {
                (m as f64 * phi).cos().abs().max(0.28)
            };
            let edge_boost = 1.0 + 0.30 * r_jit * (alpha / 2.404826);
            self.modes[k].gain = self.modes[k].base_weight * jm * ang * edge_boost;
            let t_eff = (self.modes[k].base_t60 * damp_scale).max(0.010);
            self.modes[k].set_freq_t60(self.fs, self.modes[k].base_hz * pitch_mult, t_eff);
        }
        // Cavity & shell modes are always excited; velocity-nonlinear shell punch on hard hits
        let shell_nl = 0.45 + 0.85 * v.powf(0.85);
        self.modes[16].gain = self.modes[16].base_weight * shell_nl;
        self.modes[17].gain = self.modes[17].base_weight * (0.75 + 0.40 * r_jit) * shell_nl;
        self.modes[16].set_freq_t60(
            self.fs,
            self.modes[16].base_hz * pitch_mult,
            self.modes[16].base_t60 * damp_scale,
        );
        self.modes[17].set_freq_t60(
            self.fs,
            self.modes[17].base_hz * pitch_mult,
            self.modes[17].base_t60 * damp_scale,
        );

        // Nonlinear tension pitch drop
        self.pitch_depth = self.spec.pitch_drop_max * v.powf(self.spec.pitch_gamma);
        self.pitch_env = 1.0;
        self.ctrl_count = 0;

        // Beater / stick Hertzian contact duration & click spectrum
        let (tc_scale, clk_hz_scale, clk_g_scale) = match beater_override {
            Some(BeaterType::Felt) => (1.35, 0.75, 0.65),
            Some(BeaterType::Wood) => (1.00, 1.00, 1.00),
            Some(BeaterType::Plastic) => (0.72, 1.35, 1.55),
            None => (1.00, 1.00, 1.00),
        };
        let tc_min = self.spec.tc_min_ms * tc_scale;
        let tc_max = self.spec.tc_max_ms * tc_scale;
        let tc_ms = tc_max - (tc_max - tc_min) * v.powf(0.55);
        let n_samp = (tc_ms * 0.001 * self.fs).max(4.0);
        self.exc_phase = 0.0;
        self.exc_inc = 1.0 / n_samp;
        // Area-normalized raised-cosine impulse so velocity dynamic range follows v^vel_gamma cleanly
        self.exc_amp = v.powf(self.spec.vel_gamma) * (5.2 / n_samp);

        let clk_hz = (self.spec.click_hz * clk_hz_scale).clamp(200.0, self.fs * 0.42);
        self.click_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs, clk_hz, self.spec.click_q));
        self.click_env = v.powf(self.spec.vel_gamma + 0.35) * self.spec.click_gain * clk_g_scale;
        let clk_tau = match beater_override {
            Some(BeaterType::Plastic) => 0.0024,
            _ => 0.00085,
        };
        self.click_decay = (-1.0 / (clk_tau * self.fs)).exp();
    }

    #[inline]
    fn process(&mut self, n_white: f64) -> (f64, f64) {
        if !self.active {
            return (0.0, 0.0);
        }

        // Update nonlinear tension pitch sweep every CTRL_STRIDE samples while active
        if self.pitch_env > 1e-4 {
            if self.ctrl_count == 0 {
                let pe = self.pitch_env;
                let pd = self.pitch_depth;
                let pm = self.pitch_mult;
                for k in 0..16 {
                    let f = self.modes[k].base_hz * pm * (1.0 + pd * self.modes[k].pitch_scale * pe);
                    let w = TWO_PI * f.clamp(18.0, self.fs * 0.455) / self.fs;
                    self.modes[k].cos_w = w.cos();
                    self.modes[k].sin_w = w.sin();
                }
            }
            self.ctrl_count = (self.ctrl_count + 1) & (CTRL_STRIDE - 1);
            self.pitch_env *= self.pitch_decay;
        }

        // Raised-cosine impact pulse + stick/beater transient click
        let pulse = if self.exc_phase < 1.0 {
            let s = (std::f64::consts::PI * self.exc_phase).sin();
            self.exc_phase += self.exc_inc;
            self.exc_amp * s * s
        } else {
            0.0
        };
        let click = self.click_bp.process(n_white) * self.click_env;
        self.click_env *= self.click_decay;

        let exc = pulse + click * 0.14;
        let mut sum = 0.0;
        let mut energy = 0.0;
        for k in 0..DRUM_MODES {
            sum += self.modes[k].process(exc);
            energy += self.modes[k].energy();
        }
        let low_drive = 0.55 * self.modes[0].v + 0.45 * self.modes[1].v + 0.30 * self.modes[16].v;

        if energy < 1e-12 && self.exc_phase >= 1.0 && self.click_env < 1e-6 {
            self.active = false;
        }
        let out = self.dc.process((sum * 0.34 + click * 0.25) * self.spec.out_gain);
        (out, low_drive)
    }

    fn reset(&mut self) {
        self.active = false;
        self.pitch_env = 0.0;
        self.exc_phase = 2.0;
        self.click_env = 0.0;
        for m in &mut self.modes {
            m.reset();
        }
    }
}

pub struct SnareVoice {
    fs: f64,
    pub drum: MembraneDrumVoice,
    hoop_modes: [ModalOsc; 6],
    sidestick_modes: [ModalOsc; 8],
    wire_modes: [ModalOsc; 6],
    shell_delay: [f64; 32],
    shell_idx: usize,
    wire_env: f64,
    wire_gate: f64,
    wire_gain: f64,
    wire_hp: Biquad,
    wire_lp: Biquad,
    wire_peak: Biquad,
    wire_ap_r: Allpass1,
    side_click_bp: Biquad,
    hoop_exc_env: f64,
    side_exc_env: f64,
    active_extra: bool,
}

impl SnareVoice {
    fn new(fs: f64, spec: DrumSpec, preset: DrumKitPreset) -> Self {
        let metal_wires = preset == DrumKitPreset::MetalPunch;
        let extreme_wires = preset == DrumKitPreset::ExtremeBlast;
        // Rimshot steel hoop modes
        let hoop_hz = if extreme_wires {
            [735.0, 330.0, 480.0, 1080.0, 1620.0, 2380.0]
        } else if metal_wires {
            [920.0, 445.0, 620.0, 1480.0, 2280.0, 3450.0]
        } else {
            [795.0, 354.2, 464.3, 517.9, 1185.0, 1790.0]
        };
        let hoop_t60 = [0.28, 0.24, 0.22, 0.20, 0.14, 0.10];
        let hoop_w = [1.05, 0.56, 0.54, 0.52, 0.34, 0.24];

        // Sidestick: low shell thud (96/153/200 Hz) + dry wood-on-hoop knock (973/1057/1690/2650/4100 Hz)
        let side_hz = [96.1, 153.1, 200.5, 972.7, 1056.7, 1690.0, 2650.0, 4100.0];
        let side_t60 = if extreme_wires {
            [0.82, 0.76, 0.70, 0.64, 0.58, 0.52, 0.44, 0.36]
        } else if metal_wires {
            [0.48, 0.42, 0.38, 0.32, 0.28, 0.24, 0.18, 0.14]
        } else {
            [2.75, 2.20, 1.85, 0.72, 0.68, 0.52, 0.38, 0.28]
        };
        let side_w = if extreme_wires {
            [0.08, 0.08, 0.08, 0.72, 0.85, 1.05, 1.15, 0.92]
        } else {
            [0.16, 0.14, 0.13, 0.85, 0.82, 0.88, 0.78, 0.64]
        };

        // 6 spiral snare-wire modes
        let wire_hz = if extreme_wires {
            [920.0, 1480.0, 2150.0, 2950.0, 3850.0, 5100.0]
        } else if metal_wires {
            [1450.0, 2350.0, 3480.0, 4950.0, 6850.0, 9400.0]
        } else {
            [880.0, 1450.0, 2250.0, 3350.0, 4850.0, 6800.0]
        };
        let wire_t60 = [0.26, 0.22, 0.18, 0.15, 0.12, 0.09];

        let mut hoop_modes = [ModalOsc::new(fs, 1000.0, 0.1, 0.5, 0, 2.4); 6];
        let mut sidestick_modes = [ModalOsc::new(fs, 1000.0, 0.05, 0.5, 0, 2.4); 8];
        let mut wire_modes = [ModalOsc::new(fs, 3000.0, 0.12, 0.4, 0, 2.4); 6];
        for i in 0..6 {
            hoop_modes[i] = ModalOsc::new(fs, hoop_hz[i], hoop_t60[i], hoop_w[i], 0, 2.4);
            wire_modes[i] = ModalOsc::new(fs, wire_hz[i], wire_t60[i], 0.32 - 0.025 * i as f64, 0, 2.4);
        }
        for i in 0..8 {
            sidestick_modes[i] = ModalOsc::new(fs, side_hz[i], side_t60[i], side_w[i], 0, 2.4);
        }

        let (w_gain, w_hp, w_lp, w_pk_hz, w_pk_db) = if extreme_wires {
            (0.98, 650.0, 5800.0, 2150.0, 3.2)
        } else if metal_wires {
            (1.48, 1100.0, 11_200.0, 3600.0, 4.0)
        } else {
            (1.0, 420.0, 6200.0, 1900.0, 2.2)
        };

        Self {
            fs,
            drum: MembraneDrumVoice::new(fs, spec),
            hoop_modes,
            sidestick_modes,
            wire_modes,
            shell_delay: [0.0; 32],
            shell_idx: 0,
            wire_env: 0.0,
            wire_gate: 1.0,
            wire_gain: w_gain,
            wire_hp: Biquad::highpass(fs, w_hp, 0.707),
            wire_lp: Biquad::lowpass(fs, w_lp, 0.75),
            wire_peak: Biquad::peaking(fs, w_pk_hz, 1.0, w_pk_db),
            wire_ap_r: Allpass1::new(0.58),
            side_click_bp: Biquad::bandpass_peak(fs, 2250.0, 0.9),
            hoop_exc_env: 0.0,
            side_exc_env: 0.0,
            active_extra: false,
        }
    }

    fn trigger_snare(&mut self, vel: f64, p: &DrumKitParams, rng: &mut Rng) {
        self.wire_gate = 1.0;
        self.drum
            .trigger(vel, p.strike_pos, p.shell_damping, None, 1.0, rng);
        self.active_extra = true;
    }

    fn trigger_rimshot(&mut self, vel: f64, p: &DrumKitParams, rng: &mut Rng) {
        self.wire_gate = 1.0;
        self.drum
            .trigger((vel * 1.06).min(1.0), 0.38, p.shell_damping * 0.85, None, 1.005, rng);
        self.hoop_exc_env = vel.powf(self.drum.spec.vel_gamma) * 0.56;
        self.active_extra = true;
    }

    fn trigger_sidestick(&mut self, vel: f64, p: &DrumKitParams, rng: &mut Rng) {
        // Sidestick excites shell & wood-on-hoop with minimal snare wire buzz
        self.wire_gate = 0.02;
        self.drum
            .trigger(vel * 0.04, 0.78, p.shell_damping, None, 1.0, rng);
        self.side_exc_env = vel.powf(1.85) * 0.32;
        self.active_extra = true;
    }

    #[inline]
    fn process(&mut self, n_white: f64, n_wire_r: f64, symp_in: f64, p: &DrumKitParams) -> (f64, f64) {
        if !self.drum.active && !self.active_extra && symp_in.abs() < 1e-5 {
            return (0.0, 0.0);
        }
        let (head_out, bot_raw) = self.drum.process(n_white);

        // ~0.42 ms shell transit delay (20 samples at 48 kHz)
        let delayed_bot = self.shell_delay[(self.shell_idx + 12) & 31];
        self.shell_delay[self.shell_idx] = bot_raw + symp_in * p.sympathetic_buzz * 0.045;
        self.shell_idx = (self.shell_idx + 1) & 31;

        // Coupled linear-to-soft-saturated snare-wire rattle envelope (preserves 24 dB dynamic range)
        let bot_abs = delayed_bot.abs();
        let rel_ms = 145.0 - 75.0 * p.snare_tension.clamp(0.0, 1.0);
        let rel_c = (-1.0 / (rel_ms * 0.001 * self.fs)).exp();
        let atk_c = (-1.0 / (0.0005 * self.fs)).exp();
        if bot_abs > self.wire_env {
            self.wire_env = atk_c * self.wire_env + (1.0 - atk_c) * bot_abs;
        } else {
            self.wire_env = rel_c * self.wire_env + (1.0 - rel_c) * bot_abs;
        }

        let thresh = 0.00004 + 0.00008 * p.snare_tension.clamp(0.0, 1.0);
        let drive = (self.wire_env - thresh).max(0.0);
        let a_wire = (drive * 1.10).tanh() * (1.0 + 0.22 * bot_abs) * self.wire_gate * self.wire_gain;
        let rect_mod = 0.65 + 0.35 * (delayed_bot / (self.wire_env + 1e-4)).max(0.0);

        let w_filt = self
            .wire_peak
            .process(self.wire_lp.process(self.wire_hp.process(n_white)));
        let wire_exc = a_wire * w_filt;
        let mut wire_modes_sum = 0.0;
        let mut extra_e = 0.0;
        for m in &mut self.wire_modes {
            wire_modes_sum += m.process(wire_exc * 0.11);
            extra_e += m.energy();
        }
        let wire_l = (wire_exc * rect_mod * 0.28 + wire_modes_sum * 0.14) * p.snare_wires;
        let wire_r = (self.wire_ap_r.process(wire_exc * rect_mod * 0.24 + a_wire * n_wire_r * 0.08)
            + wire_modes_sum * 0.14)
            * p.snare_wires;

        // Rimshot steel hoop + Sidestick dry wood-on-hoop
        let hoop_in = self.hoop_exc_env * (0.72 + 0.28 * n_white);
        self.hoop_exc_env *= 0.80;
        let side_in = self.side_exc_env * (0.55 + 0.45 * n_white);
        let side_click = self.side_click_bp.process(n_white) * self.side_exc_env * 0.55;
        self.side_exc_env *= 0.82;

        let mut hoop_sum = 0.0;
        for i in 0..6 {
            hoop_sum += self.hoop_modes[i].process(hoop_in);
            extra_e += self.hoop_modes[i].energy();
        }
        let mut side_sum = 0.0;
        for i in 0..8 {
            side_sum += self.sidestick_modes[i].process(side_in);
            extra_e += self.sidestick_modes[i].energy();
        }

        if extra_e < 1e-12
            && self.wire_env < 1e-6
            && self.hoop_exc_env < 1e-6
            && self.side_exc_env < 1e-6
        {
            self.active_extra = false;
        }
        let common = head_out + hoop_sum * 0.64 + (side_sum + side_click) * 0.58;
        (common + wire_l, common + wire_r)
    }

    fn reset(&mut self) {
        self.drum.reset();
        self.active_extra = false;
        self.wire_env = 0.0;
        self.wire_gate = 1.0;
        self.hoop_exc_env = 0.0;
        self.side_exc_env = 0.0;
        self.shell_delay.fill(0.0);
        for i in 0..6 {
            self.hoop_modes[i].reset();
            self.wire_modes[i].reset();
        }
        for i in 0..8 {
            self.sidestick_modes[i].reset();
        }
    }
}

#[derive(Clone, Copy)]
struct CymbalSpec {
    f_min: f64,
    f_max: f64,
    hum_hz: f64,
    hum_weight: f64,
    shimmer_hz: f64,
    shimmer_bw_oct: f64,
    mid_scoop: f64,
    t60_base: f64,
    t60_hf_exp: f64,
    cascade_k2: f64,
    cascade_k3: f64,
    cascade_wash: f64,
    stick_hz: f64,
    low_body_gain: f64,
    pan: f64,
    #[allow(dead_code)]
    stereo_width: f64,
    out_gain: f64,
}

pub struct CymbalVoice {
    fs: f64,
    pub active: bool,
    pub modes: [ModalOsc; CYMBAL_MODES],
    mode_pan_l: [f64; CYMBAL_MODES],
    mode_pan_r: [f64; CYMBAL_MODES],
    cascade_k2: f64,
    cascade_k3: f64,
    cascade_wash: f64,
    low_rms: f64,
    cascade_hp_l: Biquad,
    cascade_hp_r: Biquad,
    diff_ap1_l: Allpass1,
    diff_ap2_l: Allpass1,
    diff_ap1_r: Allpass1,
    diff_ap2_r: Allpass1,
    low_body_lp: Biquad,
    low_body_env: f64,
    low_body_decay: f64,
    low_body_gain: f64,
    stick_env: f64,
    stick_decay: f64,
    stick_bp: Biquad,
    choke_scale: f64,
    bell_t60_scale: f64,
    bell_active: bool,
    bell_t60_ratio: f64,
    bell_corr_pull: f64,
    pub pan: f64,
    #[allow(dead_code)]
    stereo_width: f64,
    out_gain: f64,
    ctrl_count: usize,
}

impl CymbalVoice {
    fn new(fs: f64, spec: CymbalSpec, seed: u64) -> Self {
        let mut rng = Rng::new(seed);
        let mut modes = [ModalOsc::new(fs, 1000.0, spec.t60_base, 0.3, 0, 2.4); CYMBAL_MODES];
        let mut mode_pan_l = [0.7071; CYMBAL_MODES];
        let mut mode_pan_r = [0.7071; CYMBAL_MODES];

        let log_min = spec.f_min.ln();
        let log_max = spec.f_max.ln();
        let w = spec.stereo_width.clamp(0.0, 1.0);

        for k in 0..CYMBAL_MODES {
            let hz = if k == 0 {
                spec.hum_hz
            } else if k == 1 {
                spec.hum_hz * 1.38
            } else {
                let frac = (k - 2) as f64 / (CYMBAL_MODES - 3) as f64;
                let f_nom = (log_min + frac * (log_max - log_min)).exp();
                let det = 1.0 + rng.next_bipolar() * 0.015;
                (f_nom * det).clamp(220.0, fs * 0.44)
            };

            let t60 = (spec.t60_base * (spec.shimmer_hz / hz.max(300.0)).powf(spec.t60_hf_exp))
                .clamp(0.08, 8.5);

            // Spectral envelope: hum mode + bronze mid-scoop + shimmer peak
            let weight = if k == 0 {
                spec.hum_weight
            } else if k == 1 {
                spec.hum_weight * 0.55
            } else {
                let oct_dist = (hz / spec.shimmer_hz).log2() / spec.shimmer_bw_oct.max(0.25);
                let shimmer_bell = (-0.5 * oct_dist * oct_dist).exp();
                // Natural B20 bronze plate scoop around 900-2000 Hz
                let scoop_dist = (hz / 1350.0).log2() / 0.65;
                let scoop = 1.0 - spec.mid_scoop * (-0.5 * scoop_dist * scoop_dist).exp();
                (0.14 + 0.86 * shimmer_bell) * scoop.max(0.15)
            };

            modes[k] = ModalOsc::new(fs, hz, t60, weight, 0, 2.4);

            // Overhead stereo mode decorrelation: alternate L/R and phase across plate modes
            let sign = if k % 2 == 0 { 1.0 } else { -1.0 };
            let local_pan = (spec.pan * (1.0 - 0.55 * w) + sign * w * 0.90).clamp(-1.0, 1.0);
            let ang = (local_pan + 1.0) * 0.25 * std::f64::consts::PI;
            let phase_inv = if w > 0.72 && k % 3 == 1 { -1.0 } else { 1.0 };
            mode_pan_l[k] = ang.cos();
            mode_pan_r[k] = ang.sin() * phase_inv;
        }

        Self {
            fs,
            active: false,
            modes,
            mode_pan_l,
            mode_pan_r,
            cascade_k2: spec.cascade_k2,
            cascade_k3: spec.cascade_k3,
            cascade_wash: spec.cascade_wash,
            low_rms: 0.0,
            cascade_hp_l: Biquad::highpass(fs, 2600.0, 0.707),
            cascade_hp_r: Biquad::highpass(fs, 2750.0, 0.707),
            diff_ap1_l: Allpass1::new(0.62),
            diff_ap2_l: Allpass1::new(-0.48),
            diff_ap1_r: Allpass1::new(-0.57),
            diff_ap2_r: Allpass1::new(0.51),
            low_body_lp: Biquad::lowpass(fs, 220.0, 0.85),
            low_body_env: 0.0,
            low_body_decay: (-1.0 / (0.14 * fs)).exp(),
            low_body_gain: spec.low_body_gain,
            stick_env: 0.0,
            stick_decay: (-1.0 / (0.0012 * fs)).exp(),
            stick_bp: Biquad::bandpass_peak(fs, spec.stick_hz, 1.6),
            choke_scale: 1.0,
            bell_t60_scale: 1.0,
            bell_active: false,
            bell_t60_ratio: 0.54,
            bell_corr_pull: 0.32,
            pan: spec.pan,
            stereo_width: w,
            out_gain: spec.out_gain,
            ctrl_count: 0,
        }
    }

    fn trigger(&mut self, vel: f64, bell_focus: bool, rng: &mut Rng) {
        let v = vel.clamp(0.05, 1.0);
        self.active = true;
        self.choke_scale = 1.0;
        self.bell_t60_scale = 1.0;
        self.bell_active = false;
        for k in 0..CYMBAL_MODES {
            let jitter = 0.85 + 0.30 * rng.next_unipolar();
            let hz = self.modes[k].base_hz;
            let bell_w = if bell_focus {
                // Ride Bell emphasizes 2.7 - 5.8 kHz clangorous bell modes
                if (2500.0..=6200.0).contains(&hz) {
                    2.4
                } else if hz < 1500.0 {
                    0.22
                } else {
                    0.45
                }
            } else {
                1.0
            };
            self.modes[k].gain = self.modes[k].base_weight * jitter * bell_w;
        }
        self.bell_active = bell_focus;
        self.bell_t60_scale = if bell_focus { self.bell_t60_ratio } else { 1.0 };
        for k in 0..CYMBAL_MODES {
            self.modes[k].set_t60(self.fs, self.modes[k].base_t60 * self.bell_t60_scale);
        }
        let amp = v.powf(1.55);
        self.stick_env = amp * if bell_focus { 1.25 } else { 1.0 };
        self.low_body_env = amp * self.low_body_gain;
    }

    fn choke(&mut self) {
        self.choke_scale = 0.04;
    }

    #[inline]
    fn process_stereo(
        &mut self,
        n_l: f64,
        n_r: f64,
        decay_mult: f64,
        freq_mult: f64,
    ) -> (f64, f64, f64) {
        if !self.active {
            return (0.0, 0.0, 0.0);
        }
        let d_eff = (decay_mult * self.choke_scale * self.bell_t60_scale).clamp(0.015, 6.0);
        if self.ctrl_count == 0 {
            for k in 0..CYMBAL_MODES {
                let t60 = (self.modes[k].base_t60 * d_eff).max(0.018);
                if (freq_mult - 1.0).abs() > 1e-4 {
                    self.modes[k].set_freq_t60(self.fs, self.modes[k].base_hz * freq_mult, t60);
                } else {
                    self.modes[k].set_t60(self.fs, t60);
                }
            }
        }
        self.ctrl_count = (self.ctrl_count + 1) & (CTRL_STRIDE - 1);

        let stick = self.stick_bp.process(n_l) * self.stick_env;
        self.stick_env *= self.stick_decay;

        let low_air = self.low_body_lp.process(n_l) * self.low_body_env;
        self.low_body_env *= self.low_body_decay;

        let mut low_sum = 0.0;
        let mut out_l = 0.0;
        let mut out_r = 0.0;
        let mut energy = 0.0;
        for k in 0..8 {
            let y = self.modes[k].process(stick * 0.14);
            low_sum += y;
            out_l += y * self.mode_pan_l[k];
            out_r += y * self.mode_pan_r[k];
            energy += self.modes[k].energy();
        }
        self.low_rms = self.low_rms * 0.992 + low_sum.abs() * 0.008;

        // Nonlinear bronze-plate quadratic/cubic energy cascade into upper shimmer modes (stereo)
        let nl_l = (self.cascade_k2 * low_sum * low_sum
            + self.cascade_k3 * low_sum * low_sum * low_sum
            + self.cascade_wash * self.low_rms * n_l)
            .tanh();
        let nl_r = (self.cascade_k2 * low_sum * low_sum
            - self.cascade_k3 * low_sum * low_sum * low_sum
            + self.cascade_wash * self.low_rms * n_r)
            .tanh();
        let casc_l = self
            .diff_ap2_l
            .process(self.diff_ap1_l.process(self.cascade_hp_l.process(nl_l)));
        let casc_r = self
            .diff_ap2_r
            .process(self.diff_ap1_r.process(self.cascade_hp_r.process(nl_r)));

        for k in 8..CYMBAL_MODES {
            let casc = if k % 2 == 0 { casc_l } else { casc_r };
            let exc = stick * 0.20 + casc * 0.022;
            let y = self.modes[k].process(exc);
            out_l += y * self.mode_pan_l[k];
            out_r += y * self.mode_pan_r[k];
            energy += self.modes[k].energy();
        }

        if energy < 1e-12 && self.stick_env < 1e-6 && self.low_body_env < 1e-6 {
            self.active = false;
        }
        let ang = (self.pan.clamp(-1.0, 1.0) + 1.0) * 0.25 * std::f64::consts::PI;
        let direct_mix = stick * 0.14 + low_air * 0.55;
        let mut l = (out_l * 0.15 + direct_mix * ang.cos() + casc_l * 0.025 * self.stereo_width)
            * self.out_gain;
        let mut r = (out_r * 0.15 + direct_mix * ang.sin() + casc_r * 0.025 * self.stereo_width)
            * self.out_gain;
        if self.bell_active && self.bell_corr_pull.abs() > 1e-4 {
            let mid = 0.5 * (l + r);
            let side = 0.5 * (l - r);
            let side_scale = (1.0 - self.bell_corr_pull).clamp(0.1, 2.2);
            l = mid + side * side_scale;
            r = mid - side * side_scale;
        }
        (l, r, self.low_rms)
    }

    fn reset(&mut self) {
        self.active = false;
        self.low_rms = 0.0;
        self.stick_env = 0.0;
        self.low_body_env = 0.0;
        self.choke_scale = 1.0;
        self.bell_t60_scale = 1.0;
        self.bell_active = false;
        for m in &mut self.modes {
            m.reset();
        }
    }
}

pub struct HiHatVoice {
    fs: f64,
    pub cym: CymbalVoice,
    openness: f64,
    target_openness: f64,
    pedal_mode: bool,
    sizzle_bp: Biquad,
    chatter_phase: f64,
    air_puff_env: f64,
    air_puff_bp: Biquad,
    pedal_thump_env: f64,
    pedal_thump_osc: ModalOsc,
    closed_decay_mult: f64,
    pedal_decay_mult: f64,
}

impl HiHatVoice {
    fn new(fs: f64, preset: DrumKitPreset, seed: u64) -> Self {
        let (spec, closed_decay_mult, pedal_decay_mult) = match preset {
            DrumKitPreset::MetalPunch => (
                CymbalSpec {
                    f_min: 620.0,
                    f_max: 15_500.0,
                    hum_hz: 420.0,
                    hum_weight: 0.25,
                    shimmer_hz: 9800.0,
                    shimmer_bw_oct: 1.30,
                    mid_scoop: 0.28,
                    t60_base: 3.15,
                    t60_hf_exp: 0.08,
                    cascade_k2: 0.014,
                    cascade_k3: 0.012,
                    cascade_wash: 0.58,
                    stick_hz: 12_200.0,
                    low_body_gain: 0.08,
                    pan: -0.32,
                    stereo_width: 0.88,
                    out_gain: 0.36,
                },
                0.21,
                0.36,
            ),
            DrumKitPreset::ExtremeBlast => (
                CymbalSpec {
                    f_min: 520.0,
                    f_max: 14_200.0,
                    hum_hz: 390.0,
                    hum_weight: 0.25,
                    shimmer_hz: 6900.0,
                    shimmer_bw_oct: 1.35,
                    mid_scoop: 0.20,
                    t60_base: 2.95,
                    t60_hf_exp: 0.14,
                    cascade_k2: 0.014,
                    cascade_k3: 0.012,
                    cascade_wash: 0.56,
                    stick_hz: 8600.0,
                    low_body_gain: 0.0, // No 220 Hz air tail -> razor-tight 0.23s closed hi-hat!
                    pan: -0.26,
                    stereo_width: 0.22,
                    out_gain: 0.36,
                },
                0.072, // Razor-tight 0.23s closed hi-hat T60!
                0.48,  // 1.40s pedal chick T60
            ),
            _ => (
                CymbalSpec {
                    f_min: 430.0,
                    f_max: 14_500.0,
                    hum_hz: 340.0,
                    hum_weight: 0.45,
                    shimmer_hz: 6400.0,
                    shimmer_bw_oct: 1.55,
                    mid_scoop: 0.08,
                    t60_base: 2.90,
                    t60_hf_exp: 0.14,
                    cascade_k2: 0.010,
                    cascade_k3: 0.008,
                    cascade_wash: 0.48,
                    stick_hz: 8400.0,
                    low_body_gain: 0.22,
                    pan: -0.36,
                    stereo_width: 0.36,
                    out_gain: 0.34,
                },
                0.21,
                0.36,
            ),
        };
        Self {
            fs,
            cym: CymbalVoice::new(fs, spec, seed),
            openness: 0.0,
            target_openness: 0.0,
            pedal_mode: false,
            sizzle_bp: Biquad::bandpass_peak(fs, 7800.0, 1.1),
            chatter_phase: 0.0,
            air_puff_env: 0.0,
            air_puff_bp: Biquad::bandpass_peak(fs, 480.0, 1.1),
            pedal_thump_env: 0.0,
            pedal_thump_osc: ModalOsc::new(fs, 164.0, 0.28, 0.55, 0, 2.4),
            closed_decay_mult,
            pedal_decay_mult,
        }
    }

    fn trigger_closed(&mut self, vel: f64, cc4_open: f64, rng: &mut Rng) {
        self.pedal_mode = false;
        self.target_openness = cc4_open.min(0.06);
        // Fast choke when striking closed hi-hat
        self.openness = self.target_openness;
        self.cym.trigger(vel, false, rng);
    }

    fn trigger_open(&mut self, vel: f64, cc4_open: f64, rng: &mut Rng) {
        self.pedal_mode = false;
        self.target_openness = if cc4_open > 0.05 { cc4_open } else { 0.85 };
        self.openness = self.target_openness;
        self.cym.trigger(vel, false, rng);
    }

    fn trigger_pedal(&mut self, vel: f64, rng: &mut Rng) {
        self.pedal_mode = true;
        self.target_openness = 0.0;
        self.openness = 0.0;
        self.cym.trigger(vel * 0.52, false, rng);
        self.air_puff_env = vel.powf(1.4) * 0.42;
        self.pedal_thump_env = vel.powf(1.4) * 0.11;
    }

    fn set_pedal(&mut self, open: f64, rng: &mut Rng) {
        let prev = self.target_openness;
        self.target_openness = open.clamp(0.0, 1.0);
        if prev > 0.25 && self.target_openness < 0.08 {
            self.trigger_pedal(0.55, rng);
        }
    }

    #[inline]
    fn process_stereo(&mut self, n_l: f64, n_r: f64) -> (f64, f64) {
        self.openness += 0.015 * (self.target_openness - self.openness);
        let o = self.openness.clamp(0.0, 1.0);
        // Continuous T60 scaling matched to MODO DRUM:
        // o=0.0 (closed) -> ~0.71s, pedal -> ~1.06s, o=0.5 (half) -> 2.68s, o=1.0 (open) -> 2.85s
        let decay_mult = if self.pedal_mode && o < 0.08 {
            self.pedal_decay_mult
        } else {
            self.closed_decay_mult + (1.0 - self.closed_decay_mult) * o.powf(0.16)
        };
        let freq_mult = 1.0 + 0.020 * (1.0 - o);
        let (cym_l, cym_r, low_rms) = self.cym.process_stereo(n_l, n_r, decay_mult, freq_mult);

        // Half-open inter-cymbal sizzle rattle (peaks around o = 0.45)
        let d = (o - 0.45) / 0.18;
        let w_sizz = (-0.5 * d * d).exp();
        self.chatter_phase += TWO_PI * 195.0 / self.fs;
        if self.chatter_phase >= TWO_PI {
            self.chatter_phase -= TWO_PI;
        }
        let sizz = if w_sizz > 0.02 && low_rms > 1e-5 {
            let chatter = 0.4 + 0.6 * self.chatter_phase.sin().abs();
            w_sizz * (4.0 * low_rms).tanh() * self.sizzle_bp.process(n_l * chatter) * 0.14
        } else {
            0.0
        };

        let puff = self.air_puff_bp.process(n_l) * self.air_puff_env * 0.32;
        self.air_puff_env *= 0.9965;
        let thump = self.pedal_thump_osc.process(self.pedal_thump_env);
        self.pedal_thump_env *= 0.68;

        let extra = (sizz + puff + thump * 0.25) * 0.7071;
        (cym_l + extra, cym_r + extra)
    }

    fn reset(&mut self) {
        self.cym.reset();
        self.air_puff_env = 0.0;
        self.pedal_thump_env = 0.0;
        self.pedal_thump_osc.reset();
    }
}

/// Real-time SYMP-ready Modal Drum Kit & Metallic Cymbals MIDI synthesizer.
pub struct DrumKitSynth {
    fs: f64,
    pub params: DrumKitParams,
    kick: MembraneDrumVoice,
    snare: SnareVoice,
    toms: [MembraneDrumVoice; 4], // 0=High, 1=Mid, 2=Floor1, 3=Floor2
    hihat: HiHatVoice,
    ride: CymbalVoice,
    crash1: CymbalVoice,
    crash2: CymbalVoice,
    splash: CymbalVoice,
    china: CymbalVoice,
    ambience: StageAmbience,
    oh_ap_snare: Allpass1,
    oh_ap_toms: Allpass1,
    dc_l: DcBlocker,
    dc_r: DcBlocker,
    rng: Rng,
}

impl DrumKitSynth {
    pub fn new(preset: DrumKitPreset, fs: f64, seed: u64) -> Self {
        let params = DrumKitParams::for_preset(preset);
        let is_metal = preset == DrumKitPreset::MetalPunch;
        let is_extreme = preset == DrumKitPreset::ExtremeBlast;
        let (k_f0, k_drop, s_f0, t_f0) = match preset {
            DrumKitPreset::StudioMaple => (56.6, 0.130, 208.8, [134.3, 113.0, 62.6, 61.7]),
            DrumKitPreset::RockBirch => (54.0, 0.190, 198.0, [142.0, 110.0, 74.0, 64.0]),
            DrumKitPreset::MetalPunch => (41.5, 0.560, 223.0, [143.0, 82.5, 56.3, 56.0]),
            DrumKitPreset::JazzBop => (64.0, 0.115, 224.0, [168.0, 132.0, 94.0, 82.0]),
            DrumKitPreset::ExtremeBlast => (40.7, 1.720, 164.5, [142.5, 97.5, 76.5, 76.2]),
        };

        let kick_spec = if is_extreme {
            DrumSpec {
                f0: k_f0,
                res_split: 1.14,
                stiff_b: 0.0012,
                t60_base: 2.95,
                high_mode_damp: 0.16,
                high_mode_gain: 0.22,
                cav_hz: 68.0,
                cav_t60: 0.42,
                cav_w: 0.72,
                shell_hz: 132.0,
                shell_t60: 0.24,
                shell_w: 0.55,
                pitch_drop_max: k_drop,
                pitch_gamma: 0.26,
                pitch_tau_ms: 28.0,
                vel_gamma: 0.02, // Heavy trigger-compressed ~1.5 dB v40->v125 dynamic window
                tc_min_ms: 0.42,
                tc_max_ms: 1.05,
                click_hz: 1350.0,
                click_q: 0.85,
                click_gain: 6.20,
                pan: 0.0,
                stereo_width: 0.05,
                out_gain: 0.26,
            }
        } else if is_metal {
            DrumSpec {
                f0: k_f0,
                res_split: 1.18,
                stiff_b: 0.0014,
                t60_base: 1.44,
                high_mode_damp: 0.20,
                high_mode_gain: 0.45,
                cav_hz: 78.0,
                cav_t60: 0.36,
                cav_w: 0.78,
                shell_hz: 165.0,
                shell_t60: 0.22,
                shell_w: 0.65,
                pitch_drop_max: k_drop,
                pitch_gamma: 0.42,
                pitch_tau_ms: 26.0,
                vel_gamma: 1.66,
                tc_min_ms: 0.26,
                tc_max_ms: 0.75,
                click_hz: 3600.0,
                click_q: 0.9,
                click_gain: 5.5,
                pan: 0.0,
                stereo_width: 0.05,
                out_gain: 0.44,
            }
        } else {
            DrumSpec {
                f0: k_f0,
                res_split: 1.068,
                stiff_b: 0.0010,
                t60_base: 1.46,
                high_mode_damp: 0.22,
                high_mode_gain: 0.42,
                cav_hz: 91.8,
                cav_t60: 0.58,
                cav_w: 0.92,
                shell_hz: 160.5,
                shell_t60: 0.36,
                shell_w: 0.95,
                pitch_drop_max: k_drop,
                pitch_gamma: 0.16,
                pitch_tau_ms: 28.0,
                vel_gamma: 1.72,
                tc_min_ms: 0.65,
                tc_max_ms: 1.55,
                click_hz: 1200.0,
                click_q: 1.1,
                click_gain: 0.052,
                pan: 0.0,
                stereo_width: 0.05,
                out_gain: 0.42,
            }
        };

        let snare_spec = if is_extreme {
            DrumSpec {
                f0: s_f0,
                res_split: 1.115,
                stiff_b: 0.0016,
                t60_base: 1.16,
                high_mode_damp: 0.24,
                high_mode_gain: 0.24,
                cav_hz: 146.0,
                cav_t60: 0.48,
                cav_w: 0.20,
                shell_hz: 360.0,
                shell_t60: 0.24,
                shell_w: 0.24,
                pitch_drop_max: 0.29, // +3.0 st blast-snare drop
                pitch_gamma: 1.45,
                pitch_tau_ms: 22.0,
                vel_gamma: 0.92, // Blast-compressed 9.7 dB v35->v125 dynamic window
                tc_min_ms: 0.42,
                tc_max_ms: 1.05,
                click_hz: 2150.0,
                click_q: 1.1,
                click_gain: 0.24,
                pan: -0.05,
                stereo_width: 0.24,
                out_gain: 0.46,
            }
        } else {
            DrumSpec {
                f0: s_f0,
                res_split: if is_metal { 1.115 } else { 1.140 },
                stiff_b: 0.0018,
                t60_base: if is_metal { 1.42 } else { 1.18 },
                high_mode_damp: 0.28,
                high_mode_gain: if is_metal { 0.32 } else { 0.24 },
                cav_hz: if is_metal { 172.0 } else { 159.2 },
                cav_t60: 0.46,
                cav_w: 0.48,
                shell_hz: if is_metal { 446.0 } else { 419.5 },
                shell_t60: 0.26,
                shell_w: 0.24,
                pitch_drop_max: 0.02,
                pitch_gamma: 1.20,
                pitch_tau_ms: 14.0,
                vel_gamma: if is_metal { 2.75 } else { 2.18 },
                tc_min_ms: 0.40,
                tc_max_ms: 1.10,
                click_hz: if is_metal { 3400.0 } else { 2400.0 },
                click_q: 1.4,
                click_gain: if is_metal { 0.075 } else { 0.040 },
                pan: -0.06,
                stereo_width: 0.22,
                out_gain: if is_metal { 0.56 } else { 0.48 },
            }
        };

        let tom_spec = |f0: f64,
                        t60: f64,
                        drop: f64,
                        cav_hz: f64,
                        cav_w: f64,
                        shell_hz: f64,
                        shell_w: f64,
                        pan: f64| DrumSpec {
            f0,
            res_split: 1.045,
            stiff_b: 0.0012,
            t60_base: t60,
            high_mode_damp: if is_metal { 0.22 } else { 0.24 },
            high_mode_gain: if is_metal { 0.38 } else { 0.36 },
            cav_hz,
            cav_t60: t60 * 0.34,
            cav_w,
            shell_hz,
            shell_t60: t60 * 0.22,
            shell_w,
            pitch_drop_max: drop,
            pitch_gamma: 0.90,
            pitch_tau_ms: if is_metal { 38.0 } else { 42.0 },
            vel_gamma: 1.75,
            tc_min_ms: if is_metal { 0.38 } else { 0.50 },
            tc_max_ms: if is_metal { 0.95 } else { 1.20 },
            click_hz: if is_metal { 1950.0 } else { 980.0 },
            click_q: 1.1,
            click_gain: if is_metal { 0.16 } else { 0.105 },
            pan,
            stereo_width: 0.18,
            out_gain: 0.40,
        };

        let (crash1_spec, crash2_spec, ride_spec, splash_spec, china_spec) = if is_extreme {
            (
                CymbalSpec {
                    f_min: 520.0, f_max: 14_500.0, hum_hz: 450.0, hum_weight: 0.62,
                    shimmer_hz: 4380.0, shimmer_bw_oct: 1.10, mid_scoop: 0.36,
                    t60_base: 2.68, t60_hf_exp: 0.14, cascade_k2: 0.018, cascade_k3: 0.016,
                    cascade_wash: 0.72, stick_hz: 2950.0, low_body_gain: 0.14,
                    pan: -0.25, stereo_width: 0.94, out_gain: 0.31,
                },
                CymbalSpec {
                    f_min: 580.0, f_max: 15_200.0, hum_hz: 500.0, hum_weight: 0.48,
                    shimmer_hz: 5600.0, shimmer_bw_oct: 1.10, mid_scoop: 0.34,
                    t60_base: 3.42, t60_hf_exp: 0.14, cascade_k2: 0.018, cascade_k3: 0.016,
                    cascade_wash: 0.72, stick_hz: 5400.0, low_body_gain: 0.10,
                    pan: 0.26, stereo_width: 0.56, out_gain: 0.48,
                },
                CymbalSpec {
                    f_min: 480.0, f_max: 10_500.0, hum_hz: 420.0, hum_weight: 0.95,
                    shimmer_hz: 3150.0, shimmer_bw_oct: 1.05, mid_scoop: 0.22,
                    t60_base: 5.75, t60_hf_exp: 0.44, cascade_k2: 0.010, cascade_k3: 0.008,
                    cascade_wash: 0.30, stick_hz: 11_600.0, low_body_gain: 0.14,
                    pan: 0.20, stereo_width: 0.14, out_gain: 0.36,
                },
                CymbalSpec {
                    f_min: 560.0, f_max: 15_000.0, hum_hz: 1080.0, hum_weight: 0.55,
                    shimmer_hz: 5520.0, shimmer_bw_oct: 1.05, mid_scoop: 0.22,
                    t60_base: 2.68, t60_hf_exp: 0.12, cascade_k2: 0.014, cascade_k3: 0.012,
                    cascade_wash: 0.52, stick_hz: 2650.0, low_body_gain: 0.14,
                    pan: -0.18, stereo_width: 0.74, out_gain: 0.78,
                },
                CymbalSpec {
                    f_min: 560.0, f_max: 14_400.0, hum_hz: 490.0, hum_weight: 0.52,
                    shimmer_hz: 5150.0, shimmer_bw_oct: 1.10, mid_scoop: 0.20,
                    t60_base: 2.27, t60_hf_exp: 0.14, cascade_k2: 0.026, cascade_k3: 0.036,
                    cascade_wash: 0.88, stick_hz: 5250.0, low_body_gain: 0.10,
                    pan: 0.34, stereo_width: 0.95, out_gain: 0.31,
                },
            )
        } else if is_metal {
            (
                CymbalSpec {
                    f_min: 580.0, f_max: 14_800.0, hum_hz: 480.0, hum_weight: 0.55,
                    shimmer_hz: 5460.0, shimmer_bw_oct: 1.05, mid_scoop: 0.38,
                    t60_base: 2.85, t60_hf_exp: 0.14, cascade_k2: 0.018, cascade_k3: 0.016,
                    cascade_wash: 0.72, stick_hz: 4400.0, low_body_gain: 0.10,
                    pan: -0.25, stereo_width: 0.99, out_gain: 0.34,
                },
                CymbalSpec {
                    f_min: 600.0, f_max: 15_000.0, hum_hz: 510.0, hum_weight: 0.52,
                    shimmer_hz: 5330.0, shimmer_bw_oct: 1.05, mid_scoop: 0.36,
                    t60_base: 3.22, t60_hf_exp: 0.14, cascade_k2: 0.018, cascade_k3: 0.016,
                    cascade_wash: 0.72, stick_hz: 4900.0, low_body_gain: 0.10,
                    pan: 0.28, stereo_width: 0.99, out_gain: 0.34,
                },
                CymbalSpec {
                    f_min: 680.0, f_max: 15_800.0, hum_hz: 460.0, hum_weight: 0.48,
                    shimmer_hz: 9000.0, shimmer_bw_oct: 1.25, mid_scoop: 0.34,
                    t60_base: 5.40, t60_hf_exp: 0.08, cascade_k2: 0.010, cascade_k3: 0.008,
                    cascade_wash: 0.38, stick_hz: 11_500.0, low_body_gain: 0.12,
                    pan: 0.24, stereo_width: 0.48, out_gain: 0.34,
                },
                CymbalSpec {
                    f_min: 620.0, f_max: 15_000.0, hum_hz: 1120.0, hum_weight: 0.55,
                    shimmer_hz: 5325.0, shimmer_bw_oct: 1.10, mid_scoop: 0.22,
                    t60_base: 2.71, t60_hf_exp: 0.12, cascade_k2: 0.014, cascade_k3: 0.012,
                    cascade_wash: 0.52, stick_hz: 3800.0, low_body_gain: 0.10,
                    pan: -0.18, stereo_width: 0.99, out_gain: 0.34,
                },
                CymbalSpec {
                    f_min: 520.0, f_max: 14_400.0, hum_hz: 460.0, hum_weight: 0.65,
                    shimmer_hz: 4150.0, shimmer_bw_oct: 1.15, mid_scoop: 0.22,
                    t60_base: 3.10, t60_hf_exp: 0.14, cascade_k2: 0.026, cascade_k3: 0.036,
                    cascade_wash: 0.88, stick_hz: 4500.0, low_body_gain: 0.12,
                    pan: 0.36, stereo_width: 0.99, out_gain: 0.34,
                },
            )
        } else {
            (
                CymbalSpec {
                    f_min: 520.0, f_max: 13_500.0, hum_hz: 450.0, hum_weight: 0.95,
                    shimmer_hz: 3845.0, shimmer_bw_oct: 1.05, mid_scoop: 0.42,
                    t60_base: 3.70, t60_hf_exp: 0.20, cascade_k2: 0.016, cascade_k3: 0.014,
                    cascade_wash: 0.65, stick_hz: 3400.0, low_body_gain: 0.16,
                    pan: -0.25, stereo_width: 0.97, out_gain: 0.34,
                },
                CymbalSpec {
                    f_min: 580.0, f_max: 14_500.0, hum_hz: 495.0, hum_weight: 0.62,
                    shimmer_hz: 5250.0, shimmer_bw_oct: 1.15, mid_scoop: 0.36,
                    t60_base: 3.38, t60_hf_exp: 0.14, cascade_k2: 0.016, cascade_k3: 0.015,
                    cascade_wash: 0.68, stick_hz: 5100.0, low_body_gain: 0.14,
                    pan: 0.32, stereo_width: 0.38, out_gain: 0.34,
                },
                CymbalSpec {
                    f_min: 520.0, f_max: 14_800.0, hum_hz: 425.0, hum_weight: 0.92,
                    shimmer_hz: 6600.0, shimmer_bw_oct: 1.25, mid_scoop: 0.35,
                    t60_base: 7.20, t60_hf_exp: 0.10, cascade_k2: 0.008, cascade_k3: 0.006,
                    cascade_wash: 0.32, stick_hz: 8600.0, low_body_gain: 0.24,
                    pan: 0.28, stereo_width: 0.84, out_gain: 0.32,
                },
                CymbalSpec {
                    f_min: 540.0, f_max: 14_200.0, hum_hz: 1045.0, hum_weight: 0.62,
                    shimmer_hz: 5020.0, shimmer_bw_oct: 1.05, mid_scoop: 0.20,
                    t60_base: 2.68, t60_hf_exp: 0.14, cascade_k2: 0.012, cascade_k3: 0.010,
                    cascade_wash: 0.45, stick_hz: 2600.0, low_body_gain: 0.20,
                    pan: -0.18, stereo_width: 0.68, out_gain: 0.34,
                },
                CymbalSpec {
                    f_min: 520.0, f_max: 13_800.0, hum_hz: 445.0, hum_weight: 0.92,
                    shimmer_hz: 3845.0, shimmer_bw_oct: 1.05, mid_scoop: 0.42,
                    t60_base: 3.85, t60_hf_exp: 0.16, cascade_k2: 0.022, cascade_k3: 0.030,
                    cascade_wash: 0.82, stick_hz: 3600.0, low_body_gain: 0.16,
                    pan: 0.38, stereo_width: 0.95, out_gain: 0.34,
                },
            )
        };

        let mut ride = CymbalVoice::new(fs, ride_spec, seed ^ 0x202);
        if is_extreme {
            ride.bell_t60_ratio = 4.75; // Huge 22s Ride Bell ring!
            ride.bell_corr_pull = -0.35; // corr ~ 0.82
        } else if is_metal {
            ride.bell_t60_ratio = 0.92;
            ride.bell_corr_pull = -0.85; // widen metal ride bell to corr ~ 0.07
        } else {
            ride.bell_t60_ratio = 0.54;
            ride.bell_corr_pull = 0.42; // narrow studio ride bell to corr ~ 0.50
        }

        let ext_tom = |f0: f64,
                       t60: f64,
                       drop: f64,
                       cav_hz: f64,
                       cav_w: f64,
                       shell_hz: f64,
                       shell_w: f64,
                       click_hz: f64,
                       click_gain: f64,
                       pan: f64| DrumSpec {
            f0,
            res_split: 1.045,
            stiff_b: 0.0012,
            t60_base: t60,
            high_mode_damp: 0.20,
            high_mode_gain: 0.30,
            cav_hz,
            cav_t60: t60 * 0.32,
            cav_w,
            shell_hz,
            shell_t60: t60 * 0.20,
            shell_w,
            pitch_drop_max: drop,
            pitch_gamma: 0.85,
            pitch_tau_ms: 36.0,
            vel_gamma: 1.40,
            tc_min_ms: 0.32,
            tc_max_ms: 0.85,
            click_hz,
            click_q: 1.1,
            click_gain,
            pan,
            stereo_width: 0.14,
            out_gain: 0.44,
        };

        let toms = if is_extreme {
            [
                MembraneDrumVoice::new(fs, ext_tom(t_f0[0], 1.56, 0.35, 195.0, 0.22, 325.0, 0.16, 1550.0, 11.0, -0.28)),
                MembraneDrumVoice::new(fs, ext_tom(t_f0[1], 2.62, 0.58, 152.0, 0.26, 265.0, 0.20, 2250.0, 26.0, 0.04)),
                MembraneDrumVoice::new(fs, ext_tom(t_f0[2], 3.12, 0.33, 130.0, 0.24, 235.0, 0.16, 2550.0, 34.0, 0.36)),
                MembraneDrumVoice::new(fs, ext_tom(t_f0[3], 2.54, 0.36, 128.0, 0.22, 230.0, 0.16, 3100.0, 44.0, 0.48)),
            ]
        } else if is_metal {
            [
                MembraneDrumVoice::new(fs, tom_spec(t_f0[0], 0.94, 0.215, 220.0, 0.22, 360.0, 0.18, -0.30)),
                MembraneDrumVoice::new(fs, tom_spec(t_f0[1], 1.40, 0.215, 148.0, 0.22, 240.0, 0.18, 0.04)),
                MembraneDrumVoice::new(fs, tom_spec(t_f0[2], 4.10, 0.620, 138.0, 0.42, 260.0, 0.26, 0.40)),
                MembraneDrumVoice::new(fs, tom_spec(t_f0[3], 4.20, 0.700, 136.0, 0.40, 255.0, 0.24, 0.54)),
            ]
        } else {
            [
                MembraneDrumVoice::new(fs, tom_spec(t_f0[0], 2.55, 0.112, 173.4, 0.22, 317.6, 0.18, -0.32)),
                MembraneDrumVoice::new(fs, tom_spec(t_f0[1], 3.72, 0.052, 147.7, 0.20, 253.8, 0.18, 0.06)),
                MembraneDrumVoice::new(fs, tom_spec(t_f0[2], 3.28, 0.240, 154.1, 0.92, 289.7, 0.52, 0.42)),
                MembraneDrumVoice::new(fs, tom_spec(t_f0[3], 3.32, 0.225, 153.6, 0.78, 289.3, 0.46, 0.56)),
            ]
        };

        Self {
            fs,
            params,
            kick: MembraneDrumVoice::new(fs, kick_spec),
            snare: SnareVoice::new(fs, snare_spec, preset),
            toms,
            hihat: HiHatVoice::new(fs, preset, seed ^ 0x101),
            ride,
            crash1: CymbalVoice::new(fs, crash1_spec, seed ^ 0x303),
            crash2: CymbalVoice::new(fs, crash2_spec, seed ^ 0x404),
            splash: CymbalVoice::new(fs, splash_spec, seed ^ 0x505),
            china: CymbalVoice::new(fs, china_spec, seed ^ 0x606),
            ambience: StageAmbience::new(fs),
            oh_ap_snare: Allpass1::new(0.62),
            oh_ap_toms: Allpass1::new(-0.58),
            dc_l: DcBlocker::new(fs, 16.0),
            dc_r: DcBlocker::new(fs, 16.0),
            rng: Rng::new(seed),
        }
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.05, 1.0);
        let p = self.params;
        match note {
            35 => {
                if p.preset == DrumKitPreset::ExtremeBlast {
                    self.kick.trigger(vel, 0.05, p.shell_damping, Some(BeaterType::Plastic), 1.03, &mut self.rng);
                } else {
                    self.kick.trigger(vel, 0.06, p.shell_damping, Some(BeaterType::Felt), 0.96, &mut self.rng);
                }
            }
            36 => self.kick.trigger(vel, 0.04, p.shell_damping, Some(p.beater), 1.0, &mut self.rng),
            37 => self.snare.trigger_sidestick(vel, &p, &mut self.rng),
            38 | 62 => self.snare.trigger_snare(vel, &p, &mut self.rng),
            40 | 64 => self.snare.trigger_rimshot(vel, &p, &mut self.rng),
            41 => {
                let b = if p.preset == DrumKitPreset::ExtremeBlast { Some(BeaterType::Plastic) } else { None };
                self.toms[3].trigger(vel, p.strike_pos, p.shell_damping, b, 1.00, &mut self.rng);
            }
            43 => {
                let b = if p.preset == DrumKitPreset::ExtremeBlast { Some(BeaterType::Plastic) } else { None };
                self.toms[2].trigger(vel, p.strike_pos, p.shell_damping, b, 1.00, &mut self.rng);
            }
            45 => {
                let (pm, b) = if p.preset == DrumKitPreset::ExtremeBlast {
                    (0.867, Some(BeaterType::Plastic))
                } else {
                    (0.94, None)
                };
                self.toms[1].trigger(vel, p.strike_pos, p.shell_damping, b, pm, &mut self.rng);
            }
            47 => {
                let b = if p.preset == DrumKitPreset::ExtremeBlast { Some(BeaterType::Plastic) } else { None };
                self.toms[1].trigger(vel, p.strike_pos, p.shell_damping, b, 1.00, &mut self.rng);
            }
            48 => {
                let b = if p.preset == DrumKitPreset::ExtremeBlast { Some(BeaterType::Plastic) } else { None };
                self.toms[0].trigger(vel, p.strike_pos, p.shell_damping, b, 0.94, &mut self.rng);
            }
            50 => {
                let b = if p.preset == DrumKitPreset::ExtremeBlast { Some(BeaterType::Plastic) } else { None };
                self.toms[0].trigger(vel, p.strike_pos, p.shell_damping, b, 1.00, &mut self.rng);
            }
            42 => self.hihat.trigger_closed(vel, p.hihat_open, &mut self.rng),
            44 => self.hihat.trigger_pedal(vel, &mut self.rng),
            46 => self.hihat.trigger_open(vel, p.hihat_open, &mut self.rng),
            49 => self.crash1.trigger(vel, false, &mut self.rng),
            57 => self.crash2.trigger(vel, false, &mut self.rng),
            51 | 59 => self.ride.trigger(vel, false, &mut self.rng),
            53 => self.ride.trigger(vel, true, &mut self.rng),
            52 => self.china.trigger(vel, false, &mut self.rng),
            55 => self.splash.trigger(vel, false, &mut self.rng),
            58 => {
                self.crash1.choke();
                self.crash2.choke();
                self.china.choke();
            }
            _ => {}
        }
    }

    pub fn note_off(&mut self, _note: u8) {
        // Acoustic drums ring out naturally; use CC4 or MIDI 58 to choke cymbals
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let v = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            1 => self.params.strike_pos = v * 0.92,
            4 => {
                self.params.hihat_open = v;
                self.hihat.set_pedal(v, &mut self.rng);
            }
            7 | 11 => self.params.volume = 0.1 + 1.15 * v,
            71 => self.params.shell_damping = v,
            72 => self.params.snare_tension = v,
            91 => self.params.room_amount = v * 0.85,
            120 | 123 => self.panic(),
            _ => {}
        }
    }

    pub fn panic(&mut self) {
        self.kick.reset();
        self.snare.reset();
        for t in &mut self.toms {
            t.reset();
        }
        self.hihat.reset();
        self.ride.reset();
        self.crash1.reset();
        self.crash2.reset();
        self.splash.reset();
        self.china.reset();
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let len = out_l.len().min(out_r.len());
        let p = self.params;
        self.ambience.amount = p.room_amount;
        self.ambience.room_size = 0.72;
        self.ambience.damping = 0.45;
        self.ambience.mic_spread = 0.85;
        self.ambience.update();

        let mix_pan = |sig: f64, pan: f64, l: &mut f64, r: &mut f64| {
            let ang = (pan.clamp(-1.0, 1.0) + 1.0) * 0.25 * std::f64::consts::PI;
            *l += sig * ang.cos();
            *r += sig * ang.sin();
        };

        let _ = self.fs;
        for i in 0..len {
            let n_l = self.rng.next_bipolar();
            let n_r = self.rng.next_bipolar();
            let (k_out, k_low) = self.kick.process(n_l);
            let (t0_out, t0_low) = self.toms[0].process(n_l);
            let (t1_out, t1_low) = self.toms[1].process(n_l);
            let (t2_out, t2_low) = self.toms[2].process(n_l);
            let (t3_out, t3_low) = self.toms[3].process(n_l);

            let symp = k_low * 0.55 + t0_low * 0.4 + t1_low * 0.4 + t2_low * 0.35 + t3_low * 0.35;
            let (s_l, s_r) = self.snare.process(n_l, n_r, symp, &p);

            let (hh_l, hh_r) = self.hihat.process_stereo(n_l, n_r);
            let (rd_l, rd_r, _) = self.ride.process_stereo(n_l, n_r, 1.0, 1.0);
            let (c1_l, c1_r, _) = self.crash1.process_stereo(n_l, n_r, 1.0, 1.0);
            let (c2_l, c2_r, _) = self.crash2.process_stereo(n_l, n_r, 1.0, 1.0);
            let (sp_l, sp_r, _) = self.splash.process_stereo(n_l, n_r, 1.0, 1.0);
            let (ch_l, ch_r, _) = self.china.process_stereo(n_l, n_r, 1.0, 1.0);

            let mut l = 0.0;
            let mut r = 0.0;
            mix_pan(k_out, self.kick.pan, &mut l, &mut r);
            // Snare L/R with subtle overhead stereo decorrelation (corr ~ 0.89)
            let s_ang = (self.snare.drum.pan + 1.0) * 0.25 * std::f64::consts::PI;
            let s_oh = self.oh_ap_snare.process(0.5 * (s_l + s_r)) * 0.22;
            l += s_l * s_ang.cos() + s_oh;
            r += s_r * s_ang.sin() - s_oh;
            mix_pan(t0_out, self.toms[0].pan, &mut l, &mut r);
            mix_pan(t1_out, self.toms[1].pan, &mut l, &mut r);
            mix_pan(t2_out, self.toms[2].pan, &mut l, &mut r);
            mix_pan(t3_out, self.toms[3].pan, &mut l, &mut r);
            let tom_oh = self.oh_ap_toms.process(t0_out + t1_out * 0.5 + t2_out + t3_out) * 0.16;
            l += tom_oh;
            r -= tom_oh;

            l += hh_l + rd_l + c1_l + c2_l + sp_l + ch_l;
            r += hh_r + rd_r + c1_r + c2_r + sp_r + ch_r;

            let (al, ar) = self.ambience.process_stereo(l * p.volume, r * p.volume);
            let fl = self.dc_l.process(al);
            let fr = self.dc_r.process(ar);
            out_l[i] = soft_limit(fl as f32);
            out_r[i] = soft_limit(fr as f32);
        }
    }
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

pub static CONTROLS: &[ControlSpec] = &[];

impl PmsInstrument for DrumKitSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        DrumKitSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        DrumKitSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        DrumKitSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        let _ = value_14bit;
    }
    fn controls(&self) -> &'static [ControlSpec] {
        CONTROLS
    }
    fn set_control(&mut self, _id: &str, _norm: f64) -> bool {
        false
    }
    fn get_control(&self, _id: &str) -> Option<f64> {
        None
    }
    fn set_wear(&mut self, _wear: Wear) {}
    fn wear(&self) -> Wear {
        Wear::default()
    }
    fn set_tuning_hz(&mut self, a4: f64) {
        let _ = a4;
    }
    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        let _ = cents;
    }
    fn panic(&mut self) {
        DrumKitSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}
