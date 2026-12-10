//! Clean-room physical modeling Flute (`VariFlute`-class jet-bore waveguide)
//! running at 2x oversampling (96 kHz for 48 kHz output).
//!
//! Physics:
//!   - Coupled air-jet delay (`jet_delay`) + acoustic bore waveguide (`bore_delay`)
//!   - Asymmetric tanh jet nonlinearity controlled by `aperture` (odd/even balance)
//!   - Three bore geometries (`OpenCylinder`, `ClosedCylinder`, `Conical`)
//!   - Two-layer physical breath noise: bore-colored `breath_noise` + embouchure `breath_hiss`
//!   - Dynamic breath-pressure pitch pulling (`dynamic_pitch`: ~-13c pp -> +0.5c ff)
//!   - Flutter tongue (22 Hz rolled-tongue jet modulation), tongued attack chiff,
//!     and mechanical key/finger-hole clicks (`holes_noise`)
//!   - Shared `StageAmbience` stereo room simulator and SYMP-ready MIDI wrapper (`FluteSynth`).

use crate::instrument::{ControlSpec, PmsInstrument};
use crate::bowed_string::MicroTuningPreset;
use crate::dsp::{
    midi_to_hz, Biquad, DcBlocker, Decimator2x, DelayLine, OnePole, PinkNoise, TWO_PI,
};
use crate::reverb::StageAmbience;
use crate::wear::Wear;

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum FluteKind {
    Concert,
    Piccolo,
    Alto,
    Bass,
    VariFlute,
}

#[derive(Clone, Copy, Debug)]
pub struct FluteAcoustics {
    pub note_min: f64,
    pub note_max: f64,
    pub break_note: f64,
    pub break_width: f64,
    pub rad_hp_hz: f64,
    pub bore_lp_base_hz: f64,
    pub bore_lp_reg_mult: f64,
    pub tone_lp_mult_lo: f64,
    pub tone_lp_mult_hi: f64,
    pub f1: (f64, f64, f64), // (hz, q, gain_db)
    pub f2: (f64, f64, f64),
    pub f3: (f64, f64, f64),
    pub refl_lo: f64,
    pub refl_hi: f64,
    pub drive_lo: f64,
    pub drive_hi: f64,
    pub asym_lo: f64,
    pub asym_hi: f64,
    pub emb_even_lo: f64,
    pub emb_even_hi: f64,
    pub expr_drive_span: f64,
    pub expr_asym_span: f64,
    pub expr_gain_exp: f64,
    pub jet_gain: f64,
    pub c_vortex: f64,
    pub breath_base: f64,
    pub growl_hz: f64,
    pub out_trim: f64,
}

impl FluteKind {
    pub fn from_name(s: &str) -> Self {
        match s.to_lowercase().as_str() {
            "piccolo" | "picc" => Self::Piccolo,
            "alto" | "alto_flute" => Self::Alto,
            "bass" | "bass_flute" => Self::Bass,
            "variflute" | "vari" => Self::VariFlute,
            _ => Self::Concert,
        }
    }

