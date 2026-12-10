//! Plucked strings (`PluckedSynth`): concert pedal harp, lever (Celtic) harp and two
//! voicings of a nylon-string classical guitar.
//!
//! Model
//!   - String: modal bank. Partial k of a stiff string, `f_k = k f0 sqrt(1 + B k^2)`, is one
//!     complex resonator; its loss follows a material law `d0 + d1 f + d2 f^2` whose
//!     coefficients change with string register (wound / gut / nylon). The lowest partials
//!     have a second, weakly bridge-coupled polarization: slightly detuned, slower, quieter,
//!     which gives the two-stage decay and slow beating.
//!   - Pluck: the finger is a force at `beta L`. It loads the string along a ramp (the push,
//!     audible as a faint precursor), then lets go in two stages: the flesh rolls off
//!     (critically damped, cutoff = finger hardness) and the nail snaps the rest. Mode k
//!     takes `sin(k pi beta)` of that force, so the comb, the 1/k force spectrum and the
//!     attack transient all come from one time-domain signal. Re-plucking a ringing string
//!     simply adds a new force on top while the finger contact damps the old motion.
//!   - Bridge and body: the summed bridge force drives body modes. Each mode has a shape
//!     along the bridge (`1 + b u`, u = string position), so bass and treble strings excite
//!     the body differently, and its own gain to the left and right microphone: stereo is
//!     radiated by the mode shapes, not panned.
//!   - Sympathetic strings: every open string (all of them on a harp, six on a guitar) is a
//!     lossy comb fed by the bridge.
//!   - Hands: note-off damping (guitar), palm mute, harmonics (finger on a node), hammer-on /
//!     pull-off / slide on one guitar string, vibrato, bends, pedal / fret buzz, squeaks.

use crate::dsp::{DcBlocker, Rng, TWO_PI};
use crate::instrument::{ControlGroup, ControlSpec, PmsInstrument};
use crate::reverb::StageAmbience;
use crate::wear::{Wear, WearDomain};
use std::f64::consts::PI;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum PluckedKind {
    ConcertHarp,
    CelticHarp,
    ClassicalGuitar,
    GuitarArpeggios,
}

impl PluckedKind {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "celtic" | "celtic_harp" | "lever" | "lever_harp" => Self::CelticHarp,
            "guitar" | "classical" | "classical_guitar" | "nylon" => Self::ClassicalGuitar,
            "arpeggio" | "arpeggios" | "guitar_arpeggios" | "fingerstyle" => Self::GuitarArpeggios,
            _ => Self::ConcertHarp,
        }
    }
    pub fn is_harp(self) -> bool {
        matches!(self, Self::ConcertHarp | Self::CelticHarp)
    }
    pub fn is_guitar(self) -> bool {
        !self.is_harp()
    }
    fn spec(self) -> &'static Spec {
        match self {
            Self::ConcertHarp => &CONCERT,
            Self::CelticHarp => &CELTIC,
            Self::ClassicalGuitar => &CLASSICAL,
            Self::GuitarArpeggios => &ARPEGGIO,
        }
    }
}

/// Legacy parameter block (v1 API). Still honoured: each field scales the calibrated model.
#[derive(Clone, Copy, Debug)]
pub struct PluckedParams {
    pub kind: PluckedKind,
    /// Pluck point as a fraction of the string; 0 keeps the calibrated register curve.
    pub pluck_position: f64,
    /// 0 nail .. 1 flesh; 0.5 is the calibrated finger.
    pub finger_softness: f64,
    /// Body mode level, 1 = calibrated.
    pub body_resonance: f64,
    /// Sympathetic string level, 1 = calibrated.
    pub sympathetic: f64,
    /// Finger noise level, 1 = calibrated.
    pub mechanical_noise: f64,
    pub tuning_hz: f64,
    pub reverb_amount: f64,
    pub room_size: f64,
    pub reverb_damping: f64,
    pub mic_spread: f64,
    pub volume: f64,
}

impl PluckedParams {
    pub fn for_kind(kind: PluckedKind) -> Self {
        Self {
            kind,
            pluck_position: 0.0,
            finger_softness: 0.5,
            body_resonance: 1.0,
            sympathetic: 1.0,
            mechanical_noise: 1.0,
            tuning_hz: 440.0,
            reverb_amount: 0.0,
            room_size: if kind.is_harp() { 0.9 } else { 0.65 },
            reverb_damping: 0.5,
            mic_spread: 0.7,
            volume: 1.0,
        }
    }
}

// ---------------------------------------------------------------------------
// Instrument tables
// ---------------------------------------------------------------------------

/// Fitted to the non-held-out reference notes. Register curves are anchors over MIDI pitch,
/// interpolated linearly: where the string material or the hand position changes.
struct Fit {
    an: &'static [f64],
    /// Pluck point (fraction of the sounding length).
    beta: &'static [f64],
    /// Flesh release cutoff, Hz, at velocity 1.
    fc: &'static [f64],
    /// Nail share of the release, dB, at velocity 0.7.
    r: &'static [f64],
    /// Pluck force, dB, at velocity 0.7.
    l0: &'static [f64],
    /// Loss law, dB/s: d0 + d1 f_kHz + d2 f_kHz^2.
    d0: &'static [f64],
    d1: &'static [f64],
    d2: f64,
    /// Velocity laws: force exponent, cutoff exponent, nail dB per unit velocity.
    gam: f64,
    kap: f64,
    rv: f64,
    /// Body modes: Hz, Q, gain to left mic, gain to right mic, shape slope along the bridge.
    modes: &'static [[f64; 5]],
    /// Stiffness-controlled residual (flat) path to each mic, and right-minus-left delay, s.
    dl: f64,
    dr: f64,
    tau: f64,
    inh: &'static [(f64, f64)],
    /// Tuning stretch of the reference instrument, cents.
    stretch: &'static [(f64, f64)],
}

struct Spec {
    fit: &'static Fit,
    lo: u8,
    hi: u8,
    /// Output makeup, dB.
    gain_db: f64,
    /// Finger push time, ms (lengthened for strings whose period is longer).
    push_ms: f64,
    /// Second polarization: level into the bridge, loss relative to the first, detune.
    pol_amp: f64,
    pol_loss: f64,
    pol_det: f64,
    /// Sympathetic coupling (bridge force into each free string).
    symp: f64,
    /// Default `release` control: 1 = strings ring on after note-off (harps).
    release: f64,
    /// Tension modulation: cents sharp at full velocity for C2, scaled by 1/f0.
    tm_cents: f64,
    /// CC67 at 127: level, dB.
    soft_db: f64,
}

