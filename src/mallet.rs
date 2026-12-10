//! Clean-room, zero-dependency physical modeling engine for tuned mallet
//! instruments and hand percussion.
//!
//! Models seven distinct acoustic instruments using coupled-form complex-phasor
//! modal banks, velocity-shortened Hertzian contact pulses, coupled
//! Helmholtz/cavity resonators, and 5-domain deterministic physical [`Wear`]:
//!
//! - [`MalletKind::Marimba`] — Arch-cut Honduras rosewood bars (`1 : 4.0 : 8.4`)
//!   coupled to tuned aluminum Helmholtz resonator tubes, struck with yarn mallets.
//! - [`MalletKind::Vibraphone`] — Aluminum alloy bars (`1 : 4.0 : 9.7`) with
//!   long singing sustain, motorized butterfly-valve tremolo fans, and CC 64
//!   damper pedal.
//! - [`MalletKind::Celesta`] — Felt-hammer-struck steel plates over wooden box
//!   resonators (pure singing fundamental + delicate high crystalline overtones).
//! - [`MalletKind::Steelpan`] — Hammered concave steel membrane with tuned
//!   harmonic coupling (`1 : 2 : 3 : 4 : 6 : 8`), sympathetic skirt modes, and
//!   velocity-driven metallic shimmer bloom.
//! - [`MalletKind::TubularBells`] — Heavy bronze chimes with classic strike-tone
//!   inharmonic partials (`0.50, 1.0, 1.19, 1.50, 2.0, 2.51, 2.98, 3.62`) and
//!   nonlinear high-mode shimmer bloom.
//! - [`MalletKind::Bongos`] — Macho & Hembra wooden-shell circular membranes with
//!   Bessel mode ratios (`1.0, 1.593, 2.136, 2.295, 2.653, 2.917`),
//!   velocity-dependent tension-stretch pitch drop, and Open / Slap / Muted
//!   hand-strike zones.
//! - [`MalletKind::Congas`] — Quinto / Conga / Tumba deep-barrel shells with
//!   coupled air-cavity resonance, hand-palm thump transient, open tone vs crisp
//!   slap crack, and tension-stretch pitch bend.

use std::f64::consts::PI;

use crate::dsp::{Biquad, DcBlocker, OnePole, Rng, TWO_PI};
use crate::instrument::{ControlGroup, ControlSpec, PmsInstrument};
use crate::reverb::StageAmbience;
use crate::wear::{Wear, WearDomain};

const MAX_VOICES: usize = 16;
const MAX_MODES: usize = 14;
const CTRL_BLOCK: usize = 32;

/// The seven mallet and hand percussion acoustic models.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MalletKind {
    Marimba,
    Vibraphone,
    Celesta,
    Steelpan,
    TubularBells,
    Bongos,
    Congas,
}

/// Static control table for [`MalletSynth`]. Order is the NRPN index.
pub static MALLET_CONTROLS: &[ControlSpec] = &[
    ControlSpec::new("mallet_hardness", "Mallet Hardness", ControlGroup::Excitation, Some(70)),
    ControlSpec::new("strike_pos", "Strike Position", ControlGroup::Excitation, Some(74)),
    ControlSpec::new("resonator", "Resonator", ControlGroup::Resonator, Some(21)),
    ControlSpec::new("damping", "Damping", ControlGroup::Resonator, Some(22)),
    ControlSpec::new("motor_speed", "Motor Speed", ControlGroup::Mechanics, Some(1)),
    ControlSpec::new("motor_depth", "Motor Depth", ControlGroup::Mechanics, Some(23)),
    ControlSpec::new("slap_amount", "Slap Amount", ControlGroup::Excitation, Some(24)),
    ControlSpec::new("pitch_glide", "Pitch Glide", ControlGroup::Performance, Some(25)),
    ControlSpec::new("bloom", "Bronze Bloom", ControlGroup::Resonator, Some(26)),
    ControlSpec::new("room", "Room", ControlGroup::Space, Some(91)),
    ControlSpec::new("room_size", "Room Size", ControlGroup::Space, Some(90)),
    ControlSpec::new("volume", "Volume", ControlGroup::Performance, Some(7)),
];

/// Normalized 0..1 control parameters for [`MalletSynth`].
#[derive(Clone, Copy, Debug)]
pub struct MalletParams {
    pub mallet_hardness: f64,
    pub strike_pos: f64,
    pub resonator: f64,
    pub damping: f64,
    pub motor_speed: f64,
    pub motor_depth: f64,
    pub slap_amount: f64,
    pub pitch_glide: f64,
    pub bloom: f64,
    pub room: f64,
    pub room_size: f64,
    pub volume: f64,
}

impl MalletParams {
    pub fn defaults_for(kind: MalletKind) -> Self {
        match kind {
            MalletKind::Marimba => Self {
                mallet_hardness: 0.48,
                strike_pos: 0.45,
                resonator: 0.72,
                damping: 0.25,
                motor_speed: 0.0,
                motor_depth: 0.0,
                slap_amount: 0.0,
                pitch_glide: 0.0,
                bloom: 0.04,
                room: 0.28,
                room_size: 0.48,
                volume: 0.80,
            },
            MalletKind::Vibraphone => Self {
                mallet_hardness: 0.50,
                strike_pos: 0.44,
                resonator: 0.80,
                damping: 0.16,
                motor_speed: 0.42,
                motor_depth: 0.34,
                slap_amount: 0.0,
                pitch_glide: 0.0,
                bloom: 0.14,
                room: 0.34,
                room_size: 0.56,
                volume: 0.80,
            },
            MalletKind::Celesta => Self {
                mallet_hardness: 0.46,
                strike_pos: 0.46,
                resonator: 0.86,
                damping: 0.18,
                motor_speed: 0.0,
                motor_depth: 0.0,
                slap_amount: 0.0,
                pitch_glide: 0.0,
                bloom: 0.06,
                room: 0.34,
                room_size: 0.56,
                volume: 0.80,
            },
            MalletKind::Steelpan => Self {
                mallet_hardness: 0.52,
                strike_pos: 0.48,
                resonator: 0.55,
                damping: 0.22,
                motor_speed: 0.0,
                motor_depth: 0.0,
                slap_amount: 0.0,
                pitch_glide: 0.0,
                bloom: 0.28,
                room: 0.30,
                room_size: 0.50,
                volume: 0.80,
            },
            MalletKind::TubularBells => Self {
                mallet_hardness: 0.68,
                strike_pos: 0.35,
                resonator: 0.65,
                damping: 0.14,
                motor_speed: 0.0,
                motor_depth: 0.0,
                slap_amount: 0.0,
                pitch_glide: 0.0,
                bloom: 0.62,
                room: 0.52,
                room_size: 0.72,
                volume: 0.80,
            },
            MalletKind::Bongos => Self {
                mallet_hardness: 0.60,
                strike_pos: 0.40,
                resonator: 0.62,
                damping: 0.32,
                motor_speed: 0.0,
                motor_depth: 0.0,
                slap_amount: 0.45,
                pitch_glide: 0.55,
                bloom: 0.0,
                room: 0.24,
                room_size: 0.40,
                volume: 0.82,
            },
            MalletKind::Congas => Self {
                mallet_hardness: 0.50,
                strike_pos: 0.42,
                resonator: 0.78,
                damping: 0.28,
                motor_speed: 0.0,
                motor_depth: 0.0,
                slap_amount: 0.40,
                pitch_glide: 0.62,
                bloom: 0.0,
                room: 0.28,
                room_size: 0.45,
                volume: 0.82,
            },
        }
    }
}

/// Static modal profile for an acoustic model.
struct ModalSpec {
    count: usize,
    ratios: [f64; MAX_MODES],
    amps: [f64; MAX_MODES],
    /// Base decay rate in 1/s at A4 (440 Hz), scaled by frequency and instrument physics.
    sigmas: [f64; MAX_MODES],
    /// Mode stereo pan polarity (-1..+1) for subtle width.
    stereo: [f64; MAX_MODES],
}