    pub fn name(self) -> &'static str {
        match self {
            Self::Concert => "flute",
            Self::Piccolo => "piccolo",
            Self::Alto => "alto_flute",
            Self::Bass => "bass_flute",
            Self::VariFlute => "variflute",
        }
    }

    pub fn spec(self) -> FluteAcoustics {
        match self {
            Self::Concert => FluteAcoustics {
                note_min: 60.0, note_max: 91.0, break_note: 75.63, break_width: 2.50,
                rad_hp_hz: 462.3, bore_lp_base_hz: 9321.1, bore_lp_reg_mult: 1.248,
                tone_lp_mult_lo: 3.527, tone_lp_mult_hi: 1.143,
                f1: (278.2, 1.30, 12.34), f2: (1424.7, 0.50, 17.88), f3: (2725.7, 1.05, -5.33),
                refl_lo: 0.980, refl_hi: 0.961, drive_lo: 1.618, drive_hi: 0.807,
                asym_lo: 0.162, asym_hi: -0.044, emb_even_lo: 1.113, emb_even_hi: 0.753,
                expr_drive_span: 1.250, expr_asym_span: 1.788, expr_gain_exp: 0.400,
                jet_gain: 0.348, c_vortex: 0.015, breath_base: 0.199, growl_hz: 175.0, out_trim: 0.14,
            },
            Self::Piccolo => FluteAcoustics {
                note_min: 74.0, note_max: 98.0, break_note: 78.08, break_width: 1.54,
                rad_hp_hz: 682.6, bore_lp_base_hz: 9000.0, bore_lp_reg_mult: 0.654,
                tone_lp_mult_lo: 3.284, tone_lp_mult_hi: 2.041,
                f1: (880.6, 7.45, -23.05), f2: (1908.4, 0.92, 6.40), f3: (3241.1, 4.45, -21.32),
                refl_lo: 0.984, refl_hi: 0.983, drive_lo: 1.560, drive_hi: 0.729,
                asym_lo: 0.656, asym_hi: 0.543, emb_even_lo: 1.200, emb_even_hi: 0.774,
                expr_drive_span: 0.224, expr_asym_span: 2.800, expr_gain_exp: 0.392,
                jet_gain: 0.250, c_vortex: 0.020, breath_base: 0.193, growl_hz: 150.0, out_trim: 0.32,
            },
            Self::Alto => FluteAcoustics {
                note_min: 55.0, note_max: 84.0, break_note: 76.80, break_width: 1.20,
                rad_hp_hz: 248.2, bore_lp_base_hz: 5531.7, bore_lp_reg_mult: 0.560,
                tone_lp_mult_lo: 5.817, tone_lp_mult_hi: 1.597,
                f1: (578.5, 3.04, 20.68), f2: (1410.6, 0.84, 20.00), f3: (1695.7, 3.00, -7.04),
                refl_lo: 0.980, refl_hi: 0.982, drive_lo: 1.201, drive_hi: 0.876,
                asym_lo: 0.700, asym_hi: 0.265, emb_even_lo: 1.257, emb_even_hi: 0.151,
                expr_drive_span: 1.194, expr_asym_span: 2.314, expr_gain_exp: 0.400,
                jet_gain: 0.417, c_vortex: 0.015, breath_base: 0.200, growl_hz: 160.0, out_trim: 0.09,
            },
            Self::Bass => FluteAcoustics {
                note_min: 48.0, note_max: 79.0, break_note: 60.64, break_width: 2.50,
                rad_hp_hz: 230.0, bore_lp_base_hz: 2740.1, bore_lp_reg_mult: 2.058,
                tone_lp_mult_lo: 3.024, tone_lp_mult_hi: 1.443,
                f1: (477.7, 1.22, 3.45), f2: (761.6, 4.73, -9.26), f3: (1345.6, 0.50, 11.87),
                refl_lo: 0.923, refl_hi: 0.985, drive_lo: 2.213, drive_hi: 0.309,
                asym_lo: 0.553, asym_hi: 0.115, emb_even_lo: 0.940, emb_even_hi: 0.371,
                expr_drive_span: 0.352, expr_asym_span: 2.357, expr_gain_exp: 0.600,
                jet_gain: 0.712, c_vortex: 0.027, breath_base: 0.155, growl_hz: 130.0, out_trim: 0.22,
            },
            Self::VariFlute => FluteAcoustics {
                note_min: 60.0, note_max: 84.0, break_note: 72.30, break_width: 9.93,
                rad_hp_hz: 253.7, bore_lp_base_hz: 6618.7, bore_lp_reg_mult: 1.402,
                tone_lp_mult_lo: 4.046, tone_lp_mult_hi: 2.892,
                f1: (276.9, 3.43, -3.61), f2: (2246.1, 5.35, 1.01), f3: (2999.0, 1.28, -12.03),
                refl_lo: 0.957, refl_hi: 0.955, drive_lo: 0.836, drive_hi: 1.169,
                asym_lo: -0.145, asym_hi: -0.096, emb_even_lo: 0.756, emb_even_hi: 0.263,
                expr_drive_span: 0.340, expr_asym_span: 0.216, expr_gain_exp: 0.400,
                jet_gain: 0.300, c_vortex: 0.060, breath_base: 0.183, growl_hz: 170.0, out_trim: 0.42,
            },
        }
    }
}

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum TubeType {
    /// Open-open cylindrical bore (concert flute, bansuri, shakuhachi)
    OpenCylinder,
    /// Closed-open cylindrical bore (panpipe / stopped pipe — strong odd harmonics)
    ClosedCylinder,
    /// Conical bore (baroque traverso / recorder / fife)
    Conical,
}

