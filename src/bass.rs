//! Clean-room physical modeling Electric & Upright Bass synthesizer (`src/bass.rs`).
//!
//! Architecture:
//!   - 5-string per-string monophonic voice bank (B0, E1, A1, D2, G2) running at 2x
//!     oversampling (96 kHz internal waveguide, decimated cleanly to 48 kHz).
//!   - Two coupled string polarizations (Vertical fretboard-normal + Horizontal
//!     fretboard-parallel) with passive 2x2 bridge rotation for authentic two-stage
//!     slap/attack decay and long, gently beating horizontal sustain.
//!   - 4-stage cascaded Allpass1 inharmonicity dispersion (roundwound, flatwound,
//!     upright steel, upright gut).
//!   - Pluck-position comb filter + exciters for Finger, Pick, Slap Thumb, Pop,
//!     Palm-Mute, Natural Harmonics (m=2..5), and Ghost/Dead Notes.
//!   - Strictly passive unilateral fret-collision nonlinearity (y_V < -d_fret) for
//!     authentic electric slap/pop metallic clank and fretless "mwah".
//!   - Fretted stepped slides (with fret-crossing clicks), smooth fretless slides,
//!     hammer-on / pull-off legato, pitch bend, and vibrato.
//!   - Faraday dual-pickup spatial comb filter with fret-scaled geometry (P-Bass
//!     staggered split-coil, '70s J-Bass dual single-coil, Violin Bass hollow-body
//!     staple humbuckers, MusicMan humbucker, Fretless) + coil RLC resonance +
//!     passive tone RC + asymmetric tube preamp + 1x15 / 4x10 / Clean DI cabinets,
//!     OR resonant Helmholtz A0 / T1 / wood-body modal radiator + direct acoustic
//!     mic transient path for Studio Upright Bass.

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::dsp::{
    midi_to_hz, Allpass1, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, Rng,
    TWO_PI,
};
use crate::reverb::StageAmbience;
use crate::wear::Wear;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BassKind {
    PBass,
    JBass,
    MusicMan,
    Fretless,
    Upright,
    ViolinBass,
    Imperial6,
}

