//! Clean-room, zero-dependency, pure-Rust Didgeridoo Physical Modeling Engine (Pass 3).
//!
//! 4× oversampled coupled physical aeroacoustic model in SI units:
//! - **Outward-Striking 1-DOF Lip-Reed Nonlinear Valve** (Fletcher 1993; Adachi & Sato 1996;
//!   Fletcher, Tarnopolsky, Hollenberg, Lange, Smith & Wolfe, *Nature* 2005 / *JASA* 2006):
//!   semi-implicit symplectic integration of
//!   `d²y/dt² + (ω_lip / Q_lip) · dy/dt + ω_lip² · (y - y0) = (S_lip / m_lip) · ΔP + F_col(y, dy/dt)`
//!   with soft fleshy lip-closure collision (`y < 0`) and exact analytical zero-delay-feedback
//!   **Bernoulli Orifice Flow** `U(t) = w · y_eff · sign(ΔP) · sqrt(2 |ΔP| / ρ)`.
//! - **Bidirectional Upstream Vocal Tract Impedance (2-Section Acoustic Resonator)**:
//!   volume flow `U(t)` excites two coupled upstream Helmholtz/formant impedance resonators
//!   whose back-pressure `P_tract` feeds directly into `P_mouth_eff = P_mouth_dc - P_tract`,
//!   physically modulating lip motion and carving the iconic didgeridoo vowel formant sweep
//!   (`oo → oh → ah → eh → ee → wa`).
//! - **Slightly Conical / Flared Eucalyptus Bore Waveguide + Levine-Schwinger Bell**:
//!   phase-compensated fractional-delay waveguide combining inverting closed-open quarter-wave
//!   reflection with `bore_taper`-controlled conical even-mode reflection, visco-thermal wall
//!   damping, and complementary Levine-Schwinger bell reflection/transmission (`R_bell`, `T_bell`).
//! - **Expressive Articulations**: voice-in-bore glottal intermodulation, throat growl,
//!   5 circular-breathing rhythmic patterns, stop-consonant `tongue_slap` & `cheek_pop`,
//!   rolled-R `tongue_trill`, overblown flared-bore horn `toot`, sliding-bore portamento,
//!   optional Aphex-style `acid_drive`/`acid_reso` (100% bypassed at 0.0), 5-domain `Wear`,
//!   and `StageAmbience`.

use crate::dsp::{
    midi_to_hz, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, Rng, TWO_PI,
};
use crate::instrument::{ControlGroup, ControlSpec, PmsInstrument};
use crate::reverb::StageAmbience;
use crate::wear::{Wear, WearDomain};
use std::f64::consts::PI;

const CTL_INTERVAL: u32 = 32; // every 32 oversampled ticks (= 8 output samples at 4× OS)
const MAX_HELD: usize = 16;

// Physical air & mouthpiece constants (SI units)
const Z0_BORE: f64 = 6.0e5; // Pa·s/m³ (characteristic impedance of ~30 mm eucalyptus mouthpiece)
const LIP_WIDTH_M: f64 = 0.016; // 16 mm vibrating lip aperture width
const SQRT_2_OVER_RHO: f64 = 1.2777531299998797; // sqrt(2.0 / 1.225 kg/m³)

/// Distinct didgeridoo instrument voicings / presets.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum DidgeridooKind {
    /// Traditional 1.65–1.72 m Arnhem Land eucalyptus yidaki (gently tapered, strong odd harmonics).
    Yidaki,
    /// Shorter, flared modern conical didgeridoo (rich H2/H3, nimble rhythmic response).
    Mago,
    /// Aphex Twin *"Digeridoo"* (1992) electronic-acid drone blend with resonant sweep & pumping pulse.
    AcidDidge,
}

impl DidgeridooKind {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "mago" | "conical" | "modern" => Self::Mago,
            "acid" | "acid_didge" | "aphex" | "rave" => Self::AcidDidge,
            _ => Self::Yidaki,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Yidaki => "yidaki",
            Self::Mago => "mago",
            Self::AcidDidge => "acid_didge",
        }
    }
}

/// Circular-breathing rhythmic pulse pattern.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BreathPattern {
    /// 1:1 steady circular-breathing diaphragm pulse.
    Continuous,
    /// 3-beat traditional cycle: strong – weak – cheek-squeeze.
    ThreeBeat,
    /// 4-beat driving tribal / rave groove: strong – dip – medium – cheek-snap.
    FourBeat,
    /// Rapid rolling triplet circular-breath bounce.
    Triplets,
    /// Deep hypnotic cheek-wobble modulating breath and vocal-tract wah.
    Wobble,
}

impl BreathPattern {
    pub fn from_norm(v: f64) -> Self {
        let v = v.clamp(0.0, 1.0);
        if v < 0.20 {
            Self::Continuous
        } else if v < 0.40 {
            Self::ThreeBeat
        } else if v < 0.60 {
            Self::FourBeat
        } else if v < 0.80 {
            Self::Triplets
        } else {
            Self::Wobble
        }
    }

    pub fn to_norm(self) -> f64 {
        match self {
            Self::Continuous => 0.0,
            Self::ThreeBeat => 0.25,
            Self::FourBeat => 0.50,
            Self::Triplets => 0.75,
            Self::Wobble => 1.0,
        }
    }
}

/// Expressive parameters for the Didgeridoo physical model.
#[derive(Clone, Copy, Debug)]
pub struct DidgeridooParams {
    pub kind: DidgeridooKind,
    /// Blowing / diaphragm pressure [0..1] (CC11)
    pub expression: f64,
    /// Master output volume [0.05..1.25] (CC7)
    pub volume: f64,
    /// Continuous vocal-tract vowel morph [0..1]: oo → oh → ah → eh → ee → wa (CC74)
    pub vocal_vowel: f64,
    /// Vocal-tract formant Q & prominence [0..1] (CC22)
    pub vocal_focus: f64,
    /// Voice-in-bore pitch [0..1] (maps to 1.25×..4.55× fundamental) (CC18)
    pub voice_pitch: f64,
    /// Voice-in-bore mix / nonlinear intermodulation depth [0..1] (CC19)
    pub voice_mix: f64,
    /// Throat / false-vocal-fold growl [0..1] (CC21)
    pub growl: f64,
    /// Circular-breathing pulse speed [0.5..12.0 Hz] (CC76)
    pub rhythm_speed: f64,
    /// Circular-breathing modulation depth [0..1] (CC1)
    pub rhythm_depth: f64,
    /// Circular-breathing pattern selector (CC86)
    pub breath_pattern: BreathPattern,
    /// Consonantal tongue-slap (`di ga` / `ti ka`) choke + plosive articulation [0..1] (CC73)
    pub tongue_slap: f64,
    /// Cheek-squeeze pop transient [0..1] (CC20)
    pub cheek_pop: f64,
    /// Overblow into flared-bore horn "toot" mode (~+15 semitones) [0..1] (CC26)
    pub toot: f64,
    /// Electronic / acid overdrive + sub-octave grit [0..1] (0.0 = 100% pure acoustic) (CC12)
    pub acid_drive: f64,
    /// Resonant acid filter sweep Q [0..1] (0.0 = pure acoustic) (CC71)
    pub acid_reso: f64,
    /// Bore taper [0..1]: 0 = cylindrical yidaki (odd harmonics), 1 = flared conical (even+odd) (CC87)
    pub bore_taper: f64,
    /// Eucalyptus wood wear, wall roughness & beeswax air hiss [0..1] (CC89)
    pub wood_wear: f64,
    /// Added mouthpiece breath turbulence [0..1] (CC23)
    pub breath_noise: f64,
    /// Portamento / sliding-bore pitch glide time in ms [2..250] (CC5)
    pub portamento_ms: f64,
    /// Lip embouchure tension [0..1]: 0 = loose/warm fleshy lips, 1 = tight/bright buzz (CC14)
    pub lip_tension: f64,
    /// Rolled-R / alveolar tongue-tip trill (`rr-rr-rr` at ~26 Hz) [0..1] (CC16)
    pub tongue_trill: f64,
    /// Reference A4 tuning in Hz
    pub tuning_hz: f64,
    /// Live pitch bend in semitones
    pub pitch_bend: f64,
    /// Per-pitch-class micro-tuning offsets in cents (C = 0)
    pub micro_tuning_cents: [f64; 12],
    /// Room ambience wet mix [0..1] (CC91)
    pub room_mix: f64,
    /// Room size [0.35..1.5]
    pub room_size: f64,
    /// Listener distance [0..1]
    pub distance: f64,
    /// Stage pan [-1..1] (CC10)
    pub mic_angle: f64,
    /// Stereo mic spread [0..1.25]
    pub mic_spread: f64,
}

impl Default for DidgeridooParams {
    fn default() -> Self {
        Self::for_kind(DidgeridooKind::Yidaki)
    }
}

impl DidgeridooParams {
    pub fn for_kind(kind: DidgeridooKind) -> Self {
        let mut p = Self {
            kind,
            expression: 0.78,
            volume: 0.95,
            vocal_vowel: 0.22, // warm deep "oh" eucalyptus drone
            vocal_focus: 0.50,
            voice_pitch: 0.38,
            voice_mix: 0.0,
            growl: 0.0,
            rhythm_speed: 2.4,
            rhythm_depth: 0.0,
            breath_pattern: BreathPattern::FourBeat,
            tongue_slap: 0.35,
            cheek_pop: 0.20,
            toot: 0.0,
            acid_drive: 0.0,
            acid_reso: 0.0,
            bore_taper: 0.22, // gently tapered cylindrical-ish eucalyptus yidaki
            wood_wear: 0.0,
            breath_noise: 0.24,
            portamento_ms: 18.0,
            lip_tension: 0.38, // relaxed, fleshy human lips
            tongue_trill: 0.0,
            tuning_hz: 440.0,
            pitch_bend: 0.0,
            micro_tuning_cents: [0.0; 12],
            room_mix: 0.36,
            room_size: 0.92,
            distance: 0.28,
            mic_angle: 0.0,
            mic_spread: 0.90,
        };
        match kind {
            DidgeridooKind::Yidaki => {}
            DidgeridooKind::Mago => {
                p.bore_taper = 0.65;
                p.vocal_vowel = 0.42;
                p.vocal_focus = 0.58;
                p.lip_tension = 0.52;
                p.breath_noise = 0.22;
                p.tongue_slap = 0.48;
                p.cheek_pop = 0.35;
                p.room_mix = 0.32;
            }
            DidgeridooKind::AcidDidge => {
                p.bore_taper = 0.65;
                p.vocal_vowel = 0.55;
                p.vocal_focus = 0.72;
                p.lip_tension = 0.70;
                p.rhythm_speed = 4.6;
                p.rhythm_depth = 0.68;
                p.breath_pattern = BreathPattern::FourBeat;
                p.tongue_slap = 0.55;
                p.acid_drive = 0.62;
                p.acid_reso = 0.70;
                p.room_mix = 0.22;
            }
        }
        p
    }
}

