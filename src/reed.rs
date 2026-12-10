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

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::bowed_string::MicroTuningPreset;
use crate::dsp::{
    midi_to_hz, Allpass1, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, TWO_PI,
};
use crate::reverb::StageAmbience;
use crate::wear::Wear;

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
                cone_ap_a: -0.52, dc_loop_hz: 15.0, rad_hp_hz: 155.0, pad_click_hz: 380.0,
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
        }
    }
}

pub struct ReedVoice {
    kind: ReedKind,
    fs_os: f64,

    // Dynamic inward-striking reed oscillator state (h = 1 rest, h <= 0 beaten shut)
    reed_h: f64,
    reed_v: f64,
    reed_a: f64,
    dp_prev: f64,

    // Bore waveguide & in-loop acoustic filters
    bore_delay: DelayLine,
    visco_lp: OnePole,
    bell_lp: OnePole,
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
    env: f64,
    attack_rate: f64,
    release_rate: f64,
    click_env: f64,
    portamento_coeff: f64,
    vib_phase: f64,
    vib_wander: f64,
    fl_phase: f64,
    gr_phase: f64,
    expr_smooth: f64,
    comp_env: f64,
    energy: f64,
    wet_tail_env: f64,
}

impl ReedVoice {
    pub fn new(kind: ReedKind, fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let spec = kind.spec();
        let max_bore = 4096usize; // headroom down to Contrabassoon Bb0 (29.14 Hz)

        let mut visco_lp = OnePole::new();
        visco_lp.set_cutoff(fs_os, spec.visco_fc);
        let mut bell_lp = OnePole::new();
        bell_lp.set_cutoff(fs_os, spec.bell_fc);
        let mut asym_lp = OnePole::new();
        asym_lp.set_cutoff(fs_os, 2800.0);
        let mut fl_jit_lp = OnePole::new();
        fl_jit_lp.set_cutoff(fs_os, 4.0);
        let mut gr_jit_lp = OnePole::new();
        gr_jit_lp.set_cutoff(fs_os, 6.0);
        let mut expr_lp = OnePole::new();
        expr_lp.set_cutoff(fs_os, 3800.0);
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
            bore_delay: DelayLine::new(max_bore),
            visco_lp,
            bell_lp,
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
            breath_bp: Biquad::bandpass_peak(fs_os, 2400.0, 0.80),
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
            env: 0.0,
            attack_rate: 1.0 / (0.025 * fs_os),
            release_rate: 1.0 / (0.068 * fs_os),
            click_env: 0.0,
            portamento_coeff: 1.0 - (-1.0 / (0.010 * fs_os)).exp(),
            vib_phase: 0.0,
            vib_wander: 0.5,
            fl_phase: 0.0,
            gr_phase: 0.0,
            expr_smooth: 0.72,
            comp_env: 0.0,
            energy: 0.0,
            wet_tail_env: 0.0,
        }
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &ReedParams) {
        let spec = self.kind.spec();
        if !self.active {
            self.bore_delay.clear();
            self.visco_lp.reset();
            self.bell_lp.reset();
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
                self.env = 0.02;
            } else {
                self.reed_h = 0.75;
                self.reed_v = -8.0;
                self.reed_a = 0.0;
                self.dp_prev = 0.25;
                self.env = 0.05;
            }
            self.expr_smooth = p.expression.clamp(0.0, 1.0);
            self.note = note;
            self.energy = 0.0;
        }
        self.active = true;
        self.releasing = false;
        self.wet_tail_env = 1.0;
        self.target_note = note;
        self.velocity = velocity.clamp(0.05, 1.0);
        self.click_env = p.key_click.clamp(0.0, 1.0) * (0.5 + 0.5 * self.velocity);

        let stacc = p.staccato.clamp(0.0, 1.0);
        let vel_t = (1.0 - self.velocity).clamp(0.0, 1.0);
        let atk_s = if spec.bore == BoreType::Cylindrical {
            (0.095 + 0.285 * vel_t * vel_t) * (1.0 - 0.55 * stacc)
        } else {
            (0.018 + 0.080 * vel_t * vel_t) * (1.0 - 0.35 * stacc)
        };
        self.attack_rate = 1.0 / (atk_s.max(0.006) * self.fs_os);
        let rel_s = 0.068 - 0.030 * stacc;
        self.release_rate = 1.0 / (rel_s.max(0.022) * self.fs_os);
        self.portamento_coeff =
            1.0 - (-1.0 / ((p.portamento_ms.max(2.0) * 0.001) * self.fs_os)).exp();
    }

    pub fn glide_to(&mut self, note: f64, p: &ReedParams) {
        if self.active && !self.releasing {
            self.target_note = note;
            self.click_env = p.key_click.clamp(0.0, 1.0) * 0.85;
            self.portamento_coeff =
                1.0 - (-1.0 / ((p.portamento_ms.max(2.0) * 0.001) * self.fs_os)).exp();
        }
    }

    pub fn note_off(&mut self) {
        if self.active {
            self.releasing = true;
        }
    }

    #[inline]
    pub fn process_stereo(&mut self, p: &ReedParams) -> (f32, f32) {
        if !self.active && self.energy < 1e-6 && self.wet_tail_env < 1e-5 {
            return (0.0, 0.0);
        }
        let mut mono = if self.active || self.energy >= 1e-6 {
            let s0 = self.tick_os(p);
            let s1 = self.tick_os(p);
            self.decimator.decimate(s0, s1) * p.volume
        } else {
            0.0
        };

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

        self.ambience.amount = p.ambience;
        self.ambience.room_size = p.room_size;
        self.ambience.mic_spread = 1.02;
        self.ambience.source_distance = 0.35;
        self.ambience.update();
        let (al, ar) = self.ambience.process_stereo(mono, mono);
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
            self.env = (self.env - self.release_rate * (0.35 + 0.65 * self.env)).max(0.0);
        } else {
            self.env = (self.env + self.attack_rate).min(1.0);
        }
        self.click_env *= 0.9986;
        self.expr_smooth += 0.002 * (p.expression.clamp(0.0, 1.0) - self.expr_smooth);
        let e = self.expr_smooth;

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
        let f_fl = f_fl_base * (1.0 + 0.09 * fl_jit);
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
        let cents = p.micro_tuning_cents[pc]
            + p.vibrato_depth * self.env * vib_sin
            + fl_amt * 4.5 * fl_centered
            + gr_amt * 5.0 * gr_sig;
        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.9, 1.1);
        let f0 = (midi_to_hz(self.note + p.pitch_bend + cents / 100.0) * tune_ratio)
            .clamp(24.0, 2600.0);

        // 3. Bore reflection (Cylindrical half-period inverting vs Conical full-period + tracking HP)
        let emb = p.embouchure.clamp(0.0, 1.0);
        let f_r_eff = spec.reed_f_hz * (0.85 + 0.30 * emb);
        let ob = p.overblow.clamp(0.0, 1.0);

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
            self.asym_lp.set_cutoff(self.fs_os, 3800.0 + 2800.0 * r_cl);
            let (lp_base, lp_span, f2_ed, f3_ed) = match self.kind {
                ReedKind::EbClarinet => (135.0, 11200.0, 9.0, 16.0),
                ReedKind::BassClarinet => (3000.0, 1800.0, 5.5, 8.5),
                _ => (115.0, 9200.0, 9.0, 16.0),
            };
            let expr_fc = (lp_base + lp_span * e.powf(3.2))
                * (1.0 + 2.2 * r_cl)
                * if self.kind == ReedKind::BassClarinet {
                    1.0 - 0.14 * p.sub_tone.clamp(0.0, 1.0)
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
            let bell_fc_eff = spec.bell_fc * (0.88 + 0.16 * e);
            self.bell_lp.set_cutoff(self.fs_os, bell_fc_eff);
            let (lp_base, lp_span, lp_pow, f2_slope, f3_slope) = match self.kind {
                ReedKind::SopranoSax => (420.0, 36000.0, 2.8, 9.5, 18.0),
                ReedKind::AltoSax => (320.0, 34000.0, 2.9, 10.5, 19.5),
                ReedKind::TenorSax => (360.0, 30000.0, 2.7, 7.0, 13.0),
                ReedKind::BaritoneSax => (340.0, 26000.0, 2.6, 5.0, 8.5),
                _ => (360.0, 30000.0, 2.7, 7.0, 13.0),
            };
            let sub_ex = (p.sub_tone.clamp(0.0, 1.0) - 0.30).max(0.0);
            let sub_warm = 1.0 - 0.78 * sub_ex;
            let expr_fc = ((lp_base + lp_span * e.powf(lp_pow)) * sub_warm).max(250.0);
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
            self.bell_lp.set_cutoff(self.fs_os, spec.bell_fc * (bell_b + bell_s * e));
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
        self.eq_update_ctr = self.eq_update_ctr.wrapping_add(1);

        let (p_bell_in, p_bell, p_minus) = match spec.bore {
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
                let d_reed = (r_ratio / spec.reed_q)
                    .atan2((1.0 - r_ratio * r_ratio).max(0.05))
                    / w0.max(1e-6);
                let d_filt = (self.visco_lp.phase_delay(self.fs_os, f0)
                    + self.bell_lp.phase_delay(self.fs_os, f0)
                    + 0.18 * d_dc
                    + (0.23 + 1.26 * r_ratio.min(0.265)) * d_reed
                    + 1.45 * (0.756 - e) * (self.fs_os / 96000.0))
                .max(0.0);
                let d_bore = (self.fs_os / (2.0 * f0) - d_filt).clamp(6.0, 4080.0);
                let p_bell_in = self.bore_delay.read_cubic(d_bore);
                let p_bell = self.bell_lp.process(p_bell_in);
                let p_visco = self.visco_lp.process(p_bell);
                let mut p_minus = self.dc_loop.process(-p_visco) * spec.g_ref;
                if ob > 1e-4 {
                    let v_tap = self
                        .vent_hp
                        .process(self.bore_delay.read_cubic((d_bore / 3.0).max(4.0)));
                    p_minus -= ob * 0.24 * v_tap;
                }
                (p_bell_in, p_bell, p_minus)
            }
            BoreType::Conical => {
                // Pitch-tracking 2nd-order Butterworth HP eliminates subsonic Barkhausen motorboating!
                let hp_fc = (f0 * 0.30 * (1.0 + ob)).clamp(8.0, self.fs_os * 0.25);
                self.cone_hp
                    .set_coeffs_from(Biquad::highpass(self.fs_os, hp_fc, 0.7071));

                let w_hp = match spec.reed {
                    ReedType::DoubleReed => {
                        let (base, es) = match self.kind {
                            ReedKind::Oboe => (0.190, 0.141),
                            ReedKind::EnglishHorn => (0.167, 0.163),
                            ReedKind::Bassoon => (0.130, 0.175),
                            ReedKind::Contrabassoon => (0.184, 0.325),
                            _ => (0.17, 0.16),
                        };
                        base - es * (0.75 - e)
                    }
                    ReedType::SingleReed => {
                        let base = match self.kind {
                            ReedKind::SopranoSax => 0.556,
                            ReedKind::AltoSax => 0.490,
                            ReedKind::TenorSax => 0.468,
                            ReedKind::BaritoneSax => 0.454,
                            _ => 0.490,
                        };
                        base - 0.275 * (0.75 - e)
                    }
                };
                let f_ref = if ob > 0.5 { f0 * (1.0 + ob) } else { f0 };
                let d_reed_cone = {
                    let w0 = TWO_PI * f_ref / self.fs_os;
                    let rr = f_ref / f_r_eff;
                    let coeff = match self.kind {
                        ReedKind::Oboe => 0.159,
                        ReedKind::EnglishHorn => 0.140,
                        ReedKind::Bassoon => -0.015,
                        ReedKind::Contrabassoon => 0.428,
                        _ if spec.reed == ReedType::SingleReed => 0.11,
                        _ => 0.0,
                    };
                    coeff * (rr / spec.reed_q).atan2((1.0 - rr * rr).max(0.05)) / w0.max(1e-6)
                };
                let d_filt = self.visco_lp.phase_delay(self.fs_os, f_ref)
                    + self.bell_lp.phase_delay(self.fs_os, f_ref)
                    + self.cone_ap.phase_delay(self.fs_os, f_ref)
                    + w_hp * self.cone_hp.phase_delay(self.fs_os, f_ref)
                    + d_reed_cone;
                let d_bore = (self.fs_os / f0 - d_filt).clamp(8.0, 4080.0);

                let p_bell_in = self.bore_delay.read_cubic(d_bore);
                // Conical octave vent: ADD half-period tap (comb null at f0, unity at 2*f0)
                let p_vented = if ob > 1e-4 {
                    let v_tap = self.bore_delay.read_cubic((d_bore * 0.5).max(4.0));
                    (1.0 - 0.46 * ob) * p_bell_in + 0.46 * ob * v_tap
                } else {
                    p_bell_in
                };
                let p_bell = self.bell_lp.process(p_vented);
                let p_visco = self.visco_lp.process(p_bell);
                let p_shaped = self.cone_ap.process(p_visco);
                let p_minus = self.cone_hp.process(p_shaped) * spec.g_ref;
                (p_bell_in, p_bell, p_minus)
            }
        };

        // 4. 2-Pass Tustin Inward-Striking Cane Reed + Exact Citardauq ZDF Bernoulli Solver
        let p_m = if spec.bore == BoreType::Cylindrical {
            spec.p_close
                * (0.48 + 0.50 * e.powf(0.85))
                * (0.86 + 0.14 * self.velocity)
                * self.env
                * fl_mod
                * gr_mod
        } else if spec.reed == ReedType::SingleReed {
            spec.p_close
                * (0.68 + 0.29 * e.powf(0.88))
                * (0.90 + 0.10 * self.velocity)
                * self.env
                * fl_mod
                * gr_mod
        } else {
            let (pb, ps, pp, vb) = match self.kind {
                ReedKind::Oboe => (0.720, 0.200, 0.680, 0.904),
                ReedKind::EnglishHorn => (0.720, 0.188, 0.810, 0.912),
                ReedKind::Bassoon => (0.728, 0.200, 0.600, 0.922),
                ReedKind::Contrabassoon => (0.732, 0.212, 0.858, 0.920),
                _ => (0.72, 0.20, 0.80, 0.92),
            };
            spec.p_close
                * (pb + ps * e.powf(pp))
                * (vb + (1.0 - vb) * self.velocity)
                * self.env
                * fl_mod
                * gr_mod
        };
        let sub_tone = if spec.reed == ReedType::SingleReed {
            p.sub_tone.clamp(0.0, 1.0)
        } else {
            0.0
        };
        let breath_n = self.breath_bp.process(n_raw);
        let pre_noise = breath_n * 0.055 * sub_tone * (1.0 - 0.6 * e) * p_m.max(0.0).sqrt();

        let w_r = TWO_PI * f_r_eff;
        let w_r2 = w_r * w_r;
        let alpha = 0.5 * w_r / spec.reed_q;
        let k_wall = if spec.reed == ReedType::DoubleReed { 55.0 } else { 26.0 };
        let s_r = 0.007 / w_r;
        let h_leak = sub_tone * 0.045 * (1.0 - e) * (1.0 - e);

        let v_hist = self.reed_v + half_dt * self.reed_a;
        let h_pred = self.reed_h + half_dt * (self.reed_v + v_hist);

        let mut dp = self.dp_prev;
        let mut h_est = self.reed_h;
        let mut a_new = self.reed_a;
        let mut v_new = self.reed_v;
        let mut h_new = self.reed_h;
        let mut u_bern = 0.0;
        let mut u_reed = 0.0;

        for _ in 0..2 {
            let k_eff = if h_est < 0.0 { 1.0 + k_wall } else { 1.0 };
            let denom = 1.0 + alpha * dt + q_dt2 * w_r2 * k_eff;
            a_new = (w_r2 * (1.0 - dp / spec.p_close - k_eff * h_pred) - 2.0 * alpha * v_hist)
                / denom;
            v_new = v_hist + half_dt * a_new;
            h_new = h_pred + q_dt2 * a_new;
            h_est = h_new;

            let h_smooth = 0.5 * (h_new + (h_new * h_new + spec.lay_eps * spec.lay_eps).sqrt());
            let h_eff = if (spec.slit_gamma - 1.0).abs() < 1e-4 {
                h_smooth + h_leak
            } else {
                h_smooth.powf(spec.slit_gamma) + h_leak
            };
            let g = (spec.zeta * h_eff).max(0.0);
            let g2 = g * g;
            u_reed = -s_r * v_new;
            let p_eq = p_m - 2.0 * p_minus - u_reed + pre_noise;
            let p_abs = p_eq.abs();
            // Cancellation-free Citardauq ZDF Bernoulli + staple vortex loss R_v
            let disc = (g2 * g2 + 4.0 * g2 * (1.0 + g2 * spec.r_vortex) * p_abs).sqrt();
            u_bern = p_eq.signum() * (2.0 * g2 * p_abs) / (g2 + disc + 1e-18);
            dp = p_eq - u_bern;
        }

        self.reed_a = a_new.clamp(-1e8, 1e8);
        self.reed_v = v_new.clamp(-2e4, 2e4);
        self.reed_h = h_new.clamp(-0.6, 2.0);
        self.dp_prev = dp.clamp(-6.0, 6.0);

        let gr_inj = if spec.reed == ReedType::DoubleReed { 0.014 } else { 0.030 };
        let p_plus_raw = p_minus + u_bern + u_reed + gr_inj * gr_amt * gr_sig * self.env;
        let p_plus = 4.0 * (p_plus_raw / 4.0).tanh();
        self.bore_delay.write(p_plus);

        let p_mp = p_plus + p_minus;

        // 5. Radiation + 3-register Clarinet even-harmonic emergence + formant bank
        let mut rad_in = match spec.bore {
            BoreType::Cylindrical => p_bell_in - p_bell + 0.22 * p_mp,
            BoreType::Conical => {
                let mp_mix = match self.kind {
                    ReedKind::Oboe => 0.0019,
                    ReedKind::EnglishHorn => 0.0014,
                    ReedKind::Bassoon => 0.0035,
                    ReedKind::Contrabassoon => 0.0040,
                    _ => 0.06,
                };
                (p_bell_in - p_bell) * 1.45 + mp_mix * p_mp
            }
        };
        if spec.bore == BoreType::Cylindrical && spec.break_note > 0.0 {
            let beta_fb = 0.008 - 0.020 * r_low + 0.55 * r_th_bump + 0.26 * r_cl + 1.15 * r_alt;
            let beta_hi = 0.36 * (1.0 - 0.80 * r_cl);
            let asym_raw = self.asym_lp.process(p_mp * p_mp);
            rad_in += beta_fb * self.asym_dc.process(asym_raw)
                + beta_hi * self.asym_hp.process(asym_raw);
        }

        let key_click = (self.pad_bp.process(n_raw) * 0.065 + self.rod_bp.process(n_raw) * 0.035)
            * self.click_env;
        let sax_expr_gain = if spec.bore == BoreType::Conical && spec.reed == ReedType::SingleReed {
            0.30 + 0.933 * e.powf(1.05)
        } else {
            1.0
        };
        let air_halo = if self.kind == ReedKind::BassClarinet {
            breath_n
                * (0.0012 * sub_tone * (0.35 + 0.65 * e) + 0.006 * fl_amt * fl_wave)
                * self.env
        } else if spec.bore == BoreType::Cylindrical {
            breath_n
                * (0.0045 * sub_tone * (0.35 + 0.65 * e) + 0.028 * fl_amt * fl_wave)
                * self.env
        } else if spec.reed == ReedType::SingleReed {
            breath_n
                * (0.014 * sub_tone * (1.0 - 0.55 * e) * sax_expr_gain + 0.026 * fl_amt * fl_wave)
                * self.env
        } else {
            breath_n * (0.0045 * fl_amt * fl_wave) * self.env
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
        let mut shaped = self.f3_shelf.process(self.f2.process(self.f1.process(rad_sig)));
        if spec.reed == ReedType::DoubleReed {
            shaped = self.asym_hp.process(shaped); // 2nd-order radiation LP
        }
        let out = shaped + key_click + air_halo;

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
    sustained_notes: Vec<u8>,
    sustain_down: bool,
}