impl BassKind {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "jbass" | "j-bass" | "jazz" | "jazz_bass" => Self::JBass,
            "mm" | "musicman" | "stingray" => Self::MusicMan,
            "fretless" => Self::Fretless,
            "upright" | "standup" | "walking" | "double_bass" => Self::Upright,
            "violin" | "violinbass" | "violin_bass" | "hofner" | "hollow" | "hollowbody" => {
                Self::ViolinBass
            }
            "imperial" | "imperial6" | "imperial_6" | "6str" | "6string" | "fodera" => {
                Self::Imperial6
            }
            _ => Self::PBass,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::PBass => "pbass",
            Self::JBass => "jbass",
            Self::MusicMan => "musicman",
            Self::Fretless => "fretless",
            Self::Upright => "upright",
            Self::ViolinBass => "violinbass",
            Self::Imperial6 => "imperial6",
        }
    }

    pub fn default_string_type(self) -> StringType {
        match self {
            Self::PBass | Self::ViolinBass => StringType::Flatwound,
            Self::JBass | Self::MusicMan | Self::Imperial6 => StringType::Roundwound,
            Self::Fretless => StringType::Flatwound,
            Self::Upright => StringType::UprightSteel,
        }
    }

    pub fn default_cab(self) -> CabType {
        match self {
            Self::PBass | Self::ViolinBass => CabType::Cab1x15,
            Self::JBass | Self::MusicMan | Self::Imperial6 => CabType::Cab4x10,
            Self::Fretless => CabType::Cab1x15,
            Self::Upright => CabType::AcousticMic,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum BassArticulation {
    Finger,
    Pick,
    Slap,
    Pop,
    PalmMute,
    Harmonic,
    GhostNote,
}

impl BassArticulation {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "pick" => Self::Pick,
            "slap" | "thumb" => Self::Slap,
            "pop" => Self::Pop,
            "mute" | "palm" | "palmmute" | "palm_mute" => Self::PalmMute,
            "harm" | "harmonic" | "harmonics" => Self::Harmonic,
            "ghost" | "dead" | "deadnote" => Self::GhostNote,
            _ => Self::Finger,
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum StringType {
    Roundwound,
    Flatwound,
    UprightSteel,
    UprightGut,
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum CabType {
    CleanDi,
    Cab1x15,
    Cab4x10,
    AcousticMic,
}

#[derive(Clone, Copy, Debug)]
pub struct BassParams {
    pub kind: BassKind,
    pub string_type: StringType,
    pub articulation: BassArticulation,
    pub cab: CabType,
    /// Normalized pluck position from bridge [0.06..0.45]
    pub pluck_pos: f64,
    /// Dual-pickup blend: 0.0 = neck, 0.5 = both, 1.0 = bridge
    pub pickup_blend: f64,
    /// Passive tone knob [0.0..1.0]
    pub tone: f64,
    /// Palm-mute amount [0.0..1.0]
    pub palm_mute: f64,
    /// Normalized fret/fingerboard action height (lower = more buzz/clank)
    pub fret_action: f64,
    /// Tube preamp drive [0.0..1.0]
    pub tube_drive: f64,
    /// Clean DI blend [0.0..1.0] (0 = full cab, 1 = pure DI)
    pub di_blend: f64,
    /// Vibrato rate (Hz)
    pub vibrato_rate: f64,
    /// Vibrato depth (semitones)
    pub vibrato_depth: f64,
    /// Legato slide duration (ms)
    pub slide_time_ms: f64,
    /// Natural harmonic nodal divisor (2=octave, 3=12th, 4=2oct, 5=2oct+M3)
    pub harmonic_node: u8,
    /// Concert A reference (Hz)
    pub tuning_hz: f64,
    /// Stage ambience mix [0.0..1.0]
    pub ambience: f64,
    /// Output volume
    pub volume: f64,
}

impl BassParams {
    pub fn for_kind(kind: BassKind) -> Self {
        let (pluck_pos, pickup_blend, tone, fret_action, tube_drive, ambience) = match kind {
            BassKind::PBass => (0.240, 0.0, 0.365, 0.0028, 0.14, 0.14),
            BassKind::JBass => (0.267, 0.50, 0.408, 0.0024, 0.14, 0.14),
            BassKind::MusicMan => (0.24, 1.0, 0.80, 0.0022, 0.15, 0.14),
            BassKind::Fretless => (0.24, 1.0, 0.62, 0.0024, 0.08, 0.18),
            BassKind::Upright => (0.24, 0.0, 0.75, 0.0026, 0.0, 0.30),
            BassKind::ViolinBass => (0.242, 0.0, 0.08, 0.0028, 0.10, 0.16),
            BassKind::Imperial6 => (0.200, 0.48, 0.72, 0.0022, 0.08, 0.14),
        };
        let di_blend = match kind {
            BassKind::Fretless | BassKind::PBass | BassKind::ViolinBass => 0.0,
            BassKind::MusicMan | BassKind::JBass => 0.04,
            BassKind::Imperial6 => 0.12,
            BassKind::Upright => 0.0,
        };
        Self {
            kind,
            string_type: kind.default_string_type(),
            articulation: BassArticulation::Finger,
            cab: kind.default_cab(),
            pluck_pos,
            pickup_blend,
            tone,
            palm_mute: 0.0,
            fret_action,
            tube_drive,
            di_blend,
            vibrato_rate: 5.2,
            vibrato_depth: 0.0,
            slide_time_ms: 65.0,
            harmonic_node: 2,
            tuning_hz: 440.0,
            ambience,
            volume: 1.0,
        }
    }
}

/// 8-mode resonant upright double-bass wood body (Hz, Q, gain):
///   A0 Helmholtz cavity (~77.9 Hz), T1 top plate (~109.8 Hz),
///   B1 upper body (~216.0 Hz), B2 mid wood (~290.0 Hz) + upper modal tail.
const UPRIGHT_MODES: [(f64, f64, f64); 8] = [
    (77.9, 7.85, 3.95),
    (109.8, 12.02, 1.104),
    (216.0, 7.85, 1.40),
    (290.0, 2.00, 0.65),
    (430.0, 6.00, 0.24),
    (580.0, 5.50, 0.14),
    (760.0, 5.00, 0.08),
    (1080.0, 4.50, 0.04),
];

/// Open string MIDI notes for 5-string (B0..G2) and 6-string Imperial6 (B0..C3).
const OPEN_STRINGS: [u8; 6] = [23, 28, 33, 38, 43, 48];

/// Solve for dispersion allpass coefficient `a_d = -alpha` matching string stiffness `B`.
fn solve_dispersion_coeff(b_stiff: f64, d_tot: f64) -> f64 {
    let m = 4.0;
    let scale = (2.0 * m / (3.0 * d_tot.max(20.0))) * (TWO_PI / d_tot.max(20.0)).powi(2);
    if scale <= 1e-12 || b_stiff <= 0.0 {
        return -0.02;
    }
    let target = b_stiff / scale;
    let mut alpha = 0.15_f64;
    for _ in 0..4 {
        let om = (1.0 - alpha).max(0.15);
        let f = alpha * (1.0 + alpha) / (om * om * om) - target;
        let df = ((1.0 + 2.0 * alpha) * om + 3.0 * alpha * (1.0 + alpha)) / (om * om * om * om);
        alpha = (alpha - f / df.max(1e-6)).clamp(0.02, 0.58);
    }
    -alpha
}

pub struct BassVoice {
    fs_os: f64,
    open_midi: u8,
    string_idx: usize,

    // Bidirectional 2-polarization waveguide (96 kHz)
    vr_v: DelayLine,
    vl_v: DelayLine,
    vr_h: DelayLine,
    vl_h: DelayLine,
    disp_v: [Allpass1; 4],
    disp_h: [Allpass1; 4],
    damp_v: OnePole,
    damp_h: OnePole,

    // Exciter + pluck comb (96 kHz)
    exc_comb: DelayLine,
    exc_lp: OnePole,
    exc_samples_left: usize,
    exc_total_samples: usize,
    exc_amp: f64,
    exc_angle: f64,
    exc_is_pop: bool,
    exc_is_pick: bool,
    exc_is_dead: bool,
    exc_is_harmonic: bool,
    exc_beta: f64,

    // Unilateral fret collision state (96 kHz)
    y_fret: f64,
    fret_lp: OnePole,
    fret_clank_bp: Biquad,

    // Transient noise layer (skin/pick/thumb/fret-step)
    noise: PinkNoise,
    transient_bp: Biquad,
    transient_env: f64,
    transient_decay: f64,

    // Pitch, legato, slide, vibrato, release muting
    active: bool,
    active_note: Option<u8>,
    note_held: bool,
    midi_cur: f64,
    midi_target: f64,
    slide_coeff: f64,
    last_fret: i32,
    vib_phase: f64,
    rel_mute: f64,
    age_samples: usize,
    energy: f64,
    pol_detune: f64,

    // Pickup aperture & 2x decimation
    ap_lp: OnePole,
    decim_pu: Decimator2x,
    decim_bridge: Decimator2x,
    decim_mic_tr: Decimator2x,
}

impl BassVoice {
    pub fn new(fs_out: f64, string_idx: usize, open_midi: u8, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let mut rng = Rng::new(seed);
        let pol_detune = 0.00035 + rng.next_unipolar() * 0.00045; // 0.6..1.4 cents

        let mut damp_v = OnePole::new();
        damp_v.set_cutoff(fs_os, 6500.0);
        let mut damp_h = OnePole::new();
        damp_h.set_cutoff(fs_os, 7500.0);
        let mut exc_lp = OnePole::new();
        exc_lp.set_cutoff(fs_os, 3000.0);
        let mut fret_lp = OnePole::new();
        fret_lp.set_cutoff(fs_os, 14_000.0);
        let mut ap_lp = OnePole::new();
        ap_lp.set_cutoff(fs_os, 10_000.0);

        Self {
            fs_os,
            open_midi,
            string_idx,
            vr_v: DelayLine::new(2400),
            vl_v: DelayLine::new(2400),
            vr_h: DelayLine::new(2400),
            vl_h: DelayLine::new(2400),
            disp_v: [Allpass1::new(-0.08); 4],
            disp_h: [Allpass1::new(-0.08); 4],
            damp_v,
            damp_h,
            exc_comb: DelayLine::new(2048),
            exc_lp,
            exc_samples_left: 0,
            exc_total_samples: 1,
            exc_amp: 0.0,
            exc_angle: 0.6,
            exc_is_pop: false,
            exc_is_pick: false,
            exc_is_dead: false,
            exc_is_harmonic: false,
            exc_beta: 0.20,
            y_fret: 0.0,
            fret_lp,
            fret_clank_bp: Biquad::bandpass_peak(fs_os, 4200.0, 2.2),
            noise: PinkNoise::new(seed ^ 0x517C_C1B7_2722_0A95),
            transient_bp: Biquad::bandpass_peak(fs_os, 1400.0, 1.6),
            transient_env: 0.0,
            transient_decay: 0.992,
            active: false,
            active_note: None,
            note_held: false,
            midi_cur: open_midi as f64,
            midi_target: open_midi as f64,
            slide_coeff: 0.002,
            last_fret: 0,
            vib_phase: rng.next_unipolar() * TWO_PI,
            rel_mute: 0.0,
            age_samples: 0,
            energy: 0.0,
            pol_detune,
            ap_lp,
            decim_pu: Decimator2x::new(fs_os),
            decim_bridge: Decimator2x::new(fs_os),
            decim_mic_tr: Decimator2x::new(fs_os),
        }
    }

    pub fn is_active(&self) -> bool {
        self.active
    }

    pub fn is_held(&self) -> bool {
        self.note_held
    }

    pub fn active_note(&self) -> Option<u8> {
        self.active_note
    }

    pub fn open_midi(&self) -> u8 {
        self.open_midi
    }

    fn string_physics(&self, p: &BassParams) -> (f64, f64, f64) {
        // Returns (B_stiff, T60_h_sec, base_loop_fc_hz)
        let s_frac = self.string_idx as f64 / 4.0; // 0 = B0 (thickest), 1 = G2 (thinnest)
        match p.kind {
            BassKind::Upright => (
                8.0e-5 * (1.0 - 0.65 * s_frac),
                13.84,
                4429.0 - 500.0 * s_frac,
            ),
            BassKind::ViolinBass => (
                3.8e-5 * (1.0 - 0.60 * s_frac),
                29.16 - 7.20 * s_frac,
                1816.0 - 500.0 * s_frac,
            ),
            BassKind::PBass => (
                4.2e-5 * (1.0 - 0.60 * s_frac),
                74.90 - 35.0 * s_frac,
                2296.0 - 800.0 * s_frac,
            ),
            BassKind::JBass => (
                5.5e-5 * (1.0 - 0.65 * s_frac),
                31.70 - 10.2 * s_frac,
                2370.0 - 900.0 * s_frac,
            ),
            BassKind::Imperial6 => {
                // Extended 6-string neck-through active boutique bass (B0..C3 open strings):
                // Ultra-long B0 sub-bass sustain (~168s) + longest upper-register sustain (D2..C4)
                let (b, t60, fc) = match self.string_idx {
                    0 => (4.8e-5, 580.0, 6200.0),  // B0
                    1 => (4.2e-5, 60.0, 5800.0),   // E1
                    2 => (3.5e-5, 118.0, 7200.0),  // A1
                    3 => (2.9e-5, 255.0, 9200.0),  // D2
                    4 => (2.3e-5, 60.0, 12000.0),  // G2
                    _ => (1.8e-5, 33.5, 22000.0),  // C3 (6th high-C string)
                };
                (b, t60, fc)
            }
            _ => match p.string_type {
                StringType::Roundwound => (
                    5.5e-5 * (1.0 - 0.65 * s_frac),
                    34.0 - 10.0 * s_frac,
                    9500.0 - 1200.0 * s_frac,
                ),
                StringType::Flatwound => (
                    4.2e-5 * (1.0 - 0.60 * s_frac),
                    34.0 - 10.0 * s_frac,
                    6800.0 - 800.0 * s_frac,
                ),
                StringType::UprightSteel => (
                    8.0e-5 * (1.0 - 0.65 * s_frac),
                    13.84,
                    4429.0 - 500.0 * s_frac,
                ),
                StringType::UprightGut => (
                    2.5e-5 * (1.0 - 0.55 * s_frac),
                    2.0 - 0.5 * s_frac,
                    2200.0 - 400.0 * s_frac,
                ),
            },
        }
    }

    pub fn note_on(&mut self, note: u8, velocity: f64, p: &BassParams, legato: bool) {
        let vel = velocity.clamp(0.05, 1.0);
        let target = note as f64;
        self.active_note = Some(note);
        self.note_held = true;
        self.rel_mute = 0.0;
        self.active = true;
        self.midi_target = target;

        if legato && self.energy > 1e-4 {
            // Hammer-on / Pull-off / Slide on existing vibrating string (never clear delays!)
            let tau_sec = (p.slide_time_ms.max(6.0) * 0.001).max(0.006);
            self.slide_coeff = 1.0 - (-1.0 / (tau_sec * self.fs_os)).exp();
            let going_up = target >= self.midi_cur;
            let dur_ms = if going_up { 2.0 } else { 1.8 };
            self.exc_total_samples = ((dur_ms * 0.001 * self.fs_os).round() as usize).max(8);
            self.exc_samples_left = self.exc_total_samples;
            self.exc_amp = vel * if going_up { 0.42 } else { 0.36 };
            self.exc_angle = if going_up { 1.31 } else { 0.52 }; // 75 deg hammer vs 30 deg pull
            self.exc_is_pop = false;
            self.exc_is_pick = false;
            self.exc_is_dead = false;
            self.exc_is_harmonic = false;
            self.exc_beta = p.pluck_pos.clamp(0.06, 0.45);
            self.exc_lp.set_cutoff(self.fs_os, 2200.0 + 1800.0 * vel);
            self.transient_bp
                .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, 1800.0, 2.0));
            self.transient_env = 0.35 * vel;
            self.transient_decay = 0.992;
            return;
        }

        // Fresh pluck/strike on this string
        self.midi_cur = target;
        self.last_fret = (note as i32 - self.open_midi as i32).max(0);
        self.slide_coeff = 1.0 - (-1.0 / (0.004 * self.fs_os)).exp();
        self.age_samples = 0;
        self.y_fret = 0.0;
        self.exc_comb.clear();

        // Update dispersion allpass for this note
        let f0 = midi_to_hz(target) * (p.tuning_hz / 440.0);
        let d_approx = self.fs_os / f0.max(20.0);
        let (b_stiff, _, _) = self.string_physics(p);
        let a_d = solve_dispersion_coeff(b_stiff, d_approx);
        for ap in &mut self.disp_v {
            ap.set_coeff(a_d);
        }
        for ap in &mut self.disp_h {
            ap.set_coeff(a_d);
        }

        // Configure exciter by archetype & articulation
        self.exc_is_pop = false;
        self.exc_is_pick = false;
        self.exc_is_dead = false;
        self.exc_is_harmonic = false;

        let fret_semi = (note as f64 - self.open_midi as f64).max(0.0);
        // Physical hand geometry: fixed bridge-to-pluck distance scales beta as 2^(fret/12)
        let beta_fretted = if p.kind == BassKind::Imperial6 {
            (p.pluck_pos * (1.0 + 0.018 * fret_semi)).clamp(0.08, 0.28)
        } else if matches!(
            p.kind,
            BassKind::ViolinBass | BassKind::PBass | BassKind::JBass
        ) {
            (p.pluck_pos * 2.0_f64.powf(fret_semi / 12.0)).clamp(0.08, 0.48)
        } else {
            (p.pluck_pos * (1.0 + 0.025 * fret_semi)).clamp(0.08, 0.42)
        };
        let pitch_lp_scale = (f0 / 41.2).max(1.0).powf(0.26);

        let (dur_ms, lp_hz, angle_rad, amp_scale, beta, tr_hz, tr_q, tr_amp, tr_ms) =
            match (p.kind, p.articulation) {
                // --- Studio Upright ---
                (BassKind::Upright, BassArticulation::Finger) => (
                    4.2 - 0.3 * vel,
                    (292.8 + 65.0 * vel) * pitch_lp_scale,
                    (28.0 + 10.0 * vel).to_radians(),
                    0.20,
                    beta_fretted,
                    594.8,
                    1.1,
                    0.04 * vel.powf(1.2),
                    3.2,
                ),
                (BassKind::Upright, BassArticulation::Slap) => (
                    1.6 - 0.3 * vel,
                    (120.0 + 140.0 * vel) * pitch_lp_scale,
                    75.0_f64.to_radians(),
                    0.149,
                    0.376,
                    828.0,
                    0.95,
                    0.266 * vel.powf(0.85),
                    5.5,
                ),
                // --- Violin Bass (Höfner Hollow-Body) ---
                (BassKind::ViolinBass, BassArticulation::Finger) => (
                    4.0 - 0.3 * vel,
                    (75.0 + 65.0 * vel) * pitch_lp_scale,
                    (28.0 + 10.0 * vel).to_radians(),
                    0.20,
                    beta_fretted,
                    435.5,
                    1.1,
                    0.353 * vel.powf(1.2),
                    3.2,
                ),
                (BassKind::ViolinBass, BassArticulation::Pick) => {
                    self.exc_is_pick = true;
                    (
                        1.25 - 0.25 * vel,
                        (136.2 + 95.0 * vel) * pitch_lp_scale,
                        24.0_f64.to_radians(),
                        0.21,
                        (beta_fretted * 1.028).clamp(0.10, 0.28),
                        2619.0,
                        1.0,
                        2.618 * vel.powf(0.35),
                        4.2,
                    )
                }
                (BassKind::ViolinBass, BassArticulation::Slap) => (
                    1.35 - 0.35 * vel,
                    (733.6 + 140.0 * vel) * pitch_lp_scale,
                    76.0_f64.to_radians(),
                    0.0496,
                    0.235,
                    200.0,
                    1.0,
                    0.10 * vel.powf(0.85),
                    4.5,
                ),
                (BassKind::ViolinBass, BassArticulation::Pop) => {
                    self.exc_is_pop = true;
                    (
                        0.90 - 0.25 * vel,
                        (100.0 + 200.0 * vel) * pitch_lp_scale,
                        82.0_f64.to_radians(),
                        0.055,
                        0.312,
                        2500.0,
                        1.05,
                        7.954 * vel.powf(1.1),
                        4.0,
                    )
                }
                // --- '60s P-Bass ---
                (BassKind::PBass, BassArticulation::Finger) => (
                    4.0 - 0.3 * vel,
                    (192.0 + 70.0 * vel) * pitch_lp_scale,
                    (28.0 + 10.0 * vel).to_radians(),
                    0.20,
                    beta_fretted,
                    647.2,
                    1.1,
                    0.886 * vel.powf(1.2),
                    3.2,
                ),
                (BassKind::PBass, BassArticulation::Pick) => {
                    self.exc_is_pick = true;
                    (
                        1.15 - 0.25 * vel,
                        (535.0 + 105.0 * vel) * pitch_lp_scale,
                        22.0_f64.to_radians(),
                        0.22,
                        (beta_fretted * 0.99).clamp(0.10, 0.28),
                        3183.0,
                        1.0,
                        2.835 * vel.powf(0.35),
                        4.5,
                    )
                }
                (BassKind::PBass, BassArticulation::Slap) => (
                    1.35 - 0.35 * vel,
                    (120.0 + 165.0 * vel) * pitch_lp_scale,
                    78.0_f64.to_radians(),
                    0.24,
                    0.134,
                    180.0,
                    1.0,
                    0.336 * vel.powf(0.85),
                    4.8,
                ),
                (BassKind::PBass, BassArticulation::Pop) => {
                    self.exc_is_pop = true;
                    (
                        0.85 - 0.25 * vel,
                        (100.0 + 240.0 * vel) * pitch_lp_scale,
                        82.0_f64.to_radians(),
                        0.0954,
                        0.250,
                        4000.0,
                        1.05,
                        2.490 * vel.powf(1.1),
                        4.0,
                    )
                }
                // --- '70s J-Bass ---
                (BassKind::JBass, BassArticulation::Finger) => (
                    4.0 - 0.3 * vel,
                    (80.0 + 70.0 * vel) * pitch_lp_scale,
                    (28.0 + 10.0 * vel).to_radians(),
                    0.20,
                    beta_fretted,
                    991.2,
                    1.1,
                    0.727 * vel.powf(1.2),
                    3.2,
                ),
                (BassKind::JBass, BassArticulation::Pick) => {
                    self.exc_is_pick = true;
                    (
                        1.10 - 0.25 * vel,
                        (375.0 + 110.0 * vel) * pitch_lp_scale,
                        22.0_f64.to_radians(),
                        0.22,
                        (beta_fretted * 0.983).clamp(0.09, 0.28),
                        3288.0,
                        1.0,
                        1.818 * vel.powf(0.35),
                        4.5,
                    )
                }
                (BassKind::JBass, BassArticulation::Slap) => (
                    1.35 - 0.35 * vel,
                    (333.6 + 165.0 * vel) * pitch_lp_scale,
                    78.0_f64.to_radians(),
                    0.0764,
                    0.128,
                    382.8,
                    1.0,
                    0.10 * vel.powf(0.85),
                    4.8,
                ),
                (BassKind::JBass, BassArticulation::Pop) => {
                    self.exc_is_pop = true;
                    (
                        0.85 - 0.25 * vel,
                        (100.0 + 240.0 * vel) * pitch_lp_scale,
                        82.0_f64.to_radians(),
                        0.1034,
                        0.172,
                        2676.0,
                        1.05,
                        5.525 * vel.powf(1.1),
                        4.0,
                    )
                }
                // --- Imperial 6-String Active Boutique Bass ---
                (BassKind::Imperial6, BassArticulation::Finger) => {
                    // B0 uses beta=0.20 (1/5 notch on H5 -> -30 dB), C3 uses 0.25 (1/4 notch on H4 -> -60 dB)
                    let beta_i6 = if self.string_idx == 5 && fret_semi < 1.0 {
                        0.250
                    } else if self.string_idx == 0 {
                        0.200
                    } else {
                        beta_fretted
                    };
                    let f_rat = (f0 / 30.87).max(1.0);
                    let hi_frac = ((f_rat - 1.0) / 7.5).clamp(0.0, 1.0);
                    (
                        3.4 - 0.35 * vel,
                        ((195.0 + 155.0 * vel) * f_rat.powf(1.22)).min(16_000.0),
                        (30.0 + 12.0 * vel).to_radians(),
                        0.21,
                        beta_i6,
                        215.0 + 1450.0 * hi_frac.powf(0.95),
                        1.05,
                        (0.15 + 4.20 * hi_frac.powf(1.10)) * vel.powf(1.35),
                        3.4,
                    )
                }
                (BassKind::Imperial6, BassArticulation::Pick) => {
                    self.exc_is_pick = true;
                    (
                        1.05 - 0.25 * vel,
                        (200.0 + 105.0 * vel) * pitch_lp_scale,
                        22.0_f64.to_radians(),
                        0.22,
                        (beta_fretted * 0.72).clamp(0.09, 0.24),
                        2150.0,
                        1.0,
                        1.70 * vel.powf(0.45),
                        4.0,
                    )
                }
                (BassKind::Imperial6, BassArticulation::Slap) => (
                    1.25 - 0.35 * vel,
                    (250.0 + 130.0 * vel) * pitch_lp_scale,
                    78.0_f64.to_radians(),
                    0.125,
                    0.168, // Off 1/5 notch -> unlocks B0 H5 +27 dB
                    290.0,
                    1.0,
                    0.16 * vel.powf(0.85),
                    4.6,
                ),
                (BassKind::Imperial6, BassArticulation::Pop) => {
                    self.exc_is_pop = true;
                    (
                        0.82 - 0.22 * vel,
                        (165.0 + 145.0 * vel) * (f0 / 41.2).max(1.0).powf(0.65),
                        82.0_f64.to_radians(),
                        0.092,
                        0.155, // Off 1/4 notch -> unlocks C3 H4 +50 dB
                        2350.0,
                        1.0,
                        4.6 * vel.powf(1.1),
                        4.0,
                    )
                }
                // --- Fretless / MusicMan / Shared Articulations ---
                (_, BassArticulation::Finger) => (
                    4.0 - 0.3 * vel,
                    (155.0 + 75.0 * vel) * pitch_lp_scale,
                    (28.0 + 10.0 * vel).to_radians(),
                    0.20,
                    beta_fretted,
                    195.0,
                    1.2,
                    0.06 * vel.powf(1.5),
                    3.0,
                ),
                (_, BassArticulation::Pick) => {
                    self.exc_is_pick = true;
                    (
                        1.05 - 0.25 * vel,
                        (180.0 + 115.0 * vel) * pitch_lp_scale,
                        22.0_f64.to_radians(),
                        0.23,
                        (beta_fretted * 0.48).clamp(0.08, 0.24),
                        3100.0,
                        1.0,
                        2.35 * vel.powf(0.35),
                        4.8,
                    )
                }
                (_, BassArticulation::Slap) => (
                    1.35 - 0.35 * vel,
                    (210.0 + 185.0 * vel) * pitch_lp_scale,
                    78.0_f64.to_radians(),
                    0.15,
                    0.375,
                    1250.0,
                    1.0,
                    7.20 * vel.powf(0.85),
                    5.2,
                ),
                (_, BassArticulation::Pop) => {
                    self.exc_is_pop = true;
                    (
                        0.85 - 0.25 * vel,
                        (260.0 + 280.0 * vel) * pitch_lp_scale,
                        82.0_f64.to_radians(),
                        0.082,
                        0.28,
                        3500.0,
                        1.05,
                        21.0 * vel.powf(1.15),
                        4.2,
                    )
                }
                (_, BassArticulation::PalmMute) => (
                    3.8 - 0.3 * vel,
                    (150.0 + 75.0 * vel) * pitch_lp_scale,
                    32.0_f64.to_radians(),
                    0.20,
                    beta_fretted,
                    210.0,
                    1.2,
                    0.08 * vel.powf(1.5),
                    3.0,
                ),
                (_, BassArticulation::Harmonic) => {
                    self.exc_is_harmonic = true;
                    (
                        3.4 - 0.4 * vel,
                        (240.0 + 180.0 * vel) * pitch_lp_scale,
                        32.0_f64.to_radians(),
                        0.18,
                        0.24,
                        1500.0,
                        2.0,
                        0.04 * vel,
                        1.8,
                    )
                }
                (_, BassArticulation::GhostNote) => {
                    self.exc_is_dead = true;
                    (
                        1.4,
                        420.0,
                        42.0_f64.to_radians(),
                        0.26,
                        0.22,
                        260.0,
                        2.2,
                        0.32 * vel,
                        4.0,
                    )
                }
            };

        self.exc_total_samples = ((dur_ms * 0.001 * self.fs_os).round() as usize).max(6);
        self.exc_samples_left = self.exc_total_samples;
        // Compensate pulse-width area so sustain scales cleanly as vel^0.74 (+9.0 dB from v35->v125)
        let width_norm = 3.5 / dur_ms.max(0.4);
        self.exc_amp = vel.powf(0.74) * amp_scale * width_norm.powf(0.55);
        self.exc_angle = angle_rad;
        self.exc_beta = beta;
        self.exc_lp.set_cutoff(self.fs_os, lp_hz);
        self.transient_bp
            .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, tr_hz, tr_q));
        self.transient_env = tr_amp;
        self.transient_decay = (-1.0 / (tr_ms * 0.001 * self.fs_os)).exp();
        self.energy = self.energy.max(0.25 * vel);
    }

    pub fn note_off(&mut self) {
        self.note_held = false;
    }

    pub fn panic(&mut self) {
        self.active = false;
        self.active_note = None;
        self.note_held = false;
        self.vr_v.clear();
        self.vl_v.clear();
        self.vr_h.clear();
        self.vl_h.clear();
        self.exc_comb.clear();
        self.y_fret = 0.0;
        self.energy = 0.0;
        self.exc_samples_left = 0;
        self.transient_env = 0.0;
    }

    /// Process 1 output-rate sample (2 internal 96 kHz ticks) -> `(pickup_out, bridge_out, mic_tr_out)`.
    #[inline]
    pub fn process_sample(&mut self, p: &BassParams, pitch_bend_st: f64) -> (f64, f64, f64) {
        if !self.active {
            return (0.0, 0.0, 0.0);
        }
        let (pu0, br0, mt0) = self.tick_os(p, pitch_bend_st);
        let (pu1, br1, mt1) = self.tick_os(p, pitch_bend_st);
        let pu = self.decim_pu.decimate(pu0, pu1);
        let br = self.decim_bridge.decimate(br0, br1);
        let mt = self.decim_mic_tr.decimate(mt0, mt1);
        (pu, br, mt)
    }

    #[inline]
    fn tick_os(&mut self, p: &BassParams, pitch_bend_st: f64) -> (f64, f64, f64) {
        self.age_samples = self.age_samples.wrapping_add(1);

        // 1. Pitch, slide, vibrato & fretted step-clicks
        let prev_midi = self.midi_cur;
        self.midi_cur += self.slide_coeff * (self.midi_target - self.midi_cur);
        let is_fretless = matches!(p.kind, BassKind::Fretless | BassKind::Upright);

        let sounding_midi = if !is_fretless && (self.midi_target - self.midi_cur).abs() > 0.08 {
            let fret = (self.midi_cur.round() as i32 - self.open_midi as i32).max(0);
            if fret != self.last_fret {
                self.last_fret = fret;
                self.transient_bp
                    .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, 2400.0, 2.2));
                self.transient_env = self.transient_env.max(0.24);
                self.transient_decay = (-1.0 / (0.0008 * self.fs_os)).exp();
            }
            (self.open_midi as i32 + fret) as f64
        } else {
            self.midi_cur
        };

        self.vib_phase += TWO_PI * p.vibrato_rate.max(0.1) / self.fs_os;
        if self.vib_phase >= TWO_PI {
            self.vib_phase -= TWO_PI;
        }
        let vib_st = p.vibrato_depth * self.vib_phase.sin();
        let harm_mult = if self.exc_is_harmonic {
            p.harmonic_node.clamp(2, 5) as f64
        } else {
            1.0
        };
        let f0 = (midi_to_hz(sounding_midi + pitch_bend_st + vib_st)
            * (p.tuning_hz / 440.0)
            * harm_mult)
            .clamp(22.0, 2200.0);

        // 2. Frequency-dependent passive shelving loop damping + palm/dead/release mute
        let (_, t60_h_base, base_fc) = self.string_physics(p);
        let palm = if p.articulation == BassArticulation::PalmMute {
            p.palm_mute.max(0.85)
        } else {
            p.palm_mute.clamp(0.0, 1.0)
        };
        if !self.note_held {
            let rel_rate = 1.0 / (0.026 * self.fs_os);
            self.rel_mute = (self.rel_mute + rel_rate).min(1.0);
        } else {
            self.rel_mute = (self.rel_mute - 0.002).max(0.0);
        }

        let (t60_h, loop_fc, s_shelf) = if self.exc_is_dead {
            (0.055, 550.0, 0.95)
        } else {
            let (t_knee, t_pow, pm_k, fc_pow) = match p.kind {
                BassKind::Upright => (398.6, 2.18, 0.579, 0.55),
                BassKind::ViolinBass => (85.0, 1.296, 0.558, -0.202),
                BassKind::PBass => (115.0, 1.327, 0.421, 0.368),
                BassKind::JBass => (120.0, 1.208, 0.499, 0.438),
                BassKind::Imperial6 => {
                    let pm_k = if self.string_idx == 0 { 0.205 } else { 0.440 };
                    (2200.0, 0.30, pm_k, 0.65)
                }
                _ => (125.0, 1.6, 0.39, 0.75),
            };
            let pitch_t60 = if p.kind == BassKind::Imperial6 && self.string_idx == 5 {
                // High-C string neck-through stiffness keeps C3/G3/C4 sustain flat (~14.5s)
                t60_h_base * (f0 / 130.8).max(1.0).powf(1.38) / (1.0 + (f0 / t_knee).powf(t_pow))
            } else {
                t60_h_base / (1.0 + (f0 / t_knee).powf(t_pow))
            };
            let t_pm = 1.0 / (1.0 / pitch_t60.max(0.1) + pm_k * palm.powf(1.22));
            let t_eff = t_pm * (1.0 - 0.98 * self.rel_mute) + 0.045 * self.rel_mute;
            let fc_pitch = (base_fc * (f0 / 41.2).max(1.0).powf(fc_pow)).min(22_000.0);
            let fc_pm = fc_pitch * (380.0 / fc_pitch.max(400.0)).powf(palm.powf(0.62));
            let fc_eff = fc_pm * (1.0 - 0.78 * self.rel_mute) + 550.0 * self.rel_mute;
            let s_eff = (0.14 + 0.80 * palm.powf(0.62) + 0.78 * self.rel_mute).min(0.96);
            (t_eff.max(0.035), fc_eff.max(180.0), s_eff)
        };
        let t60_v = (t60_h * 0.76).max(0.028);

        self.damp_v.set_cutoff(self.fs_os, loop_fc * 0.94);
        self.damp_h.set_cutoff(self.fs_os, loop_fc);

        let g0_h = 10.0_f64.powf(-3.0 / (f0 * t60_h).max(1.0)).clamp(0.65, 0.99998);
        let g0_v = 10.0_f64.powf(-3.0 / (f0 * t60_v).max(1.0)).clamp(0.60, 0.99996);

        // Exact delay lengths for H and V polarizations (including 4x allpass + damper delay)
        let tau_ap = 4.0 * self.disp_h[0].phase_delay(self.fs_os, f0);
        let tau_h = s_shelf * self.damp_h.phase_delay(self.fs_os, f0) + tau_ap;
        let tau_v = s_shelf * self.damp_v.phase_delay(self.fs_os, f0) + tau_ap;

        let d_tot_h = (self.fs_os / f0 - tau_h).clamp(16.0, 4400.0);
        let d_tot_v = (self.fs_os / (f0 * (1.0 + self.pol_detune)) - tau_v).clamp(16.0, 4400.0);
        let dr_h = 0.5 * d_tot_h;
        let dl_h = dr_h;
        let dr_v = 0.5 * d_tot_v;
        let dl_v = dr_v;

        // 3. Exciter pulse + pluck-position comb filter
        let e_raw = if self.exc_samples_left > 0 {
            let idx = self.exc_total_samples - self.exc_samples_left;
            let u = idx as f64 / self.exc_total_samples.max(1) as f64;
            let shape = if self.exc_is_pop {
                if u < 0.35 {
                    (std::f64::consts::PI * u / 0.35).sin()
                } else {
                    -1.25 * (std::f64::consts::PI * (u - 0.35) / 0.65).sin()
                }
            } else if self.exc_is_pick {
                if u < 0.22 {
                    u / 0.22
                } else {
                    ((1.0 - u) / 0.78).powf(1.6)
                }
            } else {
                let s = (std::f64::consts::PI * u).sin();
                s * s
            };
            self.exc_samples_left -= 1;
            self.exc_lp.process(shape * self.exc_amp)
        } else {
            self.exc_lp.process(0.0)
        };

        self.exc_comb.write(e_raw);
        let comb_d = (self.exc_beta * d_tot_h).clamp(2.0, 2000.0);
        let comb_depth = if p.kind == BassKind::Upright { 0.145 } else { 1.0 };
        let e_comb = e_raw - comb_depth * self.exc_comb.read_cubic(comb_d);
        let e_v = e_comb * self.exc_angle.sin();
        let e_h = e_comb * self.exc_angle.cos();

        // 4. Bridge & nut reflections with passive 2x2 polarization coupling
        let r_v_in = self.vr_v.read_cubic(dr_v);
        let r_h_in = self.vr_h.read_cubic(dr_h);

        let d_v = g0_v * ((1.0 - s_shelf) * r_v_in + s_shelf * self.damp_v.process(r_v_in));
        let d_h = g0_h * ((1.0 - s_shelf) * r_h_in + s_shelf * self.damp_h.process(r_h_in));

        let mut w_v = d_v;
        let mut w_h = d_h;
        for i in 0..4 {
            w_v = self.disp_v[i].process(w_v);
            w_h = self.disp_h[i].process(w_h);
        }

        // Passive orthogonal 2x2 rotation at bridge (theta_c = 0.002 rad -> ±0.55c gentle beating)
        let cos_c = 0.999998_f64;
        let sin_c = 0.002_f64;
        let to_vl_v = -(w_v * cos_c + w_h * sin_c);
        let to_vl_h = -(-w_v * sin_c + w_h * cos_c);

        let l_v_in = self.vl_v.read_cubic(dl_v);
        let l_h_in = self.vl_h.read_cubic(dl_h);
        let g_nut = if is_fretless {
            0.9997
        } else if p.kind == BassKind::Imperial6 {
            0.99995
        } else {
            0.99985
        };
        let mut to_vr_v = -g_nut * l_v_in + e_v;
        let to_vr_h = -g_nut * l_h_in + e_h;

        // 5. Passivity-bounded unilateral fret collision at x_f = 0.44
        let x_f = 0.44;
        let v_fret = self.vr_v.read_cubic((1.0 - x_f) * dr_v) + self.vl_v.read_cubic(x_f * dl_v);
        self.y_fret = 0.999476 * self.y_fret + v_fret / self.fs_os;
        let pen = (-self.y_fret - p.fret_action.max(0.0004)).max(0.0);
        let fret_clank = if pen > 0.0 {
            let e_rest = if is_fretless { 0.16 } else { 0.42 };
            let gamma_f = (1.0 + e_rest) * (pen * 260.0).tanh();
            let push = 0.035 * ((pen * 180.0).powf(1.5)).tanh();
            let dv_raw = if v_fret < 0.0 {
                -gamma_f * v_fret + push
            } else {
                push
            };
            let dv = self.fret_lp.process(dv_raw.clamp(-1.2, 1.2));
            to_vr_v += 0.22 * dv;
            self.fret_clank_bp.process(dv.abs()) * if is_fretless { 0.30 } else { 0.55 }
        } else {
            let _ = self.fret_lp.process(0.0);
            self.fret_clank_bp.process(0.0)
        };

        // Write updated traveling waves (soft safety clamp)
        self.vl_v.write(to_vl_v.clamp(-6.0, 6.0));
        self.vl_h.write(to_vl_h.clamp(-6.0, 6.0));
        self.vr_v.write(to_vr_v.clamp(-6.0, 6.0));
        self.vr_h.write(to_vr_h.clamp(-6.0, 6.0));

        // 6. Transient noise + fretless slide friction
        let n_raw = self.noise.next();
        let slide_vel = (self.midi_cur - prev_midi).abs() * self.fs_os;
        let slide_fric = if is_fretless && slide_vel > 0.5 {
            n_raw * (slide_vel * 0.004).min(0.08)
        } else {
            0.0
        };
        let tr_sig = self.transient_bp.process(n_raw) * self.transient_env + slide_fric;
        self.transient_env *= self.transient_decay;

        // 7. Faraday dual-pickup spatial comb sampling (dispersion-compensated for exact sin(k*pi*x_p))
        let period_h = self.fs_os / f0;
        let period_v = self.fs_os / (f0 * (1.0 + self.pol_detune));
        let tap_vel = |xp: f64| -> f64 {
            let x = xp.clamp(0.03, 0.498);
            let half_v = (0.5 * (x * period_v - tau_v)).clamp(1.0, dl_v - 1.0);
            let half_h = (0.5 * (x * period_h - tau_h)).clamp(1.0, dl_h - 1.0);
            let vv = self.vr_v.read_cubic((dr_v - half_v).max(1.0)) + self.vl_v.read_cubic(half_v);
            let vh = self.vr_h.read_cubic((dr_h - half_h).max(1.0)) + self.vl_h.read_cubic(half_h);
            0.85 * vv + 0.35 * vh
        };

        let blend = p.pickup_blend.clamp(0.0, 1.0);
        let xp_mm = if self.string_idx <= 1 { 0.155 } else { 0.143 };
        // Fixed physical pickup distance from bridge: normalized x_p grows as 2^(fret/12),
        // folded across string midpoint (0.5) by standing-wave symmetry |sin(k*pi*x)|.
        let fret_scale = 2.0_f64.powf((sounding_midi - self.open_midi as f64).max(0.0) / 12.0);
        let fold_xp = |x_open: f64| -> f64 {
            let x = (x_open * fret_scale).clamp(0.03, 0.94);
            if x > 0.50 { 1.0 - x } else { x }
        };
        let pu_raw = match p.kind {
            BassKind::PBass => {
                // '60s P-Bass staggered split-coil: E/A coils closer to neck than D/G coils
                let xp_open = if self.string_idx <= 2 { 0.305 } else { 0.176 };
                tap_vel(fold_xp(xp_open))
            }
            BassKind::JBass => {
                // '70s J-Bass dual single-coil blend with fret-scaled mid-scoop comb
                let xn = fold_xp(0.2105);
                let xb = fold_xp(0.084);
                (1.0 - blend) * tap_vel(xn) + blend * tap_vel(xb)
            }
            BassKind::ViolinBass => {
                // Höfner hollow-body short-scale staple humbuckers (neck + optional bridge blend)
                let xn = fold_xp(0.3025);
                let xb = fold_xp(0.095);
                let h_neck =
                    0.5 * (tap_vel((xn - 0.007).max(0.03)) + tap_vel((xn + 0.007).min(0.495)));
                let h_bridge =
                    0.5 * (tap_vel((xb - 0.007).max(0.03)) + tap_vel((xb + 0.007).min(0.495)));
                (1.0 - blend) * h_neck + blend * h_bridge
            }
            BassKind::Fretless => {
                // Fretless Bass Man: bridge humbucker at 1/7 scale (0.143) blended with neck
                let h_bridge = 0.5 * (tap_vel(xp_mm - 0.008) + tap_vel(xp_mm + 0.008));
                (1.0 - blend) * tap_vel(0.205) + blend * h_bridge
            }
            BassKind::MusicMan => {
                // Dual-coil StingRay humbucker centered at 1/7 scale (dx = 0.022)
                0.5 * (tap_vel(xp_mm - 0.011) + tap_vel(xp_mm + 0.011))
            }
            BassKind::Imperial6 => {
                // Active dual-soapbar humbuckers (neck + bridge blend) with 35"-scale geometry
                let xn = fold_xp(0.195);
                let xb = fold_xp(0.082);
                let h_neck =
                    0.5 * (tap_vel((xn - 0.007).max(0.03)) + tap_vel((xn + 0.007).min(0.495)));
                let h_bridge =
                    0.5 * (tap_vel((xb - 0.007).max(0.03)) + tap_vel((xb + 0.007).min(0.495)));
                (1.0 - blend) * h_neck + blend * h_bridge
            }
            BassKind::Upright => 0.0,
        };
        let ap_fc = if p.kind == BassKind::MusicMan { 6500.0 } else { 11_000.0 };
        self.ap_lp.set_cutoff(self.fs_os, ap_fc);
        let pu_ap = self.ap_lp.process(pu_raw);
        let att_t = if p.kind == BassKind::Imperial6 {
            self.age_samples as f64 / (0.048 * self.fs_os)
        } else {
            self.age_samples as f64 / (0.015 * self.fs_os)
        };
        let att_boost_max = match p.kind {
            BassKind::ViolinBass => 0.0,
            BassKind::PBass => 0.47,
            BassKind::JBass => 0.615,
            BassKind::Imperial6 => 2.15,
            _ => 1.55,
        };
        let att_boost = if p.kind == BassKind::Imperial6 {
            // Active 18V preamp transient headroom: +14.6 dB peak range on B0 (v35->v125)
            1.0 + (self.exc_amp * 5.2).powf(2.6).min(2.6) * (-att_t * att_t).exp()
        } else {
            1.0 + (self.exc_amp * 5.2).powf(2.0).min(att_boost_max) * (-att_t * att_t).exp()
        };
        let pu_sat = if p.kind == BassKind::Imperial6 {
            (0.65 * pu_ap * att_boost).tanh() / 0.65
        } else {
            (1.15 * pu_ap * att_boost).tanh() / 1.15
        };
        let pu_out = pu_sat + fret_clank * 0.45 + tr_sig * 0.35;

        // Bridge force for Upright modal wood body + direct acoustic mic transient path
        let bridge_out = 0.80 * r_v_in + 0.35 * r_h_in + fret_clank * 0.10;
        let mic_tr_out = tr_sig * 0.35;

        // Track energy for clean voice shutoff
        let level = pu_out.abs().max(bridge_out.abs());
        self.energy = self.energy * 0.9996 + level * 0.0004;
        if !self.note_held
            && self.rel_mute >= 0.99
            && self.energy < 1e-5
            && self.exc_samples_left == 0
        {
            self.active = false;
            self.active_note = None;
        }
        (pu_out, bridge_out, mic_tr_out)
    }
}