// BEGIN FIT TABLES (generated from the reference fit; do not hand-edit)
static FIT_CONCERT_HARP: Fit = Fit {
    an: &[24.0, 36.0, 48.0, 60.0, 72.0, 91.0], beta: &[0.47724, 0.47961, 0.28118, 0.094544, 0.43947, 0.22023], fc: &[519.27, 259.98, 1268.3, 233.67, 625.53, 335.95], r: &[-17.969, -22.103, -20.81, -24.068, -24.505, -40.963], l0: &[-7.0933, -0.91243, -19.705, -10.389, -11.775, 1.1531],
    d0: &[7.6351, 3.2789, 5.8628, 9.3953, 29.665, 36.185], d1: &[8.8326, 11.442, 21.277, 8.9241, 3.223, 0.30301], d2: 2.4241, gam: 1.5185, kap: 0.30388, rv: 15.117,
    modes: &[[73.98, 32.149, -0.4239, -0.1100, -0.4145], [85.69, 12.705, 0.6582, -0.5181, 0.8541], [113.08, 9.475, 0.7713, 0.5528, 0.8861], [149.10, 10.632, 0.4995, 1.1072, 0.7989], [236.99, 25.106, -0.2373, 0.1799, -1.2156], [257.52, 13.166, 0.6561, 0.5907, 1.1301], [343.58, 27.254, 3.3054, 2.6472, 0.8361], [411.84, 50.695, 1.1191, 3.9120, 0.7373], [539.57, 58.064, 0.8123, 2.7084, 0.9129], [912.47, 59.997, -2.4435, 1.9110, 0.1278], [1108.96, 4.000, -0.3172, -0.3526, -1.3114], [1419.61, 57.860, -0.8979, -0.8803, -1.1877], [1869.45, 4.322, -0.7790, -0.7896, 0.1055], [2631.52, 8.070, -2.9772, 2.8669, 1.2770], [2877.24, 4.412, 0.4283, -1.5197, 0.4235], [4495.18, 4.141, -0.5829, -0.9803, 1.0376]],
    dl: -0.004126, dr: 0.0016029, tau: 0.000163,
    inh: &[(24.0, 0.00026), (36.0, 5e-05), (48.0, 0.00016), (60.0, 0.00026), (72.0, 0.00019), (91.0, 0.0008)],
    stretch: &[(24.0, -8.7), (36.0, -2.5), (48.0, -0.8), (60.0, -2.3), (72.0, 1.7), (91.0, 8.0)],
};
static FIT_CELTIC_HARP: Fit = Fit {
    an: &[36.0, 48.0, 60.0, 84.0], beta: &[0.22933, 0.44697, 0.12259, 0.46094], fc: &[1057.3, 767.27, 732.17, 2097.1], r: &[-24.479, -25.14, -10.134, -10.338], l0: &[-4.9083, -5.3388, -19.387, -4.1954],
    d0: &[0.77307, 6.7594, 2.6264, 52.501], d1: &[32.822, 27.336, 21.438, 0.55014], d2: 0.44883, gam: 0.84024, kap: 0.73475, rv: 59.265,
    modes: &[[60.42, 21.067, 0.5071, -1.1586, 0.8540], [86.27, 21.093, 0.0615, -1.2612, 0.3583], [140.25, 21.286, -0.3001, -0.7471, 0.7240], [200.07, 21.430, -0.4007, -0.1173, 0.2359], [263.02, 59.988, 3.0147, 3.2851, 1.4873], [336.62, 4.315, 0.2325, 0.3385, -0.7885], [498.76, 21.423, -0.7059, -0.6275, -1.0933], [530.49, 21.062, 1.6009, -0.7680, 0.5918], [847.94, 6.284, 0.7164, 0.7997, -0.5211], [1181.32, 21.904, 1.1156, 1.5868, -0.6724], [1731.19, 8.162, -3.0096, 2.8290, -0.1258], [1807.47, 4.003, 2.2275, -2.7321, -0.3644], [2482.82, 52.671, -3.9866, 0.4584, -0.9199], [4048.55, 4.037, -0.5397, 0.3683, -1.2168]],
    dl: -0.013459, dr: 0.016315, tau: -0.0002625,
    inh: &[(36.0, 0.00013), (48.0, 0.00037), (60.0, 0.0003), (84.0, 0.00063)],
    stretch: &[(36.0, -4.1), (48.0, -1.9), (60.0, -1.7), (84.0, 4.3)],
};
static FIT_CLASSICAL_GUITAR: Fit = Fit {
    an: &[40.0, 45.0, 55.0, 59.0, 76.0], beta: &[0.098951, 0.35006, 0.19103, 0.18671, 0.08], fc: &[2133.9, 1113.9, 1528.5, 2090.3, 733.33], r: &[-50.0, -5.134, -9.8332, -11.653, -23.968], l0: &[-11.05, -11.039, -5.5784, -12.761, -0.21314],
    d0: &[11.489, 3.7558, 11.968, 12.512, 21.71], d1: &[0.14653, 5.5853, 7.8907, 1.3585, 1.9322e-05], d2: 2.4514, gam: 1.5896, kap: 0.85534, rv: 17.375,
    modes: &[[67.55, 9.102, -1.2577, -1.2452, -0.6751], [100.45, 30.042, -0.3262, -0.8919, -0.2336], [143.40, 4.031, -1.0463, -0.9673, -1.3143], [149.90, 5.340, 3.9877, 2.3805, 0.6593], [191.08, 23.473, -1.7334, -0.7010, -0.0243], [322.63, 18.676, 3.9444, 1.5357, 0.7432], [373.87, 21.896, -1.6596, -1.4327, 0.8205], [539.38, 31.679, -0.2200, -0.1042, -1.2714], [573.55, 59.654, -0.9514, -0.4258, 1.5000], [700.41, 17.270, -0.9457, -0.8299, 0.5348], [915.60, 4.000, -0.3318, -0.3206, -1.2311], [1230.83, 7.772, 0.1504, -0.3987, 0.7587], [1560.80, 4.001, -0.2547, -0.3199, -1.5000], [2469.32, 59.990, 0.1901, -0.1199, 1.5000], [2812.96, 4.000, -0.3876, -0.1773, 0.7488], [3999.01, 48.514, -0.3813, 0.0127, 0.1861]],
    dl: 0.25821, dr: 0.14477, tau: 0.001233,
    inh: &[(40.0, 4e-05), (45.0, 8e-06), (55.0, 4e-06), (59.0, 0.00014), (64.0, 0.0001), (76.0, 0.00079)],
    stretch: &[(40.0, -3.7), (45.0, -1.7), (55.0, 0.1), (59.0, -1.4), (76.0, 0.3)],
};
static FIT_GUITAR_ARPEGGIOS: Fit = Fit {
    an: &[40.0, 55.0, 64.0], beta: &[0.29815, 0.40834, 0.09498], fc: &[812.72, 842.79, 323.73], r: &[-11.172, -21.354, -28.758], l0: &[-15.368, -17.514, 0.79661],
    d0: &[7.6558, 9.4793, 20.76], d1: &[6.7411, 10.793, 4.8967], d2: 0.62273, gam: 2.126, kap: 0.3347, rv: 28.037,
    modes: &[[78.62, 45.830, -1.5472, -1.4958, 0.0555], [91.66, 4.121, -0.7809, -0.6118, -0.3359], [167.44, 15.171, -0.6263, 0.0280, -0.4754], [293.72, 4.000, 1.2559, 0.5414, -1.4738], [401.40, 17.486, -0.9918, -0.6667, -0.6616], [734.57, 46.557, 1.7151, 0.7425, 1.4999], [1104.11, 48.815, 1.6720, 2.7569, -1.1426], [1384.15, 51.981, 2.4790, 2.9768, 0.2239], [2975.92, 54.845, -1.7275, 2.2689, 0.3082], [4455.32, 4.060, -1.4972, -0.3151, -0.4115]],
    dl: 0.70663, dr: 0.59368, tau: -7.158e-05,
    inh: &[(40.0, 4e-05), (45.0, 8e-06), (55.0, 4e-06), (59.0, 0.00014), (64.0, 0.0001), (76.0, 0.00079)],
    stretch: &[(40.0, -2.5), (55.0, 1.2), (64.0, -0.4)],
};
// END FIT TABLES

static CONCERT: Spec = Spec { fit: &FIT_CONCERT_HARP, lo: 23, hi: 103, gain_db: 12.0, push_ms: 18.0, pol_amp: 0.07, pol_loss: 0.3, pol_det: 4e-4, symp: 1.0, release: 1.0, tm_cents: 9.0, soft_db: -3.9 };
static CELTIC: Spec = Spec { fit: &FIT_CELTIC_HARP, lo: 36, hi: 93, gain_db: 4.0, push_ms: 18.0, pol_amp: 0.07, pol_loss: 0.3, pol_det: 4e-4, symp: 1.0, release: 1.0, tm_cents: 6.0, soft_db: -2.4 };
static CLASSICAL: Spec = Spec { fit: &FIT_CLASSICAL_GUITAR, lo: 40, hi: 83, gain_db: 6.0, push_ms: 18.0, pol_amp: 0.07, pol_loss: 0.3, pol_det: 5e-4, symp: 1.0, release: 0.36, tm_cents: 5.0, soft_db: -0.3 };
static ARPEGGIO: Spec = Spec { fit: &FIT_GUITAR_ARPEGGIOS, lo: 40, hi: 83, gain_db: 6.0, push_ms: 18.0, pol_amp: 0.07, pol_loss: 0.3, pol_det: 5e-4, symp: 1.0, release: 0.36, tm_cents: 5.0, soft_db: -0.3 };

const GUITAR_OPEN: [u8; 6] = [40, 45, 50, 55, 59, 64];

fn lerp(xs: &[f64], ys: &[f64], x: f64) -> f64 {
    let n = xs.len().min(ys.len());
    if x <= xs[0] {
        return ys[0];
    }
    for i in 1..n {
        if x <= xs[i] {
            return ys[i - 1] + (ys[i] - ys[i - 1]) * (x - xs[i - 1]) / (xs[i] - xs[i - 1]);
        }
    }
    ys[n - 1]
}

fn lerp_pairs(t: &[(f64, f64)], x: f64, log: bool) -> f64 {
    let f = |v: f64| if log { v.ln() } else { v };
    let mut y = f(t[t.len() - 1].1);
    if x <= t[0].0 {
        y = f(t[0].1);
    } else {
        for i in 1..t.len() {
            if x <= t[i].0 {
                y = f(t[i - 1].1) + (f(t[i].1) - f(t[i - 1].1)) * (x - t[i - 1].0) / (t[i].0 - t[i - 1].0);
                break;
            }
        }
    }
    if log { y.exp() } else { y }
}

#[inline]
fn db(x: f64) -> f64 {
    10f64.powf(x / 20.0)
}