/// 6-stop human vocal-tract formant table:
/// `(F1_Hz, F2_Hz, F_imp1_Hz, F_imp2_Hz, Q_scale)`
/// Morphs continuously: oo (0.0) → oh (0.2) → ah (0.4) → eh (0.6) → ee (0.8) → wa (1.0)
/// `F1`/`F2` are the vocal-tract formant peaks; `F_imp1`/`F_imp2` are the upstream
/// vocal-tract impedance peaks that reflect back-pressure `P_tract` into `P_mouth_eff`.
const VOWEL_TABLE: [(f64, f64, f64, f64, f64); 6] = [
    (290.0, 560.0, 880.0, 1650.0, 0.92),  // oo (/u/) — low tongue, deep hollow drone
    (360.0, 760.0, 1280.0, 2100.0, 1.00), // oh (/o/) — warm woody eucalyptus drone
    (520.0, 1080.0, 760.0, 1850.0, 1.08), // ah (/a/) — open chest resonance
    (480.0, 1480.0, 720.0, 2250.0, 1.18), // eh (/e/) — mid-high tongue
    (380.0, 1780.0, 620.0, 1050.0, 1.28), // ee (/i/) — high front tongue, bright overtone
    (660.0, 1560.0, 920.0, 2350.0, 1.24), // wa — wide jaw flare / forward bark
];

#[inline]
fn interpolate_vowel(v: f64) -> (f64, f64, f64, f64, f64) {
    let pos = v.clamp(0.0, 1.0) * ((VOWEL_TABLE.len() - 1) as f64);
    let idx = (pos.floor() as usize).min(VOWEL_TABLE.len() - 2);
    let frac = pos - idx as f64;
    let t = frac * frac * (3.0 - 2.0 * frac);
    let a = VOWEL_TABLE[idx];
    let b = VOWEL_TABLE[idx + 1];
    let f1 = a.0 * (b.0 / a.0).powf(t);
    let f2 = a.1 * (b.1 / a.1).powf(t);
    let fi1 = a.2 * (b.2 / a.2).powf(t);
    let fi2 = a.3 * (b.3 / a.3).powf(t);
    let qs = a.4 + (b.4 - a.4) * t;
    (f1, f2, fi1, fi2, qs)
}

/// Smooth glottal vocal wave for voice-in-bore intermodulation.
#[inline]
fn glottal_wave(phase: f64) -> f64 {
    0.65 * phase.sin() + 0.35 * (2.0 * phase).sin()
}

/// Evaluate circular-breathing rhythmic pulse envelope.
/// Returns `(pressure_mod, vowel_push, nasal_inhale, pitch_dip_cents, trig_tongue, trig_cheek)`.
#[inline]
fn eval_breath_pattern(
    pattern: BreathPattern,
    ph: f64,
    prev_ph: f64,
) -> (f64, f64, f64, f64, bool, bool) {
    let wrapped = ph < prev_ph;
    match pattern {
        BreathPattern::Continuous => {
            let env = 0.5 + 0.5 * (TWO_PI * ph).cos();
            let vowel = 0.16 * (TWO_PI * ph).sin();
            let inhale = (1.0 - env).powi(3);
            let dip = -20.0 * (1.0 - env).powi(2);
            (env, vowel, inhale, dip, wrapped, false)
        }
        BreathPattern::ThreeBeat => {
            let beat_idx = (ph * 3.0).floor() as usize % 3;
            let prev_idx = (prev_ph * 3.0).floor() as usize % 3;
            let local = (ph * 3.0).fract();
            let accent = match beat_idx {
                0 => 1.0,
                1 => 0.42,
                _ => 0.78,
            };
            let env = accent * (0.28 + 0.72 * (PI * local).sin().powf(0.75));
            let vowel = if beat_idx == 2 {
                0.30 * (PI * local).sin()
            } else {
                -0.08 * local
            };
            let inhale = if beat_idx == 1 {
                (PI * local).sin().powi(2)
            } else {
                0.0
            };
            let dip = -18.0 * inhale;
            let trig_t = wrapped || (beat_idx != prev_idx && beat_idx == 0);
            let trig_c = beat_idx != prev_idx && beat_idx == 2;
            (env, vowel, inhale, dip, trig_t, trig_c)
        }
        BreathPattern::FourBeat => {
            let beat_idx = (ph * 4.0).floor() as usize % 4;
            let prev_idx = (prev_ph * 4.0).floor() as usize % 4;
            let local = (ph * 4.0).fract();
            let accent = match beat_idx {
                0 => 1.0,
                1 => 0.34,
                2 => 0.78,
                _ => 0.90,
            };
            let env = accent * (0.24 + 0.76 * (PI * local).sin().powf(0.70));
            let vowel = match beat_idx {
                0 => 0.24 * (PI * local).sin(),
                2 => 0.14 * (PI * local).sin(),
                3 => 0.34 * (PI * local).sin(),
                _ => -0.10,
            };
            let inhale = if beat_idx == 1 {
                (PI * local).sin().powi(2)
            } else {
                0.0
            };
            let dip = -22.0 * inhale;
            let trig_t = wrapped || (beat_idx != prev_idx && (beat_idx == 0 || beat_idx == 2));
            let trig_c = beat_idx != prev_idx && beat_idx == 3;
            (env, vowel, inhale, dip, trig_t, trig_c)
        }
        BreathPattern::Triplets => {
            let beat_idx = (ph * 6.0).floor() as usize % 6;
            let prev_idx = (prev_ph * 6.0).floor() as usize % 6;
            let local = (ph * 6.0).fract();
            let accent = match beat_idx {
                0 => 1.0,
                3 => 0.85,
                2 | 5 => 0.65,
                _ => 0.38,
            };
            let env = accent * (0.25 + 0.75 * (PI * local).sin().powf(0.65));
            let vowel = 0.22 * (TWO_PI * ph * 3.0).sin();
            let inhale = if beat_idx == 1 || beat_idx == 4 {
                (PI * local).sin().powi(2)
            } else {
                0.0
            };
            let dip = -16.0 * inhale;
            let trig_t = beat_idx != prev_idx && (beat_idx == 0 || beat_idx == 3);
            let trig_c = beat_idx != prev_idx && (beat_idx == 2 || beat_idx == 5);
            (env, vowel, inhale, dip, trig_t, trig_c)
        }
        BreathPattern::Wobble => {
            let s = 0.5 + 0.5 * (TWO_PI * ph).sin();
            let env = 0.30 + 0.70 * s * s;
            let vowel = 0.42 * (TWO_PI * ph - 0.35).sin();
            let inhale = (1.0 - s).powi(3);
            let dip = -26.0 * inhale;
            let trig_c = wrapped;
            (env, vowel, inhale, dip, false, trig_c)
        }
    }
}

/// Deterministic 5-domain physical wear cache for one didgeridoo.
#[derive(Clone, Copy)]
struct WearFx {
    on: bool,
    detune_cents: f64,
    visco_mul: f64,
    refl_loss: f64,
    breath_leak: f64,
    dent_hz: f64,
    dent_db: f64,
    pitch_drift_cents: f64,
}

const MINT_WEAR: WearFx = WearFx {
    on: false,
    detune_cents: 0.0,
    visco_mul: 1.0,
    refl_loss: 0.0,
    breath_leak: 0.0,
    dent_hz: 620.0,
    dent_db: 0.0,
    pitch_drift_cents: 0.0,
};

impl WearFx {
    fn from_wear(w: Wear, wood_wear: f64) -> Self {
        let wood = wood_wear.clamp(0.0, 1.0);
        if w.is_mint() && wood < 1e-6 {
            return MINT_WEAR;
        }
        let tuning = (w.level(WearDomain::Tuning) + 0.35 * wood).clamp(0.0, 1.0);
        let exciter = (w.level(WearDomain::Exciter) + 0.45 * wood).clamp(0.0, 1.0);
        let loss = (w.level(WearDomain::Loss) + 0.55 * wood).clamp(0.0, 1.0);
        let noise = (w.level(WearDomain::Noise) + 0.50 * wood).clamp(0.0, 1.0);
        let structure = (w.level(WearDomain::Structure) + 0.60 * wood).clamp(0.0, 1.0);
        let detune_cents = w.part(0, 1) * (14.0 * tuning + 6.0 * exciter);
        let visco_mul = (1.0 - 0.24 * loss - 0.14 * structure).clamp(0.55, 1.0);
        let refl_loss = (0.018 * loss + 0.010 * structure).clamp(0.0, 0.05);
        let breath_leak = (0.14 * noise + 0.08 * exciter).clamp(0.0, 0.25);
        let dent_hz = 380.0 + 0.5 * (w.part(0, 2) + 1.0) * 1400.0;
        let dent_db = -3.8 * structure;
        let pitch_drift_cents = 5.0 * tuning + 3.5 * exciter;
        Self {
            on: true,
            detune_cents,
            visco_mul,
            refl_loss,
            breath_leak,
            dent_hz,
            dent_db,
            pitch_drift_cents,
        }
    }
}

/// Control-rate cached coefficients for the 4× oversampled acoustic loop.
#[derive(Clone, Copy)]
struct LoopCoefs {
    f_play: f64,
    // Outward-striking 1-DOF lip-reed parameters (SI units)
    w_lip2: f64,
    c_lip: f64,
    mu_lip: f64,
    y0: f64,
    y_eps: f64,
    k_col: f64,
    c_col: f64,
    // Blowing pressure (Pa)
    p_mouth_pa: f64,
    // Flared eucalyptus bore waveguide
    d_half: f64,
    d_full: f64,
    r_odd: f64,
    r_even: f64,
    lf_rad_mix: f64,
    // Bidirectional upstream vocal tract impedance coupling (Pa / (m³/s))
    z_vt1: f64,
    z_vt2: f64,
    // Expressive modulation
    voice_inc: f64,
    voice_amt: f64,
    growl_hz: f64,
    growl_amt: f64,
    trill_hz: f64,
    trill_amt: f64,
    breath_gain: f64,
    nasal_gain: f64,
    // Optional Aphex acid stage
    acid_drive: f64,
    acid_reso: f64,
    sub_inc: f64,
    out_trim: f64,
}