impl ReedSynth {
    pub fn new(kind: ReedKind, sample_rate: f64, seed: u64) -> Self {
        Self {
            voice: ReedVoice::new(kind, sample_rate, seed),
            params: ReedParams::default(),
            pitch_bend_range: 2.0,
            held_notes: Vec::with_capacity(16),
            sustained_notes: Vec::with_capacity(16),
            sustain_down: false,
        }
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

        if was_sounding {
            self.params.portamento_ms = if vel < 0.35 {
                16.0 + (0.35 - vel) * 110.0
            } else {
                8.0
            };
            self.voice.glide_to(note as f64, &self.params);
        } else {
            self.voice.note_on(note as f64, vel, &self.params);
        }
    }

    pub fn note_off(&mut self, note: u8) {
        self.held_notes.retain(|&n| n != note);
        if self.sustain_down {
            if !self.sustained_notes.contains(&note) {
                self.sustained_notes.push(note);
            }
            return;
        }
        if let Some(&last) = self.held_notes.last().or_else(|| self.sustained_notes.last()) {
            self.voice.glide_to(last as f64, &self.params);
        } else {
            self.voice.note_off();
        }
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let norm = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            1 => self.params.vibrato_depth = norm * 24.0,
            7 => self.params.volume = 0.05 + norm * 1.15,
            11 => self.params.expression = norm,
            20 => self.params.flutter_tongue = norm,
            22 => self.params.growl = norm,
            24 => self.params.embouchure = norm,
            26 => self.params.overblow = norm,
            28 => self.params.sub_tone = norm,
            29 => self.params.key_click = norm,
            30 => self.params.staccato = norm,
            64 => {
                let down = value >= 64;
                if self.sustain_down && !down {
                    self.sustain_down = false;
                    self.sustained_notes.clear();
                    if self.held_notes.is_empty() {
                        self.voice.note_off();
                    }
                } else {
                    self.sustain_down = down;
                }
            }
            120 | 123 => self.panic(),
            _ => {}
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
        self.voice.note_off();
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

pub static CONTROLS: &[ControlSpec] = &[];

impl PmsInstrument for ReedSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        ReedSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        ReedSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        ReedSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        ReedSynth::pitch_bend(self, value_14bit);
    }
    fn set_bend_range(&mut self, semitones: f64) {
        self.pitch_bend_range = semitones;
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
