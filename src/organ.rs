//! Clean-room physical modeling **Tonewheel Organ + Dual-Rotor Doppler Rotary Speaker**
//! and **Cathedral Multi-Division Pipe Organ** (`src/organ.rs`).
//!
//! Two flagship acoustic models behind [`OrganSynth`] and [`PmsInstrument`]:
//! - [`OrganKind::TonewheelOrgan`]:
//!   - 91 continuously spinning, phase-locked geared tonewheels (C1..F#8) with authentic
//!     integer gear-ratio micro-detuning and subtle inter-wheel magnetic crosstalk.
//!   - 9 harmonic drawbars (`16'`, `5⅓'`, `8'`, `4'`, `2⅔'`, `2'`, `1⅗'`, `1⅓'`, `1'`) with
//!     authentic upper-octave foldback above tonewheel 91 (F#8) and below C1.
//!   - 9-contact staggered key-click transient, single-trigger 2nd/3rd harmonic percussion,
//!     LC-style scanner vibrato/chorus, swell-box contour, and asymmetric tube-preamp overdrive.
//!   - Physical Dual-Rotor Doppler Rotary Speaker (`Brake / Slow / Fast`): independent treble
//!     horn (~0.8 -> 6.8 Hz) and bass drum (~0.7 -> 5.9 Hz) with realistic motor inertia ramps,
//!     cubic-interpolated stereo Doppler delay lines, directional horn lowpass occlusion, and
//!     stereo amplitude panning.
//! - [`OrganKind::PipeOrgan`]:
//!   - Five physical pipe ranks (`16' Subbass`, `8' Principal`, `4' Octave`, `2' Mixture`,
//!     `8' Reed`) with harmonic overtone profiles, mouth-jet **chiff** attack transients,
//!     shared wind-chest pressure **sag** under heavy chords, swell shutters, and cathedral
//!     [`StageAmbience`] acoustics.

use std::f64::consts::PI;

use crate::dsp::{midi_to_hz, Biquad, DcBlocker, DelayLine, OnePole, PinkNoise, Rng, TWO_PI};
use crate::instrument::{ControlGroup as G, ControlSpec, PmsInstrument};
use crate::reverb::StageAmbience;
use crate::wear::{Wear, WearDomain as W};

/// Number of geared tonewheels in a classic console generator (C1 = MIDI 24 .. F#8 = MIDI 114).
const NUM_TONEWHEELS: usize = 91;
const TW_BASE_MIDI: i32 = 24;
const MAX_PIPE_VOICES: usize = 32;

/// Authentic console tonewheel gear-ratio frequency deviations in cents relative to 12-TET
/// (C, C#, D, D#, E, F, F#, G, G#, A, A#, B — A is exact 440 Hz reference).
const TONEWHEEL_GEAR_CENTS: [f64; 12] = [
    -0.55, 0.25, -0.35, 0.45, -0.15, 0.65, -0.20, 0.10, 0.50, 0.00, -0.45, 0.30,
];

/// The 9 harmonic drawbar semitone offsets:
/// 16', 5-1/3', 8', 4', 2-2/3', 2', 1-3/5', 1-1/3', 1'.
const DRAWBAR_OFFSETS: [i32; 9] = [-12, 7, 0, 12, 19, 24, 28, 31, 36];

/// Slight per-contact mechanical stagger in milliseconds (9 palladium busbar contacts).
const CONTACT_STAGGER_MS: [f64; 9] = [0.00, 0.22, 0.11, 0.38, 0.55, 0.71, 0.92, 1.15, 1.38];

/// Organ model selection.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum OrganKind {
    /// Classic 91-tonewheel console organ + dual-rotor Doppler rotary speaker.
    TonewheelOrgan,
    /// Cathedral multi-division flue & reed pipe organ.
    PipeOrgan,
}

impl OrganKind {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "pipe" | "pipe_organ" | "cathedral" | "church" | "principal" => Self::PipeOrgan,
            _ => Self::TonewheelOrgan,
        }
    }
}

// ---------------------------------------------------------------------------
// Controls (14 ControlSpecs, non-reserved CCs, no duplicate CCs)
// ---------------------------------------------------------------------------

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
#[repr(usize)]
enum Ctrl {
    Expression = 0,
    RotarySpeed = 1,
    RotaryMix = 2,
    Drive = 3,
    DrawbarSub = 4,
    DrawbarFund = 5,
    DrawbarUpper = 6,
    DrawbarFifth = 7,
    Percussion = 8,
    KeyClick = 9,
    VibratoChorus = 10,
    Chiff = 11,
    Room = 12,
    Volume = 13,
}

const NUM_CONTROLS: usize = 14;

pub static CONTROLS: &[ControlSpec] = &[
    ControlSpec::new("expression", "Expression (Swell Pedal)", G::Performance, Some(11)),
    ControlSpec::new("rotary_speed", "Rotary Speed (Brake/Slow/Fast)", G::Performance, Some(1)),
    ControlSpec::new("rotary_mix", "Rotary Speaker Mix", G::Space, Some(20)),
    ControlSpec::new("drive", "Tube Preamp Drive", G::Resonator, Some(21)),
    ControlSpec::new("drawbar_sub", "Drawbar 16' Sub", G::Excitation, Some(12)),
    ControlSpec::new("drawbar_fund", "Drawbar 8' Fundamental", G::Excitation, Some(13)),
    ControlSpec::new("drawbar_upper", "Drawbar Upper (4'+2'+1')", G::Excitation, Some(14)),
    ControlSpec::new("drawbar_fifth", "Drawbar Fifths (5⅓'+2⅔')", G::Excitation, Some(15)),
    ControlSpec::new("percussion", "Harmonic Percussion", G::Excitation, Some(22)),
    ControlSpec::new("key_click", "Key Click", G::Mechanics, Some(23)),
    ControlSpec::new("vibrato_chorus", "Scanner Vibrato/Chorus", G::Resonator, Some(24)),
    ControlSpec::new("chiff", "Pipe Chiff", G::Excitation, Some(25)),
    ControlSpec::new("room", "Room Ambience", G::Space, Some(91)),
    ControlSpec::new("volume", "Volume", G::Performance, Some(7)),
];

fn control_index(id: &str) -> Option<usize> {
    CONTROLS.iter().position(|c| c.id == id)
}

// ---------------------------------------------------------------------------
// Tonewheel key state (one per MIDI note 0..128 — zero voice stealing)
// ---------------------------------------------------------------------------

#[derive(Clone, Copy)]
struct TonewheelKey {
    held: bool,
    sustained: bool,
    vel: f64,
    /// Per-contact envelope (0..1) for the 9 drawbar busbar contacts.
    contact_env: [f64; 9],
    /// Remaining stagger delay in samples before each contact closes.
    contact_delay: [f64; 9],
    /// Contact arc click transient amplitude.
    click_env: f64,
    /// Per-note MPE bend (semitones) & pressure.
    note_bend_st: f64,
    poly_press: f64,
    /// Fast active flag to skip silent keys.
    active: bool,
}

impl Default for TonewheelKey {
    fn default() -> Self {
        Self {
            held: false,
            sustained: false,
            vel: 0.0,
            contact_env: [0.0; 9],
            contact_delay: [0.0; 9],
            click_env: 0.0,
            note_bend_st: 0.0,
            poly_press: 0.0,
            active: false,
        }
    }
}

// ---------------------------------------------------------------------------
// Pipe Organ voice (5 physical pipe ranks + mouth-jet chiff)
// ---------------------------------------------------------------------------

#[derive(Clone, Copy)]
struct PipeVoice {
    active: bool,
    held: bool,
    sustained: bool,
    note: u8,
    age: u64,
    vel: f64,
    /// Main speech envelope (0..1).
    env: f64,
    /// Mouth-jet chiff envelope (0..1) and precursor phase.
    chiff_env: f64,
    chiff_phase: f64,
    /// Five rank oscillator phases: 16' Sub, 8' Principal, 4' Octave, 2' Mixture, 8' Reed.
    rank_phase: [f64; 5],
    /// Secondary fifth phase for the 2' Mixture rank.
    mix_fifth_phase: f64,
    /// Per-note MPE bend & pressure.
    note_bend_st: f64,
    poly_press: f64,
    /// Resonant chiff bandpass filter state.
    chiff_bp: Biquad,
    /// Reed formant filter state.
    reed_bp: Biquad,
}