/// Real-time SYMP-ready Electric & Upright Bass MIDI synthesizer.
pub struct BassSynth {
    fs: f64,
    pub params: BassParams,
    strings: [BassVoice; 6],
    // Shared 48 kHz Electric chain
    coil_rlc: Biquad,
    tone_lp: OnePole,
    preamp_dc: DcBlocker,
    cab_filters: [Biquad; 5],
    last_kind: BassKind,
    last_cab: CabType,
    last_tone: f64,
    // Shared 48 kHz Upright acoustic wood body
    upright_hpf1: Biquad,
    upright_hpf2: Biquad,
    upright_modes: [Biquad; 8],
    upright_body_lp: Biquad,
    // Stereo stage ambience
    ambience: StageAmbience,
    // MIDI state
    pub pitch_bend_range: f64,
    pitch_bend_st: f64,
    sustain_pedal: bool,
    sustained_notes: Vec<u8>,
}

impl BassSynth {
    pub fn new(kind: BassKind, fs: f64, seed: u64) -> Self {
        let params = BassParams::for_kind(kind);
        let strings = [
            BassVoice::new(fs, 0, OPEN_STRINGS[0], seed ^ 0x11),
            BassVoice::new(fs, 1, OPEN_STRINGS[1], seed ^ 0x22),
            BassVoice::new(fs, 2, OPEN_STRINGS[2], seed ^ 0x33),
            BassVoice::new(fs, 3, OPEN_STRINGS[3], seed ^ 0x44),
            BassVoice::new(fs, 4, OPEN_STRINGS[4], seed ^ 0x55),
            BassVoice::new(fs, 5, OPEN_STRINGS[5], seed ^ 0x66),
        ];

        let mut upright_modes = [Biquad::bypass(); 8];
        for (i, &(hz, q, _)) in UPRIGHT_MODES.iter().enumerate() {
            upright_modes[i] = Biquad::bandpass_peak(fs, hz, q);
        }

        let mut s = Self {
            fs,
            params,
            strings,
            coil_rlc: Biquad::bypass(),
            tone_lp: OnePole::new(),
            preamp_dc: DcBlocker::new(fs, 18.0),
            cab_filters: [Biquad::bypass(); 5],
            last_kind: kind,
            last_cab: params.cab,
            last_tone: -1.0,
            upright_hpf1: Biquad::highpass(fs, 57.6, 1.48),
            upright_hpf2: Biquad::highpass(fs, 51.84, 0.78),
            upright_modes,
            upright_body_lp: Biquad::lowpass(fs, 864.0, 0.78),
            ambience: StageAmbience::new(fs),
            pitch_bend_range: 2.0,
            pitch_bend_st: 0.0,
            sustain_pedal: false,
            sustained_notes: Vec::new(),
        };
        s.update_tone_and_cab();
        s
    }