// ---------------------------------------------------------------------------
// Controls
// ---------------------------------------------------------------------------

#[derive(Clone, Copy, PartialEq, Eq)]
#[repr(usize)]
enum C {
    PluckPos,
    Hardness,
    Nail,
    Angle,
    Attack,
    Soft,
    Bright,
    Decay,
    Release,
    Sustain,
    BodyRes,
    BodySize,
    BodyDamp,
    Symp,
    Age,
    Noise,
    Vibrato,
    Harmonic,
    Mute,
    Spread,
    Room,
    Volume,
    Buzz,
    Stroke,
    Position,
    Legato,
    Squeak,
    PedalKey,
}
const NC: usize = 28;

use ControlGroup::{Excitation, Mechanics, Performance, Resonator, Space};
const fn cs(id: &'static str, name: &'static str, g: ControlGroup, cc: u8) -> ControlSpec {
    ControlSpec::new(id, name, g, Some(cc))
}
const fn bi(id: &'static str, name: &'static str, g: ControlGroup, cc: u8) -> ControlSpec {
    ControlSpec::bipolar(id, name, g, Some(cc))
}

/// Shared head of both tables: (which, spec). CCs 64/67/70/72/73/74/75 follow Pianoteq.
const COMMON: [(C, ControlSpec); 22] = [
    (C::PluckPos, bi("pluck_position", "Pluck position (bridge .. middle)", Excitation, 16)),
    (C::Hardness, bi("finger_hardness", "Finger hardness (flesh .. hard)", Excitation, 70)),
    (C::Nail, bi("nail", "Nail share of the release", Excitation, 17)),
    (C::Angle, bi("pluck_angle", "Pluck angle (into the top .. along it)", Excitation, 18)),
    (C::Attack, bi("attack", "Finger push time", Excitation, 73)),
    (C::Soft, cs("soft", "Soft / sons etouffes", Performance, 67)),
    (C::Bright, bi("brightness", "String brightness (high-frequency loss)", Resonator, 74)),
    (C::Decay, bi("decay", "String decay time", Resonator, 75)),
    (C::Release, cs("release", "Release damping time (1 = ring on)", Performance, 72)),
    (C::BodyRes, bi("body_resonance", "Body mode level", Resonator, 19)),
    (C::BodySize, bi("body_size", "Body size", Resonator, 20)),
    (C::BodyDamp, bi("body_damping", "Body wood damping", Resonator, 21)),
    (C::Symp, bi("sympathetic", "Sympathetic strings", Resonator, 22)),
    (C::Age, cs("string_age", "String age (new .. dead)", Mechanics, 23)),
    (C::Noise, cs("finger_noise", "Finger noise", Mechanics, 24)),
    (C::Vibrato, cs("vibrato", "Vibrato depth", Performance, 1)),
    (C::Harmonic, cs("harmonic", "Harmonics (off, octave, 12th, 2 octaves, +3rd)", Performance, 25)),
    (C::Mute, cs("mute", "Palm / hand mute", Performance, 26)),
    (C::Spread, bi("mic_spread", "Microphone spacing", Space, 27)),
    (C::Room, cs("room", "Room", Space, 91)),
    (C::Volume, cs("volume", "Volume", Space, 7)),
    (C::Buzz, cs("buzz", "Buzz (pedal disc, lever or fret)", Mechanics, 28)),
];

const fn build<const N: usize, const X: usize>(extra: [(C, ControlSpec); X]) -> ([C; N], [ControlSpec; N]) {
    let mut w = [C::PluckPos; N];
    let mut s = [COMMON[0].1; N];
    let mut i = 0;
    while i < N {
        let e = if i < 22 { COMMON[i] } else { extra[i - 22] };
        w[i] = e.0;
        s[i] = e.1;
        i += 1;
    }
    (w, s)
}

const HARP_T: ([C; 23], [ControlSpec; 23]) = build([(C::PedalKey, bi("pedal_key", "Pedals / levers: key (7 flats .. 7 sharps)", Mechanics, 29))]);
const GUITAR_T: ([C; 27], [ControlSpec; 27]) = build([
    (C::Sustain, cs("sustain", "Let ring", Performance, 64)),
    (C::Stroke, cs("stroke", "Free stroke .. rest stroke", Excitation, 30)),
    (C::Position, cs("position", "Left-hand position (nut .. 12th fret)", Performance, 31)),
    (C::Legato, cs("legato", "Slurs on one string (off, hammer-on, slide)", Performance, 68)),
    (C::Squeak, cs("squeak", "String squeak and finger release noise", Mechanics, 85)),
]);
/// Control table of the harps. The guitars have their own (`GUITAR_CONTROLS`).
pub static CONTROLS: &[ControlSpec] = &HARP_T.1;
pub static GUITAR_CONTROLS: &[ControlSpec] = &GUITAR_T.1;
static HARP_WHICH: &[C] = &HARP_T.0;
static GUITAR_WHICH: &[C] = &GUITAR_T.0;

fn defaults(kind: PluckedKind) -> [f64; NC] {
    let mut d = [0.5; NC];
    for c in [C::Soft, C::Sustain, C::Age, C::Vibrato, C::Harmonic, C::Mute, C::Room, C::Buzz, C::Stroke, C::Position, C::Legato] {
        d[c as usize] = 0.0;
    }
    d[C::Noise as usize] = 0.2;
    d[C::Squeak as usize] = 0.2;
    d[C::Volume as usize] = 0.8;
    d[C::Release as usize] = kind.spec().release;
    d
}

// ---------------------------------------------------------------------------
// One string
// ---------------------------------------------------------------------------

const KMAX: usize = 96;
const NPOL: usize = 8;
const NRES: usize = KMAX + NPOL;
const TICK: usize = 32;
const FMAX: f64 = 10_000.0;

#[derive(Clone, Copy, PartialEq)]
enum Ph {
    Idle,
    Push,
    Rel,
}

/// Everything one pluck needs, resolved from tables, controls and wear at note-on.
#[derive(Clone, Copy)]
struct Pluck {
    f0: f64,
    cents: f64,
    inh: f64,
    beta: f64,
    fc: f64,
    r: f64,
    force: f64,
    push: usize,
    d0: f64,
    d1: f64,
    d2: f64,
    pol_in: f64,
    pol_out: f64,
    pol_loss: f64,
    pol_det: f64,
    u: f64,
    noise: f64,
    tm: f64,
    contact: f64,
    rel_sig: f64,
    buzz: f64,
    /// False string (wear): partial frequencies wander off the stiff-string law.
    falsity: f64,
    glide: f64,
    seed: u32,
}

struct Voice {
    fs: f64,
    on: bool,
    note: u8,
    string: usize,
    fret: f64,
    held: bool,
    sost: bool,
    age: u64,
    n: usize,
    nk: usize,
    re: [f64; NRES],
    im: [f64; NRES],
    cr: [f64; NRES],
    ci: [f64; NRES],
    gin: [f64; NRES],
    wout: [f64; NRES],
    c0: [f64; NRES],
    s0: [f64; NRES],
    rad: [f64; NRES],
    ratio: [f64; NRES],
    dfw: [f64; NRES],
    ph: Ph,
    t: usize,
    push_len: usize,
    f: f64,
    df: f64,
    rel_r: f64,
    fs0: f64,
    tt: f64,
    e: f64,
    q: f64,
    dq: f64,
    nz_amp: f64,
    nz_env: f64,
    f0: f64,
    cents_applied: f64,
    glide: f64,
    glide_k: f64,
    tm: f64,
    nbend: f64,
    npress: f64,
    timbre: f64,
    dsig: f64,
    dsig_applied: f64,
    contact: f64,
    rel_sig: f64,
    u: f64,
    env: f64,
    since: usize,
    buzz: f64,
    buzz_thr: f64,
    buzz_prev: f64,
}

struct TickCtx {
    sustain: bool,
    mute_sig: f64,
    cents: f64,
    vib: f64,
    vib_depth: f64,
    drift: f64,
}

impl Voice {
    fn new(fs: f64) -> Self {
        Self {
            fs,
            on: false,
            note: 0,
            string: 0,
            fret: 0.0,
            held: false,
            sost: false,
            age: 0,
            n: 0,
            nk: 0,
            re: [0.0; NRES],
            im: [0.0; NRES],
            cr: [0.0; NRES],
            ci: [0.0; NRES],
            gin: [0.0; NRES],
            wout: [0.0; NRES],
            c0: [0.0; NRES],
            s0: [0.0; NRES],
            rad: [0.0; NRES],
            ratio: [0.0; NRES],
            dfw: [0.0; NRES],
            ph: Ph::Idle,
            t: 0,
            push_len: 1,
            f: 0.0,
            df: 0.0,
            rel_r: 0.0,
            fs0: 0.0,
            tt: 0.0,
            e: 0.0,
            q: 0.0,
            dq: 0.0,
            nz_amp: 0.0,
            nz_env: 0.0,
            f0: 440.0,
            cents_applied: 0.0,
            glide: 0.0,
            glide_k: 0.0,
            tm: 0.0,
            nbend: 0.0,
            npress: 0.0,
            timbre: 0.5,
            dsig: 0.0,
            dsig_applied: 0.0,
            contact: 0.0,
            rel_sig: 0.0,
            u: 0.0,
            env: 0.0,
            since: 0,
            buzz: 0.0,
            buzz_thr: 1.0,
            buzz_prev: 0.0,
        }
    }