#[derive(Clone, Copy, Debug)]
pub struct FluteParams {
    /// Calibrated flute model (Concert, Piccolo, Alto, Bass, VariFlute)
    pub kind: FluteKind,
    /// Breath pressure / expression [0.0..1.0]
    pub expression: f64,
    /// Dynamic pitch pulling amount [0.0..1.0] (default 0.5 -> ~13 cents pp..ff)
    pub dynamic_pitch: f64,
    /// Overblow sensitivity [0.0..1.0]
    pub overblow_sens: f64,
    /// Direct harmonic overblow control [0.0..1.0] (SWAM CC26, >0.5 locks +1 octave)
    pub overblow: f64,
    /// Attack reactivity / jet lock-in speed [0.0..1.0]
    pub reactivity: f64,
    /// Vibrato rate in Hz
    pub vibrato_rate: f64,
    /// Vibrato depth in cents
    pub vibrato_depth: f64,
    /// Organic random vibrato rate/depth wander [0.0..1.0]
    pub vibrato_random: f64,
    /// Flutter tongue depth [0.0..1.0] (SWAM CC20)
    pub flutter_tongue: f64,
    /// Vocal-tract growl depth [0.0..1.0] (SWAM CC21)
    pub growl: f64,
    /// Bipolar formant shift [0.0..1.0] (SWAM CC22, neutral = 0.5)
    pub formant: f64,
    /// Bore-colored breath noise [0.0..1.0] (SWAM CC23)
    pub breath_noise: f64,
    /// High-frequency embouchure air hiss [0.0..1.0]
    pub breath_hiss: f64,
    /// Mechanical key / finger-hole click noise [0.0..1.0]
    pub holes_noise: f64,
    /// Embouchure aperture (odd/even harmonic balance) [0.0..1.0]
    pub aperture: f64,
    /// Bore geometry
    pub tube_type: TubeType,
    /// Pipe diameter [0.0..1.0] (0.5 = standard concert flute; higher = warmer/hollow)
    pub pipe_diameter: f64,
    /// Pipe length formant scale [0.0..1.0] (0.0 = piccolo, 0.5 = concert, 1.0 = alto/bass flute)
    pub pipe_length: f64,
    /// Wall material absorption [0.0..1.0] (0.0 = bright silver, 1.0 = warm wood/bamboo)
    pub material_absrb: f64,
    /// High-frequency EQ boost [0.0..1.0] (0.5 = flat)
    pub hi_eq_boost: f64,
    /// Smooth RMS dynamics compression [0.0..1.0] (VariFlute default 0.50)
    pub compression: f64,
    /// Organic breath-pressure micro-variation [0.0..1.0]
    pub random_expression: f64,
    /// Portamento / legato glide time in ms
    pub portamento_ms: f64,
    /// Concert A reference pitch in Hz (440.0 or 432.0)
    pub tuning_hz: f64,
    /// Live pitch bend in semitones
    pub pitch_bend: f64,
    /// 12-note microtuning cent offsets
    pub micro_tuning_cents: [f64; 12],
    /// Room ambience amount [0.0..1.0]
    pub ambience: f64,
    /// Room size [0.35..1.5]
    pub room_size: f64,
    /// Master volume
    pub volume: f64,
}