impl Default for LoopCoefs {
    fn default() -> Self {
        let w = TWO_PI * 36.0;
        Self {
            f_play: 55.0,
            w_lip2: w * w,
            c_lip: w / 3.8,
            mu_lip: 1.35e-6 * w * w,
            y0: -0.75e-3,
            y_eps: 2.5e-5,
            k_col: 14.0 * w * w,
            c_col: 3.5 * w / 3.8,
            p_mouth_pa: 1500.0,
            d_half: 1800.0,
            d_full: 3600.0,
            r_odd: 0.91,
            r_even: 0.05,
            lf_rad_mix: 0.045,
            z_vt1: 1.2e5,
            z_vt2: 1.0e5,
            voice_inc: 0.0,
            voice_amt: 0.0,
            growl_hz: 36.0,
            growl_amt: 0.0,
            trill_hz: 26.0,
            trill_amt: 0.0,
            breath_gain: 0.05,
            nasal_gain: 0.0,
            acid_drive: 0.0,
            acid_reso: 0.0,
            sub_inc: 0.0,
            out_trim: 0.0018,
        }
    }
}

/// Core 4× oversampled monophonic didgeridoo physical-modeling voice:
/// Coupled Upstream Vocal Tract — Outward-Striking 1-DOF Lip Reed — Flared Eucalyptus Bore
/// + Levine-Schwinger Bell Radiation.
pub struct DidgeridooVoice {
    fs_os: f64,
    k: LoopCoefs,
    wx: WearFx,
    wear: Wear,

    // Outward-striking 1-DOF lip-reed state (SI units: m, m/s)
    lip_y: f64,
    lip_v: f64,
    u_prev: f64,

    // Bidirectional upstream vocal-tract 2-section acoustic impedance resonators
    vt_dc: DcBlocker,
    vt_imp1: Biquad,
    vt_imp2: Biquad,

    // Flared eucalyptus bore waveguide + Levine-Schwinger bell termination
    bore_delay: DelayLine,
    bell_lp: OnePole,
    visco_lp: OnePole,
    even_lp: OnePole,
    rad_dc: DcBlocker,

    // Acoustic radiation shaping: vocal-tract formants (F1/F2), bore odd-mode character, wood body
    bore_h2_dip: Biquad,
    wood_body: Biquad,
    wood_lp: Biquad,
    wear_dent: Biquad,
    formant_f1: Biquad,
    formant_f2: Biquad,
    tract_notch: Biquad,

    // Optional Aphex Twin acid resonant filter (2-stage nonlinear 4-pole SVF)
    acid_s1: f64,
    acid_s2: f64,
    acid_s3: f64,
    acid_s4: f64,
    acid_g: f64,
    acid_k: f64,

    // Transients, stop-consonant choke, stochastic micro-turbulence & breath air
    noise: PinkNoise,
    rng: Rng,
    breath_bp: Biquad,
    nasal_bp: Biquad,
    tongue_bp: Biquad,
    cheek_bp: Biquad,
    fl_jit_lp: OnePole,
    gr_jit_lp: OnePole,
    tongue_env: f64,
    tongue_choke: f64,
    cheek_env: f64,
    cheek_phase: f64,
    kick_env: f64,
    kick_phase: f64,

    // Ornstein-Uhlenbeck organic micro-turbulence
    jitter_pitch: f64,
    jitter_amp: f64,
    jitter_vowel: f64,

    // Natural mouth-to-bell stereo acoustic radiation decorrelation
    stereo_dly_r: DelayLine,
    stereo_tilt_l: Biquad,
    stereo_tilt_r: Biquad,
    stereo_wet: f64,

    // Modulators & oscillators
    voice_phase: f64,
    growl_phase: f64,
    trill_phase: f64,
    sub_phase: f64,
    rhythm_phase: f64,
    wander_phase: f64,
    rhythm_env_s: f64,
    rhythm_vowel_s: f64,
    rhythm_inhale_s: f64,
    rhythm_dip_s: f64,

    // Note / envelope state
    active: bool,
    releasing: bool,
    note: f64,
    target_note: f64,
    velocity: f64,
    p_env: f64,
    atk_c: f64,
    rel_c: f64,
    porta_c: f64,
    expr_s: f64,
    toot_s: f64,
    bend_s: f64,
    vol_s: f64,
    room_s: f64,
    pressure: f64,
    note_bend: f64,
    timbre: f64,
    ctl: u32,

    // 4× → 2× → 1× anti-aliasing decimators & stereo stage ambience
    dec1_l: Decimator2x,
    dec1_r: Decimator2x,
    dec2_l: Decimator2x,
    dec2_r: Decimator2x,
    out_dc_l: DcBlocker,
    out_dc_r: DcBlocker,
    ambience: StageAmbience,
}

impl DidgeridooVoice {
    pub fn new(fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 4.0;
        let max_delay = (fs_os / 20.0) as usize + 128;

        let mut bell_lp = OnePole::new();
        bell_lp.set_cutoff(fs_os, 1600.0);
        let mut visco_lp = OnePole::new();
        visco_lp.set_cutoff(fs_os, 2800.0);
        let mut even_lp = OnePole::new();
        even_lp.set_cutoff(fs_os, 1600.0);
        let mut fl_jit_lp = OnePole::new();
        fl_jit_lp.set_cutoff(fs_os, 12.0);
        let mut gr_jit_lp = OnePole::new();
        gr_jit_lp.set_cutoff(fs_os, 16.0);

        let mut ambience = StageAmbience::new(fs_out);
        ambience.amount = 0.28;
        ambience.room_size = 0.85;
        ambience.damping = 0.58;
        ambience.update();

        let stereo_len = (fs_os * 0.015) as usize + 16;

        Self {
            fs_os,
            k: LoopCoefs::default(),
            wx: MINT_WEAR,
            wear: Wear::default(),
            lip_y: 0.0004,
            lip_v: 0.0,
            u_prev: 0.0,
            vt_dc: DcBlocker::new(fs_os, 45.0),
            vt_imp1: Biquad::bandpass_peak(fs_os, 540.0, 2.8),
            vt_imp2: Biquad::bandpass_peak(fs_os, 1380.0, 3.0),
            bore_delay: DelayLine::new(max_delay),
            bell_lp,
            visco_lp,
            even_lp,
            rad_dc: DcBlocker::new(fs_os, 18.0),
            bore_h2_dip: Biquad::peaking(fs_os, 110.0, 1.8, -6.0),
            wood_body: Biquad::peaking(fs_os, 360.0, 1.15, 5.5),
            wood_lp: Biquad::lowpass(fs_os, 2200.0, 0.65),
            wear_dent: Biquad::bypass(),
            formant_f1: Biquad::peaking(fs_os, 360.0, 1.9, 6.0),
            formant_f2: Biquad::peaking(fs_os, 740.0, 2.2, 6.5),
            tract_notch: Biquad::peaking(fs_os, 1380.0, 2.2, -3.5),
            acid_s1: 0.0,
            acid_s2: 0.0,
            acid_s3: 0.0,
            acid_s4: 0.0,
            acid_g: 0.05,
            acid_k: 1.8,
            noise: PinkNoise::new(seed),
            rng: Rng::new(seed ^ 0xD1D6_E21D),
            breath_bp: Biquad::bandpass_peak(fs_os, 1650.0, 1.1),
            nasal_bp: Biquad::bandpass_peak(fs_os, 2800.0, 1.5),
            tongue_bp: Biquad::bandpass_peak(fs_os, 1650.0, 2.0),
            cheek_bp: Biquad::bandpass_peak(fs_os, 460.0, 2.6),
            fl_jit_lp,
            gr_jit_lp,
            tongue_env: 0.0,
            tongue_choke: 0.0,
            cheek_env: 0.0,
            cheek_phase: 0.0,
            kick_env: 0.0,
            kick_phase: 0.0,
            jitter_pitch: 0.0,
            jitter_amp: 0.0,
            jitter_vowel: 0.0,
            stereo_dly_r: DelayLine::new(stereo_len),
            stereo_tilt_l: Biquad::peaking(fs_os, 440.0, 0.85, 1.8),
            stereo_tilt_r: Biquad::peaking(fs_os, 920.0, 0.85, 1.8),
            stereo_wet: 0.28,
            voice_phase: 0.0,
            growl_phase: 0.0,
            trill_phase: 0.0,
            sub_phase: 0.0,
            rhythm_phase: 0.0,
            wander_phase: (seed & 0xFFFF) as f64 / 65536.0 * TWO_PI,
            rhythm_env_s: 1.0,
            rhythm_vowel_s: 0.0,
            rhythm_inhale_s: 0.0,
            rhythm_dip_s: 0.0,
            active: false,
            releasing: false,
            note: 33.0,
            target_note: 33.0,
            velocity: 0.8,
            p_env: 0.0,
            atk_c: 0.002,
            rel_c: 0.0005,
            porta_c: 0.0008,
            expr_s: 0.78,
            toot_s: 0.0,
            bend_s: 0.0,
            vol_s: 0.95,
            room_s: 0.92,
            pressure: 0.0,
            note_bend: 0.0,
            timbre: 0.5,
            ctl: 0,
            dec1_l: Decimator2x::new(fs_os),
            dec1_r: Decimator2x::new(fs_os),
            dec2_l: Decimator2x::new(fs_out * 2.0),
            dec2_r: Decimator2x::new(fs_out * 2.0),
            out_dc_l: DcBlocker::new(fs_out, 16.0),
            out_dc_r: DcBlocker::new(fs_out, 16.0),
            ambience,
        }
    }

