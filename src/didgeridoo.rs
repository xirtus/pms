//! Clean-room, zero-dependency, pure-Rust Didgeridoo Physical Modeling Engine.
//!
//! Grounded in published didgeridoo aeroacoustics and calibrated against real acoustic
//! recordings (`ref/didgeridoo/SOURCES.md`, UNSW Music Acoustics `AT.wav` /
//! `Circular_breaths_v1.wav` / `LloydVocalisation.wav`, and Anton's sliding didgeribone):
//! - **Beating-Lip Rosenberg Valve** (Rosenberg 1971; Fletcher, Tarnopolsky, Hollenberg,
//!   Lange, Smith & Wolfe, *Nature* 2005 / *JASA* 2006): phase-locked to a 2nd-order
//!   exact-phase lip-reed oscillator coupled to the bore waveguide. Open quotient (`OQ`)
//!   and skew (`s`) controlled by `lip_tension` and blowing pressure yield a physical
//!   −12 dB/oct power-law harmonic spectrum up to ~5 kHz.
//! - **Flared Eucalyptus Bore Waveguide**: 2× oversampled, phase-compensated fractional
//!   delay line with continuous `bore_taper` morphing between odd-harmonic closed-open
//!   yidaki reflection (`-z^{-D/2}`) and full-harmonic flared conical reflection
//!   (`+z^{-D}`), visco-thermal wall damping, Levine & Schwinger unflanged bell radiation
//!   (`p_rad ∝ dU/dt`), and smooth overblow to the flared-bore horn **toot** (~minor 10th /
//!   +15 semitones).
//! - **Series Vocal-Tract Impedance Resonator** (Tarnopolsky et al. 2005; DidgeLab):
//!   continuous 6-stop vowel morph (`oo → oh → ah → eh → ee → wa`) with `F1/F2/F3`
//!   impedance-minimum formants, dual inverse-impedance notches carving the spectral
//!   valleys, and oral-cavity lowpass coupling.
//! - **Voice-in-Bore & Throat Growl**: Rosenberg glottal pulse modulating lip flow
//!   `u · (1 + β·v) + v` to create authentic `|n·f₀ ± k·f_v|` sum/difference
//!   intermodulation sidebands (kangaroo/dingo vocal calls) plus 31–45 Hz throat growl.
//! - **Circular Breathing, Stop Consonants (`di ga` / `ti ka`) & Rolled-R Trill**:
//!   5 cheek-squeeze / diaphragm patterns with realistic refill pitch dip & nasal
//!   inhalation air, pre-release vocal-tract choke + alveolar/velar burst on `tongue_slap`,
//!   pitch-dropping `cheek_pop`, and 26 Hz rolled-R `tongue_trill`.
//! - **Electronic / Acid Drone Blend (`acid_drive`, `acid_reso`)**: inspired by Aphex
//!   Twin's *"Digeridoo"* (1992). At `0.0`, 100% bypassed pure acoustic eucalyptus wood;
//!   when dialed in, adds breath-gated sub-octave analog weight, asymmetric overdrive,
//!   and a 4-pole nonlinear resonant SVF tracking `vocal_vowel` + the circular-breathing
//!   envelope.
//! - **5-Domain Deterministic `Wear` & `StageAmbience`**.

use crate::dsp::{
    midi_to_hz, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, Rng, TWO_PI,
};
use crate::instrument::{ControlGroup, ControlSpec, PmsInstrument};
use crate::reverb::StageAmbience;
use crate::wear::{Wear, WearDomain};
use std::f64::consts::PI;