impl Default for PipeVoice {
    fn default() -> Self {
        Self {
            active: false,
            held: false,
            sustained: false,
            note: 60,
            age: 0,
            vel: 0.0,
            env: 0.0,
            chiff_env: 0.0,
            chiff_phase: 0.0,
            rank_phase: [0.0; 5],
            mix_fifth_phase: 0.0,
            note_bend_st: 0.0,
            poly_press: 0.0,
            chiff_bp: Biquad::bypass(),
            reed_bp: Biquad::bypass(),
        }
    }
}

// ---------------------------------------------------------------------------
// Physical Dual-Rotor Doppler Rotary Speaker (Leslie 122 physics)
// ---------------------------------------------------------------------------

struct RotarySpeaker {
    fs: f64,
    /// 800 Hz crossover filters (two cascaded 2nd-order Butterworth sections -> LR4-like split).
    xo_lp1: Biquad,
    xo_lp2: Biquad,
    xo_hp1: Biquad,
    xo_hp2: Biquad,

    /// Spinning treble horn & bass drum angular positions (radians) and rates (Hz).
    horn_phase: f64,
    horn_rate_hz: f64,
    drum_phase: f64,
    drum_rate_hz: f64,

    /// Belt wobble LFO phase (only active when worn).
    belt_phase: f64,

    /// Stereo Doppler delay lines for treble horn and bass drum.
    horn_dl_l: DelayLine,
    horn_dl_r: DelayLine,
    drum_dl_l: DelayLine,
    drum_dl_r: DelayLine,

    /// Directional occlusion lowpass filters for horn L/R and drum L/R.
    horn_lp_l: OnePole,
    horn_lp_r: OnePole,
    drum_lp_l: OnePole,
    drum_lp_r: OnePole,
    /// Open-back 15" Leslie bass cabinet low-end rolloff (~58 Hz).
    drum_hp: Biquad,
}

impl RotarySpeaker {
    fn new(fs: f64) -> Self {
        let dl_len = ((fs * 0.020) as usize).max(256);
        let mut s = Self {
            fs,
            xo_lp1: Biquad::lowpass(fs, 800.0, 0.7071),
            xo_lp2: Biquad::lowpass(fs, 800.0, 0.7071),
            xo_hp1: Biquad::highpass(fs, 800.0, 0.7071),
            xo_hp2: Biquad::highpass(fs, 800.0, 0.7071),
            horn_phase: 0.0,
            horn_rate_hz: 0.82,
            drum_phase: 1.1,
            drum_rate_hz: 0.72,
            belt_phase: 0.0,
            horn_dl_l: DelayLine::new(dl_len),
            horn_dl_r: DelayLine::new(dl_len),
            drum_dl_l: DelayLine::new(dl_len),
            drum_dl_r: DelayLine::new(dl_len),
            horn_lp_l: OnePole::new(),
            horn_lp_r: OnePole::new(),
            drum_lp_l: OnePole::new(),
            drum_lp_r: OnePole::new(),
            drum_hp: Biquad::highpass(fs, 34.0, 0.7071),
        };
        s.horn_lp_l.set_cutoff(fs, 4500.0);
        s.horn_lp_r.set_cutoff(fs, 4500.0);
        s.drum_lp_l.set_cutoff(fs, 780.0);
        s.drum_lp_r.set_cutoff(fs, 780.0);
        s
    }

    fn reset(&mut self) {
        self.xo_lp1.reset();
        self.xo_lp2.reset();
        self.xo_hp1.reset();
        self.xo_hp2.reset();
        self.horn_dl_l.clear();
        self.horn_dl_r.clear();
        self.drum_dl_l.clear();
        self.drum_dl_r.clear();
        self.horn_lp_l.reset();
        self.horn_lp_r.reset();
        self.drum_lp_l.reset();
        self.drum_lp_r.reset();
        self.drum_hp.reset();
    }

    #[inline]
    fn process(&mut self, mono_in: f64, speed_ctrl: f64, mix: f64, belt_wobble: f64) -> (f64, f64) {
        // Target rotor speeds:
        // < 0.12 => Brake (0 Hz)
        // 0.12..0.55 => Slow / Chorale (0.8 Hz horn, 0.7 Hz drum)
        // >= 0.55 => Fast / Tremolo (6.8 Hz horn, 5.9 Hz drum)
        let (target_horn, target_drum) = if speed_ctrl < 0.12 {
            (0.0, 0.0)
        } else if speed_ctrl < 0.55 {
            (0.84, 0.72)
        } else {
            (6.55, 5.75)
        };

        let dt = 1.0 / self.fs;

        // Realistic motor inertia: treble horn accelerates/decelerates faster than heavy bass drum
        let tau_horn = if target_horn > self.horn_rate_hz { 1.15 } else { 1.65 };
        let tau_drum = if target_drum > self.drum_rate_hz { 3.40 } else { 4.40 };
        self.horn_rate_hz += (target_horn - self.horn_rate_hz) * (dt / tau_horn).min(1.0);
        self.drum_rate_hz += (target_drum - self.drum_rate_hz) * (dt / tau_drum).min(1.0);

        let mut horn_hz = self.horn_rate_hz;
        let mut drum_hz = self.drum_rate_hz;
        if belt_wobble > 0.0 {
            self.belt_phase += TWO_PI * 1.73 * dt;
            if self.belt_phase >= TWO_PI {
                self.belt_phase -= TWO_PI;
            }
            let wob = 1.0 + belt_wobble * 0.06 * self.belt_phase.sin();
            horn_hz *= wob;
            drum_hz *= 1.0 - belt_wobble * 0.05 * (self.belt_phase * 0.71).cos();
        }

        self.horn_phase += TWO_PI * horn_hz * dt;
        if self.horn_phase >= TWO_PI {
            self.horn_phase -= TWO_PI;
        }
        self.drum_phase += TWO_PI * drum_hz * dt;
        if self.drum_phase >= TWO_PI {
            self.drum_phase -= TWO_PI;
        }

        if mix <= 1e-5 {
            return (mono_in, mono_in);
        }

        // Crossover split at ~800 Hz + open-back 15" bass cabinet rolloff
        let low = self.drum_hp.process(self.xo_lp2.process(self.xo_lp1.process(mono_in)));
        let high = self.xo_hp2.process(self.xo_hp1.process(mono_in));

        // Write into Doppler delay lines
        self.horn_dl_l.write(high);
        self.horn_dl_r.write(high);
        self.drum_dl_l.write(low);
        self.drum_dl_r.write(low);

        // Stereo virtual microphones positioned at ±45 degrees (90 deg separation)
        let theta_hl = self.horn_phase - 0.25 * PI;
        let theta_hr = self.horn_phase + 0.25 * PI;
        let theta_dl = self.drum_phase - 0.30 * PI;
        let theta_dr = self.drum_phase + 0.30 * PI;

        // Physical Doppler delay: base 2.8 ms ± (R / c) where R_horn ≈ 0.18 m, c = 343 m/s => ±0.52 ms
        let base_h = 0.0028 * self.fs;
        let depth_h = 0.00058 * self.fs;
        let d_hl = (base_h + depth_h * theta_hl.cos()).max(2.0);
        let d_hr = (base_h + depth_h * theta_hr.cos()).max(2.0);

        let base_d = 0.0032 * self.fs;
        let depth_d = 0.00038 * self.fs;
        let d_dl = (base_d + depth_d * theta_dl.cos()).max(2.0);
        let d_dr = (base_d + depth_d * theta_dr.cos()).max(2.0);

        let h_l_raw = self.horn_dl_l.read_cubic(d_hl);
        let h_r_raw = self.horn_dl_r.read_cubic(d_hr);
        let b_l_raw = self.drum_dl_l.read_cubic(d_dl);
        let b_r_raw = self.drum_dl_r.read_cubic(d_dr);

        // Directional horn occlusion filter + cardioid-like directivity gain
        let dir_hl = 0.5 + 0.5 * theta_hl.sin(); // 0 (away) .. 1 (toward mic L)
        let dir_hr = 0.5 + 0.5 * theta_hr.sin();
        self.horn_lp_l.set_cutoff(self.fs, 1750.0 + 7200.0 * dir_hl * dir_hl);
        self.horn_lp_r.set_cutoff(self.fs, 1750.0 + 7200.0 * dir_hr * dir_hr);
        let h_l = self.horn_lp_l.process(h_l_raw) * (0.42 + 0.54 * dir_hl);
        let h_r = self.horn_lp_r.process(h_r_raw) * (0.42 + 0.54 * dir_hr);

        // Bass drum directional baffle modulation (preserves woody 200-500 Hz warmth)
        let dir_dl = 0.5 + 0.5 * theta_dl.sin();
        let dir_dr = 0.5 + 0.5 * theta_dr.sin();
        self.drum_lp_l.set_cutoff(self.fs, 700.0 + 720.0 * dir_dl);
        self.drum_lp_r.set_cutoff(self.fs, 700.0 + 720.0 * dir_dr);
        let b_l = self.drum_lp_l.process(b_l_raw) * (0.86 + 0.36 * dir_dl);
        let b_r = self.drum_lp_r.process(b_r_raw) * (0.86 + 0.36 * dir_dr);

        // Subtle cabinet cross-bleed so stereo image stays cohesive
        let wet_l = (h_l + b_l) * 0.90 + (h_r + b_r) * 0.14;
        let wet_r = (h_r + b_r) * 0.90 + (h_l + b_l) * 0.14;

        let dry = 1.0 - mix;
        (mono_in * dry + wet_l * mix, mono_in * dry + wet_r * mix)
    }
}