    pub fn set_wear(&mut self, w: Wear, wood_wear: f64) {
        self.wear = w;
        self.wx = WearFx::from_wear(w, wood_wear);
        if self.wx.on && self.wx.dent_db.abs() > 0.05 {
            self.wear_dent = Biquad::peaking(self.fs_os, self.wx.dent_hz, 3.2, self.wx.dent_db);
        } else {
            self.wear_dent = Biquad::bypass();
        }
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &DidgeridooParams) {
        let was_active = self.active && self.p_env > 0.08;
        self.target_note = note;
        if !was_active {
            self.note = note;
            self.bore_delay.clear();
            self.bell_lp.reset();
            self.visco_lp.reset();
            self.even_lp.reset();
            self.rad_dc.reset();
            self.vt_dc.reset();
            self.vt_imp1.reset();
            self.vt_imp2.reset();
            self.lip_y = 0.00045;
            self.lip_v = 0.0;
            self.u_prev = 0.0;
            self.p_env = 0.0;
            self.rhythm_phase = 0.0;
            self.rhythm_env_s = 1.0;
            self.rhythm_vowel_s = 0.0;
            self.rhythm_inhale_s = 0.0;
            self.rhythm_dip_s = 0.0;
            self.acid_s1 = 0.0;
            self.acid_s2 = 0.0;
            self.acid_s3 = 0.0;
            self.acid_s4 = 0.0;
        }
        self.velocity = velocity.clamp(0.08, 1.0);
        self.active = true;
        self.releasing = false;
        self.pressure = 0.0;
        self.note_bend = 0.0;

        let atk_ms = (26.0 - 16.0 * self.velocity - 6.0 * p.tongue_slap).clamp(6.0, 32.0);
        self.atk_c = 1.0 - (-1.0 / (atk_ms * 0.001 * self.fs_os)).exp();
        self.rel_c = 1.0 - (-1.0 / (0.048 * self.fs_os)).exp();

        let porta_s = (p.portamento_ms.clamp(2.0, 250.0)) * 0.001;
        self.porta_c = 1.0 - (-1.0 / (porta_s * self.fs_os)).exp();

        // Consonantal attack articulations (`di ga` / `ti ka`) + gentle lip startup impulse
        self.kick_env = (0.35 + 0.55 * self.velocity).min(1.0);
        self.kick_phase = 0.0;
        if p.tongue_slap > 0.02 {
            self.tongue_env = p.tongue_slap * (0.45 + 0.55 * self.velocity);
            self.tongue_choke = (0.65 * p.tongue_slap).min(0.85);
        }
        if p.cheek_pop > 0.02 {
            self.cheek_env = p.cheek_pop * (0.40 + 0.60 * self.velocity);
            self.cheek_phase = 0.0;
        }

        self.set_wear(self.wear, p.wood_wear);
        self.update_control(p);
        self.ctl = 0;
    }

    pub fn glide_to(&mut self, note: f64, velocity: f64, p: &DidgeridooParams) {
        if !self.active || self.releasing {
            self.note_on(note, velocity, p);
            return;
        }
        self.target_note = note;
        self.velocity = 0.65 * self.velocity + 0.35 * velocity.clamp(0.08, 1.0);
        let porta_s = (p.portamento_ms.clamp(2.0, 250.0)) * 0.001;
        self.porta_c = 1.0 - (-1.0 / (porta_s * self.fs_os)).exp();
        if p.tongue_slap > 0.25 {
            self.tongue_env = self.tongue_env.max(0.32 * p.tongue_slap);
        }
        self.update_control(p);
    }

    pub fn note_off(&mut self, rel_vel: f64) {
        if !self.active {
            return;
        }
        self.releasing = true;
        let rel_ms = (55.0 - 25.0 * rel_vel.clamp(0.0, 1.0)).clamp(20.0, 80.0);
        self.rel_c = 1.0 - (-1.0 / (rel_ms * 0.001 * self.fs_os)).exp();
    }