const CTL_INTERVAL: u32 = 16;
const MAX_HELD: usize = 16;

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
    /// Lip embouchure tension [0..1]: controls Rosenberg beating-lip open quotient (0 = loose/warm, 1 = tight/bright) (CC14)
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
            vocal_vowel: 0.35, // warm "oh/ah" resonant drone
            vocal_focus: 0.58,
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
            bore_taper: 0.42, // gently tapered eucalyptus yidaki
            wood_wear: 0.0,
            breath_noise: 0.14,
            portamento_ms: 18.0,
            lip_tension: 0.48,
            tongue_trill: 0.0,
            tuning_hz: 440.0,
            pitch_bend: 0.0,
            micro_tuning_cents: [0.0; 12],
            room_mix: 0.28,
            room_size: 0.85,
            distance: 0.28,
            mic_angle: 0.0,
            mic_spread: 0.80,
        };
        match kind {
            DidgeridooKind::Yidaki => {}
            DidgeridooKind::Mago => {
                p.bore_taper = 0.78;
                p.vocal_vowel = 0.48;
                p.vocal_focus = 0.68;
                p.lip_tension = 0.62;
                p.tongue_slap = 0.50;
                p.cheek_pop = 0.38;
            }
            DidgeridooKind::AcidDidge => {
                p.bore_taper = 0.65;
                p.vocal_vowel = 0.55;
                p.vocal_focus = 0.72;
                p.lip_tension = 0.70;
                p.rhythm_speed = 4.6; // ~138 BPM rave pulse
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

/// 6-stop human vocal tract formant table calibrated against UNSW `AT.wav` & Tarnopolsky et al.:
/// `(F1 Hz, F2 Hz, F3 Hz, Q_scale)`
/// Morphs continuously: oo (0.0) → oh (0.2) → ah (0.4) → eh (0.6) → ee (0.8) → wa (1.0)
/// Note: UNSW `AT.wav` exhibits low-tongue formant peak at ~988 Hz and high-tongue peak at ~1747 Hz.
const VOWEL_TABLE: [(f64, f64, f64, f64); 6] = [
    (310.0, 880.0, 2150.0, 1.00),  // oo (/u/) — low tongue, pursed lips, hollow
    (460.0, 990.0, 2350.0, 1.05),  // oh (/o/) — UNSW low-tongue ~988 Hz warm drone
    (710.0, 1260.0, 2520.0, 1.15), // ah (/a/) — open chest resonance
    (560.0, 1750.0, 2680.0, 1.28), // eh (/e/) — UNSW high-tongue ~1747 Hz constriction
    (340.0, 2280.0, 3120.0, 1.38), // ee (/i/) — high front tongue, piercing overtone
    (800.0, 1640.0, 2960.0, 1.40), // wa — wide jaw flare / forward bark
];

#[inline]
fn interpolate_vowel(v: f64) -> (f64, f64, f64, f64) {
    let pos = v.clamp(0.0, 1.0) * ((VOWEL_TABLE.len() - 1) as f64);
    let idx = (pos.floor() as usize).min(VOWEL_TABLE.len() - 2);
    let frac = pos - idx as f64;
    let t = frac * frac * (3.0 - 2.0 * frac);
    let a = VOWEL_TABLE[idx];
    let b = VOWEL_TABLE[idx + 1];
    let f1 = a.0 * (b.0 / a.0).powf(t);
    let f2 = a.1 * (b.1 / a.1).powf(t);
    let f3 = a.2 * (b.2 / a.2).powf(t);
    let qs = a.3 + (b.3 - a.3) * t;
    (f1, f2, f3, qs)
}

/// Rosenberg (1971) / Fletcher et al. (2006) beating-lip volume-flow pulse.
/// `tau` in [0, 1), `oq` = open quotient in [0.24..0.72], `skew` in [0.55..0.82].
/// Slope discontinuity at `tau = oq` produces a physical −12 dB/oct power-law harmonic tail.
#[inline]
fn rosenberg_lip_pulse(tau: f64, oq: f64, skew: f64) -> f64 {
    let tp = skew * oq;
    let tn = (1.0 - skew) * oq;
    if tau < tp {
        0.5 * (1.0 - (PI * tau / tp.max(1e-4)).cos())
    } else if tau < oq {
        (0.5 * PI * (tau - tp) / tn.max(1e-4)).cos()
    } else {
        0.0
    }
}

#[inline]
fn dc_phase_delay(r: f64, fs: f64, f: f64) -> f64 {
    let w = TWO_PI * f / fs;
    if w < 1e-6 {
        return 0.0;
    }
    ((r * w.sin()).atan2(1.0 - r * w.cos()) - w.sin().atan2(1.0 - w.cos())) / w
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
            // Smooth 1:1 circular breath swell (diaphragm push + cheek refill trough near ph=0.5)
            let env = 0.5 + 0.5 * (TWO_PI * ph).cos();
            let vowel = 0.14 * (TWO_PI * ph).sin();
            // Nasal inhalation peaks briefly during the cheek-refill trough (ph ~ 0.45..0.60)
            let inhale = (1.0 - env).powi(3);
            let dip_cents = -14.0 * inhale;
            (env, vowel, inhale, dip_cents, wrapped, false)
        }
        BreathPattern::ThreeBeat => {
            let sub = ph * 3.0;
            let idx = sub.floor() as u32;
            let prev_idx = (prev_ph * 3.0).floor() as u32;
            let f = sub - sub.floor();
            let trig = idx != prev_idx || wrapped;
            let (amp, cheek) = match idx % 3 {
                0 => (1.00, false),
                1 => (0.48, false),
                _ => (0.80, true),
            };
            let shape = amp * (-3.0 * f).exp().max(0.20);
            let vowel = if cheek {
                0.24 * (1.0 - f)
            } else {
                0.08 * (1.0 - f)
            };
            let inhale = if cheek { (-5.0 * f).exp() } else { 0.0 };
            let dip_cents = if cheek { -12.0 * (1.0 - f) } else { 0.0 };
            (shape, vowel, inhale, dip_cents, trig && !cheek, trig && cheek)
        }
        BreathPattern::FourBeat => {
            let sub = ph * 4.0;
            let idx = sub.floor() as u32;
            let prev_idx = (prev_ph * 4.0).floor() as u32;
            let f = sub - sub.floor();
            let trig = idx != prev_idx || wrapped;
            let (amp, cheek) = match idx % 4 {
                0 => (1.00, false),
                1 => (0.36, false),
                2 => (0.76, false),
                _ => (0.88, true),
            };
            let shape = amp * (0.22 + 0.78 * (-3.4 * f).exp());
            let vowel = if cheek {
                0.25 * (1.0 - f)
            } else if idx % 4 == 0 {
                0.15 * (1.0 - f)
            } else {
                -0.06
            };
            let inhale = if cheek { (-4.5 * f).exp() } else { 0.0 };
            let dip_cents = if cheek { -14.0 * (1.0 - f) } else { 0.0 };
            (
                shape,
                vowel,
                inhale,
                dip_cents,
                trig && (idx % 4 == 0 || idx % 4 == 2),
                trig && cheek,
            )
        }
        BreathPattern::Triplets => {
            let sub = ph * 6.0;
            let idx = sub.floor() as u32;
            let prev_idx = (prev_ph * 6.0).floor() as u32;
            let f = sub - sub.floor();
            let trig = idx != prev_idx || wrapped;
            let amp = match idx % 3 {
                0 => 1.00,
                1 => 0.55,
                _ => 0.76,
            };
            let cheek = idx % 3 == 2;
            let shape = amp * (0.25 + 0.75 * (-4.0 * f).exp());
            let vowel = 0.16 * (TWO_PI * ph * 2.0).sin();
            let inhale = if cheek { 0.6 * (-5.0 * f).exp() } else { 0.0 };
            let dip_cents = if cheek { -8.0 * (1.0 - f) } else { 0.0 };
            (
                shape,
                vowel,
                inhale,
                dip_cents,
                trig && idx % 3 == 0,
                trig && cheek,
            )
        }
        BreathPattern::Wobble => {
            let w1 = 0.5 + 0.5 * (TWO_PI * ph).sin();
            let w2 = 0.5 + 0.5 * (TWO_PI * ph * 2.0 + 0.6).cos();
            let env = 0.24 + 0.76 * (0.65 * w1 + 0.35 * w2);
            let vowel = 0.28 * (TWO_PI * ph).sin();
            let inhale = (1.0 - env).powi(2) * 0.75;
            let dip_cents = -10.0 * inhale;
            (env, vowel, inhale, dip_cents, wrapped, false)
        }
    }
}

/// Deterministic 5-domain physical wear cache for one didgeridoo.
#[derive(Clone, Copy)]
struct WearFx {
    on: bool,
    cents: f64,
    refl_loss: f64,
    hiss: f64,
    dull: f64,
    dent_db: f64,
    dent_hz: f64,
    wobble: f64,
}

const MINT_WEAR: WearFx = WearFx {
    on: false,
    cents: 0.0,
    refl_loss: 0.0,
    hiss: 0.0,
    dull: 1.0,
    dent_db: 0.0,
    dent_hz: 900.0,
    wobble: 0.0,
};