// ---------------------------------------------------------------------------
// Scanner Vibrato / Chorus (classic LC delay-line phase scanner)
// ---------------------------------------------------------------------------

struct ScannerVibrato {
    fs: f64,
    delay: DelayLine,
    lfo_phase: f64,
}

impl ScannerVibrato {
    fn new(fs: f64) -> Self {
        let len = ((fs * 0.015) as usize).max(128);
        Self {
            fs,
            delay: DelayLine::new(len),
            lfo_phase: 0.0,
        }
    }

    fn reset(&mut self) {
        self.delay.clear();
    }

    #[inline]
    fn process(&mut self, x: f64, amount: f64) -> f64 {
        self.delay.write(x);
        // Classic Hammond scanner runs at ~6.88 Hz
        self.lfo_phase += TWO_PI * 6.88 / self.fs;
        if self.lfo_phase >= TWO_PI {
            self.lfo_phase -= TWO_PI;
        }
        if amount <= 1e-5 {
            return x;
        }
        // Smoothly morph from C1/C2 chorus (0..0.65) to lush C3/V3 vibrato-chorus (0.65..1.0)
        let depth_ms = 0.25 + 1.15 * amount;
        let base_ms = 1.65;
        let mod_tri = self.lfo_phase.sin();
        let d_samp = ((base_ms + depth_ms * 0.5 * mod_tri) * 0.001 * self.fs).max(2.0);
        let delayed = self.delay.read_cubic(d_samp);
        let wet = (0.35 + 0.55 * amount).min(0.90);
        let dry = 1.0 - 0.5 * wet;
        x * dry + delayed * wet
    }
}

// ---------------------------------------------------------------------------
// Main OrganSynth
// ---------------------------------------------------------------------------

pub struct OrganSynth {
    kind: OrganKind,
    fs: f64,
    seed: u64,

    /// Normalized 0..1 control values (exact round-trip storage).
    ctrl: [f64; NUM_CONTROLS],

    /// Tuning & MIDI performance state.
    a4_hz: f64,
    micro_cents: [f64; 12],
    pitch_bend_norm: f64, // -1..+1
    bend_range_st: f64,
    channel_press: f64,
    sustain_down: bool,

    /// Physical wear state.
    wear: Wear,

    /// Smoothed swell pedal (avoids zipper noise).
    swell_smooth: f64,

    // --- Tonewheel generator state ---
    tw_phase: [f64; NUM_TONEWHEELS],
    tw_out: [f64; NUM_TONEWHEELS],
    tw_keys: Box<[TonewheelKey; 128]>,
    tw_held_count: usize,
    /// Single-trigger harmonic percussion state.
    perc_env: f64,
    perc_wheel_2nd: usize,
    perc_wheel_3rd: usize,
    /// Key-click bandpass filter.
    click_bp: Biquad,
    /// 60 Hz motor hum phase (only audible when worn).
    hum_phase: f64,

    // --- Pipe organ state ---
    pipe_voices: [PipeVoice; MAX_PIPE_VOICES],
    pipe_age_counter: u64,
    /// Shared bellows / wind-chest air pressure (1.0 nominal; dips on big chord attacks).
    chest_pressure: f64,
    /// Subtle windchest organic pitch/amp drift LFO phase (measured ~0.37 cents std).
    wind_drift_phase: f64,
    /// Subtle continuous flue mouth-jet air breath highpass filter.
    pipe_air_hp: Biquad,
    /// Swell shutter lowpass filter.
    swell_lp: OnePole,

    // --- Shared effects & cabinet chain ---
    scanner: ScannerVibrato,
    preamp_dc: DcBlocker,
    cab_warm_lp: OnePole,
    rotary: RotarySpeaker,
    reverb: StageAmbience,
    out_dc_l: DcBlocker,
    out_dc_r: DcBlocker,
    rng: Rng,
    pink: PinkNoise,
}

impl OrganSynth {
    pub fn new(kind: OrganKind, fs: f64, seed: u64) -> Self {
        let fs = fs.max(8_000.0);
        let ctrl = default_controls(kind);

        let mut rng = Rng::new(seed ^ 0x4F52_4741_4E5F_0001);
        let mut tw_phase = [0.0; NUM_TONEWHEELS];
        for p in &mut tw_phase {
            *p = rng.next_unipolar() * TWO_PI;
        }

        let mut swell_lp = OnePole::new();
        swell_lp.set_cutoff(fs, 12_000.0);

        let mut cab_warm_lp = OnePole::new();
        cab_warm_lp.set_cutoff(fs, if kind == OrganKind::TonewheelOrgan { 8200.0 } else { 15_500.0 });

        let mut reverb = StageAmbience::new(fs);
        configure_reverb(&mut reverb, kind, ctrl[Ctrl::Room as usize]);

        Self {
            kind,
            fs,
            seed,
            ctrl,
            a4_hz: 440.0,
            micro_cents: [0.0; 12],
            pitch_bend_norm: 0.0,
            bend_range_st: 2.0,
            channel_press: 0.0,
            sustain_down: false,
            wear: Wear::default(),
            swell_smooth: ctrl[Ctrl::Expression as usize],
            tw_phase,
            tw_out: [0.0; NUM_TONEWHEELS],
            tw_keys: Box::new([TonewheelKey::default(); 128]),
            tw_held_count: 0,
            perc_env: 0.0,
            perc_wheel_2nd: 48,
            perc_wheel_3rd: 55,
            click_bp: Biquad::bandpass_peak(fs, 3600.0, 1.4),
            hum_phase: 0.0,
            pipe_voices: [PipeVoice::default(); MAX_PIPE_VOICES],
            pipe_age_counter: 0,
            chest_pressure: 1.0,
            wind_drift_phase: 0.0,
            pipe_air_hp: Biquad::highpass(fs, 4200.0, 0.7071),
            swell_lp,
            scanner: ScannerVibrato::new(fs),
            preamp_dc: DcBlocker::new(fs, 18.0),
            cab_warm_lp,
            rotary: RotarySpeaker::new(fs),
            reverb,
            out_dc_l: DcBlocker::new(fs, 14.0),
            out_dc_r: DcBlocker::new(fs, 14.0),
            rng,
            pink: PinkNoise::new(seed ^ 0x5049_5045_0002),
        }
    }

    pub fn kind(&self) -> OrganKind {
        self.kind
    }

    /// Map a MIDI note + drawbar semitone offset into a tonewheel index `0..91`
    /// using authentic upper- and lower-octave foldback.
    #[inline]
    fn foldback_wheel(midi_note: i32, offset: i32) -> usize {
        let mut w = (midi_note + offset) - TW_BASE_MIDI;
        while w >= NUM_TONEWHEELS as i32 {
            w -= 12;
        }
        while w < 0 {
            w += 12;
        }
        w as usize
    }