    fn kill(&mut self) {
        self.on = false;
        self.held = false;
        self.sost = false;
        self.ph = Ph::Idle;
        self.f = 0.0;
        self.env = 0.0;
        self.re = [0.0; NRES];
        self.im = [0.0; NRES];
        self.buzz_prev = 0.0;
    }

    /// (Re)build the partial tables for a pitch. Vibration already on the string is kept.
    fn string_setup(&mut self, p: &Pluck) {
        let mut k_top = 0;
        for k in 1..=KMAX {
            let kf = k as f64;
            if kf * p.f0 * (1.0 + p.inh * kf * kf).sqrt() > FMAX {
                break;
            }
            k_top = k;
        }
        let k_top = k_top.max(1);
        let mut h = p.seed.wrapping_mul(2_654_435_761).max(1);
        for e in 0..NRES {
            let (k, pol) = if e < NPOL { (e + 1, true) } else { (e - NPOL + 1, false) };
            let live = k <= k_top;
            if e >= NPOL + self.nk.min(k_top) || (pol && !live) {
                self.re[e] = 0.0;
                self.im[e] = 0.0;
            }
            if !live {
                self.ratio[e] = 0.0;
                self.rad[e] = 0.0;
                self.wout[e] = 0.0;
                self.dfw[e] = 0.0;
                continue;
            }
            let kf = k as f64;
            let mut ratio = kf * (1.0 + p.inh * kf * kf).sqrt();
            if p.falsity > 0.0 {
                h ^= h << 13;
                h ^= h >> 17;
                h ^= h << 5;
                ratio *= 1.0 + p.falsity * 0.004 * ((h >> 8) as f64 / 8_388_608.0 - 1.0) * (kf - 1.0).min(4.0);
            }
            let fk = ratio * p.f0 / 1000.0;
            let mut loss = p.d0 + p.d1 * fk + p.d2 * fk * fk;
            if pol {
                ratio *= 1.0 + p.pol_det;
                loss *= p.pol_loss;
            }
            self.ratio[e] = ratio;
            self.rad[e] = (-loss / (8.685_889_6 * self.fs)).exp();
            self.dfw[e] = 1.0 + fk * 0.5;
            // 1/k: bridge force of mode k per unit pluck force.
            self.wout[e] = if pol { p.pol_out / kf } else { 1.0 / kf };
        }
        self.nk = k_top;
        self.n = (NPOL + k_top + 3) & !3;
        self.f0 = p.f0;
        self.retune(p.cents);
        // Normalize so a static force f loads the bridge with f * sin(k pi beta) / k.
        for e in 0..NPOL + k_top {
            let (cr, ci) = (self.c0[e] * self.rad[e], self.s0[e] * self.rad[e]);
            let s = ci / ((1.0 - cr) * (1.0 - cr) + ci * ci).max(1e-30);
            self.wout[e] = if s > 1e-9 { self.wout[e] / s } else { 0.0 };
        }
    }

    fn retune(&mut self, cents: f64) {
        let w0 = TWO_PI * self.f0 * 2f64.powf(cents / 1200.0) / self.fs;
        for e in 0..self.n {
            let w = w0 * self.ratio[e];
            let (s, c) = if w < 3.0 && w > 0.0 { w.sin_cos() } else { (0.0, 0.0) };
            self.c0[e] = c;
            self.s0[e] = s;
        }
        self.cents_applied = cents;
        self.rebuild();
    }

    fn rebuild(&mut self) {
        let d = self.dsig / self.fs;
        for e in 0..self.n {
            let g = self.rad[e] * (1.0 - (d * self.dfw[e]).min(0.6));
            self.cr[e] = self.c0[e] * g;
            self.ci[e] = self.s0[e] * g;
        }
        self.dsig_applied = self.dsig;
    }

    fn pluck(&mut self, p: &Pluck, note: u8, new_pitch: bool, age: u64) {
        if !self.on {
            self.re = [0.0; NRES];
            self.im = [0.0; NRES];
            self.nk = 0;
            self.f = 0.0;
            self.env = 0.0;
            self.dsig = 0.0;
            self.glide = 0.0;
            self.tm = 0.0;
            self.nbend = 0.0;
            self.npress = 0.0;
            self.timbre = 0.5;
            self.buzz_prev = 0.0;
        }
        if new_pitch || !self.on {
            self.string_setup(p);
        } else {
            // Same string, same pitch: wake the partials that had died away.
            let k_top = self.nk.max(1);
            let mut full = 0;
            for e in NPOL..NRES {
                if self.ratio[e] > 0.0 {
                    full = e - NPOL + 1;
                }
            }
            for e in NPOL + k_top..NPOL + full {
                self.re[e] = 0.0;
                self.im[e] = 0.0;
            }
            self.nk = full.max(k_top);
            self.n = (NPOL + self.nk + 3) & !3;
            self.retune(self.cents_applied);
        }
        self.on = true;
        self.note = note;
        self.held = true;
        self.sost = false;
        self.age = age;
        self.u = p.u;
        for e in 0..NPOL + self.nk {
            let (k, pol) = if e < NPOL { (e + 1, true) } else { (e - NPOL + 1, false) };
            let s = (k as f64 * PI * p.beta).sin();
            self.gin[e] = if self.ratio[e] > 0.0 { if pol { s * p.pol_in } else { s } } else { 0.0 };
        }
        self.ph = Ph::Push;
        self.t = 0;
        self.push_len = p.push.max(2);
        self.df = (p.force - self.f) / self.push_len as f64;
        self.rel_r = p.r;
        self.dq = TWO_PI * p.fc / self.fs;
        self.q = (-self.dq).exp();
        self.nz_amp = p.noise * p.force;
        self.contact = p.contact;
        self.rel_sig = p.rel_sig;
        self.tm = p.tm;
        self.glide = p.glide;
        self.glide_k = (-(TICK as f64) / (self.fs * 0.03)).exp();
        self.buzz = p.buzz;
        self.buzz_thr = (p.force * 0.5).max(1e-6);
        self.since = 0;
    }

    fn control_tick(&mut self, c: &TickCtx) {
        let mut tgt = c.mute_sig + (0.5 - self.timbre).max(0.0) * 30.0;
        if !self.held && !c.sustain && !self.sost {
            tgt += self.rel_sig;
        }
        if self.ph == Ph::Push {
            tgt += self.contact;
        }
        self.dsig += (tgt - self.dsig) * 0.105; // ~6 ms
        if (self.dsig - tgt).abs() < 1e-4 {
            self.dsig = tgt;
        }
        let vib = c.vib * (c.vib_depth + 50.0 * self.npress);
        let cents = c.cents + 100.0 * self.nbend + vib + self.glide + self.tm + c.drift * self.u;
        self.glide *= self.glide_k;
        if self.ph != Ph::Push {
            self.tm *= 0.998; // ~0.33 s: follows the string's energy
        }
        if (cents - self.cents_applied).abs() > 0.02 {
            self.retune(cents);
        } else if (self.dsig - self.dsig_applied).abs() > 1e-9 {
            self.rebuild();
        }
        if self.ph == Ph::Idle {
            self.since += TICK;
            if self.since > 1024 {
                while self.nk > 1 {
                    let e = NPOL + self.nk - 1;
                    let m2 = self.re[e] * self.re[e] + self.im[e] * self.im[e];
                    if m2 * self.wout[e] * self.wout[e] > 1e-12 {
                        break;
                    }
                    self.re[e] = 0.0;
                    self.im[e] = 0.0;
                    self.nk -= 1;
                }
                self.n = (NPOL + self.nk + 3) & !3;
                if self.env < 3e-7 && self.since > 4096 {
                    self.on = false;
                    self.held = false;
                }
            }
        }
    }