fn compute_wear_fx(w: &Wear, wood_wear: f64, note: f64) -> WearFx {
    let ww = wood_wear.clamp(0.0, 1.0);
    if w.is_mint() && ww <= 0.0 {
        return MINT_WEAR;
    }
    let n = note.round().clamp(0.0, 127.0) as u32;
    let tu = (w.level(WearDomain::Tuning) + 0.35 * ww).clamp(0.0, 1.0);
    let ex = (w.level(WearDomain::Exciter) + 0.45 * ww).clamp(0.0, 1.0);
    let lo = (w.level(WearDomain::Loss) + 0.50 * ww).clamp(0.0, 1.0);
    let no = (w.level(WearDomain::Noise) + 0.65 * ww).clamp(0.0, 1.0);
    let st = (w.level(WearDomain::Structure) + 0.55 * ww).clamp(0.0, 1.0);
    let crack = w.fault(n, 3, WearDomain::Structure, 0.25);

    WearFx {
        on: true,
        cents: tu * (8.0 * w.part_gauss(n, 1) + 12.0 * w.part(0, 7)),
        refl_loss: 0.028 * lo + 0.035 * crack,
        hiss: 0.55 * no + 0.40 * ex,
        dull: (1.0 - 0.36 * st).clamp(0.55, 1.0),
        dent_db: -8.5 * st - 4.0 * crack,
        dent_hz: 520.0 * 3.8_f64.powf(0.5 + 0.5 * w.part(1, 11)),
        wobble: 0.65 * ex,
    }
}

/// Smoothly updated control-rate coefficients for the 2× oversampled inner loop.
#[derive(Clone, Copy)]
struct LoopCoefs {
    f_play: f64,
    delay_full: f64,
    delay_half: f64,
    even_mix: f64,
    refl_gain: f64,
    lip_w: f64,
    lip_damp: f64,
    lip_oq: f64,
    lip_skew: f64,
    lip_couple: f64,
    voice_inc: f64,
    voice_amt: f64,
    growl_inc: f64,
    growl_amt: f64,
    trill_inc: f64,
    trill_amt: f64,
    sub_inc: f64,
    acid_drive: f64,
    acid_reso: f64,
    breath_noise_gain: f64,
    nasal_gain: f64,
    out_trim: f64,
}

impl Default for LoopCoefs {
    fn default() -> Self {
        Self {
            f_play: 65.41,
            delay_full: 1460.0,
            delay_half: 730.0,
            even_mix: 0.45,
            refl_gain: 0.94,
            lip_w: 0.004,
            lip_damp: 0.001,
            lip_oq: 0.48,
            lip_skew: 0.72,
            lip_couple: 0.34,
            voice_inc: 0.01,
            voice_amt: 0.0,
            growl_inc: 0.002,
            growl_amt: 0.0,
            trill_inc: 0.0017,
            trill_amt: 0.0,
            sub_inc: 0.002,
            acid_drive: 0.0,
            acid_reso: 0.0,
            breath_noise_gain: 0.02,
            nasal_gain: 0.0,
            out_trim: 0.54,
        }
    }
}

/// Core 2× oversampled monophonic didgeridoo physical-modeling voice.
pub struct DidgeridooVoice {
    fs_os: f64,
    k: LoopCoefs,
    wx: WearFx,
    wear: Wear,

    // Flared eucalyptus bore waveguide
    bore_delay: DelayLine,
    bore_lp: OnePole,
    bore_dc: DcBlocker,
    dc_r: f64,

    // Exact-phase 2nd-order lip-reed oscillator + beating-lip Rosenberg state
    lip_x: f64,
    lip_v: f64,
    u_flow_prev: f64,

    // Bell radiation (Levine & Schwinger low-ka tilt) & eucalyptus wood body shaping
    rad_hp: Biquad,
    wood_body1: Biquad,
    wood_body2: Biquad,
    wood_lp: Biquad,
    wear_dent: Biquad,

    // Series vocal-tract impedance resonator (F1, F2, F3 + dual UNSW inverse-impedance notches)
    formant_f1: Biquad,
    formant_f2: Biquad,
    formant_f3: Biquad,
    tract_notch1: Biquad,
    tract_notch2: Biquad,

    // Aphex Twin acid resonant filter (2-stage nonlinear 4-pole SVF)
    acid_s1: f64,
    acid_s2: f64,
    acid_s3: f64,
    acid_s4: f64,
    acid_g: f64,
    acid_k: f64,

    // Transients, stop-consonant choke & noise
    noise: PinkNoise,
    rng: Rng,
    breath_bp: Biquad,
    nasal_bp: Biquad,
    tongue_bp: Biquad,
    cheek_bp: Biquad,
    tongue_env: f64,
    tongue_choke: f64,
    cheek_env: f64,
    cheek_phase: f64,
    kick_env: f64,
    kick_phase: f64,

    // Oscillators & modulators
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
    energy: f64,
    ctl: u32,

    // Output downsampler & stereo stage ambience
    decimator_l: Decimator2x,
    decimator_r: Decimator2x,
    out_dc_l: DcBlocker,
    out_dc_r: DcBlocker,
    ambience: StageAmbience,
}