    fn update_control(&mut self, p: &DidgeridooParams) {
        let dt_ctl = CTL_INTERVAL as f64 / self.fs_os;

        // Smooth portamento, expression, bend, and toot
        let porta_s = (p.portamento_ms.clamp(2.0, 250.0)) * 0.001;
        let porta_k = 1.0 - (-dt_ctl / porta_s.max(0.002)).exp();
        self.note += porta_k * (self.target_note - self.note);

        let expr_target = (p.expression + 0.22 * self.pressure).clamp(0.0, 1.0);
        self.expr_s += 0.06 * (expr_target - self.expr_s);
        self.toot_s += 0.05 * (p.toot.clamp(0.0, 1.0) - self.toot_s);
        self.bend_s += 0.10 * ((p.pitch_bend + self.note_bend) - self.bend_s);

        // Organic human-lip micro-turbulence (Ornstein-Uhlenbeck process)
        let ou_p = (-dt_ctl / 0.085).exp();
        let ou_a = (-dt_ctl / 0.060).exp();
        let ou_v = (-dt_ctl / 0.140).exp();
        self.jitter_pitch = ou_p * self.jitter_pitch
            + (1.0 - ou_p * ou_p).sqrt() * self.rng.next_bipolar() * 0.45;
        self.jitter_amp =
            ou_a * self.jitter_amp + (1.0 - ou_a * ou_a).sqrt() * self.rng.next_bipolar() * 0.40;
        self.jitter_vowel = ou_v * self.jitter_vowel
            + (1.0 - ou_v * ou_v).sqrt() * self.rng.next_bipolar() * 0.35;

        // Circular-breathing rhythmic LFO
        let r_depth = p.rhythm_depth.clamp(0.0, 1.0);
        let prev_ph = self.rhythm_phase;
        let r_hz = p.rhythm_speed.clamp(0.5, 12.0);
        self.rhythm_phase = (self.rhythm_phase + r_hz * dt_ctl).fract();
        let (r_env, r_vow, r_inhale, r_dip, trig_t, trig_c) =
            eval_breath_pattern(p.breath_pattern, self.rhythm_phase, prev_ph);
        let env_tgt = 1.0 - r_depth * (1.0 - r_env) * 0.58;
        self.rhythm_env_s += 0.14 * (env_tgt - self.rhythm_env_s);
        self.rhythm_vowel_s += 0.12 * (r_depth * r_vow - self.rhythm_vowel_s);
        self.rhythm_inhale_s += 0.16 * (r_depth * r_inhale - self.rhythm_inhale_s);
        self.rhythm_dip_s += 0.14 * (r_depth * r_dip - self.rhythm_dip_s);

        if r_depth > 0.15 && self.active && !self.releasing {
            if trig_t && p.tongue_slap > 0.08 {
                let s = p.tongue_slap * r_depth * 0.55;
                self.tongue_env = self.tongue_env.max(s);
                self.tongue_choke = self.tongue_choke.max(0.45 * s);
            }
            if trig_c && p.cheek_pop > 0.08 {
                self.cheek_env = self.cheek_env.max(p.cheek_pop * r_depth * 0.55);
                self.cheek_phase = 0.0;
            }
        }

        // Slow breath wander
        self.wander_phase += TWO_PI * 0.38 * dt_ctl;
        if self.wander_phase >= TWO_PI {
            self.wander_phase -= TWO_PI;
        }
        let drift_cents = if self.wx.on {
            self.wx.pitch_drift_cents * self.wander_phase.sin()
        } else {
            1.4 * self.wander_phase.sin()
        };

        // Pitch calculation (with micro-tuning, wear detune, circular-breath dip, and toot overblow)
        let pc = (self.note.round() as i32).rem_euclid(12) as usize;
        let micro_cents = p.micro_tuning_cents[pc];
        let total_cents =
            micro_cents + self.wx.detune_cents + drift_cents + self.rhythm_dip_s + 2.2 * self.jitter_pitch;
        let f_base = midi_to_hz(self.note + self.bend_s)
            * (p.tuning_hz.clamp(380.0, 500.0) / 440.0)
            * (total_cents / 1200.0).exp2();

        // Overblow flared-bore horn "toot": shifts smoothly to flared-bore 2nd resonance
        // (~16.5 st for cylindrical yidaki down to ~14.0 st for flared conical mago;
        //  at taper=0.60, toot_semitones = 15.0 st = minor 10th)
        let taper = p.bore_taper.clamp(0.0, 1.0);
        let toot_semitones = 16.5 - 2.5 * taper;
        let toot_blend = self.toot_s * self.toot_s * (3.0 - 2.0 * self.toot_s);
        let f_play = (f_base * (toot_blend * toot_semitones / 12.0).exp2()).clamp(28.0, 900.0);

        // 1. Outward-striking 1-DOF lip-reed physical parameters (scale-invariant across pitch)
        let tension = p.lip_tension.clamp(0.0, 1.0);
        let vowel = (p.vocal_vowel + self.rhythm_vowel_s + 0.04 * self.jitter_vowel + 0.14 * (self.timbre - 0.5))
            .clamp(0.0, 1.0);
        let focus = p.vocal_focus.clamp(0.0, 1.0);
        // Scale-invariant outward-striking lip tuning: locks within ±4 cents across 28..60 MIDI
        let f_lip_ratio = 0.6415 + 0.010 * (tension - 0.38);
        let bore_tune = 0.7420 - 0.005 * (tension - 0.38);
        let f_lip = f_play * f_lip_ratio;
        let w_lip = TWO_PI * f_lip;
        let w_lip2 = w_lip * w_lip;
        let q_lip = 3.5 + 1.2 * tension;
        let c_lip = w_lip / q_lip;
        // Scale-invariant lip compliance k_inv = S_lip / (m_lip * w_lip^2)
        let k_inv = 1.42e-6 - 0.22e-6 * tension;
        let mu_lip = k_inv * w_lip2;
        // Resting lip gap y0: slightly closed so the lip slams shut cleanly once per cycle
        let y0 = (-0.64 - 0.44 * tension) * 1e-3;
        // Sharper lip closure when tongue is raised / lips tightened -> richer upper harmonics for F2!
        let y_eps = (2.8 - 1.1 * tension - 0.8 * vowel).clamp(0.8, 3.2) * 1e-5;
        let k_col = (13.0 + 6.0 * tension) * w_lip2;
        let c_col = 3.5 * c_lip;

        // Mouth pressure in Pascals (SI): 950..2400 Pa depending on expression, velocity, and toot
        let p_mouth_pa = (950.0 + 1150.0 * self.expr_s)
            * (0.72 + 0.28 * self.velocity)
            * (1.0 + 0.20 * toot_blend);

        // 2. Flared eucalyptus bore waveguide + Levine-Schwinger bell termination
        let bell_fc = (1650.0 + 500.0 * taper + 450.0 * vowel + 300.0 * tension).clamp(900.0, 3600.0);
        let visco_fc =
            ((2900.0 + 1000.0 * taper + 600.0 * vowel) * self.wx.visco_mul).clamp(1200.0, 5800.0);
        self.bell_lp.set_cutoff(self.fs_os, bell_fc);
        self.visco_lp.set_cutoff(self.fs_os, visco_fc);
        self.even_lp.set_cutoff(self.fs_os, bell_fc);

        let f_bore = f_play * bore_tune;
        let d_filt = self.bell_lp.phase_delay(self.fs_os, f_play)
            + self.visco_lp.phase_delay(self.fs_os, f_play);
        let d_half = (self.fs_os / (2.0 * f_bore) - d_filt).max(4.0);
        let d_full =
            (self.fs_os / f_bore - self.even_lp.phase_delay(self.fs_os, f_play)).max(8.0);

        // Bore taper controls odd-only cylindrical yidaki vs flared conical even+odd harmonics
        let even_share = 0.26 * taper;
        let r_odd = (0.962 - self.wx.refl_loss) * (1.0 - even_share);
        let r_even = (0.920 - self.wx.refl_loss) * even_share;

        // 3. Bidirectional upstream vocal tract impedance + formant resonances
        let (f1, f2, fi1, fi2, qs) = interpolate_vowel(vowel);

        // Upstream impedance resonators (feedback P_tract into P_mouth_eff)
        self.vt_imp1
            .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, fi1, (2.2 + 1.8 * focus) * qs));
        self.vt_imp2
            .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, fi2, (2.4 + 2.0 * focus) * qs));
        let z_vt1 = (0.55e5 + 1.35e5 * focus) * (1.0 - 0.35 * toot_blend);
        let z_vt2 = (0.45e5 + 1.15e5 * focus) * (1.0 - 0.35 * toot_blend);

        // Complementary radiated vocal-tract formant peaks & anti-formant valley:
        // Low vowels ("oo/oh") emphasize warm F1/LoMid-Mid; high vowels ("eh/ee/wa")
        // surge F2 (1.2-2.0 kHz) and carve the mid-low valley for dramatic "oo-wa-ee" sweep!
        let hi_v = ((vowel - 0.35) / 0.65).clamp(0.0, 1.0);
        let f1_db = (5.0 + 5.5 * focus - 7.5 * hi_v * focus) * (1.0 - 0.45 * toot_blend);
        let f2_db = (7.2 + 12.0 * focus + 14.0 * hi_v * focus) * (1.0 - 0.45 * toot_blend);
        let notch_db = -(2.0 + 4.5 * focus + 5.0 * hi_v * focus) * (1.0 - 0.50 * toot_blend);
        self.formant_f1
            .set_coeffs_from(Biquad::peaking(self.fs_os, f1, (1.4 + 1.2 * focus) * qs, f1_db));
        self.formant_f2
            .set_coeffs_from(Biquad::peaking(self.fs_os, f2, (1.6 + 1.8 * focus) * qs, f2_db));
        self.tract_notch
            .set_coeffs_from(Biquad::peaking(self.fs_os, fi1, 1.8 + 1.2 * focus, notch_db));

        // Eucalyptus bore odd-harmonic H2 recess (stronger on cylindrical yidaki, opens on flared Mago)
        let h2_dip_db = -(15.0 * (1.0 - taper)).clamp(0.0, 15.0) * (1.0 - toot_blend);
        self.bore_h2_dip
            .set_coeffs_from(Biquad::peaking(self.fs_os, (2.0 * f_play).min(600.0), 1.45, h2_dip_db));

        // Warm hollow eucalyptus wood body (recedes slightly at high tongue vowels so F2 shines)
        let body_hz = (360.0 + 110.0 * taper).clamp(240.0, 560.0);
        let body_db = (5.2 - 1.5 * taper - 4.0 * vowel * focus).clamp(-1.0, 6.0);
        self.wood_body
            .set_coeffs_from(Biquad::peaking(self.fs_os, body_hz, 1.05, body_db));
        let wood_lp_hz = (2300.0 + 2400.0 * vowel + 700.0 * tension + 600.0 * toot_blend)
            .clamp(1600.0, 6400.0);
        self.wood_lp
            .set_coeffs_from(Biquad::lowpass(self.fs_os, wood_lp_hz, 0.62));

        // 4. Voice-in-bore, growl, trill, breath noise
        let v_ratio = 1.25 + 3.30 * p.voice_pitch.clamp(0.0, 1.0);
        let voice_inc = TWO_PI * (f_play * v_ratio) / self.fs_os;
        let voice_amt = p.voice_mix.clamp(0.0, 1.0);
        let growl_amt = p.growl.clamp(0.0, 1.0);
        let growl_hz = (32.0 + 12.0 * growl_amt).clamp(26.0, 48.0);
        let trill_amt = p.tongue_trill.clamp(0.0, 1.0);
        let trill_hz = 25.0 + 4.0 * trill_amt;

        let breath_gain = (0.015 + 0.085 * p.breath_noise.clamp(0.0, 1.0) + 0.12 * self.wx.breath_leak)
            .clamp(0.0, 0.25);
        let nasal_gain = 0.06 * self.rhythm_inhale_s * (0.3 + 0.7 * p.breath_noise.clamp(0.0, 1.0));

        // 5. Optional Aphex Twin acid resonant filter coefficients
        let acid_drive = p.acid_drive.clamp(0.0, 1.0);
        let acid_reso = p.acid_reso.clamp(0.0, 1.0);
        let sub_inc = TWO_PI * (0.5 * f_play) / self.fs_os;
        if acid_drive > 1e-4 || acid_reso > 1e-4 {
            let acid_fc = (220.0 * (2200.0 / 220.0_f64).powf(vowel)
                * (0.75 + 0.55 * self.rhythm_env_s))
                .clamp(140.0, 5600.0);
            self.acid_g = (PI * acid_fc / self.fs_os).tan().clamp(0.001, 0.9);
            self.acid_k = (2.0 - 1.82 * acid_reso).clamp(0.14, 2.0);
        }

        self.stereo_wet = (0.28 * p.mic_spread.clamp(0.0, 1.25)).clamp(0.0, 0.38);

        self.k = LoopCoefs {
            f_play,
            w_lip2,
            c_lip,
            mu_lip,
            y0,
            y_eps,
            k_col,
            c_col,
            p_mouth_pa,
            d_half,
            d_full,
            r_odd,
            r_even,
            lf_rad_mix: (0.055 - 0.015 * taper) * (1.0 - 0.48 * hi_v * focus),
            z_vt1,
            z_vt2,
            voice_inc,
            voice_amt,
            growl_hz,
            growl_amt,
            trill_hz,
            trill_amt,
            breath_gain,
            nasal_gain,
            acid_drive,
            acid_reso,
            sub_inc,
            out_trim: 0.0016,
        };
    }

    #[inline]
    fn tick_os(&mut self, p: &DidgeridooParams) -> (f64, f64) {
        if self.ctl == 0 {
            self.update_control(p);
        }
        self.ctl = (self.ctl + 1) % CTL_INTERVAL;

        // Attack / release envelope
        if self.active {
            if self.releasing {
                self.p_env -= self.rel_c * self.p_env;
                if self.p_env < 1e-5 {
                    self.p_env = 0.0;
                    self.active = false;
                    self.releasing = false;
                }
            } else {
                self.p_env += self.atk_c * (1.0 - self.p_env);
            }
        }

        if !self.active && self.p_env < 1e-6 {
            return (0.0, 0.0);
        }

        let k = self.k;
        let dt = 1.0 / self.fs_os;
        let w_noise = self.noise.next();

        // Consonantal choke (`tongue_slap`) & rolled-R `tongue_trill`
        let choke_att = 1.0 - 0.62 * self.tongue_choke;
        self.tongue_choke *= 0.9984;

        let mut trill_mod = 1.0;
        if k.trill_amt > 1e-4 {
            let fl_jit = self.fl_jit_lp.process(w_noise).clamp(-1.0, 1.0);
            let f_fl = k.trill_hz * (1.0 + 0.09 * fl_jit);
            self.trill_phase += TWO_PI * f_fl / self.fs_os;
            if self.trill_phase >= TWO_PI {
                self.trill_phase -= TWO_PI;
            }
            let dip = (0.5 - 0.5 * self.trill_phase.cos()).powf(1.3);
            trill_mod = 1.0 - 0.52 * k.trill_amt * dip;
        }

        // Voice-in-bore glottal wave & throat growl
        let mut voice_sig = 0.0;
        if k.voice_amt > 1e-4 {
            self.voice_phase += k.voice_inc;
            if self.voice_phase >= TWO_PI {
                self.voice_phase -= TWO_PI;
            }
            voice_sig = glottal_wave(self.voice_phase) * k.voice_amt;
        }

        let mut growl_mod = 1.0;
        if k.growl_amt > 1e-4 {
            let gr_jit = self.gr_jit_lp.process(w_noise).clamp(-1.0, 1.0);
            let f_gr = k.growl_hz * (1.0 + 0.06 * gr_jit);
            self.growl_phase += TWO_PI * f_gr / self.fs_os;
            if self.growl_phase >= TWO_PI {
                self.growl_phase -= TWO_PI;
            }
            let gs = glottal_wave(self.growl_phase);
            growl_mod = (1.0 + 0.34 * k.growl_amt * gs).clamp(0.45, 1.50);
        }

        // 1. Upstream DC mouth pressure + bidirectional vocal-tract back-pressure P_tract
        let organic_amp = (1.0 + 0.08 * self.jitter_amp.clamp(-2.0, 2.0)).clamp(0.80, 1.20);
        let p_mouth_dc = k.p_mouth_pa
            * self.p_env
            * self.rhythm_env_s
            * organic_amp
            * choke_att
            * trill_mod
            * growl_mod
            * (1.0 + 0.58 * voice_sig);

        let u_ac = self.vt_dc.process(self.u_prev);
        let p_tract_raw =
            k.z_vt1 * self.vt_imp1.process(u_ac) + k.z_vt2 * self.vt_imp2.process(u_ac);
        let p_tract = 1200.0 * (p_tract_raw / 1200.0).tanh();
        let p_mouth_eff = (p_mouth_dc - p_tract).clamp(-800.0, 4800.0);

        // 2. Flared eucalyptus bore waveguide + Levine-Schwinger bell reflection
        let p_bell_in = self.bore_delay.read_cubic(k.d_half);
        let p_bell_lp = self.bell_lp.process(p_bell_in);
        let p_odd_ref = self.visco_lp.process(p_bell_lp);
        let p_even_ref = self.even_lp.process(self.bore_delay.read_cubic(k.d_full));
        let p_minus = -k.r_odd * p_odd_ref + k.r_even * p_even_ref;

        // 3. Exact analytical Bernoulli orifice flow coupled to bore impedance Z0_BORE
        //    p_bore = 2*p_minus + Z0*U,  ΔP = p_mouth_eff - p_bore = p_free - Z0*U
        let y_eff = 0.5 * (self.lip_y + (self.lip_y * self.lip_y + k.y_eps * k.y_eps).sqrt());
        let g = LIP_WIDTH_M * y_eff * SQRT_2_OVER_RHO;
        let g2 = g * g;
        let zg2 = Z0_BORE * g2;

        // Subtle physical mouthpiece turbulence in pressure domain (Pa)
        let breath_n = self.breath_bp.process(w_noise);
        let p_turb = breath_n * k.breath_gain * 110.0 * self.p_env;
        let p_free = p_mouth_eff - 2.0 * p_minus + p_turb;
        let p_abs = p_free.abs();
        let disc = (zg2 * zg2 + 4.0 * g2 * p_abs).sqrt();
        let u_abs = (2.0 * g2 * p_abs) / (zg2 + disc + 1e-30);
        let u_flow = if p_free >= 0.0 { u_abs } else { -u_abs };
        let dp = p_free - Z0_BORE * u_flow;
        self.u_prev = u_flow;

        // 4. Outward-striking 1-DOF lip-reed ODE (semi-implicit symplectic Euler)
        //    Soft fleshy lip collision when y < 0
        let col_f = if self.lip_y < 0.0 {
            -k.k_col * self.lip_y - k.c_col * self.lip_v
        } else {
            0.0
        };
        let ay = k.mu_lip * dp - k.c_lip * self.lip_v - k.w_lip2 * (self.lip_y - k.y0) + col_f;
        self.lip_v = (self.lip_v + ay * dt).clamp(-25.0, 25.0);
        self.lip_y = (self.lip_y + self.lip_v * dt).clamp(-0.004, 0.012);

        // 5. Transients (startup kick, tongue slap plosive, cheek pop)
        let mut kick_pa = 0.0;
        if self.kick_env > 1e-5 {
            self.kick_phase += TWO_PI * k.f_play / self.fs_os;
            if self.kick_phase >= TWO_PI {
                self.kick_phase -= TWO_PI;
            }
            kick_pa = 120.0 * self.kick_env * self.kick_phase.sin();
            self.kick_env *= 0.9975;
        }

        let mut tongue_pa = 0.0;
        if self.tongue_env > 1e-5 {
            let plosive = self
                .tongue_bp
                .process(w_noise * 2.2 + 0.35 * self.rng.next_bipolar());
            tongue_pa = 260.0 * self.tongue_env * plosive;
            self.tongue_env *= 0.9955;
        }

        let mut cheek_pa = 0.0;
        if self.cheek_env > 1e-5 {
            let f_ck = 340.0 + 260.0 * self.cheek_env.min(1.0);
            self.cheek_phase += TWO_PI * f_ck / self.fs_os;
            if self.cheek_phase >= TWO_PI {
                self.cheek_phase -= TWO_PI;
            }
            let pop = self.cheek_bp.process(self.cheek_phase.sin() + 0.30 * w_noise);
            cheek_pa = 220.0 * self.cheek_env * pop;
            self.cheek_env *= 0.9970;
        }

        // Write forward pressure wave into eucalyptus bore
        let p_plus = p_minus + Z0_BORE * u_flow + kick_pa + 0.35 * tongue_pa + 0.30 * cheek_pa;
        let p_plus_clamped = 1.8e4 * (p_plus / 1.8e4).tanh();
        self.bore_delay.write(p_plus_clamped);

        // 6. Levine-Schwinger open-bell radiation: T_bell = (1 - LP) + low-freq monopole radiation
        let p_rad_raw = (p_bell_in - p_bell_lp) + k.lf_rad_mix * p_bell_lp;
        let p_rad = self.rad_dc.process(p_rad_raw);

        // Bore odd-mode character, eucalyptus wood warmth, wear dent, and vocal-tract formants
        let shaped = self.wood_lp.process(
            self.wood_body
                .process(self.bore_h2_dip.process(p_rad)),
        );
        let worn = if self.wx.on {
            self.wear_dent.process(shaped)
        } else {
            shaped
        };
        let vocalized = self.formant_f2.process(
            self.formant_f1
                .process(self.tract_notch.process(worn)),
        );

        // Subtle flow-synchronous mouthpiece breath residual & circular-breath nasal inhale
        // (gentle air shimmer in Pres/Air so HNR in 60-600 Hz stays 18-24 dB)
        let flow_sync = (0.35 + 0.65 * (u_flow.abs() * 1400.0).min(1.0)).clamp(0.35, 1.0);
        let air_shimmer = self.rng.next_bipolar();
        let breath_out = k.breath_gain
            * self.p_env
            * flow_sync
            * (22.0 * breath_n + 4.5 * w_noise + 3.2 * air_shimmer);
        let nasal_out = if k.nasal_gain > 1e-5 {
            k.nasal_gain * 140.0 * self.p_env * self.nasal_bp.process(w_noise)
        } else {
            0.0
        };

        // Direct voice-in-bore intermodulation reinforcement (throat coupling)
        let voice_im = 0.28 * voice_sig * p_rad;

        // Normalize from Pascals to audio range
        let acoustic = (vocalized
            + voice_im
            + 0.45 * tongue_pa
            + 0.35 * cheek_pa
            + breath_out
            + nasal_out)
            * k.out_trim;

        // 7. Optional Aphex Twin "Digeridoo" (1992) electronic / acid drone blend
        //    100% bypassed at acid_drive == 0.0 and acid_reso == 0.0
        let final_mono = if k.acid_drive > 1e-4 || k.acid_reso > 1e-4 {
            self.sub_phase += k.sub_inc;
            if self.sub_phase >= TWO_PI {
                self.sub_phase -= TWO_PI;
            }
            let sub_osc = (0.72 * self.sub_phase.sin() + 0.28 * (2.0 * self.sub_phase).sin())
                * self.p_env
                * k.acid_drive
                * 0.22;

            let pre_gain = 1.0 + 7.0 * k.acid_drive;
            let driven = ((acoustic + sub_osc) * pre_gain + 0.22 * k.acid_drive).tanh()
                - (0.22 * k.acid_drive).tanh();

            let g = self.acid_g;
            let damp = self.acid_k;
            let a1 = 1.0 / (1.0 + g * (g + damp));
            let a2 = g * a1;
            let a3 = g * a2;

            let v3_1 = driven - self.acid_s2;
            let v1_1 = a1 * self.acid_s1 + a2 * v3_1;
            let v2_1 = self.acid_s2 + a2 * self.acid_s1 + a3 * v3_1;
            self.acid_s1 = (2.0 * v1_1 - self.acid_s1).clamp(-4.0, 4.0);
            self.acid_s2 = (2.0 * v2_1 - self.acid_s2).clamp(-4.0, 4.0);

            let s1_out = (0.35 * v2_1 + 1.15 * v1_1).tanh();
            let v3_2 = s1_out - self.acid_s4;
            let v1_2 = a1 * self.acid_s3 + a2 * v3_2;
            let v2_2 = self.acid_s4 + a2 * self.acid_s3 + a3 * v3_2;
            self.acid_s3 = (2.0 * v1_2 - self.acid_s3).clamp(-4.0, 4.0);
            self.acid_s4 = (2.0 * v2_2 - self.acid_s4).clamp(-4.0, 4.0);

            let acid_sig = (0.25 * v2_2 + 1.35 * v1_2 + 0.35 * driven) * (1.0 + 0.75 * k.acid_reso);
            let wet = k.acid_drive.max(k.acid_reso).clamp(0.0, 1.0);
            (1.0 - 0.85 * wet) * acoustic + (0.85 * wet) * acid_sig.tanh()
        } else {
            acoustic
        };

        // Natural mouth-to-bell stereo acoustic radiation decorrelation
        let side = 0.06 * k.out_trim * (0.45 * tongue_pa + 0.30 * cheek_pa + 0.25 * (vocalized - worn));
        let raw_l = final_mono + side;
        let raw_r = final_mono - side;

        self.stereo_dly_r.write(raw_r);
        if self.stereo_wet > 1e-4 {
            let sw = self.stereo_wet;
            let dl_tap = self.stereo_tilt_l.process(raw_l);
            let dr_tap = self
                .stereo_tilt_r
                .process(self.stereo_dly_r.read_linear(self.fs_os * 0.0075));
            (
                (1.0 - sw) * raw_l + sw * dl_tap,
                (1.0 - sw) * raw_r + sw * dr_tap,
            )
        } else {
            (raw_l, raw_r)
        }
    }

    pub fn process_stereo(&mut self, p: &DidgeridooParams) -> (f32, f32) {
        // 4× oversampled coupled ODE → 2-stage half-band anti-aliasing decimation
        let (l0, r0) = self.tick_os(p);
        let (l1, r1) = self.tick_os(p);
        let l_mid0 = self.dec1_l.decimate(l0, l1);
        let r_mid0 = self.dec1_r.decimate(r0, r1);

        let (l2, r2) = self.tick_os(p);
        let (l3, r3) = self.tick_os(p);
        let l_mid1 = self.dec1_l.decimate(l2, l3);
        let r_mid1 = self.dec1_r.decimate(r2, r3);

        let dl = self.out_dc_l.process(self.dec2_l.decimate(l_mid0, l_mid1));
        let dr = self.out_dc_r.process(self.dec2_r.decimate(r_mid0, r_mid1));

        self.vol_s += 0.004 * (p.volume.clamp(0.05, 1.25) - self.vol_s);
        self.room_s += 0.002 * (p.room_size.clamp(0.35, 1.5) - self.room_s);

        self.ambience.amount = p.room_mix.clamp(0.0, 1.0);
        self.ambience.room_size = self.room_s;
        self.ambience.source_distance = p.distance.clamp(0.0, 1.0);
        self.ambience.source_angle = p.mic_angle.clamp(-1.0, 1.0);
        self.ambience.mic_spread = p.mic_spread.clamp(0.0, 1.25);

        let (rl, rr) = self.ambience.process_stereo(dl * self.vol_s, dr * self.vol_s);
        (soft_limit(rl as f32), soft_limit(rr as f32))
    }
}