impl Default for FluteParams {
    fn default() -> Self {
        Self {
            kind: FluteKind::Concert,
            expression: 0.74,
            dynamic_pitch: 0.50,
            overblow_sens: 0.55,
            overblow: 0.0,
            reactivity: 0.55,
            vibrato_rate: 5.4,
            vibrato_depth: 0.0,
            vibrato_random: 0.50,
            flutter_tongue: 0.0,
            growl: 0.0,
            formant: 0.50,
            breath_noise: 0.0,
            breath_hiss: 0.18,
            holes_noise: 0.45,
            aperture: 0.50,
            tube_type: TubeType::OpenCylinder,
            pipe_diameter: 0.50,
            pipe_length: 0.50,
            material_absrb: 0.50,
            hi_eq_boost: 0.50,
            compression: 0.0,
            random_expression: 0.50,
            portamento_ms: 18.0,
            tuning_hz: 440.0,
            pitch_bend: 0.0,
            micro_tuning_cents: [0.0; 12],
            ambience: 0.52,
            room_size: 0.85,
            volume: 1.0,
        }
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

pub struct FluteVoice {
    fs_os: f64,
    bore_delay: DelayLine,
    jet_delay: DelayLine,

    // Bore termination & radiation filters
    bore_lp: OnePole,
    bore_dc: DcBlocker,
    dc_r: f64,
    rad_hp: Biquad,
    f1: Biquad,
    f2: Biquad,
    f3: Biquad,
    tone_lp: Biquad, // smooth 2-pole flute tonal rolloff (kills reed/harmonica H6-H8 buzz!)
    hi_shelf: Biquad,
    max_jet: usize,

    // Noise shaping
    noise: PinkNoise,
    breath_bp: Biquad,   // hollow bore-colored air column breath (between f0 and 2*f0)
    whistle_f0: Biquad,  // focused high-Q whistle-air resonance locked RIGHT on f0!
    whistle_2f0: Biquad, // secondary whistle-air overtone locked on 2*f0!
    air_bp: Biquad,      // gentle 1.5..5.5 kHz embouchure air whisper
    hiss_hp: Biquad,     // subtle upper edge-tone shimmer (4..10 kHz)
    hole_bp: Biquad,

    decimator: Decimator2x,
    ambience: StageAmbience,

    // Note & envelope state
    active: bool,
    releasing: bool,
    note: f64,
    target_note: f64,
    velocity: f64,
    breath_env: f64,
    attack_rate: f64,
    release_rate: f64,
    chiff_env: f64,
    hole_env: f64,
    legato_dip: f64,
    portamento_coeff: f64,

    // Smooth modulation
    vib_phase: f64,
    vib_wander: f64,
    flutter_phase: f64,
    growl_phase: f64,
    breath_wander: f64,
    expr_smooth: f64,
    comp_env: f64,
    energy: f64,

    // Cached filter parameters
    last_kind: Option<FluteKind>,
    last_formant: f64,
    last_absrb: f64,
    last_diam: f64,
    last_plen: f64,
    last_hi_eq: f64,
    last_f0_band: f64,
}

impl FluteVoice {
    pub fn new(fs_out: f64, seed: u64) -> Self {
        let fs_os = fs_out * 2.0;
        let max_bore = (fs_os / 100.0) as usize + 32; // headroom down to Bass Flute C3 + bends
        let max_jet = (fs_os / 100.0) as usize + 32;
        let dc_r = (1.0 - TWO_PI * 10.0 / fs_os).clamp(0.95, 0.9999);

        let mut bore_lp = OnePole::new();
        bore_lp.set_cutoff(fs_os, 9321.1);

        Self {
            fs_os,
            bore_delay: DelayLine::new(max_bore),
            jet_delay: DelayLine::new(max_jet),
            bore_lp,
            bore_dc: DcBlocker::new(fs_os, 10.0),
            dc_r,
            rad_hp: Biquad::highpass(fs_os, 462.3, 0.707),
            f1: Biquad::bypass(),
            f2: Biquad::bypass(),
            f3: Biquad::bypass(),
            tone_lp: Biquad::lowpass(fs_os, 2200.0, 0.707),
            hi_shelf: Biquad::high_shelf(fs_os, 3200.0, 0.7, 0.0),
            max_jet,
            noise: PinkNoise::new(seed),
            breath_bp: Biquad::bandpass_peak(fs_os, 900.0, 1.3),
            whistle_f0: Biquad::bandpass_peak(fs_os, 523.0, 6.5),
            whistle_2f0: Biquad::bandpass_peak(fs_os, 1046.0, 8.5),
            air_bp: Biquad::bandpass_peak(fs_os, 2600.0, 0.65),
            hiss_hp: Biquad::highpass(fs_os, 4200.0, 0.707),
            hole_bp: Biquad::bandpass_peak(fs_os, 520.0, 3.0),
            decimator: Decimator2x::new(fs_os),
            ambience: StageAmbience::new(fs_out),
            active: false,
            releasing: false,
            note: 72.0,
            target_note: 72.0,
            velocity: 0.8,
            breath_env: 0.0,
            attack_rate: 1.0 / (0.040 * fs_os),
            release_rate: 1.0 / (0.110 * fs_os),
            chiff_env: 0.0,
            hole_env: 0.0,
            legato_dip: 0.0,
            portamento_coeff: 1.0 - (-1.0 / (0.018 * fs_os)).exp(),
            vib_phase: 0.0,
            vib_wander: 0.3,
            flutter_phase: 0.0,
            growl_phase: 0.0,
            breath_wander: 1.1,
            expr_smooth: 0.74,
            comp_env: 0.0,
            energy: 0.0,
            last_kind: None,
            last_formant: -1.0,
            last_absrb: -1.0,
            last_diam: -1.0,
            last_plen: -1.0,
            last_hi_eq: -1.0,
            last_f0_band: -1.0,
        }
    }

    fn update_filters(&mut self, p: &FluteParams, f0: f64, reg_norm: f64, reg_s: f64) {
        let sp = p.kind.spec();
        if self.last_kind != Some(p.kind)
            || (p.formant - self.last_formant).abs() > 1e-4
            || (p.material_absrb - self.last_absrb).abs() > 1e-4
            || (p.pipe_diameter - self.last_diam).abs() > 1e-4
            || (p.pipe_length - self.last_plen).abs() > 1e-4
            || (p.hi_eq_boost - self.last_hi_eq).abs() > 1e-4
        {
            self.last_kind = Some(p.kind);
            self.last_formant = p.formant;
            self.last_absrb = p.material_absrb;
            self.last_diam = p.pipe_diameter;
            self.last_plen = p.pipe_length;
            self.last_hi_eq = p.hi_eq_boost;

            let fscale = 2.0_f64.powf((p.formant.clamp(0.0, 1.0) - 0.5) * 0.65);
            self.rad_hp
                .set_coeffs_from(Biquad::highpass(self.fs_os, sp.rad_hp_hz, 0.707));
            self.f1.set_coeffs_from(Biquad::peaking(
                self.fs_os,
                (sp.f1.0 * fscale).clamp(60.0, self.fs_os * 0.42),
                sp.f1.1,
                sp.f1.2,
            ));
            self.f2.set_coeffs_from(Biquad::peaking(
                self.fs_os,
                (sp.f2.0 * fscale).clamp(80.0, self.fs_os * 0.42),
                sp.f2.1,
                sp.f2.2,
            ));
            self.f3.set_coeffs_from(Biquad::peaking(
                self.fs_os,
                (sp.f3.0 * fscale).clamp(120.0, self.fs_os * 0.42),
                sp.f3.1,
                sp.f3.2,
            ));

            let len_scale = 1.32 - 0.64 * p.pipe_length.clamp(0.0, 1.0);
            let hi_db = (p.hi_eq_boost.clamp(0.0, 1.0) - 0.5) * 10.0;
            self.hi_shelf.set_coeffs_from(Biquad::high_shelf(
                self.fs_os,
                3200.0 * len_scale.clamp(0.6, 1.4),
                0.7,
                hi_db,
            ));
        }

        // Bore lowpass scales with register + material/diameter controls
        let mat_scale = (1.18 - 0.36 * p.material_absrb.clamp(0.0, 1.0))
            * (1.12 - 0.24 * p.pipe_diameter.clamp(0.0, 1.0));
        let bore_fc = (sp.bore_lp_base_hz
            * (1.0 + (sp.bore_lp_reg_mult - 1.0) * reg_norm)
            * mat_scale)
            .clamp(1200.0, 18_000.0);
        self.bore_lp.set_cutoff(self.fs_os, bore_fc);

        // Track pitch-locked whistle-air resonances, bore turbulence BP, and sigmoidal tonal LP.
        // Uses `set_coeffs_from` so filter states (z1, z2) are NEVER zeroed mid-phrase!
        if (f0 - self.last_f0_band).abs() > 10.0 {
            self.last_f0_band = f0;
            let reg_q = ((f0 - 260.0) / 700.0).clamp(0.0, 1.0);
            self.whistle_f0.set_coeffs_from(Biquad::bandpass_peak(
                self.fs_os,
                f0.clamp(120.0, 4200.0),
                6.0 + 3.5 * reg_q,
            ));
            self.whistle_2f0.set_coeffs_from(Biquad::bandpass_peak(
                self.fs_os,
                (f0 * 2.0).clamp(240.0, 8400.0),
                8.0 + 3.0 * reg_q,
            ));
            let bp_fc = (f0 * (1.40 - 0.25 * reg_q)).clamp(280.0, 3200.0);
            let bp_q = 1.3 + 2.3 * reg_q;
            self.breath_bp
                .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, bp_fc, bp_q));
            let key_fc = (950.0 + 650.0 * reg_q).clamp(900.0, 1800.0);
            self.hole_bp
                .set_coeffs_from(Biquad::bandpass_peak(self.fs_os, key_fc, 2.5));
        }
        let tone_mult =
            sp.tone_lp_mult_lo + (sp.tone_lp_mult_hi - sp.tone_lp_mult_lo) * (0.45 * reg_norm + 0.55 * reg_s);
        let tone_fc = (f0 * tone_mult * (0.68 + 0.45 * self.expr_smooth)).clamp(300.0, 16_000.0);
        self.tone_lp
            .set_coeffs_from(Biquad::lowpass(self.fs_os, tone_fc, 0.80));
    }