fn modal_spec(kind: MalletKind) -> ModalSpec {
    match kind {
        MalletKind::Marimba => ModalSpec {
            // Arch-cut Honduras rosewood bars (calibrated to Pianoteq reference):
            // 1.0 : 4.0 : 8.37 : 12.55 : 17.1 + subtle neighboring/wood-rail modes
            count: 7,
            ratios: [1.0, 4.0, 8.37, 12.55, 1.092, 3.85, 17.1, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            amps: [1.00, 1.30, 1.90, 0.95, 0.085, 0.022, 0.42, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            sigmas: [16.0, 19.5, 22.0, 29.0, 14.0, 22.0, 36.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            stereo: [0.0, 0.22, -0.26, 0.28, -0.16, 0.20, -0.22, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        },
        MalletKind::Vibraphone => ModalSpec {
            // Aluminum alloy bars (calibrated to Pianoteq reference):
            // 1.0 : 4.0 : 9.67 : 13.97 : 16.02 + subtle 2x/3x aluminum overtones
            count: 7,
            ratios: [1.0, 4.0, 9.67, 13.97, 2.005, 3.005, 16.02, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            amps: [1.00, 0.48, 1.10, 0.48, 0.045, 0.025, 0.24, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            sigmas: [1.10, 3.4, 7.6, 9.5, 1.4, 2.2, 12.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            stereo: [0.0, 0.22, -0.25, 0.30, -0.15, 0.18, -0.25, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        },
        MalletKind::Celesta => ModalSpec {
            // Felt-hammer-struck steel plates over tuned wooden Helmholtz boxes:
            // Pure singing fundamental + delicate high crystalline steel-plate partials
            // + subtle fixed wooden-cabinet body modes (assigned in trigger)
            count: 8,
            ratios: [1.0, 2.004, 5.36, 7.10, 11.02, 14.45, 0.50, 0.85, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            amps: [1.00, 0.040, 0.048, 0.145, 0.130, 0.165, 0.032, 0.032, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            sigmas: [1.15, 3.2, 5.6, 4.9, 9.2, 10.8, 11.0, 8.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            stereo: [0.0, 0.18, -0.24, 0.28, -0.30, 0.32, -0.14, 0.16, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        },
        MalletKind::Steelpan => ModalSpec {
            // Hammered concave steel membrane (calibrated to Pianoteq reference):
            // Tuned harmonic coupling 1 : 2 : 3 : 4 : 5 : 6 : 8 + fixed oil-drum shell modes
            count: 10,
            ratios: [1.0, 2.000, 2.995, 3.980, 4.980, 5.970, 8.000, 1.132, 0.43, 0.88, 0.0, 0.0, 0.0, 0.0],
            amps: [1.00, 0.44, 0.17, 0.68, 0.12, 0.14, 0.40, 0.085, 0.115, 0.26, 0.0, 0.0, 0.0, 0.0],
            sigmas: [5.4, 4.2, 6.2, 5.6, 9.0, 12.5, 11.5, 7.8, 11.0, 13.0, 1.0, 1.0, 1.0, 1.0],
            stereo: [0.0, 0.22, -0.18, 0.28, -0.24, 0.26, -0.32, 0.18, -0.20, 0.16, 0.0, 0.0, 0.0, 0.0],
        },
        MalletKind::TubularBells => ModalSpec {
            // Heavy brass/bronze orchestral chimes (calibrated to studio FLACs):
            // Timoshenko bending modes n=2..11 (exact ratios computed in trigger() per pitch)
            // with Strike Tone virtual pitch anchored at mode n=4 (2.005x),
            // plus 4 coupled orthogonal-polarization doublets (modes 10..13) for decay warble.
            count: 14,
            ratios: [0.630, 1.228, 2.005, 2.950, 4.035, 5.26, 6.62, 8.08, 9.75, 11.55, 1.228, 2.005, 2.950, 4.035],
            amps: [0.09, 0.28, 0.64, 1.00, 0.98, 0.72, 0.48, 0.36, 0.28, 0.24, 0.14, 0.26, 0.42, 0.38],
            sigmas: [0.75, 0.38, 0.42, 0.72, 1.30, 2.05, 2.85, 3.80, 4.90, 6.20, 0.42, 0.46, 0.78, 1.40],
            stereo: [-0.14, 0.18, -0.24, 0.28, -0.30, 0.32, -0.34, 0.36, -0.36, 0.38, -0.20, 0.26, -0.30, 0.32],
        },
        MalletKind::Bongos => ModalSpec {
            // Calibrated to VCSL CC0 Acoustic Bongos (Macho/Hembra open + slap)
            count: 8,
            ratios: [0.855, 0.994, 1.087, 1.186, 1.314, 1.448, 1.837, 2.122, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            amps: [0.142, 1.00, 0.107, 0.033, 0.154, 0.066, 0.053, 0.040, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            sigmas: [10.7, 11.5, 22.1, 14.5, 12.2, 16.4, 24.0, 32.0, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            stereo: [0.0, 0.14, -0.16, 0.20, -0.22, 0.24, -0.26, 0.28, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        },
        MalletKind::Congas => ModalSpec {
            // Calibrated to VCSL CC0 Acoustic Congas (Quinto/Conga/Tumba open + slap)
            count: 8,
            ratios: [0.902, 1.000, 1.098, 1.235, 1.373, 1.529, 2.255, 4.196, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            amps: [0.083, 1.00, 0.146, 0.040, 0.032, 0.518, 0.079, 0.038, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
            sigmas: [8.1, 8.3, 14.8, 28.3, 24.4, 9.6, 18.2, 26.5, 1.0, 1.0, 1.0, 1.0, 1.0, 1.0],
            stereo: [0.0, 0.12, -0.14, 0.18, -0.20, 0.22, -0.24, 0.26, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        },
    }
}

/// One polyphonic modal voice (zero heap allocation).
#[derive(Clone)]
struct MalletVoice {
    active: bool,
    held: bool,
    note: u8,
    age: u64,
    vel: f64,
    base_f0: f64,
    pan_l: f64,
    pan_r: f64,

    // Modal bank: coupled-form complex phasors
    n_modes: usize,
    ratios: [f64; MAX_MODES],
    base_sigmas: [f64; MAX_MODES],
    mode_gain: [f64; MAX_MODES],
    mode_stereo: [f64; MAX_MODES],
    re: [f64; MAX_MODES],
    im: [f64; MAX_MODES],
    cr: [f64; MAX_MODES],
    ci: [f64; MAX_MODES],

    // Coupled Helmholtz / box / air-cavity resonator (complex phasor)
    cav_re: f64,
    cav_im: f64,
    cav_cr: f64,
    cav_ci: f64,
    cav_ratio: f64,
    cav_sigma: f64,
    cav_gain: f64,
    cav_couple: f64,

    // Hertzian contact pulse state
    pulse_pos: usize,
    pulse_len: usize,
    pulse_amp: f64,

    // Nonlinear Hertzian lumped-mass mallet state (F = K * dx^alpha, alpha = 2.0)
    // Used by TubularBells so velocity naturally compresses contact time and excites upper modes.
    hammer_active: bool,
    hammer_pos: f64,
    hammer_vel: f64,
    hammer_k: f64,
    hammer_dt: f64,
    hammer_scale: f64,

    // Transient knock / slap / palm thump
    slap_env: f64,
    slap_decay: f64,
    slap_amp: f64,
    slap_bp: Biquad,
    thump_env: f64,
    thump_decay: f64,
    thump_amp: f64,
    thump_lp: OnePole,

    // Membrane tension-stretch pitch drop (semitones)
    glide_st: f64,
    glide_decay: f64,

    // Nonlinear bronze shimmer bloom envelope
    bloom_energy: f64,
    bloom_gain: f64,

    // Damper / release damping state
    extra_damp: f64,
    release_damp_target: f64,

    // Per-note MPE & wear state
    note_bend_st: f64,
    poly_press: f64,
    note_timbre: f64,
    wear_tune_cents: f64,
    wear_buzz: f64,
    wear_buzz_thr: f64,
    motor_phase_off: f64,

    // Applied pitch/damping cache to avoid redundant trig
    last_pitch_ratio: f64,
    last_extra_damp: f64,
    silent_blocks: u32,
}

impl MalletVoice {
    fn new(fs: f64) -> Self {
        Self {
            active: false,
            held: false,
            note: 60,
            age: 0,
            vel: 0.0,
            base_f0: 261.6256,
            pan_l: 0.7071,
            pan_r: 0.7071,
            n_modes: 0,
            ratios: [0.0; MAX_MODES],
            base_sigmas: [1.0; MAX_MODES],
            mode_gain: [0.0; MAX_MODES],
            mode_stereo: [0.0; MAX_MODES],
            re: [0.0; MAX_MODES],
            im: [0.0; MAX_MODES],
            cr: [0.0; MAX_MODES],
            ci: [0.0; MAX_MODES],
            cav_re: 0.0,
            cav_im: 0.0,
            cav_cr: 0.0,
            cav_ci: 0.0,
            cav_ratio: 1.0,
            cav_sigma: 8.0,
            cav_gain: 0.0,
            cav_couple: 0.0,
            pulse_pos: 0,
            pulse_len: 0,
            pulse_amp: 0.0,
            hammer_active: false,
            hammer_pos: 0.0,
            hammer_vel: 0.0,
            hammer_k: 0.0,
            hammer_dt: 1.0 / (fs * 4.0),
            hammer_scale: 0.0,
            slap_env: 0.0,
            slap_decay: 0.99,
            slap_amp: 0.0,
            slap_bp: Biquad::bandpass_peak(fs, 2600.0, 2.2),
            thump_env: 0.0,
            thump_decay: 0.99,
            thump_amp: 0.0,
            thump_lp: OnePole::new(),
            glide_st: 0.0,
            glide_decay: 0.99,
            bloom_energy: 0.0,
            bloom_gain: 0.0,
            extra_damp: 0.0,
            release_damp_target: 0.0,
            note_bend_st: 0.0,
            poly_press: 0.0,
            note_timbre: 0.5,
            wear_tune_cents: 0.0,
            wear_buzz: 0.0,
            wear_buzz_thr: 0.1,
            motor_phase_off: 0.0,
            last_pitch_ratio: 1.0,
            last_extra_damp: -1.0,
            silent_blocks: 0,
        }
    }

    fn reset(&mut self) {
        self.active = false;
        self.held = false;
        self.re = [0.0; MAX_MODES];
        self.im = [0.0; MAX_MODES];
        self.cav_re = 0.0;
        self.cav_im = 0.0;
        self.pulse_pos = 0;
        self.pulse_len = 0;
        self.hammer_active = false;
        self.hammer_pos = 0.0;
        self.hammer_vel = 0.0;
        self.slap_env = 0.0;
        self.thump_env = 0.0;
        self.glide_st = 0.0;
        self.bloom_energy = 0.0;
        self.extra_damp = 0.0;
        self.slap_bp.reset();
        self.thump_lp.reset();
        self.silent_blocks = 0;
    }

    fn trigger(
        &mut self,
        kind: MalletKind,
        note: u8,
        vel: f64,
        base_f0: f64,
        params: &MalletParams,
        soft_pedal: bool,
        wear: &Wear,
        fs: f64,
        age: u64,
    ) {
        let spec = modal_spec(kind);
        self.active = true;
        self.held = true;
        self.note = note;
        self.age = age;
        self.vel = vel;
        self.base_f0 = base_f0;
        self.n_modes = spec.count;
        self.silent_blocks = 0;
        self.extra_damp = 0.0;
        self.bloom_energy = 0.0;
        self.note_bend_st = 0.0;
        self.poly_press = 0.0;
        self.note_timbre = 0.5;

        // Keep existing modal energy on fast re-strikes of the same note,
        // otherwise clear cleanly for a fresh voice allocation.
        self.re = [0.0; MAX_MODES];
        self.im = [0.0; MAX_MODES];
        self.cav_re = 0.0;
        self.cav_im = 0.0;
        self.slap_bp.reset();
        self.thump_lp.reset();

        // Stereo placement: keyboard spread for bars/plates, natural drum spread for hand percussion
        let pan = match kind {
            MalletKind::Bongos | MalletKind::Congas => {
                // Low drums slightly left, high drums slightly right
                ((note as f64 - 58.0) / 24.0).clamp(-0.45, 0.45)
            }
            _ => ((note as f64 - 60.0) / 36.0).clamp(-0.62, 0.62),
        };
        let ang = (pan + 1.0) * 0.25 * PI;
        self.pan_l = ang.cos();
        self.pan_r = ang.sin();
        self.motor_phase_off = (note as f64) * 0.17;

        // Deterministic 5-domain wear (skipped completely when mint for bit-identical output!)
        let (w_tune_cents, w_exc_shift, w_loss_mul, w_struct_spread, w_cav_q_mul, w_buzz) =
            if wear.is_mint() {
                (0.0, 0.0, 1.0, 0.0, 1.0, 0.0)
            } else {
                let n = note as u32;
                let wt = wear.level(WearDomain::Tuning);
                let we = wear.level(WearDomain::Exciter);
                let wl = wear.level(WearDomain::Loss);
                let wn = wear.level(WearDomain::Noise);
                let ws = wear.level(WearDomain::Structure);

                let tune_c = wt * wear.part_gauss(n, 11) * 26.0;
                let exc_s = we * wear.part(n, 23) * 0.35;
                let fault = wear.fault(n, 37, WearDomain::Loss, 0.22);
                let loss_m = 1.0 + wl * (0.45 + 0.55 * (wear.part(n, 41) * 0.5 + 0.5)) + fault * 2.4;
                let spread = ws * 0.018;
                let cav_q = (1.0 - 0.55 * ws).max(0.35);
                let buzz = wn * (0.45 + 0.55 * (wear.part(n, 53) * 0.5 + 0.5));
                (tune_c, exc_s, loss_m, spread, cav_q, buzz)
            };

        self.wear_tune_cents = w_tune_cents;
        self.wear_buzz = w_buzz;
        self.wear_buzz_thr = (0.04 + 0.12 * (1.0 - vel)).max(0.02);

        // Effective hardness and strike position (CC 67 soft / una corda softens excitation)
        let soft_shift = if soft_pedal { -0.18 } else { 0.0 };
        let hardness = (params.mallet_hardness + w_exc_shift + soft_shift).clamp(0.0, 1.0);
        let pos = params.strike_pos.clamp(0.02, 0.98);
        let slap = params.slap_amount.clamp(0.0, 1.0);
        let damp_ctl = params.damping.clamp(0.0, 1.0);
        let is_calibrated_idiophone = matches!(
            kind,
            MalletKind::Marimba
                | MalletKind::Vibraphone
                | MalletKind::Celesta
                | MalletKind::Steelpan
                | MalletKind::TubularBells
        );

        // Hertzian contact pulse / lumped-mass nonlinear mallet setup
        if kind == MalletKind::TubularBells {
            // Nonlinear lumped-mass rawhide/brass mallet: F = K * dx^2.0 (alpha = 2.0).
            // With K ~ 1.4e12, contact duration is ~0.16ms (ff) .. ~0.40ms (pp),
            // so higher velocity naturally compresses contact time and excites upper
            // Timoshenko bending modes (n=5..11) without static filtered noise.
            self.pulse_len = 0;
            self.pulse_pos = 0;
            self.pulse_amp = 0.0;
            self.hammer_active = true;
            self.hammer_pos = 0.0;
            let v0 = 0.45 + 2.55 * vel.powf(1.20);
            self.hammer_vel = v0;
            self.hammer_k = (1.4e12 * (0.35 + 1.30 * hardness).powf(2.4)).clamp(1.2e11, 8.0e12);
            self.hammer_dt = 1.0 / (fs * 12.0);
            // Total impulse integral is 2 * v0; dividing by fs keeps momentum transfer
            // strictly sample-rate invariant and cleanly below soft-clipping ceiling.
            self.hammer_scale = 0.22 / fs;
        } else {
            self.hammer_active = false;
            self.hammer_pos = 0.0;
            self.hammer_vel = 0.0;
            let (tc_soft_ms, tc_hard_ms) = match kind {
                MalletKind::Marimba => (0.38, 0.15),
                MalletKind::Vibraphone => (0.38, 0.15),
                MalletKind::Celesta => (0.42, 0.16),
                MalletKind::Steelpan => (0.36, 0.14),
                MalletKind::Bongos => (2.6, 0.35),
                MalletKind::Congas => (4.0, 0.55),
                MalletKind::TubularBells => (0.4, 0.18),
            };
            let vel_shorten = (0.35 + 0.65 * vel).powf(-0.22);
            let slap_shorten = match kind {
                MalletKind::Bongos | MalletKind::Congas => 1.0 - 0.50 * slap * vel,
                _ => 1.0,
            };
            let tc_ms = (tc_soft_ms + (tc_hard_ms - tc_soft_ms) * hardness) * vel_shorten * slap_shorten;
            self.pulse_len = ((tc_ms * 0.001 * fs).round() as usize).clamp(4, (fs * 0.012) as usize);
            self.pulse_pos = 0;
            // Integral of sin^1.5(pi*u) over [0, 1] is ~0.556; dividing by pulse_len
            // keeps modal momentum transfer invariant to sample rate and pulse duration.
            self.pulse_amp = vel.powf(1.25) * 1.65 / (self.pulse_len as f64);
        }

        // Pitch-dependent decay scaling (calibrated per acoustic family)
        let pitch_scale = match kind {
            MalletKind::Marimba => (base_f0 / 523.25).clamp(0.25, 6.0).powf(0.18),
            MalletKind::Vibraphone => (base_f0 / 261.63).clamp(0.4, 8.0).powf(0.26),
            MalletKind::Celesta => (base_f0 / 523.25).clamp(0.35, 6.0).powf(0.28),
            MalletKind::Steelpan => (base_f0 / 523.25).clamp(0.35, 6.0).powf(0.22),
            MalletKind::TubularBells => (base_f0 / 329.63).clamp(0.4, 6.0).powf(0.38),
            _ => (base_f0 / 440.0).clamp(0.15, 6.0).powf(0.42),
        };
        let damp_mul = if is_calibrated_idiophone {
            0.70 + 1.25 * damp_ctl
        } else {
            0.55 + 1.85 * damp_ctl
        };

        // Zone behavior for hand percussion (Open / Slap / Muted)
        let is_membrane = matches!(kind, MalletKind::Bongos | MalletKind::Congas);
        let slap_intensity = if is_membrane {
            (slap * (0.45 + 0.55 * vel) * (1.25 - 0.65 * pos)).clamp(0.0, 1.0)
        } else {
            0.0
        };
        let mute_factor = if is_membrane {
            ((damp_ctl - 0.45).max(0.0) * 1.8).clamp(0.0, 1.0)
        } else {
            0.0
        };

        // Physical mallet-contact spectral cutoff (Hz) for calibrated idiophones
        let f_mallet = match kind {
            MalletKind::Marimba => {
                let base_fc = 3400.0 + 4800.0 * hardness + 3800.0 * (pos - 0.45).max(0.0);
                base_fc * (0.72 + 0.55 * vel)
            }
            MalletKind::Vibraphone => {
                let base_fc = 2600.0 + 5200.0 * hardness + 2400.0 * (pos - 0.45).max(0.0);
                base_fc * (0.42 + 1.05 * vel)
            }
            MalletKind::Celesta => {
                let base_fc = 3400.0 + 4200.0 * hardness;
                base_fc * (0.50 + 0.98 * vel)
            }
            MalletKind::Steelpan => {
                let base_fc = 2400.0 + 3600.0 * hardness + 2600.0 * (pos - 0.42);
                base_fc.max(1000.0) * (0.45 + 1.05 * vel)
            }
            MalletKind::TubularBells => {
                // Contact spectrum is shaped physically by the lumped-mass Hertzian hammer;
                // gentle high-frequency brass internal-friction rolloff above 8-14 kHz.
                (7500.0 + 7000.0 * hardness) * (0.70 + 0.55 * vel)
            }
            _ => 20_000.0,
        };

        // Precompute Timoshenko beam anchor for TubularBells:
        // omega_n = k_n^2 / sqrt(1 + gamma * k_n^2), with k_n = (n + 0.5) * pi.
        // Mode n=4 is pinned to 2.005 * f0_midi so modes 4, 5, 6 form a near 2:3:4
        // harmonic triplet whose virtual Strike Tone is 1 octave below mode 4.
        let timo_gamma = 0.00145 * (base_f0 / 261.63).clamp(0.4, 6.0).powf(0.55);
        let timo_omega = |n: usize| -> f64 {
            let kn = (n as f64 + 0.5) * PI;
            let kn2 = kn * kn;
            kn2 / (1.0 + timo_gamma * kn2).sqrt()
        };
        let timo_w4 = timo_omega(4);

        // Configure each mode
        for m in 0..spec.count {
            let mut ratio = spec.ratios[m];
            // Pitch-dependent bar/tube dispersion & fixed cabinet/shell modes
            match kind {
                MalletKind::Marimba => {
                    let oct_above_c5 = (base_f0 / 523.25).log2();
                    if m == 1 {
                        ratio = (4.00 - 0.62 * oct_above_c5.max(0.0)).clamp(2.85, 4.02);
                    } else if m == 2 {
                        ratio = (8.37 - 2.10 * oct_above_c5).clamp(4.6, 9.6);
                    } else if m == 3 {
                        ratio = (12.55 - 3.20 * oct_above_c5.max(0.0)).clamp(6.8, 13.0);
                    } else if m == 5 {
                        // Subtle rosewood frame / rail knock around ~390 Hz
                        ratio = (390.0 / base_f0).clamp(0.18, 1.5);
                    }
                }
                MalletKind::Vibraphone => {
                    let oct_from_c4 = (base_f0 / 261.63).log2();
                    if m == 1 {
                        ratio = (4.00 - 0.18 * (oct_from_c4 - 1.5).max(0.0)).clamp(3.55, 4.03);
                    } else if m == 2 {
                        ratio = (9.67 - 1.45 * oct_from_c4).clamp(6.8, 10.2);
                    } else if m == 3 {
                        ratio = (13.97 - 2.10 * oct_from_c4).clamp(9.0, 15.0);
                    }
                }
                MalletKind::Celesta => {
                    // Fixed wooden celesta cabinet resonances (~220 Hz and ~450 Hz)
                    if m == 6 {
                        ratio = (220.0 / base_f0).clamp(0.10, 0.85);
                    } else if m == 7 {
                        ratio = (450.0 / base_f0).clamp(0.20, 1.65);
                    }
                }
                MalletKind::Steelpan => {
                    // Shared 55-gallon steel drum skirt & shell modes (~195 Hz and ~455 Hz)
                    if m == 8 {
                        ratio = (195.0 / base_f0).clamp(0.14, 0.85);
                    } else if m == 9 {
                        ratio = (455.0 / base_f0).clamp(0.35, 1.85);
                    }
                }
                MalletKind::TubularBells => {
                    if m < 10 {
                        // Primary Timoshenko bending modes n = 2..=11
                        ratio = 2.005 * timo_omega(m + 2) / timo_w4;
                    } else {
                        // Coupled orthogonal-polarization doublets for dominant modes n = 3, 4, 5, 6
                        // Split by measured cents: [-3.2c, +2.4c, +3.0c, -4.5c] for shimmering warble
                        const DOUBLET_N: [usize; 4] = [3, 4, 5, 6];
                        const DOUBLET_CENTS: [f64; 4] = [-3.2, 2.4, 3.0, -4.5];
                        let d_idx = m - 10;
                        let base_r = 2.005 * timo_omega(DOUBLET_N[d_idx]) / timo_w4;
                        ratio = base_r * (DOUBLET_CENTS[d_idx] / 1200.0).exp2();
                    }
                }
                _ => {}
            }
            if w_struct_spread > 0.0 && m > 0 {
                let jitter = wear.part(note as u32, 70 + m as u32);
                ratio *= 1.0 + w_struct_spread * jitter;
            }
            self.ratios[m] = ratio;

            let f_mode = base_f0 * ratio;

            // Spatial strike-position coupling & brightness tilt
            let mut amp = if is_calibrated_idiophone {
                if kind == MalletKind::TubularBells {
                    // Top-rim strike on a free-free brass tube excites all bending modes cleanly;
                    // high-pitch tubes naturally shift energy toward lower n (modes 3..6)
                    let roll = 1.0 / (1.0 + (f_mode / f_mallet).powf(2.0));
                    let h_tilt = ratio.max(0.5).powf((hardness - 0.65) * 0.45 + (vel - 0.80) * 0.35);
                    let pos_mod = 0.82 + 0.36 * (pos - 0.35);
                    spec.amps[m] * roll * h_tilt * pos_mod.max(0.5)
                } else if m == 0 {
                    // Fundamental (1.0x): slightly attenuated at extreme edge strikes
                    let extreme_edge = ((pos - 0.72).max(0.0) * (hardness - 0.65).max(0.0) * 6.0).min(0.65);
                    spec.amps[0] * (1.0 - extreme_edge)
                } else {
                    // Upper modes: smooth physical mallet-contact rolloff + strike-point brightness
                    let roll = 1.0 / (1.0 + (f_mode / f_mallet).powf(1.65));
                    let bright_drive = match kind {
                        MalletKind::Marimba => {
                            let h_tilt = ratio.powf((hardness - 0.48) * 0.48 + (vel - 0.65) * 0.40);
                            let edge_boost = 1.0 + 3.4 * (pos - 0.50).max(0.0).powf(1.4) * (0.35 + 0.65 * hardness);
                            h_tilt * edge_boost
                        }
                        MalletKind::Vibraphone => {
                            let h_tilt = ratio.powf((hardness - 0.48) * 0.45 + (vel - 0.62) * 1.10);
                            let edge_boost = 1.0 + 1.2 * (pos - 0.45).max(0.0);
                            h_tilt * edge_boost
                        }
                        MalletKind::Celesta => {
                            let h_tilt = ratio.powf((hardness - 0.46) * 0.30 + (vel - 0.65) * 0.52);
                            let edge_boost = 1.0 + 0.40 * (pos - 0.46);
                            h_tilt * edge_boost.max(0.65)
                        }
                        MalletKind::Steelpan => {
                            // Strong nonlinear velocity bloom & CC74 strike-point brightness on 4x/8x
                            let h_tilt = ratio.max(0.6).powf((hardness - 0.50) * 0.32 + (vel - 0.60) * 0.95);
                            let edge_boost = (0.55 + 1.25 * pos).powf(if ratio >= 3.5 { 1.35 } else { 0.75 });
                            h_tilt * edge_boost
                        }
                        _ => 1.0,
                    };
                    spec.amps[m] * roll * bright_drive
                }
            } else {
                let spatial = match kind {
                    MalletKind::Bongos | MalletKind::Congas => {
                        let is_radial = m == 0 || m == 3;
                        if is_radial {
                            (0.45 + 0.65 * pos) * (1.0 - 0.35 * slap_intensity)
                        } else {
                            (0.35 + 0.75 * (1.0 - pos)) * (1.0 + 0.85 * slap_intensity)
                        }
                    }
                    _ => 1.0,
                };
                let tilt = (ratio.max(0.5)).powf((hardness - 0.45) * 1.15 + (vel - 0.5) * 0.45);
                spec.amps[m] * spatial * tilt
            };
            if kind == MalletKind::TubularBells && (4..10).contains(&m) {
                // High shimmer modes bloom gently with bronze bloom control
                amp *= 0.85 + 0.35 * params.bloom;
            }
            self.mode_gain[m] = amp;
            self.mode_stereo[m] = spec.stereo[m];

            let mut sigma = spec.sigmas[m] * pitch_scale * damp_mul * w_loss_mul;
            if is_membrane {
                sigma *= 1.0 + 1.8 * mute_factor + 0.45 * slap_intensity;
            }
            self.base_sigmas[m] = sigma.max(0.18);
        }

        // Coupled Helmholtz / wooden box / air-cavity resonator
        let res_amt = params.resonator.clamp(0.0, 1.0);
        match kind {
            MalletKind::Marimba => {
                self.cav_ratio = 1.0;
                self.cav_sigma = (15.5 * pitch_scale / w_cav_q_mul).clamp(5.0, 36.0);
                self.cav_gain = 0.52 * res_amt;
            }
            MalletKind::Vibraphone => {
                self.cav_ratio = 1.0;
                self.cav_sigma = (1.35 * pitch_scale / w_cav_q_mul).clamp(0.55, 14.0);
                self.cav_gain = 0.68 * res_amt;
            }
            MalletKind::Celesta => {
                self.cav_ratio = 1.0;
                self.cav_sigma = (1.85 * pitch_scale / w_cav_q_mul).clamp(0.8, 16.0);
                self.cav_gain = 0.82 * res_amt;
            }
            MalletKind::Steelpan => {
                // Concave steel pan skirt / drum-shell air cavity near fundamental
                self.cav_ratio = 1.0;
                self.cav_sigma = (5.8 * pitch_scale / w_cav_q_mul).clamp(2.2, 24.0);
                self.cav_gain = 0.36 * res_amt;
            }
            MalletKind::TubularBells => {
                // Hollow brass tube air-column resonance aligned to mode 4 (2.005x),
                // NOT a fake 1.0x fundamental — preserving the true virtual Strike Tone!
                self.cav_ratio = 2.005;
                self.cav_sigma = (1.1 * pitch_scale / w_cav_q_mul).clamp(0.4, 12.0);
                self.cav_gain = 0.22 * res_amt;
            }
            MalletKind::Bongos => {
                // Open-bottom conical wooden shell resonance
                self.cav_ratio = 1.24;
                self.cav_sigma = (14.0 / w_cav_q_mul).clamp(5.0, 45.0);
                self.cav_gain = 0.42 * res_amt * (1.0 - 0.4 * slap_intensity);
            }
            MalletKind::Congas => {
                // Deep barrel Helmholtz air-cavity boom below membrane fundamental
                self.cav_ratio = 0.84;
                self.cav_sigma = (6.8 / w_cav_q_mul).clamp(2.5, 28.0);
                self.cav_gain = 0.74 * res_amt * (1.0 - 0.35 * slap_intensity);
            }
        }
        // Sample-rate invariant bar->cavity coupling (unity resonant transfer at f0)
        self.cav_couple = (1.15 * self.cav_sigma / fs).clamp(0.0, 0.05);

        // Transient knock / slap crack / palm thump
        // TubularBells uses pure Hertzian lumped-mass contact with zero static filtered noise.
        let (slap_fc, slap_q, slap_tau_ms, slap_a) = match kind {
            MalletKind::Marimba => (2600.0 + 3200.0 * hardness, 2.0, 1.9, 0.044 * (0.35 + 0.65 * hardness) * vel),
            MalletKind::Vibraphone => (3200.0 + 2600.0 * hardness, 2.2, 1.8, 0.026 * (0.25 + 0.75 * hardness) * vel),
            MalletKind::Celesta => (3800.0 + 2400.0 * hardness, 2.4, 1.6, 0.014 * (0.3 + 0.7 * hardness) * vel),
            MalletKind::Steelpan => (2800.0 + 3000.0 * hardness, 2.2, 1.8, 0.036 * (0.3 + 0.7 * hardness) * vel),
            MalletKind::TubularBells => (3000.0, 2.0, 2.0, 0.0),
            MalletKind::Bongos => (
                2200.0 + 2100.0 * slap_intensity,
                2.2 + 1.4 * slap_intensity,
                4.0 + 5.0 * (1.0 - slap_intensity),
                (0.14 + 0.55 * slap_intensity) * vel,
            ),
            MalletKind::Congas => (
                1800.0 + 2000.0 * slap_intensity,
                2.0 + 1.2 * slap_intensity,
                5.0 + 6.0 * (1.0 - slap_intensity),
                (0.12 + 0.52 * slap_intensity) * vel,
            ),
        };
        self.slap_bp = Biquad::bandpass_peak(fs, slap_fc.min(fs * 0.44), slap_q);
        self.slap_env = if slap_a > 0.0 { 1.0 } else { 0.0 };
        self.slap_decay = (-1.0 / (fs * slap_tau_ms * 0.001)).exp();
        self.slap_amp = slap_a;

        // Low-frequency palm/hammer thump
        let (thump_fc, thump_tau_ms, thump_a) = match kind {
            MalletKind::Congas => (210.0 + 90.0 * vel, 16.0, 0.42 * vel * (0.5 + 0.5 * pos)),
            MalletKind::Bongos => (320.0 + 110.0 * vel, 11.0, 0.24 * vel * (0.4 + 0.6 * pos)),
            MalletKind::TubularBells => (280.0, 6.0, 0.0),
            MalletKind::Celesta => (220.0, 4.5, 0.004 * vel),
            MalletKind::Steelpan => (240.0, 4.5, 0.008 * vel),
            MalletKind::Marimba | MalletKind::Vibraphone => (220.0, 4.0, 0.002 * vel),
        };
        self.thump_lp.set_cutoff(fs, thump_fc);
        self.thump_env = if thump_a > 0.0 { 1.0 } else { 0.0 };
        self.thump_decay = (-1.0 / (fs * thump_tau_ms * 0.001)).exp();
        self.thump_amp = thump_a;

        // Membrane tension-stretch pitch drop (calibrated to VCSL CC0: ~1.15st/14ms bongo, ~1.0-4.0st/12ms conga)
        if is_membrane && params.pitch_glide > 1e-4 {
            let max_st = if kind == MalletKind::Congas {
                1.1 + 3.4 * slap_intensity
            } else {
                1.4 + 1.2 * (1.0 - slap_intensity)
            };
            self.glide_st = max_st * params.pitch_glide * vel.powf(1.25);
            let tau_s = if kind == MalletKind::Congas { 0.012 } else { 0.014 };
            self.glide_decay = (-(CTRL_BLOCK as f64) / (fs * tau_s)).exp();
        } else {
            self.glide_st = 0.0;
            self.glide_decay = 0.0;
        }

        // Nonlinear bronze / steel shimmer bloom (sample-rate invariant energy transfer)
        self.bloom_gain = match kind {
            MalletKind::TubularBells => params.bloom * 18.0 * (0.45 + 0.55 * vel) / fs,
            MalletKind::Steelpan => params.bloom * 8.5 * (0.35 + 0.65 * vel) / fs,
            MalletKind::Vibraphone | MalletKind::Celesta => params.bloom * 3.5 * vel / fs,
            _ => params.bloom * 1.2 * vel / fs,
        };

        // Release damper rate when key is released without sustain pedal
        self.release_damp_target = match kind {
            MalletKind::Vibraphone => 18.0,
            MalletKind::Celesta => 22.0,
            MalletKind::TubularBells => 14.0,
            MalletKind::Marimba => 0.0,
            MalletKind::Steelpan | MalletKind::Bongos | MalletKind::Congas => 0.0,
        };

        self.last_pitch_ratio = -1.0;
        self.last_extra_damp = -1.0;
        self.update_coefficients(1.0, fs);
    }

    /// Recompute complex-phasor rotation coefficients `(cr, ci)` when pitch or damping changes.
    fn update_coefficients(&mut self, global_pitch_ratio: f64, fs: f64) {
        let total_st = self.note_bend_st + self.glide_st + self.wear_tune_cents / 100.0;
        let pitch_ratio = global_pitch_ratio * (total_st / 12.0).exp2();

        if (pitch_ratio - self.last_pitch_ratio).abs() < 1e-6
            && (self.extra_damp - self.last_extra_damp).abs() < 1e-4
        {
            return;
        }
        self.last_pitch_ratio = pitch_ratio;
        self.last_extra_damp = self.extra_damp;

        let nyq = 0.45 * fs;
        let f0 = self.base_f0 * pitch_ratio;

        for m in 0..self.n_modes {
            let f = f0 * self.ratios[m];
            if f > 8.0 && f < nyq {
                let sigma = self.base_sigmas[m] + self.extra_damp * (1.0 + 0.15 * m as f64);
                let r = (-sigma / fs).exp().clamp(0.0, 0.999_999);
                let w = TWO_PI * f / fs;
                self.cr[m] = r * w.cos();
                self.ci[m] = r * w.sin();
            } else {
                self.cr[m] = 0.0;
                self.ci[m] = 0.0;
            }
        }

        let fc = f0 * self.cav_ratio;
        if self.cav_gain > 1e-6 && fc > 8.0 && fc < nyq {
            let sigma = self.cav_sigma + self.extra_damp * 0.7;
            let r = (-sigma / fs).exp().clamp(0.0, 0.999_999);
            let w = TWO_PI * fc / fs;
            self.cav_cr = r * w.cos();
            self.cav_ci = r * w.sin();
        } else {
            self.cav_cr = 0.0;
            self.cav_ci = 0.0;
        }
    }

    /// Control-rate update every `CTRL_BLOCK` samples.
    fn control_tick(
        &mut self,
        kind: MalletKind,
        sustain_pedal: bool,
        global_pitch_ratio: f64,
        channel_press: f64,
        fs: f64,
    ) {
        // Decay tension-stretch pitch drop
        if self.glide_st.abs() > 1e-4 {
            self.glide_st *= self.glide_decay;
        } else {
            self.glide_st = 0.0;
        }

        // Damper bar / release damping (respects CC 64 Sustain Pedal)
        let mut damp_tgt = if !self.held && !sustain_pedal {
            self.release_damp_target
        } else {
            0.0
        };

        // Hand pressure on membranes adds slight palm muting + pitch bend
        let press = channel_press.max(self.poly_press);
        let mut press_pitch_mul = 1.0;
        if matches!(kind, MalletKind::Bongos | MalletKind::Congas) && press > 1e-4 {
            press_pitch_mul = (press * 2.5 / 12.0).exp2();
            damp_tgt += press * 8.0;
        }

        self.extra_damp += (damp_tgt - self.extra_damp) * 0.18;
        self.update_coefficients(global_pitch_ratio * press_pitch_mul, fs);

        // Auto-retire voice once modal energy drops below -115 dB
        if !self.hammer_active && self.pulse_pos >= self.pulse_len {
            let mut energy = self.cav_re * self.cav_re + self.cav_im * self.cav_im;
            for m in 0..self.n_modes {
                energy += self.re[m] * self.re[m] + self.im[m] * self.im[m];
            }
            if energy < 1e-12 && self.slap_env < 1e-5 && self.thump_env < 1e-5 {
                self.silent_blocks += 1;
                if self.silent_blocks > 6 {
                    self.active = false;
                }
            } else {
                self.silent_blocks = 0;
            }
        }
    }

    /// Process one sample and return `(left, right)`.
    #[inline]
    fn process_sample(
        &mut self,
        kind: MalletKind,
        noise: f64,
        motor_phase: f64,
        motor_depth: f64,
    ) -> (f64, f64) {
        // 1. Excitation: Nonlinear Hertzian lumped-mass mallet (TubularBells)
        //    or velocity-shortened Hertzian contact pulse F(t) = A * sin^1.5(pi * t / Tc)
        let exc = if self.hammer_active {
            // 12x oversampled symplectic Euler integration of F = K * dx^2.0
            let mut f_avg = 0.0;
            let tube_disp = (self.im[2] + self.im[3]) * 0.00002;
            for _ in 0..12 {
                let dx = (self.hammer_pos - tube_disp).max(0.0);
                let f = self.hammer_k * dx * dx;
                self.hammer_vel -= f * self.hammer_dt;
                self.hammer_pos += self.hammer_vel * self.hammer_dt;
                f_avg += f;
                if self.hammer_pos <= tube_disp && self.hammer_vel < 0.0 {
                    self.hammer_active = false;
                    break;
                }
            }
            (f_avg / 12.0) * self.hammer_scale
        } else if self.pulse_pos < self.pulse_len {
            let u = (self.pulse_pos as f64 + 0.5) / self.pulse_len as f64;
            let s = (PI * u).sin().max(0.0);
            self.pulse_pos += 1;
            self.pulse_amp * s * s.sqrt()
        } else {
            0.0
        };

        // 2. Step coupled-form complex-phasor modal bank
        let mut mono_sum = 0.0;
        let mut side_sum = 0.0;
        let mut low_energy = 0.0;

        for m in 0..self.n_modes {
            let mut drive = exc * self.mode_gain[m];
            // Nonlinear shimmer bloom: energy from lower modes feeds upper modes
            if self.bloom_gain > 0.0 && m >= 4 {
                let bloom_drive = self.bloom_energy * self.bloom_gain * (0.25 + 0.75 * noise);
                drive += bloom_drive * self.mode_gain[m];
            }
            let nr = self.cr[m] * self.re[m] - self.ci[m] * self.im[m] + drive;
            let ni = self.ci[m] * self.re[m] + self.cr[m] * self.im[m];
            self.re[m] = nr;
            self.im[m] = ni;

            let y = ni; // sine-phase output starts smoothly from 0 on impulse
            mono_sum += y;
            side_sum += y * self.mode_stereo[m];
            if m < 4 {
                low_energy += nr * nr + ni * ni;
            }
        }

        // Smooth nonlinear shimmer bloom envelope
        if self.bloom_gain > 0.0 {
            let target = low_energy.sqrt().min(1.5);
            self.bloom_energy += (target - self.bloom_energy) * 0.0004;
        }

        // 3. Coupled Helmholtz / box / air-cavity resonator
        let mut cav_out = 0.0;
        if self.cav_gain > 1e-6 {
            let cav_in = (exc * 0.30 + self.im[0] * self.cav_couple) * self.cav_gain;
            let nr = self.cav_cr * self.cav_re - self.cav_ci * self.cav_im + cav_in;
            let ni = self.cav_ci * self.cav_re + self.cav_cr * self.cav_im;
            self.cav_re = nr;
            self.cav_im = ni;
            cav_out = ni;
        }

        // 4. Vibraphone motorized butterfly-valve tremolo fan
        if kind == MalletKind::Vibraphone && motor_depth > 1e-4 {
            // Butterfly valve opens & closes the resonator tube twice per revolution
            let valve = 0.5 + 0.5 * (motor_phase + self.motor_phase_off).cos();
            let cav_mod = 1.0 - motor_depth * 0.85 * (1.0 - valve);
            let bar_mod = 1.0 - motor_depth * 0.30 * (1.0 - valve);
            cav_out *= cav_mod;
            mono_sum *= bar_mod;
        }

        // 5. Contact knock / slap crack / palm thump
        let mut trans = 0.0;
        if self.slap_env > 1e-5 {
            trans += self.slap_bp.process(noise) * self.slap_env * self.slap_amp;
            self.slap_env *= self.slap_decay;
        }
        if self.thump_env > 1e-5 {
            trans += self.thump_lp.process(self.thump_env) * self.thump_amp;
            self.thump_env *= self.thump_decay;
        }

        let mut sig = (mono_sum + cav_out + trans) * 0.24;

        // 6. Wear mechanical buzz / rattle (inactive when mint)
        if self.wear_buzz > 0.0 {
            let over = sig.abs() - self.wear_buzz_thr;
            if over > 0.0 {
                sig += over * self.wear_buzz * 0.35 * noise;
            }
        }

        let l = sig * self.pan_l + side_sum * 0.08;
        let r = sig * self.pan_r - side_sum * 0.08;
        (l, r)
    }
}

/// 16-voice Tuned Mallet & Hand Percussion physical modeling synthesizer.
pub struct MalletSynth {
    kind: MalletKind,
    fs: f64,
    params: MalletParams,
    voices: Vec<MalletVoice>,
    age_counter: u64,
    ctrl_countdown: usize,

    // MIDI & Tuning state
    sustain_pedal: bool,
    soft_pedal: bool,
    a4_hz: f64,
    micro_cents: [f64; 12],
    pitch_bend_st: f64,
    bend_range: f64,
    channel_press: f64,

    // Vibraphone butterfly-valve motor shaft phase
    motor_phase: f64,

    // Deterministic wear & PRNG
    wear: Wear,
    rng: Rng,

    // Output stage
    dc_l: DcBlocker,
    dc_r: DcBlocker,
    reverb: StageAmbience,
}

impl MalletSynth {
    pub fn new(kind: MalletKind, fs: f64, seed: u64) -> Self {
        let fs = fs.max(8_000.0);
        let params = MalletParams::defaults_for(kind);
        let voices = (0..MAX_VOICES).map(|_| MalletVoice::new(fs)).collect();
        let mut s = Self {
            kind,
            fs,
            params,
            voices,
            age_counter: 0,
            ctrl_countdown: 0,
            sustain_pedal: false,
            soft_pedal: false,
            a4_hz: 440.0,
            micro_cents: [0.0; 12],
            pitch_bend_st: 0.0,
            bend_range: 2.0,
            channel_press: 0.0,
            motor_phase: 0.0,
            wear: Wear::default(),
            rng: Rng::new(seed ^ 0x51A7_E701),
            dc_l: DcBlocker::new(fs, 18.0),
            dc_r: DcBlocker::new(fs, 18.0),
            reverb: StageAmbience::new(fs),
        };
        s.sync_reverb();
        s
    }

    pub fn kind(&self) -> MalletKind {
        self.kind
    }

    pub fn params(&self) -> &MalletParams {
        &self.params
    }

    pub fn params_mut(&mut self) -> &mut MalletParams {
        &mut self.params
    }

    fn sync_reverb(&mut self) {
        self.reverb.amount = self.params.room.clamp(0.0, 1.0) * 0.82;
        self.reverb.room_size = 0.35 + self.params.room_size.clamp(0.0, 1.0) * 1.15;
        self.reverb.damping = match self.kind {
            MalletKind::TubularBells | MalletKind::Celesta => 0.38,
            MalletKind::Vibraphone => 0.45,
            _ => 0.56,
        };
        self.reverb.update();
    }

    #[inline]
    fn note_hz(&self, note: u8) -> f64 {
        let pc = (note % 12) as usize;
        let semi = (note as f64 - 69.0) + self.micro_cents[pc] / 100.0;
        self.a4_hz * (semi / 12.0).exp2()
    }

    fn allocate_voice(&self, note: u8) -> usize {
        // 1. Prefer an inactive voice
        if let Some(i) = self.voices.iter().position(|v| !v.active) {
            return i;
        }
        // 2. Steal oldest voice on the same note if present
        if let Some((i, _)) = self
            .voices
            .iter()
            .enumerate()
            .filter(|(_, v)| v.note == note)
            .min_by_key(|(_, v)| v.age)
        {
            return i;
        }
        // 3. Steal oldest released voice, else oldest active voice
        self.voices
            .iter()
            .enumerate()
            .min_by_key(|(_, v)| (v.held, v.age))
            .map(|(i, _)| i)
            .unwrap_or(0)
    }

    /// Convenience stereo render method matching the rest of the suite.
    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.render(out_l, out_r);
    }
}

impl PmsInstrument for MalletSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.01, 1.0);
        let f0 = self.note_hz(note);
        let idx = self.allocate_voice(note);
        self.age_counter = self.age_counter.wrapping_add(1);
        let age = self.age_counter;
        self.voices[idx].trigger(
            self.kind,
            note,
            vel,
            f0,
            &self.params,
            self.soft_pedal,
            &self.wear,
            self.fs,
            age,
        );
    }

    fn note_off(&mut self, note: u8) {
        for v in &mut self.voices {
            if v.active && v.held && v.note == note {
                v.held = false;
            }
        }
    }

    fn control_change(&mut self, cc: u8, value: u8) {
        let norm = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            64 => {
                self.sustain_pedal = value >= 64;
            }
            67 => {
                self.soft_pedal = value >= 64;
            }
            20 => {
                self.set_control("strike_pos", norm);
            }
            120 | 123 => {
                self.panic();
            }
            _ => {
                for spec in MALLET_CONTROLS {
                    if spec.cc == Some(cc) {
                        self.set_control(spec.id, norm);
                        return;
                    }
                }
            }
        }
    }

    fn pitch_bend(&mut self, value_14bit: u16) {
        let norm = (value_14bit.min(16383) as f64 - 8192.0) / 8192.0;
        self.pitch_bend_st = norm * self.bend_range;
    }

    fn set_bend_range(&mut self, semitones: f64) {
        self.bend_range = semitones.clamp(0.0, 48.0);
    }

    fn channel_pressure(&mut self, v: f64) {
        self.channel_press = v.clamp(0.0, 1.0);
    }

    fn poly_pressure(&mut self, note: u8, v: f64) {
        let p = v.clamp(0.0, 1.0);
        for voice in &mut self.voices {
            if voice.active && voice.note == note {
                voice.poly_press = p;
            }
        }
    }

    fn note_bend(&mut self, note: u8, semitones: f64) {
        for voice in &mut self.voices {
            if voice.active && voice.note == note {
                voice.note_bend_st = semitones;
            }
        }
    }

    fn note_timbre(&mut self, note: u8, v: f64) {
        let t = v.clamp(0.0, 1.0);
        for voice in &mut self.voices {
            if voice.active && voice.note == note {
                voice.note_timbre = t;
            }
        }
    }

    fn controls(&self) -> &'static [ControlSpec] {
        MALLET_CONTROLS
    }

    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        let v = norm.clamp(0.0, 1.0);
        match id {
            "mallet_hardness" => self.params.mallet_hardness = v,
            "strike_pos" => self.params.strike_pos = v,
            "resonator" => self.params.resonator = v,
            "damping" => self.params.damping = v,
            "motor_speed" => self.params.motor_speed = v,
            "motor_depth" => self.params.motor_depth = v,
            "slap_amount" => self.params.slap_amount = v,
            "pitch_glide" => self.params.pitch_glide = v,
            "bloom" => self.params.bloom = v,
            "room" => {
                self.params.room = v;
                self.sync_reverb();
            }
            "room_size" => {
                self.params.room_size = v;
                self.sync_reverb();
            }
            "volume" => self.params.volume = v,
            _ => return false,
        }
        true
    }

    fn get_control(&self, id: &str) -> Option<f64> {
        Some(match id {
            "mallet_hardness" => self.params.mallet_hardness,
            "strike_pos" => self.params.strike_pos,
            "resonator" => self.params.resonator,
            "damping" => self.params.damping,
            "motor_speed" => self.params.motor_speed,
            "motor_depth" => self.params.motor_depth,
            "slap_amount" => self.params.slap_amount,
            "pitch_glide" => self.params.pitch_glide,
            "bloom" => self.params.bloom,
            "room" => self.params.room,
            "room_size" => self.params.room_size,
            "volume" => self.params.volume,
            _ => return None,
        })
    }

    fn set_wear(&mut self, wear: Wear) {
        self.wear = wear;
    }

    fn wear(&self) -> Wear {
        self.wear
    }

    fn set_tuning_hz(&mut self, a4: f64) {
        self.a4_hz = a4.clamp(220.0, 880.0);
        for i in 0..self.voices.len() {
            if self.voices[i].active {
                let f0 = self.note_hz(self.voices[i].note);
                self.voices[i].base_f0 = f0;
            }
        }
    }

    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        self.micro_cents = cents;
        for i in 0..self.voices.len() {
            if self.voices[i].active {
                let f0 = self.note_hz(self.voices[i].note);
                self.voices[i].base_f0 = f0;
            }
        }
    }

    fn panic(&mut self) {
        for v in &mut self.voices {
            v.reset();
        }
        self.sustain_pedal = false;
        self.soft_pedal = false;
        self.channel_press = 0.0;
        self.dc_l.reset();
        self.dc_r.reset();
        self.reverb = StageAmbience::new(self.fs);
        self.sync_reverb();
    }

    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let n = out_l.len().min(out_r.len());
        let master_gain = self.params.volume * self.params.volume * 1.45;
        let global_pitch_ratio = (self.pitch_bend_st / 12.0).exp2();

        // Vibraphone butterfly-valve motor shaft rate (0.5..10.0 Hz, 2 cycles per revolution)
        let motor_hz = 0.5 + self.params.motor_speed * 9.5;
        let motor_inc = TWO_PI * motor_hz / self.fs;
        let motor_depth = (self.params.motor_depth + self.channel_press * 0.25).clamp(0.0, 1.0);

        for i in 0..n {
            if self.ctrl_countdown == 0 {
                self.ctrl_countdown = CTRL_BLOCK;
                for v in &mut self.voices {
                    if v.active {
                        v.control_tick(
                            self.kind,
                            self.sustain_pedal,
                            global_pitch_ratio,
                            self.channel_press,
                            self.fs,
                        );
                    }
                }
            }
            self.ctrl_countdown -= 1;

            self.motor_phase += motor_inc;
            if self.motor_phase >= TWO_PI {
                self.motor_phase -= TWO_PI;
            }

            let noise = self.rng.next_bipolar();
            let mut sum_l = 0.0;
            let mut sum_r = 0.0;

            for v in &mut self.voices {
                if v.active {
                    let (vl, vr) =
                        v.process_sample(self.kind, noise, self.motor_phase, motor_depth);
                    sum_l += vl;
                    sum_r += vr;
                }
            }

            let (amb_l, amb_r) = self.reverb.process_stereo(sum_l, sum_r);
            let dl = self.dc_l.process(amb_l * master_gain);
            let dr = self.dc_r.process(amb_r * master_gain);

            // Soft-limiting output ceiling strictly bounded in [-1.0, 1.0]
            out_l[i] = dl.tanh() as f32;
            out_r[i] = dr.tanh() as f32;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    const FS: f64 = 48_000.0;

    const ALL_KINDS: [(MalletKind, u8, &str); 7] = [
        (MalletKind::Marimba, 60, "Marimba"),
        (MalletKind::Vibraphone, 64, "Vibraphone"),
        (MalletKind::Celesta, 72, "Celesta"),
        (MalletKind::Steelpan, 72, "Steelpan"),
        (MalletKind::TubularBells, 60, "TubularBells"),
        (MalletKind::Bongos, 67, "Bongos"),
        (MalletKind::Congas, 55, "Congas"),
    ];

    #[test]
    fn all_six_models_are_audible_finite_and_bounded() {
        for &(kind, note, name) in &ALL_KINDS {
            for &fs in &[48_000.0, 96_000.0] {
                let mut synth = MalletSynth::new(kind, fs, 42);
                synth.note_on(note, 108);
                let n = (fs * 0.35) as usize;
                let (mut l, mut r) = (vec![0.0_f32; n], vec![0.0_f32; n]);
                synth.render(&mut l, &mut r);

                assert!(
                    l.iter().chain(&r).all(|x| x.is_finite() && x.abs() <= 1.0),
                    "{name} @ {fs}Hz produced non-finite or out-of-range sample"
                );
                let peak = l
                    .iter()
                    .chain(&r)
                    .map(|x| x.abs())
                    .fold(0.0_f32, f32::max);
                let rms = (l.iter().map(|&x| (x * x) as f64).sum::<f64>() / n as f64).sqrt();
                assert!(
                    peak > 0.02 && rms > 0.002,
                    "{name} @ {fs}Hz too quiet: peak={peak}, rms={rms}"
                );
            }
        }
    }

    #[test]
    fn controls_round_trip_and_cc_table_valid() {
        let mut synth = MalletSynth::new(MalletKind::Vibraphone, FS, 7);
        let table = synth.controls();
        assert_eq!(table.len(), 12);

        for (i, c) in table.iter().enumerate() {
            // No duplicate IDs or CCs, no reserved CCs
            assert!(table[..i].iter().all(|o| o.id != c.id), "duplicate id {}", c.id);
            if let Some(cc) = c.cc {
                assert!(
                    !(102..=112).contains(&cc) && ![6, 38, 98, 99, 100, 101].contains(&cc) && cc < 120,
                    "control {} uses reserved CC {cc}",
                    c.id
                );
                assert!(table[..i].iter().all(|o| o.cc != c.cc), "duplicate CC {cc}");
            }
            // Exact round-trip on default and arbitrary normalized values
            let v0 = synth.get_control(c.id).expect("readable control");
            assert!((0.0..=1.0).contains(&v0));
            assert!(synth.set_control(c.id, 0.37));
            assert!((synth.get_control(c.id).unwrap() - 0.37).abs() < 1e-12);
            assert!(synth.set_control(c.id, v0));
            assert!((synth.get_control(c.id).unwrap() - v0).abs() < 1e-12);
        }
        assert!(!synth.set_control("unknown_control", 0.5));
        assert!(synth.get_control("unknown_control").is_none());
    }

    #[test]
    fn zero_wear_is_bit_identical_and_nonzero_wear_differs() {
        for &(kind, note, name) in &ALL_KINDS {
            let render = |wear: Option<Wear>| {
                let mut synth = MalletSynth::new(kind, FS, 19);
                if let Some(w) = wear {
                    synth.set_wear(w);
                }
                synth.note_on(note, 100);
                let (mut l, mut r) = (vec![0.0_f32; 9_600], vec![0.0_f32; 9_600]);
                synth.render(&mut l, &mut r);
                (l, r)
            };

            let (mint_l, mint_r) = render(None);
            let (zero_l, zero_r) = render(Some(Wear::new(0.0, 99)));
            assert_eq!(mint_l, zero_l, "{name}: zero wear changed left channel");
            assert_eq!(mint_r, zero_r, "{name}: zero wear changed right channel");

            let (aged_l, _) = render(Some(Wear::new(0.75, 99)));
            let diff: f64 = mint_l
                .iter()
                .zip(&aged_l)
                .map(|(&a, &b)| ((a - b) as f64).abs())
                .sum::<f64>()
                / mint_l.len() as f64;
            assert!(diff > 1e-4, "{name}: nonzero wear had negligible effect ({diff})");
        }
    }

    #[test]
    fn vibraphone_sustain_pedal_holds_note() {
        let render_tail = |pedal_down: bool| {
            let mut vib = MalletSynth::new(MalletKind::Vibraphone, FS, 11);
            if pedal_down {
                vib.control_change(64, 127);
            }
            vib.note_on(64, 105);
            let (mut l, mut r) = (vec![0.0_f32; 4_800], vec![0.0_f32; 4_800]);
            vib.render(&mut l, &mut r);
            vib.note_off(64);
            let (mut tl, mut tr) = (vec![0.0_f32; 19_200], vec![0.0_f32; 19_200]);
            vib.render(&mut tl, &mut tr);
            // Measure RMS in the second half of the tail
            let tail = &tl[9_600..];
            (tail.iter().map(|&x| (x * x) as f64).sum::<f64>() / tail.len() as f64).sqrt()
        };

        let damped = render_tail(false);
        let sustained = render_tail(true);
        assert!(
            sustained > damped * 1.8,
            "Vibraphone sustain pedal should ring significantly longer: sustained={sustained}, damped={damped}"
        );
    }

    #[test]
    fn steelpan_and_tubular_bells_velocity_and_cc_response() {
        // Verify Steelpan CC74 (dark vs edge) and TubularBells Hertzian velocity brightness
        let render_rms = |kind: MalletKind, note: u8, vel: u8, cc: Option<(u8, u8)>| {
            let mut s = MalletSynth::new(kind, FS, 31);
            if let Some((c, v)) = cc {
                s.control_change(c, v);
            }
            s.note_on(note, vel);
            let n = (FS * 0.25) as usize;
            let (mut l, mut r) = (vec![0.0_f32; n], vec![0.0_f32; n]);
            s.render(&mut l, &mut r);
            // High-frequency proxy: mean |dx| (first-difference RMS)
            let hf = (l.windows(2).map(|w| ((w[1] - w[0]) as f64).powi(2)).sum::<f64>()
                / (n - 1) as f64)
                .sqrt();
            let rms = (l.iter().map(|&x| (x * x) as f64).sum::<f64>() / n as f64).sqrt();
            (rms, hf / rms.max(1e-9))
        };

        let (_, sp_dark) = render_rms(MalletKind::Steelpan, 72, 95, Some((74, 10)));
        let (_, sp_edge) = render_rms(MalletKind::Steelpan, 72, 95, Some((74, 120)));
        assert!(
            sp_edge > sp_dark * 1.15,
            "Steelpan CC74 edge strike should be brighter than dark: edge={sp_edge}, dark={sp_dark}"
        );

        let (tb_pp_rms, tb_pp_hf) = render_rms(MalletKind::TubularBells, 64, 35, None);
        let (tb_ff_rms, tb_ff_hf) = render_rms(MalletKind::TubularBells, 64, 122, None);
        assert!(
            tb_ff_rms > tb_pp_rms * 2.0 && tb_ff_hf > tb_pp_hf * 1.05,
            "TubularBells Hertzian contact should grow louder and brighter with velocity: pp=({tb_pp_rms},{tb_pp_hf}), ff=({tb_ff_rms},{tb_ff_hf})"
        );
    }
}