    #[inline]
    fn process(&mut self, nz: f64) -> f64 {
        match self.ph {
            Ph::Push => {
                self.f += self.df;
                self.t += 1;
                self.nz_env = self.t as f64 / self.push_len as f64;
                if self.t >= self.push_len {
                    self.fs0 = self.f * (1.0 - self.rel_r);
                    self.f = self.fs0;
                    self.tt = 0.0;
                    self.e = 1.0;
                    self.ph = Ph::Rel;
                }
            }
            Ph::Rel => {
                self.tt += self.dq;
                self.e *= self.q;
                self.f = self.fs0 * (1.0 + self.tt) * self.e;
                self.nz_env *= 0.992;
                if self.tt > 40.0 {
                    self.f = 0.0;
                    self.nz_env = 0.0;
                    self.ph = Ph::Idle;
                }
            }
            Ph::Idle => {}
        }
        let f = self.f + nz * self.nz_amp * self.nz_env;
        let n = self.n;
        let (re, im) = (&mut self.re[..n], &mut self.im[..n]);
        let (cr, ci, gin, wout) = (&self.cr[..n], &self.ci[..n], &self.gin[..n], &self.wout[..n]);
        let mut acc = [0.0f64; 4];
        let mut e = 0;
        while e + 4 <= n {
            for j in 0..4 {
                let i = e + j;
                let r = cr[i] * re[i] - ci[i] * im[i] + gin[i] * f;
                let q = ci[i] * re[i] + cr[i] * im[i];
                re[i] = r;
                im[i] = q;
                acc[j] += wout[i] * q;
            }
            e += 4;
        }
        let mut out = (acc[0] + acc[1]) + (acc[2] + acc[3]);
        if self.buzz > 0.0 {
            // The string grazes a disc, lever or fret once its excursion passes the gap.
            let b = (out.abs() - self.buzz_thr).max(0.0);
            out += self.buzz * 3.0 * (b - self.buzz_prev);
            self.buzz_prev = b;
        }
        self.env += (out.abs() - self.env) * 0.002;
        out
    }
}

// ---------------------------------------------------------------------------
// Body: modes with a shape along the bridge and a gain to each microphone
// ---------------------------------------------------------------------------

const MAXM: usize = 24;
const DLEN: usize = 256;

struct Body {
    m: usize,
    b0: [f64; MAXM],
    a1: [f64; MAXM],
    a2: [f64; MAXM],
    x1: [f64; MAXM],
    x2: [f64; MAXM],
    y1: [f64; MAXM],
    y2: [f64; MAXM],
    gl: [f64; MAXM],
    gr: [f64; MAXM],
    bs: [f64; MAXM],
    dl: f64,
    dr: f64,
    line_l: [f64; DLEN],
    line_r: [f64; DLEN],
    pos: usize,
    del_l: f64,
    del_r: f64,
    rattle: f64,
    rattle_prev: f64,
}

impl Body {
    fn new() -> Self {
        Self {
            m: 0,
            b0: [0.0; MAXM],
            a1: [0.0; MAXM],
            a2: [0.0; MAXM],
            x1: [0.0; MAXM],
            x2: [0.0; MAXM],
            y1: [0.0; MAXM],
            y2: [0.0; MAXM],
            gl: [0.0; MAXM],
            gr: [0.0; MAXM],
            bs: [0.0; MAXM],
            dl: 0.0,
            dr: 0.0,
            line_l: [0.0; DLEN],
            line_r: [0.0; DLEN],
            pos: 0,
            del_l: 0.0,
            del_r: 0.0,
            rattle: 0.0,
            rattle_prev: 0.0,
        }
    }

    /// `size` scales mode frequencies, `qs` their Q, `res` their level.
    fn set(&mut self, fit: &Fit, fs: f64, size: f64, qs: f64, res: f64, spread: f64, wear: &Wear) {
        let ls = wear.level(WearDomain::Structure);
        self.m = fit.modes.len().min(MAXM);
        for (i, md) in fit.modes.iter().take(MAXM).enumerate() {
            let (mut f, mut q) = (md[0] * size, md[1] * qs);
            let mut g = res;
            if ls > 0.0 {
                // Open seams and cracks: modes drift, lose Q, some lose their grip on the air.
                f *= 1.0 + 0.07 * ls * wear.part(i as u32, 61);
                q *= 1.0 - 0.6 * ls * (0.5 + 0.5 * wear.part(i as u32, 62).abs());
                g *= 1.0 - 0.5 * wear.fault(i as u32, 63, WearDomain::Structure, 0.5);
            }
            let w = TWO_PI * f.min(0.45 * fs) / fs;
            let al = w.sin() / (2.0 * q.max(0.7));
            self.b0[i] = al / (1.0 + al);
            self.a1[i] = -2.0 * w.cos() / (1.0 + al);
            self.a2[i] = (1.0 - al) / (1.0 + al);
            self.gl[i] = md[2] * g;
            self.gr[i] = md[3] * g;
            self.bs[i] = md[4];
        }
        self.dl = fit.dl;
        self.dr = fit.dr;
        let d = fit.tau * fs + spread;
        self.del_l = (-d).max(0.0).min(DLEN as f64 - 4.0);
        self.del_r = d.max(0.0).min(DLEN as f64 - 4.0);
        self.rattle = ls * ls;
    }

    fn reset(&mut self) {
        self.x1 = [0.0; MAXM];
        self.x2 = [0.0; MAXM];
        self.y1 = [0.0; MAXM];
        self.y2 = [0.0; MAXM];
        self.line_l = [0.0; DLEN];
        self.line_r = [0.0; DLEN];
        self.rattle_prev = 0.0;
    }

    #[inline]
    fn tap(line: &[f64; DLEN], pos: usize, d: f64) -> f64 {
        let i = d as usize;
        let fr = d - i as f64;
        let a = line[(pos + DLEN - i) & (DLEN - 1)];
        if fr == 0.0 {
            return a;
        }
        a + (line[(pos + DLEN - i - 1) & (DLEN - 1)] - a) * fr
    }

    #[inline]
    fn process(&mut self, s0: f64, s1: f64) -> (f64, f64) {
        let (mut l, mut r) = (self.dl * s0, self.dr * s0);
        for i in 0..self.m {
            let x = s0 + self.bs[i] * s1;
            let y = self.b0[i] * (x - self.x2[i]) - self.a1[i] * self.y1[i] - self.a2[i] * self.y2[i];
            self.x2[i] = self.x1[i];
            self.x1[i] = x;
            self.y2[i] = self.y1[i];
            self.y1[i] = y;
            l += self.gl[i] * y;
            r += self.gr[i] * y;
        }
        if self.rattle > 0.0 {
            // A loose brace or cracked top slaps once the plate moves far enough.
            let b = ((l + r).abs() - 0.02).max(0.0);
            let k = self.rattle * 1.5 * (b - self.rattle_prev);
            self.rattle_prev = b;
            l += k;
            r -= 0.6 * k;
        }
        self.pos = (self.pos + 1) & (DLEN - 1);
        self.line_l[self.pos] = l;
        self.line_r[self.pos] = r;
        (Self::tap(&self.line_l, self.pos, self.del_l), Self::tap(&self.line_r, self.pos, self.del_r))
    }
}

// ---------------------------------------------------------------------------
// Sympathetic strings
// ---------------------------------------------------------------------------

const NSYM: usize = 48;

struct Symp {
    n: usize,
    buf: Vec<f64>,
    off: [usize; NSYM],
    len: [usize; NSYM],
    pos: [usize; NSYM],
    d: [f64; NSYM],
    g: [f64; NSYM],
    a: [f64; NSYM],
    lp: [f64; NSYM],
    u: [f64; NSYM],
    /// Natural (unpedalled) pitch and sounding pitch.
    nat: [u8; NSYM],
    midi: [f64; NSYM],
    busy: [bool; NSYM],
}

impl Symp {
    fn new(fs: f64, kind: PluckedKind) -> Self {
        let sp = kind.spec();
        let mut s = Self {
            n: 0,
            buf: Vec::new(),
            off: [0; NSYM],
            len: [0; NSYM],
            pos: [0; NSYM],
            d: [8.0; NSYM],
            g: [0.0; NSYM],
            a: [0.5; NSYM],
            lp: [0.0; NSYM],
            u: [0.0; NSYM],
            nat: [0; NSYM],
            midi: [0.0; NSYM],
            busy: [false; NSYM],
        };
        let mut total = 0;
        let mut add = |s: &mut Self, note: u8, u: f64| {
            if s.n < NSYM {
                let i = s.n;
                let len = (fs / (440.0 * 2f64.powf((note as f64 - 69.0 - 2.5) / 12.0))) as usize + 8;
                s.nat[i] = note;
                s.midi[i] = note as f64;
                s.u[i] = u;
                s.off[i] = total;
                s.len[i] = len;
                total += len;
                s.n += 1;
            }
        };
        if kind.is_harp() {
            for note in sp.lo.max(24)..=sp.hi {
                if [0, 2, 4, 5, 7, 9, 11].contains(&(note % 12)) {
                    add(&mut s, note, 2.0 * (note - sp.lo) as f64 / (sp.hi - sp.lo) as f64 - 1.0);
                }
            }
        } else {
            for (i, &note) in GUITAR_OPEN.iter().enumerate() {
                add(&mut s, note, 2.0 * i as f64 / 5.0 - 1.0);
            }
        }
        s.buf = vec![0.0; total];
        s
    }