    pub fn note_on(&mut self, note: f64, velocity: f64, p: &FluteParams) {
        if !self.active {
            self.bore_delay.clear();
            self.jet_delay.clear();
            self.bore_lp.reset();
            self.bore_dc.reset();
            self.rad_hp.reset();
            self.decimator.reset();
            self.breath_env = 0.0;
            self.note = note;
            self.energy = 0.0;
        }
        self.active = true;
        self.releasing = false;
        self.target_note = note;
        self.velocity = velocity.clamp(0.05, 1.0);
        self.chiff_env = 0.55 + 0.45 * self.velocity;
        self.hole_env = p.holes_noise.clamp(0.0, 1.0);

        let react = p.reactivity.clamp(0.0, 1.0);
        let atk_s = (0.052 - 0.034 * react) * (1.20 - 0.45 * self.velocity);
        self.attack_rate = 1.0 / (atk_s.max(0.006) * self.fs_os);
        self.release_rate = 1.0 / (0.105 * self.fs_os);
        self.portamento_coeff =
            1.0 - (-1.0 / ((p.portamento_ms.max(2.0) * 0.001) * self.fs_os)).exp();
    }

    pub fn glide_to(&mut self, note: f64, p: &FluteParams) {
        if self.active && !self.releasing {
            self.target_note = note;
            self.hole_env = p.holes_noise.clamp(0.0, 1.0);
            // Keyed tone-hole transition: brief -4.5 dB impedance dip + crisp whistle-chiff bloom
            // (matches measured VariFlute phrase-legato.wav -5 dB dip & 1060-1320 Hz onset bloom)
            self.legato_dip = 0.42;
            self.chiff_env = self.chiff_env.max(0.62);
            self.portamento_coeff =
                1.0 - (-1.0 / ((p.portamento_ms.max(1.5) * 0.001) * self.fs_os)).exp();
        }
    }