    /// Compute the 9 drawbar levels from the 4 musical drawbar macro controls.
    #[inline]
    fn drawbar_levels(&self) -> [f64; 9] {
        let sub = self.ctrl[Ctrl::DrawbarSub as usize];
        let fund = self.ctrl[Ctrl::DrawbarFund as usize];
        let upper = self.ctrl[Ctrl::DrawbarUpper as usize];
        let fifth = self.ctrl[Ctrl::DrawbarFifth as usize];
        [
            sub,                           // 0: 16'
            fifth * 0.90,                  // 1: 5-1/3'
            fund,                          // 2: 8'
            upper * 0.94,                  // 3: 4'
            fifth * 0.80,                  // 4: 2-2/3'
            upper * 0.78,                  // 5: 2'
            (upper * 0.42 + fifth * 0.36), // 6: 1-3/5'
            (fifth * 0.46 + upper * 0.28), // 7: 1-1/3'
            upper * 0.56,                  // 8: 1'
        ]
    }

    /// Pitch ratio for global A4 tuning, pitch bend, micro-tuning, and optional wear detune.
    #[inline]
    fn note_freq_hz(&self, midi_note: f64, pitch_class: usize, extra_cents: f64) -> f64 {
        let bend_st = self.pitch_bend_norm * self.bend_range_st;
        let total_cents = self.micro_cents[pitch_class] + extra_cents;
        let base = midi_to_hz(midi_note + bend_st + total_cents / 100.0);
        base * (self.a4_hz / 440.0)
    }

    /// Render stereo audio into `out_l` and `out_r` (overwriting both buffers).
    pub fn render_stereo(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        let n = out_l.len().min(out_r.len());
        if n == 0 {
            return;
        }

        let mint = self.wear.is_mint();
        let w_tune = if mint { 0.0 } else { self.wear.level(W::Tuning) };
        let w_exc = if mint { 0.0 } else { self.wear.level(W::Exciter) };
        let w_loss = if mint { 0.0 } else { self.wear.level(W::Loss) };
        let w_noise = if mint { 0.0 } else { self.wear.level(W::Noise) };
        let w_struct = if mint { 0.0 } else { self.wear.level(W::Structure) };

        let expr_target = (self.ctrl[Ctrl::Expression as usize] + 0.18 * self.channel_press).clamp(0.0, 1.0);
        let rot_speed = self.ctrl[Ctrl::RotarySpeed as usize];
        let rot_mix = self.ctrl[Ctrl::RotaryMix as usize];
        let drive = self.ctrl[Ctrl::Drive as usize];
        let perc_ctrl = self.ctrl[Ctrl::Percussion as usize];
        let click_ctrl = self.ctrl[Ctrl::KeyClick as usize];
        let vib_ctrl = self.ctrl[Ctrl::VibratoChorus as usize];
        let chiff_ctrl = self.ctrl[Ctrl::Chiff as usize];
        let vol = self.ctrl[Ctrl::Volume as usize];

        let drawbars = self.drawbar_levels();
        let dt = 1.0 / self.fs;
        let swell_coeff = 1.0 - (-dt / 0.015).exp();

        // Precompute per-wheel frequency increments for this block (TonewheelOrgan)
        let mut tw_inc = [0.0_f64; NUM_TONEWHEELS];
        if self.kind == OrganKind::TonewheelOrgan {
            for w in 0..NUM_TONEWHEELS {
                let midi = TW_BASE_MIDI + w as i32;
                let pc = (midi.rem_euclid(12)) as usize;
                let mut cents = TONEWHEEL_GEAR_CENTS[pc];
                if !mint && w_tune > 0.0 {
                    // Aged gear train + bearing drag: slight deterministic pitch drift per wheel
                    cents += w_tune * 9.5 * self.wear.part_gauss(w as u32, 0x101);
                }
                let f = self.note_freq_hz(midi as f64, pc, cents);
                tw_inc[w] = (TWO_PI * f * dt).min(PI * 0.94);
            }
        }

        // Contact rise/fall smoothing coefficients (~1.1 ms)
        let contact_attack = 1.0 - (-dt / 0.0011).exp();
        let contact_release = 1.0 - (-dt / 0.0045).exp();
        let click_decay = (-dt / 0.0022).exp();
        // Percussion decay: fast (~0.24s) to medium-slow (~0.62s)
        let perc_tau = 0.22 + 0.42 * perc_ctrl;
        let perc_decay = (-dt / perc_tau).exp();

        // Update warm cabinet lowpass (slight HF loss with wear)
        let base_cab_fc = if self.kind == OrganKind::TonewheelOrgan { 8200.0 } else { 15_500.0 };
        let cab_fc = if mint {
            base_cab_fc
        } else {
            base_cab_fc * (1.0 - 0.32 * w_loss)
        };
        self.cab_warm_lp.set_cutoff(self.fs, cab_fc);

        for i in 0..n {
            self.swell_smooth += (expr_target - self.swell_smooth) * swell_coeff;

            let raw_mono = match self.kind {
                OrganKind::TonewheelOrgan => self.step_tonewheel(
                    &tw_inc,
                    &drawbars,
                    contact_attack,
                    contact_release,
                    click_decay,
                    perc_ctrl,
                    perc_decay,
                    click_ctrl,
                    mint,
                    w_exc,
                    w_loss,
                    w_noise,
                    w_struct,
                ),
                OrganKind::PipeOrgan => self.step_pipe_organ(
                    &drawbars,
                    chiff_ctrl,
                    dt,
                    mint,
                    w_tune,
                    w_exc,
                    w_loss,
                    w_noise,
                ),
            };

            // Scanner vibrato / chorus
            let scanned = self.scanner.process(raw_mono, vib_ctrl);

            // Swell pedal contour (gain + tonal warmth)
            let swell_gain = 0.16 + 0.84 * self.swell_smooth * self.swell_smooth.sqrt();
            let swell_fc = if self.kind == OrganKind::PipeOrgan {
                1100.0 + 13_500.0 * self.swell_smooth * self.swell_smooth
            } else {
                2400.0 + 9_600.0 * self.swell_smooth
            };
            self.swell_lp.set_cutoff(self.fs, swell_fc);
            let swelled = self.swell_lp.process(scanned * swell_gain);

            // Warm asymmetric tube-preamp overdrive
            let pre_drive = drive + if mint { 0.0 } else { 0.28 * w_exc + 0.15 * w_struct };
            let driven = if pre_drive > 1e-4 {
                let g = 1.0 + pre_drive * 5.2;
                let x = swelled * g;
                // Asymmetric 12AU7 / 6550 soft saturation (even + odd harmonics)
                let bias = 0.12 * pre_drive;
                let y = ((x + bias).tanh() - bias.tanh()) / (1.0 + 0.48 * pre_drive);
                self.preamp_dc.process(y)
            } else {
                self.preamp_dc.process(swelled)
            };

            let cab_tone = self.cab_warm_lp.process(driven);

            // Physical Dual-Rotor Doppler Rotary Speaker
            let belt_wobble = if mint { 0.0 } else { 0.65 * w_noise + 0.55 * w_struct };
            let (rot_l, rot_r) = self.rotary.process(cab_tone, rot_speed, rot_mix, belt_wobble);

            // Stage / Cathedral Ambience
            let (amb_l, amb_r) = self.reverb.process_stereo(rot_l, rot_r);

            // Master volume + DC block + soft safety ceiling in [-1, 1]
            let gain = vol * 1.15;
            let fl = soft_limit(self.out_dc_l.process(amb_l * gain));
            let fr = soft_limit(self.out_dc_r.process(amb_r * gain));

            out_l[i] = fl as f32;
            out_r[i] = fr as f32;
        }
    }