impl DidgeridooVoice {
    pub fn new(fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let max_delay = (fs_os / 24.0) as usize + 64;
        let dc_r = (1.0 - TWO_PI * 9.0 / fs_os).clamp(0.95, 0.9999);

        let mut bore_lp = OnePole::new();
        bore_lp.set_cutoff(fs_os, 2400.0);

        let mut ambience = StageAmbience::new(fs_out);
        ambience.amount = 0.28;
        ambience.room_size = 0.85;
        ambience.damping = 0.58;
        ambience.update();

        Self {
            fs_os,
            k: LoopCoefs::default(),
            wx: MINT_WEAR,
            wear: Wear::default(),
            bore_delay: DelayLine::new(max_delay),
            bore_lp,
            bore_dc: DcBlocker::new(fs_os, 9.0),
            dc_r,
            lip_x: 0.0,
            lip_v: 0.0,
            u_flow_prev: 0.0,
            rad_hp: Biquad::highpass(fs_os, 75.0, 0.68),
            wood_body1: Biquad::peaking(fs_os, 175.0, 1.2, 3.0),
            wood_body2: Biquad::peaking(fs_os, 510.0, 1.4, 2.2),
            wood_lp: Biquad::lowpass(fs_os, 3600.0, 0.72),
            wear_dent: Biquad::bypass(),
            formant_f1: Biquad::peaking(fs_os, 460.0, 2.6, 5.0),
            formant_f2: Biquad::peaking(fs_os, 1050.0, 3.4, 6.0),
            formant_f3: Biquad::peaking(fs_os, 2450.0, 3.8, 3.5),
            tract_notch1: Biquad::peaking(fs_os, 720.0, 2.2, -5.0),
            tract_notch2: Biquad::peaking(fs_os, 1850.0, 2.4, -4.0),
            acid_s1: 0.0,
            acid_s2: 0.0,
            acid_s3: 0.0,
            acid_s4: 0.0,
            acid_g: 0.05,
            acid_k: 1.8,
            noise: PinkNoise::new(seed),
            rng: Rng::new(seed ^ 0xD1D6_E21D),
            breath_bp: Biquad::bandpass_peak(fs_os, 1450.0, 1.1),
            nasal_bp: Biquad::bandpass_peak(fs_os, 3100.0, 1.4),
            tongue_bp: Biquad::bandpass_peak(fs_os, 2150.0, 2.3),
            cheek_bp: Biquad::bandpass_peak(fs_os, 480.0, 3.2),
            tongue_env: 0.0,
            tongue_choke: 0.0,
            cheek_env: 0.0,
            cheek_phase: 0.0,
            kick_env: 0.0,
            kick_phase: 0.0,
            voice_phase: 0.0,
            growl_phase: 0.0,
            trill_phase: 0.0,
            sub_phase: 0.0,
            rhythm_phase: 0.0,
            wander_phase: 0.7,
            rhythm_env_s: 1.0,
            rhythm_vowel_s: 0.0,
            rhythm_inhale_s: 0.0,
            rhythm_dip_s: 0.0,
            active: false,
            releasing: false,
            note: 38.0,
            target_note: 38.0,
            velocity: 0.85,
            p_env: 0.0,
            atk_c: 0.001,
            rel_c: 0.0004,
            porta_c: 0.002,
            expr_s: 0.78,
            toot_s: 0.0,
            bend_s: 0.0,
            vol_s: 0.95,
            room_s: 0.85,
            pressure: 0.0,
            note_bend: 0.0,
            timbre: 0.5,
            energy: 0.0,
            ctl: 0,
            decimator_l: Decimator2x::new(fs_os),
            decimator_r: Decimator2x::new(fs_os),
            out_dc_l: DcBlocker::new(fs_out, 14.0),
            out_dc_r: DcBlocker::new(fs_out, 14.0),
            ambience,
        }
    }

    pub fn set_wear(&mut self, w: Wear, wood_wear: f64) {
        self.wear = w;
        self.wx = compute_wear_fx(&w, wood_wear, self.target_note);
    }

    fn sounding(&self) -> bool {
        self.active || self.energy > 1e-6
    }

    fn reset_audio_state(&mut self) {
        self.bore_delay.clear();
        self.bore_lp.reset();
        self.bore_dc.reset();
        self.lip_x = 0.0;
        self.lip_v = 0.0;
        self.u_flow_prev = 0.0;
        self.rad_hp.reset();
        self.wood_body1.reset();
        self.wood_body2.reset();
        self.wood_lp.reset();
        self.wear_dent.reset();
        self.formant_f1.reset();
        self.formant_f2.reset();
        self.formant_f3.reset();
        self.tract_notch1.reset();
        self.tract_notch2.reset();
        self.acid_s1 = 0.0;
        self.acid_s2 = 0.0;
        self.acid_s3 = 0.0;
        self.acid_s4 = 0.0;
        self.decimator_l.reset();
        self.decimator_r.reset();
        self.out_dc_l.reset();
        self.out_dc_r.reset();
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &DidgeridooParams) {
        let vel = velocity.clamp(0.05, 1.0);
        if !self.sounding() {
            self.reset_audio_state();
            self.note = note;
            self.p_env = 0.0;
            self.energy = 0.0;
            self.rhythm_phase = 0.0;
            self.kick_phase = 0.0;
        }
        self.active = true;
        self.releasing = false;
        self.target_note = note;
        self.velocity = vel;
        self.wx = compute_wear_fx(&self.wear, p.wood_wear, note);

        let atk_ms = 26.0 - 13.0 * vel;
        self.atk_c = 1.0 - (-1.0 / (atk_ms * 0.001 * self.fs_os)).exp();
        self.porta_c = 1.0 - (-1.0 / (p.portamento_ms.max(2.0) * 0.001 * self.fs_os)).exp();

        self.kick_env = 0.48 + 0.52 * vel;
        let ts = p.tongue_slap.clamp(0.0, 1.0);
        self.tongue_env = (ts * (0.35 + 0.75 * vel)).min(1.2);
        self.tongue_choke = (ts * 0.55 * vel).min(0.85);
        self.cheek_env = (p.cheek_pop.clamp(0.0, 1.0) * (0.30 + 0.70 * vel)).min(1.2);
        self.cheek_phase = 0.0;
        self.ctl = 0;
    }

    pub fn glide_to(&mut self, note: f64, velocity: f64, p: &DidgeridooParams) {
        if self.active && !self.releasing {
            let vel = velocity.clamp(0.05, 1.0);
            self.target_note = note;
            self.velocity = 0.6 * self.velocity + 0.4 * vel;
            self.wx = compute_wear_fx(&self.wear, p.wood_wear, note);
            self.porta_c = 1.0 - (-1.0 / (p.portamento_ms.max(2.0) * 0.001 * self.fs_os)).exp();
            let ts = p.tongue_slap.clamp(0.0, 1.0);
            self.tongue_env = self.tongue_env.max(ts * 0.45 * vel);
            self.tongue_choke = self.tongue_choke.max(ts * 0.35 * vel);
            self.ctl = 0;
        } else {
            self.note_on(note, velocity, p);
        }
    }

    pub fn note_off(&mut self, rel_vel: f64) {
        if self.active && !self.releasing {
            self.releasing = true;
            let rv = rel_vel.clamp(0.0, 1.0);
            let rel_ms = 55.0 - 25.0 * rv;
            self.rel_c = 1.0 - (-1.0 / (rel_ms * 0.001 * self.fs_os)).exp();
        }
    }