    pub fn note_off(&mut self) {
        if self.active {
            self.releasing = true;
        }
    }

    #[inline]
    pub fn process_stereo(&mut self, p: &FluteParams) -> (f32, f32) {
        if !self.active && self.energy < 1e-6 {
            return (0.0, 0.0);
        }

        let s0 = self.tick_os(p);
        let s1 = self.tick_os(p);
        let mut mono = self.decimator.decimate(s0, s1) * p.volume;

        // Smooth RMS dynamics compressor (VariFlute Compression parameter, default 0.50)
        let comp = p.compression.clamp(0.0, 1.0);
        if comp > 1e-4 {
            self.comp_env = self.comp_env * 0.996 + mono.abs() * 0.004;
            let thresh = 0.14;
            if self.comp_env > thresh {
                let ratio = 1.0 + 3.0 * comp;
                let gain = (thresh / self.comp_env).powf(1.0 - 1.0 / ratio);
                let makeup = 1.0 + 0.32 * comp;
                mono *= gain * makeup;
            } else {
                mono *= 1.0 + 0.32 * comp;
            }
        }

        self.ambience.amount = p.ambience;
        self.ambience.room_size = p.room_size;
        self.ambience.mic_spread = 1.15;
        self.ambience.source_distance = 0.38;
        self.ambience.update();
        let (al, ar) = self.ambience.process_stereo(mono, mono);
        (soft_limit(al as f32), soft_limit(ar as f32))
    }