    #[allow(clippy::too_many_arguments)]
    #[inline]
    fn step_tonewheel(
        &mut self,
        tw_inc: &[f64; NUM_TONEWHEELS],
        drawbars: &[f64; 9],
        contact_attack: f64,
        contact_release: f64,
        click_decay: f64,
        perc_ctrl: f64,
        perc_decay: f64,
        click_ctrl: f64,
        mint: bool,
        w_exc: f64,
        w_loss: f64,
        w_noise: f64,
        w_struct: f64,
    ) -> f64 {
        // 1. Advance all 91 continuously spinning phase-locked tonewheels
        for w in 0..NUM_TONEWHEELS {
            let mut p = self.tw_phase[w] + tw_inc[w];
            if p >= TWO_PI {
                p -= TWO_PI;
            }
            self.tw_phase[w] = p;
            let s = p.sin();
            // Bass wheels 0..12 have slightly richer magnetic pickup waveform (complex tonewheels)
            let sample = if w < 12 {
                s + 0.08 * (3.0 * p).sin()
            } else {
                s + 0.015 * (3.0 * p).sin()
            };
            self.tw_out[w] = sample;
        }

        // 2. Sum active keys across their 9 drawbar busbar contacts
        let mut bus_sum = 0.0;
        let mut click_raw = 0.0;
        let mut active_energy = 0.0;

        for note in 0..128usize {
            let k = &mut self.tw_keys[note];
            if !k.active {
                continue;
            }

            let target = if k.held || k.sustained { 1.0 } else { 0.0 };
            let mut key_sum = 0.0;
            let mut max_env = 0.0_f64;

            // Optional per-key pitch bend offset (MPE)
            let bend_semi = k.note_bend_st.round() as i32;

            for db in 0..9 {
                let db_lvl = drawbars[db];
                if k.contact_delay[db] > 0.0 && target > 0.5 {
                    k.contact_delay[db] -= 1.0;
                } else {
                    let rate = if target > k.contact_env[db] {
                        contact_attack
                    } else {
                        contact_release
                    };
                    k.contact_env[db] += (target - k.contact_env[db]) * rate;
                }
                let env = k.contact_env[db];
                if env > max_env {
                    max_env = env;
                }
                if env > 1e-6 && db_lvl > 1e-6 {
                    let w_idx = Self::foldback_wheel(note as i32 + bend_semi, DRAWBAR_OFFSETS[db]);
                    let mut wheel_sig = self.tw_out[w_idx];

                    // Authentic adjacent-wheel & same-shaft magnetic crosstalk (generator leakage)
                    let leak = if mint {
                        0.008
                    } else {
                        0.008 + 0.028 * w_noise + 0.018 * w_struct
                    };
                    let nbr_oct = (w_idx + 12).min(NUM_TONEWHEELS - 1);
                    let nbr_shaft = if w_idx + 48 < NUM_TONEWHEELS { w_idx + 48 } else { w_idx.saturating_sub(48) };
                    wheel_sig += self.tw_out[nbr_oct] * leak + self.tw_out[nbr_shaft] * (leak * 0.45);

                    // Aged contact resistance variance (deterministic per key + drawbar)
                    let contact_gain = if mint {
                        1.0
                    } else {
                        let v = 1.0 - 0.18 * w_loss * (0.5 + 0.5 * self.wear.part(note as u32, 0x200 + db as u32));
                        v.max(0.55)
                    };

                    key_sum += wheel_sig * env * db_lvl * contact_gain;
                }
            }

            // Key-click arc transient
            if k.click_env > 1e-5 {
                let dirt = if mint { 1.0 } else { 1.0 + 1.4 * w_exc + 0.9 * w_noise };
                click_raw += k.click_env * self.rng.next_bipolar() * dirt;
                k.click_env *= click_decay;
            } else {
                k.click_env = 0.0;
            }

            // Subtle poly-pressure expression
            let key_gain = 1.0 + 0.15 * k.poly_press;
            bus_sum += key_sum * key_gain;
            active_energy += max_env;

            if target == 0.0 && max_env < 1e-5 && k.click_env == 0.0 {
                k.active = false;
                k.contact_env = [0.0; 9];
            }
        }

        // 3. Single-trigger 2nd / 3rd harmonic percussion from phase-locked tonewheels
        let mut perc_sig = 0.0;
        if self.perc_env > 1e-5 && perc_ctrl > 1e-4 {
            let p2 = self.tw_out[self.perc_wheel_2nd];
            let p3 = self.tw_out[self.perc_wheel_3rd];
            let blend_3rd = ((perc_ctrl - 0.35) / 0.65).clamp(0.0, 1.0);
            let perc_lvl = (perc_ctrl * 1.4).min(1.0) * 0.65;
            perc_sig = (p2 * (1.0 - 0.55 * blend_3rd) + p3 * (0.85 * blend_3rd)) * self.perc_env * perc_lvl;
            self.perc_env *= perc_decay;
        } else {
            self.perc_env = 0.0;
        }

        // 4. Bandpass-shaped key click (3.6 kHz palladium contact arc + crisp HF transient)
        let click_shaped = (self.click_bp.process(click_raw) * 0.80 + click_raw * 0.22) * click_ctrl * 0.44;

        // 5. Gentle generator hum & background leakage when worn (zero when mint!)
        let hum = if !mint && (w_noise > 0.0 || w_struct > 0.0) && active_energy > 0.01 {
            self.hum_phase += TWO_PI * 60.0 / self.fs;
            if self.hum_phase >= TWO_PI {
                self.hum_phase -= TWO_PI;
            }
            let h = self.hum_phase.sin() * 0.6 + (2.0 * self.hum_phase).sin() * 0.4;
            h * (0.008 * w_noise + 0.005 * w_struct) * active_energy.min(1.0)
        } else {
            0.0
        };

        // Soft bus compression (real matching transformer gently compresses huge chords)
        let raw = bus_sum * 0.145 + perc_sig * 0.32 + click_shaped + hum;
        raw / (1.0 + 0.18 * raw.abs())
    }