    fn update_ctl(&mut self, p: &DidgeridooParams) {
        let fs = self.fs_os;
        let dt = CTL_INTERVAL as f64 / fs;
        self.wx = compute_wear_fx(&self.wear, p.wood_wear, self.target_note);
        let wx = self.wx;

        let expr_target = (p.expression + 0.35 * self.pressure).clamp(0.05, 1.15);
        self.expr_s += 0.08 * (expr_target - self.expr_s);
        self.bend_s += 0.14 * (p.pitch_bend + self.note_bend - self.bend_s);
        self.toot_s += 0.045 * (p.toot.clamp(0.0, 1.0) - self.toot_s);

        // Organic human pitch & embouchure wander (±2–4 cents, DidgeLab Section 6)
        self.wander_phase += TWO_PI * 0.37 * dt;
        if self.wander_phase >= TWO_PI {
            self.wander_phase -= TWO_PI;
        }
        let wander_cents = (1.1 + 6.5 * wx.wobble)
            * (self.wander_phase.sin() + 0.45 * (self.wander_phase * 2.17).cos());

        // Circular-breathing rhythmic pulse engine (with cheek-refill pitch dip & nasal inhalation)
        let r_depth = p.rhythm_depth.clamp(0.0, 1.0);
        let r_speed = p.rhythm_speed.clamp(0.5, 12.0);
        let prev_rph = self.rhythm_phase;
        self.rhythm_phase += r_speed * dt;
        if self.rhythm_phase >= 1.0 {
            self.rhythm_phase -= self.rhythm_phase.floor();
        }
        let (pat_env, pat_vowel, pat_inhale, pat_dip, trig_tongue, trig_cheek) =
            eval_breath_pattern(p.breath_pattern, self.rhythm_phase, prev_rph);
        let target_r_env = (1.0 - r_depth) + r_depth * (0.24 + 0.86 * pat_env);
        let target_r_vowel = r_depth * pat_vowel;
        let target_r_inhale = r_depth * pat_inhale;
        let target_r_dip = r_depth * pat_dip;
        self.rhythm_env_s += 0.24 * (target_r_env - self.rhythm_env_s);
        self.rhythm_vowel_s += 0.20 * (target_r_vowel - self.rhythm_vowel_s);
        self.rhythm_inhale_s += 0.22 * (target_r_inhale - self.rhythm_inhale_s);
        self.rhythm_dip_s += 0.18 * (target_r_dip - self.rhythm_dip_s);

        if self.active && !self.releasing && r_depth > 0.12 {
            if trig_tongue && p.tongue_slap > 0.05 {
                let ts = p.tongue_slap.clamp(0.0, 1.0);
                self.tongue_env = self.tongue_env.max(ts * r_depth * 0.88);
                // Authentic `di ga` / `ti ka` stop consonant chokes lip flow briefly before burst
                self.tongue_choke = self.tongue_choke.max(ts * r_depth * 0.65);
            }
            if trig_cheek && p.cheek_pop > 0.05 {
                self.cheek_env = self
                    .cheek_env
                    .max(p.cheek_pop.clamp(0.0, 1.0) * r_depth * 0.90);
                self.cheek_phase = 0.0;
            }
        }

        // Fundamental pitch with micro-tuning, tuning_hz, bend, wear, circular-breath refill dip
        let pc = (self.note.round() as i32).rem_euclid(12) as usize;
        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.85, 1.15);
        let total_cents = p.micro_tuning_cents[pc] + wx.cents + wander_cents + self.rhythm_dip_s;
        let f_fund = (midi_to_hz(self.note + self.bend_s)
            * tune_ratio
            * 2.0_f64.powf(total_cents / 1200.0))
        .clamp(28.0, 420.0);

        // Flared-bore overblow ("toot") horn mode:
        // Cylindrical yidaki (~0.0) overblows near +16.5 st; flared conical (~1.0) near +14.0 st;
        // default flared setting (~0.6) lands right at minor 10th (+15.0 st, 2.378× f0).
        let taper = p.bore_taper.clamp(0.0, 1.0);
        let toot_semitones = 16.5 - 2.5 * taper;
        let toot_ratio = 2.0_f64.powf(toot_semitones / 12.0);
        let toot_blend = ((self.toot_s - 0.18) / 0.52).clamp(0.0, 1.0);
        let toot_smooth = toot_blend * toot_blend * (3.0 - 2.0 * toot_blend);
        let f_play = f_fund * (1.0 + (toot_ratio - 1.0) * toot_smooth);

        // Visco-thermal bore wall damping lowpass (wood absorption + wear dullness)
        let bore_fc = ((1800.0 + 1400.0 * taper + 950.0 * toot_smooth) * wx.dull)
            .clamp(650.0, 6200.0)
            .max(3.2 * f_play);
        self.bore_lp.set_cutoff(fs, bore_fc);

        // Exact loop phase-delay compensation so drone, toot, and sliding portamento stay dead-in-tune
        let lp_pd = self.bore_lp.phase_delay(fs, f_play);
        let dc_pd = dc_phase_delay(self.dc_r, fs, f_play);
        let period = fs / f_play;
        let delay_full = (period - lp_pd - dc_pd).clamp(6.0, fs / 26.0);
        let delay_half = (0.5 * period - lp_pd - dc_pd).clamp(4.0, delay_full * 0.5);

        // Taper controls odd vs even harmonic reflection balance:
        // 0.0 (yidaki) -> mostly half-period inverting (-tap_half) => strong H1/H3/H5 (AT.wav / yidaki_172m)
        // 1.0 (flared conical) -> mostly full-period (+tap_full) => rich H1/H2/H3/H4 (rob_jouke)
        let even_mix = (0.12 + 0.76 * taper + 0.20 * toot_smooth).clamp(0.10, 0.94);

        let refl_gain = (0.938 - 0.015 * (1.0 - self.expr_s.min(1.0)) - wx.refl_loss)
            .clamp(0.85, 0.962);

        // Exact-phase 2nd-order lip-reed oscillator tuned at f_play
        let f_lip = f_play.clamp(24.0, fs * 0.22);
        let w_lip = TWO_PI * f_lip / fs;
        let lip_q = 2.8 + 1.5 * toot_smooth + 0.6 * self.expr_s.min(1.0);
        let lip_damp = w_lip / lip_q;

        // Rosenberg beating-lip Open Quotient (OQ) & skew:
        // Higher lip_tension / expression / toot narrows OQ => richer upper harmonics up to 5 kHz!
        let tens = p.lip_tension.clamp(0.0, 1.0);
        let lip_oq = (0.66 - 0.34 * tens - 0.08 * toot_smooth - 0.06 * (self.expr_s - 0.5))
            .clamp(0.24, 0.72);
        let lip_skew = (0.64 + 0.14 * tens + 0.04 * toot_smooth).clamp(0.55, 0.82);