    #[inline]
    fn tick_os(&mut self, p: &FluteParams) -> f64 {
        // 1. Envelopes & smooth expression
        if self.releasing {
            self.breath_env = (self.breath_env - self.release_rate).max(0.0);
        } else {
            self.breath_env = (self.breath_env + self.attack_rate).min(1.0);
        }
        self.chiff_env *= 0.99945; // ~19 ms tongued chiff
        self.hole_env *= 0.9988;   // ~8 ms finger-hole pad thump
        self.legato_dip *= 0.99958; // ~25 ms legato breath dip

        self.expr_smooth += 0.0018 * (p.expression.clamp(0.0, 1.0) - self.expr_smooth);

        // 2. Organic vibrato, flutter tongue, and breath wander
        self.vib_wander += TWO_PI * 0.61 / self.fs_os;
        if self.vib_wander >= TWO_PI {
            self.vib_wander -= TWO_PI;
        }
        let rand_w = p.vibrato_random.clamp(0.0, 1.0);
        let vib_rate = p.vibrato_rate.max(0.1) * (1.0 + 0.08 * rand_w * self.vib_wander.sin());
        let vib_depth = p.vibrato_depth * (1.0 + 0.15 * rand_w * (self.vib_wander * 0.7).cos());

        self.vib_phase += TWO_PI * vib_rate / self.fs_os;
        if self.vib_phase >= TWO_PI {
            self.vib_phase -= TWO_PI;
        }
        let vib_sin = self.vib_phase.sin();

        let sp = p.kind.spec();

        self.flutter_phase += TWO_PI * 26.5 / self.fs_os;
        if self.flutter_phase >= TWO_PI {
            self.flutter_phase -= TWO_PI;
        }
        let flutter = 1.0
            - p.flutter_tongue.clamp(0.0, 1.0) * 0.60 * (0.5 - 0.5 * self.flutter_phase.sin());

        self.growl_phase += TWO_PI * sp.growl_hz / self.fs_os;
        if self.growl_phase >= TWO_PI {
            self.growl_phase -= TWO_PI;
        }
        let growl = 1.0
            + p.growl.clamp(0.0, 1.0)
                * 0.38
                * (self.growl_phase.sin() + 0.35 * (2.0 * self.growl_phase).sin());

        self.breath_wander += TWO_PI * 1.13 / self.fs_os;
        if self.breath_wander >= TWO_PI {
            self.breath_wander -= TWO_PI;
        }

        // 3. Exact pitch & sigmoidal 1st->2nd register transition
        self.note += self.portamento_coeff * (self.target_note - self.note);
        let reg_norm = ((self.note - sp.note_min) / (sp.note_max - sp.note_min).max(12.0)).clamp(0.0, 1.0);
        let reg_s = 1.0 / (1.0 + (-(self.note - sp.break_note) / sp.break_width.max(1.2)).exp());

        let dyn_cents = (self.expr_smooth - 0.74) * 6.0 * p.dynamic_pitch.clamp(0.0, 1.0);
        let pc = ((self.note.round() as i32).rem_euclid(12)) as usize;
        let micro_c = p.micro_tuning_cents[pc];
        let cents = micro_c + dyn_cents + vib_depth * self.breath_env * vib_sin;

        let tune_ratio = (p.tuning_hz / 440.0).clamp(0.9, 1.1);
        let f0 = (midi_to_hz(self.note + p.pitch_bend + cents / 100.0) * tune_ratio)
            .clamp(110.0, 4200.0);

        self.update_filters(p, f0, reg_norm, reg_s);

        // 4. Bore & Jet waveguide delays with exact LP + DC-blocker phase compensation
        let overblow_push = ((self.expr_smooth - 0.90).max(0.0) / 0.10)
            * ((p.overblow_sens.clamp(0.0, 1.0) - 0.65).max(0.0) / 0.35);
        let ob_amt = ((p.overblow.clamp(0.0, 1.0).max(overblow_push) - 0.35) / 0.65).clamp(0.0, 1.0);
        let f_eff = if ob_amt > 0.5 { f0 * 2.0 } else { f0 };

        let lp_delay = self.bore_lp.phase_delay(self.fs_os, f_eff);
        let dc_delay = dc_phase_delay(self.dc_r, self.fs_os, f_eff);
        let (bore_len, end_sign) = match p.tube_type {
            TubeType::ClosedCylinder => (
                (self.fs_os / (2.0 * f_eff) - lp_delay - 0.45 * dc_delay + 0.12).max(4.0),
                -1.0,
            ),
            TubeType::OpenCylinder | TubeType::Conical => (
                (self.fs_os / f_eff - lp_delay - 0.45 * dc_delay + 0.12).max(4.0),
                1.0,
            ),
        };
        let bore_len_fund = (self.fs_os / f0 - self.bore_lp.phase_delay(self.fs_os, f0)).max(4.0);
        let jet_len = (bore_len_fund * (0.500 - 0.250 * ob_amt))
            .clamp(2.0, (self.max_jet - 8) as f64);

        // 5. Coupled Jet-Bore physical feedback loop (osc_p stays above Hopf bifurcation at pp!)
        let bore_ret = self
            .bore_dc
            .process(self.bore_lp.process(self.bore_delay.read_cubic(bore_len)));

        let vib_amp = 1.0 + 0.08 * (p.vibrato_depth / 20.0).min(1.5) * vib_sin;
        let rand_expr = 1.0
            + 0.040
                * p.random_expression.clamp(0.0, 1.0)
                * (self.breath_wander.sin() + 0.5 * (self.breath_wander * 1.73).cos());
        let osc_p = (0.58 + 0.42 * self.expr_smooth)
            * self.breath_env
            * (1.0 - self.legato_dip)
            * flutter
            * growl
            * vib_amp
            * rand_expr;

        let n_raw = self.noise.next();
        let b_cc = p.breath_noise.clamp(0.0, 1.0);
        let b_lvl = sp.breath_base + 0.85 * b_cc;
        let breath_scale = osc_p.max(0.0).sqrt();
        let bore_breath = (self.breath_bp.process(n_raw) * 0.50
            + self.whistle_f0.process(n_raw) * 0.85)
            * b_lvl
            * (0.14 + 0.65 * self.chiff_env)
            * breath_scale;

        let jet_in = bore_breath - bore_ret * 0.72;
        self.jet_delay.write(jet_in);
        let jet_out = self.jet_delay.read_cubic(jet_len);

        // Sigmoidal register-tracked drive & asymmetry + expression-driven harmonic bloom
        let expr_delta = self.expr_smooth - 0.65;
        let asym_base = sp.asym_lo + (sp.asym_hi - sp.asym_lo) * reg_s;
        let asym = ((p.aperture - 0.5) * 0.65 + asym_base + sp.expr_asym_span * expr_delta * 0.35)
            * match p.tube_type {
                TubeType::Conical => 1.35,
                TubeType::ClosedCylinder => 0.12,
                TubeType::OpenCylinder => 1.0,
            };
        let drive_base = sp.drive_lo + (sp.drive_hi - sp.drive_lo) * reg_s;
        let drive = (drive_base + sp.expr_drive_span * expr_delta).clamp(0.20, 3.20);
        let jet_nl = osc_p * ((drive * (jet_out + asym)).tanh() - (drive * asym).tanh());

        // Closed-form ZDF quadratic vortex-shedding energy sink
        let refl_mag = (sp.refl_lo + (sp.refl_hi - sp.refl_lo) * reg_s
            - 0.020 * (p.material_absrb.clamp(0.0, 1.0) - 0.5))
            .clamp(0.88, 0.992);
        let f_rhs = bore_ret * (end_sign * refl_mag) + jet_nl * sp.jet_gain;
        let c_v = sp.c_vortex.max(1e-4);
        let u_vort = f_rhs.signum() * (-1.0 + (1.0 + 4.0 * c_v * f_rhs.abs()).sqrt()) / (2.0 * c_v);
        let bore_in = u_vort.clamp(-4.0, 4.0);
        self.bore_delay.write(bore_in);

        // 6. Radiated flute output + calibrated 3-biquad formant bank + crisp breath halo
        let emb_coeff = sp.emb_even_lo + (sp.emb_even_hi - sp.emb_even_lo) * reg_s;
        let emb_even = (jet_out * jet_out)
            * emb_coeff
            * osc_p
            * match p.tube_type {
                TubeType::ClosedCylinder => 0.12,
                TubeType::Conical => 1.35,
                TubeType::OpenCylinder => 1.0,
            }
            * (0.4 + 1.2 * p.aperture.clamp(0.0, 1.0));

        let expr_amp = self.expr_smooth.max(0.02).powf(sp.expr_gain_exp);
        let tone = self.tone_lp.process(bore_ret * 0.52 + emb_even * 0.50) * expr_amp;

        let duck = 0.18 + 0.82 * (-7.5 * self.energy).exp();
        let freq_duck = (550.0 / f0).min(1.0).powf(0.6);

        let whistle_air = self.whistle_2f0.process(n_raw)
            * (0.18 + 0.95 * self.chiff_env)
            * (0.3 + 0.7 * reg_norm)
            * b_lvl
            * 0.55
            * breath_scale;

        let silky_air = self.air_bp.process(n_raw)
            * (b_lvl * (0.04 + 0.25 * self.chiff_env) * duck + 0.22 * b_cc)
            * freq_duck
            * self.breath_env;
        let top_hiss = self.hiss_hp.process(n_raw)
            * p.breath_hiss.clamp(0.0, 1.0)
            * (0.02 + 0.14 * self.chiff_env + 0.10 * b_cc)
            * duck
            * freq_duck
            * breath_scale;
        let hole_click = self.hole_bp.process(n_raw) * self.hole_env * 0.12;

        let raw_rad = self
            .rad_hp
            .process((tone + whistle_air + silky_air + top_hiss + hole_click) * sp.out_trim);
        let formanted = self.f3.process(self.f2.process(self.f1.process(raw_rad)));
        let radiated = self.hi_shelf.process(formanted);

        self.energy = self.energy * 0.9994 + radiated.abs() * 0.0006;
        if self.releasing && self.breath_env <= 0.0 && self.energy < 1e-5 {
            self.active = false;
        }
        radiated
    }
}