    fn update_tone_and_cab(&mut self) {
        let tone = self.params.tone.clamp(0.0, 1.0);
        if self.last_kind == self.params.kind
            && self.last_cab == self.params.cab
            && (self.last_tone - tone).abs() < 1e-4
        {
            return;
        }
        self.last_kind = self.params.kind;
        self.last_cab = self.params.cab;
        self.last_tone = tone;

        let (f_res, q_res) = match self.params.kind {
            BassKind::PBass => (4500.0, 1.844),
            BassKind::ViolinBass => (3324.0, 1.924),
            BassKind::JBass => (4440.0, 1.327),
            BassKind::Fretless => (3800.0, 2.2),
            BassKind::MusicMan => (3200.0, 2.4),
            BassKind::Imperial6 => (5600.0, 1.55),
            BassKind::Upright => (4500.0, 0.707),
        };
        let q_eff = 0.707 + (q_res - 0.707) * tone.powf(0.7);
        self.coil_rlc
            .set_coeffs_from(Biquad::lowpass(self.fs, f_res, q_eff));
        let f_tone = 320.0 * (12_000.0 / 320.0_f64).powf(tone);
        self.tone_lp.set_cutoff(self.fs, f_tone);

        let c = match (self.params.kind, self.params.cab) {
            (_, CabType::CleanDi | CabType::AcousticMic) => [
                Biquad::highpass(self.fs, 25.0, 0.707),
                Biquad::bypass(),
                Biquad::bypass(),
                Biquad::bypass(),
                Biquad::bypass(),
            ],
            (BassKind::ViolinBass, CabType::Cab1x15) => [
                // Hollow-body low-end extension + warm 84 Hz acoustic chamber bloom
                Biquad::highpass(self.fs, 35.0, 0.80),
                Biquad::highpass(self.fs, 33.54, 0.72),
                Biquad::peaking(self.fs, 84.2, 1.316, 10.0),
                Biquad::lowpass(self.fs, 3894.0, 0.75),
                Biquad::bypass(),
            ],
            (BassKind::PBass, CabType::Cab1x15) => [
                // Vintage '60s P-Bass 1x15 extension + 94 Hz cabinet punch
                Biquad::highpass(self.fs, 45.76, 0.82),
                Biquad::highpass(self.fs, 37.52, 0.75),
                Biquad::peaking(self.fs, 93.6, 1.204, 10.0),
                Biquad::lowpass(self.fs, 3182.0, 0.78),
                Biquad::bypass(),
            ],
            (_, CabType::Cab1x15) => [
                // 4th-order vented bass-reflex cabinet rolloff below ~58 Hz + 74 Hz port resonance
                Biquad::highpass(self.fs, 58.0, 0.85),
                Biquad::highpass(self.fs, 54.0, 0.78),
                Biquad::peaking(self.fs, 74.0, 1.5, 5.5),
                Biquad::lowpass(self.fs, 3800.0, 0.80),
                Biquad::bypass(),
            ],
            (BassKind::JBass, CabType::Cab4x10) => [
                // '70s J-Bass 4x10 cabinet: tight low-end + 101 Hz punch
                Biquad::highpass(self.fs, 51.24, 0.84),
                Biquad::highpass(self.fs, 42.40, 0.74),
                Biquad::peaking(self.fs, 100.7, 0.896, 7.88),
                Biquad::lowpass(self.fs, 4596.0, 0.80),
                Biquad::bypass(),
            ],
            (BassKind::Imperial6, CabType::Cab4x10) => [
                // Imperial 6-String active boutique hi-fi 4x10: deep 92 Hz fundamental/H3 bloom + airy top
                Biquad::highpass(self.fs, 42.0, 0.80),
                Biquad::highpass(self.fs, 36.0, 0.72),
                Biquad::peaking(self.fs, 92.0, 1.05, 8.5),
                Biquad::peaking(self.fs, 3400.0, 0.9, 2.5),
                Biquad::lowpass(self.fs, 7200.0, 0.78),
            ],
            (_, CabType::Cab4x10) => [
                Biquad::highpass(self.fs, 62.0, 0.88),
                Biquad::highpass(self.fs, 56.0, 0.72),
                Biquad::peaking(self.fs, 110.0, 1.3, 2.5),
                Biquad::peaking(self.fs, 2600.0, 1.2, 2.5),
                Biquad::lowpass(self.fs, 5400.0, 0.85),
            ],
        };
        for i in 0..5 {
            self.cab_filters[i].set_coeffs_from(c[i]);
        }
    }