    #[allow(clippy::too_many_arguments)]
    #[inline]
    fn step_pipe_organ(
        &mut self,
        drawbars: &[f64; 9],
        chiff_ctrl: f64,
        dt: f64,
        mint: bool,
        w_tune: f64,
        w_exc: f64,
        w_loss: f64,
        w_noise: f64,
    ) -> f64 {
        // Map the 4 drawbar macro controls onto the 5 cathedral pipe ranks
        let r_sub16 = drawbars[0];                                  // 16' Subbass
        let r_prin8 = drawbars[2];                                  // 8' Principal
        let r_oct4 = drawbars[3];                                   // 4' Octave
        let r_mix2 = (drawbars[5] + drawbars[8]) * 0.65;            // 2' Mixture
        let r_reed8 = (drawbars[1] + drawbars[4]) * 0.55;           // 8' Trompette Reed

        let mut total_air_demand = 0.0;
        for v in &self.pipe_voices {
            if v.active {
                // Larger/lower pipes consume more wind-chest air
                let pipe_weight = ((84.0 - v.note as f64) / 48.0).clamp(0.25, 1.5);
                total_air_demand += v.env * pipe_weight;
            }
        }

        // Shared bellows / wind-chest pressure ODE:
        // Heavy chords dip chest pressure slightly, then bellows reservoir recovers.
        let sag_depth = if mint { 0.012 } else { 0.012 + 0.032 * w_loss };
        let target_pressure = (1.0 - sag_depth * (total_air_demand * 0.22).min(1.8)).clamp(0.86, 1.0);
        let p_tau = if target_pressure < self.chest_pressure { 0.045 } else { 0.24 };
        self.chest_pressure += (target_pressure - self.chest_pressure) * (dt / p_tau).min(1.0);

        // Wind-chest sag + subtle organic bellows micro-drift (measured ~0.37 cents std in VCSL)
        self.wind_drift_phase += TWO_PI * 0.73 * dt;
        if self.wind_drift_phase >= TWO_PI {
            self.wind_drift_phase -= TWO_PI;
        }
        let drift_cents = 0.42 * self.wind_drift_phase.sin()
            + 0.22 * (self.wind_drift_phase * 1.63).cos();
        let drift_amp = 1.0 + 0.014 * (self.wind_drift_phase * 1.19).sin();
        let pressure_cents = (self.chest_pressure - 1.0) * 240.0 + drift_cents;
        let pressure_amp = (0.5 + 0.5 * self.chest_pressure) * drift_amp;

        let mut mix = 0.0;
        let pink_n = self.pink.next();
        let flue_air = self.pipe_air_hp.process(pink_n);

        for i in 0..MAX_PIPE_VOICES {
            if !self.pipe_voices[i].active {
                continue;
            }

            let note = self.pipe_voices[i].note;
            let pc = (note % 12) as usize;
            let held = self.pipe_voices[i].held || self.pipe_voices[i].sustained;

            // Pipe speech attack/release: low pipes speak slightly slower than treble pipes
            let len_scale = ((88.0 - note as f64) / 52.0).clamp(0.35, 1.6);
            let atk_tau = 0.014 * len_scale;
            let rel_tau = 0.045 * len_scale;
            let target = if held { 1.0 } else { 0.0 };
            let tau = if target > self.pipe_voices[i].env { atk_tau } else { rel_tau };
            self.pipe_voices[i].env += (target - self.pipe_voices[i].env) * (1.0 - (-dt / tau).exp());

            // Wear: per-pipe tuning drift (deterministic per MIDI note)
            let wear_cents = if mint {
                0.0
            } else {
                w_tune * 14.0 * self.wear.part_gauss(note as u32, 0x303)
            };

            let f0 = self.note_freq_hz(
                note as f64 + self.pipe_voices[i].note_bend_st,
                pc,
                pressure_cents + wear_cents,
            );

            let v = &mut self.pipe_voices[i];
            let mut voice_sum = 0.0;

            // Rank 0: 16' Subbass (stopped wooden flue — fundamental + soft 3rd harmonic)
            if r_sub16 > 1e-4 {
                let inc = (TWO_PI * (f0 * 0.5) * dt).min(PI * 0.92);
                v.rank_phase[0] = (v.rank_phase[0] + inc) % TWO_PI;
                let p = v.rank_phase[0];
                let s = p.sin() + 0.16 * (3.0 * p).sin() + 0.06 * (5.0 * p).sin();
                voice_sum += s * r_sub16 * 0.36;
            }

            // Rank 1: 8' Principal (open cylindrical metal diapason — calibrated to VCSL cathedral organ)
            let nyq = self.fs * 0.44;
            if r_prin8 > 1e-4 {
                let inc = (TWO_PI * f0 * dt).min(PI * 0.92);
                v.rank_phase[1] = (v.rank_phase[1] + inc) % TWO_PI;
                let p = v.rank_phase[1];
                let mut s = p.sin()
                    + 0.82 * (2.0 * p).sin()
                    + 0.44 * (3.0 * p).sin()
                    + 0.48 * (4.0 * p).sin();
                if f0 * 5.0 < nyq {
                    s += 0.22 * (5.0 * p).sin();
                }
                if f0 * 6.0 < nyq {
                    s += 0.28 * (6.0 * p).sin();
                }
                if f0 * 8.0 < nyq {
                    s += 0.18 * (8.0 * p).sin();
                }
                if f0 * 10.0 < nyq {
                    s += 0.09 * (10.0 * p).sin();
                }
                if f0 * 12.0 < nyq {
                    s += 0.06 * (12.0 * p).sin();
                }
                voice_sum += s * r_prin8 * 0.46;
            }

            // Rank 2: 4' Octave (bright open metal flue, slight natural chorus detune +0.4 cents)
            if r_oct4 > 1e-4 {
                let f4 = f0 * 2.00046;
                let inc = (TWO_PI * f4 * dt).min(PI * 0.92);
                v.rank_phase[2] = (v.rank_phase[2] + inc) % TWO_PI;
                let p = v.rank_phase[2];
                let mut s = p.sin() + 0.56 * (2.0 * p).sin() + 0.30 * (3.0 * p).sin();
                if f4 * 4.0 < nyq {
                    s += 0.22 * (4.0 * p).sin();
                }
                if f4 * 6.0 < nyq {
                    s += 0.12 * (6.0 * p).sin();
                }
                if f4 * 8.0 < nyq {
                    s += 0.06 * (8.0 * p).sin();
                }
                voice_sum += s * r_oct4 * 0.42;
            }

            // Rank 3: 2' + IV-Rank Cathedral Mixture (2', 1-1/3', 1', 2/3' with authentic break-back)
            if r_mix2 > 1e-4 {
                let mut f_m2 = f0 * 3.9988;
                while f_m2 > 5200.0 {
                    f_m2 *= 0.5;
                }
                let mut f_m5 = f0 * 6.0012;
                while f_m5 > 6200.0 {
                    f_m5 *= 0.5;
                }
                let inc2 = (TWO_PI * f_m2 * dt).min(PI * 0.92);
                v.rank_phase[3] = (v.rank_phase[3] + inc2) % TWO_PI;
                let inc5 = (TWO_PI * f_m5 * dt).min(PI * 0.92);
                v.mix_fifth_phase = (v.mix_fifth_phase + inc5) % TWO_PI;
                let p2 = v.rank_phase[3];
                let p5 = v.mix_fifth_phase;
                let mut s = p2.sin() * 0.72 + p5.sin() * 0.52;
                if f_m2 * 2.0 < nyq {
                    s += (2.0 * p2).sin() * 0.48; // 1' Super-mixture
                }
                if f_m5 * 2.0 < nyq {
                    s += (2.0 * p5).sin() * 0.34; // 2/3' Cymbal/Scharf
                }
                if f_m2 * 3.0 < nyq {
                    s += (3.0 * p2).sin() * 0.22;
                }
                voice_sum += s * r_mix2 * 0.42;
            }

            // Rank 4: 8' Trompette Reed (beating brass reed wave shaped through horn formant)
            if r_reed8 > 1e-4 {
                let f_r = f0 * 0.9997;
                let inc = (TWO_PI * f_r * dt).min(PI * 0.92);
                v.rank_phase[4] = (v.rank_phase[4] + inc) % TWO_PI;
                let p = v.rank_phase[4];
                let mut raw_reed = p.sin()
                    + 0.72 * (2.0 * p).sin()
                    + 0.58 * (3.0 * p).sin()
                    + 0.46 * (4.0 * p).sin();
                if f_r * 5.0 < nyq {
                    raw_reed += 0.36 * (5.0 * p).sin();
                }
                if f_r * 6.0 < nyq {
                    raw_reed += 0.28 * (6.0 * p).sin();
                }
                if f_r * 8.0 < nyq {
                    raw_reed += 0.18 * (8.0 * p).sin();
                }
                if f_r * 10.0 < nyq {
                    raw_reed += 0.11 * (10.0 * p).sin();
                }
                let shaped = v.reed_bp.process(raw_reed);
                voice_sum += (raw_reed * 0.32 + shaped * 0.68) * r_reed8 * 0.34;
            }

            // Authentic mouth-jet CHIFF attack transient (edge-tone overblow + turbulent air jet)
            let mut chiff_sig = 0.0;
            if v.chiff_env > 1e-4 && chiff_ctrl > 1e-4 {
                let chiff_inc = (TWO_PI * (f0 * 2.98) * dt).min(PI * 0.92);
                v.chiff_phase = (v.chiff_phase + chiff_inc) % TWO_PI;
                let jet_noise = v.chiff_bp.process(pink_n);
                let chiff_boost = if mint { 1.0 } else { 1.0 + 0.75 * w_exc };
                chiff_sig = (v.chiff_phase.sin() * 0.38 + jet_noise * 1.45)
                    * v.chiff_env
                    * chiff_ctrl
                    * chiff_boost
                    * 0.52;
                let chiff_tau = 0.022 * len_scale;
                v.chiff_env *= (-dt / chiff_tau).exp();
            } else {
                v.chiff_env = 0.0;
            }

            // Subtle continuous flue mouth-jet air breath (~-42 dB) + extra hiss when worn
            let base_air = flue_air * 0.026 * v.env;
            let wind_hiss = if !mint && w_noise > 0.0 {
                base_air + pink_n * 0.018 * w_noise * v.env
            } else {
                base_air
            };

            let gain = (0.75 + 0.25 * v.vel) * (1.0 + 0.15 * v.poly_press) * pressure_amp;
            mix += (voice_sum * v.env + chiff_sig + wind_hiss) * gain;

            if !held && v.env < 1e-4 && v.chiff_env == 0.0 {
                v.active = false;
                v.env = 0.0;
            }
        }

        let out = mix * 0.24;
        out / (1.0 + 0.16 * out.abs())
    }
}

// ---------------------------------------------------------------------------
// PmsInstrument implementation
// ---------------------------------------------------------------------------