        // Vocalization (voice-in-bore) & throat growl & rolled-R tongue trill
        let v_ratio = 1.25 + 3.30 * p.voice_pitch.clamp(0.0, 1.0);
        let f_voice = (f_fund * v_ratio).clamp(75.0, 680.0);
        let f_growl = 31.0 + 14.0 * p.growl.clamp(0.0, 1.0);
        let f_trill = 25.5 + 3.5 * p.tongue_trill.clamp(0.0, 1.0);

        // Series vocal-tract formant resonator (calibrated to UNSW `AT.wav` low vs high tongue!)
        let eff_vowel =
            (p.vocal_vowel + (self.timbre - 0.5) * 0.55 + self.rhythm_vowel_s).clamp(0.0, 1.0);
        let (f1_hz, f2_hz, f3_hz, q_scale) = interpolate_vowel(eff_vowel);
        let focus = (p.vocal_focus + 0.20 * self.pressure).clamp(0.0, 1.0);

        // As tongue moves forward/high (eff_vowel 0.0 -> 0.8..1.0), F2/F3 project strongly
        // while the UNSW inverse-impedance notches carve the valleys around F2.
        let bright_v = eff_vowel;
        let q1 = (1.7 + 3.4 * focus) * q_scale;
        let q2 = (1.9 + 5.2 * focus) * q_scale;
        let q3 = (2.1 + 4.6 * focus) * q_scale;
        let g1 = (1.5 + 8.0 * focus) * (1.15 - 0.60 * bright_v);
        let g2 = (2.8 + 15.0 * focus) * (0.72 + 0.62 * bright_v);
        let g3 = (1.2 + 11.5 * focus) * (0.48 + 0.90 * bright_v);

        // Dual UNSW inverse-impedance notches (series tract Z_max carving valleys between F1-F2 & F2-F3)
        let notch1_hz = (f1_hz * f2_hz).sqrt().clamp(340.0, 1650.0);
        let notch2_hz = (f2_hz * f3_hz).sqrt().clamp(1350.0, 2900.0);
        let notch1_db = -(2.0 + 7.5 * focus);
        let notch2_db = -(1.2 + 5.0 * focus);

        self.formant_f1
            .set_coeffs_from(Biquad::peaking(fs, f1_hz.clamp(120.0, fs * 0.42), q1, g1));
        self.formant_f2
            .set_coeffs_from(Biquad::peaking(fs, f2_hz.clamp(250.0, fs * 0.42), q2, g2));
        self.formant_f3
            .set_coeffs_from(Biquad::peaking(fs, f3_hz.clamp(800.0, fs * 0.44), q3, g3));
        self.tract_notch1.set_coeffs_from(Biquad::peaking(
            fs,
            notch1_hz,
            2.1 + 1.8 * focus,
            notch1_db,
        ));
        self.tract_notch2.set_coeffs_from(Biquad::peaking(
            fs,
            notch2_hz,
            2.3 + 1.6 * focus,
            notch2_db,
        ));

        // Levine & Schwinger unflanged bell radiation + oral-cavity lowpass coupling
        let rad_hp_hz = (68.0 + 55.0 * taper + 45.0 * toot_smooth + 48.0 * bright_v * focus)
            .clamp(55.0, 240.0);
        self.rad_hp
            .set_coeffs_from(Biquad::highpass(fs, rad_hp_hz, 0.65));
        let vowel_lp = 1300.0 + 3600.0 * bright_v;
        let wood_lp_hz = ((0.65 * vowel_lp + 1100.0 + 900.0 * toot_smooth) * wx.dull)
            .clamp(1100.0, 6800.0);
        self.wood_lp
            .set_coeffs_from(Biquad::lowpass(fs, wood_lp_hz, 0.72));
        if wx.on {
            self.wear_dent
                .set_coeffs_from(Biquad::peaking(fs, wx.dent_hz, 3.0, wx.dent_db));
        }

        // Aphex Twin acid resonant filter coefficients (2-stage nonlinear 4-pole SVF)
        let acid_drive = p.acid_drive.clamp(0.0, 1.0);
        let acid_reso = p.acid_reso.clamp(0.0, 1.0);
        if acid_drive > 1e-4 || acid_reso > 1e-4 {
            let sweep_norm = (0.15 + 0.72 * eff_vowel + 0.28 * (self.rhythm_env_s - 0.5))
                .clamp(0.02, 1.0);
            let acid_fc = (180.0 * (3800.0 / 180.0_f64).powf(sweep_norm)).clamp(120.0, fs * 0.22);
            self.acid_g = (PI * acid_fc / fs).tan().clamp(0.002, 0.95);
            self.acid_k = (1.65 - 1.45 * acid_reso).clamp(0.20, 1.65);
        }