/// Real-time MIDI-ready VariFlute synthesizer for SYMP integration.
pub struct FluteSynth {
    voice: FluteVoice,
    pub params: FluteParams,
    pub pitch_bend_range: f64,
    held_notes: Vec<u8>,
    sustained_notes: Vec<u8>,
    sustain_down: bool,
}

impl FluteSynth {
    pub fn new(sample_rate: f64, seed: u64) -> Self {
        Self::with_kind(FluteKind::Concert, sample_rate, seed)
    }

    pub fn with_kind(kind: FluteKind, sample_rate: f64, seed: u64) -> Self {
        let mut params = FluteParams::default();
        params.kind = kind;
        Self {
            voice: FluteVoice::new(sample_rate, seed),
            params,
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
            // Keyed flute tone holes snap cleanly (~3.5 ms) at normal velocities;
            // only low velocity (< 45) engages expressive half-hole portamento glide.
            self.params.portamento_ms = if vel < 0.35 {
                12.0 + (0.35 - vel) * 140.0
            } else {
                3.5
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
            21 => self.params.growl = norm,
            22 => self.params.formant = norm,
            23 => self.params.breath_noise = norm,
            24 => self.params.holes_noise = norm,
            26 => self.params.overblow = norm,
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

impl PmsInstrument for FluteSynth {
    fn note_on(&mut self, note: u8, velocity: u8) {
        FluteSynth::note_on(self, note, velocity);
    }
    fn note_off(&mut self, note: u8) {
        FluteSynth::note_off(self, note);
    }
    fn control_change(&mut self, cc: u8, value: u8) {
        FluteSynth::control_change(self, cc, value);
    }
    fn pitch_bend(&mut self, value_14bit: u16) {
        FluteSynth::pitch_bend(self, value_14bit);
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
        FluteSynth::panic(self);
    }
    fn render(&mut self, out_l: &mut [f32], out_r: &mut [f32]) {
        out_l.fill(0.0);
        out_r.fill(0.0);
        self.render_stereo(out_l, out_r);
    }
}