    /// Tune string `i` to `hz` with a loss taken from the instrument's string law.
    fn tune(&mut self, i: usize, hz: f64, fs: f64, loss_db_s: f64) {
        let a = 0.75;
        self.a[i] = a;
        self.d[i] = (fs / hz - (1.0 - a) / a).clamp(2.0, self.len[i] as f64 - 3.0);
        self.g[i] = 10f64.powf(-loss_db_s / (20.0 * hz)).min(0.9999);
    }

    fn clear(&mut self, i: usize) {
        self.buf[self.off[i]..self.off[i] + self.len[i]].fill(0.0);
        self.lp[i] = 0.0;
    }

    #[inline]
    fn process(&mut self, x: f64) -> (f64, f64) {
        let (mut s0, mut s1) = (0.0, 0.0);
        for i in 0..self.n {
            if self.busy[i] {
                continue;
            }
            let (off, len, pos) = (self.off[i], self.len[i], self.pos[i]);
            let di = self.d[i] as usize;
            let fr = self.d[i] - di as f64;
            let mut j = pos + len - di;
            if j >= len {
                j -= len;
            }
            let k = if j == 0 { len - 1 } else { j - 1 };
            let y = self.buf[off + j] + (self.buf[off + k] - self.buf[off + j]) * fr;
            self.lp[i] += self.a[i] * (y - self.lp[i]);
            let o = self.g[i] * self.lp[i];
            self.buf[off + pos] = x + o;
            self.pos[i] = if pos + 1 == len { 0 } else { pos + 1 };
            s0 += o;
            s1 += self.u[i] * o;
        }
        (s0, s1)
    }
}

/// Bow-less string noise: a finger sliding along a wound string or lifting off it.
struct Squeak {
    env: f64,
    k: f64,
    y1: f64,
    y2: f64,
    a1: f64,
    a2: f64,
}

impl Squeak {
    fn new() -> Self {
        Self { env: 0.0, k: 0.999, y1: 0.0, y2: 0.0, a1: 0.0, a2: 0.0 }
    }
    fn trigger(&mut self, fs: f64, amp: f64, hz: f64, secs: f64) {
        let w = TWO_PI * hz / fs;
        let r = 1.0 - PI * hz / (6.0 * fs);
        self.a1 = 2.0 * r * w.cos();
        self.a2 = -r * r;
        self.env = self.env.max(amp);
        self.k = (-1.0 / (secs * fs)).exp();
    }
    #[inline]
    fn process(&mut self, nz: f64) -> f64 {
        if self.env < 1e-9 {
            return 0.0;
        }
        let y = nz * self.env * (1.0 - self.k) * 40.0 + self.a1 * self.y1 + self.a2 * self.y2;
        self.y2 = self.y1;
        self.y1 = y;
        self.env *= self.k;
        y - self.y2
    }
}

/// Pedal / lever offset (semitones) of a natural pitch class in key `k` (-7 flats .. +7 sharps).
fn pedal(pc: u8, k: i32) -> i32 {
    const SHARPS: [u8; 7] = [5, 0, 7, 2, 9, 4, 11];
    let i = SHARPS.iter().position(|&p| p == pc).unwrap_or(0) as i32;
    if k > i {
        1
    } else if -k > 6 - i {
        -1
    } else {
        0
    }
}

pub struct PluckedSynth {
    fs: f64,
    kind: PluckedKind,
    pub params: PluckedParams,
    cv: [f64; NC],
    cs: [f64; NC],
    voices: Vec<Voice>,
    age: u64,
    body: Body,
    body_key: [f64; 5],
    symp: Symp,
    squeak: Squeak,
    amb: StageAmbience,
    amb_key: [f64; 4],
    dc_l: DcBlocker,
    dc_r: DcBlocker,
    rng: Rng,
    wear: Wear,
    bend: f64,
    bend_cur: f64,
    bend_range: f64,
    micro: [f64; 12],
    pressure: f64,
    lfo: f64,
    drift: f64,
    tick_left: usize,
    sost_down: bool,
    last_fret: [f64; 6],
}

impl PluckedSynth {
    pub fn new(fs: f64, kind: PluckedKind, seed: u64) -> Self {
        let nv = if kind.is_harp() { 48 } else { 6 };
        let cv = defaults(kind);
        let mut s = Self {
            fs,
            kind,
            params: PluckedParams::for_kind(kind),
            cv,
            cs: cv,
            voices: (0..nv).map(|_| Voice::new(fs)).collect(),
            age: 0,
            body: Body::new(),
            body_key: [f64::NAN; 5],
            symp: Symp::new(fs, kind),
            squeak: Squeak::new(),
            amb: StageAmbience::new(fs),
            amb_key: [f64::NAN; 4],
            dc_l: DcBlocker::new(fs, 12.0),
            dc_r: DcBlocker::new(fs, 12.0),
            rng: Rng::new(seed),
            wear: Wear::default(),
            bend: 0.0,
            bend_cur: 0.0,
            bend_range: 2.0,
            micro: [0.0; 12],
            pressure: 0.0,
            lfo: 0.0,
            drift: 0.0,
            tick_left: 0,
            sost_down: false,
            last_fret: [0.0; 6],
        };
        s.configure_body();
        s.tune_symp();
        s
    }

    pub fn set_kind(&mut self, kind: PluckedKind) {
        let seed = self.rng.next_u64();
        let wear = self.wear;
        let a4 = self.params.tuning_hz;
        *self = Self::new(self.fs, kind, seed);
        self.params.tuning_hz = a4;
        PmsInstrument::set_wear(self, wear);
    }

    pub fn params_mut(&mut self) -> &mut PluckedParams {
        &mut self.params
    }

    fn table(&self) -> (&'static [C], &'static [ControlSpec]) {
        if self.kind.is_harp() { (HARP_WHICH, CONTROLS) } else { (GUITAR_WHICH, GUITAR_CONTROLS) }
    }

    fn configure_body(&mut self) {
        let c = &self.cs;
        let key = [c[C::BodySize as usize], c[C::BodyDamp as usize], c[C::BodyRes as usize] * self.params.body_resonance, c[C::Spread as usize], self.wear.amount];
        if key == self.body_key {
            return;
        }
        self.body_key = key;
        let size = 2f64.powf((0.5 - key[0]) * 0.8);
        let qs = 2f64.powf((0.5 - key[1]) * 2.5);
        let res = (2.0 * key[2]).powf(1.6);
        let spread = (key[3] - 0.5) * 1.2e-3 * self.fs;
        self.body.set(self.kind.spec().fit, self.fs, size, qs, res, spread, &self.wear);
    }

    fn pitch_hz(&self, midi: f64, part: u32) -> f64 {
        let fit = self.kind.spec().fit;
        let mut cents = lerp_pairs(fit.stretch, midi, false) + self.micro[(midi.round() as i64).rem_euclid(12) as usize];
        let lt = self.wear.level(WearDomain::Tuning);
        if lt > 0.0 {
            // Slipped pins and pegs: every string sits a little off, some badly.
            cents += lt * (14.0 * self.wear.part_gauss(part, 41) + 45.0 * self.wear.fault(part, 42, WearDomain::Tuning, 0.12) * self.wear.part(part, 43).signum());
        }
        self.params.tuning_hz * 2f64.powf((midi - 69.0) / 12.0 + cents / 1200.0)
    }

    fn pedal_key(&self) -> i32 {
        (self.cv[C::PedalKey as usize] * 14.0).round() as i32 - 7
    }

    fn tune_symp(&mut self) {
        let fit = self.kind.spec().fit;
        let key = if self.kind.is_harp() { self.pedal_key() } else { 0 };
        for i in 0..self.symp.n {
            let nat = self.symp.nat[i];
            let midi = nat as f64 + if self.kind.is_harp() { pedal(nat % 12, key) as f64 } else { 0.0 };
            let hz = self.pitch_hz(midi, midi as u32);
            let loss = lerp(fit.an, fit.d0, midi) + lerp(fit.an, fit.d1, midi) * hz / 1000.0;
            self.symp.midi[i] = midi;
            self.symp.tune(i, hz, self.fs, loss);
        }
        self.refresh_busy();
    }

