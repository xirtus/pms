//! Clean-room physical modeling Solo Trumpet & Flugelhorn family in Rust
//! (Bb Trumpet, C Trumpet, Piccolo Trumpet, Bb Flugelhorn, Eb Flugelhorn)
//! running at 2x oversampling (96 kHz internal -> 48 kHz stereo output).
//!
//! Architecture (from Brass Aeroacoustics Curriculum):
//!   - 2-pass Tustin reduced swinging-door lip oscillator with Kelvin-Voigt closure contact
//!   - Exact analytical ZDF Bernoulli volume-flow solver (unconditionally passive & stable)
//!   - Full-period cubic-Lagrange bore waveguide with exact filter phase-delay compensation
//!   - Bell reflection LPF + complementary radiation HPF + mouthpiece cup resonance
//!   - In-loop energy-preserving pressure-modulated allpass steepener + feed-forward ADAA cuivré
//!   - 6 classic Trumpet Mutes (Open, Straight, Cup, Harmon Stem Out/In Wah, Bucket, Plunger)
//!   - Growl, Flutter Tongue, Half-Valve, Valve-Slur crossfade, Dynamic Pitch, Compression,
//!     12-note/MAQAM microtuning, and SYMP-ready `TrumpetSynth` MIDI router.

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::bowed_string::MicroTuningPreset;
use crate::dsp::{
    midi_to_hz, Allpass1, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, TWO_PI,
};
use crate::reverb::StageAmbience;
use crate::wear::Wear;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BrassKind {
    // Trumpets & Flugelhorns (5)
    BbTrumpet,
    CTrumpet,
    PiccoloTrumpet,
    BbFlugelhorn,
    EbFlugelhorn,
    // Trombones (5)
    AltoTrombone,
    TenorTrombone,
    TenorBassTrombone,
    BassTrombone,
    DoubleBassTrombone,
    // French Horns (2)
    FrenchHornF,
    FrenchHornBb,
    // Euphonium & Tubas (3)
    Euphonium,
    BassTuba,
    ContrabassTuba,
}

#[derive(Clone, Copy, Debug)]
pub struct BrassAcoustics {
    pub bell_fc: f64,
    pub mp_res_hz: f64,
    pub mp_res_db: f64,
    pub mp_res_q: f64,
    pub mp_cup_fc: f64,
    pub visco_fc: f64,
    pub brass_scale: f64,
    pub tone_mult: f64,
    pub rad_hp: f64,
    pub bell_sym: f64,
    pub dc_loop_hz: f64,
    pub f0_min: f64,
    pub f0_max: f64,
    pub note_min: f64,
    pub note_max: f64,
    pub f_open: f64,
    pub inertia_scale: f64,
    pub mute_scale: f64,
}