impl PmsInstrument for OrganSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        if velocity == 0 {
            self.note_off(note);
            return;
        }
        let vel = (velocity as f64 / 127.0).clamp(0.05, 1.0);
        let mint = self.wear.is_mint();
        let w_exc = if mint { 0.0 } else { self.wear.level(W::Exciter) };

        match self.kind {
            OrganKind::TonewheelOrgan => {
                // Single-trigger percussion: fires only when no keys are currently held
                let fresh_phrase = self.tw_held_count == 0;

                let k = &mut self.tw_keys[note as usize];
                if !k.held {
                    self.tw_held_count += 1;
                }
                k.held = true;
                k.sustained = false;
                k.vel = vel;
                k.active = true;

                // Velocity-scaled contact stagger across the 9 busbar contacts
                let vel_speed = 1.35 - 0.65 * vel;
                for db in 0..9 {
                    let jitter = if mint {
                        0.0
                    } else {
                        0.45 * w_exc * (0.5 + 0.5 * self.wear.part(note as u32, 0x400 + db as u32))
                    };
                    let ms = (CONTACT_STAGGER_MS[db] * vel_speed + jitter).max(0.0);
                    k.contact_delay[db] = ms * 0.001 * self.fs;
                }
                k.click_env = 0.45 + 0.55 * vel;

                if fresh_phrase && self.ctrl[Ctrl::Percussion as usize] > 1e-4 {
                    self.perc_env = 1.0;
                    self.perc_wheel_2nd = Self::foldback_wheel(note as i32, 12);
                    self.perc_wheel_3rd = Self::foldback_wheel(note as i32, 19);
                }
            }
            OrganKind::PipeOrgan => {
                self.pipe_age_counter += 1;
                // Reuse existing voice for same note, or free slot, or steal oldest voice
                let slot = self
                    .pipe_voices
                    .iter()
                    .position(|v| v.active && v.note == note)
                    .or_else(|| self.pipe_voices.iter().position(|v| !v.active))
                    .unwrap_or_else(|| {
                        self.pipe_voices
                            .iter()
                            .enumerate()
                            .min_by_key(|(_, v)| v.age)
                            .map(|(idx, _)| idx)
                            .unwrap_or(0)
                    });

                let f0 = self.note_freq_hz(note as f64, (note % 12) as usize, 0.0);
                let chiff_fc = (f0 * 3.2).clamp(450.0, self.fs * 0.40);
                let reed_fc = (f0 * 2.8 + 900.0).clamp(600.0, 4200.0);

                let v = &mut self.pipe_voices[slot];
                let was_same_active = v.active && v.note == note;
                v.active = true;
                v.held = true;
                v.sustained = false;
                v.note = note;
                v.age = self.pipe_age_counter;
                v.vel = vel;
                v.chiff_env = 0.55 + 0.45 * vel;
                v.chiff_bp = Biquad::bandpass_peak(self.fs, chiff_fc, 2.8);
                v.reed_bp = Biquad::bandpass_peak(self.fs, reed_fc, 1.3);
                if !was_same_active {
                    v.env = 0.0;
                    v.chiff_phase = 0.0;
                    v.note_bend_st = 0.0;
                    v.poly_press = 0.0;
                    for p in &mut v.rank_phase {
                        *p = self.rng.next_unipolar() * TWO_PI;
                    }
                    v.mix_fifth_phase = self.rng.next_unipolar() * TWO_PI;
                }
            }
        }
    }

    fn note_off(&mut self, note: u8) {
        match self.kind {
            OrganKind::TonewheelOrgan => {
                let k = &mut self.tw_keys[note as usize];
                if k.held {
                    k.held = false;
                    self.tw_held_count = self.tw_held_count.saturating_sub(1);
                    if self.sustain_down {
                        k.sustained = true;
                    } else if self.ctrl[Ctrl::KeyClick as usize] > 1e-4 {
                        // Subtle contact break click on release
                        k.click_env = k.click_env.max(0.22);
                    }
                }
            }
            OrganKind::PipeOrgan => {
                for v in &mut self.pipe_voices {
                    if v.active && v.note == note && v.held {
                        v.held = false;
                        if self.sustain_down {
                            v.sustained = true;
                        }
                    }
                }
            }
        }
    }

    fn control_change(&mut self, cc: u8, value: u8) {
        let norm = (value as f64 / 127.0).clamp(0.0, 1.0);
        match cc {
            64 => {
                let down = value >= 64;
                if self.sustain_down && !down {
                    // Release sustained notes
                    for k in self.tw_keys.iter_mut() {
                        k.sustained = false;
                    }
                    for v in &mut self.pipe_voices {
                        v.sustained = false;
                    }
                }
                self.sustain_down = down;
            }
            120 | 123 => self.panic(),
            _ => {
                if let Some(spec) = CONTROLS.iter().find(|c| c.cc == Some(cc)) {
                    self.set_control(spec.id, norm);
                }
            }
        }
    }

    fn pitch_bend(&mut self, value_14bit: u16) {
        let clamped = value_14bit.min(16383) as f64;
        self.pitch_bend_norm = ((clamped - 8192.0) / 8192.0).clamp(-1.0, 1.0);
    }

    fn set_bend_range(&mut self, semitones: f64) {
        self.bend_range_st = semitones.clamp(0.0, 48.0);
    }

    fn channel_pressure(&mut self, v: f64) {
        self.channel_press = v.clamp(0.0, 1.0);
    }

    fn poly_pressure(&mut self, note: u8, v: f64) {
        let v = v.clamp(0.0, 1.0);
        self.tw_keys[note as usize].poly_press = v;
        for pv in &mut self.pipe_voices {
            if pv.active && pv.note == note {
                pv.poly_press = v;
            }
        }
    }

    fn note_bend(&mut self, note: u8, semitones: f64) {
        let st = semitones.clamp(-48.0, 48.0);
        self.tw_keys[note as usize].note_bend_st = st;
        for pv in &mut self.pipe_voices {
            if pv.active && pv.note == note {
                pv.note_bend_st = st;
            }
        }
    }

    fn controls(&self) -> &'static [ControlSpec] {
        CONTROLS
    }

    fn set_control(&mut self, id: &str, norm: f64) -> bool {
        let Some(idx) = control_index(id) else {
            return false;
        };
        let v = norm.clamp(0.0, 1.0);
        self.ctrl[idx] = v;
        if idx == Ctrl::Room as usize {
            configure_reverb(&mut self.reverb, self.kind, v);
        }
        true
    }

    fn get_control(&self, id: &str) -> Option<f64> {
        control_index(id).map(|idx| self.ctrl[idx])
    }

    fn set_wear(&mut self, wear: Wear) {
        self.wear = wear;
    }

    fn wear(&self) -> Wear {
        self.wear
    }

    fn set_tuning_hz(&mut self, a4: f64) {
        self.a4_hz = a4.clamp(220.0, 880.0);
    }

    fn set_micro_tuning(&mut self, cents: [f64; 12]) {
        self.micro_cents = cents;
    }

    fn panic(&mut self) {
        for k in self.tw_keys.iter_mut() {
            *k = TonewheelKey::default();
        }
        self.tw_held_count = 0;
        self.perc_env = 0.0;
        self.sustain_down = false;
        for v in &mut self.pipe_voices {
            *v = PipeVoice::default();
        }
        self.chest_pressure = 1.0;
        self.wind_drift_phase = 0.0;
        self.pipe_air_hp.reset();
        self.click_bp.reset();
        self.swell_lp.reset();
        self.scanner.reset();
        self.preamp_dc.reset();
        self.cab_warm_lp.reset();
        self.rotary.reset();
        self.out_dc_l.reset();
        self.out_dc_r.reset();
        self.reverb = StageAmbience::new(self.fs);
        configure_reverb(&mut self.reverb, self.kind, self.ctrl[Ctrl::Room as usize]);
        let _ = self.seed;
    }

    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        self.render_stereo(out_l, out_r);
    }
}

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