#[inline]
fn soft_limit(x: f32) -> f32 {
    if !x.is_finite() {
        return 0.0;
    }
    let ax = x.abs();
    if ax <= 0.85 {
        x
    } else {
        x.signum() * (0.85 + 0.14 * ((ax - 0.85) / 0.14).tanh())
    }
}

fn push_note(stack: &mut Vec<u8>, note: u8) {
    stack.retain(|&n| n != note);
    if stack.len() >= MAX_HELD {
        stack.remove(0);
    }
    stack.push(note);
}

/// Complete MIDI-playable Didgeridoo physical modeling synthesizer.
pub struct DidgeridooSynth {
    pub params: DidgeridooParams,
    voice: DidgeridooVoice,
    held_notes: Vec<u8>,
    sustained_notes: Vec<u8>,
    sustain_down: bool,
    pitch_bend_range: f64,
    bend_norm: f64,
    wear: Wear,
}

impl DidgeridooSynth {
    pub fn new(fs: f64, seed: u64) -> Self {
        Self::with_kind(DidgeridooKind::Yidaki, fs, seed)
    }

    pub fn with_kind(kind: DidgeridooKind, fs: f64, seed: u64) -> Self {
        Self {
            params: DidgeridooParams::for_kind(kind),
            voice: DidgeridooVoice::new(fs, seed),
            held_notes: Vec::with_capacity(MAX_HELD),
            sustained_notes: Vec::with_capacity(MAX_HELD),
            sustain_down: false,
            pitch_bend_range: 2.0,
            bend_norm: 0.0,
            wear: Wear::default(),
        }
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.05, 1.0);
        let was_sounding = !self.held_notes.is_empty() || !self.sustained_notes.is_empty();
        self.sustained_notes.retain(|&n| n != note);
        push_note(&mut self.held_notes, note);
        if was_sounding {
            self.voice.glide_to(note as f64, vel, &self.params);
        } else {
            self.voice.note_on(note as f64, vel, &self.params);
        }
    }

    pub fn note_off(&mut self, note: u8) {
        self.release(note, 64);
    }

    fn release(&mut self, note: u8, velocity: u8) {
        let was_top = self.held_notes.last() == Some(&note);
        self.held_notes.retain(|&n| n != note);
        if self.sustain_down {
            push_note(&mut self.sustained_notes, note);
            return;
        }
        if let Some(&last) = self
            .held_notes
            .last()
            .or_else(|| self.sustained_notes.last())
        {
            if was_top {
                self.voice.glide_to(last as f64, 0.55, &self.params);
            }
        } else {
            self.voice.note_off(velocity as f64 / 127.0);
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
                    if self.held_notes.is_empty() {
                        self.voice.note_off(0.5);
                    }
                } else {
                    self.sustain_down = down;
                }
            }
            120 | 123 => self.panic(),
            _ => {
                if let Some(c) = CONTROLS.iter().find(|c| c.cc == Some(cc)) {
                    self.set_control(c.id, norm);
                }
            }
        }
    }

    pub fn pitch_bend(&mut self, value_14bit: u16) {
        self.bend_norm = ((value_14bit.min(16383) as f64) - 8192.0) / 8192.0;
        self.params.pitch_bend = self.bend_norm * self.pitch_bend_range;
    }

    pub fn panic(&mut self) {
        self.held_notes.clear();
        self.sustained_notes.clear();
        self.sustain_down = false;
        self.voice.note_off(1.0);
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

// ---------------------------------------------------------------------------
// Suite interface (`PmsInstrument`)
// ---------------------------------------------------------------------------

macro_rules! didge_controls {
    ($( $id:literal, $name:literal, $grp:ident, $cc:expr, $bip:literal, $field:ident, $lo:expr, $hi:expr; )*) => {
        pub static CONTROLS: &[ControlSpec] = &[
            $( ControlSpec { id: $id, name: $name, group: ControlGroup::$grp, cc: $cc, bipolar: $bip }, )*
            ControlSpec { id: "breath_pattern", name: "Breath pattern", group: ControlGroup::Performance, cc: Some(86), bipolar: false },
            ControlSpec { id: "lip_tension",    name: "Lip tension (OQ)", group: ControlGroup::Excitation, cc: Some(14), bipolar: false },
            ControlSpec { id: "tongue_trill",   name: "Rolled-R trill",   group: ControlGroup::Excitation, cc: Some(16), bipolar: false },
        ];
        fn ctl_get(p: &DidgeridooParams, id: &str) -> Option<f64> {
            match id {
                $( $id => Some(((p.$field - $lo) / ($hi - $lo)).clamp(0.0, 1.0)), )*
                "breath_pattern" => Some(p.breath_pattern.to_norm()),
                "lip_tension"    => Some(p.lip_tension.clamp(0.0, 1.0)),
                "tongue_trill"   => Some(p.tongue_trill.clamp(0.0, 1.0)),
                _ => None,
            }
        }
        fn ctl_set(p: &mut DidgeridooParams, id: &str, v: f64) -> bool {
            let vn = v.clamp(0.0, 1.0);
            match id {
                $( $id => p.$field = $lo + ($hi - $lo) * vn, )*
                "breath_pattern" => p.breath_pattern = BreathPattern::from_norm(vn),
                "lip_tension"    => p.lip_tension = vn,
                "tongue_trill"   => p.tongue_trill = vn,
                _ => return false,
            }
            true
        }
    };
}

didge_controls! {
    "expression",    "Breath pressure",     Performance, Some(11), false, expression,    0.0,  1.0;
    "volume",        "Volume",              Performance, Some(7),  false, volume,        0.05, 1.25;
    "vocal_vowel",   "Vocal vowel",         Resonator,   Some(74), false, vocal_vowel,   0.0,  1.0;
    "vocal_focus",   "Vocal formant focus", Resonator,   Some(22), false, vocal_focus,   0.0,  1.0;
    "voice_pitch",   "Voice-in-bore pitch", Excitation,  Some(18), false, voice_pitch,   0.0,  1.0;
    "voice_mix",     "Voice-in-bore mix",   Excitation,  Some(19), false, voice_mix,     0.0,  1.0;
    "growl",         "Throat growl",        Excitation,  Some(21), false, growl,         0.0,  1.0;
    "rhythm_speed",  "Circular breath Hz",  Performance, Some(76), false, rhythm_speed,  0.5,  12.0;
    "rhythm_depth",  "Circular breath amt", Performance, Some(1),  false, rhythm_depth,  0.0,  1.0;
    "tongue_slap",   "Tongue slap (k-t)",   Excitation,  Some(73), false, tongue_slap,   0.0,  1.0;
    "cheek_pop",     "Cheek squeeze pop",   Excitation,  Some(20), false, cheek_pop,     0.0,  1.0;
    "toot",          "Overblow horn toot",  Excitation,  Some(26), false, toot,          0.0,  1.0;
    "acid_drive",    "Acid drive & sub",    Excitation,  Some(12), false, acid_drive,    0.0,  1.0;
    "acid_reso",     "Acid filter reso",    Resonator,   Some(71), false, acid_reso,     0.0,  1.0;
    "bore_taper",    "Bore flare taper",    Resonator,   Some(87), false, bore_taper,    0.0,  1.0;
    "wood_wear",     "Eucalyptus wear",     Mechanics,   Some(89), false, wood_wear,     0.0,  1.0;
    "breath_noise",  "Mouthpiece breath",   Excitation,  Some(23), false, breath_noise,  0.0,  1.0;
    "portamento",    "Pitch glide time",    Performance, Some(5),  false, portamento_ms, 2.0,  250.0;
    "room_mix",      "Room ambience",       Space,       Some(91), false, room_mix,      0.0,  1.0;
    "room_size",     "Room size",           Space,       None,     false, room_size,     0.35, 1.5;
    "distance",      "Distance",            Space,       None,     false, distance,      0.0,  1.0;
    "mic_angle",     "Stage position",      Space,       Some(10), true,  mic_angle,    -1.0,  1.0;
    "mic_spread",    "Mic spread",          Space,       None,     false, mic_spread,    0.0,  1.25;
}

impl PmsInstrument for DidgeridooSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        DidgeridooSynth::note_on(self, note, velocity);
    }

    fn note_off(&mut self, note: u8) {
        DidgeridooSynth::note_off(self, note);
    }

    fn note_off_velocity(&mut self, note: u8, velocity: u8) {
        self.release(note, velocity);
    }

    fn control_change(&mut self, cc: u8, value: u8) {
        DidgeridooSynth::control_change(self, cc, value);
    }

    fn pitch_bend(&mut self, value_14bit: u16) {
        DidgeridooSynth::pitch_bend(self, value_14bit);
    }

    fn set_bend_range(&mut self, semitones: f64) {
        self.pitch_bend_range = semitones;
        self.params.pitch_bend = self.bend_norm * self.pitch_bend_range;
    }

    fn channel_pressure(&mut self, v: f64) {
        self.voice.pressure = v.clamp(0.0, 1.0);
    }

    fn poly_pressure(&mut self, _note: u8, v: f64) {
        self.voice.pressure = v.clamp(0.0, 1.0);
    }

    fn note_bend(&mut self, _note: u8, semitones: f64) {
        self.voice.note_bend = semitones;
    }

    fn note_timbre(&mut self, _note: u8, v: f64) {
        self.voice.timbre = v.clamp(0.0, 1.0);
    }

    fn controls(&self) -> &'static [ControlSpec] {
        CONTROLS
    }

    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        ctl_set(&mut self.params, id, norm)
    }

    fn get_control(&self, id: &str) -> Option<f64> {
        ctl_get(&self.params, id)
    }

    fn set_wear(&mut self, wear: Wear) {
        self.wear = wear;
        self.voice.set_wear(wear, self.params.wood_wear);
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
        DidgeridooSynth::panic(self);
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
    use crate::dsp::fft_in_place;

    fn render_checked(s: &mut DidgeridooSynth, n: usize) -> Vec<f32> {
        let (mut l, mut r) = (vec![0.0f32; n], vec![0.0f32; n]);
        PmsInstrument::render(s, &mut l, &mut r);
        assert!(
            l.iter().chain(&r).all(|x| x.is_finite() && x.abs() < 0.999),
            "NaN, Inf, or clipping detected"
        );
        l
    }

    fn rms(x: &[f32]) -> f64 {
        (x.iter().map(|&v| (v as f64) * (v as f64)).sum::<f64>() / x.len().max(1) as f64).sqrt()
    }

    fn power_at(x: &[f32], fs: f64, f: f64) -> f64 {
        let w = TWO_PI * f / fs;
        let n = x.len() as f64;
        let (mut re, mut im) = (0.0, 0.0);
        for (i, &v) in x.iter().enumerate() {
            let a = w * i as f64;
            let h = v as f64 * (0.5 - 0.5 * (TWO_PI * i as f64 / n).cos());
            re += h * a.cos();
            im += h * a.sin();
        }
        re * re + im * im
    }

    fn band_energy_ratio(x: &[f32], fs: f64, f_lo: f64, f_hi: f64) -> f64 {
        let n = 8192usize.min(x.len()).next_power_of_two() >> 1;
        let n = n.max(1024);
        let start = x.len().saturating_sub(n);
        let mut re = vec![0.0; n];
        let mut im = vec![0.0; n];
        for i in 0..n {
            let win = 0.5 - 0.5 * (TWO_PI * i as f64 / n as f64).cos();
            re[i] = x[start + i] as f64 * win;
        }
        fft_in_place(&mut re, &mut im);
        let (mut band, mut tot) = (0.0, 1e-18);
        for k in 1..(n / 2) {
            let f = k as f64 * fs / n as f64;
            let p = re[k] * re[k] + im[k] * im[k];
            if (30.0..=10_000.0).contains(&f) {
                tot += p;
            }
            if f >= f_lo && f <= f_hi {
                band += p;
            }
        }
        band / tot
    }

    fn spectral_centroid(x: &[f32], fs: f64) -> f64 {
        let n = 8192usize.min(x.len()).next_power_of_two() >> 1;
        let n = n.max(1024);
        let start = x.len().saturating_sub(n);
        let mut re = vec![0.0; n];
        let mut im = vec![0.0; n];
        for i in 0..n {
            let win = 0.5 - 0.5 * (TWO_PI * i as f64 / n as f64).cos();
            re[i] = x[start + i] as f64 * win;
        }
        fft_in_place(&mut re, &mut im);
        let mut num = 0.0;
        let mut den = 0.0;
        for k in 1..(n / 2) {
            let f = k as f64 * fs / n as f64;
            if (30.0..=10_000.0).contains(&f) {
                let p = re[k] * re[k] + im[k] * im[k];
                num += f * p;
                den += p;
            }
        }
        if den > 1e-18 {
            num / den
        } else {
            0.0
        }
    }

    fn cents_error(x: &[f32], fs: f64, f_target: f64) -> f64 {
        let p: Vec<f64> = (-20..=20)
            .map(|k| {
                let g = f_target * 2.0_f64.powf(k as f64 * 3.0 / 1200.0);
                power_at(x, fs, g) + 0.7 * power_at(x, fs, 2.0 * g) + 0.7 * power_at(x, fs, 3.0 * g)
            })
            .collect();
        let i = (1..p.len() - 1)
            .max_by(|&a, &b| p[a].total_cmp(&p[b]))
            .unwrap();
        let (a, b, c) = (p[i - 1], p[i], p[i + 1]);
        let denom = a - 2.0 * b + c;
        let delta = if denom.abs() > 1e-18 {
            0.5 * (a - c) / denom
        } else {
            0.0
        };
        ((i as f64 - 20.0) + delta) * 3.0
    }

    #[test]
    fn acoustic_drone_pitch_accuracy_and_bounds_48k_and_96k() {
        for fs in [48_000.0, 96_000.0] {
            for &note in &[33u8, 36, 38, 41, 45] {
                let mut s = DidgeridooSynth::new(fs, 7);
                s.set_control("room_mix", 0.0);
                s.note_on(note, 100);
                render_checked(&mut s, (fs * 0.25) as usize);
                let steady = render_checked(&mut s, (fs * 0.35) as usize);
                assert!(rms(&steady) > 0.01, "fs={fs} note={note} failed to speak");

                let f_target = midi_to_hz(note as f64);
                let err = cents_error(&steady, fs, f_target);
                assert!(
                    err.abs() < 22.0,
                    "fs={fs} note={note} f={f_target:.1} Hz is {err:.1} cents off"
                );
            }
        }
    }

    #[test]
    fn vowel_formant_sweep_matches_unsw_low_vs_high_tongue() {
        let fs = 48_000.0;
        let measure = |vowel: f64| {
            let mut s = DidgeridooSynth::new(fs, 11);
            s.set_control("room_mix", 0.0);
            s.set_control("vocal_focus", 0.90);
            s.set_control("vocal_vowel", vowel);
            s.note_on(38, 105);
            render_checked(&mut s, 12_000);
            let x = render_checked(&mut s, 16_384);
            (
                spectral_centroid(&x, fs),
                band_energy_ratio(&x, fs, 1000.0, 2600.0),
            )
        };
        let (c_oo, hi_oo) = measure(0.0);
        let (c_ee, hi_ee) = measure(0.8);
        assert!(
            c_ee > c_oo * 1.25,
            "vowel sweep did not raise centroid enough: oo={c_oo:.1} Hz, ee={c_ee:.1} Hz"
        );
        assert!(
            hi_ee > hi_oo * 1.8,
            "high tongue did not boost 1-2.6 kHz formant band enough: oo={hi_oo:.4}, ee={hi_ee:.4}"
        );
    }

    #[test]
    fn vocalization_creates_intermodulation_sidebands() {
        let fs = 48_000.0;
        let note = 38u8;
        let f0 = midi_to_hz(note as f64);
        let voice_pitch_norm = 0.45;
        let f_voice = f0 * (1.25 + 3.30 * voice_pitch_norm);
        let f_diff = (f_voice - f0).abs();
        let f_sum = f_voice + f0;

        let run = |voice_mix: f64| {
            let mut s = DidgeridooSynth::new(fs, 19);
            s.set_control("room_mix", 0.0);
            s.set_control("voice_pitch", voice_pitch_norm);
            s.set_control("voice_mix", voice_mix);
            s.note_on(note, 100);
            render_checked(&mut s, 14_000);
            let x = render_checked(&mut s, 24_000);
            power_at(&x, fs, f_diff) + power_at(&x, fs, f_sum)
        };

        let im_off = run(0.0);
        let im_on = run(0.85);
        assert!(
            im_on > im_off * 8.0,
            "voice-in-bore failed to create strong IM sidebands: off={im_off:.3e}, on={im_on:.3e}"
        );
    }

    #[test]
    fn circular_breathing_modulates_envelope_at_rhythm_speed() {
        let fs = 48_000.0;
        let mut s = DidgeridooSynth::new(fs, 23);
        s.set_control("room_mix", 0.0);
        s.set_control("breath_pattern", 0.0);
        let speed_hz = 4.0;
        s.set_control("rhythm_speed", (speed_hz - 0.5) / 11.5);
        s.set_control("rhythm_depth", 0.90);
        s.note_on(38, 105);
        render_checked(&mut s, 12_000);
        let x = render_checked(&mut s, 48_000);

        let hop = 240usize;
        let env: Vec<f32> = x.chunks(hop).map(|ch| rms(ch) as f32).collect();
        let mean = env.iter().copied().sum::<f32>() / env.len() as f32;
        let ac: Vec<f32> = env.iter().map(|&v| v - mean).collect();

        let p_target = power_at(&ac, 200.0, speed_hz);
        let p_off = power_at(&ac, 200.0, 1.5);
        assert!(
            p_target > p_off * 8.0,
            "circular breathing envelope did not modulate at {speed_hz} Hz (p_target={p_target:.3e}, p_off={p_off:.3e})"
        );
    }

    #[test]
    fn toot_overblow_shifts_fundamental_to_horn_mode() {
        let fs = 48_000.0;
        let note = 38u8;
        let f0 = midi_to_hz(note as f64);
        let taper = 0.60;
        let f_toot = f0 * 2.0_f64.powf(15.0 / 12.0);

        let mut s = DidgeridooSynth::new(fs, 31);
        s.set_control("room_mix", 0.0);
        s.set_control("bore_taper", taper);
        s.set_control("toot", 1.0);
        s.note_on(note, 115);
        render_checked(&mut s, 16_000);
        let x = render_checked(&mut s, 20_000);

        let p_toot = power_at(&x, fs, f_toot) + power_at(&x, fs, 2.0 * f_toot);
        let p_fund = power_at(&x, fs, f0);
        assert!(
            p_toot > p_fund * 10.0,
            "toot did not shift into flared-bore horn mode: p_toot={p_toot:.3e}, p_fund={p_fund:.3e}"
        );
    }

    #[test]
    fn sliding_bore_didgeribone_portamento_tracks_cleanly() {
        let fs = 48_000.0;
        let mut s = DidgeridooSynth::new(fs, 37);
        s.set_control("room_mix", 0.0);
        s.set_control("portamento", 0.35);
        s.note_on(38, 105);
        render_checked(&mut s, 12_000);
        s.note_on(35, 100);
        s.note_off(38);
        let glide = render_checked(&mut s, 18_000);
        let settled = render_checked(&mut s, 16_000);
        let max_step = glide
            .windows(2)
            .map(|w| (w[1] - w[0]).abs())
            .fold(0.0f32, f32::max);
        assert!(max_step < 0.25, "sliding bore clicked: max_step={max_step}");
        assert!(rms(&settled) > 0.01);
        let err = cents_error(&settled, fs, midi_to_hz(35.0));
        assert!(err.abs() < 22.0, "sliding bore target B1 is {err:.1} cents off");
    }

    #[test]
    fn acid_drive_increases_harmonic_grit_without_clipping() {
        let fs = 48_000.0;
        let run = |drive: f64, reso: f64| {
            let mut s = DidgeridooSynth::new(fs, 41);
            s.set_control("room_mix", 0.0);
            s.set_control("acid_drive", drive);
            s.set_control("acid_reso", reso);
            s.set_control("vocal_vowel", 0.65);
            s.note_on(38, 110);
            render_checked(&mut s, 12_000);
            render_checked(&mut s, 16_384)
        };

        let clean = run(0.0, 0.0);
        let acid = run(0.85, 0.85);
        assert_ne!(clean, acid);
        let c_clean = spectral_centroid(&clean, fs);
        let c_acid = spectral_centroid(&acid, fs);
        assert!(
            (c_acid - c_clean).abs() > 40.0 && rms(&acid) > 0.02,
            "acid drive/reso had insufficient effect: c_clean={c_clean:.1}, c_acid={c_acid:.1}"
        );
    }

    #[test]
    fn controls_round_trip_wear_and_kinds_work() {
        for kind in [
            DidgeridooKind::Yidaki,
            DidgeridooKind::Mago,
            DidgeridooKind::AcidDidge,
        ] {
            let mut s = DidgeridooSynth::with_kind(kind, 48_000.0, 5);
            for c in CONTROLS {
                let v = s.get_control(c.id).unwrap();
                assert!(s.set_control(c.id, v));
                let v2 = s.get_control(c.id).unwrap();
                if c.id != "breath_pattern" {
                    assert!((v2 - v).abs() < 1e-9, "{} failed round-trip", c.id);
                }
            }
            s.note_on(38, 100);
            let dry = render_checked(&mut s, 9_600);
            assert!(rms(&dry) > 0.005, "{} silent", kind.name());

            let mut s_mint = DidgeridooSynth::with_kind(kind, 48_000.0, 5);
            s_mint.set_wear(Wear::new(0.0, 99));
            s_mint.note_on(38, 100);
            assert_eq!(dry, render_checked(&mut s_mint, 9_600));

            let mut s_worn = DidgeridooSynth::with_kind(kind, 48_000.0, 5);
            s_worn.set_wear(Wear::new(0.7, 99));
            s_worn.note_on(38, 100);
            let worn = render_checked(&mut s_worn, 9_600);
            assert_ne!(dry, worn);
            assert!(rms(&worn) > 0.005);
        }
    }
}