        self.k = LoopCoefs {
            f_play,
            delay_full,
            delay_half,
            even_mix,
            refl_gain,
            lip_w: w_lip,
            lip_damp,
            lip_oq,
            lip_skew,
            lip_couple: 0.35 + 0.14 * toot_smooth,
            voice_inc: TWO_PI * f_voice / fs,
            voice_amt: p.voice_mix.clamp(0.0, 1.0),
            growl_inc: TWO_PI * f_growl / fs,
            growl_amt: p.growl.clamp(0.0, 1.0),
            trill_inc: TWO_PI * f_trill / fs,
            trill_amt: p.tongue_trill.clamp(0.0, 1.0),
            sub_inc: TWO_PI * (0.5 * f_fund) / fs,
            acid_drive,
            acid_reso,
            breath_noise_gain: 0.020 * (p.breath_noise.clamp(0.0, 1.0) + 0.85 * wx.hiss),
            nasal_gain: 0.022 * self.rhythm_inhale_s * (0.4 + 0.6 * p.breath_noise.clamp(0.0, 1.0)),
            out_trim: 0.52,
        };
    }

    #[inline]
    fn tick_os(&mut self, p: &DidgeridooParams) -> (f64, f64) {
        if self.ctl == 0 {
            self.update_ctl(p);
            self.ctl = CTL_INTERVAL;
        }
        self.ctl -= 1;

        // Smooth sliding-bore portamento toward target note
        self.note += self.porta_c * (self.target_note - self.note);

        // Breath pressure envelope
        if self.active && !self.releasing {
            self.p_env += self.atk_c * (1.0 - self.p_env);
        } else {
            self.p_env += self.rel_c * (0.0 - self.p_env);
            if self.p_env < 1e-5 && self.energy < 1e-6 {
                self.active = false;
                self.releasing = false;
                self.p_env = 0.0;
                return (0.0, 0.0);
            }
        }

        let k = self.k;

        // Stop-consonant pre-release choke (`di ga` / `ti ka`) + rolled-R tongue-tip trill
        let choke_att = 1.0 - 0.58 * self.tongue_choke;
        self.tongue_choke *= 0.9968; // ~16 ms realistic stop-consonant dip

        let mut trill_mod = 1.0;
        if k.trill_amt > 1e-4 {
            self.trill_phase += k.trill_inc;
            if self.trill_phase >= TWO_PI {
                self.trill_phase -= TWO_PI;
            }
            // Periodic alveolar near-closure dips (~26 Hz rolled-R)
            let dip = 0.5 - 0.5 * self.trill_phase.cos();
            trill_mod = 1.0 - 0.62 * k.trill_amt * dip * dip;
        }

        let p_base = self.p_env
            * (0.42 + 0.58 * self.velocity)
            * self.expr_s
            * self.rhythm_env_s
            * choke_att
            * trill_mod;

        // 1. Voice-in-bore glottal wave + throat growl (Lloyd Hollenberg / DidgeLab §5.4)
        let mut voice_sig = 0.0;
        let mut voice_leak = 0.0;
        if k.voice_amt > 1e-4 {
            self.voice_phase += k.voice_inc;
            if self.voice_phase >= TWO_PI {
                self.voice_phase -= TWO_PI;
            }
            // Rosenberg glottal pulse (strong -12 dB/oct vocal fold spectrum)
            let v_tau = self.voice_phase / TWO_PI;
            let glot = 2.0 * rosenberg_lip_pulse(v_tau, 0.55, 0.70) - 0.55;
            voice_sig = glot * k.voice_amt;
            voice_leak = 0.28 * voice_sig * p_base;
        }

        let mut growl_mod = 1.0;
        if k.growl_amt > 1e-4 {
            self.growl_phase += k.growl_inc;
            if self.growl_phase >= TWO_PI {
                self.growl_phase -= TWO_PI;
            }
            let g_wave = (self.growl_phase.sin() + 0.45 * (2.0 * self.growl_phase).sin()) * 0.7;
            growl_mod = (1.0 + 0.48 * k.growl_amt * g_wave).clamp(0.35, 1.65);
        }

        // Upstream mouth pressure (modulated by voice + growl)
        let p_mouth = (p_base * growl_mod * (1.0 + 0.85 * voice_sig)).max(0.0);

        // 2. Read bore waveguide reflection (morphing odd-harmonic yidaki <-> flared conical)
        let tap_full = self.bore_delay.read_cubic(k.delay_full);
        let tap_half = self.bore_delay.read_cubic(k.delay_half);
        let p_refl_raw = (1.0 - k.even_mix) * (-tap_half) + k.even_mix * tap_full;
        let p_refl = self.bore_dc.process(self.bore_lp.process(p_refl_raw));

        // 3. Exact-phase 2nd-order lip-reed oscillator + Rosenberg beating-lip valve
        // `lip_v` has 0° phase shift at f_play; `(lip_v, lip_x)` traces a clean circular orbit
        // whose angle `theta` gives the instantaneous physical lip-cycle phase `tau` in [0, 1)!
        let w = k.lip_w;
        let lip_drive = p_refl + 0.10 * voice_sig * p_base;
        let lip_acc = w * (lip_drive - self.lip_x) - k.lip_damp * self.lip_v;
        self.lip_v = (self.lip_v + lip_acc).clamp(-2.5, 2.5);
        self.lip_x = (self.lip_x + w * self.lip_v).clamp(-2.5, 2.5);

        let lip_amp = (self.lip_v * self.lip_v + self.lip_x * self.lip_x).sqrt();
        let theta = self.lip_x.atan2(self.lip_v); // 0 rad at positive lip_v peak
        let tau_raw = if theta < 0.0 {
            (theta + TWO_PI) / TWO_PI
        } else {
            theta / TWO_PI
        };
        // Shift tau so the Rosenberg pulse peak (tau = skew * oq) aligns with theta = 0 (0° phase lag!)
        let tau = (tau_raw + k.lip_skew * k.lip_oq) % 1.0;

        // True beating-lip Rosenberg pulse (Fletcher et al. 2006 / DidgeLab §2.2),
        // scaled smoothly by physical lip oscillation amplitude and Bernoulli pressure law.
        let rose = rosenberg_lip_pulse(tau, k.lip_oq, k.lip_skew);
        let amp_env = (lip_amp * 2.5).tanh();
        let dp_pos = (p_mouth - 0.22 * p_refl).max(0.0);
        // Nonlinear vocalization product `u * (1 + beta * v)` yields strong `|n*f0 ± k*f_v|` IM tones
        let u_pulse = amp_env * rose * (dp_pos + 1e-5).sqrt();
        let u_flow = (1.65 * u_pulse + 0.22 * self.lip_v * (dp_pos + 1e-5).sqrt()).tanh()
            * (0.58 + 0.62 * p_mouth.min(1.5));

        // 4. Transients: startup kick, tongue slap (`di ga` / `ti ka`), cheek pop,
        //    pitch-synchronous lip breath noise (DidgeLab §5.5), & circular-breath nasal inhale
        let w_noise = self.noise.next();
        let mut kick = 0.0;
        if self.kick_env > 1e-5 {
            self.kick_phase += TWO_PI * k.f_play / self.fs_os;
            if self.kick_phase >= TWO_PI {
                self.kick_phase -= TWO_PI;
            }
            kick = 0.36 * self.kick_env * self.kick_phase.sin();
            self.kick_env *= 0.9960;
        }

        let mut tongue_sig = 0.0;
        if self.tongue_env > 1e-5 {
            let plosive = self
                .tongue_bp
                .process(w_noise * 2.5 + 0.38 * self.rng.next_bipolar());
            tongue_sig = 0.68 * self.tongue_env * plosive;
            self.tongue_env *= 0.9912;
        }

        let mut cheek_sig = 0.0;
        if self.cheek_env > 1e-5 {
            let f_ck = 340.0 + 280.0 * self.cheek_env.min(1.0);
            self.cheek_phase += TWO_PI * f_ck / self.fs_os;
            if self.cheek_phase >= TWO_PI {
                self.cheek_phase -= TWO_PI;
            }
            let pop = self
                .cheek_bp
                .process(self.cheek_phase.sin() + 0.35 * w_noise);
            cheek_sig = 0.55 * self.cheek_env * pop;
            self.cheek_env *= 0.9945;
        }

        // Pitch-synchronous lip-cycle breath noise: `(1 + 0.8 * cos(theta)) / 1.8`
        let lip_sync = (1.0 + 0.8 * theta.cos()) * (1.0 / 1.8);
        let breath_turb = k.breath_noise_gain
            * (0.35 + 0.65 * p_base)
            * lip_sync
            * self.breath_bp.process(w_noise);

        // Nasal inhalation noise during circular-breathing refill (does NOT pass through bore!)
        let nasal_air = if k.nasal_gain > 1e-5 {
            k.nasal_gain * self.p_env * self.nasal_bp.process(w_noise)
        } else {
            0.0
        };

        // 5. Couple flow + transients into bore waveguide
        let bore_in = (k.refl_gain * p_refl
            + k.lip_couple * (u_flow - 0.22 * p_base)
            + kick
            + 0.45 * tongue_sig
            + 0.40 * cheek_sig
            + breath_turb)
            .tanh();
        self.bore_delay.write(bore_in);

        self.energy = 0.9992 * self.energy + 0.0008 * (bore_in * bore_in);

        // 6. Levine & Schwinger unflanged bell radiation (p_rad ∝ dU/dt) + wood body shaping
        // The Rosenberg lip-closure discontinuity creates a sharp dU/dt impulse every cycle,
        // giving real didgeridoos their rich -5 to -6 dB Mud/Body harmonic bed.
        let du_dt = (u_flow - self.u_flow_prev) * (self.fs_os / 2200.0);
        self.u_flow_prev = u_flow;
        // Nonlinear acoustic steepening in the bore (Burgers-equation harmonic enrichment)
        let steep = (u_flow * du_dt * 1.35).tanh();
        let radiated = self.rad_hp.process(
            0.38 * bore_in + 0.42 * u_flow + 1.15 * du_dt.tanh() + 0.60 * steep + voice_leak,
        );
        let woody = self
            .wood_lp
            .process(self.wood_body2.process(self.wood_body1.process(radiated)));
        let worn = if self.wx.on {
            self.wear_dent.process(woody)
        } else {
            woody
        };

        // 7. Series vocal-tract impedance resonator (F1/F2/F3 + dual UNSW inverse-impedance notches)
        let notched = self.tract_notch2.process(self.tract_notch1.process(worn));
        let vocalized = self
            .formant_f3
            .process(self.formant_f2.process(self.formant_f1.process(notched)));

        // Direct mouthpiece presence + un-filtered nasal inhalation air
        let acoustic =
            vocalized + 0.38 * tongue_sig + 0.25 * cheek_sig + 0.55 * breath_turb + nasal_air;

        // 8. Optional Aphex Twin "Digeridoo" (1992) electronic / acid drone blend
        // At acid_drive == 0.0 and acid_reso == 0.0, 100% pure acoustic eucalyptus wood!
        let final_mono = if k.acid_drive > 1e-4 || k.acid_reso > 1e-4 {
            self.sub_phase += k.sub_inc;
            if self.sub_phase >= TWO_PI {
                self.sub_phase -= TWO_PI;
            }
            let sub_osc = (0.72 * self.sub_phase.sin() + 0.28 * (2.0 * self.sub_phase).sin())
                * p_base
                * k.acid_drive
                * 0.24;

            let pre_gain = 1.0 + 7.5 * k.acid_drive;
            let driven = ((acoustic + sub_osc) * pre_gain + 0.22 * k.acid_drive).tanh()
                - (0.22 * k.acid_drive).tanh();

            let g = self.acid_g;
            let damp = self.acid_k;
            let a1 = 1.0 / (1.0 + g * (g + damp));
            let a2 = g * a1;
            let a3 = g * a2;

            // Stage 1: MS-20 / TB-303 nonlinear resonant SVF (soft-clipped resonance feedback)
            let v3_1 = driven - self.acid_s2;
            let v1_1 = a1 * self.acid_s1 + a2 * v3_1;
            let v2_1 = self.acid_s2 + a2 * self.acid_s1 + a3 * v3_1;
            self.acid_s1 = (2.0 * v1_1 - self.acid_s1).clamp(-4.0, 4.0);
            self.acid_s2 = (2.0 * v2_1 - self.acid_s2).clamp(-4.0, 4.0);

            // Stage 2: 4-pole squelchy bandpass + lowpass acid peak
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

        let side = 0.08
            * (0.45 * tongue_sig + 0.30 * cheek_sig + 0.25 * (vocalized - worn) + 0.40 * nasal_air);
        let out_l = (final_mono + side) * k.out_trim;
        let out_r = (final_mono - side) * k.out_trim;
        (out_l, out_r)
    }

    pub fn process_stereo(&mut self, p: &DidgeridooParams) -> (f32, f32) {
        let (l0, r0) = self.tick_os(p);
        let (l1, r1) = self.tick_os(p);
        let dl = self.out_dc_l.process(self.decimator_l.decimate(l0, l1));
        let dr = self.out_dc_r.process(self.decimator_r.decimate(r0, r1));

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
            for &note in &[36u8, 38, 41, 45] {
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
        let (c_oo, hi_oo) = measure(0.0); // UNSW low tongue ("oo")
        let (c_ee, hi_ee) = measure(0.8); // UNSW high tongue ("ee")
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
        let note = 38u8; // D2 = 73.416 Hz
        let f0 = midi_to_hz(note as f64);
        let voice_pitch_norm = 0.45; // v_ratio = 1.25 + 3.30 * 0.45 = 2.735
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
        let taper = 0.60; // toot_semitones = 16.5 - 2.5 * 0.6 = 15.0 st (minor 10th)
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
        // Validates continuous fractional delay-line length modulation (Anton sliding didgeribone)
        let fs = 48_000.0;
        let mut s = DidgeridooSynth::new(fs, 37);
        s.set_control("room_mix", 0.0);
        s.set_control("portamento", 0.35); // ~90 ms smooth slide
        s.note_on(38, 105); // D2 = 73.4 Hz
        render_checked(&mut s, 12_000);
        // Slide down to B1 (61.7 Hz) while holding note
        s.note_on(35, 100);
        s.note_off(38);
        let glide = render_checked(&mut s, 18_000);
        let settled = render_checked(&mut s, 16_000);
        // No clicks/discontinuities during slide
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