fn default_controls(kind: OrganKind) -> [f64; NUM_CONTROLS] {
    match kind {
        OrganKind::TonewheelOrgan => {
            let mut c = [0.0; NUM_CONTROLS];
            c[Ctrl::Expression as usize] = 0.85;
            c[Ctrl::RotarySpeed as usize] = 0.30; // Slow (Chorale)
            c[Ctrl::RotaryMix as usize] = 0.85;
            c[Ctrl::Drive as usize] = 0.28;
            c[Ctrl::DrawbarSub as usize] = 0.90;  // Classic 888-ish jazz/rock foundation
            c[Ctrl::DrawbarFund as usize] = 0.95;
            c[Ctrl::DrawbarUpper as usize] = 0.50;
            c[Ctrl::DrawbarFifth as usize] = 0.76;
            c[Ctrl::Percussion as usize] = 0.45;
            c[Ctrl::KeyClick as usize] = 0.62;
            c[Ctrl::VibratoChorus as usize] = 0.30;
            c[Ctrl::Chiff as usize] = 0.0;
            c[Ctrl::Room as usize] = 0.28;
            c[Ctrl::Volume as usize] = 0.82;
            c
        }
        OrganKind::PipeOrgan => {
            let mut c = [0.0; NUM_CONTROLS];
            c[Ctrl::Expression as usize] = 0.90;
            c[Ctrl::RotarySpeed as usize] = 0.0;
            c[Ctrl::RotaryMix as usize] = 0.0;
            c[Ctrl::Drive as usize] = 0.0;
            c[Ctrl::DrawbarSub as usize] = 0.02;  // Great Plenum default (dial up for 16' Subbass)
            c[Ctrl::DrawbarFund as usize] = 0.95; // 8' Principal
            c[Ctrl::DrawbarUpper as usize] = 0.90; // 4' Octave + 2' IV-Rank Mixture
            c[Ctrl::DrawbarFifth as usize] = 0.55; // 8' Trompette Reed + Fifths
            c[Ctrl::Percussion as usize] = 0.0;
            c[Ctrl::KeyClick as usize] = 0.0;
            c[Ctrl::VibratoChorus as usize] = 0.0;
            c[Ctrl::Chiff as usize] = 0.62;
            c[Ctrl::Room as usize] = 0.72;
            c[Ctrl::Volume as usize] = 0.82;
            c
        }
    }
}

fn configure_reverb(reverb: &mut StageAmbience, kind: OrganKind, room: f64) {
    reverb.amount = room.clamp(0.0, 1.0);
    match kind {
        OrganKind::TonewheelOrgan => {
            reverb.room_size = 0.78;
            reverb.damping = 0.55;
            reverb.source_distance = 0.25;
            reverb.mic_spread = 0.82;
        }
        OrganKind::PipeOrgan => {
            reverb.room_size = 1.38;
            reverb.damping = 0.32;
            reverb.source_distance = 0.48;
            reverb.mic_spread = 0.95;
        }
    }
    reverb.update();
}

#[inline]
fn soft_limit(x: f64) -> f64 {
    if x.abs() <= 0.82 {
        x
    } else {
        x.signum() * (0.82 + 0.18 * ((x.abs() - 0.82) / 0.18).tanh())
    }
}

// ---------------------------------------------------------------------------
// Unit tests
// ---------------------------------------------------------------------------

#[cfg(test)]
mod tests {
    use super::*;

    const FS: f64 = 48_000.0;

    fn render_chord(kind: OrganKind, wear: Option<Wear>) -> (Vec<f32>, Vec<f32>) {
        let mut s = OrganSynth::new(kind, FS, 42);
        if let Some(w) = wear {
            s.set_wear(w);
        }
        for &n in &[48u8, 60, 64, 67] {
            s.note_on(n, 108);
        }
        let mut l = vec![0.0_f32; 14_400];
        let mut r = vec![0.0_f32; 14_400];
        s.render(&mut l, &mut r);
        (l, r)
    }

    #[test]
    fn both_models_are_audible_finite_and_bounded() {
        for kind in [OrganKind::TonewheelOrgan, OrganKind::PipeOrgan] {
            let (l, r) = render_chord(kind, None);
            assert!(
                l.iter().chain(&r).all(|x| x.is_finite() && x.abs() <= 1.0),
                "{kind:?}: non-finite or clipped sample"
            );
            let rms_l = (l.iter().map(|&x| (x as f64) * (x as f64)).sum::<f64>() / l.len() as f64).sqrt();
            let rms_r = (r.iter().map(|&x| (x as f64) * (x as f64)).sum::<f64>() / r.len() as f64).sqrt();
            assert!(rms_l > 0.01 && rms_r > 0.01, "{kind:?}: too quiet rms=({rms_l}, {rms_r})");
        }
    }

    #[test]
    fn rotary_speed_fast_creates_stereo_modulation() {
        let mut s = OrganSynth::new(OrganKind::TonewheelOrgan, FS, 7);
        s.set_control("room", 0.0);
        s.set_control("rotary_mix", 1.0);
        s.set_control("rotary_speed", 1.0); // Fast
        s.note_on(60, 100);
        let mut l = vec![0.0_f32; 48_000];
        let mut r = vec![0.0_f32; 48_000];
        s.render(&mut l, &mut r);
        let diff_rms = (l
            .iter()
            .zip(&r)
            .map(|(&a, &b)| ((a - b) as f64).powi(2))
            .sum::<f64>()
            / l.len() as f64)
            .sqrt();
        assert!(diff_rms > 0.01, "Expected stereo Doppler/panning separation, got diff_rms={diff_rms}");
    }

    #[test]
    fn controls_are_valid_non_reserved_and_round_trip_exact() {
        let reserved = [6u8, 38, 98, 99, 100, 101];
        for kind in [OrganKind::TonewheelOrgan, OrganKind::PipeOrgan] {
            let mut s = OrganSynth::new(kind, FS, 1);
            let t = s.controls();
            assert_eq!(t.len(), 14);
            for (i, c) in t.iter().enumerate() {
                assert!(t[..i].iter().all(|o| o.id != c.id), "duplicate id {}", c.id);
                if let Some(cc) = c.cc {
                    assert!(
                        !(102..=112).contains(&cc) && !reserved.contains(&cc) && cc < 120,
                        "{} uses reserved CC {cc}",
                        c.id
                    );
                    assert!(t[..i].iter().all(|o| o.cc != c.cc), "duplicate CC {cc}");
                }
                let v = s.get_control(c.id).expect("missing control");
                assert!((0.0..=1.0).contains(&v));
                assert!(s.set_control(c.id, v));
                assert!((s.get_control(c.id).unwrap() - v).abs() < 1e-12);

                let test_val = 0.37;
                assert!(s.set_control(c.id, test_val));
                assert!((s.get_control(c.id).unwrap() - test_val).abs() < 1e-12);
            }
            assert!(!s.set_control("nonexistent_control", 0.5));
            assert!(s.get_control("nonexistent_control").is_none());
        }
    }

    #[test]
    fn zero_wear_is_bit_identical_and_nonzero_wear_is_audible() {
        for kind in [OrganKind::TonewheelOrgan, OrganKind::PipeOrgan] {
            let (mint_l, mint_r) = render_chord(kind, None);
            let (zero_l, zero_r) = render_chord(kind, Some(Wear::new(0.0, 99)));
            assert_eq!(mint_l, zero_l, "{kind:?}: wear 0.0 changed L");
            assert_eq!(mint_r, zero_r, "{kind:?}: wear 0.0 changed R");

            let (worn_l, worn_r) = render_chord(kind, Some(Wear::new(0.75, 19)));
            let diff = mint_l
                .iter()
                .zip(&worn_l)
                .chain(mint_r.iter().zip(&worn_r))
                .map(|(&a, &b)| ((a - b) as f64).powi(2))
                .sum::<f64>()
                .sqrt();
            assert!(diff > 1e-3, "{kind:?}: nonzero wear produced negligible difference ({diff})");
        }
    }

    #[test]
    fn panic_silences_and_tuning_methods_work() {
        for kind in [OrganKind::TonewheelOrgan, OrganKind::PipeOrgan] {
            let mut s = OrganSynth::new(kind, FS, 5);
            s.set_tuning_hz(442.0);
            s.set_micro_tuning([0.0; 12]);
            s.set_bend_range(2.0);
            s.pitch_bend(12288);
            s.channel_pressure(0.5);
            s.note_on(60, 100);
            let mut l = vec![0.0_f32; 4800];
            let mut r = vec![0.0_f32; 4800];
            s.render(&mut l, &mut r);

            s.panic();
            l.fill(0.0);
            r.fill(0.0);
            s.render(&mut l, &mut r);
            let peak = l.iter().chain(&r).map(|x| x.abs()).fold(0.0_f32, f32::max);
            assert!(peak < 1e-6, "{kind:?}: panic did not silence output (peak={peak})");
        }
    }
}