    /// Pick the best physical string for `note` (lowest fret in [0..24], preferring idle strings).
    fn choose_string(&self, note: u8) -> (usize, bool) {
        let n_strings = if self.params.kind == BassKind::Imperial6 { 6 } else { 5 };
        let mut best_idle: Option<(usize, i32)> = None;
        let mut best_any: Option<(usize, i32)> = None;
        for (i, st) in self.strings[..n_strings].iter().enumerate() {
            let fret = note as i32 - st.open_midi() as i32;
            if (0..=24).contains(&fret) {
                if !st.is_held() {
                    if best_idle.map_or(true, |(_, bf)| fret < bf) {
                        best_idle = Some((i, fret));
                    }
                }
                if best_any.map_or(true, |(_, bf)| fret < bf) {
                    best_any = Some((i, fret));
                }
            }
        }
        if let Some((i, _)) = best_idle {
            (i, false)
        } else if let Some((i, _)) = best_any {
            (i, true)
        } else if note < OPEN_STRINGS[0] {
            (0, self.strings[0].is_held())
        } else {
            let top = n_strings - 1;
            (top, self.strings[top].is_held())
        }
    }

    pub fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        self.sustained_notes.retain(|&n| n != note);
        let vel = (velocity as f64 / 127.0).clamp(0.05, 1.0);
        let (idx, is_legato) = self.choose_string(note);
        let p = self.params;
        self.strings[idx].note_on(note, vel, &p, is_legato);
    }

    pub fn note_off(&mut self, note: u8) {
        if self.sustain_pedal {
            if !self.sustained_notes.contains(&note) {
                self.sustained_notes.push(note);
            }
            return;
        }
        for st in &mut self.strings {
            if st.active_note() == Some(note) {
                st.note_off();
            }
        }
    }

    pub fn pitch_bend(&mut self, value_14bit: u16) {
        let norm = (value_14bit as f64 - 8192.0) / 8192.0;
        self.pitch_bend_st = norm * self.pitch_bend_range;
    }

    pub fn control_change(&mut self, cc: u8, value: u8) {
        let v = value as f64 / 127.0;
        match cc {
            1 => self.params.vibrato_depth = v * 0.45,
            3 | 76 => {
                if self.params.kind == BassKind::Upright {
                    self.params.pluck_pos = 0.20 + 0.08 * v;
                } else {
                    self.params.pluck_pos = 0.125 + 0.220 * v;
                }
            }
            7 => self.params.volume = 0.2 + 1.3 * v,
            9 | 71 => self.params.palm_mute = v,
            64 => {
                let down = value >= 64;
                if self.sustain_pedal && !down {
                    let notes: Vec<u8> = self.sustained_notes.drain(..).collect();
                    for n in notes {
                        self.note_off(n);
                    }
                }
                self.sustain_pedal = down;
            }
            72 => {
                self.params.articulation = match value {
                    0..=19 => BassArticulation::Finger,
                    20..=39 => BassArticulation::Pick,
                    40..=59 => BassArticulation::Slap,
                    60..=79 => BassArticulation::Pop,
                    80..=99 => BassArticulation::PalmMute,
                    100..=114 => BassArticulation::Harmonic,
                    _ => BassArticulation::GhostNote,
                };
            }
            74 => self.params.tone = v,
            75 => self.params.pickup_blend = v,
            77 => self.params.tube_drive = v,
            91 => self.params.ambience = v,
            120 | 123 => self.panic(),
            _ => {}
        }
    }

    pub fn panic(&mut self) {
        self.sustain_pedal = false;
        self.sustained_notes.clear();
        for st in &mut self.strings {
            st.panic();
        }
    }

    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let len = out_l.len().min(out_r.len());
        self.update_tone_and_cab();
        let p = self.params;
        let pb = self.pitch_bend_st;

        self.ambience.amount = p.ambience;
        self.ambience.room_size = if p.kind == BassKind::Upright { 0.85 } else { 0.55 };
        self.ambience.update();

        for i in 0..len {
            let mut sum_pu = 0.0;
            let mut sum_br = 0.0;
            let mut sum_mt = 0.0;
            for st in &mut self.strings {
                let (pu, br, mt) = st.process_sample(&p, pb);
                sum_pu += pu;
                sum_br += br;
                sum_mt += mt;
            }

            let dry_mono = if p.kind == BassKind::Upright {
                let br_hp = self.upright_hpf2.process(self.upright_hpf1.process(sum_br));
                let mut modal = 0.0;
                for m in 0..8 {
                    modal += self.upright_modes[m].process(br_hp) * UPRIGHT_MODES[m].2;
                }
                let body = self.upright_body_lp.process(modal * 0.25);
                (body + sum_mt) * 1.45
            } else {
                let rlc = self.tone_lp.process(self.coil_rlc.process(sum_pu));
                let drv = p.tube_drive.clamp(0.0, 1.0);
                let g_drv = 1.0 + 3.5 * drv;
                let b_asym = 0.12 * drv;
                let tube = if drv > 1e-3 {
                    self.preamp_dc
                        .process((g_drv * rlc + b_asym).tanh() - b_asym.tanh())
                } else {
                    rlc
                };
                let mut cab = tube;
                for f in &mut self.cab_filters {
                    cab = f.process(cab);
                }
                let di = p.di_blend.clamp(0.0, 1.0);
                (rlc * di + cab * (1.0 - di)) * 1.35
            };

            let scaled = dry_mono * p.volume;
            let (al, ar) = self.ambience.process_stereo(scaled, scaled);
            out_l[i] = soft_limit(al as f32);
            out_r[i] = soft_limit(ar as f32);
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

impl PmsInstrument for BassSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        BassSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        BassSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        BassSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        BassSynth::pitch_bend(self, value_14bit);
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
        let _ = cents;
    }
    fn panic(&mut self) {
        BassSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}