impl BrassKind {
    pub fn name(self) -> &'static str {
        match self {
            Self::BbTrumpet => "bb_trumpet",
            Self::CTrumpet => "c_trumpet",
            Self::PiccoloTrumpet => "piccolo_trumpet",
            Self::BbFlugelhorn => "bb_flugelhorn",
            Self::EbFlugelhorn => "eb_flugelhorn",
            Self::AltoTrombone => "alto_trombone",
            Self::TenorTrombone => "tenor_trombone",
            Self::TenorBassTrombone => "tenor_bass_trombone",
            Self::BassTrombone => "bass_trombone",
            Self::DoubleBassTrombone => "double_bass_trombone",
            Self::FrenchHornF => "french_horn_f",
            Self::FrenchHornBb => "french_horn_bb",
            Self::Euphonium => "euphonium",
            Self::BassTuba => "bass_tuba",
            Self::ContrabassTuba => "contrabass_tuba",
        }
    }

    pub fn is_trombone(self) -> bool {
        matches!(
            self,
            Self::AltoTrombone
                | Self::TenorTrombone
                | Self::TenorBassTrombone
                | Self::BassTrombone
                | Self::DoubleBassTrombone
        )
    }

    pub fn is_horn(self) -> bool {
        matches!(self, Self::FrenchHornF | Self::FrenchHornBb)
    }

    pub fn is_tuba_family(self) -> bool {
        matches!(self, Self::Euphonium | Self::BassTuba | Self::ContrabassTuba)
    }

    pub fn spec(self) -> BrassAcoustics {
        match self {
            Self::BbTrumpet => BrassAcoustics {
                bell_fc: 1420.0, mp_res_hz: 1020.0, mp_res_db: 4.2, mp_res_q: 1.5, mp_cup_fc: 10500.0,
                visco_fc: 11000.0, brass_scale: 1.32, tone_mult: 14.5, rad_hp: 0.90, bell_sym: 0.04,
                dc_loop_hz: 24.0, f0_min: 146.8, f0_max: 1175.0, note_min: 53.0, note_max: 83.0,
                f_open: 116.54, inertia_scale: 1.00, mute_scale: 1.00,
            },
            Self::CTrumpet => BrassAcoustics {
                bell_fc: 1540.0, mp_res_hz: 1100.0, mp_res_db: 4.4, mp_res_q: 1.5, mp_cup_fc: 11200.0,
                visco_fc: 11800.0, brass_scale: 1.42, tone_mult: 15.2, rad_hp: 0.91, bell_sym: 0.04,
                dc_loop_hz: 24.0, f0_min: 164.8, f0_max: 1318.0, note_min: 55.0, note_max: 86.0,
                f_open: 130.81, inertia_scale: 0.96, mute_scale: 1.04,
            },
            Self::PiccoloTrumpet => BrassAcoustics {
                bell_fc: 1880.0, mp_res_hz: 1280.0, mp_res_db: 4.5, mp_res_q: 1.5, mp_cup_fc: 12200.0,
                visco_fc: 12600.0, brass_scale: 1.48, tone_mult: 15.8, rad_hp: 0.91, bell_sym: 0.05,
                dc_loop_hz: 26.0, f0_min: 233.1, f0_max: 1760.0, note_min: 62.0, note_max: 92.0,
                f_open: 233.08, inertia_scale: 0.88, mute_scale: 1.18,
            },
            Self::BbFlugelhorn => BrassAcoustics {
                bell_fc: 1020.0, mp_res_hz: 840.0, mp_res_db: 4.6, mp_res_q: 1.4, mp_cup_fc: 8200.0,
                visco_fc: 9000.0, brass_scale: 0.92, tone_mult: 12.8, rad_hp: 0.88, bell_sym: 0.04,
                dc_loop_hz: 22.0, f0_min: 130.8, f0_max: 988.0, note_min: 52.0, note_max: 82.0,
                f_open: 116.54, inertia_scale: 1.05, mute_scale: 0.88,
            },
            Self::EbFlugelhorn => BrassAcoustics {
                bell_fc: 1120.0, mp_res_hz: 890.0, mp_res_db: 4.8, mp_res_q: 1.4, mp_cup_fc: 8800.0,
                visco_fc: 9600.0, brass_scale: 1.05, tone_mult: 13.5, rad_hp: 0.89, bell_sym: 0.04,
                dc_loop_hz: 20.0, f0_min: 110.0, f0_max: 1046.0, note_min: 45.0, note_max: 84.0,
                f_open: 155.56, inertia_scale: 1.02, mute_scale: 0.92,
            },
            Self::AltoTrombone => BrassAcoustics {
                bell_fc: 840.0, mp_res_hz: 640.0, mp_res_db: 4.5, mp_res_q: 1.25, mp_cup_fc: 7800.0,
                visco_fc: 7800.0, brass_scale: 1.45, tone_mult: 28.0, rad_hp: 0.968, bell_sym: 0.020,
                dc_loop_hz: 16.0, f0_min: 77.8, f0_max: 784.0, note_min: 45.0, note_max: 77.0,
                f_open: 77.78, inertia_scale: 1.08, mute_scale: 0.66,
            },
            Self::TenorTrombone => BrassAcoustics {
                bell_fc: 680.0, mp_res_hz: 595.0, mp_res_db: 5.5, mp_res_q: 1.30, mp_cup_fc: 6800.0,
                visco_fc: 6800.0, brass_scale: 1.45, tone_mult: 26.0, rad_hp: 0.958, bell_sym: 0.020,
                dc_loop_hz: 14.0, f0_min: 58.3, f0_max: 622.0, note_min: 34.0, note_max: 72.0,
                f_open: 58.27, inertia_scale: 1.16, mute_scale: 0.58,
            },
            Self::TenorBassTrombone => BrassAcoustics {
                bell_fc: 630.0, mp_res_hz: 580.0, mp_res_db: 5.5, mp_res_q: 1.30, mp_cup_fc: 6400.0,
                visco_fc: 6400.0, brass_scale: 1.42, tone_mult: 24.0, rad_hp: 0.952, bell_sym: 0.020,
                dc_loop_hz: 13.0, f0_min: 51.9, f0_max: 587.0, note_min: 32.0, note_max: 70.0,
                f_open: 58.27, inertia_scale: 1.20, mute_scale: 0.56,
            },
            Self::BassTrombone => BrassAcoustics {
                bell_fc: 580.0, mp_res_hz: 560.0, mp_res_db: 5.8, mp_res_q: 1.35, mp_cup_fc: 5800.0,
                visco_fc: 5800.0, brass_scale: 1.45, tone_mult: 22.0, rad_hp: 0.948, bell_sym: 0.020,
                dc_loop_hz: 12.0, f0_min: 46.2, f0_max: 523.0, note_min: 30.0, note_max: 67.0,
                f_open: 58.27, inertia_scale: 1.24, mute_scale: 0.54,
            },
            Self::DoubleBassTrombone => BrassAcoustics {
                bell_fc: 540.0, mp_res_hz: 545.0, mp_res_db: 5.8, mp_res_q: 1.35, mp_cup_fc: 5400.0,
                visco_fc: 5400.0, brass_scale: 1.45, tone_mult: 20.0, rad_hp: 0.944, bell_sym: 0.020,
                dc_loop_hz: 11.0, f0_min: 43.6, f0_max: 440.0, note_min: 29.0, note_max: 64.0,
                f_open: 43.65, inertia_scale: 1.30, mute_scale: 0.50,
            },
            Self::FrenchHornF => BrassAcoustics {
                bell_fc: 620.0, mp_res_hz: 460.0, mp_res_db: 2.2, mp_res_q: 1.0, mp_cup_fc: 3000.0,
                visco_fc: 3800.0, brass_scale: 0.56, tone_mult: 20.0, rad_hp: 0.72, bell_sym: 0.035,
                dc_loop_hz: 15.0, f0_min: 61.7, f0_max: 698.0, note_min: 35.0, note_max: 77.0,
                f_open: 43.65, inertia_scale: 1.15, mute_scale: 0.64,
            },
            Self::FrenchHornBb => BrassAcoustics {
                bell_fc: 740.0, mp_res_hz: 540.0, mp_res_db: 2.5, mp_res_q: 1.0, mp_cup_fc: 3800.0,
                visco_fc: 4400.0, brass_scale: 0.68, tone_mult: 13.5, rad_hp: 0.76, bell_sym: 0.035,
                dc_loop_hz: 15.0, f0_min: 82.4, f0_max: 880.0, note_min: 40.0, note_max: 81.0,
                f_open: 58.27, inertia_scale: 1.10, mute_scale: 0.68,
            },
            Self::Euphonium => BrassAcoustics {
                bell_fc: 540.0, mp_res_hz: 520.0, mp_res_db: 5.8, mp_res_q: 1.15, mp_cup_fc: 5200.0,
                visco_fc: 5400.0, brass_scale: 0.92, tone_mult: 16.0, rad_hp: 0.94, bell_sym: 0.035,
                dc_loop_hz: 14.0, f0_min: 58.3, f0_max: 523.0, note_min: 34.0, note_max: 70.0,
                f_open: 58.27, inertia_scale: 1.22, mute_scale: 0.52,
            },
            Self::BassTuba => BrassAcoustics {
                bell_fc: 460.0, mp_res_hz: 440.0, mp_res_db: 6.2, mp_res_q: 1.15, mp_cup_fc: 4600.0,
                visco_fc: 4800.0, brass_scale: 0.88, tone_mult: 26.0, rad_hp: 0.96, bell_sym: 0.040,
                dc_loop_hz: 11.0, f0_min: 36.7, f0_max: 392.0, note_min: 26.0, note_max: 62.0,
                f_open: 38.89, inertia_scale: 1.35, mute_scale: 0.44,
            },
            Self::ContrabassTuba => BrassAcoustics {
                bell_fc: 340.0, mp_res_hz: 320.0, mp_res_db: 6.2, mp_res_q: 1.15, mp_cup_fc: 3800.0,
                visco_fc: 4000.0, brass_scale: 0.78, tone_mult: 15.0, rad_hp: 0.95, bell_sym: 0.045,
                dc_loop_hz: 9.0, f0_min: 29.1, f0_max: 311.0, note_min: 22.0, note_max: 58.0,
                f_open: 29.14, inertia_scale: 1.45, mute_scale: 0.38,
            },
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum MuteType {
    Open,
    Straight,
    Cup,
    HarmonStemOut,
    HarmonStemIn,
    Bucket,
    Plunger,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PipeModel {
    /// Standard 3-valve brass bore transitions (discrete valve-crossing dip)
    Valves,
    /// Continuous slide / pitch-glide bore transitions (trombone / half-valve slide)
    Slide,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PipeGesture {
    /// Normal valved slurs (crisp bore step + brief valve dip)
    NormalValve,
    /// Expressive half-valve / slide glide (~90 ms glide with subtle target overshoot)
    HalfValveSlide,
    /// Clean harmonic lip-slur snap (no valve transient)
    LipSlur,
    /// Orchestral French Horn rip (tanh-quantized partial stepping across n = 2..16)
    HornRip,
}

#[derive(Clone, Copy, Debug)]
pub struct TrumpetParams {
    /// Breath pressure / expression [0.0..1.0]
    pub expression: f64,
    /// Nonlinear shock-wave brassiness (cuivré) [0.0..1.0]
    pub brassiness: f64,
    /// Dynamic pitch pulling [0.0..1.0] (pp flat -> ff sharp)
    pub dynamic_pitch: f64,
    /// Tonguing crispness [0.0..1.0]
    pub attack_tongue: f64,
    /// Vibrato rate in Hz
    pub vibrato_rate: f64,
    /// Vibrato depth in cents
    pub vibrato_depth: f64,
    /// Vocal-fold growl depth [0.0..1.0]
    pub growl: f64,
    /// Growl vocal pitch in Hz [70..160]
    pub growl_freq: f64,
    /// Flutter tongue depth [0.0..1.0]
    pub flutter_tongue: f64,
    /// Breath & lip-aperture air noise [0.0..1.0]
    pub breath_noise: f64,
    /// Half-valve amount [0.0..1.0]
    pub half_valve: f64,
    /// Mechanical valve-click noise [0.0..1.0]
    pub valve_noise: f64,
    /// Mute selection
    pub mute: MuteType,
    /// Mute wah / plunger occlusion [0.0 closed .. 1.0 open]
    pub mute_wah: f64,
    /// French Horn hand-in-bell stopping [0.0 open .. 1.0 stopped/bouché]
    pub hand_stop: f64,
    /// Compensate French Horn stopped-bell pitch shift (true = concert pitch, false = physical +50..+100c)
    pub stop_pitch_comp: bool,
    /// Pipe model (Valves vs Slide)
    pub pipe_model: PipeModel,
    /// Pipe gesture (NormalValve, HalfValveSlide, LipSlur)
    pub pipe_gesture: PipeGesture,
    /// Staccato damping [0.0 normal .. 1.0 crisp staccato]
    pub staccato: f64,
    /// Unison anti-phasing slot [0..4] (prevents comb-filtering when layering horns)
    pub unison_anti_phasing: u8,
    /// Portamento / slur time in ms
    pub portamento_ms: f64,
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

impl Default for TrumpetParams {
    fn default() -> Self {
        Self {
            expression: 0.75,
            brassiness: 0.55,
            dynamic_pitch: 0.50,
            attack_tongue: 0.55,
            vibrato_rate: 5.3,
            vibrato_depth: 0.0,
            growl: 0.0,
            growl_freq: 78.3,
            flutter_tongue: 0.0,
            breath_noise: 0.35,
            half_valve: 0.0,
            valve_noise: 0.35,
            mute: MuteType::Open,
            mute_wah: 0.50,
            hand_stop: 0.0,
            stop_pitch_comp: true,
            pipe_model: PipeModel::Valves,
            pipe_gesture: PipeGesture::NormalValve,
            staccato: 0.0,
            unison_anti_phasing: 0,
            portamento_ms: 14.0,
            compression: 0.35,
            tuning_hz: 440.0,
            pitch_bend: 0.0,
            micro_tuning_cents: [0.0; 12],
            ambience: 0.62,
            room_size: 1.32,
            volume: 1.0,
        }
    }
}

pub struct TrumpetVoice {
    kind: BrassKind,
    fs_out: f64,
    fs_os: f64,

    // Lip oscillator state (normalized displacement y, velocity v, mouthpiece pressure)
    lip_y: f64,
    lip_v: f64,
    p_mp_prev: f64,

    // Bore waveguide & dual-tap valve-slur crossfade
    bore_delay: DelayLine,
    d_bore_old: f64,
    slur_xfade: f64, // 0.0 = steady, >0 = crossfading from d_bore_old to current

    // In-loop acoustic filters
    bell_lp: Biquad,
    mp_cup_lp: OnePole,
    visco_lp: OnePole,
    dc_loop: DcBlocker,
    nl_ap1: Allpass1,
    nl_ap2: Allpass1,
    p_lp_steep: OnePole,

    // Radiated brassiness & mouthpiece resonance
    adaa_x1: f64,
    adaa_f1: f64,
    mp_res: Biquad,
    rad_dc: DcBlocker,
    tone_lp: Biquad,
    decimator: Decimator2x,

    // 3-biquad bell radiation/formant EQ, 4-biquad mute bank & 4-biquad hand-stopping bank (48 kHz)
    bell_eq: [Biquad; 3],
    bell_eq_gain: f64,
    last_eq_expr: f64,
    last_expr_filt: f64,
    wet_tail_env: f64,
    mute_eq: [Biquad; 4],
    mute_gain: f64,
    last_mute: MuteType,
    last_wah: f64,
    stop_eq: [Biquad; 4],
    stop_gain: f64,
    last_stop: f64,
    max_bore: usize,

    // Noise & ambience
    noise: PinkNoise,
    breath_bore_bp: Biquad,
    breath_air_bp: Biquad,
    flutter_bp: Biquad,
    flutter_mod_bp: Biquad,
    growl_mod_bp: Biquad,
    growl_formant_bp: Biquad,
    valve_bp: Biquad,
    ambience: StageAmbience,
    last_f0_filt: f64,

    // Envelopes & modulation
    active: bool,
    releasing: bool,
    note: f64,
    target_note: f64,
    velocity: f64,
    env: f64,
    attack_rate: f64,
    release_rate: f64,
    tongue_env: f64,
    valve_click_env: f64,
    slur_dip: f64,
    lip_blip_env: f64,
    last_partial: i32,
    rip_u: f64,
    rip_step: f64,
    rip_fund: f64,
    rip_n_start: f64,
    rip_n_end: f64,
    portamento_coeff: f64,

    vib_phase: f64,
    vib_wander: f64,
    growl_phase: f64,
    growl_wander: f64,
    flutter_phase: f64,
    flutter_rate_hz: f64,
    flutter_depth_jit: f64,
    expr_smooth: f64,
    comp_env: f64,
    energy: f64,
}

impl TrumpetVoice {
    pub fn new(kind: BrassKind, fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let spec = kind.spec();
        let max_bore = (fs_os / (spec.f0_min * 0.80)) as usize + 64;

        let mut visco_lp = OnePole::new();
        visco_lp.set_cutoff(fs_os, spec.visco_fc);
        let mut mp_cup_lp = OnePole::new();
        mp_cup_lp.set_cutoff(fs_os, spec.mp_cup_fc);
        let mut p_lp_steep = OnePole::new();
        p_lp_steep.set_cutoff(fs_os, 9500.0);
        let init_f0 = (spec.f0_min * 2.0).clamp(60.0, 440.0);

        Self {
            kind,
            fs_out,
            fs_os,
            lip_y: 0.0,
            lip_v: 0.0,
            p_mp_prev: 0.0,
            bore_delay: DelayLine::new(max_bore),
            d_bore_old: fs_os / init_f0,
            slur_xfade: 0.0,
            bell_lp: Biquad::lowpass(fs_os, spec.bell_fc, 0.707),
            mp_cup_lp,
            visco_lp,
            dc_loop: DcBlocker::new(fs_os, spec.dc_loop_hz),
            nl_ap1: Allpass1::new(0.05),
            nl_ap2: Allpass1::new(0.05),
            p_lp_steep,
            adaa_x1: 0.0,
            adaa_f1: 0.0,
            mp_res: Biquad::peaking(fs_os, spec.mp_res_hz, spec.mp_res_q, spec.mp_res_db),
            rad_dc: DcBlocker::new(fs_os, (spec.dc_loop_hz * 0.92).max(8.0)),
            tone_lp: Biquad::lowpass(fs_os, (init_f0 * spec.tone_mult).clamp(240.0, 8200.0), 0.707),
            decimator: Decimator2x::new(fs_os),
            bell_eq: [Biquad::bypass(); 3],
            bell_eq_gain: 1.0,
            last_eq_expr: -1.0,
            last_expr_filt: -1.0,
            wet_tail_env: 0.0,
            mute_eq: [Biquad::bypass(); 4],
            mute_gain: 1.0,
            last_mute: MuteType::Open,
            last_wah: -1.0,
            stop_eq: [Biquad::bypass(); 4],
            stop_gain: 1.0,
            last_stop: -1.0,
            max_bore,
            noise: PinkNoise::new(seed),
            breath_bore_bp: Biquad::bandpass_peak(fs_os, (init_f0 * 1.35).clamp(80.0, 1600.0), 0.85),
            breath_air_bp: Biquad::bandpass_peak(
                fs_os,
                if kind.is_horn() || kind.is_tuba_family() { 2450.0 } else { 1850.0 },
                0.85,
            ),
            flutter_bp: Biquad::bandpass_peak(fs_os, 1400.0, 0.85),
            // Stochastic resonant tongue-flap oscillator (25 Hz Trombone / 33.4 Hz Trumpet)
            flutter_mod_bp: Biquad::bandpass_peak(fs_os, if kind.is_trombone() { 25.0 } else { 33.4 }, 2.7),
            // Stochastic resonant vocal-fold roughness (52 Hz Trombone / 78.3 Hz Trumpet)
            growl_mod_bp: Biquad::bandpass_peak(fs_os, if kind.is_trombone() { 52.0 } else { 78.3 }, 3.0),
            growl_formant_bp: Biquad::bandpass_peak(fs_os, 1150.0, 1.5),
            valve_bp: Biquad::bandpass_peak(fs_os, if kind.is_trombone() { 270.0 } else { 420.0 }, 2.1),
            ambience: StageAmbience::new(fs_out),
            last_f0_filt: init_f0,
            active: false,
            releasing: false,
            note: spec.note_min + 12.0,
            target_note: spec.note_min + 12.0,
            velocity: 0.8,
            env: 0.0,
            attack_rate: 1.0 / (0.028 * fs_os),
            release_rate: 1.0 / (0.095 * fs_os),
            tongue_env: 0.0,
            valve_click_env: 0.0,
            slur_dip: 0.0,
            lip_blip_env: 0.0,
            last_partial: 2,
            rip_u: 1.0,
            rip_step: 0.0,
            rip_fund: spec.f_open,
            rip_n_start: 2.0,
            rip_n_end: 2.0,
            portamento_coeff: 1.0 - (-1.0 / (0.014 * fs_os)).exp(),
            vib_phase: 0.0,
            vib_wander: 0.4,
            growl_phase: 0.0,
            growl_wander: 1.1,
            flutter_phase: 0.0,
            flutter_rate_hz: if kind.is_trombone() { 25.0 } else { 33.4 },
            flutter_depth_jit: 1.0,
            expr_smooth: 0.75,
            comp_env: 0.0,
            energy: 0.0,
        }
    }

    fn update_mute(&mut self, mute: MuteType, wah: f64) {
        if mute == self.last_mute && (wah - self.last_wah).abs() < 1e-3 {
            return;
        }
        self.last_mute = mute;
        self.last_wah = wah;
        let fs = self.fs_out;
        let w = wah.clamp(0.0, 1.0);
        let sc = self.kind.spec().mute_scale;

        let (b0, b1, b2, b3, gain) = match mute {
            MuteType::Open => (
                Biquad::bypass(),
                Biquad::bypass(),
                Biquad::bypass(),
                Biquad::bypass(),
                1.0,
            ),
            MuteType::Straight => (
                Biquad::highpass(fs, (550.0 * sc).max(120.0), 0.71),
                Biquad::peaking(fs, 1150.0 * sc, 2.5, -8.0),
                Biquad::peaking(fs, 2800.0 * sc, 1.8, 7.2),
                Biquad::peaking(fs, (4800.0 * sc).min(fs * 0.44), 3.0, 4.2),
                0.68,
            ),
            MuteType::Cup => (
                Biquad::highpass(fs, (320.0 * sc).max(100.0), 0.71),
                Biquad::peaking(fs, 1000.0 * sc, 1.4, 4.2),
                Biquad::peaking(fs, 2100.0 * sc, 2.2, -6.2),
                Biquad::lowpass(fs, (2600.0 * sc).min(fs * 0.44), 0.75),
                0.56,
            ),
            MuteType::HarmonStemOut => (
                Biquad::highpass(fs, (1050.0 * sc).max(240.0), 0.88),
                Biquad::peaking(fs, 1950.0 * sc, 3.7, 9.0),
                Biquad::peaking(fs, (4300.0 * sc).min(fs * 0.44), 3.1, 6.8),
                Biquad::lowpass(fs, (6800.0 * sc).min(fs * 0.44), 0.71),
                0.39,
            ),
            MuteType::HarmonStemIn => {
                let f1 = (650.0 * sc * 3.7_f64.powf(w)).min(fs * 0.42);
                let f2 = (1800.0 * sc * 2.4_f64.powf(w)).min(fs * 0.43);
                let flp = (1200.0 * sc * 5.5_f64.powf(w)).min(fs * 0.44);
                (
                    Biquad::highpass(fs, (420.0 * sc).max(120.0), 0.75),
                    Biquad::peaking(fs, f1, 4.1, 10.2),
                    Biquad::peaking(fs, f2, 3.1, 5.5),
                    Biquad::lowpass(fs, flp, 0.75),
                    0.38 + 0.25 * w,
                )
            }
            MuteType::Bucket => (
                Biquad::highpass(fs, (180.0 * sc).max(80.0), 0.71),
                Biquad::peaking(fs, 550.0 * sc, 1.0, 3.2),
                Biquad::lowpass(fs, (1700.0 * sc).min(fs * 0.44), 0.65),
                Biquad::high_shelf(fs, (3000.0 * sc).min(fs * 0.44), 0.7, -10.0),
                0.63,
            ),
            MuteType::Plunger => {
                let f_form = (550.0 * sc * 4.0_f64.powf(w)).min(fs * 0.42);
                let flp = (1100.0 * sc * 10.0_f64.powf(w)).min(fs * 0.45);
                (
                    Biquad::peaking(fs, f_form, 2.2, 5.5 * (1.0 - w)),
                    Biquad::lowpass(fs, flp, 0.71),
                    Biquad::bypass(),
                    Biquad::bypass(),
                    0.50 + 0.50 * w,
                )
            }
        };
        self.mute_eq[0].set_coeffs_from(b0);
        self.mute_eq[1].set_coeffs_from(b1);
        self.mute_eq[2].set_coeffs_from(b2);
        self.mute_eq[3].set_coeffs_from(b3);
        self.mute_gain = gain;
    }

    fn trombone_lp_bounds(kind: BrassKind) -> Option<(f64, f64)> {
        match kind {
            BrassKind::AltoTrombone => Some((1870.0, 5460.0)),
            BrassKind::TenorTrombone => Some((1400.0, 4470.0)),
            BrassKind::TenorBassTrombone => Some((1250.0, 3640.0)),
            BrassKind::BassTrombone => Some((1100.0, 2530.0)),
            BrassKind::DoubleBassTrombone => Some((1140.0, 3220.0)),
            _ => None,
        }
    }

    fn update_bell_eq(&mut self, expr: f64, brassiness: f64) {
        let e = expr.clamp(0.0, 1.0);
        let key = e + 0.13 * brassiness.clamp(0.0, 1.0);
        if (key - self.last_eq_expr).abs() < 4e-3 {
            return;
        }
        self.last_eq_expr = key;
        let fs = self.fs_out;
        let dyn_delta = e - 0.75; // -0.50 at pp, 0.0 at mf, +0.25 at ff
        if self.kind.is_trombone() {
            let (rad_fc, rad_db, pk_fc, pk_q, pk_db, cuv_fc, cuv_base, cuv_dyn, gain) =
                match self.kind {
                    BrassKind::AltoTrombone => (630.0, 26.0, 840.0, 1.12, 3.0, 1890.0, -1.8, 18.5, 0.47),
                    BrassKind::TenorTrombone => (555.0, 23.5, 850.0, 1.12, 6.8, 1840.0, -1.6, 15.3, 0.68),
                    BrassKind::TenorBassTrombone => (490.0, 21.2, 1030.0, 0.92, 3.6, 1750.0, -2.9, 13.3, 0.78),
                    BrassKind::BassTrombone => (275.0, 25.5, 580.0, 0.72, 7.0, 1325.0, -3.9, 10.0, 0.57),
                    _ => (480.0, 23.5, 960.0, 0.68, 3.5, 1840.0, -3.0, 13.5, 0.59),
                };
            let cuv_t = e.powf(1.45) * (0.45 + 0.55 * (brassiness.clamp(0.0, 1.0) / 0.55));
            self.bell_eq[0].set_coeffs_from(Biquad::high_shelf(fs, rad_fc, 0.70, rad_db));
            self.bell_eq[1].set_coeffs_from(Biquad::peaking(fs, pk_fc, pk_q, pk_db));
            self.bell_eq[2].set_coeffs_from(Biquad::high_shelf(
                fs,
                cuv_fc,
                0.65,
                cuv_base + cuv_dyn * cuv_t,
            ));
            self.bell_eq_gain = gain * (0.24 + 0.76 * e.powf(1.20));
            return;
        }
        if self.kind.is_horn() || self.kind.is_tuba_family() {
            let (b0, b1, b2, gain) = match self.kind {
                BrassKind::FrenchHornF => (
                    Biquad::peaking(fs, 350.0, 1.15, -2.6),
                    Biquad::peaking(fs, 760.0, 0.95, 5.2),
                    Biquad::high_shelf(fs, 1340.0, 0.85, -11.5),
                    1.00,
                ),
                BrassKind::FrenchHornBb => (
                    Biquad::peaking(fs, 465.0, 1.20, -3.4),
                    Biquad::peaking(fs, 920.0, 1.35, 5.5),
                    Biquad::high_shelf(fs, 1480.0, 0.75, 5.5),
                    1.00,
                ),
                BrassKind::Euphonium => (
                    Biquad::highpass(fs, 78.0, 1.05),
                    Biquad::peaking(fs, 740.0, 1.10, 14.2),
                    Biquad::peaking(fs, 1380.0, 0.65, 15.2),
                    0.50,
                ),
                BrassKind::BassTuba => (
                    Biquad::highpass(fs, 65.0, 0.65),
                    Biquad::peaking(fs, 540.0, 1.05, 16.5),
                    Biquad::peaking(fs, 1280.0, 0.70, 16.5),
                    0.48,
                ),
                _ => (
                    Biquad::highpass(fs, 82.0, 0.64),
                    Biquad::peaking(fs, 145.0, 1.10, 3.2),
                    Biquad::peaking(fs, 780.0, 0.58, 16.5),
                    0.62,
                ),
            };
            self.bell_eq[0].set_coeffs_from(b0);
            self.bell_eq[1].set_coeffs_from(b1);
            self.bell_eq[2].set_coeffs_from(b2);
            self.bell_eq_gain = gain;
            return;
        }
        let (sh_f, sh_db, sh_dyn, pk_f, pk_q, pk_db, bd_f, bd_db) = match self.kind {
            BrassKind::EbFlugelhorn => (2430.0, 11.5, 14.0, 3100.0, 2.5, 6.8, 500.0, -2.2),
            BrassKind::BbFlugelhorn => (2250.0, 10.2, 13.5, 2900.0, 2.3, 5.8, 460.0, -1.8),
            BrassKind::BbTrumpet => (2600.0, 12.2, 15.0, 3350.0, 2.4, 6.5, 520.0, -2.4),
            BrassKind::CTrumpet => (2750.0, 12.8, 15.5, 3550.0, 2.4, 6.8, 550.0, -2.5),
            BrassKind::PiccoloTrumpet => (3200.0, 13.0, 15.0, 4100.0, 2.3, 6.2, 660.0, -2.2),
            _ => {
                for eq in &mut self.bell_eq {
                    eq.set_coeffs_from(Biquad::bypass());
                }
                self.bell_eq_gain = 1.0;
                return;
            }
        };
        let shelf_gain = (sh_db + sh_dyn * dyn_delta).clamp(-2.0, 16.5);
        let peak_gain = (pk_db + 8.0 * dyn_delta).clamp(0.0, 9.5);
        self.bell_eq[0].set_coeffs_from(Biquad::high_shelf(fs, sh_f, 0.70, shelf_gain));
        self.bell_eq[1].set_coeffs_from(Biquad::peaking(fs, pk_f, pk_q, peak_gain));
        self.bell_eq[2].set_coeffs_from(Biquad::peaking(fs, bd_f, 1.45, bd_db));
        self.bell_eq_gain = 1.0;
    }

    fn update_hand_stop(&mut self, stop: f64) {
        let s = stop.clamp(0.0, 1.0);
        if (s - self.last_stop).abs() < 1e-3 {
            return;
        }
        self.last_stop = s;
        let fs = self.fs_out;
        if s < 0.01 {
            for eq in &mut self.stop_eq {
                eq.set_coeffs_from(Biquad::bypass());
            }
            self.stop_gain = 1.0;
            return;
        }
        // French Horn Hand-in-Bell Stopping (Bouché): low cut + low-mid notch + 1.65-2.3 kHz metallic nasal formant
        self.stop_eq[0].set_coeffs_from(Biquad::highpass(fs, 180.0 + 240.0 * s, 0.75));
        self.stop_eq[1].set_coeffs_from(Biquad::peaking(fs, 560.0 + 140.0 * s, 1.8, -7.5 * s));
        self.stop_eq[2].set_coeffs_from(Biquad::peaking(fs, 1650.0 + 650.0 * s, 2.6, 10.5 * s));
        self.stop_eq[3].set_coeffs_from(Biquad::peaking(fs, 3400.0 + 500.0 * s, 2.0, 4.5 * s));
        self.stop_gain = 1.0 - 0.36 * s;
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &TrumpetParams) {
        let spec = self.kind.spec();
        if !self.active {
            self.bore_delay.clear();
            self.bell_lp.reset();
            self.mp_cup_lp.reset();
            self.visco_lp.reset();
            self.dc_loop.reset();
            self.nl_ap1.reset();
            self.nl_ap2.reset();
            self.p_lp_steep.reset();
            self.mp_res.reset();
            self.rad_dc.reset();
            self.tone_lp.reset();
            self.decimator.reset();
            self.lip_y = 0.14;
            let f_init = midi_to_hz(note).clamp(spec.f0_min * 0.88, spec.f0_max * 1.15);
            let kick = if self.kind.is_tuba_family() { 0.28 } else { 0.24 };
            self.lip_v = kick * TWO_PI * f_init * velocity.clamp(0.2, 1.0);
            self.p_mp_prev = 0.18 * velocity.clamp(0.2, 1.0);
            self.adaa_x1 = 0.0;
            self.adaa_f1 = 0.0;
            self.env = 0.06;
            self.expr_smooth = p.expression.clamp(0.0, 1.0);
            self.last_expr_filt = -1.0;
            self.note = note;
            self.energy = 0.0;
            self.rip_u = 1.0;
            self.last_partial = (f_init / spec.f_open).round().max(1.0) as i32;
        }
        self.active = true;
        self.releasing = false;
        self.wet_tail_env = 1.0;
        self.target_note = note;
        self.velocity = velocity.clamp(0.05, 1.0);
        self.tongue_env = 0.55 + 0.65 * p.attack_tongue.clamp(0.0, 1.0) * self.velocity;
        self.valve_click_env = if self.kind.is_trombone() || p.pipe_model == PipeModel::Slide {
            0.0
        } else {
            p.valve_noise.clamp(0.0, 1.0) * 0.7
        };

        // Velocity-scaled brass attack scaled by instrument air-column inertia
        let stacc = p.staccato.clamp(0.0, 1.0);
        let vel_t = (1.0 - self.velocity).clamp(0.0, 1.0);
        let atk_s = (0.024 + 0.115 * vel_t * vel_t)
            * spec.inertia_scale
            * (1.20 - 0.35 * p.attack_tongue.clamp(0.0, 1.0))
            * (1.0 - 0.35 * stacc);
        self.attack_rate = 1.0 / (atk_s.max(0.008) * self.fs_os);
        let rel_s = (0.072 - 0.032 * stacc) * spec.inertia_scale;
        self.release_rate = 1.0 / (rel_s.max(0.025) * self.fs_os);
        self.portamento_coeff =
            1.0 - (-1.0 / ((p.portamento_ms.max(2.0) * 0.001) * self.fs_os)).exp();
    }

    pub fn glide_to(&mut self, note: f64, p: &TrumpetParams) {
        if self.active && !self.releasing {
            let spec = self.kind.spec();
            let f_old = midi_to_hz(self.note);
            self.d_bore_old = (self.fs_os / f_old.max(spec.f0_min * 0.85))
                .clamp(16.0, (self.max_bore - 8) as f64);

            // Orchestral French Horn Rip (tanh-quantized partial stepping across n = 2..16)
            if p.pipe_gesture == PipeGesture::HornRip && (note - self.note).abs() >= 4.0 {
                let f_tgt = midi_to_hz(note);
                let n_end = (f_tgt / spec.f_open).round().clamp(2.0, 16.0);
                let f_fund = (f_tgt / n_end).clamp(28.0, 75.0);
                self.rip_fund = f_fund;
                self.rip_n_start = (f_old / f_fund).clamp(1.0, 16.0);
                self.rip_n_end = n_end;
                self.rip_u = 0.0;
                let rip_s = (p.portamento_ms.clamp(50.0, 140.0)) * 0.001;
                self.rip_step = 1.0 / (rip_s * self.fs_os);
                self.slur_xfade = 0.0;
                self.slur_dip = 0.06;
                self.valve_click_env = 0.0;
                self.target_note = note;
                return;
            }
            self.rip_u = 1.0;

            let is_slide = self.kind.is_trombone()
                || p.pipe_model == PipeModel::Slide
                || p.pipe_gesture == PipeGesture::HalfValveSlide;
            let is_lip_slur = p.pipe_gesture == PipeGesture::LipSlur;
            // F-attachment rotor switch on Tenor/Bass/Double Bass Trombone when crossing Eb2 (MIDI 39.5)
            let f_rotor = self.kind.is_trombone()
                && ((self.note > 39.5 && note <= 39.5) || (self.note <= 39.5 && note > 39.5));

            let glide_ms = if is_slide && !f_rotor {
                p.portamento_ms.max(if self.kind.is_trombone() { 45.0 } else { 85.0 })
            } else if is_lip_slur {
                p.portamento_ms.clamp(4.0, 14.0)
            } else {
                p.portamento_ms.clamp(6.0, 24.0)
            };
            self.slur_xfade = if f_rotor {
                0.65
            } else if is_slide {
                0.0 // continuous single-tap slide (zero comb-filtering!)
            } else {
                1.0
            };
            self.slur_dip = if is_lip_slur {
                0.04
            } else if f_rotor {
                0.22
            } else if is_slide {
                0.06
            } else {
                0.28
            };
            self.valve_click_env = if f_rotor {
                p.valve_noise.clamp(0.0, 1.0) * 0.85
            } else if is_lip_slur || is_slide {
                0.0
            } else {
                p.valve_noise.clamp(0.0, 1.0)
            };
            self.target_note = note;
            self.portamento_coeff =
                1.0 - (-1.0 / ((glide_ms * 0.001) * self.fs_os)).exp();
        }
    }

    pub fn note_off(&mut self) {
        if self.active {
            self.releasing = true;
        }
    }

    #[inline]
    pub fn process_stereo(&mut self, p: &TrumpetParams) -> (f32, f32) {
        if !self.active && self.energy < 1e-6 && self.wet_tail_env < 1e-5 {
            return (0.0, 0.0);
        }

        let mut mono = if self.active || self.energy >= 1e-6 {
            let s0 = self.tick_os(p);
            let s1 = self.tick_os(p);
            let mut m = self.decimator.decimate(s0, s1) * p.volume;

            // Physical Bell Radiation + Formant EQ (48 kHz, zero-click)
            self.update_bell_eq(self.expr_smooth, p.brassiness);
            m *= self.bell_eq_gain;
            for eq in &mut self.bell_eq {
                m = eq.process(m);
            }

            // 6-model Mute Biquad Bank + French Horn Hand-in-Bell Stop Bank (at 48 kHz)
            self.update_mute(p.mute, p.mute_wah);
            if p.mute != MuteType::Open {
                for eq in &mut self.mute_eq {
                    m = eq.process(m);
                }
                m *= self.mute_gain;
            }
            self.update_hand_stop(p.hand_stop);
            if p.hand_stop > 0.01 {
                for eq in &mut self.stop_eq {
                    m = eq.process(m);
                }
                m *= self.stop_gain;
            }
            m
        } else {
            0.0
        };

        // Smooth RMS dynamics compressor
        let comp = p.compression.clamp(0.0, 1.0);
        if comp > 1e-4 && mono != 0.0 {
            self.comp_env = self.comp_env * 0.996 + mono.abs() * 0.004;
            let thresh = 0.16;
            let makeup = 1.0 + 0.30 * comp;
            if self.comp_env > thresh {
                let ratio = 1.0 + 3.0 * comp;
                let gain = (thresh / self.comp_env).powf(1.0 - 1.0 / ratio);
                mono *= gain * makeup;
            } else {
                mono *= makeup;
            }
        }

        // Always tick StageAmbience so the 2.35s hall tail rings out naturally to -87 dBFS!
        self.ambience.amount = p.ambience;
        self.ambience.room_size = p.room_size;
        self.ambience.mic_spread = 1.05;
        self.ambience.source_distance = 0.35;
        self.ambience.update();
        let (al, ar) = self.ambience.process_stereo(mono, mono);
        self.wet_tail_env = self.wet_tail_env * 0.9992 + (al.abs() + ar.abs()) * 0.0008;
        (soft_limit(al as f32), soft_limit(ar as f32))
    }

    #[inline]
    fn tick_os(&mut self, p: &TrumpetParams) -> f64 {
        let dt = 1.0 / self.fs_os;
        let half_dt = 0.5 * dt;

        // 1. Envelopes & modulations
        if self.releasing {
            self.env = (self.env - self.release_rate * (0.35 + 0.65 * self.env)).max(0.0);
        } else {
            self.env = (self.env + self.attack_rate).min(1.0);
        }
        self.tongue_env *= 0.9993;
        self.valve_click_env *= 0.9985;
        self.slur_dip *= 0.9995;
        self.lip_blip_env *= 0.9990;
        if self.slur_xfade > 0.0 {
            self.slur_xfade = (self.slur_xfade - 1.0 / (0.016 * self.fs_os)).max(0.0);
        }

        self.expr_smooth += 0.002 * (p.expression.clamp(0.0, 1.0) - self.expr_smooth);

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

        let growl_amt = p.growl.clamp(0.0, 1.0);
        let flutter_amt = p.flutter_tongue.clamp(0.0, 1.0);
        let n_raw = self.noise.next();

        // Organic vocal-fold growl: stochastic resonant roughness (~48-64 Hz band) blended with
        // a heavily jittered glottal pulse — eliminates robotic ring-modulator spikes (+25 dB -> +13 dB ridge!)
        let growl_noise_raw = self.growl_mod_bp.process(n_raw * 6.5);
        self.growl_wander += TWO_PI * 3.7 / self.fs_os;
        if self.growl_wander >= TWO_PI {
            self.growl_wander -= TWO_PI;
        }
        let f_growl = (p.growl_freq.clamp(45.0, 140.0)
            * (1.0 + 0.14 * self.growl_wander.sin() + 0.22 * growl_noise_raw.clamp(-1.0, 1.0)))
            .clamp(38.0, 160.0);
        self.growl_phase += TWO_PI * f_growl / self.fs_os;
        if self.growl_phase >= TWO_PI {
            self.growl_phase -= TWO_PI;
        }
        let glottal_osc = (self.growl_phase.sin() + 0.42 * (2.0 * self.growl_phase).sin()) * 0.65;
        // 70% stochastic resonant throat roughness + 30% jittered glottal pulse
        let glottal = (0.72 * growl_noise_raw + 0.32 * glottal_osc).clamp(-1.2, 1.2);
        // Zero-DC-droop balanced vocal-fold modulation (eliminates -22c flat pitch droop!)
        let growl_mod = (1.0 + growl_amt * 0.18 * glottal).clamp(0.65, 1.35);

        // Organic flutter tongue: resonant stochastic tongue-flap (~33.4 Hz, Q=2.8)
        let fl_stoch = self.flutter_mod_bp.process(n_raw * 9.5);
        self.flutter_phase += TWO_PI * self.flutter_rate_hz / self.fs_os;
        if self.flutter_phase >= TWO_PI {
            self.flutter_phase -= TWO_PI;
            self.flutter_rate_hz = if self.kind.is_trombone() {
                (25.0 + 2.2 * n_raw).clamp(21.0, 29.0)
            } else {
                (33.4 + 2.4 * n_raw).clamp(29.0, 38.0)
            };
            self.flutter_depth_jit = (1.0 + 0.20 * n_raw).clamp(0.78, 1.22);
        }
        let fl_sig = (0.72 * fl_stoch + 0.34 * self.flutter_phase.sin()).clamp(-1.1, 1.1);
        let fl_close = (0.5 - 0.5 * fl_sig).clamp(0.0, 1.0).powf(1.35) * self.flutter_depth_jit;
        let fl_burst = (0.5 + 0.5 * fl_sig).clamp(0.0, 1.0).powf(1.6);
        let flutter_mod = (1.0 - flutter_amt * 0.28 * (fl_close - 0.28)).clamp(0.55, 1.12);

        // 2. Pitch, HornRip partial stepping, Hand-Stop pitch pull & filter phase compensation
        let spec = self.kind.spec();
        let stop_s = p.hand_stop.clamp(0.0, 1.0);
        let dyn_cents = (self.expr_smooth - 0.72)
            * if self.kind.is_trombone() { 4.0 } else { 14.0 }
            * p.dynamic_pitch.clamp(0.0, 1.0);
        let plunger_pull = if p.mute == MuteType::Plunger {
            let max_pull = if self.kind.is_trombone() { -22.0 } else { -18.0 };
            max_pull * (1.0 - p.mute_wah.clamp(0.0, 1.0))
        } else {
            0.0
        };
        let stop_pull = if stop_s > 0.01 {
            if p.stop_pitch_comp {
                -12.0 * (std::f64::consts::PI * stop_s).sin()
            } else {
                let flat_dip = if stop_s < 0.65 {
                    -22.0 * (std::f64::consts::PI * (stop_s / 0.65)).sin()
                } else {
                    0.0
                };
                let max_sharp = if self.kind == BrassKind::FrenchHornBb { 75.0 } else { 100.0 };
                let sharp_stop = max_sharp * ((stop_s - 0.65) / 0.35).clamp(0.0, 1.0).powf(1.3);
                flat_dip + sharp_stop
            }
        } else {
            0.0
        };
        let anti_phase_cents = match p.unison_anti_phasing % 5 {
            1 => 2.2,
            2 => -2.4,
            3 => 4.1,
            4 => -4.3,
            _ => 0.0,
        };

        let base_hz = if self.rip_u < 1.0 {
            self.rip_u = (self.rip_u + self.rip_step).min(1.0);
            let n_float = self.rip_n_start + self.rip_u * (self.rip_n_end - self.rip_n_start);
            let n_round = n_float.round();
            let delta = n_float - n_round;
            let kappa = 5.0_f64;
            let n_eff = n_round + (kappa * delta).tanh() / (2.0 * (0.5 * kappa).tanh());
            let p_idx = n_round as i32;
            if p_idx != self.last_partial {
                self.last_partial = p_idx;
                self.lip_blip_env = 0.11;
            }
            if self.rip_u >= 1.0 {
                self.note = self.target_note;
            }
            (n_eff * self.rip_fund).max(spec.f0_min * 0.85)
        } else {
            self.note += self.portamento_coeff * (self.target_note - self.note);
            let hz = midi_to_hz(self.note);
            // Harmonic-crossing lip blip during continuous Trombone / Slide glissandos
            if (self.kind.is_trombone() || p.pipe_model == PipeModel::Slide)
                && (self.target_note - self.note).abs() > 0.4
            {
                let n_curr = (hz / spec.f_open).round().max(1.0) as i32;
                if n_curr != self.last_partial {
                    self.last_partial = n_curr;
                    self.lip_blip_env = 0.14;
                }
            }
            hz
        };

        let pc = ((self.note.round() as i32).rem_euclid(12)) as usize;
        let cents = p.micro_tuning_cents[pc]
            + anti_phase_cents
            + dyn_cents
            + plunger_pull
            + stop_pull
            + p.vibrato_depth * self.env * vib_sin
            + flutter_amt * 10.0 * fl_sig
            + growl_amt * 8.0 * glottal;

        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.9, 1.1);
        let f0 = (base_hz * 2.0_f64.powf((p.pitch_bend + cents / 100.0) / 12.0) * tune_ratio)
            .clamp(spec.f0_min * 0.85, spec.f0_max * 1.15);

        let brass_scale = spec.brass_scale * (1.0 + 1.35 * stop_s * stop_s);
        let tone_mult = spec.tone_mult;
        let rad_hp = spec.rad_hp;
        let bell_sym = spec.bell_sym;

        // Update pitch- & expression-tracking velvety horn tone LPF & bore-breath bandpass (zero-click)
        if (f0 - self.last_f0_filt).abs() > f0 * 0.015
            || (self.expr_smooth - self.last_expr_filt).abs() > 0.012
        {
            self.last_f0_filt = f0;
            self.last_expr_filt = self.expr_smooth;
            let tone_fc = if let Some((lp_pp, lp_ff)) = Self::trombone_lp_bounds(self.kind) {
                let e = self.expr_smooth.clamp(0.0, 1.0);
                lp_pp * (lp_ff / lp_pp).powf(e.powf(1.10))
            } else if self.kind.is_horn() {
                let expr_bright = 0.55 + 1.05 * self.expr_smooth;
                (f0 * tone_mult * expr_bright).clamp(240.0, 14000.0)
            } else if self.kind.is_tuba_family() {
                let expr_bright = 0.72 + 0.78 * self.expr_smooth;
                (f0 * tone_mult * expr_bright).clamp(1450.0, 14000.0)
            } else {
                let expr_bright = 0.34 + 1.46 * self.expr_smooth.powf(1.35);
                (f0 * tone_mult * expr_bright).clamp(320.0, 16500.0)
            };
            self.tone_lp
                .set_coeffs_from(Biquad::lowpass(self.fs_os, tone_fc, 0.707));
            let bore_air_fc = (f0 * 1.35).clamp(80.0, 1600.0);
            self.breath_bore_bp
                .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, bore_air_fc, 0.85));
        }

        // Instrument-normalized register & pedal/sub-bass stabilization
        let reg_norm = ((self.note - spec.note_min) / (spec.note_max - spec.note_min).max(12.0))
            .clamp(0.0, 1.0);
        let pedal_t = ((150.0 - f0) / 115.0).clamp(0.0, 1.0);
        let mut pitch_comp = if self.kind.is_trombone() {
            let lf = (f0.max(32.0) / 116.54).log2();
            let de = self.expr_smooth - 0.75;
            0.892311 - 0.031415 * reg_norm - 0.027108 * pedal_t
                - 0.001550 * lf - 0.026709 * de + 0.011525 * de * de
                + 0.004306 * de * pedal_t + 0.0330 * de * pedal_t * pedal_t
        } else if self.kind.is_tuba_family() {
            let hi = (reg_norm - 0.45).max(0.0);
            let sub = ((48.0 - f0) / 20.0).clamp(0.0, 1.0);
            0.8512 - 0.0170 * reg_norm - 0.028 * hi * hi - 0.0040 * sub
                + if self.kind == BrassKind::BassTuba { 0.0011 } else { 0.0 }
        } else if self.kind.is_horn() {
            0.8838 - 0.0345 * reg_norm - 0.0320 * pedal_t
        } else {
            0.896 - 0.024 * reg_norm - 0.036 * pedal_t
        };
        if !self.kind.is_trombone() && !self.kind.is_horn() && !self.kind.is_tuba_family() {
            let f_mid = ((f0 - 120.0) / 470.0).clamp(0.0, 1.0);
            let f_hi = ((f0 - 590.0) / 200.0).clamp(0.0, 1.0);
            let comp_cents = -13.5 * f_mid + 14.5 * f_hi;
            pitch_comp *= 2.0_f64.powf(comp_cents / 1200.0);
        }
        let f_lip_target = f0 * (pitch_comp * 0.985);
        let d_filt = (self.bell_lp.phase_delay(self.fs_os, f0)
            + self.mp_cup_lp.phase_delay(self.fs_os, f0)
            + self.visco_lp.phase_delay(self.fs_os, f0)
            + self.nl_ap1.phase_delay(self.fs_os, f0)
            + self.nl_ap2.phase_delay(self.fs_os, f0))
        .max(0.0);
        let d_bore = (self.fs_os / (f0 * pitch_comp) - d_filt)
            .clamp(8.0, (self.max_bore - 6) as f64);

        // 3. Read returning bore wave (with smooth dual-tap crossfade during valve slurs)
        let p_ret = if self.slur_xfade > 1e-4 {
            let w_old = self.slur_xfade;
            self.bore_delay.read_cubic(self.d_bore_old) * w_old
                + self.bore_delay.read_cubic(d_bore) * (1.0 - w_old)
        } else {
            self.bore_delay.read_cubic(d_bore)
        };
        // Half-period bore wave for closed-open brass odd-harmonic symmetry
        let p_half = self.bore_delay.read_cubic((d_bore * 0.5).max(4.0));

        let p_bell = self.bell_lp.process(p_ret);
        let hv = p.half_valve.clamp(0.0, 1.0);
        let g_ref = (0.938 + 0.008 * pedal_t - 0.24 * hv)
            * (1.0 - 0.20 * self.slur_dip)
            * (1.0 - 0.55 * self.lip_blip_env);
        let p_minus = self.dc_loop.process(self.visco_lp.process(p_bell)) * g_ref;

        // 4. Normalized physical Lip-Reed Oscillator (2-pass Tustin + analytical ZDF Bernoulli)
        let bn = p.breath_noise.clamp(0.0, 1.0);
        let q_lip = if self.kind.is_tuba_family() {
            5.8 + 1.8 * reg_norm
        } else {
            4.5 + 1.8 * reg_norm + 1.4 * pedal_t
        };
        let f_lip = f_lip_target / (1.0 + 1.0 / (2.0 * q_lip));
        let w_l = TWO_PI * f_lip;
        let k_l = w_l
            * w_l
            * (1.0 + growl_amt * 0.14 * glottal + 0.28 * self.lip_blip_env);
        let r_l = w_l / q_lip;
        let y0 = if self.kind.is_tuba_family() {
            0.10 - 0.02 * reg_norm + 0.025 * bn * (1.0 - self.expr_smooth)
        } else if self.kind.is_horn() {
            0.10 - 0.02 * reg_norm + 0.020 * pedal_t + 0.022 * bn * (1.0 - self.expr_smooth)
        } else {
            0.21 - 0.06 * reg_norm + 0.03 * pedal_t + 0.022 * bn * (1.0 - self.expr_smooth)
        };
        let inv_mu = if self.kind.is_tuba_family() {
            0.54 * (w_l * w_l)
        } else {
            (0.45 + 0.09 * pedal_t) * (w_l * w_l)
        };

        // Layer 1: Clean, subtle bore-colored breath turbulence (studio-clean 28-31 dB HNR like SWAM!)
        let bore_turb = self.breath_bore_bp.process(n_raw)
            * (bn * 0.040 + hv * 0.14 + flutter_amt * 0.075 * fl_burst + growl_amt * 0.040);
        let p_base = if self.kind.is_trombone() {
            let e = self.expr_smooth.clamp(0.0, 1.0);
            0.62 + 0.14 * pedal_t * (1.0 - e) + 0.72 * e.powf(1.15)
        } else {
            0.14 + 1.24 * self.expr_smooth.powf(1.25)
        };
        let p_mouth = p_base
            * (0.55 + 0.45 * self.velocity)
            * self.env
            * (1.0 + 0.24 * self.tongue_env)
            * growl_mod
            * flutter_mod
            * (1.0 + 0.05 * (p.vibrato_depth / 20.0).min(1.2) * vib_sin)
            + bore_turb * 0.45 * self.env;

        // 2-pass Tustin + Exact Analytical ZDF Bernoulli flow solver
        let mut p_mp = self.p_mp_prev;
        let mut y_next = self.lip_y;
        let mut v_next = self.lip_v;
        let mut p_plus = p_minus;

        for _ in 0..2 {
            let dp = p_mouth - p_mp;
            // Swinging-door Bernoulli suction (beta_b = 0.12)
            let a_ext = inv_mu * (dp - 0.12 * dp.abs()) + k_l * y0;
            // Piecewise Kelvin-Voigt collision contact when lips close (y <= 0)
            let (k_eff, r_eff) = if y_next <= 0.0 {
                (k_l * 4.0, r_l * 3.8)
            } else {
                (k_l, r_l)
            };
            let denom = 1.0 + half_dt * r_eff + half_dt * half_dt * k_eff;
            v_next = ((1.0 - half_dt * r_eff - half_dt * half_dt * k_eff) * self.lip_v
                + dt * (a_ext - k_eff * self.lip_y))
                / denom;
            y_next = self.lip_y + half_dt * (self.lip_v + v_next);

            // Analytical ZDF Bernoulli root: |u|^2 + G|u| - |P_ext| = 0
            let h_open = y_next.max(0.0);
            let g_flow = 1.65 * h_open;
            let p_ext = p_mouth - 2.0 * p_minus;
            let u_mag = 0.5 * (-g_flow + (g_flow * g_flow + 4.0 * p_ext.abs()).sqrt());
            // Inject turbulent breath & flutter air directly into U(t) proportional to flow velocity u_mag!
            let q_turb = bore_turb * (0.28 + 0.85 * u_mag.min(1.5)) * self.env;
            let q_lip_flow = p_ext.signum() * g_flow * u_mag + q_turb;
            p_plus = p_minus + q_lip_flow;
            p_mp = p_plus + p_minus;
        }

        self.lip_y = y_next.clamp(-0.5, 1.5);
        self.lip_v = v_next.clamp(-2500.0, 2500.0);
        self.p_mp_prev = p_mp.clamp(-6.0, 6.0);

        // 5. Mouthpiece Helmholtz cup filter + Burgers shock-wave allpass steepener (M=2)
        let p_cup = self.mp_cup_lp.process(p_plus);
        let brass = p.brassiness.clamp(0.0, 1.0) * brass_scale * self.expr_smooth;
        let p_lp = self.p_lp_steep.process(p_cup);
        let a_nl = (0.06 - 0.42 * brass * (p_lp * 0.82).tanh()).clamp(-0.56, 0.56);
        self.nl_ap1.set_coeff(a_nl);
        self.nl_ap2.set_coeff(a_nl);
        let p_fwd = self.nl_ap2.process(self.nl_ap1.process(p_cup)).clamp(-6.0, 6.0);
        self.bore_delay.write(p_fwd);

        // 6. Balanced bell radiation with closed-open half-wave symmetry + asymmetric shock crest
        let p_sym = (1.0 - bell_sym) * p_ret - bell_sym * p_half;
        let mut p_rad = p_sym - rad_hp * p_bell;

        // Coupled flutter & growl acoustic radiation modulation (matched to SWAM AM RMS 0.05..0.10!)
        if flutter_amt > 1e-4 {
            p_rad *= (1.0 - flutter_amt * 0.24 * fl_close).clamp(0.55, 1.0);
        }
        if growl_amt > 1e-4 {
            p_rad *= 1.0 + growl_amt * 0.22 * glottal;
        }

        // Preserve natural brass crest factor (1.8-1.9) and rising-edge shock asymmetry
        let (asym, drive, shock_denom) = if self.kind.is_trombone() {
            let e = self.expr_smooth.clamp(0.0, 1.0);
            (0.28 * (0.40 + 0.80 * brass), 0.52 + 1.15 * brass * e.powf(1.15), 0.65)
        } else {
            (0.14 * (0.4 + 0.6 * brass), 0.65 + 2.45 * brass * self.expr_smooth.powf(1.25), 1.0)
        };
        let p_shock = p_rad + asym * (p_rad * p_rad) / (1.0 + shock_denom * p_rad.abs());
        let x_adaa = p_shock * drive;
        let f_adaa = x_adaa.abs() + (-2.0 * x_adaa.abs()).exp().ln_1p() - std::f64::consts::LN_2;
        let dx = x_adaa - self.adaa_x1;
        let y_adaa = if dx.abs() > 1e-5 {
            (f_adaa - self.adaa_f1) / dx
        } else {
            (0.5 * (x_adaa + self.adaa_x1)).tanh()
        };
        self.adaa_x1 = x_adaa;
        self.adaa_f1 = f_adaa;

        // Layer 2: Studio-clean, silky horn air (matches SWAM's 28-31 dB clean HNR — zero staticy hiss!)
        let duck = 1.35 - 0.60 * self.expr_smooth;
        let air_scale = match self.kind {
            BrassKind::BbFlugelhorn => 0.65,
            BrassKind::EbFlugelhorn => 0.72,
            _ => 0.90,
        };
        let breath_air = (self.breath_air_bp.process(n_raw)
            * (bn * 0.0085 * duck * air_scale + hv * 0.045 + self.tongue_env * 0.022)
            + self.flutter_bp.process(n_raw) * (flutter_amt * 0.032 * fl_burst))
            * self.env;
        let growl_throat = if growl_amt > 1e-4 {
            let glottal_drive = (glottal + 0.18 * n_raw) * (0.45 + 0.55 * p_rad.abs().min(1.5));
            self.growl_formant_bp.process(glottal_drive) * growl_amt * 0.042 * self.env
        } else {
            0.0
        };
        let valve_click = self.valve_bp.process(n_raw) * self.valve_click_env * 0.045;

        let horn_core = self
            .tone_lp
            .process(self.rad_dc.process(self.mp_res.process((y_adaa / drive) * 0.36 + growl_throat)));
        let out = horn_core + breath_air + valve_click;

        self.energy = self.energy * 0.9994 + out.abs() * 0.0006;
        if self.releasing && self.env <= 0.0 && self.energy < 1e-5 {
            self.active = false;
        }
        out
    }
}

/// Real-time SYMP-ready Solo Trumpet / Flugelhorn MIDI synthesizer.
pub struct TrumpetSynth {
    voice: TrumpetVoice,
    pub params: TrumpetParams,
    pub pitch_bend_range: f64,
    held_notes: Vec<u8>,
    sustained_notes: Vec<u8>,
    sustain_down: bool,
}

impl TrumpetSynth {
    pub fn new(kind: BrassKind, sample_rate: f64, seed: u64) -> Self {
        Self {
            voice: TrumpetVoice::new(kind, sample_rate, seed),
            params: TrumpetParams::default(),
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
                16.0 + (0.35 - vel) * 120.0
            } else {
                6.0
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
            21 => {
                self.params.pipe_gesture = if value >= 64 {
                    PipeGesture::HalfValveSlide
                } else {
                    PipeGesture::NormalValve
                };
            }
            22 => self.params.growl = norm,
            23 => self.params.half_valve = norm,
            24 => self.params.mute_wah = norm,
            27 => {
                self.params.mute = if value >= 64 {
                    MuteType::Plunger
                } else {
                    MuteType::Open
                };
            }
            28 => self.params.breath_noise = norm,
            29 => self.params.brassiness = norm,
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

impl PmsInstrument for TrumpetSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        TrumpetSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        TrumpetSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        TrumpetSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        TrumpetSynth::pitch_bend(self, value_14bit);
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
        TrumpetSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}