    /// A string that is being played is not also a sympathetic string.
    fn refresh_busy(&mut self) {
        for i in 0..self.symp.n {
            let busy = if self.kind.is_harp() {
                self.voices.iter().any(|v| v.on && (v.note as f64 - self.symp.midi[i]).abs() < 0.5)
            } else {
                self.voices[i].on
            };
            if busy && !self.symp.busy[i] {
                self.symp.clear(i);
            }
            self.symp.busy[i] = busy;
        }
    }

    fn choose_string(&self, note: u8) -> usize {
        let pos = self.cv[C::Position as usize] * 12.0;
        let mut best = (f64::INFINITY, 0);
        for (s, &open) in GUITAR_OPEN.iter().enumerate() {
            let fret = note as f64 - open as f64;
            let v = &self.voices[s];
            let mut cost = (fret - pos).abs();
            if fret < 0.0 {
                cost += 40.0 - fret;
            } else if fret > 19.0 {
                cost += 20.0 + fret;
            }
            if v.on && v.note == note {
                cost -= 30.0;
            } else if v.on && v.held {
                cost += 6.0;
            }
            if cost < best.0 {
                best = (cost, s);
            }
        }
        best.1
    }

    /// Resolve tables, controls and wear into one pluck.
    fn pluck_cfg(&self, note: u8, vel: f64, string: usize, fret: f64) -> Pluck {
        let sp = self.kind.spec();
        let fit = sp.fit;
        let (cv, w, pr) = (&self.cv, &self.wear, &self.params);
        let c = |x: C| cv[x as usize];
        let m = note as f64;
        let part = note as u32;
        // Harmonic: the finger rests on node 1/n of a string n times longer.
        let hq = c(C::Harmonic);
        let harm = if hq < 0.125 { 1.0 } else { (2.0 + ((hq - 0.125) * 4.57).floor()).min(5.0) };
        let hm = m - 12.0 * harm.log2();
        let f0 = self.pitch_hz(m, part);
        let mut beta = if self.kind.is_guitar() {
            lerp(fit.an, fit.beta, GUITAR_OPEN[string] as f64) * 2f64.powf(fret.clamp(0.0, 24.0) / 12.0)
        } else {
            lerp(fit.an, fit.beta, hm)
        };
        beta *= 2f64.powf((c(C::PluckPos) - 0.5) * 2.4);
        if pr.pluck_position > 0.0 {
            beta = pr.pluck_position;
        }
        let beta = (beta.min(0.5) * harm).clamp(0.02, 0.98);
        let u = if self.kind.is_guitar() { 2.0 * string as f64 / 5.0 - 1.0 } else { (2.0 * (m - sp.lo as f64) / (sp.hi - sp.lo) as f64 - 1.0).clamp(-1.1, 1.1) };
        let (soft, stroke, age) = (c(C::Soft), c(C::Stroke), c(C::Age));
        let (le, ll, ln) = (w.level(WearDomain::Exciter), w.level(WearDomain::Loss), w.level(WearDomain::Noise));
        let mut fc = lerp(fit.an, fit.fc, hm)
            * vel.powf(fit.kap)
            * 2f64.powf((c(C::Hardness) - 0.5) * 3.0 + (c(C::Bright) - 0.5) + (0.5 - pr.finger_softness) * 2.0)
            * (1.0 - 0.3 * soft)
            * (1.0 - 0.15 * stroke);
        let mut r_db = lerp(fit.an, fit.r, hm) + fit.rv * (vel - 0.7) + (c(C::Hardness) - 0.5) * 16.0 + (c(C::Nail) - 0.5) * 30.0 - 6.0 * soft - 10.0 * age;
        let mut f_db = lerp(fit.an, fit.l0, hm) + fit.gam * 20.0 * (vel / 0.7).log10() + sp.soft_db * soft + sp.gain_db + 1.5 * stroke - 4.0 * (harm - 1.0).min(1.0);
        let dec = 2f64.powf((0.5 - c(C::Decay)) * 3.0);
        let br = 2f64.powf((0.5 - c(C::Bright)) * 3.0) * (1.0 + 5.0 * age);
        let mut d0 = lerp(fit.an, fit.d0, hm) * dec * (1.0 + 0.6 * age);
        let mut d1 = lerp(fit.an, fit.d1, hm) * dec * br;
        let mut d2 = fit.d2 * dec * br;
        let mut falsity = 0.6 * age * age;
        let mut noise = 0.004 * (c(C::Noise) / 0.2).powi(2) * pr.mechanical_noise;
        let mut buzz = c(C::Buzz).powi(2);
        if self.kind.is_harp() {
            // Open (flat) strings ring a little longer than strings stopped by one or two discs.
            let key = self.pedal_key();
            let alt = (0..12u8)
                .filter(|pc| [0, 2, 4, 5, 7, 9, 11].contains(pc))
                .find(|&pc| (pc as i32 + pedal(pc, key)).rem_euclid(12) == (note % 12) as i32)
                .map_or(if [1, 3, 6, 8, 10].contains(&(note % 12)) { 1 } else { 0 }, |pc| pedal(pc, key));
            d0 *= 1.0 + 0.12 * alt as f64;
            d1 *= 1.0 + 0.12 * alt as f64;
        }
        if le > 0.0 {
            // Worn nails, hard calluses: duller, less even release.
            fc *= 1.0 - 0.45 * le * (0.7 + 0.3 * w.part(part, 11));
            r_db -= 8.0 * le;
            f_db += 3.0 * le * w.part(part, 13);
        }
        if ll > 0.0 {
            // Dead strings lose their top; a few go false.
            let k = 1.0 + ll * (2.0 + 2.0 * w.part(part, 21).abs());
            d0 *= 1.0 + 0.8 * ll;
            d1 *= k;
            d2 *= k;
            falsity += 0.3 * ll + 1.5 * w.fault(part, 22, WearDomain::Loss, 0.3);
        }
        if ln > 0.0 {
            buzz += ln * (0.2 + 1.2 * w.fault(part, 31, WearDomain::Noise, 0.5));
            noise *= 1.0 + 6.0 * ln;
        }
        let inh = lerp_pairs(fit.inh, hm, true) * harm * harm;
        let push_ms = sp.push_ms.max(1500.0 / f0) * 2f64.powf((c(C::Attack) - 0.5) * 4.0);
        let rel = c(C::Release);
        Pluck {
            f0,
            cents: 100.0 * self.bend_cur,
            inh,
            beta,
            fc: fc.clamp(20.0, 0.4 * self.fs),
            r: db(r_db).min(1.0),
            force: db(f_db),
            push: (push_ms * 0.001 * self.fs) as usize,
            d0,
            d1,
            d2,
            pol_in: 2f64.powf((c(C::Angle) - 0.5) * 5.0) * (1.0 - 0.6 * stroke),
            pol_out: sp.pol_amp,
            pol_loss: sp.pol_loss,
            pol_det: sp.pol_det,
            u,
            noise,
            tm: (sp.tm_cents * vel * vel * 65.4 / f0).min(15.0),
            contact: 60.0,
            rel_sig: if rel >= 0.98 { 0.0 } else { 6.91 / (0.03 * 2f64.powf(8.0 * rel)) },
            buzz,
            falsity,
            glide: 0.0,
            seed: part,
        }
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.02, 1.0);
        self.age = self.age.wrapping_add(1);
        let age = self.age;
        if self.kind.is_harp() {
            let cfg = self.pluck_cfg(note, vel, 0, 0.0);
            let i = self.voices.iter().position(|v| v.on && v.note == note).or_else(|| self.voices.iter().position(|v| !v.on)).unwrap_or_else(|| {
                // Steal the quietest string.
                let mut b = (f64::INFINITY, 0);
                for (i, v) in self.voices.iter().enumerate() {
                    if v.env < b.0 {
                        b = (v.env, i);
                    }
                }
                self.voices[b.1].kill();
                b.1
            });
            let same = self.voices[i].on;
            self.voices[i].pluck(&cfg, note, !same, age);
        } else {
            let s = self.choose_string(note);
            let fret = note as f64 - GUITAR_OPEN[s] as f64;
            let mut cfg = self.pluck_cfg(note, vel, s, fret);
            let lg = self.cv[C::Legato as usize];
            let sq = self.cv[C::Squeak as usize];
            let v = &self.voices[s];
            let shift = (fret - self.last_fret[s]).abs();
            let same = v.on && v.note == note;
            if v.on && v.held && !same && lg >= 0.25 && v.env > 1e-5 {
                // Slur on one string: the left hand changes the length, the right hand rests.
                cfg.glide = 100.0 * (v.note as f64 - note as f64) + v.glide;
                cfg.cents += cfg.glide;
                cfg.contact = 0.0;
                cfg.tm = 0.0;
                if lg >= 0.75 {
                    cfg.force *= 0.03;
                    cfg.push = (0.02 * self.fs) as usize;
                    self.squeak.trigger(self.fs, 0.02 * sq * shift.min(7.0), 2600.0, 0.07);
                } else {
                    cfg.force *= if note > v.note { 0.3 } else { 0.22 };
                    cfg.push = (0.003 * self.fs) as usize;
                    cfg.fc *= 0.6;
                }
                let slide = lg >= 0.75;
                let v = &mut self.voices[s];
                v.pluck(&cfg, note, true, age);
                v.glide_k = (-(TICK as f64) / (self.fs * if slide { 0.045 } else { 0.004 })).exp();
            } else {
                if v.on && !same && shift > 0.5 && s < 3 {
                    self.squeak.trigger(self.fs, 0.012 * sq * shift.min(7.0), 3100.0, 0.05);
                }
                self.voices[s].pluck(&cfg, note, !same, age);
            }
            self.voices[s].string = s;
            self.voices[s].fret = fret;
            self.last_fret[s] = fret;
        }
        self.refresh_busy();
    }

    pub fn note_off(&mut self, note: u8) {
        self.release(note, 0.5);
    }

    fn release(&mut self, note: u8, vel: f64) {
        let ring = self.cv[C::Sustain as usize] >= 0.5 || self.cv[C::Release as usize] >= 0.98;
        let mut any = false;
        for v in &mut self.voices {
            if v.on && v.note == note && v.held {
                v.held = false;
                // A quick release lands the finger harder: shorter damping.
                v.rel_sig *= 2f64.powf((vel - 0.5) * 1.5);
                any = any || !v.sost;
            }
        }
        if any && !ring && self.kind.is_guitar() {
            let sq = self.cv[C::Squeak as usize];
            self.squeak.trigger(self.fs, 0.004 * sq, 1900.0, 0.012);
        }
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let x = value as f64 / 127.0;
        let (which, specs) = self.table();
        if let Some(i) = specs.iter().position(|c| c.cc == Some(cc)) {
            self.apply(which[i], x);
            return;
        }
        match cc {
            64 => self.cv[C::Sustain as usize] = x,
            66 => {
                self.sost_down = value >= 64;
                for v in &mut self.voices {
                    v.sost = self.sost_down && v.on && v.held;
                }
            }
            120 | 123 => self.panic(),
            _ => {}
        }
    }

    fn apply(&mut self, which: C, x: f64) {
        let x = x.clamp(0.0, 1.0);
        let old = self.cv[which as usize];
        self.cv[which as usize] = x;
        if which == C::PedalKey && (old * 14.0).round() != (x * 14.0).round() {
            self.tune_symp();
        }
    }

    pub fn panic(&mut self) {
        for v in &mut self.voices {
            v.kill();
        }
        self.body.reset();
        for i in 0..self.symp.n {
            self.symp.clear(i);
            self.symp.busy[i] = false;
        }
        self.squeak.env = 0.0;
        self.cv[C::Sustain as usize] = 0.0;
        self.sost_down = false;
    }

    fn tick(&mut self) {
        for c in [C::BodyRes, C::BodySize, C::BodyDamp, C::Spread, C::Volume, C::Room, C::Mute, C::Vibrato, C::Symp] {
            let i = c as usize;
            let d = self.cv[i] - self.cs[i];
            self.cs[i] = if d.abs() < 1e-4 { self.cv[i] } else { self.cs[i] + 0.12 * d };
        }
        self.configure_body();
        let p = &self.params;
        let key = [self.cs[C::Room as usize].max(p.reverb_amount / 0.8), p.room_size, p.reverb_damping, p.mic_spread];
        if key != self.amb_key {
            self.amb_key = key;
            self.amb.amount = 0.8 * key[0];
            self.amb.room_size = key[1];
            self.amb.damping = key[2];
            self.amb.mic_spread = key[3];
            self.amb.update();
        }
        self.bend_cur += (self.bend - self.bend_cur) * 0.35;
        if (self.bend - self.bend_cur).abs() < 1e-5 {
            self.bend_cur = self.bend;
        }
        let dt = TICK as f64 / self.fs;
        self.lfo = (self.lfo + TWO_PI * 5.6 * dt) % TWO_PI;
        let lt = self.wear.level(WearDomain::Tuning);
        if lt > 0.0 {
            self.drift = (self.drift + TWO_PI * 0.11 * dt) % TWO_PI;
        }
        let mute = self.cs[C::Mute as usize];
        let ctx = TickCtx {
            sustain: self.cv[C::Sustain as usize] >= 0.5,
            mute_sig: mute * mute * 70.0,
            cents: 100.0 * self.bend_cur,
            vib: self.lfo.sin(),
            vib_depth: 50.0 * (self.cs[C::Vibrato as usize] + self.pressure).min(1.5),
            drift: 6.0 * lt * self.drift.sin(),
        };
        let mut ended = false;
        for v in &mut self.voices {
            if v.on {
                v.control_tick(&ctx);
                ended |= !v.on;
            }
        }
        if ended {
            self.refresh_busy();
        }
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let len = out_l.len().min(out_r.len());
        let sp = self.kind.spec();
        let mut i = 0;
        while i < len {
            if self.tick_left == 0 {
                self.tick();
                self.tick_left = TICK;
            }
            let n = self.tick_left.min(len - i);
            let vol = (self.cs[C::Volume as usize] / 0.8).powi(2) * self.params.volume;
            let w_sym = sp.symp * 1e-3 * (2.0 * self.cs[C::Symp as usize]).powi(2) * self.params.sympathetic;
            for j in i..i + n {
                let nz = self.rng.next_bipolar();
                let (mut s0, mut s1) = (self.squeak.process(nz), 0.0);
                for v in &mut self.voices {
                    if v.on {
                        let f = v.process(nz);
                        s0 += f;
                        s1 += v.u * f;
                    }
                }
                if w_sym > 0.0 {
                    let (y0, y1) = self.symp.process(s0 * w_sym);
                    s0 += y0;
                    s1 += y1;
                }
                let (l, r) = self.body.process(s0, s1);
                let (l, r) = self.amb.process_stereo(l, r);
                out_l[j] = soft_limit((self.dc_l.process(l) * vol) as f32);
                out_r[j] = soft_limit((self.dc_r.process(r) * vol) as f32);
            }
            self.tick_left -= n;
            i += n;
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

impl PmsInstrument for PluckedSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        PluckedSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        PluckedSynth::note_off(self, note);
    }
    fn note_off_velocity(&mut self, note: u8, velocity: u8) {
        self.release(note, velocity as f64 / 127.0);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        PluckedSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        self.bend = (value_14bit.min(16383) as f64 - 8192.0) / 8192.0 * self.bend_range;
    }
    fn set_bend_range(&mut self, semitones: f64) {
        let x = if self.bend_range > 0.0 { self.bend / self.bend_range } else { 0.0 };
        self.bend_range = semitones.clamp(0.0, 48.0);
        self.bend = x * self.bend_range;
    }
    fn channel_pressure(&mut self, v: f64) {
        self.pressure = v.clamp(0.0, 1.0);
    }
    fn poly_pressure(&mut self, note: u8, v: f64) {
        for vc in self.voices.iter_mut().filter(|vc| vc.on && vc.note == note) {
            vc.npress = v.clamp(0.0, 1.0);
        }
    }
    fn note_bend(&mut self, note: u8, semitones: f64) {
        for vc in self.voices.iter_mut().filter(|vc| vc.on && vc.note == note) {
            vc.nbend = semitones.clamp(-48.0, 48.0);
        }
    }
    fn note_timbre(&mut self, note: u8, v: f64) {
        for vc in self.voices.iter_mut().filter(|vc| vc.on && vc.note == note) {
            vc.timbre = v.clamp(0.0, 1.0);
        }
    }
    fn controls(&self) -> &'static [ControlSpec] {
        self.table().1
    }
    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        let (which, specs) = self.table();
        match specs.iter().position(|c| c.id == id) {
            Some(i) => {
                self.apply(which[i], norm);
                true
            }
            None => false,
        }
    }
    fn get_control(&self, id: &str) -> Option<f64> {
        let (which, specs) = self.table();
        specs.iter().position(|c| c.id == id).map(|i| self.cv[which[i] as usize])
    }
    fn set_wear(&mut self, wear: Wear) {
        self.wear = wear;
        self.body_key[4] = f64::NAN;
        self.configure_body();
        self.tune_symp();
    }
    fn wear(&self) -> Wear {
        self.wear
    }
    fn set_tuning_hz(&mut self, a4: f64) {
        self.params.tuning_hz = a4.clamp(300.0, 600.0);
        self.tune_symp();
    }
    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        self.micro = cents;
        self.tune_symp();
    }
    fn panic(&mut self) {
        PluckedSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.render_stereo(out_l, out_r);
    }
}
